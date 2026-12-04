"""Post-compile headless UE 5.8 PhysicsAsset preparation for SK_MinerZombie_Base.

Calls native AMinerZombie::PrepareCombatPhysics(SK_MinerZombie_Base, true) so
all 19 hit bodies use CTF_UseSimpleAsComplex (headshots + melee sweeps) and
ragdoll constraints/collision-disable pairs are pre-baked into the saved .uasset.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\MineZombies\V1_20261202")
SK_PATH = "/Game/Monsters/MineZombies/Meshes/SK_MinerZombie_Base"


def main() -> None:
    sk = u.load_asset(SK_PATH)
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed to load {SK_PATH}")
    ok = u.MinerZombie.prepare_combat_physics(sk, True)
    if not ok:
        raise RuntimeError("AMinerZombie::PrepareCombatPhysics returned False!")
    phys = sk.get_editor_property("physics_asset")
    if not phys:
        raise RuntimeError("SK_MinerZombie_Base has no PhysicsAsset!")
    if not u.EditorAssetLibrary.save_loaded_asset(phys, only_if_is_dirty=False):
        raise RuntimeError("Failed to save SK_MinerZombie_Base_PhysicsAsset!")
    if not u.EditorAssetLibrary.save_loaded_asset(sk, only_if_is_dirty=False):
        raise RuntimeError("Failed to save SK_MinerZombie_Base!")

    receipt_path = PROD_DIR / "import_receipt.json"
    if receipt_path.exists():
        data = json.loads(receipt_path.read_text(encoding="utf-8"))
        data["physics_prepared"] = True
        data["physics_asset_saved"] = phys.get_path_name()
        receipt_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print("MINER_PHYSICS_SAVED:", phys.get_path_name())


if __name__ == "__main__":
    main()
