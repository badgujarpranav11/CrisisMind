"""Router for CrisisMind 3.0 Multilingual Voice Intelligence.

Provides:
1. AI and deterministic extraction of structured emergency information from confirmed citizen speech.
2. Read-only Admin Voice Assistant for authenticated emergency commanders, responders, and admins.
"""

from __future__ import annotations

import logging
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from security import check_rate_limit, require_responder_or_admin, voice_rate_limiter
from services.voice_extraction_service import (
    VoiceExtractedData,
    extract_voice_information,
)
from services.admin_voice_service import (
    AdminVoiceQueryResult,
    process_admin_voice_query,
)

logger = logging.getLogger("crisismind.routers.voice")

router = APIRouter(
    prefix="/api/v3/voice",
    tags=["Voice Intelligence 3.0"],
)


class VoiceExtractionRequest(BaseModel):
    transcript: str = Field(
        ...,
        min_length=3,
        max_length=3000,
        description="Confirmed speech transcript text to analyze",
    )
    language: str = Field(
        default="en-IN",
        max_length=15,
        description="Language/locale code, e.g., 'mr-IN', 'hi-IN', 'en-IN'",
    )


class AdminVoiceQueryRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=3,
        max_length=1000,
        description="Spoken or typed administrative query from authorized responder/admin",
    )
    language: str = Field(
        default="en-IN",
        max_length=15,
        description="Language/locale code, e.g., 'mr-IN', 'hi-IN', 'en-IN'",
    )


class AdminVoiceQueryResponse(BaseModel):
    answer: str = Field(..., description="Visible structured textual answer")
    spoken_text: str = Field(..., description="Sanitized text for audio speech synthesis")
    intent: str = Field(..., description="Identified read-only intent name")
    language: str = Field(..., description="Response language locale")
    timestamp: str = Field(..., description="ISO 8601 response generation timestamp")
    is_prohibited: bool = Field(default=False, description="True if query attempted a prohibited mutating operation")
    data: dict[str, Any] | None = Field(default=None, description="Optional structured operational data")


@router.post(
    "/extract",
    response_model=VoiceExtractedData,
    summary="Extract structured emergency intelligence from voice transcript",
    description="Parses confirmed multilingual speech into structured incident fields with Gemini 2.5 Flash and deterministic fallback.",
)
def extract_voice_emergency_data(
    payload: VoiceExtractionRequest,
    _rate_limit: None = Depends(check_rate_limit(voice_rate_limiter)),
) -> VoiceExtractedData:
    """Analyze confirmed speech transcript and return structured emergency information."""
    try:
        result = extract_voice_information(
            transcript=payload.transcript,
            language=payload.language,
        )
        return result
    except ValueError as val_err:
        raise HTTPException(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", status.HTTP_422_UNPROCESSABLE_ENTITY),
            detail=str(val_err),
        ) from val_err
    except Exception as exc:
        logger.error("Unhandled error during voice extraction: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while analyzing the emergency voice transcript.",
        ) from exc


@router.post(
    "/admin-query",
    response_model=AdminVoiceQueryResponse,
    summary="Query CrisisMind 3.0 Admin Voice Assistant (Read-Only)",
    description="Multilingual voice assistant answering read-only incident, review, and telemetry questions for authenticated responders/admins.",
)
def handle_admin_voice_query(
    payload: AdminVoiceQueryRequest,
    current_user: dict[str, Any] = Depends(require_responder_or_admin),
    _rate_limit: None = Depends(check_rate_limit(voice_rate_limiter)),
) -> AdminVoiceQueryResponse:
    """Process an authenticated administrative voice query. Strictly read-only."""
    try:
        result = process_admin_voice_query(
            query=payload.query,
            language=payload.language,
        )
        return AdminVoiceQueryResponse(
            answer=result.answer,
            spoken_text=result.spoken_text,
            intent=result.intent,
            language=result.language,
            timestamp=result.timestamp,
            is_prohibited=result.is_prohibited,
            data=result.data,
        )
    except ValueError as val_err:
        raise HTTPException(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", status.HTTP_422_UNPROCESSABLE_ENTITY),
            detail=str(val_err),
        ) from val_err
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Unhandled error during admin voice query: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An error occurred while processing the admin voice query.",
        ) from exc
