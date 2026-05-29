#!/usr/bin/env python3

import argparse
import logging
import re
import sys
from pathlib import Path
from typing import List, Tuple

from db_connection import ClickHouseConnection

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class MigrationRunner:
    
    def __init__(self, connection: ClickHouseConnection = None):
        self.connection = connection or ClickHouseConnection()
        self.executed_statements = []
        self.failed_statements = []
    
    def parse_sql_file(self, file_path: str) -> List[str]:
        if not Path(file_path).exists():
            raise FileNotFoundError(f"Migration file not found: {file_path}")
        
        with open(file_path, 'r') as f:
            content = f.read()
        
        lines = content.split('\n')
        processed_lines = []
        
        for line in lines:
            comment_pos = line.find('--')
            if comment_pos >= 0:
                line = line[:comment_pos].rstrip()
            processed_lines.append(line)
        
        cleaned_content = '\n'.join(processed_lines)
        statements = cleaned_content.split(';')
        
        sql_statements = []
        for stmt in statements:
            stmt = stmt.strip()
            if stmt:
                sql_statements.append(stmt)
        
        return sql_statements
    
    def execute_statement(self, statement: str) -> Tuple[bool, str]:
        try:
            stmt_upper = statement.upper()
            if 'DROP' in stmt_upper:
                logger.info(f"Dropping object...")
            elif 'CREATE TABLE' in stmt_upper:
                logger.info(f"Creating table...")
            elif 'CREATE MATERIALIZED VIEW' in stmt_upper:
                logger.info(f"Creating materialized view...")
            elif 'INSERT' in stmt_upper:
                logger.info(f"Inserting data...")
            else:
                logger.info(f"Executing statement...")
            
            self.connection.execute(statement)
            
            object_name = self.extract_object_name(statement)
            if object_name:
                logger.info(f"✓ Successfully executed: {object_name}")
            else:
                logger.info(f"✓ Statement executed successfully")
            
            return True, None
            
        except Exception as e:
            error_msg = str(e)
            logger.error(f"✗ Failed to execute statement: {error_msg}")
            return False, error_msg
    
    def extract_object_name(self, statement: str) -> str:
        stmt_upper = statement.upper()
        
        # Try to extract table/view name
        patterns = [
            r'DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?(\w+)',
            r'DROP\s+VIEW\s+(?:IF\s+EXISTS\s+)?(\w+)',
            r'CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)',
            r'CREATE\s+MATERIALIZED\s+VIEW\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)',
            r'INSERT\s+INTO\s+(\w+)'
        ]
        
        for pattern in patterns:
            match = re.search(pattern, stmt_upper)
            if match:
                return match.group(1).lower()
        
        return None
    
    def run_migrations(self, file_path: str = 'migration.sql') -> bool:
        logger.info(f"Starting migration from {file_path}")
        logger.info(f"Connected to: {self.connection.get_connection_info()}")
        
        try:
            statements = self.parse_sql_file(file_path)
            logger.info(f"Found {len(statements)} SQL statements to execute")
            
            success_count = 0
            failed_count = 0
            
            for i, stmt in enumerate(statements, 1):
                logger.info(f"\nExecuting statement {i}/{len(statements)}")
                success, error = self.execute_statement(stmt)
                
                if success:
                    success_count += 1
                    self.executed_statements.append(stmt)
                else:
                    failed_count += 1
                    self.failed_statements.append((stmt, error))
            
            logger.info("\n" + "="*50)
            logger.info("MIGRATION SUMMARY")
            logger.info("="*50)
            logger.info(f"Total statements: {len(statements)}")
            logger.info(f"✓ Successful: {success_count}")
            logger.info(f"✗ Failed: {failed_count}")
            
            if self.failed_statements:
                logger.error("\nFailed statements:")
                for stmt, error in self.failed_statements:
                    object_name = self.extract_object_name(stmt)
                    logger.error(f"  - {object_name or 'Statement'}: {error}")
            
            return failed_count == 0
            
        except FileNotFoundError as e:
            logger.error(f"Migration file not found: {e}")
            return False
        except Exception as e:
            logger.error(f"Migration failed: {e}")
            return False
    
    def test_connection(self) -> bool:
        try:
            if self.connection.test_connection():
                logger.info("✓ Database connection successful")
                logger.info(f"Connected to: {self.connection.get_connection_info()}")
                return True
            else:
                logger.error("✗ Database connection failed")
                return False
        except Exception as e:
            logger.error(f"✗ Connection test failed: {e}")
            return False


def main():
    parser = argparse.ArgumentParser(
        description='Run ClickHouse database migrations'
    )
    
    parser.add_argument('--file', default='migration.sql',
                       help='Path to migration SQL file (default: migration.sql)')
    parser.add_argument('--test', action='store_true',
                       help='Only test database connection')
    
    args = parser.parse_args()
    
    connection = ClickHouseConnection()
    runner = MigrationRunner(connection)
    
    if args.test:
        success = runner.test_connection()
        return 0 if success else 1
    
    success = runner.run_migrations(file_path=args.file)
    
    return 0 if success else 1


if __name__ == '__main__':
    sys.exit(main())