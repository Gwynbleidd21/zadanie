from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from weather_api.errors import CityAlreadyExistsError, CityNotFoundError
from weather_api.models import City, Search


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class CityService:
    """Saved cities and search statistics. All database access for these tables goes through here."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_with_search_counts(self, search: str = "") -> list[tuple[City, int]]:
        # One query with a join, instead of one COUNT per city.
        searches = func.count(Search.id)
        query = select(City, searches).outerjoin(Search, Search.city == City.name).group_by(City.id).order_by(City.id)
        if search:
            query = query.where(City.name.ilike(f"%{_escape_like(search)}%", escape="\\"))
        rows = await self._session.execute(query)
        return [(city, count) for city, count in rows]

    async def create(self, name: str) -> City:
        existing = await self._session.scalar(select(City.id).where(func.lower(City.name) == name.lower()))
        if existing is not None:
            raise CityAlreadyExistsError(name)
        city = City(name=name)
        self._session.add(city)
        try:
            await self._session.commit()
        except IntegrityError as exc:  # lost a race with a concurrent insert
            await self._session.rollback()
            raise CityAlreadyExistsError(name) from exc
        return city

    async def delete(self, city_id: int) -> None:
        result = await self._session.execute(delete(City).where(City.id == city_id))
        if result.rowcount == 0:  # type: ignore[attr-defined]
            raise CityNotFoundError(str(city_id))
        await self._session.commit()

    async def record_search(self, city: str) -> None:
        self._session.add(Search(city=city))
        await self._session.commit()
