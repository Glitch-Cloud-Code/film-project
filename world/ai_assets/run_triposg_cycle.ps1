# TripoSG cycle: stop the Strata engine, generate meshes, restart it.
#
# The local assistant model and TripoSG share one RTX 3070 (8 GB). The
# engine holds about 7.5 GB while serving, so the engine must stop before
# generation and restart after it. This script does all three steps in one
# background process, because the assistant that launches it is served by
# the engine it stops.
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

function Invoke-Bridge([string]$json) {
    # strata_control is importable only from the control directory.
    Push-Location $Ctrl
    $out = $json | & $Bridge -m strata_control.management 2>> $ErrLog | Out-String
    $code = $LASTEXITCODE
    Pop-Location
    if (-not $out.Trim() -or $code -ne 0) {
        "FATAL: bridge call failed (exit=$code): $json" | Out-File $Log -Append
        if ($out.Trim()) { "bridge stdout: $($out.Trim())" | Out-File $Log -Append }
        return $null
    }
    try { return ($out | ConvertFrom-Json) }
    catch {
        "FATAL: bridge stdout not JSON: $json" | Out-File $Log -Append
        "bridge stdout: $($out.Trim())" | Out-File $Log -Append
        return $null
    }
}

"=== cycle start $(Get-Date -Format o) ===" | Out-File $Log

# 1. Stop plan, then stop. The drain waits up to 240 s so the response
#    that launched this script can finish before the engine goes down.
$stopPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.stop.plan","profile":"app-1","params":{}}'
$ownerId = $stopPlan.plan.owner_id
$instanceId = $stopPlan.plan.instance_id
"stop plan: owner=$ownerId instance=$instanceId" | Out-File $Log -Append
if (-not $ownerId) {
    "FATAL: stop plan returned no owner id; aborting." | Out-File $Log -Append
    exit 1
}

$stopJson = '{"schema_version":1,"action":"runtime.stop","profile":"app-1","params":{"wait_s":240,"if_owner_id":"' + $ownerId + '","if_instance_id":"' + $instanceId + '"}}'
$stopRes = Invoke-Bridge $stopJson
"stop result: $($stopRes | ConvertTo-Json -Depth 6 -Compress)" | Out-File $Log -Append
if (-not $stopRes -or -not $stopRes.ok -or $stopRes.state -ne 'stopped') {
    "FATAL: engine stop not confirmed (state missing); aborting generation." | Out-File $Log -Append
    exit 1
}

# 2. Generate one mesh per OSRS item reference image. Detail renders
#    (1000+ px) are used because the tiny inventory sprites (16-28 px)
#    gave the model too little to work with.
$Refs = "$Assets\refs"
$jobs = @(
    @{ input = "$Refs\osrs_barrel_detail.png";         out = "$Assets\gen_barrel.glb" },
    @{ input = "$Refs\osrs_crate_detail.png";          out = "$Assets\gen_crate.glb" },
    @{ input = "$Refs\osrs_oil_lantern_detail.png";    out = "$Assets\gen_oil_lantern.glb" },
    @{ input = "$Refs\osrs_candle_lantern_detail.png"; out = "$Assets\gen_candle_lantern.glb" },
    @{ input = "$Refs\osrs_tankard_detail.png";        out = "$Assets\gen_tankard.glb" }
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

# 3. Start plan, then start.
$startPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.start.plan","profile":"app-1","params":{"shutdown_timeout_s":90}}'
$rev = $startPlan.plan.launch.profile_revision
$sha = $startPlan.plan.source_sha256
if ($rev -and $sha) {
    $startJson = '{"schema_version":1,"action":"runtime.start","profile":"app-1","params":{"wait_s":900,"shutdown_timeout_s":90,"if_profile_revision":"' + $rev + '","if_source_sha256":"' + $sha + '"}}'
} else {
    "FATAL: start plan returned no revision/sha; starting without guards." | Out-File $Log -Append
    $startJson = '{"schema_version":1,"action":"runtime.start","profile":"app-1","params":{"wait_s":900,"shutdown_timeout_s":90}}'
}
$startRes = Invoke-Bridge $startJson
"start result: $($startRes | ConvertTo-Json -Depth 6 -Compress)" | Out-File $Log -Append
$startOk = ($startRes -and $startRes.ok -and $startRes.state -eq 'ready')
if (-not $startOk) { "FATAL: engine start not confirmed." | Out-File $Log -Append }

"=== cycle end $(Get-Date -Format o) ===" | Out-File $Log -Append
if ($genFailed -or -not $startOk) { exit 1 }
exit 0