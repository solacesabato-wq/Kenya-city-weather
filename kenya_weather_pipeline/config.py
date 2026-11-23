
# config.py

# Towns we want to collect weather data for
CITIES = [
    "Nairobi",
    "Mombasa",
    "Kisumu",
    "Nakuru",
    "Eldoret"
]

# Open-Meteo API endpoints
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"

# Historical weather measurements required by the assignment
DAILY_VARIABLES = [
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
    "rain_sum",
    "wind_speed_10m_max"
]

# First date to load when there is no existing watermark
START_DATE = "2025-01-01"

# Historical weather is published approximately five days late
DELAY_DAYS = 5

# Number of retry attempts after the initial request
MAX_RETRIES = 3

# API request timeout in seconds
REQUEST_TIMEOUT = 30

# All weather records should use Nairobi time
TIMEZONE = "Africa/Nairobi"
