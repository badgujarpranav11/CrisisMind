"""CrisisMind 3.0 - Modular Weather Intelligence & External Data Integration Service.

Integrates real-time external weather data from Open-Meteo API with:
- Local in-memory TTL caching (default 10 minutes)
- Graceful stale-data fallback on network/provider outage
- Fallback mock data clearly labeled as 'mock'
- Explicit status tracking: 'live', 'cached', 'stale', 'mock', 'unavailable'
- WMO standard weather code mapping
- Coordinate validation and zone-level spatial mapping
- Strict disclaimers preventing misrepresentation as official alerts
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import logging
import os
from pathlib import Path
import threading
import time
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

logger = logging.getLogger("crisismind.weather")

# Configuration from environment
WEATHER_PROVIDER = os.getenv("CRISIS_WEATHER_PROVIDER", "open_meteo").lower()
CACHE_TTL_SECONDS = int(os.getenv("CRISIS_WEATHER_CACHE_TTL", "600"))
REQUEST_TIMEOUT_SECONDS = int(os.getenv("CRISIS_WEATHER_TIMEOUT", "10"))
WEATHER_ENABLED = os.getenv("CRISIS_WEATHER_ENABLED", "true").lower() in ("true", "1", "yes")

OPEN_METEO_BASE_URL = "https://api.open-meteo.com/v1/forecast"

DISCLAIMER_TEXT = (
    "Weather data is external informational telemetry from Open-Meteo for simulation and "
    "decision-support research. It does NOT constitute an official meteorological warning "
    "or certified disaster forecast."
)

# WMO Weather Code Table (WMO 4677 standard)
WMO_WEATHER_MAP: dict[int, str] = {
    0: "Clear Sky",
    1: "Mainly Clear",
    2: "Partly Cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing Rime Fog",
    51: "Light Drizzle",
    53: "Moderate Drizzle",
    55: "Dense Drizzle",
    56: "Light Freezing Drizzle",
    57: "Dense Freezing Drizzle",
    61: "Slight Rain",
    63: "Moderate Rain",
    65: "Heavy Rain",
    66: "Light Freezing Rain",
    67: "Heavy Freezing Rain",
    71: "Slight Snow Fall",
    73: "Moderate Snow Fall",
    75: "Heavy Snow Fall",
    77: "Snow Grains",
    80: "Slight Rain Showers",
    81: "Moderate Rain Showers",
    82: "Violent Rain Showers",
    85: "Slight Snow Showers",
    86: "Heavy Snow Showers",
    95: "Thunderstorm",
    96: "Thunderstorm with Slight Hail",
    99: "Thunderstorm with Heavy Hail",
}

# In-memory Thread-Safe Cache
_WEATHER_CACHE: dict[str, dict[str, Any]] = {}
_CACHE_LOCK = threading.Lock()
_CACHE_STATS = {
    "hits": 0,
    "misses": 0,
    "stale_hits": 0,
    "errors": 0,
    "live_fetches": 0,
}


def _cache_key(lat: float, lon: float) -> str:
    """Generate normalized cache key rounded to ~110m (3 decimal places)."""
    return f"{round(lat, 3):.3f}_{round(lon, 3):.3f}"


def get_weather_code_description(code: int | None) -> str:
    """Translate WMO numerical weather code into a readable description."""
    if code is None:
        return "Unknown Weather"
    return WMO_WEATHER_MAP.get(int(code), "Unknown Weather")


def calculate_weather_alert(weather_label: str, rainfall_mm: float, wind_kmh: float, weather_code: int | None = None) -> str:
    """Evaluate operational weather alert level (Red, Orange, Yellow, No Warning)."""
    code = weather_code or 0
    severe_code = code in (82, 95, 96, 99)
    high_code = code in (65, 81)

    if rainfall_mm >= 50.0 or wind_kmh >= 55.0 or code in (82, 96, 99):
        return "Red Warning"
    if rainfall_mm >= 20.0 or wind_kmh >= 35.0 or high_code or severe_code or "heavy" in weather_label.lower():
        return "Orange Warning"
    if rainfall_mm >= 5.0 or wind_kmh >= 20.0 or code in (55, 63, 80):
        return "Yellow Warning"
    return "No Warning"


def mock_weather_data(latitude: float = 18.528, longitude: float = 73.874, zone_id: str | None = None) -> dict[str, Any]:
    """Controlled demo fallback data clearly labeled as mock/synthetic."""
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    return {
        "source": "demo_fallback",
        "provider": "CrisisMind Mock Weather Generator",
        "data_status": "mock",
        "retrieved_at": now_iso,
        "location": {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "zone_id": zone_id,
        },
        "current": {
            "temperature": 29.0,
            "humidity": 84,
            "precipitation": 42.0,
            "rainfall": 42.0,
            "wind_speed": 18.0,
            "weather_code": 65,
            "weather_condition": "Heavy Rain",
            "alert": "Orange Warning",
        },
        "forecast": {
            "expected_next_24h_precipitation_mm": 55.0,
            "hourly_precipitation": [
                {
                    "time": (now + timedelta(hours=1)).strftime("%Y-%m-%dT%H:00"),
                    "hour": 1,
                    "precipitation_mm": 12.0,
                },
                {
                    "time": (now + timedelta(hours=2)).strftime("%Y-%m-%dT%H:00"),
                    "hour": 2,
                    "precipitation_mm": 18.0,
                },
                {
                    "time": (now + timedelta(hours=3)).strftime("%Y-%m-%dT%H:00"),
                    "hour": 3,
                    "precipitation_mm": 15.0,
                },
                {
                    "time": (now + timedelta(hours=4)).strftime("%Y-%m-%dT%H:00"),
                    "hour": 4,
                    "precipitation_mm": 10.0,
                },
            ],
        },
        "disclaimer": DISCLAIMER_TEXT,
    }


def fetch_open_meteo_live(latitude: float, longitude: float) -> dict[str, Any]:
    """Execute live HTTP GET request to Open-Meteo API.
    
    Raises URLError, HTTPError, TimeoutError, or ValueError on failure.
    """
    params = {
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,weather_code,wind_speed_10m",
        "hourly": "precipitation,temperature_2m,weather_code",
        "forecast_days": 2,
        "timezone": "UTC",
    }
    url = f"{OPEN_METEO_BASE_URL}?{urlencode(params)}"
    req = Request(url, headers={"User-Agent": "CrisisMind-Emergency-Decision-Support/3.0"})

    with urlopen(req, timeout=REQUEST_TIMEOUT_SECONDS) as resp:
        if resp.status != 200:
            raise HTTPError(url, resp.status, f"Open-Meteo returned HTTP {resp.status}", resp.headers, None)
        raw_bytes = resp.read()
        data = json.loads(raw_bytes.decode("utf-8"))

    if not isinstance(data, dict) or "current" not in data:
        raise ValueError("Malformed response from Open-Meteo: missing 'current' block")

    return data


def parse_open_meteo_response(
    data: dict[str, Any],
    latitude: float,
    longitude: float,
    zone_id: str | None = None,
    data_status: str = "live",
    retrieved_at: str | None = None,
) -> dict[str, Any]:
    """Normalize raw Open-Meteo payload into CrisisMind 3.0 schema."""
    curr = data.get("current", {})
    temp = curr.get("temperature_2m")
    humidity = curr.get("relative_humidity_2m")
    precip = curr.get("precipitation", 0.0)
    rain = curr.get("rain", precip)
    code = curr.get("weather_code")
    wind = curr.get("wind_speed_10m", 0.0)

    weather_desc = get_weather_code_description(code)
    rainfall_val = float(rain) if rain is not None else 0.0
    wind_val = float(wind) if wind is not None else 0.0
    alert_level = calculate_weather_alert(weather_desc, rainfall_val, wind_val, weather_code=code)

    # Hourly forecast parsing (next 24 hours)
    hourly = data.get("hourly", {})
    hourly_precip = hourly.get("precipitation", [])
    hourly_times = hourly.get("time", [])
    forecast_points: list[dict[str, Any]] = []
    expected_24h_sum = 0.0

    if isinstance(hourly_precip, list) and isinstance(hourly_times, list):
        limit = min(24, len(hourly_precip), len(hourly_times))
        for idx in range(limit):
            p_val = float(hourly_precip[idx]) if hourly_precip[idx] is not None else 0.0
            expected_24h_sum += p_val
            forecast_points.append({
                "time": hourly_times[idx],
                "precipitation_mm": round(p_val, 2),
            })

    timestamp = retrieved_at or datetime.now(timezone.utc).isoformat()

    return {
        "source": "open-meteo",
        "provider": "Open-Meteo Weather Forecast API",
        "data_status": data_status,
        "retrieved_at": timestamp,
        "location": {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "zone_id": zone_id,
        },
        "current": {
            "temperature": round(float(temp), 1) if temp is not None else None,
            "humidity": round(int(humidity)) if humidity is not None else None,
            "precipitation": round(float(precip), 2) if precip is not None else 0.0,
            "rainfall": round(rainfall_val, 2),
            "wind_speed": round(wind_val, 1),
            "weather_code": int(code) if code is not None else None,
            "weather_condition": weather_desc,
            "alert": alert_level,
        },
        "forecast": {
            "expected_next_24h_precipitation_mm": round(expected_24h_sum, 2),
            "hourly_precipitation": forecast_points,
        },
        "disclaimer": DISCLAIMER_TEXT,
    }


def get_current_weather(
    latitude: float,
    longitude: float,
    zone_id: str | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Retrieve current weather conditions with caching and fallback.
    
    1. Check cache: return if within TTL and not force_refresh.
    2. Try live Open-Meteo fetch: if successful, update cache and return 'live'.
    3. On failure:
       - Check cache for stale data -> return 'stale' with original retrieved_at.
       - If no cache exists -> return 'mock' demo fallback clearly labeled.
    """
    if latitude < -90.0 or latitude > 90.0:
        raise ValueError(f"Invalid latitude {latitude}. Must be between -90.0 and 90.0 degrees.")
    if longitude < -180.0 or longitude > 180.0:
        raise ValueError(f"Invalid longitude {longitude}. Must be between -180.0 and 180.0 degrees.")

    if not WEATHER_ENABLED:
        logger.info("Weather integration disabled by CRISIS_WEATHER_ENABLED. Returning fallback.")
        return mock_weather_data(latitude, longitude, zone_id=zone_id)

    key = _cache_key(latitude, longitude)
    now = time.time()

    # Step 1: Check cache
    with _CACHE_LOCK:
        cached = _WEATHER_CACHE.get(key)
        if cached and not force_refresh:
            age = now - cached["cached_at"]
            if age <= CACHE_TTL_SECONDS:
                _CACHE_STATS["hits"] += 1
                result = dict(cached["data"])
                result["data_status"] = "cached"
                result["location"]["zone_id"] = zone_id or result["location"].get("zone_id")
                return result

    # Step 2: Live Fetch
    try:
        raw_data = fetch_open_meteo_live(latitude, longitude)
        parsed = parse_open_meteo_response(
            raw_data,
            latitude=latitude,
            longitude=longitude,
            zone_id=zone_id,
            data_status="live",
        )
        with _CACHE_LOCK:
            _WEATHER_CACHE[key] = {
                "data": parsed,
                "raw": raw_data,
                "cached_at": now,
            }
            _CACHE_STATS["live_fetches"] += 1
            _CACHE_STATS["misses"] += 1
        return parsed
    except Exception as exc:
        logger.warning("Live weather fetch failed for (%s, %s): %s", latitude, longitude, exc)
        with _CACHE_LOCK:
            _CACHE_STATS["errors"] += 1

            # Step 3A: Stale cache fallback
            if key in _WEATHER_CACHE:
                _CACHE_STATS["stale_hits"] += 1
                stale_entry = dict(_WEATHER_CACHE[key]["data"])
                stale_entry["data_status"] = "stale"
                stale_entry["note"] = f"Using stale cached observation from {_WEATHER_CACHE[key]['data']['retrieved_at']}. Live provider currently unreachable."
                stale_entry["location"]["zone_id"] = zone_id or stale_entry["location"].get("zone_id")
                return stale_entry

    # Step 3B: No-cache fallback -> return mock data
    logger.info("No cached weather available for (%s, %s). Returning labeled mock fallback.", latitude, longitude)
    fallback = mock_weather_data(latitude, longitude, zone_id=zone_id)
    fallback["note"] = "Live weather provider is unreachable and no cached observation was found. Displaying prototype demonstration values."
    return fallback


def get_weather_forecast(
    latitude: float,
    longitude: float,
    zone_id: str | None = None,
    hours: int = 24,
) -> dict[str, Any]:
    """Retrieve multi-hour precipitation forecast for coordinate."""
    weather = get_current_weather(latitude, longitude, zone_id=zone_id)
    forecast_info = weather.get("forecast", {})
    hourly_list = forecast_info.get("hourly_precipitation", [])

    return {
        "source": weather["source"],
        "data_status": weather["data_status"],
        "retrieved_at": weather["retrieved_at"],
        "location": weather["location"],
        "hours_requested": hours,
        "expected_precipitation_sum_mm": forecast_info.get("expected_next_24h_precipitation_mm", 0.0),
        "hourly_forecast": hourly_list[:max(1, min(hours, 72))],
        "disclaimer": DISCLAIMER_TEXT,
    }


def get_weather_service_status() -> dict[str, Any]:
    """Return operational metadata and telemetry for weather integration."""
    with _CACHE_LOCK:
        cached_count = len(_WEATHER_CACHE)
        stats_copy = dict(_CACHE_STATS)

    return {
        "status": "online" if WEATHER_ENABLED else "disabled",
        "provider": WEATHER_PROVIDER,
        "weather_enabled": WEATHER_ENABLED,
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "timeout_seconds": REQUEST_TIMEOUT_SECONDS,
        "cached_locations_count": cached_count,
        "cache_stats": stats_copy,
        "disclaimer": DISCLAIMER_TEXT,
    }


def clear_weather_cache() -> None:
    """Clear in-memory weather cache (used primarily for test isolation)."""
    with _CACHE_LOCK:
        _WEATHER_CACHE.clear()
        for k in _CACHE_STATS:
            _CACHE_STATS[k] = 0


# ==============================================================================
# Backward Compatibility Wrappers (Used by legacy analysis and triage services)
# ==============================================================================

def mock_weather() -> dict[str, Any]:
    """Legacy compatibility function returning legacy dict structure."""
    return {
        "temperature": 29,
        "humidity": 84,
        "wind_speed": 18,
        "rainfall": 42,
        "weather": "Heavy Rain",
        "alert": "Orange Warning",
        "data_status": "mock",
    }


def get_weather_severity(weather: dict[str, Any] | None) -> str:
    """Translate weather alert into Crisis Engine severity scale."""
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
    """Legacy entrypoint compatible with analysis.py and crisis_engine.py."""
    if latitude is None or longitude is None:
        return mock_weather()

    try:
        res = get_current_weather(float(latitude), float(longitude))
        curr = res.get("current", {})
        return {
            "temperature": curr.get("temperature", 25),
            "humidity": curr.get("humidity", 60),
            "wind_speed": curr.get("wind_speed", 10),
            "rainfall": curr.get("rainfall", 0),
            "weather": curr.get("weather_condition", "Weather"),
            "alert": curr.get("alert", "No Warning"),
            "data_status": res.get("data_status", "live"),
            "source": res.get("source", "open-meteo"),
            "retrieved_at": res.get("retrieved_at"),
        }
    except Exception as exc:
        logger.debug("Legacy get_weather fallback triggered: %s", exc)
        return mock_weather()
