# Re-create the offline review in a new sibling of EnergyFinish_R3.
param(
    [string] $Batch = ('EnergyFinish_' + (Get-Date -Format 'yyyyMMdd-HHmmss')),
    [string] $DataRoot = 'F:/FPSGAMEData',
    [string] $Blender = 'E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
    [switch] $Render
)
$ErrorActionPreference='Stop'
if ($Batch -notmatch '^EnergyFinish_[A-Za-z0-9_-]+$') { throw 'Choose a new EnergyFinish_ batch name' }
$Project=(Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$Dest=Join-Path $DataRoot "ArtProduction/M4EnergyAccelerator_20261213/Source/$Batch"
$Work=Join-Path $Project "Work/M4TacticalSeat_20261219/$Batch"
$Out=Join-Path $DataRoot "ArtReviews/Weapons/M4TacticalSeat_20261219/$Batch"
$Laser=Join-Path $DataRoot 'ArtProduction/SourceAssets/Weapons/BlessedLaser_20261219/Model_R2'
foreach($p in @($Dest,$Work,$Out)){
    if(Test-Path -LiteralPath $p){ throw "Existing batch preserved at $p" }
}
New-Item -ItemType Directory -Path $Dest,$Work,$Out -Force | Out-Null
$old=@($env:PYTHONPATH,$env:PYTHONUTF8,$env:PYTHONDONTWRITEBYTECODE,$env:NUMBA_CACHE_DIR)
try {
    $steps=@('author','unwrap','bake','finish','bind')
    if($Render){ $steps+=@('views','views') }
    $version='R3'
    foreach ($step in $steps) {
        $file=Join-Path $PSScriptRoot "$step.py"
        $log=Join-Path $Work "$step-$version.log"
        if ($step -in @('bake','finish')) {
            $env:PYTHONPATH=Join-Path $DataRoot 'Caches/Authoring/Weapons/RedLaser_20261219/py'
            $env:PYTHONUTF8='1'
            $env:PYTHONDONTWRITEBYTECODE='1'
            $env:NUMBA_CACHE_DIR=$Work
            python -u $file $Dest $Work *> $log
        } else {
            $env:PYTHONPATH=$old[0]
            $viewArgs=@()
            if($step -eq 'views'){
                if($version -eq 'R3'){
                    $viewArgs=@('R3','Detail','Checkering','Status','Reactor')
                    $version='R4'
                }else{
                    $viewArgs=@('R4','Detail','Checkering','Status','Receiver','Reactor','Hero','Rifle','BL01')
                }
            }
            & $Blender --background --factory-startup --disable-autoexec --python-exit-code 1 --python $file -- $Dest $Work $Out $Laser @viewArgs *> $log
        }
        if ($LASTEXITCODE -ne 0){ throw "Interrupted at $step, see $log" }
    }
    if($Render){ Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'compare.html') -Destination $Out }
} finally {
    $env:PYTHONPATH=$old[0]
    $env:PYTHONUTF8=$old[1]
    $env:PYTHONDONTWRITEBYTECODE=$old[2]
    $env:NUMBA_CACHE_DIR=$old[3]
}
