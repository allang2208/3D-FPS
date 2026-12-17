$ErrorActionPreference='Stop'
$base=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$proof='F:/FPSGAMEData/ArtProduction/ASH12Closeout_20261217/PadStaging'
$work=Join-Path $base 'Work/ASH12Closeout_20261217'
if(Get-CimInstance Win32_Process -Filter "Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'"|Where-Object {$_.CommandLine.Replace('\','/').Contains($proof)}){throw 'Ash inventory session busy'}
New-Item -ItemType Directory -Path "$work/Samples","$work/Gallery","$proof/Content/Weapons","$proof/Config","$proof/Source/FPSGAME" -Force|Out-Null
foreach($d in @('UI','Characters','Player','Animations','Weapons/AttachmentFinish20260913','Weapons/WeaponSurface','Weapons/M4InfimaRigV4','Materials')){
 $origin="$base/Content/$d"
 if((Test-Path $origin) -and !(Test-Path "$proof/Content/$d")){New-Item -ItemType Junction -Path "$proof/Content/$d" -Target $origin|Out-Null}
}
$in="$base/Content/Weapons/ASH12"
$out="$proof/Content/Weapons/ASH12"
New-Item -ItemType Directory -Force -Path $out,"$work/Before" |Out-Null
foreach($dir in 'CheekRest20260919','Signature_20261217','EclipseX_R3','RoseLine_R3','RoseLineFX_20261216','Surface20260919','SurfaceStandard20260930','Integrated20260917','ReloadReference20260919'){
 if($dir -in @('CheekRest20260919','Signature_20261217')){
  if(!(Test-Path "$out/$dir")){Copy-Item -LiteralPath "$in/$dir" -Destination "$out/$dir" -Recurse}
 }elseif(!(Test-Path "$out/$dir")){New-Item -ItemType Junction -Path "$out/$dir" -Target "$in/$dir"|Out-Null}
}
foreach($key in 'CheekRest20260919/SM_ASH12_CheekRest','Signature_20261217/SM_ASH_Pad_OT_RL'){
  $old=Join-Path "$work/Before" ((Split-Path $key -Leaf)+'.uasset')
  if(!(Test-Path $old)){Copy-Item -LiteralPath "$in/$key.uasset" -Destination $old}
  Copy-Item -LiteralPath $old -Destination "$out/$key.uasset"
}
@{FileVersion=3;EngineAssociation='5.8';Modules=@(@{Name='FPSGAME';Type='Runtime';LoadingPhase='Default'});Plugins=@(@{Name='PythonScriptPlugin';Enabled=$true},@{Name='EditorScriptingUtilities';Enabled=$true})}|ConvertTo-Json -Depth 6|Set-Content "$proof/FPSGAME.uproject" -Encoding utf8
$cfg=Get-Content -LiteralPath "$base/Config/DefaultEngine.ini" -Raw
$sections=[regex]::Matches($cfg,'(?ms)^\[/(?:Script/Engine\.RendererSettings|Script/WindowsTargetPlatform\.WindowsTargetSettings)\].*?(?=^\[|\z)')
if($sections.Count -lt 2){throw 'Need project renderer and Windows target settings'}
$sections.Value+@('[/Script/PythonScriptPlugin.PythonScriptPluginSettings]','bRemoteExecution=False')|Set-Content "$proof/Config/DefaultEngine.ini" -Encoding utf8
Copy-Item -LiteralPath "$base/Source/FPSGAMEEditor.Target.cs" -Destination "$proof/Source"
@('using UnrealBuildTool;','public class FPSGAME : ModuleRules { public FPSGAME(ReadOnlyTargetRules target) : base(target) { PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs; PublicDependencyModuleNames.AddRange(new string[]{"Core","CoreUObject","Engine","AnimGraphRuntime","AnimationCore","RHI","RenderCore","MeshDescription","StaticMeshDescription"}); }}')|Set-Content "$proof/Source/FPSGAME/FPSGAME.Build.cs" -Encoding utf8
foreach($file in 'AshInventory.h','AshInventory.cpp'){Copy-Item -LiteralPath "$PSScriptRoot/$file" -Destination "$proof/Source/FPSGAME"}
while(Get-CimInstance Win32_Process -Filter "Name='dotnet.exe' OR Name='UnrealBuildTool.exe'"|Where-Object {$_.CommandLine -match 'UnrealBuildTool'}){Start-Sleep -Seconds 6}
& 'E:/Program Files (x86)/UE_5.8/Engine/Build/BatchFiles/Build.bat' FPSGAMEEditor Win64 Development "-Project=$proof/FPSGAME.uproject" -WaitMutex -NoHotReload -NoHotReloadFromIDE "-Log=$work/build.log" -MaxParallelActions=5 *> "$work/ubt.txt"
$result=$LASTEXITCODE
Get-Content -LiteralPath "$work/ubt.txt" -Tail 18
exit $result
