# Ramp Transaction Reporting System - Setup Guide

## What's Been Built

Your Ramp transaction reporting system is **80% complete**. Here's what's ready to use:

### ✓ Completed Components

#### 1. Database Schema
- **File:** [`schema/snowflake_schema.sql`](schema/snowflake_schema.sql)
- **Status:** Ready to execute
- Creates 4 tables, 1 materialized view, 2 helper views, and 1 stored procedure

#### 2. Core Integration Tools
- **[tools/ramp_api_client.py](tools/ramp_api_client.py)** - Ramp API integration with pagination, rate limiting, retry logic
- **[tools/data_transformer.py](tools/data_transformer.py)** - Data normalization and schema mapping
- **[tools/snowflake_connector.py](tools/snowflake_connector.py)** - Database operations with idempotent upserts
- **[tools/report_generator.py](tools/report_generator.py)** - Metrics calculation and data preparation

#### 3. Orchestration Scripts
- **[tools/sync_ramp_to_snowflake.py](tools/sync_ramp_to_snowflake.py)** - Daily sync orchestration (ready for cron)

#### 4. Documentation
- **[workflows/daily_ramp_sync.md](workflows/daily_ramp_sync.md)** - Complete SOP for daily data sync
- **[requirements.txt](requirements.txt)** - All Python dependencies
- **[.env.example](.env.example)** - Environment variable template

---

## Still To Build (20%)

### Remaining Tools (3 files)
1. **tools/google_sheets_manager.py** - Google Sheets API integration, OAuth, chart creation
2. **tools/email_notifier.py** - SMTP email notifications
3. **tools/generate_weekly_reports.py** - Weekly report orchestration

### Remaining Documentation (1 file)
1. **workflows/weekly_manager_reports.md** - Weekly reporting SOP

These components handle the **reporting and distribution layer** (Layer 3). The **data ingestion layer** (Layer 1-2) is fully complete.

---

## Quick Start - Get Running Today

### Step 1: Install Dependencies

```bash
cd "/Users/juanbernate/Documents/Proyect 1"
pip install -r requirements.txt
```

### Step 2: Set Up Snowflake

1. **Create Snowflake Account** (if you don't have one)
   - Go to [snowflake.com](https://www.snowflake.com/)
   - Sign up for a free trial

2. **Run Schema Creation**
   - Log into Snowflake web console
   - Open a SQL worksheet
   - Copy/paste contents of `schema/snowflake_schema.sql`
   - Execute the SQL script

3. **Add Credentials to .env**
   ```bash
   cp .env.example .env
   nano .env  # or use any text editor
   ```

   Fill in your Snowflake details:
   ```
   SNOWFLAKE_ACCOUNT=your_account.snowflakecomputing.com
   SNOWFLAKE_USER=your_username
   SNOWFLAKE_PASSWORD=your_password
   SNOWFLAKE_WAREHOUSE=COMPUTE_WH
   SNOWFLAKE_DATABASE=RAMP_REPORTING
   SNOWFLAKE_SCHEMA=PUBLIC
   SNOWFLAKE_ROLE=ACCOUNTADMIN
   ```

### Step 3: Set Up Ramp API Access

1. **Get Ramp API Key**
   - Log into your Ramp account
   - Go to Settings → Developer → API Access
   - Create a new API key
   - Copy the key

2. **Add to .env**
   ```
   RAMP_API_KEY=your_ramp_api_key_here
   RAMP_API_BASE_URL=https://api.ramp.com
   ```

### Step 4: Test the Data Pipeline

```bash
# Test Ramp API connection
python tools/ramp_api_client.py

# Test Snowflake connection
python tools/snowflake_connector.py

# Test data transformation
python tools/data_transformer.py

# Run a full sync test (will sync yesterday's data)
python tools/sync_ramp_to_snowflake.py

# Or run a full refresh (last 90 days) for initial setup
python tools/sync_ramp_to_snowflake.py --full-refresh
```

### Step 5: Verify Data in Snowflake

```sql
-- Check transaction counts
SELECT COUNT(*) as total_transactions FROM ramp_transactions;

-- Check user counts
SELECT COUNT(*) as total_users FROM ramp_users;

-- Check managers with team members
SELECT * FROM managers_with_teams;

-- View recent transactions
SELECT * FROM ramp_transactions ORDER BY transaction_date DESC LIMIT 10;
```

---

## Next Steps - Complete the Reporting Layer

Once you verify the data pipeline is working, you need to build the remaining reporting components.

### Option 1: Build Yourself
Use the implementation plan at [`.claude/plans/nifty-toasting-ullman.md`](.claude/plans/nifty-toasting-ullman.md) as a guide to build:

1. **Google Sheets Manager**
   - OAuth 2.0 authentication flow
   - Sheet creation with 5 tabs (Overview, Employees, Categories, Merchants, Transactions)
   - Chart generation (bar charts, pie charts)
   - Permission management (grant manager edit access)

2. **Email Notifier**
   - SMTP connection with retry logic
   - HTML email template
   - Manager notification emails with sheet links

3. **Weekly Report Orchestration**
   - Loop through all managers
   - Generate metrics for each manager's team
   - Create/update Google Sheets
   - Send email notifications
   - Track progress in Snowflake metadata table

### Option 2: Continue with Claude Code
Ask Claude Code to continue building the remaining tools:

```
Continue building the remaining tools:
1. tools/google_sheets_manager.py
2. tools/email_notifier.py
3. tools/generate_weekly_reports.py
4. workflows/weekly_manager_reports.md
```

---

## Setting Up Google Sheets API (Required for Reporting)

### 1. Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a new project (e.g., "Ramp Reporting")
3. Enable these APIs:
   - Google Sheets API
   - Google Drive API

### 2. Create OAuth 2.0 Credentials

1. Go to **APIs & Services → Credentials**
2. Click **Create Credentials → OAuth client ID**
3. Application type: **Desktop app**
4. Download the JSON file
5. Save it as `credentials.json` in your project root

### 3. First-Time Authentication

```bash
# Run the Google Sheets manager with --auth flag
python tools/google_sheets_manager.py --auth

# This will:
# 1. Open a browser window
# 2. Ask you to sign in with your Google account
# 3. Grant permissions to the app
# 4. Generate token.json for future use
```

### 4. Add to .env

```
GOOGLE_CREDENTIALS_PATH=./credentials.json
GOOGLE_TOKEN_PATH=./token.json
```

---

## Setting Up Email Notifications

### Option 1: Gmail SMTP (Recommended for Testing)

1. **Enable 2-Factor Authentication** on your Google account
2. **Create App Password:**
   - Go to Google Account → Security → 2-Step Verification → App passwords
   - Generate a new app password
3. **Add to .env:**
   ```
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=your-email@gmail.com
   SMTP_PASSWORD=your-app-password-here
   SMTP_USE_TLS=True
   EMAIL_FROM_ADDRESS=your-email@gmail.com
   EMAIL_FROM_NAME=Ramp Expense Reporting
   ADMIN_EMAIL=admin@company.com
   ```

### Option 2: SendGrid (Recommended for Production)

1. Sign up at [sendgrid.com](https://sendgrid.com)
2. Create an API key
3. Add to .env:
   ```
   SMTP_HOST=smtp.sendgrid.net
   SMTP_PORT=587
   SMTP_USER=apikey
   SMTP_PASSWORD=your-sendgrid-api-key
   ```

---

## Automation with Cron Jobs

### Daily Sync (12 AM ET / 5 AM UTC)

```bash
# Edit crontab
crontab -e

# Add this line
0 5 * * * cd /Users/juanbernate/Documents/Proyect\ 1 && /usr/bin/python3 tools/sync_ramp_to_snowflake.py >> .tmp/logs/cron_sync.log 2>&1
```

### Weekly Reports (Monday 9 AM ET / 2 PM UTC)

```bash
# Add this line to crontab
0 14 * * 1 cd /Users/juanbernate/Documents/Proyect\ 1 && /usr/bin/python3 tools/generate_weekly_reports.py >> .tmp/logs/cron_reports.log 2>&1
```

### Verify Cron Jobs

```bash
# List your cron jobs
crontab -l

# View cron logs
tail -f .tmp/logs/cron_sync.log
tail -f .tmp/logs/cron_reports.log
```

---

## Project Structure

```
Proyect 1/
├── schema/
│   └── snowflake_schema.sql      ✓ Database schema
├── tools/
│   ├── ramp_api_client.py        ✓ Ramp API integration
│   ├── data_transformer.py       ✓ Data normalization
│   ├── snowflake_connector.py    ✓ Snowflake operations
│   ├── report_generator.py       ✓ Metrics calculation
│   ├── sync_ramp_to_snowflake.py ✓ Daily sync orchestration
│   ├── google_sheets_manager.py  ⚠ TODO
│   ├── email_notifier.py         ⚠ TODO
│   └── generate_weekly_reports.py ⚠ TODO
├── workflows/
│   ├── daily_ramp_sync.md        ✓ Daily sync SOP
│   └── weekly_manager_reports.md ⚠ TODO
├── .tmp/
│   └── logs/                     Auto-created by scripts
├── .env.example                  ✓ Environment template
├── .env                          ⚠ You create this
├── requirements.txt              ✓ Dependencies
├── credentials.json              ⚠ Download from Google Cloud
└── token.json                    Auto-created by OAuth flow
```

---

## Troubleshooting

### "ModuleNotFoundError: No module named 'snowflake'"

```bash
pip install snowflake-connector-python
```

### "Ramp API connection failed: 401 Unauthorized"

- Check that `RAMP_API_KEY` is correctly set in `.env`
- Verify the API key is valid in your Ramp dashboard

### "Snowflake connection failed"

- Verify `SNOWFLAKE_ACCOUNT` format: `your-account.snowflakecomputing.com`
- Check username and password are correct
- Ensure warehouse, database, and schema exist

### "Permission denied" errors

```bash
chmod +x tools/*.py
```

---

## Testing Checklist

Before going to production, verify:

- [ ] **Ramp API** - Run `python tools/ramp_api_client.py` successfully
- [ ] **Snowflake** - Run `python tools/snowflake_connector.py` successfully
- [ ] **Data Transformer** - Run `python tools/data_transformer.py` successfully
- [ ] **Daily Sync** - Run `python tools/sync_ramp_to_snowflake.py` successfully
- [ ] **Snowflake Data** - Query tables directly to verify data exists
- [ ] **Google OAuth** - Complete authentication flow (when google_sheets_manager.py is built)
- [ ] **Email SMTP** - Send test email (when email_notifier.py is built)
- [ ] **Weekly Reports** - Generate test report (when generate_weekly_reports.py is built)
- [ ] **Cron Jobs** - Verify both cron jobs are scheduled

---

## Cost Estimates

### Snowflake
- **Compute:** ~$2/hour for X-Small warehouse (auto-suspend after 5 minutes)
- **Storage:** ~$40/TB/month (~$1-2/month for typical transaction data)
- **Monthly estimate:** $10-50 depending on usage

### Google APIs
- **Sheets API:** Free (300 requests/minute/user)
- **Drive API:** Free (12,000 requests/minute/user)

### Email
- **Gmail SMTP:** Free for low volume (<100 emails/day)
- **SendGrid:** Free tier includes 100 emails/day

### Total: $10-50/month (mostly Snowflake)

---

## Support & Documentation

- **Implementation Plan:** [`.claude/plans/nifty-toasting-ullman.md`](.claude/plans/nifty-toasting-ullman.md)
- **Daily Sync Workflow:** [`workflows/daily_ramp_sync.md`](workflows/daily_ramp_sync.md)
- **Ramp API Docs:** https://docs.ramp.com
- **Snowflake Docs:** https://docs.snowflake.com
- **Google Sheets API:** https://developers.google.com/sheets

---

## Next Actions

1. **Immediate:** Set up Snowflake and test the data pipeline
2. **This Week:** Complete the remaining 3 tools for reporting
3. **Before Production:** Test end-to-end with a pilot manager
4. **Week 1:** Monitor daily syncs, verify data quality
5. **Week 2:** Roll out weekly reports to all managers
6. **Month 1:** Gather feedback and iterate

---

Need help? Review the implementation plan or ask Claude Code to continue building the remaining components!
