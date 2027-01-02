$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot 'review_saved_equipment_assets.py') -Options @('-nullrhi')
