$ErrorActionPreference = 'Stop'
$ProjRoot = 'D:\FPS3D\FPSGAME'
$ContentRoot = 'D:\FPS3D\FPSGAME\Content'
$BackupDir = 'F:\FPSGAMEData\ArtProduction\M249Upgrade_20261221\Backup_BeforeReplace'
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null

$Files = @(
    'Content\Weapons\M249\SK_M249_V7.uasset',
    'Content\Weapons\M249\Bipod\SM_M249_Bipod_Base.uasset',
    'Content\Weapons\M249\Bipod\SM_M249_Bipod_LegA.uasset',
    'Content\Weapons\M249\Bipod\SM_M249_Bipod_LegB.uasset',
    'Content\Weapons\M249\SideMagazine20261108\Meshes\SM_m249_side_mag_30.uasset',
    'Content\Weapons\M249\SideMagazine20261108\Meshes\SM_m249_side_mag_45.uasset',
    'Content\Weapons\M249\Surface20261108\Materials\MI_M249_SideMagazine30_29.uasset',
    'Content\Weapons\M249\Surface20261108\Materials\MI_M249_SideMagazine45_29.uasset',
    'Content\Weapons\DroppedMagazines_20261218\SM_DropMag_m249.uasset',
    'Content\Weapons\M249_MW19_R2\Animations\A_M249_MW19_fire.uasset',
    'Content\Weapons\M249_MW19_R2\Animations\A_M249_MW19_fire_ads.uasset',
    'Content\Weapons\M249_MW19_R2\Animations\A_M249_MW19_sprint_loop.uasset',
    'Content\ColdSteelData\Icons\ue_m249.png'
)

$Manifest = @()
$RestoreLines = @(
    '$ErrorActionPreference = ''Stop''',
    '$BackupDir = Split-Path -Parent $MyInvocation.MyCommand.Path',
    '$ProjRoot = ''D:\FPS3D\FPSGAME''',
    'Write-Host "Restoring legacy M249 files from $BackupDir..."'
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

$RestoreLines += 'Write-Host "Legacy M249 restore complete. Remember to rebuild/revert C++ if rolling back iron sights."'
$Manifest | ConvertTo-Json -Depth 4 | Set-Content -Path (Join-Path $BackupDir 'backup_manifest.json') -Encoding UTF8
$RestoreLines | Set-Content -Path (Join-Path $BackupDir 'restore_legacy_m249.ps1') -Encoding UTF8

# Also copy baseline Before icon directly for Before-vs-After comparison
Copy-Item -LiteralPath (Join-Path $ProjRoot 'Content\ColdSteelData\Icons\ue_m249.png') -Destination 'D:\FPS3D\FPSGAME\Work\M249Upgrade_20261221\Audit\Before_ue_m249_icon.png' -Force
Write-Host ("BACKUP_OK count={0} dir={1}" -f $Manifest.Count, $BackupDir)
