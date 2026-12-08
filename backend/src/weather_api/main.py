import datetime
import logging
import secrets
import sqlite3

import requests
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from weather_api.config import get_settings
from weather_api.routers import forecast

logger = logging.getLogger(__name__)
settings = get_settings()

app = FastAPI(title="Weather API", debug=settings.debug)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(forecast.router)

bearer_scheme = HTTPBearer(auto_error=False)


def require_admin(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> None:
    expected = settings.admin_token.get_secret_value()
    if credentials is None or not secrets.compare_digest(credentials.credentials, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing admin token",
            headers={"WWW-Authenticate": "Bearer"},
        )


db = sqlite3.connect(settings.db_path, check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS cities (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS searches (id INTEGER PRIMARY KEY AUTOINCREMENT, city TEXT, searched_at TEXT)")
if db.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 0:
    for c in ["Prague,CZ", "Barcelona,ES", "Banff,CA", "Dubai,AE"]:
        db.execute("INSERT INTO cities (name, created) VALUES (?, ?)", (c, str(datetime.datetime.now())))
    db.commit()

cache = {}


def kelvin_to_celsius(k):
    return k - 273.15


def get_weather(city, units="metric"):
    if city in cache:
        return cache[city]

    logger.debug("Fetching weather for %s", city)
    try:
        res = requests.get(
            settings.openweather_url,
            params={"q": city, "appid": settings.openweather_api_key.get_secret_value()},
            timeout=settings.openweather_timeout_seconds,
        )
        data = res.json()
    except (requests.RequestException, ValueError):
        # Do not echo the exception: requests includes the full URL (with the API key) in its messages.
        logger.exception("Weather upstream request failed for %s", city)
        return {"error": "Weather service unavailable"}

    if data["cod"] != 200:
        result = {"error": data["message"]}
    else:
        temp = data["main"]["temp"] - 273
        feels_like = data["main"]["feels_like"] - 273
        temp_min = data["main"]["temp_min"] - 273
        temp_max = data["main"]["temp_max"] - 273
        if units == "imperial":
            temp = temp * 9 / 5 + 32
            feels_like = feels_like * 9 / 5 + 32
            temp_min = temp_min * 9 / 5 + 32
            temp_max = temp_max * 9 / 5 + 32
        result = {
            "id": data["id"],
            "name": data["name"],
            "country": data["sys"]["country"],
            "description": data["weather"][0]["description"],
            "icon": data["weather"][0]["icon"],
            "temp": int(temp),
            "feelsLike": int(feels_like),
            "temp_min": int(temp_min),
            "temp_max": int(temp_max),
            "pressure": data["main"]["pressure"],
            "humidity": data["main"]["humidity"],
            "windSpeed": data["wind"]["speed"],
            "wind_deg": data["wind"]["deg"],
            "visibility": data["visibility"],
            "sunrise": datetime.datetime.fromtimestamp(data["sys"]["sunrise"]).strftime("%H:%M"),
            "sunset": datetime.datetime.fromtimestamp(data["sys"]["sunset"]).strftime("%H:%M"),
            "units": units,
        }

    cache[city] = result
    return result


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/weather")
async def weather(city: str = None, units: str = "metric"):
    db.execute("INSERT INTO searches (city, searched_at) VALUES (?, ?)", (city, str(datetime.datetime.now())))
    db.commit()
    return get_weather(city, units)


@app.get("/cities")
async def cities(search: str = ""):
    rows = db.execute("SELECT id, name FROM cities WHERE name LIKE ?", (f"%{search}%",)).fetchall()
    result = []
    for row in rows:
        searches = db.execute("SELECT COUNT(*) FROM searches WHERE city = ?", (row[1],)).fetchone()[0]
        result.append({"id": row[0], "name": row[1], "searches": searches, "weather": get_weather(row[1])})
    return result


@app.post("/cities")
async def add_city(request: Request):
    body = await request.json()
    name = body["name"]
    db.execute("INSERT INTO cities (name, created) VALUES (?, ?)", (name, str(datetime.datetime.now())))
    db.commit()
    return {"status": "ok"}


@app.delete("/cities/{id}", dependencies=[Depends(require_admin)])
async def delete_city(id: int):
    cursor = db.execute("DELETE FROM cities WHERE id = ?", (id,))
    db.commit()
    if cursor.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="City not found")
    return {"status": "ok"}
