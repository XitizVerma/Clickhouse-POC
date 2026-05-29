#!/usr/bin/env python3
"""
Script to measure data visibility latency for aggregate tables and materialized views.
This tests how long it takes for inserted data to be visible in various aggregations.
"""

import time
import json
import uuid
from datetime import datetime, timedelta
import clickhouse_connect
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

def generate_test_events(group_id, endpoint_id, num_events=100):
    """Generate test events for insertion"""
    events = []
    base_time = datetime.now()
    
    for i in range(num_events):
        event_time = base_time - timedelta(seconds=i*10)
        events.append({
            'group_id': group_id,
            'endpoint_id': endpoint_id,
            'event_time': event_time,
            'loggedInDuration': random.randint(100, 3600),
            'micEngagedDuration': random.randint(50, 1800),
            'atEnabledDuration': random.randint(10, 900),
            'ncEnabledDuration': random.randint(10, 600),
            'inboundNcDuration': random.randint(5, 300),
            'disabledDuration': random.randint(0, 100),
            'state_key': f'state_{i % 5}',
            'state_value': f'value_{i}'
        })
    
    return events

def insert_test_data(client, events):
    """Insert test events into base tables"""
    # Insert into endpoint_counter_logger
    counter_data = [(
        e['group_id'], 
        e['endpoint_id'], 
        e['event_time'],
        e['loggedInDuration'],
        e['micEngagedDuration'],
        e['atEnabledDuration'],
        e['ncEnabledDuration'],
        e['inboundNcDuration'],
        e['disabledDuration']
    ) for e in events]
    
    client.insert('endpoint_counter_logger',
        counter_data,
        column_names=['group_id', 'endpoint_id', 'event_time', 
                     'loggedInDuration', 'micEngagedDuration',
                     'atEnabledDuration', 'ncEnabledDuration',
                     'inboundNcDuration', 'disabledDuration'])
    
    # Insert into endpoint_state_logger
    state_data = [(
        e['group_id'],
        e['endpoint_id'],
        e['state_key'],
        e['state_value'],
        e['event_time']
    ) for e in events[:10]]  # Only insert a subset for state
    
    client.insert('endpoint_state_logger',
        state_data,
        column_names=['group_id', 'endpoint_id', 'state_key', 
                     'state_value', 'event_time'])

def measure_visibility_latency(client, table_name, query, group_id, expected_records=None, max_wait=30):
    """Measure how long it takes for data to be visible in a table/view"""
    start_time = time.time()
    data_visible = False
    attempts = 0
    last_count = 0
    
    while not data_visible and (time.time() - start_time) < max_wait:
        attempts += 1
        result = client.query(query)
        
        if result and result.result_rows:
            row_count = len(result.result_rows)
            # Check if we have data (some aggregations return single row with values)
            if row_count > 0:
                # For aggregation queries that return counts, check the actual values
                if 'uniqMerge' in query or 'sumMerge' in query:
                    # Check if any of the aggregated values are non-zero
                    has_data = any(val for row in result.result_rows for val in row 
                                 if val and isinstance(val, (int, float)) and val > 0)
                    if has_data:
                        data_visible = True
                        last_count = row_count
                else:
                    data_visible = True
                    last_count = row_count
        
        if not data_visible:
            time.sleep(0.1)  # Wait 100ms before next check
    
    latency = time.time() - start_time
    return {
        'table': table_name,
        'latency_seconds': latency,
        'data_visible': data_visible,
        'attempts': attempts,
        'records_found': last_count
    }

def run_visibility_benchmarks(client):
    """Run visibility latency benchmarks for all aggregate tables and MVs"""
    # Generate unique IDs for testing
    test_group_id = str(uuid.uuid4())
    test_endpoint_id = str(uuid.uuid4())
    
    print(f"Testing with group_id: {test_group_id}")
    print(f"Testing with endpoint_id: {test_endpoint_id}")
    
    # Generate and insert test data
    print("\nInserting test data...")
    events = generate_test_events(test_group_id, test_endpoint_id, num_events=100)
    insert_start = time.time()
    insert_test_data(client, events)
    insert_duration = time.time() - insert_start
    print(f"✓ Inserted {len(events)} events in {insert_duration:.3f}s")
    
    # Define queries to test visibility
    visibility_tests = [
        # Group Daily Aggregation
        {
            'name': 'group_daily_agg',
            'query': f"""
                SELECT 
                    start_date_local,
                    sumMerge(loggedInDuration) as total_logged_in,
                    sumMerge(micEngagedDuration) as total_mic_engaged
                FROM group_daily_agg
                WHERE group_id = '{test_group_id}'
                GROUP BY group_id, start_date_local
                LIMIT 1
            """
        },
        # Group Monthly Aggregation
        {
            'name': 'group_monthly_agg',
            'query': f"""
                SELECT 
                    start_date_local,
                    sumMerge(loggedInDuration) as total_logged_in,
                    sumMerge(micEngagedDuration) as total_mic_engaged
                FROM group_monthly_agg
                WHERE group_id = '{test_group_id}'
                GROUP BY group_id, start_date_local
                LIMIT 1
            """
        },
        # DAU Aggregation
        {
            'name': 'dau_agg',
            'query': f"""
                SELECT
                    uniqMerge(logged_in_dau) AS logged_in_count,
                    uniqMerge(mic_engaged_dau) AS mic_engaged_count
                FROM dau_agg
                WHERE group_id = '{test_group_id}'
                  AND start_date_local = today()
                GROUP BY start_date_local, group_id
                LIMIT 1
            """
        },
        # WAU Aggregation
        {
            'name': 'wau_agg',
            'query': f"""
                SELECT
                    uniqMerge(logged_in_wau) AS logged_in_count,
                    uniqMerge(mic_engaged_wau) AS mic_engaged_count
                FROM wau_agg
                WHERE group_id = '{test_group_id}'
                  AND start_date_local = toStartOfWeek(today())
                GROUP BY start_date_local, group_id
                LIMIT 1
            """
        },
        # MAU Aggregation
        {
            'name': 'mau_agg',
            'query': f"""
                SELECT
                    uniqMerge(logged_in_mau) AS logged_in_count,
                    uniqMerge(mic_engaged_mau) AS mic_engaged_count
                FROM mau_agg
                WHERE group_id = '{test_group_id}'
                  AND start_date_local = toStartOfMonth(today())
                GROUP BY start_date_local, group_id
                LIMIT 1
            """
        },
        # Endpoint Daily Aggregation
        {
            'name': 'endpoint_daily_agg',
            'query': f"""
                SELECT
                    endpoint_id,
                    sumMerge(loggedInDuration) as total_logged_in,
                    sumMerge(micEngagedDuration) as total_mic_engaged
                FROM endpoint_daily_agg
                WHERE group_id = '{test_group_id}'
                  AND endpoint_id = '{test_endpoint_id}'
                GROUP BY group_id, endpoint_id, start_date_local
                LIMIT 1
            """
        },
        # Group Weekly Aggregation
        {
            'name': 'group_weekly_agg',
            'query': f"""
                SELECT
                    start_date_local,
                    sumMerge(loggedInDuration) as total_logged_in,
                    sumMerge(micEngagedDuration) as total_mic_engaged
                FROM group_weekly_agg
                WHERE group_id = '{test_group_id}'
                GROUP BY group_id, start_date_local
                LIMIT 1
            """
        }
    ]
    
    print("\nMeasuring data visibility latency...")
    print("="*80)
    
    results = []
    for test in visibility_tests:
        print(f"Testing {test['name']}...")
        result = measure_visibility_latency(
            client, 
            test['name'], 
            test['query'], 
            test_group_id,
            max_wait=30
        )
        results.append(result)
        
        if result['data_visible']:
            print(f"  ✓ Data visible in {result['latency_seconds']:.3f}s after {result['attempts']} attempts")
        else:
            print(f"  ✗ Data not visible after {result['latency_seconds']:.3f}s ({result['attempts']} attempts)")
    
    return results, insert_duration

def store_visibility_benchmarks(client, results, insert_duration):
    """Store visibility benchmarks in the benchmarks table"""
    print("\nStoring visibility benchmarks...")
    
    for result in results:
        metadata = json.dumps({
            'type': 'data_visibility',
            'table': result['table'],
            'data_visible': result['data_visible'],
            'attempts': result['attempts'],
            'timestamp': datetime.now().isoformat()
        })
        
        # Store as visibility benchmark
        operation_name = f"Data visibility in {result['table']}"
        
        client.insert('benchmarks',
            [('data_visibility', operation_name, result['latency_seconds'], 
              result['records_found'], 0, metadata)],
            column_names=['operation_type', 'operation_name', 'duration_seconds',
                         'records_processed', 'records_per_second', 'metadata'])
    
    # Also store the insert duration for reference
    insert_metadata = json.dumps({
        'type': 'test_data_insertion',
        'events_inserted': 100,
        'timestamp': datetime.now().isoformat()
    })
    
    client.insert('benchmarks',
        [('insert', 'Test data insertion for visibility', insert_duration,
          100, 100/insert_duration if insert_duration > 0 else 0, insert_metadata)],
        column_names=['operation_type', 'operation_name', 'duration_seconds',
                     'records_processed', 'records_per_second', 'metadata'])

def main():
    print("="*80)
    print("DATA VISIBILITY LATENCY BENCHMARKS")
    print("="*80)
    
    client = get_client()
    
    # Run benchmarks multiple times for better averages
    all_results = []
    num_runs = 3
    
    for run in range(num_runs):
        print(f"\n🔄 Run {run + 1} of {num_runs}")
        print("-"*40)
        results, insert_duration = run_visibility_benchmarks(client)
        all_results.extend(results)
        store_visibility_benchmarks(client, results, insert_duration)
        
        if run < num_runs - 1:
            print("\nWaiting 5 seconds before next run...")
            time.sleep(5)
    
    # Display summary
    print("\n" + "="*80)
    print("VISIBILITY LATENCY SUMMARY")
    print("="*80)
    
    # Group results by table
    from collections import defaultdict
    table_results = defaultdict(list)
    for result in all_results:
        table_results[result['table']].append(result['latency_seconds'])
    
    print(f"{'Table/View':<25} {'Avg Latency':<15} {'Min':<10} {'Max':<10} {'Samples':<10}")
    print("-"*80)
    
    for table, latencies in sorted(table_results.items()):
        avg_latency = sum(latencies) / len(latencies)
        min_latency = min(latencies)
        max_latency = max(latencies)
        print(f"{table:<25} {avg_latency:<15.3f} {min_latency:<10.3f} {max_latency:<10.3f} {len(latencies):<10}")
    
    print("\n✅ Data visibility benchmarks completed successfully!")
    print("The results have been stored in the benchmarks table and will appear in the UI.")

if __name__ == "__main__":
    main()