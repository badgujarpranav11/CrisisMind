# CRISISMIND 3.0 — SYSTEM ARCHITECTURE DOCUMENTATION
## Deep-Dive Technical Architecture & Dataflow Specification

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Repository:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  

---

> [!IMPORTANT]
> ### Critical Research & Educational Prototype Notice
> **CrisisMind 3.0** is an academic, educational, and research decision-support prototype.
> - **Not a Certified Emergency Dispatch System:** CrisisMind 3.0 does NOT replace municipal emergency services, official civil defense agencies, or emergency telephone helplines (911/112). It is not certified for life-safety emergency operations.
> - **Simulated Resource Allocation:** All resource assignments and dispatch recommendations are strictly simulated and require human-in-the-loop coordinator approval before staging. The system never executes autonomous physical dispatches.
> - **Route Visualization Only:** Map-based routing and distance calculations are for visual decision support only and do NOT verify safe evacuation corridors or road clearance.
> - **Simplified Cellular Automata Simulation:** The Digital Twin flood diffusion engine executes a simplified 2D cellular automata simulation over a synthetic grid (`River City`), not validated physical or hydrodynamic Navier-Stokes equations.
> - **Contextual Weather Data:** Meteorological data fetched from Open-Meteo provides ambient contextual information, NOT official government weather warnings or emergency alerts.

---

## 1. Architectural Philosophy & Design Principles

CrisisMind 3.0 is built upon four foundational architectural tenets:
1. **Human-in-the-Loop Governance:** AI and machine learning algorithms generate decision-support recommendations, risk tiers, and draft allocations; they never execute autonomous emergency dispatches.
2. **Offline-First Resilience:** Network connectivity is assumed to be intermittent or severed during disasters. The system prioritizes local client buffering, persistent storage, and idempotent synchronization.
3. **Decoupled Modularity:** Frontend presentation, API routing, business services, simulation engines, machine learning pipelines, and data persistence layers are cleanly decoupled to allow independent scaling and refactoring.
4. **Observable Privacy:** Telemetry and system health metrics are continuously monitored while strictly sanitizing personally identifiable information (PII) before storage or logging.

---

## 2. High-Level Architectural Diagram

```
+-------------------------------------------------------------------------------------------------------------------+
|                                                 PRESENTATION TIER                                                 |
|                                                                                                                   |
|   +-------------------+   +-------------------------------------------------------+   +-----------------------+   |
|   |   Citizen Portal  |   |                  Coordination Center                  |   |  Monitoring Dashboard |   |
|   |  - Incident Intake|   |  - Human Review                                       |   |  - P50/P90/P99 Latency|   |
|   |  - Status Tracking|   |  - Simulated Resource Allocation (Human-in-the-Loop)  |   |  - Health Probes      |   |
|   |  - PWA Offline UI |   |  - Activity Audit                                     |   |  - Memory & Query     |   |
|   +-------------------+   +-------------------------------------------------------+   +-----------------------+   |
|             |                                         |                                           |               |
|             +-----------------------------------------+-------------------------------------------+               |
|                                                       |                                                           |
|                                 [Vite + React 19 + TailwindCSS + Leaflet GIS]                                     |
|                                                       |                                                           |
|          +--------------------------------------------+--------------------------------------------+              |
|          |                                                                                         |              |
|          v                                                                                         v              |
|   [Service Worker]                                                                   [Client-Side API Gateway]    |
|   - Cache-First Assets                                                                - Dynamic URL Resolution    |
|   - Background Fetch                                                                  - JWT Token Handling        |
|   - IndexedDB Storage Queue                                                           - Idempotency UUID Generator|
+-------------------------------------------------------------------------------------------------------------------+
                                          |
                                          | HTTPS / REST / WSS (Port 8080 or Direct)
                                          v
+---------------------------------------------------------------------------------------+
|                                  NETWORK GATEWAY TIER                                 |
|                                                                                       |
|                        Nginx Unprivileged Reverse Proxy (:8080)                       |
|   - SPA Fallback (`try_files $uri /index.html`)     - Strict Security Headers         |
|   - Reverse Proxy `/api/` -> Backend (:8000)         - WebSocket Proxying (`/ws`)     |
|   - Static Asset Caching (Immutable hashed assets)   - Rate & Payload Conditioning    |
+---------------------------------------------------------------------------------------+
                                          |
                                          | Local HTTP (Proxy Pass)
                                          v
+---------------------------------------------------------------------------------------+
|                                 APPLICATION BACKEND TIER                              |
|                                                                                       |
|                               FastAPI ASGI Server (Python 3.12)                       |
|                                                                                       |
|   +-------------------------------------------------------------------------------+   |
|   |                            CROSS-CUTTING MIDDLEWARE                           |   |
|   |   * Structured Logging Middleware (Trace ID context & Regex PII Masking)      |   |
|   |   * Latency Metrics Collector (Windowed Percentiles P50/P90/P99)              |   |
|   |   * Strict Production CORS Validation (Origin Whitelisting)                   |   |
|   |   * Decompression Bomb Protection (25 Megapixel Image Cap)                    |   |
|   +-------------------------------------------------------------------------------+   |
|                                          |                                            |
|   +--------------------------------------+----------------------------------------+   |
|   |                               ROUTING CONTROLLERS                             |   |
|   |  - /auth                 - /incidents            - /api/v3/geospatial         |   |
|   |  - /volunteers           - /clusters             - /api/v3/weather            |   |
|   |  - /api/v3/ml            - /api/v3/coordination  - /api/v3/sync               |   |
|   |  - /api/v3/monitoring    - /api/v2/digital-twin  - /api/v2/analytics          |   |
|   +-------------------------------------------------------------------------------+   |
|                                          |                                            |
|   +--------------------------------------+----------------------------------------+   |
|   |                               DOMAIN SERVICES                                 |   |
|   |  * EmergencyAnalyzer (Deterministic Triage)   * MLPredictionService (Scikit)  |   |
|   |  * WeatherService (Open-Meteo REST Client)    * GeospatialEngine (Haversine)  |   |
|   |  * IdempotencyEngine (UUID verification)      * CoordinationService (Audit)   |   |
|   |  * DigitalTwinEngine (2D Cellular Automata)   * VolunteerMatchingService      |   |
|   +-------------------------------------------------------------------------------+   |
+---------------------------------------------------------------------------------------+
                                          |
                                          | Synchronous Connection Pool
                                          v
+---------------------------------------------------------------------------------------+
|                                  PERSISTENCE TIER                                     |
|                                                                                       |
|                              SQLite 3 (WAL Engine Mode)                               |
|   - PRAGMA journal_mode=WAL                      - PRAGMA synchronous=NORMAL          |
|   - 16 Relational Tables                         - 20 B-Tree Performance Indices      |
|   - Zero-Downtime Native Online Backup API (`Connection.backup()`)                    |
|   - SHA-256 Checksum Sidecar Generation          - Automated 7-Day Purge Policy       |
+---------------------------------------------------------------------------------------+
```

---

## 3. Tier-by-Tier Technical Breakdown

### 3.1 Client Tier (Frontend PWA)
- **Framework & Tooling:** React 19 with Vite 7 and TailwindCSS 4.
- **Dynamic Endpoint Resolution ([frontend/src/config.js](file:///C:/Users/prana/CrisisMind/frontend/src/config.js)):**
  Dynamically inspects `window.location` to formulate API and WebSocket URLs. If `VITE_API_BASE_URL` or `VITE_WS_URL` are not provided, it transparently defaults to relative paths (`/api`) and switches protocols based on encryption (`http:` $\rightarrow$ `ws:`, `https:` $\rightarrow$ `wss:`).
- **Code-Splitting Architecture:** All 16 routes in [App.jsx](file:///C:/Users/prana/CrisisMind/frontend/src/App.jsx) use `React.lazy()` with `<Suspense>`, reducing the initial bundle footprint from 1.22 MB to 320 KB.
- **Offline Storage Subsystem:** Utilizes `idb` to wrap browser IndexedDB into an async key-value queue. Incidents created while `navigator.onLine === false` are assigned a persistent client UUID and saved locally.
- **Service Worker Lifecycle:** Caches core static assets (HTML, JS, CSS, Leaflet tile assets) while strictly bypassing API endpoints (`/api/*`) and auth tokens to prevent stale security caching.
- **Map-Based Route Visualization:** Leaflet and turf.js display approximate spatial vectors for map-based route visualization (not certified safe evacuation routes or real-time road clearance).
- **Voice Privacy & Speech Processing:** Voice recognition uses browser or operating-system speech services. Depending on browser configuration, speech audio may be processed by an external service. CrisisMind does not intentionally store raw microphone audio on its backend. Manual text input remains available at all times.

### 3.2 Gateway & Reverse Proxy Tier
- **Nginx Unprivileged Configuration ([frontend/nginx.conf](file:///C:/Users/prana/CrisisMind/frontend/nginx.conf)):**
  Runs as an unprivileged process on port `8080`.
- **SPA Fallback:** Implements `try_files $uri $uri/ /index.html` to allow direct browser navigation to client-side routes without 404 errors.
- **API Forwarding:** Reverse proxies `/api/` requests to the internal backend container port `8000`.
- **WebSocket Upgrade:** Inspects HTTP connection headers to forward `Upgrade $http_upgrade` and `Connection "upgrade"` to enable real-time alert broadcasts.
- **Security Headers:** Enforces `X-Frame-Options: SAMEORIGIN`, `X-Content-Type-Options: nosniff`, and `Referrer-Policy: strict-origin-when-cross-origin`.

### 3.3 Application Backend Tier
- **FastAPI / ASGI Pipeline:** Built on Starlette and Pydantic v2, providing asynchronous non-blocking routing with strict request/response data validation.
- **Security Subsystem ([backend/security.py](file:///C:/Users/prana/CrisisMind/backend/security.py)):**
  - Cryptographic token generation via PyJWT using HMAC-SHA256.
  - Multi-tier Role-Based Access Control (RBAC): `Citizen`, `Responder`, `Coordinator`, `Admin`.
  - Production security validation: In production environments, verifies that `CRISIS_SECRET_KEY` is not using default development secrets and enforces a minimum 256-bit entropy threshold.
- **Structured Logging & Privacy Middleware ([backend/services/logging_service.py](file:///C:/Users/prana/CrisisMind/backend/services/logging_service.py)):**
  - Injects a unique `X-Request-ID` UUID token into every incoming request context.
  - Sanitizes log output via regular expressions to redact phone numbers (`(?:\+91|0)?[6-9]\d{9}`), email addresses, and authorization headers.
- **Operational Metrics Middleware ([backend/services/metrics_service.py](file:///C:/Users/prana/CrisisMind/backend/services/metrics_service.py)):**
  - Tracks rolling execution times across endpoints to calculate exact P50, P90, and P99 latency percentiles without external agent overhead.

### 3.4 Persistence Tier
- **Storage Engine:** SQLite 3 utilizing Write-Ahead Logging (`WAL`).
- **Concurrency Management:** Readers do not block writers, and writers do not block readers. Reads execute concurrently across multiple threads.
- **Data Integrity & Backup:** Online database backups are taken via SQLite's native `Connection.backup()` API in chunks of 100 pages, preventing table locks during active disaster reporting.

---

## 4. End-to-End Dataflow Sequences

### 4.1 Incident Submission & Triage Dataflow
```
Citizen Portal        Frontend Sync         FastAPI Backend       Open-Meteo API      SQLite WAL DB
     |                      |                      |                     |                  |
     |--- 1. Submit ------->|                      |                     |                  |
     |    (Payload + UUID)  |                      |                     |                  |
     |                      |--- 2. POST /report ->|                     |                  |
     |                      |    (Check Online)    |                     |                  |
     |                      |                      |-- 3. Check UUID --->|                  |
     |                      |                      |   (Idempotency)     |                  |
     |                      |                      |                     |                  |
     |                      |                      |-- 4. Get Weather -->|                  |
     |                      |                      |   (Lat, Lon)        |                  |
     |                      |                      |<-- 5. Rain/Wind ----|                  |
     |                      |                      |                     |                  |
     |                      |                      |-- 6. Exec Triage -->|                  |
     |                      |                      |   (Score + Factors) |                  |
     |                      |                      |                     |                  |
     |                      |                      |-- 7. Insert Record ------------------->|
     |                      |                      |   (Status: Pending)                    |
     |                      |<-- 8. Return 201 ----|                                        |
     |                      |    (Token + Score)   |                                        |
     |<-- 9. Show Success --|                      |                                        |
```

### 4.2 Offline Storage & Resilient Synchronization Dataflow
```
Citizen Portal        IndexedDB Queue       Network Monitor       FastAPI Backend      SQLite WAL DB
     |                      |                      |                     |                  |
     |--- 1. Submit ------->|                      |                     |                  |
     |    (Network Offline) |                      |                     |                  |
     |                      |-- 2. Store Draft --->|                     |                  |
     |                      |   (Key: UUID)        |                     |                  |
     |<-- 3. Show Offline --|                      |                     |                  |
     |    Receipt Token     |                      |                     |                  |
     |                      |                      |                     |                  |
     |                      |                 [Network Resumes]          |                  |
     |                      |                      |                     |                  |
     |                      |<-- 4. Trigger Sync --|                     |                  |
     |                      |                      |                     |                  |
     |                      |--- 5. Batch Verify Keys ------------------>|                  |
     |                      |                      |                     |-- 6. Check DB -->|
     |                      |<-- 7. Pending Keys Only -------------------|                  |
     |                      |                      |                     |                  |
     |                      |--- 8. Submit Missing Incidents ----------->|                  |
     |                      |                      |                     |-- 9. Insert ---->|
     |                      |<-- 10. Confirm 201 ------------------------|                  |
     |                      |                      |                     |                  |
     |                      |-- 11. Purge Synced ->|                     |                  |
```

### 4.3 Human-in-the-Loop Coordination Review Dataflow
```
Coordinator UI        Coordination Router     Audit Service       Simulation Engine     SQLite DB
     |                        |                     |                     |                 |
     |--- 1. Fetch Queue ---->|                     |                     |                 |
     |    GET /reviews        |------------------------------------------------------------>|
     |<-- 2. Pending List ----|                     |                     |                 |
     |                        |                     |                     |                 |
     |--- 3. Approve & ------>|                     |                     |                 |
     |    Stage Assignment    |-- 4. Verify Role -->|                     |                 |
     |                        |   (RBAC Check)      |                     |                 |
     |                        |                     |                     |                 |
     |                        |-- 5. Stage Draft ------------------------>|                 |
     |                        |   (Flag: is_simulation=1)                 |                 |
     |                        |                     |                     |                 |
     |                        |-- 6. Write Audit -->|                     |                 |
     |                        |   Log Activity      |-------------------------------------->|
     |                        |                     |                     |                 |
     |<-- 7. 200 OK Confirmed-|                     |                     |                 |
```

---

## 5. Security Architecture & Boundary Isolation

1. **Synthetic Simulation Boundary:** Real-world incident geographic markers (stored with actual latitude/longitude) are completely isolated from Digital Twin simulations. Digital twin scenarios run strictly within a virtual topological coordinate matrix (`River City`) to prevent false alarm dispatches in real jurisdictions.
2. **CORS Boundary:** In production mode, the server strictly validates `Origin` headers against an explicit domain whitelist. Cross-origin requests from unauthorized external sites are rejected with HTTP 403 Forbidden.
3. **Payload Inspection:** Incoming image attachments are inspected by Pillow before processing. Files exceeding 25 million pixels or failing header structure checks are rejected to protect server CPU and memory.

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

