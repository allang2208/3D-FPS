param([ValidateSet('Fit','Final')][string]$Stage='Fit',[string]$Data='F:/FPSGAMEData',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'
$env:DN_BATCH="$Data/ArtProduction/DrownedNun/20261222-CloseoutR15"
$env:DN_STAGE=$Stage
$env:DN_SCRIPT=$PSScriptRoot
$receipt=Get-Content -LiteralPath "$env:DN_BATCH/peer.json" -Raw|ConvertFrom-Json
$project=$receipt.host
if($project -ne "$env:DN_BATCH/Peers/FPSGAME" -or (Get-FileHash "$project/Binaries/Win64/UnrealEditor-FPSGAME.dll").Hash -ne $receipt.module){throw 'Unexpected private host'}
foreach($name in 'DrownedNun','BriarHood'){if((Get-Item "$project/Content/Monsters/$name").LinkType){throw 'Require physical copies'}}
$uproject="$project/FPSGAME.uproject"
$log=Join-Path $env:DN_BATCH ("$Stage-"+(Get-Date -Format 'HHmmss')+".log")
Write-Output "Isolated $log"
   $entry='assets.py'
   $flags=@('-NullRHI','-NoShaderCompile')

   $argsUE=@($uproject)+$flags+@('-unattended','-nop4','-nosplash','-nosound','-NoAutoSDK','-NoLiveCoding','-NoTurnkey','-Multiprocess','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',"-LocalDataCachePath=$Data/Caches/DerivedDataCache","-ZenDataPath=$Data/Caches/DerivedDataCache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT","-abslog=$log",'-run=pythonscript',"-script=$PSScriptRoot/$entry")
   & "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" @argsUE *> "$log.stdout.txt"
   if ($LASTEXITCODE -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'DNR15_COMPLETE' -Quiet)) {
     Select-String -Path $log -Pattern 'LogPython: Error|LogPython: Warning|Fatal error|Assertion failed|Error:.*DN_' |Select-Object -Last 12
     throw "DrownedNun $Stage unfinished $log"
   }
