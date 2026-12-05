"""Headless UE 5.8 Import for Mine-Exclusive Random Event Static Meshes:
  - /Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_AbandonedOreCart
  - /Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ForemanLedger (temporary stand-in until Meshy GLB)

Binds existing high-res Quarry Cavern PBR materials (zero extra texture bloat), rebuilds 100% lossless
Nanite fallback (fallback_percent_triangles = 1.0), and enables CTF_USE_COMPLEX_AS_SIMPLE collision!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

META_PATH = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MineEvents\Polished"
    r"\mine_events_props_meta.json"
)
DEST_ROOT = "/Game/Dungeons/UniversalEvents"
DST_MESH  = f"{DEST_ROOT}/MineEvents/Meshes"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def load_mat_map():
    m_oak     = lib.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak")
    m_sleeper = lib.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineRailSleeper")
    m_rock    = lib.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineBoulderDark")
    m_iron    = lib.load_asset("/Game/Props/CastingStation20260926/RealismV5/MI_DarkForgedIron")
    m_steel   = lib.load_asset("/Game/WorldGeneration/TemperateHills/VillageCarpenter/Materials/M_CarpenterSteel") or m_iron
    m_gold    = lib.load_asset("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R12_MineBossArena/Materials/M_CAV_R12_ChestAntiqueGold") or m_iron

    mat_map = {
        "DarkWood": m_oak,
        "RailSleeper": m_sleeper or m_oak,
        "HostRock": m_rock or m_iron,
        "ScaleIron": m_iron,
        "Steel": m_steel,
        "AntiqueGold": m_gold,
    }
    for k, v in mat_map.items():
        if v is None:
            raise RuntimeError(f"Missing Quarry PBR material for slot {k}")
    return mat_map


def import_mine_prop(fbx_path: str, asset_name: str, mat_map: dict):
    task = u.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    tools.import_asset_tasks([task])
    sm = lib.load_asset(f"{DST_MESH}/{asset_name}")
    if not sm or not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh {asset_name}")

    for idx, smat in enumerate(sm.static_materials):
        slot_name = str(smat.material_slot_name).split(".")[0]
        target_mat = mat_map.get(slot_name, mat_map["DarkWood"])
        sm.set_material(idx, target_mat)
        print(f"  [SLOT] {asset_name}[{idx}] {slot_name} -> {target_mat.get_name()}", flush=True)

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lod_bs = mesh_sub.get_lod_build_settings(sm, 0)
        lod_bs.use_full_precision_u_vs = True
        lod_bs.recompute_normals = False
        lod_bs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lod_bs)

    # Keep non-Nanite clean or verify all assigned quarry mats support Nanite; safe lossless Nanite check:
    all_nanite_ok = True
    for smat in sm.static_materials:
        mi = smat.material_interface
        base_m = mi.get_base_material() if mi and hasattr(mi, "get_base_material") else mi
        if base_m and hasattr(base_m, "get_editor_property"):
            try:
                if not bool(base_m.get_editor_property("used_with_nanite")):
                    all_nanite_ok = False
            except Exception:
                pass

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = bool(all_nanite_ok)
    if all_nanite_ok:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if all_nanite_ok:
        u.PlazaInstanceTools.build_nanite_data(sm)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    for sec in range(len(sm.static_materials)):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")
    b = sm.get_bounding_box()
    dims = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(
        f"[UE-SM] Saved {sm.get_path_name()} | tris={sm.get_num_triangles(0)} nanite={all_nanite_ok} "
        f"| dims={dims} cm | z={round(b.min.z,1)}..{round(b.max.z,1)}",
        flush=True,
    )


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    mat_map = load_mat_map()
    import_mine_prop(meta["abandoned_ore_cart"]["fbx"], "SM_DungeonEvent_AbandonedOreCart", mat_map)
    import_mine_prop(meta["foreman_ledger"]["fbx"], "SM_DungeonEvent_ForemanLedger", mat_map)
    print("[UE-MINE-EVENTS-IMPORT-OK] Imported AbandonedOreCart & ForemanLedger props!", flush=True)


if __name__ == "__main__":
    main()
