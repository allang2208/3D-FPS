param([string]$Run=('NunR9-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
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
$env:DN_R8="$env:DN_BASE/Attacks_R8";$env:DN_R7="$env:DN_BASE/Reactions_R7";$env:DN_R6="$env:DN_BASE/Chalice_R6";$env:PYTHONPATH="$PSScriptRoot;$PSScriptRoot/../DrownedNunR8;$PSScriptRoot/../DrownedNunR7;$PSScriptRoot/../DrownedNunR6";$env:PYTHONUTF8='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='3';$env:OMP_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"

foreach($item in 'Grasp.json','Drive.npz','FX_Drive.npz'){
    Copy-Item -LiteralPath "$env:DN_R8/Author/$item" -Destination "$w/Author/$item"
}
$jobs=@('attack','player','flowfield','fountain','export')
if($Pictures){$jobs+=@('reviewWater','theatre')}
foreach($job in $jobs){
    $log="$w/Logs/$job.log"
    if($job -in @('attack','flowfield')){
        & $py -u "$PSScriptRoot/$job.py" *> $log
    } else {
        $prms=@('--background','--factory-startup','-t','8')
        if($job -eq 'player'){$prms+="$env:DN_R7/Author/DrownedNun_R7.blend"}
        $scriptName=$job
        if($job -eq 'fountain'){$prms+="$w/Native.blend"}
        if($job -in @('reviewWater','export')){$prms+="$w/Game.blend"}
        if($job -eq 'reviewWater'){$scriptName='fountain'}
        if($job -eq 'theatre'){$prms+="$w/Stage.blend"}
        $prms+=@('--python-exit-code','1','--python',"$PSScriptRoot/$scriptName.py",'--',$w)
        if($job -eq 'reviewWater'){$prms+='--review'}
        if($job -eq 'theatre'){$prms+=@('Crescent,788,0,144,3,10,R9','Votive,748,0,240,3,10,R9')}
        & $Blender @prms *> $log
    }
    if($LASTEXITCODE){Get-Content $log -Tail 12;throw "Stopped in $job"}
}
if($Pictures){
    & $py -u "$PSScriptRoot/review.py"
    if($LASTEXITCODE){throw 'Review page failed'}
    $basePython=((Get-Content "$Root/env/drape/pyvenv.cfg") | Where-Object {$_ -like 'home = *'} |Select-Object -First 1) -replace '^home = ',''
    $enc=& (Join-Path $basePython 'python.exe') -c 'import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())'
    & $py -u "$PSScriptRoot/film.py" $enc
    if($LASTEXITCODE){throw 'Film encode failed'}
}
Write-Output $w
