$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$Venv = Join-Path $Root ".venv"
$PythonExe = Join-Path $Venv "Scripts\python.exe"
$Frontend = Join-Path $Root "frontend"

Write-Host "FinAI local launcher (loopback only)" -ForegroundColor Cyan
Write-Host "Repository: $Root"

if (-not (Test-Path $PythonExe)) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.11 -m venv $Venv
        if ($LASTEXITCODE -ne 0) {
            if (Get-Command python -ErrorAction SilentlyContinue) {
                $version = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
                if ([version]$version -lt [version]"3.11") { throw "Python 3.11 or newer is required." }
                & python -m venv $Venv
                if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment." }
            } else { throw "Could not create the Python 3.11 virtual environment. Install Python 3.11 and retry." }
        }
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        $version = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
        if ([version]$version -lt [version]"3.11") { throw "Python 3.11 or newer is required." }
        & python -m venv $Venv
        if ($LASTEXITCODE -ne 0) { throw "Could not create the virtual environment." }
    } else {
        throw "Install Python 3.11 before launching FinAI."
    }
}

& $PythonExe -m pip install -r (Join-Path $Root "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Backend dependencies failed to install." }

$Npm = (Get-Command npm.cmd -ErrorAction SilentlyContinue).Source
if (-not $Npm) { throw "Node.js 20+ and npm.cmd are required." }
Push-Location $Frontend
try {
    & $Npm install
    if ($LASTEXITCODE -ne 0) { throw "Frontend dependencies failed to install." }
} finally {
    Pop-Location
}

$BackendReady = $false
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2
    $BackendReady = ($health.status -eq "ok")
} catch {}

if (-not $BackendReady) {
    $port = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($port) { throw "Port 8000 is occupied but FinAI health check failed. Stop the conflicting process and retry." }
    Start-Process -FilePath $PythonExe -ArgumentList @("-m","uvicorn","app.main:app","--host","127.0.0.1","--port","8000") -WorkingDirectory $Root -WindowStyle Minimized
}

$FrontendReady = $false
try {
    $page = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -TimeoutSec 2 -UseBasicParsing
    $FrontendReady = ($page.StatusCode -eq 200)
} catch {}

if (-not $FrontendReady) {
    $port = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
    if ($port) { throw "Port 5173 is occupied but the frontend is not responding. Stop the conflicting process and retry." }
    Start-Process -FilePath $Npm -ArgumentList @("run","dev","--","--host","127.0.0.1","--port","5173") -WorkingDirectory $Frontend -WindowStyle Minimized
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $page = Invoke-WebRequest -Uri "http://127.0.0.1:5173" -TimeoutSec 2 -UseBasicParsing
            if ($page.StatusCode -eq 200) { $FrontendReady = $true; break }
        } catch {}
        Start-Sleep -Seconds 1
    }
}

if ($FrontendReady) {
    Write-Host "Frontend ready: http://127.0.0.1:5173" -ForegroundColor Green
    Start-Process "http://127.0.0.1:5173"
} else {
    Write-Warning "Frontend did not become ready. Check the npm console and try http://127.0.0.1:5173."
}
if ($BackendReady) {
    Write-Host "Reusing local API: http://127.0.0.1:8000" -ForegroundColor Green
} else {
    Write-Host "API starting: http://127.0.0.1:8000" -ForegroundColor Yellow
}
Write-Host "API docs: http://127.0.0.1:8000/docs"
Write-Host "Safe demo only. No live bank, broker or market-data actions are enabled." -ForegroundColor Yellow
