# PolyStrata before_load hook: refuse to start the LLM engine while a
# TripoSG generation cycle owns the GPU.
#
# Why: after an unload the server cold-starts the engine on the next
# request. If a generation job is running at that moment, the engine and
# TripoSG fight over the one 8 GB card: prefill crawls (observed: 38,808 of
# 50,655 tokens stuck for ~20 min), the engine_silence_s watchdog ends the
# engine, and the request dies with 0 tokens. With before_load_strict in the
# model config, a refused hook answers that request 503 with this reason -
# instant and clear - instead of freezing for half an hour.
#
# The cycle creates generation.lock before unloading and deletes it before
# calling POST /api/models/load, so the cycle's own reload is never blocked.
#
# Fail-open: any error exits 0, so normal loads are never blocked. A stale
# lock (older than MaxAgeMin, e.g. a cycle that died) also exits 0.
param(
    [string]$LockPath = (Join-Path $PSScriptRoot 'generation.lock'),
    [int]$MaxAgeMin = 120
)
try {
    if (Test-Path $LockPath) {
        $ageMin = ((Get-Date) - (Get-Item $LockPath).LastWriteTime).TotalMinutes
        if ($ageMin -le $MaxAgeMin) {
            [Console]::Error.WriteLine(
                "generation cycle owns the GPU (lock age $([int]$ageMin) min); the engine stays unloaded to avoid VRAM thrash")
            exit 1
        }
    }
} catch {
    # fail-open
}
exit 0