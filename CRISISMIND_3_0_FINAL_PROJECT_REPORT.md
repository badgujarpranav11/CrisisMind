# CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform
## Comprehensive Academic Project Report & Engineering Documentation

**Project Title:** CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Target Evaluation:** Avishkar Research Convention / Academic Capstone Evaluation  
**Repository:** `C:\Users\prana\CrisisMind`  
**Branch:** `feature/crisismind-v2`  
**Git HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Date:** November 2026  
**Project Team:**
- **Pranav Badgujar** — System Architecture, Backend Engineering, Cybersecurity Implementation
- **Swarangi Parab** — Frontend Engineering, Multilingual Voice Ingestion, Citizen Experience
- **Sanskruti Shinde** — AI Triage Pipeline, Crisis Priority Scoring, Digital Twin Simulation
- **Vaishnavi Thamke** — Quality Assurance, Security Auditing, Test Automation, Demonstration Protocols

---

## 1. Executive Summary

During sudden catastrophic events—such as urban floods, industrial fires, earthquakes, and cyclones—traditional emergency response workflows suffer from severe operational friction. Communication channels become overwhelmed with redundant, ambiguous, and unstructured distress calls; field-level responders face critical information vacuums; and commanders must allocate scarce personnel and vehicular assets without real-time situational clarity.

**CrisisMind 3.0** is an academic research prototype engineered to bridge the critical gap between citizen distress reporting and rapid tactical emergency dispatch. By fusing multilingual citizen reporting (supporting voice audio in Hindi, Marathi, and English), deterministic natural language processing, dual-mode machine learning triage with Google Gemini fallback, a real-time Command & Control dashboard, and a physics-inspired Digital Twin casualty simulation engine, CrisisMind 3.0 delivers an end-to-end decision-support ecosystem.

Crucially, CrisisMind 3.0 addresses real-world operational challenges through offline synchronization via PWA background sync, resilient WebSocket telemetry with automated fallback, and a defense-in-depth cybersecurity posture (remediating SEC-01 through SEC-07, featuring signed HMAC-SHA256 CSRF protection, strict Cross-Site WebSocket Hijacking origin validation, and persistent token revocation). Across an extensive test suite of 469 backend tests, 80 security regressions, and complete frontend linting and build validation, CrisisMind 3.0 demonstrates robust, verifiable readiness for controlled academic demonstration with documented operational boundaries.

---

## 2. Problem Statement & Motivation

Urban disaster management in developing and densely populated regions faces severe structural bottlenecks:

1. **Multilingual and Ambient Ingestion Barriers:** Citizens in distress communicate in native vernacular dialects (e.g., Hindi, Marathi) mixed with colloquial terms under severe acoustic noise. Standard emergency dispatch centers rely on human telephone operators who cannot instantaneously transcribe, normalize, and extract structured geospatial and clinical data.
2. **Unstructured Data and Cognitive Overload:** Emergency dispatchers receive thousands of fragmented messages across WhatsApp, social media, and call centers, leading to delayed prioritization of life-threatening trapped casualties.
3. **Black-Box AI Skepticism:** While modern deep learning models can categorize text, public safety officials routinely reject opaque probability scores that cannot explain *why* an incident was escalated or which specific factors drove urgency.
4. **Network Degradation at Disaster Epicenters:** Physical disasters frequently knock out cellular base transceiver stations (BTS), rendering purely cloud-dependent reporting applications completely inoperative.
5. **Cybersecurity Vulnerabilities in Public Infrastructure:** Emergency reporting systems are prime targets for distributed Denial of Service (DoS), malicious false report injection, cross-site forgery, and unauthorized manipulation of simulation and dispatch controls.

CrisisMind 3.0 directly tackles these problems through an explainable, secure, offline-tolerant, and multilingual software architecture.

---

## 3. Review of Existing Systems & Gap Analysis

| Dimension | Legacy 911 / 112 Systems | Commercial C4I Platforms | CrisisMind 3.0 Prototype |
| :--- | :--- | :--- | :--- |
| **Ingestion Modality** | Telephonic voice; basic SMS | Dedicated proprietary radio, call CAD | Multilingual Web Voice (EN/HI/MR), Structured Citizen Web Form, Offline Queue |
| **Triage Mechanism** | Manual human dispatch operator checklist | Keyword matching or opaque enterprise ML | Hybrid Rule-Based Classifier + Local ML / Gemini Dual Fallback + Explainable CPS (0–100) |
| **Explainability** | Human judgment (variable consistency) | Black-box severity rating | Deterministic additive scoring with penalty, bonus, and factor attribution breakdown |
| **Offline Resilience** | Cellular/landline dependence | Specialized radio hardware required | Browser IndexedDB queue with automated exponential backoff and replay synchronization |
| **Simulation Capability** | Static hazard mapping | Complex proprietary GIS modeling | In-browser Digital Twin agentic simulation for resource starvation and casualty forecasting |
| **Security Architecture** | Perimeter-based corporate network | Enterprise SSO (often lacks client CSWSH hardening) | Defense-in-depth: HttpOnly cookie JWT, signed HMAC CSRF, CSWSH Origin validation, sliding rate-limits |

---

## 4. System Objectives & Research Scope

### Core Objectives
1. **Multilingual Citizen Distress Ingestion:** Provide an intuitive, responsive web portal enabling citizens to submit distress reports via text or voice in Hindi, Marathi, and English, with explicit human confirmation of transcribed metadata prior to dispatch.
2. **Explainable AI Triage & Prioritization:** Compute a deterministic, mathematically bounded Crisis Priority Score (CPS $\in [0, 100]$) based on disaster type, casualty counts, vulnerability multipliers, and contextual hazard signals.
3. **Real-Time Dispatch Coordination:** Equip incident commanders with a synchronized, high-contrast operational dashboard displaying dynamic geospatial markers, live telemetry, and instant status updates via WebSockets.
4. **Predictive Scenario Simulation:** Simulate cascading multi-hazard disaster scenarios (e.g., flash flood water ingress, structural fire spread) to forecast asset exhaustion and casualty evolution under varying response latencies.
5. **Rigorous Cybersecurity Hardening:** Implement zero-trust web security controls preventing unauthorized administrative access, token replay, request forgery, and cross-site hijacking.

### Documented Research Boundaries
- **Academic Prototype:** CrisisMind 3.0 is designed and evaluated strictly as an academic research prototype. It does not interface with actual municipal telecommunications, does not dial public emergency hotlines (e.g., 112/911), and does not dispatch live emergency vehicles.
- **Controlled Evaluation:** All geospatial coordinates, citizen distress calls, and simulation runs use synthetic data scenarios representative of urban disaster contexts.

---

## 5. Architectural Overview & Design Principles

CrisisMind 3.0 adheres to a decoupled, service-oriented client-server architecture built upon three core tenets: **Explainability**, **Resilience**, and **Defense-in-Depth**.

### Architectural Flow Diagram
```mermaid
graph TD
    subgraph ClientLayer["Frontend Client Layer (React 19 / Vite / PWA)"]
        Citizen[Citizen Reporting Portal]
        VoiceIngest[CrisisMind Voice Module]
        OfflineSync[IndexedDB Offline Sync Engine]
        CmdCenter[Command & Control Center]
        SimEngine[Digital Twin Simulation UI]
    end

    subgraph GatewayLayer["Perimeter & Security Gateway"]
        Nginx[Nginx Reverse Proxy / CSP Headers]
        SecMW[FastAPI Security Middleware]
        OriginVal[WebSocket Origin Validator]
        CSRFVal[HMAC-SHA256 CSRF Guard]
        RateLimiter[Persistent Sliding-Window Rate Limiter]
    end

    subgraph ServiceLayer["FastAPI Application Services (Python 3.11)"]
        AuthRouter["/auth (JWT / HttpOnly Cookie / SEC-05)"]
        CitizenRouter["/citizen (Incident Submission / Tracking)"]
        IncidentsRouter["/incidents (Responder Triage / Updates)"]
        VoiceRouter["/voice (Whisper / Gemini Extraction)"]
        SimRouter["/simulate (Digital Twin Engine / SEC-04)"]
        WSRouter["/ws/alerts (Real-Time Broadcast)"]
    end

    subgraph IntelligenceLayer["AI & Analytics Engine"]
        RuleEngine[Deterministic Rule Classifier]
        TFIDFModel[Local scikit-learn Logistic Model]
        GeminiClient[Google Gemini 2.5 Flash Fallback]
        CPSEngine[Crisis Priority Score Calculator]
    end

    subgraph PersistenceLayer["Storage & State (SQLite)"]
        SQLiteDB[(crisismind.db / WAL Mode)]
        RevokedTokens[revoked_tokens Table]
        RateLimitEvents[rate_limit_events Table]
    end

    Citizen --> Nginx
    VoiceIngest --> Nginx
    CmdCenter --> Nginx
    SimEngine --> Nginx
    OfflineSync -.->|Sync when online| Nginx

    Nginx --> SecMW
    SecMW --> CSRFVal
    SecMW --> RateLimiter
    Nginx --> OriginVal

    CSRFVal --> AuthRouter
    CSRFVal --> CitizenRouter
    CSRFVal --> IncidentsRouter
    CSRFVal --> VoiceRouter
    CSRFVal --> SimRouter
    OriginVal --> WSRouter

    CitizenRouter --> CPSEngine
    VoiceRouter --> IntelligenceLayer
    CPSEngine --> IntelligenceLayer
    SimRouter --> CPSEngine

    AuthRouter --> SQLiteDB
    CitizenRouter --> SQLiteDB
    IncidentsRouter --> SQLiteDB
    SimRouter --> SQLiteDB
    RateLimiter --> RateLimitEvents
    AuthRouter --> RevokedTokens
```

---

## 6. Citizen Reporting Portal & Multilingual Voice Ingestion

The citizen reporting interface (`frontend/src/pages/CitizenPortal.jsx`) provides zero-friction distress submission. It requires no prior account creation, eliminating authentication delays during acute emergencies.

### Data Flow Architecture
```mermaid
sequenceDiagram
    autonumber
    actor Citizen as Citizen / Reporter
    participant Browser as Browser Client (Audio/WebRTC)
    participant VoiceSvc as /api/voice/process-voice
    participant Gemini as Gemini / Local NLP Parser
    participant CitizenSvc as /api/citizen/report
    participant Backend as FastAPI / SQLite DB

    Citizen->>Browser: Speaks distress message (Hindi / Marathi / English)
    Browser->>VoiceSvc: POST multipart/form-data (Audio Blob + Language)
    VoiceSvc->>Gemini: Transcribe and Extract Entities
    Gemini-->>VoiceSvc: JSON { disaster_type, location, casualties, urgency }
    VoiceSvc-->>Browser: Populates Review Form with Extracted Data
    Note over Citizen,Browser: Mandatory Human Confirmation Step
    Citizen->>Browser: Verifies/Edits location & casualty count, clicks Submit
    Browser->>CitizenSvc: POST /api/citizen/report (Idempotency-Key Header)
    CitizenSvc->>Backend: Compute CPS & Store Incident
    Backend-->>Browser: HTTP 201 Created { tracking_token, incident_id }
    Browser-->>Citizen: Displays Live Status Tracker & Tracking Token
```

### Key Functional Safeguards
1. **Mandatory Human-in-the-Loop Confirmation:** Extracted voice entities populate editable form fields. The system prohibits direct, unverified submission of raw AI transcriptions, eliminating hallucinated casualty counts or misidentified locations.
2. **Anonymous Incident Tracking:** Upon submission, the API generates a cryptographically random, URL-safe tracking token (`uuid4`), granting reporters real-time tracking visibility (`/citizen/track/:token`) without exposing sensitive personal identifiers.

---

## 7. AI Triage Pipeline & Gemini Integration

The triage pipeline utilizes a tiered fallback design to balance latency, operational cost, and zero-shot contextual reasoning:

1. **Tier 1 — Deterministic Rule Classifier:** Performs regex-based exact and fuzzy keyword matching across four disaster classes (Flood, Fire, Earthquake, Cyclone). Identifies urgent keywords (e.g., "trapped", "burning", "drowning", "infant") to trigger instant severity flags in under $10\text{ ms}$.
2. **Tier 2 — Local Classical ML Pipeline:** Uses a TF-IDF vectorizer coupled with a multinomial logistic regression classifier trained on synthetic disaster reports. Executes locally on CPU with zero network dependency.
3. **Tier 3 — Google Gemini 2.5 Flash Fallback:** When complex, ungrammatical, or vernacular-mixed distress reports fail high-confidence local classification, the system invokes the Gemini 2.5 Flash API (configured: `gemini-2.5-flash`) using structured JSON schema prompts. If external API quotas or network timeouts occur, the pipeline gracefully degrades to Tier 1 without throwing uncaught exceptions.

---


### AI Triage Flow Diagram (Tiered Local ML vs. Gemini Extraction)
```mermaid
flowchart TD
    DistressText[Distress Input Text / Transcribed Voice] --> Tier1{Tier 1: High-Confidence Regex Lexicon Match?}
    Tier1 -- Match Found (<10ms) --> StructuredOutput[Structured Incident Entities]
    Tier1 -- No Direct Match --> Tier2{Tier 2: Local Scikit-Learn TF-IDF Logistic Regression?}
    
    Tier2 -- Confidence >= 0.75 --> StructuredOutput
    Tier2 -- Low Confidence (<0.75) --> Tier3{Tier 3: Google Gemini 2.5 Flash Available?}
    
    Tier3 -- Success (API 200) --> GeminiOutput[Extract JSON Entities via Gemini] --> StructuredOutput
    Tier3 -- Timeout / Quota Limit --> FallbackEngine[Fallback Heuristic Triage] --> StructuredOutput
    
    StructuredOutput --> HumanReview[Mandatory Citizen Review Screen]
    HumanReview --> CPSCalc[Deterministic Crisis Priority Score Calculation]
```

## 8. Crisis Priority Score (CPS) Methodology

To overcome black-box opacity, the Crisis Priority Score (CPS) is computed as an explainable, deterministic linear-bounded model:

$$\text{CPS} = \min\left(100, \max\left(0, B_{\text{type}} + w_c \cdot C + w_v \cdot V + S_{\text{hazard}} - P_{\text{staleness}}\right)\right)$$

### Parameter Specifications
- **Base Severity ($B_{\text{type}}$):**
  - Fire / Structural Collapse: $40\text{ points}$
  - Flash Flood / Tsunami: $35\text{ points}$
  - Earthquake: $35\text{ points}$
  - Cyclone / Severe Storm: $30\text{ points}$
  - Medical / Other: $25\text{ points}$
- **Casualty Multiplier ($w_c \cdot C$):**
  - $w_c = 8\text{ points per reported casualty}$ (capped at 5 casualties / $40\text{ points}$).
- **Vulnerability Bonus ($w_v \cdot V$):**
  - Trapped infants, elderly, or hospital patients add $+15\text{ points}$.
- **Contextual Hazard Modifiers ($S_{\text{hazard}}$):**
  - Presence of chemical/gas leaks, power grid failure, or bridge washouts adds $+10\text{ points}$.
- **Time Staleness Penalty ($P_{\text{staleness}}$):**
  - Unverified reports decay by $2\text{ points}$ per elapsed hour after 6 hours without corroborating reports.

```mermaid
graph LR
    DisasterType["Disaster Base Score<br/>(25 - 40 pts)"] --> CPS
    Casualties["Reported Casualties<br/>(8 pts/casualty, max 40)"] --> CPS
    Vulnerabilities["Vulnerable Demographics<br/>(+15 pts)"] --> CPS
    HazardModifiers["Secondary Hazards<br/>(+10 pts)"] --> CPS
    Staleness["Staleness Penalty<br/>(-2 pts/hr after 6 hrs)"] --> CPS
    CPS["Bounded Sum<br/>CPS = [0, 100]"] --> UrgencyBand

    UrgencyBand --> Critical["CRITICAL (80 - 100)"]
    UrgencyBand --> High["HIGH (60 - 79)"]
    UrgencyBand --> Medium["MEDIUM (40 - 59)"]
    UrgencyBand --> Low["LOW (0 - 39)"]
```

---

## 9. Computer Vision & Prototype Multimodal Verification

CrisisMind 3.0 incorporates an image validation and classification prototype (`backend/routers/image_analysis.py`). Citizen reports may include photographic evidence to substantiate claims.

### Verification Guardrails
- **File Integrity and MIME Validation:** Enforces magic-byte file inspection, accepting only valid `image/jpeg` and `image/png` formats up to 5 MB.
- **Visual Plausibility Scoring:** Prototype heuristics analyze image histogram variance, blur index, and simulated feature matching to flag stock photographs or out-of-context images.
- **Graceful Non-Blocking Design:** If image analysis fails or times out, the text/voice report remains fully intact; the incident is flagged for manual visual verification without discarding the distress call.

---

## 10. Command & Control Center Dashboard

The incident commander dashboard (`frontend/src/pages/CommandDashboard.jsx`) delivers real-time operational oversight:

- **Incident Queue with CPS Sorting:** Prioritizes incidents strictly by descending Crisis Priority Score, visually categorized into color-coded urgency badges (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`).
- **Interactive Geospatial Map:** Leaflet-powered situational map with marker clustering, radius rings indicating hazard spread, and status-driven marker colors.
- **Triage Action Controls:** Allows authenticated operators to update incident status (`Verified`, `Dispatched`, `Resolved`), assign response units, and trigger citizen notification webhooks.
- **Telemetry Indicators:** Displays active WebSocket connection health, offline sync queue status, and real-time backend API latency.

---

## 11. Digital Twin Simulation Engine

The Digital Twin engine (`backend/routers/simulation.py` and `frontend/src/pages/DigitalTwinLab.jsx`) enables risk-free disaster forecasting:

- **Agent-Based Ingress Model:** Models flood water elevation, cellular network blackout propagation, and fire spread across discrete geospatial grid cells.
- **Resource Starvation Forecasting:** Calculates the time-to-exhaustion ($T_{\text{exhaust}}$) for fire tenders, ambulances, and water rescue boats under varying arrival delays ($L_{\text{dispatch}}$).
- **Casualty Escalation Curves:** Simulates untreated casualty deterioration over a 6-hour projection window, demonstrating the quantitative impact of delayed intervention.

---

## 12. Offline Queue & Client-Side Synchronization

To maintain operational continuity during connectivity blackouts, the frontend implements an IndexedDB-backed offline queue (`frontend/src/services/offlineQueue.js`).

```mermaid
sequenceDiagram
    autonumber
    actor Reporter as Citizen Reporter
    participant Client as Web App (IndexedDB)
    participant Sync as Background Sync Engine
    participant Server as FastAPI Endpoint (/api/citizen/report)

    Reporter->>Client: Clicks Submit Report (Offline / Network Severed)
    Client->>Client: Generate UUIDv4 Idempotency-Key
    Client->>Client: Store Report in IndexedDB ('pending_reports')
    Client-->>Reporter: Displays "Saved Offline - Will Auto-Sync"
    Note over Client,Sync: Browser listens for 'online' event / Periodic poll
    Sync->>Sync: Detects Network Restoration
    Sync->>Server: POST /api/citizen/report (Payload + Idempotency-Key)
    Server-->>Sync: HTTP 201 Created (or 409 Conflict if already stored)
    Sync->>Client: Mark Record 'synced', Cache Tracking Token
    Sync-->>Reporter: Broadcasts UI Sync Notification
```

---

## 13. Real-Time Telemetry & WebSocket Infrastructure

Live communication between field units, the backend, and the command dashboard is mediated by FastAPI WebSockets (`backend/routers/websockets.py`).

- **Connection Management:** ConnectionManager tracks active WebSocket clients by session identifier and assigned role.
- **Heartbeat & Reconnection:** The frontend hook (`useEmergencySocket.js`) implements heartbeat ping-pong intervals (30s) and automatic exponential backoff reconnection (1s, 2s, 4s, 8s, up to 30s).
- **HTTP Fallback Polling:** If the WebSocket connection fails repeatedly (e.g., restricted institutional proxy blocking WS upgrade), the dashboard automatically switches to 10-second HTTP polling without breaking user workflows.

---

## 14. Relational Database Schema & Persistence Architecture

The backend utilizes SQLite in Write-Ahead Logging (`WAL`) mode, providing high-concurrency read operations while guaranteeing ACID-compliant transactional writes.

### Primary Database Tables
1. `incidents`: Stores core distress reports, GPS coordinates, disaster category, casualty estimates, computed CPS, and lifecycle status.
2. `users`: Stores responder and dispatcher accounts with salted bcrypt password hashes and role allocations (`admin`, `dispatcher`, `responder`).
3. `revoked_tokens`: Backs the SEC-05 persistent token revocation system, recording revoked JWT `jti` identifiers, user IDs, and expiration timestamps.
4. `rate_limit_events`: Backs the SEC-06 sliding-window rate limiter, tracking client IP hashes, endpoint paths, and microsecond-precision timestamps.
5. `idempotency_records`: Tracks incoming UUIDv4 keys and canonical request body hashes to guarantee SEC-03 replay protection.

---

## 15. Security Architecture & Threat Model

The application threat model addresses five primary attack vectors:
1. **Unauthorized Triage Manipulation:** Malicious actors attempting to escalate or dismiss real emergency calls.
2. **Denial of Service (DoS):** Scripted flooding of citizen report ingestion endpoints.
3. **Cross-Site Request Forgery (CSRF):** Forcing authenticated dispatchers to execute unauthorized resource dispatches.
4. **Cross-Site WebSocket Hijacking (CSWSH):** Malicious origin websites attempting to open authenticated WebSockets using ambient cookies.
5. **Session Hijacking & Replay:** Stolen or leaked session tokens used after administrative logout.

---

## 16. Comprehensive Audit of Controls SEC-01 Through SEC-07

```mermaid
flowchart TD
    Request([Incoming Client Request]) --> RateCheck{SEC-06: Sliding Rate Limit Exceeded?}
    RateCheck -- Yes --> HTTP429[Return HTTP 429 Too Many Requests]
    RateCheck -- No --> AuthCheck{Route Requires Authentication?}

    AuthCheck -- No --> ProcessPublic[Process Public Citizen Route]
    AuthCheck -- Yes --> CookieExtract[SEC-01: Extract Access Token from HttpOnly Cookie]

    CookieExtract --> JWTVerify{Valid JWT Signature & Not Expired?}
    JWTVerify -- No --> HTTP401[Return HTTP 401 Unauthorized]
    JWTVerify -- Yes --> RevokeCheck{SEC-05: JTI in revoked_tokens table?}
    RevokeCheck -- Yes --> HTTP401Revoked[Return HTTP 401 Token Revoked]
    RevokeCheck -- No --> CSRFGate{State-Changing Method POST/PUT/DELETE?}

    CSRFGate -- No --> RBACGate
    CSRFGate -- Yes --> CSRFVerify{SEC-01: HMAC-SHA256 Token Valid & Matches Cookie?}
    CSRFVerify -- No --> HTTP403[Return HTTP 403 CSRF Validation Failed]
    CSRFVerify -- Yes --> RBACGate{SEC-04: User Role Authorized for Endpoint?}

    RBACGate -- No --> HTTP403Forbidden[Return HTTP 403 Forbidden]
    RBACGate -- Yes --> IdempotencyGate{Has Idempotency-Key Header?}

    IdempotencyGate -- Yes --> IdempCheck{SEC-03: Key Exists with Matching Body Hash?}
    IdempCheck -- Mismatch --> HTTP409[Return HTTP 409 Payload Mismatch]
    IdempCheck -- Match --> ReturnCached[Return Cached HTTP 201 Response]
    IdempCheck -- New Key --> ExecuteHandler[Execute Endpoint Logic & Cache Result]
    IdempotencyGate -- No --> ExecuteHandler
```

### Detail of Remediated Controls
- **SEC-01 (Authentication & Signed CSRF):** Migrated from Authorization header storage to `HttpOnly`, `SameSite=Lax`, `Secure` cookies. Replaced unsigned double-submit CSRF with cryptographically signed `HMAC-SHA256(secret, session_id)` tokens.
- **SEC-02 (Content Security Policy):** Implemented strict CSP in Nginx configuration prohibiting `unsafe-inline` scripts and restricting frame ancestry.
- **SEC-03 (Idempotency Canonical Hashing):** Enforces canonical JSON payload SHA-256 hashing on all citizen report submissions. Replaying identical keys with altered payloads triggers HTTP 409 Conflict.
- **SEC-04 (Role-Based Access Control on Simulation):** Hardened the `/simulate` endpoints to require explicit `admin` or `dispatcher` roles, blocking unauthenticated or responder access.
- **SEC-05 (Persistent SQLite Token Revocation):** Replaced in-memory blacklists with a durable `revoked_tokens` table, ensuring logged-out tokens remain rejected across server restarts.
- **SEC-06 (Sliding-Window Rate Limiting):** Replaced in-memory rate limiting with a durable SQLite sliding-window log (`rate_limit_events`), preventing burst flooding.
- **SEC-07 (Offline Queue De-duplication):** Added unique constraint indexing on `idempotency_key` in the client IndexedDB and server database, eliminating duplicate submissions during intermittent connectivity.

---

## 17. Security Hardening: WebSocket Origin Validation & CSRF Protection

In Phase 6C Batch 6, two subtle security vulnerabilities were independently discovered and resolved:
1. **Cross-Site WebSocket Hijacking (CSWSH) Fix:** In `backend/routers/websockets.py`, WebSocket connection establishment now strictly inspects the incoming `Origin` header. Cookie-authenticated connections originating from untrusted domains are rejected with close code `1008 (Policy Violation)` prior to accepting the handshake.
2. **Subdomain Cookie-Tossing Mitigation:** CSRF validation verifies that the submitted `X-CSRF-Token` header matches an HMAC signature derived from the server's master secret and the authenticated user's session ID, preventing attackers on shared subdomains from tossing forged cookies.

---

## 18. Testing Methodology & Verification Results

Verification was performed through automated test suites across four testing tiers:

### Global Quality Scorecard & Verification Tiers
| Verification Category | Test Count / Target | Outcome | Testing Tier |
| :--- | :--- | :--- | :--- |
| **Backend Unit & Router Tests** | 469 test cases | **469 passed, 0 failed, 8 warnings** (32.64s) | Tier 1: Automated API Tests (Pytest) |
| **Security Regression Suite** | 80 test cases (SEC-01–07) | **80 passed, 0 failed** (6 test suites) | Tier 1: Automated API Tests (Pytest) |
| **Operational Smoke Tests** | 6 critical user flows | **6 of 6 passed** (Auth, Report, Track, WS, CPS, Sim) | Tier 1: Automated API Integration Tests |
| **Frontend Static Analysis** | 56 JS/JSX source files | **0 errors, 0 warnings** (Oxlint) | Tier 2: Static Analysis & Linting |
| **Frontend Production Build** | Vite / Rollup bundle | **Success in 1.56s, 0 bundle errors** | Tier 2: Build & Asset Compilation |
| **Node.js Client Unit Tests** | 22 test assertions | **22 of 22 checks passed** | Tier 2: Browser/Client Logic Tests |
| **Demonstration DB Isolation** | Phase 7C.1 empirical audit | **Production DB SHA-256 untouched (`b56f3ffb...`)** | Tier 3: Live Deployment Tests (Isolated Sandbox) |

### Clear Distinction Between Verification Tiers
1. **Automated API Tests:** Headless Pytest test suites (469 unit/router tests, 80 security regressions, 6/6 smoke tests) executing against mock and temporary in-memory/scratch SQLite databases, validating endpoint boundaries, HTTP error codes, and mathematical CPS calculations.
2. **Browser & Client Tests:** Oxlint static linting (56 files), production Vite compilation (1.56s), and Node.js testing (22 checks) of IndexedDB serialization and token recognition utilities, validating client logic without active server dispatch.
3. **Live Deployment Tests:** Controlled empirical deployment of FastAPI (Uvicorn) and React (Vite) running against an isolated demonstration database (`crisismind_demo_verify_7c1.db`), verifying end-to-end operation with zero mutation of baseline production records.

### 1. Backend Pytest Suite (469 Tests)
### 2. Dedicated Security Regression Suite (80 Tests)
- `test_phase6c_batch6_hardening.py`: **25 tests passed** (CSWSH origin validation, HMAC CSRF verification).
- `test_phase6c_batch5_sec01.py`: **15 tests passed** (Cookie auth, session refresh, logout).
- `test_phase6c_batch4b_sec06.py`: **15 tests passed** (Persistent sliding-window rate limiting).
- `test_phase6c_batch4a_sec05.py`: **12 tests passed** (Persistent JWT revocation across restarts).
- `test_phase6c_batch1.py`: **9 tests passed** (RBAC enforcement).
- `test_idempotency.py`: **4 tests passed** (Canonical payload hashing and 409 conflict detection).

### 3. Frontend Quality & Build Verification
- **Linter (`oxlint`):** Executed across 56 source files; **0 errors, 0 warnings**.
- **Production Build (`vite build`):** Completed successfully in **$1.56\text{ seconds}$** without bundle resolution warnings.
- **Node Unit Tests:** **22 of 22 checks passed** (Offline queue serialization, token parsing, utility functions).

### 4. Database Row Parity Audit
- Production database row counts verified: exactly **155 rows** across baseline tables, matching pre-testing benchmarks.

---

## 19. Demonstration Protocol & Runbook

To ensure a seamless, professional presentation, the team follows the Phase 7C 15-Step Protocol using an isolated demonstration database (`backend/crisismind_demo_verify_7c1.db`):

1. **Environment Setup:** Launch backend on port 8000 and frontend on port 5173 with `CRISIS_DB_PATH` directed to the isolated demo database.
2. **Landing Page Overview:** Walk through core problem metrics, platform pillars, and architecture highlights.
3. **Citizen Voice Ingestion:** Demonstrate live voice input in Hindi/Marathi ("गोदाम क्रमांक ४ ला भीषण आग लागली आहे, ३ कामगार अडकले आहेत").
4. **Human Review & Dispatch:** Showcase extracted entities, edit one field to prove human-in-the-loop validation, and submit.
5. **Real-Time Command Dispatch:** Show instant arrival of the incident on the Command Dashboard sorted at `CRITICAL` priority.
6. **Digital Twin Simulation:** Run a flood water ingress simulation to display asset exhaustion timelines.
7. **Offline Tolerance:** Disconnect network in browser DevTools, submit a report, demonstrate IndexedDB caching, restore connection, and observe automatic background synchronization.

---

## 20. Team Roles & Contributions

- **Pranav Badgujar:** Architected the FastAPI backend service layer, implemented SEC-01 through SEC-07 security controls, engineered the SQLite persistent sliding rate limiter and token revocation tables, and structured the WebSocket origin validation system.
- **Swarangi Parab:** Designed and developed the React 19 frontend interface, built the multilingual CrisisMind Voice module with audio recording and transcription parsing, implemented the Command Dashboard geospatial map, and created the responsive navbar hierarchy.
- **Sanskruti Shinde:** Developed the Crisis Priority Score (CPS) mathematical formulation, implemented the tiered AI triage engine (Regex, TF-IDF, Gemini fallback), and built the agent-based Digital Twin simulation engine.
- **Vaishnavi Thamke:** Authored the comprehensive automated Pytest and security test suites (469 backend tests, 80 security tests), designed the isolated demonstration verification framework, and executed cross-platform quality assurance.

---

## 21. Limitations & Edge Cases

### Mandatory Technical Limitations & Research Boundaries
CrisisMind 3.0 explicitly acknowledges and documents the following technical boundaries:
1. **Explainable Prototype Scoring:** The Crisis Priority Score (CPS) is an explainable prototype scoring scale designed for triage ranking, not a calibrated emergency prediction.
2. **Synthetic Data Grounding:** All machine learning metrics (e.g., F1-score, precision, recall) are evaluated exclusively on synthetic multi-disaster datasets, not real-world validation.
3. **Prototype Image Analysis:** Image analysis is a prototype heuristic analyzing basic image variance and sharp edges, not validated computer vision.
4. **Simplified Digital Twin Physics:** The Digital Twin simulation is a simplified 10x10 cellular-automata simulation, not validated hydrodynamics.
5. **Simulated Resource Optimization:** Resource optimization is simulated and uses straight-line distance heuristics, not real dispatch or verified road routing.
6. **Contextual Weather Telemetry:** Weather data is contextual, not an official emergency warning.
7. **Best-Effort Offline Sync:** Offline synchronization is best-effort using browser IndexedDB and PWA background events, subject to client device storage quotas and network recovery conditions.
8. **Speech Privacy & Processing:** Browser/OS speech services may process voice externally depending on client device configuration; the backend does not intentionally store raw microphone audio.
9. **Academic Decision-Support Prototype:** The system is an academic decision-support prototype, not a certified life-safety or emergency-dispatch system.

## 22. Ethical, Societal & Public Safety Considerations

- **No Premature Automation of Life-Safety Decisions:** CrisisMind 3.0 never automatically dismisses distress calls. Low-priority calls are queued, never dropped.
- **Privacy Preservation:** The citizen reporting flow requires no citizen biometric data, Aadhaar numbers, or user login. Tracking tokens expire automatically post-resolution.
- **Equitable Language Access:** Vernacular language support prevents non-English-speaking populations from experiencing systemic delays during urban disasters.

---

## 23. Future Work & Production Roadmap

1. **PostgreSQL Migration:** Transition from SQLite to distributed PostgreSQL with TimescaleDB for high-throughput spatial-temporal telemetry.
2. **Direct IoT Sensor Ingestion:** Integrate LoRaWAN-enabled water level and temperature sensors directly into the Digital Twin pipeline.
3. **Edge AI Model Deployment:** Quantize voice transcription and classification models to run fully on-device via WebAssembly/ONNX Runtime.
4. **Multi-Agency Mutual Aid Protocols:** Support automated resource-sharing protocols across fire, medical, police, and municipal disaster teams.

---

## 24. Conclusion

CrisisMind 3.0 proves that cutting-edge AI triage, explainable mathematical scoring, resilient offline-first engineering, and rigorous cybersecurity can be unified into an effective emergency decision-support platform. By maintaining strict operational boundaries, transparent human-in-the-loop safeguards, and comprehensive empirical validation, the project stands ready for academic capstone presentation and research convention evaluation.

---

## 25. References & Academic Citations

1. FEMA. *National Incident Management System (NIMS)*. Federal Emergency Management Agency, 2017.
2. NDMA. *National Disaster Management Plan*. National Disaster Management Authority, Government of India, 2019.
3. Vaswani, A., et al. "Attention Is All You Need." *Advances in Neural Information Processing Systems*, 2017.
4. OWASP Top 10. *API Security Top 10 Flaws & Mitigations*. Open Web Application Security Project, 2023.
5. Fielding, R., et al. "Hypertext Transfer Protocol (HTTP/1.1): Semantics and Content." *RFC 7231*, IETF, 2014.
6. Rescorla, E. "The Transport Layer Security (TLS) Protocol Version 1.3." *RFC 8446*, IETF, 2018.

---

## 26. Appendix A: Environment Setup & Configuration Runbook

```bash
# 1. Clone repository & check branch
git checkout feature/crisismind-v2

# 2. Setup isolated demo database environment
export CRISIS_DB_PATH="backend/crisismind_demo_verify_7c1.db"

# 3. Launch Backend Service
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8000

# 4. Launch Frontend Service (separate terminal)
cd frontend
npm run dev -- --host
```

---

## 27. Appendix B: Complete API Endpoint Directory

| Method | Path | Access Level | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Public | Authenticates user; issues HttpOnly cookie and CSRF token |
| `POST` | `/api/auth/logout` | Authenticated | Revokes current JWT via SEC-05 persistent table |
| `GET` | `/api/auth/me` | Authenticated | Validates session and returns user profile & role |
| `POST` | `/api/citizen/report` | Public | Submits citizen incident with idempotency protection |
| `GET` | `/api/citizen/track/{token}` | Public | Retrieves incident status via random tracking token |
| `GET` | `/api/incidents` | Responder+ | Fetches list of all incidents sorted by CPS |
| `PATCH`| `/api/incidents/{id}/status`| Dispatcher+ | Updates incident lifecycle status |
| `POST` | `/api/voice/process-voice` | Public | Transcribes voice audio and extracts structured entities |
| `POST` | `/api/simulate` | Admin/Dispatcher | Executes Digital Twin scenario simulation |
| `WS` | `/ws/alerts` | Public / Token | Real-time incident updates with CSWSH Origin validation |

---

## 28. Appendix C: Comprehensive Test Evidence Log

- **Pytest Full Suite Execution:** `pytest` returned exit code 0 (`469 passed, 8 warnings in 32.64s`).
- **Security Regressions:** All 80 security test cases across SEC-01 through SEC-07 returned green passes.
- **Static Analysis & Linting:** `npx oxlint` verified 0 errors across all JavaScript and JSX modules.
- **Frontend Production Bundle:** `npx vite build` completed in 1.56s yielding zero asset compilation failures.
- **Isolated DB Verification:** Synthetic incident submission #1 executed with zero mutation to `backend/crisismind.db`.
