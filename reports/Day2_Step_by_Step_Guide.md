# Day 2 – Data Cleaning + SQL Database Design: Complete Step-by-Step Guide

**Goal:** turn the 10 raw CSVs into 10 clean CSVs and a normalised SQLite star schema, then prove it works with 10+ SQL queries.
**Time budget:** 7–8 h. **Deliverables:** 10 clean CSVs, `bluestock_mf.db`, `schema.sql`, `queries.sql`, `data_dictionary.md`.
Every number in "Expected output" below comes from running this on your actual files, so you can check yourself.

---
## STEP 0 – Setup (15 min)
```bash
cd bluestock_mf_capstone
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```
Put the 10 raw CSVs in `data/raw/` with clean names (`01_fund_master.csv` … `10_benchmark_indices.csv`).
**Trap:** you uploaded `09_portfolio_holdings.csv` **twice** (`... 1.csv` is byte-identical). Keep only one.
**Check:** `ls data/raw` shows exactly 10 files.

## STEP 1 – Create a notebook `notebooks/02_data_cleaning.ipynb` (5 min)
First cell – paths via `pathlib` (never hard-code `C:\...`):
```python
from pathlib import Path
import pandas as pd, numpy as np
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
RAW, PROC = ROOT/"data/raw", ROOT/"data/processed"; PROC.mkdir(parents=True, exist_ok=True)
```
Create a helper to log every check – this becomes your data-quality evidence:
```python
DQ = []
def dq(ds, check, n, action): DQ.append((ds, check, int(n), action)); print(f"{ds:13}{check:50}{n:>6}  {action}")
```

## STEP 2 – Task 1: Clean `nav_history.csv` (75 min)
```python
fm  = pd.read_csv(RAW/"01_fund_master.csv")
nav = pd.read_csv(RAW/"02_nav_history.csv", parse_dates=["date"])         # a) parse dates
nav = nav.sort_values(["amfi_code","date"])                                # b) sort
dq("nav","duplicate (code,date)", nav.duplicated(["amfi_code","date"]).sum(), "drop")
nav = nav.drop_duplicates(["amfi_code","date"])                            # c) duplicates
dq("nav","NAV <= 0", (nav.nav<=0).sum(), "remove"); nav = nav[nav.nav>0]  # d) validate
full = pd.bdate_range(nav.date.min(), nav.date.max())                      # e) forward-fill
parts=[]
for code,g in nav.groupby("amfi_code"):
    g = g.set_index("date").reindex(full)
    g["is_imputed"] = g.nav.isna().astype(int)
    g["nav"] = g.nav.ffill().bfill(); g["amfi_code"]=code
    parts.append(g.rename_axis("date").reset_index())
nav = pd.concat(parts, ignore_index=True)
nav["daily_return_pct"] = nav.groupby("amfi_code").nav.pct_change()*100
```
**Expected output:** 0 duplicates, 0 NAV ≤ 0, **0 imputed rows**, final **46,000 rows = 40 funds × 1,150 business days**, max |daily return| ≈ 6.5 % (no outliers > 10 %).
**Why 0 imputed?** The file already has every business day, so reindex+ffill is a safety net, not a repair. Say so in your report – do not claim you "fixed" holidays.
Save: `nav.to_csv(PROC/"clean_nav.csv", index=False)`

## STEP 3 – Task 2: Clean `investor_transactions.csv` (60 min)
```python
tx = pd.read_csv(RAW/"08_investor_transactions.csv")
for c in tx.select_dtypes(exclude="number"): tx[c] = tx[c].astype(str).str.strip()
tx["transaction_date"] = pd.to_datetime(tx.transaction_date, errors="coerce")
tx["transaction_type"] = tx.transaction_type.str.lower().map({"sip":"SIP","lumpsum":"Lumpsum","lump sum":"Lumpsum","redemption":"Redemption"})
tx = tx[(tx.amount_inr>0) & tx.transaction_type.notna() & tx.transaction_date.notna()]
assert tx.kyc_status.isin(["Verified","Pending"]).all()
assert tx.amfi_code.isin(fm.amfi_code).all()
```
Then the **four hidden problems** that a plain `dropna()` would miss:

| # | Problem found in your data | Rows | Action |
|---|---|---|---|
| 1 | `Gurugram` appears under **both Delhi and Haryana** | 873 | set state = Haryana |
| 2 | Transactions dated on **Saturday/Sunday** | 9,231 (28 %) | keep, add `is_weekend_txn` flag |
| 3 | SIP amounts **below the Rs.500 scheme minimum** (min Rs.400) | 880 | keep, add `sip_below_min_flag` |
| 4 | **1,974 investors have both Verified and Pending** KYC on different dates | 1,974 | keep per-txn; `dim_investor.latest_kyc_status` |
```python
tx.loc[tx.city=="Gurugram","state"] = "Haryana"
tx["is_weekend_txn"] = (tx.transaction_date.dt.dayofweek>=5).astype(int)
m = tx.merge(fm[["amfi_code","min_sip_amount"]], on="amfi_code")
tx["sip_below_min_flag"] = ((m.transaction_type=="SIP") & (m.amount_inr<m.min_sip_amount)).astype(int).values
tx.insert(0,"tx_id", range(1,len(tx)+1))
```
**Rule:** *flag, don't delete* when you cannot prove the row is wrong. Deleting 28 % of rows silently would bias every Day 3/6 analysis.
**Expected:** 32,778 rows in = 32,778 out. Date range 2024-01-01 → 2025-05-30 (note: only ~17 months, shorter than NAV history).

## STEP 4 – Task 3: Clean `scheme_performance.csv` (30 min)
```python
sp = pd.read_csv(RAW/"07_scheme_performance.csv")
num = sp.columns.difference(["scheme_name","fund_house","category","plan","risk_grade"])
sp[num] = sp[num].apply(pd.to_numeric, errors="coerce"); assert sp[num].notna().all().all()
sp["neg_sharpe_flag"]     = (sp.sharpe_ratio<0).astype(int)                # 0 found
sp["expense_range_flag"]  = (~sp.expense_ratio_pct.between(0.1,2.5)).astype(int)   # 0 found
sp["anomaly_note"] = np.where(sp.sharpe_ratio>3, "Liquid fund: std dev 0.5% inflates Sharpe", "")
```
**Expected:** 0 negative Sharpe, 0 expense outliers (range 0.55–1.64 %), **3 anomalies** – ICICI/Kotak/ABSL Liquid funds with Sharpe up to 7.68. These are mathematically valid but not comparable with equity funds; **recompute from NAV in Day 4** instead of trusting this column.
Also confirmed: `alpha = return_3yr − benchmark_3yr` for all 40 rows (this is the project's simplified definition – Day 4 will compute true regression alpha, so the numbers will differ; that is expected).

## STEP 5 – Clean the other 7 datasets (45 min)
| Dataset | Do this | Finding |
|---|---|---|
| 01 fund_master | strip text, parse `launch_date` | clean; `Index` vs `Index/ETF` sub-categories are two separate schemes – keep |
| 03 aum | check `aum_crore == aum_lakh_crore×1e5` | consistent; only **9 irregular dates**, not quarterly |
| 04 sip | add `month_start`; NaN yoy | 12 NULL `yoy_growth_pct` (2022 has no prior year) – leave NULL |
| 05 category | add Indian fiscal year | 12 months × 12 cats complete; 3 categories (Value/Contra, Sectoral/Thematic, Hybrid) don't exist in fund_master |
| 06 folio | check total = sum of parts | OK (≤ 0.01 rounding); 21 irregular snapshots, not monthly |
| 09 holdings | check weights sum to 100 | all 34 equity funds sum to 100 ± 0.02; 6 debt funds have no holdings (expected) |
| 10 benchmark | dedupe, add daily return | 7 indices × 1,150 days, clean |

## STEP 6 – Task 4: Design the star schema (60 min)
1. Draw it first on paper: **dimensions** `dim_fund`, `dim_date`, `dim_investor`; **facts** `fact_nav`, `fact_transactions`, `fact_performance`, `fact_portfolio`, `fact_aum`, `fact_sip_industry`, `fact_category_inflow`, `fact_folio`, `fact_benchmark` (12 tables).
2. Why `dim_investor`? Demographics repeat on 32,778 rows; normalising them removes redundancy and the Gurugram-type inconsistency.
3. Write `sql/schema.sql` (provided). Key rules: `INTEGER PRIMARY KEY` on codes, composite PKs on time-series (`amfi_code, nav_date`), `CHECK` constraints (`nav > 0`, `amount_inr > 0`, ER between 0.1 and 2.5, valid enum values), `REFERENCES` for every FK, `PRAGMA foreign_keys = ON`, and 7 indexes on join/filter columns.
4. **Use INTEGER amfi_code**, not TEXT as in the PDF sample, so it joins with the CSV integer column without casting.

## STEP 7 – Task 5: Load into SQLite (45 min)
```python
import sqlite3
con = sqlite3.connect(ROOT/"data/db/bluestock_mf.db")
con.executescript((ROOT/"sql/schema.sql").read_text())      # create tables first (keeps constraints!)
df.to_sql("fact_nav", con, if_exists="append", index=False) # append, NOT replace
```
**Trap:** `to_sql(if_exists="replace")` throws away your PK/FK/CHECK constraints. Always create from `schema.sql`, then `append`.
**Load order:** dim_fund → dim_date → dim_investor → everything else (FKs need parents first).
Store dates as `YYYY-MM-DD` text (SQLite has no DATE type) so `BETWEEN` and `ORDER BY` work.
Verify:
```python
con.execute("PRAGMA foreign_key_check").fetchall()      # must be []
con.execute("PRAGMA integrity_check").fetchone()        # ('ok',)
```
**Expected row counts:** dim_fund 40 · dim_date 1,612 · dim_investor 5,000 · fact_nav 46,000 · fact_transactions 32,778 · fact_performance 40 · fact_portfolio 322 · fact_aum 90 · fact_sip_industry 48 · fact_category_inflow 144 · fact_folio 21 · fact_benchmark 8,050.

## STEP 8 – Task 6: 12 SQL queries (60 min)
Open the DB in **DB Browser for SQLite** (or `sqlite3 data/db/bluestock_mf.db`) and run `sql/queries.sql` one at a time. Required five + seven extras that use JOIN, CTE, `LAG`, `RANK() OVER (PARTITION BY …)`, `CASE WHEN`. Screenshot each result for the report.

| Q | Question | Check value |
|---|---|---|
| 1 | Top 5 funds by AUM | #1 Mirae Asset Emerging Bluechip, Rs.49,046 cr |
| 2 | Avg NAV per month (5 bluechips) | Axis Bluechip May-26 avg ≈ 50.68 |
| 3 | SIP YoY growth | 2023 +23.6 %, 2024 +46.0 %, 2025 +24.4 % |
| 4 | Transactions by state | Haryana highest (3,609 txns, includes Gurugram fix) |
| 5 | Funds with ER < 1 % | 14 funds, lowest 0.55 % (Nippon Gilt) |
| 6 | Direct vs Regular | Direct ER 0.78 % vs Regular 1.51 % |
| 7 | Best 3Y fund per sub-category | Small Cap: SBI Small Cap 23.39 % |
| 8 | Txn type mix | SIP 19,716 · Lumpsum 8,095 · Redemption 4,967 |
| 9 | Avg SIP by age × tier | ≈ Rs.9.8k–12.0k |
| 10 | Monthly volume + MoM | Jan-24: 1,949 txns |
| 11 | AMC AUM share | SBI 19.9 %, ICICI 17.1 %, HDFC 14.8 % |
| 12 | Sector exposure | Banking 19.18 % avg weight |

## STEP 9 – Task 7: Data dictionary (30 min)
Run `python scripts/make_data_dictionary.py` → `sql/data_dictionary.md` (table, column, type, key, business meaning). Add the **units rule**: `_crore`, `_lakh_crore`, `_pct`.

## STEP 10 – Run everything in one command & Task 8: Git (15 min)
```bash
python scripts/etl_pipeline.py          # cleans, loads, verifies, writes reports/data_quality_log.csv
git add . && git commit -m "Day 2: Cleaned data + SQLite DB loaded" && git push origin main
```
`.gitignore` already has `*.db` – the DB is ~9 MB, but the rule says share `schema.sql` + the pipeline instead.

## FINAL CHECKLIST (tick before submitting)
- [ ] 10 clean CSVs in `data/processed/` (+ `dim_date.csv`, `dim_investor.csv`)
- [ ] `bluestock_mf.db` opens; 12 tables; `foreign_key_check` empty; `integrity_check` ok
- [ ] All row counts equal the source (table in Step 7)
- [ ] `queries.sql` – 10+ queries run with no errors; screenshots saved
- [ ] `data_dictionary.md` covers every column
- [ ] Data-quality log lists the 7 real findings (duplicate holdings file, Gurugram, weekend txns, SIP below min, mixed KYC, liquid-fund Sharpe, irregular AUM/folio dates)
- [ ] Commit message exactly `Day 2: Cleaned data + SQLite DB loaded`

## Troubleshooting
| Symptom | Cause / fix |
|---|---|
| `FOREIGN KEY constraint failed` while loading | loaded a fact before its dimension – follow the load order in Step 7 |
| `table already exists` | re-run `schema.sql`; it begins with `DROP TABLE IF EXISTS` |
| `UNIQUE constraint failed: fact_nav` | duplicates left in NAV – drop on `(amfi_code,date)` |
| Dates look like `2024-01-01 00:00:00` | convert with `.dt.strftime("%Y-%m-%d")` before `to_sql` |
| Window-function error | SQLite ≥ 3.25 needed (`python -c "import sqlite3;print(sqlite3.sqlite_version)"`) |
