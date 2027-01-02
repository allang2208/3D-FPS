# Delegate to the shared queue. Do not compile the packaged game by default.
param([string[]]$Targets=@('FPSGAMEEditor'))
$ErrorActionPreference='Stop'
if ($Targets.Count -ne 1 -or $Targets[0] -ne 'FPSGAMEEditor') { throw 'Only FPSGAMEEditor is supported here.' }
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
& (Join-Path $project 'Tools/Build/Build-Editor.ps1')
