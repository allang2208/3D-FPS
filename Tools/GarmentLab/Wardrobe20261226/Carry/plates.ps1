$ErrorActionPreference='Stop'
$state="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$img="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry"
if(!(Test-Path "$state/After/PreDistance/published.json")){throw 'Waiting for final native snapshot'}
$files=@('player_body','modular_outfits')
foreach($t in $files){
    if((Get-FileHash "$state/After/$t.json").Hash -ne (Get-FileHash "$state/Finish/$t.json").Hash){throw 'stale snapshot'}
}
$warnings=@()
foreach ($s in @('heavy_tactical','knight_plate','arcane_templar','blue_mage','observatory_scholar','archmage','ranger_field','bandit_marksman','workwear')) {
    if(@(Get-ChildItem "$img/After/Studio" -Filter "${s}_*.png").Count -eq 66 -and @(Get-ChildItem "$img/After/Combined" -Filter "${s}_*.png").Count -eq 6){continue}
    try {& "$PSScriptRoot/batch.ps1" after_photos After $s -Render}
    catch {
        $warnings+=$s
        Write-Output "CARRY_REVIEW $s $_"
        if(@(Get-ChildItem "$img/After/Studio" -Filter "${s}_*.png").Count -ne 66 -or @(Get-ChildItem "$img/After/Combined" -Filter "${s}_*.png").Count -ne 6){throw}
    }
}
Write-Output ("CARRY_REVIEW_LOGS "+($warnings -join ','))
if($warnings.Count){throw 'Review capture logs and pictures'}
