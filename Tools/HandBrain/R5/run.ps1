param([ValidateSet('install','audit')][string]$Mode='audit')
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$uproject=Join-Path $root 'FPSGAME.uproject'
$cmd='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$batch='F:/FPSGAMEData/ArtProduction/HandBrain/SealR5_20261226'
$work=Join-Path $root 'Work/HandBrainR5'
$env:HB_R5_BATCH=$batch
$env:TEMP=Join-Path $work 'Temp'
$env:TMP=$env:TEMP
$env:HB_R5_TAKE=$Mode
foreach($p in @($batch,$env:TEMP,"$work/AuditUser")){New-Item -ItemType Directory -Force -Path $p | Out-Null}
$stamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$log=Join-Path $batch "$Mode-$stamp.log"
$common=@('-unattended','-nop4','-nosound','-NoLiveCoding','-NoAutoCompile','-NoCompile','-NoShaderWorkerCrashReports','-AssetGatherAll=false',
    '-NoPythonPipInstall','-NoAssetRegistryCacheWrite','-NoAutoSDK','-NoTurnkey','-Multiprocess','-NoSplash',
    '-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache',
    "-abslog=$log",'-stdout','-FullStdOutLogOutput')
if($Mode -eq 'install'){
    foreach($p in (Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'")){
        if(!$p.CommandLine -or $p.CommandLine -match 'HandBrain' -or ($p.Name -eq 'UnrealEditor.exe' -and $p.CommandLine.Replace('/','\') -like "*$uproject*")){throw 'Editor or HandBrain occupied'}
    }
    $backup=Join-Path $batch 'Before'
    New-Item -ItemType Directory -Path $backup -Force | Out-Null
    if(!(Test-Path -LiteralPath "$backup/BP_HandBrain.uasset")){
        Copy-Item -LiteralPath "$root/Content/Monsters/HandBrain/BP_HandBrain.uasset" -Destination "$backup/BP_HandBrain.uasset"
    }
    $flags=@('-run=pythonscript',"-script=$PSScriptRoot/install.py",'-nullrhi','-NoShaderCompile')
}elseif($Mode -eq 'audit'){
    $flags=@('-run=HandBrainSealAudit',"-UserDir=$work/AuditUser",'-nullrhi','-NoShaderCompile','-NoSaveConfig')
}
Write-Output "HB5_LOG $log"
& $cmd $uproject @flags @common | Where-Object {$_ -match 'HB5_|LogPython: Error|Fatal error|LogWindows: Error|LogInit: Display: (Success|Failure)|Failed to compile Material(.+HandBrain|.+HB5)'}
exit $LASTEXITCODE
