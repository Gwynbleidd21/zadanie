from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration, loaded from environment variables or a `.env` file."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openweather_api_key: SecretStr
    openweather_url: str = "https://api.openweathermap.org/data/2.5/weather"
    openweather_timeout_seconds: float = 5.0
    openweather_geocoding_url: str = "https://api.openweathermap.org/geo/1.0/direct"

    # Multi-day forecast: the free OpenWeather plan stops at 5 days, so daily forecasts come from Open-Meteo.
    open_meteo_url: str = "https://api.open-meteo.com/v1/forecast"
    forecast_cache_ttl_seconds: float = 30 * 60
    forecast_cache_max_entries: int = 256

    admin_token: SecretStr

    db_path: str = "weather.db"
    cors_origins: list[str] = ["http://localhost:5173"]
    debug: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # required fields come from the environment
