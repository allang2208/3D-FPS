# Publish FL01_R3 to F:\FPSGAMEData\Content\Weapons\TacticalDevices20260913\FL01_R3 (non-destructive new folder).
# Keeps all legacy flashlight packages untouched for 100% rollback safety.
param(
    [Parameter(Mandatory)][string]$Batch,
    [Parameter(Mandatory)][string]$Source,
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8',
    [switch]$SkipFinish,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../../../..").Path
$work = Join-Path $root 'Work/Flashlight_20261220/Game_R3'
$part = 'Weapons/TacticalDevices20260913/FL01_R3'
$dst = Join-Path $root "Content/$part"
$stage = Join-Path $Batch "Stage/Content/$part"
New-Item -ItemType Directory -Path $work -Force | Out-Null

$surface = [string[]](Get-Content "$Batch/surface.json" -Raw | ConvertFrom-Json)
$meshes = [string[]](Get-Content "$Batch/mesh.json" -Raw | ConvertFrom-Json)
$files = $surface + $meshes
$sourceModel = Get-Content -LiteralPath "$Source/FL01_manifest.json" -Raw -Encoding utf8 | ConvertFrom-Json
$directModel = Get-Content -LiteralPath "$Source/FL01_direct_manifest.json" -Raw -Encoding utf8 | ConvertFrom-Json
$expectedMeshes = $sourceModel.summary.slots + ($directModel.PSObject.Properties | Measure-Object).Count

if ($surface.Count -ne 12 -or $meshes.Count -ne $expectedMeshes) {
    throw "Incomplete FL01 batch: surface=$($surface.Count) (expected 12), meshes=$($meshes.Count) (expected $expectedMeshes)"
}

# Verify every RedLaserSeats.inl seat key has a staged SM_FL01_<key> package
$routes = Get-Content -LiteralPath "$root/Source/FPSGAME/Weapons/RedLaserSeats.inl" -Encoding utf8
$assigned = @()
foreach ($route in $routes) {
    $groups = [regex]::Matches($route, 'TEXT\("([^"]*)"\)')
    if ($groups.Count -ne 5) { continue }
    foreach ($side in 1, 2) {
        $key = $groups[2 + $side].Groups[1].Value
        if (!$key) { continue }
        $entry = $sourceModel.variants.$key
        if (!$entry -or $entry.slot -ne $side -or $entry.definition -cne $groups[0].Groups[1].Value -or $entry.body -cne $groups[1].Groups[1].Value) {
            throw "Fitting table mismatch for $key"
        }
        $pkg = "/Game/$part/Meshes/SM_FL01_$key"
        if ($meshes -cnotcontains $pkg) { throw "Missing staged mesh $pkg" }
        $assigned += $pkg
    }
}
if ($assigned.Count -ne $sourceModel.summary.slots) { throw "Seat table count mismatch" }

$physical = (Get-Item -LiteralPath (Join-Path $root 'Content')).Target
if ($physical -ne 'F:\FPSGAMEData\Content') { throw "Unexpected Content junction target: $physical" }
$to = [IO.Path]::GetFullPath((Join-Path $physical $part))
if ($to -ne 'F:\FPSGAMEData\Content\Weapons\TacticalDevices20260913\FL01_R3') { throw "Unexpected destination: $to" }

if (!$Resume) {
    if (Test-Path -LiteralPath $dst) { throw "Existing production folder preserved: $dst" }
    $next = Join-Path $Batch 'Incoming'
    if (Test-Path -LiteralPath $next) { Remove-Item -LiteralPath $next -Recurse -Force }
    foreach ($pkg in $files) {
        if (!$pkg.StartsWith("/Game/$part/") -or $pkg.Contains('..')) { throw "Unowned package $pkg" }
        $rel = $pkg.Substring(("/Game/$part/").Length) + '.uasset'
        $out = Join-Path $next $rel
        New-Item -ItemType Directory -Path (Split-Path $out) -Force | Out-Null
        Copy-Item -LiteralPath (Join-Path $stage $rel) -Destination $out
    }
    $from = (Resolve-Path -LiteralPath $next).Path
    [IO.Directory]::Move($from, $to)
    Write-Output "Staged and moved $($files.Count) FL01_R3 packages to $to"
}

if (!$SkipFinish) {
    & "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' '-FinishFL01' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' '-Multiprocess' '-NoAssetRegistryCacheWrite' '-NoTurnkey' '-NoAutoSDK' '-NoCrashDialog' "-abslog=$work/finish.log" '-stdout' *> "$work/finish-console.log"
    if ($LASTEXITCODE -ne 0) {
        Get-Content "$work/finish.log" -Tail 20
        throw "FL01 finish exit $LASTEXITCODE"
    }
    [ordered]@{
        date = (Get-Date -Format 'yyyyMMdd-HHmmss')
        source = $Source
        root = $to
        packages = $files
        assembly = $sourceModel.summary
        direct_variants = @($directModel.PSObject.Properties.Name)
        finish = "$work/finish.log"
        runtime_tested = $false
    } | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath "$Batch/published.json"
    Write-Output "Finished & published $($files.Count) FL01_R3 packages to $to"
}
