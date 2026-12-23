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
    [string[]]$Expected = @(
        'gen_barrel.glb',
        'gen_crate.glb',
        'gen_oil_lantern.glb',
        'gen_candle_lantern.glb',
        'gen_tankard.glb'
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

$deadline = (Get-Date).AddSeconds($TimeoutSec)
$done = $false
$fatal = $false

while (-not $done -and -not $fatal -and (Get-Date) -lt $deadline) {
    if (Test-Path $LogPath) {
        $content = Get-Content $LogPath -Raw
        if ($content -match '===\s+(cycle|test)\s+end') { $done = $true }
        elseif ($content -match '(?m)^FATAL') { $fatal = $true }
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
    $stopLine = Select-String -Path $LogPath -Pattern '^stop result' | Select-Object -Last 1
    if ($stopLine) { $lines += "engine stop: $($stopLine.Line)" }
    $startLine = Select-String -Path $LogPath -Pattern '^start result' | Select-Object -Last 1
    if ($startLine) { $lines += "engine start: $($startLine.Line)" }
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

# Once the cycle reached a terminal state, wait for the engine to be ready
# before exiting: the job-completion wake-up needs a loaded model.
$engineReady = $false
$eDeadline = (Get-Date).AddSeconds($EngineWaitSec)
while ((Get-Date) -lt $eDeadline) {
    $st = Get-EngineState
    if ($st -match '"state":\s*"ready"') { $engineReady = $true; break }
    Start-Sleep -Seconds 10
}
$lines += "engine ready before exit: $engineReady"

$report = $lines -join "`r`n"
$report | Out-File (Join-Path $AssetsDir 'generation_status.txt')
Write-Host $report

if ($done -and $allPresent -and $engineReady) { exit 0 }
exit 1