# TripoSG cycle: unload the Strata engine, generate meshes, load it again.
#
# The local assistant model and TripoSG share one RTX 3070 (8 GB). The
# engine holds about 7.5 GB of GPU memory while serving, so the engine must
# stop before generation and load again after it. This script does all three
# steps in one background process, because the assistant that launches it is
# served by the engine it unloads.
#
# Why the app host API and not the runtime bridge: the agent and the app read
# the native instance layer (GET /api/native). A bridge-driven stop leaves
# that layer stale: the engine holds the model in RAM (39 GB measured on
# 2026-12-23), but the agent sees "Engine stopped" and no ready model, so the
# wake-up turn after the cycle fails. The host API keeps both layers in sync:
# unload removes the native instance, and load starts the engine and adopts
# it as ready. The runtime bridge remains as a fallback.
#
# Run:  powershell -File run_triposg_cycle.ps1
# Log:  cycle_log.txt (progress) and cycle_err.txt (raw stderr) next to it.

$ErrorActionPreference = 'Continue'
$Assets = 'X:\film-project\world\ai_assets'
$Log = Join-Path $Assets 'cycle_log.txt'
$ErrLog = Join-Path $Assets 'cycle_err.txt'
$Bridge = 'X:\New folder\Strata\control\python\python.exe'
$Ctrl = 'X:\New folder\Strata\control'
$Repo = 'X:\tools\triposg'
$Venv = 'X:\tools\triposg\.venv\Scripts\python.exe'
$Model = 'qwen4-35b-a3b-gsq-rco-iq3_xxs-abliterated'
$HostPortHint = 47831

function Write-Log([string]$text) {
    "$(Get-Date -Format 'HH:mm:ss') $text" | Out-File $Log -Append -Encoding utf8
}
function Write-Fatal([string]$text) {
    # No time prefix: wait_for_generation.ps1 looks for lines that start with FATAL.
    "FATAL: $text" | Out-File $Log -Append
}

function Invoke-Bridge([string]$json) {
    # strata_control is importable only from the control directory.
    Push-Location $Ctrl
    $out = $json | & $Bridge -m strata_control.management 2>> $ErrLog | Out-String
    $code = $LASTEXITCODE
    Pop-Location
    if (-not $out.Trim() -or $code -ne 0) { return $null }
    try { return ($out | ConvertFrom-Json) } catch { return $null }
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
    try { $tcp.Connect($targetHost, $port); return $true } catch { return $false } finally { $tcp.Close() }
}
function Get-EngineState {
    return Invoke-Bridge '{"schema_version":1,"action":"runtime.status","profile":"app-1","params":{}}'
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

function Confirm-EngineProcessesGone {
    $deadline = (Get-Date).AddSeconds(90)
    while ((Get-Date) -lt $deadline) {
        if (-not (Get-Process -Name 'strata' -ErrorAction SilentlyContinue)) { return $true }
        Start-Sleep -Seconds 5
    }
    return $false
}

function Stop-BridgeEngine {
    # Fallback stop through the runtime bridge. The drain waits up to 240 s
    # so the response that launched this script can finish first.
    $stopPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.stop.plan","profile":"app-1","params":{}}'
    if (-not $stopPlan) { return $false }
    $ownerId = $stopPlan.plan.owner_id
    $instanceId = $stopPlan.plan.instance_id
    if (-not $ownerId) { Write-Log 'bridge stop: the stop plan returned no owner id.'; return $false }
    $stopJson = '{"schema_version":1,"action":"runtime.stop","profile":"app-1","params":{"wait_s":240,"if_owner_id":"' + $ownerId + '","if_instance_id":"' + $instanceId + '"}}'
    $stopRes = Invoke-Bridge $stopJson
    Write-Log "bridge stop result: ok=$($stopRes.ok) state=$($stopRes.state)"
    return ($stopRes -and $stopRes.ok -and $stopRes.state -eq 'stopped')
}

function Start-BridgeEngine {
    # Fallback start through the runtime bridge (old path: the native layer
    # can stay stale after it, which is why the host API is preferred).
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

# Native-layer wait: a ready instance for the model, TCP to its port, twice
# in a row. This is the view the agent uses, so it is the view that must pass.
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

"=== cycle start $(Get-Date -Format o) ===" | Out-File $Log -Encoding utf8

# 0. Find the app host. Without it, the cycle falls back to the runtime bridge.
$hostPort = Find-HostPort $HostPortHint
$useHost = [bool]$hostPort
Write-Log "host port: $(if ($hostPort) { $hostPort } else { 'unreachable, using the bridge fallback' })"

# 1. Unload the engine so the GPU is free for TripoSG.
$stopped = $false
if ($useHost) {
    # Host unload removes the native instance too, so the agent layer stays
    # in sync. The host refuses an unload while the model still has in-flight
    # requests (HTTP 409): retry until the response that launched this script
    # finishes. The error text is in the response body, not in the exception
    # message, so the retry keys on the status code.
    $state = Get-NativeState $hostPort
    $inst = Get-ModelInstance $state $Model
    if ($inst) {
        $deadline = (Get-Date).AddSeconds(300)
        while ((Get-Date) -lt $deadline) {
            try {
                $null = Invoke-RestMethod -Uri "http://127.0.0.1:$hostPort/api/native/instances/$($inst.id)/unload" -Method POST -TimeoutSec 200
                $stopped = $true
                break
            } catch {
                $code = 0
                try { $code = [int]$_.Exception.Response.StatusCode } catch { }
                # The host's error text travels in the response body, which
                # PowerShell exposes as ErrorDetails.Message, not as the
                # exception message. Read both.
                $msg = [string]$_.Exception.Message + ' ' + [string]$_.ErrorDetails.Message
                if ($msg -match 'no longer loaded') {
                    $stopped = $true   # already gone: nothing to unload
                    break
                }
                if ($code -eq 409 -or $msg -match 'Finish or cancel') {
                    Write-Log 'unload: waiting for in-flight requests to finish.'
                    Start-Sleep -Seconds 5
                } else {
                    Write-Log "unload failed (status $code): $msg"
                    break
                }
            }
        }
    } else {
        Write-Log 'unload: no native instance for the model; nothing to unload.'
        $stopped = $true
    }
    "unload result: ok=$stopped via host api" | Out-File $Log -Append
    if (-not $stopped) {
        Write-Log 'unload: host unload did not run; falling back to the bridge stop.'
        $stopped = Stop-BridgeEngine
        "stop result: ok=$stopped via bridge" | Out-File $Log -Append
    }
} else {
    $stopped = Stop-BridgeEngine
    "stop result: ok=$stopped via bridge" | Out-File $Log -Append
}

# The engine counts as stopped when the runtime reports stopped, whether or
# not a stop method returned success (the instance may already be gone).
if (-not (Confirm-RuntimeStopped)) {
    Write-Fatal 'engine stop not confirmed; aborting generation.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append
    exit 1
}
$procsGone = Confirm-EngineProcessesGone
Write-Log "runtime stopped confirmed; engine processes gone: $procsGone"

# 2. Generate one mesh per OSRS item reference image. Detail renders
#    (1000+ px) are used because the tiny inventory sprites (16-28 px)
#    gave the model too little to work with.
$Refs = "$Assets\refs"
$jobs = @(
    @{ input = "$Refs\osrs_chair.png";       out = "$Assets\gen_chair.glb" },
    @{ input = "$Refs\osrs_bookcase.png";    out = "$Assets\gen_bookcase.glb" },
    @{ input = "$Refs\osrs_pot_detail.png";  out = "$Assets\gen_pot.glb" },
    @{ input = "$Refs\osrs_bed.png";         out = "$Assets\gen_bed.glb" },
    @{ input = "$Refs\osrs_sack.png";        out = "$Assets\gen_sack.glb" }
)
Set-Location $Repo
$genFailed = $false
foreach ($j in $jobs) {
    "gen start $($j.input) $(Get-Date -Format o)" | Out-File $Log -Append
    & $Venv -m scripts.inference_triposg --image-input $j.input --output-path $j.out --faces 20000 2>> $ErrLog | Out-Null
    $code = $LASTEXITCODE
    $exists = Test-Path $j.out
    "gen done exit=$code exists=$exists $($j.out) $(Get-Date -Format o)" | Out-File $Log -Append
    if ($code -ne 0 -or -not $exists) { $genFailed = $true }
}

# 3. Load the engine again.
$loadOk = $false
if ($useHost) {
    # Host load starts the engine and adopts it into the native layer as
    # ready, which is the view the agent reads.
    $body = @{
        kind = 'load'
        args = @{ model = $Model; resourceProfile = 'performance'; vision = 'yes' }
    } | ConvertTo-Json -Depth 5
    try {
        $job = Invoke-RestMethod -Uri "http://127.0.0.1:$hostPort/api/native/operations" -Method POST -Body $body -ContentType 'application/json' -TimeoutSec 60
        Write-Log "load job accepted: $($job | ConvertTo-Json -Depth 4 -Compress)"
    } catch {
        Write-Log "load refused: $($_.Exception.Message)"
    }
    $loadOk = Confirm-NativeReady $hostPort $Model 600
    "load result: ok=$loadOk via host api" | Out-File $Log -Append
    if (-not $loadOk) {
        $state = Get-NativeState $hostPort
        foreach ($i in @($state.instances)) {
            Write-Log "native instance $($i.id) status=$($i.status) port=$($i.port) error=$($i.error)"
        }
        $st = Get-EngineState
        Write-Log "runtime status at end: $($st.state)"
    }
} else {
    $startOk = Start-BridgeEngine
    "start result: ok=$startOk via bridge" | Out-File $Log -Append
    $loadOk = $startOk
    if (-not $loadOk) { Write-Fatal 'engine start not confirmed.' }
}

"=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append
if ($genFailed -or -not $loadOk) { exit 1 }
exit 0