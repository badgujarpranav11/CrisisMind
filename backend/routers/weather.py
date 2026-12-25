"""CrisisMind 3.0 - Weather Intelligence API Router (Phase 2).

Provides versioned endpoints for:
1. Current weather observations and live external Open-Meteo telemetry.
2. Short-term precipitation forecasts and expected rainfall accumulation.
3. Weather service health, cache statistics, and provider status.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from security import check_rate_limit, weather_rate_limiter
from services.risk_prediction_service import SYNTHETIC_ZONES
from services.weather_service import (
    DISCLAIMER_TEXT,
    get_current_weather,
    get_weather_forecast,
    get_weather_service_status,
)

logger = logging.getLogger("crisismind.weather_router")

router = APIRouter(prefix="/api/v3/weather", tags=["Weather Intelligence 3.0"])


# ==============================================================================
# Pydantic Schemas
# ==============================================================================

class WeatherLocation(BaseModel):
    latitude: float
    longitude: float
    zone_id: str | None = None
    zone_name: str | None = None


class CurrentWeatherMetrics(BaseModel):
    temperature: float | None = None
    humidity: int | None = None
    precipitation: float = 0.0
    rainfall: float = 0.0
    wind_speed: float = 0.0
    weather_code: int | None = None
    weather_condition: str = "Unknown"
    alert: str = "No Warning"


class HourlyForecastPoint(BaseModel):
    time: str
    precipitation_mm: float


class WeatherForecastBlock(BaseModel):
    expected_next_24h_precipitation_mm: float = 0.0
    hourly_precipitation: list[HourlyForecastPoint] = Field(default_factory=list)


class CurrentWeatherResponse(BaseModel):
    source: str
    provider: str
    data_status: str  # 'live', 'cached', 'stale', 'mock', 'unavailable'
    retrieved_at: str
    location: WeatherLocation
    current: CurrentWeatherMetrics
    forecast: WeatherForecastBlock | None = None
    note: str | None = None
    disclaimer: str


class WeatherForecastResponse(BaseModel):
    source: str
    data_status: str
    retrieved_at: str
    location: WeatherLocation
    hours_requested: int
    expected_precipitation_sum_mm: float
    hourly_forecast: list[dict[str, Any]]
    disclaimer: str


class WeatherStatusResponse(BaseModel):
    status: str
    provider: str
    weather_enabled: bool
    cache_ttl_seconds: int
    timeout_seconds: int
    cached_locations_count: int
    cache_stats: dict[str, int]
    disclaimer: str


def _resolve_coordinates(
    latitude: float | None,
    longitude: float | None,
    zone_id: str | None,
) -> tuple[float, float, str | None, str | None]:
    """Helper to resolve coordinates from direct input or synthetic zone ID."""
    # Handle direct test calls where Query object defaults may be passed
    lat_val = None if hasattr(latitude, "default") else latitude
    lon_val = None if hasattr(longitude, "default") else longitude
    zid_val = None if hasattr(zone_id, "default") else (zone_id.strip() if isinstance(zone_id, str) and zone_id.strip() else None)

    zone_name: str | None = None

    if zid_val:
        zone = SYNTHETIC_ZONES.get(zid_val)
        if not zone:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Zone '{zid_val}' not found in synthetic city topology. Supported zones: {', '.join(sorted(SYNTHETIC_ZONES.keys()))}",
            )
        lat_val = zone.latitude
        lon_val = zone.longitude
        zone_name = zone.name

    if lat_val is None or lon_val is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Must provide either 'zone_id' or both 'latitude' and 'longitude' coordinates.",
        )

    try:
        f_lat = float(lat_val)
        f_lon = float(lon_val)
    except (TypeError, ValueError) as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid coordinate format: {err}",
        ) from err

    if f_lat < -90.0 or f_lat > 90.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Latitude {f_lat} is out of bounds. Must be between -90.0 and 90.0 degrees.",
        )
    if f_lon < -180.0 or f_lon > 180.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Longitude {f_lon} is out of bounds. Must be between -180.0 and 180.0 degrees.",
        )

    return f_lat, f_lon, zid_val, zone_name


# ==============================================================================
# Endpoints
# ==============================================================================

@router.get(
    "/current",
    response_model=CurrentWeatherResponse,
    summary="Get current weather conditions by coordinates or zone",
    description="Returns current temperature, humidity, precipitation, rainfall, wind speed, weather condition, alert level, and data freshness metadata.",
)
def get_current_weather_endpoint(
    latitude: float | None = Query(default=None, ge=-90.0, le=90.0, description="Latitude in decimal degrees (-90 to +90)"),
    longitude: float | None = Query(default=None, ge=-180.0, le=180.0, description="Longitude in decimal degrees (-180 to +180)"),
    zone_id: str | None = Query(default=None, max_length=50, description="Optional synthetic zone ID (e.g. ZONE_RIV_01)"),
    force_refresh: bool = Query(default=False, description="Bypass cache and force fresh provider fetch"),
    _rate_limit: None = Depends(check_rate_limit(weather_rate_limiter)),
) -> dict[str, Any]:
    """Retrieve current weather observation with caching and fallback."""
    lat, lon, zid, zname = _resolve_coordinates(latitude, longitude, zone_id)

    # Coerce force_refresh if called directly with FastAPI Query default
    refresh_val = False if hasattr(force_refresh, "default") else bool(force_refresh)

    try:
        result = get_current_weather(
            latitude=lat,
            longitude=lon,
            zone_id=zid,
            force_refresh=refresh_val,
        )
        if zname:
            result["location"]["zone_name"] = zname
        return result
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)) from val_err
    except Exception as exc:
        logger.exception("Unexpected error in get_current_weather_endpoint: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while resolving weather telemetry.",
        ) from exc


@router.get(
    "/forecast",
    response_model=WeatherForecastResponse,
    summary="Get precipitation forecast for coordinates or zone",
    description="Returns expected multi-hour precipitation sum and hourly rain accumulation projections.",
)
def get_weather_forecast_endpoint(
    latitude: float | None = Query(default=None, ge=-90.0, le=90.0, description="Latitude in decimal degrees"),
    longitude: float | None = Query(default=None, ge=-180.0, le=180.0, description="Longitude in decimal degrees"),
    zone_id: str | None = Query(default=None, max_length=50, description="Optional synthetic zone ID"),
    hours: int = Query(default=24, ge=1, le=72, description="Forecast horizon in hours (1-72)"),
    _rate_limit: None = Depends(check_rate_limit(weather_rate_limiter)),
) -> dict[str, Any]:
    """Retrieve short-term precipitation forecast."""
    lat, lon, zid, zname = _resolve_coordinates(latitude, longitude, zone_id)
    hours_val = 24 if hasattr(hours, "default") else max(1, min(int(hours), 72))

    try:
        result = get_weather_forecast(
            latitude=lat,
            longitude=lon,
            zone_id=zid,
            hours=hours_val,
        )
        if zname:
            result["location"]["zone_name"] = zname
        return result
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(val_err)) from val_err
    except Exception as exc:
        logger.exception("Unexpected error in get_weather_forecast_endpoint: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while resolving weather forecast telemetry.",
        ) from exc


@router.get(
    "/status",
    response_model=WeatherStatusResponse,
    summary="Get weather service health and cache telemetry",
    description="Returns operational status of the weather module, cache hit/miss rates, and active provider configuration.",
)
def get_weather_status_endpoint() -> dict[str, Any]:
    """Retrieve health and telemetry of the weather service."""
    return get_weather_service_status()
