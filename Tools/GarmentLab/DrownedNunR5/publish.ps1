param([Parameter(Mandatory)][string]$Run,[Parameter(Mandatory)][string]$Release,
 [string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
foreach($name in @($Run,$Release)){if($name -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a new simple label'}}
$project=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$work="$project/Work/GarmentLab/DrownedNun/$Run"
$dest="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/$Release"
if(Test-Path -LiteralPath $dest){throw "Keep existing production version $dest"}
$files=@('Author/Skeleton.json','Author/Skin.npz','Author/ReferenceBodyBind.npz','Author/DrownedNun_R5.blend',
 'Author/lods.json','Maps/Material.json','Export/DN_CageMaps_R5.json','Export/DN_PhysicsCages_R5.fbx',
 'Export/DN_SurfaceBindings_R5.npz','Export/DN_SurfaceBindings_R5.json',
 'Export/DrownedNun_Fitted_R5.glb','Export/DrownedNun_DressOnly_R5.glb')
foreach($i in 0..3){$files+="Export/SK_DrownedNun_R5_LOD$i.fbx"}
foreach($mat in @('00_Body','01_Fall','02_Habit','03_Mantle')){
    foreach($map in Get-ChildItem -LiteralPath "$work/Maps/$mat" -Filter '*.png' -File){$files+="Maps/$mat/$($map.Name)"}
}
$items=foreach($k in $files){
    $path="$work/$k"
    [ordered]@{file=$k;bytes=(Get-Item -LiteralPath $path).Length;sha256=(Get-FileHash -LiteralPath $path).Hash}
}
$scripts=foreach($tool in Get-ChildItem -LiteralPath $PSScriptRoot -File){
    [ordered]@{file=$tool.Name;sha256=(Get-FileHash -LiteralPath $tool.FullName).Hash}
}
New-Item -ItemType Directory -Path $dest|Out-Null
foreach($name in $files){
    $path="$dest/$name"
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))|Out-Null
    [IO.File]::Copy("$work/$name",$path,$false)
}
[ordered]@{revision=$Release;date=(Get-Date -Format o);work=$Run;source=@('Garment_R4','GarmentPilot_R1/Author/body.npz');
    recipe='Tools/GarmentLab/DrownedNunR5/make.ps1';rig='Author/Skeleton.json';geometry='Author/lods.json';
    shading='Maps/Material.json';runtime='Not imported, no gameplay, pose or render tests';nas='Pending';files=$items;tools=$scripts} |
    ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$dest/Release.json" -Encoding utf8
Write-Output "$($items.Count) files -> $dest"
