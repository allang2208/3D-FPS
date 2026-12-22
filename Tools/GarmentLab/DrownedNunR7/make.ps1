param([string]$Run=('NunR7-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
 [string]$Root='D:/FPS3D/_tools/GarmentLab',[string]$Data='F:/FPSGAMEData',
 [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',[switch]$Pictures)
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a simple batch label'}
$proj=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$w="$proj/Work/GarmentLab/DrownedNun/$Run"
if(Test-Path -LiteralPath $w){throw 'Use a fresh batch'}
foreach($part in 'Author','Logs','Frames','Review','Export'){New-Item -ItemType Directory -Path "$w/$part" -Force|Out-Null}
$env:DN_WORK=$w;$env:DN_BASE="$Data/ArtProduction/SourceAssets/Monsters/DrownedNun";$env:DN_MASTER="$env:DN_BASE/Garment_R5"
$env:GARMENTLAB=$Root;$env:TEMP=$env:TMP="$Root/tmp"
$env:DN_R6="$env:DN_BASE/Chalice_R6";$env:PYTHONPATH="$PSScriptRoot;$PSScriptRoot/../DrownedNunR6";$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='3';$env:OMP_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"

Copy-Item -LiteralPath "$env:DN_R6/Author/Grasp.json" -Destination "$w/Author/Grasp.json"
$jobs=@('perform','player','export')
if($Pictures){$jobs+='theatre'}
foreach($job in $jobs){
    $log="$w/Logs/$job.log"
    if($job -eq 'perform'){
        & $py -u "$PSScriptRoot/perform.py" *> $log
    } else {
        $prms=@('--background','--factory-startup','-t','8')
        if($job -eq 'player'){$prms+="$env:DN_R6/Author/DrownedNun_R6.blend"}
        if($job -in @('export','theatre')){$prms+="$w/Stage.blend"}
        $prms+=@('--python-exit-code','1','--python',"$PSScriptRoot/$job.py",'--',$w)
        if($job -eq 'theatre'){$prms+=@('Hit,856,0,60,3,9,R7','Push,896,0,84,3,9,R7','Stun,844,0,192,3,9,R7','Death,920,0,216,3,10,R7')}
        & $Blender @prms *> $log
    }
    if($LASTEXITCODE){Get-Content $log -Tail 12;throw "Stopped in $job"}
}
if($Pictures){
    Copy-Item -LiteralPath "$PSScriptRoot/Index.html" -Destination "$w/Review/Index.html"
    $basePython=((Get-Content "$Root/env/drape/pyvenv.cfg") | Where-Object {$_ -like 'home = *'} |Select-Object -First 1) -replace '^home = ',''
    $enc=& (Join-Path $basePython 'python.exe') -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'
    & $py -u "$PSScriptRoot/film.py" $enc
    if($LASTEXITCODE){throw 'Film encode failed'}
}
Write-Output $w
