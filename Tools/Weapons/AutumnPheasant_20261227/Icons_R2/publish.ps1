param([switch]$Receipts)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$version='AutumnPheasant_20261227/Icons_R2'
$w=Join-Path $root "Work/$version"
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $art $version
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $version
$trash=Join-Path $root "trash/$version"
$plan=[ordered]@{}
if(!$Receipts){
    foreach($f in Get-ChildItem "$w/Source" -File -Recurse){
        if($f.Name -eq 'deployed.json'){continue}
        $plan[(Join-Path $src ([IO.Path]::GetRelativePath($w,$f.FullName)))]=$f.FullName
    }
    $plan[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
    $plan[(Join-Path $src 'Before/gunsmith.json')]=Join-Path $w 'Before/gunsmith.json'
    $plan[(Join-Path $src 'copy-standard.txt')]=Join-Path $w 'copy-standard.txt'
    $plan[(Join-Path $rev '725_Icons_R2.png')]=Join-Path $w 'Review/725_Icons_R2.png'
    $out='published.json'
}else{
    $plan[(Join-Path $src 'Source/deployed.json')]=Join-Path $w 'Source/deployed.json'
    $plan[(Join-Path $src 'Before/baseline.json')]=Join-Path $w 'Before/baseline.json'
    $plan[(Join-Path $src 'build.json')]=Join-Path $w 'build.json'
    foreach ($f in Get-ChildItem "$w/Before/Icons" -Recurse -File) {
        $plan[(Join-Path $trash ([IO.Path]::GetRelativePath("$w/Before/Icons",$f.FullName)))]=$f.FullName
    }
    $out='receipts.json'
}
foreach ($dst in $plan.Keys) {
    if(Test-Path -LiteralPath $dst){throw "Existing archive $dst"}
    if(!(Test-Path -LiteralPath $plan[$dst] -PathType Leaf)){throw "Missing source $($plan[$dst])"}
}
$items=foreach($dest in $plan.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
    [IO.File]::Copy($plan[$dest],$dest,$false)
    [ordered]@{input=$plan[$dest];path=$dest;size=(Get-Item -LiteralPath $dest).Length;sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash}
}
[ordered]@{source=$src;review=$rev;files=$items;runtimeTested=$false}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath (Join-Path $w $out) -Encoding UTF8
Write-Output "$out archived $($plan.Count) files"
