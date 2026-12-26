[CmdletBinding()]
param(
    [string]$ApiBaseUrl = "http://127.0.0.1:8000",
    [string]$FrontendBaseUrl = "http://127.0.0.1:5173",
    [switch]$RunFocusedTests,
    [switch]$BuildFrontend
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $Root ".venv\Scripts\python.exe"
$ApiBaseUrl = $ApiBaseUrl.TrimEnd("/")
$FrontendBaseUrl = $FrontendBaseUrl.TrimEnd("/")
$script:PassedChecks = [System.Collections.Generic.List[string]]::new()
$script:FailedChecks = [System.Collections.Generic.List[string]]::new()

function Invoke-FinAICheck {
    param(
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)][scriptblock]$Action
    )

    try {
        & $Action
        $script:PassedChecks.Add($Name)
        Write-Host "[PASS] $Name" -ForegroundColor Green
    } catch {
        $script:FailedChecks.Add("$Name - $($_.Exception.Message)")
        Write-Host "[FAIL] $Name - $($_.Exception.Message)" -ForegroundColor Red
    }
}

function Get-FinAIEndpoint {
    param([Parameter(Mandatory = $true)][string]$Path)
    return Invoke-RestMethod -Uri "$ApiBaseUrl$Path" -Method Get -TimeoutSec 8
}

Write-Host "FinAI local verification" -ForegroundColor Cyan
Write-Host "Repository: $Root"
Write-Host "API: $ApiBaseUrl"
Write-Host "Frontend: $FrontendBaseUrl"

Invoke-FinAICheck -Name "Backend health" -Action {
    $health = Get-FinAIEndpoint "/health"
    if ($health.status -ne "ok") { throw "Expected /health status=ok." }
}

Invoke-FinAICheck -Name "API root identity" -Action {
    $root = Get-FinAIEndpoint "/"
    if ($root.name -ne "FinAI") { throw "API root did not identify the FinAI application." }
}

Invoke-FinAICheck -Name "Model taxonomy contract" -Action {
    $catalogue = Get-FinAIEndpoint "/api/v1/models/taxonomy"
    if ($catalogue.catalogue_only -ne $true) { throw "Taxonomy must remain explicitly catalogue-only." }
    if (@($catalogue.categories).Count -ne 32) { throw "Expected 32 model technology categories." }
    if (@($catalogue.model_families).Count -lt 1) { throw "Model-family catalogue is empty." }
}

Invoke-FinAICheck -Name "AMIO deterministic route" -Action {
    $route = Get-FinAIEndpoint "/api/v1/models/amio/route?task=RISK_SIZING&profile=RECOMMENDED"
    if ($route.selected_engine -ne "DETERMINISTIC_RULE_ENGINE") { throw "Risk sizing did not select the deterministic engine." }
    if ($route.inference_performed -ne $false) { throw "Read-only route unexpectedly reports inference." }
    if ($route.live_trading_enabled -ne $false) { throw "Live trading must remain disabled." }
    if ($route.remote_data_consent_required -ne $false) { throw "Deterministic risk route must not require remote data consent." }
}

Invoke-FinAICheck -Name "Canonical model-selection route" -Action {
    $selection = Get-FinAIEndpoint "/api/v1/trading-intelligence/model-selection?task=RISK_SIZING&profile=BALANCED"
    if ($selection.selected_engine -ne "DETERMINISTIC_RULE_ENGINE") { throw "Canonical risk route is not deterministic." }
    if ($selection.live_trading_enabled -ne $false) { throw "Live trading must remain disabled." }
}

Invoke-FinAICheck -Name "Frontend HTTP response" -Action {
    $page = Invoke-WebRequest -Uri $FrontendBaseUrl -Method Get -TimeoutSec 8 -UseBasicParsing
    if ($page.StatusCode -ne 200) { throw "Frontend returned HTTP $($page.StatusCode)." }
}

if ($RunFocusedTests) {
    Invoke-FinAICheck -Name "Focused Python contract tests" -Action {
        if (-not (Test-Path $PythonExe)) { throw "Project virtual environment not found at $PythonExe." }
        & $PythonExe -m pytest -q tests/test_api_bootstrap.py tests/test_model_selection.py tests/test_task_model_selector.py tests/test_model_recommendation_api.py tests/test_amio.py tests/test_amio_api.py tests/test_multilingual_finance_chat.py
        if ($LASTEXITCODE -ne 0) { throw "Focused pytest run exited with code $LASTEXITCODE." }
    }
}

if ($BuildFrontend) {
    Invoke-FinAICheck -Name "Frontend TypeScript and production build" -Action {
        $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
        if (-not $npm) { throw "npm.cmd was not found on PATH." }
        Push-Location (Join-Path $Root "frontend")
        try {
            & $npm.Source run build
            if ($LASTEXITCODE -ne 0) { throw "Frontend build exited with code $LASTEXITCODE." }
        } finally {
            Pop-Location
        }
    }
}

Write-Host ""
Write-Host "Passed: $($script:PassedChecks.Count)  Failed: $($script:FailedChecks.Count)"
if ($script:FailedChecks.Count -gt 0) {
    $script:FailedChecks | ForEach-Object { Write-Host " - $_" -ForegroundColor Red }
    exit 1
}

Write-Host "All requested FinAI local checks passed." -ForegroundColor Green
exit 0
