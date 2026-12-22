param([string]$Run=('NunChalice-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
 [string]$Root='D:/FPS3D/_tools/GarmentLab',[string]$Data='F:/FPSGAMEData',
 [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',[switch]$Pictures)
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a simple batch label'}
$proj=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$w="$proj/Work/GarmentLab/DrownedNun/$Run"
if(Test-Path -LiteralPath $w){throw 'Use a fresh batch'}
foreach($part in 'Author','Maps','Logs','Frames','Review','Export'){New-Item -ItemType Directory -Path "$w/$part" -Force|Out-Null}
$env:DN_WORK=$w;$env:DN_BASE="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun";$env:DN_MASTER="$env:DN_BASE/Garment_R5"
$env:GARMENTLAB=$Root;$env:TEMP=$env:TMP="$Root/tmp"
$env:PYTHONPATH=$PSScriptRoot;$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='3';$env:OMP_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"
$jobs=@('stone','contact','limestone','grasp','ritual','equip','export','flow')
if($Pictures){$jobs+='theatre'}
foreach($job in $jobs){
    $log="$w/Logs/$job.log"
    if($job -in @('stone','limestone','grasp','ritual')){
        & $py -u "$PSScriptRoot/$job.py" *> $log
    } else {
        $prms=@('--background','--factory-startup','-t','8')
        if($job -eq 'equip'){$prms+="$env:DN_MASTER/Author/DrownedNun_R5.blend"}
        if($job -in @('export','theatre')){$prms+="$w/Stage.blend"}
        if($job -eq 'flow'){$prms+="$w/Author/DN_Chalice_R6.blend"}
        $prms+=@('--python-exit-code','1','--python',"$PSScriptRoot/$job.py",'--',$w)
        if($job -eq 'theatre'){$prms+=@('Idle,Hands,1250,78,79,3,22','Move,Walk,880,0,120,3,9','Idle,Front,880,0,240,3,9','Move,Hands,800,0,120,3,9','Idle,Vessel,1350,0,1,3,36')}
        & $Blender @prms *> $log
    }
    if($LASTEXITCODE){Get-Content $log -Tail 10;throw "Stopped in $job"}
}
if($Pictures){
    $basePython=((Get-Content "$Root/env/drape/pyvenv.cfg") | Where-Object {$_ -like 'home = *'} |Select-Object -First 1) -replace '^home = ',''
    $enc=& (Join-Path $basePython 'python.exe') -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'
    & $py -u "$PSScriptRoot/film.py" $enc
    if($LASTEXITCODE){throw 'Film encode failed'}
}
Write-Output $w
