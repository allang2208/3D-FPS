param([Parameter(Mandatory)][string]$Run,[Parameter(Mandatory)][string]$Release,
 [Parameter(Mandatory)][string]$Review,[string]$Data='F:/FPSGAMEData')
$ErrorActionPreference='Stop'
foreach($n in @($Run,$Release,$Review)){if($n -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use simple batch names'}}
$proj=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$work="$proj/Work/GarmentLab/DrownedNun/$Run"
$target="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun/$Release"
$gallery="$Data/ArtReviews/HedgeMaze/$Review"
if((Test-Path -LiteralPath $target) -or (Test-Path -LiteralPath $gallery)){throw 'Keep existing releases untouched'}
$art=@('Author/Carving.npz','Author/Contact.npz','Author/Font.json','Author/Grasp.json','Author/Idle.npz',
 'Author/Move.npz','Author/Motion.json','Author/DrownedNun_R6.blend','Export/DrownedNun_Chalice_R6.glb',
 'Export/IrisChalice_R6.glb','Export/A_DrownedNun_Idle_R6.fbx','Export/A_DrownedNun_Move_R6.fbx',
 'Export/SK_DrownedNun_Chalice_R6.fbx','Export/SM_IrisChalice_R6.fbx')
foreach($k in 'BaseColor','ORM','AO','Metallic','Roughness','NormalGL','NormalDX','Height16','Weather'){$art+="Maps/$k.png"}
$files=@('R6_Contact.png','R6_Chalice.png')
foreach($clip in 'Idle','Move','Hands'){foreach($ext in 'gif','mp4'){$files+="DrownedNun_R6_$clip.$ext"}}
function Publish-NunArtifactSet([string]$Source,[string]$Destination,[string[]]$Keys){
    $items=foreach($name in $Keys){
        $path="$Source/$name"
        [ordered]@{file=$name;bytes=(Get-Item -LiteralPath $path).Length;sha256=(Get-FileHash -LiteralPath $path).Hash}
    }
    New-Item -ItemType Directory -Path $Destination|Out-Null
    foreach($k in $Keys){
        $path="$Destination/$k"
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))|Out-Null
        [IO.File]::Copy("$Source/$k",$path,$false)
    }
    [ordered]@{source='Garment_R5 + Garment_R4';work=$Run;revision=$Release;date=(Get-Date -Format o);
        recipe='Tools/GarmentLab/DrownedNunR6/make.ps1';files=$items;tools=$scripts;review=$Review;runtime='Not imported';nas='Pending'}|
        ConvertTo-Json -Depth 6 |Set-Content -LiteralPath "$Destination/Release.json" -Encoding utf8
    Write-Output "$($items.Count) entries $Destination"
}
$scripts=foreach($file in Get-ChildItem -LiteralPath $PSScriptRoot -File){[ordered]@{file=$file.Name;sha256=(Get-FileHash -LiteralPath $file.FullName).Hash}}
Publish-NunArtifactSet "$work/Review" $gallery $files
Publish-NunArtifactSet $work $target $art
