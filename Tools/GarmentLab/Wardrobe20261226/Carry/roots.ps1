$ErrorActionPreference='Stop'
# New roots only. Never repoint a populated directory. Preserve the game's /Game/... routes.
$add=@('Content/Characters/BackpackFit20261024/Carry20261226','Content/Characters/ModularOutfit20260924/BeltAtelier20261216/Carry20261226','ArtReviews/Wardrobe20261226/Carry/After','ArtReviews/Wardrobe20261226/Carry/Compare','ArtProduction/SourceAssets/Characters/Wardrobe20261226/Carry/Cloth')
$rows=foreach($leaf in $add) {
    $path="F:/FPSGAMEData/$leaf"
    $dst="D:/FPS3D/FPSGAMEData/$leaf"
    if(!(Test-Path -LiteralPath $path)){
        New-Item -ItemType Directory -Path $dst -Force|Out-Null
        New-Item -ItemType Junction -Path $path -Target $dst -Force|Out-Null
    }
    $item=Get-Item -LiteralPath $path
    if($item.LinkType -ne 'Junction' -or ($item.Target -replace '\\','/') -ne $dst){throw "$path exists, preserving both"}
    [pscustomobject]@{entry=$item.FullName;physical=$item.Target}
}
$rows|ConvertTo-Json |Set-Content "$env:FPS_ART_PRODUCTION/Wardrobe20261226/Carry/locations.json" -Encoding utf8
$rows|Format-Table
