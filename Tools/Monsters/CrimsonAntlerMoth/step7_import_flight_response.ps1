param([switch]$ContactR5)
$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$batch='F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR4_20261227'
$work="$base/Work/CrimsonAntlerMothFlightR4"
if($ContactR5){
    $batch='F:/FPSGAMEData/ArtProduction/CrimsonAntlerMoth/FlightR5_20261227'
    $work="$base/Work/CrimsonAntlerMothPreviewR5"
}
$env:FPSGAME_MOTH_FLIGHT_BATCH=$batch
$env:MOTH_CONTACT_ONLY=if($ContactR5){'1'}else{'0'}
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$env:TEMP="$work/Temp";$env:TMP=$env:TEMP
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$user="$work/Import"
foreach($d in ($env:TEMP,"$user/Intermediate",$batch)){[void][IO.Directory]::CreateDirectory($d)}
if(!(Test-Path -LiteralPath "$user/Intermediate/CachedAssetRegistry") -and (Test-Path -LiteralPath "$base/Intermediate/CachedAssetRegistry")){
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistry" -Destination "$user/Intermediate" -Recurse
 Copy-Item -LiteralPath "$base/Intermediate/CachedAssetRegistryDiscovery.bin" -Destination "$user/Intermediate"
}
$deadline=(Get-Date).AddMinutes(15)
while($true){
 $os=Get-CimInstance Win32_OperatingSystem
 if($os.FreeVirtualMemory -gt 11700000 -and $os.FreePhysicalMemory -gt 1580000){break}
 if((Get-Date) -gt $deadline){throw 'Editor import needs memory'}
 Start-Sleep -Seconds 6
}
foreach($p in Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"){
 if(!$p.CommandLine -or $p.CommandLine -match 'CrimsonAntlerMoth' -or ($p.Name -eq 'UnrealEditor.exe' -and $p.CommandLine.Replace('\','/') -like '*FPSGAME/FPSGAME.uproject*')){throw 'Asset in use'}
}
$log="$batch/import-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"
$us=@('-run=pythonscript',"-script=$PSScriptRoot/step7_import_flight_response_ue5.py",'-nullrhi','-NoShaderCompile','-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile',
 '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash','-AssetGatherAll=false','-NoSaveConfig','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',
 "-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT","-UserDir=$user","-abslog=$log",'-stdout','-FullStdOutLogOutput')
Write-Output $log
& $cmd "$base/FPSGAME.uproject" @us |Where-Object {$_ -match 'MOTH_R[45]_|LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)'}
exit $LASTEXITCODE
