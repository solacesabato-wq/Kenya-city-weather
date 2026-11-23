
# load.py
# loading data into PostgreSQL
import os
import psycopg2 
from psycopg2.extras import register_uuid
register_uuid()
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env
load_dotenv()

def get_connection():
    """
    Establish a connection to PostgreSQL on Aiven.
    """

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL is missing from .env")

    # SSL is required for the Aiven connection
    return psycopg2.connect(
        database_url,
        sslmode="require"
    )


def create_tables(conn):
    """
    Read and execute the SQL table definitions.
    """

    sql_path = (
        Path(__file__).parent
        / "sql"
        / "create_tables.sql"
    )

    sql_script = sql_path.read_text(encoding="utf-8")

    with conn.cursor() as cursor:

        # Execute all CREATE TABLE statements
        cursor.execute(sql_script)

    conn.commit()

    print("Database tables created successfully.")
    
#load city dim

from psycopg2.extras import execute_values, Json

def get_existing_cities(conn):
    """
    Read cities already stored in dim_city.

    This avoids repeatedly calling the Geocoding API
    for towns that have already been registered.
    """

    with conn.cursor() as cursor:

        cursor.execute("""
            SELECT
                city_id,
                name,
                county,
                latitude,
                longitude,
                elevation,
                population
            FROM dim_city
        """)

        columns = [
            description[0]
            for description in cursor.description
        ]

        return {
            row[1].lower(): dict(zip(columns, row))
            for row in cursor.fetchall()
        }


def upsert_cities(cursor, cities):
    """
    Insert new towns or update existing town details.
    """

    if not cities:
        return

    values = [
        (
            city["city_id"],
            city["name"],
            city["county"],
            city["latitude"],
            city["longitude"],
            city["elevation"],
            city["population"]
        )
        for city in cities
    ]

    execute_values(
        cursor,
        """
        INSERT INTO dim_city (
            city_id,
            name,
            county,
            latitude,
            longitude,
            elevation,
            population
        )
        VALUES %s

        ON CONFLICT (city_id)
        DO UPDATE SET

            name = EXCLUDED.name,
            county = EXCLUDED.county,
            latitude = EXCLUDED.latitude,
            longitude = EXCLUDED.longitude,
            elevation = EXCLUDED.elevation,
            population = EXCLUDED.population
        """,
        values
    )
    
#load date dim

def upsert_dates(cursor, dates):
    """
    Insert calendar dates into dim_date.

    Existing dates are updated instead of duplicated.
    """

    if not dates:
        return

    values = [
        (
            row["date"],
            row["year"],
            row["month"],
            row["month_name"],
            row["day_of_week"],
            row["is_weekend"],
            row["season"]
        )
        for row in dates
    ]

    execute_values(
        cursor,
        """
        INSERT INTO dim_date (
            date,
            year,
            month,
            month_name,
            day_of_week,
            is_weekend,
            season
        )
        VALUES %s

        ON CONFLICT (date)
        DO UPDATE SET

            year = EXCLUDED.year,
            month = EXCLUDED.month,
            month_name = EXCLUDED.month_name,
            day_of_week = EXCLUDED.day_of_week,
            is_weekend = EXCLUDED.is_weekend,
            season = EXCLUDED.season
        """,
        values
    )

#load weather fact


def upsert_weather(cursor, records):
    """
    Insert weather records into fact_daily_weather.

    Composite primary key:
        city_id + weather_date

    If the same town/date already exists,
    update the existing weather measurements.
    """

    if not records:
        return

    values = [
        (
            row["city_id"],
            row["weather_date"],
            row["temp_max"],
            row["temp_min"],
            row["temp_avg"],
            row["precipitation"],
            row["rain"],
            row["wind_max"],
            row["is_rainy_day"]
        )
        for row in records
    ]

    execute_values(
        cursor,
        """
        INSERT INTO fact_daily_weather (
            city_id,
            weather_date,
            temp_max,
            temp_min,
            temp_avg,
            precipitation,
            rain,
            wind_max,
            is_rainy_day
        )
        VALUES %s

        ON CONFLICT (city_id, weather_date)
        DO UPDATE SET

            temp_max = EXCLUDED.temp_max,
            temp_min = EXCLUDED.temp_min,
            temp_avg = EXCLUDED.temp_avg,
            precipitation = EXCLUDED.precipitation,
            rain = EXCLUDED.rain,
            wind_max = EXCLUDED.wind_max,
            is_rainy_day = EXCLUDED.is_rainy_day,

            loaded_at = CURRENT_TIMESTAMP
        """,
        values
    )

#insert rejected records

def insert_rejected_records(cursor, rejected, run_id):
    """
    Store invalid weather records separately.

    These records must never enter the fact table.
    """

    if not rejected:
        return

    values = [
        (
            run_id,
            row["city_name"],
            row["weather_date"],
            row["reason"],
            Json(row["raw_record"])
        )
        for row in rejected
    ]

    execute_values(
        cursor,
        """
        INSERT INTO rejected_records (
            run_id,
            city_name,
            weather_date,
            reason,
            raw_record
        )
        VALUES %s
        """,
        values
    )

#implement watermarking

def get_watermark(conn, city_id):
    """
    Get the last processed date for a town.

    Returns None when the town has never been loaded.
    """

    with conn.cursor() as cursor:

        cursor.execute(
            """
            SELECT last_date_loaded
            FROM etl_watermark
            WHERE city_id = %s
            """,
            (city_id,)
        )

        result = cursor.fetchone()

        return result[0] if result else None


def update_watermark(cursor, city_id, last_date):
    """
    Update the last processed date.

    This function is called inside the main
    database transaction.
    """

    cursor.execute(
        """
        INSERT INTO etl_watermark (
            city_id,
            last_date_loaded
        )
        VALUES (%s, %s)

        ON CONFLICT (city_id)
        DO UPDATE SET

            last_date_loaded = GREATEST(
                etl_watermark.last_date_loaded,
                EXCLUDED.last_date_loaded
            )
        """,
        (city_id, last_date)
    )
