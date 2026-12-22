param([ValidateSet('Import','Build','Physics','Readback')][string]$Stage='Build',[string]$Data='F:/FPSGAMEData',[string]$Engine='E:/Program Files (x86)/UE_5.8/Engine')
$ErrorActionPreference='Stop'
$project=(Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$uproject=Join-Path $project 'FPSGAME.uproject'
$env:BRIAR_SRC="$Data/ArtProduction/SourceAssets/Monsters/BriarHood"
$env:BRIAR_BATCH="$Data/ArtProduction/BriarHood/20261221-GameR5"
$env:BRIAR_PHYSICS=if ($Stage -eq 'Physics') {'1'} else {'0'}
New-Item -ItemType Directory -Path $env:BRIAR_BATCH -Force | Out-Null
$log=Join-Path $env:BRIAR_BATCH ("$Stage-"+(Get-Date -Format 'HHmmss')+".log")
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try {
 try {$held=$gate.WaitOne()} catch [Threading.AbandonedMutexException] {$held=$true}
 $active=Get-CimInstance Win32_Process | Where-Object { $_.Name -eq 'UnrealEditor.exe' -and $_.CommandLine -match 'FPSGAME' }
 if ($active) {throw 'Active FPSGAME editor. Leave its loaded state intact.'}
 while ($true) {
   $busy=Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'FPSGAME.uproject') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') }
   if (!$busy) {break}
   Start-Sleep -Seconds 4
 }
 Write-Host "BriarHood $Stage $log"
 if ($Stage -eq 'Build') {
   & "$Engine/Build/BatchFiles/Build.bat" FPSGAMEEditor Win64 Development "-Project=$uproject" -NoHotReload -NoHotReloadFromIDE -MaxParallelActions=5 "-Log=$log"
 } else {
   $entry=if($Stage -eq 'Readback'){'read_game.py'}else{'import_game.py'}
   $argsUE=@($uproject,'-NullRHI','-unattended','-nop4','-nosplash','-nosound','-NoAutoSDK','-NoLiveCoding','-NoTurnkey','-Multiprocess','-NoZenAutoLaunch','-ddc=InstalledNoZenLocalFallback',"-LocalDataCachePath=$Data/Caches/DerivedDataCache","-ZenDataPath=$Data/Caches/DerivedDataCache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$Data/Caches/DerivedDataCache/VT","-abslog=$log",'-run=pythonscript',"-script=$PSScriptRoot/$entry")
   & "$Engine/Binaries/Win64/UnrealEditor-Cmd.exe" @argsUE *> "$log.stdout.txt"
   if ($LASTEXITCODE -ne 0) {Get-Content -LiteralPath "$log.stdout.txt" -Tail 40}
 }
 if ($LASTEXITCODE -ne 0) {throw "BriarHood $Stage failed $LASTEXITCODE"}
} finally {
 if ($held){$gate.ReleaseMutex()}
 $gate.Dispose()
}
