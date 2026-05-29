#!/usr/bin/env python3
"""
Multithreaded script to generate and insert random events into ClickHouse state_events and counter_events tables.
"""

import argparse
import logging
import random
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from typing import List, Tuple
import pytz

from db_connection import ClickHouseConnection
import json
import uuid

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)
logger = logging.getLogger(__name__)

# State key values for new schema
STATE_KEYS = ['logged_in', 'mic_engaged', 'at_status', 'nc_status', 'inbound_nc_status']

def measure_visibility_after_insert(connection: ClickHouseConnection, sample_group_id: str = None, max_wait: int = 30):
    """
    Measure data visibility latency for aggregate tables after insertion.
    
    Args:
        connection: ClickHouseConnection instance
        sample_group_id: Optional group_id to check visibility for
        max_wait: Maximum seconds to wait for visibility
    """
    if not sample_group_id:
        # Get a recently inserted group_id
        result = connection.execute("""
            SELECT group_id 
            FROM endpoint_counter_logger 
            ORDER BY event_time DESC 
            LIMIT 1
        """)
        if result and result[0]:
            sample_group_id = str(result[0][0][0])
        else:
            logger.warning("No recent data found to measure visibility")
            return
    
    visibility_tests = [
        ('group_daily_agg', f"SELECT count() FROM group_daily_agg WHERE group_id = '{sample_group_id}'"),
        ('group_weekly_agg', f"SELECT count() FROM group_weekly_agg WHERE group_id = '{sample_group_id}'"),
        ('group_monthly_agg', f"SELECT count() FROM group_monthly_agg WHERE group_id = '{sample_group_id}'"),
        ('endpoint_daily_agg', f"SELECT count() FROM endpoint_daily_agg WHERE group_id = '{sample_group_id}'"),
        ('dau_agg', f"SELECT count() FROM dau_agg WHERE group_id = '{sample_group_id}'"),
        ('wau_agg', f"SELECT count() FROM wau_agg WHERE group_id = '{sample_group_id}'"),
        ('mau_agg', f"SELECT count() FROM mau_agg WHERE group_id = '{sample_group_id}'")
    ]
    
    for table_name, query in visibility_tests:
        start_time = time.time()
        data_visible = False
        attempts = 0
        
        while not data_visible and (time.time() - start_time) < max_wait:
            attempts += 1
            result = connection.execute(query)
            if result and result[0] and result[0][0][0] > 0:
                data_visible = True
            else:
                time.sleep(0.1)
        
        latency = time.time() - start_time
        
        # Store visibility benchmark
        try:
            metadata = json.dumps({
                'type': 'data_visibility',
                'table': table_name,
                'data_visible': data_visible,
                'attempts': attempts,
                'timestamp': datetime.now().isoformat()
            })
            
            connection.insert_batch(
                'benchmarks',
                [(
                    'data_visibility',
                    f'Data visibility in {table_name}',
                    latency,
                    1 if data_visible else 0,
                    0,
                    metadata
                )],
                columns=['operation_type', 'operation_name', 'duration_seconds',
                        'records_processed', 'records_per_second', 'metadata']
            )
            
            status = "✓" if data_visible else "✗"
            logger.info(f"{status} {table_name}: {latency:.3f}s ({attempts} attempts)")
        except Exception as e:
            logger.warning(f"Could not store visibility benchmark for {table_name}: {e}")

class EventGenerator:
    """Generates random events for insertion into ClickHouse."""
    
    def __init__(self, 
                 connection: ClickHouseConnection = None,
                 batch_size: int = 1000):
        """
        Initialize the event generator.
        
        Args:
            connection: ClickHouseConnection instance
            batch_size: Number of events per batch
        """
        self.connection = connection or ClickHouseConnection()
        self.batch_size = batch_size
    
    def generate_event(self, time_offset_hours: int = 0) -> Tuple:
        """
        Generate a single random event with both UTC and local times.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Tuple representing an event for endpoint_state_logger table
        """
        # Define timezones
        utc_tz = pytz.UTC
        local_tz = pytz.timezone('America/New_York')
        
        # Generate UTC timestamp within the specified offset
        base_time_utc = datetime.now(utc_tz) - timedelta(hours=time_offset_hours)
        # Add some randomness within the day
        random_seconds = random.uniform(-43200, 43200)  # +/- 12 hours variation
        event_time_utc = base_time_utc + timedelta(seconds=random_seconds)
        
        # Convert UTC to local time
        local_event_time = event_time_utc.astimezone(local_tz)
        
        # Remove timezone info for ClickHouse (it expects naive datetime)
        event_time_utc = event_time_utc.replace(tzinfo=None)
        local_event_time = local_event_time.replace(tzinfo=None)
        
        # Generate UUIDs
        import uuid
        event_id = str(uuid.uuid4())
        
        # Use predefined group UUIDs (matching frontend.py)
        group_ids = [
            'a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d',
            'b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e',
            'c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f'
        ]
        group_id = random.choice(group_ids)
        
        # Generate endpoint UUID
        endpoint_id = str(uuid.uuid4())
        
        # Generate state_key and state_value
        state_keys = ['logged_in', 'mic_engaged', 'at_status', 'nc_status', 'inbound_nc_status']
        state_key = random.choice(state_keys)
        
        if state_key == 'logged_in' or state_key == 'mic_engaged':
            state_value = random.choice(['true', 'false'])
        else:
            state_value = random.choice(['enabled', 'disabled'])
        
        group_timezone = 'America/New_York'
        meta = '{"source": "generator"}'
        
        return (event_id, group_id, endpoint_id, state_key, state_value, 
                event_time_utc, local_event_time, group_timezone, meta)
    
    def generate_batch(self, time_offset_hours: int = 0) -> List[Tuple]:
        """
        Generate a batch of random events.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            List of event tuples
        """
        return [self.generate_event(time_offset_hours) for _ in range(self.batch_size)]
    
    def insert_batch(self, batch_id: int, events: List[Tuple]) -> int:
        """
        Insert a batch of events into ClickHouse endpoint_state_logger table.
        
        Args:
            batch_id: Identifier for this batch
            events: List of event tuples to insert
            
        Returns:
            Number of events inserted
        """
        try:
            return self.connection.insert_batch(
                'endpoint_state_logger',
                events,
                columns=['id', 'group_id', 'endpoint_id', 'state_key', 'state_value', 
                        'event_time', 'local_event_time', 'group_timezone', 'meta']
            )
        except Exception as e:
            logger.error(f"Error inserting batch: {e}")
            raise
    
    def worker(self, batch_id: int, time_offset_hours: int = 0) -> int:
        """
        Worker function to generate and insert a batch of events.
        
        Args:
            batch_id: Identifier for this batch
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Number of events inserted
        """
        try:
            events = self.generate_batch(time_offset_hours)
            return self.insert_batch(batch_id, events)
        except Exception as e:
            logger.error(f"Worker error for batch {batch_id}: {e}")
            return 0
    
    def run(self, 
            total_events: int,
            max_threads: int = 10,
            time_range_hours: int = 24,
            enable_benchmarking: bool = True) -> dict:
        """
        Run the event generation and insertion process with benchmarking.
        
        Args:
            total_events: Total number of events to generate
            max_threads: Maximum number of concurrent threads
            time_range_hours: Range of hours for event timestamps (now spans 60 days of history)
            enable_benchmarking: Whether to track detailed benchmarks
            
        Returns:
            Dictionary containing benchmark metrics
        """
        num_batches = (total_events + self.batch_size - 1) // self.batch_size
        actual_events = num_batches * self.batch_size
        
        # Use 30 days (720 hours) for past month of data
        HISTORICAL_RANGE_HOURS = 720  # 30 days
        
        logger.info(f"Generating {actual_events} events with {max_threads} threads")
        logger.info(f"Spreading events across {HISTORICAL_RANGE_HOURS // 24} days of history")
        
        start_time = time.time()
        total_inserted = 0
        batch_times = []
        
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            # Submit all tasks
            futures = {}
            for batch_id in range(num_batches):
                # Distribute batches across 30 days of history
                time_offset = random.randint(0, HISTORICAL_RANGE_HOURS)
                batch_start = time.time()
                future = executor.submit(self.worker, batch_id, time_offset)
                futures[future] = (batch_id, batch_start)
            
            # Process completed tasks
            for future in as_completed(futures):
                batch_id, batch_start = futures[future]
                try:
                    inserted = future.result()
                    total_inserted += inserted
                    if enable_benchmarking:
                        batch_time = time.time() - batch_start
                        batch_times.append(batch_time)
                except Exception as e:
                    logger.error(f"Batch {batch_id} failed: {e}")
        
        elapsed_time = time.time() - start_time
        events_per_second = total_inserted / elapsed_time if elapsed_time > 0 else 0
        
        logger.info(f"{total_inserted} events in {elapsed_time:.2f}s ({events_per_second:.0f} events/sec)")
        
        # Prepare benchmark results
        benchmark_results = {
            "total_events_inserted": total_inserted,
            "total_time_seconds": round(elapsed_time, 2),
            "events_per_second": round(events_per_second, 2),
            "batch_size": self.batch_size,
            "num_batches": num_batches,
            "num_threads": max_threads
        }
        
        if enable_benchmarking and batch_times:
            benchmark_results["avg_batch_time"] = round(sum(batch_times) / len(batch_times), 3)
            benchmark_results["min_batch_time"] = round(min(batch_times), 3)
            benchmark_results["max_batch_time"] = round(max(batch_times), 3)
        
        return benchmark_results
    
    def generate_counter_event(self, time_offset_hours: int = 0) -> Tuple:
        """
        Generate a single random counter event with duration metrics.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Tuple representing a counter event for endpoint_counter_logger table
        """
        # Define timezones
        utc_tz = pytz.UTC
        local_tz = pytz.timezone('America/New_York')
        
        # Generate UTC timestamp within the specified offset
        base_time_utc = datetime.now(utc_tz) - timedelta(hours=time_offset_hours)
        random_seconds = random.uniform(-43200, 43200)  # +/- 12 hours variation
        event_time_utc = base_time_utc + timedelta(seconds=random_seconds)
        
        # Convert UTC to local time
        event_time_local = event_time_utc.astimezone(local_tz)
        
        # Remove timezone info for ClickHouse
        event_time_utc = event_time_utc.replace(tzinfo=None)
        event_time_local = event_time_local.replace(tzinfo=None)
        
        # Generate UUIDs
        import uuid
        event_id = str(uuid.uuid4())
        
        # Use predefined group UUIDs
        group_ids = [
            'a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d',
            'b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e',
            'c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f'
        ]
        group_id = random.choice(group_ids)
        endpoint_id = str(uuid.uuid4())
        
        # Generate realistic durations
        loggedInDuration = random.randint(300, 7200)  # 5 minutes to 2 hours
        micEngagedDuration = random.randint(30, 600)  # 30 seconds to 10 minutes  
        atEnabledDuration = random.randint(60, 1800)  # 1 minute to 30 minutes
        ncEnabledDuration = random.randint(60, 900)   # 1 minute to 15 minutes
        inboundNcDuration = random.randint(30, 300)   # 30 seconds to 5 minutes
        disabledDuration = random.randint(0, 300)     # 0 to 5 minutes
        atDisabledCount = random.randint(0, 5)
        ncDisabledCount = random.randint(0, 3)
        
        group_timezone = 'America/New_York'
        meta = '{"source": "generator"}'
        
        return (event_id, group_id, endpoint_id, loggedInDuration, micEngagedDuration,
                atEnabledDuration, ncEnabledDuration, inboundNcDuration, disabledDuration,
                atDisabledCount, ncDisabledCount, event_time_utc, event_time_local,
                group_timezone, meta)
    
    def generate_counter_batch(self, time_offset_hours: int = 0) -> List[Tuple]:
        """
        Generate a batch of random counter events.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            List of counter event tuples
        """
        return [self.generate_counter_event(time_offset_hours) for _ in range(self.batch_size)]
    
    def insert_counter_batch(self, batch_id: int, events: List[Tuple]) -> int:
        """
        Insert a batch of counter events into ClickHouse endpoint_counter_logger table.
        
        Args:
            batch_id: Identifier for this batch
            events: List of counter event tuples to insert
            
        Returns:
            Number of events inserted
        """
        try:
            return self.connection.insert_batch(
                'endpoint_counter_logger',
                events,
                columns=['id', 'group_id', 'endpoint_id', 'loggedInDuration', 'micEngagedDuration',
                        'atEnabledDuration', 'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration',
                        'atDisabledCount', 'ncDisabledCount', 'event_time', 'event_time_local',
                        'group_timezone', 'meta']
            )
        except Exception as e:
            logger.error(f"Error inserting counter batch: {e}")
            raise
    
    def counter_worker(self, batch_id: int, time_offset_hours: int = 0) -> int:
        """
        Worker function to generate and insert a batch of counter events.
        
        Args:
            batch_id: Identifier for this batch
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Number of events inserted
        """
        try:
            events = self.generate_counter_batch(time_offset_hours)
            return self.insert_counter_batch(batch_id, events)
        except Exception as e:
            logger.error(f"Counter worker error for batch {batch_id}: {e}")
            return 0
    
    def generate_counters(self,
                         total_events: int,
                         max_threads: int = 10,
                         time_range_hours: int = 720) -> dict:
        """
        Generate and insert counter events with duration metrics.
        
        Args:
            total_events: Total number of counter events to generate
            max_threads: Maximum number of concurrent threads
            time_range_hours: Range of hours for event timestamps (default 30 days)
            
        Returns:
            Dictionary containing benchmark metrics
        """
        num_batches = (total_events + self.batch_size - 1) // self.batch_size
        actual_events = num_batches * self.batch_size
        
        logger.info(f"Generating {actual_events} counter events with {max_threads} threads")
        logger.info(f"Spreading events across {time_range_hours // 24} days of history")
        
        start_time = time.time()
        total_inserted = 0
        
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            # Submit all tasks
            futures = {}
            for batch_id in range(num_batches):
                # Distribute batches across time range
                time_offset = random.randint(0, time_range_hours)
                future = executor.submit(self.counter_worker, batch_id, time_offset)
                futures[future] = batch_id
            
            # Process completed tasks
            completed = 0
            for future in as_completed(futures):
                batch_id = futures[future]
                try:
                    inserted = future.result()
                    total_inserted += inserted
                    completed += 1
                    if completed % 10 == 0:  # Log progress every 10 batches
                        logger.info(f"Progress: {completed}/{num_batches} batches completed")
                except Exception as e:
                    logger.error(f"Batch {batch_id} failed: {e}")
        
        elapsed_time = time.time() - start_time
        events_per_second = total_inserted / elapsed_time if elapsed_time > 0 else 0
        
        logger.info(f"✓ Inserted {total_inserted} counter events in {elapsed_time:.2f}s ({events_per_second:.0f} events/sec)")
        
        # Prepare benchmark results
        benchmark_results = {
            "event_type": "counter_events",
            "total_events_inserted": total_inserted,
            "total_time_seconds": round(elapsed_time, 2),
            "events_per_second": round(events_per_second, 2),
            "batch_size": self.batch_size,
            "num_batches": num_batches,
            "num_threads": max_threads
        }
        
        # Store benchmark in database
        try:
            import json
            benchmark_metadata = json.dumps({
                'event_type': 'counter_events',
                'batch_size': self.batch_size,
                'num_threads': max_threads,
                'time_range_hours': time_range_hours
            })
            
            self.connection.insert_batch(
                'benchmarks',
                [(
                    'insert',
                    f'Insert {total_inserted} counter events',
                    elapsed_time,
                    total_inserted,
                    events_per_second,
                    benchmark_metadata
                )],
                columns=['operation_type', 'operation_name', 'duration_seconds', 
                        'records_processed', 'records_per_second', 'metadata']
            )
            logger.info("✓ Counter events benchmark stored in database")
        except Exception as e:
            logger.warning(f"Could not store counter benchmark: {e}")
        
        return benchmark_results


def main():
    parser = argparse.ArgumentParser(
        description='Generate and insert random events into ClickHouse tables'
    )
    
    # Generation arguments
    parser.add_argument('--total-events', type=int, default=100000,
                       help='Total number of events to generate (default: 100000)')
    parser.add_argument('--batch-size', type=int, default=1000,
                       help='Number of events per batch (default: 1000)')
    parser.add_argument('--time-range-hours', type=int, default=24,
                       help='Range of hours for event timestamps (default: 24)')
    parser.add_argument('--counters', action='store_true',
                       help='Generate counter events instead of state events')
    parser.add_argument('--both', action='store_true',
                       help='Generate both state and counter events')
    parser.add_argument('--skip-visibility', action='store_true',
                       help='Skip data visibility latency measurements')
    
    args = parser.parse_args()
    
    # Use hardcoded connection from db_connection defaults
    connection = ClickHouseConnection()  # Uses all defaults from db_connection.py
    
    # Hardcoded max_threads
    MAX_THREADS = 10
    
    generator = EventGenerator(
        connection=connection,
        batch_size=args.batch_size
    )
    
    # Run generation with hardcoded threads
    try:
        # Always generate counter events first
        logger.info("\n" + "="*50)
        logger.info("GENERATING COUNTER EVENTS")
        logger.info("="*50)
        
        counter_results = generator.generate_counters(
            total_events=args.total_events,
            max_threads=MAX_THREADS,
            time_range_hours=args.time_range_hours if args.time_range_hours > 24 else 720  # Default 30 days for counters
        )
        
        # Log counter benchmark results
        logger.info("\n" + "="*50)
        logger.info("COUNTER EVENTS BENCHMARK RESULTS:")
        logger.info("="*50)
        for key, value in counter_results.items():
            logger.info(f"{key}: {value}")
        
        # Measure data visibility latency
        if not args.skip_visibility:
            logger.info("\n" + "="*50)
            logger.info("MEASURING DATA VISIBILITY LATENCY")
            logger.info("="*50)
            measure_visibility_after_insert(connection)
        
        if not args.counters:  # Generate state events unless --counters flag is used
            # Generate state events
            logger.info("\n" + "="*50)
            logger.info("GENERATING STATE EVENTS")
            logger.info("="*50)
            
            benchmark_results = generator.run(
                total_events=args.total_events,
                max_threads=MAX_THREADS,
                time_range_hours=args.time_range_hours,
                enable_benchmarking=True
            )
            
            # Log benchmark results
            logger.info("\n" + "="*50)
            logger.info("STATE EVENTS BENCHMARK RESULTS:")
            logger.info("="*50)
            for key, value in benchmark_results.items():
                logger.info(f"{key}: {value}")
            
            # Note: DAU/WAU/MAU aggregations are handled automatically by materialized views
            # (mv_dau, mv_wau, mv_mau) in the new schema
            logger.info("\n" + "="*50)
            logger.info("DAU/WAU/MAU aggregations will be populated automatically via materialized views")
            logger.info("="*50)
        
        
        # Save benchmark results to file (only for state events)
        if not args.counters and 'benchmark_results' in locals():
            import json
            with open('insertion_benchmark.json', 'w') as f:
                json.dump(benchmark_results, f, indent=2)
        
        # Store state events benchmark in database (only if state events were generated)
        if not args.counters and 'benchmark_results' in locals():
            try:
                import json
                benchmark_metadata = json.dumps({
                    'batch_size': benchmark_results['batch_size'],
                    'num_threads': benchmark_results['num_threads'],
                    'avg_batch_time': benchmark_results.get('avg_batch_time', 0),
                    'min_batch_time': benchmark_results.get('min_batch_time', 0),
                    'max_batch_time': benchmark_results.get('max_batch_time', 0)
                })
                
                connection.insert_batch(
                    'benchmarks',
                    [(
                        'insert',
                        f'Insert {benchmark_results["total_events_inserted"]} state events',
                        benchmark_results['total_time_seconds'],
                        benchmark_results['total_events_inserted'],
                        benchmark_results['events_per_second'],
                        benchmark_metadata
                    )],
                    columns=['operation_type', 'operation_name', 'duration_seconds', 
                            'records_processed', 'records_per_second', 'metadata']
                )
                logger.info("✓ State events benchmark stored in database")
            except Exception as e:
                logger.warning(f"Could not store benchmark in database: {e}")
        
        return 0
    except KeyboardInterrupt:
        return 1
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        return 1


if __name__ == '__main__':
    exit(main())