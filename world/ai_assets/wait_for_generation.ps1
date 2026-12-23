# wait_for_generation.ps1 - check the generation status and exit when done.
#
# Polls the cycle log until it records "=== cycle end" (or a FATAL line, or
# the timeout expires), then prints a status report for every expected
# output file and writes the same report to generation_status.txt.
#
# Wake-up pattern: launch this as a background job right after the
# generation cycle. When the job exits, the harness notifies the assistant,
# and the job output carries the status report.
#
# Usage:
#   powershell -File wait_for_generation.ps1
#   powershell -File wait_for_generation.ps1 -TimeoutSec 7200 -PollSec 30
#   powershell -Command "& 'X:\film-project\world\ai_assets\wait_for_generation.ps1' -Expected @('gen_barrel.glb','gen_crate.glb')"
# Note: with -File, array arguments bind literally, so pass -Expected only
# via -Command (or as one comma-free name).

param(
    [string]$AssetsDir = 'X:\film-project\world\ai_assets',
    [string]$LogPath = 'X:\film-project\world\ai_assets\cycle_log.txt',
    [int]$TimeoutSec = 5400,
    [int]$PollSec = 15,
    [int]$EngineWaitSec = 240,
    [string]$Model = 'qwen4-35b-a3b-gsq-rco-iq3_xxs-abliterated',
    [int]$HostPortHint = 47831,
    [string[]]$Expected = @(
        'gen_chair.glb',
        'gen_bookcase.glb',
        'gen_pot.glb',
        'gen_bed.glb',
        'gen_sack.glb'
    )
)

# Poll the runtime until it reports ready, so the wake-up turn that this
# job triggers lands on a loaded model. Returns the raw status JSON.
function Get-EngineState {
    Push-Location 'X:\New folder\Strata\control'
    $out = '{"schema_version":1,"action":"runtime.status","profile":"app-1","params":{}}' | & 'X:\New folder\Strata\control\python\python.exe' -m strata_control.management 2>$null | Out-String
    Pop-Location
    return $out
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
function Get-ReadyInstance($state, [string]$model) {
    if (-not $state) { return $null }
    return @($state.instances) | Where-Object { $_.model -eq $model -and $_.status -eq 'ready' } | Select-Object -First 1
}
function Test-Tcp([string]$targetHost, [int]$port) {
    $tcp = New-Object System.Net.Sockets.TcpClient
    try { $tcp.Connect($targetHost, $port); return $true } catch { return $false } finally { $tcp.Close() }
}

$started = Get-Date
$deadline = $started.AddSeconds($TimeoutSec)
$done = $false
$fatal = $false

# Wait for the cycle to start fresh: it truncates the log at its start, so the
# log must be rewritten after this waiter began. Without this, a stale log from
# a previous run can end the waiter early with old results.
$freshDeadline = $started.AddSeconds(60)
while (-not (Test-Path $LogPath) -or (Get-Item $LogPath).LastWriteTime -le $started) {
    if ((Get-Date) -ge $freshDeadline) { break }
    Start-Sleep -Seconds 2
}

while (-not $done -and -not $fatal -and (Get-Date) -lt $deadline) {
    if (Test-Path $LogPath) {
        $content = Get-Content $LogPath -Raw
        # FATAL is checked first: the cycle writes FATAL before "=== cycle end"
        # on every failure path, so a failure must not read as a completion.
        if ($content -match '(?m)^FATAL') { $fatal = $true }
        elseif ($content -match '===\s+(cycle|test)\s+end') { $done = $true }
    }
    if (-not $done -and -not $fatal) { Start-Sleep -Seconds $PollSec }
}

# Build the report.
$lines = @()
$lines += "wait_for_generation finished at $(Get-Date -Format o)"
if ($fatal) { $lines += 'STATUS: FATAL - the cycle log reported a fatal error.' }
elseif ($done) { $lines += 'STATUS: cycle completed.' }
else { $lines += "STATUS: TIMEOUT after $TimeoutSec s - cycle did not finish." }

if (Test-Path $LogPath) {
    $genLines = Select-String -Path $LogPath -Pattern '^gen done' | ForEach-Object { $_.Line }
    if ($genLines) { $lines += '--- generation results ---'; $lines += $genLines }
    $stopLine = Select-String -Path $LogPath -Pattern '^(stop|unload) result' | Select-Object -Last 1
    if ($stopLine) { $lines += "engine unload: $($stopLine.Line)" }
    $startLine = Select-String -Path $LogPath -Pattern '^(start|load) result' | Select-Object -Last 1
    if ($startLine) { $lines += "engine load: $($startLine.Line)" }
}

$allPresent = $true
$lines += '--- expected outputs ---'
foreach ($name in $Expected) {
    $path = Join-Path $AssetsDir $name
    if (Test-Path $path) {
        $size = (Get-Item $path).Length
        $lines += "$name present ($size bytes)"
    } else {
        $lines += "$name MISSING"
        $allPresent = $false
    }
}

# Once the cycle reached a terminal state, wait until the engine is
# really reachable before exiting: the job-completion wake-up needs the
# model ready for the agent. The agent reads the native instance layer
# (GET /api/native), so that layer is the one that must pass: a ready
# instance for the model whose port accepts a TCP connection, twice in
# a row. A single runtime.status "ready" report is not enough — the
# listener can still be unbound, and the reconciler can replace the
# instance right after (observed: ECONNREFUSED 160 ms after a ready
# report). When the host API does not answer, fall back to the bridge
# check (the old behaviour).
$engineReady = $false
$reachableStreak = 0
$hostPort = Find-HostPort $HostPortHint
$eDeadline = (Get-Date).AddSeconds($EngineWaitSec)
while ((Get-Date) -lt $eDeadline) {
    if ($hostPort) {
        $inst = Get-ReadyInstance (Get-NativeState $hostPort) $Model
        $tcpOk = $false
        if ($inst -and $inst.port) { $tcpOk = Test-Tcp '127.0.0.1' ([int]$inst.port) }
        if ($inst -and $tcpOk) {
            $reachableStreak++
            if ($reachableStreak -ge 2) { $engineReady = $true; break }
        } else {
            $reachableStreak = 0
        }
    } else {
        $st = Get-EngineState
        $ready = ($st -match '"state":\s*"ready"')
        $tcpOk = $false
        if ($ready -and $st -match '"api_url":\s*"https?://([^":]+):(\d+)"') {
            $tcpOk = Test-Tcp $matches[1] ([int]$matches[2])
        }
        if ($ready -and $tcpOk) {
            $reachableStreak++
            if ($reachableStreak -ge 2) { $engineReady = $true; break }
        } else {
            $reachableStreak = 0
        }
    }
    Start-Sleep -Seconds 10
}
$lines += "engine ready and reachable before exit: $engineReady"

$report = $lines -join "`r`n"
$report | Out-File (Join-Path $AssetsDir 'generation_status.txt')
Write-Host $report

if ($done -and $allPresent -and $engineReady) { exit 0 }
exit 1