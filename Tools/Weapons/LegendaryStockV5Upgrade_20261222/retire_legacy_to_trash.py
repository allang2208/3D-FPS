"""Same-drive retirement of legacy V3 legendary_adjustable_tactical_stock assets.
Strict WORKFLOW.md §4.1 same-drive rules:
  - F:\\FPSGAMEData\\Content\\... -> F:\\FPSGAMEData\\trash\\LegendaryStockV5Upgrade_20261222\\Content\\...
    (physical F: source path; NEVER crosses D:\\FPS3D\\FPSGAME\\Content NTFS junction)
  - D:\\FPS3D\\FPSGAME\\SourceAssets\\... -> D:\\FPS3D\\FPSGAME\\trash\\LegendaryStockV5Upgrade_20261222\\SourceAssets\\...
Writes full SHA-256 reversible manifest OUTSIDE trash/ at:
  F:\\FPSGAMEData\\ArtProduction\\LegendaryStockV5Upgrade_20261222\\retired.json
"""
import hashlib
import json
import os
import shutil
from datetime import datetime
from pathlib import Path

F_CONTENT = Path(r"F:\FPSGAMEData\Content")
F_TRASH = Path(r"F:\FPSGAMEData\trash\LegendaryStockV5Upgrade_20261222\Content")

D_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets")
D_TRASH = Path(r"D:\FPS3D\FPSGAME\trash\LegendaryStockV5Upgrade_20261222\SourceAssets")

MANIFEST = Path(r"F:\FPSGAMEData\ArtProduction\LegendaryStockV5Upgrade_20261222\retired.json")
MANIFEST.parent.mkdir(parents=True, exist_ok=True)

F_REL_FILES = [
    # M249 legacy V3 (replaced 2026-12-21 by SM_TacticalStock_M249, orphaned)
    r"Weapons\M249\CommonParts20261108\Meshes\SM_M249_legendary_adjustable_tactical_stock.uasset",
    # M870 legacy V3 (replaced 2026-12-22 by SM_TacticalStock_M870)
    r"Weapons\M870\CommonFurniture20261016\Meshes\SM_M870_legendary_adjustable_tactical_stock.uasset",
    # Super90 legacy V3 + its 4 exclusively referenced V3 MI overrides (replaced 2026-12-22 by SM_TacticalStock_Super90)
    r"Weapons\Super90\CommonStocks20261013\Meshes\SM_Super90_legendary_adjustable_tactical_stock.uasset",
    r"Weapons\Super90\CommonStocks20261013\Materials\MI_Super90_legendary_adjustable_tactical_stock_0.uasset",
    r"Weapons\Super90\CommonStocks20261013\Materials\MI_Super90_legendary_adjustable_tactical_stock_2.uasset",
    r"Weapons\Super90\CommonStocks20261013\Materials\MI_Super90_legendary_adjustable_tactical_stock_4.uasset",
    r"Weapons\Super90\CommonStocks20261013\Materials\MI_Super90_legendary_adjustable_tactical_stock_5.uasset",
    # Saiga-12K legacy V3 live + 4 orphaned duplicates (replaced 2026-12-22 by SM_TacticalStock_Saiga12K)
    r"Weapons\Saiga12K\Detail20261018\Attachments\SM_Saiga12K_legendary_adjustable_tactical_stock.uasset",
    r"Weapons\Saiga12K\Closure20261018\Attachments\SM_Saiga12K_legendary_adjustable_tactical_stock.uasset",
    r"Weapons\Saiga12K\SurfaceRebuild20261018\Attachments\SM_Saiga12K_legendary_adjustable_tactical_stock.uasset",
    r"Weapons\Saiga12K\Refined20261017\Attachments\SM_Saiga12K_legendary_adjustable_tactical_stock.uasset",
    r"Weapons\Saiga12K\Common20261017\Meshes\SM_Saiga12K_legendary_adjustable_tactical_stock.uasset",
]

D_REL_FILES = [
    # M870 legacy V3 sources
    r"M870CommonFurniture20261016\Inputs\legendary_adjustable_tactical_stock.fbx",
    r"M870CommonFurniture20261016\Meshes\SM_M870_legendary_adjustable_tactical_stock.fbx",
    r"M870CommonFurniture20261016\Meshes\SM_M870_legendary_adjustable_tactical_stock_Editable.blend",
    # Super90 legacy V3 sources
    r"Super90CommonStocks20261013\Inputs\legendary_adjustable_tactical_stock.fbx",
    r"Super90CommonStocks20261013\Meshes\SM_Super90_legendary_adjustable_tactical_stock.fbx",
    r"Super90CommonStocks20261013\legendary_adjustable_tactical_stock_Editable.blend",
    # M249 legacy V3 sources
    r"M249Orpind20261107\Repair13\Input\SM_legendary_adjustable_tactical_stock.fbx",
    r"M249Orpind20261107\Repair13\Exports\SM_M249_legendary_adjustable_tactical_stock.blend",
    r"M249Orpind20261107\Repair13\Exports\SM_M249_legendary_adjustable_tactical_stock.fbx",
    r"M249Orpind20261107\Repair16\Exports\SM_M249_legendary_adjustable_tactical_stock.blend",
    r"M249Orpind20261107\Repair16\Exports\SM_M249_legendary_adjustable_tactical_stock.fbx",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def move_same_drive(src: Path, dst: Path):
    assert src.drive.upper() == dst.drive.upper(), f"Cross-drive move forbidden: {src} -> {dst}"
    assert src.exists(), f"Missing source file: {src}"
    assert not dst.exists(), f"Destination already exists: {dst}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    size = src.stat().st_size
    h_before = sha256_file(src)
    os.replace(str(src), str(dst))
    h_after = sha256_file(dst)
    assert h_before == h_after, f"SHA256 mismatch after move: {src} -> {dst}"
    assert not src.exists() and dst.exists()
    return {
        "drive": src.drive.upper(),
        "source": str(src),
        "trash": str(dst),
        "bytes": size,
        "sha256": h_after,
    }


def main():
    records = []
    for rel in F_REL_FILES:
        records.append(move_same_drive(F_CONTENT / rel, F_TRASH / rel))
    for rel in D_REL_FILES:
        records.append(move_same_drive(D_SRC / rel, D_TRASH / rel))

    f_bytes = sum(r["bytes"] for r in records if r["drive"] == "F:")
    d_bytes = sum(r["bytes"] for r in records if r["drive"] == "D:")
    manifest = {
        "batch": "LegendaryStockV5Upgrade_20261222",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "reason": "Retired legacy V3 legendary_adjustable_tactical_stock meshes/materials/sources after upgrading all 14 supported firearms to V5 Spec-Ops Skeleton Concept B 1.20x (4 LODs).",
        "summary": {
            "total_files": len(records),
            "f_content_files": len(F_REL_FILES),
            "f_content_bytes": f_bytes,
            "d_source_files": len(D_REL_FILES),
            "d_source_bytes": d_bytes,
        },
        "files": records,
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"RETIRED_TO_TRASH_OK total={len(records)} F_uassets={len(F_REL_FILES)} ({f_bytes/1048576:.2f} MB) D_sources={len(D_REL_FILES)} ({d_bytes/1048576:.2f} MB)")
    print(f"MANIFEST={MANIFEST}")


if __name__ == "__main__":
    main()
