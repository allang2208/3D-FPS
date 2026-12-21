# Atomic publish VerticalGrips_20261220 to F:\FPSGAMEData\Content\Weapons\VerticalGrips_20261220 (non-destructive new folder).
# Keeps 100% of legacy vertical & tactical_vertical foregrip packages untouched for instant rollback safety.
param(
    [Parameter(Mandatory)][string]$Batch,
    [Parameter(Mandatory)][string]$Source,
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8',
    [switch]$SkipFinish,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../../../..").Path
$work = Join-Path $root 'Work/VerticalGrips_20261220/Game_R3'
$part = 'Weapons/VerticalGrips_20261220'
$dst = Join-Path $root "Content/$part"
$stage = Join-Path $Batch "Stage/Content/$part"
New-Item -ItemType Directory -Path $work -Force | Out-Null

$surface = [string[]](Get-Content "$Batch/surface.json" -Raw | ConvertFrom-Json)
$meshes = [string[]](Get-Content "$Batch/mesh.json" -Raw | ConvertFrom-Json)
$files = $surface + $meshes
$sourceModel = Get-Content -LiteralPath "$Source/VerticalGrips_manifest.json" -Raw -Encoding utf8 | ConvertFrom-Json
$expectedMeshes = [int]$sourceModel.summary.total_meshes

if ($surface.Count -ne 8 -or $meshes.Count -ne $expectedMeshes) {
    throw "Incomplete VerticalGrips batch: surface=$($surface.Count) (expected 8), meshes=$($meshes.Count) (expected $expectedMeshes)"
}

$physical = (Get-Item -LiteralPath (Join-Path $root 'Content')).Target
if ($physical -ne 'F:\FPSGAMEData\Content') { throw "Unexpected Content junction target: $physical" }
$to = [IO.Path]::GetFullPath((Join-Path $physical $part))
if ($to -ne 'F:\FPSGAMEData\Content\Weapons\VerticalGrips_20261220') { throw "Unexpected destination: $to" }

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
    Write-Output "Staged and moved $($files.Count) VerticalGrips_20261220 packages to $to"
}

if (!$SkipFinish) {
    & "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' '-FinishVerticalGrips' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' '-Multiprocess' '-NoAssetRegistryCacheWrite' '-NoTurnkey' '-NoAutoSDK' '-NoCrashDialog' "-abslog=$work/finish.log" '-stdout' *> "$work/finish-console.log"
    if ($LASTEXITCODE -ne 0) {
        Get-Content "$work/finish.log" -Tail 30
        throw "VerticalGrips finish exit $LASTEXITCODE"
    }
    [ordered]@{
        date = (Get-Date -Format 'yyyyMMdd-HHmmss')
        source = $Source
        root = $to
        packages = $files
        summary = $sourceModel.summary
        finish = "$work/finish.log"
        runtime_tested = $false
    } | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath "$Batch/published.json"
    Write-Output "Finished & published $($files.Count) VerticalGrips_20261220 packages to $to"
}
