$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
# One admitted capture. Do not silently repeat the last operation.
& (Join-Path $queue 'Invoke-UEPython.ps1') -ScriptPath (Join-Path $PSScriptRoot 'extract_fit_inputs.py') -Options @('-nullrhi','-KaitlinCaptureAll')
