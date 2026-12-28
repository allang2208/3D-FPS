# Offline R4 reproduction only. No project package publication or rendering.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$kit=Split-Path $PSScriptRoot -Parent
$lab=$PSScriptRoot
$env:GARMENTLAB=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab'
$env:AF_BASE=Join-Path $project 'SourceAssets/Afternoon'
$env:DN_WORK=Join-Path $env:AF_BASE "Garments/$Edition"
$root=$env:DN_WORK
if (Test-Path -LiteralPath $root) {throw 'Choose a new garment batch name'}
$env:WARP_CACHE_PATH="$env:GARMENTLAB/warp-cache"
$env:MPLCONFIGDIR="$env:GARMENTLAB/tmp/mpl"
$env:PYTHONNOUSERSITE='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$pg="$env:GARMENTLAB/env/patterns/Scripts/python.exe"
$fc="$kit/../DrownedNunR3/fc_api.py"
$log=Join-Path $root 'Logs';$d=Join-Path $root 'Pattern'
New-Item -ItemType Directory -Path $log | Out-Null
function Invoke-FittedStage([string]$Name,[string]$Tool,[string[]]$Params){
    & $Tool @Params 2>&1 | Tee-Object -FilePath "$log/$Name.log"
    if($LASTEXITCODE){throw "Stopped at $Name"}
}
Invoke-FittedStage draft $py @("$lab/draft.py")
Invoke-FittedStage cut $pg @("$kit/cut.py")
Invoke-FittedStage mesh $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
Invoke-FittedStage arrange $py @("$kit/arrange.py")
Invoke-FittedStage sew $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
Invoke-FittedStage resume $py @("$lab/resume.py")
Invoke-FittedStage continue_seams $py @($fc,"$d/First.fcraft",'Continue',"$d/Continue.json")
Invoke-FittedStage settings $py @("$lab/settle.py")
Invoke-FittedStage settle $py @($fc,"$d/Second.fcraft",'Settle',"$d/FineOps.json")
Invoke-FittedStage drape_final $py @('-u',"$kit/drape.py")
Invoke-FittedStage tailoring $py @("$lab/refit.py")
$was=$env:AFTERNOON_HOOD
try {
    $env:AFTERNOON_HOOD='0'
    Invoke-FittedStage yarn $py @("$kit/yarn.py")
} finally {$env:AFTERNOON_HOOD=$was}
Invoke-FittedStage maps $py @("$kit/loom.py")
Invoke-FittedStage neckline $py @("$lab/neck.py")
$old=$env:AF_FITTED_NECK
try {
    $env:DN_WORK=Join-Path $root 'Hood'
    $env:AF_FITTED_NECK='1'
    Invoke-FittedStage cowl $py @("$kit/Heads/hood.py")
    Invoke-FittedStage cowl_maps $py @("$kit/Heads/bake.py")
} finally {$env:DN_WORK=$root;$env:AF_FITTED_NECK=$old}
Invoke-FittedStage assemble $py @("$lab/finish.py")
foreach($script in 'studio','Heads/studio'){
    Invoke-FittedStage ($script.Replace('/','-')) $Blender @('--background','--factory-startup','-t','4','--python-exit-code','1','--python',"$kit/$script.py")
}
