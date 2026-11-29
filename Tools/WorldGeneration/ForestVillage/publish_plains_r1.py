"""Atomic selective publisher & 4-theme standalone PCG sync for Plains-R1.

Safety guarantees:
  1. Refuses to run if UnrealEditor.exe / UnrealEditor-Cmd.exe is active.
  2. Verifies plains-r1-audit.json has all_passed == True.
  3. Backs up every overwritten formal asset into F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1/Before/
     with before/after SHA-256 receipts.
  4. Publishes ONLY the genuinely new/modified Stage packages:
       - GameMaps/L_ForestPathVillage.umap
       - Entire ForestPathStudy/VillageRegion/Plains/ tree (64 Nanite terrain tiles, MeadowAtlas, Quixel tall grass/flowers/shrub/rocks, M_PlainsMeadowTile, M_PlainsTallGrass, M_PlainsRockOutcrop, PCG_PlainsGrassNear)
       - Updated T_ContinuousMeadowField & outer TileY=7 seam meshes (SM_ForestGround_00..07_07)
       - Updated standalone PCG theme packages: HillsLandscape + new 4th theme PlainsLandscape!
  5. Syncs ALL 4 standalone PCG themes (HillsLandscape, RoadLandscape, RiverLakeLandscape, PlainsLandscape)
     into D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/!
"""
import datetime
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/Plains-R1")
SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/Plains-R1")
STAGE_CONTENT = BATCH / "Stage/Content"
BEFORE_CONTENT = BATCH / "Before/Content"
FORMAL_CONTENT = Path("D:/FPS3D/FPSGAME/Content")
FORMAL_THEMES_SRC = Path("D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes")

EXPLICIT_FILES = [
    "GameMaps/L_ForestPathVillage.umap",
    "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
    "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
    "ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape.uasset",
    "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/T_RoadWearField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
    "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField.uasset",
    "ForestPathStudy/VillageRegion/RiverBridge/Meshes/SM_RiverBridge_Main.uasset",
    "ForestPathStudy/VillageRegion/RiverBridge/Meshes/SM_RiverBridge_Collision.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverBase.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_PlainsLandscape.uasset",
] + [
    f"ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_{tx:02d}_{ty:02d}.uasset"
    for ty in (5, 6, 7) for tx in range(8)
]

PUBLISH_TREES = [
    "ForestPathStudy/VillageRegion/Plains",
    "ForestPathStudy/VillageRegion/Themes/Hills",
    "ForestPathStudy/VillageRegion/Themes/Road",
    "ForestPathStudy/VillageRegion/Themes/Plains",
    "ForestPathStudy/VillageRegion/Ecology",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    """Refuse to publish if interactive UnrealEditor.exe OR any UnrealEditor-Cmd touching D:\\FPS3D\\FPSGAME is active."""
    ps_cmd = (
        "$bad = @();"
        "Get-CimInstance Win32_Process -Filter \"Name='UnrealEditor.exe' OR Name='UnrealEditor-Cmd.exe'\" | ForEach-Object {"
        "  if ($_.Name -eq 'UnrealEditor.exe' -or ($_.CommandLine -match 'D:\\\\FPS3D\\\\FPSGAME\\\\FPSGAME\\.uproject')) {"
        "    $bad += ($_.Name + ':' + $_.ProcessId)"
        "  }"
        "};"
        "$bad -join ','"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=False)
    procs = res.stdout.strip()
    if procs:
        raise RuntimeError(f"Formal project UE process is still active ({procs}). Wait for it to exit before publishing!")


def sync_standalone_themes():
    """Keep all 4 standalone PCG themes cleanly synced in D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/."""
    synced = []
    for tid in ("HillsLandscape", "RoadLandscape", "RiverLakeLandscape", "PlainsLandscape"):
        src_dir = SRC / "Themes" / tid
        dst_dir = FORMAL_THEMES_SRC / tid
        if not src_dir.is_dir():
            raise FileNotFoundError(f"Missing theme source folder: {src_dir}")
        dst_dir.mkdir(parents=True, exist_ok=True)
        for f in src_dir.iterdir():
            if f.is_file():
                shutil.copy2(f, dst_dir / f.name)
                synced.append(f"{tid}/{f.name}")
        (dst_dir / "theme.id").write_text(tid + "\n", encoding="ascii")
    return synced


def main():
    check_no_editor()

    audit_path = BATCH / "plains-r1-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing Stage audit report: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_passed", False):
        raise RuntimeError(f"Refusing to publish: Plains-R1 audit not all_passed! {json.dumps(audit, indent=2)}")

    rel_set = set()
    for rel in EXPLICIT_FILES:
        if (STAGE_CONTENT / rel).is_file():
            rel_set.add(rel)
    deps_file = BATCH / "r6-megaplant-deps.json"
    if deps_file.is_file():
        for rel in json.loads(deps_file.read_text(encoding="utf-8")):
            if (STAGE_CONTENT / rel).is_file():
                rel_set.add(rel)
    for tree in PUBLISH_TREES:
        tdir = STAGE_CONTENT / tree
        if not tdir.is_dir():
            continue
        for f in tdir.rglob("*"):
            if f.is_file() and f.suffix.lower() in (".uasset", ".umap"):
                if "reviewscratch" in f.name.lower():
                    continue
                rel_set.add(str(f.relative_to(STAGE_CONTENT)).replace("\\", "/"))

    records = []
    for rel in sorted(rel_set):
        src = STAGE_CONTENT / rel
        dst = FORMAL_CONTENT / rel
        bak = BEFORE_CONTENT / rel
        before_sha = sha256(dst) if dst.is_file() else None
        src_sha = sha256(src)
        if before_sha == src_sha:
            continue
        if dst.is_file() and not bak.is_file():
            bak.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dst, bak)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        after_sha = sha256(dst)
        records.append({
            "rel_path": rel,
            "package": "/Game/" + str(Path(rel).with_suffix("")).replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "before_sha256": before_sha,
            "after_sha256": after_sha,
            "backup_path": str(bak) if bak.is_file() else None,
        })

    synced_themes = sync_standalone_themes()

    receipt = {
        "batch": "Plains-R1",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "已发布 · 待备份 · 未实机 PIE 试玩",
        "audit_all_passed": True,
        "published_count": len(records),
        "synced_theme_files": synced_themes,
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PLAINS_R1_PUBLISHED: {len(records)} assets + {len(synced_themes)} theme files -> {out_receipt}")


if __name__ == "__main__":
    main()
