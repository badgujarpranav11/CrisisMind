# CrisisMind 3.0: Detailed Technical Architecture & Systems Engineering

**Document Type:** Technical Architecture Specification  
**Project:** CrisisMind 3.0 — AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Repository:** `C:\Users\prana\CrisisMind`  
**Branch:** `feature/crisismind-v2`  
**HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Date:** November 2026  
**Engineering Team:** Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke  

---

## 1. System Topology & Architectural Principles

CrisisMind 3.0 is structured as a decoupled, micro-modular web application designed for high availability, deterministic explainability, and multi-layered cyber defense.

```mermaid
graph TB
    subgraph ClientTier["Client Tier (Browser & PWA)"]
        UI_Citizen["Citizen Portal & Audio Ingest"]
        UI_Command["Command & Control Center"]
        UI_Sim["Digital Twin Simulation Lab"]
        UI_IDB[("IndexedDB Offline Queue")]
        UI_Citizen <--> UI_IDB
    end

    subgraph PerimeterTier["Perimeter & Proxy Tier"]
        Nginx["Nginx Reverse Proxy & Static Host"]
        CSP["Content Security Policy (SEC-02)"]
        Nginx --- CSP
    end

    subgraph SecurityMiddleware["FastAPI Security & Gateway Middleware"]
        MW_RateLimit["Persistent Sliding Rate Limiter (SEC-06)"]
        MW_CSRF["HMAC-SHA256 Signed CSRF Guard (SEC-01)"]
        MW_Origin["WebSocket Origin Hardening (SEC-01/CSWSH)"]
        MW_Idemp["Canonical Idempotency Engine (SEC-03)"]
    end

    subgraph ServiceTier["Backend Application Services (FastAPI)"]
        Svc_Auth["Auth & Session Service"]
        Svc_Citizen["Citizen Report Service"]
        Svc_Incidents["Incident Triage Service"]
        Svc_Voice["Voice Extraction Service"]
        Svc_Sim["Digital Twin Engine"]
        Svc_WS["WebSocket Event Hub"]
    end

    subgraph InferenceTier["Dual-Mode AI & Prioritization Layer"]
        Classifier_Rules["Deterministic Rule Classifier"]
        Classifier_ML["Local Scikit-Learn Pipeline"]
        LLM_Gemini["Google Gemini 2.5 Flash Fallback"]
        Engine_CPS["Crisis Priority Score Calculator"]
    end

    subgraph StorageTier["Persistence Tier (SQLite WAL Mode)"]
        DB_Incidents[("incidents")]
        DB_Users[("users")]
        DB_Revoked[("revoked_tokens (SEC-05)")]
        DB_RateEvents[("rate_limit_events (SEC-06)")]
        DB_Idemp[("idempotency_records (SEC-03)")]
    end

    ClientTier -->|HTTPS / WSS| PerimeterTier
    PerimeterTier --> SecurityMiddleware
    SecurityMiddleware --> ServiceTier
    ServiceTier --> InferenceTier
    ServiceTier --> StorageTier
    InferenceTier --> DB_Incidents
```

---

## 2. Component Decomposition

### 2.1 Frontend Client Tier (React 19, Vite, PWA)
- **Framework:** React 19 with functional hooks and React Router v6.
- **Build Tool:** Vite (ESBuild / Rollup pipeline, sub-2s production bundle generation).
- **Styling Architecture:** Responsive CSS with high-contrast `:focus-visible` accessibility rings, semantic color-coded severity tokens, and isolated module styles.
- **Geospatial Visualization:** Leaflet and React-Leaflet with custom SVG markers, threat radius overlays, and marker clustering.
- **Audio Capture:** HTML5 MediaStream Recording API capturing raw Opus audio blobs.

### 2.2 Perimeter & Proxy Tier (Nginx)
- **SSL/TLS Termination:** Forwarding secure HTTPS/WSS connections to internal services.
- **Header Injection:** Enforces strict HTTP security headers:
  - `Content-Security-Policy`: Disallows `unsafe-inline` scripts and restricts frame ancestors.
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains`

### 2.3 Backend Service Layer (FastAPI / Python 3.11)
- **Asynchronous Engine:** Uvicorn ASGI runner running on Python 3.11 asyncio event loop.
- **Input Validation:** Pydantic v2 schemas enforcing strict typing, bounds checking, and input sanitization across all JSON payloads.
- **Dependency Injection:** Modular FastAPI dependencies for database sessions, authenticated user context, role extraction, and CSRF token verification.

---

## 3. Database Schema & Persistence Engineering

The backend utilizes SQLite configured in Write-Ahead Logging (`WAL`) mode with synchronous level `NORMAL`, maximizing concurrent read performance while guaranteeing ACID durability.

```mermaid
erDiagram
    users ||--o{ incidents : "manages"
    users ||--o{ revoked_tokens : "owns"
    incidents ||--o{ incident_logs : "records"

    users {
        int id PK
        string username UK
        string hashed_password
        string role
        datetime created_at
    }

    incidents {
        int id PK
        string title
        string description
        string disaster_type
        float latitude
        float longitude
        int casualties
        int cps_score
        string urgency
        string status
        string tracking_token UK
        datetime created_at
        datetime updated_at
    }

    revoked_tokens {
        int id PK
        string jti UK
        int user_id FK
        datetime revoked_at
        datetime expires_at
    }

    rate_limit_events {
        int id PK
        string client_key
        string endpoint
        float timestamp
    }

    idempotency_records {
        int id PK
        string idempotency_key UK
        string body_hash
        string response_data
        int status_code
        datetime created_at
    }
```

### Table Definitions & Indexing Strategy

1. **`incidents`**:
   - `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   - `title`: VARCHAR(255) NOT NULL
   - `description`: TEXT NOT NULL
   - `disaster_type`: VARCHAR(50) NOT NULL (Indexed)
   - `latitude`: REAL NOT NULL, `longitude`: REAL NOT NULL
   - `casualties`: INTEGER DEFAULT 0
   - `cps_score`: INTEGER NOT NULL (Indexed for descending priority sorting)
   - `urgency`: VARCHAR(20) NOT NULL (Indexed: `CRITICAL`, `HIGH`, `MEDIUM`, `LOW`)
   - `status`: VARCHAR(20) NOT NULL (Indexed: `Pending`, `Verified`, `Dispatched`, `Resolved`)
   - `tracking_token`: VARCHAR(64) UNIQUE NOT NULL (Indexed for anonymous lookup)
   - `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP

2. **`revoked_tokens` (SEC-05)**:
   - `jti`: VARCHAR(64) PRIMARY KEY
   - `user_id`: INTEGER NOT NULL
   - `revoked_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP
   - `expires_at`: TIMESTAMP NOT NULL (Indexed for automated garbage collection)

3. **`rate_limit_events` (SEC-06)**:
   - `id`: INTEGER PRIMARY KEY AUTOINCREMENT
   - `client_key`: VARCHAR(64) NOT NULL (Hashed IP address)
   - `endpoint`: VARCHAR(128) NOT NULL
   - `timestamp`: REAL NOT NULL (Epoch timestamp in seconds, Indexed for sliding range queries)

4. **`idempotency_records` (SEC-03 & SEC-07)**:
   - `idempotency_key`: VARCHAR(64) PRIMARY KEY
   - `body_hash`: VARCHAR(64) NOT NULL (SHA-256 of canonical sorted JSON body)
   - `response_data`: TEXT NOT NULL (Cached serialized JSON response)
   - `status_code`: INTEGER NOT NULL
   - `created_at`: TIMESTAMP DEFAULT CURRENT_TIMESTAMP

---

## 4. AI & Natural Language Processing Pipeline

```mermaid
flowchart TD
    RawInput[Citizen Distress Input Text / Voice] --> LangDetect{Language Detection}
    LangDetect --> Vernacular[Hindi / Marathi / Mixed]
    LangDetect --> English[Standard English]

    Vernacular --> VoiceParser[Voice Processing / Translation Node]
    English --> DirectParser[Direct Text Parsing Node]

    VoiceParser --> LocalRegex{Tier 1: High-Confidence Regex Pattern Match?}
    DirectParser --> LocalRegex

    LocalRegex -- Match Found --> TriageResult[Generate Extracted Entities]
    LocalRegex -- No Match --> LocalML{Tier 2: Scikit-Learn TF-IDF Confidence > 0.75?}

    LocalML -- Sufficient Confidence --> TriageResult
    LocalML -- Low Confidence --> GeminiTier{Tier 3: Google Gemini 2.5 Flash Available?}

    GeminiTier -- Success --> GeminiResult[Parse Structured JSON Output] --> TriageResult
    GeminiTier -- Quota/Timeout --> FallbackRule[Fallback to Heuristic Rule Match] --> TriageResult

    TriageResult --> HumanCheck[Mandatory Human Review & Confirmation UI]
    HumanCheck --> CPSCalc[Crisis Priority Score Mathematical Engine]
```

### 4.1 Triage Classification Stages
1. **Deterministic Rule Engine:** Evaluates comprehensive regex lexicons across four core disaster types:
   - *Flood:* "flood", "water level", "drowning", "paani", "pura", "nadi"
   - *Fire:* "fire", "smoke", "burning", "aag", "dhuaan", "blast", "explosion"
   - *Earthquake:* "earthquake", "building collapse", "bhookamp", "malba", "trapped"
   - *Cyclone:* "cyclone", "storm", "winds", "toofan", "vadaal", "trees uprooted"
2. **Local Classical ML (scikit-learn):** Pipeline consisting of `TfidfVectorizer(max_features=5000, ngram_range=(1,2))` followed by `LogisticRegression(C=1.0, max_iter=200)`. Runs in $<15\text{ ms}$ on standard CPU cores.
3. **Google Gemini 2.5 Flash:** Invoked with strict temperature ($T=0.1$) and structured system instructions enforcing exact JSON schema output (configured model: `gemini-2.5-flash`):
   ```json
   {
     "disaster_type": "fire | flood | earthquake | cyclone | medical | other",
     "location": "extracted landmark or address",
     "casualties": 0,
     "urgency": "critical | high | medium | low",
     "confidence": 0.95
   }
   ```

---

## 5. Crisis Priority Score (CPS) Mathematical Engine

The CPS algorithm guarantees deterministic, mathematically bounded prioritization $\text{CPS} \in [0, 100]$:

$$\text{CPS} = \min\left(100, \max\left(0, B_{\text{type}} + \min(40, w_c \cdot C) + w_v \cdot V + S_{\text{hazard}} - P_{\text{staleness}}\right)\right)$$

### Formal Weight Matrix
| Component | Metric | Score Contribution |
| :--- | :--- | :--- |
| **$B_{\text{type}}$ (Base Type)** | Fire / Structural Collapse<br/>Flood / Tsunami<br/>Earthquake<br/>Cyclone / Severe Storm<br/>Medical / General Emergency | $+40\text{ pts}$<br/>$+35\text{ pts}$<br/>$+35\text{ pts}$<br/>$+30\text{ pts}$<br/>$+25\text{ pts}$ |
| **$w_c \cdot C$ (Casualties)** | $8\text{ points per reported injured/trapped victim}$ | Up to $+40\text{ pts}$ (cap at 5) |
| **$w_v \cdot V$ (Vulnerability)** | Vulnerable groups present (infants, elderly, patients) | $+15\text{ pts}$ |
| **$S_{\text{hazard}}$ (Secondary)** | Active secondary hazards (gas leak, live wires, bridge collapse) | $+10\text{ pts}$ |
| **$P_{\text{staleness}}$ (Decay)** | Elapsed time without re-corroboration ($>6\text{ hours}$) | $-2\text{ pts / hour}$ |

---

## 6. Real-Time Telemetry & WebSocket Architecture

```mermaid
sequenceDiagram
    autonumber
    actor Dashboard as Commander Dashboard (Browser)
    participant Nginx as Nginx Proxy
    participant WS as FastAPI WebSocket Router (/ws/alerts)
    participant Mgr as ConnectionManager
    participant DB as SQLite Database

    Dashboard->>Nginx: Upgrade: websocket (Cookie + Origin Header)
    Nginx->>WS: Forward Handshake Request
    Note over WS: SEC-01 Hardening: Inspect Origin Header
    WS->>WS: Verify Origin matches allowed hosts
    alt Untrusted or Missing Origin
        WS-->>Dashboard: Close Code 1008 (Policy Violation)
    else Trusted Origin
        WS->>Mgr: Register Client Session
        WS-->>Dashboard: Accept Handshake (Connection Established)
    end

    loop Heartbeat Interval (30s)
        Dashboard->>WS: Send Ping
        WS-->>Dashboard: Return Pong
    end

    Note over DB,Mgr: New Incident Submitted & Saved
    DB->>Mgr: Trigger Incident Broadcast Event
    Mgr->>Dashboard: Push Broadcast JSON { event: "new_incident", incident: {...} }
    Dashboard->>Dashboard: Re-render Incident Map & Prioritized Queue
```

---

## 7. Cybersecurity Architecture & Defense-in-Depth

```mermaid
graph TD
    subgraph ClientProtection["Client Security Context"]
        HttpOnlyCookie["HttpOnly / Secure / SameSite=Lax Cookie"]
        CSRFHeader["X-CSRF-Token Header"]
    end

    subgraph TransportProtection["Transport & Origin Security"]
        TLS["TLS 1.3 Transport Encryption"]
        CSWSH["WebSocket Origin Strict Whitelist Check"]
    end

    subgraph ServerDefense["Application Defense Controls"]
        JWTSig["HMAC-SHA256 Token Signature Verification"]
        RevokeCheck["SQLite Persistent Revocation Check (SEC-05)"]
        CSRFHMAC["HMAC-SHA256 Signed CSRF Token Verification (SEC-01)"]
        SlidingRate["Persistent Sliding-Window Rate Limiter (SEC-06)"]
        RBAC["Role-Based Access Control Gate (SEC-04)"]
        Idemp["Canonical Body Hash Conflict Detector (SEC-03)"]
    end

    HttpOnlyCookie --> JWTSig
    JWTSig --> RevokeCheck
    CSRFHeader --> CSRFHMAC
    CSWSH --> ServerDefense
    RevokeCheck --> RBAC
    CSRFHMAC --> RBAC
    SlidingRate --> RBAC
    RBAC --> Idemp
```

### Detailed Security Controls Matrix
- **SEC-01 (Session & CSRF):** Eliminates browser local storage of authentication tokens. Session JWT is stored strictly in an `HttpOnly`, `SameSite=Lax`, `Secure` cookie. Mutation endpoints require an `X-CSRF-Token` header containing a valid `HMAC-SHA256(secret, session_id)` signature.
- **SEC-02 (Content Security Policy):** Strict CSP headers prevent cross-site scripting and unauthorized iframe embedding.
- **SEC-03 (Idempotency Hashing):** Eliminates duplicate disaster dispatches caused by client retries or network replays. Enforces SHA-256 canonical body hashing: if an identical key is sent with modified incident parameters, an HTTP 409 Conflict is returned.
- **SEC-04 (Role-Based Access Control):** Granular authorization barriers:
  - *Public:* Citizen report submission, tracking token status lookup.
  - *Responder:* Incident queue viewing, field triage notes.
  - *Dispatcher:* Incident status mutation, unit assignment.
  - *Admin:* User management, system configuration, Digital Twin simulation execution.
- **SEC-05 (Persistent Token Revocation):** When a user logs out, the JWT `jti` is inserted into `revoked_tokens`. All incoming requests query this table, preventing re-use of validly signed tokens even across server process restarts.
- **SEC-06 (Sliding-Window Rate Limiting):** Replaces volatile in-memory counters with a durable `rate_limit_events` table in SQLite, enforcing microsecond-accurate sliding-window limits per IP hash across application restarts.
- **SEC-07 (Offline Queue De-duplication):** Client-side IndexedDB indexes enforce unique `idempotency_key` constraints, preventing double-buffering of offline reports.

---

## 8. Offline Synchronization Engine (PWA & IndexedDB)

```mermaid
stateDiagram-v2
    [*] --> OnlineState: App Initialized

    OnlineState --> SubmittingDirectly: Citizen Submits Incident
    SubmittingDirectly --> OnlineState: HTTP 201 Created

    OnlineState --> OfflineState: Network Disconnect Detected
    OfflineState --> QueuingLocally: Citizen Submits Incident
    QueuingLocally --> StoredInIndexedDB: Generate UUIDv4 & Save Record
    StoredInIndexedDB --> OfflineState: Display Offline Confirmation

    OfflineState --> SyncingBackground: Network Reconnect Detected ('online' event)
    SyncingBackground --> ReplayRequests: Dequeue Pending Items in FIFO Order
    ReplayRequests --> ServerValidated: POST with Idempotency-Key
    ServerValidated --> SyncingBackground: Success (201) or Already Cached (409)
    SyncingBackground --> OnlineState: All Pending Items Synced
```

---

## 10. Mandatory Technical Limitations & Modeling Boundaries

CrisisMind 3.0 explicitly preserves the following architectural assumptions and operational constraints:
1. **Explainable Prototype Scoring:** The Crisis Priority Score (CPS) is an explainable prototype scoring scale, not a calibrated emergency prediction.
2. **Synthetic Data Grounding:** All machine learning metrics are based on synthetic data, not real-world validation.
3. **Prototype Image Analysis:** Image analysis is a prototype heuristic, not validated computer vision.
4. **Simplified Digital Twin Physics:** The Digital Twin is a simplified 10x10 cellular-automata simulation, not validated hydrodynamics.
5. **Simulated Resource Optimization:** Resource optimization is simulated and uses straight-line distance heuristics, not real dispatch or verified road routing.
6. **Contextual Weather Telemetry:** Weather data is contextual, not an official emergency warning.
7. **Best-Effort Offline Sync:** Offline synchronization is best-effort.
8. **Speech Privacy & Processing:** Browser/OS speech services may process voice externally; the backend does not intentionally store raw microphone audio.
9. **Academic Decision-Support Prototype:** The system is an academic decision-support prototype, not a certified life-safety or emergency-dispatch system.

---

## 11. Conclusion


The technical architecture of CrisisMind 3.0 successfully balances high-performance emergency decision-support with rigorous zero-trust security engineering. By coupling deterministic AI explainability with durable offline-first data pipelines and hardened protocol protections, CrisisMind 3.0 delivers a robust, demonstrably reliable foundation for academic demonstration and research convention review.
