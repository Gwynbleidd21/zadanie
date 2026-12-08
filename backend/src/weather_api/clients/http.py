import logging
from typing import Any

import httpx2 as httpx

from weather_api.errors import UpstreamError

logger = logging.getLogger(__name__)


async def get_json(http: httpx.AsyncClient, provider: str, url: str, params: dict[str, Any]) -> Any:
    """GET a JSON document, turning every transport, status or decoding failure into `UpstreamError`."""
    try:
        response = await http.get(url, params=params)
    except httpx.HTTPError as exc:
        # Log the type only: exception messages can include the request URL, and with it the API key.
        logger.warning("%s request failed (%s)", provider, type(exc).__name__)
        raise UpstreamError(provider) from exc

    if response.is_error:
        logger.warning("%s answered %s", provider, response.status_code)
        raise UpstreamError(provider, upstream_status=response.status_code)

    try:
        return response.json()
    except ValueError as exc:
        logger.warning("%s returned invalid JSON", provider)
        raise UpstreamError(provider) from exc
