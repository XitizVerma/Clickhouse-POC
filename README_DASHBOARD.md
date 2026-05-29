# User Activity Metrics Dashboard

A Streamlit dashboard for visualizing Daily Active Users (DAU), Weekly Active Users (WAU), and Monthly Active Users (MAU) from ClickHouse.

## Features

- **Real-time Metrics**: Display DAU, WAU, and MAU metrics
- **Interactive Charts**: Line charts and bar charts for trend analysis
- **Data Tables**: View raw data in tabular format
- **Export Functionality**: Download data as CSV files
- **Multiple Views**:
  - Trends: Line charts showing activity over time
  - Comparisons: Stacked bar charts for state-wise analysis
  - Data Tables: Raw data with formatting
  - Summary: Statistical overview and pie charts

## Installation

1. Install required packages:
```bash
pip3 install -r requirements_streamlit.txt --break-system-packages
```

## Running the Dashboard

```bash
streamlit run frontend.py
```

The dashboard will open in your browser at `http://localhost:8501`

## Configuration

The sidebar allows you to configure:
- **Database Connection**: Host, port, database, user, password
- **Tenant ID**: Select which tenant's data to view
- **Refresh Button**: Manually refresh the data

Default connection settings:
- Host: 127.0.0.1
- Port: 9000 (ClickHouse native protocol)
- Database: INFORMATION_SCHEMA
- User: tabix_user
- Password: tabix_pass

## Dashboard Sections

### 1. Metrics Overview
Top section displays the latest values for:
- Daily Active Users (DAU)
- Weekly Active Users (WAU)
- Monthly Active Users (MAU)

### 2. Visualization Tabs

#### Trends Tab
- DAU trend line chart (last 30 days)
- WAU trend line chart (last 12 weeks)
- MAU trend line chart (last 12 months)

#### Comparisons Tab
- Stacked bar chart for DAU by state (last 7 days)
- Stacked bar chart for WAU by state (last 4 weeks)

#### Data Tables Tab
- Formatted tables for DAU, WAU, and MAU data
- Download buttons for CSV export

#### Summary Tab
- Statistical metrics (average, max)
- Pie chart showing state distribution

## Notes

- Data refreshes automatically every 60 seconds (cached)
- All charts are interactive (hover for details, zoom, pan)
- The dashboard assumes the aggregation tables (dau_agg, wau_agg, mau_agg) exist in ClickHouse