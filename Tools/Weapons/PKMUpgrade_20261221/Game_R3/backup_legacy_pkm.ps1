# Non-destructive backup of all legacy PKM UE assets touched by PKMUpgrade_20261221.
# Keeps 100% of legacy files intact for instant rollback until user approves moving them to trash.
$ErrorActionPreference = 'Stop'

$ContentRoot = 'F:\FPSGAMEData\Content'
$BackupRoot  = 'F:\FPSGAMEData\ArtProduction\PKMUpgrade_20261221\Backup_BeforeReplace'
New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

$Targets = @(
    'Weapons/PKMLowpoly20260922/Accessories14/SK_PKM_Manny_Modular.uasset',
    'Weapons/PKMLowpoly20260922/SK_PKM_Manny_Skeleton.uasset',
    'Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_Base.uasset',
    'Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_LegA.uasset',
    'Weapons/PKMLowpoly20260922/Bipod26/SM_PKM_Bipod_LegB.uasset',
    'Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials.uasset',
    'ColdSteelData/Icons/ue_pkm_lowpoly.png'
)

$Manifest = [ordered]@{
    created_at = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
    content_root = $ContentRoot
    backup_root = $BackupRoot
    files = @()
}

foreach ($rel in $Targets) {
    $src = Join-Path $ContentRoot $rel
    if (-not (Test-Path -LiteralPath $src)) {
        throw "Missing legacy asset for backup: $src"
    }
    $dst = Join-Path $BackupRoot $rel
    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
    # Never overwrite an existing original backup snapshot!
    if (-not (Test-Path -LiteralPath $dst)) {
        Copy-Item -LiteralPath $src -Destination $dst
    }
    $hSrc = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
    $hDst = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
    $Manifest.files += [ordered]@{
        rel = $rel
        size = (Get-Item -LiteralPath $dst).Length
        sha256_backup = $hDst
        sha256_current = $hSrc
    }
    Write-Output "BACKED_UP: $rel ($((Get-Item -LiteralPath $dst).Length) bytes, sha256=$($hDst.Substring(0,12)))"
}

$Manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $BackupRoot 'backup_manifest.json') -Encoding UTF8

# Write one-click restore script right inside Backup_BeforeReplace!
$RestoreScript = @'
# One-click rollback: restores original legacy SK_PKM_Manny_Modular, Bipod26, and DA_PKM_WetMaterials.
$ErrorActionPreference = 'Stop'
$BackupRoot  = $PSScriptRoot
$ContentRoot = 'F:\FPSGAMEData\Content'
$Manifest = Get-Content -LiteralPath (Join-Path $BackupRoot 'backup_manifest.json') -Raw | ConvertFrom-Json
foreach ($f in $Manifest.files) {
    $src = Join-Path $BackupRoot $f.rel
    $dst = Join-Path $ContentRoot $f.rel
    Copy-Item -LiteralPath $src -Destination $dst -Force
    Write-Output "RESTORED: $($f.rel)"
}
Write-Output "PKM_LEGACY_RESTORE_COMPLETE ($($Manifest.files.Count) files)"
'@
$RestoreScript | Set-Content -LiteralPath (Join-Path $BackupRoot 'restore_legacy_pkm.ps1') -Encoding UTF8
Write-Output "PKM_BACKUP_READY: $BackupRoot ($($Manifest.files.Count) files)"
