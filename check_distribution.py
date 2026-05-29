#!/usr/bin/env python3
"""Check event distribution across weeks and months."""

from db_connection import ClickHouseConnection

def check_distribution():
    conn = ClickHouseConnection()
    
    # Check weekly distribution
    print("\n=== WEEKLY DISTRIBUTION ===")
    weekly_query = """
    SELECT 
        toStartOfWeek(event_time, 1) as week,
        count() as events,
        uniqExact(entity_id) as unique_users
    FROM state_events 
    WHERE group_id = 1
    GROUP BY week
    ORDER BY week DESC
    LIMIT 10
    """
    
    result = conn.execute(weekly_query)
    print(f"{'Week':<12} {'Events':<10} {'Unique Users'}")
    print("-" * 35)
    for row in result:
        print(f"{str(row[0])[:10]:<12} {row[1]:<10} {row[2]}")
    
    # Check monthly distribution
    print("\n=== MONTHLY DISTRIBUTION ===")
    monthly_query = """
    SELECT 
        toStartOfMonth(event_time) as month,
        count() as events,
        uniqExact(entity_id) as unique_users
    FROM state_events 
    WHERE group_id = 1
    GROUP BY month
    ORDER BY month DESC
    LIMIT 10
    """
    
    result = conn.execute(monthly_query)
    print(f"{'Month':<12} {'Events':<10} {'Unique Users'}")
    print("-" * 35)
    for row in result:
        print(f"{str(row[0])[:10]:<12} {row[1]:<10} {row[2]}")
    
    # Check date range
    print("\n=== DATE RANGE ===")
    range_query = """
    SELECT 
        min(event_time) as min_date,
        max(event_time) as max_date,
        dateDiff('day', min(event_time), max(event_time)) as days_span,
        count() as total_events
    FROM state_events
    """
    
    result = conn.execute(range_query)
    if result:
        print(f"Earliest event: {result[0][0]}")
        print(f"Latest event:   {result[0][1]}")
        print(f"Days spanned:   {result[0][2]}")
        print(f"Total events:   {result[0][3]:,}")

if __name__ == "__main__":
    check_distribution()