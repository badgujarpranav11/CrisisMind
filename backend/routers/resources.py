"""Emergency resources endpoints."""

from fastapi import APIRouter
from database import get_all_resources

router = APIRouter(tags=["Resources"])


@router.get("/resources")
def list_resources():
    """Return stored simulated emergency resources from SQLite."""
    return {"resources": get_all_resources()}

