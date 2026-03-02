"""
Data Transformer

Normalizes and transforms Ramp API data to match the Snowflake schema.
Handles missing fields, nested JSON extraction, and data validation.

Usage:
    from data_transformer import DataTransformer

    transformer = DataTransformer()
    snowflake_transaction = transformer.transform_transaction(ramp_transaction)
    snowflake_user = transformer.transform_user(ramp_user)
    snowflake_dept = transformer.transform_department(ramp_dept)
"""

import sys
from datetime import datetime
from typing import Dict, List, Optional, Any
import pytz


class DataTransformer:
    """Transforms Ramp API data to Snowflake schema format"""

    def __init__(self, timezone: str = 'UTC'):
        """
        Initialize the data transformer

        Args:
            timezone: Timezone for timestamp normalization (default: UTC)
        """
        self.timezone = pytz.timezone(timezone)

    def _safe_get(self, data: Dict, *keys, default=None) -> Any:
        """
        Safely extract nested values from dictionary

        Args:
            data: Dictionary to extract from
            *keys: Nested keys to traverse
            default: Default value if key not found

        Returns:
            Value at the nested key path, or default if not found
        """
        current = data
        for key in keys:
            if isinstance(current, dict):
                current = current.get(key)
            else:
                return default

            if current is None:
                return default

        return current

    def _parse_timestamp(self, timestamp_str: Optional[str]) -> Optional[str]:
        """
        Parse and normalize timestamp string to Snowflake format

        Args:
            timestamp_str: ISO 8601 timestamp string or None

        Returns:
            Normalized timestamp string in format YYYY-MM-DD HH:MM:SS, or None
        """
        if not timestamp_str:
            return None

        try:
            # Parse ISO 8601 timestamp
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))

            # Convert to UTC (keep in UTC, don't convert to local timezone)
            dt_utc = dt.astimezone(pytz.UTC)

            # Format for Snowflake (TIMESTAMP_NTZ expects no timezone)
            return dt_utc.strftime('%Y-%m-%d %H:%M:%S')

        except (ValueError, AttributeError):
            print(f"Warning: Could not parse timestamp: {timestamp_str}")
            return None

    def _parse_date(self, date_str: Optional[str]) -> Optional[str]:
        """
        Parse date string to Snowflake DATE format

        Args:
            date_str: Date string (YYYY-MM-DD or ISO 8601)

        Returns:
            Date string in format YYYY-MM-DD, or None
        """
        if not date_str:
            return None

        try:
            # Handle ISO 8601 timestamp
            if 'T' in date_str:
                dt = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                return dt.strftime('%Y-%m-%d')

            # Handle YYYY-MM-DD format
            datetime.strptime(date_str, '%Y-%m-%d')
            return date_str

        except (ValueError, AttributeError):
            print(f"Warning: Could not parse date: {date_str}")
            return None

    def transform_transaction(self, ramp_transaction: Dict) -> Dict:
        """
        Transform a Ramp API transaction to Snowflake schema

        Args:
            ramp_transaction: Transaction dictionary from Ramp API

        Returns:
            Dictionary matching ramp_transactions table schema
        """
        # Extract card holder ID (may be nested)
        card_holder_id = (
            self._safe_get(ramp_transaction, 'card_holder', 'user_id') or
            self._safe_get(ramp_transaction, 'card_holder_id') or
            self._safe_get(ramp_transaction, 'user_id')
        )

        # Extract department ID
        department_id = (
            self._safe_get(ramp_transaction, 'card_holder', 'department_id') or
            self._safe_get(ramp_transaction, 'department_id')
        )

        # Extract merchant category
        merchant_category = (
            self._safe_get(ramp_transaction, 'sk_category_name') or
            self._safe_get(ramp_transaction, 'merchant_category') or
            'Uncategorized'
        )

        # Extract merchant name
        merchant_name = (
            self._safe_get(ramp_transaction, 'merchant_name') or
            self._safe_get(ramp_transaction, 'merchant', 'name') or
            'Unknown Merchant'
        )

        # Extract accounting category
        accounting_categories = self._safe_get(ramp_transaction, 'accounting_categories', default=[])
        accounting_category = None
        if accounting_categories and len(accounting_categories) > 0:
            accounting_category = accounting_categories[0].get('name')

        # Extract receipt URL
        receipts = self._safe_get(ramp_transaction, 'receipts', default=[])
        receipt_url = None
        if receipts and len(receipts) > 0:
            # Receipts can be either a list of dicts or a list of strings (receipt IDs)
            first_receipt = receipts[0]
            if isinstance(first_receipt, dict):
                receipt_url = first_receipt.get('receipt_url')
            elif isinstance(first_receipt, str):
                # If it's a string, it's a receipt ID - construct the URL
                receipt_url = f"https://app.ramp.com/receipts/{first_receipt}"

        # Extract NetSuite fields from accounting_field_selections
        netsuite_category = None
        netsuite_location = None
        netsuite_department = None
        netsuite_classification = None

        accounting_selections = self._safe_get(ramp_transaction, 'accounting_field_selections', default=[])
        for selection in accounting_selections:
            if selection.get('provider_name') == 'NetSuite':
                field_type = selection.get('type', '').upper()
                field_name = selection.get('name')

                if field_type == 'CATEGORY':
                    netsuite_category = field_name
                elif field_type == 'LOCATION':
                    netsuite_location = field_name
                elif field_type == 'DEPARTMENT':
                    netsuite_department = field_name
                elif field_type in ['CLASS', 'CLASSIFICATION']:
                    netsuite_classification = field_name

        # Extract original currency information
        original_txn = self._safe_get(ramp_transaction, 'original_transaction_amount', default={})
        original_currency_code = original_txn.get('currency_code')
        original_currency_amount = original_txn.get('amount')
        minor_unit_conversion = original_txn.get('minor_unit_conversion_rate', 100)

        # Convert original amount from minor units (e.g., cents to dollars)
        if original_currency_amount is not None:
            original_currency_amount = original_currency_amount / minor_unit_conversion

        # Calculate conversion rate (original currency to USD)
        conversion_rate = None
        usd_amount = ramp_transaction.get('amount')
        if original_currency_amount and usd_amount and original_currency_amount != 0:
            conversion_rate = usd_amount / original_currency_amount

        # Build transformed transaction
        transformed = {
            'transaction_id': ramp_transaction.get('id'),
            'card_holder_id': card_holder_id,
            'merchant_name': merchant_name,
            'merchant_category': merchant_category,
            'amount': ramp_transaction.get('amount'),
            'currency': ramp_transaction.get('currency_code', 'USD'),
            'transaction_date': self._parse_timestamp(
                ramp_transaction.get('user_transaction_time') or
                ramp_transaction.get('transaction_date')
            ),
            'post_date': self._parse_timestamp(ramp_transaction.get('settled_at')),
            'receipt_url': receipt_url,
            'memo': ramp_transaction.get('memo'),
            'accounting_category': accounting_category,
            'department_id': department_id,
            'sk_category_id': ramp_transaction.get('sk_category_id'),
            'state': ramp_transaction.get('state'),
            'netsuite_category': netsuite_category,
            'netsuite_location': netsuite_location,
            'netsuite_department': netsuite_department,
            'netsuite_classification': netsuite_classification,
            'original_currency_amount': original_currency_amount,
            'original_currency_code': original_currency_code,
            'conversion_rate': conversion_rate,
        }

        return self._validate_transaction(transformed)

    def transform_user(self, ramp_user: Dict) -> Dict:
        """
        Transform a Ramp API user to Snowflake schema

        Args:
            ramp_user: User dictionary from Ramp API

        Returns:
            Dictionary matching ramp_users table schema
        """
        transformed = {
            'user_id': ramp_user.get('id'),
            'first_name': ramp_user.get('first_name'),
            'last_name': ramp_user.get('last_name'),
            'email': ramp_user.get('email'),
            'manager_id': (
                self._safe_get(ramp_user, 'direct_manager_id') or
                self._safe_get(ramp_user, 'manager_id')
            ),
            'department_id': ramp_user.get('department_id'),
            'role': ramp_user.get('role'),
            'location_id': ramp_user.get('location_id'),
            'employment_status': ramp_user.get('status') or 'ACTIVE',
        }

        return self._validate_user(transformed)

    def transform_department(self, ramp_dept: Dict) -> Dict:
        """
        Transform a Ramp API department to Snowflake schema

        Args:
            ramp_dept: Department dictionary from Ramp API

        Returns:
            Dictionary matching ramp_departments table schema
        """
        transformed = {
            'department_id': ramp_dept.get('id'),
            'department_name': ramp_dept.get('name') or 'Unknown Department',
            'parent_department_id': ramp_dept.get('parent_id'),
        }

        return self._validate_department(transformed)

    def _validate_transaction(self, transaction: Dict) -> Dict:
        """
        Validate and apply defaults to transaction data

        Args:
            transaction: Transformed transaction dictionary

        Returns:
            Validated transaction dictionary

        Raises:
            ValueError: If required fields are missing
        """
        # Required fields
        if not transaction.get('transaction_id'):
            raise ValueError("Transaction missing required field: transaction_id")

        if not transaction.get('card_holder_id'):
            raise ValueError(f"Transaction {transaction['transaction_id']} missing card_holder_id")

        # Apply defaults for optional fields
        if not transaction.get('merchant_name'):
            transaction['merchant_name'] = 'Unknown Merchant'

        if not transaction.get('merchant_category'):
            transaction['merchant_category'] = 'Uncategorized'

        if transaction.get('amount') is None:
            raise ValueError(f"Transaction {transaction['transaction_id']} missing amount")

        if not transaction.get('currency'):
            transaction['currency'] = 'USD'

        if not transaction.get('transaction_date'):
            # Use current timestamp if missing
            transaction['transaction_date'] = datetime.now(self.timezone).strftime('%Y-%m-%d %H:%M:%S')

        return transaction

    def _validate_user(self, user: Dict) -> Dict:
        """
        Validate and apply defaults to user data

        Args:
            user: Transformed user dictionary

        Returns:
            Validated user dictionary

        Raises:
            ValueError: If required fields are missing
        """
        # Required fields
        if not user.get('user_id'):
            raise ValueError("User missing required field: user_id")

        if not user.get('email'):
            raise ValueError(f"User {user['user_id']} missing required field: email")

        # Apply defaults
        if not user.get('first_name'):
            user['first_name'] = 'Unknown'

        if not user.get('last_name'):
            user['last_name'] = 'User'

        if not user.get('employment_status'):
            user['employment_status'] = 'ACTIVE'

        return user

    def _validate_department(self, department: Dict) -> Dict:
        """
        Validate and apply defaults to department data

        Args:
            department: Transformed department dictionary

        Returns:
            Validated department dictionary

        Raises:
            ValueError: If required fields are missing
        """
        # Required fields
        if not department.get('department_id'):
            raise ValueError("Department missing required field: department_id")

        if not department.get('department_name'):
            department['department_name'] = 'Unknown Department'

        return department

    def transform_batch_transactions(self, transactions: List[Dict]) -> List[Dict]:
        """
        Transform a batch of transactions

        Args:
            transactions: List of Ramp API transactions

        Returns:
            List of transformed transactions
        """
        transformed = []
        errors = []

        for idx, txn in enumerate(transactions):
            try:
                transformed.append(self.transform_transaction(txn))
            except Exception as e:
                errors.append(f"Transaction {idx}: {str(e)}")

        if errors:
            print(f"Warning: {len(errors)} transactions failed transformation:")
            for error in errors[:10]:  # Show first 10 errors
                print(f"  - {error}")

        return transformed

    def transform_batch_users(self, users: List[Dict]) -> List[Dict]:
        """
        Transform a batch of users

        Args:
            users: List of Ramp API users

        Returns:
            List of transformed users
        """
        transformed = []
        errors = []

        for idx, user in enumerate(users):
            try:
                transformed.append(self.transform_user(user))
            except Exception as e:
                errors.append(f"User {idx}: {str(e)}")

        if errors:
            print(f"Warning: {len(errors)} users failed transformation:")
            for error in errors[:10]:
                print(f"  - {error}")

        return transformed

    def transform_batch_departments(self, departments: List[Dict]) -> List[Dict]:
        """
        Transform a batch of departments

        Args:
            departments: List of Ramp API departments

        Returns:
            List of transformed departments
        """
        transformed = []
        errors = []

        for idx, dept in enumerate(departments):
            try:
                transformed.append(self.transform_department(dept))
            except Exception as e:
                errors.append(f"Department {idx}: {str(e)}")

        if errors:
            print(f"Warning: {len(errors)} departments failed transformation:")
            for error in errors[:10]:
                print(f"  - {error}")

        return transformed


def main():
    """
    Test the data transformer with sample data
    """
    try:
        print("=" * 60)
        print("Data Transformer Test")
        print("=" * 60)

        transformer = DataTransformer()

        # Sample Ramp transaction
        sample_transaction = {
            'id': 'txn_12345',
            'card_holder': {
                'id': 'user_67890',
                'department_id': 'dept_11111'
            },
            'merchant_name': 'Acme Corp',
            'sk_category_name': 'Software & Services',
            'amount': 99.99,
            'currency_code': 'USD',
            'user_transaction_time': '2026-02-10T15:30:00Z',
            'settled_at': '2026-02-11T09:00:00Z',
            'memo': 'Monthly subscription',
            'state': 'CLEARED',
            'sk_category_id': 'cat_22222',
            'receipts': [{'receipt_url': 'https://example.com/receipt.pdf'}],
            'accounting_categories': [{'name': 'Software Expenses'}]
        }

        print("\nTransforming sample transaction...")
        transformed_txn = transformer.transform_transaction(sample_transaction)
        print("✓ Transaction transformed successfully")
        print(f"  Transaction ID: {transformed_txn['transaction_id']}")
        print(f"  Merchant: {transformed_txn['merchant_name']}")
        print(f"  Amount: ${transformed_txn['amount']} {transformed_txn['currency']}")
        print(f"  Date: {transformed_txn['transaction_date']}")

        # Sample Ramp user
        sample_user = {
            'id': 'user_67890',
            'first_name': 'John',
            'last_name': 'Doe',
            'email': 'john.doe@company.com',
            'direct_manager_id': 'user_99999',
            'department_id': 'dept_11111',
            'role': 'Employee',
            'status': 'ACTIVE'
        }

        print("\nTransforming sample user...")
        transformed_user = transformer.transform_user(sample_user)
        print("✓ User transformed successfully")
        print(f"  User ID: {transformed_user['user_id']}")
        print(f"  Name: {transformed_user['first_name']} {transformed_user['last_name']}")
        print(f"  Email: {transformed_user['email']}")
        print(f"  Manager ID: {transformed_user['manager_id']}")

        # Sample Ramp department
        sample_dept = {
            'id': 'dept_11111',
            'name': 'Engineering',
            'parent_id': 'dept_00000'
        }

        print("\nTransforming sample department...")
        transformed_dept = transformer.transform_department(sample_dept)
        print("✓ Department transformed successfully")
        print(f"  Department ID: {transformed_dept['department_id']}")
        print(f"  Name: {transformed_dept['department_name']}")
        print(f"  Parent ID: {transformed_dept['parent_department_id']}")

        print("\n" + "=" * 60)
        print("✓ All transformation tests passed!")
        print("=" * 60)

        return 0

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
