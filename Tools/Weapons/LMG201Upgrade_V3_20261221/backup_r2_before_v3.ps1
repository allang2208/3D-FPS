$ErrorActionPreference = 'Stop'
$ProjRoot = 'D:\FPS3D\FPSGAME'
$BackupDir = 'F:\FPSGAMEData\ArtProduction\LMG201Upgrade_V3_20261221\Backup_R2_BeforeV3'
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
    'Write-Host "Restoring R2 QJB-201 files from $BackupDir..."'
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
    $Manifest += [PSCustomObject]@{ RelativePath = $rel; Bytes = $len; SHA256 = $hash }
    $RestoreLines += "Copy-Item -LiteralPath (Join-Path `$BackupDir '$rel') -Destination (Join-Path `$ProjRoot '$rel') -Force"
}

$RestoreLines += 'Write-Host "R2 QJB-201 restore complete."'
$Manifest | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $BackupDir 'backup_manifest.json') -Encoding UTF8
$RestoreLines | Set-Content -Path (Join-Path $BackupDir 'restore_r2_lmg201.ps1') -Encoding UTF8
Write-Host ("BACKUP_R2_OK count={0} dir={1}" -f $Manifest.Count, $BackupDir)
