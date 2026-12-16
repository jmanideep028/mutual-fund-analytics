"""Day 4 - Fund Performance Analytics. Run from project root:  python scripts/compute_metrics.py
Reads data/processed/clean_*.csv, writes metric CSVs + charts."""
import matplotlib
matplotlib.use("Agg")   # no pop-up windows when run as a script
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt, seaborn as sns
from scipy import stats

pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
sns.set_theme(style="whitegrid")

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
PROC = ROOT / "data" / "processed"
CHARTS = ROOT / "reports" / "charts"
for p in (PROC, CHARTS): p.mkdir(parents=True, exist_ok=True)

TD   = 252          # trading days per year
RF   = 0.065        # risk-free rate (RBI repo-rate proxy), annual
RF_D = RF / TD      # daily risk-free rate
HORIZON = {"1y": 252, "3y": 756, "5y": 1260}   # trading days, NOT calendar days

fm  = pd.read_csv(PROC / "clean_fund_master.csv")
nav = pd.read_csv(PROC / "clean_nav.csv", parse_dates=["date"]).sort_values(["amfi_code", "date"])
bm  = pd.read_csv(PROC / "clean_benchmark.csv")
bm  = bm.rename(columns={"bm_date": "date"}); bm["date"] = pd.to_datetime(bm["date"])

# Wide tables: one column per fund / index, one row per business day
px  = nav.pivot(index="date", columns="amfi_code", values="nav")
bpx = bm.pivot(index="date", columns="index_name", values="close_value")

assert px.index.equals(bpx.index), "NAV and benchmark dates do not line up"
assert px.notna().all().all() and (px > 0).all().all()
name  = fm.set_index("amfi_code")["scheme_name"]
short = name.str.replace(r" - (Regular|Direct).*| Fund.*", "", regex=True)   # short labels for charts

print("NAV rows       :", px.shape, "(business days x funds)")
print("Date range     :", px.index.min().date(), "->", px.index.max().date())
print("Benchmarks     :", list(bpx.columns))

ret  = px.pct_change().dropna()        # 1,149 rows x 40 funds (first day has no return)
bret = bpx.pct_change().dropna()
n_days = len(ret)

summary = pd.DataFrame({
    "n_return_days":   ret.count(),
    "mean_daily_pct":  ret.mean() * 100,
    "std_daily_pct":   ret.std() * 100,
    "min_daily_pct":   ret.min() * 100,
    "max_daily_pct":   ret.max() * 100,
    "skew":            ret.skew(),
    "excess_kurtosis": ret.kurt(),
    # annualised return = (product of (1+r)) ^ (252/n) - 1
    "annualised_return_pct": ((1 + ret).prod() ** (TD / n_days) - 1) * 100,
    "annualised_vol_pct":    ret.std() * np.sqrt(TD) * 100,
})
summary.insert(0, "scheme_name", name)
summary.index.name = "amfi_code"

# --- validation ---
print("Return days per fund      :", n_days)
print("Any NaN / inf             :", bool(ret.isna().any().any() or np.isinf(ret).any().any()))
print("Largest |daily return|    : %.2f %%  (fund %s)" % (ret.abs().max().max() * 100, ret.abs().max().idxmax()))
print("Days with |return| > 10 %  :", int((ret.abs() > 0.10).sum().sum()))
summary.round(3).to_csv(PROC / "returns_computed.csv")
ret.to_csv(PROC / "daily_returns.csv")                       # needed again on Day 6 (VaR, rolling Sharpe)
summary.sort_values("annualised_return_pct", ascending=False).round(2).head(8)

fig, ax = plt.subplots(1, 2, figsize=(14, 4.5))
eq = fm.loc[fm.category == "Equity", "amfi_code"]; dbt = fm.loc[fm.category == "Debt", "amfi_code"]
ax[0].hist(ret[eq].values.ravel() * 100, bins=120, alpha=.75, label="Equity funds", color="#1f6feb")
ax[0].hist(ret[dbt].values.ravel() * 100, bins=120, alpha=.75, label="Debt funds", color="#10b981")
ax[0].set_yscale("log"); ax[0].set_xlabel("Daily return (%)"); ax[0].set_title("Daily return distribution (log count)"); ax[0].legend()
order = summary.sort_values("std_daily_pct").index
ax[1].boxplot([ret[c] * 100 for c in order], vert=False, showfliers=False)
ax[1].set_yticks([]); ax[1].set_xlabel("Daily return (%)"); ax[1].set_title("Spread per fund (40 funds, sorted by volatility)")
plt.tight_layout(); plt.savefig(CHARTS / "01_return_distribution.png", dpi=150); plt.close()

def cagr(series, n):
    """CAGR over the last n trading days; NaN if history is shorter than n."""
    if len(series) <= n: return np.nan
    return ((series.iloc[-1] / series.iloc[-1 - n]) ** (TD / n) - 1) * 100

rows = []
for c in px.columns:
    s = px[c]
    rows.append({"amfi_code": c, "scheme_name": name[c],
                 "cagr_1y_pct": cagr(s, HORIZON["1y"]), "cagr_3y_pct": cagr(s, HORIZON["3y"]),
                 "cagr_5y_pct": cagr(s, HORIZON["5y"]),
                 "cagr_since_start_pct": cagr(s, len(s) - 1)})
cagr_df = pd.DataFrame(rows).merge(fm[["amfi_code", "sub_category", "plan"]], on="amfi_code")

# cross-check with the provided 07_scheme_performance.csv (it was simulated separately, so small gaps are expected)
prov = pd.read_csv(ROOT / "data" / "raw" / "07_scheme_performance.csv")[["amfi_code", "return_1yr_pct", "return_3yr_pct", "return_5yr_pct"]]
cagr_df = cagr_df.merge(prov, on="amfi_code").rename(columns={"return_1yr_pct": "provided_1y_pct", "return_3yr_pct": "provided_3y_pct", "return_5yr_pct": "provided_5y_pct"})
cagr_df.round(2).to_csv(PROC / "cagr_report.csv", index=False)
print("5Y CAGR available for", int(cagr_df.cagr_5y_pct.notna().sum()), "funds (expected 0)")
cagr_df.sort_values("cagr_3y_pct", ascending=False).round(2).head(10)

excess = ret - RF_D                                   # daily excess return over risk-free
sharpe = excess.mean() / ret.std() * np.sqrt(TD)
sharpe_df = pd.DataFrame({"scheme_name": name, "sharpe_ratio": sharpe}).rename_axis("amfi_code")
sharpe_df["sharpe_rank"] = sharpe_df.sharpe_ratio.rank(ascending=False, method="min").astype(int)
sharpe_df = sharpe_df.sort_values("sharpe_rank")
sharpe_df.round(3).to_csv(PROC / "sharpe_values.csv")
sharpe_df.round(2)

down_std = ret.where(ret < 0).std()                   # NaN rows are ignored -> std of negative days only
sortino  = excess.mean() / down_std * np.sqrt(TD)
sortino_df = pd.DataFrame({"scheme_name": name, "sortino_ratio": sortino,
                           "n_negative_days": (ret < 0).sum(),
                           "downside_std_ann_pct": down_std * np.sqrt(TD) * 100}).rename_axis("amfi_code")
sortino_df["sortino_rank"] = sortino_df.sortino_ratio.rank(ascending=False, method="min").astype(int)
sortino_df = sortino_df.sort_values("sortino_rank")
sortino_df.round(3).to_csv(PROC / "sortino_values.csv")
print("Funds with Sortino > Sharpe:", int((sortino > sharpe).sum()), "of 40 (expected: most of them)")
sortino_df.round(2)

assert ret.index.equals(bret.index)
OWN = {"NIFTY 100 TRI": "NIFTY100", "NIFTY 50 TRI": "NIFTY50", "NIFTY 500 TRI": "NIFTY500",
       "NIFTY Midcap 150 TRI": "NIFTY_MIDCAP150", "NIFTY Midcap 50 TRI": "NIFTY_MIDCAP150",      # 50 -> 150 proxy
       "BSE 250 SmallCap TRI": "BSE_SMALLCAP", "NIFTY Large Midcap 250 TRI": "NIFTY500",         # proxy
       "CRISIL Liquid Fund AI Index": "CRISIL_LIQUID", "CRISIL Dynamic Gilt Index": "CRISIL_GILT",
       "CRISIL Short Term Bond Index": "CRISIL_GILT"}                                              # proxy
bench_of = fm.set_index("amfi_code")["benchmark"].map(OWN)

def reg(y, x):
    """Regress fund returns y on benchmark returns x; return alpha (% a year), beta, R-squared, p-value."""
    r = stats.linregress(x.values, y.values)
    return r.intercept * TD * 100, r.slope, r.rvalue ** 2, r.pvalue

rows = []
for c in ret.columns:
    a, b, r2, p = reg(ret[c], bret["NIFTY100"])
    a2, b2, r22, _ = reg(ret[c], bret[bench_of[c]])
    rows.append({"amfi_code": c, "scheme_name": name[c], "alpha_pct": a, "beta": b, "r_squared": r2, "beta_p_value": p,
                 "own_benchmark": bench_of[c], "alpha_own_pct": a2, "beta_own": b2, "r_squared_own": r22})
ab = pd.DataFrame(rows)
ab.round(4).to_csv(PROC / "alpha_beta.csv", index=False)
print("Funds with positive alpha vs Nifty 100:", int((ab.alpha_pct > 0).sum()), "of 40")
ab.sort_values("alpha_pct", ascending=False).round(3)

# --- SANITY CHECK: does the regression have any explanatory power? ---
print("Fund vs Nifty100 daily correlation : min %.3f | max %.3f" % (ret.corrwith(bret["NIFTY100"]).min(), ret.corrwith(bret["NIFTY100"]).max()))
print("Nifty50 vs Nifty100 correlation    : %.3f   (real-world value is ~0.99)" % bret["NIFTY50"].corr(bret["NIFTY100"]))
print("Median R-squared of the 40 fits    : %.4f   (real equity funds: 0.85-0.99)" % ab.r_squared.median())
print("Median |beta|                      : %.3f   (real large-cap funds: ~0.9-1.0)" % ab.beta.abs().median())
print("Funds with beta p-value < 0.05     :", int((ab.beta_p_value < 0.05).sum()), "of 40")

running_max = px.cummax()
dd = px / running_max - 1
rows = []
for c in px.columns:
    trough = dd[c].idxmin()
    peak   = px[c].loc[:trough].idxmax()                      # last all-time high before the trough
    after  = px[c].loc[trough:]
    rec    = after[after >= px.loc[peak, c]]
    rows.append({"amfi_code": c, "scheme_name": name[c], "max_drawdown_pct": dd[c].min() * 100,
                 "peak_date": peak.date(), "trough_date": trough.date(),
                 "recovery_date": rec.index[0].date() if len(rec) else None,
                 "peak_to_trough_days": int(((px.index > peak) & (px.index <= trough)).sum()),
                 "recovered": bool(len(rec)),
                 "current_drawdown_pct": dd[c].iloc[-1] * 100})
mdd = pd.DataFrame(rows).sort_values("max_drawdown_pct")
mdd.round(2).to_csv(PROC / "max_drawdown.csv", index=False)
print("Funds not yet recovered to their old peak:", int((~mdd.recovered).sum()))
mdd.round(2).head(10)

five = [119551, 125497, 119598, 100033, 120507]   # SBI Bluechip, HDFC Top100 Direct, SBI Small Cap, HDFC Midcap, ICICI Liquid
fig, ax = plt.subplots(figsize=(12, 4.8))
for c in five: ax.plot(dd.index, dd[c] * 100, label=short[c], lw=1.2)
ax.set_ylabel("Drawdown from peak (%)"); ax.set_title("Underwater chart — 5 funds"); ax.legend(ncol=3, fontsize=8)
plt.tight_layout(); plt.savefig(CHARTS / "02_drawdown_underwater.png", dpi=150); plt.close()

sc = (fm[["amfi_code", "fund_house", "scheme_name", "category", "sub_category", "plan", "risk_category", "expense_ratio_pct"]]
      .merge(cagr_df[["amfi_code", "cagr_3y_pct"]], on="amfi_code")
      .merge(sharpe_df.reset_index()[["amfi_code", "sharpe_ratio"]], on="amfi_code")
      .merge(sortino_df.reset_index()[["amfi_code", "sortino_ratio"]], on="amfi_code")
      .merge(ab[["amfi_code", "alpha_pct", "beta"]], on="amfi_code")
      .merge(mdd[["amfi_code", "max_drawdown_pct"]], on="amfi_code"))

def pct_rank(s, higher_is_better=True):
    """Return the percentile rank of each value from 0 to 100 (100 is best)."""
    return s.rank(pct=True, ascending=higher_is_better) * 100     # 100 = best

sc["r_3y"]      = pct_rank(sc.cagr_3y_pct)
sc["r_sharpe"]  = pct_rank(sc.sharpe_ratio)
sc["r_alpha"]   = pct_rank(sc.alpha_pct)
sc["r_expense"] = pct_rank(sc.expense_ratio_pct, higher_is_better=False)   # cheaper = better
sc["r_maxdd"]   = pct_rank(sc.max_drawdown_pct)                            # -10 is better than -30, so higher value = better
sc["score"] = 0.30*sc.r_3y + 0.25*sc.r_sharpe + 0.20*sc.r_alpha + 0.15*sc.r_expense + 0.10*sc.r_maxdd
sc["overall_rank"]       = sc.score.rank(ascending=False, method="min").astype(int)
sc["rank_in_sub_category"] = sc.groupby("sub_category").score.rank(ascending=False, method="min").astype(int)
sc["comparability_note"] = np.where(sc.category == "Debt", "Debt fund: ranks vs equity are not like-for-like", "")
sc = sc.sort_values("overall_rank")
assert sc.score.between(0, 100).all() and sc.amfi_code.is_unique and len(sc) == 40
sc.round(2).to_csv(PROC / "fund_scorecard.csv", index=False)
sc[["overall_rank", "scheme_name", "category", "score", "cagr_3y_pct", "sharpe_ratio", "alpha_pct", "expense_ratio_pct", "max_drawdown_pct"]].round(2).head(10)

sc[["overall_rank", "scheme_name", "category", "score", "cagr_3y_pct", "sharpe_ratio", "alpha_pct", "expense_ratio_pct", "max_drawdown_pct"]].round(2).tail(8)

top = sc.head(15).iloc[::-1]
fig, ax = plt.subplots(figsize=(10, 6))
ax.barh(top.scheme_name.str.slice(0, 42), top.score, color=np.where(top.category == "Equity", "#1f6feb", "#10b981"))
ax.set_xlabel("Composite score (0-100)"); ax.set_title("Top 15 funds by scorecard (blue = equity, green = debt)")
plt.tight_layout(); plt.savefig(CHARTS / "03_scorecard_top15.png", dpi=150); plt.close()

top5 = sc[sc.category == "Equity"].head(5).amfi_code.tolist()
W = HORIZON["3y"]                                       # last 756 trading days = 3 years
r3, b3 = ret.iloc[-W:], bret.iloc[-W:]
reb = lambda s: s / s.iloc[0] * 100                     # rebase to 100 at the start of the window

fig, ax = plt.subplots(figsize=(13, 6))
for c in top5: ax.plot(reb(px[c].iloc[-W-1:]), lw=1.5, label=short[c])
for b, ls in (("NIFTY50", "--"), ("NIFTY100", ":")): ax.plot(reb(bpx[b].iloc[-W-1:]), ls, color="black", lw=2, label=b)
ax.set_ylabel("Value of 100 invested (rebased)"); ax.set_title("Top 5 equity funds vs Nifty 50 / Nifty 100 — last 3 years")
ax.legend(ncol=2, fontsize=9); plt.tight_layout(); plt.savefig(CHARTS / "benchmark_chart.png", dpi=170); plt.close()

te = []
for c in top5:
    for b in ("NIFTY50", "NIFTY100"):
        diff = r3[c] - b3[b]
        te.append({"amfi_code": c, "scheme_name": name[c], "benchmark": b,
                   "tracking_error_pct": diff.std() * np.sqrt(TD) * 100,
                   "fund_3y_return_pct": (px[c].iloc[-1] / px[c].iloc[-W-1] - 1) * 100,
                   "benchmark_3y_return_pct": (bpx[b].iloc[-1] / bpx[b].iloc[-W-1] - 1) * 100,
                   "information_ratio": diff.mean() * TD / (diff.std() * np.sqrt(TD))})
te = pd.DataFrame(te); te.round(3).to_csv(PROC / "tracking_error.csv", index=False)
te.round(2)

base = cagr_df.scheme_name.str.replace(r" - (Regular|Direct).*", "", regex=True)
pair = (cagr_df.assign(scheme=base).pivot_table(index="scheme", columns="plan", values="cagr_3y_pct")
        .dropna().assign(gap_pp=lambda d: d.Direct - d.Regular))

pair.round(1).sort_values("gap_pp")

expected = ["returns_computed", "daily_returns", "cagr_report", "sharpe_values", "sortino_values",
            "alpha_beta", "max_drawdown", "fund_scorecard", "tracking_error"]
for f in expected: assert (PROC / f"{f}.csv").exists(), f
assert (CHARTS / "benchmark_chart.png").exists()
print("All Day-4 files present:", len(expected), "CSVs + benchmark_chart.png")

eqs = sc[sc.category == "Equity"]
print("\nBest equity fund   :", eqs.iloc[0].scheme_name, "| score", round(eqs.iloc[0].score, 1))
print("Highest Sharpe (equity):", eqs.sort_values("sharpe_ratio").iloc[-1].scheme_name, round(eqs.sharpe_ratio.max(), 2))
print("Worst drawdown     :", mdd.iloc[0].scheme_name, round(mdd.iloc[0].max_drawdown_pct, 1), "%")
print("Beta range (equity):", round(eqs.beta.min(), 2), "to", round(eqs.beta.max(), 2))
