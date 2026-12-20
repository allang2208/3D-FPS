$ErrorActionPreference="Stop"
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work=Join-Path $root 'Work/ASH12_Oden_Game_20261218/ShotAudio'
$art=if($env:FPS_WEAPON_ART){$env:FPS_WEAPON_ART}else{'F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'}
$target=Join-Path $art 'ASH12_Oden_20261218/Shots_R1'
New-Item -ItemType Directory -Path "$target/Waves" -Force | Out-Null
$master=Get-Content "$work/master.json" -Raw |ConvertFrom-Json
$names=@('master.json')+@($master.waves|ForEach-Object {"Waves/$($_.asset).wav"})
foreach($name in $names){
 $source=Join-Path $work $name
 $dest=Join-Path $target $name
 if(Test-Path -LiteralPath $dest){
  if((Get-FileHash -LiteralPath $source).Hash -ne (Get-FileHash -LiteralPath $dest).Hash){throw "Different source at $dest"}
 }else{[IO.File]::Copy($source,$dest,$false)}
}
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
 if ((Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe'" | Where-Object {$_.CommandLine -match 'FPSGAME\.uproject'})) {
    throw 'Use the active editor batch bridge to publish.'
 }
 $Stage="import_shots"
 $script="$PSScriptRoot/$Stage.py"
 & 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' "$root/FPSGAME.uproject" -run=pythonscript "-script=$script" -unattended -nop4 -nosplash -nosound -nullrhi "-abslog=$work/$Stage.log" *> "$work/$Stage.stdout.txt"
 $rc=$LASTEXITCODE
 Select-String -Path "$work/$Stage.log" -Pattern 'ODEN_|LogPython: Error|Fatal error|LogInit: Display: Success' | Select-Object -Last 17 | ForEach-Object {$_.Line}
 if($rc -ne 0 -or !(Test-Path "$work/saved.json")){throw "UE import did not finish, exit $rc"}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
