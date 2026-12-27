param([switch]$Reload,[string]$Targets='Contact27_WebFinal,Contact27_Waist02,Contact27_PadFinal')
$ErrorActionPreference='Stop'
$work='Work/GarmentLab/Wardrobe20261226/Carry'
if(!$Reload){
    $log=Get-Content "$work/build27.log" -Raw
    if(!$log.Contains('Result: Succeeded')){throw 'Private build pending'}
    & "$PSScriptRoot/batch.ps1" run27 Construct27 $Targets -Init
    if($LASTEXITCODE){throw 'save'}
}
& "$PSScriptRoot/batch.ps1" run27 Inspect27 $Targets
if($LASTEXITCODE){throw 'reload'}
foreach($stage in $Targets.Split(',')){
    & python "$PSScriptRoot/check27.py" $stage *> "$work/check_$stage.log"
    Get-Content "$work/check_$stage.log" -Tail 4
    if($LASTEXITCODE){throw $stage}
}
