<#
.SYNOPSIS
    CrisisMind 3.0 + 3.1 Unified PowerShell Launcher.

.DESCRIPTION
    Starts all three local services in separate PowerShell windows from any working directory:
      1. CrisisMind 3.0 Production Backend (port 8000)
      2. CrisisMind 3.1 Research Backend   (port 8031)
      3. CrisisMind Vite React Frontend    (port 5173)

    Verifies health endpoints and frontend HTTP availability, detects occupied ports
    without killing unrelated processes, and supports safe shutdown of only the
    processes started by this launcher via -Stop.

.EXAMPLE
    .\START_CRISISMIND_3_1.ps1

.EXAMPLE
    .\START_CRISISMIND_3_1.ps1 -Stop
#>
[CmdletBinding()]
param(
    [switch]$Stop,
    [int]$TimeoutSeconds = 30
)

$ErrorActionPreference = "Stop"

$RepoRoot = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
$PidStateFile = Join-Path $env:TEMP "crisismind_3_1_launcher_pids.json"

$VenvPython = Join-Path $RepoRoot "backend\venv\Scripts\python.exe"
$MainBackend = Join-Path $RepoRoot "backend\main.py"
$ResearchBackend = Join-Path $RepoRoot "backend\research_app_v31.py"
$FrontendDir = Join-Path $RepoRoot "frontend"
$FrontendPkg = Join-Path $FrontendDir "package.json"
$FrontendResearchHtml = Join-Path $FrontendDir "research_v31.html"
$FrontendNodeModules = Join-Path $FrontendDir "node_modules"

function Test-PortInUse {
    param([int]$Port)
    $conn = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($conn) {
        $proc = Get-Process -Id $conn.OwningProcess -ErrorAction SilentlyContinue
        return [PSCustomObject]@{
            InUse       = $true
            Port        = $Port
            Pid         = $conn.OwningProcess
            ProcessName = if ($proc) { $proc.ProcessName } else { "unknown" }
        }
    }
    return [PSCustomObject]@{
        InUse       = $false
        Port        = $Port
        Pid         = $null
        ProcessName = $null
    }
}

function Stop-ProcessTreeSafe {
    param([int]$RootPid)
    $proc = Get-Process -Id $RootPid -ErrorAction SilentlyContinue
    if (-not $proc) {
        return $false
    }
    try {
        # Use taskkill /T /F only on the exact PID recorded by this launcher
        & taskkill.exe /PID $RootPid /T /F | Out-Null
        return $true
    }
    catch {
        Write-Warning "Failed to stop PID ${RootPid}: $_"
        return $false
    }
}

function Invoke-SafeShutdown {
    Write-Host "============================================================" -ForegroundColor Cyan
    Write-Host "  CrisisMind 3.1 - Safe Shutdown (Launcher Processes Only)  " -ForegroundColor Cyan
    Write-Host "============================================================" -ForegroundColor Cyan

    if (-not (Test-Path $PidStateFile)) {
        Write-Host "[INFO] No launcher PID state file found at $PidStateFile." -ForegroundColor Yellow
        Write-Host "       No launcher-managed processes to stop." -ForegroundColor Yellow
        return
    }

    try {
        $state = Get-Content -Path $PidStateFile -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    catch {
        Write-Host "[ERROR] Could not read PID state file ($PidStateFile): $_" -ForegroundColor Red
        return
    }

    $stoppedCount = 0
    foreach ($entry in $state.services) {
        $svcPid = [int]$entry.pid
        $svcName = $entry.name
        $alive = Get-Process -Id $svcPid -ErrorAction SilentlyContinue
        if ($alive) {
            Write-Host "[STOP] Stopping $svcName (PID $svcPid)..." -ForegroundColor Yellow
            if (Stop-ProcessTreeSafe -RootPid $svcPid) {
                $stoppedCount++
                Write-Host "       Stopped $svcName (PID $svcPid)." -ForegroundColor Green
            }
        }
        else {
            Write-Host "[SKIP] $svcName (PID $svcPid) is no longer running." -ForegroundColor DarkGray
        }
    }

    Remove-Item -Path $PidStateFile -Force -ErrorAction SilentlyContinue
    Write-Host "[DONE] Safe shutdown complete. Stopped $stoppedCount launcher-managed process(es)." -ForegroundColor Green
}

function Wait-HttpOk {
    param(
        [string]$Url,
        [int]$TimeoutSec
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSec)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 3
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 400) {
                return [PSCustomObject]@{
                    Ok         = $true
                    StatusCode = $resp.StatusCode
                    Body       = $resp.Content
                    Error      = $null
                }
            }
        }
        catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return [PSCustomObject]@{
        Ok         = $false
        StatusCode = $null
        Body       = $null
        Error      = "Timed out after ${TimeoutSec}s waiting for $Url"
    }
}

if ($Stop) {
    Invoke-SafeShutdown
    exit 0
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  CrisisMind 3.0 + 3.1 - Unified Startup Launcher           " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Repository Root : $RepoRoot" -ForegroundColor Gray
Write-Host ""

# 1. Validate required files and dependencies
$requiredPaths = @(
    @{ Path = $VenvPython; Label = "Backend Python venv (backend\venv\Scripts\python.exe)" },
    @{ Path = $MainBackend; Label = "CrisisMind 3.0 Backend (backend\main.py)" },
    @{ Path = $ResearchBackend; Label = "CrisisMind 3.1 Research Backend (backend\research_app_v31.py)" },
    @{ Path = $FrontendPkg; Label = "Frontend package.json (frontend\package.json)" },
    @{ Path = $FrontendResearchHtml; Label = "Research Dashboard Entry (frontend\research_v31.html)" },
    @{ Path = $FrontendNodeModules; Label = "Frontend node_modules (run npm.cmd install in frontend if missing)" }
)

$missing = @()
foreach ($item in $requiredPaths) {
    if (-not (Test-Path $item.Path)) {
        $missing += $item.Label
    }
}

$npmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    $missing += "npm.cmd (Node.js / npm not found in PATH)"
}

if ($missing.Count -gt 0) {
    Write-Host "[ERROR] Pre-flight file/dependency check failed:" -ForegroundColor Red
    foreach ($m in $missing) {
        Write-Host "  - Missing: $m" -ForegroundColor Red
    }
    exit 1
}

# Verify core Python packages inside backend\venv
try {
    & $VenvPython -c "import fastapi, uvicorn" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "fastapi or uvicorn import failed"
    }
}
catch {
    Write-Host "[ERROR] Required Python packages (fastapi, uvicorn) are missing in $VenvPython." -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Pre-flight checks passed (venv Python, npm.cmd, entrypoints, dependencies)." -ForegroundColor Green
Write-Host ""

# 2. Check port availability without killing unrelated processes
$portsToCheck = @(
    @{ Port = 8000; Service = "CrisisMind 3.0 Backend" },
    @{ Port = 8031; Service = "CrisisMind 3.1 Research Backend" },
    @{ Port = 5173; Service = "CrisisMind Vite Frontend" }
)

$occupiedPorts = @()
foreach ($p in $portsToCheck) {
    $status = Test-PortInUse -Port $p.Port
    if ($status.InUse) {
        $occupiedPorts += $status
        Write-Host "[WARN] Port $($p.Port) ($($p.Service)) is already in use by PID $($status.Pid) ($($status.ProcessName))." -ForegroundColor Yellow
    }
    else {
        Write-Host "[OK] Port $($p.Port) ($($p.Service)) is available." -ForegroundColor Green
    }
}

if ($occupiedPorts.Count -gt 0) {
    Write-Host ""
    Write-Host "[BLOCKED] One or more required ports (8000, 8031, 5173) are already occupied." -ForegroundColor Red
    Write-Host "          Per safety rules, unrelated processes will NOT be killed automatically." -ForegroundColor Red
    Write-Host "          Free the occupied port(s) or run '.\START_CRISISMIND_3_1.ps1 -Stop' if launched earlier." -ForegroundColor Yellow
    exit 2
}

Write-Host ""

# 3. Launch each service in a separate PowerShell window
$launchedServices = @()

try {
    Write-Host "[1/3] Starting CrisisMind 3.0 Production Backend (port 8000)..." -ForegroundColor Yellow
    $cmd30 = "Set-Location -LiteralPath '$RepoRoot'; & '$VenvPython' -m uvicorn main:app --host 127.0.0.1 --port 8000 --app-dir backend"
    $proc30 = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd30) `
        -WorkingDirectory $RepoRoot `
        -PassThru
    $launchedServices += [PSCustomObject]@{ name = "CrisisMind 3.0 Backend (8000)"; port = 8000; pid = $proc30.Id }

    Write-Host "[2/3] Starting CrisisMind 3.1 Research Backend (port 8031)..." -ForegroundColor Yellow
    $cmd31 = "Set-Location -LiteralPath '$RepoRoot'; & '$VenvPython' -m uvicorn backend.research_app_v31:app --host 127.0.0.1 --port 8031"
    $proc31 = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd31) `
        -WorkingDirectory $RepoRoot `
        -PassThru
    $launchedServices += [PSCustomObject]@{ name = "CrisisMind 3.1 Research Backend (8031)"; port = 8031; pid = $proc31.Id }

    Write-Host "[3/3] Starting Vite React Frontend (port 5173)..." -ForegroundColor Yellow
    $cmdFe = "Set-Location -LiteralPath '$FrontendDir'; & npm.cmd run dev -- --host 127.0.0.1 --port 5173"
    $procFe = Start-Process -FilePath "powershell.exe" `
        -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmdFe) `
        -WorkingDirectory $FrontendDir `
        -PassThru
    $launchedServices += [PSCustomObject]@{ name = "CrisisMind Vite Frontend (5173)"; port = 5173; pid = $procFe.Id }

    # Persist only launcher-started PIDs for safe shutdown
    $statePayload = [PSCustomObject]@{
        started_at = (Get-Date).ToString("o")
        repo_root  = $RepoRoot
        services   = $launchedServices
    }
    $statePayload | ConvertTo-Json -Depth 4 | Set-Content -Path $PidStateFile -Encoding UTF8
}
catch {
    Write-Host "[ERROR] Failed to launch one or more services: $_" -ForegroundColor Red
    foreach ($svc in $launchedServices) {
        Stop-ProcessTreeSafe -RootPid $svc.pid | Out-Null
    }
    Remove-Item -Path $PidStateFile -Force -ErrorAction SilentlyContinue
    exit 1
}

Write-Host ""
Write-Host "Waiting for health checks (timeout: ${TimeoutSeconds}s)..." -ForegroundColor Cyan

# 4. Verify backend health endpoints & frontend HTTP availability
$health30 = Wait-HttpOk -Url "http://127.0.0.1:8000/health" -TimeoutSec $TimeoutSeconds
$health31 = Wait-HttpOk -Url "http://127.0.0.1:8031/api/v31/research/health" -TimeoutSec $TimeoutSeconds
$feMain   = Wait-HttpOk -Url "http://127.0.0.1:5173/" -TimeoutSec $TimeoutSeconds
$feRes    = Wait-HttpOk -Url "http://127.0.0.1:5173/research_v31.html" -TimeoutSec $TimeoutSeconds

$allOk = $true

if ($health30.Ok) {
    Write-Host "[OK] CrisisMind 3.0 Backend  : HTTP $($health30.StatusCode) (http://127.0.0.1:8000/health)" -ForegroundColor Green
}
else {
    Write-Host "[FAIL] CrisisMind 3.0 Backend : $($health30.Error)" -ForegroundColor Red
    $allOk = $false
}

if ($health31.Ok) {
    Write-Host "[OK] CrisisMind 3.1 Research : HTTP $($health31.StatusCode) (http://127.0.0.1:8031/api/v31/research/health)" -ForegroundColor Green
}
else {
    Write-Host "[FAIL] CrisisMind 3.1 Research: $($health31.Error)" -ForegroundColor Red
    $allOk = $false
}

if ($feMain.Ok -and $feRes.Ok) {
    Write-Host "[OK] Vite Frontend           : HTTP $($feMain.StatusCode) / $($feRes.StatusCode) (http://127.0.0.1:5173/)" -ForegroundColor Green
}
else {
    if (-not $feMain.Ok) { Write-Host "[FAIL] Vite Main Entry       : $($feMain.Error)" -ForegroundColor Red }
    if (-not $feRes.Ok)  { Write-Host "[FAIL] Vite Research Entry   : $($feRes.Error)" -ForegroundColor Red }
    $allOk = $false
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
if ($allOk) {
    Write-Host "  ALL SERVICES RUNNING                                      " -ForegroundColor Green
    Write-Host "  - CrisisMind 3.0 App        : http://127.0.0.1:5173/      " -ForegroundColor White
    Write-Host "  - CrisisMind 3.0 Docs       : http://127.0.0.1:8000/docs  " -ForegroundColor White
    Write-Host "  - CrisisMind 3.1 Research   : http://127.0.0.1:5173/research_v31.html" -ForegroundColor White
    Write-Host "  - CrisisMind 3.1 API Docs   : http://127.0.0.1:8031/docs  " -ForegroundColor White
    Write-Host "  - Safe Shutdown             : .\START_CRISISMIND_3_1.ps1 -Stop" -ForegroundColor Yellow
    Write-Host "============================================================" -ForegroundColor Cyan
    exit 0
}
else {
    Write-Host "  STARTUP INCOMPLETE - CHECK SERVICE WINDOWS FOR ERRORS     " -ForegroundColor Red
    Write-Host "  Run '.\START_CRISISMIND_3_1.ps1 -Stop' to stop launched windows." -ForegroundColor Yellow
    Write-Host "============================================================" -ForegroundColor Cyan
    exit 1
}
