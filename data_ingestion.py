#!/usr/bin/env python3
"""
data_ingestion.py  -  Day 1, Tasks 2, 5 & 6
============================================
  Task 2 : load every provided CSV in data/raw/, print .shape / .dtypes / .head(), flag anomalies
  Task 5 : explore fund_master (fund houses, categories, sub-categories, risk grades, AMFI codes)
  Task 6 : validate that every AMFI code in fund_master exists in nav_history

Column names are auto-detected (case/spacing-insensitive), so this works whatever the exact
headers are. If a file is mis-detected, pass --master-file / --nav-file explicitly.

Usage
-----
    python data_ingestion.py
    python data_ingestion.py --master-file fund_master.csv --nav-file nav_history.csv
    python data_ingestion.py --raw-dir path/to/csvs

Outputs
-------
    reports/day1_data_quality_summary.md     short data-quality write-up (Task 6 deliverable)
    reports/day1_ingestion_log.txt           full console output (shape / dtypes / head evidence)
    data/processed/day1_dataset_inventory.csv
    data/processed/day1_anomalies.csv
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent
EXPECTED_DATASETS = 10
LIVE_PREFIX = "live_nav_"        # files written by live_nav_fetch.py are not part of the 10 datasets
MIN_NAV_RECORDS = 30             # schemes with fewer NAV rows than this are flagged
STALE_DAYS = 7                   # scheme whose last NAV is this far behind the newest NAV is "stale"
MAX_LIST = 60                    # cap on long printed lists

pd.set_option("display.max_columns", None)
pd.set_option("display.width", 220)
pd.set_option("display.max_colwidth", 45)

# --------------------------------------------------------------------------- #
# Column-name detection
# --------------------------------------------------------------------------- #
CODE_CANDIDATES = ["amfi_code", "amfi_scheme_code", "scheme_code", "schemecode", "amfi", "code"]
DATE_CANDIDATES = ["date", "nav_date", "as_of_date"]
NAV_CANDIDATES = ["nav", "net_asset_value", "nav_value"]
ROLES = {  # role -> (candidates, substrings to exclude from fuzzy match)
    "fund_house": (["fund_house", "amc", "amc_name", "fund_family", "fundhouse"], []),
    "category": (["category", "scheme_category", "fund_category", "asset_class"], ["sub"]),
    "sub_category": (["sub_category", "subcategory", "sub_cat", "scheme_sub_category", "fund_sub_category"], []),
    "risk_grade": (["risk_grade", "risk", "riskometer", "risk_level", "risk_category"], []),
}
NON_NEGATIVE_TOKENS = {"nav", "aum", "unit", "units", "price", "amount", "expense", "ter", "corpus",
                       "balance", "sip", "age", "fee"}
PLACEHOLDERS = {"-", "--", "?", "unknown", "not available", "tbd", "nil", "."}


def norm(col) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(col).strip().lower()).strip("_")


def find_col(df: pd.DataFrame, candidates: list[str], exclude: list[str] | None = None) -> str | None:
    """Exact (normalised) match first, then substring match. Returns the original column name."""
    cols = {norm(c): c for c in df.columns}
    for cand in candidates:
        if cand in cols:
            return cols[cand]
    for cand in candidates:
        for n, orig in cols.items():
            if cand in n and not any(x in n for x in (exclude or [])):
                return orig
    return None


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
class Tee:
    """Write everything printed to both the console and a log file."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, data):
        for s in self.streams:
            s.write(data)

    def flush(self):
        for s in self.streams:
            s.flush()


def banner(text: str, char: str = "=") -> None:
    print(f"\n{char * 100}\n{text}\n{char * 100}")


def md_table(df: pd.DataFrame, max_rows: int = 100) -> str:
    """Minimal DataFrame -> Markdown table (avoids needing the `tabulate` package)."""
    if df.empty:
        return "_none_"
    d = df.head(max_rows).astype(str).apply(lambda s: s.str.replace("|", "/", regex=False).str.replace("\n", " "))
    lines = ["| " + " | ".join(d.columns) + " |", "|" + "|".join("---" for _ in d.columns) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in d.itertuples(index=False)]
    if len(df) > max_rows:
        lines.append(f"\n_...{len(df) - max_rows} more rows not shown_")
    return "\n".join(lines)


def non_numeric_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns
            if not (pd.api.types.is_numeric_dtype(df[c]) or pd.api.types.is_datetime64_any_dtype(df[c]))]


def numeric_cols(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]


_NUM_CLEAN = re.compile(r"[,\s%$\u20b9]")
_DATE_RX = re.compile(r"^\s*(\d{1,4}[-/. ]\d{1,2}[-/. ]\d{1,4}|\d{1,2}[-/ ][A-Za-z]{3,9}[-/ ]\d{2,4})")


def looks_numeric(s: pd.Series) -> bool:
    sample = s.dropna().astype(str).head(5000)
    if sample.empty:
        return False
    return pd.to_numeric(sample.str.replace(_NUM_CLEAN, "", regex=True), errors="coerce").notna().mean() >= 0.9


def looks_date(s: pd.Series) -> bool:
    sample = s.dropna().astype(str).head(2000)
    return (not sample.empty) and sample.str.match(_DATE_RX).mean() >= 0.9


def parse_dates(s: pd.Series) -> pd.Series:
    """Parse date strings; ISO (yyyy-mm-dd) stays ISO, everything else is read day-first (Indian style)."""
    txt = s.astype("string").str.strip()
    iso = txt.str.match(r"^\d{4}-\d{2}-\d{2}").fillna(False).mean() > 0.5
    return pd.to_datetime(txt, errors="coerce", dayfirst=not iso, format="mixed")


def norm_code(s: pd.Series) -> pd.Series:
    """Normalise scheme codes to clean strings ('119551.0' -> '119551', ' 119551 ' -> '119551'); NaN stays NA."""
    out = s.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
    return out.mask(out.fillna("") == "")


# --------------------------------------------------------------------------- #
# Task 2 - load + profile
# --------------------------------------------------------------------------- #
def read_csv_safe(path: Path) -> tuple[pd.DataFrame, str]:
    last_err: Exception | None = None
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(path, encoding=enc, low_memory=False), enc
        except UnicodeDecodeError as exc:
            last_err = exc
        except pd.errors.ParserError:
            print(f"  ! {path.name}: parse error, retrying with delimiter sniffing (bad lines skipped)")
            return pd.read_csv(path, encoding=enc, sep=None, engine="python", on_bad_lines="warn"), enc
    raise last_err  # type: ignore[misc]


def load_all(raw_dir: Path) -> dict[str, pd.DataFrame]:
    files = sorted(p for p in raw_dir.glob("*.csv") if not p.name.lower().startswith(LIVE_PREFIX))
    banner(f"TASK 2 - LOADING CSVs FROM {raw_dir}")
    if not files:
        live = sorted(raw_dir.glob(f"{LIVE_PREFIX}*.csv"))
        elsewhere = [p for p in PROJECT_ROOT.parent.rglob("*.csv")
                     if raw_dir not in p.parents and not p.name.lower().startswith(LIVE_PREFIX)
                     and ".venv" not in p.parts and "node_modules" not in p.parts][:20]
        msg = [f"No dataset CSVs found in {raw_dir}.",
               f"  ({len(live)} live_nav_* files are there, but they are not part of the 10 provided datasets.)",
               "  Task 3 needs the 10 CSVs supplied with the assignment (fund_master, nav_history, ...).",
               "  -> Copy them into data/raw/ and run this script again."]
        if elsewhere:
            msg.append("  CSV files found nearby that might be them:")
            msg += [f"     {p}" for p in elsewhere]
        sys.exit("\n".join(msg))
    datasets = {}
    for p in files:
        df, enc = read_csv_safe(p)
        datasets[p.stem] = df
        print(f"  loaded {p.name:<40} {df.shape[0]:>10,} rows x {df.shape[1]:<3} cols   (encoding: {enc})")
    if len(datasets) != EXPECTED_DATASETS:
        print(f"\n  ! Expected {EXPECTED_DATASETS} datasets but found {len(datasets)} (live_nav_* files are excluded).")
    return datasets


def add(anoms: list, ds: str, col: str | None, sev: str, issue: str, detail: str = "") -> None:
    anoms.append({"dataset": ds, "column": col or "-", "severity": sev, "issue": issue, "detail": detail})


def profile_dataset(name: str, df: pd.DataFrame) -> tuple[list[dict], dict]:
    """Print shape/dtypes/head and return (anomalies, inventory row)."""
    banner(f"DATASET: {name}", "-")
    print(f"shape: {df.shape}\n")
    info = pd.DataFrame({
        "dtype": df.dtypes.astype(str),
        "non_null": df.notna().sum(),
        "nulls": df.isna().sum(),
        "null_%": (df.isna().mean() * 100).round(2),
        "unique": df.nunique(dropna=True),
    })
    print("dtypes / completeness:")
    print(info.to_string())
    print("\nhead():")
    print(df.head().to_string())

    anoms: list[dict] = []
    today = pd.Timestamp.today().normalize()

    if df.empty:
        add(anoms, name, None, "HIGH", "Dataset is empty")

    # --- structure ---------------------------------------------------------
    for c in df.columns:
        if str(c).startswith("Unnamed"):
            add(anoms, name, c, "WARN", "Unnamed column (likely an exported index)")
        elif str(c) != str(c).strip():
            add(anoms, name, c, "WARN", "Column header has leading/trailing whitespace")

    n_dupe_rows = int(df.duplicated().sum())
    if n_dupe_rows:
        add(anoms, name, None, "WARN", "Fully duplicated rows", f"{n_dupe_rows:,} rows")

    # --- nulls -------------------------------------------------------------
    for c, n in df.isna().sum().items():
        if n:
            pct = n / len(df) * 100
            add(anoms, name, c, "HIGH" if pct >= 20 else "WARN", "Missing values", f"{n:,} ({pct:.1f}%)")

    # --- numeric columns ---------------------------------------------------
    for c in numeric_cols(df):
        s = df[c]
        n_inf = int(np.isinf(s.to_numpy(dtype="float64", na_value=np.nan)).sum())
        if n_inf:
            add(anoms, name, c, "HIGH", "Infinite values", f"{n_inf:,}")
        if set(norm(c).split("_")) & NON_NEGATIVE_TOKENS:
            n_neg, n_zero = int((s < 0).sum()), int((s == 0).sum())
            if n_neg:
                add(anoms, name, c, "HIGH", "Negative values in a column that should be >= 0", f"{n_neg:,}")
            if n_zero and "nav" in norm(c).split("_"):
                add(anoms, name, c, "HIGH", "Zero NAV values", f"{n_zero:,}")
        if len(df) > 1 and s.nunique(dropna=True) == 1:
            add(anoms, name, c, "INFO", "Constant column (single value)", str(s.dropna().iloc[0]))

    # --- text columns ------------------------------------------------------
    for c in non_numeric_cols(df):
        s = df[c].dropna().astype(str)
        if s.empty:
            continue
        name_is_date = "date" in norm(c).split("_")
        if looks_date(df[c]) or name_is_date:
            parsed = parse_dates(df[c])
            n_bad = int((parsed.isna() & df[c].notna()).sum())
            add(anoms, name, c, "INFO", "Dates stored as text (convert to datetime in Day 2)",
                f"range {parsed.min():%Y-%m-%d} -> {parsed.max():%Y-%m-%d}" if parsed.notna().any() else "")
            if n_bad:
                add(anoms, name, c, "HIGH", "Unparseable date values", f"{n_bad:,}")
            if (parsed > today).any():
                add(anoms, name, c, "WARN", "Future dates", f"{int((parsed > today).sum()):,} rows, max {parsed.max():%Y-%m-%d}")
            if (parsed < pd.Timestamp("1990-01-01")).any():
                add(anoms, name, c, "WARN", "Implausibly old dates (< 1990)", f"min {parsed.min():%Y-%m-%d}")
            continue
        if looks_numeric(df[c]):
            add(anoms, name, c, "WARN", "Numeric values stored as text", "needs cleaning/casting")
            continue
        n_ws = int((s != s.str.strip()).sum())
        if n_ws:
            add(anoms, name, c, "WARN", "Leading/trailing whitespace in values", f"{n_ws:,} rows")
        n_ph = int(s.str.strip().str.lower().isin(PLACEHOLDERS).sum())
        if n_ph:
            add(anoms, name, c, "WARN", "Placeholder tokens used for missing data", f"{n_ph:,} rows")
        if s.nunique() <= 500:
            key = s.str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
            if key.nunique() < s.nunique():
                variants = (pd.DataFrame({"raw": s, "key": key}).drop_duplicates()
                            .groupby("key")["raw"].apply(list).loc[lambda x: x.str.len() > 1])
                ex = "; ".join(" / ".join(map(repr, v[:3])) for v in variants.head(3))
                add(anoms, name, c, "WARN", "Inconsistent labels (case/spacing variants)", ex)

    n_hi = sum(a["severity"] == "HIGH" for a in anoms)
    print(f"\nanomalies: {len(anoms)} ({n_hi} high)")
    for a in anoms:
        print(f"  [{a['severity']:<4}] {a['column']:<28} {a['issue']}  {a['detail']}")

    inv = {"dataset": name, "rows": len(df), "columns": df.shape[1], "null_cells": int(df.isna().sum().sum()),
           "duplicate_rows": n_dupe_rows, "anomalies": len(anoms), "high_severity": n_hi}
    return anoms, inv


# --------------------------------------------------------------------------- #
# Task 5 - fund master exploration
# --------------------------------------------------------------------------- #
def pick_dataset(datasets: dict, hints: list[str], override: str | None, label: str) -> str | None:
    if override:
        stem = Path(override).stem
        if stem in datasets:
            return stem
        sys.exit(f"--{label}-file '{override}' not found among loaded datasets: {list(datasets)}")
    for hint in hints:
        for name in datasets:
            if hint in norm(name):
                return name
    return None


def describe_amfi_codes(codes: pd.Series, label: str) -> dict:
    raw = codes.dropna()
    cleaned = norm_code(raw).dropna()
    digits = cleaned.str.fullmatch(r"\d+")
    lengths = cleaned.str.len().value_counts().sort_index()
    out = {
        "rows": len(codes), "null": int(codes.isna().sum()), "unique": int(cleaned.nunique()),
        "duplicates": int(cleaned.duplicated().sum()), "non_numeric": int((~digits).sum()),
        "dtype": str(codes.dtype),
        "min": cleaned[digits].astype("int64").min() if digits.any() else None,
        "max": cleaned[digits].astype("int64").max() if digits.any() else None,
        "float_artifacts": int(raw.astype(str).str.contains(r"\.0+$").sum()),
    }
    print(f"\nAMFI code profile ({label}):")
    print(f"  dtype={out['dtype']}  rows={out['rows']:,}  null={out['null']}  unique={out['unique']:,}  "
          f"duplicates={out['duplicates']}  non-numeric={out['non_numeric']}")
    print(f"  numeric range: {out['min']} -> {out['max']}")
    print(f"  digit-length distribution: { {int(k): int(v) for k, v in lengths.items()} }")
    if out["float_artifacts"]:
        print(f"  ! {out['float_artifacts']:,} codes look like floats (e.g. '119551.0') - normalised before matching")
    return out


def explore_fund_master(master: pd.DataFrame, name: str) -> dict:
    banner(f"TASK 5 - EXPLORING FUND MASTER  ({name})")
    summary: dict = {"rows": len(master)}
    code_col = find_col(master, CODE_CANDIDATES)
    cols = {role: find_col(master, c, ex) for role, (c, ex) in ROLES.items()}
    print(f"Detected columns -> AMFI code: {code_col}  |  " + "  |  ".join(f"{r}: {c}" for r, c in cols.items()))
    print(f"All columns: {list(master.columns)}\n")

    for role, col in cols.items():
        if col is None:
            print(f"\n! No column found for '{role}' - skipped")
            continue
        vc = master[col].value_counts(dropna=False)
        title = role.replace("_", " ").upper()
        print(f"\n{title}  (column '{col}')  -  {master[col].nunique()} unique")
        shown = vc.head(MAX_LIST)
        print(shown.rename("schemes").to_frame().to_string())
        if len(vc) > MAX_LIST:
            print(f"  ... {len(vc) - MAX_LIST} more")
        summary[role] = {"column": col, "unique": int(master[col].nunique()), "values": vc.head(MAX_LIST)}

    cat, sub, risk = cols["category"], cols["sub_category"], cols["risk_grade"]
    if cat and sub:
        print("\nCATEGORY -> SUB-CATEGORY (scheme counts):")
        print(master.groupby([cat, sub], dropna=False).size().rename("schemes").to_frame().to_string())
    if cat and risk:
        print("\nCATEGORY x RISK GRADE:")
        print(pd.crosstab(master[cat], master[risk], dropna=False).to_string())

    if code_col:
        summary["codes"] = describe_amfi_codes(master[code_col], "fund_master")
    else:
        print("\n! No AMFI/scheme code column found in fund master.")

    print("""
UNDERSTANDING AMFI SCHEME CODES
  * AMFI (Association of Mutual Funds in India) assigns every scheme plan/option a numeric code.
  * The code is per PLAN + OPTION, not per fund: Direct-Growth, Regular-Growth, Direct-IDCW, ... each
    have their own code. So one 'fund' such as HDFC Top 100 maps to several codes.
  * The code is an opaque identifier. It does NOT encode the fund house, category or risk level, and
    codes are issued roughly in order of registration (lower number = generally older scheme).
  * It is different from the ISIN (12-character alphanumeric starting 'INF...'), which is also per option.
    mfapi.in and the AMFI NAVAll feed key everything on the AMFI code - so it is our join key between
    fund_master and nav_history.
  * Always store as TEXT/INT consistently: a NaN in an int column silently turns codes into floats
    ('119551.0'), which then fail to match.""")
    return summary


# --------------------------------------------------------------------------- #
# Task 6 - AMFI code validation
# --------------------------------------------------------------------------- #
def validate_amfi_codes(master: pd.DataFrame, nav: pd.DataFrame, m_name: str, n_name: str) -> dict:
    banner(f"TASK 6 - VALIDATING AMFI CODES  ({m_name}  vs  {n_name})")
    res: dict = {"status": "SKIPPED", "notes": []}
    m_col = find_col(master, CODE_CANDIDATES)
    if not m_col:
        print("Cannot validate: no code column in fund master.")
        return res

    m_codes_all = norm_code(master[m_col])
    m_codes = set(m_codes_all.dropna())
    res.update(master_rows=len(master), master_unique=len(m_codes), master_null=int(m_codes_all.isna().sum()),
               master_dupes=int(m_codes_all.dropna().duplicated().sum()))

    n_col = find_col(nav, CODE_CANDIDATES)
    per_scheme = None
    if n_col:  # ---- long format: one row per (scheme, date)
        layout = "long"
        work = pd.DataFrame({"code": norm_code(nav[n_col])})
        d_col, v_col = find_col(nav, DATE_CANDIDATES), find_col(nav, NAV_CANDIDATES)
        if d_col:
            work["date"] = parse_dates(nav[d_col])
        if v_col:
            work["nav"] = pd.to_numeric(nav[v_col], errors="coerce")
        n_codes_all = work["code"]
        n_codes = set(n_codes_all.dropna())
        res["nav_null_codes"] = int(n_codes_all.isna().sum())
        if d_col:
            res["nav_dupe_code_date"] = int(work.duplicated(["code", "date"]).sum())
            future = work["date"] > pd.Timestamp.today().normalize()
            res["nav_future_dates"] = int(future.sum())
            work["date"] = work["date"].mask(future)   # future-dated rows would distort coverage/gap stats

        agg = {"records": ("code", "size")}
        if d_col:
            agg.update(first_date=("date", "min"), last_date=("date", "max"))
        per_scheme = work.dropna(subset=["code"]).groupby("code").agg(**agg)
        if d_col:
            srt = work.dropna(subset=["code"]).sort_values(["code", "date"])
            per_scheme["max_gap_days"] = srt.groupby("code")["date"].diff().dt.days.groupby(srt["code"]).max()
        if v_col:
            bad_nav = work.assign(bad=work["nav"].isna() | (work["nav"] <= 0)).groupby("code")["bad"].sum()
            per_scheme["bad_nav_rows"] = bad_nav
            res["nav_bad_values"] = int(bad_nav.sum())
    else:  # ---- wide format: date column + one column per scheme code
        layout = "wide"
        wide_cols = {str(c): norm_code(pd.Series([c])).iloc[0] for c in nav.columns
                     if re.fullmatch(r"\s*\d{4,7}(\.0+)?\s*", str(c))}
        if not wide_cols:
            print("Cannot find a code column (long format) or numeric code headers (wide format) in nav_history.")
            return res
        n_codes = set(wide_cols.values())
        per_scheme = pd.DataFrame({"records": {v: int(nav[k].notna().sum()) for k, v in wide_cols.items()}})
        res["notes"].append("nav_history is in WIDE format (one column per scheme).")
    print(f"nav_history layout detected: {layout}   |   distinct codes in nav_history: {len(n_codes):,}")

    missing = sorted(m_codes - n_codes, key=lambda x: (len(x), x))
    orphans = sorted(n_codes - m_codes, key=lambda x: (len(x), x))
    res.update(nav_unique=len(n_codes), missing_in_nav=missing, orphan_in_nav=orphans,
               coverage_pct=100 * (len(m_codes) - len(missing)) / max(len(m_codes), 1), layout=layout)

    print(f"\nfund_master codes            : {len(m_codes):,} unique  ({res['master_null']} null, {res['master_dupes']} duplicated)")
    print(f"codes found in nav_history   : {len(m_codes) - len(missing):,}  ({res['coverage_pct']:.2f}% coverage)")
    print(f"master codes MISSING in NAV  : {len(missing):,}  {missing[:20]}{' ...' if len(missing) > 20 else ''}")
    print(f"NAV codes NOT in master      : {len(orphans):,}  {orphans[:20]}{' ...' if len(orphans) > 20 else ''}")

    if per_scheme is not None and not per_scheme.empty:
        in_master = per_scheme.loc[per_scheme.index.isin(m_codes)]
        thin = in_master[in_master["records"] < MIN_NAV_RECORDS]
        res["thin_history"] = thin
        print(f"schemes with < {MIN_NAV_RECORDS} NAV records : {len(thin):,}")
        if "last_date" in in_master:
            newest = in_master["last_date"].max()
            stale = in_master[in_master["last_date"] < newest - pd.Timedelta(days=STALE_DAYS)]
            res.update(stale=stale, nav_min_date=in_master["first_date"].min(), nav_max_date=newest)
            print(f"NAV date coverage            : {in_master['first_date'].min():%d-%b-%Y} -> {newest:%d-%b-%Y}")
            print(f"stale schemes (last NAV > {STALE_DAYS}d behind newest): {len(stale):,}  (closed/merged funds, normally)")
            big_gap = in_master[in_master["max_gap_days"] > 10]
            res["gappy"] = big_gap
            print(f"schemes with a gap > 10 days : {len(big_gap):,}")
        print(f"NAV rows per scheme          : min {int(in_master['records'].min()):,} | "
              f"median {int(in_master['records'].median()):,} | max {int(in_master['records'].max()):,}")
    if "nav_dupe_code_date" in res:
        print(f"duplicate (code, date) rows  : {res['nav_dupe_code_date']:,}")
        print(f"future-dated NAV rows        : {res['nav_future_dates']:,}  (excluded from coverage/gap stats)")
    if "nav_bad_values" in res:
        print(f"null / non-positive NAV rows : {res['nav_bad_values']:,}")

    res["status"] = "PASS" if not missing and res["master_null"] == 0 else "FAIL"
    print(f"\n>>> VALIDATION RESULT: {res['status']}  "
          f"({'every fund_master code exists in nav_history' if res['status'] == 'PASS' else 'see missing/null codes above'})")
    return res


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def write_report(path: Path, inventory: pd.DataFrame, anomalies: pd.DataFrame, explore: dict | None,
                 val: dict | None, m_name: str | None, n_name: str | None) -> None:
    L: list[str] = []
    L += ["# Day 1 - Data Quality Summary", f"_Generated {datetime.now():%Y-%m-%d %H:%M} by `data_ingestion.py`_", ""]

    # ---- key findings (auto-derived)
    L += ["## Key findings", ""]
    L.append(f"- Loaded **{len(inventory)}** datasets ({int(inventory['rows'].sum()):,} rows in total)"
             + ("" if len(inventory) == EXPECTED_DATASETS else f" - **expected {EXPECTED_DATASETS}**."))
    if not anomalies.empty:
        sev = anomalies["severity"].value_counts()
        L.append(f"- Anomalies flagged: **{len(anomalies)}** ({sev.get('HIGH', 0)} high, {sev.get('WARN', 0)} warn, {sev.get('INFO', 0)} info).")
        for _, a in anomalies[anomalies["severity"] == "HIGH"].head(8).iterrows():
            L.append(f"  - HIGH: `{a['dataset']}.{a['column']}` - {a['issue']} {a['detail']}")
    if val and val.get("status") != "SKIPPED":
        L.append(f"- AMFI validation: **{val['status']}** - {val['coverage_pct']:.2f}% of fund_master codes found in nav_history "
                 f"({len(val['missing_in_nav'])} missing, {len(val['orphan_in_nav'])} NAV codes not in master).")
        if val.get("master_dupes") or val.get("master_null"):
            L.append(f"- fund_master code issues: {val['master_null']} null, {val['master_dupes']} duplicated.")
    L.append("")

    L += ["## 1. Dataset inventory", "", md_table(inventory), ""]
    L += ["## 2. Anomalies", "", md_table(anomalies.sort_values("severity", key=lambda s: s.map({"HIGH": 0, "WARN": 1, "INFO": 2}))
                                         if not anomalies.empty else anomalies, max_rows=150), ""]

    if explore:
        L += [f"## 3. Fund master snapshot (`{m_name}`)", ""]
        L.append(f"- Schemes (rows): **{explore['rows']:,}**")
        for role in ROLES:
            if role in explore:
                e = explore[role]
                L.append(f"- Unique **{role.replace('_', ' ')}** (`{e['column']}`): **{e['unique']}**")
                if role in ("risk_grade", "category") and e["unique"] <= 25:
                    L.append("  - " + ", ".join(f"{k} ({v})" for k, v in e["values"].items()))
        if "codes" in explore:
            c = explore["codes"]
            L.append(f"- AMFI codes: {c['unique']:,} unique, numeric range {c['min']} - {c['max']}, "
                     f"{c['null']} null, {c['duplicates']} duplicated, {c['non_numeric']} non-numeric, dtype `{c['dtype']}`")
        L.append("")

    if val and val.get("status") != "SKIPPED":
        L += [f"## 4. AMFI code validation (`{m_name}` vs `{n_name}`)", "",
              f"**Result: {val['status']}**", "",
              f"| Check | Value |", "|---|---|",
              f"| nav_history layout | {val['layout']} |",
              f"| Unique codes in fund_master | {val['master_unique']:,} |",
              f"| Unique codes in nav_history | {val['nav_unique']:,} |",
              f"| fund_master codes missing from nav_history | {len(val['missing_in_nav']):,} |",
              f"| nav_history codes not in fund_master | {len(val['orphan_in_nav']):,} |",
              f"| Coverage | {val['coverage_pct']:.2f}% |"]
        for key, label in [("nav_dupe_code_date", "Duplicate (code, date) rows"), ("nav_future_dates", "Future-dated NAV rows"),
                           ("nav_bad_values", "Null / non-positive NAV rows")]:
            if key in val:
                L.append(f"| {label} | {val[key]:,} |")
        if "thin_history" in val:
            L.append(f"| Schemes with < {MIN_NAV_RECORDS} NAV records | {len(val['thin_history']):,} |")
        if "stale" in val:
            L.append(f"| Stale schemes (last NAV > {STALE_DAYS} days behind newest) | {len(val['stale']):,} |")
            L.append(f"| NAV date coverage | {val['nav_min_date']:%d-%b-%Y} to {val['nav_max_date']:%d-%b-%Y} |")
        if val["missing_in_nav"]:
            L += ["", "Missing codes (first 50): " + ", ".join(val["missing_in_nav"][:50])]
        L.append("")

    L += ["## 5. Day 2 cleaning to-do (derived from the above)", "",
          "- Cast date columns to `datetime`, numeric-as-text columns to numeric.",
          "- Standardise inconsistent labels (case / whitespace) before any group-by.",
          "- Decide treatment for each HIGH-severity item (drop, impute, or investigate with the data provider).",
          "- Resolve any fund_master codes without NAV history and any orphan NAV codes before joining.",
          "- Normalise scheme codes to one dtype (string) in every table.", ""]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L), encoding="utf-8")


# --------------------------------------------------------------------------- #
# Main
# --------------------------------------------------------------------------- #
def main() -> int:
    ap = argparse.ArgumentParser(description="Day 1: load, profile and validate the mutual-fund CSVs")
    ap.add_argument("--raw-dir", type=Path, default=PROJECT_ROOT / "data" / "raw")
    ap.add_argument("--processed-dir", type=Path, default=PROJECT_ROOT / "data" / "processed")
    ap.add_argument("--report-dir", type=Path, default=PROJECT_ROOT / "reports")
    ap.add_argument("--master-file", help="CSV file name of the fund master (auto-detected by default)")
    ap.add_argument("--nav-file", help="CSV file name of the NAV history (auto-detected by default)")
    args = ap.parse_args()

    args.report_dir.mkdir(parents=True, exist_ok=True)
    args.processed_dir.mkdir(parents=True, exist_ok=True)
    log_path = args.report_dir / "day1_ingestion_log.txt"
    with open(log_path, "w", encoding="utf-8") as log:
        real_stdout, sys.stdout = sys.stdout, Tee(sys.stdout, log)
        try:
            datasets = load_all(args.raw_dir)

            all_anoms, inv_rows = [], []
            for name, df in datasets.items():
                a, inv = profile_dataset(name, df)
                all_anoms += a
                inv_rows.append(inv)
            inventory, anomalies = pd.DataFrame(inv_rows), pd.DataFrame(all_anoms)

            m_name = pick_dataset(datasets, ["fund_master", "scheme_master", "master"], args.master_file, "master")
            n_name = pick_dataset(datasets, ["nav_history", "nav_hist", "nav"], args.nav_file, "nav")

            explore = val = None
            if m_name:
                explore = explore_fund_master(datasets[m_name], m_name)
            else:
                print("\n! Could not identify the fund master file - use --master-file.")
            if m_name and n_name:
                val = validate_amfi_codes(datasets[m_name], datasets[n_name], m_name, n_name)
            else:
                print("\n! Could not identify the NAV history file - use --nav-file.")

            inventory.to_csv(args.processed_dir / "day1_dataset_inventory.csv", index=False)
            anomalies.to_csv(args.processed_dir / "day1_anomalies.csv", index=False)
            report_path = args.report_dir / "day1_data_quality_summary.md"
            write_report(report_path, inventory, anomalies, explore, val, m_name, n_name)

            banner("DAY 1 INGESTION COMPLETE")
            print(f"  data-quality summary : {report_path}")
            print(f"  console log          : {log_path}")
            print(f"  inventory / anomalies: {args.processed_dir}")
        finally:
            sys.stdout = real_stdout
    return 0 if (val is None or val.get("status") == "PASS") else 1


if __name__ == "__main__":
    sys.exit(main())
