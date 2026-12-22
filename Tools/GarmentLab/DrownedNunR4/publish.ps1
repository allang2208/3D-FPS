param([Parameter(Mandatory)][string]$Run,[Parameter(Mandatory)][string]$Release,
[ValidateSet('Mesh','Stills','Gallery')][string]$Part='Mesh',
[string]$Data='F:/FPSGAMEData',[string]$Review='20261222-DrownedNun-R4')
$ErrorActionPreference='Stop'
foreach($n in @($Run,$Release,$Review)){if($n -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a new, simple batch label'}}
$project=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$work="$project/Work/GarmentLab/DrownedNun/$Run"
if($Part -eq 'Mesh'){
    $src=$work
    $dest="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/$Release"
    $keys=@('Author/BakingUV.npz','Author/Body.json','Author/Body.npz','Author/construction.json','Author/DrownedNun_R4.blend',
    'Author/layout_loops.json','Author/lods.json','Author/release_metrics.json','Maps/projection.json',
    'Export/DN_CageMaps_R4.json','Export/DN_PhysicsCages_R4.fbx','Export/DN_SurfaceBindings_R4.npz','Export/DN_SurfaceBindings_R4.json',
    'Export/DrownedNun_Fitted_R4.glb','Export/DrownedNun_DressOnly_R4.glb')
    foreach($i in 0..3){$keys+="Export/SK_DrownedNun_R4_LOD$i.fbx"}
    foreach($mat in @('00_Body','01_Fall','02_Habit','03_Mantle')){
        foreach($map in Get-ChildItem -LiteralPath "$src/Maps/$mat" -Filter '*.png' -File){$keys+="Maps/$mat/$($map.Name)"}
    }
}else{
    $dest="$Data/ArtReviews/HedgeMaze/$Review"
    $src="$work/Review"
    if($Part -eq 'Stills'){
        $keys=@('Board/Plate.png','Loops/Front.png','Loops/ThreeQuarter.png','Loops/Waist.png')
        foreach($v in @('Front','Back','ThreeQuarter','Fibre','Embroidery','Waist','Hand','Hem','Sleeve','Clasp')){
            $keys+="R4/$v.png";$keys+="R3/$v.png"
        }
    }else{
        $keys=@('Index.html')
        if(Test-Path "$src/DrownedNun_R4_360.mp4"){$keys+='DrownedNun_R4_360.mp4'}
        if(!(Test-Path "$dest/Stills.json")){throw 'Archive the stills first'}
    }
}
if($Part -ne 'Gallery' -and (Test-Path -LiteralPath $dest)){throw "Leave existing release intact $dest"}
$items=foreach($name in $keys){
    $path="$src/$name"
    [ordered]@{file=$name;bytes=(Get-Item -LiteralPath $path).Length;sha256=(Get-FileHash -LiteralPath $path).Hash}
}
if($Part -ne 'Gallery'){New-Item -Type Directory -Path $dest|Out-Null}
foreach($k in $keys){
    $path="$dest/$k"
    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))|Out-Null
    [IO.File]::Copy("$src/$k",$path,$false)
}
$scripts=foreach($item in Get-ChildItem -LiteralPath $PSScriptRoot -File |Where-Object {$_.Extension -in '.py','.ps1','.html'}){
    [ordered]@{name=$item.Name;sha256=(Get-FileHash -LiteralPath $item.FullName).Hash}
}
[ordered]@{revision=$Release;date=(Get-Date -Format o);part=$Part;work=$Run;source='Garment_R3';recipe='Tools/GarmentLab/DrownedNunR4/make.ps1';
    rig='R3 temporary fitting';runtime='not imported';files=$items;tools=$scripts}|ConvertTo-Json -Depth 6|Set-Content "$dest/$Part.json" -Encoding utf8
Write-Output "$($items.Count) entries $dest"
