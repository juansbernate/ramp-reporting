-- ============================================
-- SNOWFLAKE QA QUERIES
-- Run these in Snowflake web console to validate data quality
-- ============================================

USE DATABASE RAMP_REPORTING;
USE SCHEMA PUBLIC;

-- ============================================
-- 1. DATA COMPLETENESS
-- ============================================

-- Overview of all tables
SELECT 'Transactions' as table_name, COUNT(*) as row_count FROM ramp_transactions
UNION ALL
SELECT 'Users', COUNT(*) FROM ramp_users
UNION ALL
SELECT 'Departments', COUNT(*) FROM ramp_departments
UNION ALL
SELECT 'Report Metadata', COUNT(*) FROM manager_report_metadata
ORDER BY table_name;

-- ============================================
-- 2. TRANSACTIONS - BASIC CHECKS
-- ============================================

-- Date range and totals
SELECT
    MIN(transaction_date) as earliest_txn,
    MAX(transaction_date) as latest_txn,
    COUNT(*) as total_transactions,
    COUNT(DISTINCT card_holder_id) as unique_cardholders,
    SUM(amount) as total_amount,
    AVG(amount) as avg_amount,
    MIN(amount) as min_amount,
    MAX(amount) as max_amount
FROM ramp_transactions;

-- Transactions by state
SELECT
    state,
    COUNT(*) as count,
    SUM(amount) as total_amount,
    AVG(amount) as avg_amount,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 2) as pct_of_total
FROM ramp_transactions
GROUP BY state
ORDER BY count DESC;

-- Transactions by currency
SELECT
    currency,
    COUNT(*) as count,
    SUM(amount) as total_amount
FROM ramp_transactions
GROUP BY currency
ORDER BY count DESC;

-- Top 10 merchants by transaction count
SELECT
    merchant_name,
    COUNT(*) as txn_count,
    SUM(amount) as total_spent,
    AVG(amount) as avg_txn
FROM ramp_transactions
GROUP BY merchant_name
ORDER BY txn_count DESC
LIMIT 10;

-- Top 10 merchants by total spend
SELECT
    merchant_name,
    COUNT(*) as txn_count,
    SUM(amount) as total_spent,
    AVG(amount) as avg_txn
FROM ramp_transactions
GROUP BY merchant_name
ORDER BY total_spent DESC
LIMIT 10;

-- Transactions by category
SELECT
    merchant_category,
    COUNT(*) as count,
    SUM(amount) as total,
    ROUND(AVG(amount), 2) as avg_amount
FROM ramp_transactions
GROUP BY merchant_category
ORDER BY count DESC;

-- Transactions by week
SELECT
    DATE_TRUNC('week', transaction_date) as week_start,
    COUNT(*) as txn_count,
    SUM(amount) as total_amount,
    COUNT(DISTINCT card_holder_id) as unique_users
FROM ramp_transactions
GROUP BY DATE_TRUNC('week', transaction_date)
ORDER BY week_start DESC;

-- Transactions by day of week
SELECT
    DAYNAME(transaction_date) as day_of_week,
    COUNT(*) as txn_count,
    SUM(amount) as total_amount,
    AVG(amount) as avg_amount
FROM ramp_transactions
GROUP BY DAYNAME(transaction_date)
ORDER BY txn_count DESC;

-- ============================================
-- 3. NULL VALUE CHECKS
-- ============================================

-- Check for NULL values in critical fields
SELECT
    'transaction_id' as field,
    COUNT(*) - COUNT(transaction_id) as null_count,
    ROUND((COUNT(*) - COUNT(transaction_id)) * 100.0 / COUNT(*), 2) as null_pct
FROM ramp_transactions
UNION ALL
SELECT 'card_holder_id', COUNT(*) - COUNT(card_holder_id), ROUND((COUNT(*) - COUNT(card_holder_id)) * 100.0 / COUNT(*), 2) FROM ramp_transactions
UNION ALL
SELECT 'merchant_name', COUNT(*) - COUNT(merchant_name), ROUND((COUNT(*) - COUNT(merchant_name)) * 100.0 / COUNT(*), 2) FROM ramp_transactions
UNION ALL
SELECT 'amount', COUNT(*) - COUNT(amount), ROUND((COUNT(*) - COUNT(amount)) * 100.0 / COUNT(*), 2) FROM ramp_transactions
UNION ALL
SELECT 'transaction_date', COUNT(*) - COUNT(transaction_date), ROUND((COUNT(*) - COUNT(transaction_date)) * 100.0 / COUNT(*), 2) FROM ramp_transactions
UNION ALL
SELECT 'state', COUNT(*) - COUNT(state), ROUND((COUNT(*) - COUNT(state)) * 100.0 / COUNT(*), 2) FROM ramp_transactions
ORDER BY null_count DESC;

-- ============================================
-- 4. USERS - BASIC CHECKS
-- ============================================

-- User summary
SELECT
    COUNT(*) as total_users,
    COUNT(DISTINCT email) as unique_emails,
    COUNT(manager_id) as users_with_manager,
    COUNT(DISTINCT manager_id) as unique_managers,
    COUNT(DISTINCT department_id) as unique_departments
FROM ramp_users;

-- Users without email (should be 0)
SELECT
    user_id,
    first_name,
    last_name,
    email
FROM ramp_users
WHERE email IS NULL OR email = '';

-- Users by department
SELECT
    d.department_name,
    COUNT(u.user_id) as user_count
FROM ramp_users u
LEFT JOIN ramp_departments d ON u.department_id = d.department_id
GROUP BY d.department_name
ORDER BY user_count DESC;

-- Users by employment status
SELECT
    employment_status,
    COUNT(*) as count
FROM ramp_users
GROUP BY employment_status
ORDER BY count DESC;

-- ============================================
-- 5. MANAGER HIERARCHY VALIDATION
-- ============================================

-- Managers with team sizes
SELECT
    m.user_id as manager_id,
    m.first_name || ' ' || m.last_name as manager_name,
    m.email as manager_email,
    d.department_name,
    COUNT(e.user_id) as team_size
FROM ramp_users m
LEFT JOIN ramp_users e ON m.user_id = e.manager_id
LEFT JOIN ramp_departments d ON m.department_id = d.department_id
WHERE EXISTS (SELECT 1 FROM ramp_users WHERE manager_id = m.user_id)
GROUP BY m.user_id, m.first_name, m.last_name, m.email, d.department_name
ORDER BY team_size DESC;

-- Check for orphaned users (manager_id points to non-existent user)
SELECT
    u.user_id,
    u.first_name || ' ' || u.last_name as user_name,
    u.manager_id as invalid_manager_id
FROM ramp_users u
WHERE u.manager_id IS NOT NULL
  AND NOT EXISTS (
      SELECT 1 FROM ramp_users m WHERE m.user_id = u.manager_id
  );

-- Check for circular manager references (user is their own manager)
SELECT
    user_id,
    first_name || ' ' || last_name as user_name,
    manager_id
FROM ramp_users
WHERE user_id = manager_id;

-- ============================================
-- 6. TRANSACTION-USER RELATIONSHIP CHECKS
-- ============================================

-- Transactions without valid card_holder_id
SELECT
    t.transaction_id,
    t.card_holder_id,
    t.merchant_name,
    t.amount,
    t.transaction_date
FROM ramp_transactions t
WHERE NOT EXISTS (
    SELECT 1 FROM ramp_users u WHERE u.user_id = t.card_holder_id
)
LIMIT 10;

-- Top spenders (users with most transactions)
SELECT
    u.first_name || ' ' || u.last_name as user_name,
    u.email,
    COUNT(t.transaction_id) as txn_count,
    SUM(t.amount) as total_spent,
    AVG(t.amount) as avg_txn_amount
FROM ramp_users u
JOIN ramp_transactions t ON u.user_id = t.card_holder_id
WHERE t.state = 'CLEARED'
GROUP BY u.user_id, u.first_name, u.last_name, u.email
ORDER BY total_spent DESC
LIMIT 10;

-- Users with no transactions
SELECT
    u.user_id,
    u.first_name || ' ' || u.last_name as user_name,
    u.email,
    u.department_id
FROM ramp_users u
WHERE NOT EXISTS (
    SELECT 1 FROM ramp_transactions t WHERE t.card_holder_id = u.user_id
)
ORDER BY u.last_name
LIMIT 20;

-- ============================================
-- 7. SPENDING BY MANAGER'S TEAM
-- ============================================

-- Total spending per manager's team (CLEARED transactions only)
SELECT
    m.first_name || ' ' || m.last_name as manager_name,
    m.email as manager_email,
    COUNT(DISTINCT e.user_id) as team_size,
    COUNT(t.transaction_id) as total_txns,
    SUM(t.amount) as total_team_spending,
    AVG(t.amount) as avg_txn_amount
FROM ramp_users m
JOIN ramp_users e ON m.user_id = e.manager_id
LEFT JOIN ramp_transactions t ON e.user_id = t.card_holder_id AND t.state = 'CLEARED'
GROUP BY m.user_id, m.first_name, m.last_name, m.email
HAVING COUNT(DISTINCT e.user_id) > 0
ORDER BY total_team_spending DESC;

-- ============================================
-- 8. DATA QUALITY ISSUES
-- ============================================

-- Transactions with negative amounts (refunds or errors?)
SELECT
    transaction_id,
    card_holder_id,
    merchant_name,
    amount,
    transaction_date,
    state
FROM ramp_transactions
WHERE amount < 0
ORDER BY amount;

-- Transactions with unusually high amounts (potential errors)
SELECT
    transaction_id,
    card_holder_id,
    merchant_name,
    amount,
    transaction_date,
    state
FROM ramp_transactions
WHERE amount > 10000  -- Adjust threshold as needed
ORDER BY amount DESC;

-- Transactions with future dates
SELECT
    transaction_id,
    card_holder_id,
    merchant_name,
    amount,
    transaction_date,
    state
FROM ramp_transactions
WHERE transaction_date > CURRENT_TIMESTAMP()
ORDER BY transaction_date DESC;

-- Transactions where post_date is before transaction_date (data quality issue)
SELECT
    transaction_id,
    merchant_name,
    amount,
    transaction_date,
    post_date,
    DATEDIFF(day, transaction_date, post_date) as days_diff
FROM ramp_transactions
WHERE post_date < transaction_date
ORDER BY days_diff;

-- ============================================
-- 9. DUPLICATE CHECKS
-- ============================================

-- Check for duplicate transaction_ids (should be 0 with primary key)
SELECT
    transaction_id,
    COUNT(*) as duplicate_count
FROM ramp_transactions
GROUP BY transaction_id
HAVING COUNT(*) > 1;

-- Check for duplicate user_ids (should be 0 with primary key)
SELECT
    user_id,
    COUNT(*) as duplicate_count
FROM ramp_users
GROUP BY user_id
HAVING COUNT(*) > 1;

-- Check for duplicate emails (business logic - same person?)
SELECT
    email,
    COUNT(*) as user_count,
    LISTAGG(first_name || ' ' || last_name, ', ') as users
FROM ramp_users
GROUP BY email
HAVING COUNT(*) > 1;

-- ============================================
-- 10. RECENT ACTIVITY
-- ============================================

-- Most recent transactions
SELECT
    t.transaction_date,
    u.first_name || ' ' || u.last_name as user_name,
    t.merchant_name,
    t.amount,
    t.currency,
    t.state
FROM ramp_transactions t
JOIN ramp_users u ON t.card_holder_id = u.user_id
ORDER BY t.transaction_date DESC
LIMIT 20;

-- Transactions created/updated recently
SELECT
    COUNT(*) as recent_updates,
    MAX(updated_at) as last_update,
    MIN(updated_at) as first_update
FROM ramp_transactions
WHERE updated_at >= DATEADD(day, -7, CURRENT_TIMESTAMP());

-- ============================================
-- 11. SUMMARY REPORT
-- ============================================

-- Overall system health check
SELECT
    'Total Transactions' as metric,
    COUNT(*)::VARCHAR as value
FROM ramp_transactions
UNION ALL
SELECT 'Cleared Transactions', COUNT(*)::VARCHAR FROM ramp_transactions WHERE state = 'CLEARED'
UNION ALL
SELECT 'Total Amount (Cleared)', '$' || ROUND(SUM(amount), 2)::VARCHAR FROM ramp_transactions WHERE state = 'CLEARED'
UNION ALL
SELECT 'Total Users', COUNT(*)::VARCHAR FROM ramp_users
UNION ALL
SELECT 'Active Managers', COUNT(DISTINCT manager_id)::VARCHAR FROM ramp_users WHERE manager_id IS NOT NULL
UNION ALL
SELECT 'Total Departments', COUNT(*)::VARCHAR FROM ramp_departments
UNION ALL
SELECT 'Date Range (Days)', DATEDIFF(day, MIN(transaction_date), MAX(transaction_date))::VARCHAR FROM ramp_transactions
UNION ALL
SELECT 'Last Transaction', TO_CHAR(MAX(transaction_date), 'YYYY-MM-DD HH24:MI:SS') FROM ramp_transactions
UNION ALL
SELECT 'Last Sync', TO_CHAR(MAX(updated_at), 'YYYY-MM-DD HH24:MI:SS') FROM ramp_transactions;

-- ============================================
-- QA QUERIES COMPLETE
-- ============================================
