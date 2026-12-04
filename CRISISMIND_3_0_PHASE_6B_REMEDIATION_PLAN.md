# CrisisMind 3.0 — Phase 6B: Security Remediation Plan

**Document Title:** Comprehensive Technical Security Remediation Plan  
**Project:** CrisisMind 3.0 — AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Academic Classification:** Avishkar / Research Prototype  
**Workspace:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Base HEAD Commit:** `b771eb0`  
**Execution Timestamp:** 2026-11-24T14:45:00+05:30  
**Phase:** Phase 6B (Analysis, Architecture, and Remediation Planning)  

---

## 1. Executive Summary

Phase 6A ("Security and Reliability Audit") completed with a **PARTIAL PASS** verdict, verifying robust baseline protections—including PBKDF2 password hashing, constant-time HMAC verification, startup production fail-fast enforcement, and privacy coordinate fuzzing—while cataloging seven specific architectural findings (`SEC-01` through `SEC-07`).

This Phase 6B document establishes an authoritative, technically rigorous remediation plan for each finding. In strict accordance with the read-only mandate, **no source code, database tables, or configuration files are modified during this phase**. Instead, each finding is analyzed down to its exact code location, root cause, backward-compatibility implications, regression risks, test requirements, and operational complexity.

The remediation plan delineates **essential prototype fixes** (safe, high-impact improvements maintainable within the existing monolithic stack) from **optional production-scale upgrades** (multi-replica enterprise infrastructure requiring external services like Redis).

---

## 2. Phase 6A Findings Verification & Root-Cause Analysis

### SEC-01: JWT Tokens and User Objects Stored in Frontend `localStorage`
- **Component & Location:** `frontend/src/services/authService.js` (lines 5–6, 22–23, 40, 45).
- **Code Reference:**
  ```javascript
  const AUTH_TOKEN_KEY = 'crisismind_auth_token'
  const AUTH_USER_KEY = 'crisismind_auth_user'
  // login():
  localStorage.setItem(AUTH_TOKEN_KEY, data.access_token)
  localStorage.setItem(AUTH_USER_KEY, JSON.stringify(data.user))
  ```
- **Root Cause:**
  Single-Page Applications (SPAs) frequently utilize `localStorage` for authentication tokens due to implementation simplicity and immunity to CSRF attacks. However, `localStorage` is accessible to any JavaScript executed within the origin. While CrisisMind does not use `dangerouslySetInnerHTML`, any future DOM injection or third-party dependency vulnerability could expose active tokens.
- **Verification Status:** **Confirmed.**

### SEC-02: Missing Content Security Policy (CSP)
- **Component & Location:** `frontend/nginx.conf` (lines 8–13) and `frontend/index.html` (lines 1–17).
- **Code Reference:**
  `frontend/nginx.conf` sets `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, and `X-XSS-Protection`, but omits `Content-Security-Policy`. `frontend/index.html` defines viewport, meta tags, and manifest, but contains no `<meta http-equiv="Content-Security-Policy">`.
- **Root Cause:**
  Vite's local development server (`localhost:5173`) relies on inline ES modules (`<script type="module" src="/src/main.jsx">`), WebSocket HMR, and external Leaflet map tile CDNs (`tile.openstreetmap.org`). Strict CSP headers were omitted during initial prototyping to prevent blocking development assets.
- **Verification Status:** **Confirmed.**

### SEC-03: Silent Idempotent Replay on Conflicting Request Payload
- **Component & Location:** `backend/database.py` (`save_incident()`, lines 624–632).
- **Code Reference:**
  ```python
  except sqlite3.IntegrityError:
      conn.rollback()
      if idempotency_key:
          existing = get_incident_by_idempotency_key(idempotency_key)
          if existing:
              replay = dict(existing)
              replay["is_idempotent_replay"] = True
              return replay
      raise
  ```
- **Root Cause:**
  The `incidents` table enforces a partial unique index on `idempotency_key` (`idx_incidents_idempotency_key`). When an `IntegrityError` occurs, the catch block assumes that duplicate keys are benign retries of the *identical* incident. It does not compare the incoming payload against the stored incident, silently discarding any new or conflicting disaster details.
- **Verification Status:** **Confirmed.**

### SEC-04: Unauthenticated `/simulate` What-If Endpoint
- **Component & Location:** `backend/routers/simulation.py` (`simulate_scenario()`, lines 31–33).
- **Code Reference:**
  ```python
  @router.post("/simulate")
  def simulate_scenario(scenario: SimulationRequest):
  ```
- **Root Cause:**
  The simulation endpoint was designed for rapid frontend prototyping in `SimulationPanel.jsx` without requiring users to switch between responder and citizen accounts. Although it models crisis projections purely in memory and makes zero persistent writes to SQLite, it lacks route guards, enabling unauthenticated access to crisis simulation algorithms and internal incident IDs.
- **Verification Status:** **Confirmed.**

### SEC-05: Token Revocation Blocklist is Process-Local
- **Component & Location:** `backend/security.py` (`revoke_token()`, `is_token_revoked()`, lines 85–113).
- **Code Reference:**
  ```python
  _REVOKED_TOKENS: set[str] = set()
  _REVOKED_TOKENS_LOCK = threading.Lock()
  ```
- **Root Cause:**
  Tokens are invalidated on logout by appending them to an in-memory Python `set`. When running under Uvicorn with multiple workers (`--workers 2` as defined in `backend/Dockerfile`), worker memory spaces are isolated. A logout handled by Worker 1 will not invalidate the token for Worker 2.
- **Verification Status:** **Confirmed.**

### SEC-06: Rate-Limiting Counters are Process-Local
- **Component & Location:** `backend/security.py` (`RateLimiter`, lines 125–156).
- **Code Reference:**
  ```python
  class RateLimiter:
      def __init__(self, max_requests: int, window_seconds: int) -> None:
          self._requests: dict[str, list[float]] = {}
          self._lock = threading.Lock()
  ```
- **Root Cause:**
  The sliding-window rate limiter stores request timestamps in a local Python dictionary per process. In multi-worker or multi-container deployments, each worker maintains its own window, effectively multiplying the allowed request quota by the number of active workers.
- **Verification Status:** **Confirmed.**

### SEC-07: In-Memory Offline Queue Fallback Lacks Uniqueness Constraint
- **Component & Location:** `frontend/src/services/offlineQueueService.js` (`saveOfflineDraft()`, lines 165–170).
- **Code Reference:**
  ```javascript
  try {
    // IndexedDB store.add(draftRecord) -> catches unique constraint on idempotency_key
  } catch {
    // Memory fallback
    memoryStore.set(draftRecord.id, draftRecord)
    return draftRecord
  }
  ```
- **Root Cause:**
  IndexedDB defines `store.createIndex('idempotency_key', 'idempotency_key', { unique: true })`, throwing a native `ConstraintError` on duplicates. However, the fallback `memoryStore` is a flat JavaScript `Map()` keyed by `draftRecord.id` (which has a newly generated random suffix on every call). Duplicate idempotency keys are therefore accepted into the in-memory queue.
- **Verification Status:** **Confirmed.**

---

## 3. Recommended Technical Remediation Plans

### 3.1 SEC-01 Remediation: Dual-Mode Token Security Architecture
- **Recommended Fix:** Implement a phased migration supporting **HttpOnly, Secure, SameSite Cookies** with an optional Bearer fallback for non-browser API clients.
  1. *Backend (`backend/routers/auth.py`):* Upon successful authentication, issue an `access_token` cookie with flags: `HttpOnly; Secure; SameSite=Lax; Path=/`. Retain the token in the JSON response body for backward compatibility.
  2. *Authentication Dependency (`backend/security.py`):* Update `get_current_user_from_header` to inspect `request.cookies.get("crisismind_auth_token")` first, falling back to `Authorization: Bearer <token>`.
  3. *Frontend (`frontend/src/services/authService.js`):* Store user profile metadata (`role`, `username`, `full_name`) in client memory/context rather than `localStorage`. Configure `fetch` calls to include `credentials: 'same-origin'` (or `'include'` for cross-origin setups).
- **Regression Risks:** Cross-Origin Resource Sharing (CORS) must explicitly disallow `allow_origins=["*"]` when `allow_credentials=True`. This is already enforced by `validate_production_security()`.
- **Complexity & Effort:** Medium (2–3 days).

### 3.2 SEC-02 Remediation: Tailored Content Security Policy (CSP)
- **Recommended Fix:** Define a compliant, restrictive CSP in `frontend/nginx.conf` and `frontend/index.html` compatible with React, Vite, Leaflet OpenStreetMap tiles, and backend WebSockets:
  ```nginx
  add_header Content-Security-Policy "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline' https://unpkg.com; img-src 'self' data: blob: https://*.tile.openstreetmap.org https://unpkg.com; connect-src 'self' http://localhost:8000 ws://localhost:8000 http://127.0.0.1:8000 ws://127.0.0.1:8000; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none';" always;
  ```
- **Regression Risks:** Strict script hashes or removing `'unsafe-inline'` styles could block dynamic style injections from Leaflet CSS or theme providers. Using `'unsafe-inline'` for `style-src` only maintains style functionality while securing `script-src`.
- **Complexity & Effort:** Low (0.5 day).

### 3.3 SEC-03 Remediation: Canonical Payload Hashing & Conflict Detection (HTTP 409)
- **Recommended Fix:** Enforce deterministic cryptographic payload hashing during incident ingestion.
  1. *Hash Calculation Function (`backend/services/idempotency_service.py`):*
     ```python
     def compute_payload_hash(data: dict[str, Any]) -> str:
         canonical_fields = {
             "location": str(data.get("location", "")).strip().lower(),
             "description": str(data.get("description", "")).strip().lower(),
             "disaster": str(data.get("disaster", "")).strip(),
             "is_sos": bool(data.get("is_sos")),
         }
         serialized = json.dumps(canonical_fields, sort_keys=True)
         return hashlib.sha256(serialized.encode("utf-8")).hexdigest()
     ```
  2. *Schema & Database Storage:* Store `payload_hash TEXT` in the `incidents` table.
  3. *Triage Conflict Handler (`backend/database.py`):*
     When an idempotency key matches an existing record:
     - Compare `compute_payload_hash(incoming_data)` with `existing["payload_hash"]`.
     - If hashes match: return existing incident with `is_idempotent_replay: True` (HTTP 200).
     - If hashes differ: raise `HTTPException(status_code=409, detail="Idempotency key collision: payload differs from original report.")`.
- **Regression Risks:** Must account for legacy incidents where `payload_hash` is NULL by lazily computing the hash from persisted fields.
- **Complexity & Effort:** Medium (1 day).

### 3.4 SEC-04 Remediation: Role-Gating What-If Scenario Simulation
- **Recommended Fix:** Gate `POST /simulate` behind responder authentication while providing a sanitized public rate-limited demo route if academic presentation requires unauthenticated access.
  ```python
  @router.post("/simulate")
  def simulate_scenario(
      scenario: SimulationRequest,
      current_user: dict = Depends(require_responder_or_admin),
  ):
  ```
- **Regression Risks:** The frontend `SimulationPanel.jsx` component must pass authorization headers when dispatching simulation requests.
- **Complexity & Effort:** Low (0.5 day).

### 3.5 SEC-05 & SEC-06 Remediation: Shared Consistency Architecture
- **Evaluation of Shared Storage Options:**
  - *Option A (Redis / KeyDB):* Enterprise gold standard for distributed rate limiting and token revocation. However, introducing Redis adds external process management, container overhead, and deployment dependencies that violate the lightweight academic prototype goal.
  - *Option B (SQLite-Backed Shared Tables - Recommended for CrisisMind):* 
    1. Create an indexed `revoked_tokens` table (`token_hash PRIMARY KEY, revoked_at TIMESTAMP`) in `crisismind.db`. SQLite WAL mode handles cross-process concurrent reads without locking.
    2. Maintain sliding-window rate limiting in a small `rate_limits` table or pin Uvicorn to a single worker with asynchronous event-loop concurrency (sufficient for high-throughput ASGI I/O on single-node deployments).
- **Remediation Plan:**
  - *Essential Fix:* Implement SQLite-backed persistent token revocation in `backend/database.py`.
  - *Optional Production Upgrade:* Document Redis configuration for multi-node Kubernetes deployments.
- **Complexity & Effort:** Medium (1.5 days).

### 3.6 SEC-07 Remediation: Client In-Memory Queue Uniqueness Parity
- **Recommended Fix:** Update `frontend/src/services/offlineQueueService.js` to ensure the in-memory fallback mirrors IndexedDB constraint semantics:
  ```javascript
  const memoryKeyIndex = new Set()

  export async function saveOfflineDraft(draftInput) {
    // ... validate input ...
    if (!isIndexedDBAvailable) {
      if (memoryKeyIndex.has(idempotencyKey)) {
        const error = new Error(`Key already exists in offline queue: ${idempotencyKey}`)
        error.name = 'ConstraintError'
        throw error
      }
      memoryKeyIndex.add(idempotencyKey)
      memoryStore.set(draftRecord.id, draftRecord)
      return draftRecord
    }
    // ... IndexedDB execution ...
  }
  ```
- **Regression Risks:** None; ensures identical error throwing across browser and Node.js testing harnesses.
- **Complexity & Effort:** Low (0.5 day).

---

## 4. Prioritized Remediation Matrix

| Finding ID | Severity | Priority | Recommended Remediation | Files Affected | External Dependencies | Estimated Effort | Acceptance Criteria |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **SEC-03** | Medium | **P1 (Immediate)** | Canonical payload hashing + HTTP 409 Conflict rejection on key mismatch. | `backend/database.py`, `backend/services/idempotency_service.py` | None | 1 day | Identical key+data returns 200 replay; identical key+altered data raises 409 Conflict. |
| **SEC-02** | Medium | **P1 (Immediate)** | Configure strict CSP in Nginx and SPA HTML supporting Leaflet tiles & WS. | `frontend/nginx.conf`, `frontend/index.html` | None | 0.5 day | Browser console displays 0 CSP violations; tiles render; external inline scripts blocked. |
| **SEC-07** | Low | **P2 (Near-Term)** | Mirror IndexedDB unique index in fallback `memoryStore` via active key Set. | `frontend/src/services/offlineQueueService.js` | None | 0.5 day | `saveOfflineDraft` throws `ConstraintError` on duplicate key in memory fallback mode. |
| **SEC-04** | Low | **P2 (Near-Term)** | Gate `POST /simulate` with `require_responder_or_admin` dependency. | `backend/routers/simulation.py`, `frontend/src/components/SimulationPanel.jsx` | None | 0.5 day | Unauthenticated `/simulate` returns 401; authenticated responder receives simulation. |
| **SEC-01** | Medium | **P3 (Planned)** | Migrate JWT storage from `localStorage` to `HttpOnly; SameSite` cookies with Bearer fallback. | `backend/routers/auth.py`, `backend/security.py`, `frontend/src/services/authService.js` | None | 2–3 days | Auth cookie set automatically; API requests succeed without reading token via JavaScript. |
| **SEC-05** | Low | **P3 (Planned)** | Persist revoked token hashes in SQLite `revoked_tokens` table. | `backend/security.py`, `backend/database.py` | None | 1 day | Token revoked on Worker 1 is rejected by Worker 2 across restarts. |
| **SEC-06** | Low | **P4 (Production Scale)** | SQLite sliding-window or single-worker ASGI model (Redis for multi-node). | `backend/security.py`, `backend/Dockerfile` | None (or Redis for multi-node) | 1.5 days | Rate limits strictly enforced across all workers and restart cycles. |

---

## 5. Implementation Sequence & Testing Strategy

```mermaid
flowchart TD
    A["Phase 6B: Remediation Plan Approved"] --> B["Step 1: Idempotency Conflict & Hash Engine (SEC-03)"]
    B --> C["Step 2: Frontend & Nginx CSP Headers (SEC-02)"]
    C --> D["Step 3: Client In-Memory Queue Uniqueness (SEC-07)"]
    D --> E["Step 4: Simulation Route Authorization (SEC-04)"]
    E --> F["Step 5: Persistent Token Revocation in SQLite (SEC-05)"]
    F --> G["Step 6: Cookie-Based Auth Migration (SEC-01)"]
    G --> H["Step 7: Production Multi-Worker Scaling Evaluation (SEC-06)"]
```

### Required Test Suite for Remediation:
1. **Unit Tests:**
   - Test canonical JSON hashing (`test_idempotency_service.py`).
   - Test `ConstraintError` throw in memory fallback (`test_offline_queue_node.mjs`).
2. **Integration Tests:**
   - Verify HTTP 409 Conflict response on altered payload reuse (`test_incidents_api.py`).
   - Verify HTTP 401 on unauthenticated `/simulate` access (`test_simulation_api.py`).
   - Verify cross-worker token revocation via SQLite (`test_auth_revocation.py`).
3. **Browser E2E Tests:**
   - Chrome DevTools inspection verifying CSP headers and zero console violations.
   - Login flow verifying cookie issuance with `HttpOnly` and `SameSite` flags.

---

## 6. Repository and Database Preservation Verification

During Phase 6B planning and analysis:
- **Production Database (`backend/crisismind.db`):** 15/15 application tables verified untouched.
- **Production Backup (`backend/backups/crisismind_backup_20261124_074036.db`):** SHA-256 confirmed unchanged:
  `18b55d50777adc1a2dac3a7d6226fefb6fff3b79756ad6ad8ab5c8280a7eef1f`.
- **Startup Scripts:** `start_crisismind.bat`, `start_crisismind.ps1`, `stop_crisismind.bat` remain unmodified.
- **Dependencies:** Zero packages installed or modified.
- **Git State:** `feature/crisismind-v2` at `b771eb0`. Zero files staged or committed.

---

## 7. Recommended Next Steps

1. Review and formally approve this Phase 6B Remediation Plan.
2. Proceed to Phase 6C for prioritized, controlled implementation of P1 fixes (`SEC-03` and `SEC-02`).
