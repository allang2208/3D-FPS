param([ValidateSet('refit','reload')][string]$Phase='refit')
$ErrorActionPreference='Stop'
$root='F:/FPSGAMEData/ArtProduction/ASH12Closeout_20261217/PadStaging'
$env:ASH_CLOSE=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../Work/ASH12Closeout_20261217'))
$working=$env:ASH_CLOSE
$uproject=Join-Path $root 'FPSGAME.uproject'
$log=Join-Path $working ($Phase+".log")
$engine='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$Isolated=$true
$Step=$Phase
$active=Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'" | Where-Object { $_.CommandLine.Replace('/','\') -like "*$uproject*" }
if($active){throw 'FPSGAME already open. No concurrent writes.'}
$opts=@($uproject,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding','-NoShaderWorkerDebugInfo',"-abslog=$log")
if($Isolated){
 $opts+=@('-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]:bAutoStartServer=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT')
}
if ($Step -in @('baseline','review','angles','checkpose')){
 $opts+=@('-AllowCommandletRendering','-RenderOffscreen','-d3d12')
} else {$opts+='-nullrhi'}
$env:ASH_PHASE=$Phase
$script=Join-Path $PSScriptRoot 'refit.py'
$opts+=@('-run=pythonscript',"-script=$script")
& $engine @opts *> (Join-Path $working ($Step+'.txt'))
$result=$LASTEXITCODE
Get-Content -LiteralPath $log -Tail 7
exit $result
