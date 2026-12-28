# Append-only archive. Keep working logs in Work and the game packages under Content.
$ErrorActionPreference='Stop'
$project=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Short_R1'
$work=Join-Path $project "Work/$rel"
$art=if ($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$dst=Join-Path $art $rel
$plan=[ordered]@{}
foreach($item in Get-ChildItem -LiteralPath "$work/Source" -Recurse -File) {
    $plan[[IO.Path]::GetRelativePath($work,$item.FullName)]=$item.FullName
}
foreach($name in 'build.json','copy-standard.txt','Before/gunsmith.json','Before/items.json','Before/modular_outfits.json'){
    $plan[$name]=Join-Path $work $name
}
foreach($name in $plan.Keys) {
    if (!(Test-Path -LiteralPath $plan[$name] -PathType Leaf)) {throw "Missing input $name"}
    if (Test-Path -LiteralPath (Join-Path $dst $name)) {throw "Version exists $dst/$name"}
}
foreach($name in $plan.Keys) {
    $target=Join-Path $dst $name
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target))
    [IO.File]::Copy($plan[$name],$target,$false)
}
[ordered]@{archive=$dst;files=@($plan.Keys);runtimeTested=$false}|ConvertTo-Json -Depth 4|Set-Content -LiteralPath "$work/published.json" -Encoding UTF8
Write-Output "Published $($plan.Count) files to $dst"
