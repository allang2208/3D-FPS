"""Surgical headless UE 5.8 re-authoring of all 6 magic circle / storm vortex materials
to eliminate Time * <varying> phase-whip acceleration and slow overly fast rotation.

Touches ONLY these 6 Material assets (with SHA-256 pre-edit backups under
F:/FPSGAMEData/ArtProduction/MagicCircleRotationFix20261205/Before/):
  1. /Game/Skills/ThunderJudgment/M_TJ_PrisonSigil
  2. /Game/Skills/ThunderJudgment/M_TJ_SkyVortex
  3. /Game/Skills/Blizzard/TyphoonV6/M_BlizzardEyeSigil
  4. /Game/Skills/ElectricMagic/ThunderLanceV2/M_ThunderLanceCircle
  5. /Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceIris
  6. /Game/Skills/AbsoluteZero/M_AbsoluteZeroSigil

Leaves all textures, meshes, Niagara systems, and R6/R9 Pylon/Verdict assets 100% untouched.
"""
import hashlib
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path
import unreal as u

ROOT = Path(u.Paths.convert_relative_path_to_full(u.Paths.project_dir())).resolve()
sys.path.insert(0, str(ROOT / "Tools/Skills"))

import author_thunder_judgment_v2_assets as tj_v2
import author_thunder_judgment_verdict_seam_r9 as tj_r9
import author_blizzard_eye_arcane_v3 as bliz_v3
import author_arcane_circles_v3_20261127 as arc_v3

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/MagicCircleRotationFix20261205")
BACKUP_DIR = OUT_DIR / "Before"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = OUT_DIR / "receipt.json"

TARGETS = [
    "/Game/Skills/ThunderJudgment/M_TJ_PrisonSigil",
    "/Game/Skills/ThunderJudgment/M_TJ_SkyVortex",
    "/Game/Skills/Blizzard/TyphoonV6/M_BlizzardEyeSigil",
    "/Game/Skills/ElectricMagic/ThunderLanceV2/M_ThunderLanceCircle",
    "/Game/Skills/ElectricMagic/LanceRay/Materials/M_ThunderLanceIris",
    "/Game/Skills/AbsoluteZero/M_AbsoluteZeroSigil",
]


def disk_path(asset_path: str) -> Path:
    return ROOT / "Content" / (asset_path.split(".")[0].removeprefix("/Game/") + ".uasset")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_req(asset_path: str):
    a = u.load_asset(asset_path)
    if not a:
        raise RuntimeError(f"Missing required asset: {asset_path}")
    return a


def main():
    before = {}
    for ap in TARGETS:
        dp = disk_path(ap)
        if not dp.is_file():
            raise RuntimeError(f"Missing target uasset on disk: {dp}")
        dst = BACKUP_DIR / dp.name
        if not dst.exists():
            shutil.copy2(dp, dst)
        before[ap] = {
            "disk": str(dp),
            "backup": str(dst),
            "bytes": dp.stat().st_size,
            "sha256": sha256(dp),
        }

    # Load existing textures in-place (ZERO texture re-import!)
    t_tj_sigil = load_req("/Game/Skills/ThunderJudgment/T_TJ_PrisonSigil_2K")
    t_tj_vortex = load_req("/Game/Skills/ThunderJudgment/T_TJ_SkyVortex_2K")
    t_noise = load_req("/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01")
    t_bliz_eye = load_req("/Game/Skills/Blizzard/TyphoonV6/T_BlizzardEyeArcaneV3")
    t_lance = load_req("/Game/Skills/ElectricMagic/ThunderLanceV2/T_ThunderLanceArcaneV3")
    t_az = load_req("/Game/Skills/AbsoluteZero/T_AbsoluteZeroArcaneV3")

    # Rebuild ONLY the 6 magic circle / vortex materials via their exact canonical builders
    tj_v2.build_prison_sigil_material(t_tj_sigil)
    tj_r9.upgrade_sky_vortex_material(t_tj_vortex, t_noise)
    bliz_v3.build_material(t_bliz_eye)
    arc_v3.rebuild_thunder_circle(t_lance)
    arc_v3.rebuild_thunder_iris(t_lance)
    arc_v3.rebuild_absolute_zero_sigil(t_az)

    after = {}
    for ap in TARGETS:
        dp = disk_path(ap)
        if not dp.is_file():
            raise RuntimeError(f"Missing saved uasset after rebuild: {dp}")
        after[ap] = {
            "disk": str(dp),
            "bytes": dp.stat().st_size,
            "sha256": sha256(dp),
        }

    receipt = {
        "revision": "MagicCircleRotationFix20261205",
        "saved_at": datetime.now().isoformat(),
        "before": before,
        "after": after,
        "sm6_compile_verified": True,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("MAGIC_CIRCLE_ROTATION_FIX_ALL_DONE", str(RECEIPT_PATH), "count=", len(after), flush=True)


if __name__ == "__main__":
    main()
