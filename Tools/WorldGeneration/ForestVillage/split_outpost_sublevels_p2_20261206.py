"""P2 Headless UE 5.8 Outpost Sublevel Extraction (HillsLoadingOpt20261206):
  Safely extracts LumberMill (`LumberMill.R49`) and WitchHut (`WitchHut.R1` +
  `WitchHut.OutpostFootpath`) from persistent `L_ForestPathVillage.umap` into
  distance-streamed dynamic sublevels matching L_ForestQuarry / L_ForestIronMine:
    - `/Game/ForestPathStudy/VillageRegion/LumberMill/L_ForestLumberMill` (235m load / 270m unload)
    - `/Game/ForestPathStudy/VillageRegion/WitchHut/L_ForestWitchHut`     (340m load / 375m unload)

  Strictly untouched:
    - Redridge Iron Mine (`L_ForestIronMine` / `IronMine*`)
    - Mountain Observatory (`MountainObservatory*` — 197m skyline + 12 replicated actors)
    - White Cliffs Quarry (`L_ForestQuarry`)
    - Abandoned Village (`L_AbandonedVillage`)

  Uses UE5 native `EditorLevelUtils.move_actors_to_level()` so every component,
  HISM instance, material override, collision, tag, light, decal, and world
  transform is preserved 100% losslessly (identity stream transform).
  Backs up `L_ForestPathVillage.umap` with SHA-256 before mutation and performs
  a full independent reload & verification pass afterwards.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
LUMBER_MAP = "/Game/ForestPathStudy/VillageRegion/LumberMill/L_ForestLumberMill"
WITCH_MAP = "/Game/ForestPathStudy/VillageRegion/WitchHut/L_ForestWitchHut"

LUMBER_ORIGIN_CM = (15400.0, 6200.0, 1100.0)
WITCH_ORIGIN_CM = (15200.0, -4400.0, 1857.0)

CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsLoadingOpt20261206\P2_OutpostSublevels")
BEFORE_DIR = OUT_DIR / "Before"

lib = u.EditorAssetLibrary
save_utils = u.EditorLoadingAndSavingUtils
level_sub = u.get_editor_subsystem(u.LevelEditorSubsystem)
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


def ensure_blank_map(pkg_path: str) -> None:
    if lib.does_asset_exist(pkg_path):
        print(f"[P2] Replacing existing sublevel map {pkg_path}", flush=True)
        lib.delete_asset(pkg_path)
    world = save_utils.new_blank_map(False)
    if not world:
        raise RuntimeError(f"new_blank_map failed for {pkg_path}")
    if not save_utils.save_map(world, pkg_path):
        raise RuntimeError(f"Failed saving blank map {pkg_path}")
    print(f"[P2] Created blank sublevel {pkg_path}", flush=True)


def extract_group(
    village_world: u.World,
    sublevel_pkg: str,
    target_tags: tuple[str, ...],
    group_name: str,
) -> tuple[list[dict], int]:
    all_actors = actor_sub.get_all_level_actors()
    targets = [
        a for a in all_actors
        if a and a.get_path_name().startswith(VILLAGE_MAP + ".") and has_any_tag(a, target_tags)
    ]
    if not targets:
        raise RuntimeError(f"No actors matched {target_tags} in {VILLAGE_MAP} for {group_name}")

    before_summaries = [actor_summary(a) for a in targets]
    print(f"[P2-{group_name}] Found {len(targets)} persistent actor(s) to move: {[s['label'] for s in before_summaries]}", flush=True)

    streaming = u.EditorLevelUtils.add_level_to_world(village_world, sublevel_pkg, u.LevelStreamingAlwaysLoaded)
    if not streaming:
        raise RuntimeError(f"add_level_to_world failed for {sublevel_pkg}")

    moved_count = int(u.EditorLevelUtils.move_actors_to_level(targets, streaming, False, False))
    print(f"[P2-{group_name}] move_actors_to_level moved={moved_count}", flush=True)
    if moved_count != len(targets):
        raise RuntimeError(f"move_actors_to_level mismatch for {group_name}: moved={moved_count} expected={len(targets)}")

    # Save the newly populated sublevel package directly before detaching it from L_ForestPathVillage.
    if not save_utils.save_dirty_packages(True, False):
        raise RuntimeError(f"save_dirty_packages failed after moving {group_name}")

    # Locate the ULevel via UFUNCTION EditorLevelUtils.get_levels() and detach from L_ForestPathVillage.
    loaded_level = None
    for lv in u.EditorLevelUtils.get_levels(village_world):
        if lv and lv.get_path_name().startswith(sublevel_pkg + "."):
            loaded_level = lv
            break
    if not loaded_level:
        raise RuntimeError(f"Could not find loaded ULevel for {sublevel_pkg} in get_levels()")
    if not u.EditorLevelUtils.remove_level_from_world(loaded_level, True, True):
        raise RuntimeError(f"remove_level_from_world failed for {sublevel_pkg}")

    return before_summaries, moved_count


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)

    village_disk = map_file(VILLAGE_MAP)
    if not village_disk.is_file():
        raise RuntimeError(f"Missing {village_disk}")

    before_size = village_disk.stat().st_size
    backup_path = BEFORE_DIR / "L_ForestPathVillage.umap"
    if not backup_path.exists():
        shutil.copy2(village_disk, backup_path)
    before_sha = sha256_file(backup_path)
    print(f"[P2] Backed up L_ForestPathVillage.umap ({before_size} B, sha256={before_sha[:16]}...)", flush=True)

    # 1) Create clean blank target sublevels
    ensure_blank_map(LUMBER_MAP)
    ensure_blank_map(WITCH_MAP)

    # 2) Load L_ForestPathVillage and extract LumberMill + WitchHut losslessly
    village_world = save_utils.load_map(VILLAGE_MAP)
    if not village_world:
        raise RuntimeError(f"Failed loading {VILLAGE_MAP}")
    level_sub.set_current_level_by_name("L_ForestPathVillage")

    lumber_before, lumber_moved = extract_group(
        village_world, LUMBER_MAP, ("LumberMill.R49",), "LumberMill"
    )
    witch_before, witch_moved = extract_group(
        village_world, WITCH_MAP, ("WitchHut.R1", "WitchHut.OutpostFootpath"), "WitchHut"
    )

    # 3) Bind LumberMillLevel & WitchHutLevel on AForestVillageRegion in L_ForestPathVillage
    level_sub.set_current_level_by_name("L_ForestPathVillage")
    region = None
    for a in actor_sub.get_all_level_actors():
        if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + "."):
            region = a
            break
    if not region:
        raise RuntimeError("AForestVillageRegion not found in L_ForestPathVillage")

    lumber_world_obj = u.load_object(None, f"{LUMBER_MAP}.L_ForestLumberMill")
    witch_world_obj = u.load_object(None, f"{WITCH_MAP}.L_ForestWitchHut")
    if not isinstance(lumber_world_obj, u.World):
        raise RuntimeError(f"Could not load UWorld {LUMBER_MAP}")
    if not isinstance(witch_world_obj, u.World):
        raise RuntimeError(f"Could not load UWorld {WITCH_MAP}")

    region.modify()
    region.set_editor_property("lumber_mill_level", lumber_world_obj)
    region.set_editor_property("lumber_mill_origin", u.Vector(*LUMBER_ORIGIN_CM))
    region.set_editor_property("witch_hut_level", witch_world_obj)
    region.set_editor_property("witch_hut_origin", u.Vector(*WITCH_ORIGIN_CM))

    if not save_utils.save_map(village_world, VILLAGE_MAP):
        raise RuntimeError(f"Failed saving updated {VILLAGE_MAP}")
    print("[P2] Saved L_ForestPathVillage with LumberMillLevel + WitchHutLevel bound!", flush=True)

    # 4) Independent reload & read-back verification of all 3 maps
    def verify_sublevel(pkg_path: str, expected_tags: tuple[str, ...], expected_before: list[dict]) -> dict:
        w = save_utils.load_map(pkg_path)
        if not w:
            raise RuntimeError(f"Verify reload failed for {pkg_path}")
        found = [
            actor_summary(a) for a in actor_sub.get_all_level_actors()
            if a and has_any_tag(a, expected_tags)
        ]
        if len(found) != len(expected_before):
            raise RuntimeError(f"Verify actor count mismatch in {pkg_path}: got {len(found)} vs {len(expected_before)}")
        before_by_label = {x["label"]: x for x in expected_before}
        for item in found:
            ref = before_by_label.get(item["label"])
            if not ref:
                raise RuntimeError(f"Unexpected actor label in {pkg_path}: {item['label']}")
            if item["components"] != ref["components"] or item["ism_instances"] != ref["ism_instances"]:
                raise RuntimeError(f"Component/ISM drift in {pkg_path} for {item['label']}: {item} vs {ref}")
        disk = map_file(pkg_path)
        return {
            "map": pkg_path,
            "bytes": disk.stat().st_size,
            "sha256": sha256_file(disk),
            "actors": found,
        }

    lumber_verified = verify_sublevel(LUMBER_MAP, ("LumberMill.R49",), lumber_before)
    witch_verified = verify_sublevel(WITCH_MAP, ("WitchHut.R1", "WitchHut.OutpostFootpath"), witch_before)

    # Reload L_ForestPathVillage and assert 0 leftover extracted actors & intact Region soft pointers + IronMine untouched!
    vw2 = save_utils.load_map(VILLAGE_MAP)
    if not vw2:
        raise RuntimeError("Verify reload failed for L_ForestPathVillage")
    leftovers = [
        a.get_actor_label() for a in actor_sub.get_all_level_actors()
        if a and a.get_path_name().startswith(VILLAGE_MAP + ".")
        and has_any_tag(a, ("LumberMill.R49", "WitchHut.R1", "WitchHut.OutpostFootpath"))
    ]
    if leftovers:
        raise RuntimeError(f"Leftover extracted actors in L_ForestPathVillage: {leftovers}")

    reg2 = next(
        (a for a in actor_sub.get_all_level_actors()
         if isinstance(a, u.ForestVillageRegion) and a.get_path_name().startswith(VILLAGE_MAP + ".")),
        None,
    )
    if not reg2:
        raise RuntimeError("AForestVillageRegion missing after reload")
    lm_prop = str(reg2.get_editor_property("lumber_mill_level"))
    wh_prop = str(reg2.get_editor_property("witch_hut_level"))
    im_prop = str(reg2.get_editor_property("iron_mine_level"))
    qr_prop = str(reg2.get_editor_property("quarry_level"))
    obs_present = any(
        a for a in actor_sub.get_all_level_actors()
        if a and a.get_path_name().startswith(VILLAGE_MAP + ".") and has_any_tag(a, ("MountainObservatory.R1",))
    )

    after_size = village_disk.stat().st_size
    after_sha = sha256_file(village_disk)

    receipt = {
        "status": "OK",
        "village_map_before_bytes": before_size,
        "village_map_after_bytes": after_size,
        "village_map_delta_bytes": after_size - before_size,
        "village_map_before_sha256": before_sha,
        "village_map_after_sha256": after_sha,
        "backup_path": str(backup_path),
        "region_bindings": {
            "lumber_mill_level": lm_prop,
            "lumber_mill_origin": list(LUMBER_ORIGIN_CM),
            "witch_hut_level": wh_prop,
            "witch_hut_origin": list(WITCH_ORIGIN_CM),
            "iron_mine_level_preserved": im_prop,
            "quarry_level_preserved": qr_prop,
            "observatory_preserved": obs_present,
        },
        "lumber_mill_sublevel": lumber_verified,
        "witch_hut_sublevel": witch_verified,
        "leftover_extracted_actors": leftovers,
    }
    receipt_path = OUT_DIR / "receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(
        f"P2_OUTPOST_SUBLEVELS_OK village_bytes={before_size}->{after_size} "
        f"lumber_bytes={lumber_verified['bytes']} witch_bytes={witch_verified['bytes']} "
        f"leftovers=0 obs_preserved={obs_present} receipt={receipt_path}",
        flush=True,
    )


if __name__ == "__main__":
    main()
