"""
Daily Ramp to Snowflake Sync

Orchestrates the daily synchronization of Ramp data (transactions, users, departments)
to Snowflake database. This script runs via cron at 12 AM ET.

Usage:
    python tools/sync_ramp_to_snowflake.py [--start-date YYYY-MM-DD] [--end-date YYYY-MM-DD]

Options:
    --start-date: Override start date for transaction sync (default: 3 days ago)
    --end-date: Override end date for transaction sync (default: today)
    --full-refresh: Sync all data from the last 90 days (for initial setup)
"""

import os
import sys
import argparse
from datetime import datetime, timedelta
from typing import Dict
from dotenv import load_dotenv

# Add tools directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ramp_api_client import RampAPIClient, RampAPIError
from data_transformer import DataTransformer
from snowflake_connector import SnowflakeConnector, SnowflakeError

# Load environment variables
load_dotenv()


class SyncStats:
    """Track synchronization statistics"""

    def __init__(self):
        self.start_time = datetime.now()
        self.transactions_fetched = 0
        self.transactions_synced = 0
        self.users_fetched = 0
        self.users_synced = 0
        self.departments_fetched = 0
        self.departments_synced = 0
        self.errors = []

    def add_error(self, error: str):
        """Add an error message"""
        self.errors.append(error)

    def get_duration(self) -> float:
        """Get sync duration in seconds"""
        return (datetime.now() - self.start_time).total_seconds()

    def print_summary(self):
        """Print sync summary"""
        duration = self.get_duration()

        print("\n" + "=" * 60)
        print("SYNC SUMMARY")
        print("=" * 60)
        print(f"Duration: {duration:.2f} seconds")
        print(f"\nTransactions:")
        print(f"  Fetched from Ramp: {self.transactions_fetched}")
        print(f"  Synced to Snowflake: {self.transactions_synced}")
        print(f"\nUsers:")
        print(f"  Fetched from Ramp: {self.users_fetched}")
        print(f"  Synced to Snowflake: {self.users_synced}")
        print(f"\nDepartments:")
        print(f"  Fetched from Ramp: {self.departments_fetched}")
        print(f"  Synced to Snowflake: {self.departments_synced}")

        if self.errors:
            print(f"\nErrors: {len(self.errors)}")
            for i, error in enumerate(self.errors[:5], 1):
                print(f"  {i}. {error}")
            if len(self.errors) > 5:
                print(f"  ... and {len(self.errors) - 5} more errors")
        else:
            print("\n✓ No errors encountered")

        print("=" * 60)


def setup_logging():
    """Setup logging to file and console"""
    log_dir = os.getenv('LOG_DIR', '.tmp/logs')
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, f"sync_{datetime.now().strftime('%Y-%m-%d')}.log")

    # Simple logging to file
    class Logger:
        def __init__(self, filename):
            self.terminal = sys.stdout
            self.log = open(filename, 'a')

        def write(self, message):
            self.terminal.write(message)
            self.log.write(message)
            self.log.flush()

        def flush(self):
            self.terminal.flush()
            self.log.flush()

    sys.stdout = Logger(log_file)
    print(f"\nLogging to: {log_file}")


def sync_transactions(
    ramp_client: RampAPIClient,
    transformer: DataTransformer,
    snowflake: SnowflakeConnector,
    start_date: str,
    end_date: str,
    stats: SyncStats
) -> bool:
    """
    Sync transactions from Ramp to Snowflake

    Args:
        ramp_client: Ramp API client
        transformer: Data transformer
        snowflake: Snowflake connector
        start_date: Start date (YYYY-MM-DD)
        end_date: End date (YYYY-MM-DD)
        stats: Sync statistics tracker

    Returns:
        True if successful, False otherwise
    """
    try:
        print("\n" + "-" * 60)
        print(f"SYNCING TRANSACTIONS: {start_date} to {end_date}")
        print("-" * 60)

        # Fetch transactions from Ramp (CLEARED and PENDING)
        # Most PENDING will eventually become CLEARED, UPSERT handles updates
        print("Fetching CLEARED transactions...")
        cleared_txns = ramp_client.fetch_transactions(start_date, end_date, state='CLEARED')
        print(f"  Retrieved {len(cleared_txns)} CLEARED transactions")

        print("Fetching PENDING transactions...")
        pending_txns = ramp_client.fetch_transactions(start_date, end_date, state='PENDING')
        print(f"  Retrieved {len(pending_txns)} PENDING transactions")

        # Combine all transactions
        transactions = cleared_txns + pending_txns
        stats.transactions_fetched = len(transactions)
        print(f"Total transactions to process: {len(transactions)}")

        if not transactions:
            print("No transactions found in date range")
            return True

        # Transform transactions
        print(f"Transforming {len(transactions)} transactions...")
        transformed = transformer.transform_batch_transactions(transactions)

        if not transformed:
            print("Warning: No transactions after transformation")
            return True

        # Upsert to Snowflake
        rows_synced = snowflake.upsert_transactions(transformed)
        stats.transactions_synced = rows_synced

        print(f"✓ Transaction sync complete: {rows_synced} rows affected")
        return True

    except Exception as e:
        error_msg = f"Transaction sync failed: {str(e)}"
        print(f"✗ {error_msg}")
        stats.add_error(error_msg)
        import traceback
        traceback.print_exc()
        return False


def sync_users(
    ramp_client: RampAPIClient,
    transformer: DataTransformer,
    snowflake: SnowflakeConnector,
    stats: SyncStats
) -> bool:
    """
    Sync users from Ramp to Snowflake

    Args:
        ramp_client: Ramp API client
        transformer: Data transformer
        snowflake: Snowflake connector
        stats: Sync statistics tracker

    Returns:
        True if successful, False otherwise
    """
    try:
        print("\n" + "-" * 60)
        print("SYNCING USERS")
        print("-" * 60)

        # Fetch users from Ramp
        users = ramp_client.fetch_users()
        stats.users_fetched = len(users)

        if not users:
            print("No users found")
            return True

        # Transform users
        print(f"Transforming {len(users)} users...")
        transformed = transformer.transform_batch_users(users)

        if not transformed:
            print("Warning: No users after transformation")
            return True

        # Upsert to Snowflake
        rows_synced = snowflake.upsert_users(transformed)
        stats.users_synced = rows_synced

        print(f"✓ User sync complete: {rows_synced} rows affected")
        return True

    except Exception as e:
        error_msg = f"User sync failed: {str(e)}"
        print(f"✗ {error_msg}")
        stats.add_error(error_msg)
        import traceback
        traceback.print_exc()
        return False


def sync_departments(
    ramp_client: RampAPIClient,
    transformer: DataTransformer,
    snowflake: SnowflakeConnector,
    stats: SyncStats
) -> bool:
    """
    Sync departments from Ramp to Snowflake

    Args:
        ramp_client: Ramp API client
        transformer: Data transformer
        snowflake: Snowflake connector
        stats: Sync statistics tracker

    Returns:
        True if successful, False otherwise
    """
    try:
        print("\n" + "-" * 60)
        print("SYNCING DEPARTMENTS")
        print("-" * 60)

        # Fetch departments from Ramp
        departments = ramp_client.fetch_departments()
        stats.departments_fetched = len(departments)

        if not departments:
            print("No departments found")
            return True

        # Transform departments
        print(f"Transforming {len(departments)} departments...")
        transformed = transformer.transform_batch_departments(departments)

        if not transformed:
            print("Warning: No departments after transformation")
            return True

        # Upsert to Snowflake
        rows_synced = snowflake.upsert_departments(transformed)
        stats.departments_synced = rows_synced

        print(f"✓ Department sync complete: {rows_synced} rows affected")
        return True

    except Exception as e:
        error_msg = f"Department sync failed: {str(e)}"
        print(f"✗ {error_msg}")
        stats.add_error(error_msg)
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main sync orchestration"""
    parser = argparse.ArgumentParser(description='Sync Ramp data to Snowflake')
    parser.add_argument(
        '--start-date',
        type=str,
        help='Start date for transaction sync (YYYY-MM-DD, default: 3 days ago)'
    )
    parser.add_argument(
        '--end-date',
        type=str,
        help='End date for transaction sync (YYYY-MM-DD, default: today)'
    )
    parser.add_argument(
        '--full-refresh',
        action='store_true',
        help='Sync all data from last 90 days (for initial setup)'
    )

    args = parser.parse_args()

    # Setup logging
    setup_logging()

    # Initialize stats tracker
    stats = SyncStats()

    print("=" * 60)
    print("RAMP TO SNOWFLAKE DAILY SYNC")
    print(f"Started: {stats.start_time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    try:
        # Initialize clients
        print("\nInitializing clients...")
        ramp_client = RampAPIClient()
        transformer = DataTransformer()
        snowflake = SnowflakeConnector()

        # Test connections
        print("\nTesting connections...")
        if not ramp_client.test_connection():
            print("✗ Ramp API connection failed. Aborting sync.")
            return 1

        if not snowflake.test_connection():
            print("✗ Snowflake connection failed. Aborting sync.")
            return 1

        # Determine date range for transactions
        if args.full_refresh:
            # Full refresh: last 90 days
            start_date = (datetime.now() - timedelta(days=90)).strftime('%Y-%m-%d')
            end_date = datetime.now().strftime('%Y-%m-%d')
            print("\n⚠ Full refresh mode: syncing last 90 days of transactions")
        else:
            # Default: last 3 days to today (captures PENDING → CLEARED transitions)
            start_date = args.start_date or (datetime.now() - timedelta(days=3)).strftime('%Y-%m-%d')
            end_date = args.end_date or datetime.now().strftime('%Y-%m-%d')

        # Sync all data sources
        success = True

        # 1. Sync users first (needed for foreign keys in transactions)
        if not sync_users(ramp_client, transformer, snowflake, stats):
            success = False

        # 2. Sync departments
        if not sync_departments(ramp_client, transformer, snowflake, stats):
            success = False

        # 3. Sync transactions
        if not sync_transactions(ramp_client, transformer, snowflake, start_date, end_date, stats):
            success = False

        # Close Snowflake connection
        snowflake.close_connection()

        # Print summary
        stats.print_summary()

        if success:
            print("\n✓ Daily sync completed successfully!")
            return 0
        else:
            print("\n⚠ Daily sync completed with errors. Check logs for details.")
            return 1

    except RampAPIError as e:
        error_msg = f"Ramp API Error: {str(e)}"
        print(f"\n✗ {error_msg}")
        stats.add_error(error_msg)
        stats.print_summary()
        return 1

    except SnowflakeError as e:
        error_msg = f"Snowflake Error: {str(e)}"
        print(f"\n✗ {error_msg}")
        stats.add_error(error_msg)
        stats.print_summary()
        return 1

    except Exception as e:
        error_msg = f"Unexpected Error: {str(e)}"
        print(f"\n✗ {error_msg}")
        import traceback
        traceback.print_exc()
        stats.add_error(error_msg)
        stats.print_summary()
        return 1


if __name__ == "__main__":
    exit(main())
