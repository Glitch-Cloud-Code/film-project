# engine_cycle_test.ps1 - unload/load cycle test against the Unsloth Studio API.
#
# The film cycle unloads the assistant model, generates meshes, and loads
# the model again. The wake-up turn after the cycle needs the model back
# and listed by the studio backend, the same view the app and the agent
# read. This script proves the two studio calls work before a real cycle
# runs, without touching the TripoSG generation.
#
# Modes:
#   -Mode check : read-only. Find the backend, check the credential, list
#                 loaded models, resolve the assistant model, print the
#                 GPU baseline. Exits 0 when the model resolves.
#   -Mode cycle : the full engine cycle without generation: unload,
#                 confirm the model is gone and the GPU dropped, load it
#                 again with the saved settings, confirm it is ready.
#                 Exits 0 only when the model is ready at the end.
#
# Run:  powershell -File engine_cycle_test.ps1 -Mode check
#       powershell -File engine_cycle_test.ps1 -Mode cycle
# Log:  engine_cycle_test_log.txt next to this script.
#
# Credential: same as run_triposg_cycle.ps1 (-ApiKey parameter, the
# environment variable, or the local key file the helper reads; keyless
# works when the admin enabled it).

param(
    [ValidateSet('check','cycle')]
    [string]$Mode = 'check',
    [string]$ApiKey = '',
    [string]$ModelPattern = 'qwen4-35b',
    [int]$PortHint = 8888,
    [int]$GpuFreeBelowMB = 2500
)

$ErrorActionPreference = 'Continue'
. (Join-Path $PSScriptRoot 'unsloth_engine.ps1')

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

$key = Get-StudioApiKey -ApiKey $ApiKey
$port = Find-StudioPort -PortHint $PortHint
if (-not $port) {
    Write-Log "FAIL: studio backend not found (hint $PortHint, studio root $Script:StudioRoot)."
} else {
    Write-Log "studio backend: port $port; api key: $(if ($key) { 'yes' } else { 'none (keyless mode)' })"
    $models = Get-LoadedStudioModels -Port $port -ApiKey $key
    if ($null -eq $models) {
        Write-Log 'FAIL: loaded-models call refused.'
        foreach ($line in (Get-StudioAuthHelp)) { Write-Log $line }
    } else {
        Write-Log "loaded models: $(($models | ForEach-Object { $_.id }) -join ', ')"
        $modelId = Resolve-AssistantModelId -Port $port -ApiKey $key -Pattern $ModelPattern
        if (-not $modelId) {
            Write-Log "FAIL: no loaded model matching '$ModelPattern'."
        } else {
            Write-Log "assistant model: $modelId; gpu used $(Get-GpuUsedMB) MB"
            if ($Mode -eq 'check') {
                $ok = $true
                Write-Log 'PASS: check mode (read-only).'
            } else {
                # Unload.
                $u = Invoke-StudioUnload -Port $port -ModelId $modelId -ApiKey $key
                Write-Log "unload: ok=$($u.ok) ($($u.detail))"
                if ($u.ok) {
                    $gone = Confirm-StudioModelGone -Port $port -ModelId $modelId -ApiKey $key
                    Write-Log "model gone from loaded list: $gone"
                    if (-not $gone) {
                        # Try to restore even when the unload did not stick.
                        $null = Invoke-StudioLoad -Port $port -ModelId $modelId -ApiKey $key
                        $null = Confirm-StudioReady -Port $port -ModelId $modelId -ApiKey $key -WaitSec 300
                    }
                    if ($gone) {
                        $gpuFreed = Confirm-GpuFreed -BelowMB $GpuFreeBelowMB
                        Write-Log "gpu used $(Get-GpuUsedMB) MB (freed below ${GpuFreeBelowMB}MB: $gpuFreed)"
                        # Load again.
                        $l = Invoke-StudioLoad -Port $port -ModelId $modelId -ApiKey $key
                        Write-Log "load call: ok=$($l.ok) status=$($l.status) $($l.text)"
                        $ready = Confirm-StudioReady -Port $port -ModelId $modelId -ApiKey $key
                        Write-Log "model ready after load: $ready"
                        $ok = $ready
                        Write-Log "PASS: cycle mode, model ready at end: $ready"
                        if (-not $ready) {
                            Write-Log 'NOTE: open Unsloth Studio and load the model manually if the chat stays down.'
                        }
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
