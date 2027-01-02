# Explicit authoring only. Never publish the result into the live project.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('potion','lamp','tailoring')][string]$Branch,
    [Parameter(Mandatory)][string]$HostDirectory,
    [string]$Python="$env:USERPROFILE/AppData/Local/Programs/Python/Python311/python.exe"
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../../..')).Path
$target=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($HostDirectory)
$entry=switch ($Branch) {
    'potion' {Join-Path $project 'Tools/AlchemyWorkbench/install_minigame_assets_r3.py'}
    'lamp' {Join-Path $project 'Tools/Items/Searchlight12/import_defense.py'}
    'tailoring' {Join-Path $PSScriptRoot 'apply_tailoring_lod.py'}
}
& $Python -I -B -X utf8 (Join-Path $PSScriptRoot 'prepare_host.py') $Branch.ToLowerInvariant() $target
if ($LASTEXITCODE) {throw 'Candidate inputs changed or host exists. No UE launch.'}
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $entry -ProjectFile (Join-Path $target 'LodCandidate.uproject') -Options @('-NullRHI')
if ($LASTEXITCODE) {throw 'Check this ticket before any further operation.'}
$reports=@(Get-ChildItem -LiteralPath (Join-Path $target 'Saved/LodRestore') -File -Recurse -Filter 'saved.json')
if ($reports.Count -ne 1) {throw 'Isolated save missing or ambiguous. Keep the host separate.'}
Write-Output $reports[0].FullName
