$ErrorActionPreference = 'Stop'
$ProjRoot = 'D:\FPS3D\FPSGAME'
$BackupDir = 'F:\FPSGAMEData\ArtProduction\LMG201Upgrade_20261221\Backup_BeforeReplace'
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$Files = @(
    'Content\Weapons\LMG201\Cover10\SK_LMG201_Cover10.uasset',
    'Content\Weapons\LMG201\Production20260927\SM_LMG201_FrontSight.uasset',
    'Content\Weapons\LMG201\Production20260927\SM_LMG201_RearSight.uasset',
    'Content\Weapons\LMG201\Production20260927\SM_LMG201_BipodBase.uasset',
    'Content\Weapons\LMG201\Production20260927\SM_LMG201_BipodLegA.uasset',
    'Content\Weapons\LMG201\Production20260927\SM_LMG201_BipodLegB.uasset',
    'Content\Weapons\LMG201\Drum46\SM_LMG201_LargeDrum.uasset',
    'Content\ColdSteelData\Icons\ue_lmg201.png'
)

$Manifest = @()
$RestoreLines = @(
    '$ErrorActionPreference = ''Stop''',
    '$BackupDir = Split-Path -Parent $MyInvocation.MyCommand.Path',
    '$ProjRoot = ''D:\FPS3D\FPSGAME''',
    'Write-Host "Restoring legacy QJB-201 files from $BackupDir..."'
)

foreach ($rel in $Files) {
    $src = Join-Path $ProjRoot $rel
    if (-not (Test-Path $src)) {
        Write-Warning "SKIP missing: $src"
        continue
    }
    $dst = Join-Path $BackupDir $rel
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
    Copy-Item -LiteralPath $src -Destination $dst -Force
    $hash = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
    $len = (Get-Item -LiteralPath $src).Length
    $Manifest += [PSCustomObject]@{
        RelativePath = $rel
        Bytes = $len
        SHA256 = $hash
    }
    $RestoreLines += "Copy-Item -LiteralPath (Join-Path `$BackupDir '$rel') -Destination (Join-Path `$ProjRoot '$rel') -Force"
}

$RestoreLines += 'Write-Host "Legacy QJB-201 restore complete."'
$Manifest | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $BackupDir 'backup_manifest.json') -Encoding UTF8
$RestoreLines | Set-Content -Path (Join-Path $BackupDir 'restore_legacy_lmg201.ps1') -Encoding UTF8

# Save Before icon snapshot for Before-vs-After comparison
New-Item -ItemType Directory -Force -Path 'D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Inspect' | Out-Null
Copy-Item -LiteralPath (Join-Path $ProjRoot 'Content\ColdSteelData\Icons\ue_lmg201.png') -Destination 'D:\FPS3D\FPSGAME\Work\LMG201Upgrade_20261221\Inspect\Before_ue_lmg201_icon.png' -Force
Write-Host ("BACKUP_OK count={0} dir={1}" -f $Manifest.Count, $BackupDir)
