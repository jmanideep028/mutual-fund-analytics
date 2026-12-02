# Day 4 – Fund Performance Analytics: Complete Step-by-Step Guide

**Goal:** from the Day-2 clean files, compute daily returns, CAGR, Sharpe, Sortino, Alpha/Beta, Max Drawdown, a 0-100 Fund Scorecard and a benchmark comparison for all 40 schemes.
**Time budget:** 7–8 h. **Deliverables:** `Performance_Analytics.ipynb`, `fund_scorecard.csv`, `alpha_beta.csv`, `benchmark_chart.png` (+ `returns_computed.csv`, `cagr_report.csv`, `sharpe_values.csv`, `sortino_values.csv`, `max_drawdown.csv`, `tracking_error.csv`).
Every number in **"Expected output"** below comes from running this exact code on your actual files, so you can check yourself.

---
## READ THIS FIRST – 4 things about your data (they change how you write the report)

| # | Fact (verified on your files) | What to do |
|---|---|---|
| 1 | NAV history = **1,150 business days (2022-01-03 → 2026-05-29) ≈ 4.56 years**. A real **5-year CAGR is impossible**. | Report `cagr_5y_pct = NaN` and add `cagr_since_start_pct`. Never copy the 5Y column from file 07 and call it "computed". |
| 2 | Every fund and index series was **simulated independently**: fund-vs-Nifty100 correlation is between **-0.05 and +0.05**; even Nifty 50 vs Nifty 100 correlation is **-0.05** (real world ≈ 0.99). | Your regression code is correct. Beta ≈ 0, R² ≈ 0, Alpha ≈ the fund's own return. **Do not "fix" it.** Explain it in the Limitations section (text in Step 12). |
| 3 | Over the last 3 years **Nifty 50 = -23.7 %, Nifty 100 = +24.3 %** while top funds are +100 % to +150 %. | Same cause as #2. Say "indices are synthetic and mutually inconsistent". |
| 4 | **Regular and Direct plans of the same scheme differ by up to ±28 pp** (SBI Small Cap Regular 28.1 % vs Direct 0.2 % 3Y CAGR). In real life the gap is ~0.5–1 pp. | Don't draw conclusions like "Direct is worse". Mention it as a data limitation. |

> **Marks:** the rubric (D4, 15 %) rewards *mathematical accuracy of the formulas*, not realistic numbers. Correct code + honest limitations = full marks. Hiding the problem = lost marks.

---
## STEP 0 – Pre-flight check (10 min)
Run in **Git Bash** from the repo root (`bluestock_mf_capstone/`), venv active (prompt shows `(bluestock)`).
```bash
source ~/venvs/bluestock/Scripts/activate
python -c "import pandas, numpy, scipy, matplotlib, seaborn; print('all good')"
ls data/processed | grep -E "clean_(nav|benchmark|fund_master)"
```
**Expected:** `all good`, then the 3 lines `clean_benchmark.csv`, `clean_fund_master.csv`, `clean_nav.csv`.
**Also keep** `data/raw/07_scheme_performance.csv` (used only for a cross-check).
**If a clean_ file is missing:** re-run your Day-2 notebook (`02_data_cleaning.ipynb` → Run All) or `python scripts/etl_pipeline.py`. Do not continue without them.
**Column check (Python cell or terminal):** `clean_nav.csv` must have `amfi_code, date, nav, …`; `clean_benchmark.csv` must have `bm_date, index_name, close_value, …` (Day 2 renamed `date` → `bm_date`; the code below handles that).

## STEP 1 – Create the notebook (5 min)
1. VS Code → create `notebooks/04_performance_analytics.ipynb` (rename it to `Performance_Analytics.ipynb` at submission if the rubric needs that name – keep both copies).
2. **Select Kernel** (top right) → `bluestock`.
3. Add **one cell per code block** below, in order. Run each cell right after pasting (Shift+Enter) and compare with *Expected output*.
> Only `python`, `git`, `ls`, `cd` go in the terminal. Anything with `import` / `df =` goes in a notebook cell.
> Shortcut: the finished, already-executed notebook and `scripts/compute_metrics.py` are provided – but typing it cell by cell is how you learn it for the Week-2 test.

## STEP 2 – Setup, constants, load data (20 min)
```python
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
```
**Why these constants:** `TD = 252` trading days; `RF = 6.5 %` per the task (RBI repo proxy); horizons are in **trading days** (1Y=252, 3Y=756, 5Y=1260), never calendar days.
```python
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
```
**Expected output**
```
NAV rows       : (1150, 40) (business days x funds)
Date range     : 2022-01-03 -> 2026-05-29
Benchmarks     : ['BSE_SMALLCAP', 'CRISIL_GILT', 'CRISIL_LIQUID', 'NIFTY100', 'NIFTY50', 'NIFTY500', 'NIFTY_MIDCAP150']
```
**Check:** if you see a different shape, an `AssertionError`, or `KeyError: 'bm_date'`, go to Troubleshooting.
**Concept:** `px` is a *wide* table (rows = dates, columns = AMFI codes). Every metric below becomes one vectorised line (`px.pct_change()`, `ret.mean()`), instead of 40 loops.

## STEP 3 – Task 1: daily returns (45 min)
Formula: `daily_return = nav_t / nav_(t-1) - 1`. Annualised return = `(Π(1+r))^(252/n) - 1`.
```python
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
```
**Expected output**
```
Return days per fund      : 1149
Any NaN / inf             : False
Largest |daily return|    : 6.47 %  (fund 119598)
Days with |return| > 10 %  : 0
```
Top of the table: ICICI Pru Midcap (31.51 % ann. return, 19.29 % vol), SBI Small Cap Regular (31.13 %, 25.14 %), DSP Small Cap (31.00 %), Mirae Tax Saver (30.67 %).
**Validation rule ("looks reasonable"):** no NaN, no |return| > 10 %, mean daily ≈ 0.0x %, skew ≈ 0, excess kurtosis ≈ 0 (the simulation is near-normal; real funds have fat tails – mention it).
Now the chart:
```python
fig, ax = plt.subplots(1, 2, figsize=(14, 4.5))
eq = fm.loc[fm.category == "Equity", "amfi_code"]; dbt = fm.loc[fm.category == "Debt", "amfi_code"]
ax[0].hist(ret[eq].values.ravel() * 100, bins=120, alpha=.75, label="Equity funds", color="#1f6feb")
ax[0].hist(ret[dbt].values.ravel() * 100, bins=120, alpha=.75, label="Debt funds", color="#10b981")
ax[0].set_yscale("log"); ax[0].set_xlabel("Daily return (%)"); ax[0].set_title("Daily return distribution (log count)"); ax[0].legend()
order = summary.sort_values("std_daily_pct").index
ax[1].boxplot([ret[c] * 100 for c in order], vert=False, showfliers=False)
ax[1].set_yticks([]); ax[1].set_xlabel("Daily return (%)"); ax[1].set_title("Spread per fund (40 funds, sorted by volatility)")
plt.tight_layout(); plt.savefig(CHARTS / "01_return_distribution.png", dpi=150); plt.show()
```
**Expected:** `reports/charts/01_return_distribution.png` – a bell-shaped histogram (equity wide, debt very narrow) and 40 boxplots sorted by volatility. (A `MatplotlibDeprecationWarning` about `vert` is harmless.)
**Files written:** `data/processed/returns_computed.csv` (40 rows), `data/processed/daily_returns.csv` (1,149 × 40 – reused on Day 6).

## STEP 4 – Task 2: CAGR 1Y / 3Y / 5Y (45 min)
Formula: `CAGR = (NAV_end / NAV_start) ^ (252/n) - 1`, n = trading days in the window.
```python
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
```
**Expected output**
```
5Y CAGR available for 0 funds (expected 0)
```
Top 3Y CAGR: Axis Midcap **36.24 %**, HDFC Mid-Cap Opp. (Regular) **33.76 %**, ABSL Frontline **32.73 %**, Mirae Large Cap **31.50 %**. Lowest: Axis Small Cap (Regular) **-11.22 %**. Across 40 funds: mean 3Y CAGR 15.7 %, median 16.6 %, max 36.2 %.
**Why 5Y is NaN:** 1,260 trading days are needed, you have 1,150. The function returns `NaN` instead of inventing a number.
**Why the "provided_*" columns look very different** (e.g. Axis Midcap 36.2 % computed vs 15.2 % provided): file 07 was generated separately from the NAV file. Day 2 told you to *recompute from NAV* – you now have. Keep both columns so a reviewer sees you noticed.
**File written:** `cagr_report.csv`.

## STEP 5 – Task 3: Sharpe ratio, rank all 40 (45 min)
Formula: `Sharpe = (Rp − Rf) / Std(Rp) × √252`, done on daily excess returns `r − Rf/252`.
```python
excess = ret - RF_D                                   # daily excess return over risk-free
sharpe = excess.mean() / ret.std() * np.sqrt(TD)
sharpe_df = pd.DataFrame({"scheme_name": name, "sharpe_ratio": sharpe}).rename_axis("amfi_code")
sharpe_df["sharpe_rank"] = sharpe_df.sharpe_ratio.rank(ascending=False, method="min").astype(int)
sharpe_df = sharpe_df.sort_values("sharpe_rank")
sharpe_df.round(3).to_csv(PROC / "sharpe_values.csv")
sharpe_df.round(2)
```
**Expected output (top / bottom):**

| Rank | Fund | Sharpe |
|---|---|---|
| 1 | Mirae Asset Large Cap (Regular) | 1.45 |
| 2 | Kotak Flexicap | 1.31 |
| 3 | Mirae Asset Tax Saver | 1.23 |
| 4 | SBI Bluechip (Regular) | 1.21 |
| 5 | ICICI Pru Midcap | 1.18 |
| … | … | … |
| 40 | ABSL Liquid | -0.82 |

**Note:** the Day-2 anomaly (liquid-fund Sharpe up to 7.68) **disappears** now because the real formula uses Rf = 6.5 % (a liquid fund earns ≈ Rf, so excess ≈ 0). Negative Sharpe = fund earned less than the risk-free rate per unit of risk.
**File written:** `sharpe_values.csv`.

## STEP 6 – Task 4: Sortino ratio (30 min)
Same numerator; denominator = std of **negative-return days only**, × √252.
```python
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
```
**Expected output:** `Funds with Sortino > Sharpe: 31 of 40`. Top: Mirae Large Cap **2.39**, Kotak Flexicap 2.36, Mirae Tax Saver 2.15, SBI Bluechip 2.14, ICICI Midcap 2.03. About 500–550 negative days per fund.
**Interpretation line for the report:** "Sortino > Sharpe for 31/40 funds because the downside deviation is smaller than total volatility."
**File written:** `sortino_values.csv`.

## STEP 7 – Task 5: Alpha & Beta vs Nifty 100 (60 min)
`scipy.stats.linregress(x = Nifty100 return, y = fund return)`; **Alpha = intercept × 252** (shown as %), **Beta = slope**. Extra `*_own` columns use each fund's own benchmark (small caps vs BSE SmallCap etc.; a few use a proxy index – see the `OWN` dict).
```python
assert ret.index.equals(bret.index)
OWN = {"NIFTY 100 TRI": "NIFTY100", "NIFTY 50 TRI": "NIFTY50", "NIFTY 500 TRI": "NIFTY500",
       "NIFTY Midcap 150 TRI": "NIFTY_MIDCAP150", "NIFTY Midcap 50 TRI": "NIFTY_MIDCAP150",      # 50 -> 150 proxy
       "BSE 250 SmallCap TRI": "BSE_SMALLCAP", "NIFTY Large Midcap 250 TRI": "NIFTY500",         # proxy
       "CRISIL Liquid Fund AI Index": "CRISIL_LIQUID", "CRISIL Dynamic Gilt Index": "CRISIL_GILT",
       "CRISIL Short Term Bond Index": "CRISIL_GILT"}                                              # proxy
bench_of = fm.set_index("amfi_code")["benchmark"].map(OWN)

def reg(y, x):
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
```
**Expected output:** `Funds with positive alpha vs Nifty 100: 40 of 40`. Top alpha: SBI Small Cap (Regular) **30.34 %**, DSP Small Cap 30.06 %, ICICI Midcap 29.26 %, Mirae Tax Saver 28.27 %. Betas all between **-0.07 and +0.10**.
Then the **mandatory sanity check** (this is your evidence for the Limitations section):
```python
# --- SANITY CHECK: does the regression have any explanatory power? ---
print("Fund vs Nifty100 daily correlation : min %.3f | max %.3f" % (ret.corrwith(bret["NIFTY100"]).min(), ret.corrwith(bret["NIFTY100"]).max()))
print("Nifty50 vs Nifty100 correlation    : %.3f   (real-world value is ~0.99)" % bret["NIFTY50"].corr(bret["NIFTY100"]))
print("Median R-squared of the 40 fits    : %.4f   (real equity funds: 0.85-0.99)" % ab.r_squared.median())
print("Median |beta|                      : %.3f   (real large-cap funds: ~0.9-1.0)" % ab.beta.abs().median())
print("Funds with beta p-value < 0.05     :", int((ab.beta_p_value < 0.05).sum()), "of 40")
```
**Expected output**
```
Fund vs Nifty100 daily correlation : min -0.052 | max 0.053
Nifty50 vs Nifty100 correlation    : -0.051   (real-world value is ~0.99)
Median R-squared of the 40 fits    : 0.0003   (real equity funds: 0.85-0.99)
Median |beta|                      : 0.020   (real large-cap funds: ~0.9-1.0)
Funds with beta p-value < 0.05     : 0 of 40
```
**What this means:** the formulas are right, the *data* has no market link. Alpha here ≈ annualised return. Beta is statistically indistinguishable from 0 for all 40 funds.
**File written:** `alpha_beta.csv` (**deliverable**).

## STEP 8 – Task 6: Maximum drawdown + worst period (45 min)
`max_dd = min(NAV / running_max − 1)`; peak = last high before the trough; recovery = first later date with NAV ≥ peak NAV.
```python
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
```
**Expected output:** `Funds not yet recovered to their old peak: 4`.

| Fund | Max DD | Peak | Trough | Recovered |
|---|---|---|---|---|
| SBI Small Cap (Direct) | **-52.57 %** | 2023-01-17 | 2025-10-28 | No |
| Axis Small Cap (Regular) | -51.68 % | 2025-05-22 | 2026-05-11 | No |
| ABSL Small Cap | -35.45 % | 2024-11-21 | 2026-05-11 | No |
| DSP Small Cap | -31.17 % | 2024-05-03 | 2025-01-03 | 2025-06-13 |
| UTI Mid Cap | -28.00 % | 2025-01-07 | 2026-04-27 | No |

Safest: the three liquid funds (-0.10 % to -0.16 %).
```python
five = [119551, 125497, 119598, 100033, 120507]   # SBI Bluechip, HDFC Top100 Direct, SBI Small Cap, HDFC Midcap, ICICI Liquid
fig, ax = plt.subplots(figsize=(12, 4.8))
for c in five: ax.plot(dd.index, dd[c] * 100, label=short[c], lw=1.2)
ax.set_ylabel("Drawdown from peak (%)"); ax.set_title("Underwater chart — 5 funds"); ax.legend(ncol=3, fontsize=8)
plt.tight_layout(); plt.savefig(CHARTS / "02_drawdown_underwater.png", dpi=150); plt.show()
```
**Expected:** `reports/charts/02_drawdown_underwater.png` – 5 lines below 0 %; SBI Small Cap is the deepest; ICICI Liquid is almost flat.
**File written:** `max_drawdown.csv`.

## STEP 9 – Task 7: Fund scorecard 0–100 (60 min)
`Score = 30% × 3Y-return rank + 25% × Sharpe rank + 20% × Alpha rank + 15% × Expense-ratio rank (inverse) + 10% × Max-DD rank (inverse)`.
Each rank is a **percentile 0-100** (best = 100) so the final score is 0-100. "Inverse" = cheaper fund / shallower drawdown gets the higher rank (for drawdown the values are negative, so a *higher* value like -10 is already better than -30 – no sign flip needed).
```python
sc = (fm[["amfi_code", "fund_house", "scheme_name", "category", "sub_category", "plan", "risk_category", "expense_ratio_pct"]]
      .merge(cagr_df[["amfi_code", "cagr_3y_pct"]], on="amfi_code")
      .merge(sharpe_df.reset_index()[["amfi_code", "sharpe_ratio"]], on="amfi_code")
      .merge(sortino_df.reset_index()[["amfi_code", "sortino_ratio"]], on="amfi_code")
      .merge(ab[["amfi_code", "alpha_pct", "beta"]], on="amfi_code")
      .merge(mdd[["amfi_code", "max_drawdown_pct"]], on="amfi_code"))

def pct_rank(s, higher_is_better=True):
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
```
**Expected output (top 10):**

| Rank | Fund | Score | 3Y CAGR % | Sharpe | Alpha % | ER % | Max DD % |
|---|---|---|---|---|---|---|---|
| 1 | Mirae Asset Large Cap (R) | **84.75** | 31.50 | 1.45 | 26.98 | 1.46 | -11.27 |
| 2 | HDFC Mid-Cap Opportunities (R) | 82.25 | 33.76 | 1.09 | 27.20 | 1.38 | -16.22 |
| 2 | ICICI Pru Midcap (R) | 82.25 | 29.65 | 1.18 | 29.26 | 1.36 | -18.19 |
| 4 | Kotak Flexicap (R) | 79.75 | 25.41 | 1.31 | 27.33 | 1.45 | -12.97 |
| 5 | Axis Midcap (R) | 77.00 | 36.24 | 1.00 | 26.08 | 1.38 | -20.96 |
| 6 | ICICI Pru Bluechip (Direct) | 76.25 | 27.89 | 1.03 | 21.19 | 0.80 | -12.59 |
| 7 | SBI Bluechip (R) | 74.81 | 28.19 | 1.21 | 23.20 | 1.54 | -15.01 |
| 8 | ABSL Frontline Equity (R) | 72.69 | 32.73 | 1.03 | 21.40 | 1.60 | -11.29 |
| 9 | SBI Small Cap (R) | 71.12 | 28.08 | 0.95 | 30.34 | 1.43 | -28.71 |
| 10 | Mirae Tax Saver (R) | 69.94 | 23.39 | 1.23 | 28.27 | 1.60 | -16.40 |

**Bottom:** rank 40 HDFC Top 100 (Regular) 12.88; 39 UTI Mid Cap 13.56; 38 Axis Small Cap 17.25. Rank **2 appears twice** (tie) – that is correct (`method="min"`), the next rank is 4.
**Caveats to state in the report:** (a) the 6 debt funds (ranks 24–33) are not comparable with equity – the `comparability_note` column says so; use `rank_in_sub_category` for fair comparisons; (b) because alpha ≈ return here, return is effectively double-weighted.
```python
sc = (fm[["amfi_code", "fund_house", "scheme_name", "category", "sub_category", "plan", "risk_category", "expense_ratio_pct"]]
      .merge(cagr_df[["amfi_code", "cagr_3y_pct"]], on="amfi_code")
      .merge(sharpe_df.reset_index()[["amfi_code", "sharpe_ratio"]], on="amfi_code")
      .merge(sortino_df.reset_index()[["amfi_code", "sortino_ratio"]], on="amfi_code")
      .merge(ab[["amfi_code", "alpha_pct", "beta"]], on="amfi_code")
      .merge(mdd[["amfi_code", "max_drawdown_pct"]], on="amfi_code"))

def pct_rank(s, higher_is_better=True):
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
```
```python
top = sc.head(15).iloc[::-1]
fig, ax = plt.subplots(figsize=(10, 6))
ax.barh(top.scheme_name.str.slice(0, 42), top.score, color=np.where(top.category == "Equity", "#1f6feb", "#10b981"))
ax.set_xlabel("Composite score (0-100)"); ax.set_title("Top 15 funds by scorecard (blue = equity, green = debt)")
plt.tight_layout(); plt.savefig(CHARTS / "03_scorecard_top15.png", dpi=150); plt.show()
```
**File written:** `fund_scorecard.csv` (**deliverable**, 40 rows, 23 columns) and `03_scorecard_top15.png`.

## STEP 10 – Task 8: Benchmark comparison + tracking error (45 min)
Top 5 = best 5 **equity** funds from the scorecard (Mirae Large Cap, HDFC Mid-Cap Opp., ICICI Midcap, Kotak Flexicap, Axis Midcap). A liquid fund vs an equity index would be meaningless. Window = last 756 trading days; all lines rebased to 100. `Tracking error = std(fund − benchmark daily return) × √252`.
```python
top5 = sc[sc.category == "Equity"].head(5).amfi_code.tolist()
W = HORIZON["3y"]                                       # last 756 trading days = 3 years
r3, b3 = ret.iloc[-W:], bret.iloc[-W:]
reb = lambda s: s / s.iloc[0] * 100                     # rebase to 100 at the start of the window

fig, ax = plt.subplots(figsize=(13, 6))
for c in top5: ax.plot(reb(px[c].iloc[-W-1:]), lw=1.5, label=short[c])
for b, ls in (("NIFTY50", "--"), ("NIFTY100", ":")): ax.plot(reb(bpx[b].iloc[-W-1:]), ls, color="black", lw=2, label=b)
ax.set_ylabel("Value of 100 invested (rebased)"); ax.set_title("Top 5 equity funds vs Nifty 50 / Nifty 100 — last 3 years")
ax.legend(ncol=2, fontsize=9); plt.tight_layout(); plt.savefig(CHARTS / "benchmark_chart.png", dpi=170); plt.show()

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
```
**Expected output (tracking error %, information ratio):**

| Fund | vs Nifty 50 | vs Nifty 100 | 3Y fund return | IR vs N100 |
|---|---|---|---|---|
| Mirae Asset Large Cap | 19.30 | 18.89 | +127.4 % | 1.08 |
| HDFC Mid-Cap Opp. | 22.90 | 22.58 | +139.3 % | 1.01 |
| ICICI Pru Midcap | 22.72 | 23.21 | +117.9 % | 0.85 |
| Kotak Flexicap | 20.53 | 20.66 | +97.3 % | 0.77 |
| Axis Midcap | 23.96 | 24.16 | +152.9 % | 1.03 |

Benchmarks over the same window: **Nifty 50 -23.66 %, Nifty 100 +24.26 %**.
**Expected chart:** `reports/charts/benchmark_chart.png` – five coloured lines rising to ~200–255, Nifty 50 (dashed) falling to ~76, Nifty 100 (dotted) ending ~124.
**Interpretation:** tracking errors of 19–24 % are *not* "active management skill" – they are simply the funds' own volatility, because correlation with the index is ≈ 0. Real large-cap funds have tracking error of 2–5 %.
**Files written:** `tracking_error.csv`, `benchmark_chart.png` (**deliverable**).

## STEP 11 – Extra check + final verification (20 min)
```python
base = cagr_df.scheme_name.str.replace(r" - (Regular|Direct).*", "", regex=True)
pair = (cagr_df.assign(scheme=base).pivot_table(index="scheme", columns="plan", values="cagr_3y_pct")
        .dropna().assign(gap_pp=lambda d: d.Direct - d.Regular))
print("In real life Direct beats Regular by only ~0.5-1.0 pp/yr (same portfolio, lower cost). Here:")
pair.round(1).sort_values("gap_pp")
```
**Expected output** (3Y CAGR %, Direct minus Regular):
```
SBI Small Cap Fund               0.2   28.1   -27.9
HDFC Mid-Cap Opportunities Fund 12.6   33.8   -21.2
SBI Bluechip Fund               15.2   28.2   -13.0
Nippon India Large Cap Fund     18.5   18.2    +0.3
ICICI Pru Bluechip Fund         27.9   14.7   +13.2
HDFC Top 100 Fund               17.8    0.2   +17.6
Axis Bluechip Fund              19.9    0.6   +19.3
```
```python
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
```
**Expected output**
```
All Day-4 files present: 9 CSVs + benchmark_chart.png

Best equity fund   : Mirae Asset Large Cap Fund - Regular - Growth | score 84.8
Highest Sharpe (equity): Mirae Asset Large Cap Fund - Regular - Growth 1.45
Worst drawdown     : SBI Small Cap Fund - Direct Plan - Growth -52.6 %
Beta range (equity): -0.07 to 0.1
```
Finally **Kernel → Restart & Run All** (clears stale outputs; every cell must run top-to-bottom with no error), then save.

## STEP 12 – Write the 6 key findings + limitations (30 min)
Add a final **Markdown cell** titled *Key Findings* and paste/adapt:
1. **Best overall:** Mirae Asset Large Cap (Regular) – score 84.75, Sharpe 1.45, Sortino 2.39, max drawdown only -11.3 %.
2. **Best 3Y CAGR:** Axis Midcap 36.2 %; worst Axis Small Cap -11.2 %; mean across 40 funds 15.7 %.
3. **Risk-adjusted leaders** (Sharpe): Mirae Large Cap 1.45, Kotak Flexicap 1.31, Mirae Tax Saver 1.23. Bottom: ABSL Liquid -0.82 (liquid funds ≈ Rf so excess return ≈ 0).
4. **Downside risk:** small caps have the deepest drawdowns (SBI Small Cap Direct -52.6 %, Axis Small Cap -51.7 %); 4 funds have not recovered their old peak.
5. **Sortino > Sharpe for 31/40 funds**, showing most volatility is on the upside.
6. **Cost matters in the score:** ICICI Pru Bluechip Direct (ER 0.80 %) reaches rank 6 despite a lower return than several peers.

**Limitations paragraph (copy into Final Report → Limitations):**
> The NAV file contains 1,150 trading days (4.56 years), so 5-year CAGR is not computable and is reported as N/A. NAV and benchmark series are synthetic and statistically independent: median R² of the Nifty 100 regression is 0.0003 and betas are statistically zero for all 40 funds, hence regression alpha equals each fund's own annualised return and tracking errors (19–24 %) reflect fund volatility rather than index deviation. Nifty 50 and Nifty 100 are themselves uncorrelated (-0.05) and report opposite 3-year returns (-23.7 % vs +24.3 %). Regular and Direct plans of the same scheme show unrealistic performance gaps (up to 28 pp). Formulas are implemented per the project specification and would produce realistic values on real AMFI/NSE data.

## STEP 13 – Run as a script + Git (15 min)
`scripts/compute_metrics.py` (provided) contains the same code and runs without opening Jupyter – needed for `run_pipeline.py` on Day 7:
```bash
python scripts/compute_metrics.py
git add .
git commit -m "Day 4: Fund performance analytics complete"
git push origin main
```
Expected: it prints the 4 "Best equity fund…" lines; 9 CSVs appear in `data/processed/`; 4 PNGs in `reports/charts/`.
> Copy `benchmark_chart.png` also to the repo root `reports/` if your rubric asks for it there. `.db` files stay in `.gitignore`.

---
## FINAL CHECKLIST (tick before submitting)
- [ ] `Performance_Analytics.ipynb` runs top-to-bottom after *Restart & Run All*
- [ ] `returns_computed.csv` 40 rows · `daily_returns.csv` 1,149 rows
- [ ] `cagr_report.csv` 40 rows, `cagr_5y_pct` empty (NaN) on purpose
- [ ] `sharpe_values.csv` + `sortino_values.csv` 40 rows each, ranked
- [ ] `alpha_beta.csv` 40 rows, sanity-check output visible in the notebook
- [ ] `max_drawdown.csv` 40 rows with peak / trough / recovery dates
- [ ] `fund_scorecard.csv` 40 rows, scores between 0 and 100, #1 = Mirae Asset Large Cap (84.75)
- [ ] `benchmark_chart.png` shows 5 funds + Nifty 50 + Nifty 100; `tracking_error.csv` has 10 rows
- [ ] Key Findings + Limitations markdown cells written
- [ ] Commit message exactly `Day 4: Fund performance analytics complete`

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `KeyError: 'bm_date'` / `KeyError: 'date'` | `clean_benchmark.csv` has a different date column name – open it, rename the column in the `bm = ...rename(...)` line |
| `AssertionError: NAV and benchmark dates do not line up` | Day 2 dropped/added dates in one file. Re-run Day 2; both must have 1,150 dates |
| `FileNotFoundError ... clean_nav.csv` | Notebook cwd is wrong or Day 2 not run. The `ROOT` line expects the notebook inside `notebooks/` |
| `Funds not yet recovered` differs | You used `drop_duplicates` or changed the ffill – NAV must be the unchanged 46,000 rows |
| Sharpe values look like 7.0 for liquid funds | You are reading column `sharpe_ratio` of file 07. Use your computed `sharpe_values.csv` |
| CAGR 5Y shows numbers | You used calendar years or `iloc[0]` – use the trading-day function; it must return NaN |
| Alpha around 25–30 %, beta ≈ 0 | **Expected** for this dataset (see "Read this first" #2) |
| `MatplotlibDeprecationWarning: vert` | Harmless; ignore |
| Charts not showing in VS Code | Select the `bluestock` kernel, re-run the cell; PNGs are always saved in `reports/charts/` anyway |
| `ModuleNotFoundError: scipy` | `python -m pip install scipy` in the `(bluestock)` venv, then restart the kernel |
