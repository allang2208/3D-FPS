param([ValidateSet('read','build','remove','all')][string]$Mode='all')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$work=Join-Path $root 'Work/ResonancePose_20261220/Game_R2'
$gate=[Threading.Mutex]::new($false,"Local\CodexUeMcp-Port-8000")
$held=$false
try {
 while ($true){
  try{$held=$gate.WaitOne()}catch [Threading.AbandonedMutexException]{$held=$true}
  $busy=@(Get-CimInstance Win32_Process -Filter "Name LIKE 'UnrealEditor%'" | Where-Object { $_.CommandLine -match 'D:[/\\]FPS3D[/\\]FPSGAME[/\\]FPSGAME\.uproject'})
  if(!$busy.Count){break}
  if($busy | Where-Object {$_.Name -eq 'UnrealEditor.exe'}){Write-Output 'Waiting on FPSGAME editor'}
  $gate.ReleaseMutex();$held=$false;Start-Sleep -Seconds 5
 }
   & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' "$root/FPSGAME.uproject" -run=pythonscript "-script=$PSScriptRoot/motion.py" -unattended -nop4 -nosplash -nosound -NoShaderCompile -NoLiveCoding -NoAutoSave -nullrhi "-abslog=$work/motion.log" *> "$work/motion.stdout.txt"
   if($LASTEXITCODE){throw "UE exit $LASTEXITCODE"}
   if(!(Select-String -LiteralPath "$work/motion.log" -Pattern 'RS_MOTION_DONE' -Quiet)){throw "No command response"}
} finally {if($held){$gate.ReleaseMutex()};$gate.Dispose()}
