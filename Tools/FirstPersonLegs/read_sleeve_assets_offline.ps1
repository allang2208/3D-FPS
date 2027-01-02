$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot 'read_sleeve_assets_offline.py') -Options @('-nullrhi')
