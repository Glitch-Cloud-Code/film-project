# polystrata_engine.ps1 - shared helpers for the PolyStrata model cycle.
#
# Dot-source this file from the cycle and test scripts:
#   . (Join-Path $PSScriptRoot 'polystrata_engine.ps1')
#
# The assistant model and TripoSG share one RTX 3070 (8 GB), so the cycle
# must unload the assistant model before generation and load it again after.
# PolyStrata's server owns the model lifecycle, so its HTTP API is the one
# control surface: GET /api/models/current is the same view the web page and
# the agent read, which is what the Strata cycle got wrong (it drove a bridge
# and left the app's own instance layer stale).
#
# Server endpoints used (base http://127.0.0.1:<port>):
#   GET  /api/models/current   {model, name, loaded}
#   POST /api/models/unload    {}  -> {"status": "unloaded"|"not loaded"}, 409 "busy" while a request runs
#   POST /api/models/load      {"model": name}  (blocking: answers only once the engine is ready)
#
# Authentication: none on this install (the server runs without an api_key).
# If a key is ever set, pass -ApiKey or set POLYSTRATA_API_KEY; the helper
# then sends a Bearer token. The control routes need Content-Type
# application/json and no foreign Origin; Invoke-RestMethod satisfies both.
#
# Safety net: after an unload the next request starts the engine again, so a
# failed reload never leaves the flow broken - it only makes the next turn
# wait for a cold load. The scripts still reload explicitly and confirm.

function Get-PolyStrataApiKey {
    param([string]$ApiKey = '')
    if ($ApiKey) { return $ApiKey.Trim() }
    if ($env:POLYSTRATA_API_KEY) { return $env:POLYSTRATA_API_KEY.Trim() }
    return ''
}

function Find-PolyStrataPort {
    param([int]$PortHint = 8080)
    # The server process carries its port on the command line (serve/server.py
    # --port N, started by the launcher .bat). Read those first, then the hint
    # and the historical ports as fallbacks. Any HTTP answer means the server
    # is there; a 401 counts too (the credential is the question, not the port).
    $candidates = @()
    try {
        $procs = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction Stop)
        foreach ($p in $procs) {
            if ($p.CommandLine -match 'server\.py|polystrata\.py' -and $p.CommandLine -match '--port\s+(\d+)') {
                $candidates += [int]$Matches[1]
            }
        }
    } catch { }
    $candidates += $PortHint
    $candidates += 18500, 9931
    foreach ($p in @($candidates | Sort-Object -Unique)) {
        if (Test-PolyStrataApi -Port $p) { return $p }
    }
    return $null
}

function Test-PolyStrataApi {
    param([int]$Port)
    try {
        $null = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/api/models/current" -Method GET -TimeoutSec 5
        return $true
    } catch {
        if ($_.Exception.Response) { return $true }
        return $false
    }
}

function Invoke-PolyStrataJson {
    param(
        [int]$Port,
        [string]$Method = 'GET',
        [string]$Path = '/',
        $Body = $null,
        [string]$ApiKey = '',
        [int]$TimeoutSec = 60
    )
    # Never throws: the caller decides what a status code means. The server
    # carries the reason in the JSON body ("error.message"), which PowerShell
    # puts in ErrorDetails.Message, not in the exception message.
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
                if ($d.error.message) { $result.text = [string]$d.error.message }
                elseif ($d.error) { $result.text = [string]$d.error }
            } catch { }
        }
    }
    return $result
}

function Get-PolyStrataCurrent {
    param([int]$Port, [string]$ApiKey = '')
    # Returns @{ Name; Loaded } for the model in use, or $null when the call
    # failed (server down, key wrong). The name survives an unload: the server
    # still answers with the current model and loaded=false.
    $r = Invoke-PolyStrataJson -Port $Port -Path '/api/models/current' -ApiKey $ApiKey -TimeoutSec 30
    if (-not $r.ok) { return $null }
    return @{ Name = [string]$r.body.name; Loaded = [bool]$r.body.loaded }
}

function Invoke-PolyStrataUnload {
    param([int]$Port, [string]$ApiKey = '', [int]$WaitSec = 600)
    # The server answers 409 "busy" while a request is running or queued. The
    # turn that launched the cycle is exactly such a request in the harnesses
    # that keep the stream open, so the retry loop waits it out instead of
    # failing (same pattern as the Strata and Unsloth cycles' busy retry).
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        $r = Invoke-PolyStrataJson -Port $Port -Method POST -Path '/api/models/unload' -ApiKey $ApiKey -TimeoutSec 120 -Body @{}
        if ($r.ok) { return [pscustomobject]@{ ok = $true; detail = $r.text } }
        if ($r.status -eq 409) {
            Write-EngineLog "unload: a request is still running ($($r.text)); waiting for it to finish."
            Start-Sleep -Seconds 5
            continue
        }
        return [pscustomobject]@{ ok = $false; detail = "status $($r.status): $($r.text)" }
    }
    return [pscustomobject]@{ ok = $false; detail = 'unload timed out waiting for the server to go idle' }
}

function Confirm-PolyStrataUnloaded {
    param([int]$Port, [string]$ApiKey = '', [int]$WaitSec = 180)
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        $cur = Get-PolyStrataCurrent -Port $Port -ApiKey $ApiKey
        if ($null -ne $cur -and -not $cur.Loaded) { return $true }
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
    # TripoSG needs most of the 8 GB. The desktop shell keeps some VRAM, so
    # this is a safety check, not a hard gate: the caller logs the outcome.
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        if ((Get-GpuUsedMB) -le $BelowMB) { return $true }
        Start-Sleep -Seconds 3
    }
    return $false
}

function Invoke-PolyStrataLoad {
    param([int]$Port, [string]$ModelName, [string]$ApiKey = '', [int]$WaitSec = 1200)
    # POST /api/models/load is blocking: it answers only once the engine is
    # ready (503 GpuBusy carries Retry-After). Retry on busy and on a failed
    # start until the deadline, so a slow VRAM release does not lose the reload.
    $deadline = (Get-Date).AddSeconds($WaitSec)
    while ((Get-Date) -lt $deadline) {
        $r = Invoke-PolyStrataJson -Port $Port -Method POST -Path '/api/models/load' -ApiKey $ApiKey -TimeoutSec 900 -Body @{ model = $ModelName }
        if ($r.ok) { return [pscustomobject]@{ ok = $true; detail = $r.text } }
        if ($r.status -eq 503 -or $r.status -eq 409 -or $r.status -eq 0) {
            Write-EngineLog "load: not ready yet ($($r.text)); retrying."
            Start-Sleep -Seconds 10
            continue
        }
        return [pscustomobject]@{ ok = $false; detail = "status $($r.status): $($r.text)" }
    }
    return [pscustomobject]@{ ok = $false; detail = 'load timed out waiting for the engine to become ready' }
}

function Confirm-PolyStrataReady {
    param([int]$Port, [string]$ApiKey = '', [int]$WaitSec = 900)
    # Ready means the same view the web page and the agent read: the current
    # model reports loaded=true. Two polls in a row, so one optimistic answer
    # cannot end the wait early. (After the blocking load call this is fast;
    # it also covers the auto-reload path, where the next request started the
    # engine without an explicit load.)
    $deadline = (Get-Date).AddSeconds($WaitSec)
    $streak = 0
    while ((Get-Date) -lt $deadline) {
        $cur = Get-PolyStrataCurrent -Port $Port -ApiKey $ApiKey
        if ($null -ne $cur -and $cur.Loaded) {
            $streak++
            if ($streak -ge 2) { return $true }
        } else {
            $streak = 0
        }
        Start-Sleep -Seconds 5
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