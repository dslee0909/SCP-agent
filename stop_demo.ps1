param(
    [switch]$KeepLogs
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$PidFile = Join-Path $Root ".demo-pids.json"
$LogDir = Join-Path $Root "logs\demo"

if (-not (Test-Path $PidFile)) {
    Write-Host "[demo] no .demo-pids.json found. Nothing to stop."
    return
}

$state = Get-Content -Path $PidFile -Raw | ConvertFrom-Json
$processes = @($state.processes)

foreach ($item in $processes) {
    $pidValue = [int]$item.pid
    $name = [string]$item.name
    $process = Get-Process -Id $pidValue -ErrorAction SilentlyContinue
    if ($process) {
        Write-Host "[demo] stopping $name (pid=$pidValue)"
        Stop-Process -Id $pidValue -Force -ErrorAction SilentlyContinue
    } else {
        Write-Host "[demo] $name already stopped (pid=$pidValue)"
    }
}

Remove-Item -Path $PidFile -Force -ErrorAction SilentlyContinue

if (-not $KeepLogs -and (Test-Path $LogDir)) {
    Write-Host "[demo] logs kept at $LogDir"
}

Write-Host "[demo] stopped."
