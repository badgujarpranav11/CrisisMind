# CrisisMind 3.0 — Production Deployment & Pilot Readiness Guide
## Comprehensive Operations Runbook (Phase 8)

**Project:** CrisisMind – AI-Assisted Multi-Disaster Emergency Decision Support System  
**Team:** ResQGrid  
**Date:** November 2026  
**Status:** Validated for Controlled Demonstrations & Decision-Support Pilot Testing  
**Current Branch:** `feature/crisismind-v2`  
**Latest Baseline Commit:** `315254d` (Phase 7: Monitoring, Privacy & Performance)

---

### Critical Educational Prototype Notice
> **IMPORTANT NOTICE:** CrisisMind 3.0 is an educational and research decision-support prototype. It is NOT certified for life-critical dispatch or live emergency telecommunications. All operational recommendations, resource allocations, and evacuation routes must be reviewed by qualified human personnel prior to taking real-world action. Do not present or rely upon its outputs as official emergency warnings or statutory disaster directives.

---

### 1. System Architecture & Topology

CrisisMind 3.0 is structured into decoupled, modular tiers:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        CLIENT / USER LAYER                             │
│   Citizen Portal  •  Command Center  •  Coordination  •  Monitoring   │
│   (React 18 + Vite SPA, PWA Service Worker v2, IndexedDB v2 Queue)     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP(S) REST / WebSocket (WSS)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      REVERSE PROXY / INGRESS                           │
│   Nginx (Unprivileged, Port 8080) / Cloud Ingress / Docker Network     │
│   - SPA History Fallback                                               │
│   - Dynamic /api/ Routing                                              │
│   - Security Headers (nosniff, SAMEORIGIN, strict-origin)              │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                      FASTAPI APPLICATION CORE                          │
│   Port 8000 • Python 3.11/3.14 • Non-Root Process (crisismind:1000)   │
│   ├── Authentication & Zero-Trust RBAC (HMAC-SHA256 JWT)               │
│   ├── Structured JSON Logging & Request Correlation (X-Request-ID)     │
│   ├── Real-Time WebSocket Event Hub & Incident Broadcasting            │
│   ├── Multi-Disaster NLP & Visual Damage Estimator                     │
│   ├── Evaluated ML Risk Prediction Engine (Trained Pipeline)           │
│   ├── Real-World Geospatial Intelligence & Haversine Clustering        │
│   ├── Human-Reviewed Coordination & Simulated Assignment Workflow      │
│   ├── Offline-First Idempotency Engine & Queue Reconciliation          │
│   └── Health, Readiness & Operational Telemetry Probes                 │
└───────────────────┬───────────────────────────────┬────────────────────┘
                    │                               │
                    ▼                               ▼
┌──────────────────────────────┐ ┌──────────────────────────────────────┐
│     EXTERNAL INTEGRATIONS    │ │         PERSISTENCE LAYER            │
│  - Open-Meteo Weather API    │ │  - SQLite 3 (WAL Mode, Foreign Keys) │
│  - OpenStreetMap Overpass    │ │  - B-Tree Indices (Token, Status)    │
│  - Optional Gemini Vision API│ │  - Partial Unique Idempotency Index  │
└──────────────────────────────┘ └──────────────────────────────────────┘
```

---

### 2. Prerequisites & Environment Compatibility

| Component | Minimum Version | Recommended Version |
|---|---|---|
| **Operating System** | Windows 10/11, Ubuntu 22.04 LTS, Debian 12, macOS 13+ | Ubuntu 24.04 LTS or Windows 11 |
| **Python** | 3.10+ | Python 3.11 or 3.12 |
| **Node.js** | 18.0+ | Node.js 20.x LTS |
| **npm** | 9.0+ | npm 10.x |
| **Docker (Optional)** | 24.0+ | Docker Engine 26.x with Docker Compose v2 |

---

### 3. Production Environment Configuration

#### Backend Configuration (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and supply environment values:

```bash
# Application Environment Mode (development or production)
CRISIS_ENV=production

# 256-Bit High-Entropy Secret Key (Minimum 32 characters required in production)
# Generate with: python -c "import secrets; print(secrets.token_hex(32))"
CRISIS_SECRET_KEY=4f9b2d8e7c1a5f6e3b8d9c2a1e4f7a0b8c6e2d1f4a7b0c9e3d6f1a8b5c2d7e4f

# Administrator Emergency API Key (Must be >= 32 characters in production)
CRISIS_ADMIN_KEY=cm_admin_sec_99482710398471203984712093847102

# Allowed CORS Origins (Comma-separated list; NO wildcards permitted in production)
CRISIS_ALLOWED_ORIGINS=http://localhost:8080,https://crisismind.resqgrid.org

# Database File Path
CRISIS_DB_PATH=/app/data/crisismind.db

# Logging Level (INFO, WARNING, ERROR, DEBUG)
CRISIS_LOG_LEVEL=INFO

# External Weather Service Integration
CRISIS_WEATHER_PROVIDER=open_meteo
CRISIS_WEATHER_CACHE_TTL=600
CRISIS_WEATHER_TIMEOUT=10
CRISIS_WEATHER_ENABLED=true

# Optional: Google Gemini Vision API Key (Falls back to deterministic heuristic when omitted)
GEMINI_API_KEY=
```

#### Frontend Configuration (`frontend/.env`)
Copy `frontend/.env.example` to `frontend/.env`:

```bash
# For standalone deployment where frontend and backend are served on separate hosts/ports:
VITE_API_BASE_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws/incidents

# For unified reverse-proxy deployments (e.g. Nginx or Docker Compose serving both on port 8080):
# Leave empty to utilize same-origin relative URL dispatching
VITE_API_BASE_URL=
VITE_WS_URL=
```

---

### 4. Native / Standalone Deployment Procedure

#### Step A: Backend Deployment
1. Navigate to the backend directory and activate a Python virtual environment:
   ```bash
   cd backend
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On Linux / macOS:
   source venv/bin/activate
   ```
2. Install production dependencies:
   ```bash
   pip install --no-cache-dir -r requirements.txt
   ```
3. Initialize the database schema and indexes:
   ```bash
   python -c "import database; database.init_db()"
   ```
4. Start the backend service with Uvicorn:
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4 --no-access-log
   ```

#### Step B: Frontend Deployment
1. Navigate to the frontend directory:
   ```bash
   cd frontend
   npm ci
   ```
2. Build the optimized, code-split production bundle:
   ```bash
   npm run build
   ```
3. Serve the static `dist/` directory via any production web server (Nginx, Caddy, or serve):
   ```bash
   npx serve -s dist -l 8080
   ```

---

### 5. Dockerized Deployment Procedure (Docker Compose)

CrisisMind 3.0 provides a non-root, multi-stage container deployment configuration.

#### Step 1: Configure Secrets
```bash
export CRISIS_SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
```

#### Step 2: Build and Launch Containers
```bash
docker compose up -d --build
```

#### Step 3: Verify Container Health
```bash
docker compose ps
```
Both `crisismind_backend` and `crisismind_frontend` will report `(healthy)`.

#### Step 4: Access Application
- **Frontend User Interface:** `http://localhost:8080`
- **Backend API & Health Probes:** `http://localhost:8000/api/v3/monitoring/health`
- **Interactive API Documentation:** `http://localhost:8000/docs`

---

### 6. Database Backup & Disaster Recovery

CrisisMind 3.0 includes an automated online backup utility utilizing SQLite's native `sqlite3.Connection.backup` API:

```bash
# Execute immediate online backup:
python backend/scripts/backup_db.py

# Verify backup integrity without altering production data:
python backend/scripts/restore_db.py backend/backups/<backup_filename>.db

# Restore backup to an alternate location:
python backend/scripts/restore_db.py backend/backups/<backup_filename>.db --target /path/to/restored.db
```

For detailed backup intervals, cron schedules, and recovery checklists, refer to [`CRISISMIND_DATABASE_BACKUP_RECOVERY.md`](file:///C:/Users/prana/CrisisMind/CRISISMIND_DATABASE_BACKUP_RECOVERY.md).

---

### 7. Security Hardening Checklist

- [x] **Zero-Trust RBAC:** Enforced role checking for Command Center, Coordination reviews, and simulated assignments.
- [x] **Production Secret Enforcement:** `validate_production_security()` halts server startup if `CRISIS_SECRET_KEY` is missing, short, or uses development defaults in production mode.
- [x] **CORS Origins:** Wildcard origins (`*`) are strictly blocked when `CRISIS_ENV=production`.
- [x] **Sensitive Route Exclusion:** Service Worker `sw.js` excludes authentication, coordination, sync, and monitoring paths from offline caching.
- [x] **PII & Credential Redaction:** Structured JSON logger masks secrets, bearer tokens, passwords, emails, and phone numbers in all log streams.
- [x] **Non-Root Containers:** Dockerfiles run under unprivileged system user `crisismind` (UID 1000).

---

### 8. Troubleshooting Guide

| Symptom | Probable Cause | Remediation |
|---|---|---|
| **Backend fails to start with `CRITICAL SECURITY CONFIGURATION ERROR`** | Missing or weak `CRISIS_SECRET_KEY` in production mode | Generate a 32+ character key using `python -c "import secrets; print(secrets.token_hex(32))"` and place in `backend/.env`. |
| **CORS blocked in browser console** | Origin mismatch between frontend and backend | Update `CRISIS_ALLOWED_ORIGINS` in `backend/.env` to include the exact frontend protocol and port. |
| **Frontend displays "Connecting to Server..." persistently** | Backend process offline or port mismatch | Verify backend health at `http://127.0.0.1:8000/api/v3/monitoring/health` and verify `VITE_API_BASE_URL` in `frontend/.env`. |
| **Database `disk I/O error` or locked database** | SQLite file permission issue | Ensure the database directory is writable by the application user. If running in Docker, verify `crisismind_db_data` volume permissions. |
| **Live incident updates not appearing in Command Center** | WebSocket connection dropped or blocked by firewall | Verify WebSocket connectivity to `/ws/incidents` and confirm reverse proxy forwards `Upgrade` and `Connection` headers. |
