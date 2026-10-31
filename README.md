# CrisisMind — AI-Assisted Disaster Decision Support Platform

CrisisMind is an emergency intelligence prototype and decision-support radar designed to assist citizens, field responders, and disaster management commanders during urban floods, structural fires, earthquakes, and cyclones.

---

## Architecture Overview

```
                      +-----------------------------------+
                      |      Citizen Portal (/report)     |
                      |   - GPS SOS Panic Beacon (Demo)   |
                      |   - Multi-Disaster Reporting      |
                      |   - Offline IndexedDB Queue & PWA |
                      |   - Low-Bandwidth Image Downscale |
                      +-----------------+-----------------+
                                        |
                         HTTP / REST    |  WebSocket Events
                                        v
                      +-----------------+-----------------+
                      |     FastAPI Modular Backend       |
                      |   - Explainable Triage Scoring    |
                      |   - Spatiotemporal Clustering     |
                      |   - In-Memory Rate Limiters       |
                      |   - Coordinate Fuzzing (~1.1km)   |
                      |   - Simulated Resource Dispatch   |
                      +-----------------+-----------------+
                                        |
                                        v
                      +-----------------+-----------------+
                      |    Command Center (/dashboard)    |
                      |   - Real-Time Incident Radar      |
                      |   - Clustered Leaflet Crisis Map  |
                      |   - SOS Beacon Priority Filter    |
                      |   - Volunteer Coordination Hub    |
                      +-----------------------------------+
```

---

## Key Features

1. **Simulated GPS SOS Beacon (Demo Prototype)**
   - High-visibility SOS trigger on the Citizen Portal with unmissable prototype safety disclaimers (does NOT contact 911/112).
   - HTML5 Geolocation with automatic timeout fallback and manual landmark/street entry.
   - Dedicated `/analyze-sos` endpoint with explainable `sos_beacon: 15` factor, duplicate incident clustering, and idempotent replay protection.
   - Distinct pulsing red markers on the Tactical Command Map and instant WebSocket broadcast.

2. **Multi-Disaster Decision Engine**
   - Canonical categories: **Flood**, **Fire**, **Earthquake**, **Cyclone**.
   - Modular risk scoring combining people at risk, vulnerable populations, water depth/structural damage/heat/wind, and road accessibility.
   - Deterministic NLP extraction and Gemini vision triage with robust offline fallbacks.

3. **Spatiotemporal Duplicate Incident Clustering**
   - Haversine distance matching (500m radius threshold).
   - Time window proximity (30-minute window).
   - Description similarity and disaster category matching.
   - Automatic merge into parent clusters with cluster review workflows.

4. **Volunteer & Field Responder Coordination**
   - Dedicated registration portal (`/volunteer/register`) and field console (`/volunteer/dashboard`).
   - Incident Commander approvals queue and skill-based task dispatch (first aid, boat operations, heavy machinery).
   - Volunteer privacy masking and service area centroid mapping.

5. **Offline Progressive Web App (PWA) & Low-Bandwidth Resilience**
   - Standards-compliant Web App Manifest and offline emergency shell (`offline.html`).
   - Client-side IndexedDB draft queue (`crisismind_offline_db`) with idempotency key generation.
   - HTML5 Canvas client-side downscaling reducing multi-megabyte photos to ~50–100KB for weak cellular uplinks.
   - Strict Network-Only Service Worker policy for authenticated APIs to prevent stale incident cache poisoning.

6. **Security Hardening & Privacy Protections**
   - Thread-safe sliding-window rate limiters protecting authentication, reporting, tracking, and volunteer registration.
   - High-entropy tracking tokens (`CM-` + 64-bit hex) preventing enumeration attacks.
   - Geographic coordinate fuzzing to 2 decimal places (~1.1 km) for public and unauthenticated viewers.
   - PBKDF2-HMAC-SHA256 password hashing with unique salts and HMAC-SHA256 signed bearer access tokens.

---

## Quickstart

### Backend Setup (Python 3.11+)

```bash
cd backend
python -m venv venv
.\venv\Scripts\activate   # Windows (or source venv/bin/activate on Unix)
pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

### Frontend Setup (Node.js 18+)

```bash
cd frontend
npm install
npm run dev
```

The web interface will be accessible at:
- **Landing Page**: `http://localhost:5173/`
- **Citizen Portal**: `http://localhost:5173/report`
- **Responder Login**: `http://localhost:5173/login`
- **Tactical Command Center**: `http://localhost:5173/dashboard`
- **Volunteer Registration**: `http://localhost:5173/volunteer/register`
- **Volunteer Console**: `http://localhost:5173/volunteer/dashboard`

---

## Test & Verification Suite

### Backend Pytest Suite (81 Tests)

```bash
python -m pytest backend/tests -v
```

### Frontend Lint & Production Build

```bash
npm --prefix frontend run lint   # oxlint (0 errors, 0 warnings)
npm --prefix frontend run build  # Vite production build
```

---

## Demo Credentials

For testing and local demonstration:

| Role | Username | Password |
|---|---|---|
| Incident Commander (Admin) | `commander@crisismind.org` | `Emergency2026!` |
| Field Responder | `responder@crisismind.org` | `Emergency2026!` |
| Volunteer Medic | `volunteer@crisismind.org` | `Emergency2026!` |

---

## Disclaimer

**PROTOTYPE ONLY**: CrisisMind is an educational and technical research prototype demonstrating AI-assisted emergency decision support. It is **NOT** connected to real-world emergency dispatch services (112, 911, 999). In any life-threatening situation, always contact official national emergency numbers immediately.

