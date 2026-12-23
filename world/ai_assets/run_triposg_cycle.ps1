# TripoSG cycle on PolyStrata: unload the assistant model, generate
# meshes, load the model again.
#
# The local assistant model and TripoSG share one RTX 3070 (8 GB). The
# server holds most of the GPU while the model serves, so the model must
# unload before generation and load again after it. This script does all
# three steps in one background process, because the assistant that launches
# it is served by the model it unloads.
#
# Why the PolyStrata HTTP API: the server owns the model lifecycle, and its
# endpoints (GET /api/models/current, POST /api/models/unload, POST
# /api/models/load) are the same view the web page and the agent read. The
# old Strata cycle drove a separate runtime bridge, which left the app's
# native instance layer stale after a stop: the engine held the model in RAM
# while the agent saw no ready model, and wake-up turns failed. Going through
# the owning server's API keeps the layers in sync by construction, so there
# is no bridge and no fallback here.
#
# Safety net: after an unload the server starts the engine again on the next
# request, so even a failed reload leaves the flow working - the next turn
# just waits for a cold load. This script still reloads explicitly and
# confirms readiness before it exits.
#
# Authentication: none on this install (the server runs without an api_key).
# If a key is set, pass -ApiKey or set POLYSTRATA_API_KEY.
#
# Run:  powershell -File run_triposg_cycle.ps1
# Log:  cycle_log.txt (progress) and cycle_err.txt (raw stderr) next to it.

param(
    [string]$ApiKey = '',
    [int]$PortHint = 8080,
    [int]$GpuFreeBelowMB = 2500,
    [int]$UnloadWaitSec = 600,
    [int]$LoadWaitSec = 1200
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'polystrata_engine.ps1')

$Assets = $PSScriptRoot
$Log = Join-Path $Assets 'cycle_log.txt'
$ErrLog = Join-Path $Assets 'cycle_err.txt'
$EngineLogPath = $Log
$Repo = 'X:\tools\triposg'
$Venv = 'X:\tools\triposg\.venv\Scripts\python.exe'

function Write-Log([string]$text) {
    "$(Get-Date -Format 'HH:mm:ss') $text" | Out-File $Log -Append -Encoding utf8
}
function Write-Fatal([string]$text) {
    # No time prefix: wait_for_generation.ps1 looks for lines that start with FATAL.
    "FATAL: $text" | Out-File $Log -Append -Encoding utf8
}

"=== cycle start $(Get-Date -Format o) ===" | Out-File $Log -Encoding utf8
# Every append below passes -Encoding utf8: on Windows PowerShell 5.1 a
# bare Out-File -Append writes UTF-16, which mixes encodings in one file
# and turns the appended lines into NUL-separated noise when read back.

# 0. Find the server and the assistant model.
$key = Get-PolyStrataApiKey -ApiKey $ApiKey
$port = Find-PolyStrataPort -PortHint $PortHint
if (-not $port) {
    Write-Fatal "PolyStrata server not found on port $PortHint or any python server process; is it running?"
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
Write-Log "server: port $port; api key: $(if ($key) { 'yes' } else { 'none' })"

$cur = Get-PolyStrataCurrent -Port $port -ApiKey $key
if ($null -eq $cur -or -not $cur.Name) {
    Write-Fatal 'cannot read the current model; the server refused the call.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$modelName = $cur.Name
Write-Log "assistant model: $modelName (loaded: $($cur.Loaded))"

# 1. Unload the assistant model so the GPU is free for TripoSG. The server
#    answers 409 "busy" while a request is running or queued; the helper
#    retries until that request finishes.
$u = Invoke-PolyStrataUnload -Port $port -ApiKey $key -WaitSec $UnloadWaitSec
"unload result: ok=$($u.ok) via server api ($($u.detail))" | Out-File $Log -Append -Encoding utf8
if (-not $u.ok) {
    Write-Fatal 'unload failed; aborting generation so the model stays loaded.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$gone = Confirm-PolyStrataUnloaded -Port $port -ApiKey $key
if (-not $gone) {
    Write-Fatal 'the server still reports the model loaded after unload; aborting generation.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$gpuFreed = Confirm-GpuFreed -BelowMB $GpuFreeBelowMB
Write-Log "model unloaded; gpu used now $(Get-GpuUsedMB) MB (freed below ${GpuFreeBelowMB}MB: $gpuFreed)"

# 2. Generate one mesh per OSRS item reference image. Detail renders
#    (1000+ px) are used because the tiny inventory sprites (16-28 px)
#    gave the model too little to work with.
$Refs = Join-Path $Assets 'refs'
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
    "gen start $($j.input) $(Get-Date -Format o)" | Out-File $Log -Append -Encoding utf8
    & $Venv -m scripts.inference_triposg --image-input $j.input --output-path $j.out --faces 20000 2>> $ErrLog | Out-Null
    $code = $LASTEXITCODE
    $exists = Test-Path $j.out
    "gen done exit=$code exists=$exists $($j.out) $(Get-Date -Format o)" | Out-File $Log -Append -Encoding utf8
    if ($code -ne 0 -or -not $exists) { $genFailed = $true }
}

# 3. Load the assistant model again. POST /api/models/load is blocking: it
#    answers once the engine is ready, with the server's saved launch
#    settings (the run config), so the reload matches what the app had.
$l = Invoke-PolyStrataLoad -Port $port -ModelName $modelName -ApiKey $key -WaitSec $LoadWaitSec
Write-Log "load call: ok=$($l.ok) $($l.detail)"
$ready = Confirm-PolyStrataReady -Port $port -ApiKey $key
"load result: ok=$ready via server api" | Out-File $Log -Append -Encoding utf8
if (-not $ready) {
    Write-Fatal 'the model did not become ready after load; the next request will start it again (cold load), or load it from the PolyStrata page manually.'
}

"=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
if ($genFailed -or -not $ready) { exit 1 }
exit 0