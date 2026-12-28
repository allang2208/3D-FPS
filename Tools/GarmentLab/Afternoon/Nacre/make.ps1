# Create the sewn and dressed R7 battle form in a new external edition.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [string]$Store='F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Garments')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$lab=$PSScriptRoot
$kit=Split-Path $lab -Parent
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$root=Join-Path $env:AF_BASE "Garments/$Edition"
$external=Join-Path $Store $Edition
if ((Test-Path $root) -or (Test-Path $external)){throw 'Use an unused batch name'}
New-Item -ItemType Directory -Path $external|Out-Null
New-Item -ItemType Junction -Path $root -Target $external|Out-Null
$env:DN_WORK=$root
$env:GARMENTLAB=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab'
$env:WARP_CACHE_PATH="$env:GARMENTLAB/warp-cache"
$env:MPLCONFIGDIR="$env:GARMENTLAB/tmp/mpl"
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$before=$env:AFTERNOON_NACRE
try {
    $env:AFTERNOON_NACRE='1'
    & "$lab/tailor.ps1"
    & $py -u "$lab/bake.py" cloth scales
    if($LASTEXITCODE){throw 'bake'}
    & $py -u "$lab/build.py"
    if($LASTEXITCODE){throw 'assemble'}
    foreach($script in 'studio','Heads/studio'){
        $name=$script.Replace('/','-')
        & $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$kit/$script.py" *> "$root/Logs/$name.log"
        if($LASTEXITCODE){throw $script}
    }
} finally {$env:AFTERNOON_NACRE=$before}
