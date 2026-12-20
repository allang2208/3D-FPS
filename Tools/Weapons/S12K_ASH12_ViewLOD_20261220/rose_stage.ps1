param([string]$Task="readback")
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$work=Join-Path $root 'Work/S12K_ASH12_ViewLOD_20261220'
$stage='F:/FPSGAMEData/ArtProduction/S12K_ASH12_ViewLOD_20261220/RoseStage'
$project=Join-Path $stage 'RoseProtected.uproject'
if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -like '*RoseProtected.uproject*'}){throw 'PistolNetClose stage busy'}
New-Item -ItemType Directory -Path "$stage/Config","$stage/Content" -Force|Out-Null
@{FileVersion=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true},@{Name='GeometryScripting';Enabled=$true})}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $project -Encoding utf8
$env:VIEW_JOB=$work
$env:VIEW_STAGE=$stage
$env:VIEW_STEP=$Task
$script=Join-Path $PSScriptRoot "author.py"
$log="$work/$Task.log"
$options=@($project,'-unattended','-nop4','-nosound','-NoSaveConfig','-nosplash','-noautosave','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-NoShaderCompile','-run=pythonscript',"-script=$script")
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/${Task}_console.log"
$result=$LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|VIEW_LOD'|Select-Object -Last 14|ForEach-Object {$_.Line}
exit $result
