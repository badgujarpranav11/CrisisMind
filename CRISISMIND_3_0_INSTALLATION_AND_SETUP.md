# CRISISMIND 3.0 — INSTALLATION & SETUP GUIDE
## Local Development, Containerization & Operations Manual

**Project:** CrisisMind 3.0  
**Team:** ResQGrid (Pranav Badgujar, Swarangi Parab, Sanskruti Shinde, Vaishnavi Thamke)  
**Repository:** `C:\Users\prana\CrisisMind`  
**Git Branch:** `feature/crisismind-v2`  

---

## 1. System Requirements & Prerequisites

### Minimum Hardware Requirements
- **CPU:** Dual-core 2.0 GHz or higher (x86_64 or ARM64)
- **RAM:** 4 GB minimum (8 GB recommended for simultaneous Docker builds)
- **Disk Space:** 3 GB free disk space

### Software Prerequisites
- **Operating System:** Windows 10/11, macOS (12+), or Ubuntu Linux (20.04 LTS+)
- **Python:** Python 3.12+ (CPython runtime)
- **Node.js:** Node.js 20 LTS or higher with `npm`
- **Container Engine (Optional):** Docker Desktop (with Docker Compose v2)
- **Web Browser:** Modern Chromium-based browser (Chrome, Edge, Brave) or Firefox supporting Service Workers and IndexedDB

---

## 2. Environment Configuration

CrisisMind 3.0 provides configuration templates with safe defaults:

### 2.1 Backend Environment Configuration
In `backend/`, copy `.env.example` to `.env`:

```bash
cd backend
cp .env.example .env
```

**Key Backend Variables:**
```env
# Application Environment (development | production)
CRISIS_ENV=development

# Secret Key for JWT Signing (Must be 32+ characters in production)
CRISIS_SECRET_KEY=development-insecure-secret-key-change-in-production-min32chars

# Admin Master Key (for automated migrations and system health checks)
CRISIS_ADMIN_KEY=dev-admin-key-change-in-production

# Server Host and Port
PORT=8000
HOST=0.0.0.0

# CORS Allowed Origins (Comma-separated)
CRISIS_ALLOWED_ORIGINS=http://localhost:5173,http://localhost:8080,http://127.0.0.1:5173
```

### 2.2 Frontend Environment Configuration
In `frontend/`, copy `.env.example` to `.env`:

```bash
cd frontend
cp .env.example .env
```

**Key Frontend Variables:**
```env
# Backend API Base URL (Leave empty or '/' for same-origin reverse-proxy deployment)
VITE_API_BASE_URL=http://localhost:8000

# Backend WebSocket URL (Leave empty for automatic protocol derivation)
VITE_WS_URL=ws://localhost:8000/ws
```

---

## 3. Local Standalone Setup (Native Development)

### 3.1 Backend Setup (FastAPI)

1. Open a terminal and navigate to the project directory:
   ```bash
   cd C:\Users\prana\CrisisMind
   ```

2. Create and activate a Python virtual environment:
   ```bash
   # Windows (PowerShell)
   python -m venv backend/venv
   .\backend\venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv backend/venv
   source backend/venv/bin/activate
   ```

3. Install backend dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

4. Start the FastAPI development server:
   ```bash
   cd backend
   python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```
   *The backend will be live at `http://localhost:8000`. Swagger documentation is available at `http://localhost:8000/docs`.*

---

### 3.2 Frontend Setup (React 19 + Vite)

1. Open a second terminal and navigate to the frontend directory:
   ```bash
   cd C:\Users\prana\CrisisMind\frontend
   ```

2. Install npm dependencies:
   ```bash
   npm install
   ```

3. Start the Vite development server:
   ```bash
   npm run dev
   ```
   *The frontend will be live at `http://localhost:5173`.*

---

## 4. One-Click Startup Scripts (Windows)

For rapid demonstration and testing without managing separate terminal windows, CrisisMind 3.0 provides dedicated Windows launcher scripts in the repository root:

- **PowerShell Launcher:**
  ```powershell
  .\start_crisismind.ps1
  ```
  *Launches both backend and frontend servers in managed background jobs, monitors port availability, and automatically opens `http://localhost:5173` in your default browser.*

- **Batch Launcher:**
  ```cmd
  start_crisismind.bat
  ```
  *Launches backend and frontend in separate command windows.*

- **Graceful Shutdown:**
  ```cmd
  stop_crisismind.bat
  ```
  *Terminates all running Uvicorn and Vite processes cleanly.*

---

## 5. Containerized Production Deployment (Docker Compose)

For isolated, production-grade deployment matching enterprise environments:

1. Ensure Docker Desktop is running.
2. From the repository root, build and start all containers:
   ```bash
   docker compose up -d --build
   ```

3. Inspect running containers:
   ```bash
   docker compose ps
   ```

4. Verify services:
   - **Frontend Application (Nginx SPA):** `http://localhost:8080`
   - **Backend API (Internal Port 8000 via Proxy):** `http://localhost:8080/api`
   - **Backend Direct API Docs:** `http://localhost:8000/docs`
   - **Healthcheck Probe:** `http://localhost:8080/api/v3/monitoring/health`

5. Stop containers:
   ```bash
   docker compose down
   ```

---

## 6. Database Operations & Backup Procedures

### 6.1 Creating an Online Backup
Run the zero-downtime backup script (operates while server is running):
```bash
python backend/scripts/backup_db.py
```
- Output: Creates a timestamped `.db` file in `backend/backups/` (e.g., `crisismind_backup_20261102_183700.db`) alongside a `.sha256` checksum file.
- Automatic retention: Backups older than 7 days are automatically purged.

### 6.2 Verifying Backup Integrity (Dry-Run)
To verify a backup file without modifying the production database:
```bash
python backend/scripts/restore_db.py --backup backend/backups/crisismind_backup_20261102_183700.db --verify-only
```

### 6.3 Restoring from Backup
To safely restore the database from an archive:
```bash
python backend/scripts/restore_db.py --backup backend/backups/crisismind_backup_20261102_183700.db --force
```

---

## 7. Troubleshooting & Common Issues

| Symptom | Root Cause | Resolution |
| :--- | :--- | :--- |
| **Port 8000 / 5173 Already in Use** | Orphaned previous server process | Run `.\stop_crisismind.bat` or kill via PowerShell: `Get-Process python, node \| Stop-Process` |
| **PWA Shows Stale Version** | Service worker cached old bundle | In Chrome DevTools, open **Application** $\rightarrow$ **Service Workers** $\rightarrow$ Click **Unregister** and refresh |
| **Windows EPERM on `.git/index.lock`** | Windows file lock contention | Ensure no external Git GUI or background indexer has `.git` open |
| **Blank Page on Localhost** | Hardcoded API URL mismatch | Confirm `frontend/.env` has `VITE_API_BASE_URL=http://localhost:8000` |
| **Pytest Fails with Lifespan Error** | Async loop threadlock in tests | Router tests invoke endpoints directly via TestClient or native function calls |

---
*Verified against CrisisMind 3.0 codebase, November 2026.*

