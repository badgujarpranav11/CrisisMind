"""FastAPI router for CrisisMind 3.0 Offline Synchronization and Health Verification.

Provides endpoints for:
- Lightweight backend connectivity and sync capability probing.
- Single idempotency key verification.
- Batch idempotency status verification for fast queue reconciliation upon network restoration.
"""

from datetime import datetime, timezone
import logging
from typing import Any
from fastapi import APIRouter, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from database import get_incident_by_idempotency_key
from services.idempotency_service import validate_idempotency_key

logger = logging.getLogger("crisismind.routers.sync")

router = APIRouter(
    prefix="/api/v3/sync",
    tags=["Offline Synchronization 3.0"],
)


# ------------------------------------------------------------------------------
# Request / Response Schemas
# ------------------------------------------------------------------------------

class VerifyKeyRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=128, description="Client idempotency key to check")


class VerifyBatchRequest(BaseModel):
    keys: list[str] = Field(..., min_length=1, max_length=50, description="List of idempotency keys to verify")


# ------------------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------------------

@router.get("/status")
def get_sync_status(request: Request = None) -> dict[str, Any]:
    """Lightweight backend health and offline synchronization capability probe."""
    now_iso = datetime.now(timezone.utc).isoformat()
    return {
        "status": "ok",
        "backend_online": True,
        "sync_ready": True,
        "server_time": now_iso,
        "version": "3.0.0",
        "capabilities": [
            "idempotent_submission",
            "offline_queue_sync",
            "conflict_detection",
            "batch_verification",
        ],
        "max_batch_size": 25,
        "disclaimer": (
            "OFFLINE MODE — Reports stored on this device have not yet reached the server. "
            "Synchronization depends on connectivity and backend availability."
        ),
    }


@router.post("/verify-key")
def verify_idempotency_key(payload: VerifyKeyRequest) -> dict[str, Any]:
    """Verify whether a queued report's idempotency key was previously processed by the server."""
    is_valid, reason = validate_idempotency_key(payload.idempotency_key)
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=reason,
        )

    clean_key = payload.idempotency_key.strip()
    existing = get_incident_by_idempotency_key(clean_key)
    if existing:
        return {
            "synced": True,
            "idempotency_key": clean_key,
            "incident_id": existing.get("id"),
            "tracking_token": existing.get("tracking_token"),
            "status": existing.get("status"),
            "created_at": existing.get("created_at"),
            "location": existing.get("location"),
            "disaster": existing.get("disaster"),
            "severity": existing.get("severity"),
        }

    return {
        "synced": False,
        "idempotency_key": clean_key,
        "message": "Idempotency key has not been received by the server.",
    }


@router.post("/verify-batch")
def verify_idempotency_batch(payload: VerifyBatchRequest) -> dict[str, Any]:
    """Check a batch of queued idempotency keys to enable rapid offline queue reconciliation."""
    results: list[dict[str, Any]] = []

    for raw_key in payload.keys:
        clean_key = str(raw_key).strip()
        if not clean_key:
            continue

        existing = get_incident_by_idempotency_key(clean_key)
        if existing:
            results.append({
                "synced": True,
                "idempotency_key": clean_key,
                "incident_id": existing.get("id"),
                "tracking_token": existing.get("tracking_token"),
                "status": existing.get("status"),
            })
        else:
            results.append({
                "synced": False,
                "idempotency_key": clean_key,
            })

    return {
        "total_checked": len(results),
        "synced_count": sum(1 for r in results if r["synced"]),
        "pending_count": sum(1 for r in results if not r["synced"]),
        "results": results,
    }

