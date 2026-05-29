#!/usr/bin/env python3
"""
Script to generate and insert random events into the new ClickHouse schema tables.
Works with endpoint_state_logger and endpoint_counter_logger tables.
"""

import argparse
import logging
import random
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta
from typing import List, Tuple
import pytz

from db_connection import ClickHouseConnection

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(message)s'
)
logger = logging.getLogger(__name__)

# State keys and values for the new schema
STATE_KEYS = ['logged_in', 'mic_engaged', 'at_status', 'nc_status', 'inbound_nc_status']
STATE_VALUES = {
    'logged_in': ['true', 'false'],
    'mic_engaged': ['true', 'false'],
    'at_status': ['enabled', 'disabled'],
    'nc_status': ['enabled', 'disabled'],
    'inbound_nc_status': ['enabled', 'disabled']
}

# Timezones for groups
TIMEZONES = ['America/New_York', 'Europe/London', 'Asia/Tokyo', 'Australia/Sydney', 'America/Los_Angeles']

class EventGenerator:
    """Generates random events for the new schema."""
    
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
        
        # Generate stable group and endpoint IDs
        self.groups = []
        self.endpoints = []
        self._generate_entities()
    
    def _generate_entities(self):
        """Generate groups and endpoints that will be reused across events."""
        # Generate 10 groups
        for i in range(10):
            group_id = uuid.uuid4()
            timezone = random.choice(TIMEZONES)
            self.groups.append({
                'id': group_id,
                'timezone': timezone
            })
            
            # Generate 100-500 endpoints per group
            num_endpoints = random.randint(100, 500)
            for j in range(num_endpoints):
                self.endpoints.append({
                    'id': uuid.uuid4(),
                    'group_id': group_id,
                    'timezone': timezone
                })
        
        logger.info(f"Generated {len(self.groups)} groups with {len(self.endpoints)} total endpoints")
    
    def generate_state_event(self, time_offset_hours: int = 0) -> Tuple:
        """
        Generate a single state event for endpoint_state_logger.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Tuple representing a state event
        """
        # Pick a random endpoint
        endpoint = random.choice(self.endpoints)
        
        # Generate timestamp
        base_time = datetime.now() - timedelta(hours=time_offset_hours)
        random_seconds = random.uniform(-43200, 43200)  # +/- 12 hours variation
        event_time = base_time + timedelta(seconds=random_seconds)
        
        # For simplicity, use same time for local (would normally convert to group timezone)
        local_event_time = event_time
        
        # Pick a random state
        state_key = random.choice(STATE_KEYS)
        state_value = random.choice(STATE_VALUES[state_key])
        
        # Generate metadata
        meta = '{"source": "test_generator", "version": 1}'
        
        return (
            uuid.uuid4(),  # id
            endpoint['group_id'],
            endpoint['id'],
            state_key,
            state_value,
            event_time,
            local_event_time,
            endpoint['timezone'],
            meta
        )
    
    def generate_state_batch(self, time_offset_hours: int = 0) -> List[Tuple]:
        """Generate a batch of state events."""
        return [self.generate_state_event(time_offset_hours) for _ in range(self.batch_size)]
    
    def insert_state_batch(self, batch_id: int, events: List[Tuple]) -> int:
        """Insert a batch of state events into endpoint_state_logger."""
        try:
            return self.connection.insert_batch(
                'endpoint_state_logger',
                events,
                columns=['id', 'group_id', 'endpoint_id', 'state_key', 'state_value',
                        'event_time', 'local_event_time', 'group_timezone', 'meta']
            )
        except Exception as e:
            logger.error(f"Error inserting state batch: {e}")
            raise
    
    def state_worker(self, batch_id: int, time_offset_hours: int = 0) -> int:
        """Worker function for state event generation."""
        try:
            events = self.generate_state_batch(time_offset_hours)
            return self.insert_state_batch(batch_id, events)
        except Exception as e:
            logger.error(f"State worker error for batch {batch_id}: {e}")
            return 0
    
    def generate_counter_event(self, time_offset_hours: int = 0) -> Tuple:
        """
        Generate a single counter event for endpoint_counter_logger.
        
        Args:
            time_offset_hours: Hours to subtract from current time
            
        Returns:
            Tuple representing a counter event
        """
        # Pick a random endpoint
        endpoint = random.choice(self.endpoints)
        
        # Generate timestamp (typically end of day for daily counters)
        base_time = datetime.now() - timedelta(hours=time_offset_hours)
        event_time = base_time.replace(hour=23, minute=59, second=59, microsecond=0)
        local_event_time = event_time
        
        # Generate realistic durations (in seconds)
        logged_in_duration = random.randint(0, 86400)  # 0-24 hours
        mic_engaged_duration = random.randint(0, min(logged_in_duration, 3600))  # 0-1 hour, max of logged in
        at_enabled_duration = random.randint(0, 86400)  # 0-24 hours
        nc_enabled_duration = random.randint(0, 86400)  # 0-24 hours
        inbound_nc_duration = random.randint(0, min(nc_enabled_duration, 43200))  # 0-12 hours
        disabled_duration = 86400 - logged_in_duration  # Complement of logged in time
        
        # Generate counts
        at_disabled_count = random.randint(0, 10)
        nc_disabled_count = random.randint(0, 10)
        
        # Generate metadata
        meta = '{"source": "test_generator", "day_summary": true}'
        
        return (
            uuid.uuid4(),  # id
            endpoint['group_id'],
            endpoint['id'],
            logged_in_duration,
            mic_engaged_duration,
            at_enabled_duration,
            nc_enabled_duration,
            inbound_nc_duration,
            disabled_duration,
            at_disabled_count,
            nc_disabled_count,
            event_time,
            local_event_time,
            endpoint['timezone'],
            meta
        )
    
    def generate_counter_batch(self, time_offset_hours: int = 0) -> List[Tuple]:
        """Generate a batch of counter events."""
        return [self.generate_counter_event(time_offset_hours) for _ in range(self.batch_size)]
    
    def insert_counter_batch(self, batch_id: int, events: List[Tuple]) -> int:
        """Insert a batch of counter events into endpoint_counter_logger."""
        try:
            return self.connection.insert_batch(
                'endpoint_counter_logger',
                events,
                columns=['id', 'group_id', 'endpoint_id', 'loggedInDuration', 'micEngagedDuration',
                        'atEnabledDuration', 'ncEnabledDuration', 'inboundNcDuration', 
                        'disabledDuration', 'atDisabledCount', 'ncDisabledCount',
                        'event_time', 'event_time_local', 'group_timezone', 'meta']
            )
        except Exception as e:
            logger.error(f"Error inserting counter batch: {e}")
            raise
    
    def counter_worker(self, batch_id: int, time_offset_hours: int = 0) -> int:
        """Worker function for counter event generation."""
        try:
            events = self.generate_counter_batch(time_offset_hours)
            return self.insert_counter_batch(batch_id, events)
        except Exception as e:
            logger.error(f"Counter worker error for batch {batch_id}: {e}")
            return 0
    
    def generate_state_events(self,
                             total_events: int,
                             max_threads: int = 10,
                             time_range_hours: int = 720) -> dict:
        """
        Generate and insert state events.
        
        Args:
            total_events: Total number of state events to generate
            max_threads: Maximum number of concurrent threads
            time_range_hours: Range of hours for event timestamps (default 30 days)
            
        Returns:
            Dictionary containing benchmark metrics
        """
        num_batches = (total_events + self.batch_size - 1) // self.batch_size
        actual_events = num_batches * self.batch_size
        
        logger.info(f"Generating {actual_events} state events with {max_threads} threads")
        logger.info(f"Spreading events across {time_range_hours // 24} days of history")
        
        start_time = time.time()
        total_inserted = 0
        
        with ThreadPoolExecutor(max_workers=max_threads) as executor:
            # Submit all tasks
            futures = {}
            for batch_id in range(num_batches):
                # Distribute batches across time range
                time_offset = random.randint(0, time_range_hours)
                future = executor.submit(self.state_worker, batch_id, time_offset)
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
        
        logger.info(f"✓ Inserted {total_inserted} state events in {elapsed_time:.2f}s ({events_per_second:.0f} events/sec)")
        
        return {
            "event_type": "state_events",
            "total_events_inserted": total_inserted,
            "total_time_seconds": round(elapsed_time, 2),
            "events_per_second": round(events_per_second, 2),
            "batch_size": self.batch_size,
            "num_batches": num_batches,
            "num_threads": max_threads
        }
    
    def generate_counter_events(self,
                               total_events: int,
                               max_threads: int = 10,
                               time_range_hours: int = 720) -> dict:
        """
        Generate and insert counter events.
        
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
                # For counters, generate one batch per day
                time_offset = (batch_id % (time_range_hours // 24)) * 24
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
        
        return {
            "event_type": "counter_events",
            "total_events_inserted": total_inserted,
            "total_time_seconds": round(elapsed_time, 2),
            "events_per_second": round(events_per_second, 2),
            "batch_size": self.batch_size,
            "num_batches": num_batches,
            "num_threads": max_threads
        }


def main():
    parser = argparse.ArgumentParser(
        description='Generate and insert random events into new ClickHouse schema tables'
    )
    
    # Generation arguments
    parser.add_argument('--total-events', type=int, default=100000,
                       help='Total number of events to generate (default: 100000)')
    parser.add_argument('--batch-size', type=int, default=1000,
                       help='Number of events per batch (default: 1000)')
    parser.add_argument('--time-range-hours', type=int, default=720,
                       help='Range of hours for event timestamps (default: 720 = 30 days)')
    parser.add_argument('--type', choices=['state', 'counter', 'both'], default='both',
                       help='Type of events to generate (default: both)')
    parser.add_argument('--threads', type=int, default=10,
                       help='Number of threads to use (default: 10)')
    
    args = parser.parse_args()
    
    # Use connection from db_connection
    connection = ClickHouseConnection()
    
    generator = EventGenerator(
        connection=connection,
        batch_size=args.batch_size
    )
    
    try:
        results = {}
        
        # Generate state events
        if args.type in ['state', 'both']:
            logger.info("\n" + "="*50)
            logger.info("GENERATING STATE EVENTS")
            logger.info("="*50)
            
            state_results = generator.generate_state_events(
                total_events=args.total_events,
                max_threads=args.threads,
                time_range_hours=args.time_range_hours
            )
            results['state_events'] = state_results
            
            logger.info("\n" + "="*50)
            logger.info("STATE EVENTS BENCHMARK RESULTS:")
            logger.info("="*50)
            for key, value in state_results.items():
                logger.info(f"{key}: {value}")
        
        # Generate counter events
        if args.type in ['counter', 'both']:
            logger.info("\n" + "="*50)
            logger.info("GENERATING COUNTER EVENTS")
            logger.info("="*50)
            
            counter_results = generator.generate_counter_events(
                total_events=args.total_events if args.type == 'counter' 
                          else len(generator.endpoints) * (args.time_range_hours // 24),
                max_threads=args.threads,
                time_range_hours=args.time_range_hours
            )
            results['counter_events'] = counter_results
            
            logger.info("\n" + "="*50)
            logger.info("COUNTER EVENTS BENCHMARK RESULTS:")
            logger.info("="*50)
            for key, value in counter_results.items():
                logger.info(f"{key}: {value}")
        
        # Save results to file
        if results:
            import json
            with open('new_schema_benchmark.json', 'w') as f:
                json.dump(results, f, indent=2)
            logger.info(f"\n✓ Benchmark results saved to new_schema_benchmark.json")
        
        return 0
    except KeyboardInterrupt:
        logger.info("\nGeneration interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Generation failed: {e}")
        return 1


if __name__ == '__main__':
    exit(main())