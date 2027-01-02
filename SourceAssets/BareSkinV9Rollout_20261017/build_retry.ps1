param([ValidateRange(1,1440)][int]$MaxWaitMinutes=240,[int]$RetrySeconds=300)
$ErrorActionPreference='Stop'
$project=Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$queue=Join-Path $project 'Tools/Build'
# The queue owns scheduling, timeouts and build recovery. Never replay a failed job.
& (Join-Path $queue 'Build-Editor.ps1') -WaitForEditor -WaitMinutes $MaxWaitMinutes
