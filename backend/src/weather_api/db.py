from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from weather_api.models import Base, City

DEFAULT_CITIES = ("Prague,CZ", "Barcelona,ES", "Banff,CA", "Dubai,AE")


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


async def init_db(engine: AsyncEngine) -> None:
    # Good enough for SQLite in development. Next step: Alembic migrations, run on deploy rather than at startup.
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)


async def seed_default_cities(session: AsyncSession) -> None:
    if await session.scalar(select(func.count()).select_from(City)):
        return
    session.add_all(City(name=name) for name in DEFAULT_CITIES)
    await session.commit()
