$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Stock_R1'
$w=Join-Path $root "Work/$rel"
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $rel
$plan=[ordered]@{}
foreach ($directory in 'Source','Before'){
    foreach ($f in Get-ChildItem -LiteralPath (Join-Path $w $directory) -Recurse -File){
        $plan[(Join-Path $src ([IO.Path]::GetRelativePath($w,$f.FullName)))]=$f.FullName
    }
}
$plan[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
foreach($name in 'build.json','copy-standard.txt'){
    $plan[(Join-Path $src $name)]=Join-Path $w $name
}
foreach($dst in $plan.Keys){
    if(Test-Path -LiteralPath $dst){throw "Already published $dst"}
    if(!(Test-Path -LiteralPath $plan[$dst] -PathType Leaf)){throw "Missing $($plan[$dst])"}
}
foreach($dst in $plan.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($plan[$dst],$dst,$false)
}
[ordered]@{base='Modern_R3 + Game_R2 + Short_R1';source=$src;files=@($plan.Keys);runtimeTested=$false}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$w/published.json" -Encoding UTF8
Write-Output "Published $($plan.Count) files to $src"
