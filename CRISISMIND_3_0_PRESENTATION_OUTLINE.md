# CrisisMind 3.0: Academic Presentation Outline

**Project Title:** CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform  
**Target Event:** Avishkar Research Convention / Academic Capstone Defense  
**Format:** 12-Slide Professional Academic Deck  
**Presenter Team:** Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke  
**Duration:** 15–20 Minutes (including 5-Minute Live Demonstration)  

---

### Slide 1: Title & Team Introduction
- **Slide Title:** CrisisMind 3.0: AI-Assisted Multi-Disaster Emergency Decision-Support Platform
- **Subtitle:** An Explainable, Multilingual, and Resilient Incident Triage Ecosystem
- **Bullets:**
  - Project Team: Pranav Badgujar (Architecture & Security), Swarangi Parab (Frontend & Multilingual Ingestion), Sanskruti Shinde (AI Triage & Simulation), Vaishnavi Thamke (QA & Verification)
  - Institutional Context: Final Year Engineering Capstone / Avishkar Research Convention
  - Core Focus: Bridges citizen distress reporting with rapid tactical emergency dispatch
- **Visual:** High-resolution split screen showing a citizen submitting a multilingual distress report on mobile alongside the incident appearing instantaneously on the high-contrast Command & Control dashboard.
- **Speaker Notes:**  
  *"Good morning, esteemed evaluators and faculty. Today, our team is proud to present CrisisMind 3.0—an AI-assisted multi-disaster decision-support platform engineered to eliminate critical information bottlenecks during large-scale urban emergencies."*

---

### Slide 2: The Urban Disaster Crisis: Problem Statement
- **Slide Title:** The Problem: Information Breakdown in Urban Crises
- **Bullets:**
  - **Acoustic & Vernacular Barriers:** In developing regions, citizens report emergencies in regional languages (Hindi, Marathi) under severe acoustic stress; legacy call centers experience severe manual transcription delays.
  - **Cognitive Overload:** Dispatchers receive thousands of redundant, unstructured messages across phone lines, WhatsApp, and social media without actionable prioritization.
  - **Black-Box AI Skepticism:** Traditional deep learning models provide opaque severity scores that field commanders cannot interpret or trust.
  - **Network Vulnerability:** Disasters knock out cellular towers, rendering standard cloud-only reporting apps completely inoperable.
- **Visual:** An infographic showing communication breakdown during an urban flood: citizens calling 112 with busy signals, dispatchers overwhelmed by paper forms, and field responders operating blind.
- **Speaker Notes:**  
  *"When a disaster strikes, minutes dictate mortality. In our research, we identified that urban disaster response does not fail from a lack of goodwill, but from structural communication failure: language barriers, dispatcher cognitive overload, opaque software systems, and network collapse."*

---

### Slide 3: Proposed Solution: CrisisMind 3.0 Ecosystem
- **Slide Title:** The Solution: CrisisMind 3.0 Architecture
- **Bullets:**
  - **Multilingual Web Ingestion:** Zero-friction citizen distress reporting in Hindi, Marathi, and English with mandatory human confirmation.
  - **Explainable AI Triage:** Dual-mode classification (Local Rule/ML + Google Gemini 2.5 Flash fallback) generating a mathematically bounded Crisis Priority Score ($\text{CPS} \in [0, 100]$).
  - **Real-Time Command Dashboard:** Leaflet-powered GIS mapping, synchronized live telemetry, and instant triage controls.
  - **Digital Twin Simulation:** Predictive agent-based modeling for flood ingress, fire propagation, and resource exhaustion curves.
  - **Offline Resilience:** PWA background synchronization using IndexedDB and cryptographic idempotency protection.
- **Visual:** Architectural block diagram highlighting the flow from Citizen Tier to Security Middleware, Application Services, AI Inference Layer, and SQLite WAL Persistence.
- **Speaker Notes:**  
  *"CrisisMind 3.0 solves this holistically. We combine zero-friction vernacular reporting with explainable AI triage, real-time command visualization, offline resilience, and a defense-in-depth security perimeter."*

---

### Slide 4: Multilingual Voice Reporting & Human-in-the-Loop Triage
- **Slide Title:** Multilingual Voice Ingestion & Verification
- **Bullets:**
  - **Vernacular Speech Recognition:** Browser-based audio capture supporting regional dialects in Hindi, Marathi, and English.
  - **Automated Entity Extraction:** Extracts disaster category, location landmark, casualty count, and immediate urgency indicators.
  - **Mandatory Human-in-the-Loop:** Populates an editable review screen prior to submission; prevents AI hallucinations or acoustic errors from triggering misdirected dispatches.
  - **Anonymous Citizen Tracking:** Generates a cryptographic tracking token granting citizens live updates without requiring login or collecting PII.
- **Visual:** Side-by-side walkthrough of the Citizen Voice UI: raw audio waveform, extracted entity card (Marathi audio $\rightarrow$ structured JSON), and the editable confirmation screen.
- **Speaker Notes:**  
  *"Accessibility is our core priority. A distressed citizen speaking Marathi into their phone can report a warehouse fire in seconds. Crucially, we enforce a mandatory human-in-the-loop review step so no raw AI hallucination can ever misdirect emergency assets."*

---

### Slide 5: Explainable AI: Crisis Priority Score (CPS)
- **Slide Title:** Explainable AI & The Crisis Priority Score (CPS)
- **Bullets:**
  - **Mathematical Transparency:** Bounded formulation: $\text{CPS} = \min(100, \max(0, B_{\text{type}} + w_c \cdot C + w_v \cdot V + S_{\text{hazard}} - P_{\text{staleness}}))$.
  - **Base Severity ($B_{\text{type}}$):** Fire/Structural Collapse (40), Flood/Tsunami (35), Earthquake (35), Cyclone (30).
  - **Casualty Multiplier:** 8 points per victim (capped at 40 points).
  - **Contextual Modifiers:** Vulnerable demographics (+15 points), secondary gas/power hazards (+10 points), time decay (-2 points/hour after 6 hours).
  - **Urgency Bands:** Critical (80–100), High (60–79), Medium (40–59), Low (0–39).
- **Visual:** Additive waterfall chart illustrating how a report with 3 casualties, elderly residents, and a gas leak adds up to a CPS of 95 (CRITICAL).
- **Speaker Notes:**  
  *"Unlike commercial black-box models, CrisisMind 3.0 never presents an unexplainable number. Every point in our Crisis Priority Score is mathematically attributable to specific, observable disaster parameters."*

---

### Slide 6: Command & Control Center Dashboard
- **Slide Title:** Real-Time Command & Control Center
- **Bullets:**
  - **Dynamic Priority Queue:** Instantly sorts incoming reports by descending CPS score, placing life-threatening calls at the top.
  - **Interactive GIS Map:** Leaflet integration with cluster markers, hazard radius visualization, and live status coloring.
  - **Triage Action Controls:** Authenticated dispatchers can update incident status (`Verified`, `Dispatched`, `Resolved`) with automatic telemetry broadcasts.
  - **System Health Monitor:** Displays active WebSocket heartbeat status, offline sync queue volume, and backend API latency.
- **Visual:** Screenshot of the Command Dashboard displaying active markers in an urban region with color-coded severity badges and the live telemetry header.
- **Speaker Notes:**  
  *"For the incident commander, our dashboard transforms chaos into clarity. The incident queue is strictly ordered by CPS, ensuring that commanders deploy ambulances to trapped victims before responding to property damage."*

---

### Slide 7: Digital Twin Simulation & Predictive Analytics
- **Slide Title:** Digital Twin: Predictive Disaster Simulation
- **Bullets:**
  - **Agent-Based Ingress Modeling:** Simulates flood water ingress and fire spreading across urban grid cells.
  - **Resource Starvation Forecasting:** Computes time-to-exhaustion ($T_{\text{exhaust}}$) for emergency vehicles (ambulances, boats, fire tenders).
  - **Casualty Escalation Curves:** Demonstrates the direct quantitative impact of response latency on preventable casualty mortality.
  - **Strategic Rehearsal:** Empowers municipal disaster managers to test deployment strategies prior to acute emergencies.
- **Visual:** Graph showing resource depletion curves over a 6-hour simulation window alongside a heat map of projected flood water spread.
- **Speaker Notes:**  
  *"Beyond reactive dispatch, CrisisMind 3.0 provides proactive foresight. Our Digital Twin engine models secondary hazard propagation and forecasts exact vehicle exhaustion timelines, allowing commanders to request mutual aid hours in advance."*

---

### Slide 8: Offline-First Engineering & Network Resilience
- **Slide Title:** Offline-First Engineering & Sync Architecture
- **Bullets:**
  - **Network Failure Tolerance:** Disasters destroy cell towers; CrisisMind 3.0 operates seamlessly in disconnected environments.
  - **Client-Side Queue:** Utilizes browser IndexedDB to persist distress reports locally when network is unavailable.
  - **Cryptographic Idempotency (SEC-03/07):** Generates UUIDv4 idempotency keys; prevents duplicate dispatch orders during intermittent network reconnects.
  - **Automated Background Sync:** PWA background listener detects network restoration and replays pending items in FIFO order with jittered backoff.
- **Visual:** Sequence diagram depicting report creation while offline, IndexedDB storage, network reconnection event, and verified server ingestion.
- **Speaker Notes:**  
  *"When cell connectivity fails at the disaster epicenter, CrisisMind 3.0 keeps running. Reports are queued securely in IndexedDB and automatically synchronized with cryptographic idempotency protection as soon as connectivity resumes."*

---

### Slide 9: Cybersecurity Architecture: Defense-in-Depth
- **Slide Title:** Cybersecurity Architecture: Controls SEC-01 to SEC-07
- **Bullets:**
  - **SEC-01 (Session & CSRF):** HttpOnly, SameSite=Lax cookies + Signed HMAC-SHA256 CSRF protection.
  - **SEC-01 Hardening (CSWSH):** Strict WebSocket Origin header whitelist validation prevents Cross-Site WebSocket Hijacking.
  - **SEC-02 (Content Security Policy):** Strict CSP headers block cross-site scripting and unauthorized framing.
  - **SEC-04 (Role-Based Access Control):** Granular role checks; protects `/simulate` against unauthorized responder access.
  - **SEC-05 (Persistent Revocation):** SQLite `revoked_tokens` table blocks logged-out JWTs even across server restarts.
  - **SEC-06 (Sliding Rate Limiter):** Durable SQLite `rate_limit_events` table prevents API flooding and brute force attacks.
- **Visual:** Security perimeter diagram illustrating cookie token extraction, revocation checks, HMAC verification, and WebSocket origin gates.
- **Speaker Notes:**  
  *"Public safety software must be impenetrable. We implemented seven layers of zero-trust security controls, specifically hardening our WebSockets against cross-site hijacking and deploying persistent token revocation that survives server reboots."*

---

### Slide 10: Empirical Verification & Testing Results
- **Slide Title:** Rigorous Verification & Empirical Results
- **Bullets:**
  - **Full Backend Pytest Suite:** 469 passed, 0 failed, 8 non-blocking warnings (32.64s execution).
  - **Security Regression Suite:** 80 passed across 6 dedicated test modules (100% pass rate).
  - **Frontend Quality:** Oxlint verified 0 errors/0 warnings across 56 files; production Vite build compiled in 1.56s.
  - **Demo Database Isolation (Phase 7C.1):** Empirical test proved 100% database isolation (`CRISIS_DB_PATH`); production database SHA-256 (`b56f3ffb...`) and 155 rows remained 100% untouched.
- **Visual:** Summary dashboard showing test execution badges: 469 Pytest PASS, 80 Security PASS, 0 Lint Warnings, 100% DB Integrity.
- **Speaker Notes:**  
  *"We do not claim our platform works based on assumptions. Our implementation is backed by 469 automated backend tests, 80 specialized security tests, zero linter warnings, and verified cryptographic database isolation."*

---

### Slide 11: Live Demonstration Protocol (Safe Sandbox)
- **Slide Title:** Live Demonstration Walkthrough
- **Bullets:**
  - **Step 1: Citizen Voice Reporting:** Record distress call in Hindi/Marathi; demonstrate entity extraction.
  - **Step 2: Human-in-the-Loop Review:** Verify and edit extracted details; submit with anonymous tracking token.
  - **Step 3: Instant Command Dispatch:** Observe real-time WebSocket arrival on dashboard with Critical CPS (95).
  - **Step 4: Digital Twin Simulation:** Run urban flood scenario and inspect vehicle depletion projections.
  - **Step 5: Offline Resilience Test:** Sever browser network in DevTools, queue report, reconnect, and observe auto-sync.
- **Visual:** Demonstration workflow checklist highlighting the isolated demonstration database environment (`backend/crisismind_demo_verify_7c1.db`).
- **Speaker Notes:**  
  *"We will now demonstrate these five core capabilities live using our isolated demo sandbox—proving that our system behaves predictably, reliably, and safely under real-time conditions."*

---

### Slide 12: Conclusion, Scope Boundaries & Future Roadmap
- **Slide Title:** Conclusion & Future Horizons
- **Bullets:**
  - **Summary of Achievement:** Proven fusion of multilingual voice ingestion, explainable AI triage, offline resilience, and enterprise-grade web security.
  - **Documented Research Boundaries:** Evaluated strictly as an academic research prototype using synthetic disaster scenarios; does not dial 112/911 or dispatch live vehicles.
  - **Future Roadmap:**
    - Distributed PostgreSQL + TimescaleDB migration for high-throughput spatial telemetry.
    - Physical LoRaWAN flood and seismic sensor hardware ingestion.
    - Quantized on-device AI transcription via WebAssembly/ONNX Runtime.
  - **Thank You:** Questions & Discussion.
- **Visual:** CrisisMind 3.0 platform logo with team contact details, repository link, and project status badge: `READY FOR ACADEMIC DEMONSTRATION`.
- **Speaker Notes:**  
  *"CrisisMind 3.0 demonstrates how modern software engineering and transparent AI can save lives during urban catastrophes. We thank the evaluation committee for their time and welcome your questions."*
