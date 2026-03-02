"""
Create Comprehensive Overview Sheet

Creates a single Google Sheet with multiple analytical tabs for reviewing
transaction data. Used for QA and data validation.

Usage:
    python tools/create_overview_sheet.py --month 2026-01
"""

import sys
import os
import argparse
from datetime import datetime, timedelta
from typing import Dict, List
from collections import defaultdict

# Add tools directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from snowflake_connector import SnowflakeConnector
from google_sheets_manager import GoogleSheetsManager


def safe_float(value):
    """Convert Decimal/numeric values to float for JSON serialization"""
    if value is None:
        return 0
    try:
        return float(value)
    except (TypeError, ValueError):
        return value


def get_month_range(month_str: str) -> tuple:
    """
    Get start and end date for a month

    Args:
        month_str: Month in YYYY-MM format

    Returns:
        Tuple of (start_date, end_date) as strings
    """
    dt = datetime.strptime(month_str, '%Y-%m')
    start_date = dt.strftime('%Y-%m-01')

    # Get last day of month
    if dt.month == 12:
        next_month = dt.replace(year=dt.year + 1, month=1, day=1)
    else:
        next_month = dt.replace(month=dt.month + 1, day=1)

    end_date = (next_month - timedelta(days=1)).strftime('%Y-%m-%d')

    return start_date, end_date


def create_overview_tab(transactions: List[Dict]) -> List[List]:
    """Create overview/summary tab with key metrics"""

    total_amount = sum(safe_float(t.get('AMOUNT', 0)) for t in transactions)
    cleared_txns = [t for t in transactions if t.get('STATE') == 'CLEARED']
    pending_txns = [t for t in transactions if t.get('STATE') == 'PENDING']
    cleared_amount = sum(safe_float(t.get('AMOUNT', 0)) for t in cleared_txns)
    pending_amount = sum(safe_float(t.get('AMOUNT', 0)) for t in pending_txns)

    unique_employees = len(set(t.get('CARD_HOLDER_ID') for t in transactions))
    unique_merchants = len(set(t.get('MERCHANT_NAME') for t in transactions if t.get('MERCHANT_NAME')))

    # Get date range
    dates = [t.get('TRANSACTION_DATE') for t in transactions if t.get('TRANSACTION_DATE')]
    min_date = min(dates).strftime('%Y-%m-%d') if dates else 'N/A'
    max_date = max(dates).strftime('%Y-%m-%d') if dates else 'N/A'

    data = [
        ['OVERVIEW - TRANSACTION SUMMARY'],
        [''],
        ['Metric', 'Value'],
        ['Total Transactions', len(transactions)],
        ['CLEARED Transactions', len(cleared_txns)],
        ['PENDING Transactions', len(pending_txns)],
        [''],
        ['Total Amount', f'${total_amount:,.2f}'],
        ['CLEARED Amount', f'${cleared_amount:,.2f}'],
        ['PENDING Amount', f'${pending_amount:,.2f}'],
        [''],
        ['Unique Employees', unique_employees],
        ['Unique Merchants', unique_merchants],
        [''],
        ['Date Range', f'{min_date} to {max_date}'],
        [''],
        ['Generated', datetime.now().strftime('%Y-%m-%d %H:%M:%S')],
    ]

    return data


def create_all_transactions_tab(transactions: List[Dict]) -> List[List]:
    """Create tab with all transaction details"""

    headers = [
        'Transaction Date', 'Employee', 'Merchant', 'Category', 'Amount',
        'Currency', 'State', 'Department', 'Memo', 'Receipt URL'
    ]

    rows = [headers]

    for t in sorted(transactions, key=lambda x: x.get('TRANSACTION_DATE', ''), reverse=True):
        rows.append([
            t.get('TRANSACTION_DATE', '').strftime('%Y-%m-%d %H:%M') if t.get('TRANSACTION_DATE') else '',
            t.get('EMPLOYEE_NAME', ''),
            t.get('MERCHANT_NAME', ''),
            t.get('MERCHANT_CATEGORY', ''),
            safe_float(t.get('AMOUNT', 0)),
            t.get('CURRENCY', ''),
            t.get('STATE', ''),
            t.get('DEPARTMENT_ID', ''),
            t.get('MEMO', ''),
            t.get('RECEIPT_URL', ''),
        ])

    return rows


def create_by_employee_tab(transactions: List[Dict]) -> List[List]:
    """Create tab grouped by employee"""

    by_employee = defaultdict(lambda: {'count': 0, 'total': 0, 'transactions': []})

    for t in transactions:
        emp_name = t.get('EMPLOYEE_NAME', 'Unknown')
        emp_email = t.get('EMPLOYEE_EMAIL', '')
        key = f"{emp_name} ({emp_email})"

        by_employee[key]['count'] += 1
        by_employee[key]['total'] += safe_float(t.get('AMOUNT', 0))
        by_employee[key]['transactions'].append(t)

    headers = ['Employee', 'Transaction Count', 'Total Amount', 'Average Amount', 'CLEARED', 'PENDING']
    rows = [headers]

    for emp, data in sorted(by_employee.items(), key=lambda x: x[1]['total'], reverse=True):
        cleared = sum(1 for t in data['transactions'] if t.get('STATE') == 'CLEARED')
        pending = sum(1 for t in data['transactions'] if t.get('STATE') == 'PENDING')
        avg_amount = data['total'] / data['count'] if data['count'] > 0 else 0

        rows.append([
            emp,
            data['count'],
            data['total'],
            avg_amount,
            cleared,
            pending,
        ])

    return rows


def create_by_category_tab(transactions: List[Dict]) -> List[List]:
    """Create tab grouped by merchant category"""

    by_category = defaultdict(lambda: {'count': 0, 'total': 0})

    for t in transactions:
        category = t.get('MERCHANT_CATEGORY') or 'Uncategorized'
        by_category[category]['count'] += 1
        by_category[category]['total'] += safe_float(t.get('AMOUNT', 0))

    headers = ['Category', 'Transaction Count', 'Total Amount', 'Average Amount', '% of Total']
    rows = [headers]

    total_amount = sum(d['total'] for d in by_category.values())

    for category, data in sorted(by_category.items(), key=lambda x: x[1]['total'], reverse=True):
        avg_amount = data['total'] / data['count'] if data['count'] > 0 else 0
        pct = (data['total'] / total_amount * 100) if total_amount > 0 else 0

        rows.append([
            category,
            data['count'],
            data['total'],
            avg_amount,
            f'{pct:.1f}%',
        ])

    return rows


def create_by_merchant_tab(transactions: List[Dict]) -> List[List]:
    """Create tab grouped by merchant"""

    by_merchant = defaultdict(lambda: {'count': 0, 'total': 0})

    for t in transactions:
        merchant = t.get('MERCHANT_NAME') or 'Unknown'
        by_merchant[merchant]['count'] += 1
        by_merchant[merchant]['total'] += safe_float(t.get('AMOUNT', 0))

    headers = ['Merchant', 'Transaction Count', 'Total Amount', 'Average Amount']
    rows = [headers]

    for merchant, data in sorted(by_merchant.items(), key=lambda x: x[1]['total'], reverse=True):
        avg_amount = data['total'] / data['count'] if data['count'] > 0 else 0

        rows.append([
            merchant,
            data['count'],
            data['total'],
            avg_amount,
        ])

    return rows


def create_by_state_tab(transactions: List[Dict]) -> List[List]:
    """Create tab showing transaction state breakdown"""

    by_state = defaultdict(lambda: {'count': 0, 'total': 0, 'transactions': []})

    for t in transactions:
        state = t.get('STATE', 'UNKNOWN')
        by_state[state]['count'] += 1
        by_state[state]['total'] += safe_float(t.get('AMOUNT', 0))
        by_state[state]['transactions'].append(t)

    headers = ['State', 'Transaction Count', 'Total Amount', 'Average Amount', '% of Count', '% of Amount']
    rows = [headers]

    total_count = sum(d['count'] for d in by_state.values())
    total_amount = sum(d['total'] for d in by_state.values())

    for state, data in sorted(by_state.items(), key=lambda x: x[1]['count'], reverse=True):
        avg_amount = data['total'] / data['count'] if data['count'] > 0 else 0
        pct_count = (data['count'] / total_count * 100) if total_count > 0 else 0
        pct_amount = (data['total'] / total_amount * 100) if total_amount > 0 else 0

        rows.append([
            state,
            data['count'],
            data['total'],
            avg_amount,
            f'{pct_count:.1f}%',
            f'{pct_amount:.1f}%',
        ])

    return rows


def main():
    parser = argparse.ArgumentParser(description='Create or update comprehensive overview sheet')
    parser.add_argument('--month', type=str, help='Single month to analyze (YYYY-MM format)')
    parser.add_argument('--start-date', type=str, help='Start date (YYYY-MM-DD format)')
    parser.add_argument('--end-date', type=str, help='End date (YYYY-MM-DD format)')
    parser.add_argument('--sheet-id', type=str, help='Existing sheet ID to update instead of creating new')

    args = parser.parse_args()

    # Resolve date range
    if args.month:
        start_date, end_date = get_month_range(args.month)
        label = args.month
    elif args.start_date and args.end_date:
        start_date, end_date = args.start_date, args.end_date
        label = f"{start_date} to {end_date}"
    else:
        print("❌ Provide either --month or both --start-date and --end-date")
        return 1

    print(f"\n{'='*60}")
    print(f"RAMP OVERVIEW SHEET: {label}")
    print(f"{'='*60}\n")
    print(f"Date range: {start_date} to {end_date}\n")

    # Initialize connectors
    print("Initializing Snowflake connection...")
    sf = SnowflakeConnector()

    print("Initializing Google Sheets manager...")
    sheets = GoogleSheetsManager()

    # Fetch all transactions for the range
    print(f"Fetching transactions from Snowflake...\n")
    query = """
        SELECT
            t.*,
            u.first_name || ' ' || u.last_name as employee_name,
            u.email as employee_email
        FROM ramp_transactions t
        LEFT JOIN ramp_users u ON t.card_holder_id = u.user_id
        WHERE t.transaction_date >= %(start_date)s
          AND t.transaction_date <= %(end_date)s
        ORDER BY t.transaction_date DESC
    """

    transactions = sf.execute_query(query, {
        'start_date': start_date,
        'end_date': end_date
    })

    print(f"Retrieved {len(transactions)} transactions\n")

    if not transactions:
        print("❌ No transactions found for this period")
        return 1

    # Create or update Google Sheet
    sheet_title = f"Ramp Overview - {label}"

    if args.sheet_id:
        # Update existing sheet
        spreadsheet_id = args.sheet_id
        print(f"Updating existing sheet: {spreadsheet_id}...")

        # Update title
        sheets.service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={'requests': [{'updateSpreadsheetProperties': {
                'properties': {'title': sheet_title},
                'fields': 'title'
            }}]}
        ).execute()

        sheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
        print(f"✓ Updating sheet: {sheet_url}\n")
    else:
        # Create new sheet
        print(f"Creating Google Sheet: {sheet_title}...")
        spreadsheet = sheets.service.spreadsheets().create(body={
            'properties': {'title': sheet_title}
        }).execute()
        spreadsheet_id = spreadsheet['spreadsheetId']
        sheet_url = spreadsheet['spreadsheetUrl']
        print(f"✓ Created sheet: {sheet_url}\n")

    # Prepare all tabs
    tabs = {
        'Overview': create_overview_tab(transactions),
        'All Transactions': create_all_transactions_tab(transactions),
        'By Employee': create_by_employee_tab(transactions),
        'By Category': create_by_category_tab(transactions),
        'By Merchant': create_by_merchant_tab(transactions),
        'By State': create_by_state_tab(transactions),
    }

    # Set up tabs
    print("Setting up tabs...")
    sheet_metadata = sheets.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    existing_tabs = {s['properties']['title']: s['properties']['sheetId']
                     for s in sheet_metadata['sheets']}

    tab_names = list(tabs.keys())
    requests = []

    if args.sheet_id:
        # Updating existing sheet: clear all existing tab data first,
        # then add any missing tabs
        for tab_name in tab_names:
            if tab_name not in existing_tabs:
                requests.append({'addSheet': {'properties': {'title': tab_name}}})
                print(f"  + Adding new tab: {tab_name}")
    else:
        # New sheet: rename the default Sheet1 and add the rest
        first_sheet_id = sheet_metadata['sheets'][0]['properties']['sheetId']
        requests.append({
            'updateSheetProperties': {
                'properties': {'sheetId': first_sheet_id, 'title': tab_names[0]},
                'fields': 'title',
            }
        })
        for tab_name in tab_names[1:]:
            requests.append({'addSheet': {'properties': {'title': tab_name}}})

    for tab_name, tab_data in tabs.items():
        print(f"  - {tab_name}: {len(tab_data)} rows")

    if requests:
        sheets.service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={'requests': requests}
        ).execute()

    # Write data to each tab (clear first, then write)
    print("\nPopulating tabs with data...")
    for tab_name, tab_data in tabs.items():
        range_name = f"'{tab_name}'!A1"
        # Clear existing content
        sheets.service.spreadsheets().values().clear(
            spreadsheetId=spreadsheet_id,
            range=range_name
        ).execute()
        # Write new data
        sheets.service.spreadsheets().values().update(
            spreadsheetId=spreadsheet_id,
            range=range_name,
            valueInputOption='USER_ENTERED',
            body={'values': tab_data}
        ).execute()
        print(f"  ✓ {tab_name}")

    # Format sheets - basic formatting
    print("\nApplying basic formatting...")

    # Get sheet metadata to get actual sheet IDs
    sheet_metadata = sheets.service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
    sheet_ids = {sheet['properties']['title']: sheet['properties']['sheetId']
                 for sheet in sheet_metadata['sheets']}

    # Apply basic formatting to each tab
    format_requests = []
    for tab_name in tabs.keys():
        if tab_name not in sheet_ids:
            continue

        sheet_id = sheet_ids[tab_name]

        # Freeze header row
        format_requests.append({
            'updateSheetProperties': {
                'properties': {
                    'sheetId': sheet_id,
                    'gridProperties': {'frozenRowCount': 1}
                },
                'fields': 'gridProperties.frozenRowCount'
            }
        })

        # Bold header row
        format_requests.append({
            'repeatCell': {
                'range': {
                    'sheetId': sheet_id,
                    'startRowIndex': 0,
                    'endRowIndex': 1
                },
                'cell': {
                    'userEnteredFormat': {
                        'textFormat': {'bold': True},
                        'backgroundColor': {'red': 0.9, 'green': 0.9, 'blue': 0.9}
                    }
                },
                'fields': 'userEnteredFormat(textFormat,backgroundColor)'
            }
        })

    if format_requests:
        sheets.service.spreadsheets().batchUpdate(
            spreadsheetId=spreadsheet_id,
            body={'requests': format_requests}
        ).execute()
        print("  ✓ Applied formatting")

    print(f"\n{'='*60}")
    print("✓ OVERVIEW SHEET CREATED SUCCESSFULLY")
    print(f"{'='*60}")
    print(f"\nSheet URL: {sheet_url}")
    print(f"Total Transactions: {len(transactions)}")
    print(f"\nNote: Sheet is private (not shared with anyone)")
    print(f"{'='*60}\n")

    sf.close_connection()

    return 0


if __name__ == '__main__':
    exit(main())
