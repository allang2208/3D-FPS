param([Parameter(Mandatory)][string]$Batch,[string]$Folder='Game',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../../..").Path
$work="$root/Work/RailLock_20261219/Direct_R3"
$directory=(New-Item -ItemType Directory -Path "$Batch/$Folder" -Force).FullName
$rows=@()
foreach($line in (Get-Content -LiteralPath "$Batch/../../RedLaser_20261219/Game_R4/Rails/sources.txt")){
    if($line -notmatch '^ue_(hk416|m4a1|qbz191|a762)\|'){continue}
    $f=$line.Split('|')
    $rows+=$line
    if($f[0] -eq 'ue_hk416'){
        $rows+=("ue_hk416|hk416_silent_hunter_system|ue_hk416__1|"+$f[3])
        $rows+=("ue_hk416|hk416_heavy_hydraulic_system|ue_hk416__2|"+$f[3])
    }
}
if($rows.Count -ne 12){throw 'Unexpected list of bodies'}
$rows|Set-Content -LiteralPath "$directory/sources.txt" -Encoding ascii
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' "-ExportRailSources=$directory" '-RailHardware' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' "-abslog=$work/$Folder.log" '-stdout' *> "$work/$Folder-console.log"
if($LASTEXITCODE){throw "Export returned $LASTEXITCODE"}
Get-Content "$work/$Folder.log" |Select-String 'RAIL_FINISHED'|Select-Object -Last 1
