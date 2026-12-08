from weather_api.cache import TTLCache
from weather_api.clients.open_meteo import OpenMeteoClient
from weather_api.clients.openweather import OpenWeatherClient
from weather_api.schemas import ForecastOut, Units


class ForecastService:
    """Daily forecast: geocode with OpenWeather (same city naming as the rest of the API), forecast from Open-Meteo."""

    def __init__(
        self,
        geocoder: OpenWeatherClient,
        forecaster: OpenMeteoClient,
        cache: TTLCache[tuple[str, int, str], ForecastOut],
    ) -> None:
        self._geocoder = geocoder
        self._forecaster = forecaster
        self._cache = cache

    async def get_forecast(self, city: str, days: int, units: Units) -> ForecastOut:
        key = (city.lower(), days, units)
        if (cached := self._cache.get(key)) is not None:
            return cached

        location = await self._geocoder.geocode(city)
        daily = await self._forecaster.daily_forecast(location.latitude, location.longitude, days, units)
        forecast = ForecastOut(
            city=location.name,
            country=location.country,
            latitude=location.latitude,
            longitude=location.longitude,
            timezone=daily.timezone,
            units=units,
            days=daily.days,
        )
        self._cache.set(key, forecast)
        return forecast
