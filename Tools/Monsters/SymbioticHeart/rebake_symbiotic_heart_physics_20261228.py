"""Re-bake SK_SymbioticHeart_PhysicsAsset using fixed UE +Y-front PrepareSymbioticPhysics.

Must be invoked via FPSGAME/Tools/Build/Invoke-UEPython.ps1 (V3.5 queue).
"""
from pathlib import Path
import hashlib
import json
import sys
import time

SCRIPT_PATH = Path(__file__).resolve()
TOOLS_BUILD = SCRIPT_PATH.parents[2] / "Build"
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))

import ue_python_queue  # noqa: E402
ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as u  # noqa: E402

SK_PATH = "/Game/Monsters/MineZombies/SymbioticHeart/Meshes/SK_SymbioticHeart"
PHYS_PATH = "/Game/Monsters/MineZombies/SymbioticHeart/Meshes/SK_SymbioticHeart_PhysicsAsset"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\Monsters\SymbioticHeart\WeakpointFix_20261228\physics_rebake_receipt.json")


def main() -> None:
    t0 = time.time()
    eal = u.EditorAssetLibrary

    sk = u.load_asset(SK_PATH)
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed to load SkeletalMesh: {SK_PATH}")
    phys = sk.get_editor_property("physics_asset")
    if not isinstance(phys, u.PhysicsAsset):
        phys = u.load_asset(PHYS_PATH)
    if not isinstance(phys, u.PhysicsAsset):
        raise RuntimeError(f"Failed to load PhysicsAsset: {PHYS_PATH}")

    if not (hasattr(u, "SymbioticHeartBoss") and hasattr(u.SymbioticHeartBoss, "prepare_symbiotic_physics")):
        raise RuntimeError("ASymbioticHeartBoss::PrepareSymbioticPhysics not exposed in loaded DLL!")

    baked = bool(u.SymbioticHeartBoss.prepare_symbiotic_physics(sk, True))
    if not baked:
        raise RuntimeError("PrepareSymbioticPhysics returned False!")

    saved_phys = bool(eal.save_loaded_asset(phys, only_if_is_dirty=False))
    saved_sk = bool(eal.save_loaded_asset(sk, only_if_is_dirty=False))
    if not saved_phys:
        raise RuntimeError(f"Failed to save PhysicsAsset: {phys.get_path_name()}")

    # Read back authored skeletal body setups for receipt proof (non-fatal if Python reflection omits a sub-property)
    bodies_info = []
    readback_error = ""
    try:
        setups = list(phys.get_editor_property("skeletal_body_setups"))
        for body in setups:
            if not body:
                continue
            bname = str(body.get_editor_property("bone_name"))
            entry = {"bone": bname, "spheres": [], "capsules": []}
            try:
                agg = body.get_editor_property("agg_geom")
                for s in list(agg.get_editor_property("sphere_elems")):
                    c = s.get_editor_property("center")
                    entry["spheres"].append({
                        "center_local": [round(float(c.x), 3), round(float(c.y), 3), round(float(c.z), 3)],
                        "radius": round(float(s.get_editor_property("radius")), 3),
                    })
                for cp in list(agg.get_editor_property("sphyl_elems")):
                    c = cp.get_editor_property("center")
                    entry["capsules"].append({
                        "center_local": [round(float(c.x), 3), round(float(c.y), 3), round(float(c.z), 3)],
                        "radius": round(float(cp.get_editor_property("radius")), 3),
                        "length": round(float(cp.get_editor_property("length")), 3),
                    })
            except Exception as exc_geom:
                entry["geom_note"] = str(exc_geom)
            bodies_info.append(entry)
    except Exception as exc:
        readback_error = str(exc)

    uasset_disk = Path(r"F:\FPSGAMEData\Content\Monsters\MineZombies\SymbioticHeart\Meshes\SK_SymbioticHeart_PhysicsAsset.uasset")
    disk_sha256 = hashlib.sha256(uasset_disk.read_bytes()).hexdigest().upper() if uasset_disk.is_file() else ""
    disk_bytes = uasset_disk.stat().st_size if uasset_disk.is_file() else 0

    b = sk.get_bounds()
    o, e = b.origin, b.box_extent

    receipt = {
        "batch": "SymbioticHeart_WeakpointFix_20261228",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "skeletal_mesh": sk.get_path_name(),
        "physics_asset": phys.get_path_name(),
        "physics_baked": baked,
        "saved_physics_asset": saved_phys,
        "saved_skeletal_mesh": saved_sk,
        "physics_uasset_bytes": disk_bytes,
        "physics_uasset_sha256": disk_sha256,
        "body_count": len(bodies_info),
        "readback_error": readback_error,
        "mesh_bounds_min_cm": [round(float(o.x - e.x), 2), round(float(o.y - e.y), 2), round(float(o.z - e.z), 2)],
        "mesh_bounds_max_cm": [round(float(o.x + e.x), 2), round(float(o.y + e.y), 2), round(float(o.z + e.z), 2)],
        "bodies": bodies_info,
    }
    RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("SYMBIOTIC_PHYSICS_REBAKE=" + json.dumps(receipt, ensure_ascii=False))
    print("SYMBIOTIC_PHYSICS_REBAKE_OK body_count=" + str(len(bodies_info)), flush=True)


if __name__ == "__main__":
    main()
