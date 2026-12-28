$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../../..").Path
$env:AF_BASE="$project/SourceAssets/Afternoon"
$env:TIDE3="$env:AF_BASE/Tideline/R3"
$env:TIDE_REVIEW='F:/FPSGAMEData/ArtReviews/Afternoon/20261228-Tideline-R3'
$env:PROOF='F:/FPSGAMEData/ArtProduction/Afternoon/Tideline/R3'
$target='F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Tideline/R3'
foreach($p in $target,$env:TIDE3,$env:TIDE_REVIEW,$env:PROOF){if(Test-Path -LiteralPath $p){throw "Preserving $p"}}
New-Item -ItemType Directory -Force -Path "$target/Logs","$target/Game","$target/Fx",$env:TIDE_REVIEW,$env:PROOF|Out-Null
New-Item -ItemType Junction -Path $env:TIDE3 -Target $target|Out-Null
Write-Output $target
