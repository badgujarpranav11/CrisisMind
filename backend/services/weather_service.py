"""OpenWeatherMap-backed weather intelligence with a safe demo fallback."""

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlencode
from urllib.request import urlopen

try:
    from dotenv import load_dotenv
except ImportError:
    def load_dotenv(*_args: Any, **_kwargs: Any) -> bool:
        return False


load_dotenv(Path(__file__).resolve().parents[1] / ".env")

CURRENT_WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"


def mock_weather() -> dict[str, Any]:
    """Return a stable weather object whenever live weather is unavailable."""
    return {
        "temperature": 29,
        "humidity": 84,
        "wind_speed": 18,
        "rainfall": 42,
        "weather": "Heavy Rain",
        "alert": "Orange Warning",
    }


def _number(value: Any, default: float = 0) -> float:
    if isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _weather_label(weather_data: dict[str, Any], rainfall: float) -> str:
    weather_items = weather_data.get("weather")
    first_weather = weather_items[0] if isinstance(weather_items, list) and weather_items else {}
    main = str(first_weather.get("main", "Weather")).strip()
    description = str(first_weather.get("description", "")).lower()
    if "rain" in description and ("heavy" in description or rainfall >= 20):
        return "Heavy Rain"
    if main.lower() == "thunderstorm":
        return "Thunderstorm"
    return main.title() or "Weather"


def _alert(weather: str, rainfall: float, wind_speed: float) -> str:
    severe_weather = weather in {"Heavy Rain", "Thunderstorm"}
    if rainfall >= 50 or wind_speed >= 55 or (weather == "Thunderstorm" and rainfall >= 25):
        return "Red Warning"
    if rainfall >= 20 or wind_speed >= 35 or severe_weather:
        return "Orange Warning"
    if rainfall >= 5 or wind_speed >= 20:
        return "Yellow Warning"
    return "No Warning"


def get_weather_severity(weather: dict[str, Any] | None) -> str:
    """Translate the dashboard weather object into the Crisis Engine's weather scale."""
    if not isinstance(weather, dict):
        return "Low"
    alert = str(weather.get("alert", "")).lower()
    if "red" in alert:
        return "Critical"
    if "orange" in alert:
        return "High"
    if "yellow" in alert:
        return "Moderate"
    return "Low"


def get_weather(latitude: float | None, longitude: float | None) -> dict[str, Any]:
    """Fetch current conditions by coordinate, falling back without surfacing API failures."""
    api_key = os.getenv("OPENWEATHER_API_KEY")
    if not api_key or latitude is None or longitude is None:
        return mock_weather()

    try:
        query = urlencode({"lat": latitude, "lon": longitude, "appid": api_key, "units": "metric"})
        with urlopen(f"{CURRENT_WEATHER_URL}?{query}", timeout=5) as response:  # noqa: S310 - fixed HTTPS endpoint
            weather_data = json.loads(response.read().decode("utf-8"))

        main = weather_data.get("main") if isinstance(weather_data.get("main"), dict) else {}
        wind = weather_data.get("wind") if isinstance(weather_data.get("wind"), dict) else {}
        rain = weather_data.get("rain") if isinstance(weather_data.get("rain"), dict) else {}
        rainfall = _number(rain.get("1h", rain.get("3h", 0)))
        # OpenWeatherMap metric wind is metres/second; expose kilometre/hour in the UI.
        wind_speed = _number(wind.get("speed")) * 3.6
        weather = _weather_label(weather_data, rainfall)
        return {
            "temperature": round(_number(main.get("temp"))),
            "humidity": round(_number(main.get("humidity"))),
            "wind_speed": round(wind_speed),
            "rainfall": round(rainfall),
            "weather": weather,
            "alert": _alert(weather, rainfall, wind_speed),
        }
    except Exception:
        return mock_weather()
