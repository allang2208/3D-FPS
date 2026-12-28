$ErrorActionPreference='Stop'
$proj=(Resolve-Path -LiteralPath "$PSScriptRoot/../../..").Path
$folder='AutumnPheasant_20261227/R3'
$w=Join-Path $proj "Work/$folder"
$src="F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/$folder"
$out="F:/FPSGAMEData/ArtReviews/Weapons/$folder"
$paths=[ordered]@{}
foreach($file in 'AutumnPheasant.blend','Charts.json','GeometryAndBinding.json','MannyFit.json','Profile_IoU.json','Maps.json','Images.json','Rig.json','Seating.json'){
    $paths["Master/$file"]="$src/$file"
}
foreach($sheet in 'Walnut','Bluing','Chase'){
    foreach($tag in 'BaseColor','AO','Coat','Curvature','Height16','MaterialID','Metallic','NormalDX','NormalGL','ORM','Roughness'){
        $f="Textures/$sheet/AP_$($sheet)_$($tag)_4K.png"
        $paths["Master/$f"]="$src/$f"
    }
}
foreach($image in 'Hero','Chase','Stock','Fore','Reverse','Portrait','Side','Opening','Profiles','UV','Blender_Workspace','Blender_Relief','Blender_PBR'){
    $paths["Review/$image.png"]="$out/$image.png"
}
$paths['AutumnPheasant_R3.zip']="$src/AutumnPheasant_R3.zip"
foreach($item in $paths.GetEnumerator()){
    if(!(Test-Path -LiteralPath (Join-Path $w $item.Key) -PathType Leaf)){throw "Missing input $($item.Key)"}
    if(Test-Path -LiteralPath $item.Value){throw "Edition already exists $($item.Value)"}
}
foreach($item in $paths.GetEnumerator()){
    $inputPath=Join-Path $w $item.Key
    [System.IO.Directory]::CreateDirectory([System.IO.Path]::GetDirectoryName($item.Value)) | Out-Null
    [System.IO.File]::Copy($inputPath,$item.Value,$false)
    if((Get-FileHash -LiteralPath $inputPath).Hash -ne (Get-FileHash -LiteralPath $item.Value).Hash){throw $item.Key}
}
Write-Output "Saved and hashed $($paths.Count) assets. $src   $out"
