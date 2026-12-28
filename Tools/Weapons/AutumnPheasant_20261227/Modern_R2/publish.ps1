$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Modern_R2'
$work=Join-Path $root "Work/$rel"
$art=if ($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $rel
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $rel
$copy=[ordered]@{}
foreach($name in '725_X_Stock_R2.blend','sources.json'){
    $copy[(Join-Path $src $name)]=Join-Path $work "Source/$name"
}
$copy[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
$copy[(Join-Path $rev 'Review.html')]=Join-Path $PSScriptRoot 'Review.html'
$ids=@('00_xuanyu','01_skeleton','02_core_stock','03_qr_performance','04_tactical_telescopic','05_legendary_adjustable_tactical_stock')
$shots=@('Heel','Cushion','Seat','Lockup','Six')
foreach($key in $ids){
    $shots+=@("Profile_$key","Full_$key")
    if ($key -in $ids[3..5]){$shots+="Link_$key"}
    if ($key -in $ids[4..5]){$shots+="Atelier_$key"}
}
foreach($shot in $shots){
    $copy[(Join-Path $rev "$shot.png")]=Join-Path $work "Review/$shot.png"
}
foreach($dst in $copy.Keys){
    if(Test-Path -LiteralPath $dst){throw "Existing archive $dst"}
    if(!(Test-Path -LiteralPath $copy[$dst] -PathType Leaf)){throw "Missing $($copy[$dst])"}
}
foreach($dst in $copy.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($copy[$dst],$dst,$false)
}
[ordered]@{source=$src;reviews=$rev;files=@($copy.Keys);status='Blender study';base='Modern_R1';variants=$ids;runtimeTested=$false}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$work/published.json" -Encoding UTF8
Write-Output "Archived $($copy.Count) files at $src and $rev"
