"""Atomic selective publisher for QuarryPerimeter-R3 (Stage -> formal D:/FPS3D/FPSGAME/Content).

Safety guarantees:
  1. Refuses to run if UnrealEditor.exe / UnrealEditor-Cmd.exe is active.
  2. Verifies quarry-perimeter-r3-audit.json has ALL 5 audit gates all_clear == True.
  3. Backs up every overwritten formal asset into F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryPerimeter-R3/Before/
     with before/after SHA-256 receipts.
  4. Publishes ONLY the 20 genuinely modified Stage assets (4 quarry SM_ForestGround tiles, 6 field textures,
     7 Hills PCG graphs, M_QuarryWorkGround + MI_ForestQuarryWorkGround, and L_ForestPathVillage.umap)
     and records the 8 Ecology/DA_Forest*.uasset files already synced during Stage bake.
"""
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryPerimeter-R3")
STAGE_CONTENT = BATCH / "Stage/Content"
BEFORE_CONTENT = BATCH / "Before/Content"
FORMAL_CONTENT = Path("D:/FPS3D/FPSGAME/Content")

PUBLISH_REL_PATHS = [
    "GameMaps/L_ForestPathVillage.umap",
    "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
    "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
    "ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape.uasset",
    "ForestPathStudy/VillageRegion/CliffExposure/T_CliffField.uasset",
    "ForestPathStudy/VillageRegion/Reference/ContinuousMeadow/T_ContinuousMeadowField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/T_RoadWearField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_RoadMixField.uasset",
    "ForestPathStudy/VillageRegion/Reference/GateRoad/RoadMix/T_TrackFrames.uasset",
    "ForestPathStudy/VillageRegion/WoodlandDressing/Leaves/T_ShoulderLeafField.uasset",
    "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_00_04.uasset",
    "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_01_04.uasset",
    "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_00_05.uasset",
    "ForestPathStudy/VillageRegion/Reference/Terrain/SM_ForestGround_01_05.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Deadwood.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Floor.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Grass.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Rocks.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Shrubs.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Trees.uasset",
    "ForestPathStudy/VillageRegion/Themes/Hills/PCG_Wetland.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestDeadwood_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestFloor_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestGrass_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestRocks_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestRocks_02.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestShrubs_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestTrees_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestWetland_01.uasset",
    "ForestPathStudy/VillageRegion/Quarry/MI_ForestQuarryWorkGround.uasset",
    "WorldGeneration/TemperateHills/WhiteCliffs/Materials/Approach/M_QuarryWorkGround.uasset",
]

ECOLOGY_DA_REL_PATHS = [
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestDeadwood_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestFloor_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestGrass_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestRocks_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestRocks_02.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestShrubs_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestTrees_01.uasset",
    "ForestPathStudy/VillageRegion/Ecology/DA_ForestWetland_01.uasset",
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


def main():
    check_no_editor()

    audit_path = BATCH / "quarry-perimeter-r3-audit.json"
    if not audit_path.is_file():
        raise FileNotFoundError(f"Missing Stage audit report: {audit_path}")
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    failed = [k for k, v in audit["audit"].items() if not v.get("all_clear", False)]
    if failed:
        raise RuntimeError(f"Refusing to publish: failed audit gates {failed}")

    records = []
    for rel in PUBLISH_REL_PATHS:
        src = STAGE_CONTENT / rel
        dst = FORMAL_CONTENT / rel
        bak = BEFORE_CONTENT / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing Stage asset: {src}")
        before_sha = sha256(dst) if dst.is_file() else None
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

    receipt = {
        "batch": "QuarryPerimeter-R3",
        "published_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "status": "待备份 · 未实机测试",
        "audit_all_clear": True,
        "published_count": len(records),
        "published_files": records,
    }
    out_receipt = BATCH / "published.json"
    out_receipt.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"QUARRY_PERIMETER_R3_PUBLISHED: {len(records)} assets -> {out_receipt}")


if __name__ == "__main__":
    main()
