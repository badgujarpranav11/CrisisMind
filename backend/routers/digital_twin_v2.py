"""CrisisMind 2.0 - Digital Twin City Infrastructure API Router.

Exposes endpoints for exploring the synthetic city model, simulating cascading
infrastructure impacts, and managing saved Digital Twin scenarios.
"""

from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from security import require_responder_or_admin
from pydantic import BaseModel, Field

from database import (
    get_digital_twin_scenario_by_id,
    list_digital_twin_scenarios,
    save_digital_twin_scenario,
)
from services.digital_twin_service import (
    evaluate_digital_twin_simulation,
    get_city_infrastructure_model,
)

router = APIRouter(prefix="/api/v2/digital-twin", tags=["Digital Twin City Sandbox 2.0"])


class DigitalTwinSimulateRequest(BaseModel):
    """Input parameters for Digital Twin infrastructure simulation."""
    scenario_name: str = Field(
        default="Urban Flood Sandbox Run",
        max_length=120,
        description="Descriptive scenario label.",
    )
    rainfall_mm_per_hour: float = Field(
        default=55.0,
        ge=0.0,
        le=300.0,
        description="Rainfall intensity in mm/h (0 to 300).",
    )
    water_level_meters: float = Field(
        default=1.4,
        ge=0.0,
        le=10.0,
        description="River / canal water surge in meters (0 to 10m).",
    )
    drainage_efficiency_pct: float = Field(
        default=65.0,
        ge=0.0,
        le=100.0,
        description="Operational drainage capacity percentage (0 to 100%).",
    )
    diffusion_iterations: int = Field(
        default=2,
        ge=0,
        le=5,
        description="Neighbor risk propagation steps (0 to 5).",
    )
    use_live_weather: bool = Field(
        default=False,
        description="Attach external live/cached weather telemetry to simulation results.",
    )


class SaveScenarioRequest(BaseModel):
    """Payload for persisting a simulated scenario in SQLite."""
    name: str = Field(
        ...,
        min_length=3,
        max_length=120,
        description="Unique descriptive name for the scenario.",
    )
    description: str = Field(
        default="",
        max_length=500,
        description="Optional operational notes or assumptions.",
    )
    rainfall_mm_per_hour: float = Field(ge=0.0, le=300.0)
    water_level_meters: float = Field(ge=0.0, le=10.0)
    drainage_efficiency_pct: float = Field(ge=0.0, le=100.0)
    diffusion_iterations: int = Field(ge=0, le=5)
    results_summary: dict[str, Any] = Field(
        default_factory=dict,
        description="Summary impact metrics to persist for quick review.",
    )


@router.get("/city", summary="Get Digital Twin city infrastructure topology")
def get_city_topology() -> dict[str, Any]:
    """Return the complete synthetic city model (8 zones, 11 roads, 15 infrastructure assets)."""
    return get_city_infrastructure_model()


@router.get("/weather", summary="Get current weather telemetry across Digital Twin city zones")
def get_digital_twin_weather() -> dict[str, Any]:
    """Retrieve external weather telemetry mapped across the synthetic Digital Twin demonstration zones."""
    from services.risk_prediction_service import SYNTHETIC_ZONES
    from services.weather_service import get_current_weather

    zone_weather = []
    for zid, z in SYNTHETIC_ZONES.items():
        w = get_current_weather(z.latitude, z.longitude, zone_id=zid)
        zone_weather.append({
            "zone_id": zid,
            "zone_name": z.name,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "data_status": w.get("data_status"),
            "temperature": w.get("current", {}).get("temperature"),
            "rainfall": w.get("current", {}).get("rainfall"),
            "precipitation": w.get("current", {}).get("precipitation"),
            "weather_condition": w.get("current", {}).get("weather_condition"),
            "alert": w.get("current", {}).get("alert"),
            "retrieved_at": w.get("retrieved_at"),
        })
    return {
        "status": "success",
        "city_name": "ResQGrid Metro Demonstration Basin",
        "disclaimer": "Fictional demonstration zones paired with external informational weather for research.",
        "zones": zone_weather,
    }


@router.post("/simulate", summary="Simulate city infrastructure impacts & road disruptions")
def simulate_digital_twin(
    payload: DigitalTwinSimulateRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Execute hydrological risk propagation and evaluate cascading impacts on roads and assets."""
    try:
        results = evaluate_digital_twin_simulation(
            rainfall_mmh=payload.rainfall_mm_per_hour,
            water_level_m=payload.water_level_meters,
            drainage_efficiency_pct=payload.drainage_efficiency_pct,
            diffusion_iterations=payload.diffusion_iterations,
        )
        results["scenario_name"] = payload.scenario_name

        if payload.use_live_weather:
            from services.weather_service import get_current_weather
            from services.risk_prediction_service import SYNTHETIC_ZONES
            primary_zone = SYNTHETIC_ZONES["ZONE_RIV_01"]
            weather_obs = get_current_weather(primary_zone.latitude, primary_zone.longitude, zone_id="ZONE_RIV_01")
            results["weather_context"] = {
                "source": weather_obs.get("source", "open-meteo"),
                "data_status": weather_obs.get("data_status", "live"),
                "retrieved_at": weather_obs.get("retrieved_at"),
                "observed_rainfall_mmh": weather_obs.get("current", {}).get("rainfall", 0.0),
                "temperature_c": weather_obs.get("current", {}).get("temperature"),
                "weather_condition": weather_obs.get("current", {}).get("weather_condition"),
                "alert": weather_obs.get("current", {}).get("alert"),
                "disclaimer": weather_obs.get("disclaimer"),
            }

        return results
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Digital Twin simulation error: {exc}",
        ) from exc


@router.get("/scenarios", summary="List saved Digital Twin scenarios")
def get_scenarios(limit: int = 50) -> dict[str, Any]:
    """Retrieve saved simulation scenarios from SQLite."""
    scenarios = list_digital_twin_scenarios(limit=limit)
    return {
        "status": "success",
        "count": len(scenarios),
        "scenarios": scenarios,
    }


@router.post("/scenarios", summary="Save a simulated scenario to SQLite", status_code=status.HTTP_201_CREATED)
def create_scenario(
    payload: SaveScenarioRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
) -> dict[str, Any]:
    """Persist a simulated scenario with its parameters and summary results."""
    try:
        saved = save_digital_twin_scenario(
            name=payload.name,
            rainfall_mm_per_hour=payload.rainfall_mm_per_hour,
            water_level_meters=payload.water_level_meters,
            drainage_efficiency_pct=payload.drainage_efficiency_pct,
            diffusion_iterations=payload.diffusion_iterations,
            results_summary=payload.results_summary,
            description=payload.description,
        )
        return {
            "status": "success",
            "message": "Scenario successfully saved.",
            "scenario": saved,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save scenario: {exc}",
        ) from exc


@router.get("/scenarios/{scenario_id}", summary="Get a saved scenario by ID")
def get_scenario(scenario_id: int) -> dict[str, Any]:
    """Retrieve a single saved scenario by primary key."""
    scenario = get_digital_twin_scenario_by_id(scenario_id)
    if not scenario:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Scenario with ID {scenario_id} not found.",
        )
    return {
        "status": "success",
        "scenario": scenario,
    }
