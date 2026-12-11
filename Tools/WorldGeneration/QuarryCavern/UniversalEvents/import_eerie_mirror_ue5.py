"""UE 5.8 Headless (-NullRHI) Importer & SM6 Material Authoring for Universal Dungeon Random Event #5:
「诡异的落地镜 (eerieMirror)」

Imports into permanent Always-Cook /Game/Dungeons/UniversalEvents/EerieMirror/:
  - Textures/T_DungeonEvent_EerieMirror_{BC,ORM,N}      (2048px, NeverStream=False, DirectX -Y Normal)
  - Materials/M_DungeonEvent_EerieMirror_Frame          (SM6 Opaque, TwoSided=False, used_with_nanite=True)
  - Materials/M_DungeonEvent_EerieMirror_Glass          (SM6 Opaque, TwoSided=False, Non-Nanite real-time
                                                         off-axis planar player-silhouette mirror shader:
                                                         13-tap Poisson Gaussian blur over 160x256 RTF_R16f
                                                         PRM_UseShowOnlyList depth capture -> unmistakable blurry
                                                         pitch-black player silhouette framed against ghostly
                                                         tarnished smoked-silver antique glass mist!)
  - Materials/M_DungeonEvent_EerieMirror_GlassShattered (SM6 Opaque, dark tarnished broken mirror glass shards)
  - Meshes/SM_DungeonEvent_EerieMirror_Frame            (238 cm gothic frame, Nanite ON, explicit_tangents=True,
                                                         6 convex hulls CTF_USE_DEFAULT)
  - Meshes/SM_DungeonEvent_EerieMirror_Glass            (Non-Nanite 1 LOD, NoCollision, exact planar +X glass)
  - Meshes/SM_DungeonEvent_EerieMirror_GlassShattered   (Non-Nanite 1 LOD, NoCollision, shattered shards variant)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/EerieMirror")
TEX_DIR = SRC_DIR / "Textures"
FBX_FRAME = SRC_DIR / "SM_DungeonEvent_EerieMirror_Frame.fbx"
FBX_GLASS = SRC_DIR / "SM_DungeonEvent_EerieMirror_Glass.fbx"
FBX_SHATTERED = SRC_DIR / "SM_DungeonEvent_EerieMirror_GlassShattered.fbx"
RECEIPT_PATH = SRC_DIR / "ue5_eerie_mirror_import_receipt.json"

DST_ROOT = "/Game/Dungeons/UniversalEvents/EerieMirror"
DST_TEX  = f"{DST_ROOT}/Textures"
DST_MAT  = f"{DST_ROOT}/Materials"
DST_MESH = f"{DST_ROOT}/Meshes"

lib      = u.EditorAssetLibrary
tools    = u.AssetToolsHelpers.get_asset_tools()
ed       = u.MaterialEditingLibrary
mesh_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)

# 13-tap aspect-corrected Poisson Gaussian blur + eerie smoky mercury distortion over depth silhouette RT.
# Returns float4(EmissiveR, EmissiveG, EmissiveB, Roughness).
EERIE_MIRROR_GLASS_HLSL = r'''
// World-space off-axis planar projection matching UEerieMirrorReflectionComponent (true optical L-R flip)
float3 rel = WorldPos - Center.xyz;
float w = max(Size.x, 1.0);
float h = max(Size.y, 1.0);
float uGlass = saturate(dot(rel, normalize(RightVec.xyz)) / w + 0.5);
float vGlass = saturate(0.5 - rel.z / h);

// Antique tarnished foxing & dark edge vignette around the gothic bevel border
float edgeX = min(uGlass, 1.0 - uGlass);
float edgeY = min(vGlass, 1.0 - vGlass);
float edgeMin = min(edgeX * 1.45, edgeY);
float vig = smoothstep(0.0, 0.14, edgeMin);

// Procedural antique mercury oxidation grain & faint vertical aged glass streaks (0 extra textures)
float2 p = float2(uGlass * 14.0, vGlass * 30.0);
float streak = sin(uGlass * 47.0 + sin(vGlass * 9.0) * 1.4) * 0.5 + 0.5;
float foxNoise = frac(sin(dot(floor(p * 3.0), float2(12.9898, 78.233))) * 43758.5453);
float foxNoise2 = sin(p.x * 2.1 + p.y * 0.7) * cos(p.x * 1.3 - p.y * 1.9) * 0.5 + 0.5;
float tarnish = saturate((1.0 - vig) * (0.55 + 0.45 * foxNoise2) + streak * 0.08 + foxNoise * 0.03);

// Subtle slow liquid-mercury warp inside the eerie mirror glass
float2 baseUV = float2(1.0 - uGlass, vGlass);
float2 warp = float2(
    sin(vGlass * 16.0 + TimeVal * 1.15) * 0.0042 + sin(vGlass * 7.0 - TimeVal * 0.55) * 0.0022,
    cos(uGlass * 11.0 + TimeVal * 0.85) * 0.0018
);
float2 uv = saturate(baseUV + warp * (0.45 + 0.55 * LiveAlpha));

// Aspect-corrected 13-tap 2-ring Gaussian/Poisson blur over 160x256 RTF_R16f depth silhouette RT.
// ShowOnly capture writes player 3P linear depth (< MaxDepth); empty background writes > 60000 cm.
float aspect = h / w; // ~2.59 (tall mirror)
float2 rTight = float2(0.0145, 0.0145 / aspect);
float2 rWide  = float2(0.0340, 0.0340 / aspect);

float2 offs[12] = {
    float2( 1.000,  0.000), float2(-1.000,  0.000),
    float2( 0.000,  1.000), float2( 0.000, -1.000),
    float2( 0.707,  0.707), float2(-0.707, -0.707),
    float2( 0.866,  0.500), float2(-0.866,  0.500),
    float2( 0.500, -0.866), float2(-0.500, -0.866),
    float2( 0.000,  1.000), float2( 0.000, -1.000)
};

float maxD = max(MaxDepth, 200.0);
float refD = max(RefDepth, 80.0);

float tightSum = 0.0;
float wideSum = 0.0;

// Center tap (highest weight)
{
    float d0 = Texture2DSampleLevel(SilhouetteTex, SilhouetteTexSampler, uv, 0).r;
    float hit0 = (d0 > 2.0 && d0 < maxD) ? saturate(1.18 - (d0 - refD * 0.55) / max(refD * 1.4, 120.0)) : 0.0;
    tightSum += hit0 * 2.4;
    wideSum  += hit0 * 1.5;
}

// Inner 6 taps (crisp readable head/shoulders/limbs/weapon core)
[unroll]
for (int i = 0; i < 6; ++i)
{
    float2 suv = clamp(uv + offs[i] * rTight, float2(0.005, 0.005), float2(0.995, 0.995));
    float d = Texture2DSampleLevel(SilhouetteTex, SilhouetteTexSampler, suv, 0).r;
    float hit = (d > 2.0 && d < maxD) ? saturate(1.15 - (d - refD * 0.55) / max(refD * 1.4, 120.0)) : 0.0;
    tightSum += hit * 1.0;
}

// Outer 6 taps (soft haunted mist halo around silhouette edges)
[unroll]
for (int j = 6; j < 12; ++j)
{
    float2 suv = clamp(uv + offs[j] * rWide, float2(0.005, 0.005), float2(0.995, 0.995));
    float d = Texture2DSampleLevel(SilhouetteTex, SilhouetteTexSampler, suv, 0).r;
    float hit = (d > 2.0 && d < maxD) ? saturate(1.05 - (d - refD * 0.55) / max(refD * 1.5, 120.0)) : 0.0;
    wideSum += hit * 1.0;
}

float coreMask = saturate((tightSum / 8.4) * 1.32);
float haloMask = saturate((wideSum / 7.5) * 1.20);
float blurSilhouette = smoothstep(0.08, 0.72, lerp(haloMask, coreMask, 0.62)) * saturate(LiveAlpha);
// Soft spectral fringe right around the blurred edge so the pitch-black figure pops clearly even in dark caverns!
float rimFog = saturate(haloMask - coreMask * 0.75) * saturate(LiveAlpha);

// Subtle breathing eerie mist inside the dark antiqued silver glass (dim cold silver-grey, never neon!)
float mistWave = 0.88 + 0.12 * sin(vGlass * 5.0 - TimeVal * 0.65 + uGlass * 2.5);
float centerGlow = (0.35 + 0.65 * vig) * mistWave;
float3 antiqueMist = float3(0.068, 0.082, 0.094) * centerGlow * (1.0 - tarnish * 0.62);
// Slightly clearer silvered haze when player steps close and gazes into the glass
antiqueMist *= lerp(0.62, 1.28, saturate(LiveAlpha));

// Composite: ghostly dim antique silver mist + faint cold spectral edge glow -> carved out by deep pitch-black silhouette
float3 silhouetteVoid = float3(0.0015, 0.0018, 0.0022);
float3 mirrorCol = antiqueMist + float3(0.052, 0.072, 0.088) * rimFog * vig;
mirrorCol = lerp(mirrorCol, silhouetteVoid, blurSilhouette * 0.96);

// Roughness: polished dark glass in center (0.075), matte oxidized tarnish along bevel (0.38), slightly misty over silhouette
float rough = lerp(0.075, 0.38, tarnish);
rough = lerp(rough, 0.20, blurSilhouette * 0.65);

return float4(mirrorCol, rough);
'''

EERIE_MIRROR_SHATTERED_HLSL = r'''
// Cracked tarnished antique mirror glass shards with sharp silver fracture glint along broken inner edges
float edge = min(min(UV.x, 1.0 - UV.x), min(UV.y, 1.0 - UV.y));
float crack = abs(sin(UV.x * 38.0 + UV.y * 22.0) * cos(UV.x * 19.0 - UV.y * 41.0));
float3 darkSilver = float3(0.11, 0.13, 0.15) * (0.75 + 0.45 * crack);
float3 fractureEdge = float3(0.32, 0.36, 0.40) * smoothstep(0.08, 0.25, edge);
return float4(darkSilver + fractureEdge * 0.25, lerp(0.07, 0.24, 1.0 - crack));
'''


def make_custom_input(name: str) -> u.CustomInput:
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def import_texture(src_file: Path, asset_name: str, is_srgb: bool, compression: u.TextureCompressionSettings, is_normal: bool = False) -> u.Texture2D:
    if not src_file.exists():
        raise FileNotFoundError(src_file)
    lib.make_directory(DST_TEX)
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = DST_TEX
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    full_path = f"{DST_TEX}/{asset_name}"
    tex = u.load_asset(full_path)
    if not tex:
        raise RuntimeError(f"Failed importing texture {full_path}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", compression)
    tex.set_editor_property("max_texture_size", 2048)
    tex.set_editor_property("never_stream", False)
    if is_normal:
        tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_WORLD_NORMAL_MAP)
    lib.save_loaded_asset(tex, False)
    print(f"[UE-TEX] {asset_name:44s} | sRGB={is_srgb} max=2048 streaming=True", flush=True)
    return tex


def open_or_create_material(name: str) -> u.Material:
    lib.make_directory(DST_MAT)
    full = f"{DST_MAT}/{name}"
    if lib.does_asset_exist(full):
        mat = u.load_asset(full)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, DST_MAT, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    return mat


def build_frame_material(tex_bc: u.Texture2D, tex_orm: u.Texture2D, tex_n: u.Texture2D) -> u.Material:
    mat = open_or_create_material("M_DungeonEvent_EerieMirror_Frame")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)

    n_bc = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, -240)
    n_bc.texture = tex_bc
    n_bc.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_COLOR

    n_orm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, 40)
    n_orm.texture = tex_orm
    n_orm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_MASKS

    n_nrm = ed.create_material_expression(mat, u.MaterialExpressionTextureSample, -520, 320)
    n_nrm.texture = tex_n
    n_nrm.sampler_type = u.MaterialSamplerType.SAMPLERTYPE_NORMAL

    ed.connect_material_property(n_bc, "RGB", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(n_orm, "B", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(n_orm, "G", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(n_orm, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    ed.connect_material_property(n_nrm, "RGB", u.MaterialProperty.MP_NORMAL)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {DST_MAT}/M_DungeonEvent_EerieMirror_Frame (Opaque, Nanite=True)", flush=True)
    return mat


def build_glass_material() -> u.Material:
    """SM6 Opaque real-time blurred dark player silhouette mirror material (Non-Nanite Row C)."""
    mat = open_or_create_material("M_DungeonEvent_EerieMirror_Glass")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    n_wpos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -920, -340)
    n_time = ed.create_material_expression(mat, u.MaterialExpressionTime, -920, -180)

    p_center = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -920, -40)
    p_center.set_editor_property("parameter_name", "MirrorCenter")
    p_center.set_editor_property("default_value", u.LinearColor(1.15, 0.0, 116.25, 1.0))

    p_right = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -920, 140)
    p_right.set_editor_property("parameter_name", "MirrorRight")
    p_right.set_editor_property("default_value", u.LinearColor(0.0, 1.0, 0.0, 0.0))

    p_size = ed.create_material_expression(mat, u.MaterialExpressionVectorParameter, -920, 320)
    p_size.set_editor_property("parameter_name", "MirrorSize")
    p_size.set_editor_property("default_value", u.LinearColor(62.4, 161.5, 0.0, 1.0))

    p_alpha = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 500)
    p_alpha.set_editor_property("parameter_name", "LiveAlpha")
    p_alpha.set_editor_property("default_value", 0.0)

    p_maxd = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 620)
    p_maxd.set_editor_property("parameter_name", "MaxDepth")
    p_maxd.set_editor_property("default_value", 1400.0)

    p_refd = ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -920, 740)
    p_refd.set_editor_property("parameter_name", "RefDepth")
    p_refd.set_editor_property("default_value", 360.0)

    p_rt = ed.create_material_expression(mat, u.MaterialExpressionTextureObjectParameter, -920, -520)
    p_rt.set_editor_property("parameter_name", "MirrorRT")
    p_rt.set_editor_property("sampler_type", u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    fallback_tex = u.load_asset("/Engine/EngineResources/Black")
    if fallback_tex:
        p_rt.set_editor_property("texture", fallback_tex)

    n_cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -420, -60)
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    n_cust.set_editor_property("description", "EerieMirrorSilhouetteBlur")
    n_cust.set_editor_property("code", EERIE_MIRROR_GLASS_HLSL)
    n_cust.set_editor_property("inputs", [
        make_custom_input("SilhouetteTex"),
        make_custom_input("WorldPos"),
        make_custom_input("Center"),
        make_custom_input("RightVec"),
        make_custom_input("Size"),
        make_custom_input("LiveAlpha"),
        make_custom_input("MaxDepth"),
        make_custom_input("RefDepth"),
        make_custom_input("TimeVal"),
    ])
    ed.connect_material_expressions(p_rt, "", n_cust, "SilhouetteTex")
    ed.connect_material_expressions(n_wpos, "", n_cust, "WorldPos")
    ed.connect_material_expressions(p_center, "RGB", n_cust, "Center")
    ed.connect_material_expressions(p_right, "RGB", n_cust, "RightVec")
    ed.connect_material_expressions(p_size, "RGB", n_cust, "Size")
    ed.connect_material_expressions(p_alpha, "", n_cust, "LiveAlpha")
    ed.connect_material_expressions(p_maxd, "", n_cust, "MaxDepth")
    ed.connect_material_expressions(p_refd, "", n_cust, "RefDepth")
    ed.connect_material_expressions(n_time, "", n_cust, "TimeVal")

    mask_em = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -160, -120)
    mask_em.set_editor_property("r", True)
    mask_em.set_editor_property("g", True)
    mask_em.set_editor_property("b", True)
    mask_em.set_editor_property("a", False)
    ed.connect_material_expressions(n_cust, "", mask_em, "")

    mask_r = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -160, 40)
    mask_r.set_editor_property("r", False)
    mask_r.set_editor_property("g", False)
    mask_r.set_editor_property("b", False)
    mask_r.set_editor_property("a", True)
    ed.connect_material_expressions(n_cust, "", mask_r, "")

    # Dark antique smoked glass BaseColor + metallic shift (high subtle silver sheen at distance, low glaze when live)
    c_bc_rest = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 260)
    c_bc_rest.set_editor_property("constant", u.LinearColor(0.085, 0.098, 0.110, 1.0))
    c_bc_live = ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -420, 380)
    c_bc_live.set_editor_property("constant", u.LinearColor(0.022, 0.026, 0.030, 1.0))
    lerp_bc = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -160, 280)
    ed.connect_material_expressions(c_bc_rest, "", lerp_bc, "A")
    ed.connect_material_expressions(c_bc_live, "", lerp_bc, "B")
    ed.connect_material_expressions(p_alpha, "", lerp_bc, "Alpha")

    c_m_rest = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 500)
    c_m_rest.set_editor_property("r", 0.78)
    c_m_live = ed.create_material_expression(mat, u.MaterialExpressionConstant, -420, 580)
    c_m_live.set_editor_property("r", 0.22)
    lerp_m = ed.create_material_expression(mat, u.MaterialExpressionLinearInterpolate, -160, 480)
    ed.connect_material_expressions(c_m_rest, "", lerp_m, "A")
    ed.connect_material_expressions(c_m_live, "", lerp_m, "B")
    ed.connect_material_expressions(p_alpha, "", lerp_m, "Alpha")

    c_spec = ed.create_material_expression(mat, u.MaterialExpressionConstant, -160, 620)
    c_spec.set_editor_property("r", 0.55)

    ed.connect_material_property(lerp_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(lerp_m, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(c_spec, "", u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(mask_r, "", u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(mask_em, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {DST_MAT}/M_DungeonEvent_EerieMirror_Glass (Opaque, Non-Nanite, 13-tap silhouette blur)", flush=True)
    return mat


def build_shattered_glass_material() -> u.Material:
    mat = open_or_create_material("M_DungeonEvent_EerieMirror_GlassShattered")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("used_with_nanite", False)

    n_uv = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -640, -100)
    n_cust = ed.create_material_expression(mat, u.MaterialExpressionCustom, -360, -100)
    n_cust.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    n_cust.set_editor_property("description", "ShatteredMirrorGlass")
    n_cust.set_editor_property("code", EERIE_MIRROR_SHATTERED_HLSL)
    n_cust.set_editor_property("inputs", [make_custom_input("UV")])
    ed.connect_material_expressions(n_uv, "", n_cust, "UV")

    m_bc = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -140, -140)
    m_bc.set_editor_property("r", True)
    m_bc.set_editor_property("g", True)
    m_bc.set_editor_property("b", True)
    m_bc.set_editor_property("a", False)
    ed.connect_material_expressions(n_cust, "", m_bc, "")

    m_r = ed.create_material_expression(mat, u.MaterialExpressionComponentMask, -140, 20)
    m_r.set_editor_property("r", False)
    m_r.set_editor_property("g", False)
    m_r.set_editor_property("b", False)
    m_r.set_editor_property("a", True)
    ed.connect_material_expressions(n_cust, "", m_r, "")

    c_m = ed.create_material_expression(mat, u.MaterialExpressionConstant, -140, 140)
    c_m.set_editor_property("r", 0.86)

    ed.connect_material_property(m_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c_m, "", u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(m_r, "", u.MaterialProperty.MP_ROUGHNESS)

    ed.recompile_material(mat)
    lib.save_loaded_asset(mat, False)
    print(f"[UE-MAT] Saved {DST_MAT}/M_DungeonEvent_EerieMirror_GlassShattered (Opaque, Non-Nanite)", flush=True)
    return mat


def import_mesh(fbx_path: Path, asset_name: str, mat: u.Material, enable_nanite: bool, hull_count: int) -> dict:
    if not fbx_path.exists():
        raise FileNotFoundError(fbx_path)
    lib.make_directory(DST_MESH)
    full_path = f"{DST_MESH}/{asset_name}"
    if lib.does_asset_exist(full_path):
        lib.delete_asset(full_path)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.import_animations = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH

    sm = opts.static_mesh_import_data
    sm.combine_meshes = True
    sm.auto_generate_collision = False
    sm.generate_lightmap_u_vs = False
    sm.remove_degenerates = True
    sm.build_nanite = enable_nanite
    sm.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sm.convert_scene = True
    sm.convert_scene_unit = False
    sm.import_uniform_scale = 1.0
    sm.force_front_x_axis = False

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = DST_MESH
    task.destination_name = asset_name
    task.replace_existing = True
    task.replace_existing_settings = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    mesh = u.load_asset(full_path)
    if not mesh:
        raise RuntimeError(f"Failed importing mesh {full_path}")

    for idx in range(len(mesh.get_editor_property("static_materials"))):
        mesh.set_material(idx, mat)

    ns = mesh.get_editor_property("nanite_settings").copy()
    ns.enabled = enable_nanite
    if enable_nanite:
        ns.explicit_tangents = True
        ns.generate_fallback = u.NaniteGenerateFallback.ENABLED
        ns.fallback_target = u.NaniteFallbackTarget.PERCENT_TRIANGLES
        ns.fallback_percent_triangles = 1.0
    mesh.set_editor_property("nanite_settings", ns)
    if enable_nanite and hasattr(u, "PlazaInstanceTools"):
        u.PlazaInstanceTools.build_nanite_data(mesh)

    sm_sub = mesh_sub or u.new_object(u.StaticMeshEditorSubsystem)
    sm_sub.remove_collisions(mesh)
    if hull_count > 0:
        sm_sub.set_convex_decomposition_collisions(mesh, hull_count, 16, 60000)
        bs = mesh.get_editor_property("body_setup")
        if bs:
            bs.set_editor_property("collision_trace_flag", u.CollisionTraceFlag.CTF_USE_DEFAULT)
            try:
                bs.set_editor_property("double_sided_geometry", False)
            except Exception:
                pass
        for sec in range(mesh.get_num_sections(0)):
            try:
                sm_sub.enable_section_collision(mesh, True, 0, sec)
            except Exception:
                pass
        if int(sm_sub.get_convex_collision_count(mesh)) + int(sm_sub.get_simple_collision_count(mesh)) < 1:
            sm_sub.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)
    else:
        for sec in range(mesh.get_num_sections(0)):
            try:
                sm_sub.enable_section_collision(mesh, False, 0, sec)
            except Exception:
                pass

    lib.save_loaded_asset(mesh, False)
    b = mesh.get_bounds()
    o, e = b.origin, b.box_extent
    rec = {
        "package": full_path,
        "tris": int(mesh.get_num_triangles(0)),
        "nanite": bool(mesh.get_editor_property("nanite_settings").get_editor_property("enabled")),
        "hulls": int(sm_sub.get_convex_collision_count(mesh)) + int(sm_sub.get_simple_collision_count(mesh)),
        "bounds_min_cm": [round(o.x - e.x, 2), round(o.y - e.y, 2), round(o.z - e.z, 2)],
        "bounds_max_cm": [round(o.x + e.x, 2), round(o.y + e.y, 2), round(o.z + e.z, 2)],
    }
    print(f"[UE-MESH] {asset_name:44s} | {json.dumps(rec)}", flush=True)
    return rec


def main() -> None:
    t0 = time.time()
    tex_bc  = import_texture(TEX_DIR / "T_DungeonEvent_EerieMirror_BC.png",  "T_DungeonEvent_EerieMirror_BC",  True,  u.TextureCompressionSettings.TC_DEFAULT)
    tex_orm = import_texture(TEX_DIR / "T_DungeonEvent_EerieMirror_ORM.png", "T_DungeonEvent_EerieMirror_ORM", False, u.TextureCompressionSettings.TC_MASKS)
    tex_n   = import_texture(TEX_DIR / "T_DungeonEvent_EerieMirror_N.png",   "T_DungeonEvent_EerieMirror_N",   False, u.TextureCompressionSettings.TC_NORMALMAP, is_normal=True)

    mat_frame     = build_frame_material(tex_bc, tex_orm, tex_n)
    mat_glass     = build_glass_material()
    mat_shattered = build_shattered_glass_material()

    rec_frame     = import_mesh(FBX_FRAME,     "SM_DungeonEvent_EerieMirror_Frame",          mat_frame,     enable_nanite=True,  hull_count=6)
    rec_glass     = import_mesh(FBX_GLASS,     "SM_DungeonEvent_EerieMirror_Glass",          mat_glass,     enable_nanite=False, hull_count=0)
    rec_shattered = import_mesh(FBX_SHATTERED, "SM_DungeonEvent_EerieMirror_GlassShattered", mat_shattered, enable_nanite=False, hull_count=0)

    receipt = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dst_root": DST_ROOT,
        "textures": [
            f"{DST_TEX}/T_DungeonEvent_EerieMirror_BC",
            f"{DST_TEX}/T_DungeonEvent_EerieMirror_ORM",
            f"{DST_TEX}/T_DungeonEvent_EerieMirror_N",
        ],
        "materials": [
            f"{DST_MAT}/M_DungeonEvent_EerieMirror_Frame",
            f"{DST_MAT}/M_DungeonEvent_EerieMirror_Glass",
            f"{DST_MAT}/M_DungeonEvent_EerieMirror_GlassShattered",
        ],
        "meshes": {
            "frame": rec_frame,
            "glass": rec_glass,
            "glass_shattered": rec_shattered,
        },
        "packages_saved": 9,
        "elapsed_sec": round(time.time() - t0, 2),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[UE-DONE] EerieMirror 9/9 packages imported & saved cleanly ({receipt['elapsed_sec']}s) -> {RECEIPT_PATH}", flush=True)


if __name__ == "__main__":
    main()
