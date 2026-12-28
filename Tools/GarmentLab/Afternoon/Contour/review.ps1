# Only run on an explicit request for the wardrobe check. Requires a named fresh output folder.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$lab=$PSScriptRoot
$kit=Split-Path $lab -Parent
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK="$env:AF_BASE/Garments/R8"
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
$py=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab/env/drape/Scripts/python.exe'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
if (Test-Path $env:AF_REVIEW){throw 'Choose a new group of inspection renders'}
if (!(Test-Path "$env:DN_WORK/Author/motion.json")) {throw 'Capture the native motion with publish.ps1 -SampleContour first'}
New-Item -ItemType Directory -Path "$env:AF_REVIEW/Final"|Out-Null
& $py "$lab/measure.py"
if ($LASTEXITCODE){throw 'mesh checks'}
& $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$kit/Fit/overlap.py" -- Coverage contour skin
if ($LASTEXITCODE){throw 'coverage'}
$master="$env:DN_WORK/Author/Afternoon_WhiteDragon.blend"
$env:AF_SAMPLES='13'
$env:AF_RES='100'
& $Blender --background --factory-startup -t 7 $master --python-exit-code 1 --python "$kit/Shell/render_scales.py" -- "$env:AF_REVIEW/Final" silhouette boots backplate underarm flank portrait detail right relaxed standing outside
if ($LASTEXITCODE){throw 'final views'}
& $Blender --background --factory-startup -t 6 $master --python-exit-code 1 --python "$lab/motion_views.py" -- Coverage RaiseRig RunStart25 Dual.Idle0 Reload32 ADS45 Spin21 Spin49 GuardHit40 BlockHit33 Death100 CrouchDeath100 FallLoop6 Land9 Dual.Whirlwind.Start31
if ($LASTEXITCODE){throw 'motion'}
& $Blender --background --factory-startup -t 4 $master --python-exit-code 1 --python "$lab/distance_views.py"
if ($LASTEXITCODE){throw 'distance views'}
& $py "$lab/report.py"
if ($LASTEXITCODE){throw 'inspection summary'}
