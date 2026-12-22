param([string]$Run=('NunGame-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
 [string]$Root='D:/FPS3D/_tools/GarmentLab',
 [string]$Source='F:/FPSGAMEData/ArtProduction/SourceAssets',
 [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
 [switch]$Pictures,[switch]$Movie,[string]$HighSource='')
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Choose a new simple batch name'}
$proj=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$w="$proj/Work/GarmentLab/DrownedNun/$Run"
if(Test-Path -LiteralPath $w){throw "Existing batch protected: $w"}
foreach($part in 'Author','Maps','Temp','Logs','Review','Export'){New-Item -ItemType Directory -Path "$w/$part" -Force |Out-Null}
$env:DN_WORK=$w
$env:DN_SOURCE="$Source/Monsters/DrownedNun/GarmentPilot_R1"
$env:DN_R3=if($HighSource){(Resolve-Path -LiteralPath $HighSource).Path}else{"$Source/Monsters/DrownedNun/Garment_R3"}
$env:DN_FAB="$Source/WorldGeneration/HillsVillageTailorShop/Fab"
$env:GARMENTLAB=$Root
$env:TMP=$env:TEMP="$Root/tmp"
$env:PYTHONPATH=$PSScriptRoot
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"
function Invoke-NunRetopo([string]$Name,[string]$Exe,[string[]]$Options){
    Write-Host "DrownedNun $Name"
    & $Exe @Options *> "$w/Logs/$Name.log"
    if($LASTEXITCODE){ Get-Content "$w/Logs/$Name.log" -Tail 12;throw "Failed $Name" }
}
function Write-NunMesh([string]$Stage,[string]$Script,[string]$Blend,[string]$Flag){
    $cfg=@('--background','--factory-startup','-t','5')
    if($Blend){$cfg+=$Blend}
    $cfg+=@('--python-exit-code','1','--python',"$PSScriptRoot/$Script.py",'--',$w)
    if($Flag){$cfg+=$Flag}
    Invoke-NunRetopo $Stage $Blender $cfg
}
foreach($script in 'legs','panels'){
    Invoke-NunRetopo $script $py @('-u',"$PSScriptRoot/$script.py")
}
Write-NunMesh CaptureR3 capture "$env:DN_R3/Author/DrownedNun_Dress_R3.blend" R3
Write-NunMesh control assemble '' '--projections'
Write-NunMesh CaptureR4 capture "$w/Temp/Cage.blend" R4
Invoke-NunRetopo bake $py @('-u',"$PSScriptRoot/bake.py")
Write-NunMesh assemble assemble '' ''
Write-NunMesh levels levels "$w/Author/DrownedNun_R4.blend" ''
Write-NunMesh binding binding "$w/Author/DrownedNun_R4.blend" ''
Invoke-NunRetopo metrics $py @('-u',"$PSScriptRoot/delivery.py")
if($Pictures -or $Movie){
    & "$PSScriptRoot/show.ps1" -Folder $w -Blender $Blender -Movie:$Movie
    Copy-Item -LiteralPath "$PSScriptRoot/Review.html" -Destination "$w/Review/Index.html"
}
Write-Output $w
