-- ============================================
-- Add Primary Key Constraints
-- Prevents duplicate records at the database level
-- ============================================

USE DATABASE RAMP_REPORTING;
USE SCHEMA PUBLIC;

-- Add primary key to transactions
-- This ensures transaction_id is unique and not null
ALTER TABLE ramp_transactions
    ADD PRIMARY KEY (transaction_id);

-- Add primary key to users
ALTER TABLE ramp_users
    ADD PRIMARY KEY (user_id);

-- Add primary key to departments
ALTER TABLE ramp_departments
    ADD PRIMARY KEY (department_id);

-- Add primary key to manager_report_metadata
ALTER TABLE manager_report_metadata
    ADD PRIMARY KEY (manager_id, last_week_start);

-- Verify constraints were added
SELECT
    table_name,
    constraint_name,
    constraint_type
FROM information_schema.table_constraints
WHERE table_schema = 'PUBLIC'
  AND table_name IN ('RAMP_TRANSACTIONS', 'RAMP_USERS', 'RAMP_DEPARTMENTS', 'MANAGER_REPORT_METADATA')
  AND constraint_type = 'PRIMARY KEY'
ORDER BY table_name;

SELECT '✓ Primary key constraints added successfully!' as status;
