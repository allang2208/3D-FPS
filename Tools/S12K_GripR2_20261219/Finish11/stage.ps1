param([ValidateSet('model','materials','shots')][string]$Stage)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))

$work=Join-Path $root 'Work/S12K_GripR2_20261219/Finish11'
New-Item -ItemType Directory -Path $work -Force | Out-Null
$env:S12K_WORK=$work
$env:S12K_ROOT=$root
$env:S12K_TOOLS=$PSScriptRoot
$env:S12K_ART='F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/S12K_GripR2_20261219/Finish11'
$env:S12K_BATCH='F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish11'
$hostDir='F:/FPSGAMEData/ArtProduction/S12K_GripR2_20261219/Finish11/Native'

$project=Join-Path $hostDir 'FPSGAME.uproject'
if (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" |Where-Object {$_.CommandLine -like '*S12K_GripR2_20261219*Native*FPSGAME.uproject*'}){throw 'S12K authoring host busy'}
New-Item -ItemType Directory -Path "$hostDir/Config","$hostDir/Content/Weapons/Saiga12K" -Force|Out-Null
if(!(Test-Path $project)){Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $project}
foreach($d in @('Binaries','Plugins','Shaders','Source')){
 if(!(Test-Path "$hostDir/$d")){New-Item -ItemType Junction -Path "$hostDir/$d" -Target "$root/$d"|Out-Null}
}
$featureRow=Get-Content "$root/Config/DefaultGame.ini" |Where-Object { $_ -like '*PrimaryAssetType="GameFeatureData"*' }
@('[/Script/Engine.AssetManagerSettings]',$featureRow)|Set-Content "$hostDir/Config/DefaultGame.ini" -Encoding utf8
$dependencies=@('Weapons/Saiga12K/AKM_R2','UI/GunsmithWorkbench','Weapons/Saiga12K/Photo07','Weapons/Saiga12K/Detail20261018/Textures','Weapons/Saiga12K/Detail20261018/Materials','Weapons/Saiga12K/Detail20261018/Attachments','Weapons/Saiga12K/Drum20261018','Weapons/WeaponSurface','Weapons/AKMIntegration/SovietFab','Weapons/AKMIntegration/SourceMatched','Weapons/Saiga12K/Closure20261018','Weapons/M4HK416Replica','Weapons/AKMIntegration/SurfaceStandard20261001','Weapons/M4InfimaRigV4','Characters/ModularOutfit20260924/BareSkinV9')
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
$env:S12K_CAPTURE="F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/Stage"
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoSaveConfig','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-run=pythonscript',"-script=$script")

# Compile new S12K shader graphs with the project's actual material platform.
if ($Stage -in @('materials','model','shots')) {$options=@($options|Where-Object {$_ -ne '-nullrhi'})+@('-RenderOffscreen','-AllowCommandletRendering','-d3d12','-sm6')}
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/$Stage.stdout.txt"
$rc=$LASTEXITCODE
Select-String -Path $log -Pattern 'F11_|R2_INPUT|S12K_SAVED|LONG_GUN_SAMPLE|LogPython: Error|Fatal error|LogInit: Display: Success|LogInit: Display:.*Error:'|Select-Object -Last 12|ForEach-Object {$_.Line}
exit $rc
