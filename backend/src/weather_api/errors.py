"""Domain errors and their mapping to HTTP responses.

Services raise these; routers stay free of try/except, and every endpoint maps the same failure the same way.
"""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class WeatherApiError(Exception):
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR
    detail = "Internal error"


class CityNotFoundError(WeatherApiError):
    status_code = status.HTTP_404_NOT_FOUND
    detail = "City not found"


class CityAlreadyExistsError(WeatherApiError):
    status_code = status.HTTP_409_CONFLICT
    detail = "City already exists"


class UpstreamError(WeatherApiError):
    """A weather provider failed, timed out, or answered with something we cannot use."""

    status_code = status.HTTP_502_BAD_GATEWAY
    detail = "Weather provider unavailable"

    def __init__(self, provider: str, upstream_status: int | None = None) -> None:
        super().__init__(provider)
        self.provider = provider
        self.upstream_status = upstream_status


async def _handle_weather_api_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, WeatherApiError)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(WeatherApiError, _handle_weather_api_error)
