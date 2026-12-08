from fastapi import APIRouter

from weather_api.schemas import HealthOut

router = APIRouter(tags=["health"])


@router.get("/health")
async def health() -> HealthOut:
    """Liveness probe. Deliberately does not call upstream providers."""
    return HealthOut()
