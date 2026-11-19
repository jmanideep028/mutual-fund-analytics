#!/usr/bin/env python3
"""
live_nav_fetch.py  -  Day 1, Tasks 3 & 4
=========================================
Fetch full NAV history from the free mfapi.in API, parse the JSON and save raw CSVs.

    Task 3 : HDFC Top 100 (Direct)  -> 125497
    Task 4 : SBI Bluechip 119551, ICICI Bluechip 120503, Nippon Large Cap 118632,
             Axis Bluechip 119092, Kotak Bluechip 120841

Usage
-----
    python live_nav_fetch.py                         # fetch all 6 schemes
    python live_nav_fetch.py --codes 125497          # Task 3 only
    python live_nav_fetch.py --search "hdfc large cap direct"   # look up a code
    python live_nav_fetch.py --out-dir data/raw --delay 1.0

Outputs (all under data/raw/)
-----------------------------
    live_nav_<code>.csv        one file per scheme  (scheme_code, scheme_name, date, nav)
    live_nav_all.csv           all schemes stacked together
    live_nav_meta.csv          one row per scheme: fund house, category, ISINs, rows, date range
    api_json/<code>.json       the untouched API response (for reproducibility)

mfapi.in response shape
-----------------------
    {"meta": {"fund_house": ..., "scheme_type": ..., "scheme_category": ...,
              "scheme_code": ..., "scheme_name": ..., "isin_growth": ...},
     "data": [{"date": "dd-mm-yyyy", "nav": "123.45678"}, ...],   # newest first
     "status": "SUCCESS"}
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.mfapi.in/mf"
PROJECT_ROOT = Path(__file__).resolve().parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "raw"

# code -> label and the keywords we expect in the name the API returns.
# `house` must appear in the fund-house/scheme name; `types` is "any of" (AMCs have been
# renaming "Bluechip"/"Top 100" funds to "Large Cap", so we accept either).
LARGE_CAP_WORDS = ("bluechip", "blue chip", "top 100", "large cap", "largecap")
SCHEMES: dict[str, dict] = {
    "125497": {"label": "HDFC Top 100 (Direct)", "house": "hdfc"},
    "119551": {"label": "SBI Bluechip", "house": "sbi"},
    "120503": {"label": "ICICI Bluechip", "house": "icici"},
    "118632": {"label": "Nippon Large Cap", "house": "nippon"},
    "119092": {"label": "Axis Bluechip", "house": "axis"},
    "120841": {"label": "Kotak Bluechip", "house": "kotak"},
}


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def build_session() -> requests.Session:
    """Session with automatic retry / back-off on 429 and 5xx."""
    session = requests.Session()
    retry = Retry(
        total=4,
        backoff_factor=1.5,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"User-Agent": "mf-analytics-capstone/1.0"})
    return session


def fetch_scheme(session: requests.Session, code: str, timeout: int = 30) -> dict:
    """GET https://api.mfapi.in/mf/<code> and return the decoded JSON payload."""
    url = f"{BASE_URL}/{code}"
    resp = session.get(url, timeout=timeout)
    resp.raise_for_status()
    payload = resp.json()
    if not isinstance(payload, dict) or not payload.get("data"):
        raise ValueError(f"API returned no NAV data for scheme {code} (status={payload.get('status') if isinstance(payload, dict) else '?'})")
    return payload


def search_schemes(session: requests.Session, query: str, timeout: int = 30) -> pd.DataFrame:
    """Search scheme names -> DataFrame(schemeCode, schemeName). Handy for verifying codes."""
    resp = session.get(f"{BASE_URL}/search", params={"q": query}, timeout=timeout)
    resp.raise_for_status()
    return pd.DataFrame(resp.json())


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #
def parse_payload(payload: dict, code: str) -> tuple[dict, pd.DataFrame]:
    """Turn the JSON payload into (meta dict, tidy NAV DataFrame sorted oldest -> newest)."""
    meta = dict(payload.get("meta") or {})
    meta["scheme_code"] = str(meta.get("scheme_code", code))

    df = pd.DataFrame(payload["data"])
    missing = {"date", "nav"} - set(df.columns)
    if missing:
        raise ValueError(f"Unexpected response shape for {code}: missing columns {missing}")

    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y", errors="coerce")
    df["nav"] = pd.to_numeric(df["nav"], errors="coerce")

    bad = df["date"].isna() | df["nav"].isna()
    if bad.any():
        print(f"    ! {code}: dropping {int(bad.sum())} row(s) with unparseable date/NAV")
        df = df[~bad]

    n_dupes = int(df.duplicated("date").sum())
    if n_dupes:
        print(f"    ! {code}: {n_dupes} duplicate date(s) - keeping last")
        df = df.drop_duplicates("date", keep="last")

    df = df.sort_values("date").reset_index(drop=True)
    df.insert(0, "scheme_name", meta.get("scheme_name", ""))
    df.insert(0, "scheme_code", meta["scheme_code"])
    return meta, df


def identity_warnings(code: str, meta: dict) -> list[str]:
    """Compare what the API says the scheme is with what we think it is."""
    expected = SCHEMES.get(code)
    if not expected:
        return []
    name = str(meta.get("scheme_name", "")).lower()
    house = str(meta.get("fund_house", "")).lower()
    warnings = []
    if expected["house"] not in f"{house} {name}":
        warnings.append(f"fund house '{meta.get('fund_house')}' does not look like {expected['house'].upper()}")
    if not any(w in name for w in LARGE_CAP_WORDS):
        warnings.append(f"scheme name '{meta.get('scheme_name')}' does not look like a large-cap/bluechip fund")
    return warnings


def plan_type(name: str) -> str:
    n = name.lower()
    plan = "Direct" if "direct" in n else "Regular" if "regular" in n else "Unknown plan"
    option = "Growth" if "growth" in n else "IDCW/Dividend" if ("idcw" in n or "dividend" in n) else "Unknown option"
    return f"{plan} / {option}"


# --------------------------------------------------------------------------- #
# Save
# --------------------------------------------------------------------------- #
def save_scheme(code: str, payload: dict, df: pd.DataFrame, out_dir: Path) -> Path:
    (out_dir / "api_json").mkdir(parents=True, exist_ok=True)
    (out_dir / "api_json" / f"{code}.json").write_text(json.dumps(payload), encoding="utf-8")
    csv_path = out_dir / f"live_nav_{code}.csv"
    df.to_csv(csv_path, index=False)
    return csv_path


def run(codes: list[str], out_dir: Path, delay: float) -> int:
    out_dir.mkdir(parents=True, exist_ok=True)
    session = build_session()
    frames, meta_rows, failures = [], [], []

    print(f"Fetching {len(codes)} scheme(s) from {BASE_URL}  ->  {out_dir}\n")
    for i, code in enumerate(codes):
        label = SCHEMES.get(code, {}).get("label", "(custom code)")
        print(f"[{i + 1}/{len(codes)}] {code}  expected: {label}")
        try:
            payload = fetch_scheme(session, code)
            meta, df = parse_payload(payload, code)
            path = save_scheme(code, payload, df, out_dir)
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"    FAILED: {exc}\n")
            failures.append(code)
            continue

        name = meta.get("scheme_name", "")
        print(f"    API name : {name}")
        print(f"    plan     : {plan_type(name)}   |  category: {meta.get('scheme_category')}")
        print(f"    rows     : {len(df):,}   {df['date'].min():%d-%b-%Y} -> {df['date'].max():%d-%b-%Y}")
        print(f"    latest   : NAV {df['nav'].iloc[-1]:.4f} on {df['date'].iloc[-1]:%d-%b-%Y}")
        print(f"    saved    : {path.relative_to(PROJECT_ROOT) if path.is_relative_to(PROJECT_ROOT) else path}")
        for w in identity_warnings(code, meta):
            print(f"    WARNING  : {w}  -> verify the code with --search")
        print()

        frames.append(df)
        meta_rows.append(
            {
                "scheme_code": meta["scheme_code"],
                "expected_label": label,
                "scheme_name": name,
                "fund_house": meta.get("fund_house"),
                "scheme_type": meta.get("scheme_type"),
                "scheme_category": meta.get("scheme_category"),
                "isin_growth": meta.get("isin_growth"),
                "isin_div_reinvestment": meta.get("isin_div_reinvestment"),
                "plan_option": plan_type(name),
                "rows": len(df),
                "first_date": df["date"].min().date(),
                "last_date": df["date"].max().date(),
                "latest_nav": df["nav"].iloc[-1],
                "identity_warnings": "; ".join(identity_warnings(code, meta)),
            }
        )
        if i < len(codes) - 1:
            time.sleep(delay)  # be polite to a free API

    if frames:
        pd.concat(frames, ignore_index=True).to_csv(out_dir / "live_nav_all.csv", index=False)
        pd.DataFrame(meta_rows).to_csv(out_dir / "live_nav_meta.csv", index=False)
        print(f"Combined file : {out_dir / 'live_nav_all.csv'}")
        print(f"Metadata file : {out_dir / 'live_nav_meta.csv'}")

    print(f"\nDone: {len(frames)} succeeded, {len(failures)} failed" + (f" ({', '.join(failures)})" if failures else ""))
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Fetch NAV history from mfapi.in")
    ap.add_argument("--codes", nargs="+", help="AMFI scheme codes (default: the 6 capstone schemes)")
    ap.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    ap.add_argument("--delay", type=float, default=1.0, help="seconds between requests (default 1.0)")
    ap.add_argument("--search", metavar="TEXT", help="search scheme names instead of fetching NAV")
    args = ap.parse_args()

    if args.search:
        try:
            res = search_schemes(build_session(), args.search)
        except requests.RequestException as exc:
            print(f"Search failed: {exc}")
            return 1
        print(res.head(40).to_string(index=False) if not res.empty else "No matches.")
        return 0

    return run([str(c) for c in (args.codes or SCHEMES)], args.out_dir, args.delay)


if __name__ == "__main__":
    sys.exit(main())
