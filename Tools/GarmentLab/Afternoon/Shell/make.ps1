# Rebuild the two R6 outfits from the frozen R4 hood and R5 solved panels.
# Reproduction writes to a fresh folder only. Publication is separate.
param(
    [Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [string]$Store='F:/FPSGAMEData/ArtProduction/SourceAssets/Characters/Afternoon/Garments'
)
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$kit=Split-Path $PSScriptRoot -Parent
$lab=$PSScriptRoot
$base=Join-Path $project 'SourceAssets/Afternoon'
$root=Join-Path $base "Garments/$Edition"
$target=Join-Path $Store $Edition
if ((Test-Path -LiteralPath $root) -or (Test-Path -LiteralPath $target)) {throw 'Use an unused edition name'}
New-Item -ItemType Directory -Path $target | Out-Null
New-Item -ItemType Junction -Path $root -Target $target | Out-Null
$env:DN_WORK=$root
$env:AF_BASE=$base
$env:GARMENTLAB=Join-Path (Split-Path $project -Parent) '_tools/GarmentLab'
$env:WARP_CACHE_PATH="$env:GARMENTLAB/warp-cache"
$env:MPLCONFIGDIR="$env:GARMENTLAB/tmp/mpl"
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='3'
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$log="$root/Logs"
New-Item -ItemType Directory -Path $log | Out-Null
function Invoke-AfternoonShellStage([string]$Name,[string]$Tool,[string[]]$Params) {
    & $Tool @Params 2>&1 | Tee-Object -FilePath "$log/$Name.log"
    if($LASTEXITCODE) {throw "Failed at $Name"}
}
Invoke-AfternoonShellStage prepare $py @("$lab/prepare.py")
$previous=$env:AFTERNOON_SHELL
try {
    $env:AFTERNOON_SHELL='1'
    Invoke-AfternoonShellStage weave_source $py @("$kit/yarn.py")
} finally {$env:AFTERNOON_SHELL=$previous}
foreach($stage in 'surfaces','hood_bake','build','tangents') {
    Invoke-AfternoonShellStage $stage $py @('-u',"$lab/$stage.py")
}
foreach($stage in 'studio','Heads/studio'){
    Invoke-AfternoonShellStage ($stage.Replace('/','-')) $Blender @('--background','--factory-startup','-t','4','--python-exit-code','1','--python',"$kit/$stage.py")
}
