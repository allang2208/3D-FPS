param([string]$From='stage')
$ErrorActionPreference='Stop'
$path='Work/GarmentLab/Wardrobe20261226/Carry'
function Invoke-QuiverTask([string]$Script,[string]$Mode='Holster'){
    $log="$path/${Script}_${Mode}.log"
    & python "$PSScriptRoot/$Script.py" $Mode *> $log
    Get-Content -LiteralPath $log -Tail 5
    if($LASTEXITCODE){throw "$Script $Mode"}
}
if($From -eq 'stage'){
    Invoke-QuiverTask binding holster
    & "$PSScriptRoot/batch.ps1" capture Holster
    if($LASTEXITCODE){throw 'reload'}
}
if($From -in 'stage','verify'){
    Invoke-QuiverTask audit
    Invoke-QuiverTask seams
    # The quiver has no backpack routes. Re-use the measured CPD with byte-identical backpack configuration.
    $base="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
    if((Get-FileHash "$base/Holster/player_body.json").Hash -ne (Get-FileHash "$base/After/player_body.json").Hash){throw 'Changed support mapping'}
    $view="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry"
    Copy-Item -LiteralPath "$view/After/native_contacts.json" -Destination "$view/Holster/native_contacts.json"
    Invoke-QuiverTask holster_check
}
if($From -in 'stage','verify','measure'){
    Invoke-QuiverTask sweep
}
if($From -eq 'publish'){
    Invoke-QuiverTask holster_publish
    Invoke-QuiverTask holster_publish sync
    Invoke-QuiverTask archive
    & python Tools/UI/validate_modification_copy_standard.py *> "$path/copy_holster.log"
    Get-Content "$path/copy_holster.log" -Tail 3
    if($LASTEXITCODE){throw 'copy'}
    & python "$PSScriptRoot/profile_hits.py"
    if($LASTEXITCODE){throw 'deep reports'}
}
