param([ValidateSet('Build','Read','Published','Final')][string]$Stage='Build',[string]$Data='F:/FPSGAMEData',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$uproject=Join-Path $project 'FPSGAME.uproject'
$env:DN_BATCH="$Data/ArtProduction/DrownedNun/20261222-CloseoutR15"
$env:DN_REVIEW="$Data/ArtReviews/HedgeMaze/20261222-DrownedNun-WardR14"
$env:DN_STAGE=$Stage
$env:DN_SCRIPT=$PSScriptRoot
New-Item -ItemType Directory -Path $env:DN_BATCH -Force | Out-Null
$log=Join-Path $env:DN_BATCH ("$Stage-"+(Get-Date -Format 'HHmmss')+".log")
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
 try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
 $active=Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }
 if ($active) {throw 'Active FPSGAME editor. Leave its loaded state intact.'}
 while ($true) {
   $busy=Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME\.uproject') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') }
   if (!$busy) {break}
   Start-Sleep -Seconds 4
 }
 if(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }){throw 'Editor reopened during queue. Keep its session intact.'}
 Write-Host "DrownedNun $Stage $log"
 if ($Stage -eq 'Build') {
   & "$Engine/Build/BatchFiles/Build.bat" FPSGAMEEditor Win64 Development "-Project=$uproject" -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=5 "-Log=$log"
 } else {
   $entry='assets.py'
   $flags=@('-NullRHI','-NoShaderCompile','-NoAssetRegistryCacheWrite')

   $argsUE=@($uproject)+$flags+@('-unattended','-nop4','-nosplash','-nosound','-NoAutoSDK','-NoLiveCoding','-NoTurnkey','-Multiprocess','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',"-LocalDataCachePath=$Data/Caches/DerivedDataCache","-ZenDataPath=$Data/Caches/DerivedDataCache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT","-abslog=$log",'-run=pythonscript',"-script=$PSScriptRoot/$entry")
   & "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" @argsUE *> "$log.stdout.txt"
   if ($LASTEXITCODE -ne 0 -or !(Select-String -LiteralPath $log -SimpleMatch 'DNR15_COMPLETE' -Quiet)) {
     Select-String -Path $log -Pattern 'LogPython: Error|LogPython: Warning|Fatal error|Assertion failed|Error:.*DN_' |Select-Object -Last 12
     throw "DrownedNun $Stage unfinished $log"
   }
 }
 if ($LASTEXITCODE -ne 0) {throw "DrownedNun $Stage failed $LASTEXITCODE"}
} finally {
 if ($held){$gate.ReleaseMutex()}
 $gate.Dispose()
}
