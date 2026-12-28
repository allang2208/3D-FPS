param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Version='R2')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../../..").Path
$env:TIDE_PROJECT=$project
$env:AF_BASE="$project/SourceAssets/Afternoon"
$env:DN_WORK="$env:AF_BASE/Garments/R15"
$env:AF_DAY="$env:AF_BASE/Heads/R14"
$env:AF_SIX="$env:AF_BASE/Garments/R6"
$env:TIDE_SRC="$env:AF_BASE/Tideline/R1"
$env:STAR="$env:AF_BASE/Tideline/$Version"
$env:TIDE_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Tideline-$Version"
$env:STAR_BATCH="F:/FPSGAMEData/ArtProduction/Afternoon/Tideline/$Version"
$target="F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Tideline/$Version"
if((Test-Path -LiteralPath $target) -or (Test-Path -LiteralPath $env:STAR) -or (Test-Path -LiteralPath $env:TIDE_REVIEW)){throw 'Choose a new revision'}
New-Item -ItemType Directory -Force -Path $target,$env:TIDE_REVIEW,$env:STAR_BATCH|Out-Null
New-Item -ItemType Junction -Path $env:STAR -Target $target|Out-Null
foreach($k in 'Masters','Tracks','Logs'){New-Item -ItemType Directory -Path "$target/$k"|Out-Null}
Write-Output $target
