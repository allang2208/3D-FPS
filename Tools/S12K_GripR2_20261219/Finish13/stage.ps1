$ErrorActionPreference='Stop'
$base=if($env:FPS_ART_PRODUCTION){$env:FPS_ART_PRODUCTION}else{'F:/FPSGAMEData/ArtProduction'}
$root=[IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$id='S12K_GripR2_20261219/Finish13'
$out=Join-Path $base $id
$stage=Join-Path $out 'Native'
$work=Join-Path $root "Work/$id"
$project=Join-Path $stage 'FPSGAME.uproject'
$ue='E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$cache='F:/FPSGAMEData/Caches/DerivedDataCache'
$dirs=@("$stage/Config","$stage/Content/Weapons/Saiga12K/Finish11","$stage/Content/Weapons/Saiga12K/Finish12",$work)
New-Item -ItemType Directory -Force -Path $dirs|Out-Null
if(!(Test-Path $project)){Copy-Item -LiteralPath "$root/FPSGAME.uproject" -Destination $project}
foreach($d in @('Binaries','Plugins','Shaders','Source','Content/Weapons/WeaponSurface')){
    $link=Join-Path $stage $d
    if(!(Test-Path $link)){New-Item -ItemType Junction -Path $link -Target (Join-Path $root $d)|Out-Null}
}
$feature=Get-Content "$root/Config/DefaultGame.ini"|Where-Object {$_ -like '*PrimaryAssetType="GameFeatureData"*'}
@('[/Script/Engine.AssetManagerSettings]',$feature)|Set-Content "$stage/Config/DefaultGame.ini" -Encoding utf8
$previous=Get-Content (Join-Path $base 'S12K_GripR2_20261219/Finish12/published.json') -Raw |ConvertFrom-Json
foreach($rel in $previous.packages.PSObject.Properties.Name){
    if($rel -notin @("Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset","Weapons/Saiga12K/Finish12/M_S12K_StampedCover12.uasset")){throw $rel}
    $target="$stage/Content/$rel"
    if(!(Test-Path -LiteralPath $target)){Copy-Item -LiteralPath "$root/Content/$rel" -Destination $target}
    if((Get-FileHash -LiteralPath $target).Hash -ne $previous.packages.$rel.after){throw "Source changed $rel"}
}
$args13=@($project,'-unattended','-nop4','-nosound','-nosplash','-noautosave','-NoSaveConfig','-NoLiveCoding','-Multiprocess','-NoAssetRegistryCacheWrite','-NoTurnkey','-NoAutoSDK','-NoCrashDialog','-ini:Engine:[/Script/PythonScriptPlugin.PythonScriptPluginSettings]:bRemoteExecution=False',"-LocalDataCachePath=$cache","-ZenDataPath=$cache/Zen","-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT",'-RenderOffscreen','-AllowCommandletRendering','-d3d12','-sm6',"-abslog=$work/cover13.log",'-run=pythonscript',"-script=$PSScriptRoot/apply.py")
& $ue @args13 *> "$work/host.txt"
$rc=$LASTEXITCODE
Select-String -Path "$work/cover13.log" -Pattern 'S12K_COVER_SAVED|LogPython: Error|Fatal error|Failed to compile Material|LogInit: Display: Success' | Select-Object -Last 10 |ForEach-Object {$_.Line}
exit $rc
