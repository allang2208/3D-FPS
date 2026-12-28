# Issue a new offline edit, keeping the original R3 and all other work intact.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Batch,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../..").Path
$root=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab'
$env:GARMENTLAB=$root
$env:DN_WORK=Join-Path $project "SourceAssets/Afternoon/Garments/$Batch"
if (Test-Path -LiteralPath $env:DN_WORK){throw 'Choose a new unused edition'}
$env:MPLCONFIGDIR="$root/tmp/mpl"
$env:WARP_CACHE_PATH="$root/warp-cache"
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$py="$root/env/drape/Scripts/python.exe"
$pg="$root/env/patterns/Scripts/python.exe"
$fc="$PSScriptRoot/../DrownedNunR3/fc_api.py"
$d="$env:DN_WORK/Pattern"
function Invoke-AfternoonStep([string]$stage,[string]$executable,[string[]]$params){
    & $executable @params 2>&1 | Tee-Object -FilePath "$env:DN_WORK/Logs/$stage.log"
    if($LASTEXITCODE){throw "Stopped at $stage"}
}
New-Item -ItemType Directory -Path "$env:DN_WORK/Logs" | Out-Null
Invoke-AfternoonStep measure $py @("$PSScriptRoot/measure.py")
Invoke-AfternoonStep cut $pg @("$PSScriptRoot/cut.py")
Invoke-AfternoonStep triangulate $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
Invoke-AfternoonStep arrange $py @("$PSScriptRoot/arrange.py")
Invoke-AfternoonStep seam $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
foreach($stage in 'drape','tailor','yarn','loom','assemble'){
    Invoke-AfternoonStep $stage $py @('-u',"$PSScriptRoot/$stage.py")
}
Invoke-AfternoonStep studio $Blender @('--background','--factory-startup','-t','4','--python-exit-code','1','--python',"$PSScriptRoot/studio.py")
