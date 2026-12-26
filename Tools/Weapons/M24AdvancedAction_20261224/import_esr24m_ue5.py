r"""UE 5.8 Headless Production Importer for ESR-24M M24 Advanced Action Upgrade (Model R1).

Imports & Binds:
  1. 6 x 4K TC_BC7 / TC_NORMALMAP PBR Textures -> /Game/Weapons/M24/AdvancedAction20261224/Textures/
       T_ESR24M_{Receiver,Forend}_{BaseColor_4K, ORM_4K, NormalDX_4K}
  2. 2 x Self-Wet SM6 Opaque PBR Materials (WeaponWetness scalar + used_with_static_lighting=True + ps > 0)
       /Game/Weapons/M24/AdvancedAction20261224/Materials/M_ESR24M_{Receiver,Forend}
  3. 4 x Non-Nanite 4-LOD StaticMeshes (exact MikkTSpace, HighPrecisionTangents, FullPrecisionUVs, NoCollision):
       - /Game/Weapons/M24/AdvancedAction20261029/Meshes/SM_M24_m24_advanced_action
       - /Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_AdvancedFront_ForIndependentGrip
       - /Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes/SM_M24_ReceiverStock_Advanced  (trimmed to Y=112.37 mm, existing mats preserved!)
       - /Game/Weapons/M24/CarbonSpine20261104/Meshes/SM_M24_CarbonSpine_Advanced           (trimmed to Y=112.37 mm, existing mats preserved!)
"""
import json
from pathlib import Path
import unreal as u

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
L  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M24AdvancedAction_20261224\Model_R1")
TEX_ROOT  = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
PKG_NEW   = "/Game/Weapons/M24/AdvancedAction20261224"
RECEIPT   = Path(r"D:\FPS3D\FPSGAME\Work\M24AdvancedAction_20261224\Model_R1\ue_import_receipt.json")
RECEIPT.parent.mkdir(parents=True, exist_ok=True)


def persist(obj):
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError("Save failed: " + obj.get_path_name())
    return obj


def import_task(fn, dst_path, dst_name, opt=None):
    item = u.AssetImportTask()
    item.filename = str(fn)
    item.destination_name = dst_name
    item.destination_path = dst_path
    item.automated = True
    item.replace_existing = True
    item.replace_existing_settings = True
    item.save = False
    if opt:
        item.options = opt
        item.factory = u.FbxFactory()
    A.import_asset_tasks([item])
    if not item.imported_object_paths:
        raise RuntimeError("Import failed: " + str(fn))
    o = u.load_asset(dst_path + "/" + dst_name)
    if not o:
        raise RuntimeError("Load failed: " + str(item.imported_object_paths))
    return o


def import_tex(sub, fname, dst_name, comp_key, srgb, is_normal=False):
    t = import_task(TEX_ROOT / sub / fname, PKG_NEW + "/Textures", dst_name)
    t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp_key))
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("lod_group", getattr(u.TextureGroup, "TEXTUREGROUP_WEAPON_NORMAL_MAP" if is_normal else "TEXTUREGROUP_WEAPON"))
    t.set_editor_property("max_texture_size", 4096)
    t.set_editor_property("lod_bias", 0)
    t.set_editor_property("never_stream", False)
    if is_normal:
        t.set_editor_property("flip_green_channel", False)
    return persist(t)


def build_self_wet_pbr_mat(name, t_bc, t_orm, t_nrm):
    folder = PKG_NEW + "/Materials"
    path = folder + "/" + name
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_static_lighting", True)

    def node(kind, x=-400, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    s_bc  = node("TextureSample", -640, -240, texture=t_bc,  sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    s_orm = node("TextureSample", -640,    0, texture=t_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    s_nrm = node("TextureSample", -640,  240, texture=t_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    # Native WeaponWetness scalar (0.0 dry -> 1.0 wet) picked up automatically by UWeatherViewEffectsComponent::ResolveWet()!
    w_param = node("ScalarParameter", -480, -360, parameter_name="WeaponWetness", default_value=0.0)

    bc_dark = node("Multiply", -400, -280)
    L.connect_material_expressions(s_bc, "", bc_dark, "A")
    L.connect_material_expressions(node("Constant", -540, -300, r=0.76), "", bc_dark, "B")
    bc_lerp = node("LinearInterpolate", -220, -240)
    L.connect_material_expressions(s_bc, "", bc_lerp, "A")
    L.connect_material_expressions(bc_dark, "", bc_lerp, "B")
    L.connect_material_expressions(w_param, "", bc_lerp, "Alpha")
    L.connect_material_property(bc_lerp, "", u.MaterialProperty.MP_BASE_COLOR)

    r_wet = node("Multiply", -400, 40)
    L.connect_material_expressions(s_orm, "G", r_wet, "A")
    L.connect_material_expressions(node("Constant", -540, 80, r=0.36), "", r_wet, "B")
    r_lerp = node("LinearInterpolate", -220, 0)
    L.connect_material_expressions(s_orm, "G", r_lerp, "A")
    L.connect_material_expressions(r_wet, "", r_lerp, "B")
    L.connect_material_expressions(w_param, "", r_lerp, "Alpha")
    L.connect_material_property(r_lerp, "", u.MaterialProperty.MP_ROUGHNESS)

    L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_nrm, "", u.MaterialProperty.MP_NORMAL)

    L.layout_material_expressions(m)
    errs = L.recompile_material(m)
    if errs:
        raise RuntimeError(f"Material compile error {name}: {errs}")
    st = L.get_statistics(m)
    u.log(f"SM6_MAT {name:24s} ps={st.num_pixel_shader_instructions} vs={st.num_vertex_shader_instructions} staticLit={m.get_editor_property('used_with_static_lighting')}")
    if st.num_pixel_shader_instructions <= 0:
        raise RuntimeError(f"SM6 compile failed (ps=0) on {name}")
    return persist(m), int(st.num_pixel_shader_instructions)


def make_fbx_options():
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_mesh = True
    opt.import_as_skeletal = False
    opt.import_materials = False
    opt.import_textures = False
    opt.import_animations = False
    opt.override_full_name = True
    opt.reset_to_fbx_on_material_conflict = True
    d = opt.static_mesh_import_data
    d.combine_meshes = True
    d.auto_generate_collision = False
    d.remove_degenerates = True
    d.generate_lightmap_u_vs = False
    d.build_nanite = False
    d.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    return opt


def import_4lod_mesh(fbx_base, dst_folder, dst_name, slot_bindings, screen_sizes=(1.0, 0.30, 0.12, 0.04)):
    mesh = import_task(FBX_DIR / f"{fbx_base}_LOD0.fbx", dst_folder, dst_name, make_fbx_options())

    # Sync LOD0 material_slot_name to imported_material_slot_name before importing LOD1..3
    s0 = list(mesh.get_editor_property("static_materials"))
    for smat in s0:
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        if imp_n and imp_n != "None":
            smat.set_editor_property("material_slot_name", imp_n)
    mesh.set_editor_property("static_materials", s0)

    for lod_i in (1, 2, 3):
        lod_fn = str(FBX_DIR / f"{fbx_base}_LOD{lod_i}.fbx")
        res = SM.import_lod(mesh, lod_i, lod_fn)
        if res != lod_i:
            raise RuntimeError(f"{dst_name} LOD{lod_i} import failed: got {res}")

    # Disable auto-compute screen sizes so explicit 4-LOD screen thresholds persist cleanly!
    try:
        mesh.set_editor_property("auto_compute_lod_screen_size", False)
    except Exception:
        pass
    if not SM.set_lod_screen_sizes(mesh, list(screen_sizes)):
        raise RuntimeError(f"set_lod_screen_sizes failed on {dst_name}")

    for lod_i in range(SM.get_lod_count(mesh)):
        bset = SM.get_lod_build_settings(mesh, lod_i)
        for pk, pv in {
            "recompute_normals": False,
            "recompute_tangents": True,
            "use_mikk_t_space": True,
            "use_high_precision_tangent_basis": True,
            "use_full_precision_u_vs": True,
            "generate_lightmap_u_vs": False,
        }.items():
            bset.set_editor_property(pk, pv)
        SM.set_lod_build_settings(mesh, lod_i, bset)

    try:
        SM.remove_collisions(mesh)
    except Exception:
        pass

    # Bind exact deterministic material slots by matching imported name
    want_map = {wn: mo for wn, mo in slot_bindings}
    s_mats = list(mesh.get_editor_property("static_materials"))
    if len(s_mats) != len(slot_bindings):
        raise RuntimeError(f"{dst_name}: expected {len(slot_bindings)} slots, got {len(s_mats)}: {[(str(s.material_slot_name), str(s.get_editor_property('imported_material_slot_name'))) for s in s_mats]}")
    for smat in s_mats:
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        cur_n = str(smat.material_slot_name)
        key = imp_n if imp_n in want_map else cur_n
        if key not in want_map:
            raise RuntimeError(f"{dst_name}: unexpected slot ({cur_n}, imported={imp_n}), expected one of {list(want_map.keys())}")
        smat.set_editor_property("material_slot_name", key)
        smat.set_editor_property("material_interface", want_map[key])
    mesh.set_editor_property("static_materials", s_mats)
    mesh.modify()
    persist(mesh)

    bb = mesh.get_bounding_box()
    rec = {
        "asset": dst_folder + "/" + dst_name,
        "min_cm": [round(bb.min.x, 3), round(bb.min.y, 3), round(bb.min.z, 3)],
        "max_cm": [round(bb.max.x, 3), round(bb.max.y, 3), round(bb.max.z, 3)],
        "lod_count": SM.get_lod_count(mesh),
        "lods": [{"lod": i, "tris": mesh.get_num_triangles(i), "verts": SM.get_number_verts(mesh, i)} for i in range(SM.get_lod_count(mesh))],
        "slots": [str(s.material_slot_name) for s in mesh.get_editor_property("static_materials")],
    }
    u.log(f"IMPORTED_4LOD {dst_name}: lods={rec['lod_count']} tris={[x['tris'] for x in rec['lods']]} bounds_cm=({rec['min_cm']}..{rec['max_cm']})")
    return rec


# 1) Import 6 x 4K TC_BC7 / NormalDX Textures
u.log("=== [1/3] Importing 6 x 4K TC_BC7 / TC_NORMALMAP PBR Textures ===")
t_r_bc  = import_tex("Receiver", "T_ESR24M_Receiver_BaseColor_4K.png", "T_ESR24M_Receiver_BaseColor_4K", "TC_BC7",       True,  False)
t_r_orm = import_tex("Receiver", "T_ESR24M_Receiver_ORM_4K.png",       "T_ESR24M_Receiver_ORM_4K",       "TC_BC7",       False, False)
t_r_nrm = import_tex("Receiver", "T_ESR24M_Receiver_NormalDX_4K.png",  "T_ESR24M_Receiver_NormalDX_4K",  "TC_NORMALMAP", False, True)
t_f_bc  = import_tex("Forend",   "T_ESR24M_Forend_BaseColor_4K.png",   "T_ESR24M_Forend_BaseColor_4K",   "TC_BC7",       True,  False)
t_f_orm = import_tex("Forend",   "T_ESR24M_Forend_ORM_4K.png",         "T_ESR24M_Forend_ORM_4K",         "TC_BC7",       False, False)
t_f_nrm = import_tex("Forend",   "T_ESR24M_Forend_NormalDX_4K.png",    "T_ESR24M_Forend_NormalDX_4K",    "TC_NORMALMAP", False, True)

# 2) Build & Verify 2 Self-Wet SM6 Materials
u.log("=== [2/3] Authoring & Compiling 2 Self-Wet SM6 Materials ===")
m_recv, ps_r = build_self_wet_pbr_mat("M_ESR24M_Receiver", t_r_bc, t_r_orm, t_r_nrm)
m_fore, ps_f = build_self_wet_pbr_mat("M_ESR24M_Forend",   t_f_bc, t_f_orm, t_f_nrm)

# Preserve exact existing materials on the two trimmed independent stocks!
m_skel_0 = u.load_asset("/Game/Weapons/M24/FinishUnified20261103/Materials/MI_M24_metal_c26d31be2d")
m_skel_1 = u.load_asset("/Game/Weapons/M24/FinishUnified20261103/Materials/MI_M24_stock_32d3dee056")
m_carb_0 = u.load_asset("/Game/Weapons/M24/FinishUnified20261103/Materials/MI_M24_metal_c26d31be2d")
m_carb_1 = u.load_asset("/Game/Weapons/M24/CarbonSpine20261104/Meshy1105135808/M_M24_Meshy1105135808")
assert all([m_skel_0, m_skel_1, m_carb_0, m_carb_1]), "Missing existing independent stock material!"

# 3) Import ALL 4 Non-Nanite 4-LOD StaticMeshes!
u.log("=== [3/3] Importing 4 x Non-Nanite 4-LOD StaticMeshes ===")
r_va   = import_4lod_mesh("SM_M24_m24_advanced_action",
                          "/Game/Weapons/M24/AdvancedAction20261029/Meshes", "SM_M24_m24_advanced_action",
                          [("M_ESR24M_Receiver", m_recv), ("M_ESR24M_Forend", m_fore)])
r_vb   = import_4lod_mesh("SM_M24_AdvancedFront_ForIndependentGrip",
                          "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes", "SM_M24_AdvancedFront_ForIndependentGrip",
                          [("M_ESR24M_Receiver", m_recv), ("M_ESR24M_Forend", m_fore)])
r_skel = import_4lod_mesh("SM_M24_ReceiverStock_Advanced",
                          "/Game/Weapons/M24/ReceiverGripRebuild20261031/Meshes", "SM_M24_ReceiverStock_Advanced",
                          [("M24_NewReceiverMetal", m_skel_0), ("SniperStock_MeshySurface", m_skel_1)])
r_carb = import_4lod_mesh("SM_M24_CarbonSpine_Advanced",
                          "/Game/Weapons/M24/CarbonSpine20261104/Meshes", "SM_M24_CarbonSpine_Advanced",
                          [("CS_Receiver", m_carb_0), ("CS_Meshy", m_carb_1)])

out = {
    "materials": {"M_ESR24M_Receiver_ps": ps_r, "M_ESR24M_Forend_ps": ps_f},
    "meshes": [r_va, r_vb, r_skel, r_carb],
}
RECEIPT.write_text(json.dumps(out, indent=2), encoding="utf-8")
(PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
u.log("ESR24M_UE5_IMPORT_ALL_DONE")
