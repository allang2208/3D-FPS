param([ValidateSet('install','audit','capture')][string]$Mode='audit')
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$project="$root/FPSGAME.uproject"
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/R9Live_20261226'
$env:TEMP="$root/Work/HandBrainR9Live/Temp"
$env:TMP=$env:TEMP
$userDir="$root/Work/HandBrainR9Live/AuditUser"
New-Item -ItemType Directory -Force -Path $batch,$env:TEMP,$userDir|Out-Null
if($Mode -eq 'install'){
    foreach($p in Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"){
        if(!$p.CommandLine -or $p.CommandLine -match 'HandBrain' -or ($p.Name -eq 'UnrealEditor.exe' -and $p.CommandLine.Replace('\','/') -like '*FPSGAME/FPSGAME.uproject*')){throw 'Active HandBrain writer or main editor'}
    }
    $argsUE=@('-run=pythonscript',"-script=$PSScriptRoot/install.py",'-nullrhi','-NoShaderCompile')
}elseif($Mode -eq 'audit'){
    $argsUE=@('-run=HandBrainSealAudit',"-UserDir=$userDir",'-nullrhi','-NoShaderCompile','-NoSaveConfig')
}else{
    $argsUE=@('/Engine/Maps/Entry','-run=pythonscript',"-script=$PSScriptRoot/capture.py",'-d3d12','-RenderOffscreen','-AllowCommandletRendering','-NoScreenMessages')
}
$log=Join-Path $batch "$Mode-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
$argsUE+=@(
 '-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile','-NoShaderWorkerCrashReports','-AssetGatherAll=false',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash',
 '-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
 '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
 "-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $cmd $project @argsUE |Where-Object {$_ -match 'HB9LIVE |HB9_DEPTH |HB5_AUDIT |LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
