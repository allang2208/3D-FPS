"""
Step 2: UE 5.8 Headless Import, SM6 Material Authoring, 4-Level LODs & Config Sync
        for HK416 Legendary Body System "寂静猎手消音一体化系统" (HK416SilentHunter_20261214)

Creates under /Game/Weapons/HK416/SilentHunter_20261214/:
  - Textures/T_HK416_SilentHunter_{BC,ORM,N,Emissive}  (4K, NeverStream=False, OpenGL->DX N flip)
  - Materials/M_HK416_SilentHunter_Armor               (SM6 CNC gunmetal + forged carbon + BVH AO vertex color)
  - Materials/M_HK416_SilentHunter_Emissive            (SM6 fiery amber-orange recessed glow channels, UsedWithSkeletalMesh=True)
  - Materials/MI_HK416_SH_*                            (Optional stealth dark-charcoal bindings or exact published HK416 R01 dark finish)
  - DA_HK416_SilentHunter_LODSettings                  (4-Level Safe Far-Distance LOD policy: 1.0/0.18/0.08/0.03)
  - SK_HK416_SilentHunter_Manny                        (Sharing /Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny_Skeleton,
                                                        16-bit tangents, full-precision UVs, Non-Nanite, 4 LODs)
  - Syncs Content/ColdSteelData/modular_outfits.json   (exact measured hide_source_materials for arm slots!)
  - Syncs Config/DefaultGame.ini                       (+DirectoriesToAlwaysCook)
"""

import copy
import hashlib
import json
import re
import sys
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\HK416SilentHunter_20261214")
TEX_SRC = PROD / "Textures"
FBX_PATH = PROD / "Exports" / "SK_HK416_SilentHunter_Manny.fbx"
LSTOCK_FBX_PATH = PROD / "Exports" / "SM_HK416_SH_LegendaryTacticalStock.fbx"
SURFACE_MANIFEST = ROOT / r"SourceAssets\WeaponSurface20260930\HK416\current_surface_bindings.json"

SH_GAME = "/Game/Weapons/HK416/SilentHunter_20261214"
HK_SKEL_PATH = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny_Skeleton"
HK_SRC_SK_PATH = "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny"
REF_LSTOCK_PATH = "/Game/Weapons/LegendaryStock20261006/Fitted/SM_TacticalStock_HK416"
DST_SK_NAME = "SK_HK416_SilentHunter_Manny"
DST_SK_PATH = f"{SH_GAME}/{DST_SK_NAME}"
DST_LSTOCK_NAME = "SM_HK416_SH_LegendaryTacticalStock"
DST_LSTOCK_PATH = f"{SH_GAME}/{DST_LSTOCK_NAME}"
REV_TAG = "HK416SilentHunter_20261214_v7_pulse_fx"
LSTOCK_REV_TAG = "HK416SilentHunter_LStock_20261214_v3"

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
    fsha = sha_file(fp) + f"_{kind}_v7_pulsefx"
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "SilentHunterTexSHA") == fsha:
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
    elif kind == "Emissive":
        # V7 Linear 3-Channel Volumetric Pulse VFX Map (R=HaloEnvelope, G=HotCore, B=TileablePlasmaFlow)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_EFFECTS)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        tx.set_editor_property("flip_green_channel", True)  # OpenGL (+Y up) -> DX (-Y down)!
    else:  # ORM (R=AO, G=Roughness, B=Metallic)
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)

    E.set_metadata_tag(tx, "SilentHunterTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_SH_TEX: {pkg} ({kind})")
    return tx


def extract_native_textures_from_mat(mat_path: str):
    """Extract (albedo, normal, roughness, metallic, ao) Texture2D references from a native HK416 material/MI."""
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


def wire_any(src, spin: str, dst, candidates):
    for dpin in candidates:
        if L.connect_material_expressions(src, spin, dst, dpin):
            return dpin
    raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{candidates}")


def build_stealth_part_material(mat_dir: str, name: str, ref_mat_paths: list[str],
                                tint_rgb, desat_frac: float, metallic_val, rough_target: float,
                                rough_blend: float, clear_coat: float, cc_rough: float):
    """Build a dedicated SM6 Substrate/ClearCoat glossy-satin stealth charcoal material reusing native HK416 textures."""
    texs = {}
    for p in ref_mat_paths:
        texs = extract_native_textures_from_mat(p)
        if texs.get("albedo") and texs.get("normal"):
            break
    u.log(f"STEALTH_PART_TEXS {name}: " + ", ".join(f"{k}={v.get_name()}" for k, v in texs.items()))

    m = get_or_create_mat(mat_dir, name)
    m.set_editor_property("used_with_skeletal_mesh", True)
    m.set_editor_property("use_material_attributes", True)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    L.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(m, u.MaterialExpressionMakeMaterialAttributes, 320, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError(f"Failed MP_MATERIAL_ATTRIBUTES on {name}")

    # BaseColor: native texture -> Desaturate -> Multiply stealth charcoal tint (preserves 100% molded shading & details!)
    if texs.get("albedo"):
        s_bc = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, -280)
        s_bc.texture = texs["albedo"]
        s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
        desat = L.create_material_expression(m, u.MaterialExpressionDesaturation, -520, -280)
        c_df = L.create_material_expression(m, u.MaterialExpressionConstant, -700, -140)
        c_df.set_editor_property("r", float(desat_frac))
        wire(s_bc, "RGB", desat, "")
        wire(c_df, "", desat, "Fraction")
        c_tint = L.create_material_expression(m, u.MaterialExpressionConstant3Vector, -520, -80)
        c_tint.set_editor_property("constant", u.LinearColor(*tint_rgb, 1.0))
        mul_bc = L.create_material_expression(m, u.MaterialExpressionMultiply, -260, -220)
        wire(desat, "", mul_bc, "A")
        wire(c_tint, "", mul_bc, "B")
        wire(mul_bc, "", attrs, "BaseColor")
    else:
        c_bc = L.create_material_expression(m, u.MaterialExpressionConstant3Vector, -300, -220)
        c_bc.set_editor_property("constant", u.LinearColor(0.032, 0.034, 0.038, 1.0))
        wire(c_bc, "", attrs, "BaseColor")

    # Metallic
    if metallic_val is None and texs.get("metallic"):
        s_met = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 0)
        s_met.texture = texs["metallic"]
        s_met.sampler_type = sampler_type_for(texs["metallic"])
        wire(s_met, "R", attrs, "Metallic")
    else:
        c_met = L.create_material_expression(m, u.MaterialExpressionConstant, -300, 0)
        c_met.set_editor_property("r", float(metallic_val if metallic_val is not None else 0.12))
        wire(c_met, "", attrs, "Metallic")

    # Roughness: blend native micro-variation toward crisp satin-gloss finish + WeaponWetness hook
    if texs.get("roughness"):
        s_r = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 160)
        s_r.texture = texs["roughness"]
        s_r.sampler_type = sampler_type_for(texs["roughness"])
        c_rt = L.create_material_expression(m, u.MaterialExpressionConstant, -560, 220)
        c_rt.set_editor_property("r", float(rough_target))
        c_rb = L.create_material_expression(m, u.MaterialExpressionConstant, -560, 290)
        c_rb.set_editor_property("r", float(rough_blend))
        lerp_r = L.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -360, 180)
        wire(s_r, "R", lerp_r, "A")
        wire(c_rt, "", lerp_r, "B")
        wire(c_rb, "", lerp_r, "Alpha")
        r_out = lerp_r
    else:
        c_r = L.create_material_expression(m, u.MaterialExpressionConstant, -360, 180)
        c_r.set_editor_property("r", float(rough_target))
        r_out = c_r

    p_wet = L.create_material_expression(m, u.MaterialExpressionScalarParameter, -360, 290)
    p_wet.set_editor_property("parameter_name", "WeaponWetness")
    p_wet.set_editor_property("default_value", 0.0)
    c_wmin = L.create_material_expression(m, u.MaterialExpressionConstant, -360, 360)
    c_wmin.set_editor_property("r", 0.10)
    lerp_w = L.create_material_expression(m, u.MaterialExpressionLinearInterpolate, -160, 200)
    wire(r_out, "", lerp_w, "A")
    wire(c_wmin, "", lerp_w, "B")
    wire(p_wet, "", lerp_w, "Alpha")
    wire(lerp_w, "", attrs, "Roughness")

    c_spec = L.create_material_expression(m, u.MaterialExpressionConstant, -160, 80)
    c_spec.set_editor_property("r", 0.72)
    wire(c_spec, "", attrs, "Specular")

    # ClearCoat glossy topcoat
    c_cc = L.create_material_expression(m, u.MaterialExpressionConstant, -160, 340)
    c_cc.set_editor_property("r", float(clear_coat))
    c_ccr = L.create_material_expression(m, u.MaterialExpressionConstant, -160, 410)
    c_ccr.set_editor_property("r", float(cc_rough))
    wire_any(c_cc, "", attrs, ("ClearCoat", "CustomData0"))
    wire_any(c_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    if texs.get("ao"):
        s_ao = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 360)
        s_ao.texture = texs["ao"]
        s_ao.sampler_type = sampler_type_for(texs["ao"])
        wire(s_ao, "R", attrs, "AmbientOcclusion")

    if texs.get("normal"):
        s_n = L.create_material_expression(m, u.MaterialExpressionTextureSample, -760, 540)
        s_n.texture = texs["normal"]
        s_n.sampler_type = sampler_type_for(texs["normal"])
        wire(s_n, "RGB", attrs, "Normal")

    L.recompile_material(m)
    persist(m)
    u.log(f"BUILT_STEALTH_PART_MAT: {mat_dir}/{name}")
    return m


def build_mimic_cloak_material(mat_dir: str) -> u.Material:
    """Build M_HK416_SilentHunter_Cloak reusing MimicSprite (拟态魔晶) exact translucent jelly-refraction
    optical camouflage shader graph, plus MorphTargets & Clothing usages for full 1P+3P player coverage."""
    m = get_or_create_mat(mat_dir, "M_HK416_SilentHunter_Cloak")
    m.set_editor_property("use_material_attributes", False)
    m.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("disable_depth_test", False)
    m.set_editor_property("translucency_lighting_mode", u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    m.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
    m.set_editor_property("refraction_method", u.RefractionMode.RM_INDEX_OF_REFRACTION)
    for usage in (
        u.MaterialUsage.MATUSAGE_SKELETAL_MESH,
        u.MaterialUsage.MATUSAGE_MORPH_TARGETS,
        u.MaterialUsage.MATUSAGE_CLOTHING,
    ):
        try:
            L.set_material_usage(m, usage)
        except Exception as ex:
            u.log_warning(f"Cloak usage {usage}: {ex}")

    def node(cls, x=0, y=0):
        return L.create_material_expression(m, cls, x, y)

    def out_mp(n, name):
        if not L.connect_material_property(n, "", getattr(u.MaterialProperty, "MP_" + name)):
            raise RuntimeError(f"Cloak failed output {name}")

    def scalar(name, val, x=-700, y=0):
        n = node(u.MaterialExpressionScalarParameter, x, y)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(val))
        return n

    def custom(code, inputs_dict, width=1, x=-240, y=0):
        n = node(u.MaterialExpressionCustom, x, y)
        n.set_editor_property("code", code)
        n.set_editor_property("description", "SilentHunter_MimicCloak")
        n.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{width}"))
        n.set_editor_property("inputs", [make_custom_input(k) for k in inputs_dict])
        for k, v in inputs_dict.items():
            src, spin = v if isinstance(v, tuple) else (v, "")
            wire(src, spin, n, k)
        return n

    amount  = scalar("CloakAmount", 1.0, -780, -240)
    center  = scalar("CenterOpacity", 0.025, -780, -160)
    rim_op  = scalar("RimOpacity", 0.16, -780, -80)
    ior     = scalar("JellyIOR", 1.028, -780, 0)
    shimmer = scalar("ShimmerNormalStrength", 0.030, -780, 80)

    p = node(u.MaterialExpressionLocalPosition, -780, 180)
    p.set_editor_property("included_offsets", u.PositionIncludedOffsets.EXCLUDE_OFFSETS)
    tm = node(u.MaterialExpressionTime, -780, 260)

    crys_n = u.load_asset("/Game/Monsters/MineZombies/BlueCrystalOreSpider/Textures/T_OreSpider_Crystal_N")
    if not crys_n:
        crys_n = u.load_asset(f"{SH_GAME}/Textures/T_HK416_SilentHunter_N")
    nrm_tex = node(u.MaterialExpressionTextureSample, -780, 360)
    nrm_tex.set_editor_property("texture", crys_n)
    nrm_tex.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_NORMAL)

    fresnel = node(u.MaterialExpressionFresnel, -540, -140)
    fresnel.set_editor_property("exponent", 3.0)
    fresnel.set_editor_property("base_reflect_fraction", 0.015)

    nrm_out = custom(
        "float2 ripple=float2(sin(P.z*0.075+P.x*0.045+T*1.7),cos(P.y*0.055-P.z*0.04-T*1.3));\n"
        "return normalize(float3(N.xy*lerp(0.45,0.18,A)+ripple*S*A,lerp(N.z,1.0,A)));",
        {"P": p, "T": tm, "N": (nrm_tex, "RGB"), "A": amount, "S": shimmer},
        width=3, x=-240, y=160,
    )
    bc_out = custom(
        "return lerp(float3(0.025,0.145,0.480),float3(0.085,0.195,0.250),A);",
        {"A": amount}, width=3, x=-240, y=-220,
    )
    rough_out = custom("return lerp(0.19,0.10,A);", {"A": amount}, width=1, x=-240, y=-100)
    met_out   = custom("return 0.04*(1.0-A);", {"A": amount}, width=1, x=-240, y=-20)
    em_out    = custom("return float3(0.04,0.26,0.72)*lerp(0.65,0.06,A)*saturate(0.3+F);", {"A": amount, "F": fresnel}, width=3, x=-240, y=60)
    op_out    = custom("return lerp(1.0,saturate(C+F*R),A);", {"A": amount, "C": center, "R": rim_op, "F": fresnel}, width=1, x=-240, y=260)
    ior_out   = custom("return lerp(1.0,IOR,A);", {"IOR": ior, "A": amount}, width=1, x=-240, y=340)

    spec_node = scalar("JellySpecular", 0.55, -540, 20)
    slab = node(u.MaterialExpressionSubstrateShadingModels, 80, 40)
    slab.set_editor_property("shading_model_override", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    for mp_name, pin_name, expr in (
        ("BASE_COLOR", "BaseColor", bc_out),
        ("METALLIC",   "Metallic",  met_out),
        ("ROUGHNESS",  "Roughness", rough_out),
        ("SPECULAR",   "Specular",  spec_node),
        ("NORMAL",     "Normal",    nrm_out),
        ("OPACITY",    "Opacity",   op_out),
    ):
        out_mp(expr, mp_name)
        wire(expr, "", slab, pin_name)
    out_mp(em_out, "EMISSIVE_COLOR")
    for em_pin in ("Emissive Color", "EmissiveColor"):
        if L.connect_material_expressions(em_out, "", slab, em_pin):
            break
    out_mp(slab, "FRONT_MATERIAL")
    out_mp(ior_out, "REFRACTION")

    L.recompile_material(m)
    persist(m)
    u.log(f"BUILT_SH_CLOAK_MAT: {mat_dir}/M_HK416_SilentHunter_Cloak")
    return m


def build_materials(texs: dict):
    mat_dir = f"{SH_GAME}/Materials"

    # 1) M_HK416_SilentHunter_Armor (V5 Dual-Lobe Glossy ClearCoat SM6: Lacquered Forged Carbon + Glossy Titanium-Gunmetal!)
    m_arm = get_or_create_mat(mat_dir, "M_HK416_SilentHunter_Armor")
    m_arm.set_editor_property("used_with_skeletal_mesh", True)
    m_arm.set_editor_property("use_material_attributes", True)
    m_arm.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    L.set_material_usage(m_arm, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(m_arm, u.MaterialExpressionMakeMaterialAttributes, 340, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_HK416_SilentHunter_Armor")

    s_bc = L.create_material_expression(m_arm, u.MaterialExpressionTextureSample, -840, -340)
    s_bc.texture = texs["BC"]
    s_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    s_orm = L.create_material_expression(m_arm, u.MaterialExpressionTextureSample, -840, 40)
    s_orm.texture = texs["ORM"]
    s_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    s_n = L.create_material_expression(m_arm, u.MaterialExpressionTextureSample, -840, 420)
    s_n.texture = texs["N"]
    s_n.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    vcol = L.create_material_expression(m_arm, u.MaterialExpressionVertexColor, -840, -100)
    c_one = L.create_material_expression(m_arm, u.MaterialExpressionConstant, -640, -180)
    c_one.set_editor_property("r", 1.0)

    # Gentle 12% crevice tint on BaseColor (ZERO pitch-black metallic crush!); full AO drives AmbientOcclusion!
    p_bc_ao = L.create_material_expression(m_arm, u.MaterialExpressionScalarParameter, -640, -110)
    p_bc_ao.set_editor_property("parameter_name", "BaseColorCavityStrength")
    p_bc_ao.set_editor_property("default_value", 0.12)
    lerp_bc_ao = L.create_material_expression(m_arm, u.MaterialExpressionLinearInterpolate, -460, -160)
    wire(c_one, "", lerp_bc_ao, "A")
    wire(vcol, "R", lerp_bc_ao, "B")
    wire(p_bc_ao, "", lerp_bc_ao, "Alpha")

    mul_bc = L.create_material_expression(m_arm, u.MaterialExpressionMultiply, -280, -280)
    wire(s_bc, "RGB", mul_bc, "A")
    wire(lerp_bc_ao, "", mul_bc, "B")

    # Subtle cool-titanium Fresnel grazing rim highlight so CNC diamond facets gleam crisply from every angle!
    fres = L.create_material_expression(m_arm, u.MaterialExpressionFresnel, -640, -340)
    fres.set_editor_property("exponent", 3.4)
    fres.set_editor_property("base_reflect_fraction", 0.025)
    c_rim = L.create_material_expression(m_arm, u.MaterialExpressionConstant3Vector, -640, -440)
    c_rim.set_editor_property("constant", u.LinearColor(0.042, 0.046, 0.055, 1.0))
    mul_f1 = L.create_material_expression(m_arm, u.MaterialExpressionMultiply, -440, -380)
    wire(fres, "", mul_f1, "A")
    wire(c_rim, "", mul_f1, "B")
    mul_f2 = L.create_material_expression(m_arm, u.MaterialExpressionMultiply, -280, -380)
    wire(mul_f1, "", mul_f2, "A")
    wire(s_orm, "R", mul_f2, "B")
    add_bc = L.create_material_expression(m_arm, u.MaterialExpressionAdd, -120, -300)
    wire(mul_bc, "", add_bc, "A")
    wire(mul_f2, "", add_bc, "B")

    # Glossy Roughness + WeaponWetness hook
    p_wet = L.create_material_expression(m_arm, u.MaterialExpressionScalarParameter, -600, 140)
    p_wet.set_editor_property("parameter_name", "WeaponWetness")
    p_wet.set_editor_property("default_value", 0.0)
    c_wmin = L.create_material_expression(m_arm, u.MaterialExpressionConstant, -600, 210)
    c_wmin.set_editor_property("r", 0.06)
    lerp_rgh = L.create_material_expression(m_arm, u.MaterialExpressionLinearInterpolate, -280, 120)
    wire(s_orm, "G", lerp_rgh, "A")
    wire(c_wmin, "", lerp_rgh, "B")
    wire(p_wet, "", lerp_rgh, "Alpha")

    # Full PBR Ambient Occlusion (Texture AO * VertexColor AO)
    p_ao = L.create_material_expression(m_arm, u.MaterialExpressionScalarParameter, -640, -30)
    p_ao.set_editor_property("parameter_name", "VertexAOStrength")
    p_ao.set_editor_property("default_value", 0.65)
    lerp_ao = L.create_material_expression(m_arm, u.MaterialExpressionLinearInterpolate, -460, -40)
    wire(c_one, "", lerp_ao, "A")
    wire(vcol, "R", lerp_ao, "B")
    wire(p_ao, "", lerp_ao, "Alpha")
    mul_ao = L.create_material_expression(m_arm, u.MaterialExpressionMultiply, -240, 260)
    wire(s_orm, "R", mul_ao, "A")
    wire(lerp_ao, "", mul_ao, "B")

    # Dual-Lobe Glossy ClearCoat mask: 0.92 glossy lacquer on exterior armor/carbon (ORM.R >= 0.80),
    # cleanly masked to 0.0 inside dark matte bore/recess shadow (ORM.R == 0.38)!
    c_sub = L.create_material_expression(m_arm, u.MaterialExpressionConstant, -600, 320)
    c_sub.set_editor_property("r", 0.52)
    sub_cc = L.create_material_expression(m_arm, u.MaterialExpressionSubtract, -440, 300)
    wire(s_orm, "R", sub_cc, "A")
    wire(c_sub, "", sub_cc, "B")
    c_mul_cc = L.create_material_expression(m_arm, u.MaterialExpressionConstant, -440, 380)
    c_mul_cc.set_editor_property("r", 3.5)
    mul_cc = L.create_material_expression(m_arm, u.MaterialExpressionMultiply, -280, 340)
    wire(sub_cc, "", mul_cc, "A")
    wire(c_mul_cc, "", mul_cc, "B")
    clamp_cc = L.create_material_expression(m_arm, u.MaterialExpressionClamp, -120, 340)
    clamp_cc.set_editor_property("min_default", 0.0)
    clamp_cc.set_editor_property("max_default", 0.88)
    wire(mul_cc, "", clamp_cc, "")

    p_ccr = L.create_material_expression(m_arm, u.MaterialExpressionScalarParameter, -160, 440)
    p_ccr.set_editor_property("parameter_name", "ClearCoatRoughness")
    p_ccr.set_editor_property("default_value", 0.072)

    c_spec = L.create_material_expression(m_arm, u.MaterialExpressionConstant, -160, 20)
    c_spec.set_editor_property("r", 0.72)

    wire(add_bc, "", attrs, "BaseColor")
    wire(s_orm, "B", attrs, "Metallic")
    wire(c_spec, "", attrs, "Specular")
    wire(lerp_rgh, "", attrs, "Roughness")
    wire(mul_ao, "", attrs, "AmbientOcclusion")
    wire(s_n, "RGB", attrs, "Normal")
    wire_any(clamp_cc, "", attrs, ("ClearCoat", "CustomData0"))
    wire_any(p_ccr, "", attrs, ("ClearCoatRoughness", "CustomData1"))

    L.recompile_material(m_arm)
    persist(m_arm)

    # 2) M_HK416_SilentHunter_Emissive (V7 Weightless Additive Unlit Volumetric Orange Pulse Light-Band VFX!)
    #    - Zero solid surface / zero shadow / zero hard quad border (fades to exact 0.000 at all 4 UV edges)
    #    - Pure GPU 2.8s Stealth Breathing Base + 2.6s Rifle-Wide Rear->Suppressor Comet Pulse Sweep
    #    - Firing Instantaneous High-Velocity Shockwave Pulse (ShotWavePos + ShotSurge, 1P & 3P remote peers!)
    #    - 1P ADS Anti-Glare Dimming (AdsDim 1.0 -> 0.44) + EyeAdaptationInverse day/night consistency
    m_em = get_or_create_mat(mat_dir, "M_HK416_SilentHunter_Emissive")
    m_em.set_editor_property("use_material_attributes", False)
    m_em.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m_em.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_em.set_editor_property("two_sided", True)
    m_em.set_editor_property("used_with_skeletal_mesh", True)
    L.set_material_usage(m_em, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    uv0 = L.create_material_expression(m_em, u.MaterialExpressionTextureCoordinate, -1180, -280)
    uv0.set_editor_property("coordinate_index", 0)
    t_node = L.create_material_expression(m_em, u.MaterialExpressionTime, -1180, -140)
    p_dt = L.create_material_expression(m_em, u.MaterialExpressionScalarParameter, -1180, -60)
    p_dt.set_editor_property("parameter_name", "DebugTimeOffset")
    p_dt.set_editor_property("default_value", 0.0)
    add_t = L.create_material_expression(m_em, u.MaterialExpressionAdd, -980, -100)
    wire(t_node, "", add_t, "A")
    wire(p_dt, "", add_t, "B")

    # Static UV0 sample: R = wide soft volumetric halo mask, G = tight incandescent plasma core filament
    s_fx = L.create_material_expression(m_em, u.MaterialExpressionTextureSample, -720, -320)
    s_fx.texture = texs["Emissive"]
    s_fx.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    wire(uv0, "", s_fx, "UVs")

    # Panned UV sample: B = seamless tileable flowing micro-plasma energy streaks
    m_u = L.create_material_expression(m_em, u.MaterialExpressionComponentMask, -980, -280)
    m_u.set_editor_property("r", True); m_u.set_editor_property("g", False)
    m_u.set_editor_property("b", False); m_u.set_editor_property("a", False)
    wire(uv0, "", m_u, "")
    m_v = L.create_material_expression(m_em, u.MaterialExpressionComponentMask, -980, -200)
    m_v.set_editor_property("r", False); m_v.set_editor_property("g", True)
    m_v.set_editor_property("b", False); m_v.set_editor_property("a", False)
    wire(uv0, "", m_v, "")

    c_usc = L.create_material_expression(m_em, u.MaterialExpressionConstant, -980, -350)
    c_usc.set_editor_property("r", 1.8)
    mul_u = L.create_material_expression(m_em, u.MaterialExpressionMultiply, -820, -300)
    wire(m_u, "", mul_u, "A")
    wire(c_usc, "", mul_u, "B")

    c_fspd = L.create_material_expression(m_em, u.MaterialExpressionConstant, -980, -20)
    c_fspd.set_editor_property("r", -0.68)
    mul_ft = L.create_material_expression(m_em, u.MaterialExpressionMultiply, -820, -80)
    wire(add_t, "", mul_ft, "A")
    wire(c_fspd, "", mul_ft, "B")

    add_pu = L.create_material_expression(m_em, u.MaterialExpressionAdd, -680, -200)
    wire(mul_u, "", add_pu, "A")
    wire(mul_ft, "", add_pu, "B")

    app_uv = L.create_material_expression(m_em, u.MaterialExpressionAppendVector, -540, -180)
    wire(add_pu, "", app_uv, "A")
    wire(m_v, "", app_uv, "B")

    s_flow = L.create_material_expression(m_em, u.MaterialExpressionTextureSample, -420, -180)
    s_flow.texture = texs["Emissive"]
    s_flow.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    wire(app_uv, "", s_flow, "UVs")

    vcol_e = L.create_material_expression(m_em, u.MaterialExpressionVertexColor, -720, 40)

    p_swp = L.create_material_expression(m_em, u.MaterialExpressionScalarParameter, -720, 140)
    p_swp.set_editor_property("parameter_name", "ShotWavePos")
    p_swp.set_editor_property("default_value", -1.0)

    p_ssg = L.create_material_expression(m_em, u.MaterialExpressionScalarParameter, -720, 220)
    p_ssg.set_editor_property("parameter_name", "ShotSurge")
    p_ssg.set_editor_property("default_value", 0.0)

    p_ads = L.create_material_expression(m_em, u.MaterialExpressionScalarParameter, -720, 300)
    p_ads.set_editor_property("parameter_name", "AdsDim")
    p_ads.set_editor_property("default_value", 1.0)

    # HunterGlowState: 1.0 = neutral default (Gunsmith/Icons), 1.65 = Ready (strengthened!),
    # 0.24 = Cooldown ("狩猎中止" dimmed!), 0.0 = Stealth ("猎手" cloaked off).
    p_hgs = L.create_material_expression(m_em, u.MaterialExpressionScalarParameter, -720, 460)
    p_hgs.set_editor_property("parameter_name", "HunterGlowState")
    p_hgs.set_editor_property("default_value", 1.0)

    n_eye = L.create_material_expression(m_em, u.MaterialExpressionEyeAdaptationInverse, -920, 380)
    n_ec = L.create_material_expression(m_em, u.MaterialExpressionClamp, -720, 380)
    n_ec.set_editor_property("min_default", 0.48)
    n_ec.set_editor_property("max_default", 1.85)
    wire(n_eye, "", n_ec, "")

    hlsl_pulse = """
    float t = TimeVal;
    float yNorm = saturate(VCol.r);
    float layerW = saturate(VCol.g);
    float haloMask = saturate(TexStatic.r);
    float coreMask = saturate(TexStatic.g);
    float hState = max(HunterGlowState, 0.0);
    float readyBoost = saturate((hState - 1.0) / 0.65);
    float cdDim = saturate((1.0 - hState) / 0.76);

    // 1) Stealth organic breathing base (2.8s cycle; dormant ember in cooldown, energized when ready)
    float breath = lerp(0.36, 0.68, 0.5 + 0.5 * sin(t * 2.244 - yNorm * 2.20));
    breath *= lerp(1.0, 0.45, cdDim) * (1.0 + readyBoost * 0.45);

    // 2) Primary rifle-wide travelling comet pulse wave (2.60s cycle, magwell/receiver -> suppressor)
    //    +0.28 offset places crest at hero mid-receiver/collar at t=0 for crisp static icons!
    //    Cooldown ("狩猎中止") suppresses the comet wave; Ready ("猎手就绪") surges it brightly.
    float rawA = frac(t * 0.385 + 0.28 - yNorm * 0.52);
    float leadA = saturate(rawA / 0.06);
    float tailA = pow(saturate(1.0 - rawA / 0.38), 2.4);
    float ambPulse = leadA * tailA * (1.52 + readyBoost * 0.88) * lerp(1.0, 0.14, cdDim);

    // 3) Instantaneous firing shockwave pulse (driven by UHK416SilentHunterPulseComponent)
    float dShot = ShotWavePos - yNorm;
    float leadS = saturate(dShot / 0.08);
    float tailS = pow(saturate(1.0 - dShot / 0.42), 2.0);
    float surge = max(ShotSurge, 0.0);
    float shotWave = leadS * tailS * 1.48 * surge;
    float shotFlash = surge * 0.36;

    // 4) Flowing micro-plasma energy shimmer along each ribbon
    float flowTex = lerp(0.76, 1.24, saturate(TexFlow.b));
    float flowRipple = 0.92 + 0.08 * sin(UV0.x * 18.85 - t * 9.5 + yNorm * 12.0);
    float flowMod = flowTex * flowRipple;

    // 5) Dual-temperature molten amber-orange volumetric halo + incandescent hot-gold plasma core
    //    Perceptual ACES-aware HunterGlowState curve (neutral 1.0 stays bit-exact):
    //      - Cooldown ("狩猎中止", 0.24): dim dormant dark-rust ember (no bloom, wave muted)
    //      - Neutral (Gunsmith/Icon, 1.00): calibrated V7 baseline
    //      - Ready ("猎手就绪", 1.65): blazing wide fiery-orange halo + energized golden plasma core
    float glowGain = (hState < 1.0)
        ? pow(hState, 1.95)
        : (1.0 + readyBoost * 1.35);
    float totalWave = ambPulse * 1.85 + shotWave * 2.95 + shotFlash;
    float totalEnergy = (breath + totalWave) * flowMod * layerW * glowGain;

    float3 haloTint = lerp(float3(1.0, 0.115, 0.003), float3(1.0, 0.165, 0.004), readyBoost);
    haloTint = lerp(haloTint, float3(0.58, 0.042, 0.002), cdDim * 0.85);
    float3 coreTint = lerp(float3(1.0, 0.440, 0.065), float3(1.0, 0.560, 0.110), readyBoost);
    coreTint = lerp(coreTint, float3(0.68, 0.135, 0.008), cdDim * 0.88);

    float3 haloCol = haloTint * haloMask * totalEnergy * (4.8 * (1.0 + readyBoost * 1.25));
    float3 coreCol = coreTint * coreMask * totalEnergy * (1.0 + saturate(totalWave * 0.65) * 1.25) * (11.2 * (1.0 + readyBoost * 0.38));

    float visGate = saturate(hState * 4.0) * saturate(AdsDim);
    OpacityOut = saturate(haloMask * layerW * visGate);
    return (haloCol + coreCol) * saturate(AdsDim) * EyeInv;
    """

    cust = L.create_material_expression(m_em, u.MaterialExpressionCustom, -140, 40)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("code", hlsl_pulse)
    cust.set_editor_property("inputs", [
        make_custom_input("UV0"),
        make_custom_input("VCol"),
        make_custom_input("TexStatic"),
        make_custom_input("TexFlow"),
        make_custom_input("TimeVal"),
        make_custom_input("ShotWavePos"),
        make_custom_input("ShotSurge"),
        make_custom_input("AdsDim"),
        make_custom_input("EyeInv"),
        make_custom_input("HunterGlowState"),
    ])
    cust.set_editor_property("additional_outputs", [
        make_custom_output("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])

    wire(uv0, "", cust, "UV0")
    wire(vcol_e, "", cust, "VCol")
    wire(s_fx, "RGB", cust, "TexStatic")
    wire(s_flow, "RGB", cust, "TexFlow")
    wire(add_t, "", cust, "TimeVal")
    wire(p_swp, "", cust, "ShotWavePos")
    wire(p_ssg, "", cust, "ShotSurge")
    wire(p_ads, "", cust, "AdsDim")
    wire(n_ec, "", cust, "EyeInv")
    wire(p_hgs, "", cust, "HunterGlowState")

    L.connect_material_property(cust, "return", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.connect_material_property(cust, "OpacityOut", u.MaterialProperty.MP_OPACITY)

    L.recompile_material(m_em)
    persist(m_em)

    # 2b) M_HK416_SilentHunter_Cloak — Exact MimicSprite (拟态魔晶) translucent jelly-refraction optical cloak
    #     compiled with SkeletalMesh + MorphTargets + Clothing usages so 1P arms/gun, 3P body, MetaHuman face,
    #     Chaos Cloth robes, and StaticMesh attachments all cloak seamlessly with zero WorldGrid fallback!
    m_clk = build_mimic_cloak_material(mat_dir)

    # 3) Dedicated Unified Stealth DLC Glossy-Satin Materials ONLY for Silent Hunter!
    #    Reuses exact native HK416 Normal/Albedo/Rough/AO textures (100% stippling/ribs/flutes/stamps preserved!)
    bindings = json.loads(SURFACE_MANIFEST.read_text(encoding="utf-8"))["meshes"][
        "/Game/Weapons/HK416/Reworked20260930/SK_HK416_Manny.SK_HK416_Manny"
    ]
    for old_mi in ("MI_HK416_SilentHunter_Stock", "MI_HK416_SilentHunter_RearGrip", "MI_HK416_SilentHunter_Magazine"):
        if E.does_asset_exist(f"{mat_dir}/{old_mi}"):
            E.delete_asset(f"{mat_dir}/{old_mi}")

    m_stock = build_stealth_part_material(
        mat_dir, "M_HK416_SilentHunter_Stock",
        [bindings["M_HK416_FactoryStock"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Stock"],
        tint_rgb=(0.24, 0.25, 0.28), desat_frac=0.95, metallic_val=0.16,
        rough_target=0.34, rough_blend=0.55, clear_coat=0.45, cc_rough=0.14,
    )
    m_grip = build_stealth_part_material(
        mat_dir, "M_HK416_SilentHunter_RearGrip",
        [bindings["M_HK416_FactoryRearGrip"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Stock"],
        tint_rgb=(0.22, 0.23, 0.26), desat_frac=0.95, metallic_val=0.12,
        rough_target=0.38, rough_blend=0.50, clear_coat=0.34, cc_rough=0.18,
    )
    m_mag = build_stealth_part_material(
        mat_dir, "M_HK416_SilentHunter_Magazine",
        [bindings["M_HK416_Mag_Silencer_Magazine"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Mag_Silencer_Magazine"],
        tint_rgb=(0.28, 0.30, 0.34), desat_frac=0.94, metallic_val=0.50,
        rough_target=0.28, rough_blend=0.60, clear_coat=0.68, cc_rough=0.09,
    )
    # Match top Picatinny rail (M_HK416_Upper_body) to DLC glossy stealth titanium-gunmetal (zero greenish-grey mismatch!)
    m_upper_rail = build_stealth_part_material(
        mat_dir, "M_HK416_SilentHunter_UpperRail",
        [bindings["M_HK416_Upper_body"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Upper_body"],
        tint_rgb=(0.30, 0.32, 0.36), desat_frac=0.92, metallic_val=0.50,
        rough_target=0.28, rough_blend=0.55, clear_coat=0.72, cc_rough=0.09,
    )
    # Match lower trigger housing (M_HK416_Lower_body) to sleek DLC glossy black while keeping desat=0.0 so red/white HK selector icons stay vivid!
    m_lower_rec = build_stealth_part_material(
        mat_dir, "M_HK416_SilentHunter_LowerReceiver",
        [bindings["M_HK416_Lower_body"], "/Game/Weapons/HK416/Reworked20260930/Materials/M_HK416_Lower_body"],
        tint_rgb=(0.55, 0.57, 0.62), desat_frac=0.0, metallic_val=0.50,
        rough_target=0.30, rough_blend=0.52, clear_coat=0.72, cc_rough=0.09,
    )

    u.log("BUILT_SH_MATERIALS_V6_DLC_OPTICAL: Armor(DLC+ClearCoat) + Emissive(Fresnel) + Unified Stealth Stock/Grip/Mag/Rail/Lower")
    return {
        "M_HK416_SilentHunter_Armor": m_arm,
        "M_HK416_SilentHunter_Emissive": m_em,
        "M_HK416_SilentHunter_Cloak": m_clk,
        "M_HK416_FactoryStock": m_stock,
        "M_HK416_FactoryRearGrip": m_grip,
        "M_HK416_Mag_Silencer_Magazine": m_mag,
        "M_HK416_Upper_body": m_upper_rail,
        "M_HK416_Lower_body": m_lower_rec,
    }


def ensure_lod_settings() -> u.SkeletalMeshLODSettings:
    policy_path = f"{SH_GAME}/DA_HK416_SilentHunter_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_HK416_SilentHunter_LODSettings", SH_GAME, u.SkeletalMeshLODSettings, factory)
    levels = []
    # Safe far-distance LODs: LOD0 100% stays active for 1P/Gunsmith/close-mid 3P, far 3P drops cleanly 50%/22%/10%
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


def import_skeletal_mesh(sh_mats: dict):
    hk_skel = u.load_asset(HK_SKEL_PATH)
    if not hk_skel:
        raise RuntimeError(f"Missing HK416 skeleton: {HK_SKEL_PATH}")

    # Load published dark stealth HK416 surface bindings & Manny bare arms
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
        or E.get_metadata_tag(existing_sk, "SilentHunterFBXSHA") != fbx_sha
        or E.get_metadata_tag(existing_sk, "SilentHunterRev") != REV_TAG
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
            task.destination_path = SH_GAME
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
        u.log("FBX_SHA_MATCH: reusing existing 4-LOD SK_HK416_SilentHunter_Manny and refreshing material bindings!")
        sk = existing_sk
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing {DST_SK_PATH}")
    if sk.skeleton != hk_skel:
        raise RuntimeError(f"Skeleton mismatch! Got {sk.skeleton}, expected {hk_skel}")

    # Assign exact materials per slot name (and record arm slot indices for modular_outfits.json!)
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
        elif canon in sh_mats:
            slot.material_interface = sh_mats[canon]
        elif canon in bindings:
            mat_asset = u.load_asset(bindings[canon])
            if not mat_asset:
                raise RuntimeError(f"Missing published HK416 material {bindings[canon]}")
            slot.material_interface = mat_asset
        else:
            raise RuntimeError(f"Unmapped material slot on SK_HK416_SilentHunter_Manny: {raw_name} ({canon})")
        slots[i] = slot
        slot_summary.append((i, canon, slot.material_interface.get_path_name()))

    sk.set_editor_property("materials", slots)
    sk.set_editor_property("physics_asset", None)

    if need_fbx:
        # Configure LOD0 high-precision tangents & UVs + generate 4 safe far-distance LODs!
        b0 = S.get_lod_build_settings(sk, 0)
        b0.set_editor_property("use_full_precision_u_vs", True)
        b0.set_editor_property("use_high_precision_tangent_basis", True)
        b0.set_editor_property("recompute_normals", False)
        b0.set_editor_property("recompute_tangents", True)
        S.set_lod_build_settings(sk, 0, b0)

        lod_policy = ensure_lod_settings()
        sk.set_editor_property("lod_settings", lod_policy)
        if not S.regenerate_lod(sk, 4, True, False):
            raise RuntimeError("regenerate_lod(4) failed on SK_HK416_SilentHunter_Manny")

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

    E.set_metadata_tag(sk, "SilentHunterRev", REV_TAG)
    E.set_metadata_tag(sk, "SilentHunterFBXSHA", sha_file(FBX_PATH))
    persist(sk)

    # Verify readback of slots & LOD count
    final_lods = int(S.get_lod_count(sk))
    u.log(f"SAVED_SK_SILENT_HUNTER: lods={final_lods} arm_indices={arm_indices} slots={len(slot_summary)}")
    for row in slot_summary:
        u.log(f"  SLOT[{row[0]}]: {row[1]} -> {row[2]}")

    # Sync modular_outfits.json (surgical key upsert preserving all parallel profiles!)
    new_prof = copy.deepcopy(hk_profile)
    new_prof["hide_source_materials"] = arm_indices
    key_full = f"{DST_SK_PATH}.{DST_SK_NAME}"
    profiles_data["profiles"][key_full] = new_prof
    profiles_path.write_text(json.dumps(profiles_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED modular_outfits.json: {key_full} hide_source_materials={arm_indices}")

    # Sync Config/DefaultGame.ini (+DirectoriesToAlwaysCook)
    ini_path = ROOT / "Config/DefaultGame.ini"
    ini_txt = ini_path.read_text(encoding="utf-8")
    cook_line = f'+DirectoriesToAlwaysCook=(Path="{SH_GAME}")'
    if cook_line not in ini_txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/HK416/Reworked20260930")'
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


def import_sh_legendary_stock():
    """Import bespoke seamless Silent Hunter Legendary Tactical Stock (SM_HK416_SH_LegendaryTacticalStock)
    inheriting exact live material bindings from SM_TacticalStock_HK416 + 4 safe LODs (Non-Nanite)."""
    if not LSTOCK_FBX_PATH.exists():
        raise FileNotFoundError(f"Missing SH Legendary Stock FBX: {LSTOCK_FBX_PATH}")

    ref_sm = u.load_asset(REF_LSTOCK_PATH)
    if not isinstance(ref_sm, u.StaticMesh):
        raise RuntimeError(f"Missing reference Legendary Tactical Stock: {REF_LSTOCK_PATH}")
    ref_mats = {}
    for smat in ref_sm.static_materials:
        key = re.sub(r"[._]\d{3}$", "", str(smat.material_slot_name))
        if smat.material_interface:
            ref_mats[key] = smat.material_interface

    fbx_sha = sha_file(LSTOCK_FBX_PATH)
    existing = u.load_asset(DST_LSTOCK_PATH) if E.does_asset_exist(DST_LSTOCK_PATH) else None
    need_fbx = (
        existing is None
        or E.get_metadata_tag(existing, "SHLStockFBXSHA") != fbx_sha
        or E.get_metadata_tag(existing, "SHLStockRev") != LSTOCK_REV_TAG
        or int(ST.get_lod_count(existing)) != 4
    )
    if need_fbx:
        flag = "Interchange.FeatureFlags.Import.FBX"
        prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
        u.SystemLibrary.execute_console_command(None, f"{flag} 0")
        try:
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
            data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

            task = u.AssetImportTask()
            task.filename = str(LSTOCK_FBX_PATH)
            task.destination_path = SH_GAME
            task.destination_name = DST_LSTOCK_NAME
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opt
            task.factory = u.FbxFactory()
            A.import_asset_tasks([task])
        finally:
            u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")
        sm = u.load_asset(DST_LSTOCK_PATH)
    else:
        u.log("LSTOCK_FBX_SHA_MATCH: reusing existing 4-LOD SM_HK416_SH_LegendaryTacticalStock")
        sm = existing

    if not isinstance(sm, u.StaticMesh):
        raise RuntimeError(f"Failed importing {DST_LSTOCK_PATH}")

    slots = list(sm.static_materials)
    slot_summary = []
    for i, s in enumerate(slots):
        raw_name = str(s.material_slot_name)
        canon = re.sub(r"[._]\d{3}$", "", raw_name)
        if canon not in ref_mats:
            raise RuntimeError(f"Unmapped material slot on SM_HK416_SH_LegendaryTacticalStock: {raw_name} ({canon})")
        s.material_slot_name = canon
        s.material_interface = ref_mats[canon]
        slots[i] = s
        slot_summary.append((i, canon, ref_mats[canon].get_path_name()))
    sm.set_editor_property("static_materials", slots)

    if need_fbx:
        red = u.StaticMeshReductionOptions()
        red.auto_compute_lod_screen_size = False
        red.reduction_settings = [
            u.StaticMeshReductionSettings(percent_triangles=f, screen_size=sc)
            for f, sc in ((1.00, 1.00), (0.35, 0.30), (0.12, 0.12), (0.04, 0.04))
        ]
        ST.set_lods(sm, red)
        for li in range(int(ST.get_lod_count(sm))):
            bs = ST.get_lod_build_settings(sm, li)
            bs.set_editor_property("use_full_precision_u_vs", True)
            bs.set_editor_property("use_high_precision_tangent_basis", True)
            bs.set_editor_property("recompute_normals", False)
            bs.set_editor_property("recompute_tangents", True)
            ST.set_lod_build_settings(sm, li, bs)
        try:
            ns = sm.get_editor_property("nanite_settings")
            ns.set_editor_property("enabled", False)
            sm.set_editor_property("nanite_settings", ns)
        except Exception as ex:
            u.log_warning(f"LStock nanite_settings note: {ex}")

    E.set_metadata_tag(sm, "SHLStockRev", LSTOCK_REV_TAG)
    E.set_metadata_tag(sm, "SHLStockFBXSHA", fbx_sha)
    persist(sm)

    lods = int(ST.get_lod_count(sm))
    u.log(f"SAVED_SH_LSTOCK: {DST_LSTOCK_PATH} lods={lods} slots={len(slot_summary)}")
    for row in slot_summary:
        u.log(f"  LSTOCK_SLOT[{row[0]}]: {row[1]} -> {row[2]}")
    return {
        "asset": f"{DST_LSTOCK_PATH}.{DST_LSTOCK_NAME}",
        "lods": lods,
        "slots": slot_summary,
        "rev": LSTOCK_REV_TAG,
    }


def main():
    if "--lstock-only" in sys.argv:
        lstock_info = import_sh_legendary_stock()
        receipt_path = PROD / "ue_import_receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.exists() else {}
        receipt["sh_legendary_stock"] = lstock_info
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log("SILENT_HUNTER_LSTOCK_IMPORT_COMPLETE")
        return

    if "--hunter-materials-only" in sys.argv:
        tex_dest = f"{SH_GAME}/Textures"
        texs = {
            "BC":       u.load_asset(f"{tex_dest}/T_HK416_SilentHunter_BC"),
            "ORM":      u.load_asset(f"{tex_dest}/T_HK416_SilentHunter_ORM"),
            "N":        u.load_asset(f"{tex_dest}/T_HK416_SilentHunter_N"),
            "Emissive": u.load_asset(f"{tex_dest}/T_HK416_SilentHunter_Emissive"),
        }
        sh_mats = build_materials(texs)
        receipt_path = PROD / "ue_import_receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.exists() else {}
        receipt["materials"] = {k: v.get_path_name() for k, v in sh_mats.items()}
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log("SILENT_HUNTER_MATERIALS_COMPLETE")
        return

    tex_dest = f"{SH_GAME}/Textures"
    texs = {
        "BC":       import_one_tex(TEX_SRC / "T_HK416_SilentHunter_BC.png",       tex_dest, "T_HK416_SilentHunter_BC",       "BC"),
        "ORM":      import_one_tex(TEX_SRC / "T_HK416_SilentHunter_ORM.png",      tex_dest, "T_HK416_SilentHunter_ORM",      "ORM"),
        "N":        import_one_tex(TEX_SRC / "T_HK416_SilentHunter_N.png",        tex_dest, "T_HK416_SilentHunter_N",        "N"),
        "Emissive": import_one_tex(TEX_SRC / "T_HK416_SilentHunter_Emissive.png", tex_dest, "T_HK416_SilentHunter_Emissive", "Emissive"),
    }
    sh_mats = build_materials(texs)
    sk_info = import_skeletal_mesh(sh_mats)
    lstock_info = import_sh_legendary_stock()

    receipt = {
        "textures": {k: v.get_path_name() for k, v in texs.items()},
        "materials": {k: v.get_path_name() for k, v in sh_mats.items()},
        "skeletal_mesh": sk_info,
        "sh_legendary_stock": lstock_info,
    }
    (PROD / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("SILENT_HUNTER_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
