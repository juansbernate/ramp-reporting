"""
Google Sheets Manager

Handles Google Sheets API integration for the Ramp reporting system.
Creates/updates spreadsheets, writes data, and applies formatting.

Usage:
    from google_sheets_manager import GoogleSheetsManager

    manager = GoogleSheetsManager()
    spreadsheet_url = manager.create_weekly_report(
        sheet_data=prepared_data,
        report_title="Team Alpha - Week of Feb 3-9, 2026"
    )
"""

import os
import sys
from typing import Dict, List, Optional
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
import pickle
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Google Sheets API scopes
SCOPES = ['https://www.googleapis.com/auth/spreadsheets',
          'https://www.googleapis.com/auth/drive.file']


class GoogleSheetsManager:
    """Manages Google Sheets operations for Ramp expense reports"""

    def __init__(self):
        """Initialize Google Sheets manager with OAuth credentials"""
        self.credentials_path = os.getenv('GOOGLE_CREDENTIALS_PATH', './credentials.json')
        self.token_path = os.getenv('GOOGLE_TOKEN_PATH', './token.json')
        self.service = None
        self._authenticate()

    def _authenticate(self):
        """Authenticate with Google Sheets API using OAuth 2.0"""
        creds = None

        # Load existing token if available
        if os.path.exists(self.token_path):
            try:
                with open(self.token_path, 'rb') as token:
                    creds = pickle.load(token)
                print(f"✓ Loaded existing OAuth token from {self.token_path}")
            except Exception as e:
                print(f"⚠ Could not load token: {e}")
                creds = None

        # Refresh or get new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                print("Refreshing expired OAuth token...")
                creds.refresh(Request())
            else:
                print(f"Starting OAuth flow (credentials from {self.credentials_path})...")
                print("\n🔐 A browser window will open for Google authentication.")
                print("Please sign in and grant access to Google Sheets.\n")

                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES)
                creds = flow.run_local_server(port=0)
                print("✓ OAuth authentication successful!")

            # Save credentials for future use
            with open(self.token_path, 'wb') as token:
                pickle.dump(creds, token)
                print(f"✓ OAuth token saved to {self.token_path}")

        # Build the Sheets API service
        self.service = build('sheets', 'v4', credentials=creds)
        print("✓ Google Sheets API service initialized")

    def create_weekly_report(
        self,
        sheet_data: Dict,
        report_title: str,
        manager_email: Optional[str] = None
    ) -> str:
        """
        Create a new Google Sheet with weekly expense report data

        Args:
            sheet_data: Dictionary with tab data from ReportGenerator.prepare_sheet_data()
            report_title: Title for the spreadsheet
            manager_email: Optional email to share the sheet with

        Returns:
            URL of the created spreadsheet
        """
        print(f"\n{'='*60}")
        print(f"Creating Google Sheet: {report_title}")
        print(f"{'='*60}")

        try:
            # Create new spreadsheet
            spreadsheet = {
                'properties': {'title': report_title},
                'sheets': []
            }

            # Define sheet tabs
            tabs = [
                ('Overview', sheet_data.get('overview', [])),
                ('By Employee', sheet_data.get('employees', [])),
                ('By Category', sheet_data.get('categories', [])),
                ('Top Merchants', sheet_data.get('merchants', [])),
                ('All Transactions', sheet_data.get('transactions', []))
            ]

            # Create sheets structure
            for idx, (tab_name, _) in enumerate(tabs):
                spreadsheet['sheets'].append({
                    'properties': {
                        'sheetId': idx,
                        'title': tab_name,
                        'gridProperties': {
                            'frozenRowCount': 1  # Freeze header row
                        }
                    }
                })

            # Create the spreadsheet
            result = self.service.spreadsheets().create(body=spreadsheet).execute()
            spreadsheet_id = result['spreadsheetId']
            spreadsheet_url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}"

            print(f"✓ Spreadsheet created: {spreadsheet_id}")

            # Write data to each tab
            for tab_name, data in tabs:
                if data:
                    self._write_tab_data(spreadsheet_id, tab_name, data)

            # Apply formatting
            self._format_spreadsheet(spreadsheet_id, tabs)

            # Share with manager if email provided
            if manager_email:
                self._share_spreadsheet(spreadsheet_id, manager_email)

            print(f"\n✓ Report created successfully!")
            print(f"📊 URL: {spreadsheet_url}")
            print(f"{'='*60}\n")

            return spreadsheet_url

        except HttpError as error:
            print(f"✗ Google Sheets API error: {error}")
            raise
        except Exception as error:
            print(f"✗ Unexpected error: {error}")
            raise

    def _write_tab_data(self, spreadsheet_id: str, tab_name: str, data: List[List]):
        """Write data to a specific tab"""
        try:
            range_name = f"{tab_name}!A1"
            body = {'values': data}

            self.service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=range_name,
                valueInputOption='USER_ENTERED',  # Allows formulas and number formatting
                body=body
            ).execute()

            print(f"  ✓ {tab_name}: {len(data)} rows written")

        except HttpError as error:
            print(f"  ✗ Error writing to {tab_name}: {error}")
            raise

    def _format_spreadsheet(self, spreadsheet_id: str, tabs: List[tuple]):
        """Apply formatting to the spreadsheet"""
        requests = []

        for idx, (tab_name, data) in enumerate(tabs):
            if not data:
                continue

            # Format header row (bold, background color)
            requests.append({
                'repeatCell': {
                    'range': {
                        'sheetId': idx,
                        'startRowIndex': 0,
                        'endRowIndex': 1
                    },
                    'cell': {
                        'userEnteredFormat': {
                            'backgroundColor': {'red': 0.2, 'green': 0.6, 'blue': 0.86},
                            'textFormat': {'bold': True, 'foregroundColor': {'red': 1, 'green': 1, 'blue': 1}},
                            'horizontalAlignment': 'CENTER'
                        }
                    },
                    'fields': 'userEnteredFormat(backgroundColor,textFormat,horizontalAlignment)'
                }
            })

            # Auto-resize columns
            requests.append({
                'autoResizeDimensions': {
                    'dimensions': {
                        'sheetId': idx,
                        'dimension': 'COLUMNS',
                        'startIndex': 0,
                        'endIndex': len(data[0]) if data else 10
                    }
                }
            })

            # Format currency columns (if applicable)
            if tab_name in ['By Employee', 'By Category', 'Top Merchants']:
                # Assuming column index 3 is the "Total Spent" column
                requests.append({
                    'repeatCell': {
                        'range': {
                            'sheetId': idx,
                            'startRowIndex': 1,  # Skip header
                            'startColumnIndex': 3,
                            'endColumnIndex': 4
                        },
                        'cell': {
                            'userEnteredFormat': {
                                'numberFormat': {
                                    'type': 'CURRENCY',
                                    'pattern': '$#,##0.00'
                                }
                            }
                        },
                        'fields': 'userEnteredFormat.numberFormat'
                    }
                })

            # Format "All Transactions" tab - Amount column
            if tab_name == 'All Transactions':
                requests.append({
                    'repeatCell': {
                        'range': {
                            'sheetId': idx,
                            'startRowIndex': 1,  # Skip header
                            'startColumnIndex': 4,  # Amount column (index 4)
                            'endColumnIndex': 5
                        },
                        'cell': {
                            'userEnteredFormat': {
                                'numberFormat': {
                                    'type': 'CURRENCY',
                                    'pattern': '$#,##0.00'
                                }
                            }
                        },
                        'fields': 'userEnteredFormat.numberFormat'
                    }
                })

        # Execute all formatting requests
        if requests:
            body = {'requests': requests}
            self.service.spreadsheets().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body=body
            ).execute()
            print(f"  ✓ Formatting applied to all tabs")

    def _share_spreadsheet(self, spreadsheet_id: str, email: str):
        """Share spreadsheet with a specific email address"""
        try:
            # Build Drive API service to manage permissions
            drive_service = build('drive', 'v3', credentials=self.service._http.credentials)

            permission = {
                'type': 'user',
                'role': 'writer',  # Can edit
                'emailAddress': email
            }

            drive_service.permissions().create(
                fileId=spreadsheet_id,
                body=permission,
                sendNotificationEmail=False  # Don't send Google's default notification
            ).execute()

            print(f"  ✓ Shared with {email} (edit access)")

        except HttpError as error:
            print(f"  ⚠ Could not share with {email}: {error}")
            # Don't raise - sharing is optional

    def update_existing_report(
        self,
        spreadsheet_id: str,
        sheet_data: Dict,
        tab_name: str = 'Overview'
    ):
        """
        Update an existing spreadsheet tab with new data

        Args:
            spreadsheet_id: ID of the spreadsheet to update
            sheet_data: Dictionary with tab data
            tab_name: Name of the tab to update

        Returns:
            True if successful
        """
        try:
            data = sheet_data.get(tab_name.lower().replace(' ', '_'), [])

            if not data:
                print(f"⚠ No data found for tab: {tab_name}")
                return False

            self._write_tab_data(spreadsheet_id, tab_name, data)
            print(f"✓ Updated tab '{tab_name}' in spreadsheet {spreadsheet_id}")
            return True

        except Exception as error:
            print(f"✗ Error updating spreadsheet: {error}")
            return False


def main():
    """Test the Google Sheets manager"""
    try:
        print("=" * 60)
        print("Google Sheets Manager Test")
        print("=" * 60)

        # Initialize manager (will trigger OAuth flow if needed)
        manager = GoogleSheetsManager()

        # Sample data (minimal test)
        sample_data = {
            'overview': [
                ['Week Range', 'Feb 3-9, 2026'],
                [''],
                ['Total Team Spending', '$5,432.18'],
                ['Total Transactions', '47'],
            ],
            'employees': [
                ['Employee Name', 'Email', 'Transactions', 'Total Spent', '% of Team'],
                ['John Doe', 'john@example.com', 12, 1500.00, '27.6%'],
                ['Jane Smith', 'jane@example.com', 8, 980.50, '18.0%'],
            ],
            'categories': [
                ['Category', 'Transactions', 'Total Spent', 'Avg Transaction', '% of Total'],
                ['Software & Services', 15, 2100.00, 140.00, '38.7%'],
            ],
            'merchants': [
                ['Merchant', 'Transactions', 'Total Spent', 'Notes'],
                ['AWS', 5, 850.00, ''],
            ],
            'transactions': [
                ['Date', 'Employee', 'Merchant', 'Category', 'Amount', 'Memo'],
                ['2026-02-05', 'John Doe', 'AWS', 'Software', 150.00, 'Cloud hosting'],
            ]
        }

        # Create test report
        url = manager.create_weekly_report(
            sheet_data=sample_data,
            report_title="TEST REPORT - Ramp Expenses (delete this)",
            manager_email=None  # No sharing in test mode
        )

        print("\n" + "=" * 60)
        print("✓ Google Sheets Manager test passed!")
        print(f"📊 Test spreadsheet: {url}")
        print("=" * 60)
        print("\n⚠ Please review the test spreadsheet and delete it when done.")

        return 0

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
