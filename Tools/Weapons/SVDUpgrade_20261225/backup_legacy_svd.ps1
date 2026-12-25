$ErrorActionPreference = "Stop"

$BackupRoot = "F:\FPSGAMEData\ArtProduction\SVDUpgrade_20261225\Backup_BeforeReplace"
New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

$Targets = @(
    @{ Rel = "Content\Weapons\SVDDragunov20260922\StockAdapter20260923\SK_SVD_ModularStock.uasset"; Src = "D:\FPS3D\FPSGAME\Content\Weapons\SVDDragunov20260922\StockAdapter20260923\SK_SVD_ModularStock.uasset" },
    @{ Rel = "Content\Weapons\SVDDragunov20260922\ExtendedMagazine20260927\SM_SVD_ext_mag.uasset"; Src = "D:\FPS3D\FPSGAME\Content\Weapons\SVDDragunov20260922\ExtendedMagazine20260927\SM_SVD_ext_mag.uasset" },
    @{ Rel = "Content\Weapons\DroppedMagazines_20261218\SM_DropMag_svd.uasset"; Src = "D:\FPS3D\FPSGAME\Content\Weapons\DroppedMagazines_20261218\SM_DropMag_svd.uasset" },
    @{ Rel = "Content\Weapons\SVDDragunov20260922\Accessories20260923\Meshes\SM_SVD_optic_bridge.uasset"; Src = "D:\FPS3D\FPSGAME\Content\Weapons\SVDDragunov20260922\Accessories20260923\Meshes\SM_SVD_optic_bridge.uasset" },
    @{ Rel = "Content\ColdSteelData\Icons\ue_svd.png"; Src = "D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_svd.png" },
    @{ Rel = "Config\DefaultGame.ini"; Src = "D:\FPS3D\FPSGAME\Config\DefaultGame.ini" },
    @{ Rel = "Source\FPSGAME\Weapons\WeaponSurfaceStandard.h"; Src = "D:\FPS3D\FPSGAME\Source\FPSGAME\Weapons\WeaponSurfaceStandard.h" }
)

$Manifest = [ordered]@{
    project = "SVDUpgrade_20261225"
    created_at = (Get-Date -Format "o")
    backup_root = $BackupRoot
    files = @()
}

foreach ($t in $Targets) {
    $src = $t.Src
    if (-not (Test-Path -LiteralPath $src)) {
        throw "Missing live source asset for backup: $src"
    }
    $dst = Join-Path $BackupRoot $t.Rel
    $dstDir = Split-Path -Parent $dst
    New-Item -ItemType Directory -Force -Path $dstDir | Out-Null
    Copy-Item -LiteralPath $src -Destination $dst -Force

    $hSrc = (Get-FileHash -Algorithm SHA256 -LiteralPath $src).Hash
    $hDst = (Get-FileHash -Algorithm SHA256 -LiteralPath $dst).Hash
    if ($hSrc -ne $hDst) {
        throw "SHA-256 verification mismatch on $($t.Rel): $hSrc != $hDst"
    }
    $len = (Get-Item -LiteralPath $dst).Length
    $Manifest.files += [ordered]@{
        rel = $t.Rel
        src = $src
        backup = $dst
        bytes = $len
        sha256 = $hDst
    }
    Write-Output "BACKED_UP_OK [$len B] $($t.Rel) SHA256=$($hDst.Substring(0,16))..."
}

$ManifestPath = Join-Path $BackupRoot "backup_manifest.json"
$Manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $ManifestPath -Encoding UTF8

# Write one-click rollback script directly inside backup root!
$RestoreScript = @'
$ErrorActionPreference = "Stop"
$BackupRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Manifest = Get-Content -LiteralPath (Join-Path $BackupRoot "backup_manifest.json") -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($f in $Manifest.files) {
    if (-not (Test-Path -LiteralPath $f.backup)) { throw "Missing backup file: $($f.backup)" }
    Copy-Item -LiteralPath $f.backup -Destination $f.src -Force
    $hNow = (Get-FileHash -Algorithm SHA256 -LiteralPath $f.src).Hash
    if ($hNow -ne $f.sha256) { throw "Restore hash mismatch on $($f.rel)" }
    Write-Output "RESTORED_OK $($f.rel)"
}
Write-Output "SVD_LEGACY_ROLLBACK_COMPLETE"
'@
$RestorePath = Join-Path $BackupRoot "restore_legacy_svd.ps1"
Set-Content -LiteralPath $RestorePath -Value $RestoreScript -Encoding UTF8

Write-Output "MANIFEST_WRITTEN: $ManifestPath"
Write-Output "RESTORE_SCRIPT: $RestorePath"
Write-Output "BACKUP_ALL_OK=$($Manifest.files.Count)"
