# Make a static R7 review. No pose, camera, lighting or render settings are saved into the source.
param([ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition='R7',
    [ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run='20261227-Nacre-R7',
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$master=Join-Path $project "SourceAssets/Afternoon/Garments/$Edition/Author/Afternoon_WhiteDragon.blend"
$out="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
if(Test-Path -LiteralPath $out){throw 'Choose a new review name'}
New-Item -ItemType Directory -Path $out|Out-Null
$views=@('portrait','chest','shoulder','detail','flank','diffuse','standing','grazing','relaxed','silhouette','right','back','front')
$env:AF_RES='100'
$env:AF_SAMPLES='18'
& $Blender --background --factory-startup -t 8 $master --python-exit-code 1 --python "$PSScriptRoot/../Shell/render_scales.py" -- $out @views *> "$out/render.log"
$code=$LASTEXITCODE
Get-Content "$out/render.log" -Tail 8
if($code){throw 'Render interrupted'}
Copy-Item -LiteralPath "$PSScriptRoot/index.html" -Destination "$out/index.html"
