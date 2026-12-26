r"""UE 5.8 Headless Production Importer for AKM Magic-Crystal Shield R7 (AEGIS-74MC Model R1).

Safety & Delivery Contract:
  1. Backs up live `/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior.uasset` to F:\FPSGAMEData\...\Backup_BeforeUpgrade\ BEFORE overwrite.
  2. Imports 6 x 4K TC_BC7 / TC_NORMALMAP PBR Textures + 1 x 2K Crystal Cleavage Texture -> `/Game/Weapons/AKMBlackFalcon/R7/Textures/`.
  3. Authors & compiles 3 SM6 Opaque PBR Materials (`used_with_static_lighting=True`, `ps > 0`):
       - `/Game/Weapons/AKMBlackFalcon/R7/Materials/M_AKM_Aegis_Receiver` (Self-Wet `WeaponWetness`)
       - `/Game/Weapons/AKMBlackFalcon/R7/Materials/M_AKM_Aegis_Forend`   (Self-Wet `WeaponWetness`)
       - `/Game/Weapons/AKMBlackFalcon/R7/Materials/M_AKM_Aegis_Crystal`  (Faceted Royal Sapphire <-> Deep Crimson Ruby driven live by `ShieldCharge` & `DangerRed` + `WeaponWetness`)
  4. Imports 4-LOD Non-Nanite NoCollision `SM_AKM_BlackFalcon_Exterior` in-place to `/Game/Weapons/AKMBlackFalcon/R3/SM_AKM_BlackFalcon_Exterior`
     with exact 3 material slots (`M_AKM_Aegis_Receiver`, `M_AKM_Aegis_Forend`, `BF_Crystal`), MikkTSpace, HighPrecisionTangents, FullPrecisionUVs!
  5. Re-imports updated riveted medallion gunsmith icon PNG into `/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_akm_receiver_black_falcon_chassis`.
"""
import json, shutil
from pathlib import Path
import unreal as u

A  = u.AssetToolsHelpers.get_asset_tools()
E  = u.EditorAssetLibrary
L  = u.MaterialEditingLibrary
SM = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

PROJ      = Path(r"D:\FPS3D\FPSGAME")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Model_R1")
BK_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMCrystalShield_20261224\Backup_BeforeUpgrade")
TEX_ROOT  = PROD_ROOT / "Textures"
FBX_DIR   = PROD_ROOT / "FBX"
PKG_R7    = "/Game/Weapons/AKMBlackFalcon/R7"
RECEIPT   = PROJ / "Work" / "AKM_CrystalShield_20261224" / "Model_R1" / "ue_import_receipt.json"
RECEIPT.parent.mkdir(parents=True, exist_ok=True)
BK_DIR.mkdir(parents=True, exist_ok=True)

# 0) Safe one-time backup of live SM_AKM_BlackFalcon_Exterior.uasset BEFORE overwrite!
live_sm_disk = PROJ / "Content" / "Weapons" / "AKMBlackFalcon" / "R3" / "SM_AKM_BlackFalcon_Exterior.uasset"
bk_sm_disk   = BK_DIR / "SM_AKM_BlackFalcon_Exterior_R6_BeforeR7.uasset"
if live_sm_disk.exists() and not bk_sm_disk.exists():
    shutil.copy2(live_sm_disk, bk_sm_disk)
    u.log(f"BACKED_UP_LIVE_SM: {bk_sm_disk}")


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


def import_tex(sub, fname, dst_name, comp_key, srgb, is_normal=False, max_sz=4096):
    t = import_task(TEX_ROOT / sub / fname, PKG_R7 + "/Textures", dst_name)
    t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp_key))
    t.set_editor_property("srgb", srgb)
    t.set_editor_property("lod_group", getattr(u.TextureGroup, "TEXTUREGROUP_WEAPON_NORMAL_MAP" if is_normal else "TEXTUREGROUP_WEAPON"))
    t.set_editor_property("max_texture_size", max_sz)
    t.set_editor_property("lod_bias", 0)
    t.set_editor_property("never_stream", False)
    if is_normal:
        t.set_editor_property("flip_green_channel", False)
    return persist(t)


def build_self_wet_pbr_mat(name, t_bc, t_orm, t_nrm):
    folder = PKG_R7 + "/Materials"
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


def build_aegis_crystal_mat(name, t_frac):
    """Physical faceted Royal Sapphire <-> Deep Crimson Ruby dynamic crystal shader (SM6 Opaque DefaultLit).
    Driven live in 1P & 3P by `AKMGunShieldComponent`:
      - `ShieldCharge` (0.0..1.0, default 1.0): scales internal gemstone radiance & vein pulse!
      - `DangerRed`    (0.0..1.0, default 0.0): smoothly transitions ENTIRE rifle's crystals from Royal Sapphire -> Deep Crimson Ruby!
      - `WeaponWetness`(0.0..1.0, default 0.0): boosts crisp specular rain gloss!
    """
    folder = PKG_R7 + "/Materials"
    path = folder + "/" + name
    m = E.load_asset(path) if E.does_asset_exist(path) else A.create_asset(name, folder, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(m)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", False)
    m.set_editor_property("used_with_static_lighting", True)

    def node(kind, x=0, y=0, **kw):
        n = L.create_material_expression(m, getattr(u, "MaterialExpression" + kind), x, y)
        for k, v in kw.items():
            n.set_editor_property(k, v)
        return n

    def c3(r, g, b, x=0, y=0):
        return node("Constant3Vector", x, y, constant=u.LinearColor(r, g, b, 1.0))

    p_charge = node("ScalarParameter", -720, -420, parameter_name="ShieldCharge", default_value=1.0)
    p_red    = node("ScalarParameter", -720, -320, parameter_name="DangerRed",    default_value=0.0)
    p_wet    = node("ScalarParameter", -720,  220, parameter_name="WeaponWetness",default_value=0.0)

    # Sample 2K crisp crystalline cleavage map: R = delicate hairline veins, G = facet depth, B = sparkle
    s_fr = node("TextureSample", -720, -100, texture=t_frac, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    fres = node("Fresnel", -720, 80, exponent=3.2, base_reflect_fraction=0.08)

    # Deep Royal Sapphire vs Deep Crimson Ruby Core Base Colors
    bc_blue = c3(0.008, 0.055, 0.420, -560, -260)
    bc_red  = c3(0.450, 0.008, 0.015, -560, -160)
    bc_core = node("LinearInterpolate", -340, -220)
    L.connect_material_expressions(bc_blue, "", bc_core, "A")
    L.connect_material_expressions(bc_red,  "", bc_core, "B")
    L.connect_material_expressions(p_red,   "", bc_core, "Alpha")

    # Modulate core darkness by facet depth (G channel) -> 0.45..1.15 crystalline facet variance!
    g_rng = node("LinearInterpolate", -340, -80)
    L.connect_material_expressions(node("Constant", -500, -90, r=0.42), "", g_rng, "A")
    L.connect_material_expressions(node("Constant", -500, -40, r=1.18), "", g_rng, "B")
    L.connect_material_expressions(s_fr, "G", g_rng, "Alpha")

    bc_mod = node("Multiply", -160, -180)
    L.connect_material_expressions(bc_core, "", bc_mod, "A")
    L.connect_material_expressions(g_rng,   "", bc_mod, "B")
    L.connect_material_property(bc_mod, "", u.MaterialProperty.MP_BASE_COLOR)

    # Crisp glass-like gemstone Metallic (0.08), Specular (0.92), Roughness (0.08 dry -> 0.03 wet)!
    L.connect_material_property(node("Constant", -180, 60, r=0.08), "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(node("Constant", -180, 130, r=0.92), "", u.MaterialProperty.MP_SPECULAR)
    r_crys = node("LinearInterpolate", -180, 210)
    L.connect_material_expressions(node("Constant", -360, 190, r=0.085), "", r_crys, "A")
    L.connect_material_expressions(node("Constant", -360, 250, r=0.030), "", r_crys, "B")
    L.connect_material_expressions(p_wet, "", r_crys, "Alpha")
    L.connect_material_property(r_crys, "", u.MaterialProperty.MP_ROUGHNESS)

    # Emissive: quiet deep core + delicate hairline cleavage veins + Fresnel rim!
    em_core_b = c3(0.015, 0.22, 1.35, -560, 320)
    em_core_r = c3(1.55,  0.02, 0.04, -560, 420)
    em_core   = node("LinearInterpolate", -340, 360)
    L.connect_material_expressions(em_core_b, "", em_core, "A")
    L.connect_material_expressions(em_core_r, "", em_core, "B")
    L.connect_material_expressions(p_red,     "", em_core, "Alpha")

    em_vein_b = c3(0.18, 0.92, 2.80, -560, 520)
    em_vein_r = c3(3.10, 0.26, 0.10, -560, 620)
    em_vein   = node("LinearInterpolate", -340, 560)
    L.connect_material_expressions(em_vein_b, "", em_vein, "A")
    L.connect_material_expressions(em_vein_r, "", em_vein, "B")
    L.connect_material_expressions(p_red,     "", em_vein, "Alpha")

    # Blend core -> hairline veins using R channel
    em_mix = node("LinearInterpolate", -160, 440)
    L.connect_material_expressions(em_core, "", em_mix, "A")
    L.connect_material_expressions(em_vein, "", em_mix, "B")
    L.connect_material_expressions(s_fr, "R", em_mix, "Alpha")

    # Boost rim & sparkle + scale by ShieldCharge (minimum 0.28 glow so depleted shield still reads as dark sapphire/ruby!)
    f_boost = node("Add", -160, 580)
    L.connect_material_expressions(node("Constant", -320, 560, r=0.55), "", f_boost, "A")
    L.connect_material_expressions(fres, "", f_boost, "B")

    chg_rng = node("LinearInterpolate", -160, 680)
    L.connect_material_expressions(node("Constant", -340, 660, r=0.28), "", chg_rng, "A")
    L.connect_material_expressions(node("Constant", -340, 720, r=1.18), "", chg_rng, "B")
    L.connect_material_expressions(p_charge, "", chg_rng, "Alpha")

    # Extra crimson alarm intensity kick when DangerRed = 1.0!
    red_kick = node("LinearInterpolate", -160, 780)
    L.connect_material_expressions(node("Constant", -340, 760, r=1.00), "", red_kick, "A")
    L.connect_material_expressions(node("Constant", -340, 820, r=1.35), "", red_kick, "B")
    L.connect_material_expressions(p_red, "", red_kick, "Alpha")

    em_s1 = node("Multiply", 20, 520)
    L.connect_material_expressions(em_mix,  "", em_s1, "A")
    L.connect_material_expressions(f_boost, "", em_s1, "B")

    em_s2 = node("Multiply", 140, 580)
    L.connect_material_expressions(em_s1,   "", em_s2, "A")
    L.connect_material_expressions(chg_rng, "", em_s2, "B")

    em_fin = node("Multiply", 260, 620)
    L.connect_material_expressions(em_s2,    "", em_fin, "A")
    L.connect_material_expressions(red_kick, "", em_fin, "B")
    L.connect_material_property(em_fin, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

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


def import_4lod_mesh(fbx_base, dst_folder, dst_name, slot_bindings, screen_sizes=(1.0, 0.32, 0.14, 0.05)):
    mesh = import_task(FBX_DIR / f"{fbx_base}_LOD0.fbx", dst_folder, dst_name, make_fbx_options())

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

    want_map = {wn: mo for wn, mo in slot_bindings}
    s_mats = list(mesh.get_editor_property("static_materials"))
    if len(s_mats) != len(slot_bindings):
        raise RuntimeError(f"{dst_name}: expected {len(slot_bindings)} slots, got {len(s_mats)}")
    for smat in s_mats:
        imp_n = str(smat.get_editor_property("imported_material_slot_name"))
        cur_n = str(smat.material_slot_name)
        key = imp_n if imp_n in want_map else cur_n
        if key not in want_map:
            raise RuntimeError(f"{dst_name}: unexpected slot ({cur_n}, imported={imp_n}), want {list(want_map.keys())}")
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
    u.log(f"IMPORTED_4LOD {dst_name}: lods={rec['lod_count']} tris={[x['tris'] for x in rec['lods']]} slots={rec['slots']} bounds_cm=({rec['min_cm']}..{rec['max_cm']})")
    return rec


# 1) Import 6 x 4K PBR Textures + 2K Crystal Cleavage Map
u.log("=== [1/4] Importing 6 x 4K TC_BC7/BC5 PBR Textures + 2K Crystal Map ===")
t_r_bc  = import_tex("Receiver", "T_AKM_Aegis_Receiver_BaseColor_4K.png", "T_AKM_Aegis_Receiver_BaseColor_4K", "TC_BC7",       True,  False, 4096)
t_r_orm = import_tex("Receiver", "T_AKM_Aegis_Receiver_ORM_4K.png",       "T_AKM_Aegis_Receiver_ORM_4K",       "TC_BC7",       False, False, 4096)
t_r_nrm = import_tex("Receiver", "T_AKM_Aegis_Receiver_NormalDX_4K.png",  "T_AKM_Aegis_Receiver_NormalDX_4K",  "TC_NORMALMAP", False, True,  4096)
t_f_bc  = import_tex("Forend",   "T_AKM_Aegis_Forend_BaseColor_4K.png",   "T_AKM_Aegis_Forend_BaseColor_4K",   "TC_BC7",       True,  False, 4096)
t_f_orm = import_tex("Forend",   "T_AKM_Aegis_Forend_ORM_4K.png",         "T_AKM_Aegis_Forend_ORM_4K",         "TC_BC7",       False, False, 4096)
t_f_nrm = import_tex("Forend",   "T_AKM_Aegis_Forend_NormalDX_4K.png",    "T_AKM_Aegis_Forend_NormalDX_4K",    "TC_NORMALMAP", False, True,  4096)
t_c_fr  = import_tex("Crystal",  "T_AKM_Aegis_Crystal_Fracture_2K.png",   "T_AKM_Aegis_Crystal_Fracture_2K",   "TC_BC7",       False, False, 2048)

# 2) Author & Verify 3 SM6 Materials
u.log("=== [2/4] Authoring & Compiling 3 SM6 Materials ===")
m_recv, ps_r = build_self_wet_pbr_mat("M_AKM_Aegis_Receiver", t_r_bc, t_r_orm, t_r_nrm)
m_fore, ps_f = build_self_wet_pbr_mat("M_AKM_Aegis_Forend",   t_f_bc, t_f_orm, t_f_nrm)
m_crys, ps_c = build_aegis_crystal_mat("M_AKM_Aegis_Crystal", t_c_fr)

# 3) Import 4-LOD Non-Nanite SM_AKM_BlackFalcon_Exterior in-place!
u.log("=== [3/4] Importing 4-LOD Non-Nanite SM_AKM_BlackFalcon_Exterior ===")
r_sm = import_4lod_mesh(
    "SM_AKM_BlackFalcon_Exterior",
    "/Game/Weapons/AKMBlackFalcon/R3",
    "SM_AKM_BlackFalcon_Exterior",
    [("M_AKM_Aegis_Receiver", m_recv), ("M_AKM_Aegis_Forend", m_fore), ("BF_Crystal", m_crys)],
    screen_sizes=(1.0, 0.32, 0.14, 0.05),
)

# 4) Re-import Refreshed Riveted Gunsmith Medallion Icon .uasset!
u.log("=== [4/4] Re-importing Refreshed Riveted Gunsmith Icon ===")
icon_png = PROJ / "Content" / "ColdSteelData" / "AttachmentIcons20260913" / "FramedFirearms" / "ue_akm_receiver_black_falcon_chassis.png"
if icon_png.exists():
    ic = import_task(icon_png, "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms", "ue_akm_receiver_black_falcon_chassis")
    ic.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
    ic.set_editor_property("srgb", True)
    ic.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    ic.set_editor_property("never_stream", True)
    persist(ic)
    u.log("REIMPORTED_ICON_UASSET: ue_akm_receiver_black_falcon_chassis")

out = {
    "materials": {"M_AKM_Aegis_Receiver_ps": ps_r, "M_AKM_Aegis_Forend_ps": ps_f, "M_AKM_Aegis_Crystal_ps": ps_c},
    "mesh": r_sm,
}
RECEIPT.write_text(json.dumps(out, indent=2), encoding="utf-8")
(PROD_ROOT / "ue5_import_receipt.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
u.log("AKM_AEGIS_UE5_IMPORT_ALL_DONE")
