# Queue the complete headless import. The queue selects the editor build.
$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$entry = Join-Path $PSScriptRoot 'import_quick_combat_swing.py'
& (Join-Path $project 'Tools/Build/Invoke-UEPython.ps1') -ScriptPath $entry -Options @('-nullrhi')
