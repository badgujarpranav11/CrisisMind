"""CrisisMind Backend API - Modular Application Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from routers import analysis, auth, incidents, resources, simulation

# Re-export key models and functions for legacy compatibility
from routers.analysis import EmergencyReport, build_analysis_response
from routers.simulation import SimulationRequest


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure database tables and simulated resources are initialized on startup."""
    init_db()
    yield


app = FastAPI(
    title="CrisisMind API",
    description="AI-Assisted Emergency Intelligence and Decision-Support Platform",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS configuration supporting development origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Register modular API routers
app.include_router(auth.router)
app.include_router(analysis.router)
app.include_router(incidents.router)
app.include_router(resources.router)
app.include_router(simulation.router)


@app.get("/")
def home():
    """Service health check endpoint."""
    return {"message": "CrisisMind backend is running!"}
