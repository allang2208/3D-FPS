"""UE 5.8 Headless (-NullRHI) Importer for SM_CAV_M4_BridgeRepairSpan (+0 MB VRAM)."""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

REPAIR_FBX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/SM_CAV_M4_BridgeRepairSpan.fbx")
RECEIPT    = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/BridgeSign/ue5_repair_span_receipt.json")
DST_MESH   = "/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = lib.load_asset(path)
    if obj is None:
        raise RuntimeError(f"Failed to load UE asset: {path}")
    return obj


def main():
    t0 = time.time()
    print("=== START install_m4_bridge_repair_span_ue5.py ===", flush=True)
    if not REPAIR_FBX.exists():
        raise FileNotFoundError(REPAIR_FBX)

    task = u.AssetImportTask()
    task.filename = str(REPAIR_FBX)
    task.destination_path = DST_MESH
    task.destination_name = "SM_CAV_M4_BridgeRepairSpan"
    task.replace_existing = True
    task.automated = True
    task.save = False

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    opts.static_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    opts.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{DST_MESH}/SM_CAV_M4_BridgeRepairSpan")
    slot_map = {
        "DarkWood":  must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/M_CAV_R10_MineWeatheredOak"),
        "DeckPlank": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/R10_MineRoom01/Materials/MI_CAV_R10_MineDeckPlank"),
        "ScaleIron": must_load("/Game/ForestPathStudy/VillageRegion/QuarryCavern/TransitionRooms/Materials/M_CAV_M13M16_RustedCastIron"),
    }
    bound = []
    for i, smat in enumerate(sm.get_editor_property("static_materials")):
        sname = str(smat.get_editor_property("material_slot_name"))
        m_obj = slot_map.get(sname)
        if m_obj is None:
            raise RuntimeError(f"Unbound material slot '{sname}'")
        sm.set_material(i, m_obj)
        bound.append(f"{sname}={m_obj.get_name()}")

    ns = sm.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    try:
        ns.set_editor_property("fallback_percent_triangles", 1.0)
        ns.set_editor_property("explicit_tangents", True)
    except Exception:
        pass
    sm.set_editor_property("nanite_settings", ns)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    bs.set_editor_property("double_sided_geometry", False)
    for sec in range(sm.get_num_sections(0)):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    if not lib.save_loaded_asset(sm, False):
        raise RuntimeError(f"Failed saving {sm.get_path_name()}")

    b = sm.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "package": sm.get_path_name().split(".")[0],
        "tris": int(sm.get_num_triangles(0)),
        "nanite": bool(sm.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "collision_mode": "CTF_USE_COMPLEX_AS_SIMPLE",
        "slots": bound,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    RECEIPT.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[REPAIR_SPAN_UE5_OK]", json.dumps(rec, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
