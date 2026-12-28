# Reconstruct the authored R9 design, leaving the original release untouched.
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
if ((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $external)) {throw 'Choose an unused edition name'}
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
$old=$env:AFTERNOON_NACRE
try {
    $env:AFTERNOON_NACRE='1'
    & "$lab/tailor.ps1"
    # The contact sweep selected the unmodified calf share with zero extra posterior fullness.
    foreach ($stage in 'build','stitchmap'){
        & $py -u "$lab/$stage.py"
        if ($LASTEXITCODE){throw $stage}
    }
    foreach($stage in 'studio','Heads/studio'){
        $name=$stage.Replace('/','-')
        & $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$kit/$stage.py" *> "$root/Logs/$name.log"
        if($LASTEXITCODE){throw $stage}
    }
} finally {$env:AFTERNOON_NACRE=$old}
