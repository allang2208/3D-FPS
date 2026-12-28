# Preserve R10. The new rig uses the same native motion and fitted support.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R11')
$ErrorActionPreference='Stop'
$kit=Split-Path $PSScriptRoot -Parent
& "$kit/Stride/prepare.ps1" -Edition $Edition
$env:AF_TEN=Join-Path $env:AF_BASE 'Garments/R10'
$stock=Join-Path $env:AF_BASE 'Garments/R11'
if(!(Test-Path -LiteralPath "$stock/Author/Tracks/all.npz")){$stock=$env:AF_TEN}
$dir=Join-Path $env:DN_WORK 'Author/Tracks'
New-Item -ItemType Directory -Path $dir|Out-Null
foreach ($file in 'all.npz','all.json','manifest.json'){
    Copy-Item -LiteralPath "$stock/Author/Tracks/$file" -Destination $dir
}
foreach ($file in 'tailored.npz','high.npz'){
    Copy-Item -LiteralPath "$env:AF_TEN/Author/$file" -Destination "$env:DN_WORK/Author/$file" -Force
}
Copy-Item "$stock/Game/*.png" -Destination "$env:DN_WORK/Game" -Force
