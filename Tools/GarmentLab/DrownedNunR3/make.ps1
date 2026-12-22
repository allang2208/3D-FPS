# Run in a fresh batch. No UE operations, no global plug-in changes.
param([string]$Run=('Cloister-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
 [string]$Root='D:/FPS3D/_tools/GarmentLab',
 [string]$Source='F:/FPSGAMEData/ArtProduction/SourceAssets',
 [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',
 [switch]$Pictures)
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a new batch name'}
$project=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$w="$project/Work/GarmentLab/DrownedNun/$Run"
if(Test-Path -LiteralPath $w){throw "Preserve previous work: $w"}
foreach($part in @('Pattern','Author','High','Maps','Export','Logs','Review')){New-Item -ItemType Directory -Path "$w/$part" -Force|Out-Null}
$env:GARMENTLAB=$Root
$env:DN_WORK=$w
$env:DN_FAB="$Source/WorldGeneration/HillsVillageTailorShop/Fab"
$env:DN_SOURCE="$Source/Monsters/DrownedNun/GarmentPilot_R1"
$env:DN_R2="$Source/Monsters/DrownedNun/Garment_R2"
$env:TMP=$env:TEMP="$Root/tmp"
$env:PYTHONPATH=$PSScriptRoot
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:MPLCONFIGDIR="$Root/tmp/mpl"
$env:WARP_CACHE_PATH="$Root/warp-cache"
$env:OPENBLAS_NUM_THREADS='3'
$env:OMP_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"
function Invoke-HabitStage([string]$Name,[string]$Executable,[string[]]$Options) {
    Write-Output "Authoring $Name"
    & $Executable @Options *> "$w/Logs/$Name.log"
    if($LASTEXITCODE){Get-Content "$w/Logs/$Name.log" -Tail 10;throw "Failed $Name"}
}
function Invoke-HabitPython([string]$Script){
    Invoke-HabitStage $Script $py @('-u',"$PSScriptRoot/$Script.py")
}
function Invoke-HabitBlender([string]$Stage,[string]$Script,[string[]]$Tail){
    $a=@('--background','--factory-startup','-t','6')
    if($Script -ne 'dress'){$a+="$w/Author/DrownedNun_Dress_R3.blend"}
    Invoke-HabitStage $Stage $Blender ($a+@('--python-exit-code','1','--python',"$PSScriptRoot/$Script.py",'--')+$Tail)
}
Invoke-HabitPython muslin
Invoke-HabitStage draft "$Root/env/patterns/Scripts/python.exe" @("$PSScriptRoot/draft.py",$w)
Invoke-HabitStage BoardCLI $py @("$PSScriptRoot/fc_api.py","$w/Pattern/Paper.json",'Board',"$w/Pattern/MeshOps.json")
Invoke-HabitPython arrange
Invoke-HabitStage simulation $py @("$PSScriptRoot/fc_api.py","$w/Pattern/Mandrels.json",'Sew3',"$w/Pattern/AtelierOps.json")
Copy-Item -LiteralPath "$w/Logs/Sew3.jsonl" -Destination "$w/Author/FC_log.jsonl"
$solve=((Get-Content -LiteralPath "$w/Author/FC_log.jsonl" -Tail 3|Select-Object -First 1|ConvertFrom-Json).result.content[0].text|ConvertFrom-Json)
$solve|Select-Object check,seams,status,stopped,simulated_seconds,warnings|ConvertTo-Json -Depth 6|Set-Content "$w/Author/AssemblyReport.json" -Encoding utf8
foreach($k in @('transfer_sewn','vbd','tailoring','surfaces')){Invoke-HabitPython $k}
Invoke-HabitBlender control dress @($w)
Invoke-HabitBlender occlude occlude @($w)
Invoke-HabitPython loft
Invoke-HabitPython surfaces
Invoke-HabitBlender dress dress @($w)
Invoke-HabitBlender levels levels @($w)
Invoke-HabitPython atlas_index
if($Pictures) {
    Invoke-HabitBlender BoardRender studio @("$w/Review/Board",'2220','22','Plate')
    Invoke-HabitBlender Pictures studio @("$w/Review/R3",'1190','18','Front','Back','ThreeQuarter','Pendant','Embroidery','Sleeve','Hem','Waist','Clasp','Fibre')
    if(Test-Path -LiteralPath "$env:DN_R2/Author/DrownedNun_Dress_R2.blend"){
        Invoke-HabitStage Previous $Blender ($bg+@("$env:DN_R2/Author/DrownedNun_Dress_R2.blend",'--python-exit-code','1','--python',"$PSScriptRoot/studio.py",'--',"$w/Review/R2",'660','6','Front','Back'))
    }
    Invoke-HabitBlender Rotate studio @("$w/Review/Turn",'768','5','Turn')
    $ffmpeg=(& "$env:LOCALAPPDATA/Programs/Python/Python311/python.exe" -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())')
    Invoke-HabitStage Movie $ffmpeg @('-hide_banner','-loglevel','error','-n','-framerate','24','-i',"$w/Review/Turn/%04d.png",'-an','-c:v','libx264','-crf','16','-threads','4','-pix_fmt','yuv420p','-movflags','+faststart',"$w/Review/DrownedNun_R3_360.mp4")
    if(Test-Path -LiteralPath "$w/Review/R2/Front.png"){Copy-Item -LiteralPath "$PSScriptRoot/Review.html" -Destination "$w/Review/Index.html"}
}
Write-Output "Batch $w"
