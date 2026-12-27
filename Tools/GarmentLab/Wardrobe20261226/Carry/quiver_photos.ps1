$ErrorActionPreference='Stop'
$path='Work/GarmentLab/Wardrobe20261226/Carry/pending_photos.json'
& python "$PSScriptRoot/refresh.py"
if($LASTEXITCODE){throw 'staging inventory'}
$pending=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable
$warnings=@()
foreach ($batch in 'ranger_field,bandit_marksman,workwear','archmage,observatory_scholar,blue_mage','priestess_guard,steel_chainmail,knight_plate,arcane_templar','st6_tactical,modern_tactical,heavy_tactical'){
    $group=@(($batch -split ',')|Where-Object {$_ -in $pending.sets})
    if($group.Count -eq 0){continue}
    try{& "$PSScriptRoot/batch.ps1" recapture After ($group -join ',') -Render}
    catch{$warnings+=$batch; Write-Output "CARRY_REVIEW $batch $_"}
}
& python "$PSScriptRoot/refresh.py"
if($LASTEXITCODE){throw 'refresh check'}
$pending=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable
if($pending.groups.Count){throw 'Still outdated'}
if($warnings.Count){throw ('Review log '+($warnings -join ' '))}
