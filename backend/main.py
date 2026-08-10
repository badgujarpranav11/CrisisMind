from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from database import get_all_incidents, get_all_resources, get_incident_by_id, init_db, save_incident
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.emergency_analyzer import EmergencyAnalysis, extract_emergency_information
from services.image_analyzer import MAX_IMAGE_SIZE_BYTES, analyze_image, get_visual_risk_adjustment, no_image_analysis
from services.resource_recommender import recommend_resources


app = FastAPI(title="CrisisMind API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.on_event("startup")
def startup_event():
    """Ensure database tables and simulated resources are initialized on startup."""
    init_db()


class EmergencyReport(BaseModel):
    location: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=10, max_length=2000)


class SimulationRequest(BaseModel):
    incident_id: int
    people_at_risk: int | None = None
    urgency: str | None = None
    severity: str | None = None
    road_status: str | None = None
    water_condition: str | None = None
    vulnerable_people: list[str] | None = None


def build_analysis_response(location: str, description: str, image_analysis: dict) -> dict:
    """Run the established pipeline, save the incident to SQLite, and return the persisted response."""
    structured_analysis = extract_emergency_information(description)
    base_score, factors, explanation = calculate_crisis_priority(structured_analysis)
    visual_adjustment, visual_explanation = get_visual_risk_adjustment(image_analysis)
    score = min(base_score + visual_adjustment, 100)
    if visual_explanation:
        explanation.append(visual_explanation)

    recommended_resources, resource_summary = recommend_resources(structured_analysis, score)
    unpersisted_data = {
        "success": True,
        "location": location,
        "description": description,
        "disaster": structured_analysis.disaster_type,
        "severity": get_severity(score),
        "crisis_score": score,
        "factors": factors,
        "explanation": explanation,
        "recommendation": get_recommendation(score),
        "analysis": structured_analysis.to_dict(),
        "recommended_resources": recommended_resources,
        "resource_summary": resource_summary,
        "resource_data_note": "All resource locations, availability, and distances are simulated demo data.",
        "image_analysis": image_analysis,
        "visual_adjustment": visual_adjustment,
    }
    return save_incident(unpersisted_data)


@app.get("/")
def home():
    return {"message": "CrisisMind backend is running!"}


@app.get("/incidents")
def list_incidents():
    """Return all stored emergency incidents from SQLite."""
    return {"incidents": get_all_incidents()}


@app.get("/resources")
def list_resources():
    """Return stored simulated resources from SQLite."""
    return {"resources": get_all_resources()}


@app.post("/analyze-report")
def analyze_report(report: EmergencyReport):
    """Analyze a simulated urban flood report with prototype NLP rules."""
    location = report.location.strip()
    description = report.description.strip()
    return build_analysis_response(location, description, no_image_analysis())


@app.post("/analyze-report-with-image")
async def analyze_report_with_image(
    location: str = Form(min_length=2, max_length=120),
    description: str = Form(min_length=10, max_length=2000),
    image: UploadFile | None = File(default=None),
):
    """Analyze a report with an optional image while preserving JSON endpoint support."""
    image_analysis = no_image_analysis()
    if image is not None:
        allowed_content_types = {"image/jpeg", "image/png", "image/webp", "application/octet-stream"}
        if image.content_type not in allowed_content_types:
            raise HTTPException(status_code=400, detail="Upload a JPG, PNG, or WEBP image.")

        image_bytes = await image.read(MAX_IMAGE_SIZE_BYTES + 1)
        if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(status_code=400, detail="Image must be 5 MB or smaller.")
        if not image_bytes:
            raise HTTPException(status_code=400, detail="The uploaded image is empty.")

        try:
            image_analysis = analyze_image(image_bytes)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

    return build_analysis_response(location.strip(), description.strip(), image_analysis)


@app.post("/simulate")
def simulate_scenario(scenario: SimulationRequest):
    """Simulate temporary crisis scenario changes without modifying SQLite data."""
    incident = get_incident_by_id(scenario.incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail=f"Incident #{scenario.incident_id} not found.")

    baseline_analysis = incident.get("analysis", {})

    simulated_analysis = EmergencyAnalysis(
        disaster_type=incident.get("disaster", "Flood"),
        people_at_risk=scenario.people_at_risk if scenario.people_at_risk is not None else baseline_analysis.get("people_at_risk"),
        people_at_risk_estimated=baseline_analysis.get("people_at_risk_estimated", False),
        people_at_risk_unit=baseline_analysis.get("people_at_risk_unit", "people"),
        vulnerable_people=scenario.vulnerable_people if scenario.vulnerable_people is not None else baseline_analysis.get("vulnerable_people", []),
        urgency=scenario.urgency if scenario.urgency is not None else baseline_analysis.get("urgency", "Moderate"),
        severity=scenario.severity if scenario.severity is not None else baseline_analysis.get("severity", "Moderate"),
        road_status=scenario.road_status if scenario.road_status is not None else baseline_analysis.get("road_status", "Not reported"),
        water_condition=scenario.water_condition if scenario.water_condition is not None else baseline_analysis.get("water_condition", "Not reported"),
        key_risk_indicators=baseline_analysis.get("key_risk_indicators", []),
    )

    base_sim_score, sim_factors, sim_explanation = calculate_crisis_priority(simulated_analysis)
    visual_adjustment = incident.get("visual_adjustment", 0)
    sim_score = min(base_sim_score + visual_adjustment, 100)

    if visual_adjustment > 0 and "Prototype visual signal added +5 to the final priority score." not in sim_explanation:
        sim_explanation.append("Prototype visual signal added +5 to the final priority score.")

    sim_severity = get_severity(sim_score)
    sim_recommendation = get_recommendation(sim_score)
    sim_resources, sim_resource_summary = recommend_resources(simulated_analysis, sim_score)

    baseline_score = incident["crisis_score"]
    score_delta = sim_score - baseline_score

    return {
        "success": True,
        "is_simulation": True,
        "incident_id": incident["id"],
        "location": incident["location"],
        "baseline": {
            "crisis_score": baseline_score,
            "severity": incident["severity"],
            "factors": incident["factors"],
            "explanation": incident["explanation"],
            "recommendation": incident["recommendation"],
            "analysis": baseline_analysis,
            "recommended_resources": incident["recommended_resources"],
            "resource_summary": incident["resource_summary"],
        },
        "scenario": {
            "crisis_score": sim_score,
            "severity": sim_severity,
            "factors": sim_factors,
            "explanation": sim_explanation,
            "recommendation": sim_recommendation,
            "analysis": simulated_analysis.to_dict(),
            "recommended_resources": sim_resources,
            "resource_summary": sim_resource_summary,
        },
        "score_delta": score_delta,
        "severity_transition": f"{incident['severity']} → {sim_severity}",
    }


