param([string]$Production='F:/FPSGAMEData/ArtProduction',[switch]$PrepareOnly)
$ErrorActionPreference='Stop'
$p=(Resolve-Path "$PSScriptRoot/../../..").Path
$key='PriestessGuardSet20261222'
$batch="$Production/$key/Stage2R9"
$root="$batch/Host"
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
$env:PG_PROJECT=$p
$env:FPS_ART_PRODUCTION=$Production
$env:PG_ISOLATED=(Resolve-Path $root).Path
$env:PYTHONDONTWRITEBYTECODE='1'
if($PrepareOnly){return}
$log="$batch/Author_$(Get-Date -Format yyyyMMdd_HHmmss).log"
& $cmd "$root/FPSGAME.uproject" -run=pythonscript "-script=$PSScriptRoot/import_pg.py" -nullrhi -nosplash -unattended -nosound -nop4 -NoLiveCoding -NoAutoCompile -NoCompile -NoShaderCompile -NoAssetRegistryCache -NoPythonPipInstall "-abslog=$log" "-LocalDataCachePath=$cache" "-ZenDataPath=$cache/Zen" "-ini:Engine:[VirtualTextureChunkDDCCache]:Path=$cache/VT" -stdout -FullStdOutLogOutput | ForEach-Object {if($_ -match 'PG_R9|Traceback|Python: Error|Fatal error|Module.*missing'){Write-Output $_}}
if($LASTEXITCODE){throw "Authoring stopped. See $log"}
