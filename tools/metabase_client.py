"""
Metabase API Client

Provides interface for interacting with Metabase API to create
dashboards, cards (questions/visualizations), and manage data sources.

Documentation: https://www.metabase.com/docs/latest/api-documentation
"""

import os
import requests
from typing import Dict, List, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class MetabaseError(Exception):
    """Custom exception for Metabase API errors"""
    pass


class MetabaseClient:
    """Client for interacting with Metabase API"""

    def __init__(self):
        """Initialize Metabase client with credentials from environment"""
        self.base_url = os.getenv('METABASE_URL', '').rstrip('/')
        self.email = os.getenv('METABASE_EMAIL')
        self.password = os.getenv('METABASE_PASSWORD')

        if not all([self.base_url, self.email, self.password]):
            raise MetabaseError("Missing Metabase credentials in .env file")

        self.session_token = None
        print(f"Metabase Client initialized for {self.base_url}")

    def authenticate(self) -> str:
        """
        Authenticate with Metabase and get session token

        Returns:
            Session token string
        """
        url = f"{self.base_url}/api/session"
        payload = {
            "username": self.email,
            "password": self.password
        }

        try:
            response = requests.post(url, json=payload)
            response.raise_for_status()

            data = response.json()
            self.session_token = data.get('id')

            if not self.session_token:
                raise MetabaseError("No session token in response")

            print("✓ Authenticated successfully with Metabase")
            return self.session_token

        except requests.exceptions.RequestException as e:
            raise MetabaseError(f"Authentication failed: {str(e)}")

    def _get_headers(self) -> Dict:
        """Get headers with authentication token"""
        if not self.session_token:
            self.authenticate()

        return {
            "X-Metabase-Session": self.session_token,
            "Content-Type": "application/json"
        }

    def _make_request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        params: Optional[Dict] = None
    ) -> Dict:
        """
        Make authenticated request to Metabase API

        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            endpoint: API endpoint path (without /api prefix)
            data: JSON body for POST/PUT requests
            params: Query parameters

        Returns:
            Response JSON as dictionary
        """
        url = f"{self.base_url}/api/{endpoint.lstrip('/')}"
        headers = self._get_headers()

        try:
            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                json=data,
                params=params
            )

            response.raise_for_status()
            return response.json() if response.text else {}

        except requests.exceptions.HTTPError as e:
            error_msg = f"API request failed: {e}"
            if hasattr(e.response, 'text'):
                error_msg += f"\nResponse: {e.response.text}"
            raise MetabaseError(error_msg)
        except requests.exceptions.RequestException as e:
            raise MetabaseError(f"Request error: {str(e)}")

    def get_databases(self) -> List[Dict]:
        """
        Get all databases connected to Metabase

        Returns:
            List of database dictionaries
        """
        databases = self._make_request('GET', '/database')
        print(f"Found {len(databases)} database(s) in Metabase")
        return databases

    def get_database_by_name(self, name: str) -> Optional[Dict]:
        """
        Find database by name

        Args:
            name: Database name to search for

        Returns:
            Database dictionary or None if not found
        """
        databases = self.get_databases()
        for db in databases:
            if db.get('name', '').lower() == name.lower():
                return db
        return None

    def create_database(self, name: str, engine: str, details: Dict) -> Dict:
        """
        Add a new database connection

        Args:
            name: Database name
            engine: Database engine (e.g., 'snowflake')
            details: Database connection details

        Returns:
            Created database dictionary
        """
        payload = {
            "name": name,
            "engine": engine,
            "details": details,
            "auto_run_queries": True,
            "is_full_sync": True
        }

        database = self._make_request('POST', '/database', data=payload)
        print(f"✓ Created database: {name}")
        return database

    def create_card(
        self,
        name: str,
        database_id: int,
        query: Dict,
        display: str = "table",
        description: str = ""
    ) -> Dict:
        """
        Create a new card (question/visualization)

        Args:
            name: Card name
            database_id: Database ID to query
            query: MBQL query dictionary
            display: Display type (table, bar, line, number, etc.)
            description: Card description

        Returns:
            Created card dictionary
        """
        payload = {
            "name": name,
            "display": display,
            "description": description,
            "dataset_query": {
                "type": "query",
                "database": database_id,
                "query": query
            },
            "visualization_settings": {}
        }

        card = self._make_request('POST', '/card', data=payload)
        print(f"✓ Created card: {name} (ID: {card.get('id')})")
        return card

    def create_native_card(
        self,
        name: str,
        database_id: int,
        sql: str,
        display: str = "table",
        description: str = "",
        visualization_settings: Optional[Dict] = None
    ) -> Dict:
        """
        Create a card using native SQL query

        Args:
            name: Card name
            database_id: Database ID to query
            sql: SQL query string
            display: Display type
            description: Card description
            visualization_settings: Custom visualization settings

        Returns:
            Created card dictionary
        """
        payload = {
            "name": name,
            "display": display,
            "description": description,
            "dataset_query": {
                "type": "native",
                "database": database_id,
                "native": {
                    "query": sql
                }
            },
            "visualization_settings": visualization_settings or {}
        }

        card = self._make_request('POST', '/card', data=payload)
        print(f"✓ Created card: {name} (ID: {card.get('id')})")
        return card

    def create_dashboard(self, name: str, description: str = "") -> Dict:
        """
        Create a new dashboard

        Args:
            name: Dashboard name
            description: Dashboard description

        Returns:
            Created dashboard dictionary
        """
        payload = {
            "name": name,
            "description": description
        }

        dashboard = self._make_request('POST', '/dashboard', data=payload)
        print(f"✓ Created dashboard: {name} (ID: {dashboard.get('id')})")
        return dashboard

    def add_card_to_dashboard(
        self,
        dashboard_id: int,
        card_id: int,
        row: int = 0,
        col: int = 0,
        size_x: int = 4,
        size_y: int = 4
    ) -> Dict:
        """
        Add a card to a dashboard

        Args:
            dashboard_id: Dashboard ID
            card_id: Card ID to add
            row: Row position
            col: Column position (0-18)
            size_x: Width in grid units
            size_y: Height in grid units

        Returns:
            Updated dashboard dictionary
        """
        payload = {
            "cardId": card_id,
            "row": row,
            "col": col,
            "sizeX": size_x,
            "sizeY": size_y
        }

        result = self._make_request(
            'POST',
            f'/dashboard/{dashboard_id}/cards',
            data=payload
        )
        print(f"✓ Added card {card_id} to dashboard {dashboard_id}")
        return result

    def get_tables(self, database_id: int) -> List[Dict]:
        """
        Get all tables for a database

        Args:
            database_id: Database ID

        Returns:
            List of table dictionaries
        """
        tables = self._make_request('GET', f'/database/{database_id}/metadata')
        return tables.get('tables', [])

    def get_table_by_name(self, database_id: int, table_name: str) -> Optional[Dict]:
        """
        Find a table by name in a database

        Args:
            database_id: Database ID
            table_name: Table name to search for

        Returns:
            Table dictionary or None if not found
        """
        tables = self.get_tables(database_id)
        for table in tables:
            if table.get('name', '').upper() == table_name.upper():
                return table
        return None
