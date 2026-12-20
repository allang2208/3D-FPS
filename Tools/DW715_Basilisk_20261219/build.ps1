param(
    [Parameter(Mandatory)][string]$PythonExe,
    [Parameter(Mandatory)][string]$BlenderExe,
    [Parameter(Mandatory)][string]$Workshop,
    [string]$ProductionRoot='F:/FPSGAMEData/ArtProduction'
)
$ErrorActionPreference='Stop'
$env:FPS_ART_PRODUCTION=$ProductionRoot
$env:FPS_GMOD_PISTOLS=Join-Path $Workshop '3529260905/gmpublisher.gma'
$env:FPS_GMOD_BASE=Join-Path $Workshop '2459720887/gmpublisher.gma'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONIOENCODING='utf-8'
$env:OPENBLAS_NUM_THREADS='1'
foreach($step in @('ingest','target','author','audio','master','publish')) {
    $path=Join-Path $PSScriptRoot ($step + '.py')
    if($step -in @('target','master')) {
        & $BlenderExe -b --factory-startup -t 5 --python-exit-code 1 --python $path
    } else {
        & $PythonExe -B $path
    }
    if($LASTEXITCODE -ne 0){throw "DW715 $step failed ($LASTEXITCODE)"}
}
