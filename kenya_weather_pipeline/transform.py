# reshaping columns into rows
# transform.py

from datetime import date
from itertools import zip_longest

def round_value(value):
    """
    Round numerical weather measurements
    to one decimal place.
    """

    if value is None:
        return None

    return round(float(value), 1)


def transform_weather(city, weather_data):
    """
    Convert column-based API data into daily records.

    Also derives average temperature and rainy-day flag.

    Returns:
        clean_records
        rejected_records
        extracted_count
    """

    daily = weather_data.get("daily", {})

    # Get the individual weather columns
    dates = daily.get("time", [])

    max_temps = daily.get("temperature_2m_max", [])
    min_temps = daily.get("temperature_2m_min", [])

    precipitation = daily.get("precipitation_sum", [])
    rain = daily.get("rain_sum", [])

    wind = daily.get("wind_speed_10m_max", [])

    clean_records = []
    rejected_records = []

    # Keep track of dates already encountered
    seen_dates = set()

    # Combine the separate API columns into daily records.
    # zip_longest allows us to detect missing values
    # instead of silently dropping incomplete records.
    weather_rows = zip_longest(
        dates,
        max_temps,
        min_temps,
        precipitation,
        rain,
        wind,
        fillvalue=None
    )

    for row in weather_rows:

        (
            weather_date,
            temp_max,
            temp_min,
            precip,
            rain_value,
            wind_max
        ) = row

        # Build a dictionary for the current day
        record = {
            "city_id": city["city_id"],
            "city_name": city["name"],
            "weather_date": weather_date,
            "temp_max": round_value(temp_max),
            "temp_min": round_value(temp_min),
            "precipitation": round_value(precip),
            "rain": round_value(rain_value),
            "wind_max": round_value(wind_max)
        }

        reason = None

        # Rule 1: Required values must be present
        required_values = [
            record["weather_date"],
            record["temp_max"],
            record["temp_min"],
            record["precipitation"],
            record["rain"],
            record["wind_max"]
        ]

        if any(value is None for value in required_values):
            reason = "A required value is missing"

        else:

            # Convert the date string into a Python date
            try:
                parsed_date = date.fromisoformat(
                    record["weather_date"]
                )

            except (ValueError, TypeError):
                reason = "Invalid weather date"

            # Rule 2: Maximum temperature cannot be below minimum
            if reason is None and record["temp_max"] < record["temp_min"]:
                reason = "Maximum temperature is below minimum"

            # Rule 3: Temperature must be between -5 and 50
            if reason is None:
                temperatures = [
                    record["temp_max"],
                    record["temp_min"]
                ]

                if any(
                    temp < -5 or temp > 50
                    for temp in temperatures
                ):
                    reason = "Temperature outside -5 to 50 Celsius"

            # Rule 4: Precipitation cannot be negative
            if reason is None and record["precipitation"] < 0:
                reason = "Negative precipitation"

            # Rule 5: No duplicate town and date
            if reason is None:
                duplicate_key = (
                    record["city_id"],
                    parsed_date
                )

                if duplicate_key in seen_dates:
                    reason = "Duplicate town and date in batch"

                else:
                    seen_dates.add(duplicate_key)

        # Store rejected records separately
        if reason:

            rejected_records.append({
                "city_name": city["name"],
                "weather_date": weather_date,
                "reason": reason,
                "raw_record": record
            })

        else:

            # Calculate average temperature
            record["temp_avg"] = round(
                (record["temp_max"] + record["temp_min"]) / 2,
                1
            )

            # A rainy day has precipitation >= 1 mm
            record["is_rainy_day"] = (
                record["precipitation"] >= 1
            )

            record["weather_date"] = parsed_date

            clean_records.append(record)

    return clean_records, rejected_records, len(dates)

# Build a date dimension for the weather records

def build_date_dimension(weather_dates):
    """
    Build calendar attributes for each unique date.

    Kenyan seasons:
    March-May       = Long rains
    October-December = Short rains
    Other months    = Dry season
    """

    date_records = []

    # Remove duplicate dates
    unique_dates = sorted(set(weather_dates))

    for current_date in unique_dates:

        month = current_date.month

        # Determine the Kenyan rainy season
        if month in [3, 4, 5]:
            season = "Long rains"

        elif month in [10, 11, 12]:
            season = "Short rains"

        else:
            season = "Dry season"

        date_records.append({

            "date": current_date,

            "year": current_date.year,

            "month": month,

            "month_name": current_date.strftime("%B"),

            "day_of_week": current_date.strftime("%A"),

            "is_weekend": current_date.weekday() >= 5,

            "season": season

        })

    return date_records
