# Phase 5 Storage Governance for ApprenticeStaff20260927 (Strict WORKFLOW.md §4.1 Compliance):
#   Part A: Verify zero references across all active staff packages & DA_MeleeWetMaterials, then archive
#           obsolete historical Content subdirectories on F drive to F:/FPSGAMEData/trash/ApprenticeStaffUpgrade20261204/
#           with full SHA-256 manifest saved outside trash.
#   Part B: Safely copy legacy 1.39 GB D:/FPS3D/FPSGAME/SourceAssets/ApprenticeStaff20260927 to
#           F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/ApprenticeStaff20260927, verify 100% SHA-256 match,
#           then replace the D-drive entry with a directory junction pointing to F (zero data loss, 100% compat).
param(
    [switch]$WhatIf
)
$ErrorActionPreference = 'Stop'

$StaffContent = 'F:\FPSGAMEData\Content\Weapons\ApprenticeStaff20260927'
$BatchDir = 'F:\FPSGAMEData\ArtProduction\ApprenticeStaff\Upgrade20261204'
$TrashContent = 'F:\FPSGAMEData\trash\ApprenticeStaffUpgrade20261204\Content\Weapons\ApprenticeStaff20260927'
$DSource = 'D:\FPS3D\FPSGAME\SourceAssets\ApprenticeStaff20260927'
$FSource = 'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ApprenticeStaff20260927'

New-Item -ItemType Directory -Force -Path $BatchDir | Out-Null

# =============================================================================
# Part A: Zero-Reference Audit & Same-Drive Archive of Obsolete UE Packages
# =============================================================================
Write-Host '=== Part A: Auditing References Across Active Staff Packages ==='
$activeRoots = @(
    "$StaffContent\Meshes",
    "$StaffContent\Icons",
    "$StaffContent\Upgrade20261204",
    "$StaffContent\QuartzAimV22",
    "$StaffContent\SolidRepairV19\Materials",
    "$StaffContent\ElementHeadsV37\Materials",
    "$StaffContent\ElementHeadsV38\Materials",
    "$StaffContent\CrownRefinement20261009\Materials",
    "$StaffContent\RuneRefinement20261009\Materials",
    "$StaffContent\RuneRefinement20261009\Textures",
    "$StaffContent\GripTailRefinement20261009\Materials",
    'F:\FPSGAMEData\Content\UI\GunsmithWorkbench\M_StaffQuartzPreviewV23.uasset',
    'F:\FPSGAMEData\Content\Weather\MeleeWetness20261002\DA_MeleeWetMaterials.uasset'
)

$referencedPaths = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($root in $activeRoots) {
    if (-not (Test-Path $root)) { continue }
    $items = if ((Get-Item $root).PSIsContainer) { Get-ChildItem $root -Recurse -File -Filter '*.uasset' } else { @(Get-Item $root) }
    foreach ($f in $items) {
        $ascii = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($f.FullName))
        foreach ($m in [regex]::Matches($ascii, '/Game/Weapons/ApprenticeStaff20260927/[A-Za-z0-9_/]+')) {
            [void]$referencedPaths.Add($m.Value)
        }
    }
}
Write-Host "ACTIVE_REF_STRINGS_FOUND=$($referencedPaths.Count)"

$candidateRetiredDirs = @(
    'BranchCrystalV18',
    'QuartzMilkV20',
    'QuartzCraftV34',
    'QuartzSurfaceV35',
    'QuartzOpticsV36',
    'QuartzWearV40',
    'QuartzPolishV41',
    'SilhouetteV39',
    'CrystalCraftV33',
    'ElementPolishV42',
    'BarkRebuildV21',
    'SolidRepairV19\Meshes',
    'SolidRepairV19\PreviousMeshes',
    'ElementHeadsV37\Meshes',
    'ElementHeadsV37\PreviousMeshes',
    'ElementHeadsV38\Meshes',
    'ElementHeadsV38\PreviousMeshes',
    'CrownRefinement20261009\Before',
    'CrownRefinement20261009\Meshes',
    'RuneRefinement20261009\Before',
    'RuneRefinement20261009\Meshes',
    'GripTailRefinement20261009\Meshes'
)

$archivedRecords = @()
$skippedReferenced = @()
$freedContentBytes = [int64]0

foreach ($relDir in $candidateRetiredDirs) {
    $fullDir = Join-Path $StaffContent $relDir
    if (-not (Test-Path $fullDir)) { continue }
    $pkgPrefix = '/Game/Weapons/ApprenticeStaff20260927/' + $relDir.Replace('\', '/') + '/'
    $hits = @($referencedPaths | Where-Object { $_.StartsWith($pkgPrefix, [StringComparison]::OrdinalIgnoreCase) })
    if ($hits.Count -gt 0) {
        Write-Host "SKIP_REFERENCED $relDir (hits=$($hits.Count): $($hits[0]))"
        $skippedReferenced += [ordered]@{ dir = $relDir; hits = $hits }
        continue
    }
    $files = Get-ChildItem $fullDir -Recurse -File
    foreach ($f in $files) {
        $sub = $f.FullName.Substring($StaffContent.Length).TrimStart('\')
        $dst = Join-Path $TrashContent $sub
        $sha = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
        if (-not $WhatIf) {
            New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
            Move-Item -LiteralPath $f.FullName -Destination $dst -Force
            $shaCheck = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
            if ($shaCheck -ne $sha) { throw "SHA-256 mismatch moving $sub" }
        }
        $freedContentBytes += $f.Length
        $archivedRecords += [ordered]@{
            original = $f.FullName
            trash = $dst
            size = $f.Length
            sha256 = $sha
            reason = 'Unreferenced historical staff iteration superseded by ApprenticeStaffUpgrade20261204'
        }
    }
    if (-not $WhatIf) {
        # Remove now-empty archived subdir tree
        if ((Get-ChildItem $fullDir -Recurse -File -ErrorAction SilentlyContinue).Count -eq 0) {
            Remove-Item -LiteralPath $fullDir -Recurse -Force
        }
    }
    Write-Host "ARCHIVED_DIR $relDir files=$($files.Count)"
}

$retManifest = [ordered]@{
    batch = 'ApprenticeStaffUpgrade20261204'
    what_if = [bool]$WhatIf
    archived_file_count = $archivedRecords.Count
    freed_content_mb = [Math]::Round($freedContentBytes / 1MB, 2)
    skipped_referenced = $skippedReferenced
    files = $archivedRecords
}
[IO.File]::WriteAllText((Join-Path $BatchDir 'retired_packages_manifest.json'), ($retManifest | ConvertTo-Json -Depth 5), [Text.UTF8Encoding]::new($false))
Write-Host "PART_A_DONE archived=$($archivedRecords.Count) freed_mb=$([Math]::Round($freedContentBytes/1MB,2)) skipped=$($skippedReferenced.Count)"

# =============================================================================
# Part B: Safely Migrate Legacy D:/FPS3D/FPSGAME/SourceAssets/ApprenticeStaff20260927 -> F + Junction
# =============================================================================
Write-Host '=== Part B: D->F Legacy SourceAssets Migration + Junction ==='
$dItem = Get-Item -LiteralPath $DSource -ErrorAction Stop
if ($dItem.LinkType) {
    Write-Host "ALREADY_LINKED $DSource -> $($dItem.Target)"
} else {
    # Safety check: verify zero inner reparse points/junctions inside tree
    $innerLinks = Get-ChildItem -LiteralPath $DSource -Recurse -Force -ErrorAction SilentlyContinue | Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint }
    if ($innerLinks) {
        throw "Aborting migration: inner reparse points found inside $DSource"
    }
    $srcFiles = Get-ChildItem -LiteralPath $DSource -Recurse -File
    $totalBytes = ($srcFiles | Measure-Object -Property Length -Sum).Sum
    Write-Host "MIGRATING $($srcFiles.Count) files ($([Math]::Round($totalBytes/1MB,2)) MB): $DSource -> $FSource"
    $migRecords = @()
    $mismatches = 0
    if (-not $WhatIf) {
        New-Item -ItemType Directory -Force -Path $FSource | Out-Null
        foreach ($f in $srcFiles) {
            $rel = $f.FullName.Substring($DSource.Length).TrimStart('\')
            $dst = Join-Path $FSource $rel
            New-Item -ItemType Directory -Force -Path (Split-Path $dst -Parent) | Out-Null
            Copy-Item -LiteralPath $f.FullName -Destination $dst -Force
            $hSrc = (Get-FileHash -LiteralPath $f.FullName -Algorithm SHA256).Hash
            $hDst = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash
            if ($hSrc -ne $hDst) { $mismatches++ }
            $migRecords += [ordered]@{ rel = $rel.Replace('\', '/'); size = $f.Length; sha256 = $hDst }
        }
        if ($mismatches -ne 0) { throw "ABORTING D->F switch: $mismatches SHA-256 mismatches!" }
        if ($migRecords.Count -ne $srcFiles.Count) { throw "ABORTING D->F switch: count mismatch!" }

        $migManifest = [ordered]@{
            batch = 'ApprenticeStaffUpgrade20261204'
            logical_entry = $DSource
            physical_target = $FSource
            file_count = $migRecords.Count
            total_mb = [Math]::Round($totalBytes / 1MB, 2)
            sha256_mismatches = $mismatches
            files = $migRecords
        }
        [IO.File]::WriteAllText((Join-Path $BatchDir 'd_to_f_migration_manifest.json'), ($migManifest | ConvertTo-Json -Depth 4), [Text.UTF8Encoding]::new($false))

        # Switch D-drive directory to junction after 100% SHA-256 verification
        $tempOld = $DSource + '_old_verified_delete'
        Rename-Item -LiteralPath $DSource -NewName (Split-Path $tempOld -Leaf)
        cmd /c mklink /J "`"$DSource`"" "`"$FSource`"" | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Rename-Item -LiteralPath $tempOld -NewName (Split-Path $DSource -Leaf)
            throw "Failed creating junction $DSource -> $FSource"
        }
        Remove-Item -LiteralPath $tempOld -Recurse -Force
        $jCheck = Get-Item -LiteralPath $DSource
        Write-Host "PART_B_DONE junction=$($jCheck.LinkType) target=$($jCheck.Target) freed_d_mb=$([Math]::Round($totalBytes/1MB,2)) sha256_mismatches=0"
    }
}
