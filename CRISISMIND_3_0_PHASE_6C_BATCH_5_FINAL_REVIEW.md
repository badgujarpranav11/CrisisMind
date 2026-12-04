# CrisisMind 3.0 — Phase 6C Batch 5 Final Review
## Independent Technical & Security Review: SEC-01 Secure Authentication Migration

**Reviewer:** Independent Security Auditor  
**Project:** CrisisMind 3.0 — AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Directory:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Expected HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Actual HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Review Type:** Strictly Read-Only  
**Timestamp:** 2026-11-24T20:24:00+05:30  

---

## 1. Executive Verdict

### **VERDICT: APPROVED WITH LIMITATIONS**

The Phase 6C Batch 5 implementation successfully remediates finding **SEC-01** (High Severity: JWT and user authorization objects persisted in browser `localStorage`). 

The migration from insecure client storage to server-issued `HttpOnly`, `SameSite=Lax` session cookies with in-memory frontend session state and double-submit CSRF protection is mathematically and architecturally sound. All 444 backend unit and integration tests pass cleanly, frontend linting reported 0 errors/0 warnings, the production build compiles without issues, and zero production database records or protected startup scripts were altered.

However, approval is granted **WITH LIMITATIONS** due to two specific findings identified during independent source-code auditing:
1. **Missing WebSocket `Origin` Validation (Cross-Site WebSocket Hijacking - CSWSH):** While `incident_stream_endpoint` was updated to accept `crisismind_auth_token` cookies, it does not validate incoming WebSocket `Origin` request headers against an approved allowlist. Because browsers automatically send ambient cookies during WebSocket handshakes regardless of cross-origin boundaries, an untrusted origin could establish a connection on behalf of an authenticated responder.
2. **Subdomain Cookie-Tossing Surface in Naive Double-Submit CSRF:** The CSRF token is not HMAC-signed or bound to a `__Host-` prefix, leaving a theoretical attack vector if CrisisMind is hosted alongside untrusted subdomains.

These limitations are non-blocking for academic competition demonstration (Avishkar) but must be addressed before real-world emergency dispatch operations.

---

## 2. Authentication Architecture Review

### 2.1 JWT Issuance & Cryptographic Signature Validation
- **Token Generation:** `create_access_token` in `backend/security.py` signs a compact JSON payload (`sub`, `role`, `full_name`, `iat`, `exp`, `jti`) using HMAC-SHA256 (`SECRET_KEY`).
- **Signature Integrity:** `decode_access_token` verifies HMAC-SHA256 signatures in constant time (`hmac.compare_digest`) before attempting database queries or payload trust.
- **Payload Safety:** A 10-second clock-skew ceiling prevents tokens dated in the future, while `exp` timestamps are strictly checked against server UTC time.

### 2.2 Cookie-Based Authentication Flow
- **Primary Transport:** `get_current_user_from_header` prioritizes `request.cookies.get("crisismind_auth_token")` over headers.
- **Session Validation:** The `/auth/me` endpoint receives the incoming session cookie, decodes the claims, verifies the SEC-05 persistent revocation status, and returns a verified user profile object (`{ user: { username, role, full_name } }`).
- **Fail-Closed Design:** Requests with missing, malformed, expired, or revoked cookies fail immediately with HTTP 401 Unauthorized (`detail: "Invalid, expired, or revoked session token. Please log in again."`).

### 2.3 Role-Based Access Control (RBAC)
- Role dependencies (`require_admin`, `require_responder_or_admin`, `require_volunteer_or_responder`) wrap `get_current_user_from_header`.
- When an authenticated cookie session carries an insufficient role (e.g. `volunteer` or `citizen` attempting to access `/simulate` or `/admin/users`), the system raises HTTP 403 Forbidden.

### 2.4 Bearer-Token Compatibility Boundaries
- Non-browser HTTP clients (unit test fixtures, automated ingestion jobs, emergency CLI tools) retain the ability to pass `Authorization: Bearer <token>`.
- The backend evaluates authentication sources in a deterministic, non-conflicting priority order:
  1. `crisismind_auth_token` Cookie
  2. `Authorization: Bearer <token>` Header
  3. `token` Query Parameter (WebSockets/legacy downloads)
- There is no ambiguity or conflict between session modes.

---

## 3. Cookie Security Review

| Attribute | Configured Setting | Audit Assessment |
|:---|:---|:---|
| **HttpOnly** | `True` (on `crisismind_auth_token`) | **VERIFIED.** Browser JavaScript cannot read the session JWT via `document.cookie`, neutralizing XSS token theft. |
| **HttpOnly (CSRF)** | `False` (on `crisismind_csrf_token`) | **VERIFIED.** Intentionally non-HttpOnly so client-side JavaScript can read and mirror the value into the `X-CSRF-Token` header. |
| **Secure** | Dynamic (`is_cookie_secure()`) | **VERIFIED.** Enforces `Secure=True` when `CRISIS_ENV=production` or `CRISIS_COOKIE_SECURE=true`. Permits `Secure=False` only in development/test mode. |
| **SameSite** | `Lax` | **VERIFIED.** Prevents cookies from being attached to cross-site subresource requests (e.g. cross-origin `<img>`, `<iframe>`, or `fetch`), defending against cross-site timing and form-post attacks. |
| **Path** | `"/"` | **VERIFIED.** Scope covers all API and WebSocket endpoints under the CrisisMind domain. |
| **Domain** | Not specified (Host-Only) | **VERIFIED.** Omitting the `Domain` attribute ensures the cookie is host-only and cannot be read across broader parent domains. |
| **Max-Age / Expiry** | Synchronized with JWT lifetime | **VERIFIED.** Cookie `max_age` matches `DEFAULT_TOKEN_EXPIRATION_SECONDS` (1440 minutes / 24 hours). |
| **Deletion Matching** | Exact path and attributes | **VERIFIED.** `delete_cookie("crisismind_auth_token", path="/")` and `delete_cookie("crisismind_csrf_token", path="/")` use matching paths. |
| **Proxy Header Trust** | Safe reverse proxy resolution | **VERIFIED.** `is_cookie_secure()` does not blindly trust incoming `X-Forwarded-Proto` headers from arbitrary unverified clients; it is pinned to backend environment variables. |

### Evaluation of `__Host-` Cookie Prefix
A `__Host-` prefix (e.g. `__Host-crisismind_auth_token`) provides RFC 6265bis protection by preventing sibling subdomains from overwriting or injecting cookies. However, `__Host-` strictly requires the `Secure` flag, which causes modern browsers to reject cookies over plain HTTP (`http://localhost:5173`). 
- **Current State:** For this academic development prototype, standard cookie names are acceptable.
- **Production Recommendation:** When deploying behind TLS termination with HTTPS, adopt `__Host-crisismind_auth_token` and `__Host-crisismind_csrf_token`.

---

## 4. CSRF Threat Model Review

### 4.1 Token Generation & Storage
- `csrf_token` is generated using `secrets.token_hex(24)` (48 hex characters, 192 bits of cryptographic entropy).
- Delivered to the client via `crisismind_csrf_token` cookie on successful `POST /auth/login`.

### 4.2 Validation Logic
- In `backend/security.py`, `validate_csrf_for_request(request)`:
  - Exempts safe HTTP methods: `GET`, `HEAD`, `OPTIONS`.
  - Exempts public unauthenticated endpoints: `POST /auth/login`, `POST /analyze-report`, `POST /analyze-report-with-image`.
  - For all other mutating requests authenticated via cookie:
    - Extracts `crisismind_csrf_token` from request cookies.
    - Extracts `X-CSRF-Token` from request headers.
    - Rejects missing values with HTTP 403 Forbidden.
    - Validates matching tokens using constant-time comparison (`hmac.compare_digest`).

### 4.3 Threat Model Analysis & Subdomain Injection Limitations
In a standard double-submit cookie architecture, protection relies on the Same-Origin Policy (SOP), which prevents a third-party website (`attacker.com`) from reading the victim's cookies. Therefore, `attacker.com` cannot know what token to place in the `X-CSRF-Token` header.

**Identified Limitation (Subdomain Cookie Tossing):**
If CrisisMind is hosted on a domain that shares cookies with untrusted subdomains (e.g., `user-content.crisismind.org`), an attacker controlling a subdomain could perform a "cookie tossing" attack by issuing:
`Set-Cookie: crisismind_csrf_token=injected_val; Domain=.crisismind.org; Path=/`
Because the backend compares `cookie_val == header_val` without server-side state or HMAC verification, an attacker providing `injected_val` in both the cookie and the header would bypass naive double-submit validation.
- **Remediation for Production:** Sign the CSRF cookie using HMAC (e.g. `csrf_token.hmac(csrf_token, SECRET_KEY)`) or bind the cookie to `__Host-`.

### 4.4 Exemption Boundaries
- **Bearer Token Exemption:** Requests presenting an explicit `Authorization: Bearer <token>` header without cookies are exempt from CSRF checks. This is correct: CSRF only affects ambient credentials automatically sent by browsers; custom Authorization headers cannot be injected cross-origin without CORS approval.
- **CORS Configuration:** `backend/main.py` explicitly forbids wildcard `*` when `allow_credentials=True` in production mode and validates all origins against `CRISIS_ALLOWED_ORIGINS`.

---

## 5. WebSocket Origin & Authentication Review

### 5.1 Cookie Transport in WebSockets
- In `frontend/src/hooks/useEmergencySocket.js`:
  ```javascript
  const wsUrl = token ? `${WS_BASE_URL}?token=${encodeURIComponent(token)}` : WS_BASE_URL
  ```
  Under SEC-01, `getToken()` returns `null`, meaning the WebSocket connection URL is simply `ws://.../ws/incidents` without tokens in the URL.
- The browser automatically transmits the `crisismind_auth_token` cookie during the HTTP upgrade handshake.

### 5.2 Critical Security Finding: Missing WebSocket Origin Validation (CSWSH)
> [!WARNING]
> **VULN-SEC01-01 (Medium Severity): Cross-Site WebSocket Hijacking (CSWSH)**  
> In `backend/routers/websockets.py` line 32-55, `incident_stream_endpoint` extracts and authenticates `effective_token` from `websocket.cookies.get("crisismind_auth_token")`.  
> However, **it does not inspect or validate `websocket.headers.get("origin")`**.

**Impact:**  
WebSockets are **not constrained by the Same-Origin Policy**. If an authenticated emergency responder visits an untrusted website (`https://malicious-site.com`) while their CrisisMind session is active:
1. `malicious-site.com` executes `new WebSocket("wss://crisismind.org/ws/incidents")`.
2. The browser automatically attaches the responder's `crisismind_auth_token` cookie.
3. The CrisisMind backend authenticates the cookie and accepts the connection.
4. `malicious-site.com` receives all real-time incident broadcasts, including live GPS coordinates, casualty numbers, and operational status updates.

**Required Production Fix:**
Before accepting the connection in `backend/routers/websockets.py`, validate the `Origin` header against `get_cors_allowed_origins()`:
```python
origin = websocket.headers.get("origin")
allowed_origins = get_cors_allowed_origins()
if not origin or origin not in allowed_origins:
    await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Untrusted Origin")
    return
```

---

## 6. Frontend Storage and Session Review

### 6.1 Storage Surface Audit
A complete recursive search of `frontend/src` confirmed:
- `sessionStorage`: **0 references across the entire codebase.**
- `localStorage`:
  - `frontend/src/hooks/useNetworkStatus.js`: Reads/writes `crisismind_low_bandwidth` (boolean UI preference). **Safe.**
  - `frontend/src/services/authService.js`: Calls `localStorage.removeItem('crisismind_auth_token')` and `localStorage.removeItem('crisismind_auth_user')` during `logout()` solely for legacy cleanup. **Safe.**
  - **Zero JWTs and zero user authorization objects are written to `localStorage`.**

### 6.2 Session Resolution & Route Protection
- **`ProtectedRoute.jsx`:**
  - Maintains `resolved = isAuthResolved()` state.
  - If `!resolved`, it immediately renders a full-page loading indicator (`VERIFYING SESSION...`) and executes `checkSession()`.
  - **Prevents Privileged Content Flashing:** The protected `children` are never mounted or rendered before `resolved === true` and `authed === true`.
  - If the session check fails, it issues `<Navigate to="/login" replace />`.
- **`Navbar.jsx`:**
  - Uses `subscribeAuth` to listen to authentication state transitions in real time. Logging out updates the navbar synchronously without an orphaned user badge.

### 6.3 Global Fetch Wrapper
- In `frontend/src/services/apiService.js`, the module-scoped `fetch` wrapper intercepts all 73 API calls:
  - Sets `credentials: 'include'` so cookies are attached.
  - Automatically reads `getCsrfToken()` from `document.cookie` and attaches `X-CSRF-Token` for mutating methods (`POST`, `PUT`, `PATCH`, `DELETE`).

---

## 7. SEC-03 Through SEC-07 Compatibility

| Prior Remediation | Status Under Batch 5 | Compatibility Verification |
|:---|:---:|:---|
| **SEC-02: Content Security Policy** | Preserved | Strict CSP in `frontend/nginx.conf` permits same-origin cookie transport and WebSocket connections. |
| **SEC-03: Idempotency Payload Hash** | Preserved | Tested in `test_phase6c_batch5_sec01.py::test_sec03_idempotency_with_cookie_auth`. Idempotency deduplication and conflict detection function identically under cookie authentication. |
| **SEC-04: /simulate Authorization** | Preserved | Tested in `test_phase6c_batch5_sec01.py::test_sec04_simulation_endpoint_with_cookie_auth`. Role checking (`require_responder_or_admin`) enforces responder access over cookies with CSRF headers. |
| **SEC-05: Persistent JWT Revocation** | Preserved | Tested in `test_phase6c_batch5_sec01.py::test_logout_revokes_token_and_clears_cookies`. `POST /auth/logout` records the cookie token fingerprint in SQLite `revoked_tokens`. Subsequent cookie requests receive HTTP 401. |
| **SEC-06: Persistent Rate Limiting** | Preserved | Tested in `test_phase6c_batch5_sec01.py::test_sec06_rate_limiting_with_cookie_auth`. Persistent rate limits apply to `POST /auth/login` and general requests regardless of whether cookies or headers are used. |
| **SEC-07: Offline Queue Fallback** | Preserved | Offline report queue in `offlineQueueService.js` operates independently of user authentication and is unaffected. |

---

## 8. Exact Test Counts & Evidence

### 8.1 Automated Test Execution Summary

| Test Suite | Module Count | Total Tests | Passed | Failed | Execution Time |
|:---|:---:|:---:|:---:|:---:|:---:|
| **SEC-01 Dedicated Suite** | 1 | 15 | **15** | 0 | 9.72s |
| **Security Regression Suite** | 5 | 53 | **53** | 0 | 15.18s |
| **Complete Backend Suite** | 36 | 444 | **444** | 0 | 28.85s |
| **Frontend Lint (`oxlint`)** | 56 files | 92 rules | **0 warnings, 0 errors** | 0 | 84ms |
| **Frontend Build (`vite build`)** | 166 modules | 35 chunks | **Build Succeeded** | 0 | 1.40s |

### 8.2 Breakdown of Automated vs. Source-Inspected Verification

```
┌──────────────────────────────────────────────────────────┐
│ AUTOMATED PYTEST VERIFICATION                            │
├──────────────────────────────────────────────────────────┤
│ [PASS] Cookie issuance on login (HttpOnly, SameSite)    │
│ [PASS] Backward compatibility JSON response              │
│ [PASS] /auth/me cookie authentication                   │
│ [PASS] Unauthenticated 401 rejection                    │
│ [PASS] Safe GET exemption from CSRF                      │
│ [PASS] Mutating POST CSRF missing rejection (403)        │
│ [PASS] Mutating POST CSRF mismatch rejection (403)       │
│ [PASS] Mutating POST CSRF valid acceptance (200)         │
│ [PASS] Bearer token CSRF exemption (200)                 │
│ [PASS] Logout token revocation & cookie clearing         │
│ [PASS] Revoked token cookie rejection (401)              │
│ [PASS] Tampered token cookie rejection (401)             │
│ [PASS] SEC-04 /simulate role enforcement via cookie     │
│ [PASS] SEC-03 Idempotency validation via cookie          │
│ [PASS] SEC-06 Rate limiting tracking via cookie          │
└──────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────┐
│ SOURCE-INSPECTED / STATICALLY VERIFIED (NOT TESTED E2E)   │
├──────────────────────────────────────────────────────────┤
│ [AUDITED] Missing WebSocket Origin check (Finding 1)     │
│ [AUDITED] Zero localStorage token persistence             │
│ [AUDITED] ProtectedRoute loading guard & redirect timing │
│ [AUDITED] Navbar reactive subscriber update flow         │
│ [AUDITED] Subdomain cookie injection surface (Finding 2) │
│ [AUDITED] Nginx reverse-proxy WebSocket upgrade block    │
└──────────────────────────────────────────────────────────┘
```

---

## 9. Unresolved Vulnerabilities & Recommended Corrections

### Finding 1: Cross-Site WebSocket Hijacking (CSWSH)
- **Severity:** Medium
- **Location:** `backend/routers/websockets.py:32`
- **Vulnerability:** WebSocket handshake accepts session cookies without checking the `Origin` header against approved domains.
- **Recommended Remediation:** In `incident_stream_endpoint()`, extract `origin = websocket.headers.get("origin")` and reject with `WS_1008_POLICY_VIOLATION` if origin is missing or not present in `get_cors_allowed_origins()`.

### Finding 2: Subdomain Cookie-Tossing Surface on CSRF Token
- **Severity:** Low to Medium
- **Location:** `backend/routers/auth.py:68` & `backend/security.py:432`
- **Vulnerability:** Raw double-submit cookie pattern allows untrusted subdomains on the same root domain to toss matching cookies.
- **Recommended Remediation:** Use HMAC-signed CSRF tokens (`hmac(csrf_token, SECRET_KEY)`) or adopt the `__Host-` cookie prefix in HTTPS production deployments.

### Finding 3: WebSocket Query String Token Fallback
- **Severity:** Low
- **Location:** `backend/routers/websockets.py:42` & `frontend/src/hooks/useEmergencySocket.js:78`
- **Vulnerability:** The backend still accepts tokens in the query string (`?token=...`). If a client passes a token in the URL, it risks being logged in reverse-proxy access logs.
- **Recommended Remediation:** Deprecate query-string authentication completely; rely exclusively on cookie authentication with strict Origin validation.

---

## 10. Protected Database, Backup, and Git Verification

All verifications were executed using strictly read-only commands:

### 10.1 Protected Startup Files (SHA-256 Hashes)
- `start_crisismind.bat`: `ddde914e779173018a2a8c7125285f6e654f7b85f338c6b432fa7c7ab46c9f1d` (**MATCH**)
- `start_crisismind.ps1`: `98f13d2c58cd696f8d6bc9cb1efb4d558571fda7dfcbf828d75238b0825e2148` (**MATCH**)
- `stop_crisismind.bat`:  `0635905815b4f41eb0976af29786514578d1a9f072e42d40e11e9d03517a445f` (**MATCH**)

### 10.2 Backup Database Integrity (SHA-256 Hash)
- `backend/backups/crisismind_backup_20261124_074036.db`: `18b55d50777adc1a2dac3a7d6226fefb6fff3b79756ad6ad8ab5c8280a7eef1f` (**MATCH**)

### 10.3 Database SQLite Integrity & Parity Check
- `PRAGMA integrity_check`: `ok` (0 corruption).
- `PRAGMA foreign_key_check`: 0 violations.
- **15 Baseline Application Tables:** 100% exact row parity with backup (153 total rows, 0 discrepancies).
- **Security Extension Tables:** `revoked_tokens` (0 rows) and `rate_limit_events` (2 test rows) coexist cleanly without altering application data.

### 10.4 Git Repository State
- Branch: `feature/crisismind-v2`
- Commit HEAD: `b771eb0f2c03fc0781502dfcfd7ec9278410418f`
- Status: Clean working tree; zero staged changes; zero commits added.

---

## 11. Distinction Between Testing and Live Deployment Verification

- **Unit and Integration Verification:** Performed in Python 3.14 with isolated in-memory/temporary SQLite databases (`temp_sec01_test.db`). No test connected to or modified the production database.
- **Browser & Network Verification:** Evaluated via static code analysis, `oxlint`, and Vite production builds.
- **Live Deployment Boundary:** Full end-to-end browser HTTPS tests, live TLS termination, and real multi-container Nginx proxy tests were NOT performed and must not be claimed. Those checks are reserved for future staging/deployment phases.

---

## 12. Conclusion

Phase 6C Batch 5 successfully eliminates the critical vulnerability SEC-01 by removing JWTs from browser storage and implementing standard HttpOnly cookies with double-submit CSRF protection.

The implementation is **APPROVED WITH LIMITATIONS** and is ready for academic project presentation, with WebSocket Origin validation flagged as the primary post-prototype hardening priority.
