# File-only release inputs, with the installed UE 5.8 FileFilter, without UAT or Cook.
[CmdletBinding()]
param([string]$EngineRoot='E:\Program Files (x86)\UE_5.8')
$ErrorActionPreference = 'Stop'
$project = [IO.Path]::GetFullPath("$PSScriptRoot/../../../..")
$ini = [IO.File]::ReadAllLines("$project/Config/DefaultGame.ini")
$items = [IO.File]::ReadAllLines("$project/Config/Packaging/RequiredRuntimePackages.txt")
$extra = [IO.File]::ReadAllLines("$project/Config/Packaging/QADynamicPackages.txt")
$field = [IO.File]::ReadAllLines("$project/Config/Packaging/QAFieldPins.txt")
$maps = @($ini | ForEach-Object { if ($_ -match '^\+MapsToCook=\(FilePath="/Game/([^"]+)"\)') { $Matches[1] } })
$dirs = @($ini | ForEach-Object { if ($_ -match '^\+DirectoriesToAlwaysCook=\(Path="/Game/(.*)"\)') { $Matches[1] } })
$runtime = @($items | ForEach-Object { $_.Trim() } | Where-Object { $_ -and !($_.StartsWith('#')) })
$dynamic = @(($extra+$field) | ForEach-Object { $_.Trim() } | Where-Object { $_ -and !($_.StartsWith('#')) })
$excluded = @($ini | ForEach-Object { if ($_ -match '^\+DirectoriesToNeverCook=\(Path="(/Game/[^"]+)"\)') { $Matches[1] } })
$catalog=@{}
if (!$extra.Length -or !$field.Length -or !$dynamic.Count) { throw 'Empty QA dynamic inventory.' }
if (!$maps.Count -or !$dirs.Count -or !$runtime.Count) { throw 'Empty release scope.' }
foreach ($name in $maps) {
    if (![IO.File]::Exists("$project/Content/$name.umap")) { throw "Missing map $name" }
}
foreach ($name in $dirs) {
    if (![IO.Directory]::Exists("$project/Content/$name")) { throw "Missing cook directory $name" }
}
foreach ($name in ($runtime+$dynamic)) {
    if ($catalog.ContainsKey($name)) { throw "Duplicate dynamic entry: $name" }
    $catalog[$name]=$true
    foreach ($d in $excluded) {
        if ($name.StartsWith("$d/",[StringComparison]::OrdinalIgnoreCase)) { throw "Dynamic package under NeverCook: $name" }
    }
    if ($name -notmatch '^/Game/[a-zA-Z0-9_/]+$') { throw "Invalid package $name" }
    $file="$project/Content/" + $name.Substring(6)
    if (![IO.File]::Exists("$file.uasset") -and ![IO.File]::Exists("$file.umap")) { throw "Missing dynamic asset $name" }
}
[void][Reflection.Assembly]::LoadFrom("$EngineRoot/Engine/Binaries/DotNET/UnrealBuildTool/EpicGames.Core.dll")
$rules=[ordered]@{}
foreach ($line in [IO.File]::ReadAllLines("$project/Config/DefaultPakFileRules.ini")) {
    if ($line -match '^OverridePaks="pakchunk(\d+)"') {
        $id=$Matches[1]
        if ($rules.Contains($id)) { throw "Duplicate group $id" }
        $rules[$id]=[EpicGames.Core.FileFilter]::new([EpicGames.Core.FileFilterType]::Exclude)
    }
    if ($line -match '^\+Files="(.+)"') { $rules[$id].AddRules([string[]]@($Matches[1])) }
}
$sample=[ordered]@{
    'ColdSteelData/Items.json'=1; 'ColdSteelData/Skills/Test.json'=1; 'ColdSteelData/Icons/Test.png'=2
    'Characters/ModularOutfit20260924/MaleFaceCustomizer20261129/Test.uexp'=11
    'Characters/JasonPlayer20261003/Test.uexp'=12; 'Monsters/AI/M.uasset'=100
    'Weapons/AKM/Test.ubulk'=41; 'Dungeons/HedgeMaze/Test.umap'=251; 'Shared/Other.uasset'=0
    'GameMaps/Design/L_HedgeMaze_Subject.umap'=251; 'GameMaps/L_ForestPathVillage.umap'=211
    'GameMaps/DayNight_Lighting.umap'=200; 'GameMaps/L_Dungeon_Randomized.umap'=230
    'ForestPathStudy/Maps/L_ForestPathForest.umap'=212; 'GameMaps/Design/L_QuarryCavern_Subject.umap'=250
}
foreach ($s in $sample.Keys) {
    $key="D:\FPS3D\FPSGAME\Saved\Cooked\Windows\FPSGAME\Content\" + $s.Replace('/','\')
    $chosen=0
    foreach ($i in $rules.Keys) {
        if ($rules[$i].Matches($key)) { $chosen=[int]$i; break }
    }
    if ($chosen -ne $sample[$s]) { throw "Wrong assignment: $s -> $chosen" }
}
[ordered]@{maps=$maps.Count; cookDirectoryEntries=$dirs.Count; required=$runtime.Count; qaAdditional=$dynamic.Count; groups=$rules.Count
    samplePaths=$sample.Count; engineInvoked=$false} | ConvertTo-Json
