# Non-destructive SHA-256 backup of all 14 live tactical_telescopic StaticMeshes,
# 5 WetMaterials DataAssets, and 8 gunsmith icons before VKT-68S Game R3 replacement.
$ErrorActionPreference = 'Stop'

$ContentRoot = 'F:\FPSGAMEData\Content'
$BackupRoot  = 'F:\FPSGAMEData\ArtProduction\TelescopicStockUpgrade_20261221\Backup_BeforeReplace'
New-Item -ItemType Directory -Force -Path $BackupRoot | Out-Null

$Targets = @(
    # 14 live tactical_telescopic StaticMeshes
    'Weapons/TacticalTelescopicStock20260914/M4/SM_TacticalTelescopicStock.uasset',
    'Weapons/TacticalTelescopicStock20260914/AKM/SM_TacticalTelescopicStock.uasset',
    'Weapons/AKMIronSturgeon/R23/Stocks/SM_AKM_RR_TacticalTelescopicStock.uasset',
    'Weapons/TacticalTelescopicStock20260914/QBZ191/SM_TacticalTelescopicStock.uasset',
    'Weapons/M16A2/UniversalAttachments20260920/Meshes/SM_M16_tactical_telescopic.uasset',
    'Weapons/HK416/CommonAttachments20260930/Meshes/SM_HK416_tactical_telescopic.uasset',
    'Weapons/A762/Accessories05/Meshes/SM_A762_tactical_telescopic.uasset',
    'Weapons/PKMLowpoly20260922/Accessories14/Meshes/SM_PKM_tactical_telescopic.uasset',
    'Weapons/SVDDragunov20260922/StockAdapter20260923/Meshes/SM_SVD_tactical_telescopic.uasset',
    'Weapons/M249/CommonParts20261108/Meshes/SM_M249_tactical_telescopic.uasset',
    'Weapons/LMG201/Accessories22/Meshes/SM_LMG201_tactical_telescopic.uasset',
    'Weapons/Super90/CommonStocks20261013/Meshes/SM_Super90_tactical_telescopic.uasset',
    'Weapons/M870/CommonFurniture20261016/Meshes/SM_M870_tactical_telescopic.uasset',
    'Weapons/Saiga12K/Detail20261018/Attachments/SM_Saiga12K_tactical_telescopic.uasset',
    # 5 WetMaterials DataAssets
    'Weapons/HK416/Reworked20260930/DA_HK416_WetMaterials.uasset',
    'Weapons/LMG201/Accessories22/DA_LMG201_AttachmentWetMaterials.uasset',
    'Weapons/M16A2/UniversalAttachments20260920/DA_M16_AttachmentWetMaterials.uasset',
    'Weapons/PKMLowpoly20260922/Finish20/DA_PKM_WetMaterials.uasset',
    'Weapons/SVDDragunov20260922/Accessories20260923/DA_SVD_AttachmentWetMaterials.uasset',
    # Gunsmith icons (PNG + uasset)
    'ColdSteelData/AttachmentIcons20260913/stock_tactical_telescopic.png',
    'ColdSteelData/AttachmentIcons20260913/stock_tactical_telescopic.uasset',
    'ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_tactical_telescopic.png',
    'ColdSteelData/AttachmentIcons20260913/FramedFirearms/stock_tactical_telescopic.uasset',
    'ColdSteelData/AttachmentIcons20260913/ue_svd_stock_tactical_telescopic.png',
    'ColdSteelData/AttachmentIcons20260913/ue_svd_stock_tactical_telescopic.uasset',
    'ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_svd_stock_tactical_telescopic.png',
    'ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_svd_stock_tactical_telescopic.uasset'
)

$Manifest = [ordered]@{
    created_at   = (Get-Date -Format 'yyyy-MM-ddTHH:mm:ssK')
    content_root = $ContentRoot
    backup_root  = $BackupRoot
    files        = @()
}

foreach ($rel in $Targets) {
    $src = Join-Path $ContentRoot $rel
    if (-not (Test-Path -LiteralPath $src)) {
        throw "Missing live asset for backup: $src"
    }
    $dst = Join-Path $BackupRoot $rel
    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
    if (-not (Test-Path -LiteralPath $dst)) {
        Copy-Item -LiteralPath $src -Destination $dst
    }
    $hDst = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
    $Manifest.files += [ordered]@{
        rel = $rel
        size = (Get-Item -LiteralPath $dst).Length
        sha256_backup = $hDst
    }
}

$Manifest | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $BackupRoot 'backup_manifest.json') -Encoding UTF8

$RestoreScript = @'
# One-click rollback: restores all 14 legacy tactical_telescopic StaticMeshes, 5 WetMaterials DAs, and 8 icons.
$ErrorActionPreference = 'Stop'
$BackupRoot  = $PSScriptRoot
$ContentRoot = 'F:\FPSGAMEData\Content'
$Manifest = Get-Content -LiteralPath (Join-Path $BackupRoot 'backup_manifest.json') -Raw | ConvertFrom-Json
foreach ($f in $Manifest.files) {
    Copy-Item -LiteralPath (Join-Path $BackupRoot $f.rel) -Destination (Join-Path $ContentRoot $f.rel) -Force
    Write-Output "RESTORED: $($f.rel)"
}
Write-Output "VKT68S_LEGACY_RESTORE_COMPLETE ($($Manifest.files.Count) files)"
'@
$RestoreScript | Set-Content -LiteralPath (Join-Path $BackupRoot 'restore_legacy_telescopic.ps1') -Encoding UTF8
Write-Output "VKT68S_BACKUP_READY: $BackupRoot ($($Manifest.files.Count) files)"
