Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "       CRISIS MIND - EMERGENCY DECISION SUPPORT        " -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host ""

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

# 1. Start FastAPI Backend
Write-Host "[1/2] Starting FastAPI Backend on http://127.0.0.1:8000..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root'; .\backend\venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir backend --reload"

# 2. Start Vite Frontend
Write-Host "[2/2] Starting Vite Frontend on http://127.0.0.1:5173..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$Root\frontend'; npm run dev -- --host 127.0.0.1 --port 5173"

Write-Host ""
Write-Host "Both services are launching in separate windows." -ForegroundColor Green
Write-Host ""
Write-Host "Quick Links:" -ForegroundColor White
Write-Host "  Citizen Emergency Portal : http://localhost:5173/report" -ForegroundColor Cyan
Write-Host "  Tactical Command Center  : http://localhost:5173/dashboard" -ForegroundColor Cyan
Write-Host "  Responder Login         : http://localhost:5173/login" -ForegroundColor Cyan
Write-Host "  Volunteer Registration  : http://localhost:5173/volunteer/register" -ForegroundColor Cyan
Write-Host "  Volunteer Console       : http://localhost:5173/volunteer/dashboard" -ForegroundColor Cyan
Write-Host "  Backend API Docs        : http://127.0.0.1:8000/docs" -ForegroundColor Cyan
Write-Host ""
Write-Host "Demo Credentials:" -ForegroundColor White
Write-Host "  Responder : responder@crisismind.org / Emergency2026!" -ForegroundColor Gray
Write-Host "  Commander : commander@crisismind.org / Emergency2026!" -ForegroundColor Gray
Write-Host "========================================================" -ForegroundColor Cyan
