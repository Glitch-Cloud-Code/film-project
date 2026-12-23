# wait_for_generation.ps1 - check the generation status and exit when done.
#
# Polls the cycle log until it records "=== cycle end" (or a FATAL line, or
# the timeout expires), then prints a status report for every expected
# output file and writes the same report to generation_status.txt.
#
# Wake-up pattern: launch this as a background job right after the
# generation cycle. When the job exits, the harness notifies the assistant,
# and the job output carries the status report. On this machine the model
# is unloaded while the cycle generates, so nobody can be notified before
# the reload lands; the engine-ready wait below is what makes the first
# message after the cycle reach a loaded model.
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
    [int]$EngineWaitSec = 600,
    [string]$ApiKey = '',
    [string]$ModelPattern = 'qwen4-35b',
    [int]$PortHint = 8888,
    [string[]]$Expected = @(
        'gen_chair.glb',
        'gen_bookcase.glb',
        'gen_pot.glb',
        'gen_bed.glb',
        'gen_sack.glb'
    )
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'unsloth_engine.ps1')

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

# Once the cycle reached a terminal state, wait until the model is really
# back before exiting: the first message after the cycle needs a loaded
# model. The readiness check reads the studio backend, the same view the
# app and the agent use: the model listed, no load phase running, twice in
# a row. This is the one control surface here, so there is no second layer
# that can disagree (the stale-layer failure that broke the Strata cycle
# had a bridge view and a native view; the studio API has only one).
$key = Get-StudioApiKey -ApiKey $ApiKey
$port = Find-StudioPort -PortHint $PortHint
$engineReady = $false
$modelId = $null
if (-not $port) {
    $lines += 'engine ready check: studio backend not found; skipped.'
} else {
    # The cycle unloaded the model, so resolve the id from the pattern once
    # the backend lists it again.
    $idDeadline = (Get-Date).AddSeconds($EngineWaitSec)
    while ((Get-Date) -lt $idDeadline -and -not $modelId) {
        $modelId = Resolve-AssistantModelId -Port $port -ApiKey $key -Pattern $ModelPattern
        if (-not $modelId) { Start-Sleep -Seconds 10 }
    }
    if ($modelId) {
        $engineReady = Confirm-StudioReady -Port $port -ModelId $modelId -ApiKey $key -WaitSec $EngineWaitSec
        $lines += "engine ready and listed before exit: $engineReady ($modelId)"
    } else {
        $lines += "engine ready check: no loaded model matching '$ModelPattern' within $EngineWaitSec s."
    }
}

$report = $lines -join "`r`n"
$report | Out-File (Join-Path $AssetsDir 'generation_status.txt') -Encoding utf8
Write-Host $report

if ($done -and $allPresent -and $engineReady) { exit 0 }
exit 1
