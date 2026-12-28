$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Modern_R1'
$work=Join-Path $root "Work/$rel"
$art=if ($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $rel
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $rel
$copy=[ordered]@{}
foreach($f in Get-ChildItem -LiteralPath "$work/Source" -File -Recurse){
    $copy[(Join-Path $src ([IO.Path]::GetRelativePath("$work/Source",$f.FullName)))]=$f.FullName
}
foreach($f in Get-ChildItem -LiteralPath "$work/Review" -File -Filter '725_X_*.png'){
    $copy[(Join-Path $rev $f.Name)]=$f.FullName
}
foreach($key in 'side','front','top'){
    $copy[(Join-Path $src "Views/$key.png")]=Join-Path $work "Draft/$key.png"
}
$copy[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
foreach($dst in $copy.Keys){
    if(Test-Path -LiteralPath $dst){throw "Existing archive $dst"}
    if(!(Test-Path -LiteralPath $copy[$dst] -PathType Leaf)){throw "Missing $($copy[$dst])"}
}
foreach($dst in $copy.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($copy[$dst],$dst,$false)
}
[ordered]@{source=$src;reviews=$rev;files=@($copy.Keys);status='exterior design only';base='R6 + Fittings_R1';compact='Short_R1'}|ConvertTo-Json -Depth 3|Set-Content -LiteralPath "$work/published.json" -Encoding UTF8
Write-Output "Archived $($copy.Count) files at $src and $rev"
