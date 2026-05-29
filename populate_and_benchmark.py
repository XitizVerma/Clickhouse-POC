#!/usr/bin/env python3
"""
Populate and benchmark the new ClickHouse schema
Tests Latest State, Counters, and DAU/WAU/MAU functionality
"""

import clickhouse_connect
import time
import random
import uuid
from datetime import datetime, timedelta
from typing import List, Dict, Tuple, Any
import json

# Connection configuration
HOST = '127.0.0.1'
PORT = 8123
USERNAME = 'tabix_user'
PASSWORD = 'tabix_pass'
DATABASE = 'INFORMATION_SCHEMA'

# Test configuration
NUM_GROUPS = 10
NUM_ENDPOINTS_PER_GROUP = 1000
NUM_DAYS_HISTORY = 30
BATCH_SIZE = 10000

# State keys for endpoint states
STATE_KEYS = ['logged_in', 'mic_engaged', 'at_status', 'nc_status', 'inbound_nc_status']
STATE_VALUES = {
    'logged_in': ['true', 'false'],
    'mic_engaged': ['true', 'false'],
    'at_status': ['enabled', 'disabled'],
    'nc_status': ['enabled', 'disabled'],
    'inbound_nc_status': ['enabled', 'disabled']
}

# Timezones
TIMEZONES = ['America/New_York', 'Europe/London', 'Asia/Tokyo', 'Australia/Sydney', 'America/Los_Angeles']

class BenchmarkResults:
    """Store and display benchmark results"""
    
    def __init__(self):
        self.results = []
    
    def add(self, category: str, operation: str, records: int, duration: float):
        """Add a benchmark result"""
        self.results.append({
            'category': category,
            'operation': operation,
            'records': records,
            'duration': duration,
            'records_per_second': records / duration if duration > 0 else 0
        })
    
    def display(self):
        """Display all benchmark results"""
        print("\n" + "=" * 100)
        print("BENCHMARK RESULTS")
        print("=" * 100)
        print(f"{'Category':<25} {'Operation':<35} {'Records':<12} {'Duration':<12} {'Records/sec':<15}")
        print("-" * 100)
        
        for result in self.results:
            print(f"{result['category']:<25} {result['operation']:<35} {result['records']:<12,} "
                  f"{result['duration']:<12.3f} {result['records_per_second']:<15,.0f}")

def get_client():
    """Get ClickHouse client connection"""
    return clickhouse_connect.get_client(
        host=HOST,
        port=PORT,
        username=USERNAME,
        password=PASSWORD,
        database=DATABASE
    )

def generate_test_data():
    """Generate test data structures"""
    print("\n" + "=" * 80)
    print("GENERATING TEST DATA")
    print("=" * 80)
    
    groups = []
    endpoints = []
    
    # Generate groups
    for i in range(NUM_GROUPS):
        group_id = uuid.uuid4()
        timezone = random.choice(TIMEZONES)
        groups.append({
            'id': group_id,
            'timezone': timezone
        })
        
        # Generate endpoints for this group
        for j in range(NUM_ENDPOINTS_PER_GROUP):
            endpoints.append({
                'id': uuid.uuid4(),
                'group_id': group_id,
                'timezone': timezone
            })
    
    print(f"Generated {len(groups)} groups with {len(endpoints)} total endpoints")
    return groups, endpoints

def populate_latest_state(client, groups: List[Dict], endpoints: List[Dict], benchmark: BenchmarkResults):
    """Populate endpoint_state_logger table with test data"""
    print("\n" + "=" * 80)
    print("POPULATING LATEST STATE DATA")
    print("=" * 80)
    
    batch_data = []
    total_records = 0
    base_time = datetime.now() - timedelta(days=NUM_DAYS_HISTORY)
    
    # Generate state events
    for day in range(NUM_DAYS_HISTORY):
        current_date = base_time + timedelta(days=day)
        
        for endpoint in endpoints:
            # Generate 2-5 state changes per endpoint per day
            num_changes = random.randint(2, 5)
            
            for _ in range(num_changes):
                event_time = current_date + timedelta(
                    hours=random.randint(0, 23),
                    minutes=random.randint(0, 59),
                    seconds=random.randint(0, 59),
                    milliseconds=random.randint(0, 999)
                )
                
                state_key = random.choice(STATE_KEYS)
                state_value = random.choice(STATE_VALUES[state_key])
                
                batch_data.append((
                    uuid.uuid4(),  # id
                    endpoint['group_id'],
                    endpoint['id'],
                    state_key,
                    state_value,
                    event_time,
                    event_time,  # local_event_time (simplified for testing)
                    endpoint['timezone'],
                    json.dumps({'test': True, 'day': day})
                ))
                
                if len(batch_data) >= BATCH_SIZE:
                    # Insert batch
                    start_time = time.time()
                    client.insert('endpoint_state_logger', batch_data,
                                column_names=['id', 'group_id', 'endpoint_id', 'state_key', 
                                            'state_value', 'event_time', 'local_event_time',
                                            'group_timezone', 'meta'])
                    duration = time.time() - start_time
                    
                    total_records += len(batch_data)
                    benchmark.add('Latest State', f'Insert batch (day {day})', len(batch_data), duration)
                    print(f"  Inserted {len(batch_data):,} state events in {duration:.3f}s ({len(batch_data)/duration:,.0f} rec/s)")
                    batch_data = []
    
    # Insert remaining data
    if batch_data:
        start_time = time.time()
        client.insert('endpoint_state_logger', batch_data,
                    column_names=['id', 'group_id', 'endpoint_id', 'state_key', 
                                'state_value', 'event_time', 'local_event_time',
                                'group_timezone', 'meta'])
        duration = time.time() - start_time
        
        total_records += len(batch_data)
        benchmark.add('Latest State', 'Insert final batch', len(batch_data), duration)
        print(f"  Inserted {len(batch_data):,} state events in {duration:.3f}s ({len(batch_data)/duration:,.0f} rec/s)")
    
    print(f"\nTotal state events inserted: {total_records:,}")
    return total_records

def populate_counters(client, groups: List[Dict], endpoints: List[Dict], benchmark: BenchmarkResults):
    """Populate endpoint_counter_logger table with test data"""
    print("\n" + "=" * 80)
    print("POPULATING COUNTER DATA")
    print("=" * 80)
    
    batch_data = []
    total_records = 0
    base_time = datetime.now() - timedelta(days=NUM_DAYS_HISTORY)
    
    # Generate counter events
    for day in range(NUM_DAYS_HISTORY):
        current_date = base_time + timedelta(days=day)
        
        for endpoint in endpoints:
            # Generate daily counter data
            event_time = current_date + timedelta(hours=23, minutes=59, seconds=59)
            
            batch_data.append((
                uuid.uuid4(),  # id
                endpoint['group_id'],
                endpoint['id'],
                random.randint(0, 86400),  # loggedInDuration (0-24 hours in seconds)
                random.randint(0, 3600),   # micEngagedDuration (0-1 hour)
                random.randint(0, 86400),  # atEnabledDuration
                random.randint(0, 86400),  # ncEnabledDuration
                random.randint(0, 43200),  # inboundNcDuration (0-12 hours)
                random.randint(0, 86400),  # disabledDuration
                random.randint(0, 10),     # atDisabledCount
                random.randint(0, 10),     # ncDisabledCount
                event_time,
                event_time,  # event_time_local
                endpoint['timezone'],
                json.dumps({'test': True, 'day': day})
            ))
            
            if len(batch_data) >= BATCH_SIZE:
                # Insert batch
                start_time = time.time()
                client.insert('endpoint_counter_logger', batch_data,
                            column_names=['id', 'group_id', 'endpoint_id', 'loggedInDuration',
                                        'micEngagedDuration', 'atEnabledDuration', 'ncEnabledDuration',
                                        'inboundNcDuration', 'disabledDuration', 'atDisabledCount',
                                        'ncDisabledCount', 'event_time', 'event_time_local',
                                        'group_timezone', 'meta'])
                duration = time.time() - start_time
                
                total_records += len(batch_data)
                benchmark.add('Counters', f'Insert batch (day {day})', len(batch_data), duration)
                print(f"  Inserted {len(batch_data):,} counter records in {duration:.3f}s ({len(batch_data)/duration:,.0f} rec/s)")
                batch_data = []
    
    # Insert remaining data
    if batch_data:
        start_time = time.time()
        client.insert('endpoint_counter_logger', batch_data,
                    column_names=['id', 'group_id', 'endpoint_id', 'loggedInDuration',
                                'micEngagedDuration', 'atEnabledDuration', 'ncEnabledDuration',
                                'inboundNcDuration', 'disabledDuration', 'atDisabledCount',
                                'ncDisabledCount', 'event_time', 'event_time_local',
                                'group_timezone', 'meta'])
        duration = time.time() - start_time
        
        total_records += len(batch_data)
        benchmark.add('Counters', 'Insert final batch', len(batch_data), duration)
        print(f"  Inserted {len(batch_data):,} counter records in {duration:.3f}s ({len(batch_data)/duration:,.0f} rec/s)")
    
    print(f"\nTotal counter records inserted: {total_records:,}")
    return total_records

def wait_for_materialized_views(client, seconds: int = 3):
    """Wait for materialized views to process data"""
    print(f"\nWaiting {seconds} seconds for materialized views to process...")
    time.sleep(seconds)

def test_latest_state_queries(client, groups: List[Dict], benchmark: BenchmarkResults):
    """Test latest state queries"""
    print("\n" + "=" * 80)
    print("TESTING LATEST STATE QUERIES")
    print("=" * 80)
    
    # Query 1: Get all latest states for a specific group
    group_id = groups[0]['id']
    
    print(f"\n1. Getting latest states for group {group_id}...")
    start_time = time.time()
    result = client.query(f"""
        SELECT
            group_id,
            endpoint_id,
            state_key,
            argMaxMerge(state_value) AS state_value,
            maxMerge(updated_at_utc) AS updated_at_utc,
            argMaxMerge(group_timezone) AS group_timezone
        FROM endpoint_state_latest
        WHERE group_id = '{group_id}'
        GROUP BY
            group_id,
            endpoint_id,
            state_key
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('Latest State Query', f'Get states for 1 group', row_count, duration)
    print(f"  Retrieved {row_count:,} state records in {duration:.3f}s")
    
    # Query 2: Count logged in endpoints across all groups
    print(f"\n2. Counting logged-in endpoints across all groups...")
    start_time = time.time()
    result = client.query("""
        SELECT
            group_id,
            COUNT(DISTINCT endpoint_id) as logged_in_count
        FROM endpoint_state_latest
        WHERE state_key = 'logged_in'
        GROUP BY group_id
        HAVING argMaxMerge(state_value) = 'true'
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('Latest State Query', 'Count logged-in by group', row_count, duration)
    print(f"  Retrieved {row_count:,} group counts in {duration:.3f}s")

def test_counter_queries(client, groups: List[Dict], benchmark: BenchmarkResults):
    """Test counter aggregation queries"""
    print("\n" + "=" * 80)
    print("TESTING COUNTER QUERIES")
    print("=" * 80)
    
    # Query 1: Get daily aggregates for a specific group
    group_id = groups[0]['id']
    
    print(f"\n1. Getting daily aggregates for group {group_id}...")
    start_time = time.time()
    result = client.query(f"""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration,
            sumMerge(ncEnabledDuration) AS ncEnabledDuration
        FROM group_daily_agg
        WHERE group_id = '{group_id}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('Counter Query', 'Daily aggregates for 1 group', row_count, duration)
    print(f"  Retrieved {row_count:,} daily records in {duration:.3f}s")
    
    # Query 2: Get weekly aggregates for all groups
    print(f"\n2. Getting weekly aggregates for all groups...")
    start_time = time.time()
    result = client.query("""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration
        FROM group_weekly_agg
        GROUP BY group_id, start_date_local
        ORDER BY group_id, start_date_local
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('Counter Query', 'Weekly aggregates for all groups', row_count, duration)
    print(f"  Retrieved {row_count:,} weekly records in {duration:.3f}s")
    
    # Query 3: Get monthly aggregates
    print(f"\n3. Getting monthly aggregates for all groups...")
    start_time = time.time()
    result = client.query("""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(atDisabledCount) AS atDisabledCount,
            sumMerge(ncDisabledCount) AS ncDisabledCount
        FROM group_monthly_agg
        GROUP BY group_id, start_date_local
        ORDER BY group_id, start_date_local
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('Counter Query', 'Monthly aggregates for all groups', row_count, duration)
    print(f"  Retrieved {row_count:,} monthly records in {duration:.3f}s")

def test_dau_wau_mau_queries(client, groups: List[Dict], benchmark: BenchmarkResults):
    """Test DAU/WAU/MAU queries"""
    print("\n" + "=" * 80)
    print("TESTING DAU/WAU/MAU QUERIES")
    print("=" * 80)
    
    # Query 1: Get DAU for all groups
    print(f"\n1. Getting Daily Active Users (DAU) for all groups...")
    start_time = time.time()
    result = client.query("""
        SELECT
            start_date_local,
            group_id,
            uniqMerge(logged_in_dau) AS logged_in_count,
            uniqMerge(mic_engaged_dau) AS mic_engaged_count,
            uniqMerge(at_active_dau) AS at_active_count,
            uniqMerge(nc_active_dau) AS nc_active_count
        FROM dau_agg
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC, group_id
        LIMIT 100
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('DAU/WAU/MAU Query', 'DAU for all groups', row_count, duration)
    print(f"  Retrieved {row_count:,} DAU records in {duration:.3f}s")
    
    # Query 2: Get WAU for a specific group
    group_id = groups[0]['id']
    
    print(f"\n2. Getting Weekly Active Users (WAU) for group {group_id}...")
    start_time = time.time()
    result = client.query(f"""
        SELECT
            start_date_local,
            group_id,
            uniqMerge(logged_in_wau) AS logged_in_count,
            uniqMerge(mic_engaged_wau) AS mic_engaged_count,
            uniqMerge(at_active_wau) AS at_active_count
        FROM wau_agg
        WHERE group_id = '{group_id}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('DAU/WAU/MAU Query', 'WAU for 1 group', row_count, duration)
    print(f"  Retrieved {row_count:,} WAU records in {duration:.3f}s")
    
    # Query 3: Get MAU for all groups
    print(f"\n3. Getting Monthly Active Users (MAU) for all groups...")
    start_time = time.time()
    result = client.query("""
        SELECT
            start_date_local,
            group_id,
            uniqMerge(logged_in_mau) AS logged_in_count,
            uniqMerge(mic_engaged_mau) AS mic_engaged_count
        FROM mau_agg
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC, group_id
    """)
    duration = time.time() - start_time
    
    row_count = len(result.result_rows)
    benchmark.add('DAU/WAU/MAU Query', 'MAU for all groups', row_count, duration)
    print(f"  Retrieved {row_count:,} MAU records in {duration:.3f}s")

def get_table_stats(client, benchmark: BenchmarkResults):
    """Get statistics for all tables"""
    print("\n" + "=" * 80)
    print("TABLE STATISTICS")
    print("=" * 80)
    
    tables = [
        'endpoint_state_logger',
        'endpoint_state_latest',
        'endpoint_counter_logger',
        'endpoint_daily_agg',
        'group_daily_agg',
        'group_weekly_agg',
        'group_monthly_agg',
        'dau_agg',
        'wau_agg',
        'mau_agg'
    ]
    
    print(f"\n{'Table':<30} {'Rows':<15} {'Size (MB)':<15} {'Compressed (MB)':<15}")
    print("-" * 75)
    
    for table in tables:
        try:
            start_time = time.time()
            result = client.query(f"""
                SELECT
                    count() as rows,
                    formatReadableSize(sum(bytes)) as size,
                    formatReadableSize(sum(data_compressed_bytes)) as compressed
                FROM system.parts
                WHERE database = currentDatabase()
                    AND table = '{table}'
                    AND active = 1
            """)
            duration = time.time() - start_time
            
            if result.result_rows:
                rows, size, compressed = result.result_rows[0]
                print(f"{table:<30} {rows:<15,} {size:<15} {compressed:<15}")
                benchmark.add('Table Stats', f'Stats for {table}', 1, duration)
            else:
                # Get row count separately
                count_result = client.query(f"SELECT count() FROM {table}")
                rows = count_result.result_rows[0][0] if count_result.result_rows else 0
                print(f"{table:<30} {rows:<15,} {'N/A':<15} {'N/A':<15}")
        except Exception as e:
            print(f"{table:<30} Error: {e}")

def main():
    """Main execution function"""
    print("\n" + "=" * 100)
    print("CLICKHOUSE NEW SCHEMA POPULATION AND BENCHMARK")
    print("=" * 100)
    print(f"Started at: {datetime.now()}")
    print(f"\nConfiguration:")
    print(f"  - Groups: {NUM_GROUPS}")
    print(f"  - Endpoints per group: {NUM_ENDPOINTS_PER_GROUP}")
    print(f"  - Days of history: {NUM_DAYS_HISTORY}")
    print(f"  - Batch size: {BATCH_SIZE:,}")
    
    benchmark = BenchmarkResults()
    
    try:
        # Get client connection
        client = get_client()
        print(f"\nConnected to ClickHouse at {HOST}:{PORT}")
        
        # Generate test data
        groups, endpoints = generate_test_data()
        
        # Populate tables
        state_records = populate_latest_state(client, groups, endpoints, benchmark)
        counter_records = populate_counters(client, groups, endpoints, benchmark)
        
        # Wait for materialized views to process
        wait_for_materialized_views(client, 5)
        
        # Test queries
        test_latest_state_queries(client, groups, benchmark)
        test_counter_queries(client, groups, benchmark)
        test_dau_wau_mau_queries(client, groups, benchmark)
        
        # Get table statistics
        get_table_stats(client, benchmark)
        
        # Display all benchmark results
        benchmark.display()
        
        print("\n" + "=" * 100)
        print("BENCHMARK COMPLETED SUCCESSFULLY")
        print("=" * 100)
        print(f"Completed at: {datetime.now()}")
        
    except Exception as e:
        print(f"\nError during benchmark: {e}")
        raise

if __name__ == "__main__":
    main()