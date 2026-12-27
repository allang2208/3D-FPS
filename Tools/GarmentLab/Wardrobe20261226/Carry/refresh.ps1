$ErrorActionPreference='Stop'
$path='Work/GarmentLab/Wardrobe20261226/Carry/pending_photos.json'
& python "$PSScriptRoot/refresh.py"
if($LASTEXITCODE){throw 'staging inventory'}
$pending=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable
$groups=$pending.sets
for($i=0;$i -lt $groups.Count;$i+=2){
    $last=[math]::Min($i+1,$groups.Count-1)
    & "$PSScriptRoot/batch.ps1" recapture After ($groups[$i..$last] -join ',') -Render
    if($LASTEXITCODE){throw "Re-photograph $i"}
}
& python "$PSScriptRoot/refresh.py"
if($LASTEXITCODE){throw 'refresh complete check'}
$pending=Get-Content -LiteralPath $path -Raw | ConvertFrom-Json -AsHashtable
if($pending.groups.Count){throw 'Still outdated'}
