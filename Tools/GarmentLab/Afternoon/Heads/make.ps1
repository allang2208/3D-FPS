# Rebuild the head designs in a new directory with the R3 clothes as a read-only fitting source.
param([Parameter(Mandatory)][ValidatePattern('^[A-Za-z0-9_-]+$')][string]$Edition,
    [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
$ErrorActionPreference='Stop'
$P=(Resolve-Path "$PSScriptRoot/../../../..").Path
$source=Join-Path $P 'SourceAssets/Afternoon/Heads/R2/Source'
$dest=Join-Path $P "SourceAssets/Afternoon/Heads/$Edition"
if (Test-Path -LiteralPath $dest) { throw 'Use a new, empty batch' }
$env:DN_WORK=$dest
$env:GARMENTLAB=Join-Path (Split-Path $P -Parent) '_tools/GarmentLab'
$env:MPLCONFIGDIR="$env:GARMENTLAB/tmp/mpl"
$env:WARP_CACHE_PATH="$env:GARMENTLAB/warp-cache"
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='2'
$env:OMP_NUM_THREADS='2'
$py="$env:GARMENTLAB/env/drape/Scripts/python.exe"
$pg="$env:GARMENTLAB/env/patterns/Scripts/python.exe"
$fc="$PSScriptRoot/../../DrownedNunR3/fc_api.py"
$kit=Split-Path $PSScriptRoot -Parent
$d="$dest/Pattern"
function Invoke-HeadStep([string]$stage,[string]$executable,[string[]]$params){
    & $executable @params 2>&1 | Tee-Object -FilePath "$dest/Logs/$stage.log"
    if ($LASTEXITCODE) {throw "Stopped at $stage"}
}
New-Item -ItemType Directory -Path "$dest/Logs" | Out-Null
Copy-Item -LiteralPath $source -Destination "$dest/Source" -Recurse
Invoke-HeadStep measure $py @("$PSScriptRoot/measure.py")
Invoke-HeadStep cut $pg @("$kit/cut.py")
Invoke-HeadStep board $py @($fc,"$d/Paper.json",'Board',"$d/MeshOps.json")
Invoke-HeadStep arrange $py @("$kit/arrange.py")
Invoke-HeadStep seam $py @($fc,"$d/Placed.json",'Sew',"$d/SewOps.json")
Invoke-HeadStep solve $py @("$PSScriptRoot/drape.py")
$before=$env:AFTERNOON_HOOD
try {
    $env:AFTERNOON_HOOD='1'
    Invoke-HeadStep yarn $py @("$kit/yarn.py")
} finally {$env:AFTERNOON_HOOD=$before}
foreach($step in 'hood','bake','dragon'){
    Invoke-HeadStep $step $py @("$PSScriptRoot/$step.py")
}
Invoke-HeadStep studio $Blender @('--background','--factory-startup','-t','4','--python-exit-code','1','--python',"$PSScriptRoot/studio.py")
