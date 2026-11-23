
-- 1. CITY DIMENSION
CREATE TABLE IF NOT EXISTS dim_city (

    city_id BIGINT PRIMARY KEY,

    name VARCHAR(100) NOT NULL,

    county VARCHAR(100),

    latitude NUMERIC(10, 6),

    longitude NUMERIC(10, 6),

    elevation NUMERIC(10, 2),

    population BIGINT

);


-- 2. DATE DIMENSION
CREATE TABLE IF NOT EXISTS dim_date (

    date DATE PRIMARY KEY,

    year INTEGER,

    month INTEGER,

    month_name VARCHAR(20),

    day_of_week VARCHAR(20),

    is_weekend BOOLEAN,

    season VARCHAR(30)

);


-- 3. WEATHER FACT TABLE
CREATE TABLE IF NOT EXISTS fact_daily_weather (

    city_id BIGINT NOT NULL,

    weather_date DATE NOT NULL,

    temp_max NUMERIC(5, 1),

    temp_min NUMERIC(5, 1),

    temp_avg NUMERIC(5, 1),

    precipitation NUMERIC(8, 1),

    rain NUMERIC(8, 1),

    wind_max NUMERIC(8, 1),

    is_rainy_day BOOLEAN,

    loaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    PRIMARY KEY (city_id, weather_date),

    FOREIGN KEY (city_id)
        REFERENCES dim_city(city_id),

    FOREIGN KEY (weather_date)
        REFERENCES dim_date(date)

);


-- 4. ETL WATERMARK
CREATE TABLE IF NOT EXISTS etl_watermark (

    city_id BIGINT PRIMARY KEY,

    last_date_loaded DATE,

    FOREIGN KEY (city_id)
        REFERENCES dim_city(city_id)

);


-- 5. REJECTED RECORDS
CREATE TABLE IF NOT EXISTS rejected_records (

    rejection_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id UUID,

    city_name VARCHAR(100),

    weather_date DATE,

    reason TEXT,

    raw_record JSONB,

    rejected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

);


-- 6. ETL RUN LOG
CREATE TABLE IF NOT EXISTS etl_run_log (

    run_id UUID PRIMARY KEY,

    start_time TIMESTAMP,

    end_time TIMESTAMP,

    rows_extracted INTEGER DEFAULT 0,

    rows_loaded INTEGER DEFAULT 0,

    rows_rejected INTEGER DEFAULT 0,

    status VARCHAR(20),

    error_message TEXT

);
