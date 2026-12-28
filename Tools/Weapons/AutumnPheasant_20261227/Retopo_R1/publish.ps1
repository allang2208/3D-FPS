# Publish authored sources and comparison images only. No write to Content.
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../../..").Path
$batch='AutumnPheasant_20261227/Retopo_R1'
$work=Join-Path $root "Work/$batch"
$base=if($env:FPS_ART_WEAPONS){$env:FPS_ART_WEAPONS}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$src=Join-Path $base $batch
$rev=Join-Path 'F:/FPSGAMEData/ArtReviews/Weapons' $batch
$files=[ordered]@{}
foreach($key in 'Xuanyu','QR','BL01'){
    $files[(Join-Path $src "725_${key}_R1.blend")]=Join-Path $work "Source/725_${key}_R1.blend"
    $files[(Join-Path $rev "${key}_R1.png")]=Join-Path $work "Review/${key}_R1.png"
    foreach($kind in 'atlas','bake'){
        $files[(Join-Path $src "Records/$key-$kind.json")]=Join-Path $work "$key-$kind.json"
    }
}
foreach($folder in 'Maps','Meshes'){
    foreach($file in Get-ChildItem -LiteralPath "$work/Source/$folder" -File){
        $files[(Join-Path $src "$folder/$($file.Name)")]= $file.FullName
    }
}
$files[(Join-Path $src 'README.md')]=Join-Path $PSScriptRoot 'README.md'
foreach($dest in $files.Keys){
    if(!(Test-Path -LiteralPath $files[$dest] -PathType Leaf)){throw "Missing $($files[$dest])"}
    if(Test-Path -LiteralPath $dest){throw "Already published $dest"}
}
$items=foreach($dest in $files.Keys){
    [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest))
    [IO.File]::Copy($files[$dest],$dest,$false)
    $f=Get-Item -LiteralPath $dest
    [ordered]@{output=$f.FullName;bytes=$f.Length;sha256=(Get-FileHash -Algorithm SHA256 -LiteralPath $dest).Hash}
}
[ordered]@{version='Retopo_R1';inputs=@('Stock_R1','Fittings_R1','Game_R2');art=$src;review=$rev;ueChanged=$false;runtimeTested=$false;items=$items}|ConvertTo-Json -Depth 5|Set-Content -LiteralPath "$work/published.json" -Encoding utf8
Write-Output "$($items.Count) files, $((($items | ForEach-Object {$_.bytes}) | Measure-Object -Sum).Sum) bytes"
