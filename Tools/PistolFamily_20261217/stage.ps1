$ErrorActionPreference='Stop'
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../..'))
$work=Join-Path $root 'Work/PistolFamily_20261217'
$stage='F:/FPSGAMEData/ArtProduction/PistolFamily_20261217/Stage'
$project=Join-Path $stage 'PistolFamilyStudio.uproject'
if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor-Cmd.exe'" | Where-Object {$_.CommandLine -like '*PistolFamilyStudio.uproject*'}){throw 'Pistol family stage busy'}
New-Item -ItemType Directory -Path "$stage/Config","$stage/Content/Weapons/DesertEagle","$stage/Content/Characters/ModularOutfit20260924" -Force|Out-Null
@{FileVersion=3;EngineAssociation='5.8';Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})}|ConvertTo-Json -Depth 6|Set-Content -LiteralPath $project -Encoding utf8
foreach($folder in 'Weapons/DesertEagle/R12','Weapons/NightjarN9/R5','Weapons/PitViper2011/Integrated20261002','Weapons/M4InfimaRigV4','Characters/ModularOutfit20260924/BareSkinV9M4'){
 $to="$stage/Content/$folder"
 New-Item -ItemType Directory -Path (Split-Path -Parent $to) -Force | Out-Null
 if(!(Test-Path -LiteralPath $to)){New-Item -ItemType Junction -Path $to -Target "$root/Content/$folder" | Out-Null}
}
$script=Join-Path $PSScriptRoot 'import_ue.py'
$log="$work/import.log"
$options=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoLiveCoding',"-abslog=$log",'-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False','-LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache','-ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen','-ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT','-nullrhi','-run=pythonscript',"-script=$script")
& 'E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' @options *> "$work/import_console.log"
$result=$LASTEXITCODE
Select-String -LiteralPath $log -Pattern 'LogPython: Error:|FAMILY_SAVED'|Select-Object -Last 14|ForEach-Object {$_.Line}
exit $result
