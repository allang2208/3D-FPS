<#
.SYNOPSIS
Atomically publishes verified VillageDivisionUpgrade-R1 assets from isolated Stage to Formal Content.
Refuses to run if UnrealEditor / UnrealEditor-Cmd is open.
#>
param([switch]$DryRun)
$ErrorActionPreference = 'Stop'

$ue = Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue
if ($ue) {
    throw "Refusing to publish while UnrealEditor/UnrealEditor-Cmd is running: $($ue.Id -join ', ')"
}

$proj  = 'D:\FPS3D\FPSGAME'
$batch = 'F:\FPSGAMEData\ArtProduction\HillsForestPath\VillageDivisionUpgrade-R1'
$stage = "$batch\Stage"
$bak   = "$batch\Before"

if (-not (Test-Path "$bak\before_sha256.json")) {
    throw "Missing Before SHA-256 backup manifest: $bak\before_sha256.json"
}

$copySubPaths = @(
  'UnrealNormandy\Materials',
  'WorldGeneration\TemperateHills\OldChapel\Materials',
  'WorldGeneration\TemperateHills\HighVillageDefense\ChapelGatehouse',
  'WorldGeneration\TemperateHills\HighVillageDefense\ChapelGatehouse\SquareKeep',
  'WorldGeneration\TemperateHills\VillageMasonry\Relief',
  'WorldGeneration\TemperateHills\EcologyUpgrade\Receivers',
  'WorldGeneration\TemperateHills\EcologyUpgrade\Receivers\VillageWalls',
  'WorldGeneration\TemperateHills\VillageBlacksmith\ArtPassR2\Materials',
  'WorldGeneration\TemperateHills\VillageBlacksmith\Workfloor\Materials',
  'WorldGeneration\TemperateHills\VillageBlacksmith\WindowR7\Materials',
  'WorldGeneration\TemperateHills\VillageCarpenter\Props\Surfaces',
  'WorldGeneration\TemperateHills\VillageStable\PropsR43\Materials',
  'WorldGeneration\TemperateHills\VillageWindmill\Materials',
  'WorldGeneration\TemperateHills\VillageWindmill\Yard\Materials',
  'WorldGeneration\TemperateHills\VillageTradeSigns',
  'WorldGeneration\TemperateHills\AbandonedVillage',
  'Props\BlastFurnace20260923\Materials',
  'ForestPathStudy\VillageRegion\Granite',
  'ForestPathStudy\VillageRegion\RiverLake',
  'ForestPathStudy\VillageRegion\MountainObservatory\Materials'
)

$published = @()

# 1. Publish modified files (only files whose hash actually changed vs Before!)
$beforeMap = @{}
foreach ($item in (Get-Content "$bak\before_sha256.json" -Raw | ConvertFrom-Json)) {
    $beforeMap[$item.rel.ToLowerInvariant()] = $item.sha256
}

foreach ($sp in $copySubPaths) {
    $stageDir = Join-Path "$stage\Content" $sp
    $formalDir = Join-Path "$proj\Content" $sp
    if (-not (Test-Path $stageDir)) { continue }
    Get-ChildItem $stageDir -File | ForEach-Object {
        $rel = "$sp\$($_.Name)"
        $sha = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        $oldSha = $beforeMap[$rel.ToLowerInvariant()]
        if ($sha -ne $oldSha) {
            $dst = Join-Path $formalDir $_.Name
            if ($DryRun) {
                Write-Output "[DRYRUN] Publish modified: $rel"
            } else {
                Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
            }
            $published += [PSCustomObject]@{ rel = $rel; kind = 'modified'; size = $_.Length; sha256 = $sha }
        }
    }
}

# 2. Publish brand-new VillageWallV32 package folder (26 textures + 5 materials)
$v32Stage = "$stage\Content\WorldGeneration\TemperateHills\VillageWallV32"
$v32Formal = "$proj\Content\WorldGeneration\TemperateHills\VillageWallV32"
Get-ChildItem $v32Stage -Recurse -File | ForEach-Object {
    if ($_.Name -like 'ReviewScratch*') { return }
    $relFromV32 = $_.FullName.Substring($v32Stage.Length + 1)
    $rel = "WorldGeneration\TemperateHills\VillageWallV32\$relFromV32"
    $sha = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
    $dst = Join-Path $v32Formal $relFromV32
    if ($DryRun) {
        Write-Output "[DRYRUN] Publish new: $rel"
    } else {
        New-Item -ItemType Directory -Path (Split-Path $dst) -Force | Out-Null
        Copy-Item -LiteralPath $_.FullName -Destination $dst -Force
    }
    $published += [PSCustomObject]@{ rel = $rel; kind = 'new'; size = $_.Length; sha256 = $sha }
}

$receipt = [PSCustomObject]@{
    batch = 'VillageDivisionUpgrade-R1'
    published_at = (Get-Date).ToString('o')
    dry_run = [bool]$DryRun
    total_files = $published.Count
    modified_count = ($published | Where-Object { $_.kind -eq 'modified' }).Count
    new_count = ($published | Where-Object { $_.kind -eq 'new' }).Count
    rollback_script = "$batch\Rollback-VillageDivisionUpgrade.ps1"
    files = $published
}
if (-not $DryRun) {
    $receipt | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$batch\published.json" -Encoding utf8
}
Write-Output "PUBLISH_VILLAGE_DIVISION_DONE total=$($receipt.total_files) modified=$($receipt.modified_count) new=$($receipt.new_count) dryrun=$DryRun"
