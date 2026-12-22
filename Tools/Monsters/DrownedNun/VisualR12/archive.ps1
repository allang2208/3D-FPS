param([string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
$project=(Resolve-Path "$PSScriptRoot/../../../..").Path
$work="$project/Work/Monsters/DrownedNun/20261222-VisualR12"
$log="$Data/ArtProduction/DrownedNun/20261222-VisualR12"
$dest="$Data/ArtReviews/HedgeMaze/20261222-DrownedNun-VisualR12"
$art="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/Visual_R12"
Copy-Item -LiteralPath "$PSScriptRoot/Index.html" -Destination "$dest/Index.html"
foreach($file in 'SurfaceSources.json','panels.json','fitted.json'){Copy-Item -LiteralPath "$work/$file" -Destination "$dest/$file"}
$receipt=Get-Content -LiteralPath "$dest/After/materials.json" -Raw|ConvertFrom-Json
$materials=@('M_DN_Habit','M_DN_Mantle','M_DN_Fall')
foreach($key in $materials){
    $mat=$receipt.materials.$key
    if($mat.used_with_clothing -ne 'True' -or $mat.two_sided -ne 'True' -or $mat.maps.Count -lt 5){throw "Clothing shader incomplete $key"}
    foreach($name in $mat.maps){
        $info=$receipt.textures.$name
        if($info[0] -ne 4096 -or $info[1] -ne 4096){throw "Wrong size $name"}
    }
}
$renderLog=Get-ChildItem -LiteralPath $log -Filter 'After-*.log'|Sort-Object LastWriteTime -Descending|Select-Object -First 1
$fit=@(Select-String -LiteralPath $renderLog.FullName -Pattern 'DN_FIT section='|ForEach-Object {($_.Line -split 'DN_FIT ')[1]} |Sort-Object -Unique)
$sections=@(Select-String -LiteralPath $renderLog.FullName -Pattern 'DN_SECTION '|ForEach-Object {($_.Line -split 'DN_SECTION ')[1]} |Sort-Object -Unique)
$rows=foreach($shot in $receipt.frames){
    $name=$shot.name
    if($shot.cloth -and $shot.simulations -ne 6){throw "Missing cloth solver $name"}
    $file=Get-Item -LiteralPath "$dest/After/$name.png"
    [ordered]@{view=$name;motion=$shot.clip;time=$shot.t;simulations=$shot.simulations;sha256=(Get-FileHash -LiteralPath $file.FullName).Hash}
}
[ordered]@{revision='Visual_R12';previous='Game_R11';package='/Game/Monsters/DrownedNun';source=$art;prior="$log/Previous";verified=$rows;
    geometry=[ordered]@{LODCount=$receipt.lods;sections=$sections;cloth=$fit};renderLog=$renderLog.Name
    saved='Cloth.json','Surface.json','Optics.json';review="$dest/Index.html"
    game_tested=$false;runtime='editor commandlet, D3D12, manual pose stepping, no PIE'}|ConvertTo-Json -Depth 7|Set-Content -LiteralPath "$log/Visual.json" -Encoding utf8
Write-Output "$($rows.Count) views archived to $dest"
