param([switch]$CompileOnly)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($CompileOnly) { throw 'The old no-link review target was retired. Use Build-Editor.ps1 for a complete editor build.' }
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor
