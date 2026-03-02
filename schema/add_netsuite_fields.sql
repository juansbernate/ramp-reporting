-- ============================================
-- Add NetSuite Fields to Transactions Table
-- ============================================

USE DATABASE RAMP_REPORTING;
USE SCHEMA PUBLIC;

-- Add new columns for NetSuite integration and currency conversion
ALTER TABLE ramp_transactions
ADD COLUMN netsuite_category VARCHAR(500),
ADD COLUMN netsuite_location VARCHAR(500),
ADD COLUMN netsuite_department VARCHAR(500),
ADD COLUMN netsuite_classification VARCHAR(500),
ADD COLUMN original_currency_amount DECIMAL(18, 2),
ADD COLUMN original_currency_code VARCHAR(10),
ADD COLUMN conversion_rate DECIMAL(18, 6);

-- Verify columns were added
SELECT column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'PUBLIC'
  AND table_name = 'RAMP_TRANSACTIONS'
  AND column_name IN (
      'NETSUITE_CATEGORY',
      'NETSUITE_LOCATION',
      'NETSUITE_DEPARTMENT',
      'NETSUITE_CLASSIFICATION',
      'ORIGINAL_CURRENCY_AMOUNT',
      'ORIGINAL_CURRENCY_CODE',
      'CONVERSION_RATE'
  )
ORDER BY column_name;

SELECT '✓ NetSuite fields added successfully!' as status;
