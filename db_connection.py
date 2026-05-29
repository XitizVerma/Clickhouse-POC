#!/usr/bin/env python3
"""
Centralized database connection module for ClickHouse.
"""

from clickhouse_driver import Client
import clickhouse_connect
from typing import Optional, List, Tuple, Any, Union
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

class ClickHouseConnection:
    """Manages ClickHouse database connections."""
    
    # Local connection parameters
    LOCAL_CONFIG = {
        'host': '127.0.0.1',
        'port': 9000,  # Native protocol port
        'database': 'INFORMATION_SCHEMA',
        'user': 'tabix_user',
        'password': 'tabix_pass'
    }
    
    # Dev instance connection parameters
    DEV_CONFIG = {
        'host': 'jgjcv2a3jt.eastus2.azure.clickhouse.cloud',
        'port': 8443,  # HTTPS port for cloud
        'database': 'reporting_dev',
        'user': 'v3_dev_user',
        'password': 'adf56!2%4QAS',
        'secure': True,  # Enable SSL for cloud connection
        'verify': True,
        'ca_certs': None,
        'settings': {},  # Cloud doesn't support use_numpy setting
        'use_http': True  # Flag to use HTTP client for cloud
    }
    
    # Default to local unless environment variable is set
    DEFAULT_CONFIG = LOCAL_CONFIG if os.getenv('CLICKHOUSE_ENV', 'local').lower() == 'local' else DEV_CONFIG
    
    def __init__(self, 
                 host: str = None,
                 port: int = None,
                 database: str = None,
                 user: str = None,
                 password: str = None):
        """
        Initialize connection configuration.
        
        Args:
            host: ClickHouse host
            port: ClickHouse port (9000 for native, 8123 for HTTP, 8443 for HTTPS)
            database: Database name
            user: Database user
            password: Database password
        """
        # Determine which config to use based on environment variable
        config = self.DEFAULT_CONFIG
            
        self.host = host or config['host']
        self.port = port or config['port']
        self.database = database or config['database']
        self.user = user or config['user']
        self.password = password or config['password']
        
        # Determine if we should use HTTP based on host/port
        # If connecting to cloud host or HTTPS port, use HTTP client
        is_cloud_host = self.host == self.DEV_CONFIG['host']
        is_https_port = self.port == 8443
        
        # Store additional settings
        if is_cloud_host or is_https_port:
            # Use cloud/HTTP settings
            self.secure = True
            self.verify = True
            self.ca_certs = None
            self.settings = {}  # Cloud doesn't support use_numpy
            self.use_http = True
        elif host is not None or port is not None:
            # Custom host/port provided, use native protocol for local
            self.secure = False
            self.verify = False
            self.ca_certs = None
            self.settings = {'use_numpy': False}
            self.use_http = False
        else:
            # Use config settings
            self.secure = config.get('secure', False)
            self.verify = config.get('verify', False)
            self.ca_certs = config.get('ca_certs')
            self.settings = config.get('settings', {'use_numpy': False})
            self.use_http = config.get('use_http', False)
    
    def create_client(self) -> Union[Client, clickhouse_connect.driver.Client]:
        """
        Create a new ClickHouse client connection.
        
        Returns:
            ClickHouse client instance
        """
        # Use HTTP client for cloud connections
        if self.use_http:
            return clickhouse_connect.get_client(
                host=self.host,
                port=self.port,
                username=self.user,
                password=self.password,
                database=self.database,
                secure=self.secure,
                verify=self.verify,
                settings=self.settings
            )
        else:
            # Use native protocol for local connections
            client_params = {
                'host': self.host,
                'port': self.port,
                'database': self.database,
                'user': self.user,
                'password': self.password,
                'settings': self.settings
            }
            
            # Add SSL parameters if needed
            if self.secure:
                client_params['secure'] = self.secure
                client_params['verify'] = self.verify
                if self.ca_certs:
                    client_params['ca_certs'] = self.ca_certs
                    
            return Client(**client_params)
    
    def execute(self, query: str, params: dict = None, with_column_types: bool = False) -> Any:
        """
        Execute a query and return results.
        
        Args:
            query: SQL query to execute
            params: Query parameters
            with_column_types: Include column type information
            
        Returns:
            Query results
        """
        client = None
        try:
            client = self.create_client()
            if self.use_http:
                # clickhouse-connect uses query() method
                result = client.query(query, parameters=params)
                if with_column_types:
                    return result.result_rows, result.column_names
                return result.result_rows
            else:
                # clickhouse-driver uses execute() method
                return client.execute(query, params=params, with_column_types=with_column_types)
        finally:
            if client:
                if self.use_http:
                    client.close()
                else:
                    client.disconnect()
    
    def insert_batch(self, table: str, data: List[Tuple], columns: List[str] = None) -> int:
        """
        Insert a batch of data into a table.
        
        Args:
            table: Table name
            data: List of tuples containing row data
            columns: List of column names (optional)
            
        Returns:
            Number of rows inserted
        """
        client = None
        try:
            client = self.create_client()
            
            if self.use_http:
                # clickhouse-connect has insert method
                client.insert(table, data, column_names=columns)
            else:
                # clickhouse-driver uses execute with INSERT query
                if columns:
                    columns_str = f"({', '.join(columns)})"
                    query = f'INSERT INTO {table} {columns_str} VALUES'
                else:
                    query = f'INSERT INTO {table} VALUES'
                
                client.execute(query, data)
            
            return len(data)
        finally:
            if client:
                if self.use_http:
                    client.close()
                else:
                    client.disconnect()
    
    def test_connection(self) -> bool:
        """
        Test if the connection is working.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            result = self.execute("SELECT 1")
            return result[0][0] == 1
        except:
            return False
    
    def get_connection_info(self) -> dict:
        """
        Get current connection configuration.
        
        Returns:
            Dictionary with connection parameters
        """
        env_type = 'dev' if self.host == self.DEV_CONFIG['host'] else 'local'
        return {
            'environment': env_type,
            'host': self.host,
            'port': self.port,
            'database': self.database,
            'user': self.user,
            'secure': self.secure
        }
    

# Convenience function for quick queries
def quick_query(query: str, **kwargs) -> Any:
    """
    Execute a quick query with optional connection parameters.
    
    Args:
        query: SQL query to execute
        **kwargs: Optional connection parameters
        
    Returns:
        Query results
    """
    conn = ClickHouseConnection(**kwargs)
    return conn.execute(query)