# ClickHouse Migration Runner

A Python script to execute database migrations from SQL files to ClickHouse.

## Features

- **Automated Migration Execution**: Runs all SQL statements from migration.sql
- **Smart Statement Parsing**: Handles multi-line SQL statements and comments
- **Error Handling**: Continues or stops on errors with user interaction
- **Dry Run Mode**: Preview what will be executed without making changes
- **Connection Testing**: Verify database connection before running migrations
- **Progress Tracking**: Shows execution progress and summary
- **Detailed Logging**: Clear feedback on what's being executed

## Usage

### Basic Migration
Run all migrations from migration.sql:
```bash
python3 migration_runner.py
```

### Custom Database Connection
```bash
python3 migration_runner.py \
  --host 127.0.0.1 \
  --port 9000 \
  --database INFORMATION_SCHEMA \
  --user tabix_user \
  --password tabix_pass
```

### Dry Run Mode
Preview what will be executed without making changes:
```bash
python3 migration_runner.py --dry-run
```

### Test Connection Only
```bash
python3 migration_runner.py --test
```

### Use Different Migration File
```bash
python3 migration_runner.py --file custom_migration.sql
```

## Command Line Arguments

- `--host`: ClickHouse host (default: 127.0.0.1)
- `--port`: ClickHouse port (default: 9000)
- `--database`: Database name (default: INFORMATION_SCHEMA)
- `--user`: Database user (default: tabix_user)
- `--password`: Database password (default: tabix_pass)
- `--file`: Path to migration SQL file (default: migration.sql)
- `--dry-run`: Show what would be executed without running
- `--test`: Only test database connection

## What It Does

The migration runner will:

1. **Parse migration.sql** to extract individual SQL statements
2. **Execute statements in order**:
   - DROP existing tables/views
   - CREATE new tables
   - CREATE materialized views
   - INSERT initial data (if any)
3. **Handle errors gracefully**:
   - Shows which statement failed
   - Asks whether to continue with remaining migrations
4. **Provide summary**:
   - Total statements executed
   - Success/failure count
   - List of failed statements (if any)

## Migration File Structure

The migration.sql file contains:

1. **Cleanup Section**: DROP statements to remove existing objects
   ```sql
   DROP TABLE IF EXISTS state_events SYNC;
   DROP VIEW IF EXISTS mv_state_latest SYNC;
   ```

2. **Table Creation**: Define new tables
   ```sql
   CREATE TABLE state_events (...);
   CREATE TABLE dau_agg (...);
   ```

3. **Materialized Views**: Create views for real-time aggregation (Note: DAU, WAU, MAU views are not created as these are populated via populateDAUWAUMAU.py)
   ```sql
   CREATE MATERIALIZED VIEW mv_state_latest ...;
   CREATE MATERIALIZED VIEW mv_counter_hourly ...;
   ```

## Error Handling

If a statement fails:
- The error is logged with details
- You're prompted whether to continue
- Failed statements are listed in the summary
- Exit code indicates success (0) or failure (1)

## Examples

### Full Migration with Default Settings
```bash
python3 migration_runner.py
```
Output:
```
2025-09-08 15:00:00 - INFO - Starting migration from migration.sql
2025-09-08 15:00:00 - INFO - Found 15 SQL statements to execute
2025-09-08 15:00:00 - INFO - Dropping object...
2025-09-08 15:00:00 - INFO - ✓ Successfully executed: state_events
...
2025-09-08 15:00:05 - INFO - MIGRATION SUMMARY
2025-09-08 15:00:05 - INFO - Total statements: 15
2025-09-08 15:00:05 - INFO - ✓ Successful: 15
2025-09-08 15:00:05 - INFO - ✗ Failed: 0
```

### Dry Run to Preview
```bash
python3 migration_runner.py --dry-run
```
Output:
```
2025-09-08 15:00:00 - INFO - DRY RUN: Starting migration from migration.sql
2025-09-08 15:00:00 - INFO - Found 15 SQL statements to execute
2025-09-08 15:00:00 - INFO - DRY RUN MODE - Showing statements that would be executed:
1. state_events: DROP TABLE IF EXISTS state_events SYNC
2. state_events: CREATE TABLE state_events (...)
...
```

## Integration with Other Tools

The migration runner uses the centralized `db_connection.py` module, ensuring consistency with:
- `generate_events.py` - Event data generator
- `frontend.py` - Dashboard application

## Notes

- The `SYNC` keyword in DROP statements ensures the operation completes before proceeding
- Comments in SQL files (lines starting with `--`) are automatically handled
- Multi-line SQL statements are supported
- The script will create all necessary tables and views for the ClickHouse POC project