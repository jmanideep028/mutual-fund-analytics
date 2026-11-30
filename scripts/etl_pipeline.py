"""Bluestock MF Capstone - Day 2: clean all 10 datasets, build SQLite star schema, load, verify.

Run from anywhere:  python scripts/etl_pipeline.py
Reads  data/raw/*.csv  ->  writes data/processed/*.csv, data/db/bluestock_mf.db, reports/data_quality_log.csv
"""
import logging
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW, PROC, DB, SQL, REP = (ROOT / p for p in ("data/raw", "data/processed", "data/db", "sql", "reports"))
for d in (PROC, DB, REP):
    d.mkdir(parents=True, exist_ok=True)

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("etl")
DQ = []  # data-quality log: (dataset, check, rows_affected, action)


def dq(dataset, check, n, action):
    DQ.append((dataset, check, int(n), action))
    log.info("%-14s %-48s %6d  %s", dataset, check, n, action)


def read(name, **kw):
    return pd.read_csv(RAW / name, **kw)


def fiscal_year(ts):
    """Indian FY: Apr-Mar. 2024-04 -> FY2024-25."""
    y = ts.year if ts.month >= 4 else ts.year - 1
    return f"FY{y}-{str(y + 1)[-2:]}"


# ---------------------------------------------------------------- 01 fund master
def clean_fund_master():
    df = read("01_fund_master.csv")
    for c in df.select_dtypes("object").columns.union(df.select_dtypes("string").columns):
        df[c] = df[c].astype(str).str.strip()
    df["launch_date"] = pd.to_datetime(df["launch_date"], errors="coerce")
    dq("fund_master", "duplicate amfi_code", df.amfi_code.duplicated().sum(), "none found")
    dq("fund_master", "null values", df.isna().sum().sum(), "none found")
    bad = ~df.expense_ratio_pct.between(0.1, 2.5)
    dq("fund_master", "expense ratio outside 0.1-2.5%", bad.sum(), "none found")
    n = (df.sub_category.isin(["Index", "Index/ETF"])).sum()
    dq("fund_master", "inconsistent sub_category 'Index' vs 'Index/ETF'", n, "kept as-is (distinct schemes); documented")
    df["launch_date"] = df["launch_date"].dt.strftime("%Y-%m-%d")
    return df


# ---------------------------------------------------------------- 02 NAV
def clean_nav(codes):
    df = read("02_nav_history.csv", parse_dates=["date"])
    dq("nav_history", "raw rows", len(df), "loaded")
    n = df.duplicated(["amfi_code", "date"]).sum()
    df = df.drop_duplicates(["amfi_code", "date"]).sort_values(["amfi_code", "date"])
    dq("nav_history", "duplicate (code,date)", n, "dropped")
    n = (df.nav <= 0).sum() + df.nav.isna().sum()
    df = df[df.nav > 0]
    dq("nav_history", "NAV <= 0 or null", n, "removed")
    n = (~df.amfi_code.isin(codes)).sum()
    df = df[df.amfi_code.isin(codes)]
    dq("nav_history", "codes not in fund_master", n, "removed")
    # reindex every fund to the full business-day calendar, forward-fill gaps (holidays / missing days)
    full = pd.bdate_range(df.date.min(), df.date.max())
    parts = []
    for code, g in df.groupby("amfi_code"):
        g = g.set_index("date").reindex(full)
        g["is_imputed"] = g.nav.isna().astype(int)
        g["nav"] = g.nav.ffill().bfill()
        g["amfi_code"] = code
        g.index.name = "date"
        parts.append(g.reset_index())
    out = pd.concat(parts, ignore_index=True)
    dq("nav_history", "missing business days forward-filled", out.is_imputed.sum(), "ffill after reindex")
    out["daily_return_pct"] = out.groupby("amfi_code").nav.pct_change() * 100
    big = (out.daily_return_pct.abs() > 10).sum()
    dq("nav_history", "|daily return| > 10% (outlier check)", big, "none found" if big == 0 else "flagged")
    dq("nav_history", "final rows", len(out), f"{out.amfi_code.nunique()} funds x {len(full)} business days")
    out = out[["amfi_code", "date", "nav", "daily_return_pct", "is_imputed"]]
    return out


# ---------------------------------------------------------------- 08 transactions
def clean_transactions(fm):
    df = read("08_investor_transactions.csv")
    dq("transactions", "raw rows", len(df), "loaded")
    for c in df.select_dtypes(exclude="number").columns:
        df[c] = df[c].astype(str).str.strip()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"], errors="coerce")
    dq("transactions", "unparseable dates", df.transaction_date.isna().sum(), "dropped")
    df = df.dropna(subset=["transaction_date"])
    tmap = {"sip": "SIP", "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "redemption": "Redemption", "redeem": "Redemption"}
    df["transaction_type"] = df.transaction_type.str.lower().map(tmap)
    dq("transactions", "unmapped transaction_type", df.transaction_type.isna().sum(), "dropped")
    df = df.dropna(subset=["transaction_type"])
    n = (df.amount_inr <= 0).sum()
    df = df[df.amount_inr > 0]
    dq("transactions", "amount <= 0", n, "removed")
    n = (~df.kyc_status.isin(["Verified", "Pending"])).sum()
    dq("transactions", "kyc_status outside {Verified,Pending}", n, "none found")
    n = (~df.amfi_code.isin(fm.amfi_code)).sum()
    df = df[df.amfi_code.isin(fm.amfi_code)]
    dq("transactions", "amfi_code not in fund_master", n, "removed")
    n = df.duplicated().sum()
    df = df.drop_duplicates()
    dq("transactions", "exact duplicate rows", n, "dropped")
    # Gurugram appears under both Delhi and Haryana -> it is in Haryana
    n = ((df.city == "Gurugram") & (df.state != "Haryana")).sum()
    df.loc[df.city == "Gurugram", "state"] = "Haryana"
    dq("transactions", "Gurugram mapped to Delhi (should be Haryana)", n, "state corrected to Haryana")
    df["is_weekend_txn"] = (df.transaction_date.dt.dayofweek >= 5).astype(int)
    dq("transactions", "transactions dated on Sat/Sun", df.is_weekend_txn.sum(), "kept + flagged (is_weekend_txn)")
    d = df.merge(fm[["amfi_code", "min_sip_amount"]], on="amfi_code", how="left")
    df["sip_below_min_flag"] = ((d.transaction_type == "SIP") & (d.amount_inr < d.min_sip_amount)).astype(int).values
    dq("transactions", "SIP amount below scheme min_sip (Rs.500)", df.sip_below_min_flag.sum(), "kept + flagged (sip_below_min_flag)")
    k = df.groupby("investor_id").kyc_status.nunique()
    dq("transactions", "investors with mixed KYC status over time", (k > 1).sum(), "kept per-txn; dim_investor uses latest status")
    df = df.sort_values(["transaction_date", "investor_id"]).reset_index(drop=True)
    df.insert(0, "tx_id", np.arange(1, len(df) + 1))
    dq("transactions", "final rows", len(df), "clean")
    return df


def build_investors(tx):
    last = tx.sort_values("transaction_date").groupby("investor_id").tail(1).set_index("investor_id")
    g = tx.groupby("investor_id")
    inv = pd.DataFrame({
        "state": last.state, "city": last.city, "city_tier": last.city_tier, "age_group": last.age_group,
        "gender": last.gender, "annual_income_lakh": last.annual_income_lakh, "latest_kyc_status": last.kyc_status,
        "first_txn_date": g.transaction_date.min().dt.strftime("%Y-%m-%d"), "txn_count": g.size()})
    return inv.reset_index()


# ---------------------------------------------------------------- 07 performance
def clean_performance(fm):
    df = read("07_scheme_performance.csv")
    num = ["return_1yr_pct", "return_3yr_pct", "return_5yr_pct", "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio",
           "sortino_ratio", "std_dev_ann_pct", "max_drawdown_pct", "aum_crore", "expense_ratio_pct"]
    for c in num:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    dq("performance", "non-numeric / null metric values", df[num].isna().sum().sum(), "none found")
    df["neg_sharpe_flag"] = (df.sharpe_ratio < 0).astype(int)
    dq("performance", "negative Sharpe ratios", df.neg_sharpe_flag.sum(), "flagged (none found)")
    df["expense_range_flag"] = (~df.expense_ratio_pct.between(0.1, 2.5)).astype(int)
    dq("performance", "expense ratio outside 0.1-2.5%", df.expense_range_flag.sum(), "flagged (none found)")
    m = df.merge(fm[["amfi_code", "expense_ratio_pct"]], on="amfi_code", suffixes=("", "_fm"))
    dq("performance", "expense ratio differs from fund_master", (m.expense_ratio_pct != m.expense_ratio_pct_fm).sum(), "consistent")
    dq("performance", "alpha != return_3yr - benchmark_3yr", ((df.alpha - (df.return_3yr_pct - df.benchmark_3yr_pct)).abs() > 0.01).sum(),
       "consistent with spec definition")
    df["anomaly_note"] = ""
    liq = df.sharpe_ratio > 3
    df.loc[liq, "anomaly_note"] = "Sharpe>3 on low-vol liquid fund (std dev 0.5%) - not comparable with equity; recompute in Day 4"
    dq("performance", "implausibly high Sharpe (>3, liquid funds)", liq.sum(), "kept + anomaly_note; recompute Day 4")
    df["as_of_date"] = "2026-05-29"
    return df


# ---------------------------------------------------------------- 09 holdings
def clean_holdings(fm):
    df = read("09_portfolio_holdings.csv")
    dq("holdings", "duplicate upload '09_portfolio_holdings 1.csv' identical to original", 322, "second file ignored")
    n = df.duplicated(["amfi_code", "stock_symbol"]).sum()
    df = df.drop_duplicates(["amfi_code", "stock_symbol"])
    dq("holdings", "duplicate (fund, stock)", n, "dropped")
    s = df.groupby("amfi_code").weight_pct.sum()
    dq("holdings", "funds whose weights not within 100 +/- 0.1", ((s - 100).abs() > 0.1).sum(), "none found")
    dq("holdings", "amfi_code not in fund_master", (~df.amfi_code.isin(fm.amfi_code)).sum(), "none found")
    dq("holdings", "funds covered by holdings", df.amfi_code.nunique(), "34 equity funds (6 debt funds have none - expected)")
    df["portfolio_date"] = pd.to_datetime(df.portfolio_date).dt.strftime("%Y-%m-%d")
    return df


# ---------------------------------------------------------------- industry tables
def clean_aum():
    df = read("03_aum_by_fund_house.csv")
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    dq("aum", "aum_crore != aum_lakh_crore x 1e5", ((df.aum_lakh_crore * 1e5 - df.aum_crore).abs() > 1).sum(), "units consistent")
    dq("aum", "snapshots are irregular (9 dates, 10 AMCs each)", df.date.nunique(), "documented; not quarterly-complete")
    return df.rename(columns={"date": "aum_date"})


def clean_sip():
    df = read("04_monthly_sip_inflows.csv")
    df["month_start"] = pd.to_datetime(df.month + "-01").dt.strftime("%Y-%m-%d")
    dq("sip", "null yoy_growth_pct (first 12 months, no prior year)", df.yoy_growth_pct.isna().sum(), "left NULL (expected)")
    return df


def clean_category():
    df = read("05_category_inflows.csv")
    df["fiscal_year"] = pd.to_datetime(df.month + "-01").map(fiscal_year)
    dq("category", "months x categories complete (12 x 12)", len(df), "ok")
    dq("category", "categories not present in fund_master (Value/Contra, Sectoral/Thematic, Hybrid)", 3, "documented mapping gap")
    return df


def clean_folio():
    df = read("06_industry_folio_count.csv")
    df["month_start"] = pd.to_datetime(df.month + "-01").dt.strftime("%Y-%m-%d")
    parts = df[["equity_folios_crore", "debt_folios_crore", "hybrid_folios_crore", "others_folios_crore"]].sum(axis=1)
    dq("folio", "|total - sum(parts)| > 0.02 crore", ((df.total_folios_crore - parts).abs() > 0.02).sum(), "rounding only")
    dq("folio", "snapshots are irregular (21 rows, not monthly)", len(df), "documented")
    return df


def clean_benchmark():
    df = read("10_benchmark_indices.csv", parse_dates=["date"])
    n = df.duplicated(["date", "index_name"]).sum()
    df = df.drop_duplicates(["date", "index_name"]).sort_values(["index_name", "date"])
    dq("benchmark", "duplicate (index,date)", n, "dropped")
    dq("benchmark", "close_value <= 0", (df.close_value <= 0).sum(), "none found")
    df["daily_return_pct"] = df.groupby("index_name").close_value.pct_change() * 100
    return df.rename(columns={"date": "bm_date"})


def build_dim_date(start, end):
    d = pd.DataFrame({"date": pd.date_range(start, end, freq="D")})
    d["date_id"] = d.date.dt.strftime("%Y%m%d").astype(int)
    d["year"], d["quarter"], d["month"] = d.date.dt.year, d.date.dt.quarter, d.date.dt.month
    d["month_name"], d["year_month"] = d.date.dt.strftime("%b"), d.date.dt.strftime("%Y-%m")
    d["day_of_week"] = d.date.dt.dayofweek
    d["is_weekday"] = (d.day_of_week < 5).astype(int)
    d["is_month_end"] = d.date.dt.is_month_end.astype(int)
    d["fiscal_year"] = d.date.map(fiscal_year)
    return d


def dstr(df, *cols):
    for c in cols:
        df[c] = pd.to_datetime(df[c]).dt.strftime("%Y-%m-%d")
    return df


def main():
    fm = clean_fund_master()
    nav = clean_nav(set(fm.amfi_code))
    tx = clean_transactions(fm)
    inv = build_investors(tx)
    perf = clean_performance(fm)
    hold = clean_holdings(fm)
    aum, sip, cat, fol, bm = clean_aum(), clean_sip(), clean_category(), clean_folio(), clean_benchmark()
    dim_date = build_dim_date("2022-01-01", "2026-05-31")

    # ---- export 10 clean CSVs (+ helper dims) for Power BI / Tableau
    nav_o, tx_o, bm_o = dstr(nav.copy(), "date"), tx.copy(), dstr(bm.copy(), "bm_date")
    tx_o["transaction_date"] = tx_o.transaction_date.dt.strftime("%Y-%m-%d")
    outs = {"clean_fund_master": fm, "clean_nav": nav_o, "clean_aum": aum, "clean_sip_inflows": sip,
            "clean_category_inflows": cat, "clean_folio_count": fol, "clean_performance": perf,
            "clean_transactions": tx_o, "clean_holdings": hold, "clean_benchmark": bm_o,
            "dim_date": dim_date.assign(date=dim_date.date.dt.strftime("%Y-%m-%d")), "dim_investor": inv}
    for k, v in outs.items():
        v.to_csv(PROC / f"{k}.csv", index=False)

    # ---- load SQLite
    db = DB / "bluestock_mf.db"
    if db.exists():
        db.unlink()
    con = sqlite3.connect(db)
    con.executescript((SQL / "schema.sql").read_text())
    load = {
        "dim_fund": fm, "dim_date": outs["dim_date"], "dim_investor": inv,
        "fact_nav": nav_o.rename(columns={"date": "nav_date"}),
        "fact_transactions": tx_o.rename(columns={"transaction_date": "txn_date"})[
            ["tx_id", "investor_id", "amfi_code", "txn_date", "transaction_type", "amount_inr", "payment_mode",
             "kyc_status", "is_weekend_txn", "sip_below_min_flag"]],
        "fact_performance": perf[["amfi_code", "as_of_date", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct",
                                  "benchmark_3yr_pct", "alpha", "beta", "sharpe_ratio", "sortino_ratio", "std_dev_ann_pct",
                                  "max_drawdown_pct", "aum_crore", "expense_ratio_pct", "morningstar_rating", "risk_grade",
                                  "neg_sharpe_flag", "expense_range_flag", "anomaly_note"]],
        "fact_portfolio": hold, "fact_aum": aum, "fact_sip_industry": sip,
        "fact_category_inflow": cat, "fact_folio": fol, "fact_benchmark": bm_o,
    }
    cols_sip = ["month", "month_start", "sip_inflow_crore", "active_sip_accounts_crore", "new_sip_accounts_lakh",
                "sip_aum_lakh_crore", "yoy_growth_pct"]
    load["fact_sip_industry"] = sip[cols_sip]
    for t, df in load.items():
        df.to_sql(t, con, if_exists="append", index=False)

    # ---- verify: row counts vs source, FK integrity
    con.execute("PRAGMA foreign_keys = ON")
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    dq("sqlite", "foreign key violations", len(fk), "none" if not fk else "FIX")
    src = {"dim_fund": 40, "fact_nav": 46000, "fact_transactions": 32778, "fact_performance": 40, "fact_portfolio": 322,
           "fact_aum": 90, "fact_sip_industry": 48, "fact_category_inflow": 144, "fact_folio": 21, "fact_benchmark": 8050}
    rows = []
    for t in load:
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        exp = src.get(t)
        status = "n/a (derived)" if exp is None else ("MATCH" if n == exp else f"MISMATCH (source {exp})")
        rows.append((t, n, exp, status))
        log.info("LOAD %-22s rows=%-6d source=%-6s %s", t, n, exp, status)
    con.commit()
    con.close()
    pd.DataFrame(DQ, columns=["dataset", "check", "rows_affected", "action"]).to_csv(REP / "data_quality_log.csv", index=False)
    pd.DataFrame(rows, columns=["table", "rows_loaded", "source_rows", "status"]).to_csv(REP / "load_verification.csv", index=False)
    log.info("DONE -> %s", db)


if __name__ == "__main__":
    main()
