"""Step 0: Backup existing RoadLandscape PCG assets, L_ForestPathVillage.umap, and theme point sources
to F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58/Before/ with SHA-256 manifest & 1-click rollback.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import shutil
import sys
from pathlib import Path

PROJECT = Path("D:/FPS3D/FPSGAME")
FORMAL_CONTENT = PROJECT / "Content"  # Junction -> F:/FPSGAMEData/Content
BATCH = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/RoadVerge-R58")
BEFORE = BATCH / "Before"
HL_ROAD_THEME = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/"
    "HunterLodge-R1/TerrainBuild/Themes/RoadLandscape"
)
D_ROAD_THEME = PROJECT / "SourceAssets/HillsForestPathThemes/RoadLandscape"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def create_backup() -> Path:
    BEFORE.mkdir(parents=True, exist_ok=True)
    manifest_path = BEFORE / "backup_manifest.json"
    if manifest_path.is_file():
        print(f"[BACKUP] Existing backup manifest preserved (never overwritten): {manifest_path}")
        return manifest_path

    entries = []

    def copy_one(src: Path, rel_bucket: str):
        if not src.is_file():
            return
        dst = BEFORE / rel_bucket
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        entries.append({
            "original": str(src),
            "backup_rel": rel_bucket.replace("\\", "/"),
            "size_bytes": dst.stat().st_size,
            "sha256": sha256_file(dst),
        })

    # 1. Formal Content map & RoadLandscape PCG assets
    copy_one(FORMAL_CONTENT / "GameMaps/L_ForestPathVillage.umap", "Content/GameMaps/L_ForestPathVillage.umap")
    copy_one(
        FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
        "Content/ForestPathStudy/VillageRegion/Themes/PCG_RoadLandscape.uasset",
    )
    road_dir = FORMAL_CONTENT / "ForestPathStudy/VillageRegion/Themes/Road"
    if road_dir.is_dir():
        for f in sorted(road_dir.rglob("*.uasset")):
            rel = str(f.relative_to(FORMAL_CONTENT)).replace("\\", "/")
            copy_one(f, f"Content/{rel}")

    # 2. D-drive logical theme source (SourceAssets/HillsForestPathThemes/RoadLandscape)
    if D_ROAD_THEME.is_dir():
        for f in sorted(D_ROAD_THEME.rglob("*")):
            if f.is_file():
                rel = str(f.relative_to(D_ROAD_THEME)).replace("\\", "/")
                copy_one(f, f"D_SourceAssets_RoadLandscape/{rel}")

    # 3. F-drive latest authoritative HunterLodge-R1 RoadLandscape theme source
    if HL_ROAD_THEME.is_dir():
        for f in sorted(HL_ROAD_THEME.rglob("*")):
            if f.is_file():
                rel = str(f.relative_to(HL_ROAD_THEME)).replace("\\", "/")
                copy_one(f, f"F_HunterLodgeR1_RoadLandscape/{rel}")

    # 4. landscape_themes.json
    copy_one(
        PROJECT / "Tools/WorldGeneration/ForestVillage/landscape_themes.json",
        "D_Tools/landscape_themes.json",
    )

    manifest = {
        "batch": "RoadVerge-R58",
        "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "backup_root": str(BEFORE),
        "file_count": len(entries),
        "total_bytes": sum(e["size_bytes"] for e in entries),
        "files": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Write 1-click rollback script right inside BATCH for user convenience
    rollback_py = BATCH / "rollback_road_verge_r58.py"
    rollback_py.write_text(
        '''"""One-click rollback script for RoadVerge-R58.
Closes nothing automatically — run only when UnrealEditor is closed!
Usage: py -3.11 rollback_road_verge_r58.py
"""
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

BATCH = Path(__file__).resolve().parent
BEFORE = BATCH / "Before"
MANIFEST = json.loads((BEFORE / "backup_manifest.json").read_text(encoding="utf-8"))

res = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "(Get-Process UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id) -join ','"],
    capture_output=True, text=True, check=False,
)
if res.stdout.strip():
    raise RuntimeError(f"UnrealEditor is running (PID={res.stdout.strip()}). Close UE Editor first before rollback.")

restored = 0
for item in MANIFEST["files"]:
    src = BEFORE / item["backup_rel"]
    dst = Path(item["original"])
    if not src.is_file():
        raise FileNotFoundError(f"Missing backup file: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    h = hashlib.sha256(dst.read_bytes()).hexdigest()
    if h != item["sha256"]:
        raise RuntimeError(f"SHA-256 mismatch restoring {dst}")
    restored += 1

print(f"ROLLBACK_ROAD_VERGE_R58_OK: restored {restored} files with verified SHA-256.")
''',
        encoding="utf-8",
    )
    print(f"[BACKUP-OK] {len(entries)} files ({manifest['total_bytes'] / (1024*1024):.2f} MB) -> {BEFORE}")
    return manifest_path


if __name__ == "__main__":
    create_backup()
