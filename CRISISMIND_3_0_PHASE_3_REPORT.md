# CRISISMIND 3.0 — PHASE 3 REPORT
## GEOSPATIAL INTELLIGENCE & REAL-WORLD MAPPING

**Project:** CrisisMind – AI-Assisted Multi-Disaster Emergency Decision Support System  
**Team:** ResQGrid  
**Branch:** `feature/crisismind-v2`  
**Phase:** Phase 3 (Geospatial Intelligence & Real-World Mapping)  
**Date:** November 2026  
**Status:** **Completed & Verified**  

---

## 1. Executive Summary

Phase 3 introduces a robust, modular **Geospatial Intelligence Layer** to CrisisMind 3.0. It bridges raw incident telemetry with real-world spatial cognition, enabling emergency commanders and citizens to visualize incident densities, evaluate spatial clusters, calculate exact geographic distances, and view public infrastructure context alongside live weather observations.

Key achievements in Phase 3 include:
1. **Mathematical Coordinate Rigor:** Haversine great-circle distance computation with numerical clamping against domain errors, boundary-checked coordinate validation ($[-90, 90]$ latitude and $[-180, 180]$ longitude), and dynamic polar-safe bounding box projection.
2. **Deterministic Spatial Clustering:** Greedy radius clustering that groups proximate incidents into persistent, reproducible clusters with centroid calculation, spread radius, top disaster threat, and severity metrics.
3. **Bounded OpenStreetMap Context:** Safe query integration with OpenStreetMap / Overpass API with a strict 10-second timeout, in-memory TTL caching, and graceful fallback when offline or rate-limited.
4. **Zero-Trust Privacy Fuzzing:** Unauthenticated or citizen callers receive coordinates fuzzed to a ~1.1 km grid (~2 decimal places), while authenticated emergency responders and system administrators view exact coordinates.
5. **Architectural Separation:** Clear conceptual and visual boundaries separating real-world incident mapping from the fictional 8-zone Pune basin Digital Twin simulation.
6. **Unified Weather Integration:** Seamlessly attaches Phase 2 Open-Meteo live atmospheric observations directly to the geographic context of the selected search center.
7. **Comprehensive Interactive Frontend:** A dedicated **Geospatial Lab** (`/geospatial`) with preset city navigation, radius adjustments, layer toggles, interactive distance measurement tool, inspector drawer, and telemetry footer.

---

## 2. Architecture & Service Components

```
+-----------------------------------------------------------------------------------+
|                            CRISIS MIND 3.0 FRONTEND                               |
|                     GeospatialLab.jsx  /  GeospatialLab.css                       |
|   [City Presets]  [Radius Slider]  [Layer Toggles]  [Distance Tool]  [Inspector]   |
+------------------------------------------+----------------------------------------+
                                           | Fetch / REST API
+------------------------------------------v----------------------------------------+
|                      BACKEND ROUTER: /api/v3/geospatial                           |
|       /distance  |  /incidents/nearby  |  /clusters  |  /context  |  /status       |
+------------------------------------------+----------------------------------------+
                                           |
+------------------------------------------v----------------------------------------+
|                   CORE GEOSPATIAL SERVICE (geospatial_service.py)                  |
|  - Coordinate Validator: Bounds, NaN/Inf rejection, no (0,0) missing coercion    |
|  - Haversine Distance Engine: Great-circle distance in meters and km              |
|  - Bounding Box Engine: Latitude/longitude radius projection with polar limits    |
|  - Radius Incident Search: SQLite spatial filtering with Zero-Trust privacy fuzz   |
|  - Deterministic Clustering: Centroid, spread, and severity aggregation           |
|  - OSM / Overpass Context Provider: In-memory TTL cache, 10s timeout, attribution |
|  - Weather Integration: Reuses weather_service.py for coordinate atmospheric data |
+------------------+-----------------------------------+----------------------------+
                   |                                   |
         +---------v---------+               +---------v---------+
         | SQLite incidents  |               | Overpass OSM API  |
         | (Local Database)  |               |  (External REST)  |
         +-------------------+               +-------------------+
```

### Files Created & Modified

| File | Purpose |
| :--- | :--- |
| [`backend/services/geospatial_service.py`](file:///C:/Users/prana/CrisisMind/backend/services/geospatial_service.py) | Core geospatial mathematics, distance calculations, radius searches, clustering, Overpass queries, and caching. |
| [`backend/routers/geospatial.py`](file:///C:/Users/prana/CrisisMind/backend/routers/geospatial.py) | Versioned REST API endpoints under `/api/v3/geospatial`. |
| [`backend/security.py`](file:///C:/Users/prana/CrisisMind/backend/security.py) | Added `geospatial_rate_limiter` and integrated coordinate privacy fuzzing dependencies. |
| [`backend/main.py`](file:///C:/Users/prana/CrisisMind/backend/main.py) | Registered geospatial router under the FastAPI application. |
| [`frontend/src/services/apiService.js`](file:///C:/Users/prana/CrisisMind/frontend/src/services/apiService.js) | Added client API methods: `fetchNearbyIncidents`, `calculateGeoDistance`, `analyzeGeoClusters`, `fetchGeoContext`, `fetchGeoStatus`. |
| [`frontend/src/pages/GeospatialLab.jsx`](file:///C:/Users/prana/CrisisMind/frontend/src/pages/GeospatialLab.jsx) | Full-featured interactive Leaflet map dashboard with live controls and measurement tools. |
| [`frontend/src/pages/GeospatialLab.css`](file:///C:/Users/prana/CrisisMind/frontend/src/pages/GeospatialLab.css) | Custom styling for map markers, popups, inspector cards, and telemetry banner. |
| [`frontend/src/App.jsx`](file:///C:/Users/prana/CrisisMind/frontend/src/App.jsx) | Registered `/geospatial` route. |
| [`frontend/src/components/Navbar.jsx`](file:///C:/Users/prana/CrisisMind/frontend/src/components/Navbar.jsx) | Added navigation link to "Geospatial Map". |
| [`backend/tests/test_geospatial_v3.py`](file:///C:/Users/prana/CrisisMind/backend/tests/test_geospatial_v3.py) | 21 comprehensive automated unit tests covering all requirements. |
| [`backend/.env.example`](file:///C:/Users/prana/CrisisMind/backend/.env.example) | Added geospatial environment variable configuration templates. |

---

## 3. Mathematical Formulations & Algorithms

### 3.1 Haversine Great-Circle Distance
Given two GPS points $(\phi_1, \lambda_1)$ and $(\phi_2, \lambda_2)$ in radians:
$$\Delta\phi = \phi_2 - \phi_1, \quad \Delta\lambda = \lambda_2 - \lambda_1$$
$$a = \sin^2\left(\frac{\Delta\phi}{2}\right) + \cos(\phi_1)\cos(\phi_2)\sin^2\left(\frac{\Delta\lambda}{2}\right)$$
To avoid floating-point math domain errors due to precision overflow, $a$ is clamped to $[0.0, 1.0]$:
$$c = 2 \cdot \text{atan2}\left(\sqrt{a}, \sqrt{1 - a}\right)$$
$$d = R \cdot c$$
Where Earth radius $R = 6,371.0\text{ km}$ ($6,371,000.0\text{ m}$).

### 3.2 Bounding Box Computation
To avoid slow full-table scans, search areas are first projected onto a coarse bounding box:
$$\Delta\text{lat} = \frac{r}{R} \cdot \frac{180^\circ}{\pi}$$
$$\Delta\text{lon} = \frac{r}{R \cdot \cos(\phi)} \cdot \frac{180^\circ}{\pi}$$
With safe polar clamping ensuring $-90^\circ \le \phi \le 90^\circ$ and $-180^\circ \le \lambda \le 180^\circ$. Candidate incidents returned from SQLite within the bounding box are subsequently filtered by the exact Haversine distance.

### 3.3 Greedy Deterministic Spatial Clustering
1. **Deterministic Ordering:** Candidate points are sorted deterministically by their primary key `id` (or by coordinate tuple `(lat, lon)` if unpersisted).
2. **Greedy Grouping:** The first unassigned point serves as the seed for a new cluster. All unassigned points whose great-circle distance to the seed is $\le r_{\text{cluster}}$ (default 2.0 km) are added to the cluster.
3. **Centroid & Spread:**
   $$\phi_{\text{center}} = \frac{1}{N}\sum_{i=1}^N \phi_i, \quad \lambda_{\text{center}} = \frac{1}{N}\sum_{i=1}^N \lambda_i$$
   $$\text{Spread} = \max_{i} d\left((\phi_{\text{center}}, \lambda_{\text{center}}), (\phi_i, \lambda_i)\right)$$
4. **Attribute Aggregation:** Aggregates total count, disaster breakdown, severity breakdown, and average/maximum crisis score.

---

## 4. Endpoints & API Reference

All Phase 3 endpoints are exposed under `/api/v3/geospatial` with automatic rate-limiting protection (60 requests/min):

| Endpoint | Method | Protection | Query / Body Parameters | Output Description |
| :--- | :---: | :---: | :--- | :--- |
| `/api/v3/geospatial/distance` | `GET` | Public | `lat1`, `lon1`, `lat2`, `lon2` | Distance in meters and kilometers between two GPS points. Validates input bounds (HTTP 422 if invalid). |
| `/api/v3/geospatial/incidents/nearby` | `GET` | Dynamic (Zero-Trust) | `latitude`, `longitude`, `radius_km` (max 100), `limit` | Incidents within radius sorted by distance ascending. Automatically fuzzes coordinates for unauthenticated callers. |
| `/api/v3/geospatial/clusters` | `POST` | Public | JSON: `{ points: [...], radius_km: float }` | Deterministic spatial clusters with centroid, spread, and threat breakdowns. |
| `/api/v3/geospatial/context` | `GET` | Public | `latitude`, `longitude`, `radius_km` (max 5), `include_weather`, `force_refresh` | Bounded public facilities (hospitals, shelters, fire stations), roads, and live weather telemetry. |
| `/api/v3/geospatial/status` | `GET` | Public | None | Service operational status, provider metadata, cache telemetry, and attribution. |

---

## 5. Separation of Real-World Telemetry & Synthetic Digital Twin

CrisisMind maintains a strict conceptual and visual demarcation between fictional simulations and real-world geographic data:

| Dimension | Real-World Geospatial Intelligence (`/geospatial`) | Synthetic Digital Twin (`/digital-twin`) |
| :--- | :--- | :--- |
| **Coordinate Space** | Real-world Earth GPS coordinates (WGS-84) | Fictional 8-zone Pune topological drainage basin |
| **Incident Data** | Live database records submitted via Citizen Portal / API | Procedurally simulated risk events and dam breach models |
| **Infrastructure** | Real OpenStreetMap nodes (hospitals, shelters, fire stations) | Fictional resource nodes (Boat Units, Ambulances, Pumping Rigs) |
| **Disaster Dynamics**| Static observations and reported real-world emergencies | Dynamic water-level and terrain flow rate simulations |
| **Visual Badge** | `"CRISIS MIND 3.0 GEOSPATIAL INTELLIGENCE - REAL WORLD"` | `"DIGITAL TWIN LAB - SYNTHETIC CITY SIMULATION"` |

---

## 6. Privacy Protections & Citizen Data Fuzzing

To protect citizen identity and prevent malicious reconnaissance:
- When an **unauthenticated** or non-responder user queries `/api/v3/geospatial/incidents/nearby`, `apply_incident_privacy` fuzzes GPS coordinates to 2 decimal places ($\approx 1.1\text{ km}$ resolution grid).
- Fuzzed incidents are explicitly badged with `"privacy_masked": true` and rendered on the map with dashed borders and informative privacy notices.
- Only authenticated responders and system administrators holding valid session tokens receive exact incident coordinates.
- Missing coordinates are never coerced to `(0, 0)`; entries without verified GPS coordinates are filtered out.

---

## 7. External Providers, Rate Limiting & Caching

### OpenStreetMap Overpass API
- **Endpoint:** `https://overpass-api.de/api/interpreter`
- **Bounding Box Query:** Bounded to a maximum radius of 5.0 km to prevent server overload.
- **Timeout:** 10 seconds.
- **Cache Policy:** In-memory thread-safe dictionary keyed by `(lat, lon, radius)` normalized to a 1.1 km grid with a 15-minute TTL (`CRISIS_OVERPASS_CACHE_TTL=900`).
- **Resilience:** Network errors or timeouts return graceful fallback data with `"data_source": "fallback_unavailable"` and clear status notes without crashing the app.
- **Mandatory Attribution:** `"© OpenStreetMap contributors"` with permanent link to [https://www.openstreetmap.org/copyright](https://www.openstreetmap.org/copyright).

### Weather Integration
- Reuses Phase 2 Open-Meteo integration to attach current weather metrics directly to the map center.

---

## 8. Verification & Test Suite Results

### Automated Backend Tests
All tests pass cleanly:
```bash
python -m pytest backend/tests/test_geospatial_v3.py -v
======================= 21 passed, 2 warnings in 2.22s ========================
```

Full project regression test suite:
```bash
python -m pytest backend/tests -q
======================= 207 passed, 6 warnings in 4.99s =======================
```

### Frontend Code Quality & Build
```bash
npm --prefix frontend run lint
> oxlint
Found 0 warnings and 0 errors.

npm --prefix frontend run build
> vite build
✓ 148 modules transformed.
dist/index.html                     0.79 kB
dist/assets/index-C4EPKsI6.css    185.22 kB
dist/assets/index-BvqWHfiK.js   1,162.38 kB
✓ built in 780ms
```

---

## 9. Educational Disclaimer & Limitations

> [!WARNING]
> **RESEARCH & EDUCATIONAL PROTOTYPE ONLY**  
> CrisisMind 3.0 geospatial intelligence, distance calculations, cluster boundaries, and facility pins are intended strictly for educational simulation and decision-support research. 
> 
> - Calculated map routes or distances do NOT constitute verified safe evacuation corridors.
> - The application does not command, direct, or dispatch real-world rescue teams.
> - In any actual emergency situation, citizens must follow local municipal emergency authorities and national disaster response directives.
