"""Headless UE 5.8 Import for Mine-Exclusive Event #7/8 — Miner's Canary Cage:
Formal permanent-Cook outputs under /Game/Dungeons/UniversalEvents/MineEvents/:
  - Textures/T_CanaryCage_{BC,N,ORM} (2048px BC7 / BC5 DX-flipped Normal / Linear Masks)
  - Materials/M_DungeonEvent_CanaryCage (Opaque DefaultLit TwoSided Nanite 2K PBR)
  - Materials/M_DungeonEvent_CanaryEye  (Opaque DefaultLit Nanite Glossy Obsidian Bird Eye: Roughness=0.045, Specular=0.82)
  - Meshes/SM_DungeonEvent_CanaryCage   (~196k tris lossless Nanite 100% fallback + CTF_USE_COMPLEX_AS_SIMPLE, 2 material slots)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

POLISHED_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/CanaryCage/Polished")
META_PATH = POLISHED_DIR / "refine_report.json"

DEST_ROOT = "/Game/Dungeons/UniversalEvents"
DST_TEX   = f"{DEST_ROOT}/MineEvents/Textures"
DST_MAT   = f"{DEST_ROOT}/MineEvents/Materials"
DST_MESH  = f"{DEST_ROOT}/MineEvents/Meshes"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)


def save_pkg(obj):
    if not obj or not obj.get_path_name().startswith(DEST_ROOT + "/"):
        raise RuntimeError(f"Refusing to save outside {DEST_ROOT}: {obj}")
    if not lib.save_loaded_asset(obj, False):
        raise RuntimeError(f"Failed saving asset: {obj.get_path_name()}")
    return obj


def import_tex(file_path: str, name: str, kind: str, max_size: int = 2048, flip_green: bool = False):
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = DST_TEX
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    tools.import_asset_tasks([task])
    objs = task.get_objects()
    tex = objs[0] if objs else lib.load_asset(f"{DST_TEX}/{name}")
    if not tex:
        raise RuntimeError(f"Texture import failed: {file_path}")
    is_n = (kind == "N")
    is_bc = (kind == "BC")
    tex.set_editor_property("srgb", bool(is_bc))
    tex.set_editor_property(
        "compression_settings",
        u.TextureCompressionSettings.TC_NORMALMAP if is_n
        else (u.TextureCompressionSettings.TC_DEFAULT if is_bc else u.TextureCompressionSettings.TC_MASKS),
    )
    tex.set_editor_property("max_texture_size", int(max_size))
    tex.set_editor_property("never_stream", False)
    if is_n:
        tex.set_editor_property("flip_green_channel", bool(flip_green))
    return save_pkg(tex)


def build_canary_cage_material(t_bc, t_n, t_orm):
    mat_name = "M_DungeonEvent_CanaryCage"
    mat_pkg = f"{DST_MAT}/{mat_name}"
    mat = (
        lib.load_asset(mat_pkg)
        if lib.does_asset_exist(mat_pkg)
        else tools.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    try:
        mat.set_editor_property("used_with_nanite", True)
    except Exception:
        pass

    s_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -280)
    s_bc.texture = t_bc
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    ed.connect_material_property(s_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)

    s_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -20)
    s_orm.texture = t_orm
    s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    ed.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 80)
    c_spec.set_editor_property("r", 0.42)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    s_n = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 240)
    s_n.texture = t_n
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    ed.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    ed.recompile_material(mat)
    print(f"[UE-MAT] Built & compiled {mat.get_path_name()}", flush=True)
    return save_pkg(mat)


def build_canary_eye_material():
    mat_name = "M_DungeonEvent_CanaryEye"
    mat_pkg = f"{DST_MAT}/{mat_name}"
    mat = (
        lib.load_asset(mat_pkg)
        if lib.does_asset_exist(mat_pkg)
        else tools.create_asset(mat_name, DST_MAT, u.Material, u.MaterialFactoryNew())
    )
    ed.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    try:
        mat.set_editor_property("used_with_nanite", True)
    except Exception:
        pass

    c_bc = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -180)
    c_bc.set_editor_property("constant", u.LinearColor(0.010, 0.007, 0.005, 1.0))
    ed.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)

    c_met = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, -40)
    c_met.set_editor_property("r", 0.0)
    ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 40)
    c_spec.set_editor_property("r", 0.85)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)

    c_rough = ed.create_material_expression(mat, u.MaterialExpressionConstant, -360, 120)
    c_rough.set_editor_property("r", 0.045)
    ed.connect_material_property(c_rough, "", u.MaterialProperty.MP_ROUGHNESS)

    ed.recompile_material(mat)
    print(f"[UE-MAT] Built & compiled {mat.get_path_name()}", flush=True)
    return save_pkg(mat)


def import_canary_cage_mesh(fbx_path: str, mat_cage, mat_eye):
    asset_name = "SM_DungeonEvent_CanaryCage"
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

    num_mats = len(sm.static_materials)
    print(f"[UE-SM-SLOTS] num_slots={num_mats} names={[str(m.material_slot_name) for m in sm.static_materials]}", flush=True)
    for idx in range(num_mats):
        sname = str(sm.static_materials[idx].material_slot_name)
        if "Eye" in sname or idx == 1:
            sm.set_material(idx, mat_eye)
        else:
            sm.set_material(idx, mat_cage)

    if hasattr(mesh_sub, "get_lod_build_settings"):
        lod_bs = mesh_sub.get_lod_build_settings(sm, 0)
        lod_bs.use_full_precision_u_vs = True
        lod_bs.recompute_normals = False
        lod_bs.recompute_tangents = True
        mesh_sub.set_lod_build_settings(sm, 0, lod_bs)

    ns = sm.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    sm.set_editor_property("nanite_settings", ns)
    if not u.PlazaInstanceTools.build_nanite_data(sm):
        raise RuntimeError(f"PlazaInstanceTools.build_nanite_data failed for {sm.get_path_name()}")
    lod0_tris = int(sm.get_num_triangles(0))
    print(f"[UE-NANITE] Rebuilt lossless Nanite fallback: lod0_tris={lod0_tris}", flush=True)

    bs = sm.get_editor_property("body_setup")
    if bs is None:
        sm.create_body_setup()
        bs = sm.get_editor_property("body_setup")
    if bs is not None:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
        bs.set_editor_property("double_sided_geometry", False)
    for sec in range(num_mats):
        try:
            mesh_sub.enable_section_collision(sm, True, 0, sec)
        except Exception:
            pass

    save_pkg(sm)
    b = sm.get_bounding_box()
    dims = [round(b.max.x - b.min.x, 1), round(b.max.y - b.min.y, 1), round(b.max.z - b.min.z, 1)]
    print(
        f"[UE-SM] Imported {sm.get_path_name()} | bounds=({round(b.min.x,1)}..{round(b.max.x,1)}, "
        f"{round(b.min.y,1)}..{round(b.max.y,1)}, {round(b.min.z,1)}..{round(b.max.z,1)}) | dims={dims} cm",
        flush=True,
    )
    return sm


def main():
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    pbr = meta["pbr"]
    t_bc  = import_tex(pbr["bc_path"],  "T_CanaryCage_BC",  "BC",  max_size=2048, flip_green=False)
    t_n   = import_tex(pbr["n_path"],   "T_CanaryCage_N",   "N",   max_size=2048, flip_green=True)
    t_orm = import_tex(pbr["orm_path"], "T_CanaryCage_ORM", "ORM", max_size=2048, flip_green=False)
    mat_cage = build_canary_cage_material(t_bc, t_n, t_orm)
    mat_eye  = build_canary_eye_material()
    import_canary_cage_mesh(meta["fbx"], mat_cage, mat_eye)
    print("[UE-CANARY-CAGE-IMPORT-OK] All 6 Canary Cage assets imported and saved!", flush=True)


if __name__ == "__main__":
    main()
