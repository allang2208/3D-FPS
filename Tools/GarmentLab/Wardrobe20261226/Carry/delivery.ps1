$ErrorActionPreference='Stop'
$review="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry/Compare"
& python "$PSScriptRoot/catalog.py"
if($LASTEXITCODE){throw 'camera catalogue'}
& node "$PSScriptRoot/gallery_check.cjs" $review
if($LASTEXITCODE){throw 'incomplete gallery'}
& python "$PSScriptRoot/evidence.py"
if($LASTEXITCODE){throw 'incomplete evidence'}
& "$PSScriptRoot/boards.ps1"
Write-Output 'CARRY_DELIVERY_FINISHED'
