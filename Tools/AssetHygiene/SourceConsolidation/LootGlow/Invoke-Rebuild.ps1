# Build only in a new host. No production package is loaded or replaced.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$HostDirectory,
    [string]$Python="python"
)
$ErrorActionPreference='Stop'
$edition=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$project=Get-Item -LiteralPath $edition
while ($project -and !(Test-Path -LiteralPath (Join-Path $project.FullName 'FPSGAME.uproject') -PathType Leaf)) {
    $project=$project.Parent
}
if (!$project) { throw 'FPSGAME root missing' }
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($HostDirectory)
& $Python -I -B -X utf8 (Join-Path $PSScriptRoot 'edition.py') $target
if ($LASTEXITCODE) { throw 'Check the authoring set and choose an unused Work directory.' }
$entry=Join-Path $edition 'Tools/AssetPipeline/build_loot_glow.py'
& (Join-Path $project.FullName 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $entry -ProjectFile (Join-Path $target 'LootGlow.uproject') -Options @('-NullRHI') -OutputPath (Join-Path $target 'queue.log')
if ($LASTEXITCODE) { throw 'Preserve this host for review. Never replay into it.' }
$record=Join-Path $target 'LootGlow.saved.json'
$report=Get-Content -LiteralPath $record -Raw -Encoding utf8 | ConvertFrom-Json
if (!$report.saved.M_LootBeam -or !$report.saved.M_LootCenter -or $report.livePublished -ne $false) {
    throw 'Pair incomplete. Retain for diagnosis only.'
}
Write-Output $record
