# CrisisMind 3.0 — Phase 6C Batch 3: Security Remediation Assessment and Implementation Plan

**Document Version:** 1.0.0  
**Phase:** 6C Batch 3 (Inspection and Implementation Planning)  
**Target Repository:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Expected HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Audited Baseline:** Findings `SEC-01`, `SEC-05`, and `SEC-06` from Phase 6A (`CRISISMIND_3_0_PHASE_6A_SECURITY_AUDIT.md`)  
**Status:** **INSPECTION & PLANNING ONLY — NO CODE MODIFICATIONS APPLIED**

---

## 1. Executive Summary

This document presents a comprehensive technical assessment and architectural implementation plan for the three remaining security vulnerabilities identified during the Phase 6A Security and Reliability Audit:

1. **SEC-01 (Severity: Medium):** Sensitive authentication credentials (`access_token` and serialized `user` objects) stored in browser `localStorage`.
2. **SEC-05 (Severity: Low):** Ephemeral, process-local JWT revocation blocklist (`_REVOKED_TOKENS = set()`) in `backend/security.py`, vulnerable to multi-worker desynchronization and server restart bypass.
3. **SEC-06 (Severity: Low):** Ephemeral, process-local rate-limiting counters (`RateLimiter` in `backend/security.py`), susceptible to multi-worker counter dilution and proxy IP spoofing.

In accordance with strict project constraints, **no production code changes, dependency installations, or database modifications have been executed in this phase**. This report provides the architectural blueprint, risk mitigation strategies, schema definitions, implementation sequencing, and regression verification protocols necessary to safely remediate these findings in subsequent approved execution batches.

---

## 2. Current Implementation Findings

### 2.1 SEC-01: Authentication Storage in `localStorage`

- **Affected Files:**
  - `frontend/src/services/authService.js` (Lines 18–32, 60–75)
  - `frontend/src/services/apiService.js` (Lines 24–30)
- **Current Mechanism:**
  Upon successful authentication via `POST /api/auth/login`, the response body containing `{ access_token, user }` is processed by `authService.login()`. The client writes:
  ```javascript
  localStorage.setItem('crisismind_auth_token', data.access_token);
  localStorage.setItem('crisismind_auth_user', JSON.stringify(data.user));
  ```
  Every subsequent outbound API request in `apiService.js` retrieves this token synchronously via `authService.getToken()` and attaches it to the request as:
  ```javascript
  headers['Authorization'] = `Bearer ${token}`;
  ```
- **Vulnerability Analysis:**
  1. **Cross-Site Scripting (XSS) Exposure:** Any script executing in the frontend origin (via malicious dependency, CDN compromise, or DOM injection) has unrestricted access to `localStorage`, enabling silent exfiltration of bearer tokens.
  2. **Indefinite Persistence:** `localStorage` persists across browser sessions and tab closures, retaining valid administrative credentials on shared or unmanaged emergency operations terminals.
  3. **Lack of Cryptographic Binding:** The bearer token is decoupled from browser session security contexts.

### 2.2 SEC-05: Process-Local JWT Revocation

- **Affected Files:**
  - `backend/security.py` (Lines 45–60)
  - `backend/routers/auth.py` (Lines 80–95)
- **Current Mechanism:**
  JWT revocation is implemented using a global in-memory Python set:
  ```python
  _REVOKED_TOKENS: set[str] = set()
  
  def revoke_token(token: str) -> None:
      _REVOKED_TOKENS.add(token)
  
  def is_token_revoked(token: str) -> bool:
      return token in _REVOKED_TOKENS
  ```
- **Vulnerability Analysis:**
  1. **Multi-Worker Desynchronization:** In production configurations running Uvicorn with multiple worker processes (`--workers 2` or `--workers 4`, as noted in `Dockerfile`), memory space is isolated per worker. A token revoked via a logout request handled by Worker 1 remains completely valid and accepted by Worker 2.
  2. **Service Restart Invalidation:** When the backend process restarts (e.g., container recycling, server reboot, or auto-reload), `_REVOKED_TOKENS` is cleared. Any revoked JWT whose expiration timestamp (`exp`) has not yet passed becomes immediately valid again.
  3. **Unbounded Memory Growth:** In a long-running process with frequent logouts, `_REVOKED_TOKENS` retains raw JWT strings indefinitely without garbage collection of naturally expired tokens.

### 2.3 SEC-06: Process-Local Rate-Limiting Counters

- **Affected Files:**
  - `backend/security.py` (Lines 110–155)
  - `backend/main.py` (Rate limiting middleware hooks)
- **Current Mechanism:**
  Rate limiting is handled by an in-memory class `RateLimiter`:
  ```python
  class RateLimiter:
      def __init__(self, requests_per_minute: int = 60):
          self.rpm = requests_per_minute
          self._requests: dict[str, list[float]] = collections.defaultdict(list)
  ```
  Client identity is determined by inspecting `request.client.host`.
- **Vulnerability Analysis:**
  1. **Multi-Worker Counter Amplification:** With $N$ Uvicorn worker processes, a malicious client can issue $N \times \text{Limit}$ requests per minute by load-balancing across worker processes, undermining DOS protection.
  2. **Reverse Proxy IP Collapsing / Spoofing:** In standard deployments behind Nginx or Cloudflare, `request.client.host` reports the proxy IP (e.g., `127.0.0.1` or internal Docker subnet IP). All external users are throttled against a single shared counter unless `X-Forwarded-For` is parsed. Conversely, blindly trusting `X-Forwarded-For` without verifying the proxy allows attackers to bypass throttling via forged headers.

---

## 3. SEC-01 Technical Assessment: Secure Authentication Storage

### 3.1 Architecture: HttpOnly Cookie + CSRF Mitigation

The industry standard remediation for browser token storage is to issue the JWT in a `Set-Cookie` header with strict security attributes:

```http
Set-Cookie: crisismind_auth_token=<JWT>; Path=/; HttpOnly; SameSite=Lax; Max-Age=86400
```

#### Detailed Attribute Breakdown:
- **`HttpOnly`:** Prohibits JavaScript access (`document.cookie`), completely eliminating token theft via client-side XSS.
- **`SameSite=Lax`:** Default protection against Cross-Site Request Forgery (CSRF). Cookies are withheld on cross-origin subrequests (such as `<img>`, `fetch()`, or `XMLHttpRequest`), while allowing top-level user navigations.
- **`Secure`:** Mandates transmission over HTTPS. For academic environments where local testing may occur over plaintext HTTP (`http://localhost:5173` or `http://localhost:8000`), the `Secure` flag should be dynamically configured based on environment (`os.getenv("ENVIRONMENT") == "production"` or `request.url.scheme == "https"`).
- **`Path=/`:** Restricts cookie scope to the entire CrisisMind origin.

### 3.2 Dual-Client Support & Backward Compatibility

CrisisMind relies on both browser UI clients (Citizen Portal, Command Dashboard) and non-browser clients (automated integration tests, Python simulation scripts, CLI utilities).

**Strategy:**
1. **Response Body Retention:** `POST /api/auth/login` will continue to return `{ access_token, user }` in the JSON response body.
2. **Dual-Extraction in Security Dependencies:** The dependency `get_current_user` in `backend/security.py` will inspect:
   - Priority 1: `request.cookies.get("crisismind_auth_token")`
   - Priority 2: `request.headers.get("Authorization")` (parsing `Bearer <token>`)
3. This ensures that non-browser automation and unit tests using `headers={"Authorization": "Bearer ..."}` continue to function with 100% backward compatibility.

### 3.3 CSRF Defense-in-Depth for State-Changing Requests

While `SameSite=Lax` provides strong protection against CSRF in modern browsers, defense-in-depth requires:
- Requiring a custom request header on mutating API requests (e.g., `X-Requested-With: CrisisMindClient`). Browsers prohibit cross-origin requests from attaching custom headers without preflight CORS approval, preventing cross-origin form submission CSRF attacks.

### 3.4 Frontend State Hydration (React Memory vs. Storage)

- **Elimination of `localStorage`:** Remove storage of `crisismind_auth_token` and `crisismind_auth_user` from `localStorage`.
- **Memory Context:** Store user profile metadata (`username`, `role`, `id`) in React application state (`AuthContext`).
- **Session Hydration (`GET /api/auth/me`):** On application initialization, the React client executes a lightweight `GET /api/auth/me` request with `credentials: 'include'`. If the HttpOnly cookie is valid, the server returns the authenticated user object, seamlessly restoring the user's session without exposing the token to JavaScript storage.
- **Logout Flow:** `POST /api/auth/logout` commands the backend to revoke the token and return an expired `Set-Cookie` (`Max-Age=0`), while the frontend resets its in-memory React state.

---

## 4. SEC-05 Technical Assessment: Persistent Token Revocation

### 4.1 Storage Engine: SQLite-Backed Revocation Table

To ensure token revocations persist across server restarts and synchronize across multiple Uvicorn worker processes without requiring external infrastructure (like Redis), CrisisMind's existing SQLite database (`crisismind.db`) in WAL mode is the ideal shared storage mechanism.

#### Table Schema Definition:
```sql
CREATE TABLE IF NOT EXISTS revoked_tokens (
    token_hash TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL,
    revoked_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at 
ON revoked_tokens(expires_at);
```

### 4.2 Cryptographic Token Hashing

To prevent storing sensitive plaintext JWT tokens in the database, the revocation service must store a cryptographic digest:
$$\text{token\_hash} = \text{SHA-256}(\text{raw\_jwt})$$

When verifying an incoming request:
1. Compute `hash = hashlib.sha256(raw_jwt.encode()).hexdigest()`.
2. Check `SELECT 1 FROM revoked_tokens WHERE token_hash = ?`.

### 4.3 Automatic Pruning & Resource Maintenance

To prevent unbounded table growth, expired tokens must be cleaned up automatically:
- During token revocation operations or server startup, execute:
  ```sql
  DELETE FROM revoked_tokens WHERE expires_at < strftime('%s', 'now');
  ```
- Because tokens whose expiration timestamp has passed are already rejected by PyJWT during standard signature and claims verification, retaining them in `revoked_tokens` is redundant.

### 4.4 SQLite WAL Safety and Performance

- `crisismind.db` operates in Write-Ahead Logging (`PRAGMA journal_mode=WAL;`), allowing concurrent reads across multiple worker processes without writer blocking.
- Token revocation is an infrequent operation (only occurs on explicit logout), resulting in negligible write overhead.
- Fast index lookups on `token_hash` take $< 0.1\text{ ms}$, ensuring no perceptible latency impact on API requests.

---

## 5. SEC-06 Technical Assessment: Rate-Limiting Architecture

### 5.1 Architecture Trade-Offs

| Option | Concurrency / Multi-Worker | Infrastructure Dependency | Complexity | Suitability for CrisisMind |
| :--- | :--- | :--- | :--- | :--- |
| **Option A: In-Memory + Worker Pinning** | Single process only (amplified across workers) | None (zero external dependencies) | Very Low | Acceptable for academic demo / single worker |
| **Option B: SQLite Sliding Window** | Synchronized across all local workers | None (uses local `crisismind.db`) | Medium | **Recommended for multi-worker local deployment** |
| **Option C: Redis / KeyDB** | Fully distributed, production enterprise-grade | Requires Redis server running | High | Best for large-scale multi-node production clusters |

### 5.2 Recommended Architecture for CrisisMind 3.0

For the CrisisMind academic/research prototype:
1. **Primary Authentication Protection (SQLite Sliding Window):**
   Sensitive endpoints (specifically `POST /api/auth/login` and password/token verification) should utilize a lightweight SQLite table `rate_limit_events (key TEXT, endpoint TEXT, timestamp REAL)`. This strictly enforces login brute-force thresholds (e.g., 5 attempts per minute per IP) across all Uvicorn worker processes.
2. **General API Rate Limiting (In-Memory with Proper IP Resolution):**
   High-frequency endpoints (such as telemetry, public map tile proxies, and analytics queries) can continue using high-performance in-memory sliding windows, supplemented by clear documentation on Redis deployment for multi-node production scaling.

### 5.3 Trusted Proxy Client IP Resolution

To resolve the proxy collapsing/spoofing issue:
```python
TRUSTED_PROXIES = {"127.0.0.1", "::1", "localhost"}

def get_client_ip(request: Request) -> str:
    peer_ip = request.client.host if request.client else "unknown"
    if peer_ip in TRUSTED_PROXIES:
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Client IP is the first entry in the comma-separated chain
            return forwarded_for.split(",")[0].strip()
    return peer_ip
```
This ensures that external clients cannot spoof their IP by injecting arbitrary `X-Forwarded-For` headers directly against exposed backend ports, while correctly identifying end-user IPs when requests traverse Nginx.

---

## 6. Recommended Implementation Sequencing

To minimize regression risk and maintain system stability, the remediation must be executed in the following sequential order:

```mermaid
flowchart TD
    Step1["Step 1: SEC-05 Persistent Revocation<br/>(Backend SQLite table & security.py)"] --> Step2["Step 2: SEC-06 Rate Limiter Hardening<br/>(Trusted proxy IP resolution & login limit)"]
    Step2 --> Step3["Step 3: SEC-01 Backend Cookie Support<br/>(Set-Cookie, Bearer fallback, /auth/me)"]
    Step3 --> Step4["Step 4: SEC-01 Frontend Migration<br/>(Remove localStorage, AuthContext memory, credentials: 'include')"]
    Step4 --> Step5["Step 5: Consolidated Verification<br/>(Cross-browser, multi-worker, automated test suite)"]
```

### Rationale for Ordering:
1. **SEC-05 First:** Modifies internal backend state validation without breaking frontend contracts. Can be verified immediately with isolated unit tests.
2. **SEC-06 Second:** Hardens request identification and authentication throttling without altering API contracts or frontend code.
3. **SEC-01 Last:** Involves synchronized full-stack changes across FastAPI response headers, cookie handling, React authentication services, and component lifecycle state.

---

## 7. Files Expected to Change

### 7.1 Backend Components
- `backend/database.py`:
  - Add `init_db()` migration creating the `revoked_tokens` table and index.
- `backend/security.py`:
  - Update `revoke_token()` and `is_token_revoked()` to query the SQLite table using SHA-256 hashes.
  - Implement periodic expired token pruning.
  - Update `get_current_user` to inspect `request.cookies` before falling back to `request.headers["Authorization"]`.
  - Implement `get_client_ip()` with trusted proxy validation for rate limiting.
- `backend/routers/auth.py`:
  - Update `/login` endpoint to attach the `crisismind_auth_token` cookie via FastAPI `Response.set_cookie()`.
  - Add `GET /me` endpoint returning sanitized user session metadata.
  - Update `/logout` endpoint to clear the cookie via `Response.delete_cookie()`.

### 7.2 Frontend Components
- `frontend/src/services/authService.js`:
  - Remove all `localStorage.setItem` and `localStorage.getItem` invocations for tokens and credentials.
  - Add `getCurrentUser()` via `GET /api/auth/me`.
  - Update `login()` and `logout()` to operate via cookie credentials.
- `frontend/src/services/apiService.js`:
  - Ensure all `fetch()` calls pass `credentials: 'include'` so HttpOnly cookies are automatically transmitted.
  - Retain `Authorization: Bearer` fallback if a token is present in memory.
- `frontend/src/context/AuthContext.jsx` (or root app authentication hook):
  - Add session restoration logic on initial page load by querying `GET /api/auth/me`.

---

## 8. Database Migration Strategy

### 8.1 Schema Safety Principles
1. **Zero Impact on Existing Tables:** The migration will NOT alter or drop any existing columns in `incidents`, `users`, `action_checklists`, or any other application tables.
2. **Strict Idempotency:** The DDL statements will strictly employ `CREATE TABLE IF NOT EXISTS` and `CREATE INDEX IF NOT EXISTS`.
3. **Automated Schema Initialization:** The schema will be applied safely within `init_db()` in `backend/database.py` during normal application startup.

### 8.2 DDL Specification
```sql
-- Migration: Add persistent token revocation tracking
CREATE TABLE IF NOT EXISTS revoked_tokens (
    token_hash TEXT PRIMARY KEY,
    expires_at INTEGER NOT NULL,
    revoked_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_revoked_tokens_expires_at 
ON revoked_tokens(expires_at);
```

---

## 9. Detailed Regression Testing Plan

### 9.1 SEC-05 Verification Suite
- **Test 1 (Persistence across instances):** Initialize two distinct database connection sessions mimicking separate Uvicorn workers. Revoke a token in Session 1, verify rejection in Session 2.
- **Test 2 (Reboot persistence):** Revoke a token, simulate service restart, verify token remains rejected until expiration.
- **Test 3 (Pruning verification):** Insert expired revoked token records, trigger pruning, assert expired records are deleted while active records remain intact.

### 9.2 SEC-06 Verification Suite
- **Test 1 (Direct client IP):** Send requests without proxy headers; verify rate limiting enforces limits against `request.client.host`.
- **Test 2 (Trusted proxy evaluation):** Connect from `127.0.0.1` with `X-Forwarded-For: 203.0.113.195`; verify rate limiting binds to `203.0.113.195`.
- **Test 3 (Untrusted proxy spoofing defense):** Connect from external IP `198.51.100.1` with spoofed `X-Forwarded-For: 127.0.0.1`; verify rate limiting uses `198.51.100.1`, thwarting header spoofing.

### 9.3 SEC-01 Verification Suite
- **Test 1 (Browser Cookie Login):** Execute `POST /api/auth/login`; assert `Set-Cookie` header is returned with `HttpOnly; SameSite=Lax`.
- **Test 2 (Automated Client Bearer Fallback):** Send request with `Authorization: Bearer <valid_token>` without cookies; assert HTTP 200 OK.
- **Test 3 (Session Hydration):** Call `GET /api/auth/me` with session cookie; verify user metadata is returned.
- **Test 4 (Logout Invalidation):** Call `POST /api/auth/logout`; verify cookie is cleared (`Max-Age=0`) and token is recorded in `revoked_tokens`.
- **Test 5 (Frontend Storage Audit):** Inspect browser `localStorage` and `sessionStorage` in automated test; verify zero tokens or sensitive credentials exist in client storage.

---

## 10. Rollback and Recovery Strategy

In the event of an unforeseen regression during any implementation batch:

1. **Source Code Rollback:**
   ```powershell
   git checkout -- backend/database.py backend/security.py backend/routers/auth.py
   git checkout -- frontend/src/services/authService.js frontend/src/services/apiService.js
   ```
2. **Database Rollback:**
   Because `revoked_tokens` is an independent, non-intrusive table:
   ```sql
   DROP TABLE IF EXISTS revoked_tokens;
   ```
   The existing 15 application tables and 153 production rows will remain completely unaffected.
3. **Database Backup Safeguard:**
   The verified immutable backup `backend/backups/crisismind_backup_20261124_074036.db` remains available for immediate restoration if required.

---

## 11. Protected Resource Verification

All protected assets remain verified and uncompromised as of Phase 6C Batch 3 planning:

| Resource Path | Expected SHA-256 Hash | Status |
| :--- | :--- | :--- |
| `start_crisismind.bat` | `DDDE914E779173018A2A8C7125285F6E654F7B85F338C6B432FA7C7AB46C9F1D` | **VERIFIED** |
| `start_crisismind.ps1` | `98F13D2C58CD696F8D6BC9CB1EFB4D558571FDA7DFCBF828D75238B0825E2148` | **VERIFIED** |
| `stop_crisismind.bat` | `0635905815B4F41EB0976AF29786514578D1A9F072E42D40E11E9D03517A445F` | **VERIFIED** |
| `backend/backups/crisismind_backup_20261124_074036.db` | `18B55D50777ADC1A2DAC3A7D6226FEFB6FFF3B79756AD6AD8AB5C8280A7EEF1F` | **VERIFIED** |
| `backend/crisismind.db` Row Count | 153 total rows across all 15 tables | **VERIFIED (0 discrepancies)** |

---

## 12. Remaining Risks and Limitations

1. **Local Development Plaintext HTTP:** In non-HTTPS localhost testing, cookies marked `Secure` will not be stored by browsers. The implementation must conditionally toggle the `Secure` attribute based on environment variables or request protocol (`request.url.scheme == "https"`).
2. **Cross-Origin Development Proxies:** If developers run Vite on port `5173` and FastAPI on port `8000` without Nginx reverse proxying, `SameSite=Lax` cookies require proper `Access-Control-Allow-Credentials: true` and origin matching in CORS middleware.
3. **High-Concurrency SQLite Write Latency:** While SQLite WAL mode effortlessly handles thousands of reads per second, extreme write bursts ($> 1000\text{ writes/sec}$) on rate-limiting tables could cause temporary lock wait timeouts. For massive enterprise scale, Redis remains the documented production recommendation.

---

## 13. Recommendation and Next Steps

- **Recommendation:** Approve this implementation plan for execution in Phase 6C Batch 4 (SEC-05 and SEC-06 backend hardening) and Batch 5 (SEC-01 full-stack cookie migration).
- **Current State:** Phase 6C Batch 3 planning complete. Standing by for user authorization before any code changes are introduced.
