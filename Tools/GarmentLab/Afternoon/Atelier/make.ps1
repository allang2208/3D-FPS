# Produce a new Atelier batch without republishing another edition, starting UE or rendering.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$kit=Split-Path $PSScriptRoot -Parent
$lab=$PSScriptRoot
$root=Join-Path $project "SourceAssets/Afternoon/Garments/$Edition"
if(Test-Path -LiteralPath $root){throw 'Choose an unused edition name'}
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
$pg="$env:GARMENTLAB/env/patterns/Scripts/python.exe"
$fc="$kit/../DrownedNunR3/fc_api.py"
$d="$root/Overlays/Pattern"
$log="$root/Logs"
New-Item -ItemType Directory -Path $log | Out-Null
function Invoke-AtelierStage([string]$Name,[string]$Tool,[string[]]$Params) {
    & $Tool @Params 2>&1 | Tee-Object -FilePath "$log/$Name.log"
    if($LASTEXITCODE) {throw "Failed at $Name"}
}
Invoke-AtelierStage draft $py @("$lab/draft.py")
try {
    $env:DN_WORK=Join-Path $root 'Overlays'
    Invoke-AtelierStage cut $pg @("$kit/cut.py")
    Invoke-AtelierStage board $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
    Invoke-AtelierStage arrange $py @("$kit/arrange.py")
    Invoke-AtelierStage sew $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
} finally {$env:DN_WORK=$root}
Invoke-AtelierStage drape $py @('-u',"$lab/overlay.py")
$old=$env:AFTERNOON_ATELIER
$oldHead=$env:AFTERNOON_HOOD
try {
    $env:AFTERNOON_HOOD='0'
    $env:AFTERNOON_ATELIER='1'
    Invoke-AtelierStage weave_source $py @("$kit/yarn.py")
} finally {
    $env:AFTERNOON_ATELIER=$old
    $env:AFTERNOON_HOOD=$oldHead
}
foreach($stage in 'sculpt','weave','finish') {
    Invoke-AtelierStage $stage $py @('-u',"$lab/$stage.py")
}
foreach($stage in 'studio','Heads/studio'){
    Invoke-AtelierStage ($stage.Replace('/','-')) $Blender @('--background','--factory-startup','-t','4','--python-exit-code','1','--python',"$kit/$stage.py")
}
