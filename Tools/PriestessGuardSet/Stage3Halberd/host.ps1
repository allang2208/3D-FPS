param([string]$Production='F:/FPSGAMEData/ArtProduction',[switch]$PrepareOnly,[switch]$CombatPair,[switch]$MixedGrip,[switch]$SelectedElbows,[switch]$SelectedStates,[switch]$ResumeStates,[switch]$ReadStates,[switch]$Sprint,[switch]$JasonRun,[switch]$CaptureJason,[switch]$Attacks,[switch]$PowerAttacks,[switch]$MotionAttacksR3,[switch]$FrontAttacksR4,[switch]$LowChargeR5,[switch]$WindR6,[switch]$AdvanceR7,[switch]$ShoulderR8,[switch]$RecoverR9)
if($RecoverR9){
    if($PowerAttacks -or $MotionAttacksR3 -or $FrontAttacksR4 -or $LowChargeR5 -or $WindR6 -or $AdvanceR7 -or $ShoulderR8){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($ShoulderR8){
    if($PowerAttacks -or $MotionAttacksR3 -or $FrontAttacksR4 -or $LowChargeR5 -or $WindR6 -or $AdvanceR7){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($AdvanceR7){
    if($PowerAttacks -or $MotionAttacksR3 -or $FrontAttacksR4 -or $LowChargeR5 -or $WindR6){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($WindR6){
    if($PowerAttacks -or $MotionAttacksR3 -or $FrontAttacksR4 -or $LowChargeR5){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($LowChargeR5){
    if($PowerAttacks -or $MotionAttacksR3 -or $FrontAttacksR4){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($FrontAttacksR4){
    if($PowerAttacks -or $MotionAttacksR3){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($MotionAttacksR3){
    if($PowerAttacks){throw 'Choose a single attack revision'}
    $Attacks=$true
}
if($PowerAttacks){$Attacks=$true}
if($Attacks){
    if($CaptureJason -or $JasonRun -or $Sprint){throw 'Choose a single animation release'}
    $SelectedStates=$true
}
if($CaptureJason){$JasonRun=$true}
if($JasonRun){$SelectedStates=$true}
$env:PG_CAPTURE_JASON=if($CaptureJason){'1'}else{'0'}
if($Sprint){$SelectedStates=$true}
if($ReadStates){$SelectedStates=$true;$ResumeStates=$true}
$env:PG_READ_STATES=if($ReadStates){'1'}else{'0'}
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$key='PriestessGuardSet20261222'
$batch="$Production/$key/Stage3Halberd"
if($CombatPair){$batch="$Production/$key/Stage3GuardR2"}
if($MixedGrip){$batch="$Production/$key/Stage3GuardR3"}
if($SelectedElbows){
    if($MixedGrip -or $CombatPair){throw 'Please choose a single release host'}
    $batch="$Production/$key/Stage3GuardR4"
}
if($SelectedStates){
    if($MixedGrip -or $CombatPair -or $SelectedElbows){throw 'Choose one isolated production batch'}
    $batch="$Production/$key/Stage3GuardR5"
    if($Sprint){$batch="$Production/$key/Stage3GuardR6"}
    if($JasonRun){$batch="$Production/$key/Stage3GuardR7"}
    if($Attacks){$batch="$Production/$key/Stage4Attacks"}
    if($PowerAttacks){$batch="$Production/$key/Stage4AttacksR2"}
    if($MotionAttacksR3){$batch="$Production/$key/Stage4AttacksR3"}
    if($FrontAttacksR4){$batch="$Production/$key/Stage4AttacksR4"}
    if($LowChargeR5){$batch="$Production/$key/Stage4AttacksR5"}
    if($WindR6){$batch="$Production/$key/Stage4AttacksR6"}
    if($AdvanceR7){$batch="$Production/$key/Stage4AttacksR7"}
    if($ShoulderR8){$batch="$Production/$key/Stage4AttacksR8"}
    if($RecoverR9){$batch="$Production/$key/Stage4AttacksR9"}
    $env:PG_CONTINUE='0'
}
$root="$batch/Host"
if($ResumeStates){
    if(!$SelectedStates){throw 'ResumeStates requires SelectedStates'}
    $last=Get-Content -LiteralPath "$batch/import.json" -Raw | ConvertFrom-Json
    $root=(Resolve-Path -LiteralPath $last.isolated_host).Path
    if((Split-Path $root) -ne (Resolve-Path $batch).Path -or (Split-Path $root -Leaf) -notmatch '^Host(_[0-9]{8}_[0-9]{6})?$' -or !$last.guard.chaos_bound){throw 'No matching complete mesh'}
    $env:PG_CONTINUE='1'
}elseif($SelectedStates -and (Test-Path -LiteralPath "$root/Content/Characters/ModularOutfit20260924/$key/Guard/Mesh/SK_PG_Guard_Halberd.uasset")){
    $root="$batch/Host_$(Get-Date -Format yyyyMMdd_HHmmss)"
}
# Build the reversed grip with a clean cloth binding. The first grip host remains recoverable.
if($MixedGrip){$root="$batch/Host_LeadUnder"}
if($SelectedElbows){
    $root="$batch/Host_02_08"
    if(Test-Path -LiteralPath "$root/Content/Characters/ModularOutfit20260924/$key/Guard/Mesh/SK_PG_Guard_Halberd.uasset"){
        $root="$batch/Host_02_08_$(Get-Date -Format yyyyMMdd_HHmmss)"
    }
    $env:PG_CONTINUE='0'
}
$cache=Join-Path (Split-Path $Production) 'Caches/DerivedDataCache'
$cmd=Join-Path (Get-ItemProperty 'HKLM:/SOFTWARE/EpicGames/Unreal Engine/5.8').InstalledDirectory 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$mods='Characters/ModularOutfit20260924'
$dest="$root/Content/$mods/$key"
function Mount-PGDependency([string]$Path) {
    $from=(Get-Item -LiteralPath "$p/$Path").FullName
    $target="$root/$Path"
    if(!(Test-Path -LiteralPath $target)){
        New-Item -ItemType Directory -Path (Split-Path $target) -Force | Out-Null
        New-Item -ItemType Junction -Path $target -Target $from | Out-Null
    }elseif((Get-Item -LiteralPath $target).Target -ne $from){throw "Unexpected dependency at $target"}
}
if(!(Test-Path -LiteralPath $root)){
    New-Item -ItemType Directory -Path $dest,"$root/Config","$root/Binaries/Win64" -Force | Out-Null
    Copy-Item -LiteralPath "$p/FPSGAME.uproject" -Destination "$root/FPSGAME.uproject"
    $modules=Get-Content "$p/Binaries/Win64/UnrealEditor.modules" -Raw | ConvertFrom-Json
    foreach($file in @('UnrealEditor.modules')+$modules.Modules.PSObject.Properties.Value){
        Copy-Item -LiteralPath "$p/Binaries/Win64/$file" -Destination "$root/Binaries/Win64/$file"
    }
    @('[/Script/EngineSettings.GameMapsSettings]','GameDefaultMap=/Engine/Maps/Entry','EditorStartupMap=/Engine/Maps/Entry') | Set-Content "$root/Config/DefaultEngine.ini" -Encoding ascii
}
$feature=Get-Content -LiteralPath "$p/Config/DefaultGame.ini" | Where-Object { $_.StartsWith('+PrimaryAssetTypesToScan=(PrimaryAssetType="GameFeatureData"') }
@('[/Script/Engine.AssetManagerSettings]',$feature) | Set-Content -LiteralPath "$root/Config/DefaultGame.ini" -Encoding ascii
# Read-only loads by the FPSGAME module's default objects. Never mount Characters or the author output.
$startup='Audio','Building','Characters/Mannequins','Clearwater','Combat','Dungeons','EasyBuildingSystem','Fluids','ForestPathStudy','Monsters','NiagaraExamples','Player','Props','UI','UndergroundTunnel','UnrealNormandy','Weapons','Weather','WorldGeneration'
foreach($name in $startup){
    if(Test-Path -LiteralPath "$p/Content/$name"){Mount-PGDependency "Content/$name"}
}
foreach($d in @('Plugins','Content/AsianMale_Jason',"Content/$mods/ModernTacticalSet20261113","Content/$mods/JasonPlayer20261003")){
    Mount-PGDependency $d
}
if($JasonRun){Mount-PGDependency 'Content/Characters/JasonPlayer20261003'}
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION=$Production
$env:PG_ISOLATED=(Resolve-Path $root).Path
$env:PYTHONDONTWRITEBYTECODE='1'
# R9 contains the full guard, FX and all clips. Do not copy a retired R8 host.
if($RecoverR9 -and !$ResumeStates -and $root -ne "$batch/Host"){
    if(Test-Path -LiteralPath "$root/Content/$mods/$key/Guard/Mesh/SK_PG_Guard_Halberd.uasset"){throw 'Choose an empty reconstruction host'}
}
if($PrepareOnly){return}
$log="$batch/Author_$(Get-Date -Format yyyyMMdd_HHmmss).log"
$gate=[Threading.Mutex]::new($false,'Local\CodexUeMcp-Port-8000')
$held=$false
try{
    try{$held=$gate.WaitOne()}catch [System.Threading.AbandonedMutexException]{$held=$true}
    & $cmd "$root/FPSGAME.uproject" -run=pythonscript "-script=$PSScriptRoot/import_pg.py" -nullrhi -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoShaderCompile -NoAssetRegistryCache -NoPythonPipInstall "-abslog=$log" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'PG_HB|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
if($LASTEXITCODE){throw "Authoring stopped. See $log"}
}finally{if($held){$gate.ReleaseMutex()};$gate.Dispose()}
