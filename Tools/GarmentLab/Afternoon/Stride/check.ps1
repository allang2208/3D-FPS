# No gameplay, PIE or runtime console. Requires the explicit clothing motion check.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Run,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$lab=$PSScriptRoot
$kit=Split-Path $lab -Parent
$project=(Resolve-Path -LiteralPath "$kit/../../..").Path
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK=Join-Path $env:AF_BASE 'Garments/R10'
$env:AF_PREVIOUS=Join-Path $env:AF_BASE 'Garments/R9'
$env:AF_REVIEW="F:/FPSGAMEData/ArtReviews/Afternoon/$Run"
if (Test-Path -LiteralPath $env:AF_REVIEW){throw 'Choose a fresh report folder'}
$py=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab/env/drape/Scripts/python.exe'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
New-Item -ItemType Directory -Path $env:AF_REVIEW|Out-Null
if (!(Test-Path "$env:DN_WORK/Author/Tracks/manifest.json")){throw 'Restore the archived tracks or run publish.ps1 -SampleStride'}
& $py "$lab/motion.py"
if($LASTEXITCODE){throw 'Native pose input'}
& $py "$lab/measure.py"
if($LASTEXITCODE){throw 'Source mesh review'}
if(Test-Path 'F:/FPSGAMEData/ArtProduction/Afternoon/Garments/R10/BeforeYokeBinding/WhiteDragon.json'){
    & $py "$lab/yoke_delta.py"
    if($LASTEXITCODE){throw 'Binding delta'}
}
foreach($edition in 'R9','R10'){
    foreach($level in 0,1,2){
        $tag=if ($level) {"${edition}_L$level"} else {$edition}
        & $Blender --background --factory-startup -t 5 --python-exit-code 1 --python "$lab/sweep.py" -- $edition $tag all 1 full body "lod$level"
        if($LASTEXITCODE){throw $tag}
    }
}
& $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$kit/Fit/overlap.py" -- Coverage contour tide skin
if ($LASTEXITCODE){throw 'Reference point coverage'}
foreach($edition in 'R9','R10'){
    & $Blender -b --factory-startup -t 4 --python-exit-code 1 --python "$lab/visibility.py" -- $edition
    if ($LASTEXITCODE){throw 'Moving hip coverage'}
}
& $py "$lab/totals.py" R10 export
if($LASTEXITCODE){throw 'Matched samples'}
& $py "$lab/report.py"
if($LASTEXITCODE){throw 'Review output'}
