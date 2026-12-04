param(
    [switch]$Restart,
    [ValidateRange(1, 65535)][int]$Port = 8000
)
$ErrorActionPreference = 'Stop'
$loccvRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$loccvPython = Join-Path $loccvRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $loccvPython)) {
    throw 'Missing .venv. Follow README.md to install the backend first.'
}
$loccvListeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
foreach ($loccvOwnerId in @($loccvListeners.OwningProcess | Select-Object -Unique)) {
    $loccvProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $loccvOwnerId"
    $loccvCommand = [string]$loccvProcess.CommandLine
    # Only manage this repository's backend; never stop an unrelated port owner.
    if ($loccvCommand -notmatch [regex]::Escape($loccvPython) -or
        $loccvCommand -notmatch '-m\s+uvicorn\s+backend\.main:app(?:\s|$)') {
        throw "Port $Port belongs to another process (PID $loccvOwnerId). Choose another -Port or inspect it manually."
    }
    if (-not $Restart) {
        Write-Host "LOCCV backend is already running (PID $loccvOwnerId). Open http://127.0.0.1:$Port"
        Write-Host 'To reload code or .env, run: .\scripts\start_backend.ps1 -Restart'
        return
    }
    Stop-Process -Id $loccvOwnerId -ErrorAction Stop
    Write-Host "Stopped LOCCV backend PID $loccvOwnerId."
}
if ($loccvListeners.Count) {
    $loccvDeadline = (Get-Date).AddSeconds(5)
    while (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
        if ((Get-Date) -ge $loccvDeadline) { throw "Port $Port is still occupied. Retry after the previous backend exits." }
        Start-Sleep -Milliseconds 200
    }
}
Push-Location -LiteralPath $loccvRoot
try {
    $env:APP_ENV = 'development'
    $env:LOCCV_LOCAL_MODE = 'true'
    $env:DATABASE_URL = 'sqlite:///./loccv.db'
    & $loccvPython -m alembic upgrade head
    if ($LASTEXITCODE -ne 0) { throw 'Local database migration failed.' }
    & $loccvPython -m backend.seed
    if ($LASTEXITCODE -ne 0) { throw 'Local sample data could not be loaded.' }
    Write-Host "Starting LOCCV at http://127.0.0.1:$Port. Keep this terminal open; Ctrl+C stops it."
    & $loccvPython -m uvicorn backend.main:app --host 127.0.0.1 --port $Port --no-access-log
    if ($LASTEXITCODE -ne 0) { throw "Backend exited with code $LASTEXITCODE." }
} finally { Pop-Location }
