# Data Dictionary - Bluestock MF Analytics Platform (SQLite)

Units: `_crore` = Rs. crore (1e7); `_lakh_crore` = Rs. lakh crore (1e12); `_pct` = percent. Generated from the live schema.


## dim_fund
Master list of 40 schemes (source 01_fund_master.csv). **Rows: 40**

| Column | Type | Key | Description |
|---|---|---|---|
| amfi_code | INTEGER | PK | AMFI scheme code (PK) |
| fund_house | TEXT |  | AMC name |
| scheme_name | TEXT |  | Official scheme name |
| category | TEXT |  | Equity / Debt |
| sub_category | TEXT |  | Large Cap, Mid Cap, Liquid, Gilt ... |
| plan | TEXT |  | Regular or Direct |
| launch_date | DATE |  | Scheme launch date |
| benchmark | TEXT |  | Official benchmark index |
| expense_ratio_pct | REAL |  | Annual expense ratio % |
| exit_load_pct | REAL |  | Exit load % |
| min_sip_amount | INTEGER |  | Minimum SIP, Rs. |
| min_lumpsum_amount | INTEGER |  | Minimum lumpsum, Rs. |
| fund_manager | TEXT |  | Primary fund manager |
| risk_category | TEXT |  | SEBI riskometer level |
| sebi_category_code | TEXT |  | Internal category code (EC01=Large Cap, EC03=Small Cap, DC01=Liquid) |

## dim_date
Calendar dimension 2022-01-01 to 2026-05-31 (derived). **Rows: 1,612**

| Column | Type | Key | Description |
|---|---|---|---|
| date_id | INTEGER | PK | YYYYMMDD key (PK) |
| date | DATE |  | Calendar date |
| year | INTEGER |  | Year |
| quarter | INTEGER |  | Calendar quarter |
| month | INTEGER |  | Month number |
| month_name | TEXT |  | Mon |
| year_month | TEXT |  | YYYY-MM |
| day_of_week | INTEGER |  | 0=Mon ... 6=Sun |
| is_weekday | INTEGER |  | 1 if Mon-Fri |
| is_month_end | INTEGER |  | 1 if last day of month |
| fiscal_year | TEXT |  | Indian FY (Apr-Mar), e.g. FY2024-25 |

## dim_investor
5,000 investors (derived from 08_investor_transactions.csv). **Rows: 5,000**

| Column | Type | Key | Description |
|---|---|---|---|
| investor_id | TEXT | PK | INV000001-INV005000 (PK) |
| state | TEXT |  | State (Gurugram corrected to Haryana) |
| city | TEXT |  | City |
| city_tier | TEXT |  | T30 / B30 (AMFI) |
| age_group | TEXT |  | 18-25, 26-35, 36-45, 46-55, 56+ |
| gender | TEXT |  | Male / Female |
| annual_income_lakh | REAL |  | Annual income, Rs. lakh |
| latest_kyc_status | TEXT |  | KYC status on the investor's latest transaction |
| first_txn_date | DATE |  | Date of first transaction (cohort key) |
| txn_count | INTEGER |  | Number of transactions |

## fact_nav
Daily NAV, 40 funds x 1,150 business days (02_nav_history.csv). **Rows: 46,000**

| Column | Type | Key | Description |
|---|---|---|---|
| amfi_code | INTEGER | PK | FK dim_fund |
| nav_date | DATE | PK | FK dim_date |
| nav | REAL |  | Net asset value, Rs. |
| daily_return_pct | REAL |  | nav_t/nav_t-1 - 1, in % (NULL on first day) |
| is_imputed | INTEGER |  | 1 if value was forward-filled |

## fact_transactions
32,778 SIP / Lumpsum / Redemption transactions (08_investor_transactions.csv). **Rows: 32,778**

| Column | Type | Key | Description |
|---|---|---|---|
| tx_id | INTEGER | PK | Surrogate key (PK) |
| investor_id | TEXT | FK -> dim_investor.investor_id | FK dim_investor |
| amfi_code | INTEGER | FK -> dim_fund.amfi_code | FK dim_fund |
| txn_date | DATE | FK -> dim_date.date | Transaction date |
| transaction_type | TEXT |  | SIP / Lumpsum / Redemption |
| amount_inr | INTEGER |  | Amount in Rs. |
| payment_mode | TEXT |  | UPI / Net Banking / Mandate / Cheque |
| kyc_status | TEXT |  | Verified / Pending at that transaction |
| is_weekend_txn | INTEGER |  | 1 if dated Sat/Sun (QA flag) |
| sip_below_min_flag | INTEGER |  | 1 if SIP < scheme minimum Rs.500 (QA flag) |

## fact_performance
Pre-computed scheme metrics, as of 2026-05-29 (07_scheme_performance.csv). **Rows: 40**

| Column | Type | Key | Description |
|---|---|---|---|
| amfi_code | INTEGER | PK | FK dim_fund (PK) |
| as_of_date | DATE |  | Metrics date |
| return_1yr_pct | REAL |  | 1-year return % |
| return_3yr_pct | REAL |  | 3-year CAGR % |
| return_5yr_pct | REAL |  | 5-year CAGR % |
| benchmark_3yr_pct | REAL |  | Benchmark 3Y CAGR % |
| alpha | REAL |  | return_3yr - benchmark_3yr (source definition) |
| beta | REAL |  | Sensitivity to market |
| sharpe_ratio | REAL |  | Risk-adjusted return (source value) |
| sortino_ratio | REAL |  | Downside-risk adjusted return |
| std_dev_ann_pct | REAL |  | Annualised std dev % |
| max_drawdown_pct | REAL |  | Worst peak-to-trough % (negative) |
| aum_crore | INTEGER |  | Scheme AUM, Rs. crore |
| expense_ratio_pct | REAL |  | Expense ratio % |
| morningstar_rating | INTEGER |  | 3-5 stars (simulated) |
| risk_grade | TEXT |  | Risk grade |
| neg_sharpe_flag | INTEGER |  | QA flag: Sharpe < 0 |
| expense_range_flag | INTEGER |  | QA flag: ER outside 0.1-2.5% |
| anomaly_note | TEXT |  | QA note, e.g. liquid-fund Sharpe |

## fact_portfolio
Top stock holdings of 34 equity funds, 2025-12-31 (09_portfolio_holdings.csv). **Rows: 322**

| Column | Type | Key | Description |
|---|---|---|---|
| amfi_code | INTEGER | PK | FK dim_fund |
| stock_symbol | TEXT | PK | NSE symbol |
| stock_name | TEXT |  | Company |
| sector | TEXT |  | Sector |
| weight_pct | REAL |  | Weight in fund % |
| market_value_cr | REAL |  | Holding value, Rs. crore |
| current_price_inr | REAL |  | Price, Rs. |
| portfolio_date | DATE | PK | Disclosure date |

## fact_aum
AMC-level AUM snapshots (03_aum_by_fund_house.csv). **Rows: 90**

| Column | Type | Key | Description |
|---|---|---|---|
| fund_house | TEXT | PK | AMC (PK part) |
| aum_date | DATE | PK | Snapshot date (PK part) |
| aum_lakh_crore | REAL |  | AUM, Rs. lakh crore |
| aum_crore | INTEGER |  | AUM, Rs. crore (= lakh crore x 100,000) |
| num_schemes | INTEGER |  | Schemes managed |

## fact_sip_industry
Monthly industry SIP data Jan-2022..Dec-2025 (04_monthly_sip_inflows.csv). **Rows: 48**

| Column | Type | Key | Description |
|---|---|---|---|
| month | TEXT | PK | YYYY-MM (PK) |
| month_start | DATE |  | First day of month |
| sip_inflow_crore | INTEGER |  | SIP inflow, Rs. crore |
| active_sip_accounts_crore | REAL |  | Active SIP accounts, crore |
| new_sip_accounts_lakh | REAL |  | New SIPs, lakh |
| sip_aum_lakh_crore | REAL |  | SIP AUM, Rs. lakh crore |
| yoy_growth_pct | REAL |  | YoY growth % (NULL for 2022) |

## fact_category_inflow
Net inflow by category, FY2024-25 (05_category_inflows.csv). **Rows: 144**

| Column | Type | Key | Description |
|---|---|---|---|
| month | TEXT | PK | YYYY-MM |
| category | TEXT | PK | Fund category |
| net_inflow_crore | REAL |  | Net inflow, Rs. crore (negative = outflow) |
| fiscal_year | TEXT |  | Indian FY |

## fact_folio
Industry folio count snapshots (06_industry_folio_count.csv). **Rows: 21**

| Column | Type | Key | Description |
|---|---|---|---|
| month | TEXT | PK | YYYY-MM (PK) |
| month_start | DATE |  | First day of month |
| total_folios_crore | REAL |  | Total folios, crore |
| equity_folios_crore | REAL |  | Equity folios |
| debt_folios_crore | REAL |  | Debt folios |
| hybrid_folios_crore | REAL |  | Hybrid folios |
| others_folios_crore | REAL |  | Other folios |

## fact_benchmark
Daily closes of 7 indices (10_benchmark_indices.csv). **Rows: 8,050**

| Column | Type | Key | Description |
|---|---|---|---|
| index_name | TEXT | PK | NIFTY50, NIFTY100, NIFTY_MIDCAP150, NIFTY500, BSE_SMALLCAP, CRISIL_LIQUID, CRISIL_GILT |
| bm_date | DATE | PK | Trading date |
| close_value | REAL |  | Closing value |
| daily_return_pct | REAL |  | Daily % change |