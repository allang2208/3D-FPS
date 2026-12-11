"""UE 5.8 Headless (-NullRHI) Asset, Material, 4-LOD SkeletalMesh & 6x 60fps AnimSequence Importer
for QuarryCavern Boss 「共生心脏 (SymbioticHeart / SK_SymbioticHeart)」.

Imports into permanent AlwaysCook /Game/Monsters/MineZombies/SymbioticHeart/:
  - Textures/T_SymbioticHeart_BoneLegs_{BC,ORM,N,Emissive} (2048px streaming; Upper reuses SymbioticAltar = +0 MB VRAM!)
  - Materials/M_SymbioticHeart_Upper                       (SM6 Opaque, SkeletalMesh, always-on lub-dub arterial + crystal glow)
  - Materials/M_SymbioticHeart_BoneLegs                    (SM6 Opaque, SkeletalMesh, 3D BVH AO + synchronized lub-dub pulse)
  - Meshes/SK_SymbioticHeart                               (4 explicit skeletal LODs: 85.3k / 40.9k / 18.8k / 8.5k tris,
                                                            26-bone SK_SymbioticHeart_Skeleton, SK_SymbioticHeart_PhysicsAsset)
  - Animations/A_SymbioticHeart_{Idle,Walk,HitReact,StunLoop,Knockdown,GetUp} (6x 60fps non-linear clips)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

MON_SRC      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart")
TEX_DIR      = MON_SRC / "Textures"
MESH_EXP_DIR = MON_SRC / "Exports" / "Mesh"
PROP_EXP_DIR = MON_SRC / "Exports" / "Props"
DEATH_EXP_DIR = MON_SRC / "Exports" / "DeathParts"
ANIM_EXP_DIR = MON_SRC / "Exports" / "Animations"
AUDIO_EXP_DIR = MON_SRC / "Audio" / "Master"
RECEIPT_PATH = MON_SRC / "ue5_symbiotic_heart_import_receipt.json"

DEST_ROOT    = "/Game/Monsters/MineZombies/SymbioticHeart"
DST_TEX      = f"{DEST_ROOT}/Textures"
DST_MAT      = f"{DEST_ROOT}/Materials"
DST_MESH     = f"{DEST_ROOT}/Meshes"
DST_PROP     = f"{DEST_ROOT}/Props"
DST_DEATH    = f"{DEST_ROOT}/DeathParts"
DST_ANIM     = f"{DEST_ROOT}/Animations"
DST_AUDIO    = f"{DEST_ROOT}/Audio"

# Reused existing calibrated 2K textures for Slot 0 (Upper Altar) -> +0 MB extra VRAM!
UPPER_TEX_DIR = "/Game/Dungeons/UniversalEvents/MineEvents/Textures"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
MEL    = u.MaterialEditingLibrary
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem) or u.new_object(u.SkeletalMeshEditorSubsystem)
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)

UPPER_HEARTBEAT_EMISSIVE_HLSL = r'''
// Always-on physiological lub-dub arterial blood surge + phase-lagged (+0.09s) sapphire crystal resonance
// on SK_SymbioticHeart Upper Altar (synced with USymbioticHeartAnimInstance HeartbeatBpm & HeartbeatActive).
float active = saturate(HeartbeatActive);
float period = 60.0 / clamp(HeartbeatBpm, 30.0, 170.0);

float phHeart = frac(TimeVal / period);
float lub = exp(-pow((phHeart - 0.14) / 0.055, 2.0));
float dub = 0.62 * exp(-pow((phHeart - 0.34) / 0.048, 2.0));
float heartBeat = saturate(lub + dub);

float phCrys = frac((TimeVal - 0.09) / period);
float crysLub = exp(-pow((phCrys - 0.14) / 0.085, 2.0));
float crysDub = 0.55 * exp(-pow((phCrys - 0.34) / 0.075, 2.0));
float crysBeat = saturate(crysLub + crysDub);

// Derive sapphire crystal vs arterial crimson masks directly from EmissiveTex chroma (zero bleed on rock/bone/cloth)
float cMask = saturate((EmissiveTex.b - EmissiveTex.r - 0.08) * 3.5);
float fMask = saturate((EmissiveTex.r - EmissiveTex.b - 0.08) * 3.5);

float3 crysTex = float3(EmissiveTex.r * 0.24, EmissiveTex.g * 0.64, EmissiveTex.b * 1.18);
float3 crysBase = float3(0.06, 0.28, 0.92) * saturate(BaseCol.b * 2.1);
float crysStrength = lerp(0.10, 0.54 + 0.90 * crysBeat, active);
float3 crysGlow = (crysTex * 0.85 + crysBase * 0.32) * (cMask * crysStrength);

float3 arteryCol = float3(0.95, 0.07, 0.10) * (0.24 + 1.05 * heartBeat);
float3 arteryTex = float3(EmissiveTex.r * 1.12, EmissiveTex.g * 0.10, EmissiveTex.b * 0.12);
float3 fleshGlow = (arteryCol * 0.44 + arteryTex * 0.58 * (0.30 + 0.98 * heartBeat)) * (fMask * active);

return crysGlow + fleshGlow;
'''

LEGS_ALBEDO_AO_HLSL = r'''
// Applies real 16-ray 3D BVH crevice AO (VertexColor.R) + convex bone/crystal edge highlight (VertexColor.G)
float ao = lerp(0.24, 1.06, pow(saturate(BvhAO), 1.35));
float edge = saturate(EdgeWear) * 0.14;
return BaseCol * (ao + edge);
'''

LEGS_HEARTBEAT_EMISSIVE_HLSL = r'''
// Synchronized lub-dub arterial blood surge along leg sinews + phase-lagged knee/ankle sapphire crystal glow
float active = saturate(HeartbeatActive);
float period = 60.0 / clamp(HeartbeatBpm, 30.0, 170.0);

float phHeart = frac(TimeVal / period);
float lub = exp(-pow((phHeart - 0.14) / 0.055, 2.0));
float dub = 0.62 * exp(-pow((phHeart - 0.34) / 0.048, 2.0));
float heartBeat = saturate(lub + dub);

float phCrys = frac((TimeVal - 0.09) / period);
float crysBeat = saturate(exp(-pow((phCrys - 0.14) / 0.085, 2.0)) + 0.55 * exp(-pow((phCrys - 0.34) / 0.075, 2.0)));

float cMask = saturate((EmissiveTex.b - EmissiveTex.r - 0.08) * 3.5);
float fMask = saturate((EmissiveTex.r - EmissiveTex.b - 0.08) * 3.5);

float edgeBoost = 0.65 + 0.85 * saturate(EdgeWear);
float3 crysGlow = EmissiveTex * (cMask * edgeBoost * lerp(0.10, 0.58 + 0.85 * crysBeat, active));
float3 fleshGlow = float3(EmissiveTex.r * 1.15, EmissiveTex.g * 0.08, EmissiveTex.b * 0.12) * (fMask * (0.28 + 1.00 * heartBeat) * active);
return crysGlow + fleshGlow;
'''


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing required UE asset: {path}")
    return a


def save_strict(asset, label: str):
    if not asset or not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving {label}")
    print(f"[UE-SAVED] {label:42s} -> {asset.get_path_name()}", flush=True)


def make_ci(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, comp: u.TextureCompressionSettings, is_normal: bool = False) -> u.Texture2D:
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
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    save_strict(tex, asset_name)
    return tex


def build_upper_material() -> u.Material:
    EAL.make_directory(DST_MAT)
    name = "M_SymbioticHeart_Upper"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    tex_bc  = must_load(f"{UPPER_TEX_DIR}/T_CAV_SymbioticAltar_BC")
    tex_orm = must_load(f"{UPPER_TEX_DIR}/T_CAV_SymbioticAltar_ORM")
    tex_n   = must_load(f"{UPPER_TEX_DIR}/T_CAV_SymbioticAltar_N")
    tex_em  = must_load(f"{UPPER_TEX_DIR}/T_CAV_SymbioticAltar_Emissive")

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, -300); n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, -20);  n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, 240);  n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -720, 520);  n_em.texture = tex_em; n_em.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -720, 820)
    n_act  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 960); n_act.set_editor_property("parameter_name", "HeartbeatActive"); n_act.set_editor_property("default_value", 1.0)
    n_bpm  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -720, 1100); n_bpm.set_editor_property("parameter_name", "HeartbeatBpm"); n_bpm.set_editor_property("default_value", 62.0)

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -300, 0)
    n_r_clamp.set_editor_property("min_default", 0.08); n_r_clamp.set_editor_property("max_default", 0.92)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_em_c = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, 560)
    n_em_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em_c.set_editor_property("description", "SymbioticHeartUpperPulse")
    n_em_c.set_editor_property("code", UPPER_HEARTBEAT_EMISSIVE_HLSL)
    n_em_c.set_editor_property("inputs", [make_ci("EmissiveTex"), make_ci("BaseCol"), make_ci("TimeVal"), make_ci("HeartbeatActive"), make_ci("HeartbeatBpm")])
    MEL.connect_material_expressions(n_em, "RGB", n_em_c, "EmissiveTex")
    MEL.connect_material_expressions(n_bc, "RGB", n_em_c, "BaseCol")
    MEL.connect_material_expressions(n_time, "", n_em_c, "TimeVal")
    MEL.connect_material_expressions(n_act, "", n_em_c, "HeartbeatActive")
    MEL.connect_material_expressions(n_bpm, "", n_em_c, "HeartbeatBpm")

    MEL.connect_material_property(n_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em_c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def build_bone_legs_material(tex_bc, tex_orm, tex_n, tex_em) -> u.Material:
    EAL.make_directory(DST_MAT)
    name = "M_SymbioticHeart_BoneLegs"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, -320); n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, -20);  n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 240);  n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 520);  n_em.texture = tex_em; n_em.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_vc   = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -740, 800)
    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -740, 960)
    n_act  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -740, 1100); n_act.set_editor_property("parameter_name", "HeartbeatActive"); n_act.set_editor_property("default_value", 1.0)
    n_bpm  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -740, 1240); n_bpm.set_editor_property("parameter_name", "HeartbeatBpm"); n_bpm.set_editor_property("default_value", 62.0)

    n_albedo = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, -300)
    n_albedo.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_albedo.set_editor_property("description", "SymbioticBoneLegsBvhAO")
    n_albedo.set_editor_property("code", LEGS_ALBEDO_AO_HLSL)
    n_albedo.set_editor_property("inputs", [make_ci("BaseCol"), make_ci("BvhAO"), make_ci("EdgeWear")])
    MEL.connect_material_expressions(n_bc, "RGB", n_albedo, "BaseCol")
    MEL.connect_material_expressions(n_vc, "R", n_albedo, "BvhAO")
    MEL.connect_material_expressions(n_vc, "G", n_albedo, "EdgeWear")

    n_ao_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -300, 120)
    MEL.connect_material_expressions(n_orm, "R", n_ao_mul, "A")
    MEL.connect_material_expressions(n_vc, "R", n_ao_mul, "B")

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -300, 0)
    n_r_clamp.set_editor_property("min_default", 0.06); n_r_clamp.set_editor_property("max_default", 0.92)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_em_c = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, 560)
    n_em_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em_c.set_editor_property("description", "SymbioticLegsHeartbeatGlow")
    n_em_c.set_editor_property("code", LEGS_HEARTBEAT_EMISSIVE_HLSL)
    n_em_c.set_editor_property("inputs", [make_ci("EmissiveTex"), make_ci("EdgeWear"), make_ci("TimeVal"), make_ci("HeartbeatActive"), make_ci("HeartbeatBpm")])
    MEL.connect_material_expressions(n_em, "RGB", n_em_c, "EmissiveTex")
    MEL.connect_material_expressions(n_vc, "G", n_em_c, "EdgeWear")
    MEL.connect_material_expressions(n_time, "", n_em_c, "TimeVal")
    MEL.connect_material_expressions(n_act, "", n_em_c, "HeartbeatActive")
    MEL.connect_material_expressions(n_bpm, "", n_em_c, "HeartbeatBpm")

    MEL.connect_material_property(n_albedo, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_ao_mul, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em_c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


METEOR_EMISSIVE_HLSL = r'''
// Pulsing arcane sapphire crystal glow + subtle symbiotic arterial crimson throb on CrystalMeteor & BasaltChunks
float pulse = 0.72 + 0.38 * sin(TimeVal * 5.2);
float cMask = saturate((EmissiveTex.b - EmissiveTex.r - 0.05) * 3.5);
float vMask = saturate((EmissiveTex.r - EmissiveTex.b - 0.05) * 3.5);
float edgeBoost = 0.75 + 0.90 * saturate(EdgeWear);
float3 crys = EmissiveTex * (cMask * edgeBoost * (1.35 + 0.65 * pulse));
float3 vein = float3(EmissiveTex.r * 1.25, EmissiveTex.g * 0.12, EmissiveTex.b * 0.14) * (vMask * (0.65 + 0.85 * pulse));
return (crys + vein) * EmissiveBoost;
'''


def build_crystal_meteor_material(tex_bc, tex_orm, tex_n, tex_em) -> u.Material:
    EAL.make_directory(DST_MAT)
    name = "M_SymbioticHeart_CrystalMeteor"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_static_lighting", False)

    n_bc  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, -320); n_bc.texture = tex_bc; n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR
    n_orm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, -20);  n_orm.texture = tex_orm; n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS
    n_nrm = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 240);  n_nrm.texture = tex_n; n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL
    n_em  = MEL.create_material_expression(mat, u.MaterialExpressionTextureSample, -740, 520);  n_em.texture = tex_em; n_em.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_vc   = MEL.create_material_expression(mat, u.MaterialExpressionVertexColor, -740, 800)
    n_time = MEL.create_material_expression(mat, u.MaterialExpressionTime, -740, 960)
    n_bst  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -740, 1100); n_bst.set_editor_property("parameter_name", "EmissiveBoost"); n_bst.set_editor_property("default_value", 1.85)

    n_albedo = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, -300)
    n_albedo.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_albedo.set_editor_property("description", "CrystalMeteorBvhAO")
    n_albedo.set_editor_property("code", LEGS_ALBEDO_AO_HLSL)
    n_albedo.set_editor_property("inputs", [make_ci("BaseCol"), make_ci("BvhAO"), make_ci("EdgeWear")])
    MEL.connect_material_expressions(n_bc, "RGB", n_albedo, "BaseCol")
    MEL.connect_material_expressions(n_vc, "R", n_albedo, "BvhAO")
    MEL.connect_material_expressions(n_vc, "G", n_albedo, "EdgeWear")

    n_ao_mul = MEL.create_material_expression(mat, u.MaterialExpressionMultiply, -300, 120)
    MEL.connect_material_expressions(n_orm, "R", n_ao_mul, "A")
    MEL.connect_material_expressions(n_vc, "R", n_ao_mul, "B")

    n_r_clamp = MEL.create_material_expression(mat, u.MaterialExpressionClamp, -300, 0)
    n_r_clamp.set_editor_property("min_default", 0.05); n_r_clamp.set_editor_property("max_default", 0.94)
    MEL.connect_material_expressions(n_orm, "G", n_r_clamp, "")

    n_em_c = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -280, 560)
    n_em_c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    n_em_c.set_editor_property("description", "CrystalMeteorEmissivePulse")
    n_em_c.set_editor_property("code", METEOR_EMISSIVE_HLSL)
    n_em_c.set_editor_property("inputs", [make_ci("EmissiveTex"), make_ci("EdgeWear"), make_ci("TimeVal"), make_ci("EmissiveBoost")])
    MEL.connect_material_expressions(n_em, "RGB", n_em_c, "EmissiveTex")
    MEL.connect_material_expressions(n_vc, "G", n_em_c, "EdgeWear")
    MEL.connect_material_expressions(n_time, "", n_em_c, "TimeVal")
    MEL.connect_material_expressions(n_bst, "", n_em_c, "EmissiveBoost")

    MEL.connect_material_property(n_albedo, "", u.MaterialProperty.MP_BASE_COLOR)
    MEL.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    MEL.connect_material_property(n_r_clamp, "", u.MaterialProperty.MP_ROUGHNESS)
    MEL.connect_material_property(n_ao_mul, "", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    MEL.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)
    MEL.connect_material_property(n_em_c, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


RESONANCE_WAVE_HLSL = r'''
// Exact M_ForemanRallyWave expanding concentric shockwave shader structure (reuses T_VFX_Noise_01, +0 MB textures),
// re-colored for Boss 「共生心脏」 Heart Resonance: alternating Arterial Blood-Crimson & Electric Ice-Sapphire rings!
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

float2 nUV1 = float2(uAng * 3.0 + WaveTime * 0.16, r * 2.2 - WaveTime * 0.72);
float2 nUV2 = float2(uAng * 6.0 - WaveTime * 0.24, r * 3.8 - WaveTime * 1.02);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float turb = (n1 * 0.65 + n2 * 0.35 - 0.5);

float rW = r + turb * 0.032;

// Exact 4 concentric bands from M_ForemanRallyWave
float outerBand = exp(-pow((rW - 0.85) / 0.058, 2.0));
float midBand   = exp(-pow((rW - 0.71) / 0.046, 2.0));
float innerBand = exp(-pow((rW - 0.57) / 0.044, 2.0)) * 0.84;
float echoBand  = exp(-pow((rW - 0.44) / 0.036, 2.0)) * 0.54;

float wash = smoothstep(0.28, 0.55, r) * (1.0 - smoothstep(0.84, 0.97, r)) * (0.16 + 0.11 * n1);
float streak = 0.84 + 0.28 * sin(ang * 12.0 + WaveTime * 3.4 + n1 * 3.14);

float borderClip = 1.0 - smoothstep(0.91, 0.995, r);
float centerClip = smoothstep(0.06, 0.18, r);

// Symbiotic Heart Recolor: Arterial Blood-Crimson + Electric Sapphire-Cyan + Deep Crimson-Violet Wash!
float3 crimsonCol  = float3(2.05, 0.07, 0.26);
float3 sapphireCol = float3(0.18, 0.96, 2.35);
float3 washCol     = float3(0.62, 0.14, 0.76);

float w1 = (outerBand + innerBand) * streak;
float w2 = (midBand + echoBand) * (0.90 + 0.16 * n2);

float3 col = crimsonCol * w1 + sapphireCol * w2 + washCol * wash;
float peak = max(w1, w2);
float alpha = saturate(w1 * 0.88 + w2 * 0.84 + wash * 0.56) * borderClip * centerClip;

float fadeIn  = smoothstep(0.0, 0.08, Progress);
float fadeOut = 1.0 - smoothstep(0.58, 1.0, Progress);
alpha *= fadeIn * fadeOut * OpacityScale;

col /= max(0.35, peak + wash + 0.15);
col *= (1.18 + 0.48 * peak);
return float4(col, saturate(alpha));
'''


METEOR_SIGIL_HLSL = r'''
// Symbiotic Heart Falling Crystal Meteor Ground Warning Sigil (ArcaneCirclesV3 Standard — reuses T_Construct_PurpleSigil_2K!)
// Royal Sapphire-Amethyst astrolabe + 32 calligraphic runes + crisp outer exact impact perimeter ring + pre-impact surge!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

// Fast crisp unfold (0.45 -> 1.0 over first 30% of fall time so players read exact impact boundary immediately!)
float expand = lerp(0.45, 1.0, smoothstep(0.0, 0.30, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.115, 0.135, rn);
float outerClip   = step(rn, 0.996) * (1.0 - smoothstep(0.980, 0.996, rn));
float validMask   = centerClear * outerClip;

// Three independent counter-rotating arcane rings
float aOut  =  Time * 0.42;
float aRune = -Time * 0.68;
float aIn   =  Time * 0.84;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

float coreOut  = texOut.r;
float coreRune = texRune.g;
float coreIn   = texIn.b;
// Crisp exact impact-radius boundary ring (r ~ 0.955) + inward-shrinking countdown target ring!
float borderRing = exp(-pow((rn - 0.958) / 0.022, 2.0)) * 0.95;
float countR = lerp(0.95, 0.16, prog);
float countRing = exp(-pow((rn - countR) / 0.026, 2.0)) * (0.55 + 0.55 * prog);

float coreMask = saturate(max(max(max(coreOut, coreRune), coreIn), max(borderRing, countRing)));
float glowMask = saturate(texOut.a * mOut + texRune.a * mRune + texIn.a * mIn + borderRing * 0.55);

float wave1 = pow(saturate(0.5 + 0.5 * cos(ang * 6.0 - Time * 4.2)), 3.2);
float flow = 1.0 + wave1 * 0.52 + pulse * 0.95;

// Royal Sapphire-Violet -> Electric Amethyst -> Pre-impact Crimson-Lavender Surge!
float3 cDeepIndigo = float3(0.24, 0.14, 0.98);
float3 cRoyalPurp  = float3(0.58, 0.16, 1.00);
float3 cIceSapph   = float3(0.20, 0.76, 1.00);
float3 cWarnCrim   = float3(1.00, 0.16, 0.42);
float3 cHotCore    = float3(0.96, 0.88, 1.00);

float3 colOuter = lerp(cRoyalPurp, cWarnCrim, smoothstep(0.55, 1.0, prog) * 0.72);
float3 colRunes = lerp(cDeepIndigo, cIceSapph, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.8));
float3 colInner = lerp(cRoyalPurp, cWarnCrim, 0.35 + 0.65 * prog);

float wSum = max(0.001, coreOut + coreRune + coreIn + borderRing + countRing);
float3 strokeCol = (colOuter * (coreOut + borderRing) + colRunes * coreRune + colInner * (coreIn + countRing)) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.70 + mIn * 0.35);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.15) * (0.42 + 0.38 * prog));
float3 finalCol  = lerp(auraCol * 1.12, hotStroke * 1.48, saturate(coreMask * 1.35));

float expGuard = clamp(EyeInv.x, 0.38, 1.45);
float gain = (1.55 + 1.95 * prog + 1.25 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.44) * validMask;
float alpha = saturate((coreMask * 0.92 + glowMask * 0.38) * validMask * Fade);
return float4(finalCol * gain * combined * Fade, alpha);
'''

RESONANCE_SIGIL_HLSL = r'''
// Symbiotic Heart Resonance Ground Arena Magic Circle (ArcaneCirclesV3 Standard — reuses T_Construct_PurpleSigil_2K!)
// 1:1 exact match to Heart Resonance 680 cm radius: Arterial Blood-Crimson & Electric Sapphire sacred array + 142 BPM pulse!
float2 p = (UV - 0.5) * 2.0;
float ang = atan2(p.y, p.x);
float prog = saturate(Progress);
float pulse = saturate(PulseFlash);

float expand = lerp(0.30, 1.0, smoothstep(0.0, 0.50, prog));
float2 pExp = p / max(0.08, expand);
float rn = length(pExp);

float centerClear = smoothstep(0.115, 0.135, rn);
float outerClip   = step(rn, 0.996) * (1.0 - smoothstep(0.980, 0.996, rn));
float validMask   = centerClear * outerClip;

float aOut  =  Time * 0.22;
float aRune = -Time * 0.36;
float aIn   =  Time * 0.52;

float cO = cos(aOut),  sO = sin(aOut);
float cR = cos(aRune), sR = sin(aRune);
float cI = cos(aIn),   sI = sin(aIn);

float2 uvOut  = 0.5 + 0.5 * float2(pExp.x * cO - pExp.y * sO, pExp.x * sO + pExp.y * cO);
float2 uvRune = 0.5 + 0.5 * float2(pExp.x * cR - pExp.y * sR, pExp.x * sR + pExp.y * cR);
float2 uvIn   = 0.5 + 0.5 * float2(pExp.x * cI - pExp.y * sI, pExp.x * sI + pExp.y * cI);

float4 texOut  = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvOut);
float4 texRune = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvRune);
float4 texIn   = Texture2DSample(ArcaneTex, ArcaneTexSampler, uvIn);

float mIn   = 1.0 - smoothstep(0.557, 0.573, rn);
float mOut  = smoothstep(0.777, 0.793, rn);
float mRune = smoothstep(0.557, 0.573, rn) * (1.0 - smoothstep(0.777, 0.793, rn));

float coreOut  = texOut.r;
float coreRune = texRune.g;
float coreIn   = texIn.b;
// Razor-clear outer danger boundary ring at exact r=0.962 (680 cm Resonance hit edge!)
float borderRing = exp(-pow((rn - 0.962) / 0.018, 2.0)) * (0.90 + 0.45 * pulse);

float coreMask = saturate(max(max(max(coreOut, coreRune), coreIn), borderRing));
float glowMask = saturate(texOut.a * mOut + texRune.a * mRune + texIn.a * mIn + borderRing * 0.50);

float beatWave = pow(saturate(0.5 + 0.5 * cos(ang * 8.0 - Time * 3.8)), 3.2);
float flow = 1.0 + beatWave * 0.45 + pulse * 1.25;

// Symbiotic Heart Resonance Palette: Arterial Crimson-Magenta outer + Electric Sapphire-Violet runes!
float3 cArteryRed  = float3(1.15, 0.07, 0.24);
float3 cRoyalMag   = float3(0.86, 0.14, 0.88);
float3 cSapphire   = float3(0.16, 0.74, 1.15);
float3 cHotCore    = float3(1.00, 0.84, 0.92);

float3 colOuter = lerp(cArteryRed, cRoyalMag, 0.35 + 0.45 * pulse);
float3 colRunes = lerp(cSapphire, cRoyalMag, 0.5 + 0.5 * cos(ang * 4.0 + Time * 2.4));
float3 colInner = lerp(cArteryRed, cSapphire, 0.35 + 0.35 * sin(Time * 4.0));

float wSum = max(0.001, coreOut + coreRune + coreIn + borderRing);
float3 strokeCol = (colOuter * (coreOut + borderRing) + colRunes * coreRune + colInner * coreIn) / wSum;
float3 auraCol   = lerp(colOuter, colRunes, mRune * 0.70 + mIn * 0.40);

float3 hotStroke = lerp(strokeCol, cHotCore, pow(coreMask, 1.10) * (0.38 + 0.42 * pulse));
float3 finalCol  = lerp(auraCol * 1.10, hotStroke * 1.45, saturate(coreMask * 1.35));

float expGuard = clamp(EyeInv.x, 0.36, 1.42);
float gain = (1.50 + 1.45 * prog + 1.65 * pulse) * flow * expGuard;
float combined = saturate(coreMask * 0.95 + glowMask * 0.42) * validMask;
float alpha = saturate((coreMask * 0.90 + glowMask * 0.35) * validMask * Fade);
return float4(finalCol * gain * combined * Fade, alpha);
'''


def build_arcane_sigil_material(name: str, hlsl_code: str, desc: str) -> u.Material:
    """Builds an ArcaneCirclesV3-grade additive floor magic circle reusing T_Construct_PurpleSigil_2K (+0 MB VRAM!)."""
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    try:
        mat.set_editor_property("enable_responsive_aa", True)
    except Exception:
        pass

    tex_sigil = must_load("/Game/Monsters/MineZombies/MagicCrystalConstruct/Textures/T_Construct_PurpleSigil_2K")

    e_uv   = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -840, -260)
    e_t    = MEL.create_material_expression(mat, u.MaterialExpressionTime, -840, -160)
    e_prog = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -840, -60)
    e_prog.set_editor_property("parameter_name", "Progress"); e_prog.set_editor_property("default_value", 1.0)
    e_fade = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -840, 40)
    e_fade.set_editor_property("parameter_name", "Fade"); e_fade.set_editor_property("default_value", 1.0)
    e_pls  = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -840, 140)
    e_pls.set_editor_property("parameter_name", "PulseFlash"); e_pls.set_editor_property("default_value", 0.0)
    e_eye  = MEL.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -840, 240)
    e_tex  = MEL.create_material_expression(mat, u.MaterialExpressionTextureObject, -840, 340)
    e_tex.set_editor_property("texture", tex_sigil)

    cust = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -320, 40)
    cust.set_editor_property("description", desc)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("code", hlsl_code)
    cust.set_editor_property("inputs", [make_ci(n) for n in ("UV", "Time", "Progress", "Fade", "PulseFlash", "EyeInv", "ArcaneTex")])

    MEL.connect_material_expressions(e_uv, "", cust, "UV")
    MEL.connect_material_expressions(e_t, "", cust, "Time")
    MEL.connect_material_expressions(e_prog, "", cust, "Progress")
    MEL.connect_material_expressions(e_fade, "", cust, "Fade")
    MEL.connect_material_expressions(e_pls, "", cust, "PulseFlash")
    MEL.connect_material_expressions(e_eye, "", cust, "EyeInv")
    MEL.connect_material_expressions(e_tex, "", cust, "ArcaneTex")

    m_rgb = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -60, -20)
    m_rgb.set_editor_property("r", True); m_rgb.set_editor_property("g", True); m_rgb.set_editor_property("b", True); m_rgb.set_editor_property("a", False)
    m_a = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, -60, 120)
    m_a.set_editor_property("r", False); m_a.set_editor_property("g", False); m_a.set_editor_property("b", False); m_a.set_editor_property("a", True)
    MEL.connect_material_expressions(cust, "", m_rgb, str(MEL.get_material_expression_input_names(m_rgb)[0]))
    MEL.connect_material_expressions(cust, "", m_a, str(MEL.get_material_expression_input_names(m_a)[0]))

    MEL.connect_material_property(m_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(m_a, "", u.MaterialProperty.MP_OPACITY)
    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def build_resonance_wave_material() -> u.Material:
    EAL.make_directory(DST_MAT)
    name = "M_SymbioticHeart_ResonanceWave"
    full = f"{DST_MAT}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
        MEL.delete_all_material_expressions(mat)
    else:
        mat = TOOLS.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)

    tex_noise = must_load("/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01")

    uv = MEL.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -650, -180)
    progress = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -650, -60)
    progress.set_editor_property("parameter_name", "Progress"); progress.set_editor_property("default_value", 0.45)
    wtime = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -650, 40)
    wtime.set_editor_property("parameter_name", "WaveTime"); wtime.set_editor_property("default_value", 0.45)
    op_scale = MEL.create_material_expression(mat, u.MaterialExpressionScalarParameter, -650, 140)
    op_scale.set_editor_property("parameter_name", "OpacityScale"); op_scale.set_editor_property("default_value", 0.68)
    noise_obj = MEL.create_material_expression(mat, u.MaterialExpressionTextureObject, -650, 260)
    noise_obj.texture = tex_noise
    noise_obj.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE

    cust = MEL.create_material_expression(mat, u.MaterialExpressionCustom, -220, 0)
    cust.set_editor_property("description", "SymbioticHeart Foreman-style Crimson-Sapphire Concentric Wave")
    cust.set_editor_property("code", RESONANCE_WAVE_HLSL)
    cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("inputs", [make_ci("UV"), make_ci("Progress"), make_ci("WaveTime"), make_ci("OpacityScale"), make_ci("NoiseTex")])
    MEL.connect_material_expressions(uv, "", cust, "UV")
    MEL.connect_material_expressions(progress, "", cust, "Progress")
    MEL.connect_material_expressions(wtime, "", cust, "WaveTime")
    MEL.connect_material_expressions(op_scale, "", cust, "OpacityScale")
    MEL.connect_material_expressions(noise_obj, "", cust, "NoiseTex")

    rgb = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, 60, -80)
    rgb.set_editor_property("r", True); rgb.set_editor_property("g", True); rgb.set_editor_property("b", True); rgb.set_editor_property("a", False)
    alp = MEL.create_material_expression(mat, u.MaterialExpressionComponentMask, 60, 80)
    alp.set_editor_property("r", False); alp.set_editor_property("g", False); alp.set_editor_property("b", False); alp.set_editor_property("a", True)
    MEL.connect_material_expressions(cust, "", rgb, str(MEL.get_material_expression_input_names(rgb)[0]))
    MEL.connect_material_expressions(cust, "", alp, str(MEL.get_material_expression_input_names(alp)[0]))

    df = MEL.create_material_expression(mat, u.MaterialExpressionDepthFade, 260, 80)
    df.set_editor_property("fade_distance_default", 14.0)
    MEL.connect_material_expressions(alp, "", df, str(MEL.get_material_expression_input_names(df)[0]))

    MEL.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    MEL.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    save_strict(mat, name)
    return mat


def import_static_prop_with_lods(asset_name: str, extra_lods: list[int], mat: u.Material) -> dict:
    EAL.make_directory(DST_PROP)
    lod0 = PROP_EXP_DIR / f"{asset_name}_LOD0.fbx"
    if not lod0.exists():
        raise FileNotFoundError(lod0)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.import_as_skeletal = False
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = False

    sm_data = opts.static_mesh_import_data
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = False
    sm_data.import_uniform_scale = 1.0
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    try:
        sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
    except Exception:
        pass

    t = u.AssetImportTask()
    t.filename = str(lod0)
    t.destination_name = asset_name
    t.destination_path = DST_PROP
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sm = must_load(f"{DST_PROP}/{asset_name}")
    # Enforce Non-Nanite (matching project combat/dungeon standard)
    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.enabled = False
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    # Import explicit LODs cleanly
    lod_res = []
    for li in extra_lods:
        lf = PROP_EXP_DIR / f"{asset_name}_LOD{li}.fbx"
        if lf.exists():
            r = SM_SUB.import_lod(sm, li, str(lf))
            lod_res.append({"lod": li, "result": int(r)})

    # Generate crisp convex hull collision for Chaos rigid-body stone tumbling!
    try:
        SM_SUB.remove_collisions(sm)
        SM_SUB.set_convex_decomposition_collisions(sm, 1, 16, 20000)
    except Exception:
        pass

    # Bind material on Slot 0
    sm.set_material(0, mat)
    save_strict(sm, asset_name)
    b = sm.get_bounds()
    return {
        "path": sm.get_path_name(),
        "lod_count": int(SM_SUB.get_lod_count(sm)),
        "lods_imported": lod_res,
        "extent_cm": [round(b.box_extent.x * 2.0, 1), round(b.box_extent.y * 2.0, 1), round(b.box_extent.z * 2.0, 1)],
    }


def make_dead_material_instance(name: str, parent_mat: u.Material) -> u.MaterialInstanceConstant:
    """Creates a static-mesh-compatible Dead corpse MI (`HeartbeatActive=0`) reusing existing Boss shaders (+0 MB VRAM!)."""
    EAL.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    mi = u.load_asset(full) if EAL.does_asset_exist(full) else None
    if not isinstance(mi, u.MaterialInstanceConstant):
        if EAL.does_asset_exist(full):
            EAL.delete_asset(full)
        mi = TOOLS.create_asset(name, DST_MAT, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, parent_mat)
    MEL.set_material_instance_scalar_parameter_value(mi, "HeartbeatActive", 0.0)
    MEL.update_material_instance(mi)
    save_strict(mi, name)
    return mi


def import_death_split_parts(mi_upper_dead, mi_legs_dead) -> dict:
    """Imports all 8 bespoke split Boss death fragments with 2 explicit Non-Nanite LODs & convex hull collision."""
    EAL.make_directory(DST_DEATH)
    parts_meta = json.loads((MON_SRC / "symbiotic_heart_death_parts_receipt.json").read_text(encoding="utf-8"))["parts"]
    out = {}
    for pinfo in parts_meta:
        asset_name = pinfo["name"]
        lod0 = DEATH_EXP_DIR / f"{asset_name}_LOD0.fbx"
        if not lod0.exists():
            raise FileNotFoundError(lod0)

        opts = u.FbxImportUI()
        opts.automated_import_should_detect_type = False
        opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
        opts.import_as_skeletal = False
        opts.import_mesh = True
        opts.import_materials = False
        opts.import_textures = False
        opts.import_animations = False

        sm_data = opts.static_mesh_import_data
        sm_data.convert_scene = True
        sm_data.convert_scene_unit = False
        sm_data.import_uniform_scale = 1.0
        sm_data.combine_meshes = True
        sm_data.auto_generate_collision = True
        sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
        try:
            sm_data.set_editor_property("vertex_color_import_option", u.VertexColorImportOption.REPLACE)
        except Exception:
            pass

        t = u.AssetImportTask()
        t.filename = str(lod0)
        t.destination_name = asset_name
        t.destination_path = DST_DEATH
        t.automated = True
        t.replace_existing = True
        t.save = False
        t.options = opts
        TOOLS.import_asset_tasks([t])

        sm = must_load(f"{DST_DEATH}/{asset_name}")
        try:
            ns = sm.get_editor_property("nanite_settings")
            ns.enabled = False
            sm.set_editor_property("nanite_settings", ns)
        except Exception:
            pass

        lod1 = DEATH_EXP_DIR / f"{asset_name}_LOD1.fbx"
        lod_res = []
        if lod1.exists():
            r = SM_SUB.import_lod(sm, 1, str(lod1))
            lod_res.append({"lod": 1, "result": int(r)})

        # Multi-hull convex decomposition (2 hulls, 16 verts) for authentic Chaos rigid-body tumbling & floor settling!
        try:
            SM_SUB.remove_collisions(sm)
            SM_SUB.set_convex_decomposition_collisions(sm, 2, 16, 20000)
        except Exception:
            pass

        # Bind exact dead material per slot (Upper vs BoneLegs)
        slot_names = pinfo.get("material_slots", [])
        for si, sname in enumerate(slot_names):
            sm.set_material(si, mi_legs_dead if "BoneLegs" in sname else mi_upper_dead)

        save_strict(sm, asset_name)
        b = sm.get_bounds()
        out[asset_name] = {
            "path": sm.get_path_name(),
            "lod_count": int(SM_SUB.get_lod_count(sm)),
            "extent_cm": [round(b.box_extent.x * 2.0, 1), round(b.box_extent.y * 2.0, 1), round(b.box_extent.z * 2.0, 1)],
        }
    return out


def import_skeletal_mesh_and_6_anims(mat_upper: u.Material, mat_legs: u.Material) -> dict:
    EAL.make_directory(DST_MESH)
    EAL.make_directory(DST_ANIM)
    asset_name = "SK_SymbioticHeart"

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
    for k, v in (
        ("use_t0_as_ref_pose", True),
        ("preserve_smoothing_groups", True),
        ("vertex_color_import_option", u.VertexColorImportOption.REPLACE),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    t = u.AssetImportTask()
    t.filename = str(MESH_EXP_DIR / "SK_SymbioticHeart_LOD0.fbx")
    t.destination_name = asset_name
    t.destination_path = DST_MESH
    t.automated = True
    t.replace_existing = True
    t.save = False
    t.options = opts
    TOOLS.import_asset_tasks([t])

    sk = must_load(f"{DST_MESH}/{asset_name}")
    if not isinstance(sk, u.SkeletalMesh):
        raise RuntimeError(f"Expected SkeletalMesh: {DST_MESH}/{asset_name}")

    # Import explicit LOD1, LOD2, LOD3 (4 total skeletal LODs!)
    lod_res = []
    for lod_idx in (1, 2, 3):
        lf = MESH_EXP_DIR / f"SK_SymbioticHeart_LOD{lod_idx}.fbx"
        if lf.exists():
            r = SK_SUB.import_lod(sk, lod_idx, str(lf))
            lod_res.append({"lod": lod_idx, "result": int(r)})

    # Bind exact dual SM6 heartbeat materials (Slot 0 = Upper, Slot 1 = BoneLegs)
    old_mats = list(sk.get_editor_property("materials"))
    new_mats = u.Array(u.SkeletalMaterial)
    bound = []
    for idx, osm in enumerate(old_mats):
        sn = str(osm.get_editor_property("material_slot_name"))
        target = mat_legs if ("BoneLegs" in sn or idx == 1) else mat_upper
        sm = u.SkeletalMaterial()
        sm.set_editor_property("material_interface", target)
        sm.set_editor_property("material_slot_name", u.Name(sn))
        try:
            sm.set_editor_property("imported_material_slot_name", u.Name(sn))
        except Exception:
            pass
        new_mats.append(sm)
        bound.append({"idx": idx, "slot": sn, "material": target.get_path_name()})
    sk.set_editor_property("materials", new_mats)

    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    # Bake crisp CTF_UseSimpleAsComplex firearm hit capsules/spheres across all 22 anatomical bones!
    phys_baked = False
    if hasattr(u, "SymbioticHeartBoss") and hasattr(u.SymbioticHeartBoss, "prepare_symbiotic_physics"):
        phys_baked = bool(u.SymbioticHeartBoss.prepare_symbiotic_physics(sk, True))
        u.log(f"[UE-PHYS] PrepareSymbioticPhysics baked={phys_baked}")
    if not phys_baked:
        raise RuntimeError("PrepareSymbioticPhysics did not execute or returned False!")
    if skel:
        save_strict(skel, f"{asset_name}_Skeleton")
    if phys:
        save_strict(phys, f"{asset_name}_PhysicsAsset")
    save_strict(sk, asset_name)

    b = sk.get_bounds()
    o, e = b.origin, b.box_extent
    mesh_h = round((o.z + e.z) - (o.z - e.z), 2)
    if not (255.0 <= mesh_h <= 295.0):
        raise RuntimeError(f"SkeletalMesh cm scale gate failed! Expected ~276 cm, got {mesh_h:.2f} cm")

    # Import all 12x 60fps AnimSequences (6 core + 3 grab + RitualSway / KickAttack / Death)
    expected_names = [
        "A_SymbioticHeart_Idle",
        "A_SymbioticHeart_Walk",
        "A_SymbioticHeart_HitReact",
        "A_SymbioticHeart_StunLoop",
        "A_SymbioticHeart_Knockdown",
        "A_SymbioticHeart_GetUp",
        "A_SymbioticHeart_GrabCharge",
        "A_SymbioticHeart_GrabWhiff",
        "A_SymbioticHeart_GrabHoldThrow",
        "A_SymbioticHeart_RitualSway",
        "A_SymbioticHeart_KickAttack",
        "A_SymbioticHeart_Death",
    ]
    anims_out = {}
    for aname in expected_names:
        afbx = ANIM_EXP_DIR / f"{aname}.fbx"
        if not afbx.exists():
            raise FileNotFoundError(afbx)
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
        play_len = round(float(aseq.get_play_length()), 4)
        anims_out[aname] = {"path": aseq.get_path_name(), "length_sec": play_len}

    return {
        "skeletal_mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name() if skel else None,
        "physics_asset": phys.get_path_name() if phys else None,
        "physics_baked": phys_baked,
        "lod_count": int(SK_SUB.get_lod_count(sk)),
        "lods_imported": lod_res,
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
        "height_cm": mesh_h,
        "materials": bound,
        "animations": anims_out,
    }


def import_audio_waves() -> dict:
    """Imports mastered 48kHz / 24-bit mono WAV combat audio assets into AlwaysCook /Audio/."""
    EAL.make_directory(DST_AUDIO)
    out = {}
    for wav_name in ("S_SymbioticHeart_HeartResonance", "S_SymbioticHeart_GrabAttack"):
        src_wav = AUDIO_EXP_DIR / f"{wav_name}.wav"
        if not src_wav.exists():
            raise FileNotFoundError(src_wav)
        task = u.AssetImportTask()
        task.filename = str(src_wav)
        task.destination_path = DST_AUDIO
        task.destination_name = wav_name
        task.replace_existing = True
        task.automated = True
        task.save = False
        task.factory = u.SoundFactory()
        TOOLS.import_asset_tasks([task])

        sw = must_load(f"{DST_AUDIO}/{wav_name}")
        if not isinstance(sw, u.SoundWave):
            raise RuntimeError(f"Expected SoundWave: {DST_AUDIO}/{wav_name}")
        sw.set_editor_property("volume", 1.0)
        sw.set_editor_property("pitch", 1.0)
        sw.set_editor_property("looping", False)
        try:
            sw.set_editor_property("loading_behavior", u.SoundWaveLoadingBehavior.FORCE_INLINE)
        except Exception:
            pass
        save_strict(sw, wav_name)
        out[wav_name] = {
            "path": sw.get_path_name(),
            "duration_sec": round(float(sw.get_editor_property("duration")), 3),
        }
    return out


def main() -> None:
    t0 = time.time()
    print("=== START import_symbiotic_heart_ue5.py ===", flush=True)

    tex_bc  = import_texture(TEX_DIR / "T_SymbioticHeart_BoneLegs_BC.png",       "T_SymbioticHeart_BoneLegs_BC",       True,  u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_SymbioticHeart_BoneLegs_ORM.png",      "T_SymbioticHeart_BoneLegs_ORM",      False, u.TextureCompressionSettings.TC_MASKS)
    tex_n   = import_texture(TEX_DIR / "T_SymbioticHeart_BoneLegs_N.png",        "T_SymbioticHeart_BoneLegs_N",        False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    tex_em  = import_texture(TEX_DIR / "T_SymbioticHeart_BoneLegs_Emissive.png", "T_SymbioticHeart_BoneLegs_Emissive", True,  u.TextureCompressionSettings.TC_DEFAULT)

    m_bc  = import_texture(TEX_DIR / "T_SymbioticHeart_CrystalMeteor_BC.png",       "T_SymbioticHeart_CrystalMeteor_BC",       True,  u.TextureCompressionSettings.TC_DEFAULT)
    m_orm = import_texture(TEX_DIR / "T_SymbioticHeart_CrystalMeteor_ORM.png",      "T_SymbioticHeart_CrystalMeteor_ORM",      False, u.TextureCompressionSettings.TC_MASKS)
    m_n   = import_texture(TEX_DIR / "T_SymbioticHeart_CrystalMeteor_N.png",        "T_SymbioticHeart_CrystalMeteor_N",        False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)
    m_em  = import_texture(TEX_DIR / "T_SymbioticHeart_CrystalMeteor_Emissive.png", "T_SymbioticHeart_CrystalMeteor_Emissive", True,  u.TextureCompressionSettings.TC_DEFAULT)

    mat_upper  = build_upper_material()
    mat_legs   = build_bone_legs_material(tex_bc, tex_orm, tex_n, tex_em)
    mat_meteor = build_crystal_meteor_material(m_bc, m_orm, m_n, m_em)
    mat_wave   = build_resonance_wave_material()
    mat_meteor_sigil = build_arcane_sigil_material("M_SymbioticHeart_MeteorSigil", METEOR_SIGIL_HLSL, "SymbioticMeteorWarningSigilV3")
    mat_res_sigil    = build_arcane_sigil_material("M_SymbioticHeart_ResonanceSigil", RESONANCE_SIGIL_HLSL, "SymbioticResonanceArenaSigilV3")
    mi_upper_dead = make_dead_material_instance("MI_SymbioticHeart_Upper_Dead", mat_upper)
    mi_legs_dead  = make_dead_material_instance("MI_SymbioticHeart_BoneLegs_Dead", mat_legs)

    props_rec = {
        "SM_SymbioticHeart_CrystalMeteor":  import_static_prop_with_lods("SM_SymbioticHeart_CrystalMeteor",  [1, 2], mat_meteor),
        "SM_SymbioticHeart_BasaltChunk_01": import_static_prop_with_lods("SM_SymbioticHeart_BasaltChunk_01", [1],    mat_meteor),
        "SM_SymbioticHeart_BasaltChunk_02": import_static_prop_with_lods("SM_SymbioticHeart_BasaltChunk_02", [1],    mat_meteor),
        "SM_SymbioticHeart_BasaltChunk_03": import_static_prop_with_lods("SM_SymbioticHeart_BasaltChunk_03", [1],    mat_meteor),
    }
    death_parts_rec = import_death_split_parts(mi_upper_dead, mi_legs_dead)
    sk_rec = import_skeletal_mesh_and_6_anims(mat_upper, mat_legs)
    audio_rec = import_audio_waves()

    rec = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "upper_material": mat_upper.get_path_name().split(".")[0],
        "legs_material": mat_legs.get_path_name().split(".")[0],
        "meteor_material": mat_meteor.get_path_name().split(".")[0],
        "resonance_wave_material": mat_wave.get_path_name().split(".")[0],
        "meteor_sigil_material": mat_meteor_sigil.get_path_name().split(".")[0],
        "resonance_sigil_material": mat_res_sigil.get_path_name().split(".")[0],
        "dead_materials": [mi_upper_dead.get_path_name().split(".")[0], mi_legs_dead.get_path_name().split(".")[0]],
        "props": props_rec,
        "death_parts": death_parts_rec,
        "skeletal": sk_rec,
        "audio": audio_rec,
    }
    RECEIPT_PATH.write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("UE_IMPORT_RECEIPT=" + json.dumps(rec, ensure_ascii=False), flush=True)
    print(f"=== DONE import_symbiotic_heart_ue5.py in {rec['elapsed_sec']}s ===", flush=True)


if __name__ == "__main__":
    main()
