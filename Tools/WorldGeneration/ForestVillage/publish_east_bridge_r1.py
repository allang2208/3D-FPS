"""Atomic selective publisher & 3-theme standalone PCG sync for EastBridge-R1.

Safety guarantees:
  1. Refuses to run if UnrealEditor.exe / UnrealEditor-Cmd.exe is active.
  2. Verifies east-bridge-r1-audit.json has all_gates_clear == True.
  3. Backs up every overwritten formal asset into F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1/Before/
     with before/after SHA-256 receipts.
  4. Publishes ONLY the genuinely new/modified Stage packages:
       - GameMaps/L_ForestPathVillage.umap
       - Entire ForestPathStudy/VillageRegion/RiverBridge/ tree (hero bridge, 5 props, 4 weathered masters & MIs)
       - Updated road shader fields & MF_TrailDirt & terrain masters (M_ForestReferenceMesh, M_ForestVillageLandscape, M_ForestRiverTile, MI_ForestRiverTilePacked)
       - Updated T_RiverLakeShoreField & T_ContinuousMeadowField & T_ShoulderLeafField
       - Updated outer terrain tiles TileY in {5, 6, 7}
       - Updated ALL 3 standalone PCG theme packages (Hills, Road, RiverLake) & Ecology
  5. Syncs updated HillsLandscape, RoadLandscape, AND RiverLakeLandscape standalone point sets into
     D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/ so all 3 themes remain independently saved & reusable!
"""
import datetime
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/EastBridge-R1")
SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/EastBridge-R1")
STAGE_CONTENT = BATCH / "Stage/Content"
BEFORE_CONTENT = BATCH / "Before/Content"
FORMAL_CONTENT = Path("D:/FPS3D/FPSGAME/Content")
FORMAL_THEMES_SRC = Path("D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes")

EXPLICIT_FILES = [
    "GameMaps/L_ForestPathVillage.umap",
    "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
    "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
    "ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/T_RoadWearField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
    "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField.uasset",
    "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/MI_ForestRiverTilePacked.uasset",
    "ForestPathStudy/VillageRegion/RiverLake/ShoreAtlas/T_RiverLakeShoreField.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_HillsLandscape.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    "ForestPathStudy/VillageRegion/Themes/PCG_RiverLakeLandscape.uasset",
] + [
    f"ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_{tx:02d}_{ty:02d}.uasset"
    for ty in (5, 6, 7) for tx in range(8)
]

PUBLISH_TREES = [
    "ForestPathStudy/VillageRegion/RiverBridge",
    "ForestPathStudy/VillageRegion/Themes/Hills",
    "ForestPathStudy/VillageRegion/Themes/Road",
    "ForestPathStudy/VillageRegion/Themes/RiverLake",
    "ForestPathStudy/VillageRegion/Ecology",
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_no_editor():
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
        capture_output=True, text=True, check=False,
    )
    pids = res.stdout.strip()
    if pids:
        raise RuntimeError(f"UnrealEditor is still running (PID={pids}). Close UE Editor before publishing!")


def sync_standalone_themes():
    """Keep all 3 standalone PCG themes cleanly synced in D:/FPS3D/FPSGAME/SourceAssets/HillsForestPathThemes/."""
    synced = []
    for tid in ("HillsLandscape", "RoadLandscape", "RiverLakeLandscape"):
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

    audit_path = BATCH / "east-bridge-r1-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing Stage audit report: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    if not audit.get("all_gates_clear", False):
        failed = [k for k, v in audit.get("audit", {}).items() if not v.get("all_clear", False)]
        raise RuntimeError(f"Refusing to publish: failed audit gates {failed}")

    rel_set = set()
    for rel in EXPLICIT_FILES:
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
        "batch": "EastBridge-R1",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "已发布 · 待备份 · 未实机 PIE 试玩",
        "audit_all_clear": True,
        "published_count": len(records),
        "synced_theme_files": synced_themes,
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"EAST_BRIDGE_R1_PUBLISHED: {len(records)} assets + {len(synced_themes)} theme files -> {out_receipt}")


if __name__ == "__main__":
    main()
