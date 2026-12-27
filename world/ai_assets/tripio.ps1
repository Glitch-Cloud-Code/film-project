# tripio.ps1 - kept for old commands and notes; the tool is tripio.py (guide: TRIPIO.md).
#   powershell -File tripio.ps1 -Refs banana,chair [-Faces 3000] [-Force]
param(
    [Parameter(Mandatory = $true)][string[]]$Refs,
    [int]$Faces = 20000,
    [int]$Steps = 50,
    [double]$Guidance = 7.0,
    [switch]$Force,
    [switch]$NoContinue   # accepted for old commands; no longer needed
)
$g = $Guidance.ToString([System.Globalization.CultureInfo]::InvariantCulture)
$a = @((Join-Path $PSScriptRoot 'tripio.py'), 'run') + $Refs + @('--faces', $Faces, '--steps', $Steps, '--guidance', $g)
if ($Force) { $a += '--force' }
& python @a
exit $LASTEXITCODE
