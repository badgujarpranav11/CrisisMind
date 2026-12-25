# CrisisMind 3.0 — Phase 6C Batch 6 Final Review
## Independent Technical & Security Review: SEC-01 Security Hardening

**Reviewer:** Independent Security Auditor  
**Project:** CrisisMind 3.0 — AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Directory:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Expected HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Actual HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Review Type:** Strictly Read-Only  
**Timestamp:** 2026-11-24T21:49:00+05:30  

---

## 1. Executive Verdict

### **VERDICT: APPROVED WITH LIMITATIONS**

The Phase 6C Batch 6 security hardening successfully remediates both vulnerability findings documented in `CRISISMIND_3_0_PHASE_6C_BATCH_5_FINAL_REVIEW.md`:
1. **Finding A (VULN-SEC01-01 / CSWSH Risk):** **RESOLVED.** Strict, exact-origin validation is enforced on WebSocket handshakes prior to connection acceptance, rejecting missing, malformed, or unauthorized origins with WebSocket policy code `1008`.
2. **Finding B (Subdomain Cookie-Tossing Surface):** **RESOLVED.** CSRF tokens are now cryptographically authenticated using HMAC-SHA256 (`<entropy>.<hmac-sha256>`). Attackers on untrusted subdomains cannot forge or toss valid CSRF cookies without knowledge of `CRISIS_SECRET_KEY`.

Approval is granted **WITH LIMITATIONS** due to production deployment considerations:
- The CSRF HMAC signature relies on the shared `CRISIS_SECRET_KEY` rather than a purpose-separated derived key (`CRISIS_CSRF_SECRET_KEY`).
- The `__Host-` cookie prefix was not applied because it strictly requires HTTPS/TLS, which would break plain HTTP local development (`http://localhost:5173`).
- Automated tests were performed using the in-process Starlette WebSocket test client and temporary SQLite databases; live browser multi-container Nginx TLS termination was not executed.

These limitations do not block academic prototype evaluation or demonstration, but define the hardening roadmap for real-world deployment.

---

## 2. Protected State & Repository Integrity

All protected assets were verified using strictly read-only checks:

| Asset | Verification Check | Status | Evidence / Hash |
|:---|:---|:---:|:---|
| **Git Branch** | `git branch --show-current` | **MATCH** | `feature/crisismind-v2` |
| **Git HEAD** | `git rev-parse HEAD` | **MATCH** | `b771eb0f2c03fc0781502dfcfd7ec9278410418f` |
| **Git Staging** | `git status --porcelain` | **CLEAN** | 0 staged changes, 0 commits created |
| `start_crisismind.bat` | SHA-256 | **MATCH** | `ddde914e779173018a2a8c7125285f6e654f7b85f338c6b432fa7c7ab46c9f1d` |
| `start_crisismind.ps1` | SHA-256 | **MATCH** | `98f13d2c58cd696f8d6bc9cb1efb4d558571fda7dfcbf828d75238b0825e2148` |
| `stop_crisismind.bat` | SHA-256 | **MATCH** | `0635905815b4f41eb0976af29786514578d1a9f072e42d40e11e9d03517a445f` |
| Known Backup DB | SHA-256 | **MATCH** | `18b55d50777adc1a2dac3a7d6226fefb6fff3b79756ad6ad8ab5c8280a7eef1f` |
| Production DB Integrity | `PRAGMA integrity_check` | **PASS** | `ok` (0 corruption) |
| Production DB Foreign Keys | `PRAGMA foreign_key_check` | **PASS** | 0 foreign key violations |
| Baseline Application Tables | Logical Row Count vs Backup | **MATCH** | 15/15 tables match exactly (153 total rows, 0 discrepancies) |
| Security Extension Tables | Schema Coexistence | **PASS** | `revoked_tokens` (0 rows) and `rate_limit_events` (2 rows) coexist cleanly |

---

## 3. WebSocket Security Review (Finding A)

### 3.1 Inspected Code & Functions
- `backend/routers/websockets.py`: `incident_stream_endpoint` (lines 32–75).
- `backend/security.py`: `validate_websocket_origin` (lines 462–491) and `get_cors_allowed_origins` (lines 432–460).
- `backend/main.py`: Re-export of `get_cors_allowed_origins` (lines 13, 20–22).
- `frontend/src/hooks/useEmergencySocket.js`: lines 56–85.
- `frontend/nginx.conf`: `location /ws` block (lines 49–55).

### 3.2 Finding-by-Finding Verification

1. **Pre-Acceptance Origin Validation:**  
   In `backend/routers/websockets.py`, `validate_websocket_origin` is invoked at line 52. If the origin is invalid or untrusted, `websocket.close(code=status.WS_1008_POLICY_VIOLATION, ...)` is called immediately, and the function returns *before* accepting the connection and *before* token decoding.
2. **Mandatory Origin for Cookie Authentication:**  
   When `is_cookie_auth` is True, `validate_websocket_origin` requires a non-empty `origin` parameter (`if not origin or not isinstance(origin, str) or not origin.strip(): if is_cookie_auth: return False, ...`). Missing origins are strictly rejected.
3. **Format & Structure Validation:**  
   The origin is checked against `^https?://[a-zA-Z0-9.\-]+(:[0-9]+)?$`. Origins with embedded paths, queries, fragments, or invalid schemes (such as `javascript:`) are rejected.
4. **Exact Normalization & Matching:**  
   Origins are normalized via `.strip().rstrip("/")`. The allowed list is converted to an exact set (`allowed_set = {o.rstrip("/") for o in allowed_origins if o != "*"}`). Wildcards (`"*"`) are explicitly filtered out. Comparison uses `clean_origin in allowed_set`. Substring, prefix, and suffix bypass attempts (e.g. `http://localhost:5173.evil.com`) fail.
5. **Consistency with CORS Allowlist:**  
   `backend/main.py` and `backend/routers/websockets.py` import the exact same function `get_cors_allowed_origins` from `backend/security.py`. There is zero divergence between HTTP CORS and WebSocket Origin policies.
6. **Query-String Token Exposure Neutralized:**  
   `frontend/src/hooks/useEmergencySocket.js` checks `getToken()`. Under SEC-01 cookie architecture, `getToken()` returns `null`, establishing the connection to `WS_BASE_URL` without query-string tokens. Ambient cookie transport is used exclusively.

---

## 4. Cryptographic CSRF HMAC Review (Finding B)

### 4.1 Inspected Code & Functions
- `backend/security.py`: `generate_csrf_token` (lines 493–505), `verify_csrf_token` (lines 508–524), and `validate_csrf_for_request` (lines 526–565).
- `backend/routers/auth.py`: `login` (lines 29–87) and `logout` (lines 97–135).
- `frontend/src/services/authService.js`: `getCsrfToken` (lines 55–60), `login` (lines 106–125), and `logout` (lines 127–152).
- `frontend/src/services/apiService.js`: Internal `fetch` wrapper (lines 7–32).

### 4.2 Finding-by-Finding Verification

1. **Cryptographic Entropy & Signature Generation:**  
   `generate_csrf_token()` generates 24 bytes (48 hex characters, 192 bits) of entropy using `secrets.token_hex(24)` and computes an HMAC-SHA256 signature using `get_secret_key()`. The token format is `<48-hex-entropy>.<64-hex-signature>`.
2. **Server-Side Secret Isolation:**  
   The HMAC key (`CRISIS_SECRET_KEY`) is stored strictly in server memory/environment and is never transmitted in API responses, cookies, or frontend bundles.
3. **Constant-Time Verification:**  
   `verify_csrf_token()` recomputes the expected HMAC signature over the entropy component and verifies it against the provided signature using `hmac.compare_digest(sig, expected_sig)`.
4. **Header and Cookie Synchronization:**  
   `validate_csrf_for_request()` verifies:
   - Both cookie and header are present.
   - `verify_csrf_token(clean_cookie)` evaluates to True.
   - `verify_csrf_token(clean_header)` evaluates to True.
   - `hmac.compare_digest(clean_cookie, clean_header)` evaluates to True.
5. **Neutralization of Subdomain Cookie-Tossing:**  
   An attacker on a compromised subdomain (`untrusted.crisismind.org`) who attempts to toss a cookie cannot forge the HMAC-SHA256 signature without `CRISIS_SECRET_KEY`. Any unsigned or invalidly signed tossed cookie fails signature verification and is rejected with HTTP 403 Forbidden.
6. **No Unsigned Fallback:**  
   Unsigned random strings, legacy tokens, or tokens lacking a valid dot separator are rejected outright by `verify_csrf_token`. There is no backward-compatibility fallback to raw un-signed comparison.
7. **Session Lifecycle & Rotation:**  
   - A new signed CSRF token is generated and set on every successful `POST /auth/login`.
   - `POST /auth/logout` deletes both `crisismind_auth_token` and `crisismind_csrf_token` with matching path attributes (`path="/"`).
8. **Bearer Token Compatibility Boundary:**  
   Non-browser API requests authenticated via `Authorization: Bearer <token>` are classified as `auth_source == "header"` and are exempt from CSRF checks. CSRF vulnerabilities only affect ambient credentials (cookies) sent automatically by browsers.

### 4.3 Deep-Dive Architecture Assessments

- **HMAC Key Separation:** Currently, `get_secret_key()` is used for both JWT signing and CSRF HMAC generation. While acceptable for an academic prototype, an enterprise system should derive distinct keys via HKDF (e.g. `HMAC(key, "csrf-signature")`) or utilize a dedicated `CRISIS_CSRF_SECRET_KEY` to avoid multi-purpose key usage.
- **Token Expiration / Session Binding:** The token format does not embed an internal timestamp or user identifier (`jti`). Its lifetime is bound to the cookie's 24-hour `max_age` and is rotated upon login. Embedding `<entropy>.<timestamp>.<sig>` is recommended for future defense-in-depth against multi-day token reuse.
- **Cookie Attributes:**
  - `HttpOnly`: `False` for CSRF (required for JavaScript to read and attach `X-CSRF-Token`); `True` for `crisismind_auth_token`.
  - `SameSite`: `Lax` on both cookies.
  - `Secure`: Enforced in production (`CRISIS_ENV=production`), dynamic via `is_cookie_secure()`.
  - `Path`: `"/"`.
  - `Domain`: Host-only (omitted).
- **`__Host-` Prefix Practicality:** Browsers reject `__Host-` cookies over plain HTTP. Because local development runs on `http://localhost:5173`, activating `__Host-` in development breaks the app. It should be enabled conditionally when `CRISIS_ENV=production` and TLS is active.

---

## 5. Regression Compatibility & Test Evidence

### 5.1 Test Execution Summary

| Test Suite / Scope | Command | Tests Run | Passed | Failed | Execution Time |
|:---|:---|:---:|:---:|:---:|:---:|
| **Batch 6 Hardening Suite** | `pytest backend/tests/test_phase6c_batch6_hardening.py -v` | 25 | **25** | 0 | 9.90s |
| **Batch 5 SEC-01 Suite** | `pytest backend/tests/test_phase6c_batch5_sec01.py -v` | 15 | **15** | 0 | 10.32s |
| **Combined Security Suite** | `pytest backend/tests/test_phase6c_batch6_hardening.py ... (7 modules) -q` | 87 | **87** | 0 | 19.17s |
| **Full Backend Test Suite** | `pytest backend/tests/ -q` | 469 | **469** | 0 | 30.22s |
| **Frontend Linter** | `npm run lint` (via `oxlint`) | 56 files | **0 errors, 0 warnings** | 0 | 86ms |
| **Frontend Production Build** | `npm run build` (via `vite build`) | 166 modules | **35 chunks built** | 0 | 1.61s |
| **Frontend Node Unit Tests** | `node tokenRecognizer.test.mjs; node voiceAccessibility.test.mjs` | 19 | **19** | 0 | 0.82s |

### 5.2 Warnings and Notations
- **Captured Warnings:** 8 non-blocking library deprecation warnings were observed during full test execution (e.g. `google.genai.types.VersionedUnionType` UnionType deprecation, Pillow `Image.getdata()` deprecation, and FastAPI `HTTP_422_UNPROCESSABLE_ENTITY` alias warnings). Zero application runtime errors occurred.
- **Skipped Tests:** 0 tests skipped.
- **Failed Tests:** 0 tests failed.

### 5.3 Tests Not Performed (Deployment Boundaries)
- **Live HTTPS TLS Termination:** Tests were conducted over simulated HTTP/WebSocket connections using `starlette.testclient.TestClient`. Live browser testing under TLS/HTTPS was not executed.
- **Multi-Container Nginx Runtime:** The Nginx reverse proxy configuration (`frontend/nginx.conf`) was reviewed statically. Running live Docker containers with reverse-proxy routing was not performed.
- **Browser Automation (Playwright/Cypress):** UI interactions were verified via Vite production bundling, component static analysis, and Node.js DOM-less test harnesses.

---

## 6. Compatibility with Prior Batches (SEC-02 to SEC-07)

- **SEC-02 (Content Security Policy):** Strict CSP in `frontend/nginx.conf` permits same-origin cookie transport and WebSocket upgrades.
- **SEC-03 (Idempotency):** Submitting emergency reports with idempotency keys functions identically with cookie authentication and signed CSRF tokens (`test_phase6c_batch5_sec01.py::test_sec03_idempotency_with_cookie_auth`).
- **SEC-04 (Simulation Authorization):** Responder role verification and signed CSRF validation on `/simulate` were verified in `test_phase6c_batch6_hardening.py::test_regression_sec04_simulation_with_signed_csrf`.
- **SEC-05 (JWT Revocation):** Logout revokes the cookie session token in SQLite `revoked_tokens`. Subsequent WebSocket handshakes with a revoked token are closed with code `1008` (`test_phase6c_batch6_hardening.py::test_websocket_connection_revoked_token_rejected`).
- **SEC-06 (Persistent Rate Limiting):** Sliding-window SQLite rate limiting applies to authentication endpoints and API requests under cookie authentication (`test_phase6c_batch5_sec01.py::test_sec06_rate_limiting_with_cookie_auth`).
- **SEC-07 (Offline Queue):** Client-side offline report queueing in `offlineQueueService.js` operates independently of authentication cookies.

---

## 7. Remaining Limitations

1. **Single Secret Key Reuse:** `CRISIS_SECRET_KEY` signs both JWTs and CSRF tokens. Future production refactoring should introduce HKDF-derived keys.
2. **`__Host-` Prefix Deferred to HTTPS:** The `__Host-` prefix should be conditionally enabled when HTTPS is active in production.
3. **No Embedded CSRF Expiration Timestamp:** Adding a timestamp component to the signed CSRF token (`<entropy>.<timestamp>.<signature>`) would provide defense-in-depth against long-lived tokens beyond cookie expiration.

---

## 8. Conclusion

Phase 6C Batch 6 successfully addresses the two security limitations identified in Batch 5. Both WebSocket Origin validation and cryptographic CSRF token authentication are robustly implemented, verified by 25 dedicated test scenarios and 469 backend tests, with zero regressions across prior security batches.

The implementation is **APPROVED WITH LIMITATIONS**.
