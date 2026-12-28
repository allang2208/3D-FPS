# Dedicated head edition. R6 remains the everyday garment and cloth donor.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R12')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$env:AF_BASE="$project/SourceAssets/Afternoon"
$env:AF_SIX="$env:AF_BASE/Garments/R6"
$env:AF_HEADS="$env:AF_BASE/Heads/R2"
$env:DN_WORK="$env:AF_BASE/Heads/$Edition"
$dest="F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Heads/$Edition"
if((Test-Path -LiteralPath $env:DN_WORK) -or (Test-Path -LiteralPath $dest)){throw 'Use an unoccupied revision'}
New-Item -ItemType Directory -Path $dest|Out-Null
New-Item -ItemType Junction -Path $env:DN_WORK -Target $dest|Out-Null
foreach($k in 'Source','Author','Game','Logs'){New-Item -ItemType Directory -Path "$dest/$k"|Out-Null}
Copy-Item -LiteralPath "$env:AF_SIX/Author/rig.json" -Destination "$dest/Author"
Copy-Item -LiteralPath "$env:AF_HEADS/Source/Sea.png" -Destination "$dest/Source"
Copy-Item -Path "$env:AF_SIX/Hood/Game/Hood_*.png" -Destination "$dest/Game"
Write-Output $dest
