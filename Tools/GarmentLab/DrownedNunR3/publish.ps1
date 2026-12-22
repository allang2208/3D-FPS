param([Parameter(Mandatory)][string]$Run,[Parameter(Mandatory)][string]$Release,
 [ValidateSet('Garment','Stills','Gallery')][string]$Part='Garment',
 [string]$Data='F:/FPSGAMEData',[string]$Review='20261222-DrownedNun-R3')
$ErrorActionPreference='Stop'
foreach($word in @($Run,$Release,$Review)){if($word -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a new simple version name'}}
$proj=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$w="$proj/Work/GarmentLab/DrownedNun/$Run"
$asset="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/$Release"
$reviewRoot="$Data/ArtReviews/HedgeMaze/$Review"
if($Part -eq 'Garment'){
    $dest=$asset
    $src=$w
    $art=@('Pattern/Habit_R3.fcraft','Pattern/Habit_R3_Sewn.obj','Pattern/Habit_R3_Sewn.mtl','Pattern/AtelierOps.json','Pattern/CloisterR3_specification.json','Pattern/Coord.json','Pattern/Form.obj','Pattern/Paper.json','Pattern/Mandrels.json',
        'Author/Arrangement.npz','Author/form.npz','Author/SewnFit.npz','Author/PanelMap3.npz','Author/sewing.json','Author/FC_log.jsonl','Author/AssemblyReport.json',
        'Author/VBD.npz','Author/VBD_history.npz','Author/simulation.json','Author/Skirt.npz','Author/tailoring.json','Author/Tailoring.npz','Author/BakingUV.npz','Author/ContactFields.npz','Author/construction.json','Author/lods.json','Author/DrownedNun_Dress_R3.blend',
        'Export/DN_CageMaps_R3.json','Export/DN_PhysicsCages_R3.fbx','Export/DN_Dress_LOD0.fbx','Export/DN_Dress_LOD1.fbx','Export/DN_Dress_LOD2.fbx','Export/DrownedNun_Fitted_R3.glb','Export/DrownedNun_DressOnly_R3.glb',
        'Maps/sources.json','Maps/UV_R3.html','High/sculpt.json')
    foreach($item in (Get-Content "$w/High/sculpt.json" -Raw | ConvertFrom-Json).parts.PSObject.Properties.Name){$art+="High/$item.ply"}
    foreach($mat in @('01_Fall','02_Habit','03_Mantle')){
        foreach($map in @('BaseColor','NormalGL','NormalDX','AO','Roughness','Metallic','Cavity','ORM','Height16','SpecularF0','Thickness','Opacity','Emissive','DryBaseColor','DryRoughness','Fabric')){
            $art+="Maps/$mat/$map.png"
        }
    }
}
if($Part -eq 'Stills'){
    $src="$w/Review";$dest=$reviewRoot
    $art=@('Board/Plate.png','R2/Front.png','R2/Back.png')
    foreach($v in @('Front','Back','ThreeQuarter','Pendant','Embroidery','Sleeve','Hem','Waist','Clasp','Fibre')){$art+="R3/$v.png"}
}
if($Part -eq 'Gallery'){
    $src="$w/Review";$dest=$reviewRoot
    $art=@('DrownedNun_R3_360.mp4','Index.html')
}
if($Part -ne 'Gallery' -and (Test-Path -LiteralPath $dest)){throw "Preserve existing $dest"}
if($Part -eq 'Gallery' -and !(Test-Path -LiteralPath "$dest/Stills.json")){throw 'Save the stills first'}
foreach($key in $art){if(!(Test-Path -LiteralPath "$src/$key" -PathType Leaf)){throw "Missing source $key"}}
if($Part -ne 'Gallery'){New-Item -ItemType Directory -Path $dest|Out-Null}
$items=foreach($key in $art) {
    $path="$dest/$key"
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))|Out-Null
    if($key -in @('Pattern/Paper.json','Pattern/Mandrels.json')){
        $j=Get-Content -LiteralPath "$src/$key" -Raw
        $j=$j -replace '"avatar_path":\s*"[^"]+"','"avatar_path":"Form.obj"'
        [IO.File]::WriteAllText($path,$j,[Text.UTF8Encoding]::new($false))
    }else{[IO.File]::Copy("$src/$key",$path,$false)}
    [ordered]@{file=$key;bytes=(Get-Item -LiteralPath $path).Length;sha256=(Get-FileHash -LiteralPath $path).Hash}
}
$scripts=foreach($f in Get-ChildItem -LiteralPath $PSScriptRoot -File|Where-Object {$_.Extension -in '.py','.ps1','.frag'}){[ordered]@{Name=$f.Name;sha256=(Get-FileHash $f.FullName).Hash}}
[ordered]@{stage=$Part;release=$Release;time=(Get-Date -Format o);batch=$Run;UE='No UE publication';body='GarmentPilot_R1/Input/Body.glb';reference='Garment_R2';tools='Tools/GarmentLab/DrownedNunR3';files=$items;recipe=$scripts}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath "$dest/$Part.json" -Encoding utf8
Write-Output "Saved $($art.Count) files at $dest"
