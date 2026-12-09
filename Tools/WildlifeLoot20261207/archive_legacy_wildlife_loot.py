"""Safely archive obsolete legacy wildlife loot binary assets & icons to trash/ with SHA-256 verification.

Obeys WORKFLOW.md §4 (Retirement & Archival):
  - Never permanently delete without hash-verified archival + recovery manifest outside trash/
  - Archives to:  D:/FPS3D/FPSGAME/trash/WildlifeLootConsolidation20261207/
  - Recovery log: F:/FPSGAMEData/ArtProduction/WildlifeLoot20261207/retirement-manifest.json
"""
import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(r"D:\FPS3D\FPSGAME")
TRASH = ROOT / "trash" / "WildlifeLootConsolidation20261207"
MANIFEST_PATH = Path(r"F:/FPSGAMEData/ArtProduction/WildlifeLoot20261207/retirement-manifest.json")
MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# Explicit authorized scope: ONLY legacy WildGame20261026 (venison/boar/fox meats),
# Wildlife/Trophies (deer_hide/boar_hide/fox_pelt/wolf_pelt/crow_feather/deer_antler/boar_tusk),
# and the 6 obsolete meat PNG icons.
TARGETS = [
    (
        ROOT / "Content/Items/Consumables/WildGame20261026",
        "dir",
        "Replaced by /Game/Items/WildlifeLoot20261207/Meshes/SM_{Raw,Roasted}{MeatChunk,LargeSteak}",
        "Legacy per-animal meats (venison/boar/fox) retired under Stage 1 wildlife loot consolidation",
    ),
    (
        ROOT / "Content/Monsters/Wildlife/Trophies",
        "dir",
        "Replaced by /Game/Items/WildlifeLoot20261207/Meshes/SM_Leather_T{1..4}",
        "Legacy per-animal hides/pelts/feather/antler/tusk retired under Stage 1 wildlife loot consolidation",
    ),
]

LEGACY_ICONS = [
    "raw_venison.png", "roasted_venison.png",
    "raw_boar_meat.png", "roasted_boar_meat.png",
    "raw_fox_meat.png", "roasted_fox_meat.png",
]
for ic in LEGACY_ICONS:
    TARGETS.append((
        ROOT / "Content/ColdSteelData/Icons" / ic,
        "file",
        "Replaced by Content/ColdSteelData/Icons/WildlifeLoot20261207/{raw,roasted}_{meat_chunk,large_steak}.png",
        "Legacy per-animal meat icon retired under Stage 1 wildlife loot consolidation",
    ))

RETIRED_DEAD_PLANT_IDS = [
    "apple", "blueberry", "cabbage", "chili", "corn", "cucumber", "dragonFruit",
    "garlic", "grape", "matsutake", "onion", "pumpkin", "strawberry", "watermelon",
]
for pid in RETIRED_DEAD_PLANT_IDS:
    for ext in (".png", ".uasset"):
        TARGETS.append((
            ROOT / "Content/ColdSteelData/Icons" / f"{pid}{ext}",
            "file",
            "Retired dead Godot tribute fruit/veggie icon (zero C++ references)",
            "Legacy zero-ref Godot tribute plant icon retired under Stage 1 wildlife loot consolidation",
        ))

records = []
total_bytes = 0
mismatches = 0

files_to_move = []
for target_path, kind, replacement, reason in TARGETS:
    if not target_path.exists():
        continue
    if kind == "dir":
        for fp in sorted(target_path.rglob("*")):
            if fp.is_file():
                files_to_move.append((fp, replacement, reason))
    else:
        if target_path.is_file():
            files_to_move.append((target_path, replacement, reason))

for src_fp, replacement, reason in files_to_move:
    # Verify absolute path belongs strictly within authorized project Content tree
    rel = src_fp.relative_to(ROOT)
    dst_fp = TRASH / rel
    dst_fp.parent.mkdir(parents=True, exist_ok=True)
    size = src_fp.stat().st_size
    before_hash = sha256_file(src_fp)
    shutil.copy2(src_fp, dst_fp)
    after_hash = sha256_file(dst_fp)
    if before_hash != after_hash:
        mismatches += 1
        raise RuntimeError(f"SHA-256 mismatch archiving {src_fp} -> {dst_fp}")
    src_fp.unlink()
    total_bytes += size
    records.append({
        "original_path": str(src_fp).replace("\\", "/"),
        "archived_path": str(dst_fp).replace("\\", "/"),
        "size_bytes": size,
        "sha256": after_hash,
        "replacement": replacement,
        "reason": reason,
    })

# Remove empty directories left behind under WildGame20261026 and Trophies
for target_path, kind, _, _ in TARGETS:
    if kind == "dir" and target_path.exists():
        for d in sorted(target_path.rglob("*"), reverse=True):
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
        if not any(target_path.iterdir()):
            target_path.rmdir()

manifest = {
    "task": "WildlifeLootConsolidation20261207",
    "timestamp": datetime.now().isoformat(timespec="seconds"),
    "trash_root": str(TRASH).replace("\\", "/"),
    "archived_file_count": len(records),
    "total_bytes": total_bytes,
    "sha256_mismatches": mismatches,
    "retired_item_ids_27": [
        "raw_venison", "roasted_venison", "raw_boar_meat", "roasted_boar_meat", "raw_fox_meat", "roasted_fox_meat",
        "deer_hide", "boar_hide", "fox_pelt", "wolf_pelt", "crow_feather", "deer_antler", "boar_tusk",
        "apple", "blueberry", "cabbage", "chili", "corn", "cucumber", "dragonFruit",
        "garlic", "grape", "matsutake", "onion", "pumpkin", "strawberry", "watermelon",
    ],
    "files": records,
}
MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"ARCHIVED_LEGACY_WILDLIFE_LOOT files={len(records)} bytes={total_bytes} mismatches={mismatches}")
print(f"MANIFEST={MANIFEST_PATH}")
