# Atomic publish PanoramicRedDot_20261220 to F:\FPSGAMEData\Content\Weapons\PanoramicRedDot_20261220 (non-destructive new folder).
# Keeps 100% of legacy panoramic_red_dot packages untouched for instant rollback safety.
param(
    [Parameter(Mandatory)][string]$Batch,
    [Parameter(Mandatory)][string]$Source,
    [string]$EngineRoot = 'E:/Program Files (x86)/UE_5.8',
    [switch]$SkipFinish,
    [switch]$Resume
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot/../../../..").Path
$work = Join-Path $root 'Work/PanoramicRedDot_20261220/Game_R3'
$part = 'Weapons/PanoramicRedDot_20261220'
$dst = Join-Path $root "Content/$part"
$stage = Join-Path $Batch "Stage/Content/$part"
New-Item -ItemType Directory -Path $work -Force | Out-Null

$surface = [string[]](Get-Content "$Batch/surface.json" -Raw | ConvertFrom-Json)
$meshes = [string[]](Get-Content "$Batch/mesh.json" -Raw | ConvertFrom-Json)
$files = $surface + $meshes

if ($surface.Count -ne 11 -or $meshes.Count -ne 9) {
    throw "Incomplete RD01 batch: surface=$($surface.Count) (expected 11), meshes=$($meshes.Count) (expected 9)"
}

$physical = (Get-Item -LiteralPath (Join-Path $root 'Content')).Target
if ($physical -ne 'F:\FPSGAMEData\Content') { throw "Unexpected Content junction target: $physical" }
$to = [IO.Path]::GetFullPath((Join-Path $physical $part))
if ($to -ne 'F:\FPSGAMEData\Content\Weapons\PanoramicRedDot_20261220') { throw "Unexpected destination: $to" }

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
    Write-Output "Staged and moved $($files.Count) PanoramicRedDot_20261220 packages to $to"
}

if (!$SkipFinish) {
    & "$EngineRoot/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" "$root/FPSGAME.uproject" '-run=ColdSteelWeaponIconCatalog' '-FinishPanoramicRedDot' '-nullrhi' '-NoShaderCompile' '-NoSound' '-unattended' '-NoSplash' '-NoP4' '-NoLiveCoding' '-NoAutoSave' '-Multiprocess' '-NoAssetRegistryCacheWrite' '-NoTurnkey' '-NoAutoSDK' '-NoCrashDialog' "-abslog=$work/finish.log" '-stdout' *> "$work/finish-console.log"
    if ($LASTEXITCODE -ne 0) {
        Get-Content "$work/finish.log" -Tail 30
        throw "RD01 finish exit $LASTEXITCODE"
    }
    [ordered]@{
        date = (Get-Date -Format 'yyyyMMdd-HHmmss')
        source = $Source
        root = $to
        packages = $files
        unique_meshes = 9
        weapons_covered = 21
        finish = "$work/finish.log"
        runtime_tested = $false
    } | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 -LiteralPath "$Batch/published.json"
    Write-Output "Finished & published $($files.Count) PanoramicRedDot_20261220 packages to $to"
}
