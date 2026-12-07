# Isolated UE 5.8 Staff Upgrade Pipeline (NullRHI Install -> D3D12 QA & Icons -> Compose -> Import Icons -> Atomic Publish)
param(
    [switch]$SkipInstall,
    [switch]$SkipPublish
)
$ErrorActionPreference = 'Stop'

$UE = 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$ToolsDir = 'D:\FPS3D\FPSGAME\Tools\Weapons\ApprenticeStaffUpgrade20261204'
$BatchDir = 'F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204'
$BeforeDir = Join-Path $BatchDir 'Before'
$HostRoot = Join-Path $BatchDir 'Host'
$HostContent = Join-Path $HostRoot 'Content'
$ProdContent = 'F:\FPSGAMEData\Content'

New-Item -ItemType Directory -Force -Path $BatchDir, $BeforeDir, $HostContent | Out-Null

# Step 0: SHA-256 Backup of production directories that will be upgraded
$BackupManifest = Join-Path $BatchDir 'before_backup_manifest.json'
if (-not (Test-Path $BackupManifest)) {
    Write-Host '=== Step 0: SHA-256 Backup of Existing Staff Packages ==='
    $backupRecords = @()
    $relTargets = @(
        'Weapons\ApprenticeStaff20260927\Meshes',
        'Weapons\ApprenticeStaff20260927\Icons',
        'Weapons\ApprenticeStaff20260927\QuartzAimV22',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV37\Materials',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV38\Materials',
        'Weapons\ApprenticeStaff20260927\CrownRefinement20261009\Materials',
        'Weapons\ApprenticeStaff20260927\RuneRefinement20261009\Materials',
        'Weapons\ApprenticeStaff20260927\GripTailRefinement20261009\Materials',
        'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset'
    )
    foreach ($rel in $relTargets) {
        $src = Join-Path $ProdContent $rel
        if (-not (Test-Path $src)) { continue }
        $files = if ((Get-Item $src).PSIsContainer) { Get-ChildItem $src -Recurse -File } else { @(Get-Item $src) }
        foreach ($f in $files) {
            $subRel = $f.FullName.Substring($ProdContent.Length).TrimStart('\')
            $dst = Join-Path $BeforeDir $subRel
            New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
            Copy-Item -LiteralPath $f.FullName -Destination $dst -Force
            $backupRecords += [ordered]@{
                relative_path = $subRel.Replace('\', '/')
                size = $f.Length
                sha256 = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
            }
        }
    }
    [IO.File]::WriteAllText($BackupManifest, ($backupRecords | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
    Write-Host "BACKUP_DONE files=$($backupRecords.Count) -> $BeforeDir"
}

# Step 1: Populate Isolated Host (no Game DLL, fast & zero contention with parallel UBT builds)
$HostUproject = Join-Path $HostRoot 'StaffUpgradeHost.uproject'
$Descriptor = [ordered]@{
    FileVersion = 3
    EngineAssociation = '5.8'
    Category = ''
    Description = 'Isolated Apprentice Staff Upgrade 20261204 Host'
    Plugins = @(
        @{ Name = 'PythonScriptPlugin'; Enabled = $true },
        @{ Name = 'EditorScriptingUtilities'; Enabled = $true }
    )
}
[IO.File]::WriteAllText($HostUproject, ($Descriptor | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))

if (-not $SkipInstall) {
    Write-Host '=== Step 1: Stage Required Read-Only Dependencies in Isolated Host ==='
    $stageDirs = @(
        'Weapons\ApprenticeStaff20260927\Meshes',
        'Weapons\ApprenticeStaff20260927\Icons',
        'Weapons\ApprenticeStaff20260927\SolidRepairV19',
        'Weapons\ApprenticeStaff20260927\QuartzAimV22',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV37',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV38',
        'Weapons\ApprenticeStaff20260927\CrownRefinement20261009',
        'Weapons\ApprenticeStaff20260927\RuneRefinement20261009',
        'Weapons\ApprenticeStaff20260927\GripTailRefinement20261009',
        'Weapons\ApprenticeStaff20260927\Materials',
        'Weapons\ApprenticeStaff20260927\Textures'
    )
    foreach ($rel in $stageDirs) {
        $src = Join-Path $ProdContent $rel
        $dst = Join-Path $HostContent $rel
        if (Test-Path $src) {
            New-Item -ItemType Directory -Force -Path $dst | Out-Null
            Copy-Item -Path (Join-Path $src '*') -Destination $dst -Recurse -Force
        }
    }
    $singleDeps = @(
        'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset',
        'UI\GunsmithWorkbench\T_StudioEnvironment.uasset',
        'Vefects\Free_Fire\Shared\Textures\T_VFX_Noise_01.uasset',
        'Vefects\Free_Fire\Shared\Textures\T_VFX_Smoke_01.uasset',
        'UnrealNormandy\Textures\T_WoodSurface_00A_BaseColor.uasset',
        'UnrealNormandy\Textures\T_WoodSurface_00A_Normal.uasset',
        'UnrealNormandy\Textures\T_WoodSurface_00A_RHAOM.uasset',
        'Weather\Materials\MPC_FPS_Weather.uasset',
        'SubstrateMaterials\Textures\03_Metals\T_Metal_Wear_01_N.uasset',
        'SubstrateMaterials\Textures\03_Metals\T_Metal_Wear_01_R.uasset',
        'SubstrateMaterials\Textures\03_Metals\T_Metal_Steel_Brushed_Vertical_N.uasset',
        'SubstrateMaterials\Textures\03_Metals\T_Metal_Steel_Brushed_Vertical_R.uasset',
        'Dungeons\FacilitySurfaceUpgrade20261108\Textures\T_DirtyMetal_MR_4K.uasset',
        'Dungeons\FacilitySurfaceUpgrade20261108\Textures\T_Tiling_Rust_Albedo.uasset',
        'Dungeons\FacilitySurfaceUpgrade20261108\Textures\T_Tiling_Rust_ORM.uasset',
        'Dungeons\FacilitySurfaceUpgrade20261108\Textures\T_Tiling_Rust_Normal.uasset',
        'Dungeons\FacilitySurfaceUpgrade20261108\Textures\T_Grain_Normal.uasset',
        'Dungeons\AtmosphereV2\RoomInteriors\WorkshopTools\Textures\T_WSTools_Timber_BaseColor.uasset',
        'Dungeons\AtmosphereV2\RoomInteriors\WorkshopTools\Textures\T_WSTools_Timber_Normal.uasset',
        'Dungeons\AtmosphereV2\RoomInteriors\WorkshopTools\Textures\T_WSTools_Timber_Roughness.uasset',
        'UndergroundTunnel\Textures\Concrete\T_Detail_Concrete01a_Normal.uasset'
    )
    foreach ($rel in $singleDeps) {
        $src = Join-Path $ProdContent $rel
        $dst = Join-Path $HostContent $rel
        if (-not (Test-Path $src)) { throw "Missing required dependency: $src" }
        New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
        Copy-Item -LiteralPath $src -Destination $dst -Force
    }

    Write-Host '=== Step 2: Isolated UE 5.8 Install (-NullRHI: Textures, Materials, VFX, Meshes, 4-LODs) ==='
    $InstallLog = Join-Path $BatchDir 'ue_install.log'
    & $UE "`"$HostUproject`"" /Engine/Maps/Entry -run=pythonscript "-script=`"$ToolsDir\install_staff_upgrade_ue.py`"" `
        -NullRHI -unattended -nop4 -nosplash -nosound -NoLiveCoding `
        -AssetGatherAll=false -NoAssetRegistryCacheWrite -DDC=InstalledNoZenLocalFallback `
        -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache `
        "-abslog=`"$InstallLog`""
    Write-Host "UE_INSTALL_EXIT=$LASTEXITCODE"
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host '=== Step 3: Isolated UE 5.8 D3D12 Visual QA + 21 Icon Studio Capture ==='
$QaLog = Join-Path $BatchDir 'ue_qa_icons.log'
& $UE "`"$HostUproject`"" /Engine/Maps/Entry -run=pythonscript "-script=`"$ToolsDir\render_staff_icons_and_qa_ue.py`"" `
    -RenderOffscreen -AllowCommandletRendering -d3d12 -NoTextureStreaming `
    -unattended -nop4 -nosplash -nosound -NoLiveCoding `
    -AssetGatherAll=false -NoAssetRegistryCacheWrite -DDC=InstalledNoZenLocalFallback `
    -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache `
    "-abslog=`"$QaLog`""
Write-Host "UE_QA_ICONS_EXIT=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host '=== Step 4: Composite 21 RGBA Icons & Build 5 D3D12 QA Contact Sheets ==='
python "$ToolsDir\compose_icons_and_qa_sheets.py"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host '=== Step 5: Import 21 Composited RGBA Icons into Isolated Host (-NullRHI) ==='
$IconImportLog = Join-Path $BatchDir 'ue_icons_import.log'
& $UE "`"$HostUproject`"" /Engine/Maps/Entry -run=pythonscript "-script=`"$ToolsDir\import_staff_icons_ue.py`"" `
    -NullRHI -unattended -nop4 -nosplash -nosound -NoLiveCoding `
    -AssetGatherAll=false -NoAssetRegistryCacheWrite -DDC=InstalledNoZenLocalFallback `
    -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache `
    "-abslog=`"$IconImportLog`""
Write-Host "UE_ICONS_IMPORT_EXIT=$LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

if (-not $SkipPublish) {
    Write-Host '=== Step 6: Atomic Publish Upgraded Staff Packages to Production F:/FPSGAMEData/Content/ ==='
    $publishDirs = @(
        'Weapons\ApprenticeStaff20260927\Upgrade20261204',
        'Weapons\ApprenticeStaff20260927\Meshes',
        'Weapons\ApprenticeStaff20260927\QuartzAimV22',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV37\Materials',
        'Weapons\ApprenticeStaff20260927\ElementHeadsV38\Materials',
        'Weapons\ApprenticeStaff20260927\CrownRefinement20261009\Materials',
        'Weapons\ApprenticeStaff20260927\RuneRefinement20261009\Materials',
        'Weapons\ApprenticeStaff20260927\GripTailRefinement20261009\Materials'
    )
    $pubCount = 0
    foreach ($rel in $publishDirs) {
        $src = Join-Path $HostContent $rel
        $dst = Join-Path $ProdContent $rel
        if (-not (Test-Path $src)) { throw "Missing staged publish dir: $src" }
        New-Item -ItemType Directory -Force -Path $dst | Out-Null
        $files = Get-ChildItem $src -Recurse -File -Filter '*.uasset'
        foreach ($f in $files) {
            $sub = $f.FullName.Substring($src.Length).TrimStart('\')
            $target = Join-Path $dst $sub
            New-Item -ItemType Directory -Force -Path (Split-Path $target -Parent) | Out-Null
            Copy-Item -LiteralPath $f.FullName -Destination $target -Force
            $pubCount++
        }
    }
    # Publish UI workbench preview quartz material
    $prevSrc = Join-Path $HostContent 'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset'
    $prevDst = Join-Path $ProdContent 'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset'
    Copy-Item -LiteralPath $prevSrc -Destination $prevDst -Force
    $pubCount++

    # Sync ColdSteelData inventory PNG icon + legacy alias
    $heroPng = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20261204\Export\Icons\T_ApprenticeStaff.png'
    Copy-Item -LiteralPath $heroPng -Destination 'D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_apprentice_staff.png' -Force
    Copy-Item -LiteralPath $heroPng -Destination 'D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\apprentice_staff.png' -Force

    Write-Host "STAFF_UPGRADE_PUBLISHED_UASSETS=$pubCount"
}
Write-Host 'STAFF_UPGRADE_PIPELINE_COMPLETE'
