"""UE 5.8 Headless (-NullRHI) Importer & Material Authoring for Random Event #12: 「危梁悬索绞盘 (shoringWinch)」

Imports into permanent Always-Cook paths:
  - /Game/Dungeons/UniversalEvents/MineEvents/Textures/T_CAV_ShoringWinch_{BC,ORM,N} (2048px, never_stream=False)
  - /Game/Dungeons/UniversalEvents/MineEvents/Materials/M_CAV_ShoringWinch_Body      (Nanite ON, two_sided=False, calibrated PBR)
  - /Game/Dungeons/UniversalEvents/MineEvents/Meshes/SM_DungeonEvent_ShoringWinch    (Nanite ON, explicit_tangents=True, 4-hull convex >=1)
  - /Game/Dungeons/UniversalEvents/VFX/SM_DungeonEvent_ShoringWinch_GoldHalo         (Non-Nanite, NoCollision, vertex colors REPLACE,
                                                                                      reuses M_DungeonEvent_GoldPillarVFX around elevated chest!)
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/ShoringWinch")
TEX_DIR = SRC_DIR / "Textures"
FBX_PATH = SRC_DIR / "SM_DungeonEvent_ShoringWinch.fbx"
HALO_FBX_PATH = SRC_DIR / "SM_DungeonEvent_ShoringWinch_GoldHalo.fbx"
META_PATH = SRC_DIR / "shoring_winch_metadata.json"
RECEIPT_PATH = SRC_DIR / "ue5_import_receipt.json"

DST_TEX = "/Game/Dungeons/UniversalEvents/MineEvents/Textures"
DST_MAT = "/Game/Dungeons/UniversalEvents/MineEvents/Materials"
DST_MESH = "/Game/Dungeons/UniversalEvents/MineEvents/Meshes"
DST_VFX = "/Game/Dungeons/UniversalEvents/VFX"
GOLD_PILLAR_MAT_PATH = "/Game/Dungeons/UniversalEvents/VFX/M_DungeonEvent_GoldPillarVFX"

lib = u.EditorAssetLibrary
tools = u.AssetToolsHelpers.get_asset_tools()
ed = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

BODY_ALBEDO_HLSL = r'''
// Physical linear-light calibration matching prop-color-contrast-standard.md & QuarryCavern dark oak/limestone/iron:
// gentle linear desaturation + controlled albedo compression so pale limestone stays crisp while dark oak & iron never blow out.
float luma = dot(BaseCol, float3(0.2126, 0.7152, 0.0722));
float3 desat = lerp(float3(luma, luma, luma), BaseCol, 0.86);
float3 cal = pow(max(desat, float3(0.0005, 0.0005, 0.0005)), 1.18) * float3(0.76, 0.74, 0.71);
return cal;
'''


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, compression: u.TextureCompressionSettings) -> u.Texture2D:
    lib.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    tools.import_asset_tasks([task])

    full_path = f"{DST_TEX}/{asset_name}"
    tex = u.load_asset(full_path)
    if not tex:
        raise RuntimeError(f"Failed importing texture {full_path}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    lib.save_loaded_asset(tex, False)
    return tex


def build_body_material(tex_bc: u.Texture2D, tex_orm: u.Texture2D, tex_n: u.Texture2D) -> u.Material:
    lib.make_directory(DST_MAT)
    name = "M_CAV_ShoringWinch_Body"
    full = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")

    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("two_sided", False)

    n_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, -280)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 40)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -620, 340)
    n_nrm.texture = tex_n
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    n_cal = ed.create_material_expression(mat, u.MaterialExpressionCustom, -260, -280)
    n_cal.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_cal.set_editor_property("description", "ShoringWinchAlbedoCal")
    n_cal.set_editor_property("code", BODY_ALBEDO_HLSL)
    inp_c = u.CustomInput()
    inp_c.set_editor_property("input_name", "BaseCol")
    n_cal.set_editor_property("inputs", [inp_c])
    ed.connect_material_expressions(n_bc, "RGB", n_cal, "BaseCol")
    ed.connect_material_property(n_cal, "", u.MaterialProperty.MP_BASE_COLOR)

    n_r_clamp = ed.create_material_expression(mat, u.MaterialExpressionClamp, -280, 60)
    n_r_clamp.set_editor_property("min_default", 0.30)
    n_r_clamp.set_editor_property("max_default", 0.94)
    ed.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    ed.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    return mat


def import_hero_mesh(mat_body: u.Material) -> tuple[u.StaticMesh, int]:
    lib.make_directory(DST_MESH)
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm = opts.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = False
    sm.generate_lightmap_u_vs = False
    sm.remove_degenerates = True
    sm.build_nanite = True
    sm.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
    sm.vertex_color_import_option = u.VertexColorImportOption.IGNORE
    sm.convert_scene = True
    sm.force_front_x_axis = False

    task = u.AssetImportTask()
    task.filename = str(FBX_PATH)
    task.destination_path = DST_MESH
    task.destination_name = "SM_DungeonEvent_ShoringWinch"
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    full_path = f"{DST_MESH}/SM_DungeonEvent_ShoringWinch"
    mesh = u.load_asset(full_path)
    if not mesh:
        raise RuntimeError(f"Failed importing mesh {full_path}")

    mats = mesh.get_editor_property("static_materials")
    for idx in range(len(mats)):
        mesh.set_material(idx, mat_body)

    # Lossless Nanite + explicit tangents
    ns = mesh.get_editor_property("nanite_settings").copy()
    ns.enabled = True
    ns.explicit_tangents = True
    ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
    ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
    ns.fallback_percent_triangles = 1.0
    mesh.set_editor_property("nanite_settings", ns)
    if hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(mesh)

    # Generate 4-hull simple convex collision safely under -NullRHI via new_object fallback
    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    sm_sub.remove_collisions(mesh)
    sm_sub.set_convex_decomposition_collisions(mesh, 4, 16, 50000)
    bs = mesh.get_editor_property("body_setup")
    if bs:
        bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
        try:
            bs.set_editor_property("double_sided_geometry", False)
        except Exception:
            pass
    lib.save_loaded_asset(mesh, False)

    # Mandatory readback assertion: convex/simple hulls >= 1 (prevents [E] focus trace failure!)
    convex_count = int(sm_sub.get_convex_collision_count(mesh))
    simple_count = int(sm_sub.get_simple_collision_count(mesh))
    if (convex_count + simple_count) < 1:
        sm_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
        convex_count = int(sm_sub.get_convex_collision_count(mesh))
        simple_count = int(sm_sub.get_simple_collision_count(mesh))
        lib.save_loaded_asset(mesh, False)
    if (convex_count + simple_count) < 1:
        raise RuntimeError(f"FATAL: SM_DungeonEvent_ShoringWinch has 0 simple/convex hulls!")
    return mesh, convex_count + simple_count


def import_gold_halo_mesh() -> u.StaticMesh:
    lib.make_directory(DST_VFX)
    gold_mat = u.load_asset(GOLD_PILLAR_MAT_PATH)
    if not gold_mat:
        raise RuntimeError(f"Missing shared gold VFX material: {GOLD_PILLAR_MAT_PATH}")

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.build_nanite = False
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.convert_scene = True
    sm_data.force_front_x_axis = False

    task = u.AssetImportTask()
    task.filename = str(HALO_FBX_PATH)
    task.destination_path = DST_VFX
    task.destination_name = "SM_DungeonEvent_ShoringWinch_GoldHalo"
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    full_path = f"{DST_VFX}/SM_DungeonEvent_ShoringWinch_GoldHalo"
    halo = u.load_asset(full_path)
    if not halo:
        raise RuntimeError(f"Failed importing halo VFX mesh {full_path}")

    for idx in range(len(halo.static_materials)):
        halo.set_material(idx, gold_mat)

    ns = halo.get_editor_property("nanite_settings").copy()
    ns.enabled = False
    halo.set_editor_property("nanite_settings", ns)

    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    sm_sub.remove_collisions(halo)
    for sec in range(len(halo.static_materials)):
        try:
            sm_sub.enable_section_collision(halo, False, 0, sec)
        except Exception:
            pass
    lib.save_loaded_asset(halo, False)
    return halo


def main() -> None:
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    tex_bc = import_texture(TEX_DIR / "T_CAV_ShoringWinch_BC.png", "T_CAV_ShoringWinch_BC", True, u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_CAV_ShoringWinch_ORM.png", "T_CAV_ShoringWinch_ORM", False, u.TextureCompressionSettings.TC_MASKS)
    tex_n = import_texture(TEX_DIR / "T_CAV_ShoringWinch_N.png", "T_CAV_ShoringWinch_N", False, u.TextureCompressionSettings.TC_NORMALMAP)

    mat_body = build_body_material(tex_bc, tex_orm, tex_n)
    mesh, convex_count = import_hero_mesh(mat_body)
    halo = import_gold_halo_mesh()

    bb = mesh.get_bounding_box()
    ue_min = [round(float(bb.min.x), 2), round(float(bb.min.y), 2), round(float(bb.min.z), 2)]
    ue_max = [round(float(bb.max.x), 2), round(float(bb.max.y), 2), round(float(bb.max.z), 2)]
    ue_ext = [round(float(bb.max.x - bb.min.x), 2), round(float(bb.max.y - bb.min.y), 2), round(float(bb.max.z - bb.min.z), 2)]
    bl_ext = meta["extent_cm"]
    max_diff = max(abs(ue_ext[i] - bl_ext[i]) for i in range(3))

    hbb = halo.get_bounding_box()
    halo_center = [
        round(0.5 * float(hbb.min.x + hbb.max.x), 2),
        round(0.5 * float(hbb.min.y + hbb.max.y), 2),
        round(0.5 * float(hbb.min.z + hbb.max.z), 2),
    ]
    chest_center = meta["chest"]["ue_center_cm"]
    halo_err_xy = max(abs(halo_center[0] - chest_center[0]), abs(halo_center[1] - chest_center[1]))

    ns = mesh.get_editor_property("nanite_settings")
    report = {
        "mesh": f"{DST_MESH}/SM_DungeonEvent_ShoringWinch",
        "halo_mesh": f"{DST_VFX}/SM_DungeonEvent_ShoringWinch_GoldHalo",
        "material": f"{DST_MAT}/M_CAV_ShoringWinch_Body",
        "nanite": bool(ns.enabled),
        "explicit_tangents": bool(ns.explicit_tangents),
        "convex_elems": convex_count,
        "two_sided": bool(mat_body.get_editor_property("two_sided")),
        "tex_max_size": int(tex_bc.get_editor_property("max_texture_size")),
        "tex_never_stream": bool(tex_bc.get_editor_property("never_stream")),
        "ue_min_cm": ue_min,
        "ue_max_cm": ue_max,
        "ue_ext_cm": ue_ext,
        "blender_ext_cm": bl_ext,
        "max_bound_diff_cm": round(max_diff, 3),
        "chest_center_cm": chest_center,
        "halo_center_cm": halo_center,
        "halo_bounds_z_cm": [round(float(hbb.min.z), 2), round(float(hbb.max.z), 2)],
        "halo_xy_offset_cm": round(halo_err_xy, 2),
        "halo_nanite": bool(halo.get_editor_property("nanite_settings").enabled),
        "bounds_pass": max_diff <= 1.5,
    }
    RECEIPT_PATH.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("IMPORT_SHORING_WINCH_JSON:" + json.dumps(report, ensure_ascii=False))
    if not report["bounds_pass"]:
        raise RuntimeError(f"UE vs Blender bounds mismatch > 1.5 cm: {report}")
    if not report["nanite"] or not report["explicit_tangents"] or report["convex_elems"] < 1:
        raise RuntimeError(f"Asset audit gate failed: {report}")


if __name__ == "__main__":
    main()
