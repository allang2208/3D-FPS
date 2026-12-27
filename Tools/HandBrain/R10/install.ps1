$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/SigilR10_20261227'
$command='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$env:TEMP="$root/Work/HandBrainR10/Temp"
$env:TMP=$env:TEMP
$profileDir="$root/Work/HandBrainR10/Import"
New-Item -ItemType Directory -Path $batch,$env:TEMP,$profileDir -Force | Out-Null
$before="$batch/Before/Content/Monsters/HandBrain/BP_HandBrain.uasset"
if(!(Test-Path -LiteralPath $before)){throw 'Missing BP recovery copy'}
foreach($p in Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"){
    if(!$p.CommandLine -or $p.CommandLine -match 'HandBrain' -or ($p.Name -eq 'UnrealEditor.exe' -and $p.CommandLine.Replace('\','/') -like '*FPSGAME/FPSGAME.uproject*')){throw 'HandBrain or main editor busy'}
}
$log="$batch/install-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
$opts=@('-run=pythonscript',"-script=$PSScriptRoot/install.py",'-nullrhi','-NoShaderCompile',
 '-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile','-NoShaderWorkerCrashReports','-AssetGatherAll=false',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash','-NoSaveConfig',
 '-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
 '-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT',
 "-UserDir=$profileDir","-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $command "$root/FPSGAME.uproject" @opts |Where-Object {$_ -match 'HB10 |LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
