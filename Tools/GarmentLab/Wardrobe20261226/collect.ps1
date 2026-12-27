param([string]$Version='ReviewR1')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$env:PYTHONUTF8='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:WARD_LEVEL='0'
function Invoke-WearReview([string]$Action,[string]$Part,[string[]]$Additions=@()){
    $target="$root/Work/GarmentLab/Wardrobe20261226/${Part}_${Action}.log"
    & python -u "$PSScriptRoot/$Action.py" $Part @Additions *> $target
    Get-Content $target -Tail 2
    if($LASTEXITCODE -or (Select-String -Path $target -Pattern 'Traceback \(most recent')){throw $target}
}
if ($Version -in @('ReviewR2','ReviewR3')){
    Invoke-WearReview junctions $Version
    Invoke-WearReview metrics $Version
    return
}
# Each D3D device has a bounded lifetime. The per-frame offline capture command doesn't pump the live streaming loop.
$shots="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/$Version/Studio"
$catalog=Get-Content "$env:FPS_ART_PRODUCTION/Wardrobe20261226/$Version/inventory.json" -Raw | ConvertFrom-Json -AsHashtable
$parts=@($catalog.sets | ForEach-Object {$_.id})+@('horse')
for($i=0;$i -lt $parts.Count;$i+=2){
    $needed=@()
    foreach($n in $parts[$i..([Math]::Min($parts.Count-1,$i+1))]){
        $pat=if($n -eq 'horse'){'Horse_*.png'}else{"${n}_*.png"}
        $number=if($n -eq 'horse'){12}else{33}
        if(!(Test-Path -LiteralPath $shots) -or (@(Get-ChildItem -Path $shots -Filter $pat).Count -ne $number)){$needed+=$n}
    }
    if($needed.Count -gt 0){
        & "$PSScriptRoot/batch.ps1" studio_views $Version ($needed -join ',') -Render
        if($LASTEXITCODE){throw "Studio batch $i"}
    }
}
Invoke-WearReview metrics Before
Invoke-WearReview metrics $Version
Invoke-WearReview fittings $Version
Invoke-WearReview junctions $Version
Invoke-WearReview collar $Version
Invoke-WearReview elbow $Version
Invoke-WearReview arms $Version @('all')
Invoke-WearReview female $Version
Invoke-WearReview arm_report $Version
& "$PSScriptRoot/levels.ps1" $Version
Invoke-WearReview validate_release $Version
& "$PSScriptRoot/boards.ps1" Before full
& "$PSScriptRoot/boards.ps1" $Version full
& "$PSScriptRoot/boards.ps1" $Version compare
Invoke-WearReview catalogue $Version
