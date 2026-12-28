param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R15')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$env:AF_BASE="$root/SourceAssets/Afternoon"
$env:AF_DAY="$env:AF_BASE/Heads/R14"
$env:DN_WORK="$env:AF_BASE/Garments/$Edition"
$target="F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Garments/$Edition"
if((Test-Path -LiteralPath $env:DN_WORK) -or (Test-Path -LiteralPath $target)){throw 'Choose a fresh edition'}
New-Item -ItemType Directory -Path $target|Out-Null
New-Item -ItemType Junction -Path $env:DN_WORK -Target $target|Out-Null
foreach($key in 'Author','Game','Logs'){New-Item -ItemType Directory -Path "$target/$key"|Out-Null}
Copy-Item -LiteralPath "$env:AF_DAY/Author/rig.json" -Destination "$target/Author"
