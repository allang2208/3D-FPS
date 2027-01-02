param([string[]]$Targets=@('FPSGAMEEditor'))
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($Targets.Count -ne 1 -or $Targets[0] -ne 'FPSGAMEEditor') { throw 'This compatibility entry supports FPSGAMEEditor only.' }
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor
