"""Standalone FastAPI entrypoint for CrisisMind 3.1 Research Dashboard (isolated from main.py)."""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_DIR = str(Path(__file__).resolve().parent)
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers.research_v31 import router as research_v31_router


app = FastAPI(
    title="CrisisMind 3.1 — Nanded Research Dashboard API",
    description="Isolated offline research-only API. NOT an operational flood-warning system.",
    version="3.1.0-research",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(research_v31_router)
