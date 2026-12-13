"""Day 5 - build dashboard-ready CSVs for Power BI / Tableau.

Reads  : data/raw/*.csv  (the 10 original files)
Writes : data/dashboard/*.csv  (13 files, all with units in column names)
Run    : python scripts/build_dashboard_data.py
"""
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "dashboard"
OUT.mkdir(parents=True, exist_ok=True)
RF, TD = 0.065, 252

def fiscal_year(ts):
    y = ts.year if ts.month >= 4 else ts.year - 1
    return f"FY{y}-{str(y + 1)[-2:]}"

def short_name(s):
    for t in [" - Regular Plan - Growth", " - Direct Plan - Growth", " - Regular - Growth",
              " - Direct - Growth", " Fund"]:
        s = s.replace(t, "")
    return s.strip()

# ---------- dim_fund ----------
fm = pd.read_csv(RAW / "01_fund_master.csv")
for c in fm.select_dtypes(exclude="number"):
    fm[c] = fm[c].astype(str).str.strip()
fm["short_name"] = fm.scheme_name.map(short_name) + " (" + fm.plan.str[0] + ")"
fm["fund_house_short"] = fm.fund_house.str.replace(" Mutual Fund", "").str.replace(" MF", "")
fm.to_csv(OUT / "dim_fund.csv", index=False)

# ---------- NAV + benchmark ----------
nav = pd.read_csv(RAW / "02_nav_history.csv", parse_dates=["date"]).drop_duplicates(["amfi_code", "date"])
nav = nav.sort_values(["amfi_code", "date"])
bm = pd.read_csv(RAW / "10_benchmark_indices.csv", parse_dates=["date"]).drop_duplicates(["date", "index_name"])
bmw = bm.pivot(index="date", columns="index_name", values="close_value").sort_index()

# dim_date
dd = pd.DataFrame({"date": pd.date_range("2022-01-01", "2026-05-31", freq="D")})
dd["year"], dd["quarter"], dd["month_num"] = dd.date.dt.year, dd.date.dt.quarter, dd.date.dt.month
dd["month_name"] = dd.date.dt.strftime("%b"); dd["year_month"] = dd.date.dt.strftime("%Y-%m")
dd["month_start"] = dd.date.dt.to_period("M").dt.start_time
dd["is_weekday"] = (dd.date.dt.dayofweek < 5).astype(int)
dd["fiscal_year"] = dd.date.map(fiscal_year)
dd.to_csv(OUT / "dim_date.csv", index=False, date_format="%Y-%m-%d")

# fact_nav : rebased-to-100 fund line vs Nifty 50 / Nifty 100
nav = nav.merge(bmw[["NIFTY50", "NIFTY100"]].reset_index(), on="date", how="left")
g = nav.groupby("amfi_code")
nav["daily_return_pct"] = g.nav.pct_change() * 100
nav["fund_rebased_100"] = nav.nav / g.nav.transform("first") * 100
nav["nifty50_rebased_100"] = nav.NIFTY50 / g.NIFTY50.transform("first") * 100
nav["nifty100_rebased_100"] = nav.NIFTY100 / g.NIFTY100.transform("first") * 100
nav.drop(columns=["NIFTY50", "NIFTY100"]).round({"nav":4,"daily_return_pct":4,"fund_rebased_100":3,"nifty50_rebased_100":3,"nifty100_rebased_100":3}).to_csv(OUT / "fact_nav.csv", index=False, date_format="%Y-%m-%d")

# ---------- fact_performance (scorecard) ----------
sp = pd.read_csv(RAW / "07_scheme_performance.csv")
rows = []
n100 = bmw["NIFTY100"].pct_change()
for code, h in nav.groupby("amfi_code"):
    h = h.set_index("date"); r = h.nav.pct_change().dropna()
    ex = r - RF / TD
    sharpe = ex.mean() / r.std() * np.sqrt(TD)
    dn = r[r < 0]; sortino = ex.mean() / dn.std() * np.sqrt(TD)
    x = n100.reindex(r.index).dropna(); y = r.reindex(x.index)
    lr = stats.linregress(x, y)
    def cagr(n):
        return ((h.nav.iloc[-1] / h.nav.iloc[-1 - n]) ** (TD / n) - 1) * 100 if len(h) > n else np.nan
    var95 = np.percentile(r, 5)
    rows.append(dict(amfi_code=code, return_1yr_pct=cagr(252), cagr_3yr_pct=cagr(756),
        sharpe_ratio=sharpe, sortino_ratio=sortino, alpha_pct=lr.intercept * TD * 100, beta=lr.slope,
        std_dev_ann_pct=r.std() * np.sqrt(TD) * 100,
        max_drawdown_pct=(h.nav / h.nav.cummax() - 1).min() * 100,
        var95_daily_pct=var95 * 100, cvar95_daily_pct=r[r <= var95].mean() * 100))
perf = pd.DataFrame(rows).merge(fm[["amfi_code", "short_name", "fund_house", "category", "sub_category", "plan",
        "risk_category", "expense_ratio_pct"]], on="amfi_code")
perf = perf.merge(sp[["amfi_code", "return_5yr_pct", "aum_crore", "morningstar_rating"]], on="amfi_code")
# values shipped in 07_scheme_performance.csv (NOT computed from NAV) - kept for comparison only
perf = perf.merge(sp[["amfi_code", "return_3yr_pct", "alpha", "sharpe_ratio"]].rename(columns={
    "return_3yr_pct": "provided_3yr_pct", "alpha": "provided_alpha_pct", "sharpe_ratio": "provided_sharpe"}), on="amfi_code")
pr = lambda s, asc=True: s.rank(pct=True, ascending=asc) * 100
perf["scorecard_0_100"] = (0.30 * pr(perf.cagr_3yr_pct) + 0.25 * pr(perf.sharpe_ratio) + 0.20 * pr(perf.alpha_pct)
    + 0.15 * pr(perf.expense_ratio_pct, False) + 0.10 * pr(perf.max_drawdown_pct)).round(1)
perf["rank_overall"] = perf.scorecard_0_100.rank(ascending=False, method="min").astype(int)
perf["is_liquid_flag"] = (perf.sub_category == "Liquid").astype(int)
perf.round(3).to_csv(OUT / "fact_performance.csv", index=False)

# ---------- fact_transactions (investor attributes denormalised) ----------
tx = pd.read_csv(RAW / "08_investor_transactions.csv")
for c in tx.select_dtypes(exclude="number"):
    tx[c] = tx[c].astype(str).str.strip()
tx["transaction_date"] = pd.to_datetime(tx.transaction_date)
tx["transaction_type"] = tx.transaction_type.str.lower().map(
    {"sip": "SIP", "lumpsum": "Lumpsum", "lump sum": "Lumpsum", "redemption": "Redemption"})
tx = tx[(tx.amount_inr > 0) & tx.transaction_type.notna()].copy()
tx.loc[tx.city == "Gurugram", "state"] = "Haryana"
tx.insert(0, "tx_id", range(1, len(tx) + 1))
tx["month_start"] = tx.transaction_date.dt.to_period("M").dt.start_time
tx["amount_lakh"] = tx.amount_inr / 1e5
tx.rename(columns={"transaction_date": "txn_date"}).to_csv(OUT / "fact_transactions.csv", index=False, date_format="%Y-%m-%d")

# ---------- small facts ----------
aum = pd.read_csv(RAW / "03_aum_by_fund_house.csv", parse_dates=["date"]).rename(columns={"date": "aum_date"})
aum["year"] = aum.aum_date.dt.year
aum.to_csv(OUT / "fact_aum.csv", index=False, date_format="%Y-%m-%d")

sip = pd.read_csv(RAW / "04_monthly_sip_inflows.csv")
sip["month_start"] = pd.to_datetime(sip.month + "-01")
sip["year"] = sip.month_start.dt.year
me = bmw["NIFTY50"].groupby(bmw.index.to_period("M")).last()            # month-end close
sip["nifty50_month_end"] = sip.month_start.dt.to_period("M").map(me).round(2)
sip.to_csv(OUT / "fact_sip_market.csv", index=False, date_format="%Y-%m-%d")

cat = pd.read_csv(RAW / "05_category_inflows.csv")
cat["month_start"] = pd.to_datetime(cat.month + "-01")
cat["fiscal_year"] = cat.month_start.map(fiscal_year)
cat.to_csv(OUT / "fact_category_inflow.csv", index=False, date_format="%Y-%m-%d")

fol = pd.read_csv(RAW / "06_industry_folio_count.csv")
fol["month_start"] = pd.to_datetime(fol.month + "-01")
fol.to_csv(OUT / "fact_folio.csv", index=False, date_format="%Y-%m-%d")

hold = pd.read_csv(RAW / "09_portfolio_holdings.csv").drop_duplicates(["amfi_code", "stock_symbol"])
hold.to_csv(OUT / "fact_portfolio.csv", index=False)
hhi = hold.assign(w=hold.weight_pct ** 2).groupby("amfi_code").w.sum().rename("hhi_stock").reset_index()
hhi.to_csv(OUT / "fact_hhi.csv", index=False)

bm_long = bm.sort_values(["index_name", "date"]).copy()
bm_long["daily_return_pct"] = bm_long.groupby("index_name").close_value.pct_change() * 100
bm_long.to_csv(OUT / "fact_benchmark.csv", index=False, date_format="%Y-%m-%d")

for f in sorted(OUT.glob("*.csv")):
    print(f"{f.name:28}{len(pd.read_csv(f)):>8} rows")
