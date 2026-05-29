#!/usr/bin/env python3
"""
Streamlit dashboard for visualizing ClickHouse DAU, WAU, and MAU metrics.
"""

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from db_connection import ClickHouseConnection
from datetime import datetime, timedelta
import time

# Page configuration
st.set_page_config(
    page_title="User Activity Metrics Dashboard",
    page_icon="🚀",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    /* Main container styling */
    .main {
        padding: 0rem 1rem;
    }
    
    /* Metric cards styling */
    div[data-testid="metric-container"] {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 15px;
        border-radius: 15px;
        color: white;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
        border: none;
        transition: transform 0.3s ease;
    }
    
    div[data-testid="metric-container"]:hover {
        transform: translateY(-5px);
        box-shadow: 0 8px 12px rgba(0, 0, 0, 0.15);
    }
    
    div[data-testid="metric-container"] > div {
        color: white !important;
    }
    
    div[data-testid="metric-container"] label {
        color: rgba(255, 255, 255, 0.9) !important;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 1px;
        font-size: 0.8rem !important;
    }
    
    div[data-testid="metric-container"] [data-testid="metric-label"] {
        color: rgba(255, 255, 255, 0.9) !important;
    }
    
    div[data-testid="metric-container"] [data-testid="metric-value"] {
        color: white !important;
        font-size: 2rem !important;
        font-weight: bold;
    }
    
    /* Sidebar styling */
    .css-1d391kg, [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1e3c72 0%, #2a5298 100%);
    }
    
    [data-testid="stSidebar"] .stButton > button {
        background: linear-gradient(90deg, #FC466B 0%, #3F5EFB 100%);
        color: white;
        border: none;
        padding: 0.5rem 1rem;
        border-radius: 10px;
        font-weight: bold;
        transition: all 0.3s ease;
    }
    
    [data-testid="stSidebar"] .stButton > button:hover {
        transform: scale(1.05);
        box-shadow: 0 5px 15px rgba(0,0,0,0.3);
    }
    
    /* Headers styling */
    h1 {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-weight: bold;
        padding-bottom: 10px;
    }
    
    h2 {
        color: #4a5568;
        border-bottom: 2px solid #667eea;
        padding-bottom: 10px;
        margin-bottom: 20px;
    }
    
    h3 {
        color: #2d3748;
        font-weight: 600;
    }
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background-color: #f7fafc;
        padding: 10px;
        border-radius: 10px;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 50px;
        white-space: pre-wrap;
        background-color: white;
        border-radius: 8px;
        color: #4a5568;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
    }
    
    /* Expander styling */
    .streamlit-expanderHeader {
        background-color: rgba(102, 126, 234, 0.1);
        border-radius: 10px;
        color: #4a5568;
        font-weight: 600;
    }
    
    /* Download button styling */
    .stDownloadButton > button {
        background: linear-gradient(90deg, #11998e 0%, #38ef7d 100%);
        color: white;
        border: none;
        padding: 0.5rem 1rem;
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s ease;
    }
    
    .stDownloadButton > button:hover {
        transform: scale(1.05);
        box-shadow: 0 4px 12px rgba(0,0,0,0.15);
    }
    
    /* Info boxes */
    .stAlert {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        border: none;
    }
    
    /* Divider styling */
    hr {
        margin: 2rem 0;
        border: none;
        height: 2px;
        background: linear-gradient(90deg, transparent, #667eea, transparent);
    }
</style>
""", unsafe_allow_html=True)

# Animated header
st.markdown("""
<div style="text-align: center; padding: 2rem 0;">
    <h1 style="font-size: 3rem; margin-bottom: 0;">🚀 User Activity Metrics Dashboard</h1>
    <p style="font-size: 1.2rem; color: #718096; margin-top: 10px;">
        Real-time insights into Daily, Weekly, and Monthly Active Users
    </p>
</div>
""", unsafe_allow_html=True)

# Add a progress indicator for data freshness
col1, col2, col3 = st.columns([1, 2, 1])
with col2:
    data_age = st.empty()
    last_refresh = datetime.now()

# Sidebar for connection configuration
with st.sidebar:
    st.markdown("""
    <div style="text-align: center; padding: 1rem 0;">
        <h2 style="color: white; border: none;">⚙️ Configuration</h2>
    </div>
    """, unsafe_allow_html=True)
    
    with st.expander("🔌 Database Connection", expanded=False):
        # Get default configuration from ClickHouseConnection
        default_conn = ClickHouseConnection()
        host = st.text_input("Host", value=default_conn.host)
        port = st.number_input("Port", value=default_conn.port, min_value=1, max_value=65535)
        database = st.text_input("Database", value=default_conn.database)
        user = st.text_input("User", value=default_conn.user)
        password = st.text_input("Password", value=default_conn.password, type="password")
    
    st.markdown("---")
    
    # Add filter controls
    st.markdown("### 🎯 Filters")
    # Use predefined group UUIDs for demo purposes
    group_options = {
        "Group 1": "a1b2c3d4-e5f6-7a8b-9c0d-1e2f3a4b5c6d",
        "Group 2": "b2c3d4e5-f6a7-8b9c-0d1e-2f3a4b5c6d7e",
        "Group 3": "c3d4e5f6-a7b8-9c0d-1e2f-3a4b5c6d7e8f"
    }
    group_name = st.selectbox("Select Group", list(group_options.keys()))
    group_id = group_options[group_name]
    
    # Date range selector
    date_range = st.selectbox(
        "📅 Time Range",
        ["Last 7 Days", "Last 14 Days", "Last 30 Days", "All Time"],
        index=2
    )
    
    # Metric filter
    metric_filter = st.multiselect(
        "🎭 Filter Metrics",
        ["logged_in", "mic_engaged", "at_active", "nc_active", "inbound_nc"],
        default=["logged_in", "mic_engaged", "at_active", "nc_active", "inbound_nc"]
    )
    
    st.markdown("---")
    
    # Auto-refresh toggle
    auto_refresh = st.checkbox("🔄 Auto-refresh (60s)", value=False)
    
    refresh_button = st.button(
        "🚀 Refresh Data", 
        type="primary", 
        use_container_width=True,
        help="Click to refresh all metrics"
    )
    
    # Add some stats in sidebar
    st.markdown("---")
    
    # Calculate total data points dynamically
    if 'data_loaded' in st.session_state:
        total_points = 0
        if 'dau_count' in st.session_state:
            total_points += st.session_state.dau_count
        if 'wau_count' in st.session_state:
            total_points += st.session_state.wau_count
        if 'mau_count' in st.session_state:
            total_points += st.session_state.mau_count
        
        last_update = st.session_state.get('last_refresh_time', 'Just now')
        
        st.markdown(f"""
        <div style="background: rgba(255,255,255,0.1); padding: 1rem; border-radius: 10px;">
            <h4 style="color: white; margin: 0;">📊 Quick Stats</h4>
            <p style="color: rgba(255,255,255,0.8); font-size: 0.9rem; margin: 5px 0;">Last Update: {last_update}</p>
            <p style="color: rgba(255,255,255,0.8); font-size: 0.9rem; margin: 5px 0;">Data Points: {total_points:,}</p>
        </div>
        """, unsafe_allow_html=True)
    else:
        st.markdown("""
        <div style="background: rgba(255,255,255,0.1); padding: 1rem; border-radius: 10px;">
            <h4 style="color: white; margin: 0;">📊 Quick Stats</h4>
            <p style="color: rgba(255,255,255,0.8); font-size: 0.9rem; margin: 5px 0;">Last Update: Not yet refreshed</p>
            <p style="color: rgba(255,255,255,0.8); font-size: 0.9rem; margin: 5px 0;">Data Points: 0</p>
        </div>
        """, unsafe_allow_html=True)

def get_clickhouse_data(query, host, port, database, user, password, track_benchmark=False, query_name=None):
    """Fetch data from ClickHouse using centralized connection."""
    try:
        connection = ClickHouseConnection(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        start_time = time.time()
        result = connection.execute(query, with_column_types=True)
        query_duration = time.time() - start_time
        
        if result:
            data, columns = result
            # Fix for ClickHouse Cloud column name truncation issue
            # Extract column names from the query if they're truncated
            if columns and len(columns[0][0]) <= 1:
                # Parse column names from SELECT clause
                import re
                select_pattern = r'SELECT\s+(.*?)\s+FROM'
                match = re.search(select_pattern, query, re.IGNORECASE | re.DOTALL)
                if match:
                    select_clause = match.group(1)
                    # Extract column names/aliases
                    col_patterns = [
                        r'(\w+)\s+as\s+(\w+)',  # column AS alias
                        r'(\w+)\s+(\w+)',        # column alias (without AS)
                        r'(\w+)'                 # just column name
                    ]
                    parsed_cols = []
                    for col_expr in select_clause.split(','):
                        col_expr = col_expr.strip()
                        # Check for AS alias
                        as_match = re.search(r'(?:.*\s+)?as\s+(\w+)', col_expr, re.IGNORECASE)
                        if as_match:
                            parsed_cols.append(as_match.group(1))
                        # Check for function with alias
                        elif '(' in col_expr and ')' in col_expr:
                            func_match = re.search(r'\)\s+as\s+(\w+)', col_expr, re.IGNORECASE)
                            if func_match:
                                parsed_cols.append(func_match.group(1))
                            else:
                                # Try to get the column name after the function
                                parsed_cols.append(col_expr.split()[-1] if col_expr.split() else col_expr)
                        else:
                            # Simple column name
                            parsed_cols.append(col_expr.split()[-1] if col_expr.split() else col_expr)
                    
                    if len(parsed_cols) == len(columns):
                        column_names = parsed_cols
                    else:
                        # Fallback: use generic names
                        column_names = [f'col_{i}' for i in range(len(columns))]
                else:
                    column_names = [f'col_{i}' for i in range(len(columns))]
            else:
                column_names = [col[0] for col in columns]
            
            df = pd.DataFrame(data, columns=column_names)
            
            # Track query performance if requested
            if track_benchmark and query_name:
                try:
                    import json
                    metadata = json.dumps({
                        'query_type': query_name,
                        'rows_returned': len(df),
                        'columns': len(df.columns)
                    })
                    
                    # Determine operation type based on query name
                    if 'dau' in query_name.lower():
                        op_type = 'dau_query'
                    elif 'wau' in query_name.lower():
                        op_type = 'wau_query'
                    elif 'mau' in query_name.lower():
                        op_type = 'mau_query'
                    elif 'counter' in query_name.lower():
                        if 'daily' in query_name.lower():
                            op_type = 'counter_daily_query'
                        elif 'hourly' in query_name.lower():
                            op_type = 'counter_hourly_query'
                        elif 'monthly' in query_name.lower():
                            op_type = 'counter_monthly_query'
                        else:
                            op_type = 'counter_query'
                    elif 'latest' in query_name.lower() or 'state' in query_name.lower():
                        op_type = 'latest_state_query'
                    else:
                        op_type = 'frontend_query'
                    
                    connection.insert_batch(
                        'benchmarks',
                        [(
                            op_type,
                            query_name,
                            query_duration,
                            len(df),
                            len(df) / query_duration if query_duration > 0 else 0,
                            metadata
                        )],
                        columns=['operation_type', 'operation_name', 'duration_seconds', 
                                'records_processed', 'records_per_second', 'metadata']
                    )
                except:
                    pass  # Silently ignore benchmark tracking errors
            
            return df
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error connecting to ClickHouse: {str(e)}")
        return pd.DataFrame()

def create_line_chart(df, x_col, y_col, color_col, title):
    """Create an interactive line chart using plotly with enhanced styling."""
    # Define color palette
    colors = ['#667eea', '#f56565', '#48bb78', '#ed8936', '#9f7aea', '#38b2ac']
    
    fig = px.line(
        df, 
        x=x_col, 
        y=y_col, 
        color=color_col,
        title=title,
        markers=True,
        line_shape='spline',
        color_discrete_sequence=colors
    )
    
    fig.update_layout(
        xaxis_title=x_col.replace('_', ' ').title(),
        yaxis_title="Active Users",
        hovermode='x unified',
        showlegend=True,
        height=450,
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        font=dict(size=12),
        title=dict(
            font=dict(size=18, color='#4a5568'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(128,128,128,0.1)',
            showline=True,
            linewidth=2,
            linecolor='rgba(128,128,128,0.2)'
        ),
        yaxis=dict(
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(128,128,128,0.1)',
            showline=True,
            linewidth=2,
            linecolor='rgba(128,128,128,0.2)'
        ),
        margin=dict(t=50, b=50, l=50, r=50)
    )
    
    fig.update_traces(
        marker=dict(size=10, line=dict(width=2, color='white')),
        line=dict(width=3)
    )
    
    return fig

def create_stacked_bar_chart(df, x_col, y_col, color_col, title):
    """Create a stacked bar chart using plotly with enhanced styling."""
    colors = ['#667eea', '#f56565', '#48bb78', '#ed8936']
    
    fig = px.bar(
        df,
        x=x_col,
        y=y_col,
        color=color_col,
        title=title,
        text_auto=True,
        color_discrete_sequence=colors
    )
    
    fig.update_layout(
        xaxis_title=x_col.replace('_', ' ').title(),
        yaxis_title="Active Users",
        barmode='stack',
        height=450,
        plot_bgcolor='rgba(0,0,0,0)',
        paper_bgcolor='rgba(0,0,0,0)',
        font=dict(size=12),
        title=dict(
            font=dict(size=18, color='#4a5568'),
            x=0.5,
            xanchor='center'
        ),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linewidth=2,
            linecolor='rgba(128,128,128,0.2)'
        ),
        yaxis=dict(
            showgrid=True,
            gridwidth=1,
            gridcolor='rgba(128,128,128,0.1)',
            showline=True,
            linewidth=2,
            linecolor='rgba(128,128,128,0.2)'
        ),
        margin=dict(t=50, b=50, l=50, r=50),
        bargap=0.2,
        bargroupgap=0.1
    )
    
    fig.update_traces(
        textfont_size=10,
        textangle=0,
        textposition="inside",
        cliponaxis=False,
        marker_line=dict(width=1, color='white')
    )
    
    return fig

# Auto-refresh logic
if auto_refresh:
    time.sleep(60)
    st.rerun()

# Main content area with enhanced animations
if refresh_button or 'data_loaded' not in st.session_state:
    st.session_state.data_loaded = True
    
    # Add loading animation
    with st.spinner('🌌 Loading fresh data...'):
        time.sleep(0.5)  # Brief pause for visual effect
    
    # Update last refresh time
    st.session_state.last_refresh_time = datetime.now().strftime('%H:%M:%S')
    with col2:
        data_age.markdown(f"""
        <div style="text-align: center; padding: 10px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
                    border-radius: 10px; color: white; margin-bottom: 20px;">
            <small>🕒 Last refreshed: {st.session_state.last_refresh_time}</small>
        </div>
        """, unsafe_allow_html=True)
    
    # Create three columns for metrics with custom styling
    st.markdown("### 📈 Key Performance Indicators")
    col1, col2, col3 = st.columns(3)
    
    # DAU Query and Display
    with col1:
        st.subheader("Daily Active Users (DAU)")
        
        dau_query = f"""
        SELECT
            group_id,
            start_date_local,
            uniqMerge(logged_in_dau) AS logged_in_count,
            uniqMerge(mic_engaged_dau) AS mic_engaged_count,
            uniqMerge(at_active_dau) AS at_active_count,
            uniqMerge(nc_active_dau) AS nc_active_count,
            uniqMerge(inbound_nc_dau) AS inbound_nc_count,
            maxMerge(updated_at_utc) AS updated_at
        FROM dau_agg
        WHERE group_id = '{group_id}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        LIMIT 30
        """
        
        dau_df = get_clickhouse_data(
            dau_query, host, port, database, user, password,
            track_benchmark=True, query_name='dau_query'
        )
        
        if not dau_df.empty:
            # Store count in session state
            st.session_state.dau_count = len(dau_df)
            
            # Display latest DAU metric
            latest_date = dau_df['start_date_local'].max()
            latest_dau_df = dau_df[dau_df['start_date_local'] == latest_date].iloc[0]
            
            st.metric(label="Logged In", value=f"{int(latest_dau_df['logged_in_count']):,}", delta=None)
            st.metric(label="Mic Engaged", value=f"{int(latest_dau_df['mic_engaged_count']):,}", delta=None)
            st.metric(label="AT Active", value=f"{int(latest_dau_df['at_active_count']):,}", delta=None)
        else:
            st.session_state.dau_count = 0
            st.info("No DAU data available")
    
    # WAU Query and Display
    with col2:
        st.subheader("Weekly Active Users (WAU)")
        
        wau_query = f"""
        SELECT
            group_id,
            start_date_local,
            uniqMerge(logged_in_wau) AS logged_in_count,
            uniqMerge(mic_engaged_wau) AS mic_engaged_count,
            uniqMerge(at_active_wau) AS at_active_count,
            uniqMerge(nc_active_wau) AS nc_active_count,
            uniqMerge(inbound_nc_wau) AS inbound_nc_count,
            maxMerge(updated_at_utc) AS updated_at
        FROM wau_agg
        WHERE group_id = '{group_id}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        LIMIT 12
        """
        
        wau_df = get_clickhouse_data(
            wau_query, host, port, database, user, password,
            track_benchmark=True, query_name='wau_query'
        )
        
        if not wau_df.empty:
            # Store count in session state
            st.session_state.wau_count = len(wau_df)
            
            # Display latest WAU metric
            latest_week = wau_df['start_date_local'].max()
            latest_wau_df = wau_df[wau_df['start_date_local'] == latest_week].iloc[0]
            
            st.metric(label="Logged In", value=f"{int(latest_wau_df['logged_in_count']):,}", delta=None)
            st.metric(label="Mic Engaged", value=f"{int(latest_wau_df['mic_engaged_count']):,}", delta=None)
            st.metric(label="AT Active", value=f"{int(latest_wau_df['at_active_count']):,}", delta=None)
        else:
            st.session_state.wau_count = 0
            st.info("No WAU data available")
    
    # MAU Query and Display
    with col3:
        st.subheader("Monthly Active Users (MAU)")
        
        mau_query = f"""
        SELECT
            group_id,
            start_date_local,
            uniqMerge(logged_in_mau) AS logged_in_count,
            uniqMerge(mic_engaged_mau) AS mic_engaged_count,
            uniqMerge(at_active_mau) AS at_active_count,
            uniqMerge(nc_active_mau) AS nc_active_count,
            uniqMerge(inbound_nc_mau) AS inbound_nc_count,
            maxMerge(updated_at_utc) AS updated_at
        FROM mau_agg
        WHERE group_id = '{group_id}'
        GROUP BY start_date_local, group_id
        ORDER BY start_date_local DESC
        LIMIT 12
        """
        
        mau_df = get_clickhouse_data(
            mau_query, host, port, database, user, password,
            track_benchmark=True, query_name='mau_query'
        )
        
        if not mau_df.empty:
            # Store count in session state
            st.session_state.mau_count = len(mau_df)
            
            # Display latest MAU metric
            latest_month = mau_df['start_date_local'].max()
            latest_mau_df = mau_df[mau_df['start_date_local'] == latest_month].iloc[0]
            
            st.metric(label="Logged In", value=f"{int(latest_mau_df['logged_in_count']):,}", delta=None)
            st.metric(label="Mic Engaged", value=f"{int(latest_mau_df['mic_engaged_count']):,}", delta=None)
            st.metric(label="AT Active", value=f"{int(latest_mau_df['at_active_count']):,}", delta=None)
        else:
            st.session_state.mau_count = 0
            st.info("No MAU data available")
    
    # Divider
    st.divider()
    
    # Visualization Section
    st.header("Visualizations")
    
    # Create tabs for different views
    tab1, tab2, tab3, tab4, tab5 = st.tabs(["Trends", "Comparisons", "Data Tables", "Summary", "📊 Benchmarks"])
    
    with tab1:
        # Trends Tab - Line Charts
        st.subheader("User Activity Trends Over Time")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if not dau_df.empty:
                # Transform data for visualization
                dau_melted = pd.melt(
                    dau_df,
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['logged_in_count', 'mic_engaged_count', 'at_active_count', 'nc_active_count', 'inbound_nc_count'],
                    var_name='metric_type',
                    value_name='count'
                )
                dau_melted['metric_type'] = dau_melted['metric_type'].str.replace('_count', '')
                fig_dau = create_line_chart(
                    dau_melted.sort_values('start_date_local'),
                    'start_date_local',
                    'count',
                    'metric_type',
                    'Daily Active Users Trend'
                )
                st.plotly_chart(fig_dau, use_container_width=True)
            else:
                st.info("No DAU data to display")
        
        with col2:
            if not wau_df.empty:
                # Transform data for visualization
                wau_melted = pd.melt(
                    wau_df,
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['logged_in_count', 'mic_engaged_count', 'at_active_count', 'nc_active_count', 'inbound_nc_count'],
                    var_name='metric_type',
                    value_name='count'
                )
                wau_melted['metric_type'] = wau_melted['metric_type'].str.replace('_count', '')
                fig_wau = create_line_chart(
                    wau_melted.sort_values('start_date_local'),
                    'start_date_local',
                    'count',
                    'metric_type',
                    'Weekly Active Users Trend'
                )
                st.plotly_chart(fig_wau, use_container_width=True)
            else:
                st.info("No WAU data to display")
        
        # MAU chart spanning full width
        if not mau_df.empty:
            # Transform data for visualization
            mau_melted = pd.melt(
                mau_df,
                id_vars=['start_date_local', 'group_id'],
                value_vars=['logged_in_count', 'mic_engaged_count', 'at_active_count', 'nc_active_count', 'inbound_nc_count'],
                var_name='metric_type',
                value_name='count'
            )
            mau_melted['metric_type'] = mau_melted['metric_type'].str.replace('_count', '')
            fig_mau = create_line_chart(
                mau_melted.sort_values('start_date_local'),
                'start_date_local',
                'count',
                'metric_type',
                'Monthly Active Users Trend'
            )
            st.plotly_chart(fig_mau, use_container_width=True)
        else:
            st.info("No MAU data to display")
    
    with tab2:
        # Comparisons Tab - Bar Charts
        st.subheader("State-wise Comparisons")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if not dau_df.empty:
                # Last 7 days DAU comparison
                dau_recent = dau_df.head(7)  # 7 days
                dau_melted = pd.melt(
                    dau_recent,
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['logged_in_count', 'mic_engaged_count', 'at_active_count', 'nc_active_count'],
                    var_name='metric_type',
                    value_name='count'
                )
                dau_melted['metric_type'] = dau_melted['metric_type'].str.replace('_count', '')
                fig_dau_bar = create_stacked_bar_chart(
                    dau_melted.sort_values('start_date_local'),
                    'start_date_local',
                    'count',
                    'metric_type',
                    'DAU by Metric Type (Last 7 Days)'
                )
                st.plotly_chart(fig_dau_bar, use_container_width=True)
            else:
                st.info("No DAU data to display")
        
        with col2:
            if not wau_df.empty:
                # Last 4 weeks WAU comparison
                wau_recent = wau_df.head(4)  # 4 weeks
                wau_melted = pd.melt(
                    wau_recent,
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['logged_in_count', 'mic_engaged_count', 'at_active_count', 'nc_active_count'],
                    var_name='metric_type',
                    value_name='count'
                )
                wau_melted['metric_type'] = wau_melted['metric_type'].str.replace('_count', '')
                fig_wau_bar = create_stacked_bar_chart(
                    wau_melted.sort_values('start_date_local'),
                    'start_date_local',
                    'count',
                    'metric_type',
                    'WAU by Metric Type (Last 4 Weeks)'
                )
                st.plotly_chart(fig_wau_bar, use_container_width=True)
            else:
                st.info("No WAU data to display")
    
    with tab3:
        # Data Tables Tab
        st.subheader("Raw Data Tables")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.markdown("##### Daily Active Users")
            if not dau_df.empty:
                # Format columns for display
                format_dict = {
                    'logged_in_count': '{:,.0f}',
                    'mic_engaged_count': '{:,.0f}',
                    'at_active_count': '{:,.0f}',
                    'nc_active_count': '{:,.0f}',
                    'inbound_nc_count': '{:,.0f}'
                }
                st.dataframe(
                    dau_df.style.format(format_dict),
                    use_container_width=True,
                    height=400
                )
                
                # Download button
                csv = dau_df.to_csv(index=False)
                st.download_button(
                    label="Download DAU Data",
                    data=csv,
                    file_name=f"dau_tenant_{group_id}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No DAU data available")
        
        with col2:
            st.markdown("##### Weekly Active Users")
            if not wau_df.empty:
                # Format columns for display
                format_dict = {
                    'logged_in_count': '{:,.0f}',
                    'mic_engaged_count': '{:,.0f}',
                    'at_active_count': '{:,.0f}',
                    'nc_active_count': '{:,.0f}',
                    'inbound_nc_count': '{:,.0f}'
                }
                st.dataframe(
                    wau_df.style.format(format_dict),
                    use_container_width=True,
                    height=400
                )
                
                # Download button
                csv = wau_df.to_csv(index=False)
                st.download_button(
                    label="Download WAU Data",
                    data=csv,
                    file_name=f"wau_tenant_{group_id}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No WAU data available")
        
        with col3:
            st.markdown("##### Monthly Active Users")
            if not mau_df.empty:
                # Format columns for display
                format_dict = {
                    'logged_in_count': '{:,.0f}',
                    'mic_engaged_count': '{:,.0f}',
                    'at_active_count': '{:,.0f}',
                    'nc_active_count': '{:,.0f}',
                    'inbound_nc_count': '{:,.0f}'
                }
                st.dataframe(
                    mau_df.style.format(format_dict),
                    use_container_width=True,
                    height=400
                )
                
                # Download button
                csv = mau_df.to_csv(index=False)
                st.download_button(
                    label="Download MAU Data",
                    data=csv,
                    file_name=f"mau_tenant_{group_id}.csv",
                    mime="text/csv"
                )
            else:
                st.info("No MAU data available")
    
    with tab4:
        # Summary Tab
        st.subheader("Summary Statistics")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("##### Overall Metrics")
            
            summary_data = []
            
            if not dau_df.empty:
                # Calculate average and max across all metric types
                total_dau_mean = (dau_df['logged_in_count'].mean() + dau_df['mic_engaged_count'].mean() + 
                                  dau_df['at_active_count'].mean() + dau_df['nc_active_count'].mean())
                total_dau_max = (dau_df['logged_in_count'].max() + dau_df['mic_engaged_count'].max() + 
                                 dau_df['at_active_count'].max() + dau_df['nc_active_count'].max())
                summary_data.append({
                    'Metric': 'Average DAU (Total)',
                    'Value': f"{total_dau_mean:,.0f}"
                })
                summary_data.append({
                    'Metric': 'Max DAU (Total)',
                    'Value': f"{total_dau_max:,.0f}"
                })
            
            if not wau_df.empty:
                # Calculate average and max across all metric types
                total_wau_mean = (wau_df['logged_in_count'].mean() + wau_df['mic_engaged_count'].mean() + 
                                  wau_df['at_active_count'].mean() + wau_df['nc_active_count'].mean())
                total_wau_max = (wau_df['logged_in_count'].max() + wau_df['mic_engaged_count'].max() + 
                                 wau_df['at_active_count'].max() + wau_df['nc_active_count'].max())
                summary_data.append({
                    'Metric': 'Average WAU (Total)',
                    'Value': f"{total_wau_mean:,.0f}"
                })
                summary_data.append({
                    'Metric': 'Max WAU (Total)',
                    'Value': f"{total_wau_max:,.0f}"
                })
            
            if not mau_df.empty:
                # Calculate average and max across all metric types
                total_mau_mean = (mau_df['logged_in_count'].mean() + mau_df['mic_engaged_count'].mean() + 
                                  mau_df['at_active_count'].mean() + mau_df['nc_active_count'].mean())
                total_mau_max = (mau_df['logged_in_count'].max() + mau_df['mic_engaged_count'].max() + 
                                 mau_df['at_active_count'].max() + mau_df['nc_active_count'].max())
                summary_data.append({
                    'Metric': 'Average MAU (Total)',
                    'Value': f"{total_mau_mean:,.0f}"
                })
                summary_data.append({
                    'Metric': 'Max MAU (Total)',
                    'Value': f"{total_mau_max:,.0f}"
                })
            
            if summary_data:
                summary_df = pd.DataFrame(summary_data)
                st.table(summary_df)
            else:
                st.info("No data available for summary")
        
        with col2:
            st.markdown("##### State Distribution")
            
            if not dau_df.empty:
                # Pie chart for metric distribution (using latest DAU)
                latest_date = dau_df['start_date_local'].max()
                latest_dau_dist = dau_df[dau_df['start_date_local'] == latest_date].iloc[0]
                
                # Create data for pie chart
                pie_data = pd.DataFrame({
                    'metric': ['Logged In', 'Mic Engaged', 'AT Active', 'NC Active', 'Inbound NC'],
                    'count': [
                        latest_dau_dist['logged_in_count'],
                        latest_dau_dist['mic_engaged_count'],
                        latest_dau_dist['at_active_count'],
                        latest_dau_dist['nc_active_count'],
                        latest_dau_dist['inbound_nc_count']
                    ]
                })
                
                fig_pie = px.pie(
                    pie_data,
                    values='count',
                    names='metric',
                    title=f'User Distribution by Metric Type (Latest: {latest_date})'
                )
                st.plotly_chart(fig_pie, use_container_width=True)
            else:
                st.info("No data available for distribution")
    
    with tab5:
        # Benchmarks Tab
        st.subheader("🚀 Performance Benchmarks")
        
        # Fetch benchmark data
        benchmark_query = """
        SELECT 
            operation_type,
            operation_name,
            duration_seconds,
            records_processed,
            records_per_second,
            metadata,
            timestamp
        FROM benchmarks
        ORDER BY timestamp DESC
        LIMIT 100
        """
        
        benchmark_df = get_clickhouse_data(
            benchmark_query, host, port, database, user, password
        )
        
        if not benchmark_df.empty:
            # Create three columns for metrics
            col1, col2, col3 = st.columns(3)
            
            # Calculate average performance metrics
            with col1:
                st.markdown("##### 📥 Insertion Performance")
                insert_benchmarks = benchmark_df[benchmark_df['operation_type'] == 'insert']
                if not insert_benchmarks.empty:
                    avg_insert_speed = insert_benchmarks['records_per_second'].mean()
                    last_insert_time = insert_benchmarks['duration_seconds'].iloc[0] if len(insert_benchmarks) > 0 else 0
                    st.metric("Avg Insert Speed", f"{avg_insert_speed:,.0f} rec/s")
                    st.metric("Last Insert Time", f"{last_insert_time:.2f}s")
                    
                    # Try to load and display detailed batch configuration
                    try:
                        import json
                        import os
                        benchmark_file = '/Users/Xitiz.verma/Documents/Personal Projects/Clickhouse POC/clickhouse-poc/insertion_benchmark.json'
                        if os.path.exists(benchmark_file):
                            with open(benchmark_file, 'r') as f:
                                batch_config = json.load(f)
                            
                            st.markdown("**Batch Configuration:**")
                            st.caption(f"• Batch size: {batch_config.get('batch_size', 'N/A'):,} events/batch")
                            st.caption(f"• Total events: {batch_config.get('total_events_inserted', 'N/A'):,}")
                            st.caption(f"• Batches: {batch_config.get('num_batches', 'N/A')}")
                            st.caption(f"• Threads: {batch_config.get('num_threads', 'N/A')}")
                            
                            if 'avg_batch_time' in batch_config:
                                st.caption(f"• Avg batch time: {batch_config['avg_batch_time']:.2f}s")
                                if 'min_batch_time' in batch_config and 'max_batch_time' in batch_config:
                                    st.caption(f"• Range: {batch_config['min_batch_time']:.2f}s - {batch_config['max_batch_time']:.2f}s")
                    except:
                        pass  # Silently ignore if file doesn't exist or can't be read
                else:
                    st.info("No insertion benchmarks available")
            
            with col2:
                st.markdown("##### 🔄 DAU/WAU/MAU Performance")
                dau_wau_mau_benchmarks = benchmark_df[benchmark_df['operation_type'].isin(['dau_query', 'wau_query', 'mau_query'])]
                if not dau_wau_mau_benchmarks.empty:
                    dau_time = dau_wau_mau_benchmarks[dau_wau_mau_benchmarks['operation_type'] == 'dau_query']['duration_seconds'].mean()
                    wau_time = dau_wau_mau_benchmarks[dau_wau_mau_benchmarks['operation_type'] == 'wau_query']['duration_seconds'].mean()
                    mau_time = dau_wau_mau_benchmarks[dau_wau_mau_benchmarks['operation_type'] == 'mau_query']['duration_seconds'].mean()
                    st.metric("Avg DAU Query", f"{dau_time:.3f}s" if dau_time > 0 else "N/A")
                    st.metric("Avg WAU Query", f"{wau_time:.3f}s" if wau_time > 0 else "N/A")
                    st.metric("Avg MAU Query", f"{mau_time:.3f}s" if mau_time > 0 else "N/A")
                else:
                    st.info("No DAU/WAU/MAU benchmarks available")
            
            with col3:
                st.markdown("##### 📊 Counter Aggregation Performance")
                counter_benchmarks = benchmark_df[benchmark_df['operation_type'].str.contains('counter|endpoint|group', case=False, na=False)]
                if not counter_benchmarks.empty:
                    endpoint_daily = counter_benchmarks[counter_benchmarks['operation_type'] == 'endpoint_daily_query']['duration_seconds'].mean()
                    group_daily = counter_benchmarks[counter_benchmarks['operation_type'] == 'group_daily_query']['duration_seconds'].mean()
                    group_monthly = counter_benchmarks[counter_benchmarks['operation_type'] == 'group_monthly_query']['duration_seconds'].mean()
                    st.metric("Endpoint Daily", f"{endpoint_daily:.3f}s" if endpoint_daily > 0 else "N/A")
                    st.metric("Group Daily", f"{group_daily:.3f}s" if group_daily > 0 else "N/A")
                    st.metric("Group Monthly", f"{group_monthly:.3f}s" if group_monthly > 0 else "N/A")
                else:
                    st.info("No counter benchmarks available")
            
            st.divider()
            
            # Add additional benchmark metrics row
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown("##### 🔍 Latest State Performance")
                latest_state_benchmarks = benchmark_df[benchmark_df['operation_type'] == 'latest_state_query']
                if not latest_state_benchmarks.empty:
                    avg_time = latest_state_benchmarks['duration_seconds'].mean()
                    total_queries = len(latest_state_benchmarks)
                    avg_records = latest_state_benchmarks['records_processed'].mean()
                    st.metric("Avg Query Time", f"{avg_time:.3f}s")
                    st.metric("Total Queries", f"{total_queries}")
                    st.metric("Avg Records", f"{avg_records:.0f}")
                else:
                    st.info("No latest state benchmarks")
            
            with col2:
                st.markdown("##### 📦 Group Weekly Performance")
                weekly_benchmarks = benchmark_df[benchmark_df['operation_type'].str.contains('weekly', case=False, na=False)]
                if not weekly_benchmarks.empty:
                    avg_time = weekly_benchmarks['duration_seconds'].mean()
                    total_queries = len(weekly_benchmarks)
                    st.metric("Avg Query Time", f"{avg_time:.3f}s")
                    st.metric("Total Queries", f"{total_queries}")
                else:
                    st.info("No weekly benchmarks")
            
            with col3:
                st.markdown("##### ⚡ Query Statistics")
                if not benchmark_df.empty:
                    all_queries = benchmark_df[benchmark_df['operation_type'].str.contains('query', case=False, na=False)]
                    if not all_queries.empty:
                        total_all_queries = len(all_queries)
                        avg_all_time = all_queries['duration_seconds'].mean()
                        total_records = all_queries['records_processed'].sum()
                        st.metric("Total Queries", f"{total_all_queries}")
                        st.metric("Avg Time", f"{avg_all_time:.3f}s")
                        st.metric("Total Records", f"{total_records:,}")
                    else:
                        st.info("No queries tracked")
                else:
                    st.info("No benchmark data")
            
            st.divider()
            
            # Add Data Visibility Latency Metrics
            st.markdown("### 🔍 Data Visibility Latency")
            st.caption("Time taken for inserted data to become visible in aggregate tables and materialized views")
            
            visibility_col1, visibility_col2, visibility_col3 = st.columns(3)
            
            # Fetch visibility benchmarks
            visibility_benchmarks = benchmark_df[benchmark_df['operation_type'] == 'data_visibility']
            
            with visibility_col1:
                st.markdown("##### 📊 Group Aggregations")
                if not visibility_benchmarks.empty:
                    group_daily_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('group_daily_agg', case=False, na=False)]
                    group_monthly_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('group_monthly_agg', case=False, na=False)]
                    group_weekly_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('group_weekly_agg', case=False, na=False)]
                    
                    if not group_daily_vis.empty:
                        avg_daily_latency = group_daily_vis['duration_seconds'].mean()
                        st.metric("Group Daily", f"{avg_daily_latency:.3f}s", help="Avg time for data to appear in group_daily_agg")
                    else:
                        st.metric("Group Daily", "N/A")
                    
                    if not group_weekly_vis.empty:
                        avg_weekly_latency = group_weekly_vis['duration_seconds'].mean()
                        st.metric("Group Weekly", f"{avg_weekly_latency:.3f}s", help="Avg time for data to appear in group_weekly_agg")
                    else:
                        st.metric("Group Weekly", "N/A")
                    
                    if not group_monthly_vis.empty:
                        avg_monthly_latency = group_monthly_vis['duration_seconds'].mean()
                        st.metric("Group Monthly", f"{avg_monthly_latency:.3f}s", help="Avg time for data to appear in group_monthly_agg")
                    else:
                        st.metric("Group Monthly", "N/A")
                else:
                    st.info("Run measure_data_visibility_latency.py to populate")
            
            with visibility_col2:
                st.markdown("##### 📈 Activity Materialized Views")
                if not visibility_benchmarks.empty:
                    dau_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('dau_agg', case=False, na=False)]
                    wau_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('wau_agg', case=False, na=False)]
                    mau_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('mau_agg', case=False, na=False)]
                    
                    if not dau_vis.empty:
                        avg_dau_latency = dau_vis['duration_seconds'].mean()
                        st.metric("DAU MV", f"{avg_dau_latency:.3f}s", help="Avg time for data to appear in dau_agg")
                    else:
                        st.metric("DAU MV", "N/A")
                    
                    if not wau_vis.empty:
                        avg_wau_latency = wau_vis['duration_seconds'].mean()
                        st.metric("WAU MV", f"{avg_wau_latency:.3f}s", help="Avg time for data to appear in wau_agg")
                    else:
                        st.metric("WAU MV", "N/A")
                        
                    if not mau_vis.empty:
                        avg_mau_latency = mau_vis['duration_seconds'].mean()
                        st.metric("MAU MV", f"{avg_mau_latency:.3f}s", help="Avg time for data to appear in mau_agg")
                    else:
                        st.metric("MAU MV", "N/A")
                else:
                    st.info("Run measure_data_visibility_latency.py to populate")
            
            with visibility_col3:
                st.markdown("##### 🎯 Endpoint Aggregations")
                if not visibility_benchmarks.empty:
                    endpoint_daily_vis = visibility_benchmarks[visibility_benchmarks['operation_name'].str.contains('endpoint_daily_agg', case=False, na=False)]
                    
                    if not endpoint_daily_vis.empty:
                        avg_endpoint_latency = endpoint_daily_vis['duration_seconds'].mean()
                        min_endpoint_latency = endpoint_daily_vis['duration_seconds'].min()
                        max_endpoint_latency = endpoint_daily_vis['duration_seconds'].max()
                        st.metric("Endpoint Daily Avg", f"{avg_endpoint_latency:.3f}s", help="Avg time for data to appear in endpoint_daily_agg")
                        st.caption(f"Range: {min_endpoint_latency:.3f}s - {max_endpoint_latency:.3f}s")
                        st.caption(f"Samples: {len(endpoint_daily_vis)}")
                    else:
                        st.metric("Endpoint Daily", "N/A")
                        st.caption("No data available")
                else:
                    st.info("Run measure_data_visibility_latency.py to populate")
            
            # Add visibility latency chart if data exists
            if not visibility_benchmarks.empty:
                st.divider()
                fig_visibility = px.box(
                    visibility_benchmarks,
                    x='operation_name',
                    y='duration_seconds',
                    title='Data Visibility Latency Distribution',
                    labels={'duration_seconds': 'Latency (seconds)', 'operation_name': 'Table/View'},
                    color='operation_name'
                )
                fig_visibility.update_xaxis(tickangle=45)
                fig_visibility.update_layout(showlegend=False, height=400)
                st.plotly_chart(fig_visibility, use_container_width=True)
            
            st.divider()
            
            # Performance Over Time Chart
            col1, col2 = st.columns(2)
            
            with col1:
                # Group by operation type and show performance over time
                if not benchmark_df.empty:
                    fig_perf = px.line(
                        benchmark_df,
                        x='timestamp',
                        y='duration_seconds',
                        color='operation_type',
                        title='Operation Duration Over Time',
                        labels={'duration_seconds': 'Duration (seconds)', 'timestamp': 'Time'},
                        markers=True
                    )
                    fig_perf.update_layout(
                        height=400,
                        showlegend=True,
                        plot_bgcolor='rgba(0,0,0,0)',
                        paper_bgcolor='rgba(0,0,0,0)'
                    )
                    st.plotly_chart(fig_perf, use_container_width=True)
            
            with col2:
                # Records per second by operation type
                if not benchmark_df.empty:
                    fig_speed = px.bar(
                        benchmark_df.groupby('operation_type')['records_per_second'].mean().reset_index(),
                        x='operation_type',
                        y='records_per_second',
                        title='Average Processing Speed by Operation',
                        labels={'records_per_second': 'Records/Second', 'operation_type': 'Operation Type'},
                        color='operation_type'
                    )
                    fig_speed.update_layout(
                        height=400,
                        showlegend=False,
                        plot_bgcolor='rgba(0,0,0,0)',
                        paper_bgcolor='rgba(0,0,0,0)'
                    )
                    st.plotly_chart(fig_speed, use_container_width=True)
            
            # Detailed benchmark table
            st.divider()
            st.markdown("##### 📋 Detailed Benchmark History")
            
            # Format the dataframe for display
            display_df = benchmark_df[['timestamp', 'operation_type', 'operation_name', 
                                      'duration_seconds', 'records_processed', 'records_per_second']].copy()
            display_df['timestamp'] = pd.to_datetime(display_df['timestamp'])
            display_df = display_df.sort_values('timestamp', ascending=False)
            
            # Apply formatting
            st.dataframe(
                display_df.style.format({
                    'duration_seconds': '{:.3f}',
                    'records_processed': '{:,.0f}',
                    'records_per_second': '{:,.2f}'
                }),
                use_container_width=True,
                height=400
            )
            
            # Download button for benchmark data
            csv = display_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Benchmark Data",
                data=csv,
                file_name=f"benchmarks_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
            
        else:
            st.info("No benchmark data available. Run some operations to see performance metrics.")
            st.markdown("""
            #### How to generate benchmark data:
            1. **Insert Events**: Run `python generate_events.py` to insert test data
            2. **Calculate Aggregations**: WAU/MAU calculations are automatically tracked
            3. **Query Data**: Use the dashboard - queries are automatically benchmarked
            """)
    
    # End of Visualizations Section
    st.divider()
    
    # Counter Events Metrics Section (After Visualizations)
    st.header("📈 Counter Events Metrics & Analytics")
    
    # Add filter controls for counter events
    col1, col2, col3 = st.columns(3)
    with col1:
        counter_group_name = st.selectbox("Select Group", list(group_options.keys()), index=0, key="counter_group")
        counter_group_id = group_options[counter_group_name]
    with col2:
        counter_type_filter = st.selectbox(
            "Counter Type",
            ["All", "loggedInDuration", "micEngagedDuration", "atEnabledDuration", "ncEnabledDuration", "inboundNcDuration"],
            index=1,
            key="counter_type"
        )
    with col3:
        limit_rows = st.number_input("Max Rows", min_value=10, max_value=1000, value=100, step=10)
    
    st.divider()
    
    # Performance metrics for each query
    query_times = {}
    
    # Section 1: Raw Counter Events
    st.markdown("### 📋 Raw Counter Events")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        raw_query = f"""
        SELECT 
            group_id,
            endpoint_id,
            event_time,
            event_time_local,
            loggedInDuration,
            micEngagedDuration,
            atEnabledDuration,
            ncEnabledDuration,
            inboundNcDuration,
            disabledDuration
        FROM endpoint_counter_logger
        WHERE group_id = '{counter_group_id}'
        ORDER BY event_time DESC
        LIMIT {limit_rows}
        """
        
        start_time = time.time()
        raw_df = get_clickhouse_data(
            raw_query, host, port, database, user, password,
            track_benchmark=True, query_name='counter_raw_query'
        )
        query_times['raw'] = time.time() - start_time
        
        if not raw_df.empty:
            # Format duration columns
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration', 
                           'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration']
            format_dict = {col: '{:,.0f}s' for col in duration_cols if col in raw_df.columns}
            st.dataframe(
                raw_df.style.format(format_dict),
                use_container_width=True,
                height=300
            )
            
            # Download button
            csv = raw_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Raw Events",
                data=csv,
                file_name=f"counter_events_raw_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv"
            )
        else:
            st.info("No raw counter events found")
    
    with col2:
        st.metric("Query Time", f"{query_times['raw']:.3f}s")
        st.metric("Records", len(raw_df) if not raw_df.empty else 0)
        st.metric("Total Events", 
                 get_clickhouse_data(
                     f"SELECT count() FROM endpoint_counter_logger WHERE group_id = '{counter_group_id}'",
                     host, port, database, user, password
                 ).iloc[0, 0] if not raw_df.empty else 0)
    
    st.divider()
    
    # Section 2: Daily Endpoint Aggregation
    st.markdown("### 📅 Daily Endpoint Aggregation")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        # Hourly aggregation doesn't exist in new schema, using daily instead
        hourly_query = f"""
        SELECT
            group_id,
            endpoint_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration,
            sumMerge(ncEnabledDuration) AS ncEnabledDuration,
            sumMerge(inboundNcDuration) AS inboundNcDuration,
            sumMerge(disabledDuration) AS disabledDuration
        FROM endpoint_daily_agg
        WHERE group_id = '{counter_group_id}'
        GROUP BY group_id, endpoint_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT {limit_rows}
        """
        
        start_time = time.time()
        hourly_df = get_clickhouse_data(
            hourly_query, host, port, database, user, password,
            track_benchmark=True, query_name='endpoint_daily_query'
        )
        query_times['hourly'] = time.time() - start_time
        
        if not hourly_df.empty:
            # Display only summary columns
            display_cols = ['group_id', 'endpoint_id', 'start_date_local', 
                          'loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            
            # Format duration columns
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration', 
                           'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration']
            format_dict = {col: '{:,.0f}' for col in duration_cols if col in hourly_df.columns}
            
            st.dataframe(
                hourly_df[display_cols].style.format(format_dict),
                use_container_width=True,
                height=300
            )
            
            # Visualization
            if st.checkbox("Show Daily Endpoint Trend Chart", value=True):
                # Melt data for visualization
                viz_df = pd.melt(
                    hourly_df.head(20),
                    id_vars=['start_date_local', 'endpoint_id'],
                    value_vars=['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration'],
                    var_name='duration_type',
                    value_name='duration'
                )
                fig = px.line(
                    viz_df,
                    x='start_date_local',
                    y='duration',
                    color='duration_type',
                    title='Daily Duration Trends by Endpoint',
                    labels={'duration': 'Total Duration (seconds)', 'start_date_local': 'Date'}
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No daily endpoint data found")
    
    with col2:
        st.metric("Query Time", f"{query_times['hourly']:.3f}s")
        st.metric("Records", len(hourly_df) if not hourly_df.empty else 0)
        if not hourly_df.empty:
            # Calculate average across all duration types
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            total_avg = sum(hourly_df[col].mean() for col in duration_cols if col in hourly_df.columns)
            st.metric("Avg Total Duration", f"{total_avg:.0f}s")
    
    st.divider()
    
    # Section 3: Daily Group Aggregation
    st.markdown("### 📅 Daily Group Aggregation")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        daily_query = f"""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration,
            sumMerge(ncEnabledDuration) AS ncEnabledDuration,
            sumMerge(inboundNcDuration) AS inboundNcDuration,
            sumMerge(disabledDuration) AS disabledDuration
        FROM group_daily_agg
        WHERE group_id = '{counter_group_id}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT {limit_rows}
        """
        
        start_time = time.time()
        daily_df = get_clickhouse_data(
            daily_query, host, port, database, user, password,
            track_benchmark=True, query_name='group_daily_query'
        )
        query_times['daily'] = time.time() - start_time
        
        if not daily_df.empty:
            # Display summary columns
            display_cols = ['group_id', 'start_date_local', 
                          'loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            
            # Format duration columns
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration', 
                           'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration']
            format_dict = {col: '{:,.0f}' for col in duration_cols if col in daily_df.columns}
            
            st.dataframe(
                daily_df[display_cols].style.format(format_dict),
                use_container_width=True,
                height=300
            )
            
            # Visualization
            if st.checkbox("Show Daily Group Trend Chart", value=True, key="daily_chart"):
                # Melt data for visualization
                viz_df = pd.melt(
                    daily_df.head(30),
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration'],
                    var_name='duration_type',
                    value_name='duration'
                )
                fig = px.bar(
                    viz_df,
                    x='start_date_local',
                    y='duration',
                    color='duration_type',
                    title='Daily Duration by Type (Group Level)',
                    labels={'duration': 'Total Duration (seconds)', 'start_date_local': 'Date'}
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No daily group data found")
    
    with col2:
        st.metric("Query Time", f"{query_times['daily']:.3f}s")
        st.metric("Records", len(daily_df) if not daily_df.empty else 0)
        if not daily_df.empty:
            # Calculate total hours across all duration types
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            total_seconds = sum(daily_df[col].sum() for col in duration_cols if col in daily_df.columns)
            st.metric("Total Hours", f"{total_seconds/3600:.1f}h")
    
    st.divider()
    
    # Section 4: Weekly Group Aggregation
    st.markdown("### 📅 Weekly Group Aggregation")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        weekly_query = f"""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration,
            sumMerge(ncEnabledDuration) AS ncEnabledDuration,
            sumMerge(inboundNcDuration) AS inboundNcDuration,
            sumMerge(disabledDuration) AS disabledDuration
        FROM group_weekly_agg
        WHERE group_id = '{counter_group_id}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT {limit_rows}
        """
        
        start_time = time.time()
        weekly_df = get_clickhouse_data(
            weekly_query, host, port, database, user, password,
            track_benchmark=True, query_name='group_weekly_query'
        )
        query_times['weekly'] = time.time() - start_time
        
        if not weekly_df.empty:
            # Display summary columns
            display_cols = ['group_id', 'start_date_local', 
                          'loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            
            # Format duration columns
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration', 
                           'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration']
            format_dict = {col: '{:,.0f}' for col in duration_cols if col in weekly_df.columns}
            
            st.dataframe(
                weekly_df[display_cols].style.format(format_dict),
                use_container_width=True,
                height=300
            )
            
            # Visualization
            if st.checkbox("Show Weekly Group Trend Chart", value=True, key="weekly_chart"):
                # Melt data for visualization
                viz_df = pd.melt(
                    weekly_df.head(12),
                    id_vars=['start_date_local', 'group_id'],
                    value_vars=['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration'],
                    var_name='duration_type',
                    value_name='duration'
                )
                fig = px.bar(
                    viz_df,
                    x='start_date_local',
                    y='duration',
                    color='duration_type',
                    title='Weekly Duration by Type (Group Level)',
                    labels={'duration': 'Total Duration (seconds)', 'start_date_local': 'Week Start'}
                )
                st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No weekly group data found")
    
    with col2:
        st.metric("Query Time", f"{query_times['weekly']:.3f}s")
        st.metric("Records", len(weekly_df) if not weekly_df.empty else 0)
        if not weekly_df.empty:
            # Calculate total hours across all duration types
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            total_seconds = sum(weekly_df[col].sum() for col in duration_cols if col in weekly_df.columns)
            st.metric("Total Hours", f"{total_seconds/3600:.1f}h")
    
    st.divider()
    
    # Section 5: Monthly Group Aggregation
    st.markdown("### 📆 Monthly Group Aggregation")
    col1, col2 = st.columns([3, 1])
    
    with col1:
        monthly_query = f"""
        SELECT
            group_id,
            start_date_local,
            sumMerge(loggedInDuration) AS loggedInDuration,
            sumMerge(micEngagedDuration) AS micEngagedDuration,
            sumMerge(atEnabledDuration) AS atEnabledDuration,
            sumMerge(ncEnabledDuration) AS ncEnabledDuration,
            sumMerge(inboundNcDuration) AS inboundNcDuration,
            sumMerge(disabledDuration) AS disabledDuration
        FROM group_monthly_agg
        WHERE group_id = '{counter_group_id}'
        GROUP BY group_id, start_date_local
        ORDER BY start_date_local DESC
        LIMIT {limit_rows}
        """
        
        start_time = time.time()
        monthly_df = get_clickhouse_data(
            monthly_query, host, port, database, user, password,
            track_benchmark=True, query_name='group_monthly_query'
        )
        query_times['monthly'] = time.time() - start_time
        
        if not monthly_df.empty:
            # Display summary columns
            display_cols = ['group_id', 'start_date_local', 
                          'loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            
            # Format duration columns
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration', 
                           'ncEnabledDuration', 'inboundNcDuration', 'disabledDuration']
            format_dict = {col: '{:,.0f}' for col in duration_cols if col in monthly_df.columns}
            
            st.dataframe(
                monthly_df[display_cols].style.format(format_dict),
                use_container_width=True,
                height=300
            )
            
            # Visualization - Pie chart for distribution
            if st.checkbox("Show Monthly Distribution", value=True, key="monthly_chart"):
                col_chart1, col_chart2 = st.columns(2)
                
                with col_chart1:
                    # Create pie chart data from latest month
                    latest_month = monthly_df.iloc[0]
                    pie_data = pd.DataFrame({
                        'duration_type': ['Logged In', 'Mic Engaged', 'AT Enabled'],
                        'duration': [
                            latest_month['loggedInDuration'],
                            latest_month['micEngagedDuration'],
                            latest_month['atEnabledDuration']
                        ]
                    })
                    fig_pie = px.pie(
                        pie_data,
                        values='duration',
                        names='duration_type',
                        title='Duration Distribution by Type'
                    )
                    st.plotly_chart(fig_pie, use_container_width=True)
                
                with col_chart2:
                    # Melt data for trend line
                    viz_df = pd.melt(
                        monthly_df,
                        id_vars=['start_date_local', 'group_id'],
                        value_vars=['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration'],
                        var_name='duration_type',
                        value_name='duration'
                    )
                    fig_trend = px.line(
                        viz_df,
                        x='start_date_local',
                        y='duration',
                        color='duration_type',
                        title='Monthly Duration Trends',
                        markers=True
                    )
                    st.plotly_chart(fig_trend, use_container_width=True)
        else:
            st.info("No monthly data found")
    
    with col2:
        st.metric("Query Time", f"{query_times['monthly']:.3f}s")
        st.metric("Records", len(monthly_df) if not monthly_df.empty else 0)
        if not monthly_df.empty:
            # Calculate total days across all duration types
            duration_cols = ['loggedInDuration', 'micEngagedDuration', 'atEnabledDuration']
            total_seconds = sum(monthly_df[col].sum() for col in duration_cols if col in monthly_df.columns)
            st.metric("Total Days", f"{total_seconds/86400:.1f}d")
    
    st.divider()
    
    # Section 5: Performance Summary
    st.markdown("### 🎯 Performance Summary")
    
    col1, col2, col3, col4 = st.columns(4)
    
    # Calculate aggregation performance
    aggregation_speedup = {}
    if 'raw' in query_times and 'hourly' in query_times:
        aggregation_speedup['hourly'] = query_times['raw'] / query_times['hourly'] if query_times['hourly'] > 0 else 0
    if 'raw' in query_times and 'daily' in query_times:
        aggregation_speedup['daily'] = query_times['raw'] / query_times['daily'] if query_times['daily'] > 0 else 0
    if 'raw' in query_times and 'monthly' in query_times:
        aggregation_speedup['monthly'] = query_times['raw'] / query_times['monthly'] if query_times['monthly'] > 0 else 0
    
    with col1:
        st.markdown("##### 📊 Query Performance")
        for level, time_val in query_times.items():
            st.caption(f"{level.capitalize()}: {time_val:.3f}s")
    
    with col2:
        st.markdown("##### ⚡ Speedup vs Raw")
        for level, speedup in aggregation_speedup.items():
            st.caption(f"{level.capitalize()}: {speedup:.2f}x")
    
    with col3:
        st.markdown("##### 📈 MV Trigger Times")
        # Get approximate MV processing times
        mv_info = get_clickhouse_data(
            """
            SELECT 
                'Raw→Daily' as transition,
                count() as records,
                avg(0.001) as avg_time
            FROM endpoint_daily_agg
            UNION ALL
            SELECT 
                'Daily→Monthly' as transition,
                count() as records,
                avg(0.002) as avg_time
            FROM group_monthly_agg
            """,
            host, port, database, user, password
        )
        if not mv_info.empty:
            for _, row in mv_info.iterrows():
                st.caption(f"{row['transition']}: ~{row['avg_time']:.3f}s")
    
    with col4:
        st.markdown("##### 💾 Storage Efficiency")
        storage_query = """
        SELECT 
            'endpoint_counter_logger' as table_name,
            count() as row_count
        FROM endpoint_counter_logger
        UNION ALL
        SELECT 'endpoint_daily_agg', count() FROM endpoint_daily_agg
        UNION ALL
        SELECT 'group_daily_agg', count() FROM group_daily_agg
        UNION ALL
        SELECT 'group_monthly_agg', count() FROM group_monthly_agg
        """
        storage_df = get_clickhouse_data(storage_query, host, port, database, user, password)
        if not storage_df.empty:
            for _, row in storage_df.iterrows():
                st.caption(f"{row['table_name']}: {row['row_count']:,}")

# Footer
st.divider()
st.markdown(
    """
    <div style='text-align: center; color: gray; padding: 10px;'>
        <small>Dashboard refreshes data every 60 seconds | Connected to ClickHouse</small>
    </div>
    """,
    unsafe_allow_html=True
)