# Day 3 – Exploratory Data Analysis (EDA): Complete Step-by-Step Guide

**Goal:** turn the Day 2 clean data into **20+ publication-quality charts** (21 in this guide), **10 written findings**, and an EDA report PDF.
**Time budget:** 7–8 h. **Deliverables:** `03_eda_analysis.ipynb` (15+ charts), exported PNG charts in `reports/charts/`, `EDA_Findings` (10 insights), `Day3_EDA_Report.pdf`, Git commit.
**Every "Expected output" below was produced by running exactly this code on your 10 files**, so if your numbers differ, stop and check the step.
**You do NOT need a new database.** Day 3 reads the `data/processed/clean_*.csv` files made on Day 2.

---
## PART A – Before you start (20 min)

### A1. Pre-flight checklist (do not skip)
| Check | How | Must be true |
|---|---|---|
| Day 2 finished | `ls data/processed` | `clean_nav.csv, clean_transactions.csv, clean_fund_master.csv, clean_performance.csv, clean_aum.csv, clean_sip_inflows.csv, clean_category_inflows.csv, clean_folio_count.csv, clean_holdings.csv, clean_benchmark.csv` all exist |
| venv active | prompt shows `(bluestock)` | if not: `source ~/venvs/bluestock/Scripts/activate` |
| Day 2 commit pushed | `git log --oneline -3` | contains `Day 2: Cleaned data + SQLite DB loaded` |

### A2. Install the two extra things Day 3 needs (terminal, Git Bash)
Plotly and seaborn were already in `requirements.txt`; confirm, nothing else is needed (no `kaleido`, no `jupyter`):
```bash
python -m pip install plotly seaborn matplotlib ipykernel
python -c "import plotly, seaborn, matplotlib, pandas, numpy; print('all good')"
```
**Expected:** `all good`. Interactive Plotly charts are saved as **HTML** (not PNG) on purpose, because PNG export needs the extra `kaleido` package and a browser, which often fails on locked-down Windows PCs. Every chart that goes in the PDF report also has a Matplotlib PNG.

### A3. Create the notebook
1. In VS Code: `File → New File → Jupyter Notebook`; save as `notebooks/03_eda_analysis.ipynb`.
2. Top right **Select Kernel → bluestock** (the same one as Day 2).
3. Add **one cell per code block below, in order**. Press `Shift+Enter` to run each cell **before** adding the next. If a cell errors, fix it now; never stack errors.
4. Remember: only `git/python/cd/ls/pip` go in the terminal; everything else is Python in a notebook cell.

### A4. What the "Expected output" lines mean
Text under each cell shows what `print()` must show. Charts are described in words, plus the file that must appear in `reports/charts/`.

---
## PART B – The 14 steps


### STEP 1 – Setup, paths, helpers

```python
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib.pyplot as plt, matplotlib.ticker as mtick
import seaborn as sns
import plotly.express as px, plotly.graph_objects as go
import warnings; warnings.filterwarnings("ignore")

ROOT  = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
PROC  = ROOT / "data" / "processed"
CH    = ROOT / "reports" / "charts"; CH.mkdir(parents=True, exist_ok=True)

NAVY, EMERALD, AMBER, RED, GREY = "#0B2A5B", "#10B981", "#F59E0B", "#EF4444", "#94A3B8"
sns.set_theme(style="whitegrid", context="notebook")
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 200, "axes.titleweight": "bold",
                     "axes.titlesize": 13, "axes.spines.top": False, "axes.spines.right": False})
CHARTS = []                                     # registry -> proves the 15+ chart target
def save(fig, name):
    fig.savefig(CH / f"{name}.png", bbox_inches="tight", facecolor="white")
    CHARTS.append(name); print(f"saved #{len(CHARTS):02d}: {name}.png")
FINDINGS = {}                                   # filled while we analyse
print("ROOT =", ROOT)
```
**Expected output:**
```text
ROOT = /home/claude/proj
```

### STEP 2 – Load the clean data and run a sanity check

```python
fm   = pd.read_csv(PROC/"clean_fund_master.csv")
nav  = pd.read_csv(PROC/"clean_nav.csv", parse_dates=["date"])
aum  = pd.read_csv(PROC/"clean_aum.csv", parse_dates=["aum_date"])
sip  = pd.read_csv(PROC/"clean_sip_inflows.csv")
cat  = pd.read_csv(PROC/"clean_category_inflows.csv")
fol  = pd.read_csv(PROC/"clean_folio_count.csv")
perf = pd.read_csv(PROC/"clean_performance.csv")
hold = pd.read_csv(PROC/"clean_holdings.csv")
bm   = pd.read_csv(PROC/"clean_benchmark.csv", parse_dates=["bm_date"]).rename(columns={"bm_date":"date"})
tx   = pd.read_csv(PROC/"clean_transactions.csv")
tx   = tx.rename(columns={"txn_date":"transaction_date"})          # tolerate either column name
tx["transaction_date"] = pd.to_datetime(tx["transaction_date"])

expected = {"fm":40, "nav":46000, "aum":90, "sip":48, "cat":144, "fol":21, "perf":40, "hold":322, "bm":8050, "tx":32778}
actual   = {"fm":len(fm), "nav":len(nav), "aum":len(aum), "sip":len(sip), "cat":len(cat), "fol":len(fol),
            "perf":len(perf), "hold":len(hold), "bm":len(bm), "tx":len(tx)}
for k in expected: print(f"{k:5} expected {expected[k]:>6,}  actual {actual[k]:>6,}  {'OK' if expected[k]==actual[k] else '<-- CHECK'}")
```
**Expected output:**
```text
fm    expected     40  actual     40  OK
nav   expected 46,000  actual 46,000  OK
aum   expected     90  actual     90  OK
sip   expected     48  actual     48  OK
cat   expected    144  actual    144  OK
fol   expected     21  actual     21  OK
perf  expected     40  actual     40  OK
hold  expected    322  actual    322  OK
bm    expected  8,050  actual  8,050  OK
tx    expected 32,778  actual 32,778  OK
```

### STEP 3 – Chart 1-3: NAV trend analysis (Task 1)
Raw NAVs are not comparable (Rs.50 vs Rs.5,000), so **rebase every fund to 100 on its first day**.

```python
nav = nav.merge(fm[["amfi_code","scheme_name","category","sub_category","plan"]], on="amfi_code")
piv = nav.pivot(index="date", columns="amfi_code", values="nav")
reb = piv / piv.iloc[0] * 100                                   # rebased to 100
print("NAV window:", piv.index.min().date(), "->", piv.index.max().date(), "|", piv.shape[1], "funds x", piv.shape[0], "days")
final = reb.iloc[-1].sort_values(ascending=False)
name = fm.set_index("amfi_code").scheme_name
print("\nTop 5 by rebased growth:");   print(final.head(5).round(1).rename(index=name))
print("\nBottom 5 by rebased growth:"); print(final.tail(5).round(1).rename(index=name))
```
**Expected output:**
```text
NAV window: 2022-01-03 -> 2026-05-29 | 40 funds x 1150 days
Top 5 by rebased growth:
amfi_code
ICICI Pru Midcap Fund - Regular - Growth         348.7
SBI Small Cap Fund - Regular Plan - Growth       344.0
DSP Small Cap Fund - Regular - Growth            342.5
Mirae Asset Tax Saver Fund - Regular - Growth    338.7
Mirae Asset Large Cap Fund - Regular - Growth    327.8
Name: 2026-05-29 00:00:00, dtype: float64
Bottom 5 by rebased growth:
amfi_code
HDFC Short Term Debt Fund - Regular - Growth    121.2
HDFC Top 100 Fund - Regular Plan - Growth       112.1
SBI Small Cap Fund - Direct Plan - Growth       109.4
Axis Small Cap Fund - Regular - Growth          106.9
UTI Mid Cap Fund - Regular - Growth             105.3
Name: 2026-05-29 00:00:00, dtype: float64
```
```python
# CHART 1 - all 40 schemes, rebased, one panel per sub-category group
groups = {"Large Cap & Index":["Large Cap","Index","Index/ETF"], "Mid / Large&Mid / Flexi / Value / ELSS":["Mid Cap","Large & Mid Cap","Flexi Cap","Value","ELSS"],
          "Small Cap":["Small Cap"], "Debt (Gilt / Short / Liquid)":["Gilt","Short Duration","Liquid"]}
fig, axes = plt.subplots(2, 2, figsize=(15, 9), sharex=True)
for ax, (title, subs) in zip(axes.ravel(), groups.items()):
    codes = fm[fm.sub_category.isin(subs)].amfi_code
    for c in codes: ax.plot(reb.index, reb[c], lw=1.1, alpha=.85)
    ax.set_title(f"{title}  ({len(codes)} schemes)"); ax.axhline(100, color="k", lw=.6, ls="--")
    ax.set_ylabel("NAV rebased (start = 100)")
fig.suptitle("Chart 1 - NAV growth of all 40 schemes, Jan 2022 - May 2026", fontsize=15, fontweight="bold", y=1.0)
fig.tight_layout(); save(fig, "01_nav_trend_all_40"); plt.show()
```
**Expected output:**
```text
saved #01: 01_nav_trend_all_40.png
```
```python
# CHART 2 - market regimes: Nifty 50 with drawdown shading (2023 bull run vs 2024 correction)
n50 = bm[bm.index_name=="NIFTY50"].set_index("date").close_value
dd  = n50 / n50.cummax() - 1
fig, (a1, a2) = plt.subplots(2, 1, figsize=(13, 7), sharex=True, gridspec_kw={"height_ratios":[3,1]})
a1.plot(n50.index, n50, color=NAVY, lw=1.6); a1.set_ylabel("Nifty 50 close")
a1.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31"), color=EMERALD, alpha=.15, label="2023 bull run")
a1.axvspan(pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"), color=RED, alpha=.10, label="2024 (corrections)")
a1.legend(loc="upper left"); a1.set_title("Chart 2 - Nifty 50 and drawdown from peak")
a2.fill_between(dd.index, dd*100, 0, color=RED, alpha=.5); a2.set_ylabel("Drawdown %")
fig.tight_layout(); save(fig, "02_nifty50_regimes"); plt.show()
yr = n50.groupby(n50.index.year).agg(["first","last"]); yr["return_%"] = ((yr["last"]/yr["first"]-1)*100).round(1)
print(yr["return_%"].to_string()); print("Max drawdown Nifty 50: %.1f%% on %s" % (dd.min()*100, dd.idxmin().date()))
FINDINGS["nifty_yearly"] = yr["return_%"].to_dict(); FINDINGS["nifty_maxdd"] = round(dd.min()*100,1)
```
**Expected output:**
```text
saved #02: 02_nifty50_regimes.png
date
2022    28.3
2023    14.4
2024   -15.7
2025   -14.8
2026    -1.5
Max drawdown Nifty 50: -34.6% on 2025-12-24
```
```python
# CHART 3 - interactive Plotly version (hover shows scheme). Saved as HTML (no extra install needed)
long = reb.reset_index().melt("date", var_name="amfi_code", value_name="rebased").merge(fm[["amfi_code","scheme_name","sub_category"]], on="amfi_code")
fig3 = px.line(long, x="date", y="rebased", color="scheme_name", line_group="amfi_code", hover_data=["sub_category"],
               title="Chart 3 - Interactive NAV trend (rebased to 100) - hover / click legend to isolate a fund")
fig3.update_layout(height=620, legend=dict(font=dict(size=8)))
fig3.write_html(CH/"03_nav_trend_interactive.html"); CHARTS.append("03_nav_trend_interactive(html)"); print("saved #03 (HTML)")
fig3.show()
```
**Expected output:**
```text
saved #03 (HTML)
```

### STEP 4 – Chart 4-5: AUM growth by fund house (Task 2)
The AUM file has **9 irregular snapshot dates**, not 4 year-ends. We use the **latest snapshot available in each year** and label it honestly.

```python
aum["year"] = aum.aum_date.dt.year
latest = aum.sort_values("aum_date").groupby(["fund_house","year"]).tail(1)
print("Snapshot used per year:", latest.groupby("year").aum_date.first().dt.date.to_dict())
order = latest[latest.year==2025].sort_values("aum_lakh_crore", ascending=False).fund_house.tolist()
fig, ax = plt.subplots(figsize=(14, 6))
sns.barplot(data=latest, x="fund_house", y="aum_lakh_crore", hue="year", order=order, palette="Blues", ax=ax)
ax.set_xlabel(""); ax.set_ylabel("AUM (Rs. lakh crore)"); plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
sbi = latest[(latest.fund_house=="SBI Mutual Fund")&(latest.year==2025)].aum_lakh_crore.iloc[0]
ax.annotate(f"SBI MF: Rs.{sbi:.2f} L Cr\n(largest AMC)", xy=(0.25, sbi), xytext=(2.2, sbi*0.93), fontsize=11, fontweight="bold",
            color=NAVY, arrowprops=dict(arrowstyle="->", color=NAVY))
ax.set_title("Chart 4 - AUM by fund house, latest snapshot of each year"); ax.legend(title="Year")
fig.tight_layout(); save(fig, "04_aum_growth_by_amc"); plt.show()
```
**Expected output:**
```text
Snapshot used per year: {2022: datetime.date(2022, 9, 30), 2023: datetime.date(2023, 9, 30), 2024: datetime.date(2024, 12, 31), 2025: datetime.date(2025, 12, 31)}
saved #04: 04_aum_growth_by_amc.png
```
```python
# CHART 5 - market share at Dec-2025 + 3-year growth multiple
d25 = latest[latest.year==2025].set_index("fund_house").aum_crore
d22 = latest[latest.year==2022].set_index("fund_house").aum_crore
share = (d25/d25.sum()*100).sort_values(ascending=True)
growth = (d25/d22).reindex(share.index)
fig, (a, b) = plt.subplots(1, 2, figsize=(14, 5.5))
a.barh(share.index, share.values, color=[NAVY if i==share.index[-1] else GREY for i in share.index])
for i, v in enumerate(share.values): a.text(v+.2, i, f"{v:.1f}%", va="center")
a.set_title("Market share of top-10 AMC AUM (Dec 2025)"); a.set_xlabel("% share")
b.barh(growth.index, growth.values, color=EMERALD); b.set_title("AUM multiple, 2025 vs 2022 snapshot"); b.set_yticklabels([])
for i, v in enumerate(growth.values): b.text(v+.02, i, f"{v:.2f}x", va="center")
fig.suptitle("Chart 5 - Concentration and growth among the 10 AMCs", fontsize=14, fontweight="bold")
fig.tight_layout(); save(fig, "05_amc_share_growth"); plt.show()
print(share.sort_values(ascending=False).round(1).to_string()); print("Top-3 share: %.1f%%" % share.sort_values(ascending=False).head(3).sum())
FINDINGS["sbi_share"] = round(share.max(),1); FINDINGS["top3_share"] = round(share.sort_values(ascending=False).head(3).sum(),1)
FINDINGS["fastest_amc"] = (growth.idxmax(), round(growth.max(),2))
```
**Expected output:**
```text
saved #05: 05_amc_share_growth.png
fund_house
SBI Mutual Fund             19.9
ICICI Prudential MF         17.1
HDFC Mutual Fund            14.8
Nippon India MF             11.2
Kotak Mahindra MF            9.2
Aditya Birla Sun Life MF     7.3
UTI Mutual Fund              6.5
Axis Mutual Fund             5.6
Mirae Asset MF               4.6
DSP Mutual Fund              3.7
Top-3 share: 51.9%
```

### STEP 5 – Chart 6-7: SIP inflow time-series (Task 3)

```python
sip["month_dt"] = pd.to_datetime(sip.month + "-01")
peak = sip.loc[sip.sip_inflow_crore.idxmax()]
fig = go.Figure()
fig.add_bar(x=sip.month_dt, y=sip.sip_inflow_crore, marker_color=NAVY, name="SIP inflow (Rs. cr)")
fig.add_scatter(x=sip.month_dt, y=sip.sip_inflow_crore.rolling(3).mean(), line=dict(color=EMERALD, width=3), name="3-month average")
fig.add_annotation(x=peak.month_dt, y=peak.sip_inflow_crore, text=f"All-time high<br>Rs.{peak.sip_inflow_crore:,.0f} cr ({peak.month})",
                   showarrow=True, arrowhead=2, ax=-70, ay=-50)
fig.update_layout(title="Chart 6 - Monthly SIP inflow, Jan 2022 - Dec 2025", yaxis_title="Rs. crore", height=480, template="plotly_white")
fig.write_html(CH/"06_sip_inflow_interactive.html"); fig.show()
# static PNG twin for the PDF report
fig, ax = plt.subplots(figsize=(13, 5))
ax.bar(sip.month_dt, sip.sip_inflow_crore, width=22, color=NAVY); ax.plot(sip.month_dt, sip.sip_inflow_crore.rolling(3).mean(), color=EMERALD, lw=2.5)
ax.annotate(f"Rs.{peak.sip_inflow_crore:,.0f} cr\n{peak.month}", xy=(peak.month_dt, peak.sip_inflow_crore), xytext=(peak.month_dt-pd.Timedelta(days=330), peak.sip_inflow_crore*0.97),
            arrowprops=dict(arrowstyle="->"), fontweight="bold")
ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v,_: f"{v:,.0f}")); ax.set_ylabel("Rs. crore"); ax.set_title("Chart 6b - Monthly SIP inflow (static copy for report)")
fig.tight_layout(); save(fig, "06_sip_inflow_timeseries"); plt.show()
first, last = sip.iloc[0], sip.iloc[-1]
print(f"Jan-22 Rs.{first.sip_inflow_crore:,.0f} cr -> Dec-25 Rs.{last.sip_inflow_crore:,.0f} cr = {last.sip_inflow_crore/first.sip_inflow_crore:.2f}x ; CAGR {((last.sip_inflow_crore/first.sip_inflow_crore)**(1/3.92)-1)*100:.1f}%")
FINDINGS["sip_first"], FINDINGS["sip_last"] = int(first.sip_inflow_crore), int(last.sip_inflow_crore)
```
**Expected output:**
```text
saved #06: 06_sip_inflow_timeseries.png
Jan-22 Rs.11,517 cr -> Dec-25 Rs.31,002 cr = 2.69x ; CAGR 28.7%
```
```python
# CHART 7 - active SIP accounts and new registrations
fig, a = plt.subplots(figsize=(13, 5))
a.plot(sip.month_dt, sip.active_sip_accounts_crore, color=NAVY, lw=2.5, label="Active SIP accounts (crore)"); a.set_ylabel("crore accounts", color=NAVY)
b = a.twinx(); b.bar(sip.month_dt, sip.new_sip_accounts_lakh, width=20, color=AMBER, alpha=.5, label="New SIP registrations (lakh)"); b.set_ylabel("lakh / month", color=AMBER); b.grid(False)
a.set_title("Chart 7 - Active SIP accounts vs new monthly registrations"); fig.tight_layout(); save(fig, "07_sip_accounts"); plt.show()
print("Active SIP accounts: %.2f cr -> %.2f cr" % (sip.active_sip_accounts_crore.iloc[0], sip.active_sip_accounts_crore.iloc[-1]))
FINDINGS["sip_accts"] = (float(sip.active_sip_accounts_crore.iloc[0]), float(sip.active_sip_accounts_crore.iloc[-1]))
```
**Expected output:**
```text
saved #07: 07_sip_accounts.png
Active SIP accounts: 4.91 cr -> 9.35 cr
```

### STEP 6 – Chart 8-9: Category inflows (Task 4)

```python
cat["month_dt"] = pd.to_datetime(cat.month + "-01")
hm = cat.pivot(index="category", columns="month", values="net_inflow_crore")
hm = hm.loc[hm.sum(axis=1).sort_values(ascending=False).index]
print("Liquid = %.0f%% of all inflow -> shown separately, otherwise it washes out the colour scale" % (hm.loc["Liquid"].sum()/hm.sum().sum()*100))
hm = hm.drop(index="Liquid")
fig, ax = plt.subplots(figsize=(14, 6.5))
sns.heatmap(hm, annot=True, fmt=",.0f", cmap="RdYlGn", center=0, linewidths=.5, annot_kws={"size":7}, cbar_kws={"label":"Net inflow (Rs. crore)"}, ax=ax)
ax.set_title("Chart 8 - Net inflow by category and month, FY 2024-25 (Liquid excluded)"); ax.set_xlabel(""); ax.set_ylabel("")
fig.tight_layout(); save(fig, "08_category_heatmap"); plt.show()
tot = cat.groupby("category").net_inflow_crore.sum().sort_values(ascending=False)
fig, ax = plt.subplots(figsize=(10, 5)); top5 = tot.head(5)[::-1]
ax.barh(top5.index, top5.values, color=EMERALD)
for i, v in enumerate(top5.values): ax.text(v+100, i, f"Rs.{v:,.0f} cr", va="center")
ax.set_title("Chart 9 - Top 5 categories by FY25 net inflow"); ax.set_xlabel("Rs. crore"); fig.tight_layout(); save(fig, "09_top5_categories"); plt.show()
print(tot.round(0).to_string()); print("Negative-inflow months:", int((cat.net_inflow_crore<0).sum()), "->", cat[cat.net_inflow_crore<0].category.unique().tolist())
FINDINGS["cat_top"] = (tot.index[0], int(tot.iloc[0])); FINDINGS["cat_bottom"] = (tot.index[-1], int(tot.iloc[-1]))
FINDINGS["cat_top5_share"] = round(tot.head(5).sum()/tot[tot>0].sum()*100,1)
```
**Expected output:**
```text
Liquid = 48% of all inflow -> shown separately, otherwise it washes out the colour scale
saved #08: 08_category_heatmap.png
saved #09: 09_top5_categories.png
category
Liquid               451275.0
Sectoral/Thematic    103829.0
Flexi Cap             63989.0
Large & Mid Cap       57752.0
Short Duration        55530.0
Mid Cap               55312.0
Small Cap             46596.0
Hybrid                38868.0
Large Cap             25633.0
Value/Contra          16980.0
Gilt                  10395.0
ELSS                   6080.0
Negative-inflow months: 0 -> []
```

### STEP 7 – Chart 10-13: Investor demographics (Task 5)
Use **SIP rows only** for SIP amount; use all rows for counts.

```python
sipx = tx[tx.transaction_type=="SIP"].copy()
inv  = tx.sort_values("transaction_date").groupby("investor_id").tail(1)           # one row per investor (5,000)
ages = ["18-25","26-35","36-45","46-55","56+"]
print("Investors:", inv.investor_id.nunique(), "| SIP rows:", len(sipx))
# CHART 10 - age distribution (investors, not transactions)
cnt = inv.age_group.value_counts().reindex(ages)
fig, ax = plt.subplots(figsize=(6.5, 6.5))
ax.pie(cnt, labels=cnt.index, autopct="%1.1f%%", startangle=90, colors=sns.color_palette("Blues", 5), wedgeprops=dict(edgecolor="white"))
ax.set_title("Chart 10 - Investors by age group (n=5,000)"); save(fig, "10_age_pie"); plt.show()
print(cnt.to_string()); print("Under-36 share: %.1f%%" % (cnt[["18-25","26-35"]].sum()/cnt.sum()*100))
FINDINGS["under36"] = round(cnt[["18-25","26-35"]].sum()/cnt.sum()*100,1); FINDINGS["age_top"] = (cnt.idxmax(), round(cnt.max()/cnt.sum()*100,1))
```
**Expected output:**
```text
Investors: 5000 | SIP rows: 19716
saved #10: 10_age_pie.png
age_group
18-25     753
26-35    2033
36-45    1237
46-55     589
56+       388
Under-36 share: 55.7%
```
```python
# CHART 11 - SIP amount distribution by age (box). y-axis capped at 99th percentile for readability, outliers kept in data
fig, ax = plt.subplots(figsize=(10, 5.5))
sns.boxplot(data=sipx, x="age_group", y="amount_inr", order=ages, palette="Blues", showfliers=False, ax=ax)
ax.set_title("Chart 11 - SIP amount by age group (outliers hidden)"); ax.set_ylabel("SIP amount (Rs.)"); ax.set_xlabel("")
fig.tight_layout(); save(fig, "11_sip_box_by_age"); plt.show()
print(sipx.groupby("age_group").amount_inr.agg(["count","mean","median"]).reindex(ages).round(0).to_string())
FINDINGS["sip_mean_age"] = sipx.groupby("age_group").amount_inr.mean().round(0).to_dict()
```
**Expected output:**
```text
saved #11: 11_sip_box_by_age.png
           count     mean  median
age_group                        
18-25       2949  10953.0  5020.0
26-35       8063  10987.0  5070.0
36-45       4926  10886.0  5250.0
46-55       2300  11137.0  5136.0
56+         1478  11575.0  5420.0
```
```python
# CHART 12 - gender split (investors) and avg SIP by gender
g = inv.gender.value_counts(); gm = sipx.groupby("gender").amount_inr.mean()
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 5))
a.pie(g, labels=g.index, autopct="%1.1f%%", colors=[NAVY, EMERALD], startangle=90, wedgeprops=dict(edgecolor="white")); a.set_title("Investors by gender")
b.bar(gm.index, gm.values, color=[NAVY, EMERALD]); b.set_title("Average SIP amount (Rs.)")
for i, v in enumerate(gm.values): b.text(i, v+80, f"Rs.{v:,.0f}", ha="center")
fig.suptitle("Chart 12 - Gender split", fontsize=14, fontweight="bold"); fig.tight_layout(); save(fig, "12_gender"); plt.show()
print(g.to_string()); FINDINGS["gender"] = (g/g.sum()*100).round(1).to_dict()
```
**Expected output:**
```text
saved #12: 12_gender.png
gender
Male      3337
Female    1663
```
```python
# CHART 13 - transaction-type mix, payment mode and KYC
fig, axes = plt.subplots(1, 3, figsize=(16, 5))
t = tx.transaction_type.value_counts(); axes[0].pie(t, labels=t.index, autopct="%1.1f%%", colors=[NAVY, EMERALD, AMBER], startangle=90, wedgeprops=dict(edgecolor="white")); axes[0].set_title("Transaction type (count)")
p = tx.payment_mode.value_counts(); axes[1].bar(p.index, p.values, color=NAVY); axes[1].set_title("Payment mode")
k = tx.kyc_status.value_counts(); axes[2].bar(k.index, k.values, color=[EMERALD, AMBER]); axes[2].set_title("KYC status (transactions)")
fig.suptitle("Chart 13 - How investors transact", fontsize=14, fontweight="bold"); fig.tight_layout(); save(fig, "13_txn_mix"); plt.show()
print(t.to_string()); print((p/p.sum()*100).round(1).to_string())
FINDINGS["txn_mix"] = (t/t.sum()*100).round(1).to_dict(); FINDINGS["pay"] = (p/p.sum()*100).round(1).to_dict()
```
**Expected output:**
```text
saved #13: 13_txn_mix.png
transaction_type
SIP           19716
Lumpsum        8095
Redemption     4967
payment_mode
Net Banking    25.2
Cheque         25.1
UPI            24.9
Mandate        24.9
```

### STEP 8 – Chart 14-16: Geography (Task 6)

```python
st = sipx.groupby("state").amount_inr.agg(total="sum", n="count", avg="mean").sort_values("total")
fig, ax = plt.subplots(figsize=(10, 6))
ax.barh(st.index, st.total/1e6, color=[EMERALD if s==st.index[-1] else NAVY for s in st.index])
for i, v in enumerate(st.total/1e6): ax.text(v+.3, i, f"Rs.{v:,.1f} M", va="center", fontsize=9)
ax.set_xlabel("Total SIP amount (Rs. million)"); ax.set_title("Chart 14 - SIP amount by state"); fig.tight_layout(); save(fig, "14_sip_by_state"); plt.show()
print(st.sort_values("total", ascending=False).round(0).to_string())
FINDINGS["top_state"] = (st.index[-1], round(st.total.iloc[-1]/1e6,1)); FINDINGS["top5_state_share"] = round(st.total.tail(5).sum()/st.total.sum()*100,1)
```
**Expected output:**
```text
saved #14: 14_sip_by_state.png
                   total     n      avg
state                                  
Haryana         24233811  2220  10916.0
Madhya Pradesh  20682243  1796  11516.0
Punjab          20140064  1792  11239.0
Telangana       18620216  1656  11244.0
Tamil Nadu      18404368  1642  11209.0
Gujarat         18378904  1653  11119.0
Karnataka       17696903  1620  10924.0
Uttar Pradesh   17534858  1625  10791.0
West Bengal     17495769  1638  10681.0
Rajasthan       16544233  1499  11037.0
Maharashtra     16445629  1499  10971.0
Delhi           11056493  1076  10276.0
```
```python
tier = sipx.groupby("city_tier").amount_inr.agg(total="sum", n="count", avg="mean"); itier = inv.city_tier.value_counts()
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 5))
a.pie(tier.total, labels=tier.index, autopct="%1.1f%%", colors=[NAVY, EMERALD], startangle=90, wedgeprops=dict(edgecolor="white")); a.set_title("SIP amount by city tier")
b.bar(tier.index, tier.avg, color=[NAVY, EMERALD]); b.set_title("Average SIP (Rs.)")
for i, v in enumerate(tier.avg): b.text(i, v+60, f"Rs.{v:,.0f}", ha="center")
fig.suptitle("Chart 15 - T30 vs B30", fontsize=14, fontweight="bold"); fig.tight_layout(); save(fig, "15_t30_b30"); plt.show()
print(tier.round(0).to_string()); print(itier.to_string())
FINDINGS["tier_share"] = (tier.total/tier.total.sum()*100).round(1).to_dict(); FINDINGS["tier_avg"] = tier.avg.round(0).to_dict()
```
**Expected output:**
```text
saved #15: 15_t30_b30.png
               total      n      avg
city_tier                           
B30         72304870   6593  10967.0
T30        144928621  13123  11044.0
city_tier
T30    3335
B30    1665
```
```python
# CHART 16 - state x age heatmap of average SIP (shows where high-ticket SIPs sit)
h = sipx.pivot_table(index="state", columns="age_group", values="amount_inr", aggfunc="mean")[ages]
fig, ax = plt.subplots(figsize=(9, 6)); sns.heatmap(h, annot=True, fmt=",.0f", cmap="Blues", ax=ax, cbar_kws={"label":"Avg SIP (Rs.)"})
ax.set_title("Chart 16 - Average SIP amount: state x age group"); ax.set_ylabel(""); ax.set_xlabel(""); fig.tight_layout(); save(fig, "16_state_age_heatmap"); plt.show()
```
**Expected output:**
```text
saved #16: 16_state_age_heatmap.png
```

### STEP 9 – Chart 17: Folio growth (Task 7)

```python
fol["month_dt"] = pd.to_datetime(fol.month + "-01")
fig, ax = plt.subplots(figsize=(13, 5.5))
ax.stackplot(fol.month_dt, fol.equity_folios_crore, fol.debt_folios_crore, fol.hybrid_folios_crore, fol.others_folios_crore,
             labels=["Equity","Debt","Hybrid","Others"], colors=[NAVY, GREY, AMBER, EMERALD], alpha=.85)
ax.plot(fol.month_dt, fol.total_folios_crore, color="k", lw=1.5, marker="o", ms=4, label="Total")
f0, f1 = fol.iloc[0], fol.iloc[-1]
ax.annotate(f"{f0.total_folios_crore:.2f} cr", (f0.month_dt, f0.total_folios_crore), xytext=(10,15), textcoords="offset points", fontweight="bold")
ax.annotate(f"{f1.total_folios_crore:.2f} cr", (f1.month_dt, f1.total_folios_crore), xytext=(-55,10), textcoords="offset points", fontweight="bold")
ax.set_ylabel("Folios (crore)"); ax.set_title("Chart 17 - Industry folio count (21 irregular snapshots, not monthly)"); ax.legend(loc="upper left", ncol=5)
fig.tight_layout(); save(fig, "17_folio_growth"); plt.show()
print(f"{f0.total_folios_crore} -> {f1.total_folios_crore} crore  =  {f1.total_folios_crore/f0.total_folios_crore:.2f}x ; equity share {f1.equity_folios_crore/f1.total_folios_crore*100:.1f}%")
FINDINGS["folio"] = (float(f0.total_folios_crore), float(f1.total_folios_crore), round(f1.equity_folios_crore/f1.total_folios_crore*100,1))
```
**Expected output:**
```text
saved #17: 17_folio_growth.png
13.26 -> 26.12 crore  =  1.97x ; equity share 70.0%
```

### STEP 10 – Chart 18: Return correlation matrix (Task 8)
10 funds chosen to span categories. Correlate **daily returns, never NAV levels** (levels give fake high correlation).

```python
ten = [119552,125497,120504,118633,119093, 119094,120842,102886, 119599,149324]     # large caps, mid caps, small caps
labels = {c: fm.set_index("amfi_code").scheme_name[c].replace(" Fund","").replace(" - Direct Plan - Growth","").replace(" - Regular Plan - Growth","").replace(" - Direct - Growth","").replace(" - Regular - Growth","") for c in ten}
ret = piv[ten].pct_change().dropna().rename(columns=labels)
corr = ret.corr()
fig, ax = plt.subplots(figsize=(10, 8))
sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, square=True, ax=ax, annot_kws={"size":8})
ax.set_title("Chart 18 - Correlation of daily returns (10 funds)"); fig.tight_layout(); save(fig, "18_correlation_matrix"); plt.show()
off = corr.where(~np.eye(len(corr), dtype=bool)).stack()
print("Mean pairwise corr: %.3f | max %.3f (%s) | min %.3f (%s)" % (off.mean(), off.max(), off.idxmax(), off.min(), off.idxmin()))
FINDINGS["corr"] = (round(off.mean(),3), round(off.max(),3), round(off.min(),3))
```
**Expected output:**
```text
saved #18: 18_correlation_matrix.png
Mean pairwise corr: -0.001 | max 0.052 (('Nippon India Large Cap', 'UTI Mid Cap')) | min -0.081 (('UTI Mid Cap', 'DSP Small Cap'))
```

### STEP 11 – Chart 19: Sector allocation (Task 9)

```python
fh = hold.merge(fm[["amfi_code","scheme_name"]], on="amfi_code")
fh["w_mv"] = fh.market_value_cr
sec_w  = (fh.groupby(["amfi_code","sector"]).weight_pct.sum().unstack(fill_value=0).mean()   # per-fund sector weight, 0 if not held
          .sort_values(ascending=False))                                                  # -> averages sum to 100%
sec_mv = fh.groupby("sector").market_value_cr.sum().sort_values(ascending=False)       # rupee-weighted
fig, (a, b) = plt.subplots(1, 2, figsize=(15, 6.5))
for ax, s, t in [(a, sec_mv, "By market value (Rs. cr)"), (b, sec_w, "By average fund weight (%)")]:
    ax.pie(s, labels=None, startangle=90, colors=sns.color_palette("tab20", len(s)), wedgeprops=dict(width=.42, edgecolor="white"))
    ax.set_title(t); ax.legend([f"{k} {v/s.sum()*100:.1f}%" for k, v in s.items()], loc="center left", bbox_to_anchor=(1, .5), fontsize=8)
fig.suptitle("Chart 19 - Sector allocation across 34 equity funds (Dec 2025)", fontsize=14, fontweight="bold"); fig.tight_layout(); save(fig, "19_sector_donut"); plt.show()
print(sec_w.round(2).to_string()); print("check: sum of avg weights =", round(sec_w.sum(),2)); print("Equity funds with holdings:", fh.amfi_code.nunique(), "| unique stocks:", fh.stock_symbol.nunique())
FINDINGS["sector_top"] = (sec_w.index[0], round(sec_w.iloc[0],2)); FINDINGS["sector_top3"] = round(sec_w.head(3).sum(),1)
FINDINGS["stock_overlap"] = fh.groupby("stock_symbol").amfi_code.nunique().sort_values(ascending=False).head(3).to_dict()
```
**Expected output:**
```text
saved #19: 19_sector_donut.png
sector
Banking           19.18
IT                13.40
Pharma            11.98
Automobile         9.52
Utilities          7.81
FMCG               6.74
Infrastructure     5.65
Diversified        4.98
Telecom            4.28
Consumer Goods     3.75
NBFC               3.50
Energy             3.47
Cement             3.09
Paints             2.64
check: sum of avg weights = 100.0
Equity funds with holdings: 34 | unique stocks: 30
```

### STEP 12 – Chart 20: Monthly transaction volume and risk-return preview

```python
mv = tx.assign(ym=tx.transaction_date.dt.to_period("M").dt.to_timestamp()).pivot_table(index="ym", columns="transaction_type", values="tx_id", aggfunc="count").fillna(0)
fig, (a, b) = plt.subplots(2, 1, figsize=(13, 8.5))
mv.plot(ax=a, color=[AMBER, NAVY, EMERALD], lw=2.2); a.set_title("Chart 20a - Monthly transaction count by type"); a.set_xlabel(""); a.set_ylabel("transactions")
d = nav.assign(r=nav.groupby("amfi_code").nav.pct_change()).dropna()
rs = d.groupby("sub_category").r.agg(["mean","std"]); rs["ann_ret_%"] = rs["mean"]*252*100; rs["ann_vol_%"] = rs["std"]*np.sqrt(252)*100
b.scatter(rs["ann_vol_%"], rs["ann_ret_%"], s=110, color=NAVY)
for k, r in rs.iterrows(): b.annotate(k, (r["ann_vol_%"], r["ann_ret_%"]), xytext=(5,5), textcoords="offset points", fontsize=8)
b.set_xlabel("Annualised volatility %"); b.set_ylabel("Annualised mean return %"); b.set_title("Chart 20b - Risk vs return by sub-category (preview of Day 4)")
fig.tight_layout(); save(fig, "20_volume_and_riskreturn"); plt.show()
print(rs[["ann_ret_%","ann_vol_%"]].round(1).sort_values("ann_vol_%").to_string())
print("Busiest month:", mv.sum(axis=1).idxmax().strftime("%b-%Y"), int(mv.sum(axis=1).max()), "| quietest:", mv.sum(axis=1).idxmin().strftime("%b-%Y"), int(mv.sum(axis=1).min()))
FINDINGS["rs"] = rs[["ann_ret_%","ann_vol_%"]].round(1).to_dict("index")
```
**Expected output:**
```text
saved #20: 20_volume_and_riskreturn.png
                 ann_ret_%  ann_vol_%
sub_category                         
Liquid                 6.4        0.5
Short Duration         4.3        3.9
Gilt                   5.3        4.0
Index                 17.0       12.8
Index/ETF             15.1       13.0
Large Cap             16.5       14.1
Value                 16.4       15.2
Large & Mid Cap       20.8       15.4
Flexi Cap             21.8       15.8
ELSS                  28.3       17.7
Mid Cap               18.8       18.6
Small Cap             16.4       25.2
Busiest month: Jan-2025 2020 | quietest: Feb-2025 1754
```

### STEP 13 – Data reality checks (do NOT skip: these protect Day 4)
An analyst must test whether the data behaves like real markets *before* building risk metrics on it.

```python
# CHECK A - is Regular vs Direct of the SAME fund correlated? (real world: ~0.99)
fr = piv.pct_change().dropna()
pairs = [(119551,119552,"SBI Bluechip"),(100016,125497,"HDFC Top 100"),(120503,120504,"ICICI Bluechip"),(118632,118633,"Nippon Large Cap"),(119092,119093,"Axis Bluechip")]
for r, d, n in pairs: print(f"{n:18} Regular vs Direct daily-return corr = {fr[r].corr(fr[d]):+.3f}   (real funds: ~ +0.99)")
# CHECK B - fund vs benchmark correlation across all 40 funds
bmr = bm.pivot(index="date", columns="index_name", values="close_value").pct_change().dropna()
cb = fr.corrwith(bmr["NIFTY100"])
print(f"\nFund vs Nifty 100: mean corr {cb.mean():+.3f}, min {cb.min():+.3f}, max {cb.max():+.3f}   (real equity funds: +0.85 to +0.98)")
print(f"Nifty 50 vs Nifty 100 corr: {bmr.NIFTY50.corr(bmr.NIFTY100):+.3f}   (real: ~ +0.99)")
fig, ax = plt.subplots(figsize=(9, 4.8)); ax.hist(cb, bins=15, color=NAVY, edgecolor="white")
ax.axvline(0.9, color=RED, ls="--"); ax.text(0.62, ax.get_ylim()[1]*.9, "typical real-world\nfund vs Nifty 100", color=RED)
ax.set_xlim(-0.2, 1.0); ax.set_xlabel("Correlation of fund daily returns with Nifty 100"); ax.set_ylabel("# funds")
ax.set_title("Chart 21 - Data reality check: funds do not co-move with the market"); fig.tight_layout(); save(fig, "21_reality_check_corr"); plt.show()
FINDINGS["reg_dir_corr"] = round(float(np.mean([fr[r].corr(fr[d]) for r,d,_ in pairs])),3); FINDINGS["fund_vs_n100"] = (round(cb.mean(),3), round(cb.min(),3), round(cb.max(),3))
# CHECK C - Haryana effect (Day 2 moved 873 Gurugram rows from Delhi to Haryana)
gg = sipx[sipx.city=="Gurugram"]; print(f"\nGurugram SIP rows: {len(gg)} = {len(gg)/len(sipx[sipx.state=='Haryana'])*100:.0f}% of Haryana SIP rows; Haryana without Gurugram: Rs.{(sipx[(sipx.state=='Haryana')&(sipx.city!='Gurugram')].amount_inr.sum()/1e6):.1f} M")
```
**Expected output:**
```text
SBI Bluechip       Regular vs Direct daily-return corr = -0.007   (real funds: ~ +0.99)
HDFC Top 100       Regular vs Direct daily-return corr = +0.047   (real funds: ~ +0.99)
ICICI Bluechip     Regular vs Direct daily-return corr = -0.014   (real funds: ~ +0.99)
Nippon Large Cap   Regular vs Direct daily-return corr = +0.000   (real funds: ~ +0.99)
Axis Bluechip      Regular vs Direct daily-return corr = -0.003   (real funds: ~ +0.99)
Fund vs Nifty 100: mean corr -0.002, min -0.052, max +0.053   (real equity funds: +0.85 to +0.98)
Nifty 50 vs Nifty 100 corr: -0.051   (real: ~ +0.99)
saved #21: 21_reality_check_corr.png
Gurugram SIP rows: 1307 = 59% of Haryana SIP rows; Haryana without Gurugram: Rs.9.3 M
```

### STEP 14 – Final verification and the data-driven findings dictionary

```python
print(f"Charts saved: {len(CHARTS)}  ->  target is 15+  ->  {'PASS' if len(CHARTS) >= 15 else 'FAIL'}")
for c in CHARTS: print("  ", c)
import pprint; pprint.pprint(FINDINGS, width=110)
```
**Expected output:**
```text
Charts saved: 21  ->  target is 15+  ->  PASS
   01_nav_trend_all_40
   02_nifty50_regimes
   03_nav_trend_interactive(html)
   04_aum_growth_by_amc
   05_amc_share_growth
   06_sip_inflow_timeseries
   07_sip_accounts
   08_category_heatmap
   09_top5_categories
   10_age_pie
   11_sip_box_by_age
   12_gender
   13_txn_mix
   14_sip_by_state
   15_t30_b30
   16_state_age_heatmap
   17_folio_growth
   18_correlation_matrix
   19_sector_donut
   20_volume_and_riskreturn
   21_reality_check_corr
... (truncated)
```

### STEP 15 – Write the 10 findings (30 min) → this is deliverable "EDA_Findings"
Add a **Markdown cell** at the bottom of the notebook (`+ Markdown`) and paste this. Each finding = 1 insight sentence + the chart that supports it:

1. **Every scheme grew, but unevenly** – rebased NAV ranges from 105 (UTI Mid Cap) to 349 (ICICI Pru Midcap); debt funds stay between 121 and 136. *(Charts 1, 3)*
2. **The Nifty 50 series does not follow the real market** – +28.3% (2022), +14.4% (2023), −15.7% (2024), −14.8% (2025), max drawdown −34.6% on 24-Dec-2025, while equity funds rose 2–3×. *(Chart 2)*
3. **AMC AUM is concentrated** – SBI 19.9% of top-10 AUM (Rs.12.50 L Cr); top 3 = 51.9%; Mirae grew fastest (2.69×). *(Charts 4, 5)*
4. **SIP inflow grew 2.69×** – Rs.11,517 cr → Rs.31,002 cr (≈28.7% a year); active SIP accounts 4.91 cr → 9.35 cr. *(Charts 6, 7)*
5. **Liquid funds are 48% of FY25 category inflow**; among the rest Sectoral/Thematic leads (Rs.1.04 lakh cr); ELSS is lowest (Rs.6,080 cr); no negative months. *(Charts 8, 9)*
6. **Investors are young and male-skewed** – 55.7% under 36 (26–35 alone 40.7%); 66.7% male. Average SIP is flat across ages (Rs.10.9k–11.6k); median ≈ Rs.5k, so amounts are right-skewed. *(Charts 10–12)*
7. **Haryana tops SIP amount only because of Gurugram** – Rs.24.2 M, but 59% of its SIP rows are Gurugram; without them Rs.9.3 M. T30 = 66.7% of SIP amount and 66.7% of investors, so average SIP is identical (Rs.11,044 vs Rs.10,967). *(Charts 14–16)*
8. **Folios nearly doubled** – 13.26 cr → 26.12 cr (1.97×); equity = 70%. *(Chart 17)*
9. **Portfolios lean on Banking, IT, Pharma** – 19.18%, 13.40%, 11.98% (44.6% together); BHARTIARTL is held by 15 of 34 equity funds. *(Chart 19)*
10. **Risk-return** – ELSS best (28.3% return / 17.7% vol); Small Cap highest volatility (25.2%) with only 16.4% return; Liquid 0.5% vol. *(Chart 20)*

**CRITICAL data-quality finding (put it in a box on top):** daily returns are uncorrelated across funds (mean −0.001), Regular vs Direct of the same fund +0.005 (real ≈ 0.99), fund vs Nifty 100 −0.002 (real 0.85–0.98). The series are independent simulations. **Impact on Day 4:** Beta ≈ 0 and regression alpha ≈ the whole return. Compute it as the task says, but state this limitation and keep the simplified alpha (3yr − benchmark 3yr) as a second column. Do not claim any fund "generates alpha".

> **Honesty rule for the report:** the numbers above describe *this dataset*. Write "in this dataset, the Nifty 50 fell 15.7% in 2024", never "the Nifty fell 15.7% in 2024".

---
## PART C – Export, report, Git

### STEP 16 – Verify the 20+ chart requirement (5 min)
Last cell of the notebook already prints `Charts saved: 21 -> target is 15+ -> PASS`. Then in the terminal:
```bash
ls reports/charts | wc -l          # expect 22 (20 PNG + 2 interactive HTML)
ls reports/charts
```
Expect files `01_nav_trend_all_40.png … 21_reality_check_corr.png`, plus `03_nav_trend_interactive.html` and `06_sip_inflow_interactive.html`.

### STEP 17 – Open the charts and eyeball each one (20 min)
Open every PNG. Fix if you see: overlapping labels, unreadable x-axis, missing title, cut-off legend. Re-run only that cell. The checklist: title ✓ axis labels with units ✓ readable fonts ✓ numbers annotated where the task says (SBI Rs.12.5 L Cr, Rs.31,002 cr, 13.26→26.12 cr).

### STEP 18 – Build the EDA report PDF (45 min)
Option 1 (recommended): use the supplied `Day3_EDA_Report.pdf` as a template: cover, executive summary table, 7 sections, one chart + 2 lines of insight per chart.
Option 2: Word → paste the 21 PNGs + the 10 findings → *Save as PDF*. Include: scope sentence, executive summary, one section per task, **limitations section** (Section 7 in the supplied PDF).

### STEP 19 – Clear outputs, re-run clean, save (10 min)
`Kernel → Restart & Run All`. Everything must pass with no red cells. Then `File → Save`.
> The notebook with all outputs is ~7 MB because charts are embedded. That is fine for GitHub (limit 100 MB).

### STEP 20 – Git commit (10 min)
```bash
git status
git add notebooks/03_eda_analysis.ipynb reports/charts reports/Day3_EDA_Report.pdf
git commit -m "Day 3: EDA complete - 21 charts + findings"
git push origin main
```
Commit message exactly: `Day 3: EDA complete - 21 charts + findings`.

---
## FINAL CHECKLIST (tick before moving to Day 4)
- [ ] Notebook runs top-to-bottom with **Restart & Run All**, 0 errors
- [ ] Step 2 shows `OK` for all 10 datasets (row counts match)
- [ ] `Charts saved: 21 ... PASS`
- [ ] 10 findings written in a Markdown cell + critical data-quality box
- [ ] `reports/charts/` has all PNGs (and the 2 HTML charts)
- [ ] `Day3_EDA_Report.pdf` includes the limitations section
- [ ] Commit `Day 3: EDA complete - 21 charts + findings` pushed

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `FileNotFoundError: clean_*.csv` | Day 2 not finished or the notebook ran from the wrong folder – check `ROOT` printed in Step 1 ends with your project folder |
| `KeyError: 'transaction_date'` or `'txn_date'` | Step 2 already handles both; if it still fails, run `print(tx.columns.tolist())` and rename your date column to `transaction_date` |
| `KeyError: 'bm_date'` / `'aum_date'` | your clean CSV kept the old name `date`; replace `bm_date` / `aum_date` with `date` in Step 2 only |
| Plotly chart shows blank in VS Code | open the saved `.html` file in your browser instead |
| `ModuleNotFoundError: plotly` | wrong kernel – select `bluestock` (top right) and re-run A2 |
| Heatmap annotations overlap | in Step 6 change `figsize=(14, 6.5)` to `(16, 7)` |
| Different numbers from this guide | you re-cleaned the data differently on Day 2; compare Step 2 row counts first, then Gurugram remap (873 rows) |
| `database is locked` / OneDrive sync errors saving PNGs | pause OneDrive sync, rerun the cell |
| Notebook shows `/home/claude/...` paths | stale saved output – Clear All Outputs, then Run All |

## Look-ahead: Day 4 (Fund Performance Analytics)
You will reuse `piv` (NAV pivot), `fr` (daily returns) and `bmr` (benchmark returns) from Steps 3 and 13. Expect Beta ≈ 0 – that is a data property you already documented, not a bug in your code.
