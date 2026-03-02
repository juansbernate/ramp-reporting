-- ============================================
-- Ramp Transaction Reporting System
-- Snowflake Database Schema (Basic - No Constraints)
-- ============================================

-- Create database and schema if they don't exist
CREATE DATABASE IF NOT EXISTS RAMP_REPORTING;
USE DATABASE RAMP_REPORTING;

CREATE SCHEMA IF NOT EXISTS PUBLIC;
USE SCHEMA PUBLIC;

-- ============================================
-- Table 1: ramp_users
-- ============================================
CREATE TABLE IF NOT EXISTS ramp_users (
    user_id VARCHAR(255),
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    email VARCHAR(500) NOT NULL,
    manager_id VARCHAR(255),
    department_id VARCHAR(255),
    role VARCHAR(100),
    location_id VARCHAR(255),
    employment_status VARCHAR(50),
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================
-- Table 2: ramp_departments
-- ============================================
CREATE TABLE IF NOT EXISTS ramp_departments (
    department_id VARCHAR(255),
    department_name VARCHAR(500) NOT NULL,
    parent_department_id VARCHAR(255),
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================
-- Table 3: ramp_transactions
-- ============================================
CREATE TABLE IF NOT EXISTS ramp_transactions (
    transaction_id VARCHAR(255),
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
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================
-- Table 4: manager_report_metadata
-- ============================================
CREATE TABLE IF NOT EXISTS manager_report_metadata (
    manager_id VARCHAR(255),
    manager_email VARCHAR(500) NOT NULL,
    sheet_id VARCHAR(255),
    sheet_url VARCHAR(1000),
    last_generated TIMESTAMP_NTZ,
    last_week_start DATE,
    last_week_end DATE,
    created_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP(),
    updated_at TIMESTAMP_NTZ DEFAULT CURRENT_TIMESTAMP()
);

-- ============================================
-- Helper Views for Reporting
-- ============================================

-- View: Managers with team members
CREATE OR REPLACE VIEW managers_with_teams AS
SELECT
    m.user_id as manager_id,
    m.first_name || ' ' || m.last_name as manager_name,
    m.email as manager_email,
    COUNT(e.user_id) as team_size
FROM ramp_users m
JOIN ramp_users e ON m.user_id = e.manager_id
WHERE m.user_id IS NOT NULL AND e.user_id IS NOT NULL
GROUP BY m.user_id, m.first_name, m.last_name, m.email
HAVING COUNT(e.user_id) > 0;

-- ============================================
-- Grant Permissions
-- ============================================

GRANT USAGE ON SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;
GRANT SELECT ON ALL VIEWS IN SCHEMA PUBLIC TO ROLE ACCOUNTADMIN;
GRANT USAGE ON WAREHOUSE COMPUTE_WH TO ROLE ACCOUNTADMIN;

-- ============================================
-- Setup Complete
-- ============================================

SELECT 'Snowflake schema created successfully! ✓' as status;
