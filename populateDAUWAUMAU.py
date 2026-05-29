#!/usr/bin/env python3
"""
Manage DAU (Daily Active Users), WAU (Weekly Active Users) and MAU (Monthly Active Users) aggregation tables.
Note: Population is now handled automatically by materialized views.
This script can be used to clear existing data if needed.
"""

import argparse
import logging
import sys
from datetime import datetime

from db_connection import ClickHouseConnection

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class DAUWAUMAUManager:
    """Manages DAU, WAU and MAU aggregation tables."""
    
    def __init__(self, connection: ClickHouseConnection = None):
        """
        Initialize the populator.
        
        Args:
            connection: ClickHouseConnection instance
        """
        self.connection = connection or ClickHouseConnection()
    
    def _store_benchmark(self, operation_type: str, operation_name: str, duration: float, records: int):
        """Store benchmark data in the benchmarks table."""
        try:
            import json
            metadata = json.dumps({
                'source': 'populateDAUWAUMAU.py',
                'timestamp': datetime.now().isoformat()
            })
            
            records_per_second = records / duration if duration > 0 else 0
            
            self.connection.insert_batch(
                'benchmarks',
                [(
                    operation_type,
                    operation_name,
                    duration,
                    records,
                    records_per_second,
                    metadata
                )],
                columns=['operation_type', 'operation_name', 'duration_seconds', 
                        'records_processed', 'records_per_second', 'metadata']
            )
            logger.info(f"✓ Benchmark for {operation_name} stored in database")
        except Exception as e:
            logger.warning(f"Could not store benchmark: {e}")
    
    
    def clear_existing_data(self, clear_dau: bool = True, clear_wau: bool = True, clear_mau: bool = True) -> bool:
        """
        Clear existing data from DAU, WAU and/or MAU tables before repopulating.
        
        Args:
            clear_dau: Whether to clear DAU table
            clear_wau: Whether to clear WAU table
            clear_mau: Whether to clear MAU table
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if clear_dau:
                logger.info("Clearing existing DAU data...")
                # Use DELETE instead of TRUNCATE due to permission restrictions
                self.connection.execute("ALTER TABLE dau_agg DELETE WHERE 1=1")
                logger.info("✓ DAU table cleared")
            
            if clear_wau:
                logger.info("Clearing existing WAU data...")
                # Use DELETE instead of TRUNCATE due to permission restrictions
                self.connection.execute("ALTER TABLE wau_agg DELETE WHERE 1=1")
                logger.info("✓ WAU table cleared")
            
            if clear_mau:
                logger.info("Clearing existing MAU data...")
                # Use DELETE instead of TRUNCATE due to permission restrictions
                self.connection.execute("ALTER TABLE mau_agg DELETE WHERE 1=1")
                logger.info("✓ MAU table cleared")
            
            return True
            
        except Exception as e:
            logger.error(f"✗ Failed to clear existing data: {e}")
            return False
    
    def get_date_range(self) -> dict:
        """
        Get the date range of events in state_events table.
        
        Returns:
            Dictionary with min and max dates
        """
        try:
            query = """
            SELECT 
                min(event_time) as min_date,
                max(event_time) as max_date,
                count() as total_events
            FROM state_events
            """
            result = self.connection.execute(query)
            
            if result and result[0][0]:
                return {
                    'min_date': result[0][0],
                    'max_date': result[0][1],
                    'total_events': result[0][2]
                }
            return None
            
        except Exception as e:
            logger.error(f"Failed to get date range: {e}")
            return None
    
    def run(self, clear_existing: bool = False) -> bool:
        """
        Run the clear process for DAU, WAU and MAU tables if needed.
        Note: Population is now handled by materialized views.
        
        Args:
            clear_existing: Whether to clear existing data
            
        Returns:
            True if all operations successful, False otherwise
        """
        logger.info("="*50)
        logger.info("DAU/WAU/MAU Management")
        logger.info("="*50)
        logger.info(f"Connected to: {self.connection.get_connection_info()}")
        logger.info("Note: DAU/WAU/MAU are now populated via materialized views")

        # Get date range info
        date_info = self.get_date_range()
        if date_info:
            logger.info(f"Event data range: {date_info['min_date']} to {date_info['max_date']}")
            logger.info(f"Total events: {date_info['total_events']:,}")
        
        # Clear existing data if requested
        if clear_existing:
            success = self.clear_existing_data(
                clear_dau=True,
                clear_wau=True,
                clear_mau=True
            )
            if not success:
                return False
            logger.info("✓ Tables cleared successfully")
        else:
            logger.info("No action taken - population is handled by materialized views")
        
        logger.info("="*50)
        
        return True


def main():
    """Main function to manage DAU/WAU/MAU tables."""
    parser = argparse.ArgumentParser(
        description='Manage DAU, WAU and MAU aggregation tables (now populated via materialized views)'
    )
    
    # Options
    parser.add_argument('--clear', action='store_true',
                       help='Clear existing data from DAU/WAU/MAU tables')
    
    args = parser.parse_args()
    
    # Use default connection from db_connection.py
    connection = ClickHouseConnection()
    
    # Create manager
    manager = DAUWAUMAUManager(connection)
    
    # Run
    success = manager.run(
        clear_existing=args.clear
    )
    
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())