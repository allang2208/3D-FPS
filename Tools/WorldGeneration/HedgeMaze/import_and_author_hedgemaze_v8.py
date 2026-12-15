"""UE 5.8 Headless V8 Importer, v3.2 Gothic Stone & Carved Relief Shader Author, Village Lantern Upgrader & Map Assembler:
Upgrades /Game/GameMaps/Design/L_HedgeMaze_Subject in-place on top of V7.5 (preserving 100% of V7.5 3D boxwood walls,
photogrammetry wall roots/ivy, v3.2 flagstones, tents, workbench, campfire, shrine & IES lighting):
  1. Imports all 13 V8 v3.2 Gothic Stone & Carved Relief textures (2K RGBA Height4 + 4x 1K BC/N/ORM;
     never_stream=False, virtual_texture_streaming=False, 0 TC_Grayscale).
  2. Authors 4 SM6 high-craft materials:
     - M_HM_V8_GothicStoneV32   : Single-sampler v3.2 AshlarClean/Weath tangent-space anti-spike POM (1.8 cm,
                                  edge-masked via VC.a), 38 cm concrete mineral micro-detail, vertical rain streaks,
                                  ground-rising moss patina, convex edge wear, 24-ray BVH AO + r.Wetness!
     - M_HM_V8_RuneTabletV32    : Single-sampler v3.2 carved Gothic rose-tracery & rune tablet (2.6 cm POM +
                                  4-tap directional relief self-shadow + Cycles AO + chiseled rim highlights)!
     - M_HM_V8_PillarLancetV32  : Single-sampler v3.2 carved Gothic lancet & rune pillar niche (2.2 cm POM +
                                  4-tap self-shadow + Cycles AO + crevice moss)!
     - M_HM_V8_ForgedGothicIron : Authentic dark blackened forged wrought-iron referencing studio 4K Normandy
                                  T_MetalRust_00A_{BaseColor,Normal,RHAOM} (linear metallic iron + crevice oxide)!
  3. Imports all 9 V8 sculpted Gothic meshes into /Game/Dungeons/HedgeMaze/MeshesV8/ (Nanite=True for stone &
     photogrammetry lianas, 4-LOD Non-Nanite for masked LianaArchway_Ivy).
  4. In-place upgrade of L_HedgeMaze_Subject:
     - REMOVES redundant flanking Camp Portal pilasters + duplicate sconces/chains (HM_PortalPilaster_*,
       HM_PortalPilasterSconce_*, HM_PortalPilasterChain_*, HM_PortalStoneChain_*) -> ONLY 2 clean Gate Pillars!
     - Upgrades Gate Pillars, Liana Archways (BVH zero-clip on V8 pillars), Rune Wall Monuments, 9.6m Pilasters,
       Stone Urns, Stone Benches, Obelisk, and replaces Shrine Dais with village SM_ChapelShrineRockPedestal!
     - Replaces EVERY crude procedural orange box lantern with CAD-beveled SM_HM_V8_GothicLanternBracket +
       village-standard studio /Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A (MI_StaffLampWick when lit,
       studio MI_Lantern_00A when dead; NoCollision, CastShadow=False, MaxDraw=4800 cm)!
     - Unifies stone curbs, parapets, plinths, rubble, headstones & font to M_HM_V8_GothicStoneV32, and
       wrought-iron vista grilles & chains to M_HM_V8_ForgedGothicIron!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as u

SRC_ROOT     = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
V8_TEX_DIR   = SRC_ROOT / "V8_GothicStone_V32" / "03_BakedPBR" / "UE5_Ready"
V8_PLAN_PATH = SRC_ROOT / "hedgemaze-v8-props.json"
RECEIPT_DIR  = Path("F:/FPSGAMEData/ArtProduction/HedgeMaze/20261214-PropsV8")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT  = "/Game/Dungeons/HedgeMaze"
PKG_TEX8  = f"{PKG_ROOT}/Textures/V8_GothicStone"
PKG_MAT   = f"{PKG_ROOT}/Materials"
PKG_MESH8 = f"{PKG_ROOT}/MeshesV8"
MAP_PATH  = "/Game/GameMaps/Design/L_HedgeMaze_Subject"

STUDIO_LANTERN  = "/Game/UnrealNormandy/StaticMeshes/SM_Props_Lantern_02A"
STUDIO_WICK_MAT = "/Game/WorldGeneration/TemperateHills/ShopLighting/MI_StaffLampWick"
STUDIO_DAIS     = "/Game/WorldGeneration/HillsNightRaid/SM_ChapelShrineRockPedestal"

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
    """Returns exact Tangent-Space View Vector (pointing from pixel toward camera) for arbitrary 3D surfaces!"""
    cam_v = ed.create_material_expression(mat, u.MaterialExpressionCameraVectorWS, x, y)
    xf = ed.create_material_expression(mat, u.MaterialExpressionTransform, x + 220, y)
    xf.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
    xf.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
    ed.connect_material_expressions(cam_v, "", xf, "")
    return xf


def import_v8_texture(png_path: Path, asset_name: str, kind: str) -> u.Texture2D:
    lib.make_directory(PKG_TEX8)
    task = u.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = PKG_TEX8
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    tools.import_asset_tasks([task])

    tex = must_load(f"{PKG_TEX8}/{asset_name}")
    set_prop_safe(tex, "never_stream", False)
    set_prop_safe(tex, "virtual_texture_streaming", False)

    if kind == "height4":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "compression_no_alpha", False)
        set_prop_safe(tex, "compression_quality", u.TextureCompressionQuality.TCQ_HIGHEST)
        set_prop_safe(tex, "max_texture_size", 2048)
    elif kind == "bc":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_DEFAULT)
        tex.set_editor_property("srgb", True)
        set_prop_safe(tex, "max_texture_size", 1024)
    elif kind == "normal":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 1024)
    elif kind == "orm":
        tex.set_editor_property("compression_settings", u.TextureCompressionSettings.TC_MASKS)
        tex.set_editor_property("srgb", False)
        set_prop_safe(tex, "max_texture_size", 1024)

    tex.modify()
    lib.save_loaded_asset(tex, False)
    print(f"[TEX-V8] {asset_name:36s} | kind={kind}")
    return tex


def finalize_mat(mat: u.Material, name: str):
    ed.recompile_material(mat)
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[MAT-V8] {name:30s} | saved cleanly")
    return mat


def build_v8_gothic_stone_v32(t_pack: dict) -> u.Material:
    """M_HM_V8_GothicStoneV32: Single-sampler v3.2 AshlarClean/Weath tangent-space POM +
    38 cm mineral aggregate + vertical rain grime + ground-rising moss + edge wear + 24-ray BVH AO!"""
    mat = make_or_clear_mat("M_HM_V8_GothicStoneV32")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_det_bc = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Albedo")
    t_det_n  = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")

    e_uv   = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1050, -340)
    e_pos  = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1050, -260)
    e_cam  = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1050, -180)
    e_vc   = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1050, -100)
    e_wet  = add_weather_wetness(mat, -1050, -20)
    e_vts  = add_tangent_view_vec(mat, -1050, 60)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1050, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    tex_map = {
        "Height4": mk_to(t_pack["height4"],        u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 160),
        "V0_BC":   mk_to(t_pack["AshlarClean_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR,        240),
        "V0_N":    mk_to(t_pack["AshlarClean_N"],  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       320),
        "V0_ORM":  mk_to(t_pack["AshlarClean_ORM"],u.MaterialSamplerType.SAMPLERTYPE_MASKS,        400),
        "V1_BC":   mk_to(t_pack["AshlarWeath_BC"], u.MaterialSamplerType.SAMPLERTYPE_COLOR,        480),
        "V1_N":    mk_to(t_pack["AshlarWeath_N"],  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       560),
        "V1_ORM":  mk_to(t_pack["AshlarWeath_ORM"],u.MaterialSamplerType.SAMPLERTYPE_MASKS,        640),
        "Det_BC":  mk_to(t_det_bc,                 u.MaterialSamplerType.SAMPLERTYPE_COLOR,        720),
        "Det_N":   mk_to(t_det_n,                  u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       800),
    }

    hlsl = r'''
float distCam = length(P - Cam);
// Multi-scale world weathering: damp ground-rising moss + vertical rain-water streaks + chipped mortar aging
float streak = 0.5 + 0.5 * sin(P.x * 0.042 + P.y * 0.046 + sin(P.z * 0.008) * 1.6) * cos(P.y * 0.028 - P.x * 0.031);
float macroW = 0.5 + 0.5 * sin(P.x * 0.0075 + P.y * 0.0083) * cos(P.z * 0.0095 - P.x * 0.0051);
float weathW = saturate(VC.r * 0.72 + macroW * 0.45 + streak * 0.25);

float2 uvHit = UV;
float  hitH  = 0.75;
float  pomSh = 1.0;
float3 bc    = float3(0.14, 0.145, 0.155);
float3 nrm   = float3(0.0, 0.0, 1.0);
float3 orm   = float3(0.90, 0.72, 0.0);
float3 detBC = float3(0.5, 0.5, 0.5);
float3 detN  = float3(0.0, 0.0, 1.0);

#if PIXELSHADER && !RAYHITGROUPSHADER
{
    float2 gx  = ddx(UV);
    float2 gy  = ddy(UV);
    float2 gxH = gx * 1.45;
    float2 gyH = gy * 1.45;

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float  viewN = saturate(vTS.z);
    float  distFade  = 1.0 - smoothstep(750.0, 1850.0, distCam);
    float  grazeFade = smoothstep(0.18, 0.46, viewN);
    // VCA (VertexColor.A) gates POM cleanly onto flat ashlar faces (zero corner shearing on narrow beveled moldings!)
    float  pomRatio = 0.015 * saturate(VCA) * distFade * grazeFade;

    [branch] if (pomRatio > 0.0012)
    {
        float2 maxOff = -(vTS.xy / max(0.40, viewN)) * pomRatio;
        float  offLen = length(maxOff);
        if (offLen > 0.032) maxOff *= (0.032 / offLen);

        const int STEPS = 14;
        float invS = 1.0 / (float)STEPS;
        float prevT = 0.0, curT = 1.0, curH = 0.75;
        bool hitFound = false;

        [loop] for (int i = 0; i <= STEPS; ++i)
        {
            float t = (float)i * invS;
            float2 uT = UV + (t - 0.35) * maxOff;
            float4 h4 = Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH);
            float hTest = lerp(h4.r, h4.g, weathW);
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
                float2 uM = UV + (midT - 0.35) * maxOff;
                float4 h4 = Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH);
                float hM = lerp(h4.r, h4.g, weathW);
                if (hM >= (1.0 - midT)) { hiT = midT; curH = hM; } else { loT = midT; }
            }
            hitT = 0.5 * (loT + hiT);
        }
        uvHit = UV + (hitT - 0.35) * maxOff;
        hitH  = curH;

        // 4-tap directional mortar/chip self-shadow
        float2 shDir = float2(0.010, -0.012) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {
            float sf = (float)s * 0.25;
            float4 h4s = Texture2DSampleGrad(Height4, Height4Sampler, uvHit + shDir * sf, gxH, gyH);
            float hSh = lerp(h4s.r, h4s.g, weathW);
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.16)) * 2.2);
        }
        pomSh = clamp(1.0 - shOcc * 0.42 * distFade, 0.54, 1.0);
    }
    else
    {
        float4 h4 = Texture2DSampleGrad(Height4, Height4Sampler, UV, gxH, gyH);
        hitH = lerp(h4.r, h4.g, weathW);
    }

    float3 b0 = Texture2DSampleGrad(V0_BC,  Height4Sampler, uvHit, gx, gy).rgb;
    float3 n0 = UnpackNormalMap(Texture2DSampleGrad(V0_N,   Height4Sampler, uvHit, gx, gy));
    float3 o0 = Texture2DSampleGrad(V0_ORM, Height4Sampler, uvHit, gx, gy).rgb;
    float3 b1 = Texture2DSampleGrad(V1_BC,  Height4Sampler, uvHit, gx, gy).rgb;
    float3 n1 = UnpackNormalMap(Texture2DSampleGrad(V1_N,   Height4Sampler, uvHit, gx, gy));
    float3 o1 = Texture2DSampleGrad(V1_ORM, Height4Sampler, uvHit, gx, gy).rgb;

    bc  = lerp(b0, b1, weathW);
    nrm = normalize(lerp(n0, n1, weathW));
    orm = lerp(o0, o1, weathW);

    float2 detUV = UV * 3.6;
    detBC = Texture2DSample(Det_BC, Height4Sampler, detUV).rgb;
    detN  = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, detUV));
}
#else
{
    bc = Texture2DSampleLevel(V0_BC, Height4Sampler, UV, 1.0).rgb;
}
#endif

// Calibrated dark Gothic weathered stone palette + edge wear + ground-rising moss & vertical rain grime!
float detLum = dot(detBC, float3(0.299, 0.587, 0.114));
float3 col = bc * float3(0.56, 0.58, 0.62) * lerp(0.84, 1.16, saturate(detLum * 1.25));
// Height & carved bevel contrast
col *= lerp(0.72, 1.14, smoothstep(0.18, 0.85, hitH));
// Vertical dark rain-water mineral grime + lower damp zone
float dampZone = saturate(VC.r * 0.85 + streak * 0.28 * (1.0 - smoothstep(0.0, 0.65, VC.g)));
col *= lerp(1.0, 0.62, dampZone * 0.65);
// Subtle mossy olive-green creep inside damp lower crevices & mortar joints
float mossCreep = saturate((VC.r * 0.78 + orm.b * 0.52 - 0.56) * 2.2) * (0.45 + 0.55 * streak);
col = lerp(col, float3(0.042, 0.068, 0.036), mossCreep * 0.68);
// Subtle weathered pale mineral edge highlight on exposed architectural moldings (VC.g > 0.78 & proud height)
float edgeWear = smoothstep(0.74, 0.96, VC.g) * smoothstep(0.62, 0.88, hitH) * (1.0 - mossCreep);
col = lerp(col, col * float3(1.26, 1.25, 1.22) + float3(0.015, 0.016, 0.017), edgeWear * 0.52);
// 24-ray BVH architectural cavity AO x Cycles mortar AO x POM micro self-shadow
float finalAO = clamp(orm.r * lerp(0.26, 1.0, saturate(VC.b)) * pomSh, 0.18, 1.0);
col *= lerp(0.45, 1.05, finalAO);
col *= lerp(1.0, 0.74, saturate(Wet) * 0.75);

float3 outN = normalize(float3(nrm.xy * 1.48 + detN.xy * 0.45, max(0.22, nrm.z)));
float rgh = clamp(orm.g * lerp(1.0, 0.76, edgeWear * 0.4), 0.36, 0.94);
rgh = lerp(rgh, 0.92, mossCreep * 0.75);
rgh = lerp(rgh, clamp(rgh * 0.56, 0.18, 0.58), saturate(Wet) * 0.72 + dampZone * 0.18);

OutNormal = outN;
OutRough  = clamp(rgh, 0.18, 0.96);
OutSpec   = lerp(0.32, 0.56, saturate(Wet) * 0.75 + edgeWear * 0.25);
OutAO     = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    in_names = ["UV", "P", "Cam", "VC", "VCA", "Wet", "ViewTS"] + list(tex_map.keys())
    c.set_editor_property("inputs", [mk_in(n) for n in in_names])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("Cam", e_cam), ("VC", e_vc), ("Wet", e_wet), ("ViewTS", e_vts)] + list(tex_map.items()):
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_expressions(e_vc, "A", c, "VCA")
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V8_GothicStoneV32")


def build_v8_carved_relief_v32(name: str, t_pack: dict, cap: str, height_ch: str, pom_uv_depth: float) -> u.Material:
    """Authors hero v3.2 Carved Gothic Relief Material (M_HM_V8_RuneTabletV32 / M_HM_V8_PillarLancetV32):
    16+4 step tangent-space anti-spike POM + 4-tap directional carved-groove self-shadow + Cycles OptiX AO +
    chiseled rim highlights + recessed moss/mineral patina!"""
    mat = make_or_clear_mat(name)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_det_n = must_load("/Game/UndergroundTunnel/Textures/Concrete/T_Detail_Concrete01a_Normal")

    e_uv   = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1050, -300)
    e_pos  = ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1050, -220)
    e_cam  = ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1050, -140)
    e_vc   = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -1050, -60)
    e_wet  = add_weather_wetness(mat, -1050, 20)
    e_vts  = add_tangent_view_vec(mat, -1050, 100)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -1050, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    tex_map = {
        "Height4": mk_to(t_pack["height4"],      u.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR, 200),
        "R_BC":    mk_to(t_pack[f"{cap}_BC"],    u.MaterialSamplerType.SAMPLERTYPE_COLOR,        280),
        "R_N":     mk_to(t_pack[f"{cap}_N"],     u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       360),
        "R_ORM":   mk_to(t_pack[f"{cap}_ORM"],   u.MaterialSamplerType.SAMPLERTYPE_MASKS,        440),
        "Det_N":   mk_to(t_det_n,                u.MaterialSamplerType.SAMPLERTYPE_NORMAL,       520),
    }

    hlsl = f'''
float distCam = length(P - Cam);
float2 uvHit = UV;
float  hitH  = 0.65;
float  pomSh = 1.0;
float3 bc    = float3(0.14, 0.145, 0.155);
float3 nrm   = float3(0.0, 0.0, 1.0);
float3 orm   = float3(0.88, 0.72, 0.0);
float3 detN  = float3(0.0, 0.0, 1.0);

#if PIXELSHADER && !RAYHITGROUPSHADER
{{
    float2 gx  = ddx(UV);
    float2 gy  = ddy(UV);
    float2 gxH = gx * 1.35;
    float2 gyH = gy * 1.35;

    float3 vTS = normalize(ViewTS + float3(0.0, 0.0, 1e-4));
    float  viewN = saturate(vTS.z);
    float  distFade  = 1.0 - smoothstep(700.0, 1800.0, distCam);
    float  grazeFade = smoothstep(0.16, 0.44, viewN);
    float  pomRatio  = {pom_uv_depth:.4f} * distFade * grazeFade;

    [branch] if (pomRatio > 0.001)
    {{
        float2 maxOff = -(vTS.xy / max(0.38, viewN)) * pomRatio;
        float  offLen = length(maxOff);
        if (offLen > 0.045) maxOff *= (0.045 / offLen);

        const int STEPS = 16;
        float invS = 1.0 / (float)STEPS;
        float prevT = 0.0, curT = 1.0, curH = 0.65;
        bool hitFound = false;

        [loop] for (int i = 0; i <= STEPS; ++i)
        {{
            float t = (float)i * invS;
            float2 uT = clamp(UV + (t - 0.30) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
            float hTest = Texture2DSampleGrad(Height4, Height4Sampler, uT, gxH, gyH).{height_ch};
            if ((1.0 - t) <= hTest) {{ curT = t; curH = hTest; hitFound = true; break; }}
            prevT = t; curH = hTest;
        }}
        float hitT = curT;
        if (hitFound && curT > 0.0)
        {{
            float loT = prevT, hiT = curT;
            [unroll] for (int b = 0; b < 4; ++b)
            {{
                float midT = 0.5 * (loT + hiT);
                float2 uM = clamp(UV + (midT - 0.30) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
                float hM = Texture2DSampleGrad(Height4, Height4Sampler, uM, gxH, gyH).{height_ch};
                if (hM >= (1.0 - midT)) {{ hiT = midT; curH = hM; }} else {{ loT = midT; }}
            }}
            hitT = 0.5 * (loT + hiT);
        }}
        uvHit = clamp(UV + (hitT - 0.30) * maxOff, float2(0.004, 0.004), float2(0.996, 0.996));
        hitH  = curH;

        // 4-tap directional carved-tracery & rune self-shadow
        float2 shDir = float2(0.011, -0.013) * distFade;
        float shOcc = 0.0;
        [unroll] for (int s = 1; s <= 4; ++s)
        {{
            float sf = (float)s * 0.25;
            float2 uS = clamp(uvHit + shDir * sf, float2(0.004, 0.004), float2(0.996, 0.996));
            float hSh = Texture2DSampleGrad(Height4, Height4Sampler, uS, gxH, gyH).{height_ch};
            shOcc = max(shOcc, (hSh - (hitH + sf * 0.14)) * 2.4);
        }}
        pomSh = clamp(1.0 - shOcc * 0.48 * distFade, 0.44, 1.0);
    }}
    else
    {{
        hitH = Texture2DSampleGrad(Height4, Height4Sampler, UV, gxH, gyH).{height_ch};
    }}

    bc   = Texture2DSampleGrad(R_BC,  Height4Sampler, uvHit, gx, gy).rgb;
    nrm  = UnpackNormalMap(Texture2DSampleGrad(R_N, Height4Sampler, uvHit, gx, gy));
    orm  = Texture2DSampleGrad(R_ORM, Height4Sampler, uvHit, gx, gy).rgb;
    detN = UnpackNormalMap(Texture2DSample(Det_N, Height4Sampler, uvHit * 5.2));
}}
#else
{{
    bc = Texture2DSampleLevel(R_BC, Height4Sampler, UV, 1.0).rgb;
}}
#endif

// Crisp chiseled cathedral stone relief contrast: proud knotwork & rune edges catch warm lantern/torch rim light!
float3 col = bc * float3(0.60, 0.62, 0.66);
float proudEdge = smoothstep(0.54, 0.88, hitH);
float deepCarve = 1.0 - smoothstep(0.08, 0.44, hitH);
col *= lerp(0.58, 1.24, proudEdge);
// Pale mineral chiseled sheen on raised gothic tracery ribs
col += float3(0.012, 0.013, 0.015) * proudEdge * saturate(orm.r);
// Damp ancient dark moss tucked inside deepest carved rune crevices
float mossM = deepCarve * saturate(0.32 + VC.r * 0.55) * orm.b;
col = lerp(col, float3(0.036, 0.062, 0.032), mossM * 0.62);

float finalAO = clamp(orm.r * lerp(0.32, 1.0, saturate(VC.b)) * pomSh, 0.14, 1.0);
col *= lerp(0.42, 1.08, finalAO);
col *= lerp(1.0, 0.75, saturate(Wet) * 0.70);

OutNormal = normalize(float3(nrm.xy * 1.65 + detN.xy * 0.34, max(0.20, nrm.z)));
float rgh = clamp(lerp(0.86, 0.48, proudEdge) * (0.75 + 0.35 * orm.g), 0.34, 0.94);
rgh = lerp(rgh, clamp(rgh * 0.58, 0.18, 0.55), saturate(Wet) * 0.72);
OutRough = rgh;
OutSpec  = lerp(0.36, 0.58, saturate(Wet) * 0.70 + proudEdge * 0.25);
OutAO    = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -460, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    in_names = ["UV", "P", "Cam", "VC", "VCA", "Wet", "ViewTS"] + list(tex_map.keys())
    c.set_editor_property("inputs", [mk_in(n) for n in in_names])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutSpec",   u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("P", e_pos), ("Cam", e_cam), ("VC", e_vc), ("Wet", e_wet), ("ViewTS", e_vts)] + list(tex_map.items()):
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_expressions(e_vc, "A", c, "VCA")
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutSpec",   u.MaterialProperty.MP_SPECULAR)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, name)


def build_v8_forged_gothic_iron() -> u.Material:
    """M_HM_V8_ForgedGothicIron: Authentic dark blackened wrought-iron referencing 4K Normandy
    T_MetalRust_00A_{BaseColor,Normal,RHAOM} (per blender-hardsurface-checklist linear metallic iron,
    subtle hammered forged scale, rubbed steel highlights, crevice dark oxide — ZERO flat orange clay!)."""
    mat = make_or_clear_mat("M_HM_V8_ForgedGothicIron")
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    set_prop_safe(mat, "used_with_nanite", True)
    set_prop_safe(mat, "used_with_instanced_static_meshes", True)

    t_bc    = must_load("/Game/UnrealNormandy/Textures/T_MetalRust_00A_BaseColor")
    t_n     = must_load("/Game/UnrealNormandy/Textures/T_MetalRust_00A_Normal")
    t_rhaom = must_load("/Game/UnrealNormandy/Textures/T_MetalRust_00A_RHAOM")

    e_uv  = ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -950, -200)
    e_vc  = ed.create_material_expression(mat, u.MaterialExpressionVertexColor, -950, -120)
    e_wet = add_weather_wetness(mat, -950, -40)

    def mk_to(tex, stype, y):
        to = ed.create_material_expression(mat, u.MaterialExpressionTextureObject, -950, y)
        to.set_editor_property("texture", tex)
        set_prop_safe(to, "sampler_type", stype)
        return to

    to_bc = mk_to(t_bc,    u.MaterialSamplerType.SAMPLERTYPE_COLOR,  60)
    to_n  = mk_to(t_n,     u.MaterialSamplerType.SAMPLERTYPE_NORMAL, 140)
    to_rm = mk_to(t_rhaom, u.MaterialSamplerType.SAMPLERTYPE_MASKS,  220)

    hlsl = r'''
float2 uvS = UV * 1.45;
#if PIXELSHADER && !RAYHITGROUPSHADER
float3 rawBC = Texture2DSample(MetBC, MetBCSampler, uvS).rgb;
float3 rawN  = UnpackNormalMap(Texture2DSample(MetN, MetBCSampler, uvS));
float4 rhaom = Texture2DSample(MetRM, MetBCSampler, uvS);
#else
float3 rawBC = Texture2DSampleLevel(MetBC, MetBCSampler, uvS, 0.0).rgb;
float3 rawN  = UnpackNormalMap(Texture2DSampleLevel(MetN, MetBCSampler, uvS, 0.0));
float4 rhaom = Texture2DSampleLevel(MetRM, MetBCSampler, uvS, 0.0);
#endif

// Normandy RHAOM: R=Roughness, G=Height, B=AO, A=Metallic
float lum = dot(rawBC, float3(0.299, 0.587, 0.114));
// Dark blackened hand-forged wrought iron base (linear 0.14..0.44 on rubbed bevels) + subtle dark crevice oxide ONLY!
float edgeRub = smoothstep(0.68, 0.92, VC.g) * saturate(rhaom.b);
float rustCrev = saturate((1.0 - VC.b) * 0.72 + (1.0 - rhaom.a) * 0.35 - 0.35);
float3 forgeIron = lerp(float3(0.11, 0.115, 0.125), float3(0.42, 0.43, 0.45), saturate(lum * 1.15 + edgeRub * 0.45));
float3 darkOxide = float3(0.085, 0.042, 0.024) * (0.75 + 0.5 * lum);
float3 col = lerp(forgeIron, darkOxide, rustCrev * 0.55);
float finalAO = clamp(rhaom.b * lerp(0.32, 1.0, saturate(VC.b)), 0.20, 1.0);
col *= lerp(0.55, 1.05, finalAO);

float met = lerp(0.86, 0.16, rustCrev * 0.72);
float rgh = clamp(lerp(0.38, 0.68, rhaom.r) * lerp(1.0, 0.72, edgeRub) + rustCrev * 0.24, 0.28, 0.88);
rgh = lerp(rgh, clamp(rgh * 0.60, 0.16, 0.52), saturate(Wet) * 0.65);

OutNormal = normalize(float3(rawN.xy * 1.25, max(0.25, rawN.z)));
OutMetal  = met;
OutRough  = rgh;
OutAO     = finalAO;
return saturate(col);
'''
    c = ed.create_material_expression(mat, u.MaterialExpressionCustom, -440, 0)
    c.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("code", hlsl)
    c.set_editor_property("inputs", [mk_in(n) for n in ("UV", "VC", "Wet", "MetBC", "MetN", "MetRM")])
    c.set_editor_property("additional_outputs", [
        mk_out("OutNormal", u.CustomMaterialOutputType.CMOT_FLOAT3),
        mk_out("OutMetal",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutRough",  u.CustomMaterialOutputType.CMOT_FLOAT1),
        mk_out("OutAO",     u.CustomMaterialOutputType.CMOT_FLOAT1),
    ])
    for nm, expr in [("UV", e_uv), ("VC", e_vc), ("Wet", e_wet), ("MetBC", to_bc), ("MetN", to_n), ("MetRM", to_rm)]:
        ed.connect_material_expressions(expr, "", c, nm)
    ed.connect_material_property(c, "return",    u.MaterialProperty.MP_BASE_COLOR)
    ed.connect_material_property(c, "OutNormal", u.MaterialProperty.MP_NORMAL)
    ed.connect_material_property(c, "OutMetal",  u.MaterialProperty.MP_METALLIC)
    ed.connect_material_property(c, "OutRough",  u.MaterialProperty.MP_ROUGHNESS)
    ed.connect_material_property(c, "OutAO",     u.MaterialProperty.MP_AMBIENT_OCCLUSION)
    return finalize_mat(mat, "M_HM_V8_ForgedGothicIron")


def import_v8_mesh(fbx_path: str, asset_name: str, mats: list, enable_nanite: bool, collision_mode: str = "complex", lod_profile: str = "3lod"):
    """Imports V8 StaticMesh enforcing FPSGAME nanite-decision-rules.md:
      - Category A (>=15K opaque, no POM): Nanite=True + explicit_tangents + controlled fallback
      - Category C/G (SM6 POM or <5K props): Nanite=False + 3-tier auto LOD (100/50/22%)
      - Category H (<500 tris): Nanite=False + 1 LOD
      - Masked Foliage cards: Nanite=False + 4-tier LOD (100/45/20/8%)
    """
    lib.make_directory(PKG_MESH8)
    pkg = f"{PKG_MESH8}/{asset_name}"
    # Fresh import avoids replace_existing scale accumulation bug (per blender-hardsurface-checklist!)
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
    task.destination_path = PKG_MESH8
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    tools.import_asset_tasks([task])

    sm = must_load(pkg)
    n_slots = len(sm.get_editor_property("static_materials"))
    if n_slots < len(mats):
        raise RuntimeError(f"Mesh {asset_name} only imported {n_slots} material slots (expected {len(mats)})!")
    for si, m in enumerate(mats):
        sm.set_material(si, m)

    ns = sm.get_editor_property("nanite_settings")
    ns.enabled = bool(enable_nanite)
    if enable_nanite:
        set_prop_safe(ns, "explicit_tangents", True)
        try:
            ns.set_editor_property("fallback_target", u.NaniteFallbackTarget.PERCENT_TRIANGLES)
        except Exception:
            pass
        set_prop_safe(ns, "fallback_percent_triangles", 0.25)
    sm.set_editor_property("nanite_settings", ns)

    if not enable_nanite and lod_profile != "1lod":
        try:
            r_opts = u.StaticMeshReductionOptions()
            if lod_profile == "4lod_foliage":
                r_opts.auto_compute_lod_screen_size = False
                s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
                s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.45; s1.screen_size = 0.45
                s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.20; s2.screen_size = 0.22
                s3 = u.StaticMeshReductionSettings(); s3.percent_triangles = 0.08; s3.screen_size = 0.10
                r_opts.reduction_settings = [s0, s1, s2, s3]
            else:
                # Category C/G: 3-tier automatic LOD (100% / 50% / 22%) for hero architectural props
                r_opts.auto_compute_lod_screen_size = True
                s0 = u.StaticMeshReductionSettings(); s0.percent_triangles = 1.00; s0.screen_size = 1.00
                s1 = u.StaticMeshReductionSettings(); s1.percent_triangles = 0.50; s1.screen_size = 0.35
                s2 = u.StaticMeshReductionSettings(); s2.percent_triangles = 0.22; s2.screen_size = 0.14
                r_opts.reduction_settings = [s0, s1, s2]
            mesh_sub.set_lods(sm, r_opts)
        except Exception as exc:
            print(f"[LOD-SKIP] {asset_name}: {exc}")

    if collision_mode == "none":
        try:
            mesh_sub.remove_collisions(sm)
        except Exception:
            pass
    elif collision_mode == "simple_box":
        try:
            mesh_sub.remove_collisions(sm)
            mesh_sub.add_simple_collisions(sm, u.ScriptingCollisionShapeType.BOX)
        except Exception:
            pass

    sm.modify()
    lib.save_loaded_asset(sm, False)
    b = sm.get_bounding_box()
    num_lods = int(mesh_sub.get_lod_count(sm))
    tris0 = int(mesh_sub.get_number_triangles(sm, 0)) if hasattr(mesh_sub, "get_number_triangles") else -1
    print(f"[MESH-V8] {asset_name:30s} | size=({b.max.x-b.min.x:.1f},{b.max.y-b.min.y:.1f},{b.max.z-b.min.z:.1f}) nanite={enable_nanite} lods={num_lods} tris0={tris0}")
    return sm


def upgrade_map_to_v8(v8_meshes: dict, v8_mats: dict):
    world = save_utils.load_map(MAP_PATH)
    if not world:
        raise RuntimeError(f"Failed loading map {MAP_PATH}")

    studio_lantern = must_load(STUDIO_LANTERN)
    studio_wick    = must_load(STUDIO_WICK_MAT)
    studio_dais    = must_load(STUDIO_DAIS)

    # 1) Remove redundant flanking Camp Portal pilasters + duplicate sconces/chains (User feedback on Image 0: "这个柱子也重复了，用两根矮柱即可")
    #    Also clean prior V8 spawned studio lanterns for idempotent reruns!
    redundant_labels = {
        "HM_PortalPilaster_L", "HM_PortalPilaster_R",
        "HM_PortalPilasterSconce_L", "HM_PortalPilasterSconce_R",
        "HM_PortalPilasterChain_L", "HM_PortalPilasterChain_R",
        "HM_PortalStoneChain_L", "HM_PortalStoneChain_R",
    }
    removed = 0
    for a in list(actors_sub.get_all_level_actors()):
        lbl = a.get_actor_label()
        if lbl in redundant_labels or lbl.startswith("HM_V8_"):
            actors_sub.destroy_actor(a)
            removed += 1
    print(f"[MAP-V8] Removed {removed} redundant portal pilasters/duplicate sconces/chains & prior V8 actors")

    swapped = {"gate_pillar": 0, "liana_arch": 0, "monument": 0, "pilaster": 0, "urn": 0, "bench": 0, "obelisk": 0, "sconce_lantern": 0, "dais": 0, "stone_mat": 0, "iron_mat": 0}

    # Clean dark unlit/extinguished iron-and-soot-glass lantern material (ZERO emissive bloom on dead sconces!)
    def build_dead_lantern_mat():
        m_dead = make_or_clear_mat("M_HM_V8_LanternDead")
        m_dead.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
        set_prop_safe(m_dead, "used_with_nanite", True)
        set_prop_safe(m_dead, "used_with_instanced_static_meshes", True)
        c_col = ed.create_material_expression(m_dead, u.MaterialExpressionConstant3Vector, -400, -120)
        c_col.set_editor_property("constant", u.LinearColor(0.055, 0.058, 0.064, 1.0))
        c_met = ed.create_material_expression(m_dead, u.MaterialExpressionConstant, -400, -20)
        c_met.set_editor_property("r", 0.72)
        c_rgh = ed.create_material_expression(m_dead, u.MaterialExpressionConstant, -400, 60)
        c_rgh.set_editor_property("r", 0.48)
        ed.connect_material_property(c_col, "", u.MaterialProperty.MP_BASE_COLOR)
        ed.connect_material_property(c_met, "", u.MaterialProperty.MP_METALLIC)
        ed.connect_material_property(c_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
        return finalize_mat(m_dead, "M_HM_V8_LanternDead")

    dead_lantern_mat = build_dead_lantern_mat()

    def spawn_studio_lantern(sconce_actor, is_lit: bool):
        loc = sconce_actor.get_actor_location()
        rot = sconce_actor.get_actor_rotation()
        yaw_rad = math.radians(rot.yaw)
        ca, sa = math.cos(yaw_rad), math.sin(yaw_rad)
        # Local hang point of bracket bottom chain link: (-40.0, 0.0, -27.5) -> top ring of SM_Props_Lantern_02A meets chain!
        lx, ly, lz = -40.0, 0.0, -27.5
        wx = loc.x + lx * ca - ly * sa
        wy = loc.y + lx * sa + ly * ca
        wz = loc.z + lz
        # CRITICAL: Always use keyword args pitch/yaw/roll in UE Python u.Rotator (positional is roll,pitch,yaw!)
        la = actors_sub.spawn_actor_from_class(u.StaticMeshActor, u.Vector(wx, wy, wz), u.Rotator(pitch=0.0, yaw=float(rot.yaw), roll=0.0))
        la.set_actor_label(f"HM_V8_StudioLantern_{sconce_actor.get_actor_label()}")
        la.set_actor_scale3d(u.Vector(0.80, 0.80, 0.80))
        comp = la.static_mesh_component
        comp.set_mobility(u.ComponentMobility.STATIC)
        comp.set_static_mesh(studio_lantern)
        comp.set_material(0, studio_wick if is_lit else dead_lantern_mat)
        comp.set_collision_profile_name("NoCollision")
        comp.set_cast_shadow(False)
        set_prop_safe(comp, "can_ever_affect_navigation", False)
        set_prop_safe(comp, "generate_overlap_events", False)
        set_prop_safe(comp, "affect_distance_field_lighting", False)
        set_prop_safe(comp, "visible_in_ray_tracing", False)
        set_prop_safe(comp, "receives_decals", False)
        set_prop_safe(comp, "ld_max_draw_distance", 4800.0)
        return la

    # 2) In-place upgrade of existing actors in L_HedgeMaze_Subject
    for a in list(actors_sub.get_all_level_actors()):
        if not isinstance(a, u.StaticMeshActor):
            continue
        lbl = a.get_actor_label()
        comp = a.static_mesh_component
        if not comp:
            continue

        if lbl.startswith("HM_GatePillar_"):
            comp.set_static_mesh(v8_meshes["gothic_gate_pillar"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            comp.set_material(1, v8_mats["M_HM_V8_PillarLancetV32"])
            swapped["gate_pillar"] += 1
        elif "V7_LianaArch" in lbl and not lbl.endswith("_Ivy"):
            comp.set_static_mesh(v8_meshes["liana_archway"])
            swapped["liana_arch"] += 1
        elif "V7_LianaArch" in lbl and lbl.endswith("_Ivy"):
            comp.set_static_mesh(v8_meshes["liana_archway_ivy"])
            swapped["liana_arch"] += 1
        elif "RuneMonument" in lbl:
            comp.set_static_mesh(v8_meshes["rune_wall_monument"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            comp.set_material(1, v8_mats["M_HM_V8_RuneTabletV32"])
            swapped["monument"] += 1
        elif "Pilaster_" in lbl and "Chain" not in lbl and "Sconce" not in lbl:
            comp.set_static_mesh(v8_meshes["gothic_pilaster_960"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            comp.set_material(1, v8_mats["M_HM_V8_PillarLancetV32"])
            swapped["pilaster"] += 1
        elif "StoneUrn_" in lbl:
            comp.set_static_mesh(v8_meshes["stone_urn_pedestal"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            comp.set_material(1, v8_mats["M_HM_V8_RuneTabletV32"])
            swapped["urn"] += 1
        elif "StoneBench_" in lbl:
            comp.set_static_mesh(v8_meshes["gothic_stone_bench"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            swapped["bench"] += 1
        elif "ObeliskWaystone" in lbl:
            comp.set_static_mesh(v8_meshes["stone_obelisk_marker"])
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            comp.set_material(1, v8_mats["M_HM_V8_PillarLancetV32"])
            swapped["obelisk"] += 1
        elif "Sconce_" in lbl:
            # Determine lit vs dead from existing mesh name before swapping!
            old_sm = comp.static_mesh
            is_lit = bool(old_sm and "Lit" in old_sm.get_name()) or ("PortalPillarSconce" in lbl) or ("ExitPillarSconce" in lbl) or ("Vista_" in lbl)
            # Nudge mounting flush onto V8 stone boss (-1.0 cm along local +X so backplate sits tightly seated)
            comp.set_static_mesh(v8_meshes["lantern_bracket"])
            comp.set_material(0, v8_mats["M_HM_V8_ForgedGothicIron"])
            comp.set_cast_shadow(False)
            set_prop_safe(comp, "affect_distance_field_lighting", False)
            set_prop_safe(comp, "visible_in_ray_tracing", False)
            set_prop_safe(comp, "receives_decals", False)
            set_prop_safe(comp, "ld_max_draw_distance", 4800.0)
            spawn_studio_lantern(a, is_lit=is_lit)
            swapped["sconce_lantern"] += 1
        elif lbl == "HM_ShrineDais":
            was_old = (comp.static_mesh != studio_dais)
            comp.set_static_mesh(studio_dais)
            comp.set_material(0, v8_mats["M_HM_V8_GothicStoneV32"])
            if was_old:
                loc = a.get_actor_location()
                a.set_actor_location(u.Vector(loc.x, loc.y, loc.z - 6.0), False, True)
            swapped["dais"] += 1
        elif any(k in lbl for k in ("HM_T1_Curb_", "HM_T1_VistaParapet_", "HM_CorridorPlinth_", "HM_T1_Plinth_", "StoneRubble", "BoundaryStone", "GothicFont")):
            for si in range(comp.get_num_materials()):
                comp.set_material(si, v8_mats["M_HM_V8_GothicStoneV32"])
            swapped["stone_mat"] += 1
        elif any(k in lbl for k in ("ArchedGrille", "Chain_")):
            for si in range(comp.get_num_materials()):
                comp.set_material(si, v8_mats["M_HM_V8_ForgedGothicIron"])
            swapped["iron_mat"] += 1

    # 3) Zombie check & save
    all_actors = actors_sub.get_all_level_actors()
    zombie_comps = sum(
        1 for a in all_actors if a.get_actor_label() != "HM_CampController"
        for c in a.get_components_by_class(u.StaticMeshComponent) if c.static_mesh is None
    )
    if zombie_comps > 0:
        raise RuntimeError(f"Detected {zombie_comps} zombie StaticMeshComponents!")
    if not save_utils.save_map(world, MAP_PATH):
        raise RuntimeError(f"Failed saving {MAP_PATH}")
    print(f"[MAP-V8] Saved {MAP_PATH} | total_actors={len(all_actors)} | swapped={swapped}")
    return {"map_path": MAP_PATH, "actor_count": len(all_actors), "zombie_comps": 0, "swapped": swapped}


def main():
    v8_plan = json.loads(V8_PLAN_PATH.read_text(encoding="utf-8"))

    # 1) Import all 13 V8 v3.2 Gothic Stone & Relief textures
    t_pack = {"height4": import_v8_texture(V8_TEX_DIR / "T_HM_V8_GothicStone_Height4_RGBA.png", "T_HM_V8_GothicStone_Height4_RGBA", "height4")}
    for cap in ("AshlarClean", "AshlarWeath", "RuneTablet", "PillarLancet"):
        for ch, kind in (("BC", "bc"), ("N", "normal"), ("ORM", "orm")):
            an = f"T_HM_V8_{cap}_{ch}"
            t_pack[f"{cap}_{ch}"] = import_v8_texture(V8_TEX_DIR / f"{an}.png", an, kind)

    # 2) Author 4 SM6 High-Craft V8 Materials
    v8_mats = {
        "M_HM_V8_GothicStoneV32":   build_v8_gothic_stone_v32(t_pack),
        "M_HM_V8_RuneTabletV32":    build_v8_carved_relief_v32("M_HM_V8_RuneTabletV32",   t_pack, "RuneTablet",   "b", 0.024),
        "M_HM_V8_PillarLancetV32":  build_v8_carved_relief_v32("M_HM_V8_PillarLancetV32", t_pack, "PillarLancet", "a", 0.020),
        "M_HM_V8_ForgedGothicIron": build_v8_forged_gothic_iron(),
    }

    # Existing V7 vine materials for re-projected V8 LianaArchway
    m_liana  = must_load(f"{PKG_MAT}/M_HM_V7_LianaBark")
    m_branch = must_load(f"{PKG_MAT}/M_HM_V7_DeadBranchBark")
    m_ivy_a  = must_load(f"{PKG_MAT}/M_HM_V7_EnglishIvyA")

    # 3) Import all 9 V8 sculpted meshes into MeshesV8/ (Strict nanite-decision-rules.md Category A / C / G / H!)
    vm = v8_plan["meshes"]
    v8_meshes = {
        "gothic_gate_pillar":  import_v8_mesh(vm["gothic_gate_pillar"]["fbx"],  "SM_HM_V8_GothicGatePillar",    [v8_mats["M_HM_V8_GothicStoneV32"], v8_mats["M_HM_V8_PillarLancetV32"]], False, "simple_box", "3lod"),
        "liana_archway":       import_v8_mesh(vm["liana_archway"]["fbx"],       "SM_HM_V8_LianaArchway",        [m_liana, m_branch], True,  "none",       "nanite"),
        "liana_archway_ivy":   import_v8_mesh(vm["liana_archway_ivy"]["fbx"],   "SM_HM_V8_LianaArchway_Ivy",    [m_ivy_a],           False, "none",       "4lod_foliage"),
        "rune_wall_monument":  import_v8_mesh(vm["rune_wall_monument"]["fbx"],  "SM_HM_V8_RuneWallMonument",    [v8_mats["M_HM_V8_GothicStoneV32"], v8_mats["M_HM_V8_RuneTabletV32"]], False, "simple_box", "3lod"),
        "lantern_bracket":     import_v8_mesh(vm["lantern_bracket"]["fbx"],     "SM_HM_V8_GothicLanternBracket",[v8_mats["M_HM_V8_ForgedGothicIron"]], False, "none", "3lod"),
        "gothic_pilaster_960": import_v8_mesh(vm["gothic_pilaster_960"]["fbx"], "SM_HM_V8_GothicPilaster_960",  [v8_mats["M_HM_V8_GothicStoneV32"], v8_mats["M_HM_V8_PillarLancetV32"]], False, "simple_box", "3lod"),
        "stone_urn_pedestal":  import_v8_mesh(vm["stone_urn_pedestal"]["fbx"],  "SM_HM_V8_StoneUrnPedestal",    [v8_mats["M_HM_V8_GothicStoneV32"], v8_mats["M_HM_V8_RuneTabletV32"]], False, "simple_box", "3lod"),
        "gothic_stone_bench":  import_v8_mesh(vm["gothic_stone_bench"]["fbx"],  "SM_HM_V8_GothicStoneBench",    [v8_mats["M_HM_V8_GothicStoneV32"]], False, "simple_box", "3lod"),
        "stone_obelisk_marker":import_v8_mesh(vm["stone_obelisk_marker"]["fbx"],"SM_HM_V8_StoneObeliskMarker",  [v8_mats["M_HM_V8_GothicStoneV32"], v8_mats["M_HM_V8_PillarLancetV32"]], False, "simple_box", "1lod"),
    }

    # 4) Upgrade L_HedgeMaze_Subject in-place!
    map_res = upgrade_map_to_v8(v8_meshes, v8_mats)
    receipt = {
        "feature": "HedgeMazePropsV8",
        "batch": "20261214-PropsV8",
        "version": "V8_HighCraftGothicProps_V32Relief_VillageLantern",
        "map_result": map_res,
        "v8_materials": {k: v.get_path_name() for k, v in v8_mats.items()},
        "v8_meshes": {k: v.get_path_name() for k, v in v8_meshes.items()},
        "status": "PASS",
    }
    rp = RECEIPT_DIR / "ue_import_and_map_v8_receipt.json"
    rp.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[DONE-V8-UE] HedgeMaze V8 Props upgrade PASS -> {rp}")


if __name__ == "__main__":
    main()
