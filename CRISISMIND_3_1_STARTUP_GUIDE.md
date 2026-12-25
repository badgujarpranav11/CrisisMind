# CrisisMind 3.1 — Startup & Operations Guide

This guide explains how to launch, verify, and safely shut down the combined **CrisisMind 3.0** (production/synthetic demo platform) and **CrisisMind 3.1** (isolated Nanded flood research dashboard) stack on Windows.

---

## 1. Service Architecture & Ports

| Service | Entrypoint | Port | Purpose |
| --- | --- | --- | --- |
| **CrisisMind 3.0 Backend** | `backend/main.py` (`--app-dir backend`) | `8000` | Production-style emergency intelligence API, auth, incidents, synthetic ML |
| **CrisisMind 3.1 Research Backend** | `backend/research_app_v31.py` | `8031` | Isolated read-only research API serving verified Nanded datasets and benchmarks |
| **Vite React Frontend** | `frontend/` (`npm.cmd run dev`) | `5173` | Serves CrisisMind 3.0 routes (`/`, `/citizen`, `/dashboard`) and Research Dashboard (`/research_v31.html`) |

---

## 2. Prerequisites

- Python virtual environment at `backend\venv\Scripts\python.exe` with `fastapi` and `uvicorn` installed.
- Node.js / `npm.cmd` installed and `frontend\node_modules` populated (`npm.cmd --prefix frontend install`).
- Ports `8000`, `8031`, and `5173` must be free before running the launcher.

---

## 3. Starting All Services (`START_CRISISMIND_3_1.ps1`)

Run from **any** working directory in PowerShell:

```powershell
.\START_CRISISMIND_3_1.ps1
```

### What the launcher does
1. Validates `backend\venv\Scripts\python.exe`, `npm.cmd`, entrypoints (`backend\main.py`, `backend\research_app_v31.py`, `frontend\research_v31.html`), `frontend\node_modules`, and `fastapi`/`uvicorn` imports.
2. Checks ports `8000`, `8031`, and `5173`. If any port is already occupied, it reports the owning PID and exits **without killing unrelated processes**.
3. Launches each of the three services in its own PowerShell window.
4. Polls health and HTTP endpoints until ready:
   - `http://127.0.0.1:8000/health`
   - `http://127.0.0.1:8031/api/v31/research/health`
   - `http://127.0.0.1:5173/` and `http://127.0.0.1:5173/research_v31.html`
5. Records only the PIDs started by the launcher in `%TEMP%\crisismind_3_1_launcher_pids.json`.

---

## 4. Accessing the Applications

- **CrisisMind 3.0 Citizen / Command UI:** `http://127.0.0.1:5173/`
- **CrisisMind 3.0 API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- **CrisisMind 3.1 Nanded Research Dashboard:** `http://127.0.0.1:5173/research_v31.html`
- **CrisisMind 3.1 Research API Docs (Swagger):** `http://127.0.0.1:8031/docs`

---

## 5. Safe Shutdown

To stop **only** the PowerShell service windows started by `START_CRISISMIND_3_1.ps1`:

```powershell
.\START_CRISISMIND_3_1.ps1 -Stop
```

Unrelated processes on the machine are never terminated.

---

## 6. Manual Single-Service Commands (Fallback)

```powershell
# 1. CrisisMind 3.0 Backend (from repo root)
.\backend\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir backend

# 2. CrisisMind 3.1 Research Backend (from repo root)
.\backend\venv\Scripts\python.exe -m uvicorn backend.research_app_v31:app --host 127.0.0.1 --port 8031

# 3. Frontend (from repo root)
npm.cmd --prefix frontend run dev -- --host 127.0.0.1 --port 5173
```
