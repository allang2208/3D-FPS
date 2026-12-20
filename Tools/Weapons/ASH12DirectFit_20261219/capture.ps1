param([Parameter(Mandatory)][string]$Batch,[string]$Folder='Game',[string]$EngineRoot='E:/Program Files (x86)/UE_5.8')
$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/../../..").Path
$work="$root/Work/ASH12DirectFit_20261219"
$directory=(New-Item -ItemType Directory -Path "$Batch/$Folder" -Force).FullName
$rows=@()
foreach($line in (Get-Content -LiteralPath "$Batch/../../RedLaser_20261219/Game_R4/Rails/sources.txt")){
    if($line -notmatch '^ue_ash12\|'){continue}
    $rows+=$line
}
if($rows.Count -ne 3){throw 'Unexpected list of bodies'}
$rows|Set-Content -LiteralPath "$directory/sources.txt" -Encoding ascii
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' "-ExportRailSources=$directory" '-RailHardware' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' "-abslog=$work/$Folder.log" '-stdout' *> "$work/$Folder-console.log"
if($LASTEXITCODE){throw "Export returned $LASTEXITCODE"}
Get-Content "$work/$Folder.log" |Select-String 'RAIL_FINISHED'|Select-Object -Last 1
