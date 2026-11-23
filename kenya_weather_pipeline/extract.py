
# extraction
import requests
import time
from config import MAX_RETRIES, REQUEST_TIMEOUT


def get_json(url, params):
    """
    Reusable function for calling an API.
    Includes:
    - Request timeout
    - Error handling
    - Exponential backoff retries
    """

    for attempt in range(MAX_RETRIES + 1):

        try:

            # Send GET request to the API
            response = requests.get(
                url,
                params=params,
                timeout=REQUEST_TIMEOUT
            )

            # Raise an error for HTTP failures
            response.raise_for_status()

            # Convert JSON response into Python dictionary
            return response.json()

        except requests.RequestException as error:

            # If all attempts have failed, raise the error
            if attempt == MAX_RETRIES:
                raise RuntimeError(
                    f"API request failed after retries: {error}"
                ) from error

            # Wait 1, 2 and 4 seconds before retrying
            wait_time = 2 ** attempt

            print(
                f"API request failed. "
                f"Retrying in {wait_time} seconds..."
            )

            time.sleep(wait_time)
            
#create a GEOCODING function

from config import GEOCODING_URL

def geocode_city(city_name):
    """
    Get geographical information for a Kenyan town.

    Returns the city ID, coordinates, county,
    elevation and population.
    """

    params = {
        "name": city_name,
        "countryCode": "KE",
        "count": 1
    }

    # Call the Geocoding API
    data = get_json(GEOCODING_URL, params)

    # Extract matching locations
    results = data.get("results", [])

    # Stop if the town was not found
    if not results:
        raise ValueError(
            f"Could not find city: {city_name}"
        )

    # Select the first matching result
    city = results[0]

    # Return only the fields required by our database
    return {
        "city_id": city["id"],
        "name": city["name"],
        "county": city.get("admin1"),
        "latitude": city["latitude"],
        "longitude": city["longitude"],
        "elevation": city.get("elevation"),
        "population": city.get("population")
    }

#extract historical weather data for a town

from config import WEATHER_URL, DAILY_VARIABLES, TIMEZONE

def fetch_weather(city, start_date, end_date):
    """
    Fetch historical daily weather for a town.

    The API requires latitude and longitude,
    rather than the town name.
    """

    # Prepare the API request parameters
    params = {
        "latitude": city["latitude"],
        "longitude": city["longitude"],

        "start_date": start_date,
        "end_date": end_date,

        # Convert the required weather fields into
        # the comma-separated format expected by the API
        "daily": ",".join(DAILY_VARIABLES),

        "timezone": TIMEZONE
    }

    # Make the API request
    weather_data = get_json(WEATHER_URL, params)

    # Return the raw API response
    return weather_data
