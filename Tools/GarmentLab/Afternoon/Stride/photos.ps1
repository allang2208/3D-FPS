# Recreate the paired photographs only on request. Master files and game packages are read-only.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [ValidateSet('CPU','OPTIX')][string]$Device='OPTIX')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$base=Join-Path $project 'SourceAssets/Afternoon/Garments'
$env:DN_WORK="$base/R10"
$env:AF_RES='100'
$env:AF_DEVICE=$Device
$group="F:/FPSGAMEData/ArtReviews/Afternoon/20261227-Stride-R10/Photographs/$Run"
if(Test-Path -LiteralPath $group){throw 'Choose a fresh group name'}
foreach($revision in 'R10','R9'){
    $dest="$group/$revision"
    New-Item -ItemType Directory -Path $dest|Out-Null
    $env:AF_SAMPLES='28'
    & $Blender -b --factory-startup -t 7 "$base/$revision/Author/Afternoon_WhiteDragon.blend" --python-exit-code 1 --python "$PSScriptRoot/photos.py" -- $dest silhouette skirt portrait back hip fold fall *> "$dest/render.log"
    if($LASTEXITCODE){throw "Studio $revision"}
    $env:AF_SAMPLES='20'
    & $Blender -b --factory-startup -t 7 "$base/$revision/Author/Afternoon_WhiteDragon.blend" --python-exit-code 1 --python "$PSScriptRoot/photos.py" -- $dest crouch kneel slide rise run *> "$dest/rim.log"
    if($LASTEXITCODE){throw "Motion $revision"}
}
Copy-Item -LiteralPath "$PSScriptRoot/photos.html" -Destination "$group/index.html"
