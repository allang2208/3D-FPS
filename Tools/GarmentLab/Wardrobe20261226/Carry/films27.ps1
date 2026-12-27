param([string[]]$Only=@())
$ErrorActionPreference='Stop'
$root="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$art="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry/Contact27"
$version='Contact27'
if(!(Test-Path "$root/$version/published.json")){throw 'Exact version required'}
$schedule=Get-Content "$root/$version/schedule.json" -Raw|ConvertFrom-Json -AsHashtable
$motion=Get-Content "$art/native_contacts.json" -Raw |ConvertFrom-Json -AsHashtable
if(!$motion.passed -or !$motion.gravity_movement_check -or $motion.scope -like 'Frozen settled*' -or $motion.cases.Count -ne 210){throw 'Native reports missing'}
$warnings=@()
foreach($bucket in $schedule.batches){
    $group=@()
    foreach($g in $bucket){
        if($Only.Count -gt 0 -and $Only -notcontains $g){continue}
        $n=[int]$schedule.expected[$g]
        if(@(Get-ChildItem "$art/Studio" -Filter "${g}_*.png" -ErrorAction SilentlyContinue).Count -ne $n -or @(Get-ChildItem "$art/Combined" -Filter "${g}_*.png" -ErrorAction SilentlyContinue).Count -ne 6){$group+=$g}
    }
    if(!$group.Count){continue}
    try{& "$PSScriptRoot/batch.ps1" contact_views $version ($group -join ',') -Render}
    catch{
        $warnings+=($group -join ',')
        Write-Output "CARRY_SCREEN_LOG $($_.Exception.Message)"
        foreach($g in $group){
            if(@(Get-ChildItem "$art/Studio" -Filter "${g}_*.png" -ErrorAction SilentlyContinue).Count -ne [int]$schedule.expected[$g] -or @(Get-ChildItem "$art/Combined" -Filter "${g}_*.png" -ErrorAction SilentlyContinue).Count -ne 6){throw}
        }
    }
}
Write-Output "CARRY_FINISHED $($warnings -join ';')"
if($warnings.Count){throw 'Inspect warnings and images'}
