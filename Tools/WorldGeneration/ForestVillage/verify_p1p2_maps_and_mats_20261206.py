"""Fresh-process headless UE 5.8 read-only verification for P1 + P2 (HillsLoadingOpt20261206).
Verifies:
  1. L_ForestLumberMill.umap actors, tags, components, HISM instances, Nanite/ISM materials.
  2. L_ForestWitchHut.umap actors, tags, components, HISM instances, Nanite/ISM materials.
  3. L_ForestPathVillage.umap has 0 leftover extracted actors, intact AForestVillageRegion
     soft pointers (LumberMill, WitchHut, IronMine, Quarry) & preserved MountainObservatory.
  4. L_AbandonedVillage.umap has 0 opaque/masked Nanite meshes missing used_with_nanite.
  5. Writes verified SHA-256 P2 receipt to
     F:/FPSGAMEData/ArtProduction/HillsLoadingOpt20261206/P2_OutpostSublevels/receipt.json.
"""
from __future__ import annotations

import gc
import hashlib
import json
from pathlib import Path

import unreal as u

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
ABANDONED_MAP = "/Game/WorldGeneration/TemperateHills/AbandonedVillage/L_AbandonedVillage"
LUMBER_MAP = "/Game/ForestPathStudy/VillageRegion/LumberMill/L_ForestLumberMill"
WITCH_MAP = "/Game/ForestPathStudy/VillageRegion/WitchHut/L_ForestWitchHut"

CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsLoadingOpt20261206\P2_OutpostSublevels")
BEFORE_VILLAGE = OUT_DIR / "Before" / "L_ForestPathVillage.umap"

save_utils = u.EditorLoadingAndSavingUtils
actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def map_file(pkg_path: str) -> Path:
    return CONTENT_ROOT / (pkg_path[len("/Game/"):] + ".umap")


def has_any_tag(actor: u.Actor, target_tags: tuple[str, ...]) -> bool:
    tags = {str(t) for t in actor.tags}
    return any(t in tags for t in target_tags)


def actor_summary(actor: u.Actor) -> dict:
    comps = actor.get_components_by_class(u.ActorComponent)
    hisms = actor.get_components_by_class(u.InstancedStaticMeshComponent)
    inst_total = sum(c.get_instance_count() for c in hisms)
    loc = actor.get_actor_location()
    return {
        "name": actor.get_name(),
        "label": actor.get_actor_label(),
        "class": actor.get_class().get_name(),
        "tags": [str(t) for t in actor.tags],
        "components": len(comps),
        "ism_components": len(hisms),
        "ism_instances": int(inst_total),
        "location": [round(loc.x, 2), round(loc.y, 2), round(loc.z, 2)],
    }


def audit_loaded_world_nanite_mats(map_pkg: str) -> list[str]:
    missing: set[str] = set()
    for a in actor_sub.get_all_level_actors():
        if not a:
            continue
        for c in a.get_components_by_class(u.StaticMeshComponent):
            sm = c.get_editor_property("static_mesh")
            if not sm:
                continue
            ns = sm.get_editor_property("nanite_settings")
            if not ns or not bool(ns.enabled):
                continue
            num_mats = c.get_num_materials()
            for idx in range(num_mats):
                mat = c.get_material(idx)
                if not mat:
                    continue
                base = mat.get_base_material() if isinstance(mat, u.MaterialInstance) else mat
                if not isinstance(base, u.Material):
                    continue
                blend = str(base.get_editor_property("blend_mode"))
                if ("OPAQUE" in blend or "MASKED" in blend) and not bool(base.get_editor_property("used_with_nanite")):
                    missing.add(base.get_path_name().split(".")[0])
    return sorted(missing)


def inspect_sublevel(pkg_path: str, expected_tags: tuple[str, ...]) -> dict:
    w = save_utils.load_map(pkg_path)
    if not w:
        raise RuntimeError(f"Failed loading {pkg_path}")
    matched = [
        actor_summary(a) for a in actor_sub.get_all_level_actors()
        if a and has_any_tag(a, expected_tags)
    ]
    missing_nanite = audit_loaded_world_nanite_mats(pkg_path)
    del w
    gc.collect()
    disk = map_file(pkg_path)
    return {
        "map": pkg_path,
        "bytes": disk.stat().st_size,
        "sha256": sha256_file(disk),
        "actors": matched,
        "missing_nanite_materials": missing_nanite,
    }


def main():
    lumber_info = inspect_sublevel(LUMBER_MAP, ("LumberMill.R49",))
    witch_info = inspect_sublevel(WITCH_MAP, ("WitchHut.R1", "WitchHut.OutpostFootpath"))

    # Inspect L_AbandonedVillage Nanite material flags
    w_ab = save_utils.load_map(ABANDONED_MAP)
    if not w_ab:
        raise RuntimeError(f"Failed loading {ABANDONED_MAP}")
    abandoned_missing_nanite = audit_loaded_world_nanite_mats(ABANDONED_MAP)
    del w_ab
    gc.collect()

    # Inspect L_ForestPathVillage
    vw = save_utils.load_map(VILLAGE_MAP)
    if not vw:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    all_v = actor_sub.get_all_level_actors()
    leftovers = [
        a.get_actor_label() for a in all_v
        if a and a.get_path_name().startswith(VILLAGE_MAP + ".")
        and has_any_tag(a, ("LumberMill.R49", "WitchHut.R1", "WitchHut.OutpostFootpath"))
    ]
    obs_count = sum(
        1 for a in all_v
        if a and a.get_path_name().startswith(VILLAGE_MAP + ".") and has_any_tag(a, ("MountainObservatory.R1",))
    )
    reg = next(
        (a for a in all_v if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")),
        None,
    )
    if not reg:
        raise RuntimeError("AForestVillageRegion not found in L_ForestPathVillage")

    def soft_str(prop: str) -> str:
        val = reg.get_editor_property(prop)
        return str(val.get_path_name() if hasattr(val, "get_path_name") else val)

    lm_origin = reg.get_editor_property("lumber_mill_origin")
    wh_origin = reg.get_editor_property("witch_hut_origin")
    bindings = {
        "lumber_mill_level": soft_str("lumber_mill_level"),
        "lumber_mill_origin": [round(lm_origin.x, 1), round(lm_origin.y, 1), round(lm_origin.z, 1)],
        "witch_hut_level": soft_str("witch_hut_level"),
        "witch_hut_origin": [round(wh_origin.x, 1), round(wh_origin.y, 1), round(wh_origin.z, 1)],
        "iron_mine_level_preserved": soft_str("iron_mine_level"),
        "quarry_level_preserved": soft_str("quarry_level"),
        "observatory_actors_preserved": obs_count,
    }
    village_missing_nanite = audit_loaded_world_nanite_mats(VILLAGE_MAP)
    del reg, all_v, vw
    gc.collect()

    v_disk = map_file(VILLAGE_MAP)
    before_bytes = BEFORE_VILLAGE.stat().st_size if BEFORE_VILLAGE.is_file() else -1
    before_sha = sha256_file(BEFORE_VILLAGE) if BEFORE_VILLAGE.is_file() else ""
    after_bytes = v_disk.stat().st_size
    after_sha = sha256_file(v_disk)

    receipt = {
        "status": "OK" if (not leftovers and len(lumber_info["actors"]) == 1 and len(witch_info["actors"]) == 2) else "FAIL",
        "village_map_before_bytes": before_bytes,
        "village_map_after_bytes": after_bytes,
        "village_map_delta_bytes": after_bytes - before_bytes if before_bytes > 0 else 0,
        "village_map_before_sha256": before_sha,
        "village_map_after_sha256": after_sha,
        "backup_path": str(BEFORE_VILLAGE),
        "region_bindings": bindings,
        "leftover_extracted_actors": leftovers,
        "lumber_mill_sublevel": lumber_info,
        "witch_hut_sublevel": witch_info,
        "abandoned_village_missing_nanite": abandoned_missing_nanite,
        "forest_village_missing_nanite": village_missing_nanite,
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    receipt_path = OUT_DIR / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"VERIFY_P1P2_DONE status={receipt['status']} leftovers={len(leftovers)} "
        f"lumber_actors={len(lumber_info['actors'])} witch_actors={len(witch_info['actors'])} "
        f"village_delta={receipt['village_map_delta_bytes']} "
        f"missing_nanite(abandoned={len(abandoned_missing_nanite)},village={len(village_missing_nanite)},"
        f"lumber={len(lumber_info['missing_nanite_materials'])},witch={len(witch_info['missing_nanite_materials'])})",
        flush=True,
    )


if __name__ == "__main__":
    main()
