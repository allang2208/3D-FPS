param([ValidateSet('Editor','Game')][string]$Target='Editor',[int[]]$IsolatedEditorPids=@(),[ValidateRange(1,64)][int]$MaxParallelActions=4)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
if ($Target -ne 'Editor') { throw 'For a requested game package use the packaging queue. This entry only builds FPSGAMEEditor.' }
# Preserve the existing editor protection. V4.2 owns exclusion decisions.
if ($IsolatedEditorPids.Count) { Write-Verbose 'The shared queue handles all editor locks. No process exemptions are granted.' }
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor -MaxParallelActions $MaxParallelActions -AllEditors
