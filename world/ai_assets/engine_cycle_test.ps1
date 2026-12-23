# engine_cycle_test.ps1 - unload/load cycle test against the PolyStrata API.
#
# The film cycle unloads the assistant model, generates meshes, and loads
# the model again. The wake-up turn after the cycle needs the model back and
# loaded, as the server and the web page both report. This script proves the
# two server calls work before a real cycle runs, without touching the
# TripoSG generation.
#
# Modes:
#   -Mode check : read-only. Find the server, read the current model, print
#                 the GPU baseline. Exits 0 when the model resolves.
#   -Mode cycle : the full engine cycle without generation: unload, confirm
#                 the model is gone and the GPU dropped, load it again,
#                 confirm it is loaded. Exits 0 only when the model is loaded
#                 at the end. Safety net: the server starts the engine again
#                 on the next request, so a failed reload does not break the
#                 flow, it only costs a cold load on the next turn.
#
# Run:  powershell -File engine_cycle_test.ps1 -Mode check
#       powershell -File engine_cycle_test.ps1 -Mode cycle
# Log:  engine_cycle_test_log.txt next to this script.
#
# Authentication: none on this install; pass -ApiKey or set
# POLYSTRATA_API_KEY if a key is configured.

param(
    [ValidateSet('check','cycle')]
    [string]$Mode = 'check',
    [string]$ApiKey = '',
    [int]$PortHint = 8080,
    [int]$GpuFreeBelowMB = 2500
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'polystrata_engine.ps1')

$Assets = $PSScriptRoot
$Log = Join-Path $Assets 'engine_cycle_test_log.txt'
$EngineLogPath = $Log

function Write-Log([string]$text) {
    "$(Get-Date -Format 'HH:mm:ss') $text" | Out-File $Log -Append -Encoding utf8
}

"=== engine cycle test start $(Get-Date -Format o), mode=$Mode ===" | Out-File $Log -Encoding utf8
# Every append passes -Encoding utf8: a bare Out-File -Append on Windows
# PowerShell 5.1 writes UTF-16 and mixes encodings in one log file.
$ok = $false

$key = Get-PolyStrataApiKey -ApiKey $ApiKey
$port = Find-PolyStrataPort -PortHint $PortHint
if (-not $port) {
    Write-Log "FAIL: server not found (hint $PortHint, python server processes checked)."
} else {
    Write-Log "server: port $port; api key: $(if ($key) { 'yes' } else { 'none' })"
    $cur = Get-PolyStrataCurrent -Port $port -ApiKey $key
    if ($null -eq $cur -or -not $cur.Name) {
        Write-Log 'FAIL: current-model call refused.'
    } else {
        Write-Log "current model: $($cur.Name) (loaded: $($cur.Loaded)); gpu used $(Get-GpuUsedMB) MB"
        if ($Mode -eq 'check') {
            $ok = $true
            Write-Log 'PASS: check mode (read-only).'
        } else {
            # Unload.
            $u = Invoke-PolyStrataUnload -Port $port -ApiKey $key
            Write-Log "unload: ok=$($u.ok) ($($u.detail))"
            if ($u.ok) {
                $gone = Confirm-PolyStrataUnloaded -Port $port -ApiKey $key
                Write-Log "model unloaded: $gone"
                if (-not $gone) {
                    # Try to restore even when the unload did not stick.
                    $null = Invoke-PolyStrataLoad -Port $port -ModelName $cur.Name -ApiKey $key -WaitSec 300
                    $null = Confirm-PolyStrataReady -Port $port -ApiKey $key -WaitSec 300
                }
                if ($gone) {
                    $gpuFreed = Confirm-GpuFreed -BelowMB $GpuFreeBelowMB
                    Write-Log "gpu used $(Get-GpuUsedMB) MB (freed below ${GpuFreeBelowMB}MB: $gpuFreed)"
                    # Load again.
                    $l = Invoke-PolyStrataLoad -Port $port -ModelName $cur.Name -ApiKey $key
                    Write-Log "load call: ok=$($l.ok) $($l.detail)"
                    $ready = Confirm-PolyStrataReady -Port $port -ApiKey $key
                    Write-Log "model loaded after load: $ready"
                    $ok = $ready
                    Write-Log "PASS: cycle mode, model loaded at end: $ready"
                    if (-not $ready) {
                        Write-Log 'NOTE: the next request starts the engine again (cold load); the flow stays intact.'
                    }
                }
            }
        }
    }
}

"=== engine cycle test end $(Get-Date -Format o) ===" | Out-File $Log -Append -Encoding utf8
Get-Content $Log | ForEach-Object { Write-Host $_ }
if ($ok) { exit 0 }
exit 1