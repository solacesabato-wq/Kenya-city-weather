
from extract import geocode_city, fetch_weather

# Test geocoding for Nairobi
nairobi = geocode_city("Nairobi")

print("CITY DETAILS:")
print(nairobi)

# Test historical weather for October 2026
weather = fetch_weather(
    nairobi,
    "2026-10-01",
    "2026-10-31"
)

print("\nRAW WEATHER DATA:")
print(weather)
