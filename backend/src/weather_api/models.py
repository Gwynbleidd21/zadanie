import datetime as dt

from sqlalchemy import DateTime, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

CITY_NAME_MAX_LENGTH = 100


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


class Base(DeclarativeBase):
    pass


class City(Base):
    __tablename__ = "cities"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(CITY_NAME_MAX_LENGTH), unique=True)
    # Column names match the original schema so existing local databases keep working.
    created_at: Mapped[dt.datetime] = mapped_column("created", DateTime(timezone=True), default=utc_now)


class Search(Base):
    """One row per weather lookup, keyed by the city query as typed (it need not be a saved city)."""

    __tablename__ = "searches"

    id: Mapped[int] = mapped_column(primary_key=True)
    city: Mapped[str] = mapped_column(String(CITY_NAME_MAX_LENGTH), index=True)
    searched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
