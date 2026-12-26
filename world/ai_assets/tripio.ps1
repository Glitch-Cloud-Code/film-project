# tripio.ps1 - one-shot mesh generation cycle on PolyStrata.
#
# The assistant model and TripoSG share one 8 GB GPU, and the server holds most
# of it while the model serves. So the cycle is: unload the model, run TripoSG
# for every target image in a single process, load the model again, and send a
# continuation prompt so the next turn reaches a warm model.
#
# Run it in the background (the assistant that launches it is served by the
# model it unloads). It writes progress to tripio_cycle.log next to itself.
#
#   powershell -File tripio.ps1 -Refs banana,chair
#   powershell -File tripio.ps1 -Refs banana -NoContinue
#
# Auth: none on this install. If a key is ever set, pass -ApiKey or set
# POLYSTRATA_API_KEY; the helpers then send a Bearer token.

param(
    [Parameter(Mandatory = $true)][string[]]$Refs,
    [string]$ApiKey = '',
    [int]$PortHint = 8080,
    [string]$Repo = 'X:\tools\triposg',
    [string]$Python = 'X:\tools\triposg\.venv\Scripts\python.exe',
    [int]$Steps = 50,
    [double]$Guidance = 7.0,
    [string]$ContinueText = 'Tripio batch finished and the meshes are saved in world/ai_assets. Continue your work from where it stopped.',
    [int]$Faces = 20000,
    [switch]$NoContinue
)

$ErrorActionPreference = 'Stop'
$Assets = $PSScriptRoot
$Log = Join-Path $Assets 'tripio_cycle.log'
function Log([string]$t) { "$(Get-Date -Format 'HH:mm:ss') $t" | Out-File $Log -Append -Encoding utf8 }

"=== cycle start $(Get-Date -Format o) ===" | Out-File $Log -Encoding utf8

function Get-Key {
    if ($ApiKey) { return $ApiKey.Trim() }
    if ($env:POLYSTRATA_API_KEY) { return $env:POLYSTRATA_API_KEY.Trim() }
    return ''
}
function Probe([int]$p) {
    try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:$p/api/models/current" -Method GET -TimeoutSec 5; return $true }
    catch { if ($_.Exception.Response) { return $true }; return $false }
}
function Find-Port {
    $cands = @()
    try {
        foreach ($p in @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction Stop)) {
            if ($p.CommandLine -match 'server\.py|polystrata\.py' -and $p.CommandLine -match '--port\s+(\d+)') { $cands += [int]$Matches[1] }
        }
    } catch { }
    $cands += $PortHint; $cands += 18500, 9931
    foreach ($p in @($cands | Sort-Object -Unique)) { if (Probe $p) { return $p } }
    return $null
}
function Api([int]$port, [string]$method, [string]$path, $body, [string]$key, [int]$timeout = 120) {
    $h = @{}; if ($key) { $h['Authorization'] = "Bearer $key" }
    $r = [pscustomobject]@{ ok = $false; status = 0; text = '' }
    try {
        $a = @{ Uri = "http://127.0.0.1:$port$path"; Method = $method; Headers = $h; TimeoutSec = $timeout }
        if ($null -ne $body) { $a['Body'] = ($body | ConvertTo-Json -Depth 5); $a['ContentType'] = 'application/json' }
        $resp = Invoke-RestMethod @a
        $r.ok = $true; $r.status = 200; $r.text = ($resp | ConvertTo-Json -Depth 6 -Compress)
    } catch {
        try { $r.status = [int]$_.Exception.Response.StatusCode } catch { }
        try { $r.text = [string]$_.ErrorDetails.Message } catch { $r.text = [string]$_.Exception.Message }
    }
    return $r
}

$key = Get-Key
$port = Find-Port
if (-not $port) { Log "FATAL: no PolyStrata server found; is it running?"; exit 1 }
Log "server: port $port (api key: $(if ($key) { 'yes' } else { 'none' }))"

# Capture the assistant model name so the reload restores exactly what ran.
$cur = Api $port 'GET' '/api/models/current' $null $key 30
$modelName = if ($cur.ok -and $cur.text) { ($cur.text | ConvertFrom-Json).name } else { '' }
Log "current model: '$modelName'"

# 1. Unload the assistant model so the GPU is free for TripoSG.
$u = Api $port 'POST' '/api/models/unload' @{} $key
Log "unload: ok=$($u.ok) $($u.text)"
if (-not $u.ok) { Log "FATAL: unload failed; keeping the model loaded and aborting."; exit 1 }

# 2. Wait until the server reports the model gone and the GPU has dropped.
$deadline = (Get-Date).AddMinutes(3)
while ((Get-Date) -lt $deadline) {
    $cur = $null
    try { $cur = (Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/models/current" -Method GET -TimeoutSec 10) } catch { }
    if ($cur -and -not $cur.loaded) { break }
    Start-Sleep -Seconds 3
}
$gpu = 0
try { $gpu = [int]((nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) | Select-Object -First 1) } catch { }
Log "unloaded; gpu used now ${gpu} MB"

# 3. Generate one mesh per reference image, in a single TripoSG process.
$jobs = @()
foreach ($r in $Refs) {
    $img = Join-Path $Assets "refs\$r.png"
    if (-not (Test-Path $img)) { Log "SKIP $r : missing refs\$r.png"; continue }
    $jobs += [pscustomobject]@{ name = $r; image = $img; output = (Join-Path $Assets "gen_$r.glb"); faces = $Faces; seed = 42; steps = $Steps; guidance = $Guidance }
}
if ($jobs.Count -eq 0) { Log "FATAL: no input images found."; exit 1 }
$jobsFile = Join-Path $Assets 'tripio_jobs.json'
# -InputObject keeps a single job as a JSON array (PS 5.1 pipes collapse it to a scalar).
# Out-File -Encoding utf8 emits a BOM, which json.load rejects; write UTF-8 without BOM.
[System.IO.File]::WriteAllText($jobsFile, (ConvertTo-Json -InputObject $jobs -Depth 5), (New-Object System.Text.UTF8Encoding($false)))

Set-Location $Assets
Log "generating $($jobs.Count) image(s) via tripio_batch.py"
# TripoSG writes progress to stderr; under $ErrorActionPreference='Stop' that
# raises NativeCommandError and aborts the cycle. Run the call under 'Continue'
# and capture output, then log it.
$prevEap = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
$genOut = & $Python (Join-Path $Assets 'tripio_batch.py') --jobs $jobsFile --repo $Repo 2>&1
$genExit = $LASTEXITCODE
$ErrorActionPreference = $prevEap
$genOut | ForEach-Object { Log $_ }
Log "batch exit=$genExit"

# 4. Load the model again and confirm it is ready.
$l = Api $port 'POST' '/api/models/load' @{ model = $modelName } $key 900
Log "load: ok=$($l.ok) $($l.text)"
$ready = $false
$deadline = (Get-Date).AddMinutes(5); $streak = 0
while ((Get-Date) -lt $deadline -and -not $ready) {
    $cur = $null
    try { $cur = (Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/models/current" -Method GET -TimeoutSec 10) } catch { }
    if ($cur -and $cur.loaded) { $streak++; if ($streak -ge 2) { $ready = $true } } else { $streak = 0 }
    Start-Sleep -Seconds 5
}
Log "model ready: $ready"

# 5. Send a continuation prompt so the next turn reaches a warm model.
if (-not $NoContinue) {
    $body = @{ model = $modelName; messages = @(@{ role = 'user'; content = $ContinueText }); max_tokens = 64; stream = $false }
    $c = Api $port 'POST' '/v1/chat/completions' $body $key 300
    Log "continue prompt: ok=$($c.ok)"
}

Log "=== cycle end $(Get-Date -Format o) ==="
if ($genExit -ne 0 -or -not $ready) { exit 1 }
exit 0
