param([Parameter(Mandatory=$true)][string]$ScriptName,[ValidateRange(1,3600)][int]$QueueWaitSeconds=180)
$ErrorActionPreference='Stop'
$stockProject=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$stockScript=Join-Path $PSScriptRoot $ScriptName
$stockStamp=Get-Date -Format 'yyyyMMdd-HHmmss'
$stockOutput=Join-Path $stockProject "SourceAssets/LegendaryStock20261006/Integration/$ScriptName-$stockStamp.txt"
[IO.Directory]::CreateDirectory((Split-Path -Parent $stockOutput)) | Out-Null
$stockProjectPattern=[regex]::Escape($stockProject).Replace('\\','[\\/]')+'[\\/]FPSGAME\.uproject'
$stockEditors=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object {[string]::IsNullOrWhiteSpace($_.CommandLine) -or $_.CommandLine -match $stockProjectPattern})
if($stockEditors.Count){
 & (Join-Path $stockProject 'Tools/AssetPipeline/mcp_call_codex.ps1') -PythonScript $stockScript -QueueWaitSeconds $QueueWaitSeconds -OutputFile $stockOutput -MaxOutputChars 3000
 exit $LASTEXITCODE
}
$stockDeadline=(Get-Date).AddSeconds($QueueWaitSeconds)
$stockGate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000');$stockHeld=$false
try {
 while(-not $stockHeld){
  $rem=[int][Math]::Ceiling(($stockDeadline - (Get-Date)).TotalSeconds)
  if($rem -le 0){throw 'UE authoring batch busy; no commandlet started.'}
  try {$stockHeld=$stockGate.WaitOne([TimeSpan]::FromSeconds([Math]::Min(10,$rem)))} catch [Threading.AbandonedMutexException] {$stockHeld=$true}
 }
 while($true){
  $stockEditorsNow=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object {[string]::IsNullOrWhiteSpace($_.CommandLine) -or $_.CommandLine -match $stockProjectPattern})
  if($stockEditorsNow.Count){
   $stockGate.ReleaseMutex();$stockHeld=$false
   & (Join-Path $stockProject 'Tools/AssetPipeline/mcp_call_codex.ps1') -PythonScript $stockScript -QueueWaitSeconds $QueueWaitSeconds -OutputFile $stockOutput -MaxOutputChars 3000
   exit $LASTEXITCODE
  }
  $stockCmds=@(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {[string]::IsNullOrWhiteSpace($_.CommandLine) -or $_.CommandLine -match $stockProjectPattern})
  if(-not $stockCmds.Count){break}
  if((Get-Date) -ge $stockDeadline){throw 'Another FPSGAME commandlet remained active past QueueWaitSeconds.'}
  Start-Sleep -Seconds 3
 }
 $stockLog=$stockOutput+'.log'
 & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' (Join-Path $stockProject 'FPSGAME.uproject') -run=pythonscript "-script=$stockScript" -NullRHI -unattended -nop4 -nosplash -nosound -Multiprocess -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache -ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen -ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT -ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False -ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False "-abslog=$stockLog" *> $stockOutput
 if($LASTEXITCODE -ne 0){Get-Content -LiteralPath $stockOutput -Tail 18;throw "Asset stage failed: $stockLog"}
 Write-Output "TACTICAL_STOCK_STAGE_COMPLETE $stockLog"
} finally {if($stockHeld){$stockGate.ReleaseMutex()};$stockGate.Dispose()}
