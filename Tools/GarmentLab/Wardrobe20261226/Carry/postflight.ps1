$ErrorActionPreference='Stop'
$work='Work/GarmentLab/Wardrobe20261226/Carry'
& python "$PSScriptRoot/binding.py" publish
if($LASTEXITCODE){throw 'Publication conflict'}
& python Tools/UI/validate_modification_copy_standard.py *> "$work/copy.log"
Get-Content "$work/copy.log" -Tail 4
& "$PSScriptRoot/batch.ps1" contact After
if($LASTEXITCODE){throw 'Native contacts'}
& python "$PSScriptRoot/register.py"
if($LASTEXITCODE){throw 'Registry conflict'}
& python "$PSScriptRoot/defaults.py" After
if($LASTEXITCODE){throw 'Check backup fits'}
& python "$PSScriptRoot/sweep.py" After *> "$work/after_sweep.log"
Get-Content -LiteralPath "$work/after_sweep.log" -Tail 2
if($LASTEXITCODE){throw 'Contact sweep'}
