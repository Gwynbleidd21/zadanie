import datetime
import sqlite3

import requests
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from weather_api.constants import *

app = FastAPI(title="Weather API", debug=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

db = sqlite3.connect(DB_PATH, check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS cities (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, created TEXT)")
db.execute("CREATE TABLE IF NOT EXISTS searches (id INTEGER PRIMARY KEY AUTOINCREMENT, city TEXT, searched_at TEXT)")
if db.execute("SELECT COUNT(*) FROM cities").fetchone()[0] == 0:
    for c in ["Prague,CZ", "Barcelona,ES", "Banff,CA", "Dubai,AE"]:
        db.execute("INSERT INTO cities (name, created) VALUES ('%s', '%s')" % (c, datetime.datetime.now()))
    db.commit()

cache = {}


def kelvin_to_celsius(k):
    return k - 273.15


# old version, keeping just in case
# def get_weather(city):
#     res = requests.get(OPEN_WEATHER_URL, params={"q": city, "appid": OPEN_WEATHER_API_KEY, "units": "metric"})
#     return res.json()


def get_weather(city, units="metric"):
    if city in cache:
        return cache[city]

    url = OPEN_WEATHER_URL + "?q=" + city + "&appid=" + OPEN_WEATHER_API_KEY
    print("calling " + url)
    try:
        res = requests.get(url)
        data = res.json()
    except Exception as e:
        return {"error": str(e)}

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
    url = OPEN_WEATHER_URL + "?q=Prague,CZ&appid=" + OPEN_WEATHER_API_KEY
    res = requests.get(url)
    return {"status": "ok", "upstream": url, "upstream_status": res.status_code, "cached": len(cache)}


@app.get("/weather")
async def weather(city: str = None, units: str = "metric"):
    db.execute(
        "INSERT INTO searches (city, searched_at) VALUES ('" + str(city) + "', '" + str(datetime.datetime.now()) + "')"
    )
    db.commit()
    return get_weather(city, units)


@app.get("/cities")
async def cities(search: str = ""):
    rows = db.execute("SELECT id, name FROM cities WHERE name LIKE '%" + search + "%'").fetchall()
    result = []
    for row in rows:
        searches = db.execute("SELECT COUNT(*) FROM searches WHERE city = '" + row[1] + "'").fetchone()[0]
        result.append({"id": row[0], "name": row[1], "searches": searches, "weather": get_weather(row[1])})
    return result


@app.post("/cities")
async def add_city(request: Request):
    body = await request.json()
    name = body["name"]
    db.execute("INSERT INTO cities (name, created) VALUES ('%s', '%s')" % (name, datetime.datetime.now()))
    db.commit()
    return {"status": "ok"}


@app.delete("/cities/{id}")
async def delete_city(id, token: str = ""):
    if token != ADMIN_TOKEN:
        return {"error": "unauthorized"}
    db.execute("DELETE FROM cities WHERE id = " + id)
    db.commit()
    return {"status": "ok"}
