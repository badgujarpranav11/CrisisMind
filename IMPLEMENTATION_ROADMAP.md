# CrisisMind — Engineering Implementation Roadmap

> **Document Version:** 1.0.0  
> **Target:** Production-grade, AI-powered multi-disaster decision-support and emergency coordination platform  
> **Last Updated:** 2026-10-31  

---

## 1. Executive Architecture Summary & Baseline State

CrisisMind currently operates as a working **single-page urban flood emergency prototype**. It integrates FastAPI, React 19 + Vite, local SQLite persistence, Google Gemini AI (with heuristic rule-based fallbacks), Nominatim geocoding, OpenWeatherMap intelligence, and Leaflet interactive mapping.

While the core triage scoring and resource recommender are functional, the application lacks:
- Separation of public citizen reporting from authority command operations.
- Real-time event streaming (WebSockets).
- Auto-GPS one-tap SOS emergency triggering.
- Spatiotemporal duplicate clustering.
- Offline submission queueing (PWA).
- Volunteer and field responder lifecycle management.
- Multi-disaster domain handling beyond urban flooding.

---

## 2. Capability Gap Matrix (Blueprint vs. Verified Reality)

| Capability Area | Blueprint Specification | Verified Codebase Reality | Status |
|---|---|---|---|
| **Incident Reporting** | Multi-disaster text + photo with GPS | Text input + photo upload with Nominatim geocoding | **Implemented** |
| **Triage & Priority** | 4-tier triage (Immediate, Urgent, Delayed, Monitor) | 5-factor scoring (0–100) mapped to Low/Moderate/High/Critical | **Implemented** |
| **Vision Damage Analysis** | Gemini Vision assessing flood, damage, road status | Gemini 2.5 Vision with Pillow verification & mock fallback | **Implemented** |
| **Live Weather & Geocoding** | OpenWeatherMap + Nominatim coordinates | Functional with coordinates-based weather severity adjustment | **Implemented** |
| **Resource Recommendation** | Proximity dispatch of nearest emergency units | Euclidean/Haversine dispatch ranker over simulated resources | **Implemented** |
| **Scenario Simulator** | What-if scenario recalculation | Interactive simulation panel (`/simulate` endpoint) | **Implemented** |
| **Interactive Map** | Map with clustered incidents and resources | Leaflet map with individual markers and interactive cluster view markers | **Implemented** |
| **Storage & Persistence** | Cloud Firestore primary + PostgreSQL roadmap | SQLite (`crisismind.db`) primary; Firestore optional/fallback | **Implemented** |
| **Dual Portals (Citizen/Admin)** | Public `/report`, `/` vs Admin `/dashboard` | Separate Landing (`/`), Citizen Portal (`/report`), Login (`/login`), and Protected Command Center (`/dashboard`) with React Router | **Implemented** |
| **Real-Time WebSockets** | Authenticated event stream for dispatchers | Authenticated FastAPI WebSocket stream (`/ws/incidents`), `useEmergencySocket` React hook with auto-reconnect, deduplication, and live triage radar | **Implemented** |
| **One-Tap SOS Panic Button** | Native GPS capture, one-tap instant alert | GPS auto-capture implemented; SOS framed as upcoming emergency integration | **Partial (Phase 5)** |
| **Duplicate Clustering** | Spatiotemporal grouping within 500m & 30m window | Haversine distance, temporal window, Jaccard keyword overlap, conflict detection, human review controls, and interactive cluster panel | **Implemented** |
| **Offline PWA** | Service Worker + IndexedDB queue | No Service Worker, no manifest, no offline queue | **Missing (Phase 7)** |
| **Volunteer Coordination** | Volunteer roster, skills, task assignments | No tables, endpoints, or UI components | **Missing (Phase 6)** |
| **Multi-Disaster Engine** | Floods, fires, earthquakes, cyclones, landslides | Prompts, resources, and UI hardcoded to flood scenarios | **Partial (Phase 5)** |
| **Authentication & RBAC** | Responder auth with PBKDF2, signed tokens, role check | Server-side PBKDF2 auth, signed tokens, protected status updates, coordinate fuzzing for public endpoints | **Implemented** |
| **Automated Testing** | Comprehensive backend/frontend test suite | 49 pytest backend tests passing (auth, portal, websockets, clustering, scoring, vision, simulation); oxlint 0 warnings; Vite build passing | **Implemented** |

---

## 3. Phased Implementation Plan

```
  Phase 1: Backend Modularization & Testing Harness
     │
  Phase 2: Dual Portals (Citizen vs. Command Center) & One-Tap SOS
     │
  Phase 3: Real-Time WebSockets & Push Alerting
     │
  Phase 4: Spatiotemporal Incident Clustering & Deduplication
     │
  Phase 5: Multi-Disaster Expansion (Earthquake, Fire, Cyclone, Industrial)
     │
  Phase 6: Volunteer Management & Field Responder Coordination
     │
  Phase 7: Offline PWA & Mesh/Low-Bandwidth Queueing
     │
  Phase 8: Security Hardening, Authentication (RBAC) & Governance
```

---

### Phase 1: Backend Modularization & Test Foundation
* **Goal**: Refactor `backend/main.py` monolithic structure into scalable FastAPI `APIRouter` modules and create an automated testing baseline.
* **Tasks**:
  1. Split `main.py` into routers:
     - `backend/routers/incidents.py` (`/incidents`, `/analyze-report`, `/analyze-report-with-image`)
     - `backend/routers/resources.py` (`/resources`, `/dispatch`)
     - `backend/routers/simulation.py` (`/simulate`)
     - `backend/routers/system.py` (`/health`, `/meta`)
  2. Expand SQLite schema (`database.py`):
     - Add `incident_status` (`reported`, `verified`, `dispatched`, `resolved`, `false_alarm`).
     - Add `cluster_id` foreign key.
     - Add `disaster_category` enum.
  3. Set up backend testing framework (`pytest`, `httpx`):
     - Unit tests for `crisis_engine.py` scoring boundaries.
     - Integration tests for `/analyze-report` with fallback NLP.
     - Tests for `/simulate` and SQLite persistence.
  4. Set up frontend test runner (Vitest + React Testing Library).

---

### Phase 2: Dual Portals & One-Tap SOS Mode
* **Goal**: Separate public victim/citizen workflows from authority command center views.
* **Tasks**:
  1. Install and configure `react-router` in `frontend/`.
  2. Implement **Citizen Portal** (`/` and `/report`):
     - Mobile-first, streamlined emergency form.
     - Floating high-contrast **"ONE-TAP SOS"** trigger.
     - Automated browser geolocation hook (`navigator.geolocation`) with high accuracy fallback.
     - Public shelter and safety alerts viewer (`/shelters`, `/alerts`).
  3. Implement **Command Center** (`/dashboard`):
     - Dark-mode tactical layout.
     - Incident triage queue ordered by Crisis Priority Rank (Immediate ➔ Monitor).
     - Incident detail inspection modal with damage photo inspector and AI reasoning.
     - Integrated What-If simulator and resource status panel.

---

### Phase 3: Real-Time Event Streaming (WebSockets)
* **Goal**: Deliver zero-latency live situational awareness to dispatchers without page reloads.
* **Tasks**:
  1. Add native FastAPI WebSocket endpoint (`/ws/incidents`).
  2. Build a connection manager (`ConnectionManager`) supporting:
     - Broadcast to all connected command center dispatchers.
     - Topic/zone-filtered alert broadcasting.
  3. Connect frontend React hook (`useWebSocket`):
     - Live badge updates on incoming incidents.
     - Audio alert ping for `CRITICAL / IMMEDIATE` triage incidents.
     - Visual radar ping animation on the interactive map.

---

### Phase 4: Spatiotemporal Clustering & Duplicate Detection
* **Goal**: Prevent dispatcher cognitive overload and wasted resources when dozens report the same incident.
* **Tasks**:
  1. Build a clustering service (`backend/services/clustering_service.py`):
     - Spatial window: 500 meters (Haversine formula).
     - Temporal window: 30 minutes.
  2. Automatic Cluster Lifecycle:
     - First report creates a new Incident Cluster.
     - Successive reports within bounds attach to the cluster, bumping the cluster confirmation count.
     - Auto-escalate cluster triage priority if report frequency spikes (e.g., 5+ reports in 10 minutes).
  3. Gemini Semantic Deduplication:
     - Compare report descriptions to identify distinct micro-events (e.g. "tree fallen" vs "submerged bus" on the same road).
  4. Map Marker Clustering:
     - Integrate `react-leaflet-cluster` for smooth zooming and expansion.

---

### Phase 5: Multi-Disaster Engine Expansion [COMPLETED]
* **Goal**: Expand beyond floods into Earthquakes, Fires, and Cyclones with unified explainable scoring and tailored simulated response plans.
* **Delivered & Verified**:
  1. **Canonical Categories**: Consistent title-cased naming across database, APIs, and UI (`Flood`, `Fire`, `Earthquake`, `Cyclone`).
  2. **Modular Strategy Engine**: `backend/services/disaster_engine.py` with extensible `DisasterStrategy` base class and concrete strategies (`FloodStrategy`, `FireStrategy`, `EarthquakeStrategy`, `CycloneStrategy`).
  3. **Deterministic & AI Triage**: `emergency_analyzer.py` and `gemini_service.py` extract disaster-specific indicators (smoke/flames for fire, rubble/structural collapse for earthquake, storm surge/gale debris for cyclone, inundation for flood) with auto-detection fallback.
  4. **Scoring Reconciled**: Unified explainable 0–100 scoring contract in `crisis_score.py` and `crisis_engine.py` ensuring the sum of factor breakdown points matches the displayed crisis score.
  5. **Multimodal Vision Fallback**: `image_analyzer.py` and `vision_service.py` calibrated for fire/smoke hues, water submergence, and structural rubble with explicit prototype disclaimers.
  6. **Simulated Resource Expansion**: `resource_recommender.py` expanded with `Fire Brigade`, `HazMat Team`, `USAR Team`, `Canine Unit`, `Structural Assessment Team`, `Tree Clearance Crew`, `Emergency Power Unit`, and `Evacuation Transport`.
  7. **Multi-Disaster What-If Simulator**: `backend/routers/simulation.py` and `SimulationPanel.jsx` supporting dynamic disaster-specific condition overrides and quick scenario presets without persistent database mutation.
  8. **Citizen & Command Portals**: `/report` updated with disaster selector and dynamic quick tags; `/dashboard` updated with disaster category filter, badges (`🌊`, `🔥`, `🏚️`, `🌀`), and map marker tags.
  9. **Duplicate Clustering Isolation**: `clustering_service.py` prohibits grouping candidate reports across differing disaster types even at identical coordinates.
  10. **Verification Suite**: 57 automated pytest tests passing in 1.80s; `oxlint` (0 errors) and Vite production build passing cleanly.

---

### Phase 6: Volunteer & Field Responder Coordination [COMPLETED]
* **Goal**: Coordinate on-the-ground community volunteers and field personnel with role-based security, disaster-specific skill matching, and safe simulated task assignments.
* **Delivered & Verified**:
  1. **SQLite Database Architecture**:
     - Created tables `volunteers`, `volunteer_skills`, `volunteer_approval_logs`, `volunteer_assignments`, and `volunteer_assignment_logs`.
     - Preserved all Phase 1–5 tables (`incidents`, `clusters`, `cluster_reviews`, `resources`, `users`).
     - Seeded baseline approved and pending demo volunteers for immediate exercise evaluation.
  2. **Volunteer Registration & Verification Workflow**:
     - Public registration via `/volunteers/register` and React page `/volunteer/register`.
     - Initial review status strictly initialized to `pending` (no automatic authorization).
     - Full residential addresses avoided; coordinates fuzzed to ~1.1km grid precision to protect privacy.
  3. **Role-Based Access Control (RBAC) & Privacy Enforcement**:
     - Strict server-side role separation (`admin`, `responder`, `volunteer`, `citizen`).
     - Volunteers restricted to self-profile and assigned simulated tasks (cannot view raw incident PII or approve others).
     - Contact details masked for non-commanders and in WebSocket payloads.
  4. **Commander Approval Queue & Availability Management**:
     - Commander review actions (`approved`, `rejected`, `suspended`) with immutable audit logging.
     - On-duty availability state switching (`available`, `busy`, `offline`) with update timestamps.
  5. **Disaster-Specific Skill Matching Engine**:
     - `backend/services/volunteer_matcher.py`: Tailored skill profiles across Flood (boat, evacuation), Fire (evacuation, first aid), Earthquake (triage, shelter), and Cyclone (debris clearance, shelter).
     - Strict safety exclusions and advisories prohibiting untrained volunteers from hazardous structural entry or collapse extrication.
  6. **Simulated Task Assignment Dispatch**:
     - Complete task lifecycle: `proposed` ➔ `accepted` ➔ `in_progress` ➔ `completed` / `declined` / `cancelled`.
     - Explicit `DEMO / SIMULATION` drill disclaimers across all payloads and UI elements (no live deployment claimed).
  7. **Real-Time WebSocket Updates**:
     - Structured broadcasts: `VOLUNTEER_REGISTERED`, `VOLUNTEER_STATUS_CHANGED`, `VOLUNTEER_AVAILABILITY_CHANGED`, `TASK_ASSIGNMENT_CREATED`, `TASK_ASSIGNMENT_UPDATED`.
  8. **React Frontend Portals**:
     - Dedicated Volunteer Registration Portal (`/volunteer/register`).
     - Dedicated Volunteer Console (`/volunteer/dashboard`) with availability toggles and interactive task lifecycle actions.
     - Commander Volunteer Operations Panel in `/dashboard` with 4 operational tabs (Approvals Queue, Directory, Task Dispatch, Active Tasks).
     - MapView overlay displaying approximate volunteer service hubs with toggle.
  9. **Comprehensive Verification**:
     - 69 automated backend tests passing in 2.01s (12 new volunteer coordination tests).
     - `oxlint` (0 errors, 0 warnings on 30 files) and Vite production build passing cleanly.

---

### Phase 7: Offline PWA & Low-Bandwidth Resilience [COMPLETED]
* **Goal**: Enable citizens to save and queue emergency reports even during severe cellular network degradation or blackouts, with standards-compliant PWA capabilities, versioned cache isolation, client-side IndexedDB queue, canvas image downscaling, and backend idempotency protection.
* **Delivered & Verified**:
  1. **Standards-Compliant Web App Manifest & PWA Assets**:
     - `frontend/public/manifest.webmanifest`: Configured standalone display mode, orientation, theme color (`#0d1117`), background color, and icons.
     - Vector and high-resolution icons: `pwa-icon.svg`, `pwa-192x192.png`, `pwa-512x512.png`.
     - Styled emergency fallback page: `frontend/public/offline.html` providing national emergency numbers (112, 100, 101, 108) and connection retry controls.
     - Linked manifest and meta tags in `frontend/index.html`; registered Service Worker in `frontend/src/main.jsx`.
  2. **Safe Versioned Service Worker Caching (`public/sw.js`)**:
     - Pre-caches core app shell and offline fallback.
     - Employs Stale-While-Revalidate for bundled static assets (`.js`, `.css`, SVG/PNG images).
     - Network-First with `offline.html` fallback for HTML page navigation.
     - **STRICT NETWORK-ONLY** policy for all sensitive and authenticated API endpoints (`/auth/`, `/volunteers/`, `/incidents/`, `/clusters/`, `/analyze-report`, `/analyze-image`, `/ws/`, `/simulation/`, `/resources/`, `/health`). Prevents cached stale reports from posing as live emergency intelligence.
  3. **Client-Side Offline Incident Queue (`frontend/src/services/offlineQueueService.js`)**:
     - Implemented native promise-based IndexedDB storage (`crisismind_offline_db` with `incident_drafts` store).
     - Unique client-generated idempotency keys (`generateIdempotencyKey()`).
     - Supports saving offline drafts with location, description, disaster category, compressed image data, and retry counts.
     - Draft management: `saveOfflineDraft`, `getAllDrafts`, `getPendingDrafts`, `updateDraft`, `deleteDraft`, `clearSubmittedDrafts`, and `clearAllLocalDrafts` (privacy purge).
     - Prominent UI disclaimers warning citizens that offline queued reports have **NOT** reached emergency dispatchers until synced.
  4. **Backend Idempotency & Health Probe**:
     - Database schema updated with unique index on `incidents(idempotency_key)`.
     - Endpoints `/analyze-report` and `/analyze-report-with-image` accept `idempotency_key`. Replaying a key returns the existing incident record with `is_idempotent_replay: true`, preserving the original incident ID and `tracking_token` without creating duplicates or duplicate clusters.
     - Added `/health` liveness probe endpoint in `backend/main.py`.
  5. **In-Browser Image Compression & Low-Bandwidth Mode**:
     - `frontend/src/utils/imageCompressor.js`: HTML Canvas downscaling reducing multi-megabyte photos to ~50–100KB JPEG payloads for cellular uplink resilience.
     - `frontend/src/hooks/useNetworkStatus.js`: React hook tracking `navigator.onLine`, active `/health` polling, and persistent user low-bandwidth mode toggle.
     - Citizen Portal Low-Bandwidth Mode automatically compresses photos before upload and reduces background polling frequency.
  6. **Citizen Portal & Command Center Integration**:
     - `CitizenPortal.jsx`: Added live network resilience status pill, low-bandwidth mode switch, dedicated "Offline Queue" tab with pending badge, manual "Transmit Now" and "Sync All" controls, and tracking token preservation.
     - Disconnected warning banners in `CommandDashboard.jsx` and `VolunteerDashboard.jsx` warning responders that live radar streams and dispatch operations are paused while offline.
  7. **Comprehensive Verification**:
     - 73 backend automated pytest tests passing in 2.68s (4 new idempotency and health tests).
     - `oxlint` passing with 0 errors and 0 warnings on 34 files.
     - Vite production build passing cleanly.

---

### Phase 8: Authentication, Security & Privacy Hardening
* **Goal**: Protect sensitive victim locations and lock command capabilities to verified responders.
* **Tasks**:
  1. Authentication Layer (JWT / OAuth2 / Firebase Auth):
     - Roles: `Citizen` (unrestricted reporting), `Responder` (read-only command), `Admin` (full dispatch).
  2. Secure Public Endpoints:
     - Rate limiting (`slowapi` or token bucket) on `/analyze-report` to prevent DoS.
     - Payload sanitization and MIME-type strict validation.
  3. PII & Privacy Safeguards:
     - Victim phone numbers and exact home coordinates fuzzed/blurred on the public map.
     - Full precision coordinates visible only to verified responders.
  4. CORS lockdown for production deployment origins.

---

## 4. Immediate Next Actions

1. Review and approve the Phase 1 architectural refactor.
2. Establish the baseline test suite.
3. Begin Phase 2 dual-portal router restructuring.

