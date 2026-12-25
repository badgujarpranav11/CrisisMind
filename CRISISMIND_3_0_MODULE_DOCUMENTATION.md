# CRISISMIND 3.0 — MODULE-BY-MODULE DOCUMENTATION
## Detailed Technical Specification of Core System Modules

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Repository:** `C:\Users\prana\CrisisMind`  

---

> [!IMPORTANT]
> ### Critical Research & Educational Prototype Notice
> **CrisisMind 3.0 is an academic and research decision-support prototype, NOT a certified operational emergency dispatch or public safety system.**
> - **Simulated Resource Allocation:** All resource assignments, asset matching, and mobilization schedules are strictly simulated and require human coordinator approval before staging. The system never executes autonomous or real-world emergency dispatches.
> - **Human Review Required:** AI-generated triage scores, risk bands, and equipment proposals are advisory decision-support indicators requiring mandatory human coordinator review.
> - **Route Visualization Only:** Map routes and distance vectors provide spatial visual decision aids only; they do NOT constitute verified safe evacuation corridors or real-time road clearance guarantees.
> - **Simplified Simulation Sandbox:** The Digital Twin flood diffusion module runs a simplified 2D cellular automata simulation over a virtual municipal grid (`River City`), not validated physical or hydrodynamic modeling.
> - **No Guaranteed Response or ETA:** Estimated transit indicators and response times are approximate heuristic metrics for simulation comparison, not guaranteed rescue ETAs.

---

## 1. Module Inventory & Overview

CrisisMind 3.0 is organized into specialized frontend user interfaces and modular backend service domains:

| Category | Module Name | Primary File Location | Functional Purpose |
| :--- | :--- | :--- | :--- |
| **Frontend** | Citizen Portal | [CitizenPortal.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/CitizenPortal.jsx) | Incident reporting, photo upload, offline queueing, tracking |
| **Frontend** | Voice Dictation Widget | [VoiceReportInput.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/components/VoiceReportInput.jsx) | Multilingual voice emergency intake (mr-IN, hi-IN, en-IN) with live transcript editing |
| **Frontend** | Voice Review Panel | [VoiceReviewPanel.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/components/VoiceReviewPanel.jsx) | Citizen review & manual confirmation of AI-extracted voice report parameters |
| **Frontend** | Admin Voice Assistant | [AdminVoiceAssistant.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/components/AdminVoiceAssistant.jsx) | Authenticated, read-only voice/text situational inquiries with TTS |
| **Frontend** | Disaster Risk Lab | [DisasterRiskLab.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/DisasterRiskLab.jsx) | Interactive multi-hazard deterministic risk evaluation |
| **Frontend** | ML Intelligence Lab | [MLIntelligenceLab.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/MLIntelligenceLab.jsx) | Scikit-learn flood prediction experimentation & metrics |
| **Frontend** | Geospatial Lab | [GeospatialLab.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/GeospatialLab.jsx) | Leaflet mapping, distance calculation, spatial clustering |
| **Frontend** | Digital Twin Lab | [DigitalTwinLab.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/DigitalTwinLab.jsx) | Simplified 2D cellular automata flood simulation sandbox |
| **Frontend** | Resource Optimizer | [ResourceOptimizationLab.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/ResourceOptimizationLab.jsx) | Simulated asset allocation, capacity balancing, and approximate transit indicators |
| **Frontend** | Coordination Center | [CoordinationCenter.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/CoordinationCenter.jsx) | Human review queue, status changes, simulated assignment |
| **Frontend** | Volunteer Dashboard | [VolunteerDashboard.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/VolunteerDashboard.jsx) | Volunteer profile, skill tagging, mission assignments |
| **Frontend** | Monitoring Dashboard| [MonitoringDashboard.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/pages/MonitoringDashboard.jsx) | Latency percentiles, health probes, PII redaction checks |
| **Backend** | Emergency Analyzer | [emergency_analyzer.py](file:///C:/Users/prana/CrisisMind/backend/services/emergency_analyzer.py) | Deterministic multi-factor disaster scoring engine |
| **Backend** | ML Prediction Service| [ml_prediction_service.py](file:///C:/Users/prana/CrisisMind/backend/services/ml_prediction_service.py) | Scikit-learn model inference, CV evaluation, retrain trigger |
| **Backend** | Voice Router | [voice.py](file:///C:/Users/prana/CrisisMind/backend/routers/voice.py) | API endpoints for voice extraction (/extract) and admin query (/admin-query) |
| **Backend** | Voice Extraction Service | [voice_extraction_service.py](file:///C:/Users/prana/CrisisMind/backend/services/voice_extraction_service.py) | Multilingual voice transcript parameter extraction (Gemini + rule fallback) |
| **Backend** | Admin Voice Service | [admin_voice_service.py](file:///C:/Users/prana/CrisisMind/backend/services/admin_voice_service.py) | Authenticated, read-only intent classification and prohibited action refusal |
| **Backend** | Weather Service | [weather_service.py](file:///C:/Users/prana/CrisisMind/backend/services/weather_service.py) | Open-Meteo REST client, memory cache, heuristic fallback |
| **Backend** | Geospatial Engine | [geospatial_service.py](file:///C:/Users/prana/CrisisMind/backend/services/geospatial_service.py) | Haversine distance, radius clustering, geographic context |
| **Backend** | Offline Sync Service | [sync.py](file:///C:/Users/prana/CrisisMind/backend/routers/sync.py) | Idempotency key verification, batch sync, conflict resolution|
| **Backend** | Coordination Service | [coordination.py](file:///C:/Users/prana/CrisisMind/backend/routers/coordination.py) | Human review state machine, activity logging, simulated resource allocation |
| **Backend** | Telemetry & Logging | [logging_service.py](file:///C:/Users/prana/CrisisMind/backend/services/logging_service.py) | Regex PII redaction, request ID context, percentile metrics |
| **Backend** | Database Backup Engine| [backup_db.py](file:///C:/Users/prana/CrisisMind/backend/scripts/backup_db.py) | Zero-downtime lock-free WAL snapshotting, SHA256 checks |

---

## 2. Frontend Modules Detailed Breakdown

### 2.1 Citizen Portal (`CitizenPortal.jsx`)
- **Key Capabilities:**
  - Emergency intake form accepting disaster type (Flood, Fire, Earthquake, Landslide, Severe Storm), textual description, location coordinates, and photographic evidence.
  - Automatic geolocation capture using the HTML5 Geolocation API with manual latitude/longitude fallback.
  - Integration with `syncService.js`: Checks online state before submitting; if offline, pushes incident payload to IndexedDB and renders a temporary tracking token to reassure the citizen.
  - Public Incident Tracking: Citizens enter their 8-character tracking token to inspect live verification status (`Pending Review`, `Verified`, `Assigned`, `Resolved`) without creating an account.
- **Safety Features:** Enforces file size limits (< 10MB) and image format validation before upload.

### 2.2 Coordination Center (`CoordinationCenter.jsx`)
- **Key Capabilities:**
  - Secured interface for emergency coordinators with RBAC enforcement (`role: Coordinator` or `role: Admin`).
  - Triaged Review Queue: Displays pending incidents sorted by calculated Crisis Score and creation timestamp.
  - Incident Inspection Pane: Displays citizen description, uploaded photos, AI-suggested resources, live weather conditions at incident coordinates, and cluster linkages.
  - Coordinator Action Controls: Buttons to change incident status (`Under Review`, `Verified`, `Escalated`, `Resolved`, `Rejected`) with mandatory audit notes.
  - Simulated Asset Staging: Coordinators stage rescue equipment and volunteers. The UI explicitly marks all allocations with a high-contrast badge: `SIMULATION ONLY: NO REAL DISPATCH`.

### 2.3 ML Intelligence Lab (`MLIntelligenceLab.jsx`)
- **Key Capabilities:**
  - Interactive testbed for the scikit-learn flood prediction engine.
  - Sliders for 10 environmental features: Rainfall (0–500 mm), River Level (0–15 m), Elevation (0–1000 m), Slope (0–45°), Soil Saturation (0–100%), Drainage Capacity (0–100%), etc.
  - Prediction Display: Shows predicted class (`Low Risk`, `Medium Risk`, `High Risk`), prediction confidence bar, and individual class probabilities.
  - Model Governance Modal: Displays 5-fold cross-validation metrics, holdout test metrics, confusion matrix, feature importance charts, and synthetic dataset constraints.

### 2.4 Monitoring Dashboard (`MonitoringDashboard.jsx`)
- **Key Capabilities:**
  - Operational observability center connecting to `/api/v3/monitoring/metrics` and `/api/v3/monitoring/health`.
  - Latency Metrics: Displays rolling P50, P90, and P99 response times across API endpoints.
  - Dependency Status: Real-time status cards for SQLite database, Open-Meteo Weather API, and WebSocket server.
  - Privacy Demonstration: Interactive tool testing the PII masking engine (demonstrating redaction of phone numbers and emails in log streams).

### 2.5 Citizen Voice Dictation & Review Components (`VoiceReportInput.jsx`, `VoiceReviewPanel.jsx`)
- **Key Capabilities:**
  - Multilingual voice emergency intake supporting Marathi (`mr-IN`), Hindi (`hi-IN`), and Indian English (`en-IN`) via the browser Web Speech API.
  - Live transcript display in an editable `<textarea>` with pause/resume and full manual text fallback.
  - Integration with `VoiceReviewPanel.jsx`: AI-extracted parameters (disaster type, location, affected count, trapped count, urgency) are displayed in an editable review panel.
  - Human Confirmation Barrier: Voice reports are never submitted automatically. The citizen must explicitly review, edit, and confirm all fields before the report is transmitted to the shared incident intake pipeline.
  - Privacy Transparency: Displays explicit privacy notices clarifying that browser speech recognition is handled by browser/OS services and that CrisisMind does not intentionally store raw microphone audio on its backend. Browser or operating-system speech services may process audio externally, depending on their configuration. Manual text reporting remains available.

### 2.6 Admin Voice Assistant (`AdminVoiceAssistant.jsx`)
- **Key Capabilities:**
  - Accessible floating assistant widget embedded in Command Dashboard and Coordination Center for authenticated coordinators and responders.
  - Supports speech-to-text input, manual text input, and quick-preset inquiries in Marathi, Hindi, and English.
  - Text-to-Speech (TTS) response playback via browser SpeechSynthesis with Indic script fallbacks and asynchronous queue management.
  - Strict Read-Only Governance: Prohibited mutating commands (such as requests to approve, reject, dispatch, or delete) are intercepted and refused with standardized safety notices.
  - Ephemeral Session History: In-memory session history that automatically scrubs tracking tokens, phone numbers, and authorization credentials before rendering.

---

## 3. Backend Services Detailed Breakdown

### 3.1 Emergency Analyzer (`backend/services/emergency_analyzer.py`)
- **Core Function:** `analyze_emergency(text: str, disaster_type: str, image_metadata: dict = None, weather_data: dict = None) -> dict`
- **Scoring Algorithm:**
  - Base Severity: Disaster-specific baseline score (e.g., Flood: 40, Fire: 50, Earthquake: 60).
  - Keyword Multipliers: Scans description for emergency indicators (`trapped`, `casualty`, `submerged`, `explosion`, `children`, `hospital`).
  - Weather Amplification: If local rainfall > 50 mm/h or wind > 60 km/h, applies a compound weather multiplier (+10 to +25 points).
  - Visual Adjustment: Adjusts score based on computer vision feature intensity (smoke density, water level tags).
  - Output: Returns integer `crisis_score` (capped at 100), severity band (`Low`, `Medium`, `High`, `Critical`), explainability factors list, and recommended equipment list.

### 3.2 ML Prediction Service (`backend/services/ml_prediction_service.py`)
- **Architecture:** Functional service module exporting thread-safe model lifecycle procedures:
  - `load_model_pipeline(auto_train: bool = True) -> Any | None`: Safely loads and caches the persisted scikit-learn pipeline artifact (`backend/models/flood_model_v1.joblib`).
  - `load_model_metadata() -> dict[str, Any]`: Loads versioned model metadata, hyperparameter configurations, and evaluation metrics (`backend/models/flood_model_metadata.json`).
  - `predict_flood_risk(features: dict[str, Any] | BaseModel) -> dict[str, Any]`: Validates 10 environmental features against physical bounds (`FEATURE_BOUNDS`), imputes missing inputs via pipeline imputer, computes class probabilities across `Low`, `Medium`, and `High` tiers, calculates local feature attributions, and appends mandatory prototype disclaimers.
  - `get_model_status() -> dict[str, Any]`: Reports model readiness, artifact timestamps, and feature lists for health observability.
  - `retrain_model() -> dict[str, Any]`: Retrains pipeline against the benchmark dataset using stratified cross-validation.
- **Model Pipeline:** Employs a scikit-learn pipeline composed of `SimpleImputer(strategy='median')`, `StandardScaler()`, and `LogisticRegression(max_iter=1000, class_weight='balanced')`.

### 3.3 Weather Service (`backend/services/weather_service.py`)
- **Core Class:** `WeatherService`
- **External Integration:**
  - Queries Open-Meteo REST API (`https://api.open-meteo.com/v1/forecast`) asynchronously via `httpx.AsyncClient`.
  - Retrieves `temperature_2m`, `relative_humidity_2m`, `precipitation`, `rain`, `wind_speed_10m`, and `weather_code`.
- **Resilience Mechanics:**
  - In-Memory Cache: Caches coordinate forecasts with a 15-minute Time-To-Live (TTL), reducing redundant external HTTP calls.
  - Heuristic Fallback: If external API times out or network is down, generates a regional seasonal heuristic model based on latitude/longitude coordinates to prevent application crashes.

### 3.4 Geospatial Service (`backend/services/geospatial_service.py`)
- **Key Methods:**
  - `haversine_distance(lat1, lon1, lat2, lon2) -> float`: Computes great-circle distance in kilometers using WGS-84 spherical approximation.
  - `find_nearby_incidents(lat, lon, radius_km) -> list`: Queries the spatial bounding box from SQLite and filters candidates via Haversine evaluation.
  - `cluster_incidents(incidents, radius_km) -> list`: Groups co-located incidents occurring within defined spatial proximities to identify disaster epicenters.

### 3.5 Offline Synchronization Router (`backend/routers/sync.py`)
- **Key Endpoints:**
  - `POST /api/v3/sync/verify-key`: Checks if a specific client-generated UUID already exists in the `incidents` table.
  - `POST /api/v3/sync/verify-batch`: Accepts an array of UUIDs and returns a partitioned response: `{"existing_keys": [...], "missing_keys": [...]}`.
- **Idempotency Guarantee:** Prevents duplicate report insertion even if a client fires repeated parallel requests during spotty 3G/4G network transitions.

### 3.6 Coordination & Audit Service (`backend/routers/coordination.py`)
- **State Machine:**
  - Valid transitions: `pending_review` $\rightarrow$ `under_review` $\rightarrow$ `verified` | `escalated` | `resolved` | `rejected`.
  - Permission: Restricted to authenticated users with `coordinator` or `admin` roles.
- **Audit Logging:** Every transition automatically writes an immutable row into `coordination_activity_logs` capturing `incident_id`, `actor`, `actor_role`, `action`, `previous_status`, `new_status`, `comment`, and ISO-8601 `created_at` timestamp.

### 3.7 Multilingual Voice Extraction Service (`backend/services/voice_extraction_service.py`)
- **Key Router Endpoints:** `POST /api/v3/voice/extract` (handled via `backend/routers/voice.py`).
- **Extraction Logic:**
  - Employs Gemini 2.5 Flash for structured JSON extraction into the validated Pydantic schema `VoiceExtractedData`.
  - Extracts disaster type, landmark/location, summary, affected count, trapped count, urgency, road accessibility, and targeted clarification questions.
  - Deterministic Fallback: Automatically falls back to local multilingual regex heuristics across Marathi, Hindi, and English when the Gemini API is unreachable or unconfigured.
  - Input Invariant: Operates on finalized text transcripts. CrisisMind does not intentionally store raw microphone audio on its backend. Browser or operating-system speech services may process audio externally, depending on their configuration. Manual text reporting remains available.

### 3.8 Admin Voice Query Service (`backend/services/admin_voice_service.py`)
- **Key Router Endpoints:** `POST /api/v3/voice/admin-query` (handled via `backend/routers/voice.py`).
- **Security & Authorization:**
  - Enforces `require_responder_or_admin` security dependency (401 for unauthenticated requests, 403 for unauthorized citizen/volunteer roles).
  - Rate-limited to 30 requests/minute per client IP.
- **Intent Classification & Prohibited Mutation Blocking:**
  - Maps incoming natural language inquiries in English, Hindi, and Marathi to read-only intents (`incident_summary`, `critical_incidents`, `pending_reviews`, `coordination_telemetry`, `analytics_summary`, `activity_logs`).
  - Prohibited Mutating Actions: Explicitly detects and blocks state-modifying requests (`approve`, `reject`, `dispatch`, `assign`, `delete`) with standardized refusal notices. Voice commands cannot alter database records or deploy simulated resources.

---

## 4. Module Inter-Dependency Graph

```
[VoiceReportInput] ---> [Web Speech API (Browser)] ---> Transcript
        |
        v
[VoiceReviewPanel] ---> [/api/v3/voice/extract] ------> [VoiceExtractionService]
        | (Confirmed)                                         | (Gemini / Fallback)
        v                                                     v
 [CitizenPortal]  ---> [apiService] ---> [/incidents] -> [EmergencyAnalyzer]
        |                   |                                 |
        | (Offline)         +--------> [/api/v3/sync]         v
        v                                    |          [WeatherService]
  [IndexedDB Queue] <------------------------+                |
                                                              v
 [CoordinationCenter] -> [/api/v3/coordination] -> [ActivityAudit] -> [SQLite DB]
        |                        |                                         ^
        |                        +-----> [Simulated Assignments] ----------+
        v
[AdminVoiceAssistant] -> [/api/v3/voice/admin-query] -> [AdminVoiceService] (Read-Only)
```

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

