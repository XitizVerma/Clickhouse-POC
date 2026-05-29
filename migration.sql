-- ============================================
-- LATEST STATE SCHEMA
-- ============================================

DROP VIEW IF EXISTS mv_endpoint_latest_state;
DROP TABLE IF EXISTS endpoint_state_latest;
DROP TABLE IF EXISTS endpoint_state_logger;

--Counters
DROP VIEW IF EXISTS endpoint_daily_agg_mv;
DROP VIEW IF EXISTS group_daily_agg_mv;
DROP VIEW IF EXISTS group_weekly_agg_mv;
DROP VIEW IF EXISTS group_monthly_agg_mv;
DROP TABLE IF EXISTS endpoint_daily_agg;
DROP TABLE IF EXISTS group_daily_agg;
DROP TABLE IF EXISTS group_weekly_agg;
DROP TABLE IF EXISTS group_monthly_agg;
DROP TABLE IF EXISTS endpoint_counter_logger;

--DAU/WAU/MAU
DROP VIEW IF EXISTS mv_dau;
DROP VIEW IF EXISTS mv_wau;
DROP VIEW IF EXISTS mv_mau;
DROP TABLE IF EXISTS dau_agg;
DROP TABLE IF EXISTS wau_agg;
DROP TABLE IF EXISTS mau_agg;

-- Benchmarks
DROP TABLE IF EXISTS benchmarks;

-- Raw Events Table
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
SETTINGS index_granularity = 8192;

-- Endpoints Latest State Table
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
SETTINGS index_granularity = 8192;

-- Materialized View for Latest State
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
    state_key;

-- ============================================
-- COUNTERS SCHEMA
-- ============================================

-- Raw Counter Table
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
PARTITION BY toYYYYMM(event_time_local);

-- Endpoint Usage Counters Daily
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
PARTITION BY toYYYYMM(start_date_local);

-- Group Daily Counters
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
PARTITION BY toYYYYMM(start_date_local);

-- Group Weekly Counters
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
PARTITION BY toYYYYMM(start_date_local);

-- Monthly Aggregation Table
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
PARTITION BY toYYYYMM(start_date_local);

-- Materialized Views for Counters

-- Raw → Daily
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
GROUP BY group_id, endpoint_id, toDate(event_time_local);

-- Daily → Group Daily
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
GROUP BY group_id, start_date_local;

-- Group Daily → Group Weekly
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
GROUP BY
    group_id,
    start_date_local;

-- Group Daily → Group Monthly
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
GROUP BY group_id, start_date_local;

-- ============================================
-- DAU/WAU/MAU SCHEMA
-- ============================================

-- Daily Active Users Agg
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
SETTINGS index_granularity = 8192;

-- Weekly Active Users Agg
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
SETTINGS index_granularity = 8192;

-- Monthly Active Users Agg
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
SETTINGS index_granularity = 8192;

-- Materialized Views for DAU/WAU/MAU

-- DAU MV    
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
    group_id;
  
-- WAU MV    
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
    group_id;

-- MAU MV    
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
    group_id;

-- ============================================
-- BENCHMARKS TABLE
-- ============================================

-- Benchmark tracking table for performance metrics
-- Using String type for operation_type to allow flexible benchmark types
CREATE TABLE benchmarks (
    benchmark_id UUID DEFAULT generateUUIDv4(),
    timestamp DateTime DEFAULT now(),
    operation_type String,  -- Flexible string type for various operation types
    operation_name String,
    duration_seconds Float64,
    records_processed UInt64,
    records_per_second Float64,
    metadata String,  -- JSON string for additional data
    created_at DateTime DEFAULT now()
) 
ENGINE = MergeTree()
ORDER BY (timestamp, operation_type)
PARTITION BY toYYYYMM(timestamp);