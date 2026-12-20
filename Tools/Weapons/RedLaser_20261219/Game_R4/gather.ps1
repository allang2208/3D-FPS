param([Parameter(Mandatory)][string]$Batch,[string]$EngineRoot='E:/Program Files (x86)/UE_5.8',[switch]$NoBuild,[switch]$BuildOnly)
$ErrorActionPreference='Stop'
$root = (Resolve-Path "$PSScriptRoot/../../../..").Path
$work = Join-Path $root 'Work/RedLaser_20261219/Game_R4'
$batchRoot=(Resolve-Path -LiteralPath $Batch).Path
if (!$NoBuild) {
    while ($true) {
        $busy=Get-CimInstance Win32_Process | Where-Object {($_.Name -in 'cl.exe','link.exe','UnrealBuildTool.exe') -or ($_.Name -eq 'dotnet.exe' -and $_.CommandLine -match 'UnrealBuildTool') -or ($_.Name -like 'UnrealEditor*exe' -and $_.CommandLine -match 'FPSGAME.uproject')}
        if(!$busy){break}
        Start-Sleep -Seconds 12
    }
    & (Join-Path $root 'Tools/Build/Build-Editor.ps1') -EngineRoot $EngineRoot *> "$work/compile.log"
    if ($LASTEXITCODE -ne 0){throw 'Build failed'}
}
if($BuildOnly){return}
python "$PSScriptRoot/rail_jobs.py" $batchRoot
if($LASTEXITCODE -ne 0){throw 'No assembly inputs'}
$project=Join-Path $root 'FPSGAME.uproject'
& "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" $project '-run=ColdSteelWeaponIconCatalog' "-ExportRailSources=$batchRoot/Rails" '-nullrhi' '-NoShaderCompile' '-ini:Engine:[/Script/Engine.GarbageCollectionSettings]:gc.AllowParallelGC=False' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoAsyncLoadingThread' '-NoLiveCoding' '-NoAutoSave' "-abslog=$work/rails.log" '-stdout' *> "$work/rails-console.log"
if ($LASTEXITCODE -ne 0){throw "Rail export exit $LASTEXITCODE"}
