"""
Report Generator

Calculates metrics and prepares data for Google Sheets reports.
Queries Snowflake and generates spending breakdowns, comparisons, and visualizations.

Usage:
    from report_generator import ReportGenerator

    generator = ReportGenerator(snowflake_connector)
    metrics = generator.calculate_team_metrics('manager_123', '2026-02-03', '2026-02-09')
    sheet_data = generator.prepare_sheet_data(metrics)
"""

import sys
from typing import Dict, List, Tuple, Optional
from datetime import datetime, timedelta
from collections import defaultdict


class ReportGenerator:
    """Generates expense report metrics and data"""

    def __init__(self, snowflake_connector):
        """
        Initialize report generator

        Args:
            snowflake_connector: SnowflakeConnector instance
        """
        self.snowflake = snowflake_connector

    def calculate_team_metrics(
        self,
        manager_id: str,
        week_start: str,
        week_end: str
    ) -> Dict:
        """
        Calculate all metrics for a manager's team

        Args:
            manager_id: Manager's user ID
            week_start: Week start date (YYYY-MM-DD, Monday)
            week_end: Week end date (YYYY-MM-DD, Sunday)

        Returns:
            Dictionary with all calculated metrics
        """
        print(f"Calculating metrics for manager {manager_id}, week {week_start} to {week_end}...")

        # Get team transactions for the week
        transactions = self.snowflake.get_team_transactions(manager_id, week_start, week_end)

        # Calculate total spending
        total_spending = sum(float(t.get('AMOUNT', 0)) for t in transactions)
        transaction_count = len(transactions)

        # Get week-over-week comparison
        current_week, previous_week = self.snowflake.get_weekly_comparison(manager_id, week_start)
        wow_change = current_week - previous_week if previous_week > 0 else 0
        wow_change_pct = (wow_change / previous_week * 100) if previous_week > 0 else 0

        # Calculate breakdowns
        employee_breakdown = self.calculate_employee_breakdown(transactions)
        category_breakdown = self.calculate_category_breakdown(transactions)
        merchant_breakdown = self.calculate_merchant_breakdown(transactions)

        # Calculate average transaction size
        avg_transaction = total_spending / transaction_count if transaction_count > 0 else 0

        metrics = {
            'manager_id': manager_id,
            'week_start': week_start,
            'week_end': week_end,
            'total_spending': total_spending,
            'transaction_count': transaction_count,
            'avg_transaction': avg_transaction,
            'previous_week_spending': previous_week,
            'wow_change': wow_change,
            'wow_change_pct': wow_change_pct,
            'employee_breakdown': employee_breakdown,
            'category_breakdown': category_breakdown,
            'merchant_breakdown': merchant_breakdown,
            'raw_transactions': transactions
        }

        print(f"✓ Metrics calculated: ${total_spending:,.2f} total, {transaction_count} transactions")
        return metrics

    def calculate_employee_breakdown(self, transactions: List[Dict]) -> List[Dict]:
        """
        Calculate spending breakdown by employee

        Args:
            transactions: List of transaction dictionaries

        Returns:
            List of employee spending dictionaries, sorted by total descending
        """
        employee_data = defaultdict(lambda: {'transactions': 0, 'total': 0.0})

        for txn in transactions:
            employee_name = txn.get('EMPLOYEE_NAME', 'Unknown Employee')
            employee_email = txn.get('EMPLOYEE_EMAIL', '')
            amount = float(txn.get('AMOUNT', 0))

            employee_data[employee_name]['name'] = employee_name
            employee_data[employee_name]['email'] = employee_email
            employee_data[employee_name]['transactions'] += 1
            employee_data[employee_name]['total'] += amount

        # Convert to list and sort by total descending
        breakdown = list(employee_data.values())
        breakdown.sort(key=lambda x: x['total'], reverse=True)

        # Calculate percentage of total
        total_spending = sum(emp['total'] for emp in breakdown)
        for emp in breakdown:
            emp['percentage'] = (emp['total'] / total_spending * 100) if total_spending > 0 else 0

        return breakdown

    def calculate_category_breakdown(self, transactions: List[Dict]) -> List[Dict]:
        """
        Calculate spending breakdown by category

        Args:
            transactions: List of transaction dictionaries

        Returns:
            List of category spending dictionaries, sorted by total descending
        """
        category_data = defaultdict(lambda: {'transactions': 0, 'total': 0.0, 'avg': 0.0})

        for txn in transactions:
            category = txn.get('MERCHANT_CATEGORY', 'Uncategorized')
            amount = float(txn.get('AMOUNT', 0))

            category_data[category]['category'] = category
            category_data[category]['transactions'] += 1
            category_data[category]['total'] += amount

        # Convert to list
        breakdown = list(category_data.values())

        # Calculate averages
        for cat in breakdown:
            cat['avg'] = cat['total'] / cat['transactions'] if cat['transactions'] > 0 else 0

        # Sort by total descending
        breakdown.sort(key=lambda x: x['total'], reverse=True)

        # Calculate percentage of total
        total_spending = sum(cat['total'] for cat in breakdown)
        for cat in breakdown:
            cat['percentage'] = (cat['total'] / total_spending * 100) if total_spending > 0 else 0

        return breakdown

    def calculate_merchant_breakdown(self, transactions: List[Dict], top_n: int = 10) -> List[Dict]:
        """
        Calculate spending breakdown by merchant (top N)

        Args:
            transactions: List of transaction dictionaries
            top_n: Number of top merchants to return

        Returns:
            List of merchant spending dictionaries, sorted by total descending
        """
        merchant_data = defaultdict(lambda: {'transactions': 0, 'total': 0.0})

        for txn in transactions:
            merchant = txn.get('MERCHANT_NAME', 'Unknown Merchant')
            amount = float(txn.get('AMOUNT', 0))

            merchant_data[merchant]['merchant'] = merchant
            merchant_data[merchant]['transactions'] += 1
            merchant_data[merchant]['total'] += amount

        # Convert to list and sort by total descending
        breakdown = list(merchant_data.values())
        breakdown.sort(key=lambda x: x['total'], reverse=True)

        # Return top N
        return breakdown[:top_n]

    def calculate_wow_comparison(self, current_week: float, previous_week: float) -> Dict:
        """
        Calculate week-over-week comparison metrics

        Args:
            current_week: Current week spending
            previous_week: Previous week spending

        Returns:
            Dictionary with comparison metrics
        """
        change = current_week - previous_week
        change_pct = (change / previous_week * 100) if previous_week > 0 else 0

        # Determine trend
        if change > 0:
            trend = 'up'
            trend_symbol = '↑'
        elif change < 0:
            trend = 'down'
            trend_symbol = '↓'
        else:
            trend = 'flat'
            trend_symbol = '→'

        return {
            'current_week': current_week,
            'previous_week': previous_week,
            'change': change,
            'change_pct': change_pct,
            'trend': trend,
            'trend_symbol': trend_symbol
        }

    def prepare_sheet_data(self, metrics: Dict) -> Dict:
        """
        Prepare data for Google Sheets in structured format

        Args:
            metrics: Metrics dictionary from calculate_team_metrics

        Returns:
            Dictionary with data for each sheet tab
        """
        # Tab 1: Overview
        overview_data = [
            ['Week Range', f"{metrics['week_start']} to {metrics['week_end']}"],
            [''],
            ['Total Team Spending', f"${metrics['total_spending']:,.2f}"],
            ['Total Transactions', metrics['transaction_count']],
            ['Average Transaction', f"${metrics['avg_transaction']:,.2f}"],
            [''],
            ['Previous Week Spending', f"${metrics['previous_week_spending']:,.2f}"],
            ['Week-over-Week Change', f"${metrics['wow_change']:+,.2f} ({metrics['wow_change_pct']:+.1f}%)"],
        ]

        # Tab 2: Employee Breakdown
        employee_headers = [['Employee Name', 'Email', 'Transactions', 'Total Spent', '% of Team']]
        employee_rows = []
        for emp in metrics['employee_breakdown']:
            employee_rows.append([
                emp['name'],
                emp['email'],
                emp['transactions'],
                emp['total'],  # Will be formatted as currency in Sheets
                f"{emp['percentage']:.1f}%"
            ])

        employee_data = employee_headers + employee_rows

        # Tab 3: Category Breakdown
        category_headers = [['Category', 'Transactions', 'Total Spent', 'Avg Transaction', '% of Total']]
        category_rows = []
        for cat in metrics['category_breakdown']:
            category_rows.append([
                cat['category'],
                cat['transactions'],
                cat['total'],
                cat['avg'],
                f"{cat['percentage']:.1f}%"
            ])

        category_data = category_headers + category_rows

        # Tab 4: Merchant Breakdown (Top 10)
        merchant_headers = [['Merchant', 'Transactions', 'Total Spent', 'Notes']]
        merchant_rows = []
        for merch in metrics['merchant_breakdown']:
            merchant_rows.append([
                merch['merchant'],
                merch['transactions'],
                merch['total'],
                ''  # Empty notes column for manager comments
            ])

        merchant_data = merchant_headers + merchant_rows

        # Tab 5: Raw Transactions
        transaction_headers = [['Date', 'Employee', 'Merchant', 'Category', 'Amount', 'Memo']]
        transaction_rows = []
        for txn in metrics['raw_transactions']:
            transaction_rows.append([
                str(txn.get('TRANSACTION_DATE', '')),
                txn.get('EMPLOYEE_NAME', ''),
                txn.get('MERCHANT_NAME', ''),
                txn.get('MERCHANT_CATEGORY', ''),
                float(txn.get('AMOUNT', 0)),
                txn.get('MEMO', '')
            ])

        transaction_data = transaction_headers + transaction_rows

        return {
            'overview': overview_data,
            'employees': employee_data,
            'categories': category_data,
            'merchants': merchant_data,
            'transactions': transaction_data,
            'metrics': metrics  # Include raw metrics for charts
        }


def main():
    """Test the report generator with sample data"""
    try:
        print("=" * 60)
        print("Report Generator Test")
        print("=" * 60)

        # This is a standalone test - in production, use actual Snowflake connector
        print("\n⚠ This is a test mode with sample data")
        print("In production, initialize with actual SnowflakeConnector")

        # Sample metrics for testing
        sample_metrics = {
            'manager_id': 'mgr_123',
            'week_start': '2026-02-03',
            'week_end': '2026-02-09',
            'total_spending': 5432.18,
            'transaction_count': 47,
            'avg_transaction': 115.58,
            'previous_week_spending': 4921.45,
            'wow_change': 510.73,
            'wow_change_pct': 10.4,
            'employee_breakdown': [
                {'name': 'John Doe', 'email': 'john@example.com', 'transactions': 12, 'total': 1500.00, 'percentage': 27.6},
                {'name': 'Jane Smith', 'email': 'jane@example.com', 'transactions': 8, 'total': 980.50, 'percentage': 18.0},
            ],
            'category_breakdown': [
                {'category': 'Software & Services', 'transactions': 15, 'total': 2100.00, 'avg': 140.00, 'percentage': 38.7},
                {'category': 'Travel', 'transactions': 10, 'total': 1800.00, 'avg': 180.00, 'percentage': 33.1},
            ],
            'merchant_breakdown': [
                {'merchant': 'AWS', 'transactions': 5, 'total': 850.00},
                {'merchant': 'United Airlines', 'transactions': 2, 'total': 720.00},
            ],
            'raw_transactions': [
                {
                    'TRANSACTION_DATE': '2026-02-05 14:30:00',
                    'EMPLOYEE_NAME': 'John Doe',
                    'MERCHANT_NAME': 'AWS',
                    'MERCHANT_CATEGORY': 'Software & Services',
                    'AMOUNT': 150.00,
                    'MEMO': 'Monthly cloud hosting'
                }
            ]
        }

        # Create a minimal report generator for testing
        class MockSnowflake:
            pass

        generator = ReportGenerator(MockSnowflake())

        print("\nPreparing sheet data from sample metrics...")
        sheet_data = generator.prepare_sheet_data(sample_metrics)

        print("\n✓ Sheet data prepared successfully!")
        print(f"\nTabs generated:")
        print(f"  - Overview: {len(sheet_data['overview'])} rows")
        print(f"  - Employees: {len(sheet_data['employees'])} rows")
        print(f"  - Categories: {len(sheet_data['categories'])} rows")
        print(f"  - Merchants: {len(sheet_data['merchants'])} rows")
        print(f"  - Transactions: {len(sheet_data['transactions'])} rows")

        print("\n" + "=" * 60)
        print("✓ Report generator test passed!")
        print("=" * 60)

        return 0

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
