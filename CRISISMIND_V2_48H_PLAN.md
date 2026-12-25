# CRISISMIND 2.0 — 48-HOUR ARCHITECTURAL & IMPLEMENTATION ROADMAP
**Prepared for Avishkar Competition**  
**Project:** CrisisMind 2.0 (ResQGrid)  
**Author:** AI Lead & ResQGrid Engineering Team  
**Baseline Git Checkpoint:** `feature/crisismind-v2`  
**Current Test Baseline:** 84 Backend Tests Passed (100%), 0 Frontend Lint Errors, Production Vite Build Successful (130 modules).

---

## 1. Executive Summary & Vision

CrisisMind 1.0 established a battle-tested baseline for multi-disaster triage, authenticated responder workflows, spatiotemporal clustering, volunteer matching, offline PWA resilience, and GPS SOS dispatch.

**CrisisMind 2.0** elevates this prototype into a full-spectrum, next-generation AI emergency operating system tailored for the **Avishkar Competition**. Over a rigorous 48-hour development window, CrisisMind 2.0 integrates seven state-of-the-art capabilities:

1. **Disaster Prediction AI:** Geospatial diffusion modeling & probabilistic hazard escalation forecasting.
2. **Digital Twin Simulation:** Interactive urban infrastructure sandbox with real-time cascading vulnerability modeling.
3. **AI Resource Optimization:** Multi-objective constraint-based dispatch and route optimization for NDRF/SDRF assets.
4. **Satellite Image Analysis:** Pre- vs Post-event remote sensing change detection, NDWI/NBR proxies, and structural damage segmentation.
5. **Multilingual Voice Reporting:** Hands-free citizen reporting in Marathi (मराठी), Hindi (हिन्दी), and English with dialect-tolerant entity extraction.
6. **Explainable AI (XAI):** Transparent feature attribution, counterfactual reasoning ("what-if" risk mitigators), and verifiable decision audit trails.
7. **Smart Analytics Dashboard:** Strategic command analytics, time-series incident velocity, resource utilization, and automated SitRep (Situation Report) synthesis.

All seven features are engineered to build directly upon the existing codebase without breaking changes, regressions, or database disruption.

---

## 2. System Architecture & Reusable Component Mapping

```
                             +----------------------------------------------+
                             |            CRISISMIND 2.0 CLIENT             |
                             |  React 19 + Vite + Leaflet + Service Worker  |
                             +-----------------------+----------------------+
                                                     |
         +-------------------------------------------+-------------------------------------------+
         |                                           |                                           |
+--------v---------+                       +---------v----------+                      +---------v----------+
|  Citizen Portal  |                       |  Command Dashboard |                      |  Digital Twin Room |
|  - Voice (Mr/Hi) |                       |  - Smart Analytics |                      |  - Cascading Grid  |
|  - Offline Queue |                       |  - XAI Attributions|                      |  - Infra Sandbox   |
|  - GPS SOS Demo  |                       |  - Satellite Comp. |                      |  - Dynamic Sliders |
+--------+---------+                       +---------+----------+                      +---------+----------+
         |                                           |                                           |
         +-------------------------------------------+-------------------------------------------+
                                                     | REST + WSS (FastAPI)
+----------------------------------------------------v----------------------------------------------------+
|                                         FASTAPI BACKEND CORE                                            |
|                                                                                                         |
|  [Routers]           analysis.py | simulation.py | prediction.py | satellite.py | digital_twin.py      |
|                      volunteers.py | resources.py | clusters.py | websockets.py | analytics.py          |
|                                                                                                         |
|  [AI & Engines]      disaster_engine.py  (Multi-Disaster: Flood, Fire, Quake, Cyclone)                 |
|                      prediction_engine.py (Geospatial Diffusion, Risk Heatmaps, Aftershock/Surge)      |
|                      digital_twin.py     (Infrastructure Graph, Road Breaches, Hospital Grids)         |
|                      resource_optimizer.py (Bipartite Match, ETA, SLA-based Route Optimization)         |
|                      satellite_analyzer.py (NDWI, NBR, Multimodal Vision, Change Detection)            |
|                      multilingual_nlp.py (Marathi/Hindi transliteration, tokenizers, entity extract)   |
|                      explainable_ai.py   (Local Feature Attribution, Counterfactual Recommender)       |
|                                                                                                         |
|  [Persistence]       SQLite (crisismind.db) | WAL Mode | Connection Pool | Zero-Loss Migrations         |
+---------------------------------------------------------------------------------------------------------+
```

### Component Reuse Matrix

| Feature | Existing 1.0 Foundations | 2.0 Extension Modules |
| :--- | :--- | :--- |
| **1. Disaster Prediction AI** | `disaster_engine.py`, `weather_service.py`, historical coordinates in `incidents` table | `backend/services/prediction_engine.py`, `backend/routers/prediction.py`, Leaflet Prediction Heatmap Layer |
| **2. Digital Twin Simulation** | `backend/routers/simulation.py`, `frontend/src/components/SimulationPanel.jsx` | `backend/services/digital_twin.py`, `backend/routers/digital_twin.py`, `frontend/src/components/DigitalTwinView.jsx` |
| **3. AI Resource Optimization**| `resource_recommender.py`, `volunteers.py`, Haversine formulas | `backend/services/resource_optimizer.py`, `backend/routers/resources.py` (`/optimize`), Dispatch Optimizer UI |
| **4. Satellite Image Analysis**| `image_analyzer.py` (Pillow/Gemini Vision), `ImageUpload.jsx` | `backend/services/satellite_analyzer.py`, `backend/routers/satellite.py`, Before/After Split-Screen Inspector |
| **5. Multilingual Voice** | `CitizenPortal.jsx`, `emergency_analyzer.py` | `frontend/src/components/VoiceReporter.jsx`, `backend/services/multilingual_nlp.py`, Marathi/Hindi dictionary |
| **6. Explainable AI** | `crisis_score.py` (factor breakdowns, operational ceiling cap) | `backend/services/explainable_ai.py`, XAI Factor Waterfall Modal, Counterfactual Suggestions |
| **7. Smart Analytics** | `CommandDashboard.jsx`, SQLite incident logs, `/ws/status` | `backend/services/analytics_service.py`, `backend/routers/analytics.py`, `SmartAnalyticsView.jsx`, SitRep Exporter |

---

## 3. Dependency Assessment & Compatibility Strategy

### Python Dependencies (Windows / Python 3.14.7)
- **Current Stack:** `fastapi==0.128.0`, `uvicorn[standard]==0.40.0`, `Pillow==12.1.0`, `geopy==2.5.0`, `google-genai==2.19.0`, `python-dotenv==1.2.3`, `pytest>=8.0.0`.
- **Strategy for 2.0:**
  - Python 3.14.7 is a modern runtime where heavy C-extensions (like older versions of GDAL, SciPy, or PyTorch) can encounter missing pre-built Windows wheels or wheel compilation errors.
  - **Zero-Failure Architecture:** All spatial calculations (Gaussian diffusion kernels, distance decay, bipartite assignment heuristics, NDWI/NBR matrix proxies, and time-series moving averages) are implemented using Python's high-speed standard library (`math`, `statistics`, `json`, `re`, `heapq`, `collections`) alongside `Pillow` and `geopy`.
  - When available, `numpy` can be optionally utilized, but pure Python algorithmic fallbacks ensure 100% test reliability on any Windows environment without C-compiler prerequisites.

### Frontend Dependencies (Node v24.19.0 / npm 11.17.0)
- **Current Stack:** React 19.2.8, React Router v7.18.5, Leaflet 1.9.4, React-Leaflet 5.0.0, Vite 8.2.0, Oxlint 1.75.0.
- **Strategy for 2.0:**
  - Many legacy npm chart libraries have conflicting React 19 peer dependencies.
  - To prevent dependency lockup and bundle bloat, all analytics charts (Trend Line, Donut Distribution, XAI Waterfall, Satellite Split-View Slider) will be implemented as clean, high-performance, accessible SVG/Canvas React 19 components with zero external dependency baggage.
  - Web Speech API uses standard browser primitives (`webkitSpeechRecognition` / `SpeechRecognition`) with native fallback recording for complete cross-browser support.

---

## 4. Database Schema Additions (Non-Destructive)

To preserve all existing incident records, user credentials, volunteer tasks, and clusters, the schema is upgraded via idempotent `CREATE TABLE IF NOT EXISTS` and `ALTER TABLE ADD COLUMN` queries inside `backend/database.py`:

```sql
-- 1. Digital Twin Infrastructure Nodes
CREATE TABLE IF NOT EXISTS digital_twin_nodes (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL, -- 'hospital', 'shelter', 'bridge', 'substation', 'road_segment'
    latitude REAL NOT NULL,
    longitude REAL NOT NULL,
    elevation_meters REAL NOT NULL DEFAULT 10.0,
    capacity INTEGER NOT NULL DEFAULT 100,
    current_occupancy INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'operational', -- 'operational', 'compromised', 'offline'
    metadata_json TEXT NOT NULL DEFAULT '{}'
);

-- 2. Digital Twin Network Edges
CREATE TABLE IF NOT EXISTS digital_twin_edges (
    id TEXT PRIMARY KEY,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    distance_km REAL NOT NULL,
    passability_status TEXT NOT NULL DEFAULT 'open', -- 'open', 'flooded', 'debris_blocked', 'closed'
    water_depth_cm REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY(source_node_id) REFERENCES digital_twin_nodes(id),
    FOREIGN KEY(target_node_id) REFERENCES digital_twin_nodes(id)
);

-- 3. Satellite Imagery Assessments
CREATE TABLE IF NOT EXISTS satellite_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    incident_id INTEGER,
    sensor_type TEXT NOT NULL DEFAULT 'optical', -- 'optical', 'sar_radar', 'multispectral'
    resolution_meters REAL NOT NULL DEFAULT 0.5,
    damage_percentage REAL NOT NULL,
    ndwi_flood_index REAL NOT NULL DEFAULT 0.0,
    nbr_burn_index REAL NOT NULL DEFAULT 0.0,
    structural_collapse_detected INTEGER NOT NULL DEFAULT 0,
    pre_image_url TEXT,
    post_image_url TEXT,
    findings_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY(incident_id) REFERENCES incidents(id)
);

-- 4. Language & Voice Reporting Metadata (Extended on incidents)
-- ALTER TABLE incidents ADD COLUMN reported_language TEXT NOT NULL DEFAULT 'en';
-- ALTER TABLE incidents ADD COLUMN original_voice_transcript TEXT DEFAULT NULL;
-- ALTER TABLE incidents ADD COLUMN xai_explanation_json TEXT DEFAULT '{}';
```

---

## 5. Detailed 48-Hour Implementation Schedule

```
================================================================================
TIME WINDOW      PHASE & TARGET FEATURE MILESTONES
================================================================================
Hours 00 - 04    PHASE 0: Startup, Audit, Test Verification & Roadmap [COMPLETE]
Hours 04 - 10    PHASE 1: Disaster Prediction AI & Risk Diffusion Modeling
Hours 10 - 18    PHASE 2: Digital Twin Simulation & City Infrastructure Sandbox
Hours 18 - 24    PHASE 3: AI Resource Optimization & Multi-Objective Dispatch
Hours 24 - 30    PHASE 4: Satellite Image Analysis & Remote Sensing Inspector
Hours 30 - 36    PHASE 5: Multilingual Voice Reporting (English, Hindi, Marathi)
Hours 36 - 42    PHASE 6: Explainable AI (XAI) & Counterfactual Reasoning
Hours 42 - 46    PHASE 7: Smart Analytics Dashboard & Situation Report (SitRep)
Hours 46 - 48    FINAL: End-to-End Audit, Regression Verification & Competition Demo Ready
================================================================================
```

### Detailed Phase Milestones

#### Phase 1: Disaster Prediction AI (Hours 04 - 10)
- **Backend:**
  - Create `backend/services/prediction_engine.py`:
    - Flood: Terrain slope + rain rate diffusion formula predicting 2h/6h/12h water surge perimeter.
    - Fire: Rothermel-inspired wind vector flame spread velocity ($V = V_0(1 + \phi_w + \phi_s)$).
    - Cyclone: Radius of Maximum Winds (RMW) trajectory & storm surge projection.
    - Earthquake: Omori's law aftershock temporal decay probability.
  - Implement `backend/routers/prediction.py`:
    - `POST /api/prediction/forecast`: Returns predicted impact contours and probability scores.
    - `GET /api/prediction/hotspots`: Aggregates active incident clusters + weather forecast to identify high-probability emerging hotspots.
- **Frontend:**
  - Map overlay in `MapView.jsx` displaying dynamic prediction risk rings, forecast slider (Now, +2h, +6h, +12h), and predicted casualty/threat counters.
- **Testing:**
  - `backend/tests/test_prediction.py`: Verify deterministic physics fallbacks, edge-case coordinates, and diffusion bounds.

#### Phase 2: Digital Twin Simulation (Hours 10 - 18)
- **Backend:**
  - Implement `backend/services/digital_twin.py`:
    - Graph data structure of simulated city zone (Pune/Mumbai demo grid with 12 critical infrastructure nodes: Sassoon Hospital, Bund Garden Bridge, Shivaji Nagar Substation, Camp Relief Shelter, etc.).
    - Cascading failure logic: Flood water elevation > 1.2m triggers road bridge failure; bridge failure cuts primary supply route to hospital; hospital drops to 40% operational efficiency.
  - Implement `backend/routers/digital_twin.py`:
    - `GET /api/digital-twin/state`: Fetches live status of all nodes and edges.
    - `POST /api/digital-twin/simulate-step`: Executes multi-hazard scenario step.
    - `POST /api/digital-twin/intervene`: Allows commander to deploy portable flood barriers or mobile power generators to restore nodes.
- **Frontend:**
  - `frontend/src/components/DigitalTwinView.jsx`: Interactive command room with 2D/isometric topology, live casualty/capacity gauges, and interactive intervention toggles.
- **Testing:**
  - `backend/tests/test_digital_twin.py`: Verify cascade propagation, isolation handling, and intervention recovery metrics.

#### Phase 3: AI Resource Optimization (Hours 18 - 24)
- **Backend:**
  - Implement `backend/services/resource_optimizer.py`:
    - Bipartite matching & priority knapsack solver matching high-severity incidents to nearest specialized response assets (e.g., NDRF boat to flood victim; Hazmat unit to chemical fire).
    - Road obstruction awareness: Injects blocked road penalties from Digital Twin into routing distance matrix.
    - Generates optimal dispatch batches with estimated response times and team workload balancing.
  - Extend `backend/routers/resources.py`:
    - `POST /api/resources/optimize-dispatch`: Generates optimal allocation plan.
    - `POST /api/resources/execute-dispatch`: Confirms dispatch and notifies responder/volunteer channels via WebSockets.
- **Frontend:**
  - Resource Optimizer tab in Command Dashboard: Side-by-side allocation cards, SLA metrics, and 1-click "Approve All Dispatches" with Leaflet route lines.
- **Testing:**
  - `backend/tests/test_resource_optimization.py`: Verify capacity constraints, priority ordering, and blocked road detours.

#### Phase 4: Satellite Image Analysis (Hours 24 - 30)
- **Backend:**
  - Implement `backend/services/satellite_analyzer.py`:
    - Multi-spectral proxy computations:
      - Normalized Difference Water Index (NDWI) simulation: separates water bodies and submerged streets from dry land.
      - Normalized Burn Ratio (NBR) simulation: identifies scorched earth and active fire perimeters.
    - Structural collapse & debris detection via high-frequency edge analysis and texture variance.
    - Gemini Multimodal Vision prompt for aerial orthophotos with automatic deterministic computer vision fallback.
  - Implement `backend/routers/satellite.py`:
    - `POST /api/satellite/analyze`: Accepts pre/post image pair or single satellite capture.
    - `GET /api/satellite/assessments`: Retrieves historical satellite scans.
- **Frontend:**
  - Satellite Analysis Inspector modal: Interactive Before/After slider (split-screen swipe comparison), computed NDWI/NBR false-color overlay, and damage summary badges.
- **Testing:**
  - `backend/tests/test_satellite.py`: Verify pre/post change detection algorithms, damage classification thresholds, and fallback analysis.

#### Phase 5: Multilingual Voice Reporting (Hours 30 - 36)
- **Backend:**
  - Implement `backend/services/multilingual_nlp.py`:
    - Tri-lingual lexicon and transliteration engine supporting English, Hindi (हिन्दी), and Marathi (मराठी).
    - Domain dictionary for Maharashtra/India emergency terms: "पूर", "पाणी शिरले", "घर कोसळले", "मदत हवी", "अडकले", "बाढ़", "आग लगी", "राहत सामग्री".
    - Entity extraction pipeline extracting: disaster category, location, people count, injuries, and urgency directly from Indic transcripts.
  - Extend `backend/routers/analysis.py`:
    - `POST /api/analysis/voice-report`: Ingests audio or transcript, returns structured incident draft with language attribution.
- **Frontend:**
  - `frontend/src/components/VoiceReporter.jsx`:
    - Microphone recording interface with pulsing soundwave animation.
    - Language switcher: English | हिन्दी | मराठी.
    - Real-time speech recognition preview + auto-fill into Citizen Incident Form.
- **Testing:**
  - `backend/tests/test_multilingual_voice.py`: Verify entity parsing accuracy across English, Hindi, and Marathi sample crisis phrases.

#### Phase 6: Explainable AI (XAI) (Hours 36 - 42)
- **Backend:**
  - Implement `backend/services/explainable_ai.py`:
    - Deconstructs `crisis_score` into normalized percentage attributions (Base Hazard: 35%, Vulnerable Population: 25%, Proximity to Critical Assets: 20%, Accessibility Block: 15%, SOS Multiplier: 5%).
    - Generates counterfactual recommendations: "Evacuating 8 elderly citizens from Sector 4 will decrease the priority score by 22 points (Critical -> Moderate)."
    - Confidence scoring and epistemic uncertainty estimation based on data completeness.
  - Implement `backend/routers/analysis.py` (`GET /api/analysis/explain/{incident_id}`).
- **Frontend:**
  - XAI Transparency Inspector: Waterfall factor chart, feature contribution percentages, and actionable counterfactual cards on the Command Dashboard.
- **Testing:**
  - `backend/tests/test_explainable_ai.py`: Verify factor contribution sums, counterfactual validity, and explainability text generation.

#### Phase 7: Smart Analytics Dashboard & SitRep (Hours 42 - 46)
- **Backend:**
  - Implement `backend/services/analytics_service.py`:
    - Hourly incident intake vs resolution velocity.
    - Resource bottleneck metrics (average time-to-dispatch, team utilization rate).
    - Automated SitRep (Situation Report) generator compiling executive summary, casualty tallies, and supply burn rates into formatted Markdown/JSON.
  - Implement `backend/routers/analytics.py`:
    - `GET /api/analytics/overview`: High-level tactical KPIs.
    - `GET /api/analytics/sitrep`: Instant official disaster briefing document.
- **Frontend:**
  - `frontend/src/components/SmartAnalyticsView.jsx`: Executive view with responsive SVG trend lines, disaster composition breakdown, live SLA counters, and "Download Official SitRep" button.
- **Testing:**
  - `backend/tests/test_analytics.py`: Verify aggregation logic, time-window filtering, and SitRep formatting.

#### Phase 8: Final Polish, Security Audit & Demo Run (Hours 46 - 48)
- End-to-end multi-agent test: Run complete 84+ test suite + new test files.
- Live demonstration rehearsal with preset Avishkar competition disaster scenarios (e.g. "Pune Mula-Mutha River Flash Flood" & "Mumbai Coastal Cyclone Surge").
- Confirm zero console errors, smooth Leaflet interactions, and instant WebSocket updates.

---

## 6. Verification Protocol & Quality Gates

Each phase must pass three non-negotiable verification gates before advancing:
1. **Backend Verification:** `backend\venv\Scripts\python.exe -m pytest backend/tests -v` must execute with 100% passes.
2. **Frontend Quality:** `npm --prefix frontend run lint` must return 0 errors and 0 warnings.
3. **Build Integrity:** `npm --prefix frontend run build` must succeed without compilation failures.
4. **Data Safety:** `backend/crisismind.db` data integrity verified with zero loss of existing user or incident records.

