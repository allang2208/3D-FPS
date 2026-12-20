param([ValidateSet('repair_receiver_sm6','compile_receiver_sm6')][string]$Stage)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))

$work=Join-Path $root 'Work/S12K_GripR2_20261219/Game07/ReceiverSM6'
New-Item -ItemType Directory -Path $work -Force | Out-Null
$env:S12K_WORK=$work
$env:S12K_ROOT=$root
$env:S12K_TOOLS=$PSScriptRoot
$env:S12K_ART='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Game07'
$env:S12K_R3='F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07'
$hostDir='F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Game07/ReceiverSM6/Native'

$project=Join-Path $hostDir 'FPSGAME.uproject'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" |Where-Object {$_.CommandLine -like '*S12K_GripR2_20261219*Native*FPSGAME.uproject*'}){throw 'S12K authoring host busy'}
New-Item -ItemType Directory -Path "$hostDir/Config","$hostDir/Content/Weapons/Saiga12K" -Force|Out-Null
if(!(Test-Path $project)){Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $project}
foreach($d in @('Binaries','Plugins','Shaders','Source')){
 if(!(Test-Path "$hostDir/$d")){New-Item -ItemType Junction -Path "$hostDir/$d" -Target "$root/$d"|Out-Null}
}
$featureRow=Get-Content "$root/Config/DefaultGame.ini" |Where-Object { $_ -like '*PrimaryAssetType="GameFeatureData"*' }
@('[/Script/Engine.AssetManagerSettings]',$featureRow)|Set-Content "$hostDir/Config/DefaultGame.ini" -Encoding utf8
$dependencies=@('Weapons/WeaponSurface')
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
if ($Stage -eq 'compile_receiver_sm6') {$options=@($options|Where-Object {$_ -ne '-nullrhi'})+@('-RenderOffscreen','-AllowCommandletRendering','-d3d12','-sm6')}
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/$Stage.stdout.txt"
$rc=$LASTEXITCODE
Select-String -Path $log -Pattern 'S12K_MATERIAL|S12K_COMPILE|Failed to compile Material|R2_INPUT|S12K_SAVED|LONG_GUN_SAMPLE|LogPython: Error|Fatal error|LogInit: Display: Success|LogInit: Display:.*Error:'|Select-Object -Last 12|ForEach-Object {$_.Line}
exit $rc
