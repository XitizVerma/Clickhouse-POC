# ClickHouse Environment Configuration

This project supports multiple ClickHouse environments: **local** (Docker) and **dev** (Azure Cloud).

## Quick Start

1. The environment is controlled by the `.env` file
2. To switch environments, edit `.env` and change `CLICKHOUSE_ENV` value:
   - `CLICKHOUSE_ENV=local` - Use local Docker instance
   - `CLICKHOUSE_ENV=dev` - Use Azure dev instance

## Configuration Methods

### Method 1: Using .env file (Recommended)

Edit the `.env` file:
```bash
# Switch to dev environment
CLICKHOUSE_ENV=dev

# Switch to local environment  
CLICKHOUSE_ENV=local
```

### Method 2: Environment Variable

Set temporarily for current session:
```bash
export CLICKHOUSE_ENV=dev
python3 generate_events.py
```

### Method 3: In Python Code

```python
import os
from db_connection import ClickHouseConnection

# Set environment variable programmatically if needed
os.environ['CLICKHOUSE_ENV'] = 'dev'   # For dev
conn = ClickHouseConnection()

os.environ['CLICKHOUSE_ENV'] = 'local'  # For local
conn = ClickHouseConnection()

# The environment is automatically loaded from .env file
conn = ClickHouseConnection()  # Uses CLICKHOUSE_ENV from .env
```

## Environment Details

### Local Environment
- **Host**: 127.0.0.1
- **Port**: 9000
- **Database**: INFORMATION_SCHEMA
- **User**: tabix_user
- **Connection**: Direct TCP

### Dev Environment
- **Host**: jgjcv2a3jt.eastus2.azure.clickhouse.cloud
- **Port**: 8443
- **Database**: reporting_dev
- **User**: v3_dev_user
- **Connection**: HTTPS with SSL

## Testing Connection

Test current environment:
```bash
python3 test_environment.py
```

Test specific environment:
```bash
python3 test_environment.py local
python3 test_environment.py dev
```

## Files

- `.env` - Current environment configuration (not in git)
- `.env.example` - Template for .env file
- `db_connection.py` - Database connection module with environment support
- `test_environment.py` - Command-line tool to test connections

## Security Note

The `.env` file contains sensitive information and should not be committed to version control. Make sure it's in your `.gitignore` file.