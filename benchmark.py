#!/usr/bin/env python3
"""
Benchmarking module for ClickHouse POC performance metrics.
Tracks insertion times, aggregation calculations, and query performance.
"""

import time
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Callable
from dataclasses import dataclass, asdict
from db_connection import ClickHouseConnection

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class BenchmarkResult:
    """Stores benchmark results for a single operation."""
    operation: str
    duration_ms: float
    records_processed: int
    records_per_second: float
    timestamp: str
    metadata: Dict[str, Any] = None
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization."""
        return asdict(self)


class BenchmarkManager:
    """Manages and tracks all benchmark operations."""
    
    def __init__(self):
        self.results: List[BenchmarkResult] = []
        self.connection = ClickHouseConnection()
    
    def measure_operation(self, operation_name: str, func: Callable, 
                         *args, records_count: int = 0, **kwargs) -> Any:
        """
        Measure the execution time of an operation.
        
        Args:
            operation_name: Name of the operation being benchmarked
            func: Function to benchmark
            args: Arguments for the function
            records_count: Number of records processed
            kwargs: Keyword arguments for the function
            
        Returns:
            The result of the function call
        """
        start_time = time.perf_counter()
        
        try:
            result = func(*args, **kwargs)
            
            end_time = time.perf_counter()
            duration_ms = (end_time - start_time) * 1000
            
            records_per_second = (records_count / (duration_ms / 1000)) if duration_ms > 0 else 0
            
            benchmark_result = BenchmarkResult(
                operation=operation_name,
                duration_ms=round(duration_ms, 2),
                records_processed=records_count,
                records_per_second=round(records_per_second, 2),
                timestamp=datetime.now().isoformat(),
                metadata=kwargs.get('metadata', {})
            )
            
            self.results.append(benchmark_result)
            logger.info(f"Benchmark: {operation_name} - {duration_ms:.2f}ms - {records_per_second:.0f} records/sec")
            
            return result
            
        except Exception as e:
            logger.error(f"Benchmark failed for {operation_name}: {e}")
            raise
    
    def benchmark_insert_batch(self, batch_size: int = 1000) -> BenchmarkResult:
        """Benchmark batch insertion performance."""
        from generate_events import EventGenerator
        
        generator = EventGenerator(batch_size=batch_size)
        events = generator.generate_batch()
        
        def insert_operation():
            return self.connection.insert_batch(
                'state_events',
                events,
                columns=['event_time', 'local_event_time', 'group_id', 'entity_id', 'state']
            )
        
        self.measure_operation(
            f"Insert Batch ({batch_size} records)",
            insert_operation,
            records_count=batch_size,
            metadata={'batch_size': batch_size}
        )
        
        return self.results[-1]
    
    def benchmark_dau_query(self, group_id: int = 1) -> BenchmarkResult:
        """Benchmark DAU query performance."""
        query = f"""
        SELECT 
            event_date,
            state,
            dau
        FROM dau_agg
        WHERE group_id = {group_id}
        ORDER BY event_date DESC
        LIMIT 30
        """
        
        def query_operation():
            return self.connection.execute_query(query)
        
        result = self.measure_operation(
            "DAU Query (30 days)",
            query_operation,
            metadata={'group_id': group_id, 'days': 30}
        )
        
        return self.results[-1]
    
    def benchmark_wau_query(self, group_id: int = 1) -> BenchmarkResult:
        """Benchmark WAU query performance."""
        query = f"""
        SELECT 
            week_start,
            state,
            wau
        FROM wau_agg
        WHERE group_id = {group_id}
        ORDER BY week_start DESC
        LIMIT 12
        """
        
        def query_operation():
            return self.connection.execute_query(query)
        
        self.measure_operation(
            "WAU Query (12 weeks)",
            query_operation,
            metadata={'group_id': group_id, 'weeks': 12}
        )
        
        return self.results[-1]
    
    def benchmark_mau_query(self, group_id: int = 1) -> BenchmarkResult:
        """Benchmark MAU query performance."""
        query = f"""
        SELECT 
            month_start,
            state,
            mau
        FROM mau_agg
        WHERE group_id = {group_id}
        ORDER BY month_start DESC
        LIMIT 12
        """
        
        def query_operation():
            return self.connection.execute_query(query)
        
        self.measure_operation(
            "MAU Query (12 months)",
            query_operation,
            metadata={'group_id': group_id, 'months': 12}
        )
        
        return self.results[-1]
    
    def benchmark_dau_aggregation(self, group_id: int = None) -> BenchmarkResult:
        """Benchmark DAU aggregation calculation performance."""
        # Query to calculate DAU directly from state_events
        if group_id:
            where_clause = f"WHERE group_id = {group_id} AND"
        else:
            where_clause = "WHERE"
            
        query = f"""
        SELECT
            group_id,
            state,
            toDate(event_time) AS event_date,
            uniqExact(entity_id) AS dau
        FROM state_events
        {where_clause} event_date >= today() - INTERVAL 30 DAY
        GROUP BY group_id, state, event_date
        """
        
        def aggregation_operation():
            return self.connection.execute_query(query)
        
        result = self.measure_operation(
            "DAU Aggregation Calculation",
            aggregation_operation,
            metadata={'group_id': group_id if group_id else 'all', 'days': 30}
        )
        
        # Get record count from result
        try:
            query_result = self.connection.execute_query(query)
            self.results[-1].records_processed = len(query_result)
        except:
            pass
            
        return self.results[-1]
    
    def benchmark_wau_aggregation(self, group_id: int = None) -> BenchmarkResult:
        """Benchmark WAU aggregation calculation performance."""
        if group_id:
            where_clause = f"WHERE group_id = {group_id} AND"
        else:
            where_clause = "WHERE"
            
        query = f"""
        SELECT
            group_id,
            state,
            toStartOfWeek(event_time, 1) AS week_start,
            uniqExact(entity_id) AS wau
        FROM state_events
        {where_clause} event_time >= today() - INTERVAL 12 WEEK
        GROUP BY group_id, state, week_start
        """
        
        def aggregation_operation():
            return self.connection.execute_query(query)
        
        result = self.measure_operation(
            "WAU Aggregation Calculation",
            aggregation_operation,
            metadata={'group_id': group_id if group_id else 'all', 'weeks': 12}
        )
        
        # Get record count from result
        try:
            query_result = self.connection.execute_query(query)
            self.results[-1].records_processed = len(query_result)
        except:
            pass
            
        return self.results[-1]
    
    def benchmark_mau_aggregation(self, group_id: int = None) -> BenchmarkResult:
        """Benchmark MAU aggregation calculation performance."""
        if group_id:
            where_clause = f"WHERE group_id = {group_id} AND"
        else:
            where_clause = "WHERE"
            
        query = f"""
        SELECT
            group_id,
            state,
            toStartOfMonth(event_time) AS month_start,
            uniqExact(entity_id) AS mau
        FROM state_events
        {where_clause} event_time >= today() - INTERVAL 12 MONTH
        GROUP BY group_id, state, month_start
        """
        
        def aggregation_operation():
            return self.connection.execute_query(query)
        
        result = self.measure_operation(
            "MAU Aggregation Calculation",
            aggregation_operation,
            metadata={'group_id': group_id if group_id else 'all', 'months': 12}
        )
        
        # Get record count from result
        try:
            query_result = self.connection.execute_query(query)
            self.results[-1].records_processed = len(query_result)
        except:
            pass
            
        return self.results[-1]
    
    def benchmark_aggregation_update_time(self) -> Dict[str, BenchmarkResult]:
        """
        Benchmark the time to populate aggregation tables using the Python script approach.
        Note: Since we no longer use materialized views, this measures the script execution time.
        """
        results = {}
        
        # Benchmark DAU aggregation population
        logger.info("Note: DAU, WAU, MAU aggregations are now populated via populateDAUWAUMAU.py script")
        logger.info("Measuring aggregation query performance instead of materialized view updates...")
        
        # Measure DAU aggregation performance
        results['dau'] = self.benchmark_dau_aggregation()
        
        # Measure WAU aggregation performance  
        results['wau'] = self.benchmark_wau_aggregation()
        
        # Measure MAU aggregation performance
        results['mau'] = self.benchmark_mau_aggregation()
        
        return results
    
    def benchmark_state_distribution_query(self) -> BenchmarkResult:
        """Benchmark state distribution query performance."""
        query = """
        SELECT 
            state,
            count(DISTINCT entity_id) as unique_users
        FROM state_latest
        GROUP BY state
        ORDER BY unique_users DESC
        """
        
        def query_operation():
            return self.connection.execute_query(query)
        
        self.measure_operation(
            "State Distribution Query",
            query_operation,
            metadata={'query_type': 'state_distribution'}
        )
        
        return self.results[-1]
    
    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of all benchmark results."""
        if not self.results:
            return {"message": "No benchmark results available"}
        
        summary = {
            "total_operations": len(self.results),
            "timestamp": datetime.now().isoformat(),
            "operations": {}
        }
        
        # Group results by operation type
        for result in self.results:
            op_type = result.operation.split('(')[0].strip()
            if op_type not in summary["operations"]:
                summary["operations"][op_type] = []
            summary["operations"][op_type].append(result.to_dict())
        
        # Calculate averages for each operation type
        summary["averages"] = {}
        for op_type, results in summary["operations"].items():
            avg_duration = sum(r["duration_ms"] for r in results) / len(results)
            avg_throughput = sum(r["records_per_second"] for r in results if r["records_per_second"] > 0) / len([r for r in results if r["records_per_second"] > 0]) if any(r["records_per_second"] > 0 for r in results) else 0
            
            summary["averages"][op_type] = {
                "avg_duration_ms": round(avg_duration, 2),
                "avg_throughput": round(avg_throughput, 2),
                "count": len(results)
            }
        
        return summary
    
    def save_results(self, filepath: str = "benchmark_results.json"):
        """Save benchmark results to a JSON file."""
        with open(filepath, 'w') as f:
            json.dump(self.get_summary(), f, indent=2)
        logger.info(f"Benchmark results saved to {filepath}")
    
    def clear_results(self):
        """Clear all stored benchmark results."""
        self.results = []


def run_full_benchmark():
    """Run a complete benchmark suite."""
    logger.info("Starting full benchmark suite...")
    
    benchmark = BenchmarkManager()
    
    # 1. Benchmark insertions with different batch sizes
    logger.info("\n=== Testing Insertion Performance ===")
    for batch_size in [100, 500, 1000, 5000]:
        benchmark.benchmark_insert_batch(batch_size)
    
    # 2. Benchmark aggregation calculation performance
    logger.info("\n=== Testing Aggregation Calculation Performance ===")
    benchmark.benchmark_dau_aggregation()
    benchmark.benchmark_wau_aggregation()
    benchmark.benchmark_mau_aggregation()
    benchmark.benchmark_aggregation_update_time()
    
    # 3. Benchmark query performance
    logger.info("\n=== Testing Query Performance ===")
    benchmark.benchmark_dau_query()
    benchmark.benchmark_wau_query()
    benchmark.benchmark_mau_query()
    benchmark.benchmark_state_distribution_query()
    
    # 4. Get and display summary
    summary = benchmark.get_summary()
    
    logger.info("\n=== Benchmark Summary ===")
    logger.info(json.dumps(summary, indent=2))
    
    # 5. Save results
    benchmark.save_results()
    
    return benchmark


if __name__ == "__main__":
    benchmark = run_full_benchmark()