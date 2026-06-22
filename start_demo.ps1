param(
    [string]$Scenario = "rf_drift",
    [string]$Chamber = "ALL",
    [string]$TargetChamber = "CH-01",
    [double]$Interval = 1.0,
    [int]$EquipmentSamples = 0,
    [int]$WaferMapSamples = 0,
    [int]$WaferMinSamples = 20,
    [switch]$AllowPartialWaferMap,
    [string]$RunId = "",
    [switch]$NoBuild,
    [switch]$ForceRestart
)

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$DashboardDir = Join-Path $Root "dashboard"
$LogDir = Join-Path $Root "logs\demo"
$PidFile = Join-Path $Root ".demo-pids.json"

New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

if ([string]::IsNullOrWhiteSpace($RunId)) {
    $RunId = "run_" + (Get-Date -Format "yyyyMMdd_HHmmss")
}

function Stop-PortOwner {
    param([int]$Port)
    $owners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
        Select-Object -ExpandProperty OwningProcess -Unique
    foreach ($ownerPid in $owners) {
        if ($ownerPid -and $ownerPid -ne $PID) {
            Write-Host "[demo] stopping existing process on port $Port (pid=$ownerPid)"
            Stop-Process -Id $ownerPid -Force -ErrorAction SilentlyContinue
        }
    }
}

function Wait-HttpOk {
    param(
        [string]$Url,
        [int]$TimeoutSeconds = 45
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
            if ($response.StatusCode -ge 200 -and $response.StatusCode -lt 500) {
                return $true
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    }
    return $false
}

function Start-DemoProcess {
    param(
        [string]$Name,
        [string]$FilePath,
        [string]$Arguments,
        [string]$WorkingDirectory
    )
    $stdout = Join-Path $LogDir "$Name.out.log"
    $stderr = Join-Path $LogDir "$Name.err.log"
    $process = Start-Process `
        -FilePath $FilePath `
        -ArgumentList $Arguments `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $stdout `
        -RedirectStandardError $stderr `
        -WindowStyle Hidden `
        -PassThru
    Write-Host "[demo] started $Name (pid=$($process.Id))"
    return @{
        name = $Name
        pid = $process.Id
        stdout = $stdout
        stderr = $stderr
        command = "$FilePath $Arguments"
    }
}

if (-not $NoBuild) {
    Write-Host "[demo] building dashboard..."
    Push-Location $DashboardDir
    try {
        npm run build
    } finally {
        Pop-Location
    }
}

if ($ForceRestart) {
    Stop-PortOwner -Port 8000
    Start-Sleep -Seconds 1
}

$started = @()

$started += Start-DemoProcess `
    -Name "api_server" `
    -FilePath "python" `
    -Arguments "api_server.py" `
    -WorkingDirectory $Root

if (-not (Wait-HttpOk -Url "http://localhost:8000/api/dataset/summary" -TimeoutSeconds 60)) {
    Write-Warning "[demo] API did not become ready in time. Check logs/demo/api_server.err.log"
}

$equipmentArgs = "simulators\equipment_simulator.py --scenario $Scenario --chamber $Chamber --target-chamber $TargetChamber --interval $Interval --samples $EquipmentSamples --run-id $RunId"
$started += Start-DemoProcess `
    -Name "equipment_simulator" `
    -FilePath "python" `
    -Arguments $equipmentArgs `
    -WorkingDirectory $Root

Start-Sleep -Seconds 3

$waferArgs = "simulators\wafermap_simulator.py --samples $WaferMapSamples --min-samples $WaferMinSamples --run-id $RunId"
if ($AllowPartialWaferMap) {
    $waferArgs = "$waferArgs --allow-partial-finalize"
}
$started += Start-DemoProcess `
    -Name "wafermap_simulator" `
    -FilePath "python" `
    -Arguments $waferArgs `
    -WorkingDirectory $Root

$state = @{
    started_at = (Get-Date).ToString("o")
    dashboard = "http://localhost:8000"
    run_id = $RunId
    scenario = $Scenario
    chamber = $Chamber
    target_chamber = $TargetChamber
    processes = $started
}
$state | ConvertTo-Json -Depth 5 | Set-Content -Path $PidFile -Encoding UTF8

Write-Host ""
Write-Host "[demo] ready: http://localhost:8000"
Write-Host "[demo] scenario=$Scenario target=$TargetChamber"
Write-Host "[demo] run_id=$RunId"
Write-Host "[demo] logs: $LogDir"
Write-Host "[demo] stop with: powershell -ExecutionPolicy Bypass -File .\stop_demo.ps1"
