"""Fast standalone V3.5 UE 5.8 re-importer for flat-seated horizontal 2x1 SM_SulfurCake (+ LOD1 & KBoxElem)."""
from __future__ import annotations

import sys
from pathlib import Path
import unreal as u

TOOLS_BUILD = Path("D:/FPS3D/FPSGAME/Tools/Build")
if str(TOOLS_BUILD) not in sys.path:
    sys.path.insert(0, str(TOOLS_BUILD))
import ue_python_queue  # noqa: E402

CAKE_DIR  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Smelting")
INGOT_DIR = "/Game/Items/Smelting/Ingot"
BOX_SHAPE = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType).BOX


def main():
    ue_python_queue.require_ue_ticket(__file__, writes=True)
    tools = u.AssetToolsHelpers.get_asset_tools()
    lib = u.EditorAssetLibrary
    mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

    mi_cake = u.load_asset(f"{INGOT_DIR}/MI_sulfurCake")
    if not mi_cake:
        raise RuntimeError(f"Missing {INGOT_DIR}/MI_sulfurCake")

    fbx0 = CAKE_DIR / "SM_SulfurCake.fbx"
    fbx1 = CAKE_DIR / "SM_SulfurCake_LOD1.fbx"
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sdata.import_uniform_scale = 1.0

    task = u.AssetImportTask()
    task.filename = str(fbx0)
    task.destination_path = INGOT_DIR
    task.destination_name = "SM_SulfurCake"
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = u.load_asset(f"{INGOT_DIR}/SM_SulfurCake")
    sm.modify()
    for si in range(max(1, len(sm.get_editor_property("static_materials")))):
        sm.set_material(si, mi_cake)
    if fbx1.is_file():
        mesh_sub.import_lod(sm, 1, str(fbx1))
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    mesh_sub.remove_collisions(sm)
    bs = sm.get_editor_property("body_setup")
    if bs is None:
        mesh_sub.add_simple_collisions(sm, BOX_SHAPE)
        bs = sm.get_editor_property("body_setup")
        mesh_sub.remove_collisions(sm)
    agg = bs.get_editor_property("agg_geom")
    el = u.KBoxElem()
    el.set_editor_property("center", u.Vector(0.0, 0.0, 2.3))
    el.set_editor_property("x", 27.2)
    el.set_editor_property("y", 14.2)
    el.set_editor_property("z", 4.6)
    agg.set_editor_property("box_elems", [el])
    agg.set_editor_property("convex_elems", [])
    bs.set_editor_property("agg_geom", agg)
    bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
    sm.set_editor_property("body_setup", bs)
    assert lib.save_loaded_asset(sm, False), "Save SM_SulfurCake failed"
    bb = sm.get_bounding_box()
    u.log(f"[SM-CAKE-FLAT-OK] {INGOT_DIR}/SM_SulfurCake size=({bb.max.x-bb.min.x:.1f},{bb.max.y-bb.min.y:.1f},{bb.max.z-bb.min.z:.1f})cm lods={sm.get_num_lods()}")


if __name__ == "__main__":
    main()
