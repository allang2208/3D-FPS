param([ValidateSet("rigs","publish","sample")][string]$Stage)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$work=Join-Path $root 'Work/M16A2_MW19_20261218/GameR1'
$env:M16_WORK=$work
$hostDir='F:/FPSGAMEData/ArtProduction/M16A2_MW19_20261218/Game_R1/Native'
$project=Join-Path $hostDir 'FPSGAME.uproject'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" |Where-Object {$_.CommandLine -like '*M16A2_MW19_20261218*Native*FPSGAME.uproject*'}){throw 'M16 authoring host busy'}
New-Item -ItemType Directory -Path "$hostDir/Config","$hostDir/Content/Weapons/M16A2" -Force|Out-Null
if(!(Test-Path $project)){Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $project}
foreach($d in @('Binaries','Plugins','Shaders','Source')){
 if(!(Test-Path "$hostDir/$d")){New-Item -ItemType Junction -Path "$hostDir/$d" -Target "$root/$d"|Out-Null}
}
$featureRow=Get-Content "$root/Config/DefaultGame.ini" |Where-Object { $_ -like '*PrimaryAssetType="GameFeatureData"*' }
@('[/Script/Engine.AssetManagerSettings]',$featureRow)|Set-Content "$hostDir/Config/DefaultGame.ini" -Encoding utf8
$dependencies=@('Weapons/M16A2/Gameplay20260919','Weapons/M16A2/DawnVerdict_20261214','Weapons/M16A2/AstralOrrery_20261215','Weapons/M16A2/SurfaceStandard20261001','Weapons/M4InfimaRigV4','Characters/ModularOutfit20260924/BareSkinV9')
foreach($d in $dependencies){
 $link=Join-Path "$hostDir/Content" $d
 $from=Join-Path 'F:/FPSGAMEData/Content' $d
 if(!(Test-Path -LiteralPath $link)){
 New-Item -ItemType Directory -Path (Split-Path $link) -Force|Out-Null
 New-Item -ItemType Junction -Path $link -Target $from|Out-Null
 }}
$dependencies|ConvertTo-Json|Set-Content "$work/readonly.json" -Encoding utf8
$log="$work/$Stage.log"
$script="$PSScriptRoot/$Stage.py"
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoSaveConfig','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-run=pythonscript',"-script=$script")
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/$Stage.stdout.txt"
$rc=$LASTEXITCODE
Select-String -Path $log -Pattern 'M16_RIGS|M16_SAVED|M16_SAMPLE|LogPython: Error|Fatal error|LogInit: Display: Success|LogInit: Display:.*Error:'|Select-Object -Last 12|ForEach-Object {$_.Line}
exit $rc
