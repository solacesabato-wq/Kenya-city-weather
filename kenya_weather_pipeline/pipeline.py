
import logging
from pathlib import Path

# Create the logs directory if it doesn't exist
LOG_DIR = Path(__file__).parent / "logs"

LOG_DIR.mkdir(exist_ok=True)

# Configure logging
logging.basicConfig(
    filename=LOG_DIR / "pipeline.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)

#add pipeline imports

# pipeline.py

from datetime import date, datetime, timedelta
from uuid import uuid4

from config import CITIES, START_DATE, DELAY_DAYS

from extract import (
    geocode_city,
    fetch_weather
)

from transform import (
    transform_weather,
    build_date_dimension
)

from load import (
    get_connection,
    create_tables,
    get_existing_cities,
    get_watermark,
    upsert_cities,
    upsert_dates,
    upsert_weather,
    insert_rejected_records,
    update_watermark
)

import logging
from pathlib import Path

#create the main pipeline function

def main():

    # Generate a unique ID for this pipeline run
    run_id = uuid4()

    # Capture pipeline start time
    start_time = datetime.now()

    logger.info("Pipeline started: %s", run_id)

    # Counters for ETL reconciliation
    total_extracted = 0
    total_loaded = 0
    total_rejected = 0

    # Store data collected from all towns
    all_cities = []
    all_weather = []
    all_rejected = []

    # Track the last processed date for each town
    processed_dates = {}

    # Keep track of towns that failed extraction
    failed_cities = []

    # Historical weather is approximately five days delayed
    end_date = date.today() - timedelta(days=DELAY_DAYS)

    conn = None

    try:

        # -------------------------------------
        # STEP 1: CONNECT TO POSTGRESQL
        # -------------------------------------

        conn = get_connection()

        # Ensure all required tables exist
        create_tables(conn)

        logger.info("Database connected successfully")

        # Get towns already stored in the database
        city_cache = get_existing_cities(conn)

        # -------------------------------------
        # STEP 2: EXTRACT DATA FOR EACH TOWN
        # -------------------------------------

        for city_name in CITIES:

            try:

                logger.info(
                    "Processing city: %s",
                    city_name
                )

                # Reuse city information when already available.
                # Otherwise call the Geocoding API.
                city = city_cache.get(city_name.lower())

                if city is None:

                    city = geocode_city(city_name)

                all_cities.append(city)

                # Read the previous watermark
                watermark = get_watermark(
                    conn,
                    city["city_id"]
                )

                # First run: start from 1 January 2025
                if watermark is None:

                    start_date = date.fromisoformat(
                        START_DATE
                    )

                else:

                    # Incremental run: start the next day
                    start_date = watermark + timedelta(days=1)

                # Nothing new to extract
                if start_date > end_date:

                    logger.info(
                        "No new weather data for %s",
                        city_name
                    )

                    continue

                # Fetch historical weather
                weather_data = fetch_weather(
                    city,
                    start_date.isoformat(),
                    end_date.isoformat()
                )

                # Count the source weather dates
                daily = weather_data.get("daily", {})

                extracted_count = len(
                    daily.get("time", [])
                )

                # Update total extraction count
                total_extracted += extracted_count

                # Find the latest date returned by the API
                returned_dates = [
                    date.fromisoformat(value)
                    for value in daily.get("time", [])
                ]

                if returned_dates:

                    processed_dates[city["city_id"]] = max(
                        returned_dates
                    )

                # -------------------------------------
                # STEP 3: TRANSFORM AND VALIDATE
                # -------------------------------------

                clean_records, rejected_records, count = (
                    transform_weather(
                        city,
                        weather_data
                    )
                )
                # Save the counts for this town
                city_counts[city_name] = {
                    "extracted": count,
                    "loaded": len(clean_records),
                    "rejected": len(rejected_records)
                }
                all_weather.extend(clean_records)

                all_rejected.extend(rejected_records)

                logger.info(
                    "%s extracted=%s loaded_candidates=%s rejected=%s",
                    city_name,
                    count,
                    len(clean_records),
                    len(rejected_records)
                )

            except Exception as error:

                # Do not stop the entire pipeline because one town failed
                failed_cities.append(city_name)

                logger.exception(
                    "Failed processing %s: %s",
                    city_name,
                    error
                )

                continue

        # -------------------------------------
        # STEP 4: BUILD DATE DIMENSION
        # -------------------------------------

        weather_dates = [
            record["weather_date"]
            for record in all_weather
        ]

        date_records = build_date_dimension(
            weather_dates
        )

        # -------------------------------------
        # STEP 5: LOAD EVERYTHING IN ONE TRANSACTION
        # -------------------------------------

        with conn.cursor() as cursor:

            # Load dimensions before the fact table
            upsert_cities(cursor, all_cities)

            upsert_dates(cursor, date_records)

            # Load valid weather records
            upsert_weather(cursor, all_weather)

            # Save rejected records
            insert_rejected_records(
                cursor,
                all_rejected,
                run_id
            )

            # Update watermarks inside the transaction
            for city_id, last_date in processed_dates.items():

                update_watermark(
                    cursor,
                    city_id,
                    last_date
                )

            # Calculate load counts
            total_loaded = len(all_weather)

            total_rejected = len(all_rejected)
            
            # Store extraction and transformation counts per town
            
            city_counts = {
                city: {
                    "extracted": 0,
                    "loaded": 0,
                    "rejected": 0
                }
                for city in CITIES
            }
            

            # Determine the pipeline status
            if len(failed_cities) == len(CITIES):

                status = "FAILED"

            elif failed_cities:

                status = "PARTIAL"

            else:

                status = "SUCCESS"

            # -------------------------------------
            # STEP 6: WRITE RUN LOG
            # -------------------------------------

            end_time = datetime.now()

            cursor.execute(
                """
                INSERT INTO etl_run_log (
                    run_id,
                    start_time,
                    end_time,
                    rows_extracted,
                    rows_loaded,
                    rows_rejected,
                    status,
                    error_message
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    run_id,
                    start_time,
                    end_time,
                    total_extracted,
                    total_loaded,
                    total_rejected,
                    status,
                    ", ".join(failed_cities) if failed_cities else None
                )
            )

        # Commit all data and watermark changes together
        conn.commit()

        logger.info(
            "Pipeline completed. Status: %s",
            status
        )

        # -------------------------------------
        # STEP 7: RECONCILIATION
        # -------------------------------------
        print("\nPER-TOWN RECONCILIATION")

        for city, counts in city_counts.items():

            extracted = counts["extracted"]
            loaded = counts["loaded"]
            rejected = counts["rejected"]

            print(f"\nCity: {city}")

            print("Extracted:", extracted)
            print("Loaded:", loaded)
            print("Rejected:", rejected)

            print(
                "Balanced:",
                extracted == loaded + rejected
            )
        print("\nPIPELINE SUMMARY")

        print("Run ID:", run_id)
        
        print("Status:", status)

        print("Rows extracted:", total_extracted)

        print("Rows loaded:", total_loaded)

        print("Rows rejected:", total_rejected)

        print(
            "Reconciliation:",
            total_extracted == total_loaded + total_rejected
        )

        if failed_cities:
            print("Failed towns:", failed_cities)

    except Exception as error:

        # Roll back all uncommitted database changes
        if conn:
            conn.rollback()

        logger.exception(
            "Pipeline failed: %s",
            error
        )

        # Record failed execution separately,
        # after the failed transaction has been rolled back
        if conn:

            try:

                with conn.cursor() as cursor:

                    cursor.execute(
                        """
                        INSERT INTO etl_run_log (
                            run_id,
                            start_time,
                            end_time,
                            rows_extracted,
                            rows_loaded,
                            rows_rejected,
                            status,
                            error_message
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            run_id,
                            start_time,
                            datetime.now(),
                            total_extracted,
                            0,
                            total_rejected,
                            "FAILED",
                            str(error)[:4000]
                        )
                    )

                conn.commit()

            except Exception:

                conn.rollback()

                logger.exception(
                    "Could not save failed run log"
                )

        raise

    finally:

        if conn:
            conn.close()

        logger.info("Pipeline execution finished")


if __name__ == "__main__":

    main()
    
#implement incremental loading
date.today() - timedelta(days=5)    
