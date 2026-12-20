param([ValidateSet("read_skin","sample")][string]$Stage)
$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/ASH12_Oden_Game_20261218/SupportR2'
$gate=[Threading.Mutex]::new($false,"Local\CodexUeMcp-Port-8000")
$held=$false
try{
 while($true){
  try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
  $proc=@(Get-CimInstance Win32_Process | Where-Object {($_.Name -eq 'UnrealEditor-Cmd.exe' -and $_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME\.uproject') -or $_.Name -in @('UnrealBuildTool.exe','cl.exe','link.exe') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool')})
  if(!$proc.Count){break}
  $gate.ReleaseMutex()
  $held=$false

  Start-Sleep -Seconds 6
 }
 $script="$PSScriptRoot/$Stage.py"
 & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' "$root/FPSGAME.uproject" -run=pythonscript "-script=$script" -unattended -nop4 -nosplash -nosound -nullrhi "-abslog=$work/$Stage.log" *> "$work/$Stage.stdout.txt"
 $rc=$LASTEXITCODE
 Select-String -Path "$work/$Stage.log" -Pattern 'ODEN_|LogPython: Error|Fatal error|LogInit: Display: Success' | Select-Object -Last 17 | ForEach-Object {$_.Line}
 if($rc -ne 0){throw "UE exit $rc"}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
