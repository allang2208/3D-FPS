"""Step 5: UE 5.8 Headless Import, SM6 Material Authoring, Live 108-Bone RefSkeleton Parity,
4-Level Safe Non-Nanite LODs, 5 Modular Rotating Gyro Ring StaticMeshes, UI Icon Texture2Ds,
and Config Sync for M16A2 Legendary Body "星陨仪轨 · 精密星图枪身系统" (M16AstralOrrery_20261215).

Creates under /Game/Weapons/M16A2/AstralOrrery_20261215/:
  - Textures/T_M16Astral_{Chassis,Barrel}_{BC,ORM,N}      (4K streaming, NeverStream=False)
  - Materials/M_M16Astral_SteelMaster                     (SM6 PBR ClearCoat/BareSteel + BVH AO + WeaponWetness)
  - Materials/MI_M16Astral_{Chassis,Barrel}               (4K PBR instances; Barrel Coat=0.0 bare cold-milled steel!)
  - Materials/M_M16Astral_StarCore                        (SM6 animated swirling star-sapphire plasma singularity orb)
  - Materials/M_M16Astral_Waveguide                       (SM6 volumetric Fresnel sapphire waveguide + Overdrive)
  - Materials/M_M16Astral_SpinTrail                       (SM6 additive two-sided holographic cyan energy arc trails)
  - Materials/M_M16Astral_Ring{Gold,Platinum}             (SM6 crisp brushed metal PBR for modular rotating rings)
  - Rings/SM_M16Astral_{Ring1_InnerGold,Ring2_MidPlatinum,Ring3_OuterHalo,SpinTrail_Inner,SpinTrail_Mid}
  - DA_M16_AstralOrrery_LODSettings                       (4 safe Non-Nanite LODs: 1.0/0.18/0.08/0.03)
  - SK_M16_AstralOrrery_Manny                             (Bit-exact live SK_M16_Manny 108-bone RefSkeleton,
                                                           BareSkinV9 arms, compensator-free V4 crown, 4 LODs)
Imports UI Texture2Ds:
  - /Game/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_astral_orrery_system
  - /Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_astral_orrery_system
  - /Game/ColdSteelData/Icons/ue_m16a2_m16a2_astral_orrery_system
Syncs:
  - Content/ColdSteelData/modular_outfits.json            (Jason + Kaitlin hide_source_materials=[7, 8])
  - Config/DefaultGame.ini                                (+DirectoriesToAlwaysCook)
"""
import copy
import hashlib
import json
import re
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
TEX_SRC = PROD / "Textures"
FBX_PATH = PROD / "Exports" / "SK_M16_AstralOrrery_Manny.fbx"
RINGS_SRC = PROD / "Exports" / "AnimRings"

AO_GAME = "/Game/Weapons/M16A2/AstralOrrery_20261215"
M16_SKEL_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny_Skeleton"
M16_SRC_SK_PATH = "/Game/Weapons/M16A2/Gameplay20260919/SK_M16_Manny"
DST_SK_NAME = "SK_M16_AstralOrrery_Manny"
DST_SK_PATH = f"{AO_GAME}/{DST_SK_NAME}"
REV_TAG = "M16AstralOrrery_20261215_v1"

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
G = u.GeometryScript_AssetUtils
M = u.GeometryScript_Materials
ED = u.GeometryScript_MeshEdits
Q = u.GeometryScript_MeshQueries
UVS = u.GeometryScript_UVs
S = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SAVE = u.EditorLoadingAndSavingUtils


def sha_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def persist(obj):
    obj.modify()
    pkg = obj.get_outermost()
    if not (SAVE.save_packages([pkg], False) or E.save_loaded_asset(obj, False)):
        raise RuntimeError(f"Save failed: {obj.get_path_name()}")
    return obj


def wire(src, spin: str, dst, dpin: str):
    if not L.connect_material_expressions(src, spin, dst, dpin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{spin} -> {dst.get_name()}.{dpin}")


def get_or_create_mat(dest_dir: str, name: str) -> u.Material:
    pkg = f"{dest_dir}/{name}"
    if E.does_asset_exist(pkg):
        mat = u.load_asset(pkg)
        L.delete_all_material_expressions(mat)
    else:
        mat = A.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed to create material {pkg}")
    return mat


def import_one_tex(fp: Path, dest_dir: str, tname: str, kind: str):
    if not fp.exists():
        raise FileNotFoundError(f"Missing texture PNG: {fp}")
    pkg = f"{dest_dir}/{tname}"
    fsha = sha_file(fp) + f"_{kind}_{REV_TAG}"
    existing = u.load_asset(pkg) if E.does_asset_exist(pkg) else None
    if existing is not None and E.get_metadata_tag(existing, "M16AstralTexSHA") == fsha:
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
    elif kind == "ORM":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_SPECULAR)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    elif kind == "N":
        tx.set_editor_property("srgb", False)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WEAPON_NORMAL_MAP)
        tx.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN2)
        try:
            tx.set_editor_property("flip_green_channel", False)
        except Exception:
            pass

    E.set_metadata_tag(tx, "M16AstralTexSHA", fsha)
    persist(tx)
    u.log(f"IMPORTED_M16ASTRAL_TEX: {pkg} ({kind})")
    return tx


def import_all_textures():
    tex_dest = f"{AO_GAME}/Textures"
    out = {}
    for short in ("Chassis", "Barrel"):
        out[short] = {}
        for suf in ("BC", "ORM", "N"):
            out[short][suf] = import_one_tex(
                TEX_SRC / f"T_M16Astral_{short}_{suf}.png",
                tex_dest,
                f"T_M16Astral_{short}_{suf}",
                suf,
            )
    return out


def build_steel_master(mat_dest: str, default_pack: dict) -> u.Material:
    """SM6 AAA Machined Steel + Forged Carbon PBR Master (100% native TextureSampleParameter2D -> RayTracing/SM6 zero-error!)."""
    hlsl = """
    float3 bc  = SampleBC;
    float3 orm = SampleORM;
    float3 nBl = SampleN;

    float bvhAO   = lerp(0.62, 1.0, saturate(VtxAO));
    float finalAO = clamp(lerp(0.24, 1.0, orm.r * bvhAO), 0.20, 1.0);
    float met     = saturate(orm.b * MetallicScale);
    float rghBase = clamp(orm.g * RoughnessScale, 0.11, 0.90);
    float rgh     = lerp(rghBase, 0.09, saturate(WeaponWetness) * 0.72);

    // Subtle resin clearcoat ONLY on Chassis (CoatStrength=0 on Barrel keeps bare cold-milled steel razor crisp!)
    float ccMask = saturate((0.55 - rghBase) * 2.4) * (1.0 - met * 0.65);
    CoatOut = clamp(CoatStrength * ccMask + saturate(WeaponWetness) * 0.45, 0.0, 0.65);

    float3 col = saturate(bc * lerp(0.56, 1.02, finalAO));
    Metallic = met;
    AO = finalAO;
    NormalTS = normalize(float3(nBl.xy * NormalStrength, max(0.32, nBl.z)));
    return float4(col, rgh);
    """

    mat = get_or_create_mat(mat_dest, "M_M16Astral_SteelMaster")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    mat.set_editor_property("tangent_space_normal", True)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 340, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Astral_SteelMaster")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1120, 120)
    uv0.set_editor_property("coordinate_index", 0)
    vcol = L.create_material_expression(mat, u.MaterialExpressionVertexColor, -920, -20)

    def tex_sample_p(name, tex, stype, yoff):
        n = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -860, yoff)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("texture", tex)
        n.set_editor_property("sampler_type", stype)
        wire(uv0, "", n, "UVs")
        return n

    def sca_p(name, val, yoff):
        n = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -640, yoff)
        n.set_editor_property("parameter_name", name)
        n.set_editor_property("default_value", float(val))
        return n

    inputs_cfg = [
        ("VtxAO", vcol, "R"),
        ("SampleBC",  tex_sample_p("TexBC",  default_pack["BC"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  120), "RGB"),
        ("SampleORM", tex_sample_p("TexORM", default_pack["ORM"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  260), "RGB"),
        ("SampleN",   tex_sample_p("TexN",   default_pack["N"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 400), "RGB"),
        ("NormalStrength", sca_p("NormalStrength", 0.90, -120), ""),
        ("MetallicScale", sca_p("MetallicScale", 1.0, -50), ""),
        ("RoughnessScale", sca_p("RoughnessScale", 1.0, 20), ""),
        ("CoatStrength", sca_p("CoatStrength", 0.06, 90), ""),
        ("WeaponWetness", sca_p("WeaponWetness", 0.0, 160), ""),
    ]

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -280, 40)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property("description", "M16Astral_SteelMaster_PBR")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm, _, _ in inputs_cfg:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)

    outs = []
    for onm, otype in (
        ("Metallic", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("AO", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("NormalTS", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("CoatOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", onm)
        co.set_editor_property("output_type", otype)
        outs.append(co)
    custom.set_editor_property("additional_outputs", outs)

    for nm, node, pin in inputs_cfg:
        wire(node, pin, custom, nm)

    # Split float4 -> rgb (BaseColor) & a (Roughness)
    mask_rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, 40, -100)
    mask_rgb.set_editor_property("r", True)
    mask_rgb.set_editor_property("g", True)
    mask_rgb.set_editor_property("b", True)
    mask_rgb.set_editor_property("a", False)
    wire(custom, "", mask_rgb, "")
    wire(mask_rgb, "", attrs, "BaseColor")

    mask_a = L.create_material_expression(mat, u.MaterialExpressionComponentMask, 40, 20)
    mask_a.set_editor_property("r", False)
    mask_a.set_editor_property("g", False)
    mask_a.set_editor_property("b", False)
    mask_a.set_editor_property("a", True)
    wire(custom, "", mask_a, "")
    wire(mask_a, "", attrs, "Roughness")

    wire(custom, "Metallic", attrs, "Metallic")
    wire(custom, "AO", attrs, "AmbientOcclusion")
    wire(custom, "NormalTS", attrs, "Normal")
    wire(custom, "CoatOut", attrs, "ClearCoat")

    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, 100, 240)
    c_ccr.set_editor_property("r", 0.16)
    wire(c_ccr, "", attrs, "ClearCoatRoughness")

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M16ASTRAL_MASTER: M_M16Astral_SteelMaster")
    return mat


def build_steel_mi(name: str, mat_dest: str, parent: u.Material, pack: dict, coat_str: float, nrm_str: float):
    pkg = f"{mat_dest}/{name}"
    if E.does_asset_exist(pkg):
        mi = u.load_asset(pkg)
    else:
        mi = A.create_asset(name, mat_dest, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    L.set_material_instance_parent(mi, parent)
    L.set_material_instance_texture_parameter_value(mi, "TexBC", pack["BC"])
    L.set_material_instance_texture_parameter_value(mi, "TexORM", pack["ORM"])
    L.set_material_instance_texture_parameter_value(mi, "TexN", pack["N"])
    L.set_material_instance_scalar_parameter_value(mi, "CoatStrength", coat_str)
    L.set_material_instance_scalar_parameter_value(mi, "NormalStrength", nrm_str)
    L.set_material_instance_scalar_parameter_value(mi, "MetallicScale", 1.0)
    L.set_material_instance_scalar_parameter_value(mi, "RoughnessScale", 1.0)
    L.update_material_instance(mi)
    persist(mi)
    u.log(f"BUILT_M16ASTRAL_MI: {pkg} (coat={coat_str})")
    return mi


def build_starcore_material(mat_dest: str) -> u.Material:
    """SM6 Animated Swirling Electric Star-Sapphire Plasma Singularity Orb (with Overdrive & EyeInv)."""
    hlsl = """
    float3 V = normalize(ViewTS);
    float ndv = saturate(abs(V.z));
    float fres = pow(1.0 - ndv, 2.2);

    // Dual counter-rotating 3D plasma nebula filaments across sphere UV
    float t1 = Time * (0.42 + Overdrive * 1.35);
    float2 u1 = UV0 * 5.0 + float2(t1, -t1 * 0.6);
    float2 u2 = UV0 * 9.5 + float2(-t1 * 1.25, t1 * 0.85);
    float w1 = sin(u1.x * 6.283 + cos(u1.y * 5.2 + t1)) * 0.5 + 0.5;
    float w2 = sin(u2.y * 6.283 - sin(u2.x * 6.4 - t1 * 1.4)) * 0.5 + 0.5;
    float plasma = saturate(w1 * 0.55 + w2 * 0.45);
    float flare = pow(saturate(ndv * 0.65 + plasma * 0.52), 2.1);

    float3 deepCol = float3(0.012, 0.08, 0.44);
    float3 midCol  = float3(0.05, 0.48, 1.00);
    float3 hotCol  = float3(0.76, 0.96, 1.00);

    float3 baseC = lerp(deepCol, midCol, saturate(plasma * 0.7 + fres * 0.5));
    float3 emCol = lerp(deepCol, midCol, saturate(plasma * 0.65 + fres * 0.55));
    emCol = lerp(emCol, hotCol, saturate(flare * 0.88 + fres * 0.35));

    float pulse = 1.0 + 0.14 * sin(Time * 3.8) + Overdrive * 1.45;
    Emissive = emCol * (3.2 * pulse * EyeInv);
    return baseC;
    """
    mat = get_or_create_mat(mat_dest, "M_M16Astral_StarCore")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_CLEAR_COAT)
    mat.set_editor_property("use_material_attributes", True)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    attrs = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 240, 0)
    if not L.connect_material_property(attrs, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES):
        raise RuntimeError("Failed MP_MATERIAL_ATTRIBUTES on M_M16Astral_StarCore")

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -120)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1100, 0)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 0)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 100)
    n_od = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 180)
    n_od.set_editor_property("parameter_name", "Overdrive")
    n_od.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 260)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 260)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 1.55)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M16Astral_StarCore_Plasma")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "Overdrive", "EyeInv"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "Emissive")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_od, "", custom, "Overdrive")
    wire(n_eclamp, "", custom, "EyeInv")

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 100)
    c_met.set_editor_property("r", 0.15)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 160)
    c_rgh.set_editor_property("r", 0.04)
    c_cc = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 220)
    c_cc.set_editor_property("r", 1.0)
    c_ccr = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 280)
    c_ccr.set_editor_property("r", 0.02)

    wire(custom, "", attrs, "BaseColor")
    wire(c_met, "", attrs, "Metallic")
    wire(c_rgh, "", attrs, "Roughness")
    wire(c_cc, "", attrs, "ClearCoat")
    wire(c_ccr, "", attrs, "ClearCoatRoughness")
    wire(custom, "Emissive", attrs, "EmissiveColor")

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M16ASTRAL_STARCORE: M_M16Astral_StarCore")
    return mat


def build_waveguide_material(mat_dest: str) -> u.Material:
    """SM6 Volumetric Starlight-Sapphire Waveguide & Telemetry LED Shader (Fresnel tube depth + Overdrive)."""
    hlsl = """
    float3 V = normalize(ViewTS);
    float ndv = saturate(abs(V.z));
    float core = pow(ndv, 1.35);

    float3 edgeCol = float3(0.012, 0.12, 0.56);
    float3 midCol  = float3(0.06, 0.52, 1.00);
    float3 hotCol  = float3(0.60, 0.94, 1.00);

    float flow = 0.92 + 0.08 * sin(UV0.x * 16.0 - Time * (3.2 + Overdrive * 6.0));
    float3 col = lerp(edgeCol, midCol, saturate(core * 1.4));
    col = lerp(col, hotCol, pow(core, 2.2));

    float boost = (2.8 + Overdrive * 3.4) * flow * EyeInv;
    Emissive = col * boost;
    return float3(0.04, 0.36, 0.95);
    """
    mat = get_or_create_mat(mat_dest, "M_M16Astral_Waveguide")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    mat.set_editor_property("used_with_nanite", False)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -120)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1100, 0)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 0)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 100)
    n_od = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 180)
    n_od.set_editor_property("parameter_name", "Overdrive")
    n_od.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 260)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 260)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 1.55)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M16Astral_Waveguide_Fresnel")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "Overdrive", "EyeInv"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)
    co = u.CustomOutput()
    co.set_editor_property("output_name", "Emissive")
    co.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("additional_outputs", [co])

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_od, "", custom, "Overdrive")
    wire(n_eclamp, "", custom, "EyeInv")

    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 100)
    c_met.set_editor_property("r", 0.20)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -140, 160)
    c_rgh.set_editor_property("r", 0.08)

    L.connect_material_property(custom, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.connect_material_property(custom, "Emissive", u.MaterialProperty.MP_EMISSIVE_COLOR)

    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M16ASTRAL_WAVEGUIDE: M_M16Astral_Waveguide")
    return mat


def build_spintrail_material(mat_dest: str) -> u.Material:
    """SM6 Additive Translucent Holographic Cyan Energy Arc Trail for rotating gyro rings!"""
    hlsl = """
    float3 V = normalize(ViewTS);
    float ndv = saturate(abs(V.z));
    float3 cEdge = float3(0.03, 0.44, 1.00);
    float3 cCore = float3(0.68, 0.96, 1.00);
    float3 col = lerp(cEdge, cCore, pow(ndv, 1.1));
    float shimmer = 0.88 + 0.12 * sin(Time * 11.0 + UV0.x * 12.0);
    return col * ((3.8 + Overdrive * 5.2) * shimmer * EyeInv);
    """
    mat = get_or_create_mat(mat_dest, "M_M16Astral_SpinTrail")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_nanite", False)

    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -920, -100)
    cam_vec = L.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, -1100, 0)
    cam_ts = L.create_material_expression(mat, u.MaterialExpressionTransform, -920, 0)
    cam_ts.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    cam_ts.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    wire(cam_vec, "", cam_ts, "")
    t_node = L.create_material_expression(mat, u.MaterialExpressionTime, -920, 100)
    n_od = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 180)
    n_od.set_editor_property("parameter_name", "Overdrive")
    n_od.set_editor_property("default_value", 0.0)
    n_eye = L.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1100, 260)
    n_eclamp = L.create_material_expression(mat, u.MaterialExpressionClamp, -920, 260)
    n_eclamp.set_editor_property("min_default", 0.45)
    n_eclamp.set_editor_property("max_default", 1.55)
    wire(n_eye, "", n_eclamp, "")

    custom = L.create_material_expression(mat, u.MaterialExpressionCustom, -420, 20)
    custom.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("description", "M16Astral_SpinTrail_Additive")
    custom.set_editor_property("code", hlsl)
    c_in = []
    for nm in ("UV0", "ViewTS", "Time", "Overdrive", "EyeInv"):
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        c_in.append(ci)
    custom.set_editor_property("inputs", c_in)

    wire(uv0, "", custom, "UV0")
    wire(cam_ts, "", custom, "ViewTS")
    wire(t_node, "", custom, "Time")
    wire(n_od, "", custom, "Overdrive")
    wire(n_eclamp, "", custom, "EyeInv")

    L.connect_material_property(custom, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log("BUILT_M16ASTRAL_SPINTRAIL: M_M16Astral_SpinTrail")
    return mat


def build_ring_metal_material(mat_dest: str, name: str, base_rgb, metallic: float, roughness: float) -> u.Material:
    """Clean brushed machined metal PBR for modular rotating gyro rings (zero 4K UV bloat!)."""
    mat = get_or_create_mat(mat_dest, name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    c_bc = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -360, -80)
    c_bc.set_editor_property("constant", u.LinearColor(base_rgb[0], base_rgb[1], base_rgb[2], 1.0))
    c_met = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 40)
    c_met.set_editor_property("r", metallic)
    c_rgh = L.create_material_expression(mat, u.MaterialExpressionConstant, -360, 120)
    c_rgh.set_editor_property("r", roughness)

    L.connect_material_property(c_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    L.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
    L.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    L.recompile_material(mat)
    E.set_metadata_tag(mat, "M16AstralRev", REV_TAG)
    persist(mat)
    u.log(f"BUILT_M16ASTRAL_RING_MAT: {name}")
    return mat


def ensure_lod_settings() -> u.SkeletalMeshLODSettings:
    policy_path = f"{AO_GAME}/DA_M16_AstralOrrery_LODSettings"
    if E.does_asset_exist(policy_path):
        policy = u.load_asset(policy_path)
    else:
        factory = u.DataAssetFactory()
        factory.set_editor_property("data_asset_class", u.SkeletalMeshLODSettings)
        policy = A.create_asset("DA_M16_AstralOrrery_LODSettings", AO_GAME, u.SkeletalMeshLODSettings, factory)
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


def import_skeletal_mesh(ao_mats: dict):
    m16_skel = u.load_asset(M16_SKEL_PATH)
    src_sk = u.load_asset(M16_SRC_SK_PATH)
    if not m16_skel or not src_sk:
        raise RuntimeError(f"Missing live M16 assets: skel={m16_skel}, src={src_sk}")

    src_mat_by_name = {str(m.material_slot_name): m.material_interface for m in src_sk.materials}

    fbx_sha = sha_file(FBX_PATH)
    temp_fbx_name = "SK_M16_AstralOrrery_TempFBX"
    temp_fbx_path = f"{AO_GAME}/{temp_fbx_name}"

    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        if E.does_asset_exist(temp_fbx_path):
            E.delete_asset(temp_fbx_path)
        opt = u.FbxImportUI()
        opt.automated_import_should_detect_type = False
        opt.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
        opt.import_as_skeletal = True
        opt.import_mesh = True
        opt.import_animations = False
        opt.import_materials = False
        opt.import_textures = False
        opt.create_physics_asset = False
        opt.skeleton = m16_skel
        opt.skeletal_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS
        opt.skeletal_mesh_import_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE
        opt.skeletal_mesh_import_data.set_editor_property("use_t0_as_ref_pose", False)

        task = u.AssetImportTask()
        task.filename = str(FBX_PATH)
        task.destination_path = AO_GAME
        task.destination_name = temp_fbx_name
        task.automated = True
        task.replace_existing = True
        task.replace_existing_settings = True
        task.save = False
        task.options = opt
        task.factory = u.FbxFactory()
        A.import_asset_tasks([task])
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")

    fbx_sk = u.load_asset(temp_fbx_path)
    if not isinstance(fbx_sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed importing temporary FBX {temp_fbx_path}")

    # Duplicate live SK_M16_Manny to inherit 100% bit-exact 108-bone rifle-grip RefSkeleton!
    if E.does_asset_exist(DST_SK_PATH):
        sk = u.load_asset(DST_SK_PATH)
    else:
        sk = E.duplicate_asset(M16_SRC_SK_PATH, DST_SK_PATH)
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Failed duplicating {M16_SRC_SK_PATH} -> {DST_SK_PATH}")

    # Canonical 9-slot order (compensator-free V4: NO M_M16_Flash_Hider! Arms at [7, 8]!)
    CUSTOM_SLOTS = ["MI_M16Astral_Chassis", "MI_M16Astral_Barrel", "M_M16Astral_StarCore", "M_M16Astral_Waveguide"]
    KEEP_SRC_SLOTS = ["M_M16_Magazine", "M_M16_PistolGrip", "M_M16_Stock", "MI_Manny_01", "MI_Manny_02"]
    canon_names = [
        "M_M16_Magazine",
        "M_M16_PistolGrip",
        "M_M16_Stock",
        "MI_M16Astral_Chassis",
        "MI_M16Astral_Barrel",
        "M_M16Astral_StarCore",
        "M_M16Astral_Waveguide",
        "MI_Manny_01",
        "MI_Manny_02",
    ]
    bound_mats = [ao_mats[nm] if nm in ao_mats else src_mat_by_name[nm] for nm in canon_names]
    arm_indices = [7, 8]

    dm_dst, out1 = G.copy_mesh_from_skeletal_mesh(
        fbx_sk, u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    if out1 != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed reading temp FBX LOD0")

    dm_live_base, out2 = G.copy_mesh_from_skeletal_mesh(
        src_sk, u.DynamicMesh(),
        u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
        u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
    )
    if out2 != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed reading live SK_M16_Manny LOD0")

    fbx_slot_names = [re.sub(r"[._]\d{3}$", "", str(s.material_slot_name)) for s in fbx_sk.materials]
    u.log(f"FBX_SLOT_NAMES={fbx_slot_names}")
    for idx, nm in enumerate(fbx_slot_names):
        if nm not in CUSTOM_SLOTS:
            M.delete_triangles_by_material_id(dm_dst, idx, True)

    src_slot_names = [str(s.material_slot_name) for s in src_sk.materials]
    for idx, nm in enumerate(src_slot_names):
        if nm not in KEEP_SRC_SLOTS:
            M.delete_triangles_by_material_id(dm_live_base, idx, True)

    uv_dst = int(Q.get_num_uv_sets(dm_dst))
    uv_base = int(Q.get_num_uv_sets(dm_live_base))
    target_uvs = max(uv_dst, uv_base)
    if uv_dst < target_uvs:
        UVS.set_num_uv_sets(dm_dst, target_uvs)
    if uv_base < target_uvs:
        UVS.set_num_uv_sets(dm_live_base, target_uvs)

    for idx, nm in enumerate(src_slot_names):
        if nm in KEEP_SRC_SLOTS:
            M.remap_material_i_ds(dm_live_base, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)):
        M.remap_material_i_ds(dm_live_base, 1000 + i, i)

    for idx, nm in enumerate(fbx_slot_names):
        if nm in CUSTOM_SLOTS:
            M.remap_material_i_ds(dm_dst, idx, 1000 + canon_names.index(nm))
    for i in range(len(canon_names)):
        M.remap_material_i_ds(dm_dst, 1000 + i, i)

    ED.append_mesh(dm_live_base, dm_dst, u.Transform(), True)
    lod0_verts = int(Q.get_vertex_count(dm_live_base))
    lod0_tris = int(dm_live_base.get_triangle_count())

    # Probe exact StarCore bounding-box in mesh space by isolating canonical slot 5 (M_M16Astral_StarCore)
    # after delete + compact so zero orphan vertices skew the bounding box!
    core_center_mesh = None
    core_extent_mesh = None
    try:
        dm_core_probe = u.DynamicMesh()
        G.copy_mesh_from_skeletal_mesh(
            fbx_sk, dm_core_probe,
            u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
            u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.SOURCE_MODEL, lod_index=0),
        )
        for idx, nm in enumerate(fbx_slot_names):
            if nm != "M_M16Astral_StarCore":
                M.delete_triangles_by_material_id(dm_core_probe, idx, False)
        u.GeometryScript_MeshRepair.compact_mesh(dm_core_probe)
        core_box = Q.get_mesh_bounding_box(dm_core_probe)
        core_center_mesh = [
            0.5 * (core_box.min.x + core_box.max.x),
            0.5 * (core_box.min.y + core_box.max.y),
            0.5 * (core_box.min.z + core_box.max.z),
        ]
        core_extent_mesh = [
            0.5 * (core_box.max.x - core_box.min.x),
            0.5 * (core_box.max.y - core_box.min.y),
            0.5 * (core_box.max.z - core_box.min.z),
        ]
        u.log(f"PROBED_STARCORE_MESH_CENTER={core_center_mesh} EXTENT={core_extent_mesh} TRIS={dm_core_probe.get_triangle_count()}")
    except Exception as ex:
        u.log_warning(f"StarCore probe note: {ex}")

    write_opts = u.GeometryScriptCopyMeshToAssetOptions(
        replace_materials=True,
        new_materials=bound_mats,
        new_material_slot_names=canon_names,
        enable_recompute_normals=False,
        enable_recompute_tangents=True,
        enable_remove_degenerates=False,
        bone_hierarchy_mismatch_handling=u.GeometryScriptBoneHierarchyMismatchHandling.REMAP_GEOMETRY_TO_REFERENCE_SKELETON,
    )
    _, out3 = G.copy_mesh_to_skeletal_mesh(dm_live_base, sk, write_opts, u.GeometryScriptMeshWriteLOD(lod_index=0))
    if out3 != u.GeometryScriptOutcomePins.SUCCESS:
        raise RuntimeError("Failed writing merged LOD0 to SK_M16_AstralOrrery_Manny")
    E.delete_asset(temp_fbx_path)

    sk.set_editor_property("physics_asset", None)
    b0 = S.get_lod_build_settings(sk, 0)
    b0.set_editor_property("use_full_precision_u_vs", True)
    b0.set_editor_property("use_high_precision_tangent_basis", True)
    b0.set_editor_property("recompute_normals", False)
    b0.set_editor_property("recompute_tangents", True)
    S.set_lod_build_settings(sk, 0, b0)

    lod_policy = ensure_lod_settings()
    sk.set_editor_property("lod_settings", lod_policy)
    if not S.regenerate_lod(sk, 4, True, False):
        raise RuntimeError("regenerate_lod(4) failed on SK_M16_AstralOrrery_Manny")

    for li in range(int(S.get_lod_count(sk))):
        try:
            bli = S.get_lod_build_settings(sk, li)
            bli.set_editor_property("use_full_precision_u_vs", True)
            bli.set_editor_property("use_high_precision_tangent_basis", True)
            bli.set_editor_property("recompute_normals", False)
            bli.set_editor_property("recompute_tangents", True)
            S.set_lod_build_settings(sk, li, bli)
        except Exception as ex:
            u.log_warning(f"LOD{li} build settings note: {ex}")

    E.set_metadata_tag(sk, "M16AstralRev", REV_TAG)
    E.set_metadata_tag(sk, "M16AstralFBXSHA", fbx_sha)
    E.set_metadata_tag(sk, "BareArmsDefault", "BareSkinV9 copied from live SK_M16_Manny")
    persist(sk)

    final_lods = int(S.get_lod_count(sk))
    tris_per_lod = []
    for i in range(final_lods):
        try:
            dm_chk = u.DynamicMesh()
            G.copy_mesh_from_skeletal_mesh(
                sk, dm_chk,
                u.GeometryScriptCopyMeshFromAssetOptions(apply_build_settings=False),
                u.GeometryScriptMeshReadLOD(lod_type=u.GeometryScriptLODType.RENDER_DATA, lod_index=i),
            )
            tris_per_lod.append(int(dm_chk.get_triangle_count()))
        except Exception:
            tris_per_lod.append(-1)
    slot_summary = [
        (i, str(m.material_slot_name), m.material_interface.get_path_name() if m.material_interface else None)
        for i, m in enumerate(sk.materials)
    ]
    u.log(f"SAVED_SK_M16_ASTRAL: lods={final_lods} lod0_verts={lod0_verts} lod0_tris={lod0_tris} tris_per_lod={tris_per_lod} arm_indices={arm_indices}")
    for row in slot_summary:
        u.log(f"  SLOT[{row[0]}]: {row[1]} -> {row[2]}")

    # Sync Content/ColdSteelData/modular_outfits.json for BOTH Jason AND Kaitlin!
    mo_path = ROOT / "Content/ColdSteelData/modular_outfits.json"
    mo_data = json.loads(mo_path.read_text(encoding="utf-8-sig"))
    base_key = f"{M16_SRC_SK_PATH}.SK_M16_Manny"
    ao_key = f"{DST_SK_PATH}.{DST_SK_NAME}"

    if base_key not in mo_data.get("profiles", {}):
        raise RuntimeError(f"Missing base M16 key in modular_outfits.json: {base_key}")
    jason_prof = copy.deepcopy(mo_data["profiles"][base_key])
    jason_prof["hide_source_materials"] = arm_indices
    mo_data["profiles"][ao_key] = jason_prof

    synced_variants = ["default(jason)"]
    for vname, variant in mo_data.get("body_variants", {}).items():
        vprofs = variant.get("profiles", {})
        if base_key in vprofs:
            vprof = copy.deepcopy(vprofs[base_key])
            vprof["hide_source_materials"] = arm_indices
            vprofs[ao_key] = vprof
            synced_variants.append(vname)

    mo_path.write_text(json.dumps(mo_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    u.log(f"SYNCED_MODULAR_OUTFITS: {ao_key} hide_source_materials={arm_indices} variants={synced_variants}")

    # Sync Config/DefaultGame.ini (+DirectoriesToAlwaysCook)
    ini_path = ROOT / "Config/DefaultGame.ini"
    ini_txt = ini_path.read_text(encoding="utf-8")
    cook_line = f'+DirectoriesToAlwaysCook=(Path="{AO_GAME}")'
    if cook_line not in ini_txt:
        anchor = '+DirectoriesToAlwaysCook=(Path="/Game/Weapons/M16A2/Gameplay20260919")'
        if anchor in ini_txt:
            ini_txt = ini_txt.replace(anchor, anchor + "\n" + cook_line, 1)
        else:
            ini_txt = ini_txt.replace(
                "[/Script/UnrealEd.ProjectPackagingSettings]",
                "[/Script/UnrealEd.ProjectPackagingSettings]\n" + cook_line,
                1,
            )
        ini_path.write_text(ini_txt, encoding="utf-8")
        u.log(f"SYNCED_DEFAULT_GAME_INI: {cook_line}")

    return {
        "asset": ao_key,
        "skeleton": m16_skel.get_path_name(),
        "lods": final_lods,
        "lod0_verts": lod0_verts,
        "lod0_tris": lod0_tris,
        "tris_per_lod": tris_per_lod,
        "arm_indices": arm_indices,
        "core_center_mesh": core_center_mesh,
        "core_extent_mesh": core_extent_mesh,
        "synced_outfit_variants": synced_variants,
        "slots": slot_summary,
        "rev": REV_TAG,
    }


def import_modular_ring_meshes(ring_mats: dict):
    """Import the 5 pivot-at-origin rotating gyro ring & trail StaticMeshes (Non-Nanite, zero collision!)."""
    dest = f"{AO_GAME}/Rings"
    specs = [
        ("SM_M16Astral_Ring1_InnerGold",   ring_mats["Gold"]),
        ("SM_M16Astral_Ring2_MidPlatinum", ring_mats["Platinum"]),
        ("SM_M16Astral_Ring3_OuterHalo",   ring_mats["Platinum"]),
        ("SM_M16Astral_SpinTrail_Inner",   ring_mats["Trail"]),
        ("SM_M16Astral_SpinTrail_Mid",     ring_mats["Trail"]),
    ]
    flag = "Interchange.FeatureFlags.Import.FBX"
    prev_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    results = {}
    sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
    try:
        for sm_name, mat_asset in specs:
            fp = RINGS_SRC / f"{sm_name}.fbx"
            if not fp.exists():
                raise FileNotFoundError(f"Missing modular ring FBX: {fp}")
            opt = u.FbxImportUI()
            opt.automated_import_should_detect_type = False
            opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
            opt.import_as_skeletal = False
            opt.import_mesh = True
            opt.import_materials = False
            opt.import_textures = False
            opt.static_mesh_import_data.combine_meshes = True
            opt.static_mesh_import_data.auto_generate_collision = False
            opt.static_mesh_import_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

            task = u.AssetImportTask()
            task.filename = str(fp)
            task.destination_path = dest
            task.destination_name = sm_name
            task.automated = True
            task.replace_existing = True
            task.replace_existing_settings = True
            task.save = False
            task.options = opt
            task.factory = u.FbxFactory()
            A.import_asset_tasks([task])

            sm = u.load_asset(f"{dest}/{sm_name}")
            if not isinstance(sm, u.StaticMesh):
                raise RuntimeError(f"Failed importing StaticMesh: {dest}/{sm_name}")
            # Strictly Non-Nanite (tiny rotating translucent/metallic weapon sub-meshes!)
            try:
                ns = sm.get_editor_property("nanite_settings")
                ns.set_editor_property("enabled", False)
                sm.set_editor_property("nanite_settings", ns)
            except Exception:
                pass
            sm_sub_eff = sm_sub or u.new_object(u.StaticMeshEditorSubsystem)
            if sm_sub_eff:
                if "SpinTrail" not in sm_name:
                    lod_opts = u.StaticMeshReductionOptions()
                    lod_opts.auto_compute_lod_screen_size = False
                    r0 = u.StaticMeshReductionSettings(); r0.percent_triangles = 1.00; r0.screen_size = 1.00
                    r1 = u.StaticMeshReductionSettings(); r1.percent_triangles = 0.45; r1.screen_size = 0.25
                    r2 = u.StaticMeshReductionSettings(); r2.percent_triangles = 0.18; r2.screen_size = 0.08
                    lod_opts.reduction_settings = [r0, r1, r2]
                    sm_sub_eff.set_lods(sm, lod_opts)
                try:
                    sm_sub_eff.remove_collisions(sm)
                except Exception as ex:
                    u.log_warning(f"remove_collisions note on {sm_name}: {ex}")
            for mi_i in range(len(sm.static_materials)):
                sm.set_material(mi_i, mat_asset)
            persist(sm)
            try:
                bb = sm.get_bounding_box()
                ext = [0.5 * (bb.max.x - bb.min.x), 0.5 * (bb.max.y - bb.min.y), 0.5 * (bb.max.z - bb.min.z)]
            except Exception:
                b = sm.get_bounds()
                ext = [float(b.box_extent.x), float(b.box_extent.y), float(b.box_extent.z)]
            results[sm_name] = {"path": sm.get_path_name(), "extent_cm": ext}
            u.log(f"IMPORTED_RING_SM: {sm.get_path_name()} extent_cm={ext}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prev_flag}")
    return results


def import_ui_icon_assets():
    specs = [
        (
            ROOT / "Content/ColdSteelData/AttachmentIcons20260913/ue_m16a2_receiver_m16a2_astral_orrery_system.png",
            "/Game/ColdSteelData/AttachmentIcons20260913",
            "ue_m16a2_receiver_m16a2_astral_orrery_system",
        ),
        (
            ROOT / "Content/ColdSteelData/AttachmentIcons20260913/FramedFirearms/ue_m16a2_receiver_m16a2_astral_orrery_system.png",
            "/Game/ColdSteelData/AttachmentIcons20260913/FramedFirearms",
            "ue_m16a2_receiver_m16a2_astral_orrery_system",
        ),
        (
            ROOT / "Content/ColdSteelData/Icons/ue_m16a2_m16a2_astral_orrery_system.png",
            "/Game/ColdSteelData/Icons",
            "ue_m16a2_m16a2_astral_orrery_system",
        ),
    ]
    imported = []
    for png, dest, name in specs:
        if not png.exists():
            raise FileNotFoundError(f"Missing icon PNG: {png}")
        task = u.AssetImportTask()
        task.filename = str(png)
        task.destination_path = dest
        task.destination_name = name
        task.automated = True
        task.replace_existing = True
        task.save = False
        A.import_asset_tasks([task])
        tx = u.load_asset(f"{dest}/{name}")
        if not isinstance(tx, u.Texture2D):
            raise RuntimeError(f"Failed importing icon Texture2D: {dest}/{name}")
        tx.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
        tx.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_EDITOR_ICON)
        tx.set_editor_property("never_stream", True)
        tx.set_editor_property("srgb", True)
        persist(tx)
        imported.append(tx.get_path_name())
        u.log(f"IMPORTED_UI_ICON: {tx.get_path_name()}")
    return imported


def main():
    import sys
    mat_dest = f"{AO_GAME}/Materials"
    if "--steel-master-only" in sys.argv:
        tex_dest = f"{AO_GAME}/Textures"
        tex_map = {
            short: {suf: u.load_asset(f"{tex_dest}/T_M16Astral_{short}_{suf}") for suf in ("BC", "ORM", "N")}
            for short in ("Chassis", "Barrel")
        }
        master_steel = build_steel_master(mat_dest, tex_map["Chassis"])
        build_steel_mi("MI_M16Astral_Chassis", mat_dest, master_steel, tex_map["Chassis"], coat_str=0.06, nrm_str=0.90)
        build_steel_mi("MI_M16Astral_Barrel",  mat_dest, master_steel, tex_map["Barrel"],  coat_str=0.00, nrm_str=0.90)
        u.log("M16_ASTRAL_STEEL_MASTER_REBUILT_OK")
        return

    tex_map = import_all_textures()

    master_steel = build_steel_master(mat_dest, tex_map["Chassis"])
    ao_mats = {
        "MI_M16Astral_Chassis":  build_steel_mi("MI_M16Astral_Chassis", mat_dest, master_steel, tex_map["Chassis"], coat_str=0.06, nrm_str=0.90),
        "MI_M16Astral_Barrel":   build_steel_mi("MI_M16Astral_Barrel",  mat_dest, master_steel, tex_map["Barrel"],  coat_str=0.00, nrm_str=0.90),
        "M_M16Astral_StarCore":  build_starcore_material(mat_dest),
        "M_M16Astral_Waveguide": build_waveguide_material(mat_dest),
    }
    ring_mats = {
        "Gold":     build_ring_metal_material(mat_dest, "M_M16Astral_RingGold",     (0.64, 0.54, 0.36), 0.95, 0.22),
        "Platinum": build_ring_metal_material(mat_dest, "M_M16Astral_RingPlatinum", (0.76, 0.79, 0.84), 0.96, 0.19),
        "Trail":    build_spintrail_material(mat_dest),
    }

    sk_info = import_skeletal_mesh(ao_mats)
    rings_info = import_modular_ring_meshes(ring_mats)
    ui_icons = import_ui_icon_assets()

    receipt = {
        "rev": REV_TAG,
        "textures": {g: {k: v.get_path_name() for k, v in d.items()} for g, d in tex_map.items()},
        "materials": {
            "M_M16Astral_SteelMaster": master_steel.get_path_name(),
            **{k: v.get_path_name() for k, v in ao_mats.items()},
            **{f"Ring_{k}": v.get_path_name() for k, v in ring_mats.items()},
        },
        "skeletal_mesh": sk_info,
        "modular_rings": rings_info,
        "ui_icons": ui_icons,
    }
    (PROD / "ue_import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log("M16_ASTRAL_ORRERY_UE_IMPORT_COMPLETE")


if __name__ == "__main__":
    main()
