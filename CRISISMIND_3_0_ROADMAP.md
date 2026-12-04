# CRISISMIND 3.0 — PRODUCTION UPGRADE & PILOT ROADMAP

**Project:** CrisisMind – AI-Assisted Multi-Disaster Emergency Decision Support System  
**Team:** ResQGrid  
**Target Milestone:** CrisisMind 3.0 Deployment-Ready Release  
**Roadmap Horizon:** 6-Month Engineering & Controlled Pilot Plan  

---

## 1. Vision & Strategy

The objective of CrisisMind 3.0 is to evolve the proven 7-phase Avishkar prototype into an industrial-strength, deployment-grade emergency intelligence system. CrisisMind 3.0 will transition from synthetic simulations to calibrated decision-support models capable of operating in actual Emergency Operation Centers (EOCs) and field command posts.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       CRISISMIND 3.0 UPGRADE JOURNEY                         │
├─────────────────┬─────────────────┬──────────────────┬──────────────────────┤
│    PHASE 1      │    PHASE 2      │     PHASE 3      │   PHASE 4 & 5        │
│ Security & Zero │ Database & High │ Real-World GIS & │ Machine Learning &   │
│  Trust Access   │   Concurrency   │ Sensor Ingestion │ Container Pilot      │
└─────────────────┴─────────────────┴──────────────────┴──────────────────────┘
```

---

## 2. Phase-by-Phase Implementation Plan

### Phase 1: Security Hardening & Zero-Trust Access Control (Priority: CRITICAL)
*Objective: Eliminate authentication bypasses, enforce strict RBAC across all Phase 1–7 endpoints, and protect against DoS/injection.*

- **1.1 Secret Rotation & Environment Enforcement:**
  - Remove all hardcoded fallback keys (`crisismind-emergency-secret-key-2026`, `crisismind-dev-responder-token`) from `security.py`.
  - Require cryptographically secure 256-bit environment variables (`CRISIS_SECRET_KEY`) at startup; fail-fast if unconfigured in production mode.
  - Implement `.env.production.template` with strict configuration validation.
- **1.2 Standard OAuth2 / JWT Migration:**
  - Transition from custom HMAC-SHA256 string splitting to standard JWT (`PyJWT` / `python-jose`).
  - Implement short-lived Access Tokens (30 minutes) + Refresh Tokens (7 days) with HTTP-only, Secure, SameSite cookies.
  - Implement token revocation and blacklisting for logged-out or compromised sessions.
- **1.3 Universal RBAC Endpoint Protection:**
  - Audit and guard all `/api/v2/*` endpoints:
    - `POST /api/v2/digital-twin/scenarios` $\rightarrow$ `require_responder_or_admin`
    - `POST /api/v2/resources/optimize` $\rightarrow$ `require_responder_or_admin`
    - `GET /api/v2/analytics/export` $\rightarrow$ `require_responder_or_admin`
    - `POST /api/v2/satellite/analyze` $\rightarrow$ Enforce per-user / IP rate limits and auth guards.
- **1.4 File Upload & Decompression Bomb Hardening:**
  - Enforce `Image.MAX_IMAGE_PIXELS = 25_000_000` to prevent memory exhaustion / decompression bombs.
  - Verify magic byte signatures (MIME sniffing) rather than trusting client `Content-Type`.
  - Implement optional virus scanning hook (ClamAV) for uploads.
- **1.5 Dynamic CORS Configuration:**
  - Replace hardcoded localhost arrays in `main.py` with an environment-driven regex/allowlist (`CRISIS_ALLOWED_ORIGINS`).

---

### Phase 2: Database Modernization & Concurrency Scaling (Priority: HIGH)
*Objective: Prevent write-lock contention, enable high-velocity incident ingestion, and establish migration tracking.*

- **2.1 SQLite WAL Mode & Connection Tuning (Immediate Mitigation):**
  - Enable Write-Ahead Logging (`PRAGMA journal_mode=WAL;`) and synchronous normal mode (`PRAGMA synchronous=NORMAL;`).
  - Configure `busy_timeout = 10000` (10 seconds) on all database connections to prevent `database is locked` crashes during write peaks.
- **2.2 Migration to PostgreSQL + PostGIS (Production Target):**
  - Implement SQLAlchemy 2.0 ORM models with dual-dialect support (SQLite for local offline edge / PostgreSQL for centralized cloud).
  - Provision PostGIS for genuine spatial indexing (`ST_DWithin`, `ST_Contains`, `ST_Intersects`) replacing approximate Euclidean bounding boxes.
- **2.3 Database Migration Framework (Alembic):**
  - Deprecate manual `ALTER TABLE` checks in `init_db()`.
  - Initialize Alembic version-controlled migration scripts for reliable, zero-downtime schema upgrades.
- **2.4 Automated Backup & Recovery:**
  - Implement automated daily hot backups using SQLite `VACUUM INTO` or PostgreSQL `pg_dump` with S3/GCS replication.

---

### Phase 3: Real-World Data Ingestion & GIS Integration (Priority: HIGH)
*Objective: Replace synthetic mock parameters with empirical meteorological, topological, and infrastructure datasets.*

- **3.1 Live Meteorological Telemetry Pipeline:**
  - Integrate live open weather APIs (Open-Meteo flood API, IMD weather radar, ECMWF Copernicus).
  - Implement background caching daemon updating citywide precipitation forecasts hourly.
  - Graceful degradation: If live APIs become unreachable during severe storms, automatically fall back to cached weather.
- **3.2 OpenStreetMap (OSM) Road Network Ingestion:**
  - Ingest real OpenStreetMap road topology for the target pilot jurisdiction (e.g. Pune Municipal Corporation / Mumbai Suburban).
  - Compute actual routing distances and flood cutoffs based on real OSM road classifications (highway, primary, secondary).
- **3.3 Digital Elevation Model (DEM) Calibration:**
  - Replace hardcoded zone elevations with 30-meter resolution SRTM / Copernicus Digital Elevation Models.
  - Calculate realistic slope vectors and overland flow paths for runoff accumulation.
- **3.4 Official Critical Infrastructure Registry:**
  - Connect to official government open-data registries for hospitals, fire stations, community shelters, and police precincts.

---

### Phase 4: Algorithmic Calibration & AI/ML Evolution (Priority: MEDIUM)
*Objective: Transition from purely heuristic rule engines to calibrated, empirically verified statistical models.*

- **4.1 Supervised Multilingual NLP Triage:**
  - Collect and annotate a benchmark corpus of multilingual disaster social media & 112 call transcripts (English, Hindi, Marathi).
  - Fine-tune a lightweight multilingual transformer (e.g. `IndicBERT` or `XLM-RoBERTa-mini`) for incident severity and disaster categorization.
  - Benchmark accuracy, F1-score, and latency against the existing regex heuristic baseline.
- **4.2 Satellite Multispectral & SAR Radar Processing:**
  - Integrate Sentinel-1 Synthetic Aperture Radar (SAR) Ground Range Detected (GRD) data for all-weather, day-and-night flood mapping through dense cloud cover.
  - Ingest Sentinel-2 optical imagery to compute calibrated Normalized Difference Water Index (NDWI):
    $$\text{NDWI} = \frac{\text{Green} - \text{NIR}}{\text{Green} + \text{NIR}}$$
- **4.3 Edge Speech Transcription:**
  - Deploy quantized server-side / on-device speech models (`whisper.cpp` / `Whisper-base-ONNX`) for consistent Hindi/Marathi voice reporting across all mobile browsers.

---

### Phase 5: Containerization, Monitoring & Controlled Pilot Readiness (Priority: HIGH)
*Objective: Package the complete system for reproducible, secure deployment and execute controlled agency pilot testing.*

- **5.1 Production Containerization:**
  - Author multi-stage `Dockerfile` (optimized Python runtime + static frontend assets).
  - Author `docker-compose.yml` orchestrating:
    - FastAPI Backend (Uvicorn / Gunicorn)
    - Redis (Message broker & rate limiter)
    - PostgreSQL + PostGIS (Spatial persistence)
    - Caddy / Nginx (Automated Let's Encrypt TLS reverse proxy)
- **5.2 Distributed Real-Time Architecture:**
  - Refactor `ConnectionManager` in `websocket_manager.py` to use Redis PUB/SUB for seamless multi-worker event broadcasting.
- **5.3 Observability & Telemetry:**
  - Expose `/metrics` endpoint using `prometheus-fastapi-instrumentator`.
  - Structured JSON audit logging (RFC 5424) for compliance and incident investigations.
- **5.4 Controlled Pilot Execution Protocol:**
  - Conduct table-top simulation exercise with local disaster responders (NDRF / Civil Defence volunteers).
  - Validate emergency dispatch recommendations against manual commander decisions.
  - Measure end-to-end report transmission latency, offline sync reliability, and battery consumption on mobile devices.

---

## 3. Upgrade Phases: Complexity & Resource Estimates

| Phase | Milestone Name | Estimated Effort | Technical Complexity | Core Dependencies | Avishkar / Pilot Readiness |
|:---:|:---|:---:|:---:|:---|:---:|
| **1** | Security Hardening & Zero-Trust RBAC | 2 Weeks | Moderate | `PyJWT`, `passlib`, `bleach` | **Essential Pre-requisite** |
| **2** | Database Scaling & Concurrency | 3 Weeks | High | `SQLAlchemy`, `Alembic`, `PostGIS` | **Essential Pre-requisite** |
| **3** | Real-World GIS & Weather Ingestion | 4 Weeks | High | `Open-Meteo`, `OSM / OSMnx`, `rasterio` | Highly Recommended |
| **4** | Machine Learning & Radar Vision | 6 Weeks | Very High | `PyTorch`, `transformers`, `GDAL` | Post-Pilot Enhancement |
| **5** | Containerization, Redis & Pilot Launch | 3 Weeks | Moderate | `Docker`, `Redis`, `Caddy`, `Prometheus` | **Deployment Mandatory** |

---

## 4. Phase Dependency Architecture

```mermaid
flowchart TD
    P1["Phase 1: Security Hardening & Zero-Trust RBAC"] --> P2["Phase 2: Database Concurrency & PostGIS"]
    P1 --> P5["Phase 5: Containerization & Pilot Deployment"]
    P2 --> P3["Phase 3: Real-World GIS & Live Weather Ingestion"]
    P2 --> P5
    P3 --> P4["Phase 4: ML Models & Multispectral SAR Processing"]
    P5 --> Pilot["Controlled Agency Pilot Testing (NDRF/SDRF)"]
    P4 --> Pilot
```

---

## 5. Success Metrics for CrisisMind 3.0

1. **Security:** Zero high-severity vulnerabilities in OWASP Top 10 automated scans.
2. **Concurrency:** Sub-100ms API response latency under 200 concurrent simulated report submissions without database write locks.
3. **Availability:** 99.9% uptime during 48-hour continuous simulation drills.
4. **Offline Resilience:** Best-effort local buffering and deduplicated sync for retries using the same idempotency key upon network re-establishment.
5. **Operational Trust:** >90% commander acceptance rate on AI resource optimization allocations during simulated disaster scenarios.
