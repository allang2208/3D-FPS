$ErrorActionPreference = 'Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$w=Join-Path $project 'Work/AutumnPheasant_20261227/R5'
$root='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AutumnPheasant_20261227'
$review='F:/FPSGAMEData/ArtReviews/Weapons/AutumnPheasant_20261227/Motion_R3'
$plan=[ordered]@{}
foreach ($name in 'AutumnPheasant.blend','Drop.json','Rig.json') {
    $plan["Master/$name"]="$root/R5/$name"
}
foreach ($type in 'Walnut','Bluing','Chase') {
    foreach ($map in 'BaseColor','NormalGL','NormalDX','Height16','Curvature','Coat','AO','Metallic','Roughness','ORM','MaterialID') {
        $filename="Textures/$type/AP_$($type)_$($map)_4K.png"
        $plan["Master/$filename"]="$root/R5/$filename"
    }
}
foreach ($name in 'AutumnPheasant_Motion.blend','Timeline.json','Grip.json','PlanB.json','Foley.json','Motion.wav'){
    $plan["Motion/$name"]="$root/Motion_R3/$name"
}
foreach ($name in 'AP_Top.png','AP_All_60.mp4','AP_All_60_1580.jpg','AP_Loading_05x.mp4','Review.html'){
    $plan["Review/$name"]="$review/$name"
}
$plan['AutumnPheasant_R5.zip']="$root/R5/AutumnPheasant_R5.zip"
foreach ($pair in $plan.GetEnumerator()){
    if(Test-Path -LiteralPath $pair.Value){throw "Version exists $($pair.Value)"}
    if(!(Test-Path -LiteralPath (Join-Path $w $pair.Key) -PathType Leaf)){throw "Need input $($pair.Key)"}
}
foreach ($pair in $plan.GetEnumerator()){
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($pair.Value))|Out-Null
    [IO.File]::Copy((Join-Path $w $pair.Key),$pair.Value,$false)
}
Write-Output "Saved $($plan.Count) R5 and Motion R3 files."
