param([string]$From='stage')
$ErrorActionPreference='Stop'
$log='Work/GarmentLab/Wardrobe20261226/Carry'
function Invoke-ContactStep([string]$File,[string]$Operation){
    & python "$PSScriptRoot/$File.py" $Operation *> "$log/${File}_$Operation.log"
    Get-Content "$log/${File}_$Operation.log" -Tail 7
    if($LASTEXITCODE){throw "$File $Operation"}
}
if ($From -eq 'stage'){
    Invoke-ContactStep finish_contacts stage
    & "$PSScriptRoot/batch.ps1" capture Finish
    if($LASTEXITCODE){throw 'Read finish'}
}
if ($From -in 'stage','audit'){
    Invoke-ContactStep audit Finish
    Invoke-ContactStep seams Finish
    Invoke-ContactStep finish_contacts publish
    & python Tools/UI/validate_modification_copy_standard.py *> "$log/copy_finish.log"
    Get-Content "$log/copy_finish.log" -Tail 3
    if($LASTEXITCODE){throw 'Copy standard'}
}
if($From -in 'stage','audit','native'){
    & "$PSScriptRoot/batch.ps1" contact Finish
    if($LASTEXITCODE){throw 'Contact component'}
}
Invoke-ContactStep finish_contacts roll
Invoke-ContactStep register After
Invoke-ContactStep defaults After
Invoke-ContactStep archive Finish
Invoke-ContactStep sweep Finish
Invoke-ContactStep finish_contacts sync
