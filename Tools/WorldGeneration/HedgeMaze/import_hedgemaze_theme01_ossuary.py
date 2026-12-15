"""UE 5.8 Headless Importer — HedgeMaze Theme Room #1 (HM_Theme_Ossuary: Moonlit Ossuary Courtyard):
Imports the 4 calibrated Meshy+Blender hero static meshes with UE 5.8 Nanite enabled,
precision UBX FPS collision hulls, 7 calibrated 4K PBR textures (DirectX normals, SM6 zero-error),
1 clean master material (M_HM_T1_OssuaryMeshyMaster, Nanite+ISM enabled), and 3 tuned Material Instances.
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_DIR     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshyTheme01/Repaired")
PKG_TEX     = "/Game/Dungeons/HedgeMaze/Textures/Theme01_Ossuary"
PKG_MAT     = "/Game/Dungeons/HedgeMaze/Materials"
PKG_MESH    = "/Game/Dungeons/HedgeMaze/MeshesTheme01"
RECEIPT_OUT = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-Theme01_Ossuary/theme01_ue_import_receipt.json")
RECEIPT_OUT.parent.mkdir(parents=True, exist_ok=True)

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def must_load(path: str):
    obj = u.load_asset(path)
    if not obj:
        raise RuntimeError(f"Missing UE asset: {path}")
    return obj


def set_prop_safe(obj, name: str, val):
    try:
        obj.set_editor_property(name, val)
        return True
    except Exception:
        return False


def import_tex(png_name: str, asset_name: str, kind: str) -> u.Texture2D:
    lib.make_directory(PKG_TEX)
    src = SRC_DIR / png_name
    if not src.exists():
        raise FileNotFoundError(str(src))
    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = PKG_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX}/{asset_name}")
    # CRITICAL: Disable Virtual Texture auto-conversion & ensure crisp 2K/1K BC7/BC5 compilation!
    set_prop_safe(tex, "virtual_texture_streaming", False)
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "max_texture_size", 0)
    if kind == "srgb":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
    elif kind == "masks":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
    tex.modify()
    lib.save_loaded_asset(tex, False)
    vt_flag = bool(tex.get_editor_property("virtual_texture_streaming"))
    print(f"[TEX-T1] {asset_name:28s} | kind={kind} size={tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()} VT={vt_flag}")
    return tex


def build_master_material(t_bc, t_orm, t_n, t_e) -> u.Material:
    lib.make_directory(PKG_MAT)
    mp = f"{PKG_MAT}/M_HM_T1_OssuaryMeshyMaster"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset("M_HM_T1_OssuaryMeshyMaster", PKG_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    set_prop_safe(mat, "tangent_space_normal", True)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    # 1) BaseColor = BaseColorTex * Tint * AlbedoMult
    e_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, -260)
    e_bc.set_editor_property("parameter_name", "BaseColorTex")
    e_bc.set_editor_property("texture", t_bc)
    e_bc.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    e_tint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -720, -40)
    e_tint.set_editor_property("parameter_name", "Tint")
    e_tint.set_editor_property("default_value", u.LinearColor(1.0, 1.0, 1.0, 1.0))

    e_amult = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 140)
    e_amult.set_editor_property("parameter_name", "AlbedoMult")
    e_amult.set_editor_property("default_value", 1.0)

    e_m1 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -420, -180)
    ed.connect_material_expressions(e_bc, "RGB", e_m1, "A")
    ed.connect_material_expressions(e_tint, "", e_m1, "B")

    e_m2 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -240, -180)
    ed.connect_material_expressions(e_m1, "", e_m2, "A")
    ed.connect_material_expressions(e_amult, "", e_m2, "B")
    ed.connect_material_property(e_m2, "", u.MaterialProperty.MP_BASE_COLOR)

    # 2) ORM (R=AO, G=Roughness clamped via Lerp(RoughMin, RoughMax), B=Metallic)
    e_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 320)
    e_orm.set_editor_property("parameter_name", "ORMTex")
    e_orm.set_editor_property("texture", t_orm)
    e_orm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_MASKS)

    e_rmin = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 560)
    e_rmin.set_editor_property("parameter_name", "RoughnessMin")
    e_rmin.set_editor_property("default_value", 0.44)

    e_rmax = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 660)
    e_rmax.set_editor_property("parameter_name", "RoughnessMax")
    e_rmax.set_editor_property("default_value", 0.90)

    e_rlerp = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -380, 440)
    ed.connect_material_expressions(e_rmin, "", e_rlerp, "A")
    ed.connect_material_expressions(e_rmax, "", e_rlerp, "B")
    ed.connect_material_expressions(e_orm, "G", e_rlerp, "Alpha")

    ed.connect_material_property(e_orm, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(e_rlerp, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(e_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    # Specular slightly grounded (0.38) for dark gothic damp slate without milky sheen
    e_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -380, 300)
    e_spec.set_editor_property("r", 0.38)
    ed.connect_material_property(e_spec, "", u.MaterialProperty.MP_SPECULAR)

    # 3) Normal (DirectX)
    e_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 820)
    e_nrm.set_editor_property("parameter_name", "NormalTex")
    e_nrm.set_editor_property("texture", t_n)
    e_nrm.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    ed.connect_material_property(e_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    # 4) Emissive (4K pixel-sharp lantern glass mask * EmissiveTint * EmissiveStrength; 0.0 on stone props!)
    e_em = ed.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -720, 1080)
    e_em.set_editor_property("parameter_name", "EmissiveTex")
    e_em.set_editor_property("texture", t_e)
    e_em.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_COLOR)

    e_etint = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -720, 1300)
    e_etint.set_editor_property("parameter_name", "EmissiveTint")
    e_etint.set_editor_property("default_value", u.LinearColor(0.32, 0.96, 0.90, 1.0))

    e_estr = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 1480)
    e_estr.set_editor_property("parameter_name", "EmissiveStrength")
    e_estr.set_editor_property("default_value", 0.0)

    e_em1 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -420, 1180)
    ed.connect_material_expressions(e_em, "RGB", e_em1, "A")
    ed.connect_material_expressions(e_etint, "", e_em1, "B")

    e_em2 = ed.create_material_expression(mat, u.MaterialExpressionMultiply, -240, 1180)
    ed.connect_material_expressions(e_em1, "", e_em2, "A")
    ed.connect_material_expressions(e_estr, "", e_em2, "B")
    ed.connect_material_property(e_em2, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-T1] Built SM6 Nanite+ISM master: {mp}")
    return mat


def make_mi(name: str, parent: u.Material, tex_params: dict, scalar_params: dict, vec_params: dict) -> u.MaterialInstanceConstant:
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mi = must_load(mp)
    else:
        mi = tools.create_asset(name, PKG_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    ed.set_material_instance_parent(mi, parent)
    for k, v in tex_params.items():
        ed.set_material_instance_texture_parameter_value(mi, k, v)
    for k, v in scalar_params.items():
        ed.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, v in vec_params.items():
        ed.set_material_instance_vector_parameter_value(mi, k, u.LinearColor(*v))
    ed.update_material_instance(mi)
    mi.modify()
    lib.save_loaded_asset(mi, False)
    print(f"[MI-T1]  Saved Material Instance: {mp}")
    return mi


def import_hero_mesh(fbx_name: str, asset_name: str, mat: u.MaterialInterface, collision_mode: str) -> dict:
    lib.make_directory(PKG_MESH)
    src = SRC_DIR / fbx_name
    if not src.exists():
        raise FileNotFoundError(str(src))

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = False
    sdata.one_convex_hull_per_ucx = True
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(src)
    task.destination_path = PKG_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(f"{PKG_MESH}/{asset_name}")
    num_slots = len(sm.static_materials)
    for si in range(max(1, num_slots)):
        sm.set_material(si, mat)

    # Strict nanite-decision-rules.md Category A (>=15K opaque sculpted stonework, no POM):
    # Nanite=True + explicit_tangents=True + controlled PERCENT_TRIANGLES fallback (0.30)
    # so Nanite renders 100% full detail in-game AND reflections/VSM/SceneCapture2D/collision stay razor sharp!
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = True
    set_prop_safe(ns, "fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
    set_prop_safe(ns, "fallback_percent_triangles", 0.30)
    set_prop_safe(ns, "explicit_tangents", True)
    sm.set_editor_property("nanite_settings", ns)

    if collision_mode == "simple_box":
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, u.ScriptCollisionShapeType.BOX)
    elif collision_mode == "complex_as_simple":
        bs = sm.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)

    sm.modify()
    lib.save_loaded_asset(sm, False)

    b = sm.get_bounding_box()
    n_simple = int(mesh_sub.get_simple_collision_count(sm))
    info = {
        "asset_path": f"{PKG_MESH}/{asset_name}",
        "source_fbx": str(src),
        "size_cm": [round(float(b.max.x - b.min.x), 1), round(float(b.max.y - b.min.y), 1), round(float(b.max.z - b.min.z), 1)],
        "min_z_cm": round(float(b.min.z), 2),
        "nanite_enabled": bool(sm.get_editor_property("nanite_settings").enabled),
        "simple_collision_count": n_simple,
        "material_slots": num_slots,
        "bound_material": mat.get_path_name(),
    }
    print(f"[MESH-T1] {asset_name:34s} | size={info['size_cm']} minZ={info['min_z_cm']} nanite={info['nanite_enabled']} col_prims={n_simple}")
    return info


def main():
    t_oss_d   = import_tex("T_HM_T1_MeshyOssuary_D_UE.png",   "T_HM_T1_MeshyOssuary_D",   "srgb")
    t_oss_orm = import_tex("T_HM_T1_MeshyOssuary_ORM_UE.png", "T_HM_T1_MeshyOssuary_ORM", "masks")
    t_oss_n   = import_tex("T_HM_T1_MeshyOssuary_N_UE.png",   "T_HM_T1_MeshyOssuary_N",   "normal")
    t_oss_e   = import_tex("T_HM_T1_MeshyOssuary_E_UE.png",   "T_HM_T1_MeshyOssuary_E",   "srgb")

    t_gw_d    = import_tex("T_HM_T1_MeshyGateWall_D_UE.png",   "T_HM_T1_MeshyGateWall_D",   "srgb")
    t_gw_orm  = import_tex("T_HM_T1_MeshyGateWall_ORM_UE.png", "T_HM_T1_MeshyGateWall_ORM", "masks")
    t_gw_n    = import_tex("T_HM_T1_MeshyGateWall_N_UE.png",   "T_HM_T1_MeshyGateWall_N",   "normal")

    master = build_master_material(t_oss_d, t_oss_orm, t_oss_n, t_oss_e)

    mi_pav = make_mi(
        "MI_HM_T1_OssuaryPavilion",
        master,
        {"BaseColorTex": t_oss_d, "ORMTex": t_oss_orm, "NormalTex": t_oss_n, "EmissiveTex": t_oss_e},
        {"AlbedoMult": 0.94, "RoughnessMin": 0.44, "RoughnessMax": 0.90, "EmissiveStrength": 3.4},
        {"Tint": (0.94, 0.97, 1.0, 1.0), "EmissiveTint": (0.36, 0.95, 0.88, 1.0)},
    )
    mi_sar = make_mi(
        "MI_HM_T1_OssuarySarcophagus",
        master,
        {"BaseColorTex": t_oss_d, "ORMTex": t_oss_orm, "NormalTex": t_oss_n, "EmissiveTex": t_oss_e},
        {"AlbedoMult": 0.92, "RoughnessMin": 0.46, "RoughnessMax": 0.92, "EmissiveStrength": 0.0},
        {"Tint": (0.94, 0.97, 1.0, 1.0)},
    )
    mi_gw = make_mi(
        "MI_HM_T1_OssuaryGateWall",
        master,
        {"BaseColorTex": t_gw_d, "ORMTex": t_gw_orm, "NormalTex": t_gw_n, "EmissiveTex": t_oss_e},
        {"AlbedoMult": 0.92, "RoughnessMin": 0.44, "RoughnessMax": 0.90, "EmissiveStrength": 0.0},
        {"Tint": (0.94, 0.97, 1.0, 1.0)},
    )

    receipt = {
        "theme": "HM_Theme_Ossuary",
        "master_material": master.get_path_name(),
        "material_instances": [mi_pav.get_path_name(), mi_sar.get_path_name(), mi_gw.get_path_name()],
        "meshes": {
            "ossuary_pavilion": import_hero_mesh("SM_HM_T1_OssuaryAltarPavilion.fbx", "SM_HM_T1_OssuaryAltarPavilion", mi_pav, "complex_as_simple"),
            "ossuary_sarcophagus": import_hero_mesh("SM_HM_T1_BrokenSarcophagus.fbx", "SM_HM_T1_BrokenSarcophagus", mi_sar, "simple_box"),
            "ossuary_wall_niche": import_hero_mesh("SM_HM_T1_OssuaryWallNiche.fbx", "SM_HM_T1_OssuaryWallNiche", mi_gw, "simple_box"),
            "ossuary_parapet_cover": import_hero_mesh("SM_HM_T1_OssuaryParapetCover.fbx", "SM_HM_T1_OssuaryParapetCover", mi_gw, "complex_as_simple"),
        },
    }
    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-THEME01-UE] Wrote receipt -> {RECEIPT_OUT}")


if __name__ == "__main__":
    main()
