$ErrorActionPreference='Stop'
$p=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Game_R2'
$w=Join-Path $p "Work/$rel"
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $rel
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $rel
$plan=[ordered]@{}
$sourceDir=Join-Path $w 'Source'
foreach($file in Get-ChildItem -LiteralPath $sourceDir -File -Recurse){
    if($file.Extension -notin '.png','.fbx','.json'){continue}
    if($file.DirectoryName -eq $sourceDir.Replace('/','\') -and ($file.Extension -eq '.fbx' -or $file.Name -eq 'assemblies.json')){continue}
    $plan[(Join-Path $src ([IO.Path]::GetRelativePath($sourceDir,$file.FullName)))]=$file.FullName
}
$plan[(Join-Path $src 'build.json')]=Join-Path $w 'build.json'
$plan[(Join-Path $src 'gunsmith.before.json')]=Join-Path $w 'gunsmith.before.json'
$plan[(Join-Path $src 'ue_725.before.png')]=Join-Path $w 'ue_725.before.png'
$plan[(Join-Path $src 'anchor_audit.json')]=Join-Path $w 'Review/Station/anchor_audit.json'
foreach($name in 'factory','upper','lower','RD01','HX10','EOTH','PX20','VX16','TX800','KV'){
    $plan[(Join-Path $rev "$name.png")]=Join-Path $w "Review/$name.png"
}
$plan[(Join-Path $rev 'FactoryDesk.png')]=Join-Path $w 'Review/Station/shots/ue_725__00_factory.png'
$plan[(Join-Path $rev 'Desk.png')]=Join-Path $w 'Review/Station/shots/ue_725__01_equipped.png'
$plan[(Join-Path $rev 'LaserDesk.png')]=Join-Path $w 'Review/Desk/725.png'
$plan[(Join-Path $rev 'Review.html')]=Join-Path $PSScriptRoot 'Review.html'
foreach($dst in $plan.Keys){
    if (!(Test-Path -LiteralPath $plan[$dst] -PathType Leaf)) {throw "Missing source $($plan[$dst])"}
    if (Test-Path -LiteralPath $dst) {throw "Version exists $dst"}
}
foreach($dst in $plan.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($plan[$dst],$dst,$false)
}
[ordered]@{source=$src;reviews=$rev;files=@($plan.Keys);runtimeTested=$false}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$w/published.json" -Encoding UTF8
Write-Output "Published $($plan.Count) files to $src and $rev"
