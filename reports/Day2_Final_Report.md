# Day 2 Final Report – Data Cleaning & SQL Database Design
**Project:** Bluestock Fintech – Mutual Fund Analytics Platform | **Phase:** Day 2 of 7 | **Prepared:** 30 Nov 2026

## 1. Executive summary
All 10 datasets were profiled, cleaned and loaded into a 12-table SQLite star schema (`bluestock_mf.db`, 9.4 MB). Every table's row count matches its source file, **0 foreign-key violations**, SQLite integrity check = `ok`. 12 analytical SQL queries run successfully. The data was largely structurally clean (no nulls, duplicates or invalid NAVs), but **7 data-quality issues** were found and handled explicitly (Section 3).

## 2. Scope delivered
| Deliverable | File | Status |
|---|---|---|
| 10 clean CSVs (+2 dimension CSVs) | `data/processed/` | Done |
| SQLite database | `data/db/bluestock_mf.db` | Done – 12 tables, 7 indexes |
| Schema DDL | `sql/schema.sql` | Done – PK/FK/CHECK constraints |
| Analytical queries | `sql/queries.sql` (12) + `reports/query_results.txt` | Done |
| Data dictionary | `sql/data_dictionary.md` | Done – every column |
| Pipeline | `scripts/etl_pipeline.py` | Done – one-command, logged |
| QA evidence | `reports/data_quality_log.csv`, `load_verification.csv` | Done |

## 3. Data-quality findings
| # | Dataset | Finding | Rows | Treatment |
|---|---|---|---|---|
| 1 | holdings | `09_portfolio_holdings 1.csv` is byte-identical to the original | 322 | second file ignored |
| 2 | transactions | Gurugram recorded under both Delhi and Haryana | 873 | corrected to Haryana |
| 3 | transactions | Transactions dated Sat/Sun | 9,231 (28 %) | kept, `is_weekend_txn` flag |
| 4 | transactions | SIPs below scheme minimum Rs.500 (min Rs.400) | 880 | kept, `sip_below_min_flag` |
| 5 | transactions | Investors with both Verified and Pending KYC | 1,974 | per-txn status kept; latest status in `dim_investor` |
| 6 | performance | Liquid funds show Sharpe up to 7.68 (std dev 0.5 %) | 3 | kept, `anomaly_note`; recompute in Day 4 |
| 7 | aum / folio | AUM has 9 irregular dates; folio has 21 irregular snapshots | – | documented; no gap-filling |

**Checks that passed with zero issues:** duplicate keys, null values, NAV ≤ 0, NAV gaps (all 40 funds have all 1,150 business days, 0 forward-filled), daily return outliers (max |6.5 %|), unknown AMFI codes, expense ratio range (0.55–1.64 %), transaction types/KYC values, holdings weights (all = 100 ± 0.02 %), benchmark duplicates, AUM unit consistency, folio totals.
**Other notes:** transactions cover only Jan-2024 → May-2025 (shorter than 4.5 yrs of NAV); 3 inflow categories (Value/Contra, Sectoral/Thematic, Hybrid) have no scheme in fund_master; `alpha` in the source is `3Y return − benchmark 3Y`, not regression alpha.

## 4. Database design
**Dimensions:** dim_fund (40), dim_date (1,612), dim_investor (5,000).
**Facts:** fact_nav (46,000), fact_transactions (32,778), fact_performance (40), fact_portfolio (322), fact_aum (90), fact_sip_industry (48), fact_category_inflow (144), fact_folio (21), fact_benchmark (8,050).
Integrity: PKs everywhere (composite on time series), 12 FK relationships, CHECK constraints (NAV > 0, amount > 0, ER 0.1–2.5, enum values), indexes on amfi_code, dates, investor_id, sector, state.

## 5. Load verification
All 10 source-backed tables: **MATCH**. `PRAGMA foreign_key_check` → 0 rows. `PRAGMA integrity_check` → ok.

## 6. Key insights from the 12 queries
1. **Largest scheme by AUM:** Mirae Asset Emerging Bluechip (Rs.49,046 cr); Kotak Emerging Equity and Nippon Small Cap follow.
2. **SIP flows:** annual SIP inflow grew from Rs.1.49 lakh cr (2022) to Rs.3.36 lakh cr (2025); YoY +23.6 % (2023), +46.0 % (2024), +24.4 % (2025).
3. **AMC concentration:** SBI 19.9 %, ICICI Pru 17.1 %, HDFC 14.8 % of the 10-AMC total – the top 3 hold ~52 %.
4. **Transaction mix:** SIP = 60 % of transactions but only Rs.21.7 cr of Rs.352 cr value; Lumpsum (Rs.206 cr) dominates value. Average SIP ≈ Rs.11,018.
5. **Geography:** Haryana leads by volume (3,609 txns, partly because Gurugram/Faridabad are mapped there); Delhi is lowest (1,804).
6. **Costs:** Direct plans average 0.78 % expense ratio vs 1.51 % for Regular. In this dataset, Direct 3Y returns (14.2 %) are *lower* than Regular (15.9 %) – this contradicts real-world expectations and is likely a synthetic-data artefact (only 8 Direct funds); treat with caution.
7. **Portfolios:** Banking is the top sector (avg 19.2 % weight, held by 30 of 34 equity funds), then IT 13.4 % and Pharma 12.0 %.
8. **Category winners (3Y):** SBI Small Cap 23.4 %, Kotak Emerging Equity 18.2 %, Kotak Flexicap 15.7 %.

## 7. Limitations & next steps
- Weekend-dated transactions and sub-minimum SIPs suggest synthetic generation; analyses should state this.
- Day 4 must recompute Sharpe/Alpha/Beta from NAV (source values are pre-computed and, for liquid funds, not comparable).
- Day 3 (EDA) reads from `data/processed/` or the SQLite DB; Day 5 dashboards can connect to the same CSVs.

## 8. Reproduce
```bash
pip install -r requirements.txt
python scripts/etl_pipeline.py && python scripts/make_data_dictionary.py
```
