$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root 'Work/PitViperV2_20261218'
$stage='F:/FPSGAMEData/ArtProduction/PitViperV2_20261218/Stage'
$project=Join-Path $stage 'ViperII.uproject'
if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -like '*ViperII.uproject*'}){throw 'Viper II stage busy'}
New-Item -ItemType Directory -Path "$stage/Config","$stage/Content" -Force|Out-Null
@{FileVersion=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $project -Encoding utf8
& 'python.exe' -B -X utf8 "$PSScriptRoot/stage_inputs.py"
if($LASTEXITCODE -ne 0){throw 'Stage input conflict'}
$script=Join-Path $PSScriptRoot 'import_ue.py'
$log="$work/import.log"
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-run=pythonscript',"-script=$script")
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/import_console.log"
$result=$LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|PV2_SAVED'|Select-Object -Last 14|ForEach-Object {$_.Line}
exit $result
