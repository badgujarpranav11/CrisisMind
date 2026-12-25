# CRISISMIND 3.0 — OPERATIONAL & TECHNICAL RISK REGISTER

**Project:** CrisisMind – AI-Assisted Multi-Disaster Emergency Decision Support System  
**Team:** ResQGrid  
**Date:** November 2026  
**Status:** Baseline Production Risk Register  

---

## 1. Risk Matrix Overview

Risks are categorized based on **Likelihood (1–5)** and **Impact (1–5)**:
$$\text{Risk Score} = \text{Likelihood} \times \text{Impact}$$

- **Critical (Score 16–25):** Immediate blockers requiring resolution prior to any multi-user pilot.
- **High (Score 10–15):** Substantial operational or technical liabilities requiring remediation in early upgrade phases.
- **Medium (Score 5–9):** Manageable vulnerabilities with feasible operational workarounds.
- **Low (Score 1–4):** Minor technical debt or edge-case deficiencies.

```
       5 │   MED (10)     HIGH (15)    HIGH (20)    CRIT (25)    CRIT (25)
       4 │   LOW (4)      MED (8)      HIGH (12)    HIGH (16)    CRIT (20)
IMPACT 3 │   LOW (3)      MED (6)      MED (9)      HIGH (12)    HIGH (15)
       2 │   LOW (2)      LOW (4)      MED (6)      MED (8)      MED (10)
       1 │   LOW (1)      LOW (2)      LOW (3)      LOW (4)      MED (5)
         └─────────────────────────────────────────────────────────────
                1            2            3            4            5
                                   LIKELIHOOD
```

---

## 2. Comprehensive Risk Register

### Category A: Security & Access Control Risks

| ID | Risk Description | Likelihood | Impact | Score | Severity | Mitigation Strategy | Target Phase |
|:---|:---|:---:|:---:|:---:|:---:|:---|:---:|
| **SEC-01** | **Universal Token Forgery via Hardcoded Secret Key:** Default secret key (`crisismind-emergency-secret-key-2026`) in source code allows rogue actors to sign arbitrary admin JWTs. | 5 | 5 | 25 | **CRITICAL** | Mandate 256-bit environment secrets; abort startup if unset. Implement key rotation. | Phase 1 |
| **SEC-02** | **Administrative Backdoor Key:** Static development token (`crisismind-dev-responder-token`) grants universal admin access. | 5 | 5 | 25 | **CRITICAL** | Completely remove static admin token bypass from `security.py`. Require genuine database credentials. | Phase 1 |
| **SEC-03** | **Unprotected V2 API Endpoints:** Prediction, Digital Twin, Resource Optimizer, and Analytics export endpoints lack authentication guards. | 4 | 5 | 20 | **CRITICAL** | Wrap all simulation and operational endpoints with `require_responder_or_admin` dependencies. | Phase 1 |
| **SEC-04** | **Decompression Bomb Denial of Service:** Uploading an image with deceptive compression ratio ($15,000 \times 15,000$ px) exhausts server RAM during Pillow decode. | 3 | 4 | 12 | **HIGH** | Set `Image.MAX_IMAGE_PIXELS = 25_000_000` and enforce maximum uncompressed dimensions before pixel processing. | Phase 1 |
| **SEC-05** | **In-Memory Rate Limiting Bypass:** Sliding-window rate limiter fails when scaling to multi-worker processes or reverse proxies. | 4 | 3 | 12 | **HIGH** | Migrate rate limiting to Redis sliding window using client IP validated against trusted reverse proxy CIDRs. | Phase 1 / 5 |
| **SEC-06** | **Cross-Origin Resource Sharing (CORS) Lockout:** Hardcoded localhost origins block field command tablets on local emergency networks. | 4 | 3 | 12 | **HIGH** | Configure dynamic CORS origin allowlist driven by environment variables (`CRISIS_ALLOWED_ORIGINS`). | Phase 1 |

---

### Category B: Data Concurrency & Architecture Risks

| ID | Risk Description | Likelihood | Impact | Score | Severity | Mitigation Strategy | Target Phase |
|:---|:---|:---:|:---:|:---:|:---:|:---|:---:|
| **DAT-01** | **SQLite Database Locking Under Peak Emergency Traffic:** Concurrent write transactions during major disaster report surges trigger `sqlite3.OperationalError: database is locked`. | 5 | 4 | 20 | **CRITICAL** | Enable SQLite Write-Ahead Logging (WAL) and `busy_timeout=10000` immediately; migrate to PostgreSQL in Phase 2. | Phase 2 |
| **DAT-02** | **WebSocket Message Drop Across Worker Replicas:** `ConnectionManager` stores connections in local process memory; events generated on Worker 1 do not reach responders on Worker 2. | 4 | 4 | 16 | **HIGH** | Implement Redis PUB/SUB adapter for `ConnectionManager` to broadcast events across all process instances. | Phase 5 |
| **DAT-03** | **Uncontrolled Schema Evolution:** Manual `ALTER TABLE` checks in `init_db()` are prone to migration race conditions and partial schema states. | 3 | 3 | 9 | **MEDIUM** | Implement Alembic versioned migrations with rollback tests. | Phase 2 |
| **DAT-04** | **Data Loss Due to Single File Failure:** Corruption of `crisismind.db` without automated hot backups causes total historical incident loss. | 2 | 5 | 10 | **HIGH** | Implement automated hourly hot snapshots (`VACUUM INTO`) replicated to offsite secure object storage. | Phase 2 |

---

### Category C: Data Fidelity & Algorithmic Liability Risks

| ID | Risk Description | Likelihood | Impact | Score | Severity | Mitigation Strategy | Target Phase |
|:---|:---|:---:|:---:|:---:|:---:|:---|:---:|
| **ALG-01** | **False Sense of Precision from Synthetic Models:** Emergency responders mistake synthetic digital twin water levels and vehicle routes for certified field conditions. | 4 | 5 | 20 | **CRITICAL** | Prominently display persistent UI banners: *"SIMULATED DECISION-SUPPORT ONLY — NOT A VERIFIED FIELD DISPATCH"*. Require human officer confirmation. | Ongoing |
| **ALG-02** | **Optical Water Segmentation False Positives / Negatives:** RGB pixel thresholding misclassifies deep shadow, black asphalt, or cloudy skies as floodwater, or misses muddy floodwaters. | 4 | 4 | 16 | **HIGH** | Enforce optical vision as experimental proxy; transition to Sentinel-1 SAR radar and Sentinel-2 multispectral NDWI. | Phase 4 |
| **ALG-03** | **Heuristic Triage Misclassification:** Rule-based keyword matching misses colloquially phrased or dialectal distress messages, under-prioritizing critical victims. | 3 | 4 | 12 | **HIGH** | Implement dual-path parsing: rule engine + fine-tuned multilingual transformer (`IndicBERT`), backed by 100% human dispatcher triage oversight. | Phase 4 |
| **ALG-04** | **Static Weather Mocks During Storm Disconnection:** Silent fallback to static mock weather (29°C, 42mm rain) misinforms responders when live weather API drops. | 4 | 3 | 12 | **HIGH** | Add clear visual telemetry indicator showing data provenance: *"LIVE SENSOR FEED"* vs. *"CACHED FORECAST"* vs. *"OFFLINE FALLBACK"*. | Phase 3 |

---

### Category D: Operational & Legal / Regulatory Risks

| ID | Risk Description | Likelihood | Impact | Score | Severity | Mitigation Strategy | Target Phase |
|:---|:---|:---:|:---:|:---:|:---:|:---|:---:|
| **OPS-01** | **Life-Safety Legal Liability:** Software error leads to delayed dispatch or misallocated rescue resources in life-threatening incident. | 2 | 5 | 10 | **HIGH** | Formulate clear Terms of Use, statutory disclaimers, and human-in-the-loop operational protocols. CrisisMind is strictly an advisory DSS. | Phase 1 / 5 |
| **OPS-02** | **Offline Sync Duplication & Ordering Anomaly:** Citizen reconnects with multiple queued reports; race condition creates duplicate or out-of-order incidents. | 3 | 3 | 9 | **MEDIUM** | Use unique client-generated UUID idempotency keys with server-side unique constraints (`idx_incidents_idempotency`). | Phase 1 |
| **OPS-03** | **Victim Location Privacy Breach:** Leaking exact GPS residential coordinates of vulnerable victims in public incident feeds. | 3 | 4 | 12 | **HIGH** | Strictly enforce `apply_incident_privacy()` (~1.1km fuzzing) on all public feeds; grant exact GPS only to verified responders. | Phase 1 |
| **OPS-04** | **Browser SpeechRecognition Incompatibility:** Voice reporting fails on non-Chromium or unsupported mobile browsers during field reporting. | 4 | 2 | 8 | **MEDIUM** | Graceful fallback to text input; provide clear browser compatibility warnings; plan server-side Whisper transcription in Phase 4. | Phase 4 |

---

## 3. Governance & Incident Escalation Protocol

1. **Vulnerability Disclosure:** Any critical security flaw (e.g. SEC-01, SEC-02) must be triaged within 24 hours and patched via hotfix branch.
2. **Model Audit Logging:** Every automated resource optimization and risk prediction allocation must log its input parameters and computed factors to immutable review tables for post-incident inquiry.
3. **Dispatcher Authority:** The software shall never dispatch physical resources autonomously; it shall only present recommendations with a mandatory *"Confirm & Dispatch"* action by a designated Incident Commander.
