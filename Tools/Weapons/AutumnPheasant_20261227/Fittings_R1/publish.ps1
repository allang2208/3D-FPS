# Release only these Blender sources and finished renders.
$ErrorActionPreference='Stop'
$proj=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$feature='AutumnPheasant_20261227/Fittings_R1'
$w=Join-Path $proj "Work/$feature"
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $feature
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $feature
$plan=[ordered]@{}
foreach ($name in 'AP725_Fittings.blend','AP725_Fittings_Motion.blend','Fittings.json'){
    $plan[(Join-Path $src $name)]=Join-Path $w "Source/$name"
}
foreach ($name in '01_Atelier','02_Full','03_Bridge','04_Collar','05_Variation','06_Standard','07_Hinge','08_Long',
    'Model_RD01','Model_HX10','Model_EOTH','Model_PX20','Model_KV','Model_VX16','Model_TX800','Model_BL01','Model_RL01','Model_FL01'){
    $plan[(Join-Path $rev "$name.png")]=Join-Path $w "Review/$name.png"
}
$plan[(Join-Path $rev 'AP725_Reload.mp4')]=Join-Path $w 'Review/AP725_Reload.mp4'
$plan[(Join-Path $rev 'Review.html')]=Join-Path $PSScriptRoot 'Review.html'
foreach($dest in $plan.Keys){
    if(!(Test-Path -LiteralPath $plan[$dest] -PathType Leaf)){throw "Missing source $($plan[$dest])"}
    if(Test-Path -LiteralPath $dest){throw "Use another version for $dest"}
}
[void][IO.Directory]::CreateDirectory($src)
[void][IO.Directory]::CreateDirectory($rev)
foreach($dest in $plan.Keys){[IO.File]::Copy($plan[$dest],$dest,$false)}
[ordered]@{source=$src;review=$rev;files=@($plan.Keys);ue_published=$false}|ConvertTo-Json -Depth 4|Set-Content -Encoding utf8 -LiteralPath "$w/published.json"
Write-Output "Saved $($plan.Count) files to $src and $rev"
