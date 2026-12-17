$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$work=Join-Path $root 'Work/ASH12RoseLine_RoseFX04_20261217'
New-Item -Path $work -ItemType Directory -Force |Out-Null
$Job='author'
$HostRoot='F:/FPSGAMEData/ArtProduction/ASH12RoseLine_20261215/RoseFX04_20261217/Host'
New-Item -ItemType Directory -Path "$HostRoot/Content","$HostRoot/Config" -Force|Out-Null
@{FileVersion=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})}|ConvertTo-Json -Depth 5| Set-Content "$HostRoot/FPSGAME.uproject" -Encoding utf8
$cfg=Get-Content -LiteralPath "$root/Config/DefaultEngine.ini" -Raw
$sections=[regex]::Matches($cfg,'(?ms)^\[/(?:Script/Engine\.RendererSettings|Script/WindowsTargetPlatform\.WindowsTargetSettings)\].*?(?=^\[|\z)')
$sections.Value+@('[/Script/PythonScriptPlugin.PythonScriptPluginSettings]','bRemoteExecution=False')|Set-Content "$HostRoot/Config/DefaultEngine.ini" -Encoding utf8
$env:ROSE_FX_HOST=[IO.Path]::GetFullPath($HostRoot)
$uproject=Join-Path $env:ROSE_FX_HOST 'FPSGAME.uproject'
if(!(Test-Path -LiteralPath $uproject) -or $env:ROSE_FX_HOST -eq $root){throw 'Dedicated host only'}
$active=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine.Replace('/','\').Contains($uproject)}
if($active){throw 'Isolated production host is busy'}
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$script=Join-Path $PSScriptRoot ($Job+'.py')
$opts=@($uproject,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding','-NoShaderWorkerDebugInfo',"-abslog=$work/$Job.log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-AllowCommandletRendering','-RenderOffscreen','-d3d12','-run=pythonscript',"-script=$script")
& $engine @opts *> "$work/$Job-console.log"
$result=$LASTEXITCODE
Get-Content -LiteralPath "$work/$Job.log" -Tail 180|Select-String 'ROSE_FX_|LogPython: Error:|LogMaterial: Warning:|LogShaderCompilers: Error:'| Select-Object -Last 15
exit $result
