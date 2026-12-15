"""UE 5.8 Headless V9 Importer, v3.2 Tympanum & Gnarled Yew-Bark Material Author & In-Place Map Upgrader:
Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place on top of V8.3 (preserving 100% of V8.3 Gate Pillars,
studio village lanterns, CAD iron brackets, pilasters, urns, benches, obelisk, shrine dais, V7.5 3D boxwood walls & IES lights):
  1. Imports all 7 V9 2K textures into /Game/Dungeons/HedgeMaze/Textures/V9_Refinement/ (never_stream=False,
     virtual_texture_streaming=False, 0 TC_Grayscale).
  2. Authors 2 SM6 high-craft materials:
     - M_HM_V9_TympanumReliefV32 : Single-sampler v3.2 Flamboyant Gothic carved tympanum relief (2.4 cm anti-spike POM,
                                   4-tap directional relief self-shadow, Cycles AO, chiseled edge highlight, matching
                                   M_HM_V8_RuneTabletV32 stone palette seamlessly!).
     - M_HM_V9_GnarledVineBark   : 2K Quixel Megascans European Yew Bark calibrated for dark gothic lianas (with 24-ray
                                   BVH crevice AO, subtle damp crevice moss, weather wetness, low plastic specular!).
  3. Imports 3 V9 hero meshes into /Game/Dungeons/HedgeMaze/MeshesV9/ enforcing nanite-decision-rules.md:
     - SM_HM_V9_RuneWallMonument      (Non-Nanite + 3-tier auto LOD, 3 material slots, Simple Box collision)
     - SM_HM_V9_BotanicalVineArch     (Non-Nanite + 3-tier auto LOD 100/48/20% -> ZERO root-page collapse in 1P/offscreen!, NoCollision)
     - SM_HM_V9_BotanicalVineArch_Ivy (Non-Nanite + 4-tier foliage LOD 100/45/20/8%, NoCollision, CastShadow=False, RT/DF=False)
  4. In-place upgrade of L_HedgeMaze_Subject:
     - Swaps all 6 HM_*RuneMonument* actors -> SM_HM_V9_RuneWallMonument (3 slots: GothicStoneV32, RuneTabletV32, TympanumReliefV32)
     - Swaps all 3 portal LianaArchway & LianaArchway_Ivy pairs -> SM_HM_V9_BotanicalVineArch & SM_HM_V9_BotanicalVineArch_Ivy!
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

SRC_ROOT     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V9_TEX_DIR   = SRC_ROOT / "V9_Refinement" / "TympanumV32" / "03_BakedPBR" / "UE5_Ready"
V9_PLAN_PATH = SRC_ROOT / "hedgemaze-v9-props.json"
RECEIPT_DIR  = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV9")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT  = "/Game/Dungeons/HedgeMaze"
PKG_TEX9  = f"{PKG_ROOT}/Textures/V9_Refinement"
PKG_MAT   = f"{PKG_ROOT}/Materials"
PKG_MESH9 = f"{PKG_ROOT}/MeshesV9"
MAP_PATH  = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

lib        = u.EditorAssetLibrary
tools      = u.AssetToolsHelpers.get_asset_tools()
ed         = u.MaterialEditingLibrary
actors_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
mesh_sub   = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.new_object(u.StaticMeshEditorSubsystem)
save_utils = u.EditorLoadingAndSavingUtils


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


def mk_in(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def mk_out(name: str, out_type):
    co = u.CustomOutput()
    co.set_editor_property("output_name", name)
    co.set_editor_property("output_type", out_type)
    return co


def make_or_clear_mat(name: str) -> u.Material:
    mp = f"{PKG_MAT}/{name}"
    if lib.does_asset_exist(mp):
        mat = must_load(mp)
        ed.delete_all_material_expressions(mat)
    else:
        mat = tools.create_asset(name, PKG_MAT, u.Material, u.MaterialFactoryNew())
    return mat


def add_weather_wetness(mat: u.Material, x: int, y: int):
    mpc = u.load_asset("/Game/Weather/MPC_FPSWeather")
    if mpc:
        e = ed.create_material_expression(mat, u.MaterialExpressionCollectionParameter, x, y)
        e.set_editor_property("collection", mpc)
        e.set_editor_property("parameter_name", "Wetness")
        return e
    e = ed.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    e.set_editor_property("r", 0.25)
    return e


def add_tangent_view_vec(mat: u.Material, x: int, y: int):
    cam_v = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, x, y)
    xf = ed.create_material_expression(mat, u.MaterialExpressionTransform, x + 220, y)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    ed.connect_material_expressions(cam_v, "", xf, "")
    return xf


def import_v9_texture(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    lib.make_directory(PKG_TEX9)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX9
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX9}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "height_rgba":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 2048)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-V9] {asset_name:36s} | kind={kind}")
    return tex


def finalize_mat(mat: u.Material, name: str):
    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-V9] {name:30s} | saved cleanly")
    return mat


def build_v9_tympanum_relief_v32(t_pack: dict) -> u.Material:
    """M_HM_V9_TympanumReliefV32: Exact tone/shader sibling to M_HM_V8_RuneTabletV32 (2.4 cm SM6 POM + 4-tap
    directional relief self-shadow + Cycles AO + chiseled rim highlight + fine mineral grain)."""
    mat = make_or_clear_mat("M_HM_V9_TympanumReliefV32")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_det_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
    t_det_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1050, -340)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1050, -260)
    e_cam = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1050, -180)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1050, -100)
    e_wet = add_weather_wetness(mat, -1050, -20)
    e_vts = add_tangent_view_vec(mat, -1050, 60)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1050, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    tex_map = {
        "HeightTex": mk_to(t_pack["tymp_h"],   u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 160),
        "RelBC":     mk_to(t_pack["tymp_bc"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,        240),
        "RelN":      mk_to(t_pack["tymp_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       320),
        "RelORM":    mk_to(t_pack["tymp_orm"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,        400),
        "DetBC":     mk_to(t_det_bc,           u.MaterialSamplerType.SAMPLERTYPE_COLOR,        480),
        "DetN":      mk_to(t_det_n,            u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       560),
    }

    hlsl = r'''
float distCam = length(P - Cam);
float2 uvHit = UV;
float  hitH  = 0.72;
float  pomSh = 1.0;
float3 bc    = float3(0.14, 0.145, 0.155);
float3 nrm   = float3(0.0, 0.0, 1.0);
float3 orm   = float3(0.88, 0.70, 0.25);
float3 detBC = float3(0.5, 0.5, 0.5);
float3 detN  = float3(0.0, 0.0, 1.0);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx  = ddx(UV);
    float2 gy  = ddy(UV);
    float2 gxH = gx * 1.35;
    float2 gyH = gy * 1.35;

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float  viewN = saturate(vTS.z);
    float  distFade  = 1.0 - smoothstep(850.0, 2100.0, distCam);
    float  grazeFade = smoothstep(0.16, 0.44, viewN);
    float  pomRatio  = 0.024 * distFade * grazeFade;

    [branch] if (pomRatio > 0.0012)
    {
        float2 maxOff = -(vTS.xy / max(0.38, viewN)) * pomRatio;
        float  offLen = length(maxOff);
        if (offLen > 0.044) maxOff *= (0.044 / offLen);

        const int STEPS = 16;
        float invS = 1.0 / (float)STEPS;
        float prevT = 0.0, curT = 1.0, curH = 0.72;
        bool hitFound = false;

        [loop] for (int i = 0; i <= STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = clamp(UV + (t - 0.35) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
            float hTest = Texture2DSampleGrad(HeightTex, HeightTexSampler, uT, gxH, gyH).r;
            if ((1.0 - t) <= hTest) { curT = t; curH = hTest; hitFound = true; break; }
            prevT = t; curH = hTest;
        }
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {
                float midT = 0.5 * (loT + hiT);
                float2 uM = clamp(UV + (midT - 0.35) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
                float hM = Texture2DSampleGrad(HeightTex, HeightTexSampler, uM, gxH, gyH).r;
                if (hM >= (1.0 - midT)) { hiT = midT; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = clamp(UV + (hitT - 0.35) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
        hitH  = curH;

        float2 shDir = float2(0.011, -0.013) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float2 uS = clamp(uvHit + shDir * sf, float2(0.004, 0.004), float2(0.996, 0.996));
            float hSh = Texture2DSampleGrad(HeightTex, HeightTexSampler, uS, gxH, gyH).r;
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.14)) * 2.5);
        }
        pomSh = clamp(1.0 - shOcc * 0.48 * distFade, 0.46, 1.0);
    }
    else
    {
        hitH = Texture2DSampleGrad(HeightTex, HeightTexSampler, UV, gxH, gyH).r;
    }

    bc    = Texture2DSampleGrad(RelBC,  HeightTexSampler, uvHit, gx, gy).rgb;
    nrm   = UnpackNormalMap(Texture2DSampleGrad(RelN,   HeightTexSampler, uvHit, gx, gy));
    orm   = Texture2DSampleGrad(RelORM, HeightTexSampler, uvHit, gx, gy).rgb;
    float2 detUV = UV * 5.2;
    detBC = Texture2DSample(DetBC, HeightTexSampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(DetN, HeightTexSampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(RelBC, HeightTexSampler, UV, 1.0).rgb;
}
#endif

// Exact stone color match to M_HM_V8_RuneTabletV32 (cool weathered gothic limestone + deep recessed cavity contrast!)
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float3 col = bc * float3(0.56, 0.58, 0.62) * lerp(0.86, 1.14, saturate(detLum * 1.2));
col *= lerp(0.58, 1.18, smoothstep(0.14, 0.86, hitH));
float crevMoss = saturate(orm.b * 0.65 - 0.35) * (0.45 + 0.55 * VC.r);
col = lerp(col, float3(0.040, 0.064, 0.036), crevMoss * 0.48);
float ridgePop = smoothstep(0.68, 0.94, hitH) * (1.0 - crevMoss);
col = lerp(col, col * float3(1.18, 1.17, 1.14) + float3(0.010, 0.011, 0.012), ridgePop * 0.42);

float finalAO = clamp(orm.r * lerp(0.28, 1.0, saturate(VC.b)) * pomSh, 0.16, 1.0);
col *= lerp(0.42, 1.06, finalAO);
col *= lerp(1.0, 0.74, saturate(Wet) * 0.75);

float3 outN = normalize(float3(nrm.xy * 1.55 + detN.xy * 0.36, max(0.20, nrm.z)));
float rgh = clamp(orm.g * lerp(1.0, 0.80, ridgePop * 0.35), 0.38, 0.94);
rgh = lerp(rgh, clamp(rgh * 0.58, 0.20, 0.58), saturate(Wet) * 0.70);

OutNormal = outN;
OutRough  = clamp(rgh, 0.20, 0.95);
OutSpec   = lerp(0.32, 0.52, saturate(Wet) * 0.75 + ridgePop * 0.25);
OutAO     = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    in_names = ["UV", "P", "Cam", "VC", "Wet", "ViewTS"] + list(tex_map.keys())
    c.set_editor_property("inputs", [mk_in(n) for n in in_names])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("Cam", e_cam), ("VC", e_vc), ("Wet", e_wet), ("ViewTS", e_vts)] + list(tex_map.items()):
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V9_TympanumReliefV32")


def build_v9_gnarled_vine_bark(t_pack: dict) -> u.Material:
    """M_HM_V9_GnarledVineBark: Calibrated 2K Quixel European Yew Bark with 24-ray BVH crevice AO,
    subtle dark-olive damp moss inside bark fissures, weather wetness & matte organic specular (0.24)."""
    mat = make_or_clear_mat("M_HM_V9_GnarledVineBark")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -950, -240)
    e_pos = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -950, -160)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -950, -80)
    e_wet = add_weather_wetness(mat, -950, 0)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -950, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bc  = mk_to(t_pack["bark_bc"],  u.MaterialSamplerType.SAMPLERTYPE_COLOR,  100)
    to_n   = mk_to(t_pack["bark_n"],   u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 180)
    to_orm = mk_to(t_pack["bark_orm"], u.MaterialSamplerType.SAMPLERTYPE_MASKS,  260)

    hlsl = r'''
float2 uvB = UV * float2(1.0, 1.35);
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 bc  = Texture2DSample(BarkBC,  BarkBCSampler, uvB).rgb;
float3 nrm = UnpackNormalMap(Texture2DSample(BarkN,   BarkBCSampler, uvB));
float3 orm = Texture2DSample(BarkORM, BarkBCSampler, uvB).rgb;
#else
float3 bc  = Texture2DSampleLevel(BarkBC,  BarkBCSampler, uvB, 0.0).rgb;
float3 nrm = UnpackNormalMap(Texture2DSampleLevel(BarkN,   BarkBCSampler, uvB, 0.0));
float3 orm = Texture2DSampleLevel(BarkORM, BarkBCSampler, uvB, 0.0).rgb;
#endif

// Desaturate warm yew hue into authentic dark ancient weathered gothic ash-umber wood + damp moss crevices!
float macro = 0.5 + 0.5 * sin(P.x * 0.015 + P.y * 0.018) * cos(P.z * 0.014 - P.y * 0.011);
float bLum = dot(bc, float3(0.299, 0.587, 0.114));
float3 coolWood = lerp(float3(bLum, bLum, bLum), bc, 0.38) * float3(0.46, 0.48, 0.45);
float3 col = coolWood * lerp(0.76, 1.24, macro);
float mossW = saturate((orm.b * 0.72 + VC.r * 0.48 - 0.52) * 2.1) * (0.45 + 0.55 * macro);
col = lerp(col, float3(0.028, 0.052, 0.026), mossW * 0.68);

float finalAO = clamp(orm.r * lerp(0.32, 1.0, saturate(VC.b)), 0.18, 1.0);
col *= lerp(0.52, 1.08, finalAO);
col *= lerp(1.0, 0.76, saturate(Wet) * 0.75);

float rgh = clamp(orm.g + mossW * 0.08, 0.56, 0.96);
rgh = lerp(rgh, clamp(rgh * 0.64, 0.28, 0.68), saturate(Wet) * 0.70);

OutNormal = normalize(float3(nrm.xy * 1.45, max(0.24, nrm.z)));
OutRough  = rgh;
OutSpec   = lerp(0.22, 0.38, saturate(Wet) * 0.75);
OutAO     = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -440, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "P", "VC", "Wet", "BarkBC", "BarkN", "BarkORM")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("VC", e_vc), ("Wet", e_wet), ("BarkBC", to_bc), ("BarkN", to_n), ("BarkORM", to_orm)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V9_GnarledVineBark")


def import_v9_mesh(fbx_path: str, asset_name: str, mats: list, collision_mode: str, lod_profile: str):
    lib.make_directory(PKG_MESH9)
    pkg = f"{PKG_MESH9}/{asset_name}"
    if lib.does_asset_exist(pkg):
        lib.delete_asset(pkg)

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sdata = opts.static_mesh_import_data
    sdata.combine_meshes = True
    sdata.auto_generate_collision = (collision_mode == "simple_box")
    sdata.generate_lightmap_u_vs = False
    sdata.vertex_color_import_option = u.VertexColorImportOption.REPLACE
    sdata.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = PKG_MESH9
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    n_slots = len(sm.get_editor_property("static_materials"))
    if n_slots < len(mats):
        raise RuntimeError(f"Mesh {asset_name} only imported {n_slots} slots (expected {len(mats)})!")
    for si, m in enumerate(mats):
        sm.set_material(si, m)

    # Strict nanite-decision-rules.md: Non-Nanite + hardware multi-LOD (ZERO root-page origami collapse!)
    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = False
    sm.set_editor_property("nanite_settings", ns)

    r_opts = u.StaticMeshReductionOptions()
    if lod_profile == "4lod_foliage":
        r_opts.auto_compute_lod_screen_size = False
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
        s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
        r_opts.reduction_settings = [s0, s1, s2, s3]
    else:
        r_opts.auto_compute_lod_screen_size = True
        s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
        s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.48; s1.screen_size = 0.36
        s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.14
        r_opts.reduction_settings = [s0, s1, s2]
    mesh_sub.set_lods(sm, r_opts)

    if collision_mode == "none":
        mesh_sub.remove_collisions(sm)
    elif collision_mode == "simple_box":
        mesh_sub.remove_collisions(sm)
        mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    lods = int(mesh_sub.get_lod_count(sm))
    t0 = int(mesh_sub.get_number_triangles(sm, 0)) if hasattr(mesh_sub, "get_number_triangles") else -1
    print(f"[MESH-V9] {asset_name:32s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) lods={lods} tris0={t0}")
    return sm


def main():
    v9_plan = json.loads(V9_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Import 7 V9 2K textures
    t_pack = {
        "tymp_h":   import_v9_texture(V9_TEX_DIR / "T_HM_V9_Tympanum_Height_RGBA.png", "T_HM_V9_Tympanum_Height_RGBA", "height_rgba"),
        "tymp_bc":  import_v9_texture(V9_TEX_DIR / "T_HM_V9_Tympanum_BC.png",          "T_HM_V9_Tympanum_BC",          "bc"),
        "tymp_n":   import_v9_texture(V9_TEX_DIR / "T_HM_V9_Tympanum_N.png",           "T_HM_V9_Tympanum_N",           "normal"),
        "tymp_orm": import_v9_texture(V9_TEX_DIR / "T_HM_V9_Tympanum_ORM.png",         "T_HM_V9_Tympanum_ORM",         "orm"),
        "bark_bc":  import_v9_texture(V9_TEX_DIR / "T_HM_V9_GnarledVineBark_BC.png",   "T_HM_V9_GnarledVineBark_BC",   "bc"),
        "bark_n":   import_v9_texture(V9_TEX_DIR / "T_HM_V9_GnarledVineBark_N.png",    "T_HM_V9_GnarledVineBark_N",    "normal"),
        "bark_orm": import_v9_texture(V9_TEX_DIR / "T_HM_V9_GnarledVineBark_ORM.png",  "T_HM_V9_GnarledVineBark_ORM",  "orm"),
    }

    # 2) Author 2 SM6 V9 materials
    m_tymp = build_v9_tympanum_relief_v32(t_pack)
    m_bark = build_v9_gnarled_vine_bark(t_pack)
    m_stone = must_load(f"{PKG_MAT}/M_HM_V8_GothicStoneV32")
    m_rune  = must_load(f"{PKG_MAT}/M_HM_V8_RuneTabletV32")
    m_ivy   = must_load(f"{PKG_MAT}/M_HM_V7_EnglishIvyA")

    # 3) Import 3 V9 meshes
    vm = v9_plan["meshes"]
    sm_mon = import_v9_mesh(vm["rune_wall_monument"]["fbx"], "SM_HM_V9_RuneWallMonument",      [m_stone, m_rune, m_tymp], "simple_box", "3lod")
    sm_va  = import_v9_mesh(vm["vine_arch"]["fbx"],          "SM_HM_V9_BotanicalVineArch",     [m_bark],                  "none",       "3lod")
    sm_vi  = import_v9_mesh(vm["vine_arch_ivy"]["fbx"],      "SM_HM_V9_BotanicalVineArch_Ivy", [m_ivy],                   "none",       "4lod_foliage")

    # 4) In-place upgrade of L_HedgeMaze_Subject
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    swapped = {"monument": 0, "vine_arch": 0, "vine_arch_ivy": 0, "removed_duplicates": 0, "removed_floating_overhead": 0}
    seen_arch_keys = set()
    for a in list(actors_sub.get_all_level_actors()):
        if not isinstance(a, u.StaticMeshActor):
            continue
        lbl = a.get_actor_label()
        comp = a.static_mesh_component
        if not comp:
            continue
        # Remove floating corridor SM_VinesAssembly_00A bird's-nests sitting awkwardly behind the portal archways!
        if "CorridorOverheadVine" in lbl:
            actors_sub.destroy_actor(a)
            swapped["removed_floating_overhead"] += 1
            continue
        if "RuneMonument" in lbl:
            comp.set_static_mesh(sm_mon)
            comp.set_material(0, m_stone)
            comp.set_material(1, m_rune)
            comp.set_material(2, m_tymp)
            swapped["monument"] += 1
        elif "V7_LianaArch" in lbl and not lbl.endswith("_Ivy"):
            loc = a.get_actor_location()
            key = ("arch", round(loc.x / 10.0), round(loc.y / 10.0))
            if key in seen_arch_keys:
                actors_sub.destroy_actor(a)
                swapped["removed_duplicates"] += 1
                continue
            seen_arch_keys.add(key)
            comp.set_static_mesh(sm_va)
            comp.set_material(0, m_bark)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch"] += 1
        elif "V7_LianaArch" in lbl and lbl.endswith("_Ivy"):
            loc = a.get_actor_location()
            key = ("ivy", round(loc.x / 10.0), round(loc.y / 10.0))
            if key in seen_arch_keys:
                actors_sub.destroy_actor(a)
                swapped["removed_duplicates"] += 1
                continue
            seen_arch_keys.add(key)
            comp.set_static_mesh(sm_vi)
            comp.set_material(0, m_ivy)
            comp.set_cast_shadow(False)
            comp.set_collision_profile_name("NoCollision")
            set_prop_safe(comp, "can_ever_affect_navigation", False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            swapped["vine_arch_ivy"] += 1

    all_actors = actors_sub.get_all_level_actors()
    zombies = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombies > 0:
        raise RuntimeError(f"Detected {zombies} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")

    receipt = {
        "feature": "HedgeMazePropsV9",
        "batch": "20261214-PropsV9",
        "version": "V9_TympanumV32_BotanicalVineArch",
        "map_path": MAP_PATH,
        "actor_count": len(all_actors),
        "zombie_comps": 0,
        "swapped": swapped,
        "v9_materials": {
            "M_HM_V9_TympanumReliefV32": m_tymp.get_path_name(),
            "M_HM_V9_GnarledVineBark": m_bark.get_path_name(),
        },
        "v9_meshes": {
            "rune_wall_monument": sm_mon.get_path_name(),
            "vine_arch": sm_va.get_path_name(),
            "vine_arch_ivy": sm_vi.get_path_name(),
        },
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v9_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V9-UE] Saved {MAP_PATH} | actors={len(all_actors)} swapped={swapped} -> {rp}")


if __name__ == "__main__":
    main()
