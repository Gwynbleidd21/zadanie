import asyncio
import logging
from collections.abc import Sequence

from weather_api.cache import TTLCache
from weather_api.clients.openweather import OpenWeatherClient
from weather_api.errors import WeatherApiError
from weather_api.schemas import Units, WeatherOut

logger = logging.getLogger(__name__)

# Upper bound on concurrent provider calls when loading weather for many cities at once.
MAX_CONCURRENT_LOOKUPS = 8


class WeatherService:
    def __init__(self, client: OpenWeatherClient, cache: TTLCache[tuple[str, str], WeatherOut]) -> None:
        self._client = client
        self._cache = cache

    async def get_current(self, city: str, units: Units) -> WeatherOut:
        key = (city.lower(), units)
        if (cached := self._cache.get(key)) is not None:
            return cached
        weather = await self._client.current_weather(city, units)
        self._cache.set(key, weather)  # failures raise before this line, so they are never cached
        return weather

    async def get_current_many(self, cities: Sequence[str], units: Units) -> dict[str, WeatherOut | None]:
        """Weather for several cities concurrently. A city whose lookup fails maps to None instead of failing all."""
        semaphore = asyncio.Semaphore(MAX_CONCURRENT_LOOKUPS)

        async def lookup(city: str) -> WeatherOut | None:
            async with semaphore:
                try:
                    return await self.get_current(city, units)
                except WeatherApiError as exc:
                    logger.info("No weather for %s (%s)", city, type(exc).__name__)
                    return None

        results = await asyncio.gather(*(lookup(city) for city in cities))
        return dict(zip(cities, results, strict=True))
