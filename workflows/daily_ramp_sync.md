# Daily Ramp to Snowflake Sync

## Objective
Sync all Ramp transaction data, user data, and department data from the Ramp API to Snowflake on a daily basis to keep the database current for weekly reporting. This workflow ensures data is always fresh and ready for report generation.

## Required Inputs
- **Ramp API credentials** in `.env`
  - `RAMP_API_KEY`
  - `RAMP_API_BASE_URL`
- **Snowflake credentials** in `.env`
  - `SNOWFLAKE_ACCOUNT`
  - `SNOWFLAKE_USER`
  - `SNOWFLAKE_PASSWORD`
  - `SNOWFLAKE_WAREHOUSE`
  - `SNOWFLAKE_DATABASE`
  - `SNOWFLAKE_SCHEMA`
- **Last sync timestamp** (defaults to yesterday if not found)

## Tools Required
- [tools/ramp_api_client.py](../tools/ramp_api_client.py) - Ramp API integration
- [tools/data_transformer.py](../tools/data_transformer.py) - Data normalization
- [tools/snowflake_connector.py](../tools/snowflake_connector.py) - Snowflake operations
- [tools/sync_ramp_to_snowflake.py](../tools/sync_ramp_to_snowflake.py) - Sync orchestration

## Steps

### 1. Execute Daily Sync
```bash
python tools/sync_ramp_to_snowflake.py
```

The tool will automatically:
1. Initialize Ramp API client and Snowflake connector
2. Test both connections before proceeding
3. Fetch new/updated data since last sync (defaults to yesterday)
4. Transform data to match Snowflake schema
5. Upsert records into Snowflake using MERGE statements
6. Log sync statistics

### 2. Verify Sync Completed Successfully
Check the console output for:
- ✓ Transactions synced: X
- ✓ Users synced: X
- ✓ Departments synced: X
- ✓ Daily sync completed successfully!

### 3. Check Logs for Details
Review log file at `.tmp/logs/sync_YYYY-MM-DD.log` for:
- Detailed API call information
- Transformation warnings
- Database operation results
- Any errors encountered

## Expected Outputs

### Updated Snowflake Tables
- `ramp_transactions` - New and updated transactions
- `ramp_users` - Current employee roster with manager relationships
- `ramp_departments` - Department structure

### Log File
- Location: `.tmp/logs/sync_YYYY-MM-DD.log`
- Contains: Detailed sync execution log

### Console Output Summary
```
SYNC SUMMARY
============================================================
Duration: 45.23 seconds

Transactions:
  Fetched from Ramp: 342
  Synced to Snowflake: 342

Users:
  Fetched from Ramp: 156
  Synced to Snowflake: 156

Departments:
  Fetched from Ramp: 12
  Synced to Snowflake: 12

✓ No errors encountered
============================================================
```

## Optional Parameters

### Sync Specific Date Range
```bash
python tools/sync_ramp_to_snowflake.py --start-date 2026-02-01 --end-date 2026-02-07
```

### Full Refresh (Initial Setup)
Sync last 90 days of data:
```bash
python tools/sync_ramp_to_snowflake.py --full-refresh
```

## Edge Cases

### Ramp API Rate Limit (429)
**What happens:**
- Tool automatically retries with exponential backoff
- Waits for `Retry-After` header duration
- Maximum 5 retry attempts

**If rate limit persists:**
- Sync will pause and resume automatically
- All progress is tracked
- No duplicate inserts (MERGE ensures idempotency)

**Action required:** None - handled automatically

---

### Partial Data Failures
**What happens:**
- Transaction with missing `merchant_name` → Defaults to "Unknown Merchant"
- Transaction with missing `category` → Defaults to "Uncategorized"
- User with missing `manager_id` → Set to NULL (no manager)
- Sync continues with warnings logged

**Action required:** Review warnings in log file, fix source data if needed

---

### Snowflake Connection Failure
**What happens:**
- Tool retries connection 3 times with 5-second delays
- If all retries fail, sync aborts
- No partial data written (transactions are atomic)
- Admin receives error notification (if email is configured)

**Next sync will:**
- Pick up from last successful sync timestamp
- No data loss

**Action required:**
1. Check Snowflake service status
2. Verify credentials in `.env`
3. Check network connectivity
4. Re-run sync manually once issue is resolved

---

### Authentication Token Expired
**What happens:**
- Tool automatically refreshes Ramp API token
- Retry failed request with new token

**If refresh fails:**
- Admin is notified via email (if configured)
- Sync aborts

**Action required:**
- Regenerate Ramp API key
- Update `RAMP_API_KEY` in `.env`
- Re-run sync

---

### Large Data Volume
**What happens:**
- Ramp API pagination handled automatically (100 records per page)
- Batched inserts to Snowflake (1000 records per batch)
- Progress logged every 1000 transactions

**Performance:**
- ~1000 transactions sync in ~30-45 seconds
- ~10,000 transactions sync in ~5-7 minutes

**Action required:** None - handled automatically

---

### Duplicate Transactions
**What happens:**
- MERGE statement ensures idempotency
- Existing `transaction_id` records are UPDATED, not duplicated
- `updated_at` timestamp tracks last modification

**Result:** Safe to re-run sync multiple times for same date range

**Action required:** None

---

### Missing Required Fields
**What happens:**
- Transaction missing `transaction_id` → Skipped, error logged
- Transaction missing `card_holder_id` → Skipped, error logged
- Transaction missing `amount` → Skipped, error logged
- User missing `email` → Skipped, error logged

**Action required:** Review error log, contact Ramp support if data is consistently invalid

---

### Foreign Key Violations
**What happens:**
- Users are synced BEFORE transactions (to ensure foreign keys exist)
- Departments are synced BEFORE transactions
- If user doesn't exist, transaction is still inserted but may fail foreign key constraint

**Prevention:**
- Always sync in order: Users → Departments → Transactions
- Tool enforces this order automatically

**Action required:** None - handled by sync order

---

## Automation

### Cron Job (Production)
Run daily at 12 AM ET (5 AM UTC):

```bash
# Edit crontab
crontab -e

# Add this line
0 5 * * * cd /Users/juanbernate/Documents/Proyect\ 1 && /usr/bin/python3 tools/sync_ramp_to_snowflake.py >> .tmp/logs/cron_sync.log 2>&1
```

### Verify Cron Job
```bash
# List cron jobs
crontab -l

# Check cron logs
tail -f .tmp/logs/cron_sync.log
```

## Monitoring

### Check Last Sync Status
```sql
-- In Snowflake, check most recent transactions
SELECT MAX(created_at) as last_sync_time, COUNT(*) as total_transactions
FROM ramp_transactions;
```

### Data Quality Checks
```sql
-- Check for transactions with unknown merchants
SELECT COUNT(*) FROM ramp_transactions WHERE merchant_name = 'Unknown Merchant';

-- Check for transactions with uncategorized categories
SELECT COUNT(*) FROM ramp_transactions WHERE merchant_category = 'Uncategorized';

-- Check for users without managers
SELECT COUNT(*) FROM ramp_users WHERE manager_id IS NULL;
```

### Daily Reconciliation
Compare transaction counts between Ramp and Snowflake:
1. Log into Ramp dashboard
2. Check total transactions for yesterday
3. Compare with Snowflake count
4. If discrepancy > 1%, investigate

## Troubleshooting

### Sync Takes Too Long (> 10 minutes)
**Possible causes:**
- Very large transaction volume
- Slow Snowflake warehouse
- Network latency

**Solutions:**
1. Increase Snowflake warehouse size (X-Small → Small)
2. Run sync during off-peak hours
3. Check network connectivity

---

### Sync Fails Silently
**Check:**
1. Cron logs: `tail -f .tmp/logs/cron_sync.log`
2. Sync logs: `tail -f .tmp/logs/sync_YYYY-MM-DD.log`
3. Python path in cron job
4. Environment variables loaded correctly

---

### Data Not Appearing in Reports
**Check:**
1. Verify sync completed successfully (check logs)
2. Query Snowflake directly to confirm data exists
3. Check date range in sync (transactions may be outside expected range)
4. Verify materialized view is refreshed: `SELECT * FROM weekly_team_spending LIMIT 10;`

---

## Notes
- This workflow should run **daily** via cron (recommended: 12 AM ET)
- Real-time sync is not necessary; daily is sufficient for weekly reports
- Keep last **90 days** of sync logs, delete older logs to save space
- First-time setup: Run with `--full-refresh` to backfill historical data
- Safe to re-run multiple times for same date range (idempotent)
- Average sync time: **1-5 minutes** for typical daily volume (500-1000 transactions)
- Monitor disk space in `.tmp/logs/` directory monthly

## Related Workflows
- [Weekly Manager Reports](weekly_manager_reports.md) - Uses this synced data to generate reports
