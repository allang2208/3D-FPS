$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$rel='AutumnPheasant_20261227/Foregrips_R1'
$w=Join-Path $root "Work/$rel"
$art=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$version=Join-Path $art $rel
$files=[ordered]@{}
foreach($f in Get-ChildItem "$w/Source" -File -Recurse){
    $files[(Join-Path $version ([IO.Path]::GetRelativePath($w,$f.FullName)))]=$f.FullName
}
foreach($name in 'Before/gunsmith.json','build.json','copy-standard.txt'){
    $files[(Join-Path $version $name)]=Join-Path $w $name
}
$files[(Join-Path $version 'README.md')]=Join-Path $PSScriptRoot 'README.md'
foreach($dst in $files.Keys){
    if(Test-Path -LiteralPath $dst){throw "Version exists $dst"}
    if(!(Test-Path -LiteralPath $files[$dst] -PathType Leaf)){throw "Missing input $($files[$dst])"}
}
$archive=foreach($dst in $files.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dst))
    [IO.File]::Copy($files[$dst],$dst,$false)
    [ordered]@{file=$dst;size=(Get-Item -LiteralPath $dst).Length;sha256=(Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash}
}
[ordered]@{version=$version;files=$archive;runtimeTested=$false}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath "$w/published.json" -Encoding utf8
Write-Output "Published $($files.Count) files to $version"
