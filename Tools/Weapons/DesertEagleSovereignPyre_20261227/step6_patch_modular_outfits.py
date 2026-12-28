"""Step 6a: Register all 3 Desert Eagle Sovereign Pyre V10 rigs in modular_outfits.json
(both Male Manny & Female Kaitlin first-person outfit tables) with SHA-256 backup."""
import copy
import hashlib
import json
import shutil
from pathlib import Path

OUTFITS_JSON = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\modular_outfits.json")
BACKUP_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\DesertEagleSovereignPyre_20261227\Before\modular_outfits.json")

PAIRS = [
    (
        "/Game/Weapons/DesertEagle/R13/Single/SK_DE50_Manny.SK_DE50_Manny",
        "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_DE50_SovereignPyre_Manny.SK_DE50_SovereignPyre_Manny",
    ),
    (
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/r/SK_Dual_DE50_r.SK_Dual_DE50_r",
        "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_r.SK_Dual_DE50_SovereignPyre_r",
    ),
    (
        "/Game/Weapons/DualAkimboMW19_20261220/DesertEagle/l/SK_Dual_DE50_l.SK_Dual_DE50_l",
        "/Game/Weapons/DesertEagle/SovereignPyre_20261227/SK_Dual_DE50_SovereignPyre_l.SK_Dual_DE50_SovereignPyre_l",
    ),
]

if not BACKUP_PATH.exists():
    BACKUP_PATH.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTFITS_JSON, BACKUP_PATH)
    print(f"OUTFITS_BACKUP_SAVED {BACKUP_PATH} sha256={hashlib.sha256(OUTFITS_JSON.read_bytes()).hexdigest()[:16]}")

data = json.loads(OUTFITS_JSON.read_text(encoding="utf-8"))
added = []


def walk(obj, loc=""):
    if isinstance(obj, dict):
        for src, dst in PAIRS:
            if src in obj:
                obj[dst] = copy.deepcopy(obj[src])
                added.append((loc, dst))
        for k, v in list(obj.items()):
            walk(v, f"{loc}.{k}" if loc else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            walk(v, f"{loc}[{i}]")


walk(data)
assert len(added) == 6, f"Expected 6 outfit entries (3 male + 3 female), got {len(added)}: {added}"
OUTFITS_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"MODULAR_OUTFITS_PATCHED_OK count={len(added)}")
for loc, dst in added:
    print(f"  {loc} -> {dst}")
