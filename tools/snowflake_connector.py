"""
Snowflake Connector

Manages all Snowflake database connections and operations including upserts,
queries, and connection management for the Ramp reporting system.

Usage:
    from snowflake_connector import SnowflakeConnector

    connector = SnowflakeConnector()
    connector.upsert_transactions(transactions)
    connector.upsert_users(users)
    team_transactions = connector.get_team_transactions('manager_123', '2026-02-03', '2026-02-09')
"""

import os
import sys
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from dotenv import load_dotenv
import snowflake.connector
from snowflake.connector import DictCursor
import pandas as pd

# Load environment variables
load_dotenv()


class SnowflakeError(Exception):
    """Custom exception for Snowflake errors"""
    pass


class SnowflakeConnector:
    """Connector for interacting with Snowflake database"""

    def __init__(self):
        """Initialize Snowflake connector with credentials from environment"""
        self.account = os.getenv('SNOWFLAKE_ACCOUNT')
        self.user = os.getenv('SNOWFLAKE_USER')
        self.password = os.getenv('SNOWFLAKE_PASSWORD')
        self.warehouse = os.getenv('SNOWFLAKE_WAREHOUSE', 'COMPUTE_WH')
        self.database = os.getenv('SNOWFLAKE_DATABASE', 'RAMP_REPORTING')
        self.schema = os.getenv('SNOWFLAKE_SCHEMA', 'PUBLIC')
        self.role = os.getenv('SNOWFLAKE_ROLE', 'ACCOUNTADMIN')

        # Validate required credentials
        if not all([self.account, self.user, self.password]):
            raise SnowflakeError(
                "Missing Snowflake credentials. Ensure SNOWFLAKE_ACCOUNT, "
                "SNOWFLAKE_USER, and SNOWFLAKE_PASSWORD are set in .env"
            )

        self.connection = None

        print(f"Snowflake Connector initialized for {self.database}.{self.schema}")

    def get_connection(self, retries: int = 3) -> snowflake.connector.SnowflakeConnection:
        """
        Establish or return existing Snowflake connection with retry logic

        Args:
            retries: Number of connection attempts

        Returns:
            Snowflake connection object

        Raises:
            SnowflakeError: If connection fails after all retries
        """
        # Return existing connection if still active
        if self.connection and not self.connection.is_closed():
            return self.connection

        for attempt in range(retries):
            try:
                print(f"Connecting to Snowflake (attempt {attempt + 1}/{retries})...")

                self.connection = snowflake.connector.connect(
                    account=self.account,
                    user=self.user,
                    password=self.password,
                    warehouse=self.warehouse,
                    database=self.database,
                    schema=self.schema,
                    role=self.role,
                    client_session_keep_alive=True
                )

                print("✓ Connected to Snowflake successfully")
                return self.connection

            except Exception as e:
                print(f"Connection attempt {attempt + 1} failed: {str(e)}")

                if attempt < retries - 1:
                    import time
                    time.sleep(5)  # Wait 5 seconds before retry
                else:
                    raise SnowflakeError(f"Failed to connect to Snowflake after {retries} attempts: {str(e)}")

    def close_connection(self):
        """Close the Snowflake connection"""
        if self.connection and not self.connection.is_closed():
            self.connection.close()
            print("Snowflake connection closed")

    def execute_query(self, query: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Execute a SELECT query and return results

        Args:
            query: SQL query string
            params: Query parameters for binding

        Returns:
            List of result dictionaries
        """
        conn = self.get_connection()
        cursor = conn.cursor(DictCursor)

        try:
            cursor.execute(query, params)
            results = cursor.fetchall()
            return results
        finally:
            cursor.close()

    def execute_non_query(self, query: str, params: Optional[Dict] = None) -> int:
        """
        Execute INSERT, UPDATE, DELETE, or MERGE query

        Args:
            query: SQL query string
            params: Query parameters for binding

        Returns:
            Number of rows affected
        """
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute(query, params)
            conn.commit()
            return cursor.rowcount
        except Exception as e:
            conn.rollback()
            raise SnowflakeError(f"Query execution failed: {str(e)}")
        finally:
            cursor.close()

    def upsert_transactions(self, transactions: List[Dict]) -> int:
        """
        Insert or update transactions using MERGE statement

        Args:
            transactions: List of transaction dictionaries

        Returns:
            Number of transactions processed
        """
        if not transactions:
            print("No transactions to upsert")
            return 0

        print(f"Upserting {len(transactions)} transactions...")

        # Create temporary table and load data
        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # Create temp table
            cursor.execute("""
                CREATE TEMPORARY TABLE temp_transactions (
                    transaction_id VARCHAR(255),
                    card_holder_id VARCHAR(255),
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
                    netsuite_category VARCHAR(500),
                    netsuite_location VARCHAR(500),
                    netsuite_department VARCHAR(500),
                    netsuite_classification VARCHAR(500),
                    original_currency_amount DECIMAL(18, 2),
                    original_currency_code VARCHAR(10),
                    conversion_rate DECIMAL(18, 6)
                )
            """)

            # Insert data into temp table in batches
            batch_size = 1000
            total_inserted = 0

            for i in range(0, len(transactions), batch_size):
                batch = transactions[i:i + batch_size]

                # Build values clause
                values = []
                for txn in batch:
                    values.append(f"""(
                        '{txn['transaction_id']}',
                        '{txn['card_holder_id']}',
                        {self._sql_string(txn.get('merchant_name'))},
                        {self._sql_string(txn.get('merchant_category'))},
                        {txn.get('amount')},
                        {self._sql_string(txn.get('currency'))},
                        {self._sql_timestamp(txn.get('transaction_date'))},
                        {self._sql_timestamp(txn.get('post_date'))},
                        {self._sql_string(txn.get('receipt_url'))},
                        {self._sql_string(txn.get('memo'))},
                        {self._sql_string(txn.get('accounting_category'))},
                        {self._sql_string(txn.get('department_id'))},
                        {self._sql_string(txn.get('sk_category_id'))},
                        {self._sql_string(txn.get('state'))},
                        {self._sql_string(txn.get('netsuite_category'))},
                        {self._sql_string(txn.get('netsuite_location'))},
                        {self._sql_string(txn.get('netsuite_department'))},
                        {self._sql_string(txn.get('netsuite_classification'))},
                        {txn.get('original_currency_amount') if txn.get('original_currency_amount') is not None else 'NULL'},
                        {self._sql_string(txn.get('original_currency_code'))},
                        {txn.get('conversion_rate') if txn.get('conversion_rate') is not None else 'NULL'}
                    )""")

                insert_query = f"""
                    INSERT INTO temp_transactions VALUES {','.join(values)}
                """

                cursor.execute(insert_query)
                total_inserted += len(batch)
                print(f"  Loaded {total_inserted}/{len(transactions)} transactions to temp table")

            # Perform MERGE
            merge_query = """
                MERGE INTO ramp_transactions AS target
                USING temp_transactions AS source
                ON target.transaction_id = source.transaction_id
                WHEN MATCHED THEN UPDATE SET
                    card_holder_id = source.card_holder_id,
                    merchant_name = source.merchant_name,
                    merchant_category = source.merchant_category,
                    amount = source.amount,
                    currency = source.currency,
                    transaction_date = source.transaction_date,
                    post_date = source.post_date,
                    receipt_url = source.receipt_url,
                    memo = source.memo,
                    accounting_category = source.accounting_category,
                    department_id = source.department_id,
                    sk_category_id = source.sk_category_id,
                    state = source.state,
                    netsuite_category = source.netsuite_category,
                    netsuite_location = source.netsuite_location,
                    netsuite_department = source.netsuite_department,
                    netsuite_classification = source.netsuite_classification,
                    original_currency_amount = source.original_currency_amount,
                    original_currency_code = source.original_currency_code,
                    conversion_rate = source.conversion_rate,
                    updated_at = CURRENT_TIMESTAMP()
                WHEN NOT MATCHED THEN INSERT (
                    transaction_id, card_holder_id, merchant_name, merchant_category,
                    amount, currency, transaction_date, post_date, receipt_url, memo,
                    accounting_category, department_id, sk_category_id, state,
                    netsuite_category, netsuite_location, netsuite_department, netsuite_classification,
                    original_currency_amount, original_currency_code, conversion_rate
                ) VALUES (
                    source.transaction_id, source.card_holder_id, source.merchant_name,
                    source.merchant_category, source.amount, source.currency,
                    source.transaction_date, source.post_date, source.receipt_url,
                    source.memo, source.accounting_category, source.department_id,
                    source.sk_category_id, source.state,
                    source.netsuite_category, source.netsuite_location, source.netsuite_department,
                    source.netsuite_classification, source.original_currency_amount,
                    source.original_currency_code, source.conversion_rate
                )
            """

            cursor.execute(merge_query)
            rows_affected = cursor.rowcount
            conn.commit()

            print(f"✓ Upserted {rows_affected} transactions")
            return rows_affected

        except Exception as e:
            conn.rollback()
            raise SnowflakeError(f"Transaction upsert failed: {str(e)}")
        finally:
            cursor.close()

    def upsert_users(self, users: List[Dict]) -> int:
        """
        Insert or update users using MERGE statement

        Args:
            users: List of user dictionaries

        Returns:
            Number of users processed
        """
        if not users:
            print("No users to upsert")
            return 0

        print(f"Upserting {len(users)} users...")

        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # Create temp table
            cursor.execute("""
                CREATE TEMPORARY TABLE temp_users (
                    user_id VARCHAR(255),
                    first_name VARCHAR(255),
                    last_name VARCHAR(255),
                    email VARCHAR(500),
                    manager_id VARCHAR(255),
                    department_id VARCHAR(255),
                    role VARCHAR(100),
                    location_id VARCHAR(255),
                    employment_status VARCHAR(50)
                )
            """)

            # Insert data
            values = []
            for user in users:
                values.append(f"""(
                    '{user['user_id']}',
                    {self._sql_string(user.get('first_name'))},
                    {self._sql_string(user.get('last_name'))},
                    '{user['email']}',
                    {self._sql_string(user.get('manager_id'))},
                    {self._sql_string(user.get('department_id'))},
                    {self._sql_string(user.get('role'))},
                    {self._sql_string(user.get('location_id'))},
                    {self._sql_string(user.get('employment_status'))}
                )""")

            insert_query = f"""
                INSERT INTO temp_users VALUES {','.join(values)}
            """
            cursor.execute(insert_query)

            # Perform MERGE
            merge_query = """
                MERGE INTO ramp_users AS target
                USING temp_users AS source
                ON target.user_id = source.user_id
                WHEN MATCHED THEN UPDATE SET
                    first_name = source.first_name,
                    last_name = source.last_name,
                    email = source.email,
                    manager_id = source.manager_id,
                    department_id = source.department_id,
                    role = source.role,
                    location_id = source.location_id,
                    employment_status = source.employment_status,
                    updated_at = CURRENT_TIMESTAMP()
                WHEN NOT MATCHED THEN INSERT (
                    user_id, first_name, last_name, email, manager_id,
                    department_id, role, location_id, employment_status
                ) VALUES (
                    source.user_id, source.first_name, source.last_name,
                    source.email, source.manager_id, source.department_id,
                    source.role, source.location_id, source.employment_status
                )
            """

            cursor.execute(merge_query)
            rows_affected = cursor.rowcount
            conn.commit()

            print(f"✓ Upserted {rows_affected} users")
            return rows_affected

        except Exception as e:
            conn.rollback()
            raise SnowflakeError(f"User upsert failed: {str(e)}")
        finally:
            cursor.close()

    def upsert_departments(self, departments: List[Dict]) -> int:
        """
        Insert or update departments using MERGE statement

        Args:
            departments: List of department dictionaries

        Returns:
            Number of departments processed
        """
        if not departments:
            print("No departments to upsert")
            return 0

        print(f"Upserting {len(departments)} departments...")

        conn = self.get_connection()
        cursor = conn.cursor()

        try:
            # Create temp table
            cursor.execute("""
                CREATE TEMPORARY TABLE temp_departments (
                    department_id VARCHAR(255),
                    department_name VARCHAR(500),
                    parent_department_id VARCHAR(255)
                )
            """)

            # Insert data
            values = []
            for dept in departments:
                values.append(f"""(
                    '{dept['department_id']}',
                    {self._sql_string(dept.get('department_name'))},
                    {self._sql_string(dept.get('parent_department_id'))}
                )""")

            insert_query = f"""
                INSERT INTO temp_departments VALUES {','.join(values)}
            """
            cursor.execute(insert_query)

            # Perform MERGE
            merge_query = """
                MERGE INTO ramp_departments AS target
                USING temp_departments AS source
                ON target.department_id = source.department_id
                WHEN MATCHED THEN UPDATE SET
                    department_name = source.department_name,
                    parent_department_id = source.parent_department_id,
                    updated_at = CURRENT_TIMESTAMP()
                WHEN NOT MATCHED THEN INSERT (
                    department_id, department_name, parent_department_id
                ) VALUES (
                    source.department_id, source.department_name, source.parent_department_id
                )
            """

            cursor.execute(merge_query)
            rows_affected = cursor.rowcount
            conn.commit()

            print(f"✓ Upserted {rows_affected} departments")
            return rows_affected

        except Exception as e:
            conn.rollback()
            raise SnowflakeError(f"Department upsert failed: {str(e)}")
        finally:
            cursor.close()

    def get_team_transactions(
        self,
        manager_id: str,
        start_date: str,
        end_date: str
    ) -> List[Dict]:
        """
        Get all transactions for a manager's team within a date range

        Args:
            manager_id: Manager's user ID
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)

        Returns:
            List of transaction dictionaries
        """
        query = """
            SELECT
                t.*,
                u.first_name || ' ' || u.last_name as employee_name,
                u.email as employee_email
            FROM ramp_transactions t
            JOIN ramp_users u ON t.card_holder_id = u.user_id
            WHERE u.manager_id = %(manager_id)s
              AND t.transaction_date >= %(start_date)s
              AND t.transaction_date < %(end_date)s
            ORDER BY t.transaction_date DESC, t.state DESC
        """

        params = {
            'manager_id': manager_id,
            'start_date': start_date,
            'end_date': end_date
        }

        return self.execute_query(query, params)

    def get_team_members(self, manager_id: str) -> List[Dict]:
        """
        Get all team members for a specific manager

        Args:
            manager_id: Manager's user ID

        Returns:
            List of user dictionaries
        """
        query = """
            SELECT *
            FROM ramp_users
            WHERE manager_id = %(manager_id)s
            ORDER BY last_name, first_name
        """

        return self.execute_query(query, {'manager_id': manager_id})

    def get_weekly_comparison(self, manager_id: str, week_start: str) -> Tuple[float, float]:
        """
        Get current week and previous week spending for comparison

        Args:
            manager_id: Manager's user ID
            week_start: Current week start date (YYYY-MM-DD)

        Returns:
            Tuple of (current_week_total, previous_week_total)
        """
        # Calculate previous week start
        from datetime import datetime, timedelta
        current = datetime.strptime(week_start, '%Y-%m-%d')
        previous = current - timedelta(days=7)
        current_end = current + timedelta(days=6)
        previous_end = previous + timedelta(days=6)

        query = """
            SELECT
                SUM(CASE
                    WHEN t.transaction_date >= %(current_start)s
                     AND t.transaction_date <= %(current_end)s
                    THEN t.amount
                    ELSE 0
                END) as current_week,
                SUM(CASE
                    WHEN t.transaction_date >= %(previous_start)s
                     AND t.transaction_date <= %(previous_end)s
                    THEN t.amount
                    ELSE 0
                END) as previous_week
            FROM ramp_transactions t
            JOIN ramp_users u ON t.card_holder_id = u.user_id
            WHERE u.manager_id = %(manager_id)s
              AND t.transaction_date >= %(previous_start)s
              AND t.transaction_date <= %(current_end)s
        """

        params = {
            'manager_id': manager_id,
            'current_start': week_start,
            'current_end': current_end.strftime('%Y-%m-%d'),
            'previous_start': previous.strftime('%Y-%m-%d'),
            'previous_end': previous_end.strftime('%Y-%m-%d')
        }

        result = self.execute_query(query, params)

        if result:
            return (
                float(result[0].get('CURRENT_WEEK') or 0),
                float(result[0].get('PREVIOUS_WEEK') or 0)
            )

        return (0.0, 0.0)

    def update_report_metadata(
        self,
        manager_id: str,
        manager_email: str,
        sheet_id: str,
        sheet_url: str,
        week_start: str,
        week_end: str
    ) -> int:
        """
        Update or insert manager report metadata

        Args:
            manager_id: Manager's user ID
            manager_email: Manager's email
            sheet_id: Google Sheet ID
            sheet_url: Google Sheet URL
            week_start: Week start date (YYYY-MM-DD)
            week_end: Week end date (YYYY-MM-DD)

        Returns:
            Number of rows affected
        """
        query = """
            MERGE INTO manager_report_metadata AS target
            USING (SELECT
                %(manager_id)s as manager_id,
                %(manager_email)s as manager_email,
                %(sheet_id)s as sheet_id,
                %(sheet_url)s as sheet_url,
                CURRENT_TIMESTAMP() as last_generated,
                %(week_start)s as last_week_start,
                %(week_end)s as last_week_end
            ) AS source
            ON target.manager_id = source.manager_id
            WHEN MATCHED THEN UPDATE SET
                manager_email = source.manager_email,
                sheet_id = source.sheet_id,
                sheet_url = source.sheet_url,
                last_generated = source.last_generated,
                last_week_start = source.last_week_start,
                last_week_end = source.last_week_end,
                updated_at = CURRENT_TIMESTAMP()
            WHEN NOT MATCHED THEN INSERT (
                manager_id, manager_email, sheet_id, sheet_url,
                last_generated, last_week_start, last_week_end
            ) VALUES (
                source.manager_id, source.manager_email, source.sheet_id,
                source.sheet_url, source.last_generated, source.last_week_start,
                source.last_week_end
            )
        """

        params = {
            'manager_id': manager_id,
            'manager_email': manager_email,
            'sheet_id': sheet_id,
            'sheet_url': sheet_url,
            'week_start': week_start,
            'week_end': week_end
        }

        return self.execute_non_query(query, params)

    def get_all_managers(self) -> List[Dict]:
        """
        Get all managers (users who have direct reports)

        Returns:
            List of manager dictionaries with team size
        """
        query = """
            SELECT * FROM managers_with_teams
            ORDER BY manager_name
        """

        return self.execute_query(query)

    def _sql_string(self, value: Optional[str]) -> str:
        """
        Format string value for SQL (with NULL handling)

        Args:
            value: String value or None

        Returns:
            Formatted SQL string
        """
        if value is None:
            return 'NULL'

        # Convert to string if not already
        if not isinstance(value, str):
            value = str(value)

        # Escape single quotes
        escaped = value.replace("'", "''")
        return f"'{escaped}'"

    def _sql_timestamp(self, value: Optional[str]) -> str:
        """
        Format timestamp value for SQL

        Args:
            value: Timestamp string or None

        Returns:
            Formatted SQL timestamp
        """
        if value is None:
            return 'NULL'

        return f"'{value}'"

    def test_connection(self) -> bool:
        """
        Test the Snowflake connection

        Returns:
            True if connection successful, False otherwise
        """
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT CURRENT_VERSION()")
            version = cursor.fetchone()
            cursor.close()
            print(f"✓ Connected to Snowflake version: {version[0]}")
            return True
        except Exception as e:
            print(f"✗ Snowflake connection test failed: {str(e)}")
            return False

    def close(self):
        """
        Close the Snowflake connection pool

        Note: Connection pool is managed automatically and will close
        connections when they're no longer needed. This method is provided
        for compatibility but doesn't require explicit cleanup.
        """
        # Connection pool cleanup happens automatically
        # This method exists for API compatibility
        pass


def main():
    """
    Test the Snowflake connector
    """
    try:
        print("=" * 60)
        print("Snowflake Connector Test")
        print("=" * 60)

        connector = SnowflakeConnector()

        # Test connection
        if not connector.test_connection():
            return 1

        print("\n" + "=" * 60)
        print("✓ Snowflake connector is ready!")
        print("=" * 60)

        connector.close_connection()
        return 0

    except SnowflakeError as e:
        print(f"\n✗ Snowflake Error: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
