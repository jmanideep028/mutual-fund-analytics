# Day 1 - Data Quality Summary
_Generated 2026-11-19 20:09 by `data_ingestion.py`_

## Key findings

- Loaded **10** datasets (87,533 rows in total)
- Anomalies flagged: **8** (1 high, 0 warn, 7 info).
  - HIGH: `04_monthly_sip_inflows.yoy_growth_pct` - Missing values 12 (25.0%)
- AMFI validation: **PASS** - 100.00% of fund_master codes found in nav_history (0 missing, 0 NAV codes not in master).

## 1. Dataset inventory

| dataset | rows | columns | null_cells | duplicate_rows | anomalies | high_severity |
|---|---|---|---|---|---|---|
| 01_fund_master | 40 | 15 | 0 | 0 | 2 | 0 |
| 02_nav_history | 46000 | 3 | 0 | 0 | 1 | 0 |
| 03_aum_by_fund_house | 90 | 5 | 0 | 0 | 1 | 0 |
| 04_monthly_sip_inflows | 48 | 6 | 12 | 0 | 1 | 1 |
| 05_category_inflows | 144 | 3 | 0 | 0 | 0 | 0 |
| 06_industry_folio_count | 21 | 6 | 0 | 0 | 0 | 0 |
| 07_scheme_performance | 40 | 19 | 0 | 0 | 0 | 0 |
| 08_investor_transactions | 32778 | 13 | 0 | 0 | 1 | 0 |
| 09_portfolio_holdings | 322 | 8 | 0 | 0 | 1 | 0 |
| 10_benchmark_indices | 8050 | 3 | 0 | 0 | 1 | 0 |

## 2. Anomalies

| dataset | column | severity | issue | detail |
|---|---|---|---|---|
| 04_monthly_sip_inflows | yoy_growth_pct | HIGH | Missing values | 12 (25.0%) |
| 01_fund_master | min_sip_amount | INFO | Constant column (single value) | 500 |
| 02_nav_history | date | INFO | Dates stored as text (convert to datetime in Day 2) | range 2022-01-03 -> 2026-05-29 |
| 01_fund_master | launch_date | INFO | Dates stored as text (convert to datetime in Day 2) | range 1996-09-11 -> 2015-12-28 |
| 03_aum_by_fund_house | date | INFO | Dates stored as text (convert to datetime in Day 2) | range 2022-03-31 -> 2025-12-31 |
| 08_investor_transactions | transaction_date | INFO | Dates stored as text (convert to datetime in Day 2) | range 2024-01-01 -> 2025-05-30 |
| 09_portfolio_holdings | portfolio_date | INFO | Dates stored as text (convert to datetime in Day 2) | range 2025-12-31 -> 2025-12-31 |
| 10_benchmark_indices | date | INFO | Dates stored as text (convert to datetime in Day 2) | range 2022-01-03 -> 2026-05-29 |

## 3. Fund master snapshot (`01_fund_master`)

- Schemes (rows): **40**
- Unique **fund house** (`fund_house`): **10**
- Unique **category** (`category`): **2**
  - Equity (34), Debt (6)
- Unique **sub category** (`sub_category`): **12**
- Unique **risk grade** (`risk_category`): **5**
  - Moderate (16), High (8), Very High (6), Low (6), Moderately High (4)
- AMFI codes: 40 unique, numeric range 100016 - 149324, 0 null, 0 duplicated, 0 non-numeric, dtype `int64`

## 4. AMFI code validation (`01_fund_master` vs `02_nav_history`)

**Result: PASS**

| Check | Value |
|---|---|
| nav_history layout | long |
| Unique codes in fund_master | 40 |
| Unique codes in nav_history | 40 |
| fund_master codes missing from nav_history | 0 |
| nav_history codes not in fund_master | 0 |
| Coverage | 100.00% |
| Duplicate (code, date) rows | 0 |
| Future-dated NAV rows | 0 |
| Null / non-positive NAV rows | 0 |
| Schemes with < 30 NAV records | 0 |
| Stale schemes (last NAV > 7 days behind newest) | 0 |
| NAV date coverage | 03-Jan-2022 to 29-May-2026 |

## 5. Day 2 cleaning to-do (derived from the above)

- Cast date columns to `datetime`, numeric-as-text columns to numeric.
- Standardise inconsistent labels (case / whitespace) before any group-by.
- Decide treatment for each HIGH-severity item (drop, impute, or investigate with the data provider).
- Resolve any fund_master codes without NAV history and any orphan NAV codes before joining.
- Normalise scheme codes to one dtype (string) in every table.
