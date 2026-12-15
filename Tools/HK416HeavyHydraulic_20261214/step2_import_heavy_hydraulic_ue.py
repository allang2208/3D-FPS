"""
Step 2: UE 5.8 Headless Import, SM6 Material Authoring, 4-Level LODs & Config Sync
        for HK416 Legendary Body System "液压重锤重工系统" (HK416HeavyHydraulic_20261214)

Creates under /Game/Weapons/HK416/HeavyHydraulic_20261214/:
  - Textures/T_HK416_HeavyHydraulic_{BC,ORM,N}                  (4K, NeverStream=False, OpenGL->DX N flip)
  - Textures/T_HK416_HeavyHydraulic_Thermal_{BC,ORM,N,Mask}     (2K rainbow heat-blued titanium + heat mask)
  - Materials/M_HK416_HeavyHydraulic_Armor                      (SM6 billet tungsten/ochre/knurl/steel + BVH AO)
  - Materials/M_HK416_HeavyHydraulic_Pistons                    (SM6 mirror-chrome rods + PistonWorldOffset WPO!)
  - Materials/M_HK416_HeavyHydraulic_ThermalBarrel              (SM6 120-hole rainbow titanium + HeatGlow/PierceMode!)
  - Materials/M_HK416_HeavyHydraulic_ThermalCore                (SM6 inner steel barrel glowing cherry->molten-orange!)
  - Materials/M_HK416_HeavyHydraulic_UpperBillet                (SM6 matching billet tungsten-grey upper receiver)
  - Materials/M_HK416_HeavyHydraulic_{LowerBlack,Stock,RearGrip,Magazine,Sights} (matte tactical charcoal contrast!)
  - Materials/M_HK416_HeavyHydraulic_Beam                       (SM6 additive molten-gold/orange kinetic AP beam!)
  - SM_HK416_HeavyHydraulic_Beam                                (Non-Nanite unit 100cm +X kinetic tracer mesh)
  - DA_HK416_HeavyHydraulic_LODSettings                         (4-Level Safe Far-Distance LOD policy: 1.0/0.18/0.08/0.03)
  - SK_HK416_HeavyHydraulic_Manny                               (Sharing SK_HK416_Manny_Skeleton, 16-bit tangents,
                                                                 full-precision UVs, Non-Nanite, 4 LODs)
  - Syncs Content/ColdSteelData/modular_outfits.json            (exact measured hide_source_materials for arm slots!)
  - Syncs Config/DefaultGame.ini                                (+DirectoriesToAlwaysCook)
"""

import copy
import hashlib
import json
import re
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416HeavyHydraulic_20261214")
TEX_SRC = PROD / "Textures"
FBX_PATH = PROD / "Exports" / "SK_HK416_HeavyHydraulic_Manny.fbx"
BEAM_FBX_PATH = PROD / "Exports" / "SM_HK416_HeavyHydraulic_Beam.fbx"
SURFACE_MANIFEST = ROOT / r"SourceAssets\WeaponSurface20260930\HK416\current_surface_bindings.json"

HH_GAME = "/Game/Weapons/HK416/HeavyHydraulic_20261214"
HK_SKEL_PATH = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny_Skeleton"
DST_SK_NAME = "SK_HK416_HeavyHydraulic_Manny"
DST_SK_PATH = f"{HH_GAME}/{DST_SK_NAME}"
DST_BEAM_NAME = "SM_HK416_HeavyHydraulic_Beam"
DST_BEAM_PATH = f"{HH_GAME}/{DST_BEAM_NAME}"
REV_TAG = "HK416HeavyHydraulic_20261214_v5"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    if not E.save_loaded_asset(obj, False):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def wire_any(src, spin: str, dst, candidates):
    for dpin in candidates:
        if L.connect_material_expressions(src, spin, dst, dpin):
            return dpin
    raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{candidates}")


def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        for expr in list(L.get_material_expressions(mat)):
            L.delete_material_expression(mat, expr)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating material {pkg}")
    return mat


def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def make_custom_output(name: str, out_type=u.CustomMaterialOutputType.CMOT_FLOAT1):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def import_one_tex(fp: Path, dest_dir: str, tname: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture: {fp}")
    pkg = f"{dest_dir}/{tname}"
    fsha = sha_file(fp) + f"_{kind}_v5"
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "HeavyHydraulicTexSHA") == fsha:
        return existing

    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = dest_dir
    task.destination_name = tname
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])

    tx = u.load_asset(pkg)
    if not tx:
        raise RuntimeError(f"Texture import failed: {fp}")
    tx.set_editor_property("never_stream", False)
    tx.set_editor_property("virtual_texture_streaming", False)

    if kind == "BC":
        tx.set_editor_property("srgb", True)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
    elif kind == "Mask":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        tx.set_editor_property("flip_green_channel", True)  # OpenGL (+Y up) -> DX (-Y down)
    else:  # ORM
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)

    E.set_metadata_tag(tx, "HeavyHydraulicTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_HH_TEX: {pkg} ({kind})")
    return tx


def extract_native_textures_from_mat(mat_path: str):
    obj = u.load_asset(mat_path)
    if obj is None:
        return {}
    base = obj.get_base_material() if hasattr(obj, "get_base_material") else obj
    found = {}
    if isinstance(base, u.Material):
        for expr in list(L.get_material_expressions(base)):
            if isinstance(expr, u.MaterialExpressionTextureSample) and expr.texture:
                tn = expr.texture.get_name().lower()
                if "finegrain" in tn or "grain" in tn:
                    continue
                if "albedo" in tn or "basecolor" in tn or "_bc" in tn or "diffuse" in tn:
                    found.setdefault("albedo", expr.texture)
                elif "normal" in tn or "_n" in tn or expr.sampler_type == u.MaterialSamplerType.SAMPLERTYPE_NORMAL:
                    found.setdefault("normal", expr.texture)
                elif "rough" in tn:
                    found.setdefault("roughness", expr.texture)
                elif "metal" in tn:
                    found.setdefault("metallic", expr.texture)
                elif "_ao" in tn or "ambient" in tn:
                    found.setdefault("ao", expr.texture)
    return found


def sampler_type_for(tex):
    cs = tex.get_editor_property("compression_settings")
    srgb = bool(tex.get_editor_property("srgb"))
    if cs == u.TextureCompressionSettings.TC_NORMALMAP:
        return u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    if cs == u.TextureCompressionSettings.TC_MASKS:
        return u.MaterialSamplerType.SAMPLERTYPE_MASKS
    if cs == u.TextureCompressionSettings.TC_GRAYSCALE:
        return u.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
    return u.MaterialSamplerType.SAMPLERTYPE_COLOR if srgb else u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR


def build_contrast_part_material(mat_dir: str, name: str, ref_mat_paths: list,
                                 tint_rgb, desat_frac: float, metallic_val: float,
                                 rough_target: float, rough_blend: float,
                                 lift_rgb=None, lift_blend: float = 0.0):
    """Build SM6 zero-error tactical charcoal or billet tungsten contrast material reusing native HK416 detail maps."""
    texs = {}
    for p in ref_mat_paths:
        texs = extract_native_textures_from_mat(p)
        if texs.get("albedo") and texs.get("normal"):
            break

    mat = get_or_create_mat(mat_dir, name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_static_lighting", False)

    if texs.get("albedo"):
        s_alb = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, -240)
        s_alb.texture = texs["albedo"]
        s_alb.sampler_type = sampler_type_for(texs["albedo"])

        src_node, src_pin = s_alb, "RGB"
        if desat_frac > 0.01:
            des = L.create_material_expression(mat, u.MaterialExpressionDesaturation, -460, -240)
            c_df = L.create_material_expression(mat, u.MaterialExpressionConstant, -640, -80)
            c_df.set_editor_property("r", float(desat_frac))
            wire(s_alb, "RGB", des, "")
            wire(c_df, "", des, "Fraction")
            src_node, src_pin = des, ""

        c_tint = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -460, -80)
        c_tint.set_editor_property("constant", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        mul_bc = L.create_material_expression(mat, u.MaterialExpressionMultiply, -240, -200)
        wire(src_node, src_pin, mul_bc, "A")
        wire(c_tint, "", mul_bc, "B")
        if lift_rgb is not None and lift_blend > 0.01:
            c_lift = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -240, -340)
            c_lift.set_editor_property("constant", u.LinearColor(lift_rgb[0], lift_rgb[1], lift_rgb[2], 1.0))
            c_lb = L.create_material_expression(mat, u.MaterialExpressionConstant, -240, -280)
            c_lb.set_editor_property("r", float(lift_blend))
            lerp_bc = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -80, -240)
            wire(mul_bc, "", lerp_bc, "A")
            wire(c_lift, "", lerp_bc, "B")
            wire(c_lb, "", lerp_bc, "Alpha")
            L.connect_material_property(lerp_bc, "", u.MaterialProperty.MP_BASE_COLOR)
        else:
            L.connect_material_property(mul_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    else:
        c_tint = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -240, -200)
        c_tint.set_editor_property("constant", u.LinearColor(tint_rgb[0], tint_rgb[1], tint_rgb[2], 1.0))
        L.connect_material_property(c_tint, "", u.MaterialProperty.MP_BASE_COLOR)

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -240, -40)
    c_met.set_editor_property("r", float(metallic_val))
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)

    if texs.get("roughness"):
        s_r = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, 60)
        s_r.texture = texs["roughness"]
        s_r.sampler_type = sampler_type_for(texs["roughness"])
        c_rt = L.create_material_expression(mat, u.MaterialExpressionConstant, -480, 140)
        c_rt.set_editor_property("r", float(rough_target))
        c_rb = L.create_material_expression(mat, u.MaterialExpressionConstant, -480, 220)
        c_rb.set_editor_property("r", float(rough_blend))
        lerp_r = L.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -240, 80)
        wire(s_r, "R", lerp_r, "A")
        wire(c_rt, "", lerp_r, "B")
        wire(c_rb, "", lerp_r, "Alpha")
        L.connect_material_property(lerp_r, "", u.MaterialProperty.MP_ROUGHNESS)
    else:
        c_rt = L.create_material_expression(mat, u.MaterialExpressionConstant, -240, 80)
        c_rt.set_editor_property("r", float(rough_target))
        L.connect_material_property(c_rt, "", u.MaterialProperty.MP_ROUGHNESS)

    if texs.get("normal"):
        s_n = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 280)
        s_n.texture = texs["normal"]
        s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
        L.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

    if texs.get("ao"):
        s_ao = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 460)
        s_ao.texture = texs["ao"]
        s_ao.sampler_type = sampler_type_for(texs["ao"])
        L.connect_material_property(s_ao, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)

    L.recompile_material(mat)
    persist(mat)
    return mat


def build_materials(texs: dict) -> dict:
    mat_dir = f"{HH_GAME}/Materials"

    def make_atlas_mat(name: str, ao_strength: float, with_piston_wpo: bool = False):
        m = get_or_create_mat(mat_dir, name)
        m.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
        m.set_editor_property("used_with_skeletal_mesh", True)
        m.set_editor_property("used_with_static_lighting", False)

        s_bc = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, -280)
        s_bc.texture = texs["BC"]
        s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

        s_orm = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 0)
        s_orm.texture = texs["ORM"]
        s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

        s_n = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 280)
        s_n.texture = texs["N"]
        s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

        vcol = L.create_material_expression(m, u.MaterialExpressionVertexColor, -760, -480)
        c_one = L.create_material_expression(m, u.MaterialExpressionConstant, -560, -540)
        c_one.set_editor_property("r", 1.0)
        c_aow = L.create_material_expression(m, u.MaterialExpressionConstant, -560, -420)
        c_aow.set_editor_property("r", float(ao_strength))
        lerp_ao = L.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -380, -460)
        wire(c_one, "", lerp_ao, "A")
        wire(vcol, "R", lerp_ao, "B")
        wire(c_aow, "", lerp_ao, "Alpha")

        mul_bc = L.create_material_expression(m, u.MaterialExpressionMultiply, -180, -300)
        wire(s_bc, "RGB", mul_bc, "A")
        wire(lerp_ao, "", mul_bc, "B")
        L.connect_material_property(mul_bc, "", u.MaterialProperty.MP_BASE_COLOR)

        L.connect_material_property(s_orm, "B", u.MaterialProperty.MP_METALLIC)
        L.connect_material_property(s_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
        L.connect_material_property(s_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
        L.connect_material_property(s_n, "RGB", u.MaterialProperty.MP_NORMAL)

        if with_piston_wpo:
            # Live world-space bore-axis hydraulic piston recoil stroke (0,0,0 at rest / Gunsmith / Icons!)
            p_wpo = L.create_material_expression(m, u.MaterialExpressionVectorParameter, -260, 480)
            p_wpo.set_editor_property("parameter_name", "PistonWorldOffset")
            p_wpo.set_editor_property("default_value", u.LinearColor(0.0, 0.0, 0.0, 0.0))
            L.connect_material_property(p_wpo, "", u.MaterialProperty.MP_WORLD_POSITION_OFFSET)

        L.recompile_material(m)
        persist(m)
        return m

    m_armor = make_atlas_mat("M_HK416_HeavyHydraulic_Armor", ao_strength=0.10, with_piston_wpo=False)
    m_pistons = make_atlas_mat("M_HK416_HeavyHydraulic_Pistons", ao_strength=0.06, with_piston_wpo=True)

    # 3) M_HK416_HeavyHydraulic_ThermalBarrel — 120-hole rainbow heat-blued perforated titanium + dynamic HeatGlow!
    m_th = get_or_create_mat(mat_dir, "M_HK416_HeavyHydraulic_ThermalBarrel")
    m_th.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_th.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m_th.set_editor_property("used_with_skeletal_mesh", True)
    m_th.set_editor_property("used_with_static_lighting", False)

    s_tbc = L.create_material_expression(m_th, u.MaterialExpressionTextureSample, -780, -340)
    s_tbc.texture = texs["Thermal_BC"]
    s_tbc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    s_torm = L.create_material_expression(m_th, u.MaterialExpressionTextureSample, -780, -60)
    s_torm.texture = texs["Thermal_ORM"]
    s_torm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    s_tn = L.create_material_expression(m_th, u.MaterialExpressionTextureSample, -780, 200)
    s_tn.texture = texs["Thermal_N"]
    s_tn.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    s_tmk = L.create_material_expression(m_th, u.MaterialExpressionTextureSample, -780, 440)
    s_tmk.texture = texs["Thermal_Mask"]
    s_tmk.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    vcol_t = L.create_material_expression(m_th, u.MaterialExpressionVertexColor, -780, -540)
    c1_t = L.create_material_expression(m_th, u.MaterialExpressionConstant, -580, -600); c1_t.set_editor_property("r", 1.0)
    ca_t = L.create_material_expression(m_th, u.MaterialExpressionConstant, -580, -480); ca_t.set_editor_property("r", 0.22)
    la_t = L.create_material_expression(m_th, u.MaterialExpressionLinearInterpolate, -400, -520)
    wire(c1_t, "", la_t, "A"); wire(vcol_t, "R", la_t, "B"); wire(ca_t, "", la_t, "Alpha")
    mbc_t = L.create_material_expression(m_th, u.MaterialExpressionMultiply, -180, -340)
    wire(s_tbc, "RGB", mbc_t, "A"); wire(la_t, "", mbc_t, "B")
    L.connect_material_property(mbc_t, "", u.MaterialProperty.MP_BASE_COLOR)

    L.connect_material_property(s_torm, "B", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(s_torm, "G", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(s_torm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    L.connect_material_property(s_tn, "RGB", u.MaterialProperty.MP_NORMAL)

    p_heat_b = L.create_material_expression(m_th, u.MaterialExpressionScalarParameter, -580, 420)
    p_heat_b.set_editor_property("parameter_name", "HeatGlow"); p_heat_b.set_editor_property("default_value", 0.0)
    p_pm_b = L.create_material_expression(m_th, u.MaterialExpressionScalarParameter, -580, 500)
    p_pm_b.set_editor_property("parameter_name", "PierceMode"); p_pm_b.set_editor_property("default_value", 0.0)
    p_ads_b = L.create_material_expression(m_th, u.MaterialExpressionScalarParameter, -580, 580)
    p_ads_b.set_editor_property("parameter_name", "AdsDim"); p_ads_b.set_editor_property("default_value", 1.0)
    n_time_b = L.create_material_expression(m_th, u.MaterialExpressionTime, -580, 660)

    hlsl_barrel = """
    float h = saturate(HeatGlow);
    float pm = saturate(PierceMode);
    float eff = saturate(max(h, pm * 0.92));
    if (eff <= 0.002) return float3(0.0, 0.0, 0.0);
    // Heat concentrates inside recessed port walls (low VertexColor AO) and mid-barrel hot zone
    float cavity = saturate(1.12 - VCol.r);
    float env = lerp(0.32, 1.0, MaskRGB.r) * lerp(0.82, 1.18, MaskRGB.g);
    float pulse = 1.0 + pm * (0.18 * sin(TimeVal * 8.5));
    float intensity = pow(eff, 1.45) * (0.35 + 1.35 * cavity) * env * pulse;
    float3 cherry = float3(1.0, 0.10, 0.012);
    float3 molten = float3(1.0, 0.42, 0.045);
    float3 col = lerp(cherry, molten, saturate((eff - 0.35) * 1.45 + pm * 0.35));
    return col * intensity * (2.6 + pm * 3.8) * saturate(AdsDim);
    """
    cust_b = L.create_material_expression(m_th, u.MaterialExpressionCustom, -220, 460)
    cust_b.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_b.set_editor_property("code", hlsl_barrel)
    cust_b.set_editor_property("inputs", [
        make_custom_input("HeatGlow"), make_custom_input("PierceMode"),
        make_custom_input("AdsDim"), make_custom_input("TimeVal"),
        make_custom_input("VCol"), make_custom_input("MaskRGB"),
    ])
    wire(p_heat_b, "", cust_b, "HeatGlow")
    wire(p_pm_b, "", cust_b, "PierceMode")
    wire(p_ads_b, "", cust_b, "AdsDim")
    wire(n_time_b, "", cust_b, "TimeVal")
    wire(vcol_t, "", cust_b, "VCol")
    wire(s_tmk, "RGB", cust_b, "MaskRGB")
    L.connect_material_property(cust_b, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(m_th)
    persist(m_th)

    # 4) M_HK416_HeavyHydraulic_ThermalCore — Inner heavy steel barrel glowing brightly through all 120 circular holes!
    m_core = get_or_create_mat(mat_dir, "M_HK416_HeavyHydraulic_ThermalCore")
    m_core.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    m_core.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m_core.set_editor_property("used_with_skeletal_mesh", True)
    m_core.set_editor_property("used_with_static_lighting", False)

    c_cb = L.create_material_expression(m_core, u.MaterialExpressionConstant3Vector, -360, -240)
    c_cb.set_editor_property("constant", u.LinearColor(0.032, 0.035, 0.040, 1.0))
    c_cm = L.create_material_expression(m_core, u.MaterialExpressionConstant, -360, -100); c_cm.set_editor_property("r", 0.88)
    c_cr = L.create_material_expression(m_core, u.MaterialExpressionConstant, -360, -20); c_cr.set_editor_property("r", 0.34)
    L.connect_material_property(c_cb, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_cm, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_cr, "", u.MaterialProperty.MP_ROUGHNESS)

    s_cmk = L.create_material_expression(m_core, u.MaterialExpressionTextureSample, -740, 200)
    s_cmk.texture = texs["Thermal_Mask"]
    s_cmk.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    uv_c = L.create_material_expression(m_core, u.MaterialExpressionTextureCoordinate, -740, 40)
    p_heat_c = L.create_material_expression(m_core, u.MaterialExpressionScalarParameter, -740, 380)
    p_heat_c.set_editor_property("parameter_name", "HeatGlow"); p_heat_c.set_editor_property("default_value", 0.0)
    p_pm_c = L.create_material_expression(m_core, u.MaterialExpressionScalarParameter, -740, 460)
    p_pm_c.set_editor_property("parameter_name", "PierceMode"); p_pm_c.set_editor_property("default_value", 0.0)
    p_ads_c = L.create_material_expression(m_core, u.MaterialExpressionScalarParameter, -740, 540)
    p_ads_c.set_editor_property("parameter_name", "AdsDim"); p_ads_c.set_editor_property("default_value", 1.0)
    n_time_c = L.create_material_expression(m_core, u.MaterialExpressionTime, -740, 620)

    hlsl_core = """
    float h = saturate(HeatGlow);
    float pm = saturate(PierceMode);
    float eff = saturate(max(h, pm));
    if (eff <= 0.002) return float3(0.0, 0.0, 0.0);
    // UE flips V relative to Blender: UV0.y in [0.00..0.05] is the exposed exterior muzzle thread neck!
    // Keep exposed muzzle thread neck cool dark steel while the entire perforated barrel interior blazes!
    float inside = smoothstep(0.05, 0.14, UV0.y);
    float heatEnv = lerp(0.52, 1.0, MaskRGB.r) * lerp(0.75, 1.25, MaskRGB.g) * inside;
    float throb = 1.0 + pm * (0.24 * sin(TimeVal * 10.5 - UV0.y * 8.0));
    float3 cherry = float3(1.0, 0.08, 0.008);
    float3 orange = float3(1.0, 0.36, 0.025);
    float3 gold = float3(1.0, 0.74, 0.18);
    float3 col = lerp(cherry, orange, saturate(eff * 1.35));
    col = lerp(col, gold, saturate(pm * 0.75 * MaskRGB.g));
    float gain = lerp(0.0, 14.0, pow(eff, 1.25)) + pm * 16.0;
    return col * heatEnv * throb * gain * saturate(AdsDim);
    """
    cust_c = L.create_material_expression(m_core, u.MaterialExpressionCustom, -260, 260)
    cust_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_c.set_editor_property("code", hlsl_core)
    cust_c.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("MaskRGB"),
        make_custom_input("HeatGlow"), make_custom_input("PierceMode"),
        make_custom_input("AdsDim"), make_custom_input("TimeVal"),
    ])
    wire(uv_c, "", cust_c, "UV0")
    wire(s_cmk, "RGB", cust_c, "MaskRGB")
    wire(p_heat_c, "", cust_c, "HeatGlow")
    wire(p_pm_c, "", cust_c, "PierceMode")
    wire(p_ads_c, "", cust_c, "AdsDim")
    wire(n_time_c, "", cust_c, "TimeVal")
    L.connect_material_property(cust_c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(m_core)
    persist(m_core)

    # 5) M_HK416_HeavyHydraulic_Beam — Blazing thick molten-gold/orange kinetic AP tracer beam for "重穿模式"!
    m_beam = get_or_create_mat(mat_dir, "M_HK416_HeavyHydraulic_Beam")
    m_beam.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m_beam.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_beam.set_editor_property("two_sided", True)
    m_beam.set_editor_property("used_with_static_lighting", False)
    m_beam.set_editor_property("used_with_skeletal_mesh", False)

    uv_b = L.create_material_expression(m_beam, u.MaterialExpressionTextureCoordinate, -760, -180)
    vc_b = L.create_material_expression(m_beam, u.MaterialExpressionVertexColor, -760, -60)
    p_age = L.create_material_expression(m_beam, u.MaterialExpressionScalarParameter, -760, 80)
    p_age.set_editor_property("parameter_name", "TrailAge"); p_age.set_editor_property("default_value", 0.04)
    p_len = L.create_material_expression(m_beam, u.MaterialExpressionScalarParameter, -760, 160)
    p_len.set_editor_property("parameter_name", "TrailLengthM"); p_len.set_editor_property("default_value", 18.0)
    p_stk = L.create_material_expression(m_beam, u.MaterialExpressionScalarParameter, -760, 240)
    p_stk.set_editor_property("parameter_name", "StackAlpha"); p_stk.set_editor_property("default_value", 1.0)
    p_bads = L.create_material_expression(m_beam, u.MaterialExpressionScalarParameter, -760, 320)
    p_bads.set_editor_property("parameter_name", "AdsDim"); p_bads.set_editor_property("default_value", 1.0)
    s_bmk = L.create_material_expression(m_beam, u.MaterialExpressionTextureSample, -760, 420)
    s_bmk.texture = texs["Thermal_Mask"]
    s_bmk.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_pnorm = L.create_material_expression(m_beam, u.MaterialExpressionPixelNormalWS, -760, 560)
    n_camv = L.create_material_expression(m_beam, u.MaterialExpressionCameraVectorWS, -760, 640)

    hlsl_beam = """
    float age = max(TrailAge, 0.0);
    float life = saturate(1.0 - age / 0.42);
    float flash = exp(-age * 16.0);
    float wake = pow(life, 1.65);

    // Axial Mach shock rings racing from muzzle (UV.x=0) -> target (UV.x=1)
    float ax = saturate(UV0.x);
    float muzzleFade = smoothstep(0.0, 0.032, ax);
    float tipFade = 1.0 - smoothstep(0.955, 1.0, ax);
    float endMask = muzzleFade * tipFade;

    float shockCoord = ax * max(TrailLengthM, 1.0) * 1.75 - age * 48.0;
    float shockRings = 0.68 + 0.32 * pow(0.5 + 0.5 * sin(shockCoord * 6.28318), 3.0);
    float grain = lerp(0.74, 1.26, MaskRGB.g);

    // Fresnel cylindrical soft-edge falloff eliminates hard boxy tube silhouettes!
    float ndv = saturate(abs(dot(normalize(NWS), normalize(CamVec))));
    float coreSoft = pow(ndv, 0.85);
    float wakeSoft = pow(ndv, 2.15);

    // Layer mask from VCol.r: 1.0=molten core, 0.72=crossed radial fins, 0.42=outer kinetic wake
    float isCore = smoothstep(0.82, 0.96, VCol.r);
    float isFin = smoothstep(0.56, 0.68, VCol.r) * (1.0 - isCore);
    float finEdge = 1.0 - abs(UV0.y * 2.0 - 1.0);
    float finShape = pow(saturate(finEdge), 2.35);

    float3 coreCol = float3(1.0, 0.90, 0.52) * (16.0 * flash + 7.2 * wake) * coreSoft;
    float3 wakeCol = float3(1.0, 0.24, 0.018) * (7.0 * flash + 4.4 * wake) * shockRings * grain * wakeSoft;
    float3 finCol = float3(1.0, 0.48, 0.045) * (8.5 * flash + 4.8 * wake) * shockRings * finShape;

    float3 outCol = lerp(wakeCol, finCol, isFin);
    outCol = lerp(outCol, coreCol, isCore);
    float stackBoost = 1.0 + 0.35 * saturate(StackAlpha);
    return outCol * endMask * stackBoost * saturate(AdsDim);
    """
    cust_bm = L.create_material_expression(m_beam, u.MaterialExpressionCustom, -240, 80)
    cust_bm.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_bm.set_editor_property("code", hlsl_beam)
    cust_bm.set_editor_property("inputs", [
        make_custom_input("UV0"), make_custom_input("VCol"),
        make_custom_input("TrailAge"), make_custom_input("TrailLengthM"),
        make_custom_input("StackAlpha"), make_custom_input("AdsDim"),
        make_custom_input("MaskRGB"), make_custom_input("NWS"),
        make_custom_input("CamVec"),
    ])
    wire(uv_b, "", cust_bm, "UV0")
    wire(vc_b, "", cust_bm, "VCol")
    wire(p_age, "", cust_bm, "TrailAge")
    wire(p_len, "", cust_bm, "TrailLengthM")
    wire(p_stk, "", cust_bm, "StackAlpha")
    wire(p_bads, "", cust_bm, "AdsDim")
    wire(s_bmk, "RGB", cust_bm, "MaskRGB")
    wire(n_pnorm, "", cust_bm, "NWS")
    wire(n_camv, "", cust_bm, "CamVec")
    L.connect_material_property(cust_bm, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(m_beam)
    persist(m_beam)

    # 6) Concept F Two-Tone Contrast Materials for preserved HK416 parts:
    #    - Upper_body (back Picatinny rail, brass deflector, charging handle, forward assist): CNC billet tungsten-grey!
    #    - Lower_body / Stock / RearGrip / Magazine / Sights: matte tactical charcoal-black!
    bindings = json.loads(SURFACE_MANIFEST.read_text(encoding="utf-8"))["meshes"][
        "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny"
    ]
    m_upper_billet = build_contrast_part_material(
        mat_dir, "M_HK416_HeavyHydraulic_UpperBillet",
        [bindings["M_HK416_Upper_body"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Upper_body"],
        tint_rgb=(0.95, 0.93, 0.88), desat_frac=0.92, metallic_val=0.56,
        rough_target=0.34, rough_blend=0.65,
        lift_rgb=(0.24, 0.23, 0.20), lift_blend=0.72,
    )
    m_lower_black = build_contrast_part_material(
        mat_dir, "M_HK416_HeavyHydraulic_LowerBlack",
        [bindings["M_HK416_Lower_body"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Lower_body"],
        tint_rgb=(0.74, 0.76, 0.80), desat_frac=0.0, metallic_val=0.32,
        rough_target=0.45, rough_blend=0.55,
    )
    m_stock = build_contrast_part_material(
        mat_dir, "M_HK416_HeavyHydraulic_Stock",
        [bindings["M_HK416_FactoryStock"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Stock"],
        tint_rgb=(0.50, 0.52, 0.55), desat_frac=0.96, metallic_val=0.06,
        rough_target=0.52, rough_blend=0.55,
    )
    m_grip = build_contrast_part_material(
        mat_dir, "M_HK416_HeavyHydraulic_RearGrip",
        [bindings["M_HK416_FactoryRearGrip"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Stock"],
        tint_rgb=(0.48, 0.50, 0.53), desat_frac=0.96, metallic_val=0.06,
        rough_target=0.55, rough_blend=0.55,
    )
    m_mag = build_contrast_part_material(
        mat_dir, "M_HK416_HeavyHydraulic_Magazine",
        [bindings["M_HK416_Mag_Silencer_Magazine"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Mag_Silencer_Magazine"],
        tint_rgb=(0.60, 0.62, 0.66), desat_frac=0.95, metallic_val=0.46,
        rough_target=0.40, rough_blend=0.60,
    )

    return {
        "M_HK416_HeavyHydraulic_Armor": m_armor,
        "M_HK416_HeavyHydraulic_Pistons": m_pistons,
        "M_HK416_HeavyHydraulic_ThermalBarrel": m_th,
        "M_HK416_HeavyHydraulic_ThermalCore": m_core,
        "M_HK416_HeavyHydraulic_Beam": m_beam,
        "M_HK416_FactoryMuzzle": m_armor,  # Reuse exact 4K atlas with zero extra shader permutations!
        "M_HK416_Upper_body": m_upper_billet,
        "M_HK416_Lower_body": m_lower_black,
        "M_HK416_FactoryStock": m_stock,
        "M_HK416_FactoryRearGrip": m_grip,
        "M_HK416_Mag_Silencer_Magazine": m_mag,
    }


def ensure_lod_settings() -> u.SkeletalMeshLODSettings:
    policy_path = f"{HH_GAME}/DA_HK416_HeavyHydraulic_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_HK416_HeavyHydraulic_LODSettings", HH_GAME, u.SkeletalMeshLODSettings, factory)
    levels = []
    for screen, tri_pct, max_dev in (
        (1.00, 1.00, 0.00),
        (0.18, 0.50, 0.00),
        (0.08, 0.22, 0.25),
        (0.03, 0.10, 0.50),
    ):
        grp = u.SkeletalMeshLODGroupSettings()
        rs = grp.get_editor_property("reduction_settings")
        for field, val in (
            ("base_lod", 0),
            ("num_of_triangles_percentage", float(tri_pct)),
            ("num_of_vert_percentage", 1.0),
            ("max_deviation_percentage", float(max_dev)),
            ("max_bones_per_vertex", 8),
            ("enforce_bone_boundaries", True),
            ("merge_coincident_vert_bones", False),
            ("welding_threshold", 0.0),
            ("recalc_normals", False),
            ("lock_edges", True),
        ):
            try:
                rs.set_editor_property(field, val)
            except Exception as ex:
                u.log_warning(f"LODSettings {field}: {ex}")
        grp.set_editor_property("screen_size", u.PerPlatformFloat(default=float(screen)))
        grp.set_editor_property("reduction_settings", rs)
        levels.append(grp)
    policy.set_editor_property("lod_groups", levels)
    persist(policy)
    return policy


def import_skeletal_mesh(hh_mats: dict):
    hk_skel = u.load_asset(HK_SKEL_PATH)
    if not hk_skel:
        raise RuntimeError(f"Missing HK416 skeleton: {HK_SKEL_PATH}")

    bindings = json.loads(SURFACE_MANIFEST.read_text(encoding="utf-8"))["meshes"][
        "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny"
    ]
    profiles_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    profiles_data = json.loads(profiles_path.read_text(encoding="utf-8-sig"))
    hk_profile = profiles_data["profiles"]["/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny"]
    skin_sk = u.load_asset(hk_profile["base"])
    skin_mats = dict(zip(("UpperArm", "Forearm", "Hand"), [x.material_interface for x in skin_sk.materials]))

    fbx_sha = sha_file(FBX_PATH)
    existing_sk = u.load_asset(DST_SK_PATH) if E.does_asset_exist(DST_SK_PATH) else None
    need_fbx = (
        existing_sk is None
        or E.get_metadata_tag(existing_sk, "HeavyHydraulicFBXSHA") != fbx_sha
        or E.get_metadata_tag(existing_sk, "HeavyHydraulicRev") != REV_TAG
        or int(S.get_lod_count(existing_sk)) != 4
    )
    if need_fbx:
        flag = "Interchange.FeatureFlags.Import.FBX"
        prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
        u.SystemLibrary.execute_console_command(None, f"{flag} 0")
        try:
            if E.does_asset_exist(DST_SK_PATH):
                E.delete_asset(DST_SK_PATH)
            opt = u.FbxImportUI()
            opt.automated_import_should_detect_type = False
            opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
            opt.import_as_skeletal = True
            opt.import_mesh = True
            opt.import_animations = False
            opt.import_materials = False
            opt.import_textures = False
            opt.create_physics_asset = False
            opt.skeleton = hk_skel
            opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
            opt.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
            opt.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)

            task = u.AssetImportTask()
            task.filename = str(FBX_PATH)
            task.destination_path = HH_GAME
            task.destination_name = DST_SK_NAME
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opt
            task.factory = u.FbxFactory()
            A.import_asset_tasks([task])
        finally:
            u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")
        sk = u.load_asset(DST_SK_PATH)
    else:
        sk = existing_sk

    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing {DST_SK_PATH}")
    if sk.skeleton != hk_skel:
        raise RuntimeError(f"Skeleton mismatch! Got {sk.skeleton}, expected {hk_skel}")

    slots = list(sk.materials)
    arm_indices = []
    slot_summary = []
    for i, slot in enumerate(slots):
        raw_name = str(slot.material_slot_name)
        canon = re.sub(r"[._]\d{3}$", "", raw_name)
        slot.material_slot_name = canon
        if "Manny" in canon:
            arm_indices.append(i)
            key = next((k for k in skin_mats if k.lower() in canon.lower()), "Hand")
            slot.material_interface = skin_mats[key]
        elif canon in hh_mats:
            slot.material_interface = hh_mats[canon]
        elif canon in bindings:
            mat_asset = u.load_asset(bindings[canon])
            if not mat_asset:
                raise RuntimeError(f"Missing published HK416 material {bindings[canon]}")
            slot.material_interface = mat_asset
        else:
            raise RuntimeError(f"Unmapped material slot on {DST_SK_NAME}: {raw_name} ({canon})")
        slots[i] = slot
        slot_summary.append((i, canon, slot.material_interface.get_path_name()))

    sk.set_editor_property("materials", slots)
    sk.set_editor_property("physics_asset", None)

    if need_fbx:
        b0 = S.get_lod_build_settings(sk, 0)
        b0.set_editor_property("use_full_precision_u_vs", True)
        b0.set_editor_property("use_high_precision_tangent_basis", True)
        b0.set_editor_property("recompute_normals", False)
        b0.set_editor_property("recompute_tangents", True)
        S.set_lod_build_settings(sk, 0, b0)

        lod_policy = ensure_lod_settings()
        sk.set_editor_property("lod_settings", lod_policy)
        if not S.regenerate_lod(sk, 4, True, False):
            raise RuntimeError("regenerate_lod(4) failed on SK_HK416_HeavyHydraulic_Manny")

        for li in range(int(S.get_lod_count(sk))):
            try:
                bli = S.get_lod_build_settings(sk, li)
                bli.set_editor_property("use_full_precision_u_vs", True)
                bli.set_editor_property("use_high_precision_tangent_basis", True)
                bli.set_editor_property("recompute_normals", False)
                bli.set_editor_property("recompute_tangents", True)
                S.set_lod_build_settings(sk, li, bli)
            except Exception as ex:
                u.log_warning(f"LOD{li} build setting note: {ex}")

    E.set_metadata_tag(sk, "HeavyHydraulicRev", REV_TAG)
    E.set_metadata_tag(sk, "HeavyHydraulicFBXSHA", fbx_sha)
    persist(sk)

    final_lods = int(S.get_lod_count(sk))
    u.log(f"SAVED_SK_HEAVY_HYDRAULIC: lods={final_lods} arm_indices={arm_indices} slots={len(slot_summary)}")
    for row in slot_summary:
        u.log(f"  SLOT[{row[0]}]: {row[1]} -> {row[2]}")

    # Sync modular_outfits.json (surgical key upsert for BOTH default Jason AND Kaitlin body_variants!)
    new_prof = copy.deepcopy(hk_profile)
    new_prof["hide_source_materials"] = arm_indices
    key_full = f"{DST_SK_PATH}.{DST_SK_NAME}"
    profiles_data["profiles"][key_full] = new_prof
    fa_key = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny"
    kaitlin_profs = profiles_data.setdefault("body_variants", {}).setdefault("kaitlin", {}).setdefault("profiles", {})
    if fa_key in kaitlin_profs:
        k_new = copy.deepcopy(kaitlin_profs[fa_key])
        k_new["hide_source_materials"] = arm_indices
        kaitlin_profs[key_full] = k_new
    profiles_path.write_text(json.dumps(profiles_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED modular_outfits.json (Jason+Kaitlin): {key_full} hide_source_materials={arm_indices}")
    # Mandatory BareSkinV9 live-arm parity pass (HK416_ModularSights_Editable.blend predates BareSkinV9!)
    if need_fbx:
        import runpy
        runpy.run_path(str(ROOT / "Tools/HK416HeavyHydraulic_20261214/step2b_fix_heavy_hydraulic_v9_arms.py"), run_name="__main__")

    # Sync Config/DefaultGame.ini (+DirectoriesToAlwaysCook)
    ini_path = ROOT / "Config/DefaultGame.ini"
    ini_txt = ini_path.read_text(encoding="utf-8")
    cook_line = f'+DirectoriesToAlwaysCook=(Path="{HH_GAME}")'
    if cook_line not in ini_txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/HK416/SilentHunter_20261214")'
        if anchor in ini_txt:
            ini_txt = ini_txt.replace(anchor, anchor + "\n" + cook_line, 1)
        else:
            ini_txt = ini_txt.replace("[/Script/UnrealEd.ProjectPackagingSettings]",
                                      "[/Script/UnrealEd.ProjectPackagingSettings]\n" + cook_line, 1)
        ini_path.write_text(ini_txt, encoding="utf-8")
        u.log(f"SYNCED DefaultGame.ini: {cook_line}")

    return {
        "asset": key_full,
        "skeleton": hk_skel.get_path_name(),
        "lods": final_lods,
        "arm_indices": arm_indices,
        "slots": slot_summary,
        "rev": REV_TAG,
    }


def import_kinetic_beam(beam_mat):
    if not BEAM_FBX_PATH.exists():
        raise FileNotFoundError(f"Missing beam FBX: {BEAM_FBX_PATH}")

    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        if E.does_asset_exist(DST_BEAM_PATH):
            E.delete_asset(DST_BEAM_PATH)
        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opt.import_mesh = True
        opt.import_materials = False
        opt.import_textures = False
        opt.import_animations = False
        opt.override_full_name = True
        data = opt.static_mesh_import_data
        data.combine_meshes = True
        data.auto_generate_collision = False
        data.generate_lightmap_u_vs = False
        data.vertex_color_import_option = u.VertexColorImportOption.REPLACE

        task = u.AssetImportTask()
        task.filename = str(BEAM_FBX_PATH)
        task.destination_path = HH_GAME
        task.destination_name = DST_BEAM_NAME
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opt
        task.factory = u.FbxFactory()
        A.import_asset_tasks([task])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")

    sm = u.load_asset(DST_BEAM_PATH)
    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {DST_BEAM_PATH}")

    slots = list(sm.static_materials)
    for i, s in enumerate(slots):
        s.material_slot_name = "M_HK416_HeavyHydraulic_Beam"
        s.material_interface = beam_mat
        slots[i] = s
    sm.set_editor_property("static_materials", slots)
    # Non-Nanite (translucent/additive FX mesh!)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass
    persist(sm)
    u.log(f"SAVED_BEAM_SM: {sm.get_path_name()}")
    return sm.get_path_name()


def main():
    tex_dir = f"{HH_GAME}/Textures"
    texs = {
        "BC": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_BC.png", tex_dir, "T_HK416_HeavyHydraulic_BC", "BC"),
        "ORM": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_ORM.png", tex_dir, "T_HK416_HeavyHydraulic_ORM", "ORM"),
        "N": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_N.png", tex_dir, "T_HK416_HeavyHydraulic_N", "N"),
        "Thermal_BC": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_Thermal_BC.png", tex_dir, "T_HK416_HeavyHydraulic_Thermal_BC", "BC"),
        "Thermal_ORM": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_Thermal_ORM.png", tex_dir, "T_HK416_HeavyHydraulic_Thermal_ORM", "ORM"),
        "Thermal_N": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_Thermal_N.png", tex_dir, "T_HK416_HeavyHydraulic_Thermal_N", "N"),
        "Thermal_Mask": import_one_tex(TEX_SRC / "T_HK416_HeavyHydraulic_Thermal_Mask.png", tex_dir, "T_HK416_HeavyHydraulic_Thermal_Mask", "Mask"),
    }

    hh_mats = build_materials(texs)
    sk_receipt = import_skeletal_mesh(hh_mats)
    beam_path = import_kinetic_beam(hh_mats["M_HK416_HeavyHydraulic_Beam"])

    # Probe WPN_root -> WPN_SOCKET_Muzzle direction in UE ref skeleton so C++ WPO recoil axis sign is 100% exact!
    sk = u.load_asset(DST_SK_PATH)
    probe_actor = u.EditorLevelLibrary.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0))
    if probe_actor:
        pmc = probe_actor.skeletal_mesh_component
        pmc.set_skeletal_mesh_asset(sk)
        t_root = pmc.get_socket_transform("WPN_root", u.RelativeTransformSpace.RTS_WORLD)
        t_muz = pmc.get_socket_transform("WPN_SOCKET_Muzzle", u.RelativeTransformSpace.RTS_WORLD)
        fwd_dir = (t_muz.translation - t_root.translation).normal()
        ax_x = t_root.rotation.get_axis_x().normal()
        ax_y = t_root.rotation.get_axis_y().normal()
        ax_z = t_root.rotation.get_axis_z().normal()
        u.log(f"WPN_ROOT_BORE_DOTS: dotX={fwd_dir.dot(ax_x):.4f} dotY={fwd_dir.dot(ax_y):.4f} dotZ={fwd_dir.dot(ax_z):.4f}")
        probe_actor.destroy_actor()

    receipt = {
        "skeletal_mesh": sk_receipt,
        "beam_mesh": beam_path,
        "materials": {k: v.get_path_name() for k, v in hh_mats.items()},
    }
    (PROD / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log("HEAVY_HYDRAULIC_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
