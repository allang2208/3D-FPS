param([string]$Version='Before',[int]$Start=0,[int]$End=6)
$ErrorActionPreference='Stop'
$root="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$art="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry/$Version/Studio"
$groups=@('steel_chainmail,priestess_guard','st6_tactical,modern_tactical','heavy_tactical,knight_plate','arcane_templar,blue_mage','observatory_scholar,archmage','ranger_field,bandit_marksman','workwear')
foreach($j in $Start..$End) {
    $missing=@()
    foreach ($group in ($groups[$j] -split ',')){
        if(!(Test-Path $art) -or @(Get-ChildItem $art -Filter "${group}_*.png").Count -ne 66 -or ($Version -eq 'After' -and @(Get-ChildItem "$root/../../../ArtReviews/Wardrobe20261226/Carry/After/Combined" -Filter "${group}_*.png" -ErrorAction SilentlyContinue).Count -ne 6)){$missing+=$group}
    }
    foreach($one in $missing){
        $phase=if($Version -eq 'After'){'after_photos'}else{'photos'}
        & "$PSScriptRoot/batch.ps1" $phase $Version $one -Render
        if($LASTEXITCODE){throw "Photos $j"}
    }
}
