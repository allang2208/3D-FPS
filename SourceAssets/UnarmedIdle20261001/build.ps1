$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor
