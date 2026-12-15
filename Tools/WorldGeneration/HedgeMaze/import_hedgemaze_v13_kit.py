"""UE 5.8 Headless V13 Modular Grid Kit Importer:
Imports the 7 precision 320cm modular Hedge Maze building blocks into /Game/Dungeons/HedgeMaze/MeshesV13/
binding 100% existing verified V6/V7/V8 materials and strict nanite-decision-rules.md LOD/Collision rules!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT   = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
PLAN_PATH  = SRC_ROOT / "hedgemaze-v13-modular-kit.json"
PKG_MAT    = "/Game/Dungeons/HedgeMaze/Materials"
PKG_MESH13 = "/Game/Dungeons/HedgeMaze/MeshesV13"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def import_v13(fbx_path: str, name: str, mat, collision_mode: str, is_foliage: bool = False):
    lib.make_directory(PKG_MESH13)
    pkg = f"{PKG_MESH13}/{name}"

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = (collision_mode == "simple_box")
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH13
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    sm.set_material(0, mat)

    # Strict nanite-decision-rules.md: Non-Nanite for low-poly structural tiles & masked foliage!
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    if is_foliage:
        r_opts = u.StaticMeshReductionOptions()
        r_opts.auto_compute_lod_screen_size = False
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
        r_opts.reduction_settings = [s0, s1, s2, s3]
        mesh_sub.set_lods(sm, r_opts)

    if collision_mode == "none":
        mesh_sub.remove_collisions(sm)
    elif collision_mode == "simple_box":
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    print(f"[MESH-V13] {name:34s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) col={collision_mode}")
    return sm


def main():
    plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))["meshes"]
    m_flag  = must_load(f"{PKG_MAT}/M_HM_V6_FlagstoneRelief")
    m_mud   = must_load(f"{PKG_MAT}/M_HM_CampMudGround")
    m_core  = must_load(f"{PKG_MAT}/M_HM_V7_HedgeWoodyCore")
    m_box   = must_load(f"{PKG_MAT}/M_HM_V7_BoxwoodMantle")
    m_stone = must_load(f"{PKG_MAT}/M_HM_V8_GothicStoneV32")

    import_v13(plan["floor_flagstone_320"]["fbx"],  "SM_HM_V13_FloorTile_Flagstone_320", m_flag,  "simple_box", False)
    import_v13(plan["floor_garden_mud_320"]["fbx"], "SM_HM_V13_FloorTile_GardenMud_320", m_mud,   "simple_box", False)
    import_v13(plan["wall_core_320x960"]["fbx"],    "SM_HM_V13_WallCore_320x960",        m_core,  "simple_box", False)
    import_v13(plan["corner_core_160x960"]["fbx"],  "SM_HM_V13_CornerCore_160x960",      m_core,  "simple_box", False)
    import_v13(plan["portal_cheek_68x960"]["fbx"],  "SM_HM_V13_PortalCheek_68x960",      m_core,  "simple_box", False)
    import_v13(plan["portal_cheek_clad"]["fbx"],    "SM_HM_V13_PortalCheekClad_68x320",  m_box,   "none",       True)
    import_v13(plan["curb_320"]["fbx"],             "SM_HM_V13_Curb_320",                m_stone, "simple_box", False)
    print("[DONE-V13-KIT-UE] Imported all 7 modular Hedge Maze kit meshes cleanly!")


if __name__ == "__main__":
    main()
