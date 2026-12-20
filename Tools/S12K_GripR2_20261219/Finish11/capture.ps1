param([ValidateSet("Gunsmith","Studio","Both")][string]$Set="Both")
$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$ue='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$work=Join-Path $root 'Work/S12K_GripR2_20261219/Finish11'
$out='F:/FPSGAMEData/ArtReviews/S12K_GripR2_20261219/Finish11/After'
$env:S12K_CAPTURE=$out
$project=Join-Path $root 'FPSGAME.uproject'
$mesh='/Game/Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.SK_Saiga12K_Manny'
New-Item -ItemType Directory -Force -Path $out,$work|Out-Null
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoSaveConfig','-NoLiveCoding','-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-RenderOffscreen','-AllowCommandletRendering','-d3d12','-sm6')
if($Set -in @('Gunsmith','Both')){
 $params=$options+@("-abslog=$work/stock.log",'-run=Saiga12KSurfaceReview',"-Mesh=$mesh","-Output=$out/S12K_F11")
 & $ue @params *> "$work/stock.stdout.txt"
 $rc=$LASTEXITCODE
 Select-String -Path "$work/stock.log" -Pattern "SaigaSurfaceReview:|Fatal error|Failed to compile Material|LogInit: Display: Success" |Select-Object -Last 6|ForEach-Object {$_.Line}
 if($rc){exit $rc}
}
if($Set -in @('Studio','Both')){
 $params=$options+@("-abslog=$work/close.log",'-run=pythonscript',"-script=$PSScriptRoot/shots.py")
 & $ue @params *> "$work/close.stdout.txt"
 $rc=$LASTEXITCODE
 Select-String -Path "$work/close.log" -Pattern "S12K_UE_SHOT|LogPython: Error|Fatal error|Failed to compile Material|LogInit: Display: Success" |Select-Object -Last 10|ForEach-Object {$_.Line}
 if($rc){exit $rc}
}
