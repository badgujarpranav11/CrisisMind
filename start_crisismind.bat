@echo off
echo ========================================================
echo          CRISIS MIND - EMERGENCY DECISION SUPPORT
echo ========================================================
echo.

cd /d "%~dp0"

echo [1/2] Launching FastAPI Backend on http://127.0.0.1:8000 ...
start "CrisisMind Backend (Port 8000)" cmd /k "backend\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir backend --reload"

echo [2/2] Launching Vite Frontend on http://127.0.0.1:5173 ...
start "CrisisMind Frontend (Port 5173)" cmd /k "cd frontend && npm run dev -- --host 127.0.0.1 --port 5173"

echo.
echo ========================================================
echo CrisisMind services launched in separate windows!
echo.
echo   Citizen Emergency Portal : http://localhost:5173/report
echo   Tactical Command Center  : http://localhost:5173/dashboard
echo   Responder Login         : http://localhost:5173/login
echo   Volunteer Registration  : http://localhost:5173/volunteer/register
echo   Volunteer Console       : http://localhost:5173/volunteer/dashboard
echo   Backend API Docs        : http://127.0.0.1:8000/docs
echo.
echo Demo Credentials:
echo   Username: responder@crisismind.org
echo   Password: Emergency2026!
echo ========================================================
pause
