param([string]$ScriptName,[int]$RequestTimeoutSeconds=3600,[int]$QueueWaitSeconds=60)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if (!$ScriptName -or $ScriptName -eq 'read_m4.py') {
    $result = Join-Path $project ('Work/PLR-HANDS-R01-' + [guid]::NewGuid().ToString('N'))
    & python -B (Join-Path $project 'SourceAssets/ProductionMasters_20261228/PlayerSources/PLR-HANDS-R01/rebuild.py') $result
    if ($LASTEXITCODE -ne 0) {throw 'Offline hand extraction failed.'}
    Write-Output $result
    return
}
# Never let pre-V10 bulk writers replace the current packages.
if ($ScriptName -notin @('read_clips_true.py','reread_changed.py')) {
    throw 'Retired V9 publishing route. Use BareSkinV10_20261226/Independent.md for the approved binding workflow.'
}
$minutes=[Math]::Min(1440,[Math]::Max(1,[Math]::Ceiling(($QueueWaitSeconds + $RequestTimeoutSeconds) / 60.0)))
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot $ScriptName) -Options @('-nullrhi') -WaitMinutes $minutes
