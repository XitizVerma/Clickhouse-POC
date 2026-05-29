#!/usr/bin/env python3
"""
Setup new ClickHouse schema for Latest State, Counters, and DAU/WAU/MAU
"""

import clickhouse_connect
import time
from datetime import datetime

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

def drop_existing_tables(client):
    """Drop all existing migration-related tables"""
    print("=" * 80)
    print("DROPPING EXISTING TABLES")
    print("=" * 80)
    
    tables_to_drop = [
        # Migration tables
        'migration_state_v6',
        'users_v6',
        'user_sessions_v6',
        'v6_users_migration_state',
        'migration_state',
        'users',
        'user_sessions',
        
        # Materialized Views first (before tables they depend on)
        'mv_endpoint_latest_state',
        'endpoint_daily_agg_mv',
        'group_daily_agg_mv',
        'group_weekly_agg_mv',
        'group_monthly_agg_mv',
        'mv_dau',
        'mv_wau',
        'mv_mau',
        
        # New schema tables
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
    
    for table in tables_to_drop:
        try:
            print(f"Dropping {table}...", end=" ")
            start_time = time.time()
            client.command(f"DROP TABLE IF EXISTS {table}")
            elapsed = time.time() - start_time
            print(f"✓ ({elapsed:.3f}s)")
        except Exception as e:
            print(f"✗ Error: {e}")

def create_latest_state_schema(client):
    """Create Latest State tables and materialized view"""
    print("\n" + "=" * 80)
    print("CREATING LATEST STATE SCHEMA")
    print("=" * 80)
    
    # Raw Events Table
    print("Creating endpoint_state_logger...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE endpoint_state_logger (
            id UUID DEFAULT generateUUIDv4(),
            group_id UUID,
            endpoint_id UUID,
            state_key String,
            state_value String,
            event_time DateTime64(3),
            local_event_time DateTime64(3),
            group_timezone String,
            meta String
        ) ENGINE = MergeTree()
        ORDER BY (group_id, endpoint_id, event_time)
        SETTINGS index_granularity = 8192
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Latest State Table
    print("Creating endpoint_state_latest...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE endpoint_state_latest (
            group_id UUID,
            endpoint_id UUID,
            state_key String,
            state_value AggregateFunction(argMax, String, DateTime64(3)),
            updated_at_utc AggregateFunction(max, DateTime64(3)),
            updated_at_local AggregateFunction(argMax, DateTime64(3), DateTime64(3)),
            group_timezone AggregateFunction(argMax, String, DateTime64(3)),
            meta AggregateFunction(argMax, String, DateTime64(3))
        ) ENGINE = AggregatingMergeTree()
        ORDER BY (group_id, endpoint_id, state_key)
        SETTINGS index_granularity = 8192
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Materialized View
    print("Creating mv_endpoint_latest_state...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW mv_endpoint_latest_state
        TO endpoint_state_latest AS
        SELECT
            group_id,
            endpoint_id,
            state_key,
            argMaxState(state_value, event_time) AS state_value,
            maxState(event_time) AS updated_at_utc,
            argMaxState(local_event_time, event_time) AS updated_at_local,
            argMaxState(group_timezone, event_time) AS group_timezone,
            argMaxState(meta, event_time) AS meta
        FROM endpoint_state_logger
        GROUP BY
            group_id,
            endpoint_id,
            state_key
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")

def create_counters_schema(client):
    """Create Counters tables and materialized views"""
    print("\n" + "=" * 80)
    print("CREATING COUNTERS SCHEMA")
    print("=" * 80)
    
    # Raw Counter Table
    print("Creating endpoint_counter_logger...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE endpoint_counter_logger (
            id UUID DEFAULT generateUUIDv4(),
            group_id UUID,
            endpoint_id UUID,
            loggedInDuration UInt64,
            micEngagedDuration UInt64,
            atEnabledDuration UInt64,
            ncEnabledDuration UInt64,
            inboundNcDuration UInt64,
            disabledDuration UInt64,
            atDisabledCount UInt64,
            ncDisabledCount UInt64,
            event_time DateTime64(3),
            event_time_local DateTime64(3),
            group_timezone String,
            meta String
        ) ENGINE = MergeTree()
        ORDER BY (group_id, endpoint_id, event_time_local)
        PARTITION BY toYYYYMM(event_time_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Endpoint Daily Aggregates
    print("Creating endpoint_daily_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE endpoint_daily_agg (
            group_id UUID,
            endpoint_id UUID,
            start_date_local Date,
            loggedInDuration AggregateFunction(sum, UInt64),
            micEngagedDuration AggregateFunction(sum, UInt64),
            atEnabledDuration AggregateFunction(sum, UInt64),
            ncEnabledDuration AggregateFunction(sum, UInt64),
            inboundNcDuration AggregateFunction(sum, UInt64),
            disabledDuration AggregateFunction(sum, UInt64),
            atDisabledCount AggregateFunction(sum, UInt64),
            ncDisabledCount AggregateFunction(sum, UInt64),
            updated_at_utc AggregateFunction(max, DateTime64(3))
        ) ENGINE = AggregatingMergeTree()
        ORDER BY (group_id, endpoint_id, start_date_local)
        PARTITION BY toYYYYMM(start_date_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Group Daily Aggregates
    print("Creating group_daily_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE group_daily_agg (
            group_id UUID,
            start_date_local Date,
            loggedInDuration AggregateFunction(sum, UInt64),
            micEngagedDuration AggregateFunction(sum, UInt64),
            atEnabledDuration AggregateFunction(sum, UInt64),
            ncEnabledDuration AggregateFunction(sum, UInt64),
            inboundNcDuration AggregateFunction(sum, UInt64),
            disabledDuration AggregateFunction(sum, UInt64),
            atDisabledCount AggregateFunction(sum, UInt64),
            ncDisabledCount AggregateFunction(sum, UInt64),
            updated_at_utc AggregateFunction(max, DateTime64(3))
        ) ENGINE = AggregatingMergeTree()
        ORDER BY (group_id, start_date_local)
        PARTITION BY toYYYYMM(start_date_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Group Weekly Aggregates
    print("Creating group_weekly_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE group_weekly_agg (
            group_id UUID,
            start_date_local Date,
            loggedInDuration AggregateFunction(sum, UInt64),
            micEngagedDuration AggregateFunction(sum, UInt64),
            atEnabledDuration AggregateFunction(sum, UInt64),
            ncEnabledDuration AggregateFunction(sum, UInt64),
            inboundNcDuration AggregateFunction(sum, UInt64),
            disabledDuration AggregateFunction(sum, UInt64),
            atDisabledCount AggregateFunction(sum, UInt64),
            ncDisabledCount AggregateFunction(sum, UInt64),
            updated_at_utc AggregateFunction(max, DateTime64(3))
        ) ENGINE = AggregatingMergeTree()
        ORDER BY (group_id, start_date_local)
        PARTITION BY toYYYYMM(start_date_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Group Monthly Aggregates
    print("Creating group_monthly_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE group_monthly_agg (
            group_id UUID,
            start_date_local Date,
            loggedInDuration AggregateFunction(sum, UInt64),
            micEngagedDuration AggregateFunction(sum, UInt64),
            atEnabledDuration AggregateFunction(sum, UInt64),
            ncEnabledDuration AggregateFunction(sum, UInt64),
            inboundNcDuration AggregateFunction(sum, UInt64),
            disabledDuration AggregateFunction(sum, UInt64),
            atDisabledCount AggregateFunction(sum, UInt64),
            ncDisabledCount AggregateFunction(sum, UInt64),
            updated_at_utc AggregateFunction(max, DateTime64(3))
        ) ENGINE = AggregatingMergeTree()
        ORDER BY (group_id, start_date_local)
        PARTITION BY toYYYYMM(start_date_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Create Materialized Views for Counters
    print("\nCreating Counter Materialized Views:")
    
    # Raw → Daily MV
    print("Creating endpoint_daily_agg_mv...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW endpoint_daily_agg_mv TO endpoint_daily_agg AS
        SELECT
            group_id,
            endpoint_id,
            toDate(event_time_local) AS start_date_local,
            sumState(loggedInDuration) AS loggedInDuration,
            sumState(micEngagedDuration) AS micEngagedDuration,
            sumState(atEnabledDuration) AS atEnabledDuration,
            sumState(ncEnabledDuration) AS ncEnabledDuration,
            sumState(inboundNcDuration) AS inboundNcDuration,
            sumState(disabledDuration) AS disabledDuration,
            sumState(atDisabledCount) AS atDisabledCount,
            sumState(ncDisabledCount) AS ncDisabledCount,
            maxState(now64(3, 'UTC')) AS updated_at_utc
        FROM endpoint_counter_logger
        GROUP BY group_id, endpoint_id, toDate(event_time_local)
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Daily → Group Daily MV
    print("Creating group_daily_agg_mv...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW group_daily_agg_mv TO group_daily_agg AS
        SELECT
            group_id,
            start_date_local,
            sumMergeState(loggedInDuration) AS loggedInDuration,
            sumMergeState(micEngagedDuration) AS micEngagedDuration,
            sumMergeState(atEnabledDuration) AS atEnabledDuration,
            sumMergeState(ncEnabledDuration) AS ncEnabledDuration,
            sumMergeState(inboundNcDuration) AS inboundNcDuration,
            sumMergeState(disabledDuration) AS disabledDuration,
            sumMergeState(atDisabledCount) AS atDisabledCount,
            sumMergeState(ncDisabledCount) AS ncDisabledCount,
            maxMergeState(updated_at_utc) AS updated_at_utc
        FROM endpoint_daily_agg
        GROUP BY group_id, start_date_local
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Group Daily → Group Weekly MV
    print("Creating group_weekly_agg_mv...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW group_weekly_agg_mv TO group_weekly_agg AS
        SELECT
            group_id,
            toMonday(start_date_local) AS start_date_local,
            sumMergeState(loggedInDuration) AS loggedInDuration,
            sumMergeState(micEngagedDuration) AS micEngagedDuration,
            sumMergeState(atEnabledDuration) AS atEnabledDuration,
            sumMergeState(ncEnabledDuration) AS ncEnabledDuration,
            sumMergeState(inboundNcDuration) AS inboundNcDuration,
            sumMergeState(disabledDuration) AS disabledDuration,
            sumMergeState(atDisabledCount) AS atDisabledCount,
            sumMergeState(ncDisabledCount) AS ncDisabledCount,
            maxMergeState(updated_at_utc) AS updated_at_utc
        FROM group_daily_agg
        GROUP BY group_id, start_date_local
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Group Daily → Group Monthly MV
    print("Creating group_monthly_agg_mv...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW group_monthly_agg_mv TO group_monthly_agg AS
        SELECT
            group_id,
            toStartOfMonth(start_date_local) as start_date_local,
            sumMergeState(loggedInDuration) AS loggedInDuration,
            sumMergeState(micEngagedDuration) AS micEngagedDuration,
            sumMergeState(atEnabledDuration) AS atEnabledDuration,
            sumMergeState(ncEnabledDuration) AS ncEnabledDuration,
            sumMergeState(inboundNcDuration) AS inboundNcDuration,
            sumMergeState(disabledDuration) AS disabledDuration,
            sumMergeState(atDisabledCount) AS atDisabledCount,
            sumMergeState(ncDisabledCount) AS ncDisabledCount,
            maxMergeState(updated_at_utc) AS updated_at_utc
        FROM group_daily_agg
        GROUP BY group_id, start_date_local
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")

def create_dau_wau_mau_schema(client):
    """Create DAU/WAU/MAU tables and materialized views"""
    print("\n" + "=" * 80)
    print("CREATING DAU/WAU/MAU SCHEMA")
    print("=" * 80)
    
    # DAU Table
    print("Creating dau_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE dau_agg (
            start_date_local Date,
            group_id UUID,
            logged_in_dau AggregateFunction(uniq, Nullable(UUID)),
            mic_engaged_dau AggregateFunction(uniq, Nullable(UUID)),
            at_active_dau AggregateFunction(uniq, Nullable(UUID)),
            nc_active_dau AggregateFunction(uniq, Nullable(UUID)),
            inbound_nc_dau AggregateFunction(uniq, Nullable(UUID)),
            updated_at_utc AggregateFunction(max, DateTime64(3, 'UTC'))
        ) ENGINE = AggregatingMergeTree()
        PARTITION BY toYYYYMM(start_date_local)
        ORDER BY (group_id, start_date_local)
        SETTINGS index_granularity = 8192
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # WAU Table
    print("Creating wau_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE wau_agg (
            start_date_local Date,
            group_id UUID,
            logged_in_wau AggregateFunction(uniq, Nullable(UUID)),
            mic_engaged_wau AggregateFunction(uniq, Nullable(UUID)),
            at_active_wau AggregateFunction(uniq, Nullable(UUID)),
            nc_active_wau AggregateFunction(uniq, Nullable(UUID)),
            inbound_nc_wau AggregateFunction(uniq, Nullable(UUID)),
            updated_at_utc AggregateFunction(max, DateTime64(3, 'UTC'))
        ) ENGINE = AggregatingMergeTree()
        PARTITION BY toYYYYMM(start_date_local)
        ORDER BY (group_id, start_date_local)
        SETTINGS index_granularity = 8192
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # MAU Table
    print("Creating mau_agg...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE TABLE mau_agg (
            start_date_local Date,
            group_id UUID,
            logged_in_mau AggregateFunction(uniq, Nullable(UUID)),
            mic_engaged_mau AggregateFunction(uniq, Nullable(UUID)),
            at_active_mau AggregateFunction(uniq, Nullable(UUID)),
            nc_active_mau AggregateFunction(uniq, Nullable(UUID)),
            inbound_nc_mau AggregateFunction(uniq, Nullable(UUID)),
            updated_at_utc AggregateFunction(max, DateTime64(3, 'UTC'))
        ) ENGINE = AggregatingMergeTree()
        PARTITION BY toYYYYMM(start_date_local)
        ORDER BY (group_id, start_date_local)
        SETTINGS index_granularity = 8192
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # Create Materialized Views
    print("\nCreating DAU/WAU/MAU Materialized Views:")
    
    # DAU MV
    print("Creating mv_dau...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW mv_dau TO dau_agg AS
        SELECT
            toDate(local_event_time) AS start_date_local,
            group_id,
            uniqState(if(state_key = 'logged_in' AND state_value = 'true', endpoint_id, NULL)) AS logged_in_dau,
            uniqState(if(state_key = 'mic_engaged' AND state_value = 'true', endpoint_id, NULL)) AS mic_engaged_dau,
            uniqState(if(state_key = 'at_status' AND state_value = 'enabled', endpoint_id, NULL)) AS at_active_dau,
            uniqState(if(state_key = 'nc_status' AND state_value = 'enabled', endpoint_id, NULL)) AS nc_active_dau,
            uniqState(if(state_key = 'inbound_nc_status' AND state_value = 'enabled', endpoint_id, NULL)) AS inbound_nc_dau,
            maxState(now64(3, 'UTC')) AS updated_at_utc
        FROM endpoint_state_logger
        GROUP BY
            toDate(local_event_time),
            group_id
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # WAU MV
    print("Creating mv_wau...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW mv_wau TO wau_agg AS
        SELECT
            toMonday(start_date_local) as start_date_local,
            group_id,
            uniqMergeState(logged_in_dau) as logged_in_wau,
            uniqMergeState(mic_engaged_dau) as mic_engaged_wau,
            uniqMergeState(at_active_dau) as at_active_wau,
            uniqMergeState(nc_active_dau) as nc_active_wau,
            uniqMergeState(inbound_nc_dau) as inbound_nc_wau,
            maxMergeState(updated_at_utc) as updated_at_utc
        FROM dau_agg
        GROUP BY
            start_date_local,
            group_id
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")
    
    # MAU MV
    print("Creating mv_mau...", end=" ")
    start_time = time.time()
    client.command("""
        CREATE MATERIALIZED VIEW mv_mau TO mau_agg AS
        SELECT
            toStartOfMonth(start_date_local) AS start_date_local,
            group_id,
            uniqMergeState(logged_in_dau) AS logged_in_mau,
            uniqMergeState(mic_engaged_dau) AS mic_engaged_mau,
            uniqMergeState(at_active_dau) AS at_active_mau,
            uniqMergeState(nc_active_dau) AS nc_active_mau,
            uniqMergeState(inbound_nc_dau) AS inbound_nc_mau,
            maxMergeState(updated_at_utc) AS updated_at_utc
        FROM dau_agg
        GROUP BY
            start_date_local,
            group_id
    """)
    print(f"✓ ({time.time() - start_time:.3f}s)")

def main():
    """Main function to orchestrate schema setup"""
    print("\n" + "=" * 80)
    print("CLICKHOUSE NEW SCHEMA SETUP")
    print("=" * 80)
    print(f"Started at: {datetime.now()}")
    
    try:
        # Get client connection
        client = get_client()
        print(f"\nConnected to ClickHouse at {HOST}:{PORT}")
        
        # Drop existing tables
        drop_existing_tables(client)
        
        # Create new schemas
        create_latest_state_schema(client)
        create_counters_schema(client)
        create_dau_wau_mau_schema(client)
        
        print("\n" + "=" * 80)
        print("SCHEMA SETUP COMPLETED SUCCESSFULLY")
        print("=" * 80)
        print(f"Completed at: {datetime.now()}")
        
    except Exception as e:
        print(f"\nError during setup: {e}")
        raise

if __name__ == "__main__":
    main()