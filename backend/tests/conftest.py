"""Pytest fixtures for backend testing with isolated SQLite test database and offline mocks."""

import os
import tempfile
import pytest

# Configure temporary test database path before database module is loaded
test_db_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
test_db_file = os.path.join(test_db_dir.name, "test_crisismind.db")
os.environ["CRISIS_DB_PATH"] = test_db_file

import database
database.DB_FILE_PATH = test_db_file
database.init_db()


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    """Initialize a clean temporary database for the test session."""
    database.init_db()
    yield
    try:
        test_db_dir.cleanup()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def mock_network_services(monkeypatch):
    """Mock geocoding, live weather, and Gemini external network calls to guarantee fast, offline execution."""
    monkeypatch.setattr(
        "routers.analysis.geocode_location",
        lambda loc: {"latitude": 28.6139, "longitude": 77.2090} if loc else None,
    )
    monkeypatch.setattr(
        "routers.analysis.get_weather",
        lambda lat, lon: {
            "temperature": 28,
            "humidity": 80,
            "wind_speed": 15,
            "rainfall": 35,
            "weather": "Heavy Rain",
            "alert": "Orange Warning",
        },
    )
    monkeypatch.setattr(
        "routers.analysis.analyze_emergency_with_gemini",
        lambda loc, desc: None,  # exercises fallback NLP logic deterministically
    )
