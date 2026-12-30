param([ValidateSet('wire','dedicated','authority')][string]$Mode='wire',[ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='listen1')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$python=(Get-Command python.exe -CommandType Application|Select-Object -First 1).Source
& "$project/Tools/Build/Invoke-QueuedTask.ps1" -Kind Review -Label "Pulse $Mode $Run" -Program $python -ArgumentList @("$PSScriptRoot/network.py",$Run,$Mode) -RequiredMB 10500 -RequiredCommitMB 15360 -AssetMutex
exit $LASTEXITCODE
