from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, status

from weather_api.dependencies import CityServiceDep, WeatherServiceDep
from weather_api.schemas import CityIn, CityOut, CityWithWeatherOut, Units
from weather_api.security import require_admin

router = APIRouter(prefix="/cities", tags=["cities"])


@router.get("")
async def list_cities(
    cities: CityServiceDep,
    weather: WeatherServiceDep,
    search: Annotated[str, Query(max_length=100, description="Case-insensitive substring of the city name")] = "",
    units: Units = "metric",
) -> list[CityWithWeatherOut]:
    rows = await cities.list_with_search_counts(search)
    weather_by_city = await weather.get_current_many([city.name for city, _ in rows], units)
    return [
        CityWithWeatherOut(
            id=city.id,
            name=city.name,
            created_at=city.created_at,
            searches=searches,
            weather=weather_by_city[city.name],
        )
        for city, searches in rows
    ]


@router.post("", status_code=status.HTTP_201_CREATED, responses={409: {"description": "City already exists"}})
async def add_city(body: CityIn, cities: CityServiceDep) -> CityOut:
    city = await cities.create(body.name)
    return CityOut.model_validate(city)


@router.delete(
    "/{city_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
    responses={401: {"description": "Invalid or missing admin token"}, 404: {"description": "City not found"}},
)
async def delete_city(city_id: Annotated[int, Path(ge=1)], cities: CityServiceDep) -> None:
    await cities.delete(city_id)
