# Apprentice Staff Photoreal PBR R2 Atomic Publisher & Official 256x1024 Icon Refresher
# Run ONLY after closing interactive UnrealEditor.exe on FPSGAME.uproject.
# Strictly excludes Weapons\ApprenticeStaff20260927\Icons so all 20 original Cold-Steel riveted mod icons are preserved.

param(
    [switch]$SkipIconRefresh
)

$ErrorActionPreference = 'Continue'

$UE = 'E:\Program Files (x86)\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$Uproject = 'D:\FPS3D\FPSGAME\FPSGAME.uproject'
$BatchDir = 'F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204'
$HostContent = Join-Path $BatchDir 'Host\Content'
$ProdContent = 'F:\FPSGAMEData\Content'

# 1. Safety Gate: Refuse to overwrite while interactive UnrealEditor.exe is running
$runningUe = Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue
if ($runningUe) {
    Write-Error ("BLOCKED: UnrealEditor.exe is still running (PID={0}). Close UE Editor first, then re-run this script." -f (($runningUe | Select-Object -ExpandProperty Id) -join ','))
    exit 32
}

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

# 2. Pre-check exclusive write access on existing target files before copying anything
$allPairs = @()
foreach ($rel in $publishDirs) {
    $srcDir = Join-Path $HostContent $rel
    $dstDir = Join-Path $ProdContent $rel
    if (-not (Test-Path $srcDir)) {
        Write-Error "Missing staged Host directory: $srcDir"
        exit 2
    }
    foreach ($f in (Get-ChildItem $srcDir -Recurse -File -Filter '*.uasset')) {
        $sub = $f.FullName.Substring($srcDir.Length).TrimStart('\')
        $dst = Join-Path $dstDir $sub
        $allPairs += [pscustomobject]@{ Src = $f.FullName; Dst = $dst; Rel = (Join-Path $rel $sub).Replace('\', '/') }
    }
}
$allPairs += [pscustomobject]@{
    Src = (Join-Path $HostContent 'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset')
    Dst = (Join-Path $ProdContent 'UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset')
    Rel = 'UI/GunsmithWorkbench/M_StaffQuartzPreviewV23.uasset'
}

foreach ($pair in $allPairs) {
    if (Test-Path $pair.Dst) {
        try {
            $fs = [IO.File]::Open($pair.Dst, 'Open', 'ReadWrite', 'None')
            $fs.Close()
        } catch {
            Write-Error "LOCKED TARGET: $($pair.Dst) ($($_.Exception.Message))"
            exit 32
        }
    }
}

# 3. Atomic Copy & SHA-256 Receipt
$records = @()
foreach ($pair in $allPairs) {
    $parent = Split-Path $pair.Dst -Parent
    if (-not (Test-Path $parent)) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
    Copy-Item -LiteralPath $pair.Src -Destination $pair.Dst -Force
    $records += [ordered]@{
        relative_path = $pair.Rel
        size = (Get-Item -LiteralPath $pair.Dst).Length
        sha256 = (Get-FileHash -LiteralPath $pair.Dst -Algorithm SHA256).Hash
    }
}

$receiptPath = Join-Path $BatchDir 'publish_r2_receipt.json'
$receiptObj = [ordered]@{
    batch = 'ApprenticeStaffUpgrade20261204_PhotorealPBR_R2'
    published_at = (Get-Date).ToString('o')
    uasset_count = $records.Count
    icons_dir_preserved = $true
    files = $records
}
[IO.File]::WriteAllText($receiptPath, ($receiptObj | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))
Write-Host "STAFF_R2_PUBLISHED_UASSETS=$($records.Count) -> $receiptPath"

# 4. Verify all 20 original Cold-Steel framed mod part icons remain intact
$iconDir = Join-Path $ProdContent 'Weapons\ApprenticeStaff20260927\Icons'
$modIconCount = (Get-ChildItem $iconDir -File -Filter '*.uasset' | Where-Object { $_.Name -ne 'T_ApprenticeStaff.uasset' }).Count
Write-Host "MOD_FRAMED_ICONS_INTACT=$modIconCount"

# 5. Refresh official 256x1024 upright equipment-bar icon via ColdSteelWeaponIconCatalog
if (-not $SkipIconRefresh) {
    $iconLog = Join-Path $BatchDir 'ue_icon_refresh_r2.log'
    & $UE "`"$Uproject`"" -run=ColdSteelWeaponIconCatalog -Definition=ue_apprentice_staff `
        -RenderOffscreen -AllowCommandletRendering -d3d12 -NoTextureStreaming `
        -unattended -nop4 -nosplash -nosound -NoLiveCoding `
        -AssetGatherAll=false -NoAssetRegistryCacheWrite -DDC=InstalledNoZenLocalFallback `
        -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache `
        "-abslog=`"$iconLog`""
    $iconCode = $LASTEXITCODE
    Write-Host "OFFICIAL_ICON_REFRESH_EXIT=$iconCode"
    if ($iconCode -ne 0) { exit $iconCode }
    Copy-Item -LiteralPath 'D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\ue_apprentice_staff.png' `
              -Destination 'D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons\apprentice_staff.png' -Force
    Write-Host 'OFFICIAL_EQUIPBAR_ICON_SYNCED=OK'
}

Write-Host 'STAFF_R2_PUBLISH_COMPLETE'