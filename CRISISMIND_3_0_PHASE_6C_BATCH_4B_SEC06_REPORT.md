# CrisisMind 3.0 — Phase 6C Batch 4B: SEC-06 Persistent SQLite Rate Limiting Report

**Document Version:** 1.0.0  
**Phase:** Phase 6C Batch 4B (Implementation & Verification)  
**Target Repository:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Base Commit / Expected HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Remediation Finding:** `SEC-06` (Process-Local Rate-Limiting Counters)  
**Execution Date:** 2026-11-24  
**Status:** **COMPLETE — PASS**

---

## 1. Existing Implementation Findings

Prior to this remediation, rate limiting in CrisisMind 3.0 relied on an in-memory sliding-window class in `backend/security.py`:

```python
class RateLimiter:
    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = {}
        self._lock = threading.Lock()
```

### Vulnerability and Operational Analysis:
1. **Multi-Worker Counter Dilution:** In multi-process ASGI configurations (such as Uvicorn with `--workers 2` or `--workers 4`), each worker maintained its own private `_requests` dictionary. An attacker distributing requests across $N$ workers effectively achieved $N \times \text{limit}$ request capacity.
2. **Process Restart Zeroing:** Any backend restart, container redeployment, or auto-reload instantly cleared all rate-limit counters, allowing brute-force attempts to resume immediately.
3. **Proxy IP Collapsing & Header Spoofing:** The previous request extraction used:
   ```python
   client_ip = request.client.host if request.client else "127.0.0.1"
   ```
   When deployed behind Nginx or a reverse proxy, all external clients appeared with the loopback or container gateway IP, throttling all users against a single shared counter. Conversely, blindly inspecting `X-Forwarded-For` without proxy trust allowed clients to bypass limits by rotating forged header values.
4. **PII in Memory:** Client IP addresses were stored in plaintext as dictionary keys.

---

## 2. New Architecture

The remediated rate-limiting subsystem combines persistent SQLite atomic storage with privacy-preserving key hashing, sliding-window precision, and strict reverse proxy trust verification:

```mermaid
flowchart TD
    Req["Incoming Request"] --> IP["get_client_ip(request)"]
    IP --> ProxyCheck{"Is Peer in TRUSTED_PROXIES?"}
    ProxyCheck -- Yes --> ParseXFF["Extract Leftmost IP from X-Forwarded-For"]
    ProxyCheck -- No --> PeerIP["Use Direct Peer IP (Ignore X-Forwarded-For)"]
    
    ParseXFF --> HashKey["get_rate_key(scope, client_ip)<br/>SHA-256 Digest (No PII)"]
    PeerIP --> HashKey

    HashKey --> SQLite["record_and_check_rate_limit()<br/>(SQLite Atomic Sliding Window)"]
    SQLite --> QueryCutoff["Prune & Count Timestamps in Window"]
    QueryCutoff --> LimitCheck{"Count >= max_requests?"}
    LimitCheck -- Yes --> Reject429["Return (False, retry_after)<br/>HTTP 429 with Retry-After Header"]
    LimitCheck -- No --> RecordEvent["INSERT Event Timestamp<br/>Return (True, 0)"]
```

### Key Architectural Improvements:
1. **Multi-Process Shared Counters:** All ASGI workers share the same persistent counters via the `rate_limit_events` table in SQLite (WAL mode).
2. **Cross-Restart Persistence:** Rate limiting state survives worker recycling and backend service restarts.
3. **Privacy by Design:** Raw IP addresses are never written to disk. The storage key is hashed:
   $$\text{rate\_key} = \text{scope} + \text{":"} + \text{SHA-256}(\text{client\_ip})[:32]$$
4. **Independent Scopes:** Different endpoints utilize isolated scopes (`auth`, `report`, `tracking`, etc.), preventing activity on one route from impacting quotas on another.
5. **No Permanent Lockout:** Blocked requests do not insert timestamps, ensuring that the client is only throttled for the remainder of their active window.

---

## 3. Database Schema

The table was added to `backend/database.py:init_db()` alongside composite indexes:

```sql
CREATE TABLE IF NOT EXISTS rate_limit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rate_key TEXT NOT NULL,
    timestamp REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rate_limit_key_ts 
ON rate_limit_events(rate_key, timestamp);

CREATE INDEX IF NOT EXISTS idx_rate_limit_ts 
ON rate_limit_events(timestamp);

-- Startup maintenance: purge events older than 24 hours
DELETE FROM rate_limit_events WHERE timestamp < (strftime('%s', 'now') - 86400);
```

---

## 4. Algorithm & Concurrency Design

### 4.1 Atomic Sliding-Window Evaluation
In `backend/database.py:record_and_check_rate_limit()`:
1. Establish `cutoff = time.time() - window_seconds`.
2. Within a single transaction:
   - Purge stale records for the active key: `DELETE FROM rate_limit_events WHERE rate_key = ? AND timestamp <= ?`.
   - Query active events: `SELECT timestamp FROM rate_limit_events WHERE rate_key = ? AND timestamp > ? ORDER BY timestamp ASC`.
   - If count $\ge$ `max_requests`:
     Compute exact `retry_after = max(1, int(earliest + window_seconds - now))` and return `(False, retry_after)`.
   - If count $<$ `max_requests`:
     Insert current event `(rate_key, now)`, commit transaction, and return `(True, 0)`.

### 4.2 SQLite Concurrency & Lock Resilience
- **Connection Configuration:** All database connections enforce `PRAGMA busy_timeout = 5000;`.
- **Retry Backoff:** A 3-attempt retry loop catches `sqlite3.OperationalError` ("database is locked") with exponential jitter (`0.01s * (attempt + 1)`).
- **In-Memory Fallback:** If the database encounters an unexpected unrecoverable failure, `RateLimiter.is_allowed()` falls back to local in-memory sliding-window evaluation, preventing catastrophic service interruption.

---

## 5. Trusted Proxy Handling

To defend against IP spoofing while maintaining compatibility with reverse proxies:

```python
def get_trusted_proxies() -> set[str]:
    """Return set of configured trusted reverse proxy IP addresses."""
    configured = os.getenv("CRISIS_TRUSTED_PROXIES", "").strip()
    trusted = {"127.0.0.1", "::1", "localhost"}
    if configured:
        for p in configured.split(","):
            if p.strip():
                trusted.add(p.strip())
    return trusted
```

### Spoofing Defense Logic in `get_client_ip()`:
1. Obtain direct peer connection IP `request.client.host`.
2. If `peer_ip` is **NOT** in `trusted_proxies`:
   - Treat connection as a direct client.
   - Ignore `X-Forwarded-For` completely.
   - Bind rate limit strictly to `peer_ip`.
3. If `peer_ip` **IS** in `trusted_proxies` (e.g. Nginx on `127.0.0.1` or configured Docker subnet gateway):
   - Parse `X-Forwarded-For`.
   - Extract the leftmost client IP (`xff.split(",")[0].strip()`).
   - Use this verified client IP for rate limiting.

---

## 6. Configured Endpoint Limits

All operational limiters have been updated with distinct isolated scopes:

| Limiter Name | Scope | Configured Limit | Protected Router / Endpoints | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `auth_rate_limiter` | `auth` | 10 req / 60s | `routers/auth.py` (`POST /auth/login`) | Defend against credential brute-force attacks |
| `report_rate_limiter` | `report` | 30 req / 60s | `routers/analysis.py` (`POST /api/analyze-emergency`) | Prevent AI/ML triage flooding |
| `tracking_rate_limiter` | `tracking` | 60 req / 60s | `routers/incidents.py` (`GET /api/incidents/track/{token}`) | Protect citizen tracking queries |
| `volunteer_reg_rate_limiter` | `volunteer_reg` | 15 req / 60s | `routers/volunteers.py` (`POST /api/volunteers/register`) | Prevent spam volunteer registrations |
| `weather_rate_limiter` | `weather` | 60 req / 60s | `routers/weather.py` (`GET /api/weather/live`) | Protect weather API upstream limits |
| `geospatial_rate_limiter` | `geospatial` | 60 req / 60s | `routers/geospatial.py` (Proximity and routing) | Mitigate geospatial calculation load |
| `ml_rate_limiter` | `ml` | 60 req / 60s | `routers/ml_prediction.py` (Crisis prediction) | Throttle predictive simulation runs |
| `coordination_rate_limiter` | `coordination` | 60 req / 60s | `routers/coordination.py` (Command workflow) | Throttle activity logs and assignments |
| `voice_rate_limiter` | `voice` | 30 req / 60s | `routers/voice.py` (`POST /api/v3/voice/extract`) | Protect voice intelligence pipeline |

---

## 7. Regression Test Results

### 7.1 Dedicated SEC-06 Regression Test Suite
Executed test suite: `backend/tests/test_phase6c_batch4b_sec06.py` (15 scenarios):

| Scenario | Test Function | Description | Result |
| :--- | :--- | :--- | :--- |
| 1 | `test_requests_below_limit_allowed` | Requests below limit return allowed=True | **PASSED** |
| 2 | `test_requests_exceeding_limit_rejected` | Exceeding limit returns allowed=False with positive retry_after | **PASSED** |
| 3 | `test_check_rate_limit_dependency_raises_429` | Dependency raises HTTP 429 with Retry-After header | **PASSED** |
| 4 | `test_window_expiration` | Requests permitted after sliding window lapses | **PASSED** |
| 5 | `test_counter_persists_across_reconnection` | Counter records persist across raw database reconnections | **PASSED** |
| 6 | `test_counter_persists_across_restart` | New limiter instance with blank memory enforces limits | **PASSED** |
| 7 | `test_two_connections_share_limit` | Two distinct connection instances share quota threshold | **PASSED** |
| 8 | `test_concurrent_requests_at_threshold` | Multithreaded requests enforce threshold without lock error | **PASSED** |
| 9 | `test_different_endpoint_scopes_are_isolated` | Consuming auth limit does not affect report limiter | **PASSED** |
| 10 | `test_trusted_proxy_honors_forwarded_for` | Trusted loopback proxy extracts client IP from header | **PASSED** |
| 11 | `test_untrusted_peer_ignores_spoofed_forwarded_for` | Direct external client cannot spoof rate-limit identity | **PASSED** |
| 12 | `test_multi_hop_forwarded_for_extraction` | Proxy chain resolves to leftmost client IP | **PASSED** |
| 13 | `test_expired_counter_cleanup` | Expired records are pruned safely | **PASSED** |
| 14 | `test_reset_clears_scope_events` | `.reset()` properly flushes scope events in SQLite and memory | **PASSED** |
| 15 | `test_sec05_revocation_compatibility_with_sec06` | Auth, token revocation, and rate limiting work concurrently | **PASSED** |

### 7.2 Consolidated Security & Auth Test Suite
Executed combined test command across all security suites:
- `backend/tests/test_phase6c_batch4b_sec06.py` (15 tests)
- `backend/tests/test_sos_and_security.py` (11 tests)
- `backend/tests/test_phase6c_batch4a_sec05.py` (12 tests)
- `backend/tests/test_security_v3.py` (23 tests)

**Result:** **61 passed, 0 failed, 2 warnings** in 13.22s.

### 7.3 Full Backend Test Suite
Executed command: `python -m pytest backend/tests/ -q`

**Result:** **429 passed, 0 failed, 8 warnings** in 30.33s.

---

## 8. Multi-Connection & Concurrency Evidence

1. **Independent Connection Sharing:**
   In `test_two_connections_share_limit`, `worker1_limiter` and `worker2_limiter` were executed sequentially against the same database. Both contributed to the shared limit, and the third request was rejected on both instances.
2. **Concurrent Threshold Test:**
   In `test_concurrent_requests_at_threshold`, 20 simultaneous threads dispatched requests against a limit of 10. Exactly 10 requests were accepted (`True`) and exactly 10 requests were rejected (`False`) with zero SQLite lock exceptions.
3. **Simulated Restart:**
   In `test_counter_persists_across_restart`, `limiter1` recorded 2 events. A newly initialized `limiter2` with empty memory immediately read the persistent SQLite events and rejected the third request.

---

## 9. SEC-05 Compatibility

The SEC-06 persistent rate limiting implementation operates seamlessly alongside the SEC-05 persistent JWT revocation mechanism:
- `auth_rate_limiter` continues to protect `POST /auth/login`.
- Revoked tokens are rejected with HTTP 401 prior to business logic execution.
- Rate-limiting counters do not interfere with token hashes or expiration pruning.

---

## 10. Protected Resource & Database Verification

All protected assets remain verified:

| Resource Path | Required SHA-256 Hash | Status |
| :--- | :--- | :--- |
| `start_crisismind.bat` | `ddde914e779173018a2a8c7125285f6e654f7b85f338c6b432fa7c7ab46c9f1d` | **VERIFIED MATCH** |
| `start_crisismind.ps1` | `98f13d2c58cd696f8d6bc9cb1efb4d558571fda7dfcbf828d75238b0825e2148` | **VERIFIED MATCH** |
| `stop_crisismind.bat` | `0635905815b4f41eb0976af29786514578d1a9f072e42d40e11e9d03517a445f` | **VERIFIED MATCH** |
| `crisismind_backup_20261124_074036.db` | `18b55d50777adc1a2dac3a7d6226fefb6fff3b79756ad6ad8ab5c8280a7eef1f` | **VERIFIED MATCH** |
| `backend/crisismind.db` Data Parity | 153 rows across 15 original tables (0 discrepancies with backup) | **VERIFIED MATCH** |
| `rate_limit_events` Table in Prod | Present with 0 rows (ready for live traffic) | **VERIFIED** |
| `revoked_tokens` Table in Prod | Present with 0 rows (ready for live traffic) | **VERIFIED** |

---

## 11. Known Limitations

1. **Distributed Scaling Boundary:**
   The SQLite sliding-window design is optimized for single-host, multi-worker deployments (such as Uvicorn `--workers 4`). For multi-node cluster deployments across independent virtual machines without shared block storage, an external memory store (e.g. Redis/KeyDB) is required.
2. **Reverse Proxy Configuration Dependency:**
   In containerized production environments, the Nginx container's internal network IP must be explicitly listed in `CRISIS_TRUSTED_PROXIES` if client IP preservation is required. If unset, the backend securely defaults to the peer IP, preventing spoofing at the expense of grouping requests under the gateway IP.

---

## 12. Final Verdict

### **PASS**

Finding **SEC-06** has been successfully remediated. The persistent SQLite rate-limiting subsystem synchronizes counters across all backend worker processes, survives service restarts, protects authentication routes against brute-force attacks, rejects header spoofing, preserves endpoint limits, and passes all 429 backend tests with zero failures.
