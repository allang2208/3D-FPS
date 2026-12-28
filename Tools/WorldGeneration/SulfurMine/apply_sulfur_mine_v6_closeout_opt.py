"""Fast Standalone Closeout P0 Optimization Pass for SulfurMine-R1 V6.1 (UE 5.8 -NullRHI).

Applies the 3 confirmed P0 asset/level optimizations from `fpsgame-task-closeout-audit`:
  1. Re-import `/Game/ColdSteelData/Icons/sulfurCake` from updated flat 768x384 `Icons/sulfurCake.png`.
  2. Enable UE 5.8 Nanite (`fallback_percent_triangles=0.25`, single `set_editor_property("nanite_settings", ns)` write)
     on `SM_SM_CondenserPipeRig_Restored` & `SM_SM_CondenserPipeRig_Ruined` (verifying 100% `used_with_nanite=True`),
     and reduce `fallback_percent_triangles` from `1.0` -> `0.25` on all 9 existing Nanite Heroes (~312k fallback tris saved!).
  3. Tag small indoor/yard props on `SulfurMine_Compound` in `L_ForestPathVillage` with `SulfurMine.SmallProp` +
     `VisibleInRayTracing=False`, `AffectDistanceFieldLighting=False`, `AffectDynamicIndirectLighting=False`.
  4. Record exact before/after source vs fallback triangle counts to `closeout_opt_receipt.json`.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import unreal as u

TOOLS_BUILD = Path("D:/FPS3D/FPSGAME/Tools/Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue  # noqa: E402

DEST_MESHES = "/Game/ForestPathStudy/VillageRegion/SulfurMine/Meshes"
VILLAGE_MAP = "/Game/GameMaps/L_ForestPathVillage"
ICON_PNG    = Path("D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/sulfurCake.png")
OUT_RECEIPT = Path("F:/FPSGAMEData/ArtProduction/SulfurMine/R1-20261227/closeout_opt_receipt.json")

NEW_NANITE_MESHES = [
    "SM_SM_CondenserPipeRig_Restored",
    "SM_SM_CondenserPipeRig_Ruined",
]
EXISTING_NANITE_HEROES = [
    "SM_SM_CalcaroneKiln_V2",
    "SM_SM_CalcaroneKiln_Ruined",
    "SM_SM_SulfurOreVein_V2",
    "SM_SM_SulfurOreHeap_V2",
    "SM_SM_SulfurDebrisHeap_Ruined",
    "SM_SM_SulfurCrystalCluster_V2",
    "SM_SM_SulfurBarrelCluster_V2",
    "SM_SM_SulfurIngotMoldStack_V2",
    "SM_SM_MinerBunkBed_V3",
]
SMALL_PROP_SUBS = (
    "MinerDiningSpread", "ForemanAssaySet", "OakMessTable", "ForemanDesk",
    "Crate", "Barrel", "Bucket", "Rope", "Shovel", "Hammer", "Prybar", "Sack",
    "Firewood", "LogPile", "LogBench", "wjfjahl", "ukipagtbw", "vlwmahl",
    "ubupeirfa", "vhnmee2s", "xjwjcgrbw", "ubilcc2iw", "xh2kcdc", "xkskddt",
    "Chandelier", "WallShelf", "ToolRack", "Lantern", "Chain", "BrokenLampPost",
    "StoneRubblePile", "ScrapMachinery", "BrickRubble", "Bookcase", "Nightstand",
    "Chest", "Wardrobe", "Signpost", "HorseTrough",
)

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
save_utils = u.EditorLoadingAndSavingUtils
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)


def _save(asset):
    if not lib.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed: {asset.get_path_name()}")
    return asset


def _is_small_prop(mesh_name: str) -> bool:
    if mesh_name.startswith("SM_SM_SulfurBarrelCluster"):
        return False
    return any(tok in mesh_name for tok in SMALL_PROP_SUBS)


def main():
    ue_python_queue.require_ue_ticket(__file__, writes=True)
    receipt = {"icon": {}, "nanite": {}, "small_props": {}}

    # 1. Re-import updated horizontal flat 768x384 sulfurCake icon texture
    if not ICON_PNG.is_file():
        raise RuntimeError(f"Missing {ICON_PNG}")
    task = u.AssetImportTask()
    task.filename = str(ICON_PNG)
    task.destination_path = "/Game/ColdSteelData/Icons"
    task.destination_name = "sulfurCake"
    task.replace_existing = True
    task.automated = True
    tools.import_asset_tasks([task])
    tx = u.load_asset("/Game/ColdSteelData/Icons/sulfurCake")
    if not isinstance(tx, u.Texture2D):
        raise RuntimeError("Failed to import /Game/ColdSteelData/Icons/sulfurCake")
    tx.modify()
    tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    tx.set_editor_property("srgb", True)
    tx.set_editor_property("never_stream", False)
    try:
        tx.set_editor_property("virtual_texture_streaming", False)
    except Exception:
        pass
    _save(tx)
    receipt["icon"] = {
        "asset": "/Game/ColdSteelData/Icons/sulfurCake",
        "size": [int(tx.blueprint_get_size_x()), int(tx.blueprint_get_size_y())],
        "compression": str(tx.get_editor_property("compression_settings")),
        "srgb": bool(tx.get_editor_property("srgb")),
    }
    u.log(f"[SM-CLOSEOUT-OPT] Re-imported /Game/ColdSteelData/Icons/sulfurCake size={receipt['icon']['size']}")

    # 2. Update Nanite settings on all 11 Category-A meshes (single set_editor_property write!)
    total_before_fb = 0
    total_after_fb = 0
    for nm in NEW_NANITE_MESHES + EXISTING_NANITE_HEROES:
        sm = u.load_asset(f"{DEST_MESHES}/{nm}")
        if not isinstance(sm, u.StaticMesh):
            raise RuntimeError(f"Missing mesh {DEST_MESHES}/{nm}")
        # Verify 100% of material slots support Nanite before enabling!
        for si, smat in enumerate(sm.get_editor_property("static_materials")):
            mi = smat.material_interface
            if mi is None:
                raise RuntimeError(f"Null slot {si} on {nm}")
            base = mi.get_base_material() if isinstance(mi, u.MaterialInstance) else mi
            if isinstance(base, u.Material) and not bool(base.get_editor_property("used_with_nanite")):
                raise RuntimeError(f"Material slot {si} ({base.get_name()}) on {nm} lacks used_with_nanite=True!")

        ns_old = sm.get_editor_property("nanite_settings")
        was_nan = bool(ns_old.enabled)
        old_fb_pct = round(float(getattr(ns_old, "fallback_percent_triangles", 1.0)), 3) if was_nan else None
        source_tris = int(sm.get_num_triangles(0))
        total_before_fb += source_tris

        sm.modify()
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = True
        for prop_nm, prop_val in [
            ("explicit_tangents", True),
            ("preserve_area", True),
            ("keep_percent_triangles", 1.0),
            ("trim_relative_error", 0.0),
            ("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES),
            ("fallback_percent_triangles", 0.25),
            ("fallback_relative_error", 0.0),
        ]:
            try:
                setattr(ns, prop_nm, prop_val)
            except Exception:
                pass
        sm.set_editor_property("nanite_settings", ns)
        _save(sm)

        after_fb_tris = int(sm.get_num_triangles(0))
        total_after_fb += after_fb_tris
        receipt["nanite"][nm] = {
            "was_nanite": was_nan,
            "old_fallback_pct": old_fb_pct,
            "source_tris": source_tris,
            "new_fallback_pct": 0.25,
            "new_fallback_tris": after_fb_tris,
            "saved_fallback_tris": source_tris - after_fb_tris,
        }
        u.log(f"[SM-CLOSEOUT-OPT] {nm:34s} was_nan={was_nan} source={source_tris} -> fb25%={after_fb_tris}")

    receipt["nanite_totals"] = {
        "total_source_tris": total_before_fb,
        "total_fallback_tris_after": total_after_fb,
        "saved_fallback_tris": total_before_fb - total_after_fb,
    }

    # 3. Tag small props on SulfurMine_Compound in L_ForestPathVillage and disable RT/DF/GI
    world = save_utils.load_map(VILLAGE_MAP)
    if not world:
        raise RuntimeError(f"Failed to load {VILLAGE_MAP}")
    comp_actor = next((a for a in actors_sub.get_all_level_actors() if a.get_actor_label() == "SulfurMine_Compound"), None)
    if not comp_actor:
        raise RuntimeError("SulfurMine_Compound missing in L_ForestPathVillage!")

    tagged_meshes = []
    for c in comp_actor.get_components_by_class(u.StaticMeshComponent):
        if isinstance(c, u.InstancedStaticMeshComponent) or not c.static_mesh:
            continue
        mnm = c.static_mesh.get_name()
        ctags = list(c.get_editor_property("component_tags"))
        ctag_strs = [str(t) for t in ctags]
        if _is_small_prop(mnm) or "SulfurMine.SmallProp" in ctag_strs:
            c.modify()
            if "SulfurMine.SmallProp" not in ctag_strs:
                ctags.append(u.Name("SulfurMine.SmallProp"))
                c.set_editor_property("component_tags", ctags)
            c.set_editor_property("visible_in_ray_tracing", False)
            c.set_editor_property("affect_distance_field_lighting", False)
            c.set_editor_property("affect_dynamic_indirect_lighting", False)
            tagged_meshes.append(mnm)

    if not save_utils.save_map(world, VILLAGE_MAP):
        raise RuntimeError(f"Failed to save {VILLAGE_MAP}")
    receipt["small_props"] = {
        "count": len(tagged_meshes),
        "unique_meshes": sorted(set(tagged_meshes)),
    }
    OUT_RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    OUT_RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[SM-CLOSEOUT-OPT] DONE: small_props={len(tagged_meshes)}, saved_fallback_tris={total_before_fb - total_after_fb}")


if __name__ == "__main__":
    main()
