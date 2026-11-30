-- Bluestock MF Analytics Platform | Day 2 | 12 analytical queries (SQLite)

-- Q1. Top 5 funds by AUM (crore)
SELECT f.scheme_name, f.fund_house, p.aum_crore FROM fact_performance p JOIN dim_fund f USING(amfi_code) ORDER BY p.aum_crore DESC LIMIT 5;

-- Q2. Average NAV per month for the 5 key bluechip schemes
SELECT f.scheme_name, d.year_month, ROUND(AVG(n.nav),2) AS avg_nav FROM fact_nav n JOIN dim_date d ON d.date=n.nav_date JOIN dim_fund f USING(amfi_code)
WHERE n.amfi_code IN (119551,120503,118632,119092,120841) AND d.year_month >= '2026-01' GROUP BY f.scheme_name, d.year_month ORDER BY f.scheme_name, d.year_month;

-- Q3. SIP inflow YoY growth, calendar-year totals
SELECT substr(month,1,4) AS year, SUM(sip_inflow_crore) AS total_sip_cr,
  ROUND(100.0*(SUM(sip_inflow_crore)-LAG(SUM(sip_inflow_crore)) OVER (ORDER BY substr(month,1,4)))/LAG(SUM(sip_inflow_crore)) OVER (ORDER BY substr(month,1,4)),1) AS yoy_pct
FROM fact_sip_industry GROUP BY year ORDER BY year;

-- Q4. Transactions by state: count, total amount (Rs. crore), net investment
SELECT i.state, COUNT(*) AS txns, ROUND(SUM(t.amount_inr)/1e7,2) AS total_cr,
  ROUND(SUM(CASE WHEN t.transaction_type='Redemption' THEN -t.amount_inr ELSE t.amount_inr END)/1e7,2) AS net_cr
FROM fact_transactions t JOIN dim_investor i USING(investor_id) GROUP BY i.state ORDER BY total_cr DESC;

-- Q5. Funds with expense ratio < 1%
SELECT scheme_name, plan, expense_ratio_pct FROM dim_fund WHERE expense_ratio_pct < 1 ORDER BY expense_ratio_pct;

-- Q6. Direct vs Regular: average expense ratio and 3Y return
SELECT f.plan, COUNT(*) AS funds, ROUND(AVG(f.expense_ratio_pct),2) AS avg_er, ROUND(AVG(p.return_3yr_pct),2) AS avg_3y
FROM dim_fund f JOIN fact_performance p USING(amfi_code) WHERE f.category='Equity' GROUP BY f.plan;

-- Q7. Best fund by 3Y return within each sub-category (window function)
SELECT * FROM (SELECT f.sub_category, f.scheme_name, p.return_3yr_pct,
  RANK() OVER (PARTITION BY f.sub_category ORDER BY p.return_3yr_pct DESC) AS rnk
  FROM fact_performance p JOIN dim_fund f USING(amfi_code)) WHERE rnk=1 ORDER BY return_3yr_pct DESC;

-- Q8. Transaction-type mix and average ticket size
SELECT transaction_type, COUNT(*) AS txns, ROUND(AVG(amount_inr)) AS avg_amount, ROUND(SUM(amount_inr)/1e7,2) AS total_cr FROM fact_transactions GROUP BY transaction_type;

-- Q9. Average SIP amount by age group and city tier
SELECT i.age_group, i.city_tier, COUNT(*) AS sips, ROUND(AVG(t.amount_inr)) AS avg_sip
FROM fact_transactions t JOIN dim_investor i USING(investor_id) WHERE t.transaction_type='SIP' GROUP BY i.age_group, i.city_tier ORDER BY i.age_group, i.city_tier;

-- Q10. Monthly transaction volume with month-over-month change (CTE + LAG)
WITH m AS (SELECT d.year_month, COUNT(*) AS txns, SUM(t.amount_inr) AS amt FROM fact_transactions t JOIN dim_date d ON d.date=t.txn_date GROUP BY d.year_month)
SELECT year_month, txns, ROUND(amt/1e7,2) AS amount_cr, ROUND(100.0*(txns-LAG(txns) OVER (ORDER BY year_month))/LAG(txns) OVER (ORDER BY year_month),1) AS txn_mom_pct FROM m ORDER BY year_month;

-- Q11. AUM share of each AMC at latest snapshot
SELECT fund_house, aum_lakh_crore, ROUND(100.0*aum_lakh_crore/SUM(aum_lakh_crore) OVER (),1) AS share_pct
FROM fact_aum WHERE aum_date=(SELECT MAX(aum_date) FROM fact_aum) ORDER BY aum_lakh_crore DESC;

-- Q12. Top sector exposure across all equity portfolios (simple average weight)
SELECT sector, COUNT(DISTINCT amfi_code) AS funds_holding, ROUND(SUM(weight_pct)/(SELECT COUNT(DISTINCT amfi_code) FROM fact_portfolio),2) AS avg_weight_pct
FROM fact_portfolio GROUP BY sector ORDER BY avg_weight_pct DESC LIMIT 8;
