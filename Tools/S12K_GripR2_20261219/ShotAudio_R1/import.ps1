$ErrorActionPreference='Stop'
$base=if($env:FPS_ART_PRODUCTION){$env:FPS_ART_PRODUCTION}else{'F:/FPSGAMEData/ArtProduction'}
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$id='S12K_GripR2_20261219/ShotAudio_R1'
$out=Join-Path $base $id
$stage=Join-Path $out 'Native'
$work=Join-Path $root "Work/$id"
$project=Join-Path $stage 'FPSGAME.uproject'
$ue='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$dirs=@("$stage/Config","$stage/Content/Weapons/Saiga12K/Shots_R1",$work)
New-Item -ItemType Directory -Force -Path $dirs|Out-Null
if(!(Test-Path $project)){Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $project}
foreach($d in @('Binaries','Plugins','Shaders','Source')){
    $link=Join-Path $stage $d
    if(!(Test-Path $link)){New-Item -ItemType Junction -Path $link -Target (Join-Path $root $d)|Out-Null}
}
$feature=Get-Content "$root/Config/DefaultGame.ini"|Where-Object {$_ -like '*PrimaryAssetType="GameFeatureData"*'}
@('[/Script/Engine.AssetManagerSettings]',$feature)|Set-Content "$stage/Config/DefaultGame.ini" -Encoding utf8
$params=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoSaveConfig','-NoLiveCoding','-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',"-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT",'-nullrhi',"-abslog=$work/import.log",'-run=pythonscript',"-script=$PSScriptRoot/import_shots.py")
& $ue @params *> "$work/host.txt"
$rc=$LASTEXITCODE
Select-String -Path "$work/import.log" -Pattern 'S12K_SHOTS_SAVED|LogPython: Error|Fatal error|Failed to compile Material|LogInit: Display: Success' | Select-Object -Last 10 |ForEach-Object {$_.Line}
exit $rc
