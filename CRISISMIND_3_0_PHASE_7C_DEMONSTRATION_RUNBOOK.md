# CrisisMind 3.0 — Phase 7C: Safe Demonstration Runbook & Presentation Guide

**Project:** CrisisMind 3.0 — AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Target Environment:** Academic Research Prototype (Avishkar Evaluation)  
**Repository Directory:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  
**Git Commit / HEAD:** `b771eb0f2c03fc0781502dfcfd7ec9278410418f`  
**Audit & Protocol Date:** 2026-11-24  
**Classification:** Academic Demonstration Protocol (Zero Real-World Emergency Contact)  
**Demonstration Status:** **READY FOR EVALUATION**

---

## 1. Environment Requirements & Startup Instructions

The CrisisMind 3.0 platform is designed to run locally on a single workstation or laptop for evaluation.

### 1.1 Hardware & Software Prerequisites
- **Operating System:** Windows 10/11, macOS, or Linux.
- **Python Runtime:** Python 3.10 to 3.14 (Python 3.14.7 verified).
- **Node.js Runtime:** Node.js 18.x or 20.x+ with npm.
- **Web Browser:** Google Chrome or Microsoft Edge (recommended for Web Speech API speech-to-text features).
- **Network Access:** Localhost only (`127.0.0.1` / `localhost`). Internet connection is **optional** (local deterministic fallbacks handle AI triage and weather if offline).

### 1.2 Local Service Ports
- **Backend API:** `http://localhost:8000` (FastAPI / Uvicorn).
- **Frontend Development Server:** `http://localhost:5173` (Vite) or `http://localhost:8080` (Nginx container).
- **Health Check Probe:** `http://localhost:8000/health` (returns `{"status": "healthy"}`).

### 1.3 Step-by-Step Server Launch

> [!IMPORTANT]
> **Database Isolation Principle:**
> To keep the verified production database (`backend/crisismind.db`) completely pristine during live demonstrations, set `CRISIS_DB_PATH` to a dedicated demonstration database before starting the backend.

#### Terminal 1 — Backend Launch (PowerShell)
```powershell
cd C:\Users\prana\CrisisMind\backend

# 1. Direct database writes to an isolated demonstration copy
$env:CRISIS_DB_PATH = "C:\Users\prana\CrisisMind\backend\crisismind_demo.db"

# 2. Set development environment
$env:CRISIS_ENV = "development"
$env:CRISIS_SECRET_KEY = "crisismind-emergency-secret-key-2026"
$env:CRISIS_ALLOWED_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8080"

# 3. Launch FastAPI with Uvicorn
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

*Expected Terminal 1 Output:*
```
INFO:     Started server process [pid]
INFO:     Waiting for application startup.
INFO:     crisismind.database: Initializing database tables...
INFO:     Application startup complete.
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
```

#### Terminal 2 — Frontend Launch (PowerShell)
```powershell
cd C:\Users\prana\CrisisMind\frontend

# Launch Vite development server
npm.cmd run dev
```

*Expected Terminal 2 Output:*
```
  VITE v8.2.1  ready in 320 ms

  ➜  Local:   http://localhost:5173/
  ➜  Network: use --host to expose
```

---

## 2. Configuration Checklist

| Environment Variable | Recommended Demo Value | Description |
| :--- | :--- | :--- |
| `CRISIS_DB_PATH` | `backend/crisismind_demo.db` | Redirects all writes to an isolated demo database, preserving `crisismind.db`. |
| `CRISIS_ENV` | `development` | Enables local development mode (disables production strict HTTPS cookie requirements). |
| `CRISIS_SECRET_KEY` | `crisismind-emergency-secret-key-2026` | 256-bit symmetric key for HMAC-SHA256 CSRF and JWT signing. |
| `CRISIS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed CORS and WebSocket handshake origins. |
| `GEMINI_API_KEY` | *(Optional)* | Google Gemini API key. If unset, deterministic local NLP pipeline operates automatically. |
| `WEATHER_API_ENABLED` | `true` | Enables Open-Meteo REST calls. Falls back to synthetic weather profile if offline. |

---

## 3. Safe Synthetic Demonstration Dataset

All scenarios use **100% fictional locations, synthetic names, and simulated emergencies**.

> [!CAUTION]
> **Safety Rule:** Never use real civilian names, actual private phone numbers, or active ongoing disaster locations during any demonstration.

### Dataset Scenario Cards

#### Scenario 1: Severe Urban Flooding with Trapped Residents
- **Disaster Category:** `Flood`
- **Synthetic Location:** `Sector 18 Riverside Market, Synthetic City`
- **Coordinates:** `18.5204, 73.8567` (Pune metropolitan benchmark grid)
- **Fictional Description:**  
  `"Rapidly rising floodwater has submerged the ground floor of the commercial market. Approximately 12 residents and shopkeepers are trapped on the rooftop, including 2 elderly persons and a young child. Main access road completely submerged."`
- **Key Entities Extracted:**
  - Disaster: `Flood`
  - Severity: `High` | Urgency: `High`
  - People at Risk: `12` (with vulnerable groups: elderly, children)
  - Road Status: `Blocked / Submerged`
- **Expected Priority Score:** **~71 / 100** (High Priority Tier)
- **Recommended Resources:** `Rescue Boat`, `Rescue Team`, `Ambulance`

#### Scenario 2: Secondary Infrastructure & Fire Hazard
- **Disaster Category:** `Fire`
- **Synthetic Location:** `Industrial Zone Substation Plot 4B, Synthetic City`
- **Fictional Description:**  
  `"Active electrical transformer fire following heavy storm. Dense smoke spreading toward adjacent warehouse. 4 maintenance technicians evacuated to perimeter, exit road partially restricted."`
- **Key Entities Extracted:**
  - Disaster: `Fire`
  - Severity: `Moderate` | Urgency: `High` | People at Risk: `4`
- **Expected Priority Score:** **~48 / 100** (Moderate Priority Tier)

#### Scenario 3: Multilingual Voice Triage — Hindi (`hi-IN`)
- **Spoken Transcript:**  
  `"सिविल अस्पताल के पास 5 लोग बाढ़ के पानी में फंसे हुए हैं, तुरंत नाव और बचाव दल की आवश्यकता है"`
- **English Translation:**  
  *(Near civil hospital 5 people are trapped in floodwater, boat and rescue team needed immediately)*
- **Extracted Intelligence:**
  - Disaster: `Flood`
  - People at Risk: `5` (parsed from Hindi numeral `'5'` / `'पांच'`)
  - Location: `सिविल अस्पताल` *(Civil Hospital)*
  - Recommended Resources: `नाव` *(Boat)*, `बचाव दल` *(Rescue Team)*

#### Scenario 4: Multilingual Voice Triage — Marathi (`mr-IN`)
- **Spoken Transcript:**  
  `"शाळेच्या इमारतीमध्ये दहा लोक अडकले आहेत, पाण्याची पातळी वाढत आहे"`
- **English Translation:**  
  *(Ten people are trapped in the school building, water level is rising)*
- **Extracted Intelligence:**
  - Disaster: `Flood`
  - People at Risk: `10` (parsed from Marathi numeral `'दहा'`)
  - Hazard: `Rising water`

#### Scenario 5: Synthetic Image Upload
- **File Type:** Valid synthetic JPEG (e.g. `100x100` pixel red/blue test image, < 500 KB).
- **Validation:** Confirms MIME type (`image/jpeg`), validates byte header via Pillow, and enforces decompression bomb protection (< 25M pixels).
- **Prototype Vision Result:** Detects high water turbidity / flood silt chromatic distribution.

---

## 4. Complete 15-Step Demonstration Runbook

Follow this sequential script during live academic and jury presentations.

| Step | UI / Endpoint | User Action | Expected Screen / API Output | Evaluator Explanation Points | What Must NOT Be Claimed |
| :-: | :--- | :--- | :--- | :--- | :--- |
| **1** | Landing Page (`/`) | Navigate to `http://localhost:5173/` | Clean homepage with 5-tab header, emergency disclaimer, hero metrics. | Present CrisisMind as an AI decision-support platform designed to bridge citizens and emergency commanders. | Do NOT claim this is a live government portal or certified dispatch network. |
| **2** | Landing Page (`/`) | Scroll down to capability showcase and disclaimer banner | Disclaimer reads: *Immediate Life Threat? Call 112 / 911 directly.* | Explain that the system is an **academic research prototype** created for decision support and triage acceleration. | Do NOT claim 911/112 telecommunication integration. |
| **3** | Citizen Portal (`/report`) | Click **"Report Emergency"** in navbar or hero CTA | Citizen portal opens with hotline alert, network resilience bar (`ONLINE`), and 3 tabs (`Report`, `Queue`, `Track`). | Highlight that citizen intake works in low-bandwidth environments with local caching. | Do NOT claim GPS telemetry is broadcasting to active emergency vehicles. |
| **4** | Citizen Portal (`/report`) | Select `Flood`. Enter Location: `Sector 18 Riverside Market`. Enter Description: (Scenario 1). Click **"Submit Emergency Report"**. | AI Analysis Card renders instantly with priority breakdown; unique Tracking ID (e.g. `CM-A8F290B1`) is issued. | Show how the deterministic NLP engine extracts casualties (`12`), urgency (`High`), and disaster category without human intervention. | Do NOT claim that real municipal teams have been notified. |
| **5** | AI Analysis Card | Inspect the 5-factor score breakdown | Calibrated Priority Score **~71 / 100** (High Priority). Factor breakdown details points for trapped casualties and vulnerable groups. | Explain the **explainable formula** (Severity: 23, Casualties: 18, Urgency: 14, Vulnerable: 15, Hazards: 1). Triage decisions are transparent, not a black box. | Do NOT claim 100% predictive certainty in real-world chaotic disaster environments. |
| **6** | Citizen Voice (`/report`) | Switch to **Voice Assist Mode**. Select language: `Hindi`. Speak or paste Scenario 3 transcript. | Transcript appears in speech input area; clicking "Extract Intelligence" queries backend. | Demonstrate multilingual entity extraction tailored for Indian disaster response (Hindi, Marathi, English). | Do NOT claim speech recognition functions offline on browsers lacking native Web Speech API. |
| **7** | Voice Review Panel | Inspect the **Voice Review Panel** | Extracted facts (`Flood`, `5 people`, `सिविल अस्पताल`) displayed with confirmation checkboxes. | **Crucial Human-in-the-Loop Safeguard:** Show that no database write occurs until the citizen or responder verifies the transcript. | Do NOT claim autonomous AI report submission without human validation. |
| **8** | Image Upload (`/report`) | Upload synthetic test JPEG (`test.jpg`) | Image preview renders. Pillow validates MIME type and dimensions. | Explain multi-modal intake: validates image integrity, rejects files >10MB, and prevents decompression bomb attacks. | Do NOT claim deep-learning convolutional neural network (CNN) object detection in this prototype. |
| **9** | Citizen Tracking (`/report`) | Switch to **"Track My Report"** tab. Enter tracking token from Step 4 (`CM-A8F290B1`). Click Track. | Public tracking card renders with operational status: `Reported`. Coordinates and private details are fuzzed/masked. | Explain citizen transparency with **privacy safeguards**: victims can track response progress without exposing exact home addresses to the public. | Do NOT claim real-time vehicle GPS telemetry is streaming to the citizen. |
| **10** | Login Page (`/login`) | Navigate to `/login`. Enter demo responder credentials (`responder@crisismind.org` / `[DEMO_PASSWORD_REDACTED]`). | Authenticates via HttpOnly cookie and HMAC-signed CSRF token. Redirects to `/dashboard`. | Explain SEC-01 security: zero JWT credentials in `localStorage` prevents XSS token theft; CSRF tokens prevent cross-origin forgery. | Do NOT claim enterprise SSO or multi-agency federated identity in this prototype. |
| **11** | Command Center (`/dashboard`) | View Command Dashboard | Interactive Leaflet map pins Incident #1. Summary counters update. Header displays `ACADEMIC DECISION SUPPORT PROTOTYPE`. | Show how commanders view multi-disaster spatial clusters, priority rankings, and live WebSocket telemetry. | Do NOT claim map routes represent verified real-time passable roads. |
| **12** | Command Center (`/dashboard`) | Select Incident #1. In **Simulation Panel**, adjust parameters (e.g. 50 people at risk). Click **"Run Allocation Simulation"**. | Simulation card renders projected priority score (`55`) and estimated equipment dispatch (`Rescue Boats: 3`, `Ambulances: 2`). | Demonstrate **What-If Crisis Modeling**: commanders can simulate hypothetical conditions without mutating live operational records. | Do NOT present simulated allocations as real equipment dispatch orders. |
| **13** | Digital Twin (`/digital-twin`) | Navigate to `/digital-twin`. Adjust rainfall (e.g. `45 mm/h`). Click **"Run Digital Twin Diffusion"**. | Visualizes simulated flood spread contours, affected road segments, and shelter strain levels. | Explain the **Digital Twin Sandbox**: models cascading infrastructure disruption across urban zones for disaster preparedness. | Do NOT claim the Digital Twin is calibrated to real-time river basin sensor telemetry. |
| **14** | Analytics Dashboard (`/analytics`) | Navigate to `/analytics`. View priority distribution charts, response time estimates, and CSV export. | Interactive analytics show incident statistics, resource coverage metrics, and severity breakdown. | Show how post-disaster audits and operational reviews use structured database records to analyze response bottlenecks. | Do NOT claim statistics represent real municipal historical casualty counts. |
| **15** | Evaluation Summary | Return to `/` or review summary | Dashboard demonstrates integrated decision-support workflow from citizen intake to commander triage. | Conclude presentation by summarizing the academic contributions, modular architecture, and security hardening. | Reiterate prototype scope and invite questions from the jury. |

---

## 5. Safe Reset Strategy

To repeat the demonstration or reset state between evaluators without risking database corruption:

```
[Demo Session 1] --> Writes to `backend/crisismind_demo.db`
                         |
                         v (Reset Action)
[File Delete] ------> Remove `crisismind_demo.db`
                         |
                         v (Next Launch)
[Auto-Rebuild] -----> `init_db()` recreates fresh `crisismind_demo.db`
                         |
                         +---> `backend/crisismind.db` remains 100% UNTOUCHED
```

### Reset Protocol (Takes < 5 seconds)
1. Stop the backend server (`Ctrl + C` in Terminal 1).
2. Delete the demonstration database file:
   ```powershell
   Remove-Item -Path "C:\Users\prana\CrisisMind\backend\crisismind_demo.db*" -Force -ErrorAction SilentlyContinue
   ```
3. Restart the backend server (`python -m uvicorn main:app --port 8000`).
4. On startup, `init_db()` automatically recreates `crisismind_demo.db` with clean baseline tables, simulated resources (19 items), and default responder accounts.
5. In the browser, clear site cookies (`F12` $\rightarrow$ Application $\rightarrow$ Clear Cookies) or open an Incognito window.
6. The platform is instantly reset to a pristine demonstration state.

---

## 6. Failure Recovery Checklist

If any unexpected condition occurs during a live presentation, execute the corresponding safe fallback:

| Failure Mode | Root Cause / Indicator | Safe Fallback Action | Evaluator Explanation |
| :--- | :--- | :--- | :--- |
| **Backend Unavailable** | Browser shows `ERR_CONNECTION_REFUSED` on port 8000. | Check Terminal 1. Restart with `python -m uvicorn main:app --port 8000`. | State that the local ASGI server is starting up. |
| **Frontend Unavailable** | Browser shows `Unable to connect` on port 5173. | Check Terminal 2. Run `npm.cmd run dev` inside `frontend/`. | Explain that the Vite development server is initializing. |
| **Gemini API Key Missing / Quota Exceeded** | `GEMINI_API_KEY` is unset or returns HTTP 429/503. | No action required. CrisisMind automatically executes its **deterministic local NLP fallback**. | Proudly highlight this: *The system is specifically engineered to never fail when external cloud AI is unavailable.* |
| **Voice Recognition Blocked** | Browser prompts for microphone or user denies permission. | Use manual text input, or click the sample phrases (e.g. *Rising floodwater*, *People trapped on roof*). | Explain that Web Speech API requires user microphone consent on desktop browsers; show that manual text intake remains fully functional. |
| **Image Validation Rejection** | Uploading an unsupported file format or image > 10MB. | UI displays clean error alert. Upload an approved synthetic JPEG (< 10MB) or submit text-only. | Explain that the system intentionally enforces strict file-size limits and Pillow decompression-bomb DOS protections. |
| **WebSocket Disconnected** | Status indicator shows Amber `RECONNECTING` or Red `OFFLINE`. | Click the **"Reconnect Radar"** button in the dashboard topbar. | Explain that the platform gracefully degrades to REST polling when real-time WebSocket connections drop. |
| **Weather API Offline** | Open-Meteo API is unreachable or network is disconnected. | No action required. `weather_service.py` automatically injects a synthetic seasonal weather profile. | Explain that external meteorological dependencies have resilient local fallbacks. |
| **Simulation Dropdown Empty** | No incident is selected in `SimulationPanel`. | Submit at least one report in Step 4, or select Incident #1 from the dropdown list. | Explain that what-if simulations model conditions relative to an identified target incident. |

---

## 7. Evaluator Explanation Points & Presentation Disclosures

Use these structured talking points when addressing evaluators and jury members:

### 7.1 Architecture & Decision Support
- **Dual-Engine Triage:** *"CrisisMind uses a hybrid architecture. Cloud LLMs (Gemini 2.5 Flash) provide semantic enrichment when available, but a deterministic, explainable rule engine guarantees that citizen reports are classified even during complete internet blackouts."*
- **Explainable Priority Scoring:** *"The Crisis Priority Score is not an opaque probability. It is an explainable 5-factor additive formula (Severity, Casualties, Urgency, Vulnerability, and Road Accessibility) that commanders can audit and defend."*
- **Human-in-the-Loop Voice Intelligence:** *"Voice input in Hindi, Marathi, and English extracts critical facts into a review card. To prevent hallucinations from triggering false alarms, an operator or citizen must verify the facts before committing them to the database."*

### 7.2 Rigorous Boundary Disclosures
- **Academic Prototype Scope:** *"CrisisMind 3.0 is a research prototype developed for academic competition. It demonstrates software architecture, triage algorithms, and cybersecurity principles. It is NOT certified for life-safety emergency dispatch."*
- **Synthetic Data Invariant:** *"All incidents, casualties, and coordinates shown today are strictly synthetic. No real civilian data is collected, and no real rescue units are dispatched."*
- **Prototype Simulation Models:** *"The Digital Twin and Resource Optimizer demonstrate mathematical knapsack allocation and cellular spatial diffusion. They are research sandboxes, not calibrated hydraulic engineering models."*
- **Cybersecurity Hardening:** *"During Phase 6, seven major security vulnerabilities (SEC-01 through SEC-07) were remediated, including HttpOnly cookie migration, HMAC-SHA256 CSRF protection, persistent SQLite rate limiting, and Cross-Site WebSocket Hijacking mitigation."*

---

## 8. Repository & Protected-Resource Integrity Verification

Prior to concluding Phase 7C, an independent verification confirmed zero modification to protected scripts, databases, or commit baselines:

### 8.1 Protected File Hashes (SHA-256)
- `start_crisismind.bat`: `ddde914e779173018a2a8c7125285f6e654f7b85f338c6b432fa7c7ab46c9f1d` (**MATCH**)
- `start_crisismind.ps1`: `98f13d2c58cd696f8d6bc9cb1efb4d558571fda7dfcbf828d75238b0825e2148` (**MATCH**)
- `stop_crisismind.bat`: `0635905815b4f41eb0976af29786514578d1a9f072e42d40e11e9d03517a445f` (**MATCH**)
- `backend/backups/crisismind_backup_20261124_074036.db`: `18b55d50777adc1a2dac3a7d6226fefb6fff3b79756ad6ad8ab5c8280a7eef1f` (**MATCH**)

### 8.2 Database Parity & Integrity
- `PRAGMA integrity_check` -> `ok`
- `PRAGMA foreign_key_check` -> 0 violations
- **Baseline Tables:** All 15 baseline tables in `backend/crisismind.db` match the verified backup with 100% row parity (153 total baseline rows).
- **Security Tables:** `revoked_tokens` (0 rows), `rate_limit_events` (2 test rows).

### 8.3 Git Status
- Active Branch: `feature/crisismind-v2`
- Active HEAD: `b771eb0f2c03fc0781502dfcfd7ec9278410418f`
- Preserved Phase 7B frontend UI polish files without staging, committing, or resetting.

---

## 9. Final Sign-Off & Demonstration Readiness

### Phase 7C Completion Checklist
- [x] Environment requirements and startup instructions audited.
- [x] Safe synthetic demonstration dataset created (Scenarios 1–5).
- [x] Complete 15-step demonstration runbook authored with user actions, expected outputs, and evaluator talking points.
- [x] Zero real-world emergency contact invariant enforced.
- [x] Safe data reset strategy established via isolated demo database (`CRISIS_DB_PATH`).
- [x] 8-point failure recovery checklist prepared.
- [x] Academic presentation disclosures and prototype boundaries documented.
- [x] Protected startup script hashes and database parity verified 100% intact.
- [x] Phase 7B frontend enhancements preserved.

### Verdict: **READY FOR EVALUATION**

The CrisisMind 3.0 platform has a safe, repeatable, and robust demonstration protocol. The system is ready for presentation and live jury review under the documented synthetic evaluation runbook.
