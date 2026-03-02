"""
Ramp API Client

Handles all interactions with the Ramp API including authentication,
data fetching (transactions, users, departments), pagination, and rate limiting.

Usage:
    from ramp_api_client import RampAPIClient

    client = RampAPIClient()
    transactions = client.fetch_transactions(start_date="2026-01-01", end_date="2026-01-31")
    users = client.fetch_users()
    departments = client.fetch_departments()
"""

import os
import sys
import time
import base64
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dotenv import load_dotenv
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

# Load environment variables
load_dotenv()


class RampAPIError(Exception):
    """Custom exception for Ramp API errors"""
    pass


class RampAPIClient:
    """Client for interacting with the Ramp API"""

    def __init__(self):
        """Initialize the Ramp API client with credentials from environment"""
        self.client_id = os.getenv('RAMP_CLIENT_ID')
        self.client_secret = os.getenv('RAMP_CLIENT_SECRET')
        self.base_url = os.getenv('RAMP_API_BASE_URL', 'https://api.ramp.com')

        # Support legacy RAMP_API_KEY for backwards compatibility
        if not self.client_id and not self.client_secret:
            legacy_key = os.getenv('RAMP_API_KEY')
            if legacy_key:
                # Assume it's a client_secret
                self.client_secret = legacy_key
                print("Warning: Using legacy RAMP_API_KEY. Please update to RAMP_CLIENT_ID and RAMP_CLIENT_SECRET.")

        if not self.client_id or not self.client_secret:
            raise RampAPIError("RAMP_CLIENT_ID and RAMP_CLIENT_SECRET not found in environment variables")

        self.access_token = None
        self.token_expiry = None

        print(f"Ramp API Client initialized. Base URL: {self.base_url}")

        # Get access token using OAuth2 Client Credentials flow
        self._refresh_access_token()

    def _refresh_access_token(self):
        """
        Get a new access token using OAuth2 Client Credentials flow
        Tokens expire after 10 days according to Ramp documentation
        Uses Basic Authentication with base64-encoded client_id:client_secret
        """
        print("Requesting new access token from Ramp...")

        token_url = f"{self.base_url}/developer/v1/token"

        # Create Basic Auth header with base64 encoded client_id:client_secret
        credentials = f"{self.client_id}:{self.client_secret}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()

        headers = {
            'Authorization': f'Basic {encoded_credentials}',
            'Content-Type': 'application/x-www-form-urlencoded'
        }

        # Send grant_type and scope in the request body (no client_id/secret needed with Basic Auth)
        payload = {
            'grant_type': 'client_credentials',
            'scope': 'transactions:read users:read departments:read'
        }

        try:
            response = requests.post(
                token_url,
                data=payload,
                headers=headers,
                timeout=30
            )

            if response.status_code != 200:
                error_msg = f"Failed to get access token: {response.status_code} - {response.text}"
                raise RampAPIError(error_msg)

            token_data = response.json()
            self.access_token = token_data.get('access_token')

            if not self.access_token:
                raise RampAPIError("No access token in response")

            # Calculate token expiry (default 10 days as per docs, or use expires_in if provided)
            expires_in = token_data.get('expires_in', 864000)  # 10 days in seconds
            self.token_expiry = datetime.now() + timedelta(seconds=expires_in)

            print(f"✓ Access token obtained successfully. Expires at: {self.token_expiry}")

        except requests.exceptions.RequestException as e:
            raise RampAPIError(f"Failed to get access token: {str(e)}")

    def _ensure_valid_token(self):
        """Check if token is expired and refresh if needed"""
        if not self.access_token or not self.token_expiry:
            self._refresh_access_token()
        elif datetime.now() >= self.token_expiry - timedelta(hours=1):
            # Refresh token 1 hour before expiry
            print("Token expiring soon, refreshing...")
            self._refresh_access_token()

    @retry(
        stop=stop_after_attempt(5),
        wait=wait_exponential(multiplier=1, min=4, max=60),
        retry=retry_if_exception_type(RampAPIError),
        reraise=True
    )
    def _make_request(self, method: str, endpoint: str, params: Optional[Dict] = None) -> Dict:
        """
        Make an HTTP request to the Ramp API with retry logic

        Args:
            method: HTTP method (GET, POST, etc.)
            endpoint: API endpoint path
            params: Query parameters

        Returns:
            JSON response as dictionary

        Raises:
            RampAPIError: If request fails after retries
        """
        # Ensure we have a valid access token
        self._ensure_valid_token()

        url = f"{self.base_url}{endpoint}"

        headers = {
            'Authorization': f'Bearer {self.access_token}',
            'Content-Type': 'application/json',
            'Accept': 'application/json'
        }

        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                timeout=30
            )

            # Handle rate limiting
            if response.status_code == 429:
                retry_after = int(response.headers.get('Retry-After', 60))
                print(f"Rate limited. Waiting {retry_after} seconds...")
                time.sleep(retry_after)
                raise RampAPIError("Rate limit exceeded, retrying...")

            # Handle authentication errors
            if response.status_code == 401:
                raise RampAPIError("Authentication failed. Check your RAMP_API_KEY.")

            # Handle other client errors
            if response.status_code >= 400:
                error_msg = f"API request failed with status {response.status_code}: {response.text}"
                raise RampAPIError(error_msg)

            response.raise_for_status()
            return response.json()

        except requests.exceptions.Timeout:
            raise RampAPIError(f"Request to {endpoint} timed out")
        except requests.exceptions.ConnectionError:
            raise RampAPIError(f"Connection error for {endpoint}")
        except requests.exceptions.RequestException as e:
            raise RampAPIError(f"Request failed: {str(e)}")

    def _paginate_request(self, endpoint: str, params: Optional[Dict] = None) -> List[Dict]:
        """
        Handle paginated API requests using cursor-based pagination

        Args:
            endpoint: API endpoint path
            params: Query parameters

        Returns:
            List of all results across all pages
        """
        all_results = []
        page = 1
        page_size = 100  # Ramp's default/max page size

        if params is None:
            params = {}

        params['page_size'] = page_size

        while True:
            print(f"Fetching {endpoint} - Page {page}...")
            response = self._make_request('GET', endpoint, params)

            # Extract data from response
            data = response.get('data', [])

            if not data:
                break

            all_results.extend(data)

            # Check if there are more pages using cursor-based pagination
            # Ramp API returns page.next with the full URL for the next page
            next_url = response.get('page', {}).get('next')

            if not next_url:
                break

            # Extract the 'start' cursor parameter from the next URL
            # The next URL contains all params including the cursor token
            from urllib.parse import urlparse, parse_qs
            parsed = urlparse(next_url)
            query_params = parse_qs(parsed.query)

            if 'start' in query_params:
                params['start'] = query_params['start'][0]
            else:
                # No cursor found, we're done
                break

            page += 1

            # Small delay to avoid hitting rate limits
            time.sleep(0.1)

        print(f"Fetched {len(all_results)} total records from {endpoint}")
        return all_results

    def fetch_transactions(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        state: Optional[str] = None
    ) -> List[Dict]:
        """
        Fetch transactions from Ramp API

        Args:
            start_date: Start date in YYYY-MM-DD format (defaults to yesterday)
            end_date: End date in YYYY-MM-DD format (defaults to today)
            state: Transaction state filter (e.g., 'CLEARED', 'PENDING')

        Returns:
            List of transaction dictionaries
        """
        # Default to yesterday if not provided, and convert to ISO 8601 datetime format
        if not start_date:
            start_datetime = (datetime.now() - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        else:
            start_datetime = datetime.strptime(start_date, '%Y-%m-%d').replace(hour=0, minute=0, second=0, microsecond=0)

        if not end_date:
            end_datetime = datetime.now().replace(hour=23, minute=59, second=59, microsecond=999999)
        else:
            end_datetime = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59, microsecond=999999)

        # Convert to ISO 8601 format
        params = {
            'from_date': start_datetime.isoformat() + 'Z',
            'to_date': end_datetime.isoformat() + 'Z'
        }

        if state:
            params['state'] = state

        print(f"Fetching transactions from {start_date} to {end_date}...")

        transactions = self._paginate_request('/developer/v1/transactions', params)

        print(f"Retrieved {len(transactions)} transactions")
        return transactions

    def fetch_transaction_by_id(self, transaction_id: str) -> Dict:
        """
        Fetch a specific transaction by ID

        Args:
            transaction_id: Ramp transaction ID

        Returns:
            Transaction dictionary
        """
        endpoint = f'/developer/v1/transactions/{transaction_id}'
        response = self._make_request('GET', endpoint)
        return response.get('data', {})

    def fetch_users(self) -> List[Dict]:
        """
        Fetch all users (employees) from Ramp API
        Includes manager relationships and organizational structure

        Returns:
            List of user dictionaries
        """
        print("Fetching all users from Ramp...")

        users = self._paginate_request('/developer/v1/users')

        print(f"Retrieved {len(users)} users")
        return users

    def fetch_user_by_id(self, user_id: str) -> Dict:
        """
        Fetch a specific user by ID

        Args:
            user_id: Ramp user ID

        Returns:
            User dictionary
        """
        endpoint = f'/developer/v1/users/{user_id}'
        response = self._make_request('GET', endpoint)
        return response.get('data', {})

    def fetch_departments(self) -> List[Dict]:
        """
        Fetch all departments from Ramp API

        Returns:
            List of department dictionaries
        """
        print("Fetching all departments from Ramp...")

        departments = self._paginate_request('/developer/v1/departments')

        print(f"Retrieved {len(departments)} departments")
        return departments

    def fetch_department_by_id(self, department_id: str) -> Dict:
        """
        Fetch a specific department by ID

        Args:
            department_id: Ramp department ID

        Returns:
            Department dictionary
        """
        endpoint = f'/developer/v1/departments/{department_id}'
        response = self._make_request('GET', endpoint)
        return response.get('data', {})

    def test_connection(self) -> bool:
        """
        Test the API connection by making a simple request

        Returns:
            True if connection successful, False otherwise
        """
        try:
            print("Testing Ramp API connection...")
            # Try to fetch a small number of users as a test (min page_size is 2)
            params = {'page_size': 2}
            self._make_request('GET', '/developer/v1/users', params)
            print("✓ Ramp API connection successful")
            return True
        except Exception as e:
            print(f"✗ Ramp API connection failed: {str(e)}")
            return False


def main():
    """
    Test the Ramp API client
    Run this script directly to test API connectivity
    """
    try:
        print("=" * 60)
        print("Ramp API Client Test")
        print("=" * 60)

        # Initialize client
        client = RampAPIClient()

        # Test connection
        if not client.test_connection():
            return 1

        print("\n" + "=" * 60)
        print("Fetching sample data...")
        print("=" * 60)

        # Fetch a small sample of recent transactions
        yesterday = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        today = datetime.now().strftime('%Y-%m-%d')

        print(f"\nFetching transactions from {yesterday} to {today}...")
        transactions = client.fetch_transactions(start_date=yesterday, end_date=today)
        print(f"Sample transaction: {transactions[0] if transactions else 'No transactions found'}")

        # Fetch users
        print("\nFetching first 5 users...")
        users = client.fetch_users()[:5]
        for user in users:
            print(f"  - {user.get('first_name')} {user.get('last_name')} ({user.get('email')})")

        # Fetch departments
        print("\nFetching departments...")
        departments = client.fetch_departments()
        for dept in departments[:5]:
            print(f"  - {dept.get('name')} (ID: {dept.get('id')})")

        print("\n" + "=" * 60)
        print("✓ All tests passed successfully!")
        print("=" * 60)

        return 0

    except RampAPIError as e:
        print(f"\n✗ Ramp API Error: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ Unexpected Error: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
