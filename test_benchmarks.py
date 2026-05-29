#!/usr/bin/env python3
"""
Test benchmark table creation and data insertion
"""

import clickhouse_connect
import time
import json
from datetime import datetime, timedelta
import random

# Connection configuration
HOST = '127.0.0.1'
PORT = 8123
USERNAME = 'tabix_user'
PASSWORD = 'tabix_pass'
DATABASE = 'INFORMATION_SCHEMA'

def get_client():
    """Get ClickHouse client connection"""
    return clickhouse_connect.get_client(
        host=HOST,
        port=PORT,
        username=USERNAME,
        password=PASSWORD,
        database=DATABASE
    )

def create_benchmarks_table(client):
    """Create benchmarks table if not exists"""
    print("Creating benchmarks table...")
    
    # Drop if exists
    client.command("DROP TABLE IF EXISTS benchmarks")
    
    # Create table with flexible String type for operation_type
    client.command("""
        CREATE TABLE benchmarks (
            benchmark_id UUID DEFAULT generateUUIDv4(),
            timestamp DateTime DEFAULT now(),
            operation_type String,  -- Flexible string type for various operation types
            operation_name String,
            duration_seconds Float64,
            records_processed UInt64,
            records_per_second Float64,
            metadata String,
            created_at DateTime DEFAULT now()
        ) 
        ENGINE = MergeTree()
        ORDER BY (timestamp, operation_type)
        PARTITION BY toYYYYMM(timestamp)
    """)
    print("✓ Benchmarks table created")

def insert_sample_benchmarks(client):
    """Insert sample benchmark data"""
    print("\nInserting sample benchmark data...")
    
    benchmarks = []
    base_time = datetime.now()
    
    # Generate various benchmark types including new counter operations
    operation_configs = [
        ('insert', 'Insert state events', 100000, 5.2),
        ('insert', 'Insert counter events', 50000, 2.8),
        ('latest_state_query', 'Query latest states for group', 5000, 0.058),
        ('counter_query', 'Daily aggregates query', 30, 0.012),
        ('dau_query', 'DAU for all groups', 100, 0.028),
        ('wau_query', 'WAU for single group', 6, 0.011),
        ('mau_query', 'MAU for all groups', 20, 0.011),
        ('mv_trigger', 'MV processing for state events', 10000, 0.5),
        ('table_stats', 'Get table statistics', 10, 0.05),
        # New counter-specific benchmarks
        ('endpoint_daily_query', 'Endpoint daily aggregation', 1000, 0.015),
        ('group_daily_query', 'Group daily aggregation', 500, 0.012),
        ('group_weekly_query', 'Group weekly aggregation', 300, 0.018),
        ('group_monthly_query', 'Group monthly aggregation', 200, 0.020),
        ('counter_raw_query', 'Raw counter events query', 1500, 0.025)
    ]
    
    # Generate benchmarks for the last 7 days
    for day_offset in range(7):
        timestamp = base_time - timedelta(days=day_offset)
        
        for op_type, op_name, records, base_duration in operation_configs:
            # Add some variance
            duration = base_duration * random.uniform(0.8, 1.2)
            records_actual = int(records * random.uniform(0.9, 1.1))
            records_per_sec = records_actual / duration if duration > 0 else 0
            
            metadata = json.dumps({
                'day': day_offset,
                'batch_size': 1000 if 'insert' in op_type else None,
                'threads': 10 if 'insert' in op_type else 1,
                'cache_hit': random.choice([True, False])
            })
            
            benchmarks.append((
                timestamp,
                op_type,
                f"{op_name} (Day -{day_offset})",
                duration,
                records_actual,
                records_per_sec,
                metadata
            ))
    
    # Insert all benchmarks
    client.insert('benchmarks', benchmarks,
                 column_names=['timestamp', 'operation_type', 'operation_name',
                              'duration_seconds', 'records_processed', 
                              'records_per_second', 'metadata'])
    
    print(f"✓ Inserted {len(benchmarks)} benchmark records")

def query_benchmarks(client):
    """Query and display benchmark statistics"""
    print("\n" + "="*80)
    print("BENCHMARK STATISTICS")
    print("="*80)
    
    # Summary by operation type
    print("\n--- Performance by Operation Type ---")
    result = client.query("""
        SELECT
            operation_type,
            count() as num_operations,
            avg(duration_seconds) as avg_duration,
            avg(records_per_second) as avg_throughput,
            max(records_per_second) as max_throughput
        FROM benchmarks
        GROUP BY operation_type
        ORDER BY operation_type
    """)
    
    print(f"{'Operation Type':<20} {'Count':<10} {'Avg Duration':<15} {'Avg Throughput':<20} {'Max Throughput':<20}")
    print("-"*85)
    for row in result.result_rows:
        print(f"{row[0]:<20} {row[1]:<10} {row[2]:<15.3f} {row[3]:<20,.0f} {row[4]:<20,.0f}")
    
    # Recent benchmarks
    print("\n--- Recent Benchmarks (Last 10) ---")
    result = client.query("""
        SELECT
            timestamp,
            operation_type,
            operation_name,
            duration_seconds,
            records_per_second
        FROM benchmarks
        ORDER BY timestamp DESC
        LIMIT 10
    """)
    
    print(f"{'Timestamp':<20} {'Type':<20} {'Operation':<30} {'Duration':<10} {'Throughput':<15}")
    print("-"*95)
    for row in result.result_rows:
        timestamp = row[0].strftime('%Y-%m-%d %H:%M:%S')
        print(f"{timestamp:<20} {row[1]:<20} {row[2][:28]:<30} {row[3]:<10.3f} {row[4]:<15,.0f}")
    
    # Daily trends
    print("\n--- Daily Insert Performance ---")
    result = client.query("""
        SELECT
            toDate(timestamp) as date,
            sum(records_processed) as total_records,
            avg(records_per_second) as avg_throughput
        FROM benchmarks
        WHERE operation_type = 'insert'
        GROUP BY date
        ORDER BY date DESC
        LIMIT 7
    """)
    
    print(f"{'Date':<15} {'Total Records':<20} {'Avg Throughput':<20}")
    print("-"*55)
    for row in result.result_rows:
        print(f"{row[0]:<15} {row[1]:<20,} {row[2]:<20,.0f}")

def main():
    """Main function"""
    print("\n" + "="*80)
    print("CLICKHOUSE BENCHMARKS TABLE TEST")
    print("="*80)
    
    try:
        client = get_client()
        print(f"Connected to ClickHouse at {HOST}:{PORT}")
        
        # Create table
        create_benchmarks_table(client)
        
        # Insert sample data
        insert_sample_benchmarks(client)
        
        # Query and display
        query_benchmarks(client)
        
        # Check total count
        result = client.query("SELECT count() FROM benchmarks")
        total_count = result.result_rows[0][0]
        
        print(f"\n✓ Total benchmark records in table: {total_count}")
        print("✓ Benchmarks table is working correctly")
        
    except Exception as e:
        print(f"\nError: {e}")
        raise

if __name__ == "__main__":
    main()