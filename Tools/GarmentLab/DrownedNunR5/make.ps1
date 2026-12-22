param(
 [string]$Run=('NunBind-'+(Get-Date -Format 'yyyyMMdd-HHmmss-fff')),
 [string]$Root='D:/FPS3D/_tools/GarmentLab',
 [string]$Source='F:/FPSGAMEData/ArtProduction/SourceAssets',
 [string]$Blender='E:/Program Files/Blender Foundation/Blender 5.1/blender.exe',[string]$LowSource='')
$ErrorActionPreference='Stop'
if($Run -notmatch '^[a-zA-Z0-9_-]+$'){throw 'Use a simple batch name'}
$project=(Resolve-Path "$PSScriptRoot/../../..").Path.Replace('\','/')
$work="$project/Work/GarmentLab/DrownedNun/$Run"
if(Test-Path -LiteralPath $work){throw "Choose a new batch, existing source protected $work"}
foreach($part in 'Author','Maps','Logs','Export'){New-Item -ItemType Directory -Path "$work/$part" -Force |Out-Null}
$env:DN_WORK=$work
$env:DN_BASE="$Source/Monsters/DrownedNun"
$env:GARMENTLAB=$Root
$env:TMP=$env:TEMP="$Root/tmp"
$env:PYTHONPATH=$PSScriptRoot
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONNOUSERSITE='1'
$env:OPENBLAS_NUM_THREADS='3'
$env:OMP_NUM_THREADS='3'
$py="$Root/env/drape/Scripts/python.exe"
$env:DN_LOW=if($LowSource){(Resolve-Path -LiteralPath $LowSource).Path}else{"$env:DN_BASE/Garment_R4"}
$base="$env:DN_LOW/Author/DrownedNun_R4.blend"
foreach($job in 'pattern','bind','rig','finish','material','export'){
    $log="$work/Logs/$job.log"
    Write-Output "DrownedNun $job"
    if($job -in @('bind','finish')){
        & $py -u "$PSScriptRoot/$job.py" *> $log
    } else {
        $inputScene=if($job -in @('pattern','rig')){$base}else{"$work/Bound.blend"}
        & $Blender --background --factory-startup -t 6 $inputScene --python-exit-code 1 --python "$PSScriptRoot/$job.py" -- $work *> $log
    }
    if($LASTEXITCODE){Get-Content $log -Tail 12;throw "Production halted in $job"}
}
Write-Output $work
