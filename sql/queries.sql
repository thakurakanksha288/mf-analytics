-- ============================================================================
-- Bluestock MF Analytics — Analytical Queries (Day 2, Task 6)
-- Run against bluestock_mf.db
-- ============================================================================

-- 1. Top 5 funds by latest AUM
SELECT f.scheme_name, f.fund_house, a.aum_cr, a.date_key
FROM fact_aum a
JOIN dim_fund f ON f.amfi_code = a.amfi_code
WHERE a.date_key = (SELECT MAX(date_key) FROM fact_aum)
ORDER BY a.aum_cr DESC
LIMIT 5;

-- 2. Average NAV per month, per fund
SELECT f.scheme_name, d.year_month, ROUND(AVG(n.nav), 2) AS avg_nav
FROM fact_nav n
JOIN dim_date d ON d.date_key = n.date_key
JOIN dim_fund f ON f.amfi_code = n.amfi_code
GROUP BY f.scheme_name, d.year_month
ORDER BY f.scheme_name, d.year_month;

-- 3. SIP YoY growth (total SIP amount collected per calendar year, and YoY %)
WITH sip_yearly AS (
    SELECT d.year, SUM(t.amount) AS total_sip
    FROM fact_transactions t
    JOIN dim_date d ON d.date_key = t.date_key
    WHERE t.transaction_type = 'SIP'
    GROUP BY d.year
)
SELECT year, total_sip,
       ROUND(100.0 * (total_sip - LAG(total_sip) OVER (ORDER BY year))
             / LAG(total_sip) OVER (ORDER BY year), 2) AS yoy_growth_pct
FROM sip_yearly
ORDER BY year;

-- 4. Transactions by state (count + total amount)
SELECT state, COUNT(*) AS txn_count, ROUND(SUM(amount), 2) AS total_amount
FROM fact_transactions
GROUP BY state
ORDER BY total_amount DESC;

-- 5. Funds with expense_ratio < 1%
SELECT f.scheme_name, f.fund_house, p.expense_ratio
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
WHERE p.expense_ratio < 1.0
ORDER BY p.expense_ratio ASC;

-- 6. Top 5 funds by 1-year trailing return
SELECT f.scheme_name, f.category, p.return_1y
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
WHERE p.return_1y IS NOT NULL
ORDER BY p.return_1y DESC
LIMIT 5;

-- 7. Category-wise average AUM (latest month) and fund count
SELECT f.category, COUNT(DISTINCT f.amfi_code) AS num_funds,
       ROUND(AVG(a.aum_cr), 2) AS avg_aum_cr
FROM fact_aum a
JOIN dim_fund f ON f.amfi_code = a.amfi_code
WHERE a.date_key = (SELECT MAX(date_key) FROM fact_aum)
GROUP BY f.category
ORDER BY avg_aum_cr DESC;

-- 8. Redemption rate per fund house: Redemption amount as % of (SIP + Lumpsum) inflow
SELECT f.fund_house,
       ROUND(SUM(CASE WHEN t.transaction_type = 'Redemption' THEN t.amount ELSE 0 END), 2) AS redemptions,
       ROUND(SUM(CASE WHEN t.transaction_type IN ('SIP','Lumpsum') THEN t.amount ELSE 0 END), 2) AS inflows,
       ROUND(100.0 * SUM(CASE WHEN t.transaction_type = 'Redemption' THEN t.amount ELSE 0 END)
             / NULLIF(SUM(CASE WHEN t.transaction_type IN ('SIP','Lumpsum') THEN t.amount ELSE 0 END), 0), 2) AS redemption_pct
FROM fact_transactions t
JOIN dim_fund f ON f.amfi_code = t.amfi_code
GROUP BY f.fund_house
ORDER BY redemption_pct DESC;

-- 9. KYC status distribution among investors (by unique investor_id, latest known status)
SELECT kyc_status, COUNT(DISTINCT investor_id) AS investor_count
FROM fact_transactions
GROUP BY kyc_status
ORDER BY investor_count DESC;

-- 10. Monthly SIP vs Lumpsum vs Redemption transaction volume trend
SELECT d.year_month,
       SUM(CASE WHEN t.transaction_type = 'SIP' THEN t.amount ELSE 0 END) AS sip_amount,
       SUM(CASE WHEN t.transaction_type = 'Lumpsum' THEN t.amount ELSE 0 END) AS lumpsum_amount,
       SUM(CASE WHEN t.transaction_type = 'Redemption' THEN t.amount ELSE 0 END) AS redemption_amount
FROM fact_transactions t
JOIN dim_date d ON d.date_key = t.date_key
GROUP BY d.year_month
ORDER BY d.year_month;

-- 11. (Bonus) NAV volatility per fund — std dev of daily NAV % change, ranked
WITH nav_ordered AS (
    SELECT amfi_code, date_key, nav,
           LAG(nav) OVER (PARTITION BY amfi_code ORDER BY date_key) AS prev_nav
    FROM fact_nav
),
daily_returns AS (
    SELECT amfi_code, (nav - prev_nav) / prev_nav AS daily_return
    FROM nav_ordered
    WHERE prev_nav IS NOT NULL AND prev_nav > 0
)
SELECT f.scheme_name,
       ROUND(AVG(daily_return), 6) AS avg_daily_return,
       -- population std-dev computed manually (SQLite has no native STDDEV)
       ROUND(SQRT(AVG(daily_return*daily_return) - AVG(daily_return)*AVG(daily_return)), 6) AS daily_volatility
FROM daily_returns dr
JOIN dim_fund f ON f.amfi_code = dr.amfi_code
GROUP BY f.scheme_name
ORDER BY daily_volatility DESC
LIMIT 10;

-- 12. (Bonus) Funds flagged with expense ratio anomalies or return anomalies
SELECT f.scheme_name, f.fund_house, p.expense_ratio, p.expense_ratio_valid, p.anomaly_flag
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
WHERE p.expense_ratio_valid = 0 OR p.anomaly_flag = 1;

-- 13. (Bonus) Investor concentration — top 10 investors by total invested amount
SELECT investor_id, COUNT(*) AS num_transactions, ROUND(SUM(amount), 2) AS total_invested
FROM fact_transactions
WHERE transaction_type IN ('SIP', 'Lumpsum')
GROUP BY investor_id
ORDER BY total_invested DESC
LIMIT 10;

-- 14. (Bonus) Fund house market share by number of active investors
SELECT f.fund_house, COUNT(DISTINCT t.investor_id) AS unique_investors
FROM fact_transactions t
JOIN dim_fund f ON f.amfi_code = t.amfi_code
GROUP BY f.fund_house
ORDER BY unique_investors DESC;

-- 15. (Bonus) Risk-grade wise average 3Y return vs average expense ratio
SELECT f.risk_grade,
       ROUND(AVG(p.return_3y), 2) AS avg_return_3y,
       ROUND(AVG(p.expense_ratio), 2) AS avg_expense_ratio
FROM fact_performance p
JOIN dim_fund f ON f.amfi_code = p.amfi_code
GROUP BY f.risk_grade
ORDER BY avg_return_3y DESC;
