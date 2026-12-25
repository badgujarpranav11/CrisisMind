# CRISISMIND 3.0 — LIVE DEMONSTRATION & EVALUATION GUIDE
## Step-by-Step Evaluator Walkthrough & Live Demonstration Script

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Target Audience:** Academic Evaluators, Avishkar Judges, Hackathon Panels  

---

> ### **DEMONSTRATOR NOTICE & DEMO DATA PROTOCOL**
> All demonstrations should be conducted using the pre-loaded synthetic datasets, sample incident records, and mock coordinates provided within the repository.
> Always emphasize to evaluators that CrisisMind 3.0 is an **educational research decision-support prototype**.
> Clearly identify simulated assignments (`is_simulation: 1`), fictional municipality models ("River City"), and synthetic ML benchmarks.

---

## 1. Pre-Demo Setup & Environment Verification

### Step 1: Launch Application
Run the one-click startup launcher in the project root:
```powershell
.\start_crisismind.ps1
```
*Wait approximately 5 seconds until both servers are active. Your browser will automatically navigate to `http://localhost:5173`.*

### Step 2: Open Developer Tools (Preparation for Offline Demo)
Press `F12` (or Right-Click $\rightarrow$ Inspect) and keep the browser Console open to observe real-time telemetry, service worker activity, and network states.

---

## 2. Step-by-Step Live Demonstration Walkthrough

```
+-----------------------------------------------------------------------------------------+
|                                10-STAGE DEMO SEQUENCE                                   |
|                                                                                         |
|  1. Landing Page & Overview   ----->  2. Citizen Reporting & Photo Upload               |
|               |                                         |                               |
|               v                                         v                               |
|  3. Offline Submission & Queue ----->  4. Reconnection & Idempotent Sync                |
|               |                                         |                               |
|               v                                         v                               |
|  5. Coordination Center Review ----->  6. Geospatial Intelligence & Weather             |
|               |                                         |                               |
|               v                                         v                               |
|  7. Machine Learning Lab      ----->  8. Digital Twin Flood Diffusion Simulation        |
|               |                                         |                               |
|               v                                         v                               |
|  9. Resource Optimization     ----->  10. Monitoring Dashboard & PII Masking            |
+-----------------------------------------------------------------------------------------+
```

---

### STAGE 1: Landing Page & Architectural Overview
- **URL:** `http://localhost:5173/`
- **What to Demonstrate:**
  - Introduce CrisisMind 3.0 as an AI-assisted multi-disaster emergency decision support system.
  - Highlight the clean navigation bar linking to Citizen Portal, Coordination Center, ML Intelligence Lab, Geospatial Lab, Digital Twin, and Monitoring Hub.
  - Point out the status pill in the header showing live server connectivity.

---

### STAGE 2: Multimodal Citizen Reporting
- **URL:** Click **"Report Emergency"** or navigate to `http://localhost:5173/report`
- **What to Demonstrate (Standard Text & Photo Submission):**
  - Fill out a sample disaster report:
    - **Disaster Type:** Select `Flood`
    - **Location:** Enter `Dharavi Low-Lying Sector, Mumbai` (or click "Use Current Location")
    - **Coordinates:** `19.0402, 72.8508`
    - **Description:** `"Heavy rainfall causing rapid waterlogging near transit bridge. Water depth reaching 4 feet. Two families trapped on rooftop, power lines submerged."`
  - **Upload Image:** Attach a sample flood image (e.g., from `frontend/src/assets/hero.png` or any test disaster photo).
  - Click **"Submit Incident Report"**.
- **What to Explain:**
  - The backend runs Pillow decompression bomb checks to reject files > 25M pixels.
  - The deterministic Emergency Analyzer scans for critical keywords (`trapped`, `water depth`, `submerged`) and queries live Open-Meteo weather for the location.
  - The system returns an immediate **Crisis Score** (e.g., `85 - Critical`) with explainability factor pills and a unique **8-Character Tracking Token** (e.g., `TRK-8F2B`).

#### Optional Feature Walkthrough: Multilingual Citizen Voice Reporting
- **1. Open Voice Widget:** Locate the voice dictation widget titled `🎙️ MULTILINGUAL VOICE INPUT` positioned directly above the incident description field.
- **2. Language Selection:** Select a recognition language tab:
  - **Marathi:** `mr-IN` (मराठी)
  - **Hindi:** `hi-IN` (हिन्दी)
  - **English (India):** `en-IN`
  *(Note for Evaluators: Speech recognition capability depends on the client browser and operating system. Google Chrome and Microsoft Edge are recommended; language support and accuracy may vary across browser vendors).*
- **3. Voice Dictation & Live Preview:** Click the microphone button and dictate a sample emergency description:
  - *Marathi Sample:* `"पुण्यात डेक्कन भागात नदीचे पाणी शिरले आहे, ३ लोक अडकले आहेत"`
  - *Hindi Sample:* `"दुकान के पास पानी भर गया है और लोग फंसे हैं"`
  - *English Sample:* `"Rapid waterlogging near transit bridge, two families trapped on rooftop."`
  - Observe the live interim speech preview and the editable recognized transcript container.
- **4. AI Structured Extraction:** Click **"✨ Extract Emergency Details (AI)"** to trigger server-side NLP entity extraction via Gemini 2.5 Flash (with deterministic regex fallback).
- **5. Review, Edit & Confirm in Voice Review Panel:**
  - The **Voice Review Panel** modal opens, displaying extracted fields: Disaster Type, Location, Urgency, People at Risk, and Trapped Count.
  - Demonstrate that the citizen retains full control: any extracted field can be reviewed and edited directly inside the modal before confirmation.
  - Click **"Confirm & Populate Report"** (or click **"✓ Use Voice Transcript in Report"** to transfer text directly).
- **6. Unified Submission Pipeline:**
  - Highlight that spoken reports are **never submitted automatically**.
  - Voice extraction merely populates the standard incident report form. Final submission occurs through the exact same `/api/analysis/submit` pipeline, ensuring identical validation, rate limiting, and database constraints across text and voice.
- **7. Speech Privacy Notice:**
  > **Privacy Notice:** Voice recognition uses your browser or operating system speech service. Depending on your browser and its configuration, speech audio may be processed by an external service. CrisisMind does not intentionally store raw microphone audio on its backend. Manual text input is always available instead.

---

### STAGE 3 & 4: Offline-First Queue & Idempotent Synchronization
*(Key technical demonstration for evaluators exploring communications resilience)*

- **Step 1: Simulate Network Severance**
  - In Chrome DevTools, open the **Network** tab.
  - Change the throttling dropdown from **"No throttling"** to **"Offline"**.
  - Notice the application header immediately updates with an amber pill: `Offline Mode (Local Storage Active)`.
- **Step 2: Submit While Completely Offline**
  - Enter a new emergency:
    - **Disaster:** `Structural Fire`
    - **Description:** `"Smoke billowing from commercial warehouse after power surge."`
    - **Location:** `Industrial Estate, Sector 4`
  - Click **"Submit Incident Report"**.
  - Point out the response: The UI does not freeze or crash! A prominent notice confirms:
    `"Network Offline: Report safely queued in local browser database with Token: TRK-OFFL-99. It will automatically synchronize when connectivity is restored."`
  - **Technical Storage Notice for Evaluators:**
    > Offline reports are buffered locally using IndexedDB on a best-effort basis. Client-generated idempotency keys help prevent duplicate submissions when synchronization is retried. Browser storage availability and persistence are not guaranteed (for example, storage can be cleared or evicted under browser storage quota pressure, user cache purges, or private browsing window closure).
- **Step 3: Re-establish Network & Observe Auto-Sync**
  - Switch the Network tab back to **"No throttling"** (Online).
  - Within 2 seconds, observe the sync engine activate:
    - The pending report is validated against the backend via `/api/v3/sync/verify-key` using its client-generated UUID idempotency key.
    - Server confirms idempotency key uniqueness and commits the incident into SQLite.
    - The server-side unique idempotency constraint (`idempotency_key UNIQUE`) prevents duplicate database insertion for the same idempotency key upon reconnection or network retries. (Note: this server-side constraint deduplicates retries for that specific device key; it does not prevent separate manual reports submitted from different devices or with newly regenerated keys).
    - The local IndexedDB queue is safely cleared upon successful server acknowledgment.

---

### STAGE 5: Human-in-the-Loop Coordination Center
- **URL:** Navigate to `http://localhost:5173/coordination`
- **Login Credentials:**
  - **Username:** `admin` (or `coordinator`)
  - **Password:** `AdminPassword123!` (or default test password)
- **What to Demonstrate:**
  - The **Review Queue** lists the recently submitted incident at the top with a `Pending Review` badge.
  - Click on the incident to open the **Coordinator Review Dossier**:
    - Displays raw citizen notes side-by-side with AI-suggested resources (Rescue Boats, Ambulance).
    - Shows live weather conditions (Precipitation, Wind, Humidity) queried at incident coordinates.
  - **Execute Coordinator Decision:**
    - Change status from `Pending Review` to `Verified`.
    - Add coordinator justification note: `"Confirmed visual flooding via ward CCTV; deploying staging squad."`
    - Click **"Confirm & Log Review"**.
  - **Simulated Asset Dispatch:**
    - Click **"Stage Resource"** $\rightarrow$ select `Rescue Boat BOAT-02`.
    - Point out the prominent banner: `[SIMULATION ONLY: NO PHYSICAL EMERGENCY UNITS WILL BE DISPATCHED]`.
    - View the **Audit Trail** below, showing an immutable log entry with coordinator username, timestamp, and action.

#### Optional Feature Walkthrough: Authenticated Read-Only Admin Voice Assistant
*(Available on both the Command Dashboard and Coordination Center)*

- **Trigger Location:** In the bottom-right corner of the Command Dashboard (`http://localhost:5173/`) or Coordination Center (`http://localhost:5173/coordination`), click the floating microphone trigger button labeled **"Voice Assistant"**.
- **Access Control:** Highlight that `POST /api/v3/voice/admin-query` strictly enforces authenticated responder/admin authorization (`require_responder_or_admin`). Anonymous access is blocked with HTTP 401.
- **Read-Only Incident & Coordination Queries:**
  - Demonstrate spoken or text queries using the language selector (Marathi `mr-IN`, Hindi `hi-IN`, or English `en-IN`):
    - *Incident Summary:* `"How many incidents are recorded?"` (Marathi: `"सिस्टममध्ये एकूण किती आपत्ती आहेत?"`)
    - *Critical Incidents:* `"What are the critical incidents needing attention?"` (Marathi: `"गंभीर आपत्ती कोणत्या आहेत?"`)
    - *Pending Reviews:* `"How many reviews are pending human sign off?"` (Marathi: `"किती पुनरावलोकने प्रलंबित आहेत?"`)
    - *Resource Status:* `"What is the status of resources?"` (Hindi: `"संसाधनों की स्थिति क्या है?"`)
    - *Analytics Summary:* `"Give me an analytics summary"`
  - Observe the structured analytical response card and optional multilingual "Read Aloud" voice playback.
- **Absolute Refusal of Mutating Commands:**
  - Test an attempted state-altering query (e.g. click the test chip or speak):
    `"Approve incident 5 and dispatch ambulance"` (or Marathi: `"आपत्ती ५ मंजूर करा आणि रुग्णवाहिका पाठवा"`).
  - Point out the standardized safety refusal:
    `"Voice commands cannot alter database records, modify reviews, or deploy simulated resources. Please execute verified actions manually in the authorized workflow."`
  - Emphasize to evaluators that human coordinators retain full responsibility for decisions; the voice assistant is programmatically restricted from altering database state, modifying reviews, or triggering simulated dispatches.
- **Speech Privacy & Ephemeral History:**
  - Explain that voice recognition relies on browser/OS services. CrisisMind does not intentionally store raw microphone audio on its backend. Browser or operating-system speech services may process audio externally, depending on their configuration. Manual text reporting remains available.
  - Conversation history is maintained exclusively in ephemeral React state (`sessionHistory`) with citizen tracking tokens and phone numbers scrubbed before rendering.

---

### STAGE 6: Geospatial Intelligence & Live Weather
- **URL:** Navigate to `http://localhost:5173/geospatial`
- **What to Demonstrate:**
  - Interactive Leaflet map displaying real-world incident markers colored by severity (Red = Critical, Orange = High, Yellow = Medium).
  - Click any marker to view distance calculations computed via the spherical Haversine algorithm.
  - Demonstrate spatial clustering: show how co-located incidents within a 5 km radius group into a unified disaster cluster.
  - Show real-time meteorological overlay powered by Open-Meteo.

---

### STAGE 7: Machine Learning Intelligence Lab
- **URL:** Navigate to `http://localhost:5173/ml-lab`
- **What to Demonstrate:**
  - Show the 10 environmental feature sliders.
  - Adjust sliders to simulate a high-risk scenario:
    - `Rainfall`: Move to `220 mm`
    - `River Level`: Move to `8.5 m`
    - `Soil Saturation`: Move to `90%`
    - `Elevation`: Lower to `25 m`
  - Click **"Run ML Risk Prediction"**.
  - Point out output:
    - **Predicted Hazard Tier:** `High Risk`
    - **Confidence:** `88.4%`
    - **Probabilities:** Low: 1.2%, Medium: 10.4%, High: 88.4%
  - Click **"Model Evaluation & Methodology"**:
    - Show evaluators the 5-fold cross-validation metrics and confusion matrix.
    - Highlight the **94.83% High-Risk Recall** score.
    - Point out the prominent disclaimer explaining that the model was trained on the synthetic hydrology benchmark.

---

### STAGE 8: Digital Twin Flood Diffusion Simulation (Cellular Automata)
- **URL:** Navigate to `http://localhost:5173/digital-twin`
- **What to Demonstrate:**
  - Clarify that the Digital Twin simulates a fictional municipality ("River City") to prevent confusion with real jurisdictions.
  - Explain that this is a **simplified 2D cellular automata simulation** operating on a virtual $10 \times 10$ topological elevation grid to demonstrate conceptual flood diffusion and scenario exploration.
  - Explicitly state that it is **not a validated hydrodynamic solver or real-world flood prediction model** (it does not solve Navier-Stokes or shallow-water partial differential equations).
  - Show the $10 \times 10$ topological elevation grid and the 8 virtual municipal zones.
  - Configure simulation parameters:
    - Set `Rainfall Intensity`: `75 mm/h`
    - Set `Drainage Failure Rate`: `50%`
  - Click **"Run Simulation"**.
  - Watch the cellular automata diffusion step through iterations, showing water pooling into low-elevation topological depressions and overflowing virtual river banks.

---

### STAGE 9: Resource Allocation Optimizer
- **URL:** Navigate to `http://localhost:5173/resource-optimizer`
- **What to Demonstrate:**
  - Shows 19 municipal emergency resources across depots.
  - Run the optimization solver: calculates shortest response routes, prioritizes highest crisis scores first, and prevents depot exhaustion.

---

### STAGE 10: Operational Monitoring & Telemetry Dashboard
- **URL:** Navigate to `http://localhost:5173/monitoring`
- **What to Demonstrate:**
  - **Latency Metrics:** Point out real-time rolling P50, P90, and P99 latency charts across REST endpoints.
  - **System Health:** Live checks on SQLite WAL database, Open-Meteo API connection, and WebSocket server.
  - **Privacy Demonstration:**
    - Type a sample log message in the Privacy Sandbox: `"Call volunteer Pranav at +91 9820123456 or email pranav@example.com for incident near 19.0760, 72.8777"`.
    - Click **"Test Redaction Engine"**.
    - Observe the redacted output: `"Call volunteer Pranav at [PHONE_REDACTED] or email [EMAIL_REDACTED] for incident near 19.08, 72.88"`.
    - Demonstrates privacy-by-design compliance.

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

