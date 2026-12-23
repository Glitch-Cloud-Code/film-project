# unsloth_engine.ps1 - shared helpers for the Unsloth Studio model cycle.
#
# Dot-source this file from the cycle and test scripts:
#   . (Join-Path $PSScriptRoot 'unsloth_engine.ps1')
#
# The assistant model and TripoSG share one RTX 3070 (8 GB), so the cycle
# must unload the assistant model before generation and load it again after.
# Unsloth Studio owns the model lifecycle, so its backend API is the one
# control surface: it is the same view the app and the agent read, which is
# what the Strata cycle got wrong (it drove a bridge and left the app's own
# instance layer stale).
#
# Backend endpoints used (base http://127.0.0.1:<port>):
#   GET  /api/inference/loaded-models  loaded models (id, loaded)
#   POST /api/inference/unload         {model_path}  (409 while a turn generates)
#   POST /api/inference/load           {model_path, use_saved_settings}
#   GET  /api/inference/load-progress  {phase, fraction, ...}
#
# Authentication: every endpoint needs a Bearer token, unless the admin
# turned on keyless API access (Settings > API) for loopback callers. The
# key is read from, in order: the -ApiKey parameter, the environment
# variable UNSLOTH_STUDIO_API_KEY, the file named by UNSLOTH_STUDIO_KEY_FILE,
# or X:\tools\studio_api_key.txt. The key never lives inside the git repo:
# X:\tools is machine-local tooling space, outside any repository. With no
# key the calls go out keyless and a 401 means the user must do one of the
# two setup steps.

$Script:StudioRoot = 'X:\Unsloth\studio'

function Get-StudioApiKey {
    param([string]$ApiKey = '')
    if ($ApiKey) { return $ApiKey.Trim() }
    if ($env:UNSLOTH_STUDIO_API_KEY) { return $env:UNSLOTH_STUDIO_API_KEY.Trim() }
    # Key file locations, outside the git repo on purpose: an explicit path
    # from the environment, then the machine-local tools directory. The key
    # must never sit inside X:\film-project, which is a git repository.
    $candidates = @()
    if ($env:UNSLOTH_STUDIO_KEY_FILE) { $candidates += $env:UNSLOTH_STUDIO_KEY_FILE }
    $candidates += 'X:\tools\studio_api_key.txt'
    foreach ($keyFile in $candidates) {
        if (Test-Path $keyFile) { return (Get-Content $keyFile -Raw).Trim() }
    }
    return ''
}

function Get-StudioAuthHelp {
    return @(
        'The Unsloth Studio backend answered 401 (Not authenticated).',
        'Do ONE of these, then run the cycle again:',
        '  1. Studio Settings > API: create a full-access key (sk-unsloth-...)',
        '     and save it into X:\tools\studio_api_key.txt (outside any git',
        '     repo), or set the UNSLOTH_STUDIO_API_KEY environment variable.',
        '  2. Studio Settings > API: enable keyless API access with scope',
        '     "full", which lets loopback scripts call the API without a key.',
        'An inference-only key is not enough: it cannot load or unload models.'
    )
}

function Find-StudioPort {
    param([int]$PortHint = 8888)
    # The backend records itself in studio-<port>-<pid>.pid under the studio
    # root, and the port auto-increments when busy, so the pid files are the
    # source of truth. Probe each live candidate, then the hint as a last try.
    $candidates = @()
    try {
        $candidates = @(Get-ChildItem (Join-Path $Script:StudioRoot 'studio-*.pid') -ErrorAction Stop) |
            ForEach-Object {
                if ($_.Name -match '^studio-(\d+)-(\d+)\.pid$') {
                    [pscustomobject]@{ Port = [int]$Matches[1]; Pid = [int]$Matches[2] }
                }
            } |
            Where-Object {
                try { Get-Process -Id $_.Pid -ErrorAction Stop | Out-Null; $true } catch { $false }
            } | Sort-Object Port -Unique
    } catch { }
    $ports = @($candidates | ForEach-Object { $_.Port })
    if ($ports -notcontains $PortHint) { $ports += $PortHint }
    foreach ($p in $ports) {
        if (Test-StudioApi -Port $p) { return $p }
    }
    return $null
}

function Test-StudioApi {
    param([int]$Port)
    # Any HTTP answer means a server is on this port. 401 counts too: the
    # server is there, the credential is the question.
    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/inference/loaded-models" -Method GET -TimeoutSec 5
        return $true
    } catch {
        if ($_.Exception.Response) { return $true }
        return $false
    }
}

function Invoke-StudioJson {
    param(
        [int]$Port,
        [string]$Method = 'GET',
        [string]$Path = '/',
        $Body = $null,
        [string]$ApiKey = '',
        [int]$TimeoutSec = 60
    )
    # Never throws: the caller decides what a status code means. FastAPI
    # carries the reason in the JSON body ("detail"), which PowerShell puts
    # in ErrorDetails.Message, not in the exception message.
    $headers = @{}
    if ($ApiKey) { $headers['Authorization'] = "Bearer $ApiKey" }
    $result = [pscustomobject]@{ ok = $false; status = 0; body = $null; text = '' }
    try {
        $params = @{ Uri = "http://127.0.0.1:$Port$Path"; Method = $Method; Headers = $headers; TimeoutSec = $TimeoutSec }
        if ($null -ne $Body) {
            $params['Body'] = ($Body | ConvertTo-Json -Depth 5)
            $params['ContentType'] = 'application/json'
        }
        $resp = Invoke-RestMethod @params
        $result.ok = $true
        $result.status = 200
        $result.body = $resp
        $result.text = ($resp | ConvertTo-Json -Depth 6 -Compress)
    } catch {
        $code = 0
        try { $code = [int]$_.Exception.Response.StatusCode } catch { }
        $msg = ''
        try { $msg = [string]$_.ErrorDetails.Message } catch { }
        if (-not $msg) { $msg = [string]$_.Exception.Message }
        $result.status = $code
        $result.text = $msg
        if ($msg) {
            try {
                $d = $msg | ConvertFrom-Json
                if ($d.detail) { $result.text = [string]$d.detail }
            } catch { }
        }
    }
    return $result
}

function Get-LoadedStudioModels {
    param([int]$Port, [string]$ApiKey = '')
    # Returns the data array, or $null when the call failed (auth, server).
    $r = Invoke-StudioJson -Port $Port -Path '/api/inference/loaded-models' -ApiKey $ApiKey -TimeoutSec 30
    if (-not $r.ok) { return $null }
    return @($r.body.data)
}

function Resolve-AssistantModelId {
    param([int]$Port, [string]$ApiKey = '', [string]$Pattern = 'qwen4-35b')
    # Pick the assistant model from the loaded list. Embedding and audio
    # models are never the cycle target. With one candidate left, that one
    # wins even without a pattern hit, and the caller logs the choice.
    $models = Get-LoadedStudioModels -Port $Port -ApiKey $ApiKey
    if ($null -eq $models) { return $null }
    $llm = @($models | Where-Object { $_.id -and $_.id -notmatch 'bge|embed|rerank|whisper|speech|tts' })
    if (-not $llm.Count) { $llm = @($models | Where-Object { $_.id }) }
    $hit = @($llm | Where-Object { $_.id -imatch [regex]::Escape($Pattern) })
    if ($hit.Count -ge 1) { return [string]$hit[0].id }
    if ($llm.Count -eq 1) { return [string]$llm[0].id }
    return $null
}

function Invoke-StudioUnload {
    param([int]$Port, [string]$ModelId, [string]$ApiKey = '', [int]$WaitSec = 600)
    # The backend answers 409 while a chat turn is still generating on this
    # model. The turn that launched the cycle is exactly such a turn, so the
    # retry loop waits it out instead of failing (same pattern as the Strata
    # cycle's host-unload retry).
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        $r = Invoke-StudioJson -Port $Port -Method POST -Path '/api/inference/unload' -ApiKey $ApiKey -TimeoutSec 600 -Body @{ model_path = $ModelId }
        if ($r.ok) { return [pscustomobject]@{ ok = $true; detail = $r.text } }
        if ($r.status -eq 404 -or $r.text -imatch 'no longer loaded|not loaded|not found') {
            return [pscustomobject]@{ ok = $true; detail = 'already unloaded' }
        }
        if ($r.status -eq 409) {
            Write-EngineLog "unload: model still busy ($($r.text)); waiting for the turn to finish."
            Start-Sleep -Seconds 5
            continue
        }
        return [pscustomobject]@{ ok = $false; detail = "status $($r.status): $($r.text)" }
    }
    return [pscustomobject]@{ ok = $false; detail = 'unload timed out waiting for the model to go idle' }
}

function Confirm-StudioModelGone {
    param([int]$Port, [string]$ModelId, [string]$ApiKey = '', [int]$WaitSec = 180)
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        $models = Get-LoadedStudioModels -Port $Port -ApiKey $ApiKey
        if ($null -ne $models) {
            $still = @($models | Where-Object { $_.id -eq $ModelId })
            if (-not $still.Count) { return $true }
        }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Get-GpuUsedMB {
    $out = & nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null
    $val = 0
    foreach ($line in @($out)) {
        $n = 0
        $text = ($line | Out-String).Trim()
        if ([int]::TryParse($text, [ref]$n) -and $n -gt $val) { $val = $n }
    }
    return $val
}

function Confirm-GpuFreed {
    param([int]$BelowMB = 2500, [int]$WaitSec = 120)
    # TripoSG needs most of the 8 GB. The deskop shell keeps some VRAM, so
    # this is a safety check, not a hard gate: the caller logs the outcome.
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        if ((Get-GpuUsedMB) -le $BelowMB) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Invoke-StudioLoad {
    param([int]$Port, [string]$ModelId, [string]$ApiKey = '', [int]$TimeoutSec = 1800)
    # use_saved_settings takes every load setting this request leaves unset
    # from the model's saved launch settings, so the reload restores the
    # user's context length, GPU layers and vision choices.
    $body = @{ model_path = $ModelId; use_saved_settings = $true }
    return Invoke-StudioJson -Port $Port -Method POST -Path '/api/inference/load' -ApiKey $ApiKey -TimeoutSec $TimeoutSec -Body $body
}

function Confirm-StudioReady {
    param([int]$Port, [string]$ModelId, [string]$ApiKey = '', [int]$WaitSec = 900)
    # Ready means: the studio backend lists the model (the same view the app
    # and the agent read) and no load phase is still running. Two passes in
    # a row, so one optimistic listing cannot end the wait early.
    $deadline = (Get-Date).AddSeconds($WaitSec)
    $streak = 0
    while ((Get-Date) -lt $deadline) {
        $models = Get-LoadedStudioModels -Port $Port -ApiKey $ApiKey
        $listed = $false
        if ($null -ne $models) { $listed = [bool]@($models | Where-Object { $_.id -eq $ModelId }).Count }
        $loading = $false
        $p = Invoke-StudioJson -Port $Port -Path '/api/inference/load-progress' -ApiKey $ApiKey -TimeoutSec 15
        if ($p.ok -and $p.body.phase -and $p.body.phase -ne 'ready') { $loading = $true }
        if ($listed -and -not $loading) {
            $streak++
            if ($streak -ge 2) { return $true }
        } else {
            $streak = 0
        }
        Start-Sleep -Seconds 10
    }
    return $false
}

function Write-EngineLog {
    param([string]$Text)
    # Optional sink: the calling script sets $EngineLogPath at its top level.
    # Dot-sourced functions see caller-scope variables, so this picks the
    # caller's log without an explicit parameter.
    if ($EngineLogPath -and (Test-Path (Split-Path -Parent $EngineLogPath))) {
        "$(Get-Date -Format 'HH:mm:ss') $Text" | Out-File $EngineLogPath -Append -Encoding utf8
    }
}
