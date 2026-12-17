"""Phase-2 lossless SHA-256 backup before Plan A (POM road shader) + Plan B (roadbed height relief)
+ Center-Road/Verge Realism & Hills Color Calibration (RoadVerge-R58 V5).

Preserves the original pre-R58 Before/ directory untouched and creates Before_Phase2_AB/
with a 1-click rollback script covering all terrain tiles, L_ForestPathForest.umap,
L_ForestPathVillage.umap, MF_TrailDirt & terrain master materials, HLSL shaders, and PCG assets.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"  # Junction -> F:/FPSGAMEData/Content
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58")
BEFORE_P2 = BATCH / "Before_Phase2_AB"
HL_TERRAIN = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/"
    "HunterLodge-R1/TerrainBuild/Terrain"
)
TOOLS_FV = PROJECT / "Tools/WorldGeneration/ForestVillage"
D_ROAD_THEME = PROJECT / "SourceAssets/HillsForestPathThemes/RoadLandscape"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def create_phase2_backup() -> Path:
    BEFORE_P2.mkdir(parents=True, exist_ok=True)
    manifest_path = BEFORE_P2 / "backup_manifest.json"
    if manifest_path.is_file():
        print(f"[BACKUP-P2] Existing Phase-2 backup preserved (never overwritten): {manifest_path}")
        return manifest_path

    entries = []

    def copy_one(src: Path, rel_bucket: str):
        if not src.is_file():
            return
        dst = BEFORE_P2 / rel_bucket
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        entries.append({
            "original": str(src),
            "backup_rel": rel_bucket.replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })

    # 1. Maps (Village persistent + Forest Landscape sublevel)
    copy_one(FORMAL_CONTENT / "GameMaps/L_ForestPathVillage.umap", "Content/GameMaps/L_ForestPathVillage.umap")
    copy_one(
        FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap",
        "Content/ForestPathStudy/VillageRegion/Reference/TrailLandscape/L_ForestPathForest.umap",
    )

    # 2. Road shader & terrain master materials
    for rel in (
        "ForestPathStudy/VillageRegion/Reference/MF_TrailDirt.uasset",
        "ForestPathStudy/VillageRegion/Reference/M_ForestReferenceMesh.uasset",
        "ForestPathStudy/VillageRegion/Reference/TrailCover/M_ForestVillageLandscape.uasset",
        "ForestPathStudy/VillageRegion/RiverLake/M_ForestRiverTile.uasset",
        "ForestPathStudy/VillageRegion/Plains/M_PlainsMeadowTile.uasset",
        "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    ):
        copy_one(FORMAL_CONTENT / rel, f"Content/{rel}")

    # 3. All SM_ForestGround_* terrain static mesh tiles
    terrain_dir = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Reference/Terrain"
    if terrain_dir.is_dir():
        for f in sorted(terrain_dir.glob("SM_ForestGround_*.uasset")):
            rel = str(f.relative_to(FORMAL_CONTENT)).replace("\\", "/")
            copy_one(f, f"Content/{rel}")

    # 4. RoadLandscape PCG pages & VergeR58 V4 materials/meshes
    for sub_rel in (
        "ForestPathStudy/VillageRegion/Themes/Road",
        "ForestPathStudy/VillageRegion/RoadUpgrade/VergeR58",
    ):
        sub_dir = FORMAL_CONTENT / sub_rel
        if sub_dir.is_dir():
            for f in sorted(sub_dir.rglob("*.uasset")):
                rel = str(f.relative_to(FORMAL_CONTENT)).replace("\\", "/")
                copy_one(f, f"Content/{rel}")

    # 5. HLSL shader source files & D-drive RoadLandscape theme source
    for ush in ("forest_road_mix.ush", "gate_road_surface.ush", "roadside_leaves.ush"):
        copy_one(TOOLS_FV / ush, f"D_Tools/{ush}")
    if D_ROAD_THEME.is_dir():
        for f in sorted(D_ROAD_THEME.rglob("*")):
            if f.is_file():
                rel = str(f.relative_to(D_ROAD_THEME)).replace("\\", "/")
                copy_one(f, f"D_SourceAssets_RoadLandscape/{rel}")

    # 6. Authoritative HunterLodge-R1 terrain reference files (read-only safety snapshot)
    for tf in ("region.i16", "cliff-landscape-delta.i16", "reference.f32", "meadow-fine.f32"):
        copy_one(HL_TERRAIN / tf, f"F_HunterLodgeR1_Terrain/{tf}")

    manifest = {
        "batch": "RoadVerge-R58-Phase2-AB",
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "backup_root": str(BEFORE_P2),
        "file_count": len(entries),
        "total_bytes": sum(e["size_bytes"] for e in entries),
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    rollback_py = BATCH / "rollback_road_verge_r58_phase2.py"
    rollback_py.write_text(
        '''"""One-click rollback script for RoadVerge-R58 Phase 2 (Plan A+B + Hills Calibration).
Restores L_ForestPathForest.umap, SM_ForestGround_* tiles, MF_TrailDirt & terrain masters,
HLSL shaders, L_ForestPathVillage.umap, and RoadLandscape PCG back to V4 state.
Run only when UnrealEditor is closed!
Usage: py -3.11 rollback_road_verge_r58_phase2.py
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

BATCH = Path(__file__).resolve().parent
BEFORE = BATCH / "Before_Phase2_AB"
MANIFEST = json.loads((BEFORE / "backup_manifest.json").read_text(encoding="utf-8"))

res = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
    capture_output=True, text=True, check=False,
)
if res.stdout.strip():
    raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}). Close UE Editor first.")

restored = 0
for item in MANIFEST["files"]:
    src = BEFORE / item["backup_rel"]
    dst = Path(item["original"])
    if not src.is_file():
        raise FileNotFoundError(f"Missing backup file: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    if hashlib.sha256(dst.read_bytes()).hexdigest() != item["sha256"]:
        raise RuntimeError(f"SHA-256 mismatch restoring {dst}")
    restored += 1

print(f"ROLLBACK_ROAD_VERGE_R58_PHASE2_OK: restored {restored} files with verified SHA-256.")
''',
        encoding="utf-8",
    )
    print(f"[BACKUP-P2-OK] {len(entries)} files ({manifest['total_bytes'] / (1024*1024):.2f} MB) -> {BEFORE_P2}")
    return manifest_path


if __name__ == "__main__":
    create_phase2_backup()
