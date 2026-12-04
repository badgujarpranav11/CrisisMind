# CrisisMind 3.0 — Avishkar Demonstration Readiness Checklist

**Status:** Read-Only Pre-Launch Audit Complete (No services started; production database untouched)  
**Repository:** `C:\Users\prana\CrisisMind`  
**Isolated Demo DB Target:** `C:\Users\prana\CrisisMind\backend\crisismind_avishkar_demo.db`  
**Protected Production DB (DO NOT USE FOR DEMO):** `C:\Users\prana\CrisisMind\backend\crisismind.db`

---

## 1. Pre-Flight Inspection Findings

1. **Setup Script (`backend/scripts/setup_avishkar_demo.py`)**
   - Uses `DEFAULT_DEMO_DB = C:\Users\prana\CrisisMind\backend\crisismind_avishkar_demo.db`.
   - Enforces `PROTECTED_DB_NAMES = {"crisismind.db", "crisismind_demo_verify_7c1.db"}` and refuses execution (non-zero exit) if pointed at `backend/crisismind.db`.
   - Provisions **only** `responder@crisismind.org` (`role="responder"`) and `volunteer@crisismind.org` (`role="volunteer"`). No `admin` or `commander` accounts are created.
   - Generates fresh random passwords at runtime using `secrets.token_urlsafe(14)` unless overridden via environment variables; secrets are never hardcoded or printed unless `--print-password` is explicitly passed.

2. **Database & Credentials Separation Check**
   - `C:\Users\prana\CrisisMind\backend\crisismind.db` (`299,008` bytes) is completely separate from `C:\Users\prana\CrisisMind\backend\crisismind_avishkar_demo.db` (currently `exists = False` until approved setup runs).
   - Temporary scratch verification DB exists at `...\scratch\crisismind_avishkar_demo.db`.
   - `avishkar_demo_creds.json` **does not currently exist** in the repository root, `backend/`, or scratch directory (previously cleaned up so zero plaintext credentials remain on disk).
   - Port check (`8000`, `8011`, `5173`, `5181`): **none currently listening**.

3. **Verified Avishkar Screenshots (`C:\Users\prana\CrisisMind\avishkar_screenshots\`)**
   All 8 desktop (`1440×900`) screenshots are present and verified:
   - `01_citizen_portal.png` (`140,816` bytes)
   - `02_command_dashboard.png` (`105,710` bytes)
   - `03_digital_twin.png` (`146,127` bytes)
   - `04_satellite_vision.png` (`144,419` bytes)
   - `05_analytics_dashboard.png` (`112,955` bytes)
   - `06_resource_optimization.png` (`467,375` bytes)
   - `07_flood_simulation.png` (`529,480` bytes)
   - `08_decision_insights.png` (`150,400` bytes)

---

## 2. Proposed Commands (Awaiting User Approval Before Execution)

### Step A — Prepare & Seed Isolated Demo Database (Wait for Approval)
Run inside `C:\Users\prana\CrisisMind`:

```powershell
.\backend\venv\Scripts\python.exe .\backend\scripts\setup_avishkar_demo.py --db .\backend\crisismind_avishkar_demo.db --reset --rotate --print-password
```

- **What this does:** Creates a clean isolated SQLite file at `backend\crisismind_avishkar_demo.db` (gitignored via `*.db`), seeds `8` synthetic multi-disaster incidents, `2` correlated clusters, `3` volunteers, and `3` deterministic Digital Twin scenarios, and prints the generated `responder@crisismind.org` and `volunteer@crisismind.org` passwords **once** to your local console without saving them to Git-tracked files.
- **Note on `start_crisismind.ps1` / `start_crisismind.bat`:** Do **not** use the existing startup scripts for the isolated demo; they do not set `CRISIS_DB_PATH` (causing the backend to fall back to `backend/crisismind.db`) and `start_crisismind.ps1` displays stale legacy credential hints.

### Step B — Start Isolated Backend & Frontend (Choose Option 1 or Option 2)

#### Option 1 — Standard Dev Ports (`8000` / `5173`, Recommended While Ports Are Free)
Because ports `8000` and `5173` are currently free, `frontend/src/config.js` automatically matches `localhost` or `127.0.0.1` hostname parity for cookies/CSRF, and default backend CORS allows both `http://127.0.0.1:5173` and `http://localhost:5173`.

- **Terminal 1 (Isolated Backend on `:8000`):**
  ```powershell
  cd C:\Users\prana\CrisisMind
  $env:CRISIS_DB_PATH = "C:\Users\prana\CrisisMind\backend\crisismind_avishkar_demo.db"
  .\backend\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir backend
  ```
- **Terminal 2 (Frontend on `:5173`):**
  ```powershell
  cd C:\Users\prana\CrisisMind\frontend
  npm run dev -- --host 127.0.0.1 --port 5173
  ```
- **Demo Browser URL:** `http://127.0.0.1:5173/login` *(use `127.0.0.1` consistently rather than mixing `localhost` and `127.0.0.1`)*

#### Option 2 — Completely Separate Ports (`8011` / `5181`, Zero Port Collision)
- **Terminal 1 (Isolated Backend on `:8011`):**
  ```powershell
  cd C:\Users\prana\CrisisMind
  $env:CRISIS_DB_PATH = "C:\Users\prana\CrisisMind\backend\crisismind_avishkar_demo.db"
  $env:CRISIS_ALLOWED_ORIGINS = "http://127.0.0.1:5181,http://localhost:5181"
  .\backend\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8011 --app-dir backend
  ```
- **Terminal 2 (Frontend on `:5181`):**
  ```powershell
  cd C:\Users\prana\CrisisMind\frontend
  $env:VITE_API_BASE_URL = "http://127.0.0.1:8011"
  npm run dev -- --host 127.0.0.1 --port 5181 --strictPort
  ```
- **Demo Browser URL:** `http://127.0.0.1:5181/login` *(must use `127.0.0.1:5181` to match `VITE_API_BASE_URL` for `SameSite=Lax` cookies & CSRF)*

---

## 3. Exact Login & Demonstration Flow

1. Open `http://127.0.0.1:5173/login` (Option 1) or `http://127.0.0.1:5181/login` (Option 2).
2. Enter username `responder@crisismind.org` and the locally generated password printed by `setup_avishkar_demo.py --print-password` in Step A.
3. Click **SIGN IN TO COMMAND CENTER** → verifies HttpOnly session cookie + readable `crisismind_csrf_token` cookie and redirects to `/dashboard`.
4. **Live Demo Sequence (8 Key Modules):**
   - `/report` — Citizen Portal (SOS simulation disclaimer, voice/text report, IndexedDB offline draft & report tracker).
   - `/dashboard` — Command Center (KPI cards, cluster deduplication panel, live WebSocket `/ws/incidents`).
   - `/digital-twin` — Digital Twin City Simulation (3 saved scenarios dropdown, hydrology sliders, cascading road/hospital impacts).
   - `/satellite-lab` — Satellite & Aerial Vision (load synthetic `River Valley Inundation` tile → `Run Satellite Analysis`).
   - `/analytics` — Smart Analytics Dashboard (KPIs, scenario comparison tab, authenticated `Export CSV Report`).
   - `/resource-optimizer` — AI Dispatch Sandbox (baseline vs constrained optimization KPIs, dispatch map).
   - `/risk-lab` — Advanced Flood Simulation (presets, hydrological sliders, sector factor breakdown).
   - `/explainability` — Decision Insights & Auditability (5-factor rule attribution, What-If sensitivity tab).
5. *(Optional RBAC check)* Log out, log in with `volunteer@crisismind.org`, confirm landing on `/volunteer/dashboard` and automatic redirection away from `/digital-twin`.

---

## 4. Safety Checks & Known Limitations

- **Hostname Parity Rule:** Under Option 2 (`VITE_API_BASE_URL=http://127.0.0.1:8011`), always open the frontend via `127.0.0.1:5181` (not `localhost:5181`) so browser cookies and CSRF double-submit headers share the same host.
- **Dev Secret Key Notice:** Unless `CRISIS_SECRET_KEY` is explicitly exported, backend logs display the expected development default secret key warning (safe for local loopback academic demos only).
- **Academic Prototype Boundaries (Important for Jury / Viva Accuracy):**
  - **ML Flood Model (`LogisticRegression v1.0.0`):** Trained and evaluated on the synthetic 3,000-sample `synthetic_flood_benchmark.csv` dataset (`76.5%` holdout macro F1, `0.920` ROC-AUC); not calibrated against live meteorological gauges.
  - **Explainability Studio (`/explainability`):** Uses deterministic 5-factor heuristic weights (`100` max points) rather than SHAP on deep neural networks.
  - **Resource Optimization Routing:** Transit savings (e.g., `-370.3 km` detour delta) use Haversine great-circle distance multiplied by a `3.5x` flooded-bridge detour proxy rather than live road-network telemetry.
  - **Satellite Vision:** Runs 3-band RGB Visible Band Optical Water Segmentation (VBOWS) heuristic rather than calibrated multispectral SAR imagery.
  - **External API Fallbacks:** Gemini Vision/text extraction and Open-Meteo weather telemetry degrade gracefully to deterministic local fallbacks if offline or unkeyed.
