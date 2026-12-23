# TripoSG cycle on Unsloth Studio: unload the assistant model, generate
# meshes, load the model again.
#
# The local assistant model and TripoSG share one RTX 3070 (8 GB). Studio
# holds most of the GPU while the model serves, so the model must unload
# before generation and load again after it. This script does all three
# steps in one background process, because the assistant that launches it
# is served by the model it unloads.
#
# Why the studio backend API: Unsloth Studio owns the model lifecycle, and
# its API (GET /api/inference/loaded-models, POST /api/inference/unload,
# POST /api/inference/load) is the same view the app and the agent read.
# The old Strata cycle drove a separate runtime bridge, which left the
# app's native instance layer stale after a stop: the engine held the
# model in RAM while the agent saw no ready model, and wake-up turns
# failed. Going through the owning app's API keeps the layers in sync by
# construction, so there is no bridge and no fallback here.
#
# Authentication: the backend needs a Bearer token unless keyless API
# access is enabled for loopback. The key comes from -ApiKey, the
# UNSLOTH_STUDIO_API_KEY environment variable, or X:\tools\studio_api_key.txt
# (machine-local, outside this git repo). Without one, the unload call
# answers 401 and the script writes the setup instructions into the log.
#
# Run:  powershell -File run_triposg_cycle.ps1
# Log:  cycle_log.txt (progress) and cycle_err.txt (raw stderr) next to it.

param(
    [string]$ApiKey = '',
    [string]$ModelPattern = 'qwen4-35b',
    [int]$PortHint = 8888,
    [int]$GpuFreeBelowMB = 2500
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'unsloth_engine.ps1')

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

# 0. Find the studio backend and the assistant model.
$key = Get-StudioApiKey -ApiKey $ApiKey
$port = Find-StudioPort -PortHint $PortHint
if (-not $port) {
    Write-Fatal "Unsloth Studio backend not found on port $PortHint or any studio-*.pid record; is the desktop app running?"
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
Write-Log "studio backend: port $port; api key: $(if ($key) { 'yes' } else { 'none (keyless mode)' })"

$models = Get-LoadedStudioModels -Port $port -ApiKey $key
if ($null -eq $models) {
    Write-Fatal 'cannot read the loaded-models list; the backend refused the call.'
    foreach ($line in (Get-StudioAuthHelp)) { Write-Fatal $line }
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$modelId = Resolve-AssistantModelId -Port $port -ApiKey $key -Pattern $ModelPattern
if (-not $modelId) {
    Write-Fatal "no loaded model matching '$ModelPattern'; loaded: $(($models | ForEach-Object { $_.id }) -join ', ')"
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
Write-Log "assistant model: $modelId"

# 1. Unload the assistant model so the GPU is free for TripoSG. The backend
#    answers 409 while the turn that launched this script is still
#    generating; the helper retries until that turn finishes.
$u = Invoke-StudioUnload -Port $port -ModelId $modelId -ApiKey $key
"unload result: ok=$($u.ok) via studio api ($($u.detail))" | Out-File $Log -Append -Encoding utf8
if (-not $u.ok) {
    Write-Fatal 'unload failed; aborting generation so the model stays loaded.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$gone = Confirm-StudioModelGone -Port $port -ModelId $modelId -ApiKey $key
if (-not $gone) {
    Write-Fatal 'the backend still lists the model after unload; aborting generation.'
    "=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
    exit 1
}
$gpuFreed = Confirm-GpuFreed -BelowMB $GpuFreeBelowMB
Write-Log "model gone from loaded list; gpu used now $(Get-GpuUsedMB) MB (freed below ${GpuFreeBelowMB}MB: $gpuFreed)"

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

# 3. Load the assistant model again. use_saved_settings restores the user's
#    saved launch settings, so the reload matches what the app had before.
$l = Invoke-StudioLoad -Port $port -ModelId $modelId -ApiKey $key
Write-Log "load call: ok=$($l.ok) status=$($l.status) $($l.text)"
$ready = Confirm-StudioReady -Port $port -ModelId $modelId -ApiKey $key
"load result: ok=$ready via studio api" | Out-File $Log -Append -Encoding utf8
if (-not $ready) {
    Write-Fatal 'the model did not become ready after load; open Unsloth Studio and load it manually if the chat stays down.'
}

"=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
if ($genFailed -or -not $ready) { exit 1 }
exit 0
