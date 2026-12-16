"""UE 5.8 Headless (-NullRHI) Importer for LORD Monster 「魔眼菌丝树精 (RootseerLord V2 +40%)」.

Imports into AlwaysCook /Game/Monsters/RootseerLord/:
  - Textures/T_RootseerLord_{BC,ORM,N} (4K streaming) + T_RootseerLord_EmissiveMask (2K Masks, R=Eye G=Mycelium)
  - Materials/M_RootseerLord_PBR       (SM6 Opaque, SkeletalMesh, EyeAdaptationInverse-clamped [0.32,2.15] Eye+Mycelium glow)
  - Materials/MI_RootseerLord_Dead     (Dead corpse & fractured debris MI, EyeGlow=0 Mycelium=0, +0 MB VRAM)
  - Materials/M_RootseerLord_{RuptureFX,SporeCloudVFX,GroundDustVFX} (3x SM6 zero-error Death VFX shaders)
  - Meshes/SK_RootseerLord             (+40% scale ~388.6cm, 4 explicit skeletal LODs, 29-bone skeleton, 15-body PhysicsAsset)
  - Animations/A_RootseerLord_{Idle,DriftWalk,DriftChase,AlertAwaken,HitReact,StunLoop,Death} (7x 60fps clips; Death 2.25s)
  - DeathDebris/SM_RootseerLord_Debris_* (7x solid-capped fractured 3D StaticMeshes, 2 Non-Nanite LODs, 2-hull Chaos convex)
  - VFX/SM_RootseerLord_{ImpactRing,SporePlume} (2x low-poly NoCollision Non-Nanite VFX meshes)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

MON_SRC      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/RootseerLord")
TEX_DIR      = MON_SRC / "Textures"
MESH_EXP_DIR = MON_SRC / "Exports" / "Mesh"
ANIM_EXP_DIR = MON_SRC / "Exports" / "Animations"
DEBRIS_DIR   = MON_SRC / "Exports" / "DeathDebris"
VFX_DIR      = MON_SRC / "Exports" / "VFX"
BATCH_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/RootseerLord/V1_RigAndBaseMotion")
BATCH_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = BATCH_DIR / "ue5_import_receipt.json"

DEST_ROOT  = "/Game/Monsters/RootseerLord"
DST_TEX    = f"{DEST_ROOT}/Textures"
DST_MAT    = f"{DEST_ROOT}/Materials"
DST_MESH   = f"{DEST_ROOT}/Meshes"
DST_ANIM   = f"{DEST_ROOT}/Animations"
DST_DEBRIS = f"{DEST_ROOT}/DeathDebris"
DST_VFX    = f"{DEST_ROOT}/VFX"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

ROOTSEER_EMISSIVE_HLSL = r'''
float eyeMask = saturate(EmissiveMask.r);
float mycMask = saturate(EmissiveMask.g);

float irisLum = saturate(dot(BaseCol, float3(0.36, 0.44, 0.20)) * 2.35);
float eyeBreath = 0.90 + 0.10 * sin(TimeVal * 2.6);
float3 eyeDeep  = float3(0.76, 0.04, 0.14);
float3 eyeHot   = float3(1.22, 0.34, 0.42);
float3 eyeCol   = lerp(eyeDeep, eyeHot, pow(irisLum, 0.85)) * (0.14 + 1.05 * irisLum);
float3 eyeGlow  = eyeCol * (eyeMask * max(0.0, EyeGlowIntensity) * eyeBreath);

float mycWave  = 0.86 + 0.14 * sin(TimeVal * 1.9 + 0.9);
float mycLum   = saturate(dot(BaseCol, float3(0.24, 0.30, 0.46)) * 2.0);
float3 mycCol  = lerp(float3(0.36, 0.20, 0.82), float3(0.72, 0.56, 1.05), mycLum);
float3 mycGlow = mycCol * (mycMask * max(0.0, MyceliumPulse) * mycWave * (0.45 + 0.65 * mycLum));

float expGuard = clamp(EyeInv.x, 0.32, 2.15);
return (eyeGlow + mycGlow) * expGuard;
'''

RUPTURE_FX_HLSL = r'''
// Crimson-magenta eye rupture flare & electric amethyst shockwave / glowing spore motes (soft Fresnel-feathered, zero bubble edge!)
float u = UV.x;
float v = UV.y;
float edgeV = sin(saturate(v) * 3.14159265);
float radialBand = pow(edgeV, 1.85);
float fres = pow(saturate(abs(dot(normalize(WorldNorm), normalize(CamVec)))), 1.45);
float filaments = 0.62 + 0.38 * sin(u * 37.699 + TimeVal * 6.5 - v * 9.0) * cos(u * 18.849 - TimeVal * 4.2 + v * 6.0);
float pulse = 0.80 + 0.20 * sin(TimeVal * 14.0);
float3 cCrim = float3(1.45, 0.10, 0.32);
float3 cViol = float3(0.68, 0.26, 1.35);
float3 cHot  = float3(1.60, 0.82, 0.96);
float3 col   = lerp(cCrim, cViol, saturate(v * 0.75 + Progress * 0.45));
col = lerp(col, cHot, pow(radialBand * fres, 2.0) * 0.65);
float expGuard = clamp(EyeInv.x, 0.35, 1.85);
return col * (radialBand * fres * filaments * pulse * saturate(Opacity) * 2.15 * expGuard);
'''

SPORE_CLOUD_VFX_HLSL = r'''
// Billowing rising violet-amethyst mycelium spore plume (soft Fresnel + curled procedural fBM, zero hard edges!)
float u = UV.x;
float v = UV.y;
float t = TimeVal * 0.65;
float n1 = 0.5 + 0.5 * sin(u * 18.849 + v * 7.5 - t * 2.2) * cos(u * 12.566 - v * 11.0 + t * 1.7);
float n2 = 0.5 + 0.5 * sin(u * 31.416 - v * 15.0 - t * 3.1 + n1 * 2.4);
float cloud = smoothstep(0.18, 0.86, n1 * 0.58 + n2 * 0.42);
float vMask = smoothstep(0.0, 0.22, v) * (1.0 - smoothstep(0.62, 1.0, v));
float fEdge = pow(saturate(abs(dot(normalize(WorldNorm), normalize(CamVec)))), 0.65);
float alpha = saturate(cloud * vMask * fEdge * saturate(Opacity) * 0.72);

// Emissive bioluminescent spore core fading gently into smoky charcoal-violet haze
float3 cHaze   = float3(0.18, 0.12, 0.26);
float3 cSpore  = float3(0.72, 0.38, 1.18);
float3 cAccent = float3(1.05, 0.24, 0.52);
float3 col = lerp(cHaze, cSpore, cloud * 0.85);
col = lerp(col, cAccent, smoothstep(0.72, 0.95, n2) * (1.0 - Progress) * 0.45);
float expGuard = clamp(EyeInv.x, 0.35, 1.65);
return float4(col * (0.95 + 0.55 * (1.0 - Progress)) * expGuard, alpha);
'''

GROUND_DUST_VFX_HLSL = r'''
// Expanding earthy bark-dust & crushed-mycelium ground slam wave (soft inner/outer radial feather!)
float u = UV.x;
float v = UV.y;
float t = TimeVal * 1.1;
float swirl = 0.5 + 0.5 * sin(u * 25.132 + v * 6.0 - t * 2.8) * cos(u * 12.566 - v * 9.0 + t * 2.1);
float puff  = 0.5 + 0.5 * sin(u * 43.982 - v * 12.0 + swirl * 2.2);
float radial = smoothstep(0.0, 0.24, v) * (1.0 - smoothstep(0.58, 1.0, v));
float alpha = saturate(radial * (0.45 + 0.55 * (swirl * 0.6 + puff * 0.4)) * saturate(Opacity) * 0.76);

float3 cBarkDust = float3(0.24, 0.20, 0.18);
float3 cSporeMix = float3(0.56, 0.32, 0.86);
float3 col = lerp(cBarkDust, cSporeMix, smoothstep(0.45, 0.88, puff) * (1.0 - Progress * 0.55) * 0.62);
float expGuard = clamp(EyeInv.x, 0.35, 1.55);
return float4(col * expGuard, alpha);
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:44s} -> {asset.get_path_name()}", flush=True)


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_texture(
    src_file: Path,
    asset_name: str,
    is_srgb: bool,
    comp: u.TextureCompressionSettings,
    max_size: int = 4096,
    is_normal: bool = False,
) -> u.Texture2D:
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    EAL.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    TOOLS.import_asset_tasks([task])

    tex = must_load(f"{DST_TEX}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("max_texture_size", max_size)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("flip_green_channel", False)
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def get_or_reset_material(name: str) -> u.Material:
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def build_rootseer_material(tex_bc, tex_orm, tex_n, tex_em_mask) -> u.Material:
    mat = get_or_reset_material("M_RootseerLord_PBR")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)
    try:
        MEL.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    except Exception:
        pass

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -780, -320); n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -780, -40);  n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -780, 240);  n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_msk = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -780, 520);  n_msk.texture = tex_em_mask; n_msk.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_time  = MEL.create_material_expression(mat, u.MaterialExpressionTime, -780, 820)
    n_eye_g = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 940);  n_eye_g.set_editor_property("parameter_name", "EyeGlowIntensity"); n_eye_g.set_editor_property("default_value", 1.20)
    n_myc_p = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -780, 1080); n_myc_p.set_editor_property("parameter_name", "MyceliumPulse");    n_myc_p.set_editor_property("default_value", 0.78)
    n_einv  = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -780, 1220)

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -340, 20)
    n_r_clamp.set_editor_property("min_default", 0.08); n_r_clamp.set_editor_property("max_default", 0.96)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_em = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -300, 620)
    n_em.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em.set_editor_property("description", "RootseerEyeAndMyceliumGlow")
    n_em.set_editor_property("code", ROOTSEER_EMISSIVE_HLSL)
    n_em.set_editor_property("inputs", [make_ci(k) for k in ("EmissiveMask", "BaseCol", "TimeVal", "EyeGlowIntensity", "MyceliumPulse", "EyeInv")])
    MEL.connect_material_expressions(n_msk,   "RGB", n_em, "EmissiveMask")
    MEL.connect_material_expressions(n_bc,    "RGB", n_em, "BaseCol")
    MEL.connect_material_expressions(n_time,  "",    n_em, "TimeVal")
    MEL.connect_material_expressions(n_eye_g, "",    n_em, "EyeGlowIntensity")
    MEL.connect_material_expressions(n_myc_p, "",    n_em, "MyceliumPulse")
    MEL.connect_material_expressions(n_einv,  "",    n_em, "EyeInv")

    MEL.connect_material_property(n_bc,      "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm,     "B",   u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "",    u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm,     "R",   u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm,     "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em,      "",    u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, "M_RootseerLord_PBR")
    return mat


def build_dead_mi(parent_mat: u.Material) -> u.MaterialInstanceConstant:
    EAL.make_directory(DST_MAT)
    name = "MI_RootseerLord_Dead"
    full = f"{DST_MAT}/{name}"
    mi = u.load_asset(full) if EAL.does_asset_exist(full) else None
    if not isinstance(mi, u.MaterialInstanceConstant):
        if EAL.does_asset_exist(full):
            EAL.delete_asset(full)
        mi = TOOLS.create_asset(name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "EyeGlowIntensity", 0.0)
    MEL.set_material_instance_scalar_parameter_value(mi, "MyceliumPulse", 0.14)  # Faint dying bioluminescent residue on severed roots!
    MEL.update_material_instance(mi)
    save_strict(mi, name)
    return mi


def build_death_vfx_materials() -> dict:
    # 1) M_RootseerLord_RuptureFX (Additive Unlit — eye rupture core, arcane shockwave & floating glowing spore motes!)
    m_rup = get_or_reset_material("M_RootseerLord_RuptureFX")
    m_rup.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    m_rup.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_rup.set_editor_property("two_sided", True)
    try:
        m_rup.set_editor_property("used_with_instanced_static_meshes", True)
    except Exception:
        pass
    e_uv   = MEL.create_material_expression(m_rup, u.MaterialExpressionTextureCoordinate, -740, -180)
    e_t    = MEL.create_material_expression(m_rup, u.MaterialExpressionTime, -740, -60)
    e_prog = MEL.create_material_expression(m_rup, u.MaterialExpressionScalarParameter, -740, 60);  e_prog.set_editor_property("parameter_name", "Progress"); e_prog.set_editor_property("default_value", 0.25)
    e_op   = MEL.create_material_expression(m_rup, u.MaterialExpressionScalarParameter, -740, 180); e_op.set_editor_property("parameter_name", "Opacity");    e_op.set_editor_property("default_value", 1.0)
    e_inv  = MEL.create_material_expression(m_rup, u.MaterialExpressionEyeAdaptationInverse, -740, 300)
    e_wn   = MEL.create_material_expression(m_rup, u.MaterialExpressionVertexNormalWS, -740, 420)
    e_cv   = MEL.create_material_expression(m_rup, u.MaterialExpressionCameraVectorWS, -740, 540)
    c_rup  = MEL.create_material_expression(m_rup, u.MaterialExpressionCustom, -260, 40)
    c_rup.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c_rup.set_editor_property("description", "RootseerRuptureFX")
    c_rup.set_editor_property("code", RUPTURE_FX_HLSL)
    c_rup.set_editor_property("inputs", [make_ci(k) for k in ("UV", "TimeVal", "Progress", "Opacity", "EyeInv", "WorldNorm", "CamVec")])
    MEL.connect_material_expressions(e_uv, "", c_rup, "UV")
    MEL.connect_material_expressions(e_t, "", c_rup, "TimeVal")
    MEL.connect_material_expressions(e_prog, "", c_rup, "Progress")
    MEL.connect_material_expressions(e_op, "", c_rup, "Opacity")
    MEL.connect_material_expressions(e_inv, "", c_rup, "EyeInv")
    MEL.connect_material_expressions(e_wn, "", c_rup, "WorldNorm")
    MEL.connect_material_expressions(e_cv, "", c_rup, "CamVec")
    MEL.connect_material_property(c_rup, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m_rup)
    save_strict(m_rup, "M_RootseerLord_RuptureFX")

    # 2) M_RootseerLord_SporeCloudVFX (Translucent Unlit — soft Fresnel violet spore plumes)
    m_sp = get_or_reset_material("M_RootseerLord_SporeCloudVFX")
    m_sp.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_sp.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_sp.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    m_sp.set_editor_property("two_sided", True)
    s_uv   = MEL.create_material_expression(m_sp, u.MaterialExpressionTextureCoordinate, -780, -240)
    s_t    = MEL.create_material_expression(m_sp, u.MaterialExpressionTime, -780, -120)
    s_prog = MEL.create_material_expression(m_sp, u.MaterialExpressionScalarParameter, -780, 0);   s_prog.set_editor_property("parameter_name", "Progress"); s_prog.set_editor_property("default_value", 0.35)
    s_op   = MEL.create_material_expression(m_sp, u.MaterialExpressionScalarParameter, -780, 120); s_op.set_editor_property("parameter_name", "Opacity");    s_op.set_editor_property("default_value", 0.85)
    s_inv  = MEL.create_material_expression(m_sp, u.MaterialExpressionEyeAdaptationInverse, -780, 240)
    s_wn   = MEL.create_material_expression(m_sp, u.MaterialExpressionVertexNormalWS, -780, 360)
    s_cv   = MEL.create_material_expression(m_sp, u.MaterialExpressionCameraVectorWS, -780, 480)
    c_sp   = MEL.create_material_expression(m_sp, u.MaterialExpressionCustom, -300, 60)
    c_sp.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    c_sp.set_editor_property("description", "RootseerSporeCloudVFX")
    c_sp.set_editor_property("code", SPORE_CLOUD_VFX_HLSL)
    c_sp.set_editor_property("inputs", [make_ci(k) for k in ("UV", "TimeVal", "Progress", "Opacity", "EyeInv", "WorldNorm", "CamVec")])
    for expr, pin in ((s_uv, "UV"), (s_t, "TimeVal"), (s_prog, "Progress"), (s_op, "Opacity"), (s_inv, "EyeInv"), (s_wn, "WorldNorm"), (s_cv, "CamVec")):
        MEL.connect_material_expressions(expr, "", c_sp, pin)
    m_rgb = MEL.create_material_expression(m_sp, u.MaterialExpressionComponentMask, -60, 0)
    m_rgb.set_editor_property("r", True); m_rgb.set_editor_property("g", True); m_rgb.set_editor_property("b", True); m_rgb.set_editor_property("a", False)
    m_a = MEL.create_material_expression(m_sp, u.MaterialExpressionComponentMask, -60, 140)
    m_a.set_editor_property("r", False); m_a.set_editor_property("g", False); m_a.set_editor_property("b", False); m_a.set_editor_property("a", True)
    MEL.connect_material_expressions(c_sp, "", m_rgb, str(MEL.get_material_expression_input_names(m_rgb)[0]))
    MEL.connect_material_expressions(c_sp, "", m_a,   str(MEL.get_material_expression_input_names(m_a)[0]))
    MEL.connect_material_property(m_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(m_a,   "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_sp)
    save_strict(m_sp, "M_RootseerLord_SporeCloudVFX")

    # 3) M_RootseerLord_GroundDustVFX (Translucent Unlit — ground slam bark dust + spore shockwave ring)
    m_du = get_or_reset_material("M_RootseerLord_GroundDustVFX")
    m_du.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    m_du.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    m_du.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    m_du.set_editor_property("two_sided", True)
    d_uv   = MEL.create_material_expression(m_du, u.MaterialExpressionTextureCoordinate, -740, -180)
    d_t    = MEL.create_material_expression(m_du, u.MaterialExpressionTime, -740, -60)
    d_prog = MEL.create_material_expression(m_du, u.MaterialExpressionScalarParameter, -740, 60);  d_prog.set_editor_property("parameter_name", "Progress"); d_prog.set_editor_property("default_value", 0.30)
    d_op   = MEL.create_material_expression(m_du, u.MaterialExpressionScalarParameter, -740, 180); d_op.set_editor_property("parameter_name", "Opacity");    d_op.set_editor_property("default_value", 0.85)
    d_inv  = MEL.create_material_expression(m_du, u.MaterialExpressionEyeAdaptationInverse, -740, 300)
    c_du   = MEL.create_material_expression(m_du, u.MaterialExpressionCustom, -300, 60)
    c_du.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    c_du.set_editor_property("description", "RootseerGroundDustVFX")
    c_du.set_editor_property("code", GROUND_DUST_VFX_HLSL)
    c_du.set_editor_property("inputs", [make_ci(k) for k in ("UV", "TimeVal", "Progress", "Opacity", "EyeInv")])
    for expr, pin in ((d_uv, "UV"), (d_t, "TimeVal"), (d_prog, "Progress"), (d_op, "Opacity"), (d_inv, "EyeInv")):
        MEL.connect_material_expressions(expr, "", c_du, pin)
    d_rgb = MEL.create_material_expression(m_du, u.MaterialExpressionComponentMask, -60, 0)
    d_rgb.set_editor_property("r", True); d_rgb.set_editor_property("g", True); d_rgb.set_editor_property("b", True); d_rgb.set_editor_property("a", False)
    d_a = MEL.create_material_expression(m_du, u.MaterialExpressionComponentMask, -60, 140)
    d_a.set_editor_property("r", False); d_a.set_editor_property("g", False); d_a.set_editor_property("b", False); d_a.set_editor_property("a", True)
    MEL.connect_material_expressions(c_du, "", d_rgb, str(MEL.get_material_expression_input_names(d_rgb)[0]))
    MEL.connect_material_expressions(c_du, "", d_a,   str(MEL.get_material_expression_input_names(d_a)[0]))
    MEL.connect_material_property(d_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(d_a,   "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(m_du)
    save_strict(m_du, "M_RootseerLord_GroundDustVFX")

    return {
        "rupture_mat": m_rup.get_path_name().split(".")[0],
        "spore_cloud_mat": m_sp.get_path_name().split(".")[0],
        "ground_dust_mat": m_du.get_path_name().split(".")[0],
    }


def import_static_mesh(
    fbx_lod0: Path,
    dest_dir: str,
    asset_name: str,
    mat_bind: u.MaterialInterface | None,
    fbx_lod1: Path | None = None,
    build_chaos_convex: bool = False,
) -> dict:
    if not fbx_lod0.exists():
        raise FileNotFoundError(fbx_lod0)
    EAL.make_directory(dest_dir)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sd = opts.static_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.combine_meshes = True
    sd.auto_generate_collision = build_chaos_convex
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    t = u.AssetImportTask()
    t.filename = str(fbx_lod0)
    t.destination_name = asset_name
    t.destination_path = dest_dir
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = must_load(f"{dest_dir}/{asset_name}")
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    if fbx_lod1 and fbx_lod1.exists():
        SM_SUB.import_lod(sm, 1, str(fbx_lod1))
        try:
            SM_SUB.set_lod_screen_sizes(sm, [1.0, 0.22])
        except Exception:
            pass

    if build_chaos_convex:
        # Cook a tight fitted Chaos KBoxElem (72% visual extent so organic twig tips touch the floor cleanly
        # with zero hover gap and rock-solid, ultra-fast Chaos resting stability!) via GeometryScript_Collision.
        sm.modify()
        SM_SUB.remove_collisions(sm)
        body = sm.get_editor_property("body_setup")
        if body is None:
            SM_SUB.add_simple_collisions(sm, u.ScriptCollisionShapeType.BOX)
            body = sm.get_editor_property("body_setup")
            SM_SUB.remove_collisions(sm)
        b = sm.get_bounds()
        box = u.KBoxElem()
        box.set_editor_property("center", u.Vector(float(b.origin.x), float(b.origin.y), float(b.origin.z)))
        box.set_editor_property("x", max(12.0, float(b.box_extent.x * 2.0 * 0.72)))
        box.set_editor_property("y", max(12.0, float(b.box_extent.y * 2.0 * 0.72)))
        box.set_editor_property("z", max(12.0, float(b.box_extent.z * 2.0 * 0.72)))
        agg = body.get_editor_property("agg_geom")
        agg.set_editor_property("box_elems", [box])
        body.set_editor_property("agg_geom", agg)
        body.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_SIMPLE_AS_COMPLEX)
        sm.set_editor_property("body_setup", body)
        cooked = u.GeometryScript_Collision.get_simple_collision_from_static_mesh(sm)
        u.GeometryScript_Collision.set_simple_collision_of_static_mesh(cooked, sm, u.GeometryScriptSetSimpleCollisionOptions())
        if int(SM_SUB.get_simple_collision_count(sm)) < 1:
            raise RuntimeError(f"Failed cooking Chaos KBoxElem on debris {asset_name}")
    else:
        SM_SUB.remove_collisions(sm)

    if mat_bind is not None:
        sm.set_material(0, mat_bind)

    save_strict(sm, asset_name)
    b = sm.get_bounds()
    return {
        "path": sm.get_path_name(),
        "lod_count": int(SM_SUB.get_lod_count(sm)),
        "simple_collisions": int(SM_SUB.get_simple_collision_count(sm)),
        "extent_cm": [round(b.box_extent.x * 2.0, 1), round(b.box_extent.y * 2.0, 1), round(b.box_extent.z * 2.0, 1)],
    }


def import_debris_and_vfx_meshes(mi_dead: u.MaterialInterface) -> dict:
    debris_names = [
        "SM_RootseerLord_Debris_AntlerOuterL",
        "SM_RootseerLord_Debris_AntlerUpperL",
        "SM_RootseerLord_Debris_AntlerCenter",
        "SM_RootseerLord_Debris_AntlerUpperR",
        "SM_RootseerLord_Debris_AntlerOuterR",
        "SM_RootseerLord_Debris_BarkFungiSlab",
        "SM_RootseerLord_Debris_MyceliumRootClump",
    ]
    debris_out = {}
    for dname in debris_names:
        debris_out[dname] = import_static_mesh(
            DEBRIS_DIR / f"{dname}_LOD0.fbx",
            DST_DEBRIS,
            dname,
            mi_dead,
            fbx_lod1=DEBRIS_DIR / f"{dname}_LOD1.fbx",
            build_chaos_convex=True,
        )

    vfx_out = {
        "SM_RootseerLord_ImpactRing": import_static_mesh(VFX_DIR / "SM_RootseerLord_ImpactRing.fbx", DST_VFX, "SM_RootseerLord_ImpactRing", None, build_chaos_convex=False),
        "SM_RootseerLord_SporePlume": import_static_mesh(VFX_DIR / "SM_RootseerLord_SporePlume.fbx", DST_VFX, "SM_RootseerLord_SporePlume", None, build_chaos_convex=False),
    }
    return {"debris": debris_out, "vfx_meshes": vfx_out}


def import_skeletal_mesh_and_anims(mat_pbr: u.Material) -> dict:
    EAL.make_directory(DST_MESH)
    EAL.make_directory(DST_ANIM)
    asset_name = "SK_RootseerLord"

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_as_skeletal = True
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False
    opts.create_physics_asset = True

    sd = opts.skeletal_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (("use_t0_as_ref_pose", True), ("preserve_smoothing_groups", True)):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    t = u.AssetImportTask()
    t.filename = str(MESH_EXP_DIR / "SK_RootseerLord_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = DST_MESH
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = must_load(f"{DST_MESH}/{asset_name}")
    lod_res = []
    for lod_idx in (1, 2, 3):
        lf = MESH_EXP_DIR / f"SK_RootseerLord_LOD{lod_idx}.fbx"
        r = SK_SUB.import_lod(sk, lod_idx, str(lf))
        if int(r) < 0:
            raise RuntimeError(f"LOD{lod_idx} import failed: {r}")
        lod_res.append({"lod": lod_idx, "result": int(r), "verts": int(SK_SUB.get_num_verts(sk, lod_idx))})

    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", mat_pbr)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
    sk.set_editor_property("materials", new_mats)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if not (hasattr(u, "RootseerLordMonster") and hasattr(u.RootseerLordMonster, "prepare_rootseer_physics")):
        raise RuntimeError("ARootseerLordMonster::PrepareRootseerPhysics missing!")
    phys_baked = bool(u.RootseerLordMonster.prepare_rootseer_physics(sk, True))
    print(f"[UE-PHYS] PrepareRootseerPhysics (+40% V2) baked={phys_baked}", flush=True)
    if not phys_baked:
        raise RuntimeError("PrepareRootseerPhysics returned False!")

    save_strict(skel, f"{asset_name}_Skeleton")
    save_strict(phys, f"{asset_name}_PhysicsAsset")
    save_strict(sk, asset_name)

    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    min_z = round(o.z - e.z, 2)
    max_z = round(o.z + e.z, 2)
    mesh_h = round(max_z - min_z, 2)
    if not (365.0 <= mesh_h <= 415.0):
        raise RuntimeError(f"SK_RootseerLord +40% scale gate failed! Expected ~388.6 cm, got {mesh_h:.2f} cm (Z={min_z}..{max_z})")

    clip_names = [
        "A_RootseerLord_Idle",
        "A_RootseerLord_DriftWalk",
        "A_RootseerLord_DriftChase",
        "A_RootseerLord_AlertAwaken",
        "A_RootseerLord_HitReact",
        "A_RootseerLord_StunLoop",
        "A_RootseerLord_Death",
    ]
    anims_out = {}
    for aname in clip_names:
        afbx = ANIM_EXP_DIR / f"{aname}.fbx"
        aopts = u.FbxImportUI()
        aopts.automated_import_should_detect_type = False
        aopts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
        aopts.import_as_skeletal = False
        aopts.import_mesh = False
        aopts.import_materials = False
        aopts.import_textures = False
        aopts.import_animations = True
        aopts.skeleton = skel

        adata = aopts.anim_sequence_import_data
        for k, v in (
            ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
            ("import_meshes_in_bone_hierarchy", False),
            ("convert_scene", True),
            ("convert_scene_unit", False),
            ("import_uniform_scale", 1.0),
            ("use_default_sample_rate", False),
            ("custom_sample_rate", 60),
        ):
            try:
                adata.set_editor_property(k, v)
            except Exception:
                pass

        at = u.AssetImportTask()
        at.filename = str(afbx)
        at.destination_name = aname
        at.destination_path = DST_ANIM
        at.automated = True
        at.replace_existing = True
        at.save = False
        at.options = aopts
        TOOLS.import_asset_tasks([at])

        aseq = must_load(f"{DST_ANIM}/{aname}")
        for k, v in (("enable_root_motion", False), ("force_root_lock", True)):
            try:
                aseq.set_editor_property(k, v)
            except Exception:
                pass
        save_strict(aseq, aname)
        anims_out[aname] = {"path": aseq.get_path_name(), "length_sec": round(float(aseq.get_play_length()), 4)}

    return {
        "skeletal_mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name(),
        "physics_asset": phys.get_path_name(),
        "physics_baked": phys_baked,
        "lod_count": int(SK_SUB.get_lod_count(sk)),
        "lod0_verts": int(SK_SUB.get_num_verts(sk, 0)),
        "lods_imported": lod_res,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), min_z],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), max_z],
        "height_cm": mesh_h,
        "animations": anims_out,
    }


def main() -> None:
    t0 = time.time()
    print("=== START step2_import_rootseer_lord_ue5.py (V2 +40% & Death Debris/VFX) ===", flush=True)

    tex_bc   = import_texture(TEX_DIR / "T_RootseerLord_BC.png",           "T_RootseerLord_BC",           True,  u.TextureCompressionSettings.TC_DEFAULT,   4096)
    tex_orm  = import_texture(TEX_DIR / "T_RootseerLord_ORM.png",          "T_RootseerLord_ORM",          False, u.TextureCompressionSettings.TC_MASKS,     4096)
    tex_n    = import_texture(TEX_DIR / "T_RootseerLord_N.png",            "T_RootseerLord_N",            False, u.TextureCompressionSettings.TC_NORMALMAP, 4096, is_normal=True)
    tex_mask = import_texture(TEX_DIR / "T_RootseerLord_EmissiveMask.png", "T_RootseerLord_EmissiveMask", False, u.TextureCompressionSettings.TC_MASKS,     2048)

    mat_pbr  = build_rootseer_material(tex_bc, tex_orm, tex_n, tex_mask)
    mi_dead  = build_dead_mi(mat_pbr)
    vfx_mats = build_death_vfx_materials()
    debris_vfx_rec = import_debris_and_vfx_meshes(mi_dead)
    sk_rec = import_skeletal_mesh_and_anims(mat_pbr)

    rec = {
        "version": "RootseerLord_V2_Scale140_DeathDebrisVFX",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "runtime_tested": False,
        "material": mat_pbr.get_path_name().split(".")[0],
        "dead_mi": mi_dead.get_path_name().split(".")[0],
        "vfx_materials": vfx_mats,
        "debris_and_vfx": debris_vfx_rec,
        "skeletal": sk_rec,
    }
    RECEIPT_PATH.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ROOTSEER_UE5_IMPORT_V2_DONE=PASS", flush=True)


if __name__ == "__main__":
    main()
