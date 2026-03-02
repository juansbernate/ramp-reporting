-- ============================================
-- Ramp Transaction Reporting System
-- Snowflake Database Schema
-- ============================================

-- Create database and schema if they don't exist
CREATE DATABASE IF NOT EXISTS RAMP_REPORTING;
USE DATABASE RAMP_REPORTING;

CREATE SCHEMA IF NOT EXISTS PUBLIC;
USE SCHEMA PUBLIC;

-- ============================================
-- Table 1: ramp_users
-- ============================================
-- Stores employee information including manager hierarchy
-- Self-referential FK via manager_id for organizational structure

CREATE TABLE IF NOT EXISTS ramp_users (
    user_id VARCHAR(255) PRIMARY KEY,
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    email VARCHAR(500) NOT NULL UNIQUE,
    manager_id VARCHAR(255),
    department_id VARCHAR(255),
    role VARCHAR(100),
    location_id VARCHAR(255),
    employment_status VARCHAR(50),
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),

    -- Self-referential foreign key for manager relationship
    FOREIGN KEY (manager_id) REFERENCES ramp_users(user_id)
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_users_manager ON ramp_users(manager_id);
CREATE INDEX IF NOT EXISTS idx_users_department ON ramp_users(department_id);
CREATE INDEX IF NOT EXISTS idx_users_email ON ramp_users(email);

-- ============================================
-- Table 2: ramp_departments
-- ============================================
-- Stores department/team structure

CREATE TABLE IF NOT EXISTS ramp_departments (
    department_id VARCHAR(255) PRIMARY KEY,
    department_name VARCHAR(500) NOT NULL,
    parent_department_id VARCHAR(255),
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE INDEX IF NOT EXISTS idx_dept_parent ON ramp_departments(parent_department_id);

-- ============================================
-- Table 3: ramp_transactions
-- ============================================
-- Stores all transaction data from Ramp API

CREATE TABLE IF NOT EXISTS ramp_transactions (
    transaction_id VARCHAR(255) PRIMARY KEY,
    card_holder_id VARCHAR(255) NOT NULL,
    merchant_name VARCHAR(500),
    merchant_category VARCHAR(255),
    amount DECIMAL(12, 2),
    currency VARCHAR(10),
    transaction_date TIMESTAMP_NTZ,
    post_date TIMESTAMP_NTZ,
    receipt_url VARCHAR(1000),
    memo TEXT,
    accounting_category VARCHAR(255),
    department_id VARCHAR(255),
    sk_category_id VARCHAR(255),
    state VARCHAR(50),
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),

    -- Foreign keys
    FOREIGN KEY (card_holder_id) REFERENCES ramp_users(user_id),
    FOREIGN KEY (department_id) REFERENCES ramp_departments(department_id)
);

-- Indexes for efficient querying
CREATE INDEX IF NOT EXISTS idx_trans_card_holder ON ramp_transactions(card_holder_id);
CREATE INDEX IF NOT EXISTS idx_trans_date ON ramp_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_trans_merchant_cat ON ramp_transactions(merchant_category);
CREATE INDEX IF NOT EXISTS idx_trans_dept ON ramp_transactions(department_id);
CREATE INDEX IF NOT EXISTS idx_trans_state ON ramp_transactions(state);

-- ============================================
-- Table 4: manager_report_metadata
-- ============================================
-- Tracks Google Sheets URLs and last update times for each manager

CREATE TABLE IF NOT EXISTS manager_report_metadata (
    manager_id VARCHAR(255) PRIMARY KEY,
    manager_email VARCHAR(500) NOT NULL,
    sheet_id VARCHAR(255) UNIQUE,
    sheet_url VARCHAR(1000),
    last_generated TIMESTAMP_NTZ,
    last_week_start DATE,
    last_week_end DATE,
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),

    FOREIGN KEY (manager_id) REFERENCES ramp_users(user_id)
);

CREATE INDEX IF NOT EXISTS idx_metadata_last_gen ON manager_report_metadata(last_generated);

-- ============================================
-- Materialized View: weekly_team_spending
-- ============================================
-- Pre-aggregated view for faster report generation
-- Grouped by manager, week, employee, category, and merchant

CREATE OR REPLACE MATERIALIZED VIEW weekly_team_spending AS
SELECT
    u.manager_id,
    DATE_TRUNC('week', t.transaction_date) as week_start,
    t.card_holder_id,
    u.first_name || ' ' || u.last_name as employee_name,
    t.merchant_category,
    t.merchant_name,
    COUNT(*) as transaction_count,
    SUM(t.amount) as total_amount,
    AVG(t.amount) as avg_amount
FROM ramp_transactions t
JOIN ramp_users u ON t.card_holder_id = u.user_id
WHERE u.manager_id IS NOT NULL
GROUP BY 1, 2, 3, 4, 5, 6;

-- ============================================
-- Helper Views for Reporting
-- ============================================

-- View: Current week manager summary
CREATE OR REPLACE VIEW current_week_manager_summary AS
SELECT
    manager_id,
    SUM(total_amount) as total_spending,
    SUM(transaction_count) as total_transactions,
    COUNT(DISTINCT card_holder_id) as active_employees
FROM weekly_team_spending
WHERE week_start = DATE_TRUNC('week', CURRENT_DATE())
GROUP BY manager_id;

-- View: Manager with team members
CREATE OR REPLACE VIEW managers_with_teams AS
SELECT
    m.user_id as manager_id,
    m.first_name || ' ' || m.last_name as manager_name,
    m.email as manager_email,
    COUNT(e.user_id) as team_size
FROM ramp_users m
JOIN ramp_users e ON m.user_id = e.manager_id
GROUP BY m.user_id, m.first_name, m.last_name, m.email
HAVING COUNT(e.user_id) > 0;

-- ============================================
-- Stored Procedures for Common Operations
-- ============================================

-- Procedure: Get team transactions for a specific week
CREATE OR REPLACE PROCEDURE get_team_transactions(
    p_manager_id VARCHAR,
    p_week_start DATE,
    p_week_end DATE
)
RETURNS TABLE (
    transaction_id VARCHAR,
    employee_name VARCHAR,
    transaction_date TIMESTAMP_NTZ,
    merchant_name VARCHAR,
    merchant_category VARCHAR,
    amount DECIMAL
)
LANGUAGE SQL
AS
$$
DECLARE
    res RESULTSET;
BEGIN
    res := (
        SELECT
            t.transaction_id,
            u.first_name || ' ' || u.last_name as employee_name,
            t.transaction_date,
            t.merchant_name,
            t.merchant_category,
            t.amount
        FROM ramp_transactions t
        JOIN ramp_users u ON t.card_holder_id = u.user_id
        WHERE u.manager_id = :p_manager_id
          AND t.transaction_date >= :p_week_start
          AND t.transaction_date < :p_week_end
        ORDER BY t.transaction_date DESC
    );
    RETURN TABLE(res);
END;
$$;

-- ============================================
-- Grant Permissions (Adjust role as needed)
-- ============================================

-- Grant usage on schema
GRANT USAGE ON SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;

-- Grant select on all tables
GRANT SELECT ON ALL TABLES IN SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;

-- Grant insert, update on tables
GRANT INSERT, UPDATE ON ALL TABLES IN SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;

-- Grant usage on warehouse
GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE ACCOUNTADMIN;

-- ============================================
-- Setup Complete
-- ============================================

SELECT 'Snowflake schema created successfully!' as status;
