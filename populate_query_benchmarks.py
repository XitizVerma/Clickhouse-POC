#!/usr/bin/env python3
"""
Script to populate query benchmarks by running actual queries and tracking their performance.
"""

import time
import json
from datetime import datetime
import clickhouse_connect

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

def run_and_benchmark_query(client, query, operation_type, operation_name):
    """Run a query and store its benchmark"""
    print(f"Running {operation_name}...")
    
    start_time = time.time()
    result = client.query(query)
    duration = time.time() - start_time
    
    # Get record count
    records = len(result.result_rows) if result and result.result_rows else 0
    records_per_second = records / duration if duration > 0 else 0
    
    # Store benchmark
    metadata = json.dumps({
        'query_type': operation_type,
        'timestamp': datetime.now().isoformat()
    })
    
    client.insert('benchmarks', 
        [(operation_type, operation_name, duration, records, records_per_second, metadata)],
        column_names=['operation_type', 'operation_name', 'duration_seconds', 
                     'records_processed', 'records_per_second', 'metadata'])
    
    print(f"  ✓ {operation_name}: {duration:.3f}s, {records} records")
    return duration, records

def main():
    print("="*80)
    print("POPULATING QUERY BENCHMARKS")
    print("="*80)
    
    client = get_client()
    
    # Test group IDs
    group_ids = [
        'a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d',
        'b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e',
        'c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f'
    ]
    
    queries = [
        # Latest state queries
        (f"""
        SELECT endpoint_id, state_key, state_value, event_time
        FROM endpoint_state_logger
        WHERE group_id = '{group_ids[0]}'
        ORDER BY event_time DESC
        LIMIT 1000
        """, 'latest_state_query', 'Query latest state for group'),
        
        # Counter queries
        (f"""
        SELECT 
            endpoint_id,
            sum(loggedInDuration) as total_logged_in,
            sum(micEngagedDuration) as total_mic_engaged
        FROM endpoint_counter_logger
        WHERE group_id = '{group_ids[0]}'
        GROUP BY endpoint_id
        LIMIT 100
        """, 'counter_query', 'Counter aggregation query'),
        
        # DAU queries
        (f"""
        SELECT
            uniqMerge(logged_in_dau) AS logged_in_count,
            uniqMerge(mic_engaged_dau) AS mic_engaged_count,
            uniqMerge(at_active_dau) AS at_active_count
        FROM dau_agg
        WHERE group_id = '{group_ids[0]}'
          AND start_date_local >= today() - 7
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        """, 'dau_query', 'DAU aggregation for group'),
        
        # WAU queries
        (f"""
        SELECT
            uniqMerge(logged_in_wau) AS logged_in_count,
            uniqMerge(mic_engaged_wau) AS mic_engaged_count,
            uniqMerge(at_active_wau) AS at_active_count
        FROM wau_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        LIMIT 4
        """, 'wau_query', 'WAU aggregation for group'),
        
        # MAU queries
        (f"""
        SELECT
            uniqMerge(logged_in_mau) AS logged_in_count,
            uniqMerge(mic_engaged_mau) AS mic_engaged_count,
            uniqMerge(at_active_mau) AS at_active_count
        FROM mau_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        LIMIT 1
        """, 'mau_query', 'MAU aggregation for group'),
        
        # Endpoint daily query
        (f"""
        SELECT
            endpoint_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration
        FROM endpoint_daily_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY group_id, endpoint_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT 100
        """, 'endpoint_daily_query', 'Endpoint daily aggregation'),
        
        # Group daily query
        (f"""
        SELECT
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration
        FROM group_daily_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT 30
        """, 'group_daily_query', 'Group daily aggregation'),
        
        # Group weekly query
        (f"""
        SELECT
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration
        FROM group_weekly_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT 12
        """, 'group_weekly_query', 'Group weekly aggregation'),
        
        # Group monthly query
        (f"""
        SELECT
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration
        FROM group_monthly_agg
        WHERE group_id = '{group_ids[0]}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT 12
        """, 'group_monthly_query', 'Group monthly aggregation'),
    ]
    
    # Run each query multiple times to get good benchmark data
    print("\nRunning queries and storing benchmarks...")
    for query, op_type, op_name in queries:
        # Run each query 3 times
        for i in range(3):
            run_and_benchmark_query(client, query, op_type, f"{op_name} (run {i+1})")
            time.sleep(0.1)  # Small delay between queries
    
    # Verify benchmarks were stored
    print("\n" + "="*80)
    print("BENCHMARK SUMMARY")
    print("="*80)
    
    result = client.query("""
        SELECT 
            operation_type,
            count() as count,
            avg(duration_seconds) as avg_duration,
            avg(records_per_second) as avg_throughput
        FROM benchmarks
        WHERE operation_type IN ('latest_state_query', 'counter_query', 'dau_query', 
                               'wau_query', 'mau_query', 'endpoint_daily_query',
                               'group_daily_query', 'group_weekly_query', 'group_monthly_query')
        GROUP BY operation_type
        ORDER BY operation_type
    """)
    
    print(f"{'Operation Type':<25} {'Count':<10} {'Avg Duration':<15} {'Avg Throughput':<20}")
    print("-"*80)
    for row in result.result_rows:
        print(f"{row[0]:<25} {row[1]:<10} {row[2]:<15.3f} {row[3]:<20,.0f}")
    
    print("\n✅ Query benchmarks populated successfully!")
    print("You can now refresh your dashboard to see all metrics.")

if __name__ == "__main__":
    main()