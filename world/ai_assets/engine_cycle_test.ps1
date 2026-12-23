# engine_cycle_test.ps1 - unload/load cycle test with a native-layer check.
#
# Background: the film cycle stops the model engine, generates meshes, and
# starts the engine again. The wake-up turn after the cycle needs the model
# ready for the agent. The agent reads the app's native instance layer
# (GET /api/native), not the runtime bridge. The old cycle scripts drove
# only the runtime bridge, so the two layers disagreed: the engine held the
# model in RAM, but the agent saw no ready model.
#
# This script runs the cycle in one of three modes and ends with a check of
# the native layer:
#   -Mode bridge : stop and start through the runtime bridge (the old way).
#                  Expected result: the native layer has no ready model.
#   -Mode host   : unload and load through the app host API (the new way).
#                  Expected result: the native layer is ready.
#   -Mode both   : run the bridge cycle, then the host cycle.
#
# The script exits 0 only when the host path leaves the native layer ready.
#
# Run:  powershell -File engine_cycle_test.ps1 -Mode both
# Log:  engine_cycle_test_log.txt next to this script.

param(
    [ValidateSet('bridge','host','both')]
    [string]$Mode = 'both',
    [string]$Model = 'qwen4-35b-a3b-gsq-rco-iq3_xxs-abliterated',
    [int]$HostPortHint = 47831
)

$ErrorActionPreference = 'Continue'
$Assets = 'X:\film-project\world\ai_assets'
$Log = Join-Path $Assets 'engine_cycle_test_log.txt'
$ErrLog = Join-Path $Assets 'engine_cycle_test_err.txt'
$Bridge = 'X:\New folder\Strata\control\python\python.exe'
$Ctrl = 'X:\New folder\Strata\control'

function Write-Log([string]$text) {
    "$(Get-Date -Format 'HH:mm:ss') $text" | Out-File $Log -Append -Encoding utf8
}

function Invoke-Bridge([string]$json) {
    Push-Location $Ctrl
    $out = $json | & $Bridge -m strata_control.management 2>> $ErrLog | Out-String
    $code = $LASTEXITCODE
    Pop-Location
    if (-not $out.Trim() -or $code -ne 0) { return $null }
    try { return ($out | ConvertFrom-Json) } catch { return $null }
}

function Get-EngineState {
    return Invoke-Bridge '{"schema_version":1,"action":"runtime.status","profile":"app-1","params":{}}'
}

function Find-HostPort([int]$hint) {
    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:$hint/api/native" -Method GET -TimeoutSec 10
        return $hint
    } catch { }
    $nodes = Get-CimInstance Win32_Process -Filter "Name='node.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*index.mjs*' }
    foreach ($n in $nodes) {
        $conn = Get-NetTCPConnection -OwningProcess $n.ProcessId -State Listen -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if (-not $conn) { continue }
        try {
            $null = Invoke-RestMethod -Uri "http://127.0.0.1:$($conn.LocalPort)/api/native" -Method GET -TimeoutSec 10
            return $conn.LocalPort
        } catch { }
    }
    return $null
}

function Get-NativeState([int]$port) {
    try { return Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/native" -Method GET -TimeoutSec 30 }
    catch { return $null }
}

function Get-ModelInstance($state, [string]$model) {
    if (-not $state) { return $null }
    return @($state.instances) | Where-Object { $_.model -eq $model } | Select-Object -First 1
}

function Get-ReadyInstance($state, [string]$model) {
    if (-not $state) { return $null }
    return @($state.instances) | Where-Object { $_.model -eq $model -and $_.status -eq 'ready' } | Select-Object -First 1
}

function Test-Tcp([string]$targetHost, [int]$port) {
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $tcp.Connect($targetHost, $port)
        return $true
    } catch {
        return $false
    } finally {
        $tcp.Close()
    }
}

function Get-EngineRamGB {
    $procs = Get-Process -Name 'strata','strata-vision' -ErrorAction SilentlyContinue
    if (-not $procs) { return 0.0 }
    $sum = ($procs | Measure-Object WorkingSet64 -Sum).Sum
    return [math]::Round($sum / 1GB, 2)
}

function Get-GpuUsedMB {
    $out = & nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null
    $val = 0
    foreach ($line in @($out)) {
        $n = 0
        $text = ($line | Out-String).Trim()
        if ([int]::TryParse($text, [ref]$n) -and $n -gt $val) { $val = $n }
    }
    return $val
}

function Stop-BridgeEngine {
    # Stop through the runtime bridge. The drain waits up to 240 s so the
    # response that launched this script can finish first.
    $stopPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.stop.plan","profile":"app-1","params":{}}'
    if (-not $stopPlan) { return $false }
    $ownerId = $stopPlan.plan.owner_id
    $instanceId = $stopPlan.plan.instance_id
    if (-not $ownerId) {
        Write-Log 'bridge stop: the stop plan returned no owner id.'
        return $false
    }
    $stopJson = '{"schema_version":1,"action":"runtime.stop","profile":"app-1","params":{"wait_s":240,"if_owner_id":"' + $ownerId + '","if_instance_id":"' + $instanceId + '"}}'
    $stopRes = Invoke-Bridge $stopJson
    Write-Log "bridge stop result: ok=$($stopRes.ok) state=$($stopRes.state)"
    return ($stopRes -and $stopRes.ok -and $stopRes.state -eq 'stopped')
}

function Start-BridgeEngine {
    $startPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.start.plan","profile":"app-1","params":{"shutdown_timeout_s":90}}'
    $rev = $startPlan.plan.launch.profile_revision
    $sha = $startPlan.plan.source_sha256
    if ($rev -and $sha) {
        $startJson = '{"schema_version":1,"action":"runtime.start","profile":"app-1","params":{"wait_s":900,"shutdown_timeout_s":90,"if_profile_revision":"' + $rev + '","if_source_sha256":"' + $sha + '"}}'
    } else {
        Write-Log 'bridge start: no revision/sha from the plan; starting without guards.'
        $startJson = '{"schema_version":1,"action":"runtime.start","profile":"app-1","params":{"wait_s":900,"shutdown_timeout_s":90}}'
    }
    $startRes = Invoke-Bridge $startJson
    Write-Log "bridge start result: ok=$($startRes.ok) state=$($startRes.state)"
    return ($startRes -and $startRes.ok)
}

function Confirm-RuntimeStopped {
    $deadline = (Get-Date).AddSeconds(120)
    while ((Get-Date) -lt $deadline) {
        $st = Get-EngineState
        if ($st -and $st.state -eq 'stopped') { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}

function Confirm-RuntimeReady {
    $deadline = (Get-Date).AddSeconds(420)
    while ((Get-Date) -lt $deadline) {
        $st = Get-EngineState
        if ($st -and $st.state -eq 'ready') { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}

function Confirm-EngineProcessesGone {
    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $deadline) {
        if (-not (Get-Process -Name 'strata' -ErrorAction SilentlyContinue)) { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}

# Native-layer wait: a ready instance for the model, TCP to its port, twice.
function Confirm-NativeReady([int]$port, [string]$model, [int]$waitSec) {
    $deadline = (Get-Date).AddSeconds($waitSec)
    $streak = 0
    while ((Get-Date) -lt $deadline) {
        $state = Get-NativeState $port
        $inst = Get-ReadyInstance $state $model
        $tcpOk = $false
        if ($inst -and $inst.port) { $tcpOk = Test-Tcp '127.0.0.1' ([int]$inst.port) }
        if ($inst -and $tcpOk) {
            $streak++
            if ($streak -ge 2) { return $true }
        } else {
            $streak = 0
        }
        Start-Sleep -Seconds 5
    }
    return $false
}

function Dump-NativeInstances([int]$port) {
    $state = Get-NativeState $port
    if (-not $state) { Write-Log 'native state: the host did not answer.'; return }
    $list = @($state.instances)
    if ($list.Count -eq 0) { Write-Log 'native state: no instances.'; return }
    foreach ($i in $list) {
        Write-Log "native instance $($i.id) model=$($i.model) status=$($i.status) port=$($i.port) profile=$($i.profile) error=$($i.error)"
    }
}

"=== engine cycle test start $(Get-Date -Format o), mode=$Mode ===" | Out-File $Log -Encoding utf8

# 0. Find the app host.
$hostPort = Find-HostPort $HostPortHint
if (-not $hostPort) {
    Write-Log 'FATAL: the app host did not answer.'
    "=== engine cycle test end: no host ===" | Out-File $Log -Append -Encoding utf8
    exit 2
}
Write-Log "host port $hostPort"

# 1. Baseline: the native layer must show a ready instance before the test.
$state0 = Get-NativeState $hostPort
$baseReady = Get-ReadyInstance $state0 $Model
if (-not $baseReady) {
    Write-Log "FATAL: no ready native instance for $Model before the test."
    Dump-NativeInstances $hostPort
    "=== engine cycle test end: no baseline ===" | Out-File $Log -Append -Encoding utf8
    exit 2
}
Write-Log "baseline: instance $($baseReady.id) ready on port $($baseReady.port), engine RAM $(Get-EngineRamGB) GB, GPU $(Get-GpuUsedMB) MB"

$bridgeReady = $null   # native-layer verdict for the bridge cycle
$hostReady = $null     # native-layer verdict for the host cycle

# ---------------------------------------------------------------- bridge cycle
if ($Mode -eq 'bridge' -or $Mode -eq 'both') {
    Write-Log '--- bridge cycle: stop and start through the runtime bridge ---'

    # Unload through the bridge.
    $stopped = Stop-BridgeEngine
    if (-not $stopped) { $stopped = Confirm-RuntimeStopped }
    $runtimeStopped = Confirm-RuntimeStopped
    Write-Log "bridge cycle: runtime stopped confirmed: $runtimeStopped"
    $procsGone = Confirm-EngineProcessesGone
    Write-Log "bridge cycle: engine processes gone: $procsGone"
    Write-Log "bridge cycle after unload: engine RAM $(Get-EngineRamGB) GB, GPU $(Get-GpuUsedMB) MB"

    # Load through the bridge.
    $started = Start-BridgeEngine
    $runtimeReady = Confirm-RuntimeReady
    Write-Log "bridge cycle: runtime ready confirmed: $runtimeReady"

    # The symptom check: does the native layer see a ready model?
    $bridgeReady = Confirm-NativeReady $hostPort $Model 120
    Write-Log "bridge cycle: native layer ready for the agent: $bridgeReady"
    Write-Log "bridge cycle after load: engine RAM $(Get-EngineRamGB) GB"
    Dump-NativeInstances $hostPort
}

# ------------------------------------------------------------------ host cycle
if ($Mode -eq 'host' -or $Mode -eq 'both') {
    Write-Log '--- host cycle: unload and load through the app host API ---'

    # Unload through the host API. Retry while the launching turn still runs.
    $state = Get-NativeState $hostPort
    $inst = Get-ModelInstance $state $Model
    if ($inst) {
        $deadline = (Get-Date).AddSeconds(300)
        $unloaded = $false
        while ((Get-Date) -lt $deadline -and -not $unloaded) {
            try {
                $null = Invoke-RestMethod -Uri "http://127.0.0.1:$hostPort/api/native/instances/$($inst.id)/unload" -Method POST -TimeoutSec 200
                $unloaded = $true
            } catch {
                $code = 0
                try { $code = [int]$_.Exception.Response.StatusCode } catch { }
                # The host's error text travels in the response body, which
                # PowerShell exposes as ErrorDetails.Message, not as the
                # exception message. Read both.
                $msg = [string]$_.Exception.Message + ' ' + [string]$_.ErrorDetails.Message
                if ($msg -match 'no longer loaded') {
                    $unloaded = $true   # already gone: nothing to unload
                    break
                }
                if ($code -eq 409 -or $msg -match 'Finish or cancel') {
                    Write-Log 'host unload: waiting for in-flight requests to finish.'
                    Start-Sleep -Seconds 5
                } else {
                    Write-Log "host unload failed (status $code): $msg"
                    break
                }
            }
        }
        Write-Log "host cycle: host unload done: $unloaded"
    } else {
        Write-Log 'host cycle: no native instance to unload.'
    }

    # Make sure the engine is really stopped; fall back to the bridge stop.
    if (-not $unloaded -or -not (Confirm-RuntimeStopped)) {
        $ok = Stop-BridgeEngine
        Write-Log "host cycle: fallback bridge stop: $ok"
    }
    $runtimeStopped = Confirm-RuntimeStopped
    Write-Log "host cycle: runtime stopped confirmed: $runtimeStopped"
    $procsGone = Confirm-EngineProcessesGone
    Write-Log "host cycle: engine processes gone: $procsGone"
    Write-Log "host cycle after unload: engine RAM $(Get-EngineRamGB) GB, GPU $(Get-GpuUsedMB) MB"

    # Load through the host API. The job runs in the app; poll the native layer.
    $body = @{
        kind = 'load'
        args = @{ model = $Model; resourceProfile = 'performance'; vision = 'yes' }
    } | ConvertTo-Json -Depth 5
    try {
        $job = Invoke-RestMethod -Uri "http://127.0.0.1:$hostPort/api/native/operations" -Method POST -Body $body -ContentType 'application/json' -TimeoutSec 60
        Write-Log "host cycle: load job accepted: $($job | ConvertTo-Json -Depth 4 -Compress)"
    } catch {
        Write-Log "host cycle: load refused: $($_.Exception.Message)"
    }
    $runtimeReady = Confirm-RuntimeReady
    Write-Log "host cycle: runtime ready confirmed: $runtimeReady"

    # The agent's view must be ready too.
    $hostReady = Confirm-NativeReady $hostPort $Model 300
    Write-Log "host cycle: native layer ready for the agent: $hostReady"
    Write-Log "host cycle after load: engine RAM $(Get-EngineRamGB) GB"
    Dump-NativeInstances $hostPort
}

# ------------------------------------------------------------------- verdict
Write-Log '--- verdict ---'
if ($null -ne $bridgeReady) { Write-Log "bridge cycle native ready: $bridgeReady (expected False: the old way loses the native layer)" }
if ($null -ne $hostReady) { Write-Log "host cycle native ready: $hostReady (expected True: the new way keeps the layers in sync)" }

if ($Mode -eq 'bridge') {
    "=== engine cycle test end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    if ($bridgeReady) { exit 0 } else { exit 1 }
}
"=== engine cycle test end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
if ($hostReady) { exit 0 } else { exit 1 }