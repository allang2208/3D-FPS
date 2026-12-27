param([string]$Stage='paper')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path.Replace('\','/')
$root=(Resolve-Path "$project/../_tools/GarmentLab").Path
$env:DN_WORK="$project/Work/GarmentLab/Wardrobe20261226/Carry/Cloth"
$env:GARMENTLAB=$root
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:MPLCONFIGDIR="$root/tmp/mpl"
$env:WARP_CACHE_PATH="$root/warp-cache"
$env:OPENBLAS_NUM_THREADS='1'
$env:OMP_NUM_THREADS='2'
$py="$root/env/drape/Scripts/python.exe"
$d="$env:DN_WORK/Pattern"
$cli="$PSScriptRoot/../../DrownedNunR3/fc_api.py"
if ($Stage -eq 'paper'){
    python "$PSScriptRoot/tailor.py" measure
    if ($LASTEXITCODE){throw 'measure'}
    & "$root/env/patterns/Scripts/python.exe" "$PSScriptRoot/tailor.py" pattern
    if ($LASTEXITCODE){throw 'pattern'}
    & $py $cli "$d/Paper.json" Board "$d/MeshOps.json"
} elseif ($Stage -eq 'sew'){
    & $py "$PSScriptRoot/tailor.py" arrange
    if($LASTEXITCODE){throw 'arrangement'}
    & $py $cli "$d/Placed.json" Sew "$d/SewOps.json"
} else {
    & $py "$PSScriptRoot/tailor.py" $Stage
}
if($LASTEXITCODE){throw $Stage}
