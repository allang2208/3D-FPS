param([string]$Version='Before',[string]$Match='all')
$ErrorActionPreference='Stop'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONUTF8='1'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
foreach ($lod in 1,2){
 $env:WARD_LEVEL="$lod"
 $path="$root/Work/GarmentLab/Wardrobe20261226/${Version}_LOD$lod.log"
 python -u "$PSScriptRoot/arms.py" $Version $Match *> $path
 if ($LASTEXITCODE -or (Select-String -Path $path -Pattern 'Traceback|Error:')){Get-Content $path -Tail 7; throw "Incomplete arm batch $lod"}
 Write-Output "Done $Version $lod"
}
$env:WARD_LEVEL='0'
