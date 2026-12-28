$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Modern_R3'
$w=Join-Path $root "Work/$rel"
$art=if ($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $rel
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $rel
$copy=[ordered]@{}
foreach ($key in '725_X_Stock_R3.blend','revision.json'){
    $copy[(Join-Path $src $key)]=Join-Path $w "Source/$key"
}
$copy[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
foreach($name in 'Heel.png','Seat.png'){
    $copy[(Join-Path $rev $name)]=Join-Path $w "Review/$name"
}
foreach($dst in $copy.Keys){
    if(Test-Path -LiteralPath $dst){throw "Existing version $dst"}
    if(!(Test-Path -LiteralPath $copy[$dst] -PathType Leaf)){throw "Missing source $($copy[$dst])"}
}
foreach($dst in $copy.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($copy[$dst],$dst,$false)
}
[ordered]@{base='Modern_R2';source=$src;reviews=$rev;files=@($copy.Keys);runtimeTested=$false}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$w/published.json" -Encoding UTF8
Write-Output "Published $($copy.Count) files to $src and $rev"
