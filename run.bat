@echo off
title CrisisMind Launcher
echo ===================================================
echo             Starting CrisisMind Platform
echo ===================================================
echo.

:: 1. Launch Backend in a dedicated window
echo [1/3] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "CrisisMind Backend (FastAPI)" cmd /k "cd /d "%~dp0backend" && .\venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000"

:: 2. Launch Frontend in a dedicated window
echo [2/3] Starting Vite Frontend on http://localhost:5173 ...
start "CrisisMind Frontend (Vite)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

:: 3. Wait for servers to initialize
echo [3/3] Waiting for servers to initialize (4 seconds)...
timeout /t 4 /nobreak >nul

echo.
echo Opening CrisisMind in your browser...
start http://localhost:5173

echo.
echo ===================================================
echo   CrisisMind is now running!
echo   * Keep the two opened terminal windows OPEN.
echo   * To stop everything, close those two windows.
echo ===================================================
echo.
pause

