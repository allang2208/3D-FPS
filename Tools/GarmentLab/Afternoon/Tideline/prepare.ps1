# New candidate run only. Keep approved master files outside this worktree.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Version='R1')
$ErrorActionPreference='Stop'
$env:TIDE_PROJECT=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$env:AF_BASE="$env:TIDE_PROJECT/SourceAssets/Afternoon"
$env:DN_WORK="$env:AF_BASE/Garments/R15"
$env:AF_DAY="$env:AF_BASE/Heads/R14"
$env:TIDE_SRC="$env:AF_BASE/Tideline/$Version"
$env:TIDE_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Tideline-$Version"
$env:TIDE_ANCHORS="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-GodSpace/Carry05"
$target="F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Tideline/$Version"
if((Test-Path $env:TIDE_SRC) -or (Test-Path $target) -or (Test-Path $env:TIDE_REVIEW)){throw 'Use a new edition'}
New-Item -ItemType Directory -Force -Path $target,"$env:AF_BASE/Tideline",$env:TIDE_REVIEW|Out-Null
New-Item -ItemType Junction -Path $env:TIDE_SRC -Target $target|Out-Null
foreach($p in 'Candidates','Inputs','Guides','Logs'){New-Item -ItemType Directory -Path "$target/$p"|Out-Null}
foreach($num in '064','076','092','108','120','180'){Copy-Item -LiteralPath "$env:TIDE_ANCHORS/pose_$num.csv" -Destination "$target/Inputs"}
Write-Output $target
