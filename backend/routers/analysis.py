"""Analysis endpoints for emergency text reports and uploaded images."""

import logging
import re
import secrets
from typing import Any
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from database import get_incident_by_idempotency_key, save_incident
from services.alert_service import trigger_emergency_alert
from services.crisis_engine import get_priority_rank
from services.crisis_score import calculate_crisis_priority, get_recommendation, get_severity
from services.disaster_engine import normalize_disaster_type
from services.emergency_analyzer import EmergencyAnalysis, extract_emergency_information
from services.gemini_service import analyze_emergency_with_gemini
from services.geocoding_service import geocode_location
from services.image_analyzer import MAX_IMAGE_SIZE_BYTES, analyze_image, get_visual_risk_adjustment, no_image_analysis
from services.recommendation_service import recommend_best_resource
from services.resource_recommender import recommend_resources
from services.vision_service import analyze_image_with_gemini, mock_vision_analysis
from services.weather_service import get_weather, get_weather_severity
from security import check_rate_limit, report_rate_limiter, sanitize_input_text

logger = logging.getLogger("crisismind.analysis")
router = APIRouter(tags=["Analysis"])


class EmergencyReport(BaseModel):
    location: str = Field(min_length=2, max_length=120)
    description: str = Field(min_length=10, max_length=2000)
    disaster_type: str | None = Field(default="Auto-Detect", max_length=50)
    idempotency_key: str | None = Field(default=None, max_length=64)
    is_sos: bool = Field(default=False)
    report_type: str | None = Field(default="standard", max_length=20)


class SOSReportRequest(BaseModel):
    location: str = Field(min_length=2, max_length=120)
    description: str | None = Field(
        default="Simulated Emergency Panic Beacon Activated. Rapid decision-support dispatch requested.",
        max_length=2000,
    )
    disaster_type: str | None = Field(default="Auto-Detect", max_length=50)
    latitude: float | None = Field(default=None)
    longitude: float | None = Field(default=None)
    idempotency_key: str | None = Field(default=None, max_length=64)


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


def _analysis_from_gemini(gemini: dict[str, Any], fallback: EmergencyAnalysis) -> EmergencyAnalysis:
    people_at_risk, is_estimated = _gemini_people_estimate(str(gemini.get("people_at_risk", "")), fallback.people_at_risk)
    disaster = normalize_disaster_type(gemini.get("disaster_type") or fallback.disaster_type)
    return EmergencyAnalysis(
        disaster_type=disaster,
        people_at_risk=people_at_risk,
        people_at_risk_estimated=is_estimated or fallback.people_at_risk_estimated,
        people_at_risk_unit="people" if people_at_risk is not None else None,
        vulnerable_people=fallback.vulnerable_people,
        urgency=_normalize_gemini_urgency(gemini.get("urgency", ""), fallback.urgency),
        severity=gemini.get("severity", fallback.severity),
        road_status=fallback.road_status,
        hazard_condition=fallback.hazard_condition,
        water_condition=fallback.water_condition,
        structural_damage=fallback.structural_damage,
        key_risk_indicators=gemini.get("reasoning") or fallback.key_risk_indicators,
    )


def _fallback_ai_analysis(
    analysis: EmergencyAnalysis,
    severity: str,
    recommendations: list[dict],
    reasoning: list[str],
    recommendation: str,
) -> dict[str, Any]:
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
    image_analysis: dict[str, Any],
    vision_analysis: dict[str, Any] | None = None,
    disaster_hint: str = "Auto-Detect",
    idempotency_key: str | None = None,
    is_sos: bool = False,
    report_type: str = "standard",
    provided_coords: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Run analysis, geocode or attach coordinates, save the incident, and return it."""
    clean_location = sanitize_input_text(location)
    clean_description = sanitize_input_text(description)

    fallback_analysis = extract_emergency_information(clean_description, disaster_hint=disaster_hint)
    gemini_analysis = analyze_emergency_with_gemini(clean_location, clean_description)
    structured_analysis = _analysis_from_gemini(gemini_analysis, fallback_analysis) if gemini_analysis else fallback_analysis

    # Unified explainable priority score & factor breakdown contract
    base_score, factors, explanation = calculate_crisis_priority(structured_analysis)
    visual_adjustment, visual_explanation = get_visual_risk_adjustment(image_analysis)

    # Moderate explainable boost for simulated SOS beacon without overriding risk factors or clamping to 100
    sos_adjustment = 15 if is_sos else 0
    if is_sos:
        factors["sos_beacon"] = sos_adjustment
        explanation.append("Simulated citizen GPS emergency beacon activated (Demo Prototype)")

    if visual_adjustment > 0:
        factors["visual_adjustment"] = visual_adjustment
        if visual_explanation and visual_explanation not in explanation:
            explanation.append(visual_explanation)

    raw_score = sum(factors.values())
    final_score = max(0, min(raw_score, 100))
    if raw_score > 100:
        factors["operational_cap"] = 100 - raw_score
        explanation.append(f"Cumulative raw risk factors ({raw_score} pts) calibrated to standard 0–100 operational ceiling.")

    if (
        provided_coords
        and provided_coords.get("latitude") is not None
        and provided_coords.get("longitude") is not None
    ):
        coordinates = {
            "latitude": float(provided_coords["latitude"]),
            "longitude": float(provided_coords["longitude"]),
        }
    else:
        coordinates = geocode_location(clean_location)

    weather = get_weather(
        coordinates["latitude"] if coordinates else None,
        coordinates["longitude"] if coordinates else None,
    )

    recommended_resources, resource_summary = recommend_resources(structured_analysis, final_score)
    risk_level = get_severity(final_score).upper()
    severity = risk_level.title()
    priority_rank = get_priority_rank(final_score)
    recommendation_text = get_recommendation(final_score, structured_analysis.disaster_type)

    road_blocked = (
        bool(vision_analysis and vision_analysis.get("road_blocked"))
        or structured_analysis.road_status == "Blocked"
    )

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
        final_score,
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
        recommendation_text,
    )

    from services.idempotency_service import compute_canonical_payload_hash
    computed_payload_hash = compute_canonical_payload_hash(
        location=clean_location,
        description=clean_description,
        disaster_type=structured_analysis.disaster_type,
        is_sos=is_sos,
        report_type=report_type,
        provided_coords=provided_coords,
    )

    tracking_token = f"CM-{secrets.token_hex(8).upper()}"
    unpersisted_data = {
        "success": True,
        "location": clean_location,
        "description": clean_description,
        "disaster": structured_analysis.disaster_type,
        "severity": severity,
        "status": "reported",
        "tracking_token": tracking_token,
        "crisis_score": final_score,
        "raw_score": raw_score,
        "score_capped": raw_score > 100,
        "risk_level": risk_level,
        "priority_rank": priority_rank,
        "factors": factors,
        "explanation": explanation,
        "recommendation": recommendation_text,
        "analysis": structured_analysis.to_dict(),
        "recommended_resources": recommended_resources,
        "resource_summary": resource_summary,
        "resource_recommendation": resource_recommendation,
        "emergency_alert": emergency_alert,
        "resource_data_note": "All resource locations, availability, and distances are simulated demo decision support.",
        "weather": weather,
        "image_analysis": image_analysis,
        "vision_analysis": vision_analysis,
        "visual_adjustment": visual_adjustment,
        "ai_analysis": ai_analysis,
        "latitude": coordinates["latitude"] if coordinates else None,
        "longitude": coordinates["longitude"] if coordinates else None,
        "coordinates_available": coordinates is not None,
        "idempotency_key": idempotency_key,
        "is_sos": is_sos,
        "report_type": report_type,
        "payload_hash": computed_payload_hash,
        "is_demo_simulation": is_sos,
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
def analyze_report(
    report: EmergencyReport,
    _rate_limit: None = Depends(check_rate_limit(report_rate_limiter)),
):
    """Analyze one text report using NLP/Gemini with the unified scoring engine and idempotency support."""
    clean_key = sanitize_input_text(report.idempotency_key) if report.idempotency_key else None
    if clean_key:
        existing = get_incident_by_idempotency_key(clean_key)
        if existing:
            from services.idempotency_service import compute_canonical_payload_hash, validate_idempotent_request_or_raise
            incoming_hash = compute_canonical_payload_hash(
                location=report.location,
                description=report.description,
                disaster_type=report.disaster_type,
                is_sos=bool(report.is_sos),
                report_type=report.report_type,
            )
            validate_idempotent_request_or_raise(existing, incoming_hash, clean_key)
            logger.info("Idempotent replay verified for key '%s'. Returning existing incident #%s", clean_key, existing["id"])
            replay = dict(existing)
            replay["is_idempotent_replay"] = True
            return replay

    location = report.location.strip()
    description = report.description.strip()
    disaster_hint = (report.disaster_type or "Auto-Detect").strip()
    return build_analysis_response(
        location,
        description,
        no_image_analysis(),
        disaster_hint=disaster_hint,
        idempotency_key=clean_key,
        is_sos=bool(report.is_sos),
        report_type=report.report_type or ("sos" if report.is_sos else "standard"),
    )


@router.post("/analyze-sos")
def analyze_sos(
    report: SOSReportRequest,
    _rate_limit: None = Depends(check_rate_limit(report_rate_limiter)),
):
    """Process a simulated citizen GPS SOS panic beacon with idempotency and duplicate clustering."""
    clean_key = sanitize_input_text(report.idempotency_key) if report.idempotency_key else None
    if clean_key:
        existing = get_incident_by_idempotency_key(clean_key)
        if existing:
            from services.idempotency_service import compute_canonical_payload_hash, validate_idempotent_request_or_raise
            incoming_coords = None
            if report.latitude is not None and report.longitude is not None:
                incoming_coords = {"latitude": float(report.latitude), "longitude": float(report.longitude)}
            incoming_hash = compute_canonical_payload_hash(
                location=report.location,
                description=report.description or "Simulated Emergency Panic Beacon Activated.",
                disaster_type=report.disaster_type,
                is_sos=True,
                report_type="sos",
                provided_coords=incoming_coords,
            )
            validate_idempotent_request_or_raise(existing, incoming_hash, clean_key)
            logger.info("Idempotent replay verified for SOS key '%s'. Returning existing incident #%s", clean_key, existing["id"])
            replay = dict(existing)
            replay["is_idempotent_replay"] = True
            return replay

    provided_coords = None
    if report.latitude is not None and report.longitude is not None:
        try:
            provided_coords = {
                "latitude": float(report.latitude),
                "longitude": float(report.longitude),
            }
        except (ValueError, TypeError):
            provided_coords = None

    location = report.location.strip()
    description = (report.description or "Simulated Emergency Panic Beacon Activated.").strip()
    disaster_hint = (report.disaster_type or "Auto-Detect").strip()

    return build_analysis_response(
        location,
        description,
        no_image_analysis(),
        disaster_hint=disaster_hint,
        idempotency_key=clean_key,
        is_sos=True,
        report_type="sos",
        provided_coords=provided_coords,
    )


@router.post("/analyze-report-with-image")
async def analyze_report_with_image(
    location: str = Form(min_length=2, max_length=120),
    description: str = Form(min_length=10, max_length=2000),
    disaster_type: str = Form(default="Auto-Detect"),
    idempotency_key: str | None = Form(default=None),
    is_sos: bool = Form(default=False),
    image: UploadFile | None = File(default=None),
    _rate_limit: None = Depends(check_rate_limit(report_rate_limiter)),
):
    """Analyze a report with an optional image, disaster selector, and idempotency key."""
    clean_key = sanitize_input_text(idempotency_key) if idempotency_key else None
    if clean_key:
        existing = get_incident_by_idempotency_key(clean_key)
        if existing:
            from services.idempotency_service import compute_canonical_payload_hash, validate_idempotent_request_or_raise
            incoming_hash = compute_canonical_payload_hash(
                location=location,
                description=description,
                disaster_type=disaster_type,
                is_sos=bool(is_sos),
                report_type="sos" if is_sos else "standard",
            )
            validate_idempotent_request_or_raise(existing, incoming_hash, clean_key)
            logger.info("Idempotent replay verified for key '%s' (with image). Returning existing incident #%s", clean_key, existing["id"])
            replay = dict(existing)
            replay["is_idempotent_replay"] = True
            return replay

    image_analysis = no_image_analysis()
    vision_analysis = None
    clean_disaster = (disaster_type or "Auto-Detect").strip()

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
            image_analysis = analyze_image(image_bytes, disaster_hint=clean_disaster)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        mime_type = image.content_type if image.content_type != "application/octet-stream" else "image/jpeg"
        vision_analysis = analyze_image_with_gemini(image_bytes, mime_type) or mock_vision_analysis()

    return build_analysis_response(
        location.strip(),
        description.strip(),
        image_analysis,
        vision_analysis,
        disaster_hint=clean_disaster,
        idempotency_key=clean_key,
        is_sos=is_sos,
        report_type="sos" if is_sos else "standard",
    )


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
