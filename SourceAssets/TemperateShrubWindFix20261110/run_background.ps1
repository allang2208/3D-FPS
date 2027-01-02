# Rebuild editable inputs only. The 2026 authoring jobs predate the live palette.
[CmdletBinding()]
param([string]$ScriptName, [string]$Output, [string]$Python='python')
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$allowed = @('install_assets.py')
if ($ScriptName -and $allowed -contains $ScriptName) {
    & (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot $ScriptName)
    return
}
if ($ScriptName -and $ScriptName -notlike 'capture*.py' -and $ScriptName -notlike 'read*.py') {
    throw 'Legacy publishing is retired. Use the offline entry without ScriptName. No packages were written.'
}
$entry = Join-Path $project 'SourceAssets/ProductionMasters_20261228/NatureSources/ENV-FOREST-R01/rebuild.py'
if (!$Output) {
    & $Python -B -X utf8 $entry
    if ($LASTEXITCODE -ne 0) { throw "Offline recovery failed: $LASTEXITCODE" }
    return
}
& $Python -B -X utf8 $entry --output $Output
if ($LASTEXITCODE -ne 0) { throw "Offline rebuild failed: $LASTEXITCODE" }
Write-Output $Output
