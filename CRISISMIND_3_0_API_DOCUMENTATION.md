# CRISISMIND 3.0 — API DOCUMENTATION & ENDPOINT SPECIFICATION
## Comprehensive REST & WebSocket API Specification

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Total Endpoints:** 89 Verified Endpoints  
**Protocol:** HTTP/1.1, HTTP/2, WebSocket (WSS)  
**Authentication Scheme:** Bearer JWT (`Authorization: Bearer <token>`) & Public Token  

---

## 1. Authentication & Security Architecture

CrisisMind 3.0 enforces a strict Role-Based Access Control (RBAC) hierarchy across its API:

| Role Name | Access Scope | Representative Endpoints |
| :--- | :--- | :--- |
| **Public / Citizen** | Unauthenticated or Tracking Token | Submit incident, track token, register volunteer, health probes |
| **Volunteer / Responder** | Authenticated (`role: volunteer`) | View matched tasks, toggle availability, update task status |
| **Coordinator** | Authenticated (`role: coordinator`) | Incident review queue, audit logs, stage simulated assignments |
| **Administrator** | Authenticated (`role: admin`) | Full system oversight, telemetry metrics, user management |

---

## 2. API Endpoints by Domain

### 2.1 Authentication & Profile (`/auth`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/auth/login` | None | Authenticate with username and password; returns JWT token and role |
| `POST` | `/auth/logout` | Bearer Token | Invalidate active session |
| `GET` | `/auth/me` | Bearer Token | Return currently authenticated user profile and permissions |

### 2.2 Incident Intake & Citizen Tracking

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/analyze-report` | None | Analyze emergency description and calculate crisis score |
| `POST` | `/analyze-report-with-image` | None | Multimodal intake accepting multipart form data (text + image file) |
| `POST` | `/analyze-image` | None | Analyze standalone image for disaster visual markers |
| `POST` | `/analyze-sos` | None | High-priority panic button intake with immediate GPS broadcast |
| `GET` | `/incidents` | Optional | Retrieve list of recorded incidents (filtered by status or disaster) |
| `GET` | `/incidents/{id}` | Optional | Retrieve full details of a specific incident |
| `PATCH` | `/incidents/{id}/status`| Coordinator | Update status of an incident (`under_review`, `verified`, etc.) |
| `GET` | `/citizen/track/{token}` | None | Public citizen tracking endpoint using 8-character token |

### 2.3 Emergency Coordination Engine (`/api/v3/coordination`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v3/coordination/reviews` | Coordinator | Fetch pending, verified, or escalated incident review queue |
| `GET` | `/api/v3/coordination/reviews/{id}` | Coordinator | Fetch complete review dossier including AI suggestions & weather |
| `POST`| `/api/v3/coordination/reviews/{id}/status` | Coordinator | Transition review status with required coordinator comment |
| `POST`| `/api/v3/coordination/reviews/{id}/comments`| Coordinator | Append comment to incident review discussion thread |
| `GET` | `/api/v3/coordination/assignments` | Coordinator | List all simulated resource and volunteer assignments |
| `POST`| `/api/v3/coordination/assignments` | Coordinator | Stage simulated assignment (`is_simulation=1`) |
| `PATCH`|`/api/v3/coordination/assignments/{id}/status`| Coordinator | Update status of simulated assignment |
| `GET` | `/api/v3/coordination/activity` | Coordinator | Fetch immutable audit trail of all coordinator actions |
| `GET` | `/api/v3/coordination/telemetry` | Coordinator | Fetch coordination throughput metrics and response times |

### 2.4 Offline-First Synchronization (`/api/v3/sync`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v3/sync/verify-key` | None | Check whether client-generated UUID exists in database |
| `POST` | `/api/v3/sync/verify-batch` | None | Batch check array of UUIDs; returns existing and missing sets |
| `GET` | `/api/v3/sync/status` | None | Returns sync engine status, pending count, and server timestamp |

### 2.5 Machine Learning Prediction Engine (`/api/v3/ml`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v3/ml/predict` | None | Run flood-risk inference on 10-feature vector |
| `GET` | `/api/v3/ml/evaluation` | None | Return cross-validation & holdout evaluation metrics |
| `GET` | `/api/v3/ml/model-info` | None | Return model algorithm, version, training date, feature weights |
| `POST` | `/api/v3/ml/retrain` | Admin | Retrain model pipeline on benchmark dataset |
| `GET` | `/api/v3/ml/status` | None | Health status of ML model service |

### 2.6 Geospatial Intelligence (`/api/v3/geospatial`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v3/geospatial/distance` | None | Compute Haversine distance between two coordinates in km |
| `GET` | `/api/v3/geospatial/incidents/nearby` | None | Query incidents within a specified radius (km) |
| `POST` | `/api/v3/geospatial/clusters` | None | Calculate spatial incident clusters using radius clustering |
| `GET` | `/api/v3/geospatial/context` | None | Retrieve geographic bounding box, terrain, and road context |
| `GET` | `/api/v3/geospatial/status` | None | Return geospatial service operational status |

### 2.7 Live Weather Intelligence (`/api/v3/weather`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v3/weather/current` | None | Ingest real-time weather from Open-Meteo for given lat/lon |
| `GET` | `/api/v3/weather/forecast` | None | Return 24-hour meteorological forecast for incident planning |
| `GET` | `/api/v3/weather/status` | None | Return weather API connection health and cache hit ratio |

### 2.8 Operational Monitoring & Telemetry (`/api/v3/monitoring`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v3/monitoring/health` | None | Kubernetes / Docker liveness probe (`{"status": "healthy"}`) |
| `GET` | `/api/v3/monitoring/readiness` | None | Service readiness probe verifying database WAL availability |
| `GET` | `/api/v3/monitoring/metrics` | Admin | Returns P50, P90, P99 request latency percentiles & counters |
| `GET` | `/api/v3/monitoring/dependencies`| Admin | Returns connectivity health of SQLite, Open-Meteo, WebSockets |

### 2.9 Voice Intelligence Engine (`/api/v3/voice`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v3/voice/extract` | None (Public) | Extract structured emergency incident parameters from confirmed speech transcript with Gemini 2.5 Flash and deterministic fallback |
| `POST` | `/api/v3/voice/admin-query` | Responder / Admin | Process authenticated, read-only situational awareness queries with structured answer, TTS text, and intent classification |

### 2.10 Volunteer Management (`/volunteers`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/volunteers/register` | None | Register new volunteer with skills, service area, and contact |
| `GET` | `/volunteers` | Coordinator | List all registered volunteers |
| `GET` | `/volunteers/{id}` | Coordinator | Get full profile of a specific volunteer |
| `PATCH`| `/volunteers/{id}/status` | Admin | Approve, suspend, or verify volunteer status |
| `GET` | `/volunteers/me` | Volunteer | Fetch current volunteer's profile and active status |
| `PATCH`| `/volunteers/me/availability`| Volunteer | Toggle volunteer availability (`available`, `busy`, `offline`) |
| `GET` | `/volunteers/match/{id}` | Coordinator | Proximity-match qualified volunteers for an incident |
| `POST` | `/volunteers/assignments` | Coordinator | Create volunteer mission assignment |
| `GET` | `/volunteers/assignments/all` | Coordinator | View all volunteer assignment records |
| `GET` | `/volunteers/me/assignments` | Volunteer | List assignments dispatched to current volunteer |
| `PATCH`| `/volunteers/me/assignments/{id}/status` | Volunteer | Update mission progress (`accepted`, `en_route`, `completed`) |
| `PATCH`| `/volunteers/assignments/{id}/cancel` | Coordinator | Cancel volunteer assignment |
| `GET` | `/volunteers/service-areas` | None | Return list of supported operational dispatch districts |
| `GET` | `/volunteers/stats` | Coordinator | Summary metrics on volunteer readiness |

### 2.11 Digital Twin & Simulation Lab (`/api/v2/digital-twin`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v2/digital-twin/city` | None | Fetch topological 2D elevation grid of virtual "River City" |
| `POST` | `/api/v2/digital-twin/simulate`| None | Execute hydrodynamic cellular automata diffusion scenario |
| `GET` | `/api/v2/digital-twin/weather` | None | Return virtual weather conditions within simulated municipality |
| `GET` | `/api/v2/digital-twin/scenarios`| None | List saved simulation scenarios |
| `POST` | `/api/v2/digital-twin/scenarios`| None | Save a scenario parameter configuration |
| `GET` | `/api/v2/digital-twin/scenarios/{id}` | None | Retrieve specific simulation configuration |

### 2.12 Resources & Optimization (`/resources`, `/api/v2/resources`)

| Method | Path | Auth Required | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/resources` | None | Fetch inventory of physical emergency equipment |
| `POST` | `/api/v2/resources/optimize` | None | Run resource allocation optimization algorithm |
| `GET` | `/api/v2/resources/optimization-summary` | None | Summary of resource utilization and capacity bounds |

### 2.13 Real-Time WebSockets (`/ws`)

| Protocol | Path | Description |
| :--- | :--- | :--- |
| `WSS` | `/ws` | Real-time broadcast channel for new verified incidents & alerts |
| `GET` | `/ws/status` | Diagnostic endpoint returning active connected socket count |

---

## 3. Sample Request & Response Schemas

### 3.1 ML Prediction Request & Response (`POST /api/v3/ml/predict`)

**Request Payload:**
```json
{
  "rainfall_mm": 185.5,
  "temperature_c": 26.2,
  "humidity_pct": 88.0,
  "river_level_m": 7.4,
  "drainage_capacity_pct": 35.0,
  "elevation_m": 42.0,
  "slope_deg": 4.5,
  "soil_saturation_pct": 82.0,
  "distance_to_water_m": 120.0,
  "historical_flood_occurred": 1
}
```

**Response Payload (HTTP 200 OK):**
```json
{
  "predicted_class": "High",
  "confidence": 0.8842,
  "class_probabilities": {
    "Low": 0.0125,
    "Medium": 0.1033,
    "High": 0.8842
  },
  "model_name": "LogisticRegression",
  "model_version": "v1.0.0",
  "disclaimer": "EDUCATIONAL RESEARCH PROTOTYPE: This prediction is generated from a model trained on synthetic benchmark data. It is NOT a certified early warning system."
}
```

### 3.2 Batch Idempotency Verification (`POST /api/v3/sync/verify-batch`)

**Request Payload:**
```json
{
  "idempotency_keys": [
    "c8f0e52a-9f5b-4395-86b2-6019a86b3b21",
    "d23a67b1-2e99-4c12-9c44-59e51c14022a"
  ]
}
```

**Response Payload (HTTP 200 OK):**
```json
{
  "existing_keys": [
    "c8f0e52a-9f5b-4395-86b2-6019a86b3b21"
  ],
  "missing_keys": [
    "d23a67b1-2e99-4c12-9c44-59e51c14022a"
  ]
}
```

### 3.3 Voice Emergency Extraction (`POST /api/v3/voice/extract`)

**Overview & Safety Workflow:**
- **Endpoint Purpose:** Performs structured extraction of emergency incident parameters from confirmed speech transcript text.
- **Request Model:** `VoiceExtractionRequest`
  - `transcript` (`str`, required, 3–3000 chars): Confirmed speech transcript text to analyze.
  - `language` (`str`, optional, max 15 chars, default `"en-IN"`): Spoken language/locale code (`mr-IN`, `hi-IN`, `en-IN`).
- **Response Model:** `VoiceExtractedData`
  - `disaster_type` (`str | None`): Classified canonical disaster (`Flood`, `Fire`, `Earthquake`, `Cyclone`, or `null`).
  - `location` (`str | None`): Extracted physical location, street, or landmark (`null` if unmentioned).
  - `incident_description` (`str`): Fact-checked concise summary of the reported emergency.
  - `people_affected` (`int | None`): Count of affected individuals (`null` if unmentioned; never assumed 0).
  - `people_trapped` (`int | None`): Count of trapped/stranded individuals (`null` if unmentioned).
  - `vulnerable_people` (`list[str]`): Demographic vulnerability tags (e.g., `["children", "elderly"]`).
  - `urgency` (`str`): Urgency triage level (`Low`, `Moderate`, `High`, `Very High`).
  - `road_accessibility` (`str | None`): Road access condition (`Blocked`, `Impassable`, `Flooded`, `Clear`, or `null`).
  - `missing_information` (`list[str]`): Critical incident parameters absent from the transcript.
  - `clarification_questions` (`list[str]`): Contextual follow-up questions formulated in the citizen's language.
  - `confidence` (`float`, 0.0–1.0): Algorithmic extraction confidence score.
  - `provider` (`str`): Extraction backend attribution (`gemini` or `deterministic_fallback`).
  - `raw_transcript` (`str`): Unmodified input transcript text.
  - `language` (`str`): Language locale used for extraction.
- **Speech Processing Boundary:** Voice transcription is handled on the client device through the browser Web Speech API (`webkitSpeechRecognition`). Depending on browser vendor and host operating system configuration, speech audio may be processed externally by browser vendor speech recognition services. CrisisMind does not intentionally store raw microphone audio on its backend; the endpoint receives and processes strictly the recognized textual transcript. Manual text reporting remains available at all times.
- **Extraction Mechanics:** Integrates Gemini 2.5 Flash (`DEFAULT_VOICE_MODEL = "gemini-2.5-flash"`). When the Gemini API is unconfigured, rate-limited, or unreachable, the service automatically engages an offline-capable, deterministic rule-based multilingual fallback using regex dictionaries.
- **Human Confirmation Gate:** Spoken emergency reports are never committed to the database automatically. Extracted fields are displayed in `VoiceReviewPanel.jsx` where citizens can inspect and edit parameters. Upon explicit citizen confirmation, the validated incident payload is submitted through the standard incident intake pipeline (`/api/analysis/submit`), subject to standard rate limiting and database deduplication.
- **Validation & Error Responses:**
  - `HTTP 422 Unprocessable Entity`: Transcript length < 3 characters or > 3000 characters, or empty/whitespace input.
  - `HTTP 429 Too Many Requests`: Client IP exceeds sliding-window rate limit (voice rate limiter).
  - `HTTP 500 Internal Server Error`: Unhandled server-side processing failure.

**Request Payload (`VoiceExtractionRequest`):**
```json
{
  "transcript": "Heavy flooding near Deccan Gymkhana bridge, water rising fast, three elderly people trapped in ground floor shop.",
  "language": "en-IN"
}
```

**Response Payload (`VoiceExtractedData`, HTTP 200 OK):**
```json
{
  "disaster_type": "Flood",
  "location": "Deccan Gymkhana bridge",
  "incident_description": "Severe flooding near Deccan Gymkhana bridge with water rising rapidly and 3 elderly individuals trapped in a ground-floor shop.",
  "people_affected": 3,
  "people_trapped": 3,
  "vulnerable_people": [
    "elderly"
  ],
  "urgency": "High",
  "road_accessibility": "Flooded",
  "missing_information": [],
  "clarification_questions": [],
  "confidence": 0.95,
  "provider": "gemini",
  "raw_transcript": "Heavy flooding near Deccan Gymkhana bridge, water rising fast, three elderly people trapped in ground floor shop.",
  "language": "en-IN"
}
```

### 3.4 Admin Voice Query (`POST /api/v3/voice/admin-query`)

**Overview & Safety Workflow:**
- **Endpoint Purpose:** Authenticated, strictly read-only natural language query interface for emergency coordinators, responders, and administrators.
- **Request Model:** `AdminVoiceQueryRequest`
  - `query` (`str`, required, 3–1000 chars): Spoken or typed administrative inquiry.
  - `language` (`str`, optional, max 15 chars, default `"en-IN"`): Query language locale (`mr-IN`, `hi-IN`, `en-IN`).
- **Response Model:** `AdminVoiceQueryResponse`
  - `answer` (`str`): Visible structured textual answer for screen display.
  - `spoken_text` (`str`): Sanitized text formatted for browser speech synthesis playback (TTS).
  - `intent` (`str`): Identified operational intent name or `unknown` / `prohibited_action`.
  - `language` (`str`): Response language locale (`mr-IN`, `hi-IN`, `en-IN`).
  - `timestamp` (`str`): ISO 8601 response generation timestamp.
  - `is_prohibited` (`bool`): `true` if the query attempted a prohibited state-modifying action; otherwise `false`.
  - `data` (`dict[str, Any] | None`): Structured operational data cards (counts, telemetry, activity logs).
- **Authentication & Role-Based Authorization:** Strictly enforces the `require_responder_or_admin` dependency. Requests require an `Authorization: Bearer <token>` header.
  - `HTTP 401 Unauthorized`: Missing or invalid bearer token.
  - `HTTP 403 Forbidden`: Authenticated user lacks `responder` or `admin` role (citizens and unverified volunteers are rejected).
- **Supported Read-Only Intents (Allowlist):**
  - `incident_summary`: Aggregated total, active, and pending incident counts across categories.
  - `critical_incidents`: High-severity incidents requiring tactical coordinator attention.
  - `pending_reviews`: Unreviewed submissions currently in the human review queue.
  - `coordination_telemetry`: Operational resource capacity and deployed simulated equipment counts.
  - `analytics_summary`: System performance metrics, average crisis score, and hazard distribution.
  - `activity_logs`: Recent coordinator action trail from `coordination_activity_logs`.
- **Zero-Mutation Safety Governance:** Voice queries cannot alter database records, update reviews, or deploy simulated resources. Commands attempting state modification (`approve`, `reject`, `dispatch`, `deploy`, `assign`, `delete`, `update`, `allocate`, or Marathi/Hindi counterparts like `मंजूर`, `नाकार`, `रद्द`, `स्वीकार`, `भेजो`) are intercepted and unconditionally refused with standardized safety messages (`is_prohibited: true`, `intent: "prohibited_action"`).
- **Validation & Error Responses:**
  - `HTTP 401 Unauthorized`: Unauthenticated request.
  - `HTTP 403 Forbidden`: Unauthorized user role.
  - `HTTP 422 Unprocessable Entity`: Query text < 3 characters or > 1000 characters.
  - `HTTP 429 Too Many Requests`: Client IP exceeds sliding-window rate limit (voice rate limiter).
  - `HTTP 500 Internal Server Error`: Unhandled server-side processing error.

**Request Payload (`AdminVoiceQueryRequest`):**
```json
{
  "query": "How many critical flood incidents are currently active?",
  "language": "en-IN"
}
```

**Response Payload (`AdminVoiceQueryResponse`, HTTP 200 OK):**
```json
{
  "answer": "There are currently 4 critical flood incidents recorded across the active sectors.",
  "spoken_text": "There are currently 4 critical flood incidents recorded across the active sectors.",
  "intent": "critical_incidents",
  "language": "en-IN",
  "timestamp": "2026-11-14T01:15:00.000000Z",
  "is_prohibited": false,
  "data": {
    "critical_count": 4,
    "disaster": "Flood",
    "top_locations": [
      "Deccan Gymkhana",
      "Sangamwadi Bridge"
    ]
  }
}
```

**Prohibited Mutation Refusal Example (HTTP 200 OK with Safety Enforcement):**
```json
{
  "answer": "This action cannot be performed through the voice assistant. Please use the authorized manual workflow.",
  "spoken_text": "This action cannot be performed through the voice assistant. Please use the authorized manual workflow.",
  "intent": "prohibited_action",
  "language": "en-IN",
  "timestamp": "2026-11-14T01:15:00.000000Z",
  "is_prohibited": true,
  "data": {
    "prohibited": true,
    "rule": "Zero-Autonomous-Mutation",
    "message": "This action cannot be performed through the voice assistant. Please use the authorized manual workflow."
  }
}
```

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

