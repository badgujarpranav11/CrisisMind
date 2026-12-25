"""Location geocoding helpers for live incident mapping."""

from geopy.exc import GeocoderServiceError, GeocoderTimedOut, GeocoderUnavailable
from geopy.geocoders import Nominatim


_GEOCODER = Nominatim(user_agent="crisismind-emergency-map", timeout=5)


def geocode_location(location: str) -> dict[str, float] | None:
    """Return latitude/longitude for a human-readable location, or None if unavailable."""
    query = location.strip()
    if not query:
        return None

    try:
        result = _GEOCODER.geocode(query, exactly_one=True, addressdetails=False)
    except (GeocoderTimedOut, GeocoderUnavailable, GeocoderServiceError):
        return None

    if result is None:
        return None

    return {
        "latitude": float(result.latitude),
        "longitude": float(result.longitude),
    }
