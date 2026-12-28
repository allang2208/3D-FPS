param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
      [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$kit=Split-Path $PSScriptRoot -Parent
& "$PSScriptRoot/prepare.ps1" -Edition $Edition
$env:GARMENTLAB=Join-Path (Split-Path (Resolve-Path "$kit/../../..").Path -Parent) '_tools/GarmentLab'
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
$old=$env:AFTERNOON_NACRE
try {
    $env:AFTERNOON_NACRE='1'
    & $py -u "$PSScriptRoot/build.py" "$PSScriptRoot/release.json"
    if($LASTEXITCODE){throw 'binding'}
    & $py -u "$kit/Tide/stitchmap.py"
    if($LASTEXITCODE){throw 'projection'}
    foreach($stage in 'studio','Heads/studio'){
        & $Blender --background --factory-startup -t 4 --python-exit-code 1 --python "$kit/$stage.py"
        if($LASTEXITCODE){throw $stage}
    }
} finally {$env:AFTERNOON_NACRE=$old}
