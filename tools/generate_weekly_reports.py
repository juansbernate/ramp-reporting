#!/usr/bin/env python3
"""
Weekly Report Generator

Orchestrates the full weekly expense reporting workflow:
1. Queries Snowflake for managers and their teams
2. Calculates metrics using ReportGenerator
3. Creates Google Sheets using GoogleSheetsManager
4. Sends email notifications using EmailNotifier

Usage:
    # Generate reports for all managers for last week
    python3 tools/generate_weekly_reports.py

    # Generate for a specific week
    python3 tools/generate_weekly_reports.py --week-start 2026-02-03

    # Generate for a specific manager only
    python3 tools/generate_weekly_reports.py --manager-id mgr_123

    # Dry run (no emails sent)
    python3 tools/generate_weekly_reports.py --dry-run
"""

import os
import sys
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Optional

# Add tools directory to path
sys.path.insert(0, os.path.dirname(__file__))

from snowflake_connector import SnowflakeConnector
from report_generator import ReportGenerator
from google_sheets_manager import GoogleSheetsManager
from email_notifier import EmailNotifier
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class WeeklyReportOrchestrator:
    """Orchestrates weekly expense report generation for all managers"""

    def __init__(self, dry_run: bool = False, test_mode: bool = False, test_email: Optional[str] = None):
        """
        Initialize the orchestrator

        Args:
            dry_run: If True, generate reports but don't send emails
            test_mode: If True, send all emails to test_email instead of actual managers
            test_email: Email address to use in test mode (defaults to ADMIN_EMAIL from .env)
        """
        self.dry_run = dry_run
        self.test_mode = test_mode
        self.test_email = test_email or os.getenv('ADMIN_EMAIL')
        self.snowflake = None
        self.report_gen = None
        self.sheets_manager = None
        self.email_notifier = None

        print("=" * 60)
        print("Weekly Report Generator - Initializing")
        if self.test_mode:
            print(f"⚠️  TEST MODE: All emails will go to {self.test_email}")
        print("=" * 60)

        # Initialize connections
        self._initialize_services()

    def _initialize_services(self):
        """Initialize all required services"""
        try:
            # Snowflake connection
            print("\n1. Connecting to Snowflake...")
            self.snowflake = SnowflakeConnector()

            # Report generator
            print("\n2. Initializing report generator...")
            self.report_gen = ReportGenerator(self.snowflake)
            print("✓ Report generator initialized")

            # Google Sheets manager
            print("\n3. Initializing Google Sheets manager...")
            self.sheets_manager = GoogleSheetsManager()

            # Email notifier (skip in dry run)
            if not self.dry_run:
                print("\n4. Initializing email notifier...")
                self.email_notifier = EmailNotifier()
            else:
                print("\n4. Email notifier skipped (dry run mode)")

            print("\n" + "=" * 60)
            print("✓ All services initialized successfully")
            print("=" * 60 + "\n")

        except Exception as e:
            print(f"\n✗ Initialization failed: {e}")
            raise

    def get_week_dates(self, week_start: Optional[str] = None) -> tuple:
        """
        Calculate week start and end dates (Monday-Sunday)

        Args:
            week_start: Optional week start date (YYYY-MM-DD), defaults to last Monday

        Returns:
            Tuple of (week_start, week_end) as strings
        """
        if week_start:
            start = datetime.strptime(week_start, '%Y-%m-%d')
        else:
            # Default to last Monday
            today = datetime.now()
            days_since_monday = today.weekday()  # 0 = Monday, 6 = Sunday
            last_monday = today - timedelta(days=days_since_monday + 7)
            start = last_monday

        # Ensure it's a Monday
        if start.weekday() != 0:
            print(f"⚠ {start.date()} is not a Monday, adjusting to previous Monday...")
            start = start - timedelta(days=start.weekday())

        end = start + timedelta(days=6)  # Sunday

        return start.strftime('%Y-%m-%d'), end.strftime('%Y-%m-%d')

    def get_managers(self) -> List[Dict]:
        """
        Get list of managers from Snowflake

        Returns:
            List of manager dictionaries with id, name, email
        """
        try:
            query = """
            SELECT DISTINCT
                m.user_id as manager_id,
                m.first_name || ' ' || m.last_name as manager_name,
                m.email as manager_email,
                COUNT(DISTINCT u.user_id) as team_size
            FROM ramp_users m
            JOIN ramp_users u ON u.manager_id = m.user_id
            WHERE m.user_id IS NOT NULL
            GROUP BY m.user_id, m.first_name, m.last_name, m.email
            HAVING COUNT(DISTINCT u.user_id) > 0
            ORDER BY manager_name
            """

            results = self.snowflake.execute_query(query)

            managers = []
            for row in results:
                managers.append({
                    'id': row['MANAGER_ID'],
                    'name': row['MANAGER_NAME'],
                    'email': row['MANAGER_EMAIL'],
                    'team_size': row['TEAM_SIZE']
                })

            return managers

        except Exception as e:
            print(f"✗ Error fetching managers: {e}")
            return []

    def generate_report_for_manager(
        self,
        manager: Dict,
        week_start: str,
        week_end: str
    ) -> Optional[Dict]:
        """
        Generate a complete report for a single manager

        Args:
            manager: Manager dictionary with id, name, email
            week_start: Week start date (YYYY-MM-DD)
            week_end: Week end date (YYYY-MM-DD)

        Returns:
            Dictionary with report details (url, metrics) or None if failed
        """
        manager_id = manager['id']
        manager_name = manager['name']
        manager_email = manager['email']

        print(f"\n{'='*60}")
        print(f"Generating report for: {manager_name}")
        print(f"Email: {manager_email} | Team size: {manager.get('team_size', '?')}")
        print(f"{'='*60}")

        try:
            # Step 1: Calculate metrics
            print("\n[1/3] Calculating metrics...")
            metrics = self.report_gen.calculate_team_metrics(
                manager_id=manager_id,
                week_start=week_start,
                week_end=week_end
            )

            # Check if there's any data
            if metrics['transaction_count'] == 0:
                print(f"⚠ No transactions found for {manager_name} this week - skipping")
                return None

            # Step 2: Prepare sheet data
            print("\n[2/3] Preparing Google Sheet data...")
            sheet_data = self.report_gen.prepare_sheet_data(metrics)

            # Step 3: Create Google Sheet
            report_title = f"{manager_name} - Expenses {week_start} to {week_end}"
            sheet_url = self.sheets_manager.create_weekly_report(
                sheet_data=sheet_data,
                report_title=report_title,
                manager_email=manager_email
            )

            # Step 4: Send email notification (unless dry run)
            if not self.dry_run and self.email_notifier:
                print("\n[3/3] Sending email notification...")

                # In test mode, override recipient email
                actual_email = self.test_email if self.test_mode else manager_email
                if self.test_mode:
                    print(f"⚠️  TEST MODE: Redirecting email from {manager_email} to {actual_email}")

                metrics_summary = {
                    'week_range': f"{week_start} to {week_end}",
                    'total_spending': metrics['total_spending'],
                    'transaction_count': metrics['transaction_count'],
                    'wow_change_pct': metrics['wow_change_pct']
                }

                email_sent = self.email_notifier.send_weekly_report_notification(
                    recipient_email=actual_email,
                    recipient_name=manager_name.split()[0],  # First name only
                    report_url=sheet_url,
                    metrics_summary=metrics_summary
                )

                if not email_sent:
                    print(f"⚠ Email failed to send to {actual_email}")
            else:
                print("\n[3/3] Email skipped (dry run mode)")

            result = {
                'manager_name': manager_name,
                'manager_email': manager_email,
                'sheet_url': sheet_url,
                'total_spending': metrics['total_spending'],
                'transaction_count': metrics['transaction_count'],
                'success': True
            }

            print(f"\n✓ Report complete for {manager_name}")
            print(f"📊 {sheet_url}")
            return result

        except Exception as e:
            print(f"\n✗ Error generating report for {manager_name}: {e}")
            import traceback
            traceback.print_exc()
            return {
                'manager_name': manager_name,
                'manager_email': manager_email,
                'error': str(e),
                'success': False
            }

    def generate_all_reports(
        self,
        week_start: Optional[str] = None,
        manager_id_filter: Optional[str] = None
    ) -> List[Dict]:
        """
        Generate reports for all managers (or filtered manager)

        Args:
            week_start: Optional week start date (YYYY-MM-DD)
            manager_id_filter: Optional manager ID to generate for only one manager

        Returns:
            List of report result dictionaries
        """
        # Get week dates
        week_start, week_end = self.get_week_dates(week_start)

        print(f"\n📅 Report period: {week_start} to {week_end}")

        # Get managers
        print("\n🔍 Fetching managers from Snowflake...")
        managers = self.get_managers()

        if not managers:
            print("⚠ No managers found in database")
            return []

        # Filter to specific manager if requested
        if manager_id_filter:
            managers = [m for m in managers if m['id'] == manager_id_filter]
            if not managers:
                print(f"⚠ Manager ID {manager_id_filter} not found")
                return []

        print(f"✓ Found {len(managers)} manager(s) to process\n")

        # Generate reports
        results = []
        for idx, manager in enumerate(managers, 1):
            print(f"\n{'#'*60}")
            print(f"Manager {idx}/{len(managers)}")
            print(f"{'#'*60}")

            result = self.generate_report_for_manager(manager, week_start, week_end)
            if result:
                results.append(result)

        return results

    def print_summary(self, results: List[Dict]):
        """Print summary of all generated reports"""
        print("\n\n" + "=" * 60)
        print("SUMMARY - Weekly Reports Generated")
        print("=" * 60)

        successful = [r for r in results if r.get('success', False)]
        failed = [r for r in results if not r.get('success', False)]

        print(f"\n✓ Successful: {len(successful)}")
        print(f"✗ Failed: {len(failed)}")

        if successful:
            print("\n📊 Generated Reports:")
            total_spending = sum(r['total_spending'] for r in successful)
            total_transactions = sum(r['transaction_count'] for r in successful)

            for r in successful:
                print(f"  • {r['manager_name']}: ${r['total_spending']:,.2f} "
                      f"({r['transaction_count']} txns)")

            print(f"\n💰 Total across all teams: ${total_spending:,.2f}")
            print(f"📝 Total transactions: {total_transactions}")

        if failed:
            print("\n⚠ Failed Reports:")
            for r in failed:
                print(f"  • {r['manager_name']}: {r.get('error', 'Unknown error')}")

        print("\n" + "=" * 60)

        if self.dry_run:
            print("⚠ DRY RUN MODE - No emails were sent")
            print("=" * 60)

    def close(self):
        """Clean up connections"""
        if self.snowflake:
            self.snowflake.close()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description='Generate weekly expense reports for Ramp managers',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate reports for all managers (last Monday-Sunday)
  python3 tools/generate_weekly_reports.py

  # Generate for a specific week
  python3 tools/generate_weekly_reports.py --week-start 2026-02-03

  # Generate for one manager only
  python3 tools/generate_weekly_reports.py --manager-id user_abc123

  # Dry run (no emails sent)
  python3 tools/generate_weekly_reports.py --dry-run
        """
    )

    parser.add_argument(
        '--week-start',
        type=str,
        help='Week start date (YYYY-MM-DD, must be Monday). Defaults to last Monday.'
    )

    parser.add_argument(
        '--manager-id',
        type=str,
        help='Generate report for specific manager ID only'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Generate reports but do not send emails'
    )

    parser.add_argument(
        '--test-mode',
        action='store_true',
        help='TEST MODE: Send all emails to ADMIN_EMAIL instead of actual managers'
    )

    parser.add_argument(
        '--test-email',
        type=str,
        help='Email address to use in test mode (defaults to ADMIN_EMAIL from .env)'
    )

    args = parser.parse_args()

    try:
        # Initialize orchestrator
        orchestrator = WeeklyReportOrchestrator(
            dry_run=args.dry_run,
            test_mode=args.test_mode,
            test_email=args.test_email
        )

        # Generate reports
        results = orchestrator.generate_all_reports(
            week_start=args.week_start,
            manager_id_filter=args.manager_id
        )

        # Print summary
        orchestrator.print_summary(results)

        # Clean up
        orchestrator.close()

        # Return exit code based on results
        failed_count = sum(1 for r in results if not r.get('success', False))
        return 1 if failed_count > 0 else 0

    except KeyboardInterrupt:
        print("\n\n⚠ Interrupted by user")
        return 130
    except Exception as e:
        print(f"\n✗ Fatal error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
