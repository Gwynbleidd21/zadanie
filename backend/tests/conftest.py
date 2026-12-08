import os

# Settings are read when weather_api.main is imported, so set test values before any test module imports it.
# A real OPENWEATHER_API_KEY (from the environment or .env) is still needed for the tests that call the live API.
os.environ.setdefault("ADMIN_TOKEN", "test-token")
