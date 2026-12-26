param([ValidateSet('assets','audit','render')][string]$Mode='assets',[switch]$PeerCopy)
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$project="$root/FPSGAME.uproject"
if($PeerCopy){$project="$root/Work/HandBrainCloseout/Peers/FPSGAME.uproject"}
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/Closeout_20261226'
$env:TEMP="$root/Work/HandBrainCloseout/Temp"
$env:TMP=$env:TEMP
$userDir="$root/Work/HandBrainCloseout/AuditUser"
New-Item -ItemType Directory -Force -Path $batch,$env:TEMP,$userDir|Out-Null

if($Mode -eq 'assets'){
    $argsUE=@('-run=pythonscript',"-script=$PSScriptRoot/assets.py",'-nullrhi','-NoShaderCompile')
}elseif($Mode -eq 'render'){
    $argsUE=@('/Engine/Maps/Entry','-run=pythonscript',"-script=$PSScriptRoot/render.py",'-d3d12','-RenderOffscreen','-AllowCommandletRendering','-NoScreenMessages',"-UserDir=$userDir")
}else{
    $argsUE=@('-run=HandBrainSealAudit',"-UserDir=$userDir",'-nullrhi','-NoShaderCompile','-NoSaveConfig')
}
$log=Join-Path $batch "$Mode-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
$argsUE+=@(
 '-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile','-NoShaderWorkerCrashReports','-AssetGatherAll=false',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash',
 '-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
 '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
 "-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $cmd $project @argsUE |Where-Object {$_ -match 'HBC_|HB9LIVE |HB9_DEPTH |HB5_AUDIT |LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
