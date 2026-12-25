"""CrisisMind 2.0 - Versioned Disaster Risk Prediction API Router.

Provides endpoints for fetching synthetic demonstration zones and running
deterministic urban flood risk simulations with neighbor-based diffusion.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from security import require_responder_or_admin
from pydantic import BaseModel, Field

from services.risk_prediction_service import (
    SYNTHETIC_ZONES,
    run_zone_risk_simulation,
)

router = APIRouter(prefix="/api/v2/prediction", tags=["Disaster Risk Prediction 2.0"])


class PredictionSimulationRequest(BaseModel):
    """Input payload for zone-level risk simulation."""
    scenario_name: str = Field(
        default="Monsoon Inundation Scenario",
        description="Descriptive name of the simulated scenario.",
        max_length=120,
    )
    rainfall_mm_per_hour: float = Field(
        default=45.0,
        ge=0.0,
        le=300.0,
        description="Rainfall intensity in mm/hour (0 to 300 mm/h).",
    )
    drainage_efficiency_pct: float = Field(
        default=70.0,
        ge=0.0,
        le=100.0,
        description="Operational drainage capacity percentage (0% blocked to 100% optimal).",
    )
    water_level_meters: float = Field(
        default=1.0,
        ge=0.0,
        le=10.0,
        description="Baseline river/canal surge level in meters (0 to 10m).",
    )
    diffusion_iterations: int = Field(
        default=1,
        ge=0,
        le=5,
        description="Neighbor risk propagation steps (0 to 5).",
    )
    use_live_weather: bool = Field(
        default=False,
        description="Attach external live/cached weather context to simulation output.",
    )
    weather_zone_id: str | None = Field(
        default=None,
        max_length=50,
        description="Optional zone ID from which to retrieve external weather observation.",
    )


@router.get(
    "/zones",
    summary="List synthetic demonstration zones",
    description="Returns metadata, geographical coordinates, elevation, and neighbor topologies for all demonstration zones.",
)
def list_prediction_zones() -> dict[str, Any]:
    """Retrieve all available synthetic demonstration zones with baseline characteristics."""
    zones_list = [
        {
            "id": zone.id,
            "name": zone.name,
            "latitude": zone.latitude,
            "longitude": zone.longitude,
            "elevation_m": zone.elevation_m,
            "area_sq_km": zone.area_sq_km,
            "population_density": zone.population_density,
            "impervious_ratio": zone.impervious_ratio,
            "baseline_drainage_mmh": zone.baseline_drainage_mmh,
            "neighbors": list(zone.neighbors),
            "description": zone.description,
        }
        for zone in SYNTHETIC_ZONES.values()
    ]
    return {
        "status": "success",
        "count": len(zones_list),
        "zones": zones_list,
        "disclaimer": "Fictional demonstration zones for research and simulation.",
    }


@router.post(
    "/simulate",
    summary="Simulate zone disaster risk & diffusion",
    description="Calculates deterministic 0-100 risk indices and runs neighbor risk diffusion based on rainfall, drainage, and water level parameters.",
)
def simulate_prediction(
    payload: PredictionSimulationRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Execute risk calculation and cellular diffusion simulation."""
    try:
        result = run_zone_risk_simulation(
            rainfall_mmh=payload.rainfall_mm_per_hour,
            drainage_efficiency_pct=payload.drainage_efficiency_pct,
            water_level_m=payload.water_level_meters,
            diffusion_iterations=payload.diffusion_iterations,
        )
        result["scenario_name"] = payload.scenario_name

        if payload.use_live_weather or payload.weather_zone_id:
            from services.weather_service import get_current_weather
            target_zone = payload.weather_zone_id or "ZONE_RIV_01"
            z_info = SYNTHETIC_ZONES.get(target_zone, SYNTHETIC_ZONES["ZONE_RIV_01"])
            weather_obs = get_current_weather(z_info.latitude, z_info.longitude, zone_id=target_zone)
            result["weather_context"] = {
                "source": weather_obs.get("source", "open-meteo"),
                "data_status": weather_obs.get("data_status", "live"),
                "retrieved_at": weather_obs.get("retrieved_at"),
                "observed_rainfall_mmh": weather_obs.get("current", {}).get("rainfall", 0.0),
                "temperature_c": weather_obs.get("current", {}).get("temperature"),
                "weather_condition": weather_obs.get("current", {}).get("weather_condition"),
                "alert": weather_obs.get("current", {}).get("alert"),
                "zone_id": target_zone,
                "disclaimer": weather_obs.get("disclaimer"),
            }

        return result
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Simulation error: {exc}",
        ) from exc

