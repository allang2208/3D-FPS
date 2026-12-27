param([ValidateSet('install','sample')][string]$Mode='install')
$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$batch='F:/FPSGAMEData/ArtProduction/PriestessGuardSet20261222/Stage5Lord/DeathR1_20261227'
$work="$base/Work/PriestessGuardDeathR1"
$env:TEMP="$work/Temp";$env:TMP=$env:TEMP
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$user="$work/UE"
$env:PG_DEATH_WORK=$work
$editor='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
if(!(Test-Path "$user/Intermediate/CachedAssetRegistry")){
 [void][IO.Directory]::CreateDirectory("$user/Intermediate")
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistry" -Destination "$user/Intermediate" -Recurse
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
}
[void][IO.Directory]::CreateDirectory($env:TEMP)
$end=(Get-Date).AddMinutes(14)
do{
 $os=Get-CimInstance Win32_OperatingSystem
 $occupied=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"|Where-Object{
    !$_.CommandLine -or $_.CommandLine -match 'PriestessGuard' -or ($Mode -eq 'install' -and $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine.Replace('\','/') -like '*FPSGAME/FPSGAME.uproject*')
 }
 if(!$occupied -and $os.FreeVirtualMemory -gt 9600000 -and $os.FreePhysicalMemory -gt 1150000){break}
 if((Get-Date) -gt $end){throw 'Memory pressure'}
 Start-Sleep -Seconds 5
}while($true)
$log="$batch/$Mode-$(Get-Date -Format yyyyMMdd-HHmmss).log"
$us=@('-run=pythonscript',"-script=$PSScriptRoot/$Mode.py",'-nullrhi','-NoShaderCompile','-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash','-AssetGatherAll=false','-NoSaveConfig','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',
 "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT","-UserDir=$user","-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $editor "$base/FPSGAME.uproject" @us |Where-Object {$_ -match 'PG_DROP|LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
