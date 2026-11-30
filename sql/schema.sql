-- Bluestock MF Analytics Platform | Day 2 | SQLite star schema
PRAGMA foreign_keys = ON;
DROP TABLE IF EXISTS fact_benchmark; DROP TABLE IF EXISTS fact_folio; DROP TABLE IF EXISTS fact_category_inflow;
DROP TABLE IF EXISTS fact_sip_industry; DROP TABLE IF EXISTS fact_aum; DROP TABLE IF EXISTS fact_portfolio;
DROP TABLE IF EXISTS fact_performance; DROP TABLE IF EXISTS fact_transactions; DROP TABLE IF EXISTS fact_nav;
DROP TABLE IF EXISTS dim_investor; DROP TABLE IF EXISTS dim_date; DROP TABLE IF EXISTS dim_fund;

CREATE TABLE dim_fund (
  amfi_code INTEGER PRIMARY KEY, fund_house TEXT NOT NULL, scheme_name TEXT NOT NULL UNIQUE,
  category TEXT NOT NULL CHECK (category IN ('Equity','Debt','Hybrid')),
  sub_category TEXT NOT NULL, plan TEXT NOT NULL CHECK (plan IN ('Regular','Direct')),
  launch_date DATE, benchmark TEXT, expense_ratio_pct REAL CHECK (expense_ratio_pct BETWEEN 0.1 AND 2.5),
  exit_load_pct REAL, min_sip_amount INTEGER, min_lumpsum_amount INTEGER, fund_manager TEXT,
  risk_category TEXT, sebi_category_code TEXT);

CREATE TABLE dim_date (
  date_id INTEGER PRIMARY KEY, date DATE NOT NULL UNIQUE, year INTEGER, quarter INTEGER, month INTEGER,
  month_name TEXT, year_month TEXT, day_of_week INTEGER, is_weekday INTEGER, is_month_end INTEGER, fiscal_year TEXT);

CREATE TABLE dim_investor (
  investor_id TEXT PRIMARY KEY, state TEXT, city TEXT, city_tier TEXT CHECK (city_tier IN ('T30','B30')),
  age_group TEXT, gender TEXT, annual_income_lakh REAL, latest_kyc_status TEXT, first_txn_date DATE, txn_count INTEGER);

CREATE TABLE fact_nav (
  amfi_code INTEGER NOT NULL REFERENCES dim_fund(amfi_code), nav_date DATE NOT NULL REFERENCES dim_date(date),
  nav REAL NOT NULL CHECK (nav > 0), daily_return_pct REAL, is_imputed INTEGER DEFAULT 0,
  PRIMARY KEY (amfi_code, nav_date));

CREATE TABLE fact_transactions (
  tx_id INTEGER PRIMARY KEY, investor_id TEXT NOT NULL REFERENCES dim_investor(investor_id),
  amfi_code INTEGER NOT NULL REFERENCES dim_fund(amfi_code), txn_date DATE NOT NULL REFERENCES dim_date(date),
  transaction_type TEXT NOT NULL CHECK (transaction_type IN ('SIP','Lumpsum','Redemption')),
  amount_inr INTEGER NOT NULL CHECK (amount_inr > 0), payment_mode TEXT,
  kyc_status TEXT CHECK (kyc_status IN ('Verified','Pending')),
  is_weekend_txn INTEGER, sip_below_min_flag INTEGER);

CREATE TABLE fact_performance (
  amfi_code INTEGER PRIMARY KEY REFERENCES dim_fund(amfi_code), as_of_date DATE, return_1yr_pct REAL,
  return_3yr_pct REAL, return_5yr_pct REAL, benchmark_3yr_pct REAL, alpha REAL, beta REAL, sharpe_ratio REAL,
  sortino_ratio REAL, std_dev_ann_pct REAL, max_drawdown_pct REAL, aum_crore INTEGER, expense_ratio_pct REAL,
  morningstar_rating INTEGER, risk_grade TEXT, neg_sharpe_flag INTEGER, expense_range_flag INTEGER, anomaly_note TEXT);

CREATE TABLE fact_portfolio (
  amfi_code INTEGER NOT NULL REFERENCES dim_fund(amfi_code), stock_symbol TEXT NOT NULL, stock_name TEXT, sector TEXT,
  weight_pct REAL, market_value_cr REAL, current_price_inr REAL, portfolio_date DATE,
  PRIMARY KEY (amfi_code, stock_symbol, portfolio_date));

CREATE TABLE fact_aum (
  fund_house TEXT NOT NULL, aum_date DATE NOT NULL, aum_lakh_crore REAL, aum_crore INTEGER, num_schemes INTEGER,
  PRIMARY KEY (fund_house, aum_date));

CREATE TABLE fact_sip_industry (
  month TEXT PRIMARY KEY, month_start DATE, sip_inflow_crore INTEGER, active_sip_accounts_crore REAL,
  new_sip_accounts_lakh REAL, sip_aum_lakh_crore REAL, yoy_growth_pct REAL);

CREATE TABLE fact_category_inflow (
  month TEXT NOT NULL, category TEXT NOT NULL, net_inflow_crore REAL, fiscal_year TEXT, PRIMARY KEY (month, category));

CREATE TABLE fact_folio (
  month TEXT PRIMARY KEY, month_start DATE, total_folios_crore REAL, equity_folios_crore REAL, debt_folios_crore REAL,
  hybrid_folios_crore REAL, others_folios_crore REAL);

CREATE TABLE fact_benchmark (
  index_name TEXT NOT NULL, bm_date DATE NOT NULL, close_value REAL NOT NULL CHECK (close_value > 0),
  daily_return_pct REAL, PRIMARY KEY (index_name, bm_date));

CREATE INDEX idx_nav_date ON fact_nav(nav_date);
CREATE INDEX idx_txn_code ON fact_transactions(amfi_code);
CREATE INDEX idx_txn_date ON fact_transactions(txn_date);
CREATE INDEX idx_txn_investor ON fact_transactions(investor_id);
CREATE INDEX idx_port_sector ON fact_portfolio(sector);
CREATE INDEX idx_bm_date ON fact_benchmark(bm_date);
CREATE INDEX idx_inv_state ON dim_investor(state);
