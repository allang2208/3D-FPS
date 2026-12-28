# Explicit clothing review only. No game or interactive editor.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$lab=$PSScriptRoot
$kit=Split-Path $lab -Parent
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK="$env:AF_BASE/Garments/R9"
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
$py=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab/env/drape/Scripts/python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
if (Test-Path $env:AF_REVIEW){throw 'Choose a fresh inspection directory'}
New-Item -ItemType Directory -Path "$env:AF_REVIEW/Final","$env:AF_REVIEW/Previous"|Out-Null
& $py "$lab/measure.py"
if ($LASTEXITCODE){throw 'mesh checks'}
& $Blender --background --factory-startup -t 5 --python-exit-code 1 --python "$kit/Fit/overlap.py" -- Coverage contour tide skin
if ($LASTEXITCODE){throw 'coverage'}
$master="$env:DN_WORK/Author/Afternoon_WhiteDragon.blend"
$env:AF_RES='100'
$env:AF_SAMPLES='10'
& $Blender --background --factory-startup -t 6 "$env:AF_BASE/Garments/R8/Author/Afternoon_WhiteDragon.blend" --python-exit-code 1 --python "$kit/Shell/render_scales.py" -- "$env:AF_REVIEW/Previous" skirt split sweep astern wake
if ($LASTEXITCODE){throw 'R8 reference views'}
$env:AF_SAMPLES='13'
& $Blender --background --factory-startup -t 7 $master --python-exit-code 1 --python "$kit/Shell/render_scales.py" -- "$env:AF_REVIEW/Final" skirt silhouette split sweep wake astern standing right relaxed boots underarm backplate
if ($LASTEXITCODE){throw 'final views'}
& $Blender --background --factory-startup -t 6 $master --python-exit-code 1 --python "$kit/Contour/motion_views.py" -- Coverage
if ($LASTEXITCODE){throw 'motion'}
& $Blender --background --factory-startup -t 4 $master --python-exit-code 1 --python "$kit/Contour/distance_views.py"
if ($LASTEXITCODE){throw 'distance views'}
& $py "$lab/report.py"
if ($LASTEXITCODE){throw 'inspection summary'}
