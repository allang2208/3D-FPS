param([ValidateSet('Before','After')][string]$Pass='Before')
$ErrorActionPreference='Stop'
$root="$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry"
$job="Hand27$Pass"
$folder="$env:FPS_ART_PRODUCTION/../ArtReviews/Wardrobe20261226/Carry/$job/Studio"
$jobs=Get-Content "$root/Hand27/jobs.json" -Raw|ConvertFrom-Json -AsHashtable
$batches=@('display','priestess_guard,steel_chainmail','bandit_marksman,modern_tactical,workwear','arcane_templar,archmage,knight_plate,observatory_scholar')
foreach($batch in $batches){
    $pieces=@($jobs.Values|Where-Object{$_.group -in $batch.Split(',') -or ($_.kind -eq 'display' -and $batch -eq 'display')})
    function Get-HandFrames {
        $n=0
        foreach($piece in $pieces){$n+=@(Get-ChildItem "$folder/$($piece.code)_*.png" -File -ErrorAction SilentlyContinue|Where-Object{$_.Length -gt 15000}).Count}
        return $n
    }
    $count=if($batch -eq 'display'){36}elseif($Pass -eq 'Before'){$pieces.Count*4}else{$pieces.Count*12}
    function Test-HandFilmHashes {
        if($Pass -eq 'Before'){return $true}
        $live=Get-Content "$root/Hand27/published.json" -Raw|ConvertFrom-Json -AsHashtable
        $frames=Get-Content "$folder/cases.json" -Raw|ConvertFrom-Json -AsHashtable
        foreach($piece in $pieces){
            $names=@($frames.Keys|Where-Object{$_.StartsWith($piece.code+'_')})
            foreach($key in $names){
                $c=$frames[$key]
                if($live[$c.key].final -ne $c.sha256){return $false}
            }
        }
        return $true
    }
    if((Get-HandFrames) -eq $count -and (Test-HandFilmHashes)){continue}
    while((Get-CimInstance Win32_OperatingSystem).FreeVirtualMemory * 1KB -lt 12GB){Start-Sleep -Seconds 25}
    & "$PSScriptRoot/batch.ps1" hand_views $job $batch -Render
    if($LASTEXITCODE -or (Get-HandFrames) -ne $count -or !(Test-HandFilmHashes)){throw "Incomplete $batch"}
}
Write-Output "HAND_FINISHED $Pass"
