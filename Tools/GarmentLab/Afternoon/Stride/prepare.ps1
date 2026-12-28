# R9 owns the original cut and cloth. The unchanged maps and rig live in R11.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
      [string]$Store='F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Garments')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK=Join-Path $env:AF_BASE "Garments/$Edition"
$env:AF_PREVIOUS=Join-Path $env:AF_BASE 'Garments/R9'
$dest=Join-Path $Store $Edition
if ((Test-Path -LiteralPath $dest) -or (Test-Path -LiteralPath $env:DN_WORK)) {throw 'Choose an unused batch'}
New-Item -ItemType Directory -Path $dest |Out-Null
New-Item -ItemType Junction -Path $env:DN_WORK -Target $dest |Out-Null
foreach($d in 'Author','Game','Logs','Pattern','Overlays/Pattern','Maps'){
    New-Item -ItemType Directory -Path "$env:DN_WORK/$d" -Force|Out-Null
}
$stock=Join-Path $env:AF_BASE 'Garments/R11'
if(!(Test-Path -LiteralPath "$stock/Author/rig.json")){$stock=$env:AF_PREVIOUS}
foreach($f in 'rig.json','measure.json','form.npz','tailored.npz','high.npz','motion.json','atlas.json','overlays.json'){
    $cut=if($f -in 'tailored.npz','high.npz'){$env:AF_PREVIOUS}else{$stock}
    Copy-Item -LiteralPath "$cut/Author/$f" -Destination "$env:DN_WORK/Author"
}
Copy-Item "$stock/Game/*.png" -Destination "$env:DN_WORK/Game"
Copy-Item "$env:AF_PREVIOUS/Game/Cloth_*.png" -Destination "$env:DN_WORK/Game" -Force
Copy-Item "$stock/Maps/*.png" -Destination "$env:DN_WORK/Maps"
foreach($f in 'Pattern/forms.json','Overlays/Pattern/forms.json'){
    Copy-Item -LiteralPath "$stock/$f" -Destination "$env:DN_WORK/$f"
}
