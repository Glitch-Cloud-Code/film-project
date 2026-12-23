# One fast TripoSG test: stop the engine, generate the sample mesh at
# reduced steps, restart the engine.
#
# Run:  powershell -File test_run.ps1
# Log:  test_log.txt and test_err.txt next to this script.

$ErrorActionPreference = 'Continue'
$Assets = 'X:\film-project\world\ai_assets'
$Log = Join-Path $Assets 'test_log.txt'
$ErrLog = Join-Path $Assets 'test_err.txt'
$Bridge = 'X:\New folder\Strata\control\python\python.exe'
$Ctrl = 'X:\New folder\Strata\control'
$Repo = 'X:\tools\triposg'
$Venv = 'X:\tools\triposg\.venv\Scripts\python.exe'
$Out = Join-Path $Assets 'gen_sample.glb'

function Invoke-Bridge([string]$json) {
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

"=== test start $(Get-Date -Format o) ===" | Out-File $Log

$stopPlan = Invoke-Bridge '{"schema_version":1,"action":"runtime.stop.plan","profile":"app-1","params":{}}'
$ownerId = $stopPlan.plan.owner_id
$instanceId = $stopPlan.plan.instance_id
"stop plan: owner=$ownerId instance=$instanceId" | Out-File $Log -Append
if (-not $ownerId) { "FATAL: no owner id; aborting." | Out-File $Log -Append; exit 1 }

$stopJson = '{"schema_version":1,"action":"runtime.stop","profile":"app-1","params":{"wait_s":180,"if_owner_id":"' + $ownerId + '","if_instance_id":"' + $instanceId + '"}}'
$stopRes = Invoke-Bridge $stopJson
"stop result: $($stopRes | ConvertTo-Json -Depth 6 -Compress)" | Out-File $Log -Append
if (-not $stopRes -or -not $stopRes.ok -or $stopRes.state -ne 'stopped') {
    "FATAL: engine stop not confirmed; aborting generation." | Out-File $Log -Append
    exit 1
}

Set-Location $Repo
"gen start $(Get-Date -Format o)" | Out-File $Log -Append
& $Venv -m scripts.inference_triposg --image-input 'X:\tools\triposg\assets\example_data\hjswed.png' --output-path $Out --faces 20000 --num-inference-steps 20 2>> $ErrLog | Out-Null
$code = $LASTEXITCODE
$exists = Test-Path $Out
"gen done exit=$code exists=$exists $(Get-Date -Format o)" | Out-File $Log -Append
$genFailed = ($code -ne 0 -or -not $exists)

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

"=== test end $(Get-Date -Format o) ===" | Out-File $Log -Append
if ($genFailed -or -not $startOk) { exit 1 }
exit 0