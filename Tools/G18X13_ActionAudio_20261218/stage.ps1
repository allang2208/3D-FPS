$Task="install"
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root 'Work/G18X13_ActionAudio_20261218'
$stage='F:/FPSGAMEData/ArtProduction/G18X13_ActionAudio_20261218/Stage'
$project=Join-Path $stage 'G18X13ActionAudio.uproject'
if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -like '*G18X13ActionAudio.uproject*'}){throw 'Audio stage busy'}
New-Item -ItemType Directory -Path "$stage/Config","$stage/Content" -Force|Out-Null
@{FileVersion=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $project -Encoding utf8
$env:FPSGAME_AUDIO_IMPORT_SPEC="$work/spec.json"
$env:FPSGAME_AUDIO_IMPORT_RECEIPT="$work/ue_import.json"
$script=Join-Path $root 'Tools/AudioPipeline/import_audio_ue.py'
$log="$work/$Task.log"
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-run=pythonscript',"-script=$script")
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/${Task}_console.log"
$result=$LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|FPSGAME_AUDIO_IMPORTED'|Select-Object -Last 14|ForEach-Object {$_.Line}
exit $result
