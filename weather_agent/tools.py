"""Open-Meteo weather tools — no API key required."""

import requests

_GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_AQI_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

_WMO = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Foggy", 48: "Icy fog",
    51: "Light drizzle", 53: "Drizzle", 55: "Heavy drizzle",
    61: "Light rain", 63: "Rain", 65: "Heavy rain",
    71: "Light snow", 73: "Snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Light showers", 81: "Showers", 82: "Heavy showers",
    85: "Snow showers", 86: "Heavy snow showers",
    95: "Thunderstorm", 96: "Thunderstorm with hail", 99: "Severe thunderstorm",
}

_WIND_DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]


def _geocode(city: str) -> dict:
    resp = requests.get(_GEO_URL, params={"name": city, "count": 1, "language": "en", "format": "json"}, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("results"):
        raise ValueError(f"City '{city}' not found.")
    return data["results"][0]


def _wind_dir(degrees: float) -> str:
    return _WIND_DIRS[round(degrees / 45) % 8]


def _dewpoint(temp_c: float, rh: float) -> float:
    import math
    return round((243.04 * (math.log(rh / 100) + (17.625 * temp_c) / (243.04 + temp_c))) /
                 (17.625 - (math.log(rh / 100) + (17.625 * temp_c) / (243.04 + temp_c))), 1)


def get_current_weather(city: str) -> dict:
    """
    Get current weather conditions for any city.

    Args:
        city: City name, e.g. "Paris", "New York", "Tokyo"

    Returns:
        dict with temperature, humidity, wind, pressure, visibility, and conditions.
    """
    loc = _geocode(city)
    lat, lon = loc["latitude"], loc["longitude"]

    resp = requests.get(_FORECAST_URL, params={
        "latitude": lat, "longitude": lon,
        "current": ",".join([
            "temperature_2m", "relative_humidity_2m", "apparent_temperature",
            "weather_code", "wind_speed_10m", "wind_direction_10m",
            "surface_pressure", "visibility",
        ]),
        "wind_speed_unit": "kmh",
        "timezone": "auto",
    }, timeout=10)
    resp.raise_for_status()
    cur = resp.json()["current"]

    temp = round(cur["temperature_2m"], 1)
    rh = cur["relative_humidity_2m"]

    return {
        "city": f"{loc['name']}, {loc.get('country', '')}",
        "latitude": round(lat, 4),
        "longitude": round(lon, 4),
        "temperature_c": temp,
        "feels_like_c": round(cur["apparent_temperature"], 1),
        "conditions": _WMO.get(cur["weather_code"], "Unknown"),
        "humidity_percent": rh,
        "dewpoint_c": _dewpoint(temp, rh),
        "wind_speed_kmh": round(cur["wind_speed_10m"]),
        "wind_direction": _wind_dir(cur["wind_direction_10m"]),
        "pressure_hpa": round(cur["surface_pressure"]),
        "visibility_km": round(cur["visibility"] / 1000, 1),
        "observed_at": cur["time"],
    }


def get_forecast(city: str) -> dict:
    """
    Get the 7-day daily weather forecast for any city.

    Args:
        city: City name, e.g. "London", "Sydney"

    Returns:
        dict with a 'days' list containing high/low temps, conditions, UV index,
        sunrise/sunset times, and precipitation probability for each day.
    """
    loc = _geocode(city)
    lat, lon = loc["latitude"], loc["longitude"]

    resp = requests.get(_FORECAST_URL, params={
        "latitude": lat, "longitude": lon,
        "daily": ",".join([
            "weather_code", "temperature_2m_max", "temperature_2m_min",
            "sunrise", "sunset", "uv_index_max", "precipitation_probability_max",
            "precipitation_sum",
        ]),
        "wind_speed_unit": "kmh",
        "timezone": "auto",
        "forecast_days": 7,
    }, timeout=10)
    resp.raise_for_status()
    daily = resp.json()["daily"]

    days = []
    for i, date in enumerate(daily["time"]):
        days.append({
            "date": date,
            "conditions": _WMO.get(daily["weather_code"][i], "Unknown"),
            "high_c": round(daily["temperature_2m_max"][i], 1),
            "low_c": round(daily["temperature_2m_min"][i], 1),
            "uv_index": round(daily["uv_index_max"][i], 1),
            "precipitation_probability_percent": daily["precipitation_probability_max"][i],
            "precipitation_mm": round(daily["precipitation_sum"][i], 1),
            "sunrise": daily["sunrise"][i].split("T")[1],
            "sunset": daily["sunset"][i].split("T")[1],
        })

    return {
        "city": f"{loc['name']}, {loc.get('country', '')}",
        "days": days,
    }


def get_hourly(city: str) -> dict:
    """
    Get the next 12-hour forecast and air quality index for any city.

    Args:
        city: City name, e.g. "Berlin", "Mumbai"

    Returns:
        dict with 'hours' list (temp, conditions, rain probability per hour)
        and 'air_quality' with the current European AQI value and label.
    """
    loc = _geocode(city)
    lat, lon = loc["latitude"], loc["longitude"]

    weather_resp = requests.get(_FORECAST_URL, params={
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m",
        "hourly": "temperature_2m,precipitation_probability,weather_code",
        "wind_speed_unit": "kmh",
        "timezone": "auto",
        "forecast_days": 2,
    }, timeout=10)
    weather_resp.raise_for_status()
    data = weather_resp.json()

    current_time = data["current"]["time"]
    hourly = data["hourly"]
    try:
        cur_idx = hourly["time"].index(current_time)
    except ValueError:
        cur_idx = 0

    hours = []
    for i in range(cur_idx, min(cur_idx + 12, len(hourly["time"]))):
        hours.append({
            "time": hourly["time"][i].split("T")[1],
            "temperature_c": round(hourly["temperature_2m"][i], 1),
            "conditions": _WMO.get(hourly["weather_code"][i], "Unknown"),
            "precipitation_probability_percent": hourly["precipitation_probability"][i] or 0,
        })

    aqi_resp = requests.get(_AQI_URL, params={
        "latitude": lat, "longitude": lon,
        "current": "european_aqi",
    }, timeout=10)
    aqi_resp.raise_for_status()
    aqi_val = aqi_resp.json().get("current", {}).get("european_aqi", 0)
    aqi_label = (
        "Good" if aqi_val <= 20 else
        "Fair" if aqi_val <= 40 else
        "Moderate" if aqi_val <= 60 else
        "Poor" if aqi_val <= 80 else
        "Very Poor"
    )

    return {
        "city": f"{loc['name']}, {loc.get('country', '')}",
        "hours": hours,
        "air_quality": {"aqi": aqi_val, "label": aqi_label},
    }
