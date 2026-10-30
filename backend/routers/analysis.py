"""Analysis endpoints for emergency text reports and uploaded images."""

import re
import secrets
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from database import save_incident
from services.alert_service import trigger_emergency_alert
from services.crisis_engine import calculate_crisis_priority as calculate_explainable_priority, get_priority_rank
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.emergency_analyzer import EmergencyAnalysis, extract_emergency_information
from services.gemini_service import analyze_emergency_with_gemini
from services.geocoding_service import geocode_location
from services.image_analyzer import MAX_IMAGE_SIZE_BYTES, analyze_image, get_visual_risk_adjustment, no_image_analysis
from services.recommendation_service import recommend_best_resource
from services.resource_recommender import recommend_resources
from services.vision_service import analyze_image_with_gemini, mock_vision_analysis
from services.weather_service import get_weather, get_weather_severity
from security import sanitize_input_text

router = APIRouter(tags=["Analysis"])


class EmergencyReport(BaseModel):
    location: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=10, max_length=2000)


def _normalize_gemini_urgency(urgency: str, fallback: str) -> str:
    value = urgency.lower()
    if value in {"immediate", "very high", "critical"}:
        return "Very High"
    if value == "high":
        return "High"
    if value in {"moderate", "medium"}:
        return "Moderate"
    if value == "low":
        return "Low"
    return fallback


def _gemini_people_estimate(value: str, fallback: int | None) -> tuple[int | None, bool]:
    match = re.search(r"\d+", value)
    if match:
        return int(match.group()), False

    estimates = {"very high": 50, "high": 25, "moderate": 10, "medium": 10, "low": 3}
    return estimates.get(value.lower(), fallback), value.lower() in estimates


def _analysis_from_gemini(gemini: dict, fallback: EmergencyAnalysis) -> EmergencyAnalysis:
    people_at_risk, is_estimated = _gemini_people_estimate(gemini["people_at_risk"], fallback.people_at_risk)
    return EmergencyAnalysis(
        disaster_type=gemini["disaster_type"],
        people_at_risk=people_at_risk,
        people_at_risk_estimated=is_estimated or fallback.people_at_risk_estimated,
        people_at_risk_unit="people" if people_at_risk is not None else None,
        vulnerable_people=fallback.vulnerable_people,
        urgency=_normalize_gemini_urgency(gemini["urgency"], fallback.urgency),
        severity=gemini["severity"],
        road_status=fallback.road_status,
        water_condition=fallback.water_condition,
        key_risk_indicators=gemini["reasoning"] or fallback.key_risk_indicators,
    )


def _fallback_ai_analysis(
    analysis: EmergencyAnalysis,
    severity: str,
    recommendations: list[dict],
    reasoning: list[str],
    recommendation: str,
) -> dict:
    people_at_risk = "Not reported" if analysis.people_at_risk is None else str(analysis.people_at_risk)
    return {
        "disaster_type": analysis.disaster_type,
        "severity": severity,
        "people_at_risk": people_at_risk,
        "urgency": analysis.urgency,
        "recommended_resources": [resource["resource_type"] for resource in recommendations],
        "recommended_actions": [recommendation],
        "reasoning": reasoning or analysis.key_risk_indicators,
        "confidence": 0,
        "estimated_response_time": "Unavailable while Gemini is offline",
        "provider": "fallback",
    }


def build_analysis_response(
    location: str,
    description: str,
    image_analysis: dict,
    vision_analysis: dict | None = None,
) -> dict:
    """Run analysis, geocode the report location, save the incident, and return it."""
    clean_location = sanitize_input_text(location)
    clean_description = sanitize_input_text(description)

    fallback_analysis = extract_emergency_information(clean_description)
    gemini_analysis = analyze_emergency_with_gemini(clean_location, clean_description)
    structured_analysis = _analysis_from_gemini(gemini_analysis, fallback_analysis) if gemini_analysis else fallback_analysis
    _, factors, _ = calculate_crisis_priority(structured_analysis)
    visual_adjustment, visual_explanation = get_visual_risk_adjustment(image_analysis)

    text_intelligence = gemini_analysis or {
        "disaster_type": structured_analysis.disaster_type,
        "severity": structured_analysis.severity,
        "people_at_risk": "Not reported" if structured_analysis.people_at_risk is None else str(structured_analysis.people_at_risk),
        "urgency": structured_analysis.urgency,
        "confidence": 0,
        "reasoning": structured_analysis.key_risk_indicators,
    }
    coordinates = geocode_location(clean_location)
    weather = get_weather(
        coordinates["latitude"] if coordinates else None,
        coordinates["longitude"] if coordinates else None,
    )
    priority = calculate_explainable_priority(
        text_intelligence,
        vision_analysis,
        weather_severity=get_weather_severity(weather),
    )
    score = min(priority["crisis_score"] + visual_adjustment, 100)
    explanation = priority["explanation"]
    if visual_explanation:
        explanation = [*explanation, visual_explanation]

    recommended_resources, resource_summary = recommend_resources(structured_analysis, score)
    risk_level = get_severity(score).upper()
    severity = risk_level.title()
    priority_rank = get_priority_rank(score)
    road_blocked = bool(vision_analysis and vision_analysis.get("road_blocked")) or structured_analysis.road_status == "Blocked"
    resource_recommendation = recommend_best_resource(
        coordinates["latitude"] if coordinates else None,
        coordinates["longitude"] if coordinates else None,
        structured_analysis.disaster_type,
        risk_level,
        structured_analysis.people_at_risk,
        priority_rank=priority_rank,
        road_blocked=road_blocked,
    )
    emergency_alert = trigger_emergency_alert(
        score,
        risk_level,
        clean_location,
        structured_analysis.disaster_type,
        resource_recommendation,
    )
    ai_analysis = gemini_analysis or _fallback_ai_analysis(
        structured_analysis,
        severity,
        recommended_resources,
        explanation,
        get_recommendation(score),
    )
    tracking_token = f"CM-{secrets.token_hex(6).upper()}"
    unpersisted_data = {
        "success": True,
        "location": clean_location,
        "description": clean_description,
        "disaster": structured_analysis.disaster_type,
        "severity": severity,
        "status": "reported",
        "tracking_token": tracking_token,
        "crisis_score": score,
        "risk_level": risk_level,
        "priority_rank": priority_rank,
        "factors": factors,
        "explanation": explanation,
        "recommendation": get_recommendation(score),
        "analysis": structured_analysis.to_dict(),
        "recommended_resources": recommended_resources,
        "resource_summary": resource_summary,
        "resource_recommendation": resource_recommendation,
        "emergency_alert": emergency_alert,
        "resource_data_note": "All resource locations, availability, and distances are simulated demo data.",
        "weather": weather,
        "image_analysis": image_analysis,
        "vision_analysis": vision_analysis,
        "visual_adjustment": visual_adjustment,
        "ai_analysis": ai_analysis,
        "latitude": coordinates["latitude"] if coordinates else None,
        "longitude": coordinates["longitude"] if coordinates else None,
        "coordinates_available": coordinates is not None,
    }
    saved_incident = save_incident(unpersisted_data)

    # Perform spatiotemporal duplicate clustering and cluster event publishing
    try:
        from database import auto_cluster_incident
        from services.websocket_manager import publish_cluster_created, publish_cluster_updated
        cluster_info = auto_cluster_incident(saved_incident)
        if cluster_info and cluster_info.get("cluster"):
            if cluster_info.get("action") == "created_new_cluster":
                publish_cluster_created(cluster_info["cluster"])
            else:
                publish_cluster_updated(cluster_info["cluster"])
    except Exception as cluster_err:
        logger.warning("Auto-clustering execution error: %s", cluster_err)

    # Publish real-time event to authorized command center responders
    try:
        from services.websocket_manager import publish_incident_created
        publish_incident_created(saved_incident)
    except Exception as exc:
        logger.warning("Failed to broadcast INCIDENT_CREATED event: %s", exc)

    return saved_incident


@router.post("/analyze-report")
def analyze_report(report: EmergencyReport):
    """Analyze a simulated urban flood report with prototype NLP rules."""
    location = report.location.strip()
    description = report.description.strip()
    return build_analysis_response(location, description, no_image_analysis())


@router.post("/analyze-report-with-image")
async def analyze_report_with_image(
    location: str = Form(min_length=2, max_length=120),
    description: str = Form(min_length=10, max_length=2000),
    image: UploadFile | None = File(default=None),
):
    """Analyze a report with an optional image while preserving JSON endpoint support."""
    image_analysis = no_image_analysis()
    vision_analysis = None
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

        mime_type = image.content_type if image.content_type != "application/octet-stream" else "image/jpeg"
        vision_analysis = analyze_image_with_gemini(image_bytes, mime_type) or mock_vision_analysis()

    return build_analysis_response(location.strip(), description.strip(), image_analysis, vision_analysis)


@router.post("/analyze-image")
async def analyze_uploaded_image(image: UploadFile = File(...)):
    """Analyze one emergency image with Gemini Vision and a no-crash mock fallback."""
    allowed_content_types = {"image/jpeg", "image/png", "image/webp", "application/octet-stream"}
    if image.content_type not in allowed_content_types:
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG, or WEBP image.")

    image_bytes = await image.read(MAX_IMAGE_SIZE_BYTES + 1)
    if len(image_bytes) > MAX_IMAGE_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Image must be 5 MB or smaller.")
    if not image_bytes:
        raise HTTPException(status_code=400, detail="The uploaded image is empty.")

    try:
        analyze_image(image_bytes)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    mime_type = image.content_type if image.content_type != "application/octet-stream" else "image/jpeg"
    return analyze_image_with_gemini(image_bytes, mime_type) or mock_vision_analysis()

