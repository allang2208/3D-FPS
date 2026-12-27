param([switch]$SkipStage)
$ErrorActionPreference='Stop'
$work='Work/GarmentLab/Wardrobe20261226/Carry'
if(!$SkipStage){
    & python "$PSScriptRoot/binding.py" stage
    if($LASTEXITCODE){throw 'Incomplete staged package set'}
}
& "$PSScriptRoot/batch.ps1" capture After
if($LASTEXITCODE){throw 'Actual mesh read failed'}
& python "$PSScriptRoot/audit.py" After *> "$work/after_audit.log"
Get-Content -LiteralPath "$work/after_audit.log" -Tail 7
if($LASTEXITCODE){throw 'Review data missing'}
$report=Get-Content -LiteralPath "$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry/After/audit.json" -Raw|ConvertFrom-Json -AsHashtable
if($report.errors.Count){throw "Review $($report.errors.Count) flagged package(s)"}
