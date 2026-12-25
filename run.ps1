Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "          Starting CrisisMind Platform             " -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

$root = $PSScriptRoot
$backendPath = Join-Path $root "backend"
$frontendPath = Join-Path $root "frontend"
$venvPython = Join-Path $backendPath "venv\Scripts\python.exe"

$pythonBin = if (Test-Path $venvPython) { $venvPython } else { "python" }

Write-Host "`n[1/3] Starting Backend (FastAPI on http://127.0.0.1:8000)..." -ForegroundColor Yellow
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", "Set-Location '$backendPath'; & '$pythonBin' -m uvicorn main:app --reload --host 127.0.0.1 --port 8000"

Write-Host "[2/3] Starting Frontend (Vite on http://localhost:5173)..." -ForegroundColor Yellow
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", "Set-Location '$frontendPath'; npm run dev"

Write-Host "[3/3] Waiting 4 seconds for services to boot..." -ForegroundColor Yellow
Start-Sleep -Seconds 4

Write-Host "`nOpening CrisisMind at http://localhost:5173 ..." -ForegroundColor Green
Start-Process "http://localhost:5173"

Write-Host "`n===================================================" -ForegroundColor Cyan
Write-Host "  CrisisMind is running in two separate windows!" -ForegroundColor Green
Write-Host "  Keep those windows open while using the app." -ForegroundColor White
Write-Host "  To stop everything, simply close those windows." -ForegroundColor White
Write-Host "===================================================" -ForegroundColor Cyan

