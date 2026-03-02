# Weekly Manager Reports Workflow

## Objective

Generate and distribute weekly expense reports to all Ramp managers, showing their team's spending breakdown via Google Sheets with email notifications.

---

## When to Run

**Schedule:** Every Monday morning at 9:00 AM ET

**Covers:** Previous week (Monday-Sunday)

**Why Monday?** Gives managers visibility into last week's spending at the start of their week.

---

## Required Inputs

| Input | Source | Example |
|-------|--------|---------|
| **Week Range** | Auto-calculated (last Monday-Sunday) | `2026-02-03 to 2026-02-09` |
| **Manager List** | Snowflake (`ramp_users` where user has direct reports) | List of all managers |
| **Transaction Data** | Snowflake (`ramp_transactions`) | All transactions for manager's team |

**Manual Override:** Can specify a custom week with `--week-start` flag.

---

## Tools Used (in order)

### 1. **snowflake_connector.py**
- **Purpose:** Query manager list and transaction data
- **Operations:**
  - Get all managers with team members
  - Fetch team transactions for date range
  - Calculate week-over-week comparisons

### 2. **report_generator.py**
- **Purpose:** Calculate metrics and prepare data for Google Sheets
- **Operations:**
  - Calculate total spending, transaction count, averages
  - Break down spending by employee, category, merchant
  - Compare to previous week (WoW %)
  - Format data for spreadsheet tabs

### 3. **google_sheets_manager.py**
- **Purpose:** Create Google Sheets with formatted reports
- **Operations:**
  - Authenticate via OAuth (uses `credentials.json`)
  - Create new spreadsheet with 5 tabs:
    - **Overview:** Summary metrics and WoW comparison
    - **By Employee:** Spending breakdown per team member
    - **By Category:** Spending by merchant category
    - **Top Merchants:** Top 10 merchants by spend
    - **All Transactions:** Raw transaction details
  - Apply formatting (headers, currency, frozen rows)
  - Share with manager (edit access)

### 4. **email_notifier.py**
- **Purpose:** Send email notification to manager
- **Operations:**
  - Connect to Gmail via SMTP (app password)
  - Send HTML email with:
    - Total spending metric
    - Week-over-week trend (📈 up, 📉 down, ➡️ flat)
    - Link to Google Sheet
  - Include plain text fallback

### 5. **generate_weekly_reports.py** *(Orchestrator)*
- **Purpose:** Coordinate the entire workflow
- **Operations:**
  - Initialize all services
  - Loop through all managers
  - For each manager:
    1. Calculate metrics → Report Generator
    2. Create Google Sheet → Sheets Manager
    3. Send email → Email Notifier
  - Print summary of all reports generated

---

## Expected Output

### Per Manager

**Google Sheet:**
- **URL:** `https://docs.google.com/spreadsheets/d/[ID]`
- **Title:** `{Manager Name} - Expenses {Week Start} to {Week End}`
- **Shared with:** Manager's email (edit access)
- **Tabs:** Overview, By Employee, By Category, Top Merchants, All Transactions

**Email Notification:**
- **To:** Manager's email from Snowflake
- **From:** `juan.bernate@y.uno` (Ramp Expense Reporting)
- **Subject:** `Weekly Expense Report: {Week Range}`
- **Body:** HTML-formatted with metrics summary + link to Google Sheet

### Summary Report (Console Output)

```
SUMMARY - Weekly Reports Generated
==========================================
✓ Successful: 5
✗ Failed: 0

📊 Generated Reports:
  • John Manager: $5,432.18 (47 txns)
  • Jane Director: $8,921.54 (62 txns)
  • Bob VP: $12,450.00 (89 txns)
  ...

💰 Total across all teams: $52,318.90
📝 Total transactions: 327
```

---

## How to Execute

### Standard Run (All Managers, Last Week)

```bash
cd /Users/juanbernate/Documents/Proyect\ 1
python3 tools/generate_weekly_reports.py
```

### Custom Week

```bash
python3 tools/generate_weekly_reports.py --week-start 2026-02-03
```

### Single Manager (Testing)

```bash
python3 tools/generate_weekly_reports.py --manager-id user_abc123
```

### Dry Run (No Emails)

```bash
python3 tools/generate_weekly_reports.py --dry-run
```

**Dry run mode:** Creates all Google Sheets but skips email sending. Useful for testing.

---

## Edge Cases & Error Handling

### No Transactions for Manager

**Scenario:** Manager's team had zero transactions this week

**Handling:** Skip report generation for that manager (no empty reports sent)

**Output:**
```
⚠ No transactions found for John Manager this week - skipping
```

---

### Manager Has No Email

**Scenario:** Manager record in Snowflake missing email field

**Handling:** Report generation fails for that manager, logged in summary

**Fix:** Update Snowflake `ramp_users` table with manager's email

---

### Google Sheets API Rate Limit

**Scenario:** Generating 50+ reports hits Google API quota

**Handling:**
- Google Sheets API quota: 300 requests/minute, 1,500 requests/100 seconds
- Our workflow: ~10 API calls per report
- **Safe limit:** ~25 reports per minute

**If hit:** Add delay between reports:
```python
import time
time.sleep(2)  # 2 second delay between managers
```

**Prevention:** Run during off-peak hours (early morning)

---

### Email SMTP Authentication Failure

**Scenario:** Gmail app password expired or incorrect

**Handling:**
- Report continues generating Google Sheets
- Emails fail but sheets are still created
- Error logged in summary: `⚠ Email failed to send to manager@company.com`

**Fix:**
1. Regenerate Gmail app password
2. Update `.env` with new `SMTP_PASSWORD`
3. Re-run workflow (will skip already-created sheets)

---

### OAuth Token Expired

**Scenario:** Google OAuth token expires (60-day refresh token)

**Handling:**
- On first run after expiration, browser opens for re-authentication
- User must manually approve access again
- New token saved to `token.json`

**Fix:** Simply follow the OAuth prompt when it appears

---

### Snowflake Connection Timeout

**Scenario:** Network issue or Snowflake warehouse sleeping

**Handling:**
- Workflow retries connection (3 attempts with exponential backoff)
- If all retries fail, entire workflow aborts

**Fix:**
1. Check Snowflake warehouse is running
2. Verify network connectivity
3. Re-run workflow

---

### Partial Week Data

**Scenario:** Running report mid-week (e.g., Wednesday) for current week

**Handling:** Report will only include Monday-Wednesday data (incomplete week)

**Recommendation:** Only run on Mondays for completed weeks

---

## Automation Setup

### Option 1: Crontab (macOS/Linux)

```bash
# Edit crontab
crontab -e

# Add this line (runs every Monday at 9:00 AM ET)
0 9 * * 1 cd /Users/juanbernate/Documents/Proyect\ 1 && python3 tools/generate_weekly_reports.py >> .tmp/logs/weekly_reports_$(date +\%Y-\%m-\%d).log 2>&1
```

**Explanation:**
- `0 9 * * 1` = 9:00 AM every Monday
- Logs output to `.tmp/logs/weekly_reports_YYYY-MM-DD.log`

### Option 2: macOS Launch Agent

Create `~/Library/LaunchAgents/com.ramp.weekly-reports.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ramp.weekly-reports</string>
    <key>ProgramArguments</key>
    <array>
        <string>/usr/local/bin/python3</string>
        <string>/Users/juanbernate/Documents/Proyect 1/tools/generate_weekly_reports.py</string>
    </array>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Weekday</key>
        <integer>1</integer>
        <key>Hour</key>
        <integer>9</integer>
        <key>Minute</key>
        <integer>0</integer>
    </dict>
    <key>StandardOutPath</key>
    <string>/Users/juanbernate/Documents/Proyect 1/.tmp/logs/weekly_reports.log</string>
    <key>StandardErrorPath</key>
    <string>/Users/juanbernate/Documents/Proyect 1/.tmp/logs/weekly_reports_error.log</string>
</dict>
</plist>
```

Load it:
```bash
launchctl load ~/Library/LaunchAgents/com.ramp.weekly-reports.plist
```

---

## Testing Checklist

Before setting up automation, verify each component:

- [ ] **Snowflake Connection:** Run `python3 tools/snowflake_connector.py`
- [ ] **Google Sheets OAuth:** Run `python3 tools/google_sheets_manager.py`
- [ ] **Email SMTP:** Run `python3 tools/email_notifier.py`
- [ ] **Full Workflow (Dry Run):** Run `python3 tools/generate_weekly_reports.py --dry-run`
- [ ] **Full Workflow (Single Manager):** Run `python3 tools/generate_weekly_reports.py --manager-id [TEST_ID]`
- [ ] **Full Workflow (All Managers):** Run `python3 tools/generate_weekly_reports.py`

**Expected Result:** Each test should complete without errors.

---

## Monitoring & Logs

### Log Files

All workflow execution logs stored in: `.tmp/logs/`

**Key files:**
- `weekly_reports_YYYY-MM-DD.log` - Full workflow output
- `sync_YYYY-MM-DD.log` - Daily data sync logs (from `sync_ramp_to_snowflake.py`)

### What to Monitor

**Weekly (after automation runs):**
1. Check log file for errors
2. Verify all managers received reports (check summary count)
3. Spot-check 1-2 Google Sheets for data accuracy

**Monthly:**
1. Review failed reports in logs
2. Update manager list if org structure changed
3. Check Google Sheets API quota usage

---

## Dependencies

**Python Packages:** (from `requirements.txt`)
```
snowflake-connector-python
google-auth
google-auth-oauthlib
google-api-python-client
gspread
python-dotenv
```

**Environment Variables:** (in `.env`)
```
SNOWFLAKE_ACCOUNT
SNOWFLAKE_USER
SNOWFLAKE_PASSWORD
GOOGLE_CREDENTIALS_PATH
GOOGLE_TOKEN_PATH
SMTP_HOST
SMTP_USER
SMTP_PASSWORD
EMAIL_FROM_ADDRESS
```

**External Services:**
- **Snowflake** - Data warehouse with Ramp transaction data
- **Google Sheets API** - Report generation
- **Gmail SMTP** - Email delivery

---

## Success Metrics

**What does success look like?**

✅ **100% manager coverage** - Every manager with a team receives a report
✅ **< 2 minute execution** - Entire workflow completes quickly (for ~10 managers)
✅ **Zero manual intervention** - Runs fully automated via cron
✅ **Data accuracy** - Metrics match Snowflake data (spot-check monthly)

---

## Common Issues & Solutions

### Issue: "No managers found in database"

**Cause:** No users in Snowflake have the `manager_id` field populated

**Solution:**
```sql
-- Verify manager relationships exist
SELECT manager_id, COUNT(*) as reports_count
FROM ramp_users
WHERE manager_id IS NOT NULL
GROUP BY manager_id;
```

---

### Issue: Google Sheets created but emails not sent

**Cause:** SMTP authentication failure

**Check:**
```bash
# Test email configuration
python3 tools/email_notifier.py
```

**Fix:** Verify `SMTP_PASSWORD` in `.env` is correct Gmail app password

---

### Issue: "OAuth token invalid"

**Cause:** Token expired or credentials changed

**Fix:**
1. Delete `token.json`
2. Re-run workflow (browser will open for re-authentication)
3. New token will be saved

---

## Lessons Learned

*This section will be updated as the workflow runs in production.*

**Example entries:**
- *2026-02-12:* Initial deployment successful. 5 managers, all reports generated.
- *2026-02-19:* Discovered rate limit after scaling to 50 managers. Added 2-second delay between reports.
- *2026-03-05:* Gmail app password expired. Regenerated and updated `.env`.

---

## Future Enhancements

**Potential improvements (not currently implemented):**

1. **Slack Notifications** - Post summary to Slack channel instead of/in addition to email
2. **Budget Alerts** - Flag teams exceeding monthly budget thresholds
3. **PDF Export** - Generate PDF version of report attached to email
4. **Dashboard** - Web-based dashboard showing all teams' spending trends
5. **Anomaly Detection** - Alert on unusual spending patterns (3x average, etc.)

---

**Last Updated:** 2026-02-12
**Owner:** Juan Bernate
**Status:** ✅ Ready for Production
