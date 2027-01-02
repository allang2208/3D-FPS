"""UE 5.8 headless importer + V3 Photorealistic Abyssal Singularity SM6 shader author
for the Hedge Maze Overworld Entrance Orb.

Imports under AlwaysCook directory /Game/Dungeons/HedgeMaze/EntranceOrb20261230/:
  Textures/
    T_HM_Orb_Turbulence_RGBA      (1024x1024 linear RGBA: 7-oct FBM smoke, ridged plasma, Voronoi caustics, wisp erosion)
    T_HM_Orb_TendrilPlasma_RGBA   (1024x1024 linear RGBA: streaked smoke, forked lightning, storm mist, spark streak)
  Materials/
    M_HM_Orb_SingularityCore      (Opaque Unlit boiling-WPO abyssal event horizon + 2-depth parallax photosphere)
    M_HM_Orb_CoronaFlares         (Translucent dark-ether storm vapor corona + skewed accretion disk, 0 bubble edge!)
    M_HM_Orb_GravitationalLens    (Translucent real UE5 Refraction lensing shell + subtle Einstein-ring sheen)
    M_HM_Orb_DarkEtherSwirl       (Translucent billowing dark-violet smoky spiral tendrils + glowing plasma crests)
    M_HM_Orb_EnergyFilaments      (Additive jagged crackling electric-violet arcane lightning racing inward)
    M_HM_Orb_GroundSiphon         (Translucent swirling mist funnel tearing upward off the meadow into orb belly)
    M_HM_Orb_ConvergingSparks     (Additive 220 velocity-stretched GPU-WPO helical inward sparks & violet cinders)
  Meshes/
    SM_HM_Orb_{SingularityCore,CoronaFlares,GravitationalLens,DarkEtherSwirl,EnergyFilaments,GroundSiphon,ConvergingSparks}
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BUILD_DIR = Path(r"D:/FPS3D/FPSGAME/Tools/Build")
if str(BUILD_DIR) not in sys.path:
    sys.path.insert(0, str(BUILD_DIR))
import ue_python_queue  # noqa: E402

ue_python_queue.require_ue_ticket(__file__, writes=True)

import unreal as ue  # noqa: E402

SRC_DIR = Path(
    r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/EntranceOrb_20261230"
)
TEX_SRC_DIR = SRC_DIR / "Textures"
RECEIPT_PATH = SRC_DIR / "ue_import_receipt_v3.json"

ORB_ROOT = "/Game/Dungeons/HedgeMaze/EntranceOrb20261230"
TEX_DIR = f"{ORB_ROOT}/Textures"
MESH_DIR = f"{ORB_ROOT}/Meshes"
MAT_DIR = f"{ORB_ROOT}/Materials"

MEL = ue.MaterialEditingLibrary
EAL = ue.EditorAssetLibrary
AT = ue.AssetToolsHelpers.get_asset_tools()
SMES = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)


def create_or_reset_material(pkg_dir: str, name: str, blend_mode, shading_model, two_sided: bool = False):
    EAL.make_directory(pkg_dir)
    pkg = f"{pkg_dir}/{name}"
    if EAL.does_asset_exist(pkg):
        mat = ue.load_asset(pkg)
    else:
        mat = AT.create_asset(name, pkg_dir, ue.Material, ue.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", blend_mode)
    mat.set_editor_property("shading_model", shading_model)
    mat.set_editor_property("two_sided", two_sided)
    try:
        mat.set_editor_property("enable_responsive_aa", False)
    except Exception:
        pass
    return mat


def make_custom_input(name: str):
    inp = ue.CustomInput()
    inp.set_editor_property("input_name", name)
    return inp


def make_tex_obj_expr(mat, tex_asset, x: int, y: int):
    expr = MEL.create_material_expression(mat, ue.MaterialExpressionTextureObject, x, y)
    expr.set_editor_property("texture", tex_asset)
    expr.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    return expr


def connect_eye_adapt_inverse(mat, src_expr, x: int, y: int, gain: float = 1.0) -> None:
    src = src_expr
    if abs(gain - 1.0) > 1e-4:
        mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, x - 180, y)
        c = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, x - 340, y + 80)
        c.set_editor_property("r", gain)
        MEL.connect_material_expressions(src_expr, "", mul, "A")
        MEL.connect_material_expressions(c, "", mul, "B")
        src = mul
    try:
        eye_inv = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, x, y)
        in_names = MEL.get_material_expression_input_names(eye_inv)
        if in_names:
            MEL.connect_material_expressions(src, "", eye_inv, str(in_names[0]))
            MEL.connect_material_property(eye_inv, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
            return
    except Exception as exc:
        ue.log_warning(f"EyeAdaptationInverse fallback: {exc}")
    MEL.connect_material_property(src, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)


def make_depth_fade(mat, fade_dist: float, x: int, y: int):
    df = MEL.create_material_expression(mat, ue.MaterialExpressionDepthFade, x, y)
    c_dist = MEL.create_material_expression(mat, ue.MaterialExpressionConstant, x - 180, y + 60)
    c_dist.set_editor_property("r", fade_dist)
    MEL.connect_material_expressions(c_dist, "", df, "FadeDistance")
    return df


def split_rgb_a(mat, float4_expr, x: int, y: int):
    m_rgb = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, x, y - 60)
    m_rgb.set_editor_property("r", True)
    m_rgb.set_editor_property("g", True)
    m_rgb.set_editor_property("b", True)
    m_rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(float4_expr, "", m_rgb, "")

    m_a = MEL.create_material_expression(mat, ue.MaterialExpressionComponentMask, x, y + 70)
    m_a.set_editor_property("r", False)
    m_a.set_editor_property("g", False)
    m_a.set_editor_property("b", False)
    m_a.set_editor_property("a", True)
    MEL.connect_material_expressions(float4_expr, "", m_a, "")
    return m_rgb, m_a


def import_vfx_texture(name: str):
    EAL.make_directory(TEX_DIR)
    png_path = TEX_SRC_DIR / f"{name}.png"
    if not png_path.exists():
        raise FileNotFoundError(f"Missing texture PNG: {png_path}")

    task = ue.AssetImportTask()
    task.filename = str(png_path)
    task.destination_path = TEX_DIR
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = True
    AT.import_asset_tasks([task])

    pkg = f"{TEX_DIR}/{name}"
    tex = ue.load_asset(pkg)
    if not tex:
        raise RuntimeError(f"Failed loading imported texture: {pkg}")

    tex.set_editor_property("srgb", False)
    tex.set_editor_property("compression_settings", ue.TextureCompressionSettings.TC_DEFAULT)
    tex.set_editor_property("address_x", ue.TextureAddress.TA_WRAP)
    tex.set_editor_property("address_y", ue.TextureAddress.TA_WRAP)
    try:
        tex.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_FROM_TEXTURE_GROUP)
    except Exception:
        pass
    EAL.save_loaded_asset(tex, only_if_is_dirty=False)
    ue.log(f"[TEX] Imported {pkg} (linear RGBA wrap)")
    return tex


# =============================================================================
# 1. M_HM_Orb_SingularityCore: Boiling Event Horizon + 2-Depth Parallax Photosphere
# =============================================================================

def build_singularity_core_mat(tex_turb):
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_SingularityCore",
        ue.BlendMode.BLEND_OPAQUE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=False,
    )

    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -1040, -240)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1040, -120)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1040, 0)
    t_obj = make_tex_obj_expr(mat, tex_turb, -1040, 140)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1040, 280)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl_em = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = saturate(dot(N, V));
float rim1 = pow(1.0 - ndotv, 2.25);
float rim2 = pow(1.0 - ndotv, 4.60);

// View-aligned spherical disc coordinates for gravitational vortex pull around the camera-facing horizon
float3 rightV = normalize(cross(float3(0.0, 0.0, 1.0), V) + float3(1e-4, 0.0, 0.0));
float3 upV = normalize(cross(V, rightV));
float2 discP = float2(dot(N, rightV), dot(N, upV));
float discR = length(discP);
float discAng = atan2(discP.y, discP.x);

// 2-depth refracted interior parallax directions (creates genuine 3D spherical volume depth!)
float3 dirOuter = normalize(N - V * (0.28 * ndotv));
float3 dirDeep  = normalize(N - V * (0.72 * ndotv));

// Seamless triplanar-weighted polar + swirl UV mapping using real 1024px 7-octave turbulence textures
float t1 = T * 0.14;
float t2 = T * 0.22;

float2 uvSwirlA = float2(discAng / 6.283185 + log(discR + 0.18) * 0.34 - t1 * 0.52,
                         discR * 0.85 - t1 * 0.65);
float2 uvSwirlB = float2(atan2(dirOuter.y, dirOuter.x) / 6.283185 + dirOuter.z * 0.42 + t1 * 0.28,
                         asin(clamp(dirOuter.z, -0.99, 0.99)) / 3.14159 + 0.5 - t2 * 0.22);
float2 uvDeep   = float2(atan2(dirDeep.y, dirDeep.x) / 6.283185 - dirDeep.z * 0.55 - t2 * 0.36,
                         asin(clamp(dirDeep.z, -0.99, 0.99)) / 3.14159 + 0.5 + t1 * 0.18);

// Sample RGBA: R=7-oct FBM storm smoke, G=ridged multifractal plasma filaments, B=Voronoi caustics, A=wispy erosion
float4 sA = Texture2DSample(TurbTex, TurbTexSampler, uvSwirlA);
float4 sB = Texture2DSample(TurbTex, TurbTexSampler, uvSwirlB * 1.45 + (sA.ra - 0.5) * 0.16);
float4 sD = Texture2DSample(TurbTex, TurbTexSampler, uvDeep * 1.90 - (sB.ra - 0.5) * 0.20);

float smokeBody = saturate(sA.r * 0.52 + sB.r * 0.48);
float plasmaFil = saturate(pow(sA.g * 0.55 + sB.g * 0.45, 1.35));
float deepWeb   = saturate(sD.g * 0.60 + sD.b * 0.40);
float microCrack = pow(saturate(sB.b * sA.g * 2.2), 2.1);

// Gravitational event-horizon void: deep dark obsidian-violet core sinks dramatically toward center!
float horizonVoid = smoothstep(0.20, 0.72, ndotv);
float photosphere = smoothstep(0.06, 0.52, 1.0 - ndotv);

// Noise-broken raging photon ring (NEVER a uniform flat cartoon circle!)
float photonRing = rim1 * (0.48 + 1.25 * sB.g + 0.55 * sA.a);
float photonFlare = rim2 * (0.55 + 1.45 * plasmaFil);

// Realistic dark-fantasy black-hole/arcane singularity palette (high contrast: true abyssal black-violet -> electric amethyst!)
float3 cSingularity = float3(0.004, 0.001, 0.012);
float3 cDarkPlum    = float3(0.055, 0.008, 0.145);
float3 cRoyalViolet = float3(0.285, 0.036, 0.680);
float3 cElectricPur = float3(0.640, 0.135, 0.980);
float3 cLilacCore   = float3(0.940, 0.560, 1.000);

// Start in pitch-deep singularity abyss, lift subtle submerged galaxies inside the void
float3 col = lerp(cSingularity, cDarkPlum, saturate(smokeBody * 0.55 * (1.0 - horizonVoid * 0.75)));
col += cRoyalViolet * (deepWeb * 0.36 * (0.35 + 0.65 * photosphere));
col += cRoyalViolet * (plasmaFil * photosphere * 0.85);
col += cElectricPur * (photonRing * 0.92 + microCrack * (0.28 + 0.72 * photosphere) * 0.65);
col += cLilacCore * (photonFlare * 0.78 + pow(saturate(plasmaFil * sD.g * 1.9), 2.8) * 0.60);

// Darken inner turbulent smoke clouds slightly for photorealistic volumetric self-occlusion!
float darkOcc = lerp(1.0, 0.42, saturate((1.0 - smokeBody) * horizonVoid * 0.85));
col *= darkOcc;

float pulse = 0.94 + 0.06 * sin(T * 2.1 + sA.r * 3.0);
return col * pulse * max(0.0, Intensity);
"""
    cust = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, -100)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("description", "HMSingularityCoreHLSL")
    cust.set_editor_property("code", hlsl_em.strip())
    cust.set_editor_property(
        "inputs",
        [
            make_custom_input("Nws"),
            make_custom_input("Vws"),
            make_custom_input("T"),
            make_custom_input("TurbTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(nrm, "", cust, "Nws")
    MEL.connect_material_expressions(cam, "", cust, "Vws")
    MEL.connect_material_expressions(tm, "", cust, "T")
    MEL.connect_material_expressions(t_obj, "", cust, "TurbTex")
    MEL.connect_material_expressions(p_int, "", cust, "Intensity")
    connect_eye_adapt_inverse(mat, cust, -40, -100, gain=1.06)

    # Organic boiling WPO surface distortion (±5.5 cm) so the sphere outline breathes & boils organically!
    hlsl_wpo = r"""
float3 N = normalize(Nws);
float w1 = sin(N.x * 5.2 + N.y * 4.7 - T * 2.6) * cos(N.z * 5.8 + T * 2.1);
float w2 = sin(N.y * 9.5 - N.z * 8.4 + T * 3.9) * cos(N.x * 8.8 - T * 3.2);
float disp = (w1 * 3.8 + w2 * 2.0);
return N * disp;
"""
    cust_wpo = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, 220)
    cust_wpo.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_wpo.set_editor_property("description", "HMSingularityBoilWPO")
    cust_wpo.set_editor_property("code", hlsl_wpo.strip())
    cust_wpo.set_editor_property("inputs", [make_custom_input("Nws"), make_custom_input("T")])
    MEL.connect_material_expressions(nrm, "", cust_wpo, "Nws")
    MEL.connect_material_expressions(tm, "", cust_wpo, "T")
    MEL.connect_material_property(cust_wpo, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 2. M_HM_Orb_CoronaFlares: Tattered Dark-Ether Storm Vapor + Skewed Accretion Disk
# =============================================================================

def build_corona_flares_mat(tex_turb, tex_tendril):
    """Alpha-blended (BLEND_TRANSLUCENT) turbulent dark-violet smoke & luminous flares
    around the core sphere + tilted cosmic accretion disk. ZERO cartoon soap-bubble edge!"""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_CoronaFlares",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1060, -280)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -1060, -160)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1060, -40)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -1060, 80)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1060, 200)
    t_turb = make_tex_obj_expr(mat, tex_turb, -1060, 320)
    t_tend = make_tex_obj_expr(mat, tex_tendril, -1060, 440)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1060, 560)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = abs(dot(N, V));
float isDisc = step(0.72, VC.g);

float t = T * 0.20;
// --- Mode A: Turbulent Dark-Ether Storm Corona Shells (ZERO crisp circle edge!) ---
float az = atan2(N.y, N.x) / 6.283185 + 0.5;
float el = asin(clamp(N.z, -0.99, 0.99)) / 3.14159 + 0.5;
float2 sUv1 = float2(az * 2.0 - t * 0.45 + el * 0.65, el * 1.8 - t * 0.32);
float2 sUv2 = float2(az * 3.5 + t * 0.30 - el * 0.45, el * 2.6 + t * 0.40);
float4 n1 = Texture2DSample(TurbTex, TurbTexSampler, sUv1);
float4 n2 = Texture2DSample(TurbTex, TurbTexSampler, sUv2 + (n1.ra - 0.5) * 0.18);

// Aggressive noise erosion breaks the spherical edge completely into tattered smoking flares!
float edgeSoft = smoothstep(0.06, 0.46, ndotv) * pow(1.0 - ndotv, 1.35);
float wispErode = smoothstep(0.28, 0.78, n1.r * 0.52 + n2.a * 0.48 + edgeSoft * 0.32);
float shellDensity = edgeSoft * wispErode * VC.r;
float shellFlare = pow(saturate(n1.g * n2.g * 2.4), 1.65) * edgeSoft * VC.r;

// --- Mode B: Skewed Cosmic Accretion Disk Swirling Inward Around Orb ---
float2 dUv1 = float2(UV.x - t * 0.42, UV.y * 1.45 - t * 0.55);
float2 dUv2 = float2(UV.x * 1.8 - t * 0.65 + (n1.r - 0.5) * 0.14, UV.y * 2.4 - t * 0.85);
float4 d1 = Texture2DSample(TendTex, TendTexSampler, dUv1);
float4 d2 = Texture2DSample(TendTex, TendTexSampler, dUv2);

float discSmoke = smoothstep(0.22, 0.82, d1.r * 0.55 + d2.b * 0.45) * VC.r;
float discArc   = pow(saturate(d2.g * 1.35 + d1.r * 0.35), 2.1) * VC.r * smoothstep(0.0, 0.45, 1.0 - UV.y);
// Soft view angle fade so accretion disk never looks like a flat knife blade edge-on
float discAngle = smoothstep(0.05, 0.35, ndotv);

// Realistic dark-violet smoke body mixed with luminous burning violet plasma ridges!
float3 cSmokeDark  = float3(0.022, 0.005, 0.052);
float3 cDeepViolet = float3(0.240, 0.032, 0.620);
float3 cBrightVio  = float3(0.680, 0.180, 1.000);
float3 cHotLilac   = float3(0.950, 0.620, 1.000);

float3 shellCol = lerp(cSmokeDark, cDeepViolet, saturate(n1.r * 0.85));
shellCol += cBrightVio * (shellFlare * 1.25) + cHotLilac * (pow(shellFlare, 2.0) * 0.85);
float shellAlpha = saturate(shellDensity * 0.82 + shellFlare * 0.68);

float3 discCol = lerp(cSmokeDark, cDeepViolet, saturate(d1.r * 0.78));
discCol += cBrightVio * (discArc * 1.15 + discSmoke * 0.28) + cHotLilac * (pow(discArc, 1.9) * 0.85);
float discAlpha = saturate((discSmoke * 0.64 + discArc * 0.58) * discAngle);

float3 finalCol = lerp(shellCol, discCol, isDisc) * max(0.0, Intensity);
float finalAlpha = lerp(shellAlpha, discAlpha, isDisc) * saturate(Intensity);
return float4(finalCol, finalAlpha);
"""
    cust = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, -40)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("description", "HMCoronaFlaresHLSL")
    cust.set_editor_property("code", hlsl.strip())
    cust.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("Nws"),
            make_custom_input("Vws"),
            make_custom_input("VC"),
            make_custom_input("T"),
            make_custom_input("TurbTex"),
            make_custom_input("TendTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv, "", cust, "UV")
    MEL.connect_material_expressions(nrm, "", cust, "Nws")
    MEL.connect_material_expressions(cam, "", cust, "Vws")
    MEL.connect_material_expressions(vc, "", cust, "VC")
    MEL.connect_material_expressions(tm, "", cust, "T")
    MEL.connect_material_expressions(t_turb, "", cust, "TurbTex")
    MEL.connect_material_expressions(t_tend, "", cust, "TendTex")
    MEL.connect_material_expressions(p_int, "", cust, "Intensity")

    rgb, alpha = split_rgb_a(mat, cust, -260, -40)
    connect_eye_adapt_inverse(mat, rgb, 60, -100, gain=0.96)

    df = make_depth_fade(mat, 28.0, -260, 140)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -40, 80)
    MEL.connect_material_expressions(alpha, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    # Billowing WPO so the outer smoky corona undulates organically
    hlsl_wpo = r"""
float3 N = normalize(Nws);
float amp = lerp(9.0, 5.0, step(0.72, VC.g));
float w = sin(N.x * 4.5 + N.y * 5.2 - T * 2.2) * cos(N.z * 4.8 + T * 1.8);
return N * (w * amp);
"""
    cust_wpo = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, 320)
    cust_wpo.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_wpo.set_editor_property("description", "HMCoronaBillowWPO")
    cust_wpo.set_editor_property("code", hlsl_wpo.strip())
    cust_wpo.set_editor_property("inputs", [make_custom_input("Nws"), make_custom_input("VC"), make_custom_input("T")])
    MEL.connect_material_expressions(nrm, "", cust_wpo, "Nws")
    MEL.connect_material_expressions(vc, "", cust_wpo, "VC")
    MEL.connect_material_expressions(tm, "", cust_wpo, "T")
    MEL.connect_material_property(cust_wpo, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 3. M_HM_Orb_GravitationalLens: Real UE5 Gravitational Lensing Refraction Shell
# =============================================================================

def build_gravitational_lens_mat(tex_turb):
    """Bends the real meadow, sky & trees behind the orb via UE5 IndexOfRefraction
    with a whisper-delicate noise-broken ultraviolet caustic distortion rim."""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_GravitationalLens",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=False,
    )
    try:
        mat.set_editor_property("refraction_method", ue.RefractionMode.RM_INDEX_OF_REFRACTION)
    except Exception:
        pass

    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -980, -180)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -980, -60)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -980, 60)
    t_turb = make_tex_obj_expr(mat, tex_turb, -980, 180)

    # Returns float4(EmissiveR, EmissiveG, EmissiveB, RefractionIOR) + subtle opacity in second output?
    # Keep ultra-clean: Custom outputs float4(EmR, EmG, EmB, Opacity) and Custom2 outputs float1(IOR)!
    hlsl_vis = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = saturate(dot(N, V));

float az = atan2(N.y, N.x) / 6.283185 + 0.5;
float el = asin(clamp(N.z, -0.99, 0.99)) / 3.14159 + 0.5;
float4 s1 = Texture2DSample(TurbTex, TurbTexSampler, float2(az * 2.5 - T * 0.14, el * 2.2 + T * 0.10));

// Whisper-delicate broken gravitational caustic shimmer (ZERO solid bubble look!)
float ring = smoothstep(0.05, 0.30, ndotv) * pow(1.0 - ndotv, 3.2);
float caustic = ring * smoothstep(0.45, 0.92, s1.g) * 0.36;

float3 col = float3(0.55, 0.18, 1.00) * caustic;
float op = saturate(0.018 * smoothstep(0.02, 0.25, ndotv) + caustic * 0.30);
return float4(col, op);
"""
    cust_v = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -100)
    cust_v.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    cust_v.set_editor_property("description", "HMGravLensVisHLSL")
    cust_v.set_editor_property("code", hlsl_vis.strip())
    cust_v.set_editor_property(
        "inputs",
        [make_custom_input("Nws"), make_custom_input("Vws"), make_custom_input("T"), make_custom_input("TurbTex")],
    )
    MEL.connect_material_expressions(nrm, "", cust_v, "Nws")
    MEL.connect_material_expressions(cam, "", cust_v, "Vws")
    MEL.connect_material_expressions(tm, "", cust_v, "T")
    MEL.connect_material_expressions(t_turb, "", cust_v, "TurbTex")

    rgb, alpha = split_rgb_a(mat, cust_v, -260, -100)
    connect_eye_adapt_inverse(mat, rgb, 40, -140, gain=0.85)
    df = make_depth_fade(mat, 24.0, -260, 60)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -40, 20)
    MEL.connect_material_expressions(alpha, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    # Gravitational lensing IOR distortion (silky-smooth outer entry -> hypnotic horizon bend, ZERO harsh kink!)
    hlsl_ior = r"""
float3 N = normalize(Nws);
float3 V = normalize(Vws);
float ndotv = saturate(dot(N, V));
float az = atan2(N.y, N.x) / 6.283185 + 0.5;
float el = asin(clamp(N.z, -0.99, 0.99)) / 3.14159 + 0.5;
float4 s1 = Texture2DSample(TurbTex, TurbTexSampler, float2(az * 2.0 - T * 0.16, el * 2.0 - T * 0.12));
float lensBand = smoothstep(0.06, 0.48, ndotv) * (0.35 + 0.65 * pow(1.0 - ndotv, 1.7));
return 1.0 + lensBand * (0.09 + 0.065 * s1.r);
"""
    cust_ior = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, 200)
    cust_ior.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT1)
    cust_ior.set_editor_property("description", "HMGravLensIORHLSL")
    cust_ior.set_editor_property("code", hlsl_ior.strip())
    cust_ior.set_editor_property(
        "inputs",
        [make_custom_input("Nws"), make_custom_input("Vws"), make_custom_input("T"), make_custom_input("TurbTex")],
    )
    MEL.connect_material_expressions(nrm, "", cust_ior, "Nws")
    MEL.connect_material_expressions(cam, "", cust_ior, "Vws")
    MEL.connect_material_expressions(tm, "", cust_ior, "T")
    MEL.connect_material_expressions(t_turb, "", cust_ior, "TurbTex")
    MEL.connect_material_property(cust_ior, "", ue.MaterialProperty.MP_REFRACTION)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 4. M_HM_Orb_DarkEtherSwirl: Billowing Dark-Violet Smoky Vortex Tendrils
# =============================================================================

def build_dark_ether_swirl_mat(tex_tendril, tex_turb):
    """Alpha-blended wide turbulent storm-smoke spiral trails being sucked into the orb.
    Combines dark light-absorbing indigo-black smoke with luminous amethyst plasma crests!"""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_DarkEtherSwirl",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1040, -260)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1040, -140)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -1040, -20)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -1040, 100)
    t_tend = make_tex_obj_expr(mat, tex_tendril, -1040, 220)
    t_turb = make_tex_obj_expr(mat, tex_turb, -1040, 340)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1040, 460)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl = r"""
float u = UV.x;
float v = UV.y;     // 0 = outer meadow air -> 1 = plunges into core sphere
float radEnv = saturate(VC.r) * smoothstep(0.0, 0.36, v) * (1.0 - smoothstep(0.86, 1.0, v));
float phase  = VC.g;
float darkW  = saturate(VC.b);

// Continuously flowing INWARD (v - T * speed flows strictly 0 -> 1 INTO the orb!)
float speed = 0.42 + 0.14 * phase;
float2 uvA = float2(u * 1.15 + phase * 3.1, v * 2.2 - T * speed + phase * 2.3);
float2 uvB = float2(u * 2.10 - phase * 1.9, v * 4.1 - T * (speed * 1.48) - phase * 4.1);

float4 tA = Texture2DSample(TendTex, TendTexSampler, uvA);
float4 tB = Texture2DSample(TurbTex, TurbTexSampler, uvB + (tA.rb - 0.5) * 0.22);

// Soft billowing organic width mask heavily eroded by turbulent smoke (ZERO clean geometric ribbon edge!)
float uc = abs(u - 0.5) * 2.0;
float widthSoft = pow(saturate(1.0 - uc), 1.45);
float smokeMask = smoothstep(0.18, 0.78, (tA.r * 0.58 + tA.b * 0.42) * 0.75 + widthSoft * 0.55 - uc * 0.35);
float density = smokeMask * widthSoft * radEnv;

// High-energy glowing plasma veins tearing through the heart of the dark swirling smoke!
float plasmaRidge = pow(saturate(tB.g * tA.r * 2.25), 1.85) * smoothstep(0.85, 0.05, uc) * radEnv;
float surge = 0.55 + 0.45 * sin((v * 3.0 - T * 0.95 + phase * 6.283) * 6.28318);
float converge = lerp(0.55, 1.35, pow(v, 1.3));

// Real dark-fantasy smoke + glowing violet shear energy
float3 cAbyssSmoke = float3(0.018, 0.004, 0.044);
float3 cMistViolet = float3(0.220, 0.028, 0.560);
float3 cPlasmaPurp = float3(0.660, 0.160, 1.000);
float3 cHotEdge    = float3(0.920, 0.560, 1.000);

float3 col = lerp(cAbyssSmoke, cMistViolet, saturate(tA.r * 0.85 * (0.45 + 0.55 * v)));
col += cPlasmaPurp * (plasmaRidge * (0.55 + 0.75 * surge) * converge);
col += cHotEdge * (pow(plasmaRidge, 2.2) * surge * 0.65 * converge);

// Alpha: balanced atmospheric smoky trails that frame (never bury!) the boiling core singularity
float alpha = saturate((density * lerp(0.38, 0.52, darkW) + plasmaRidge * 0.48) * saturate(Intensity));
return float4(col * max(0.0, Intensity), alpha);
"""
    cust = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -60)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("description", "HMDarkEtherSwirlHLSL")
    cust.set_editor_property("code", hlsl.strip())
    cust.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("T"),
            make_custom_input("VC"),
            make_custom_input("TendTex"),
            make_custom_input("TurbTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv, "", cust, "UV")
    MEL.connect_material_expressions(tm, "", cust, "T")
    MEL.connect_material_expressions(vc, "", cust, "VC")
    MEL.connect_material_expressions(t_tend, "", cust, "TendTex")
    MEL.connect_material_expressions(t_turb, "", cust, "TurbTex")
    MEL.connect_material_expressions(p_int, "", cust, "Intensity")

    rgb, alpha = split_rgb_a(mat, cust, -240, -60)
    connect_eye_adapt_inverse(mat, rgb, 60, -120, gain=0.98)

    df = make_depth_fade(mat, 32.0, -240, 120)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -20, 60)
    MEL.connect_material_expressions(alpha, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    # Organic wind-billow WPO (±9 cm)
    hlsl_wpo = r"""
float v = UV.y;
float amp = 9.0 * sin(v * 3.14159) * (1.0 - v * 0.45);
float w = sin(v * 9.0 - T * 2.4 + VC.g * 6.28318);
return normalize(Nws) * (w * amp);
"""
    cust_wpo = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, 260)
    cust_wpo.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_wpo.set_editor_property("description", "HMDarkEtherBillowWPO")
    cust_wpo.set_editor_property("code", hlsl_wpo.strip())
    cust_wpo.set_editor_property(
        "inputs", [make_custom_input("UV"), make_custom_input("T"), make_custom_input("VC"), make_custom_input("Nws")]
    )
    MEL.connect_material_expressions(uv, "", cust_wpo, "UV")
    MEL.connect_material_expressions(tm, "", cust_wpo, "T")
    MEL.connect_material_expressions(vc, "", cust_wpo, "VC")
    MEL.connect_material_expressions(nrm, "", cust_wpo, "Nws")
    MEL.connect_material_property(cust_wpo, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 5. M_HM_Orb_EnergyFilaments: Crackling Jagged Electric-Violet Lightning Arcs
# =============================================================================

def build_energy_filaments_mat(tex_tendril):
    """Additive jagged crackling electric-violet arcane plasma bolts racing inward
    along organic helical trajectories with intermittent pulsing surges."""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_EnergyFilaments",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1000, -220)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1000, -100)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -1000, 20)
    t_tend = make_tex_obj_expr(mat, tex_tendril, -1000, 140)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1000, 280)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl = r"""
float u = UV.x;
float v = UV.y;
float radEnv = saturate(VC.r) * smoothstep(0.0, 0.34, v) * (1.0 - smoothstep(0.88, 1.0, v));
float phase  = VC.g;
float spdTag = VC.b;

// Fast jagged electric plasma racing strictly INWARD (v - T * speed)
float spd = 0.85 + 0.55 * spdTag;
float2 uvBoltA = float2(u * 1.10 + sin(v * 12.0 - T * 4.5 + phase * 10.0) * 0.08 + phase * 2.7,
                        v * 2.6 - T * spd + phase * 3.1);
float2 uvBoltB = float2(u * 1.85 - phase * 1.7,
                        v * 4.8 - T * (spd * 1.45) - phase * 5.2);

float4 bA = Texture2DSample(TendTex, TendTexSampler, uvBoltA);
float4 bB = Texture2DSample(TendTex, TendTexSampler, uvBoltB);

// Width mask keeps bolts centered inside ribbon with zero hard side clips
float uc = abs(u - 0.5) * 2.0;
float wMask = smoothstep(1.0, 0.12, uc);

// Intermittent traveling discharge pulses (some arms blaze while others fade -> alive & asymmetric!)
float pulseWave = pow(0.5 + 0.5 * sin((v * 2.2 - T * (spd * 0.85) + phase * 7.0) * 6.28318), 2.4);
float crackle   = 0.45 + 0.55 * sin(T * (11.0 + 9.0 * spdTag) + phase * 19.0 + v * 15.0);

float arcSharp = saturate(bA.g * 0.72 + bB.g * 0.58) * wMask;
float arcHalo  = saturate(bA.r * 0.42 + bA.g * 0.55) * exp(-uc * uc * 3.8) * wMask;
float boost    = lerp(0.45, 1.38, pow(v, 1.25));

float3 cElectricVio = float3(0.46, 0.08, 1.00);
float3 cPlasmaMag   = float3(0.74, 0.24, 1.00);
float3 cArcCore     = float3(0.96, 0.72, 1.00);

float3 col = cElectricVio * (arcHalo * (0.28 + 0.72 * pulseWave) * 0.55);
col += cPlasmaMag * (arcSharp * (0.45 + 0.85 * pulseWave) * crackle * 0.95);
col += cArcCore * (pow(arcSharp, 2.2) * pulseWave * crackle * 0.85);

return col * (radEnv * boost * max(0.0, Intensity));
"""
    cust = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -60)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust.set_editor_property("description", "HMEnergyFilamentsHLSL")
    cust.set_editor_property("code", hlsl.strip())
    cust.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("T"),
            make_custom_input("VC"),
            make_custom_input("TendTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv, "", cust, "UV")
    MEL.connect_material_expressions(tm, "", cust, "T")
    MEL.connect_material_expressions(vc, "", cust, "VC")
    MEL.connect_material_expressions(t_tend, "", cust, "TendTex")
    MEL.connect_material_expressions(p_int, "", cust, "Intensity")

    df = make_depth_fade(mat, 22.0, -300, 120)
    mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -160, -60)
    MEL.connect_material_expressions(cust, "", mul, "A")
    MEL.connect_material_expressions(df, "", mul, "B")
    connect_eye_adapt_inverse(mat, mul, 60, -60, gain=0.92)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 6. M_HM_Orb_GroundSiphon: Meadow-to-Orb Swirling Mist Updraft Funnel
# =============================================================================

def build_ground_siphon_mat(tex_tendril, tex_turb):
    """Translucent swirling dark-violet ground vapor + siphoning filaments rising
    continuously from the meadow floor right up into the floating orb's belly!"""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_GroundSiphon",
        ue.BlendMode.BLEND_TRANSLUCENT,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1040, -240)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1040, -120)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -1040, 0)
    nrm = MEL.create_material_expression(mat, ue.MaterialExpressionVertexNormalWS, -1040, 120)
    cam = MEL.create_material_expression(mat, ue.MaterialExpressionCameraVectorWS, -1040, 240)
    t_tend = make_tex_obj_expr(mat, tex_tendril, -1040, 360)
    t_turb = make_tex_obj_expr(mat, tex_turb, -1040, 480)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1040, 600)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl = r"""
float u = UV.x;
float v = UV.y;      // 0 = meadow grass floor -> 1 = orb underside
float vEnv  = saturate(VC.r);
float phase = VC.g;
float isRibbon = step(0.75, VC.b);

// Continuous UPWARD wispy mist siphon (NO horizontal cylinder bands — vertical cloud breakup!)
float2 uvM1 = float2(u * 1.4 - T * 0.14 + phase * 1.7, v * 1.15 - T * 0.36);
float2 uvM2 = float2(u * 2.6 + T * 0.10 - phase * 2.3, v * 2.15 - T * 0.58);
float4 m1 = Texture2DSample(TendTex, TendTexSampler, uvM1);
float4 m2 = Texture2DSample(TurbTex, TurbTexSampler, uvM2 + (m1.rb - 0.5) * 0.24);

float ndotv = abs(dot(normalize(Nws), normalize(Vws)));
float funnelSoft = pow(smoothstep(0.12, 0.68, ndotv), 1.35);
float ribbonSoft = pow(smoothstep(1.0, 0.12, abs(u - 0.5) * 2.0), 1.3);
float edgeSoft = lerp(funnelSoft, ribbonSoft, isRibbon);

// Heavy organic wispy smoke erosion breaks any silhouette into soft rising vapor clouds!
float cloudErode = smoothstep(0.32, 0.84, m2.r * 0.55 + m1.b * 0.45);
float mist = cloudErode * smoothstep(0.20, 0.78, m1.r * 0.60 + m2.a * 0.40) * vEnv * edgeSoft;
float vein = pow(saturate(m1.g * 0.65 + m2.g * 0.55), 2.15) * cloudErode * vEnv * edgeSoft * lerp(0.45, 1.30, v);

float3 cGroundMist = float3(0.022, 0.005, 0.055);
float3 cSiphonVio  = float3(0.280, 0.038, 0.700);
float3 cBrightVein = float3(0.740, 0.240, 1.000);

float3 col = lerp(cGroundMist, cSiphonVio, saturate(m1.r * 0.65 + v * 0.35));
col += cBrightVein * (vein * 1.05);

float alpha = saturate((mist * lerp(0.36, 0.52, isRibbon) + vein * 0.48) * saturate(Intensity));
return float4(col * max(0.0, Intensity), alpha);
"""
    cust = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -540, -40)
    cust.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT4)
    cust.set_editor_property("description", "HMGroundSiphonHLSL")
    cust.set_editor_property("code", hlsl.strip())
    cust.set_editor_property(
        "inputs",
        [
            make_custom_input("UV"),
            make_custom_input("T"),
            make_custom_input("VC"),
            make_custom_input("Nws"),
            make_custom_input("Vws"),
            make_custom_input("TendTex"),
            make_custom_input("TurbTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv, "", cust, "UV")
    MEL.connect_material_expressions(tm, "", cust, "T")
    MEL.connect_material_expressions(vc, "", cust, "VC")
    MEL.connect_material_expressions(nrm, "", cust, "Nws")
    MEL.connect_material_expressions(cam, "", cust, "Vws")
    MEL.connect_material_expressions(t_tend, "", cust, "TendTex")
    MEL.connect_material_expressions(t_turb, "", cust, "TurbTex")
    MEL.connect_material_expressions(p_int, "", cust, "Intensity")

    rgb, alpha = split_rgb_a(mat, cust, -240, -40)
    connect_eye_adapt_inverse(mat, rgb, 60, -100, gain=0.96)

    df = make_depth_fade(mat, 42.0, -240, 140)
    op_mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -20, 80)
    MEL.connect_material_expressions(alpha, "", op_mul, "A")
    MEL.connect_material_expressions(df, "", op_mul, "B")
    MEL.connect_material_property(op_mul, "", ue.MaterialProperty.MP_OPACITY)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 7. M_HM_Orb_ConvergingSparks: 220 Photographic Velocity-Stretched GPU-WPO Sparks
# =============================================================================

def build_converging_sparks_mat(tex_tendril):
    """Additive GPU-WPO helical inward-converging sparks & drifting violet cinders.
    Strictly float3 VC.r/g/b (ZERO .a swizzle!), photographic spark profile from TendTex.A."""
    mat = create_or_reset_material(
        MAT_DIR,
        "M_HM_Orb_ConvergingSparks",
        ue.BlendMode.BLEND_ADDITIVE,
        ue.MaterialShadingModel.MSM_UNLIT,
        two_sided=True,
    )

    uv0 = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1060, -260)
    uv0.set_editor_property("coordinate_index", 0)
    uv1 = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1060, -140)
    uv1.set_editor_property("coordinate_index", 1)
    uv2 = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -1060, -20)
    uv2.set_editor_property("coordinate_index", 2)
    tm = MEL.create_material_expression(mat, ue.MaterialExpressionTime, -1060, 100)
    vc = MEL.create_material_expression(mat, ue.MaterialExpressionVertexColor, -1060, 220)
    t_tend = make_tex_obj_expr(mat, tex_tendril, -1060, 340)
    p_int = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -1060, 460)
    p_int.set_editor_property("parameter_name", "OrbIntensity")
    p_int.set_editor_property("default_value", 1.0)

    hlsl_em = r"""
float4 sp = Texture2DSample(TendTex, TendTexSampler, UV0);
float sparkMask = sp.a;

float speed = 0.22 + 0.22 * VC.g;
float cycle = frac(T * speed + VC.r);  // 0 = outer meadow air -> 1 = absorbed into singularity

float lifeFade = smoothstep(0.0, 0.14, cycle) * (1.0 - smoothstep(0.84, 1.0, cycle));
float flicker  = 0.65 + 0.35 * sin(T * (7.5 + 8.5 * UV2.y) + VC.r * 31.4);
float accel    = lerp(0.75, 1.55, pow(cycle, 1.2));

// Varied realistic color temperature per ember: deep indigo-violet, rich amethyst, rare hot lilac core
float3 cDeep   = float3(0.42, 0.06, 0.98);
float3 cAmeth  = float3(0.72, 0.20, 1.00);
float3 cHot    = float3(0.96, 0.68, 1.00);
float3 tint    = lerp(cDeep, cAmeth, smoothstep(0.15, 0.85, UV2.y));
float3 col     = tint * sparkMask + cHot * pow(sparkMask, 2.8) * (0.45 + 0.55 * UV2.y);

float bright = 0.52 + 0.48 * UV2.y;
return col * (lifeFade * flicker * accel * bright * 1.05 * max(0.0, Intensity));
"""
    cust_em = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, -140)
    cust_em.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_em.set_editor_property("description", "HMOrbSparksEmissiveHLSL")
    cust_em.set_editor_property("code", hlsl_em.strip())
    cust_em.set_editor_property(
        "inputs",
        [
            make_custom_input("UV0"),
            make_custom_input("UV2"),
            make_custom_input("T"),
            make_custom_input("VC"),
            make_custom_input("TendTex"),
            make_custom_input("Intensity"),
        ],
    )
    MEL.connect_material_expressions(uv0, "", cust_em, "UV0")
    MEL.connect_material_expressions(uv2, "", cust_em, "UV2")
    MEL.connect_material_expressions(tm, "", cust_em, "T")
    MEL.connect_material_expressions(vc, "", cust_em, "VC")
    MEL.connect_material_expressions(t_tend, "", cust_em, "TendTex")
    MEL.connect_material_expressions(p_int, "", cust_em, "Intensity")

    df = make_depth_fade(mat, 20.0, -320, 20)
    mul = MEL.create_material_expression(mat, ue.MaterialExpressionMultiply, -180, -140)
    MEL.connect_material_expressions(cust_em, "", mul, "A")
    MEL.connect_material_expressions(df, "", mul, "B")
    connect_eye_adapt_inverse(mat, mul, 40, -140, gain=1.02)

    # GPU WPO: 1.65-turn helical inward spiral from R=435 cm -> R=90 cm!
    hlsl_wpo = r"""
float3 p0 = (float3(UV1.x, UV1.y, UV2.x) * 2.0 - 1.0) * 460.0;
float p0Len = max(1.0, length(p0));

float speed = 0.22 + 0.22 * VC.g;
float cycle = frac(T * speed + VC.r);

float rNow = lerp(435.0, 90.0, pow(cycle, 1.24));
float az0 = atan2(p0.y, p0.x);
float dirSign = (VC.b >= 0.20) ? 1.0 : -1.0;
float azNow = az0 + dirSign * cycle * 6.283185 * 1.65;

float elev0 = asin(clamp(p0.z / p0Len, -0.92, 0.92));
float elevNow = elev0 * (1.0 - 0.36 * cycle) + sin(cycle * 6.283185 + UV2.y * 6.283) * 0.09 * (1.0 - cycle);

float cE = cos(elevNow);
float3 pNow = float3(cos(azNow) * cE, sin(azNow) * cE, sin(elevNow)) * rNow;
return pNow - p0;
"""
    cust_wpo = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -560, 200)
    cust_wpo.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    cust_wpo.set_editor_property("description", "HMOrbSparksLocalWPOHLSL")
    cust_wpo.set_editor_property("code", hlsl_wpo.strip())
    cust_wpo.set_editor_property(
        "inputs",
        [make_custom_input("UV1"), make_custom_input("UV2"), make_custom_input("T"), make_custom_input("VC")],
    )
    MEL.connect_material_expressions(uv1, "", cust_wpo, "UV1")
    MEL.connect_material_expressions(uv2, "", cust_wpo, "UV2")
    MEL.connect_material_expressions(tm, "", cust_wpo, "T")
    MEL.connect_material_expressions(vc, "", cust_wpo, "VC")

    xform = MEL.create_material_expression(mat, ue.MaterialExpressionTransform, -260, 200)
    xform.set_editor_property("transform_source_type", ue.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_LOCAL)
    xform.set_editor_property("transform_type", ue.MaterialVectorCoordTransform.TRANSFORM_WORLD)
    MEL.connect_material_expressions(cust_wpo, "", xform, "")
    MEL.connect_material_property(xform, "", ue.MaterialProperty.MP_WORLD_POSITION_OFFSET)

    MEL.recompile_material(mat)
    EAL.save_loaded_asset(mat, only_if_is_dirty=False)
    return mat


# =============================================================================
# 8. Import All 7 V3 Static Meshes (Non-Nanite, LODs, Expanded WPO Bounds, 0 Coll)
# =============================================================================

def import_mesh(fbx_name: str, mat_asset, gen_lods: bool = True, pad_bounds: float = 0.0):
    EAL.make_directory(MESH_DIR)
    fbx_path = SRC_DIR / f"{fbx_name}.fbx"
    if not fbx_path.exists():
        raise FileNotFoundError(f"Missing FBX: {fbx_path}")

    task = ue.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = MESH_DIR
    task.destination_name = fbx_name
    task.replace_existing = True
    task.automated = True
    task.save = True

    opts = ue.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = ue.FBXImportType.FBXIT_STATIC_MESH

    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = False
    sm_data.vertex_color_import_option = ue.VertexColorImportOption.REPLACE
    sm_data.normal_import_method = ue.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    task.options = opts

    AT.import_asset_tasks([task])
    pkg = f"{MESH_DIR}/{fbx_name}"
    sm = ue.load_asset(pkg)
    if not sm:
        raise RuntimeError(f"Failed loading imported StaticMesh: {pkg}")

    try:
        ns = sm.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", False)
        sm.set_editor_property("nanite_settings", ns)
    except Exception:
        pass

    mats = sm.get_editor_property("static_materials")
    if mats and len(mats) > 0:
        sm.set_material(0, mat_asset)

    if pad_bounds > 0.0:
        try:
            sm.set_editor_property("positive_bounds_extension", ue.Vector(pad_bounds, pad_bounds, pad_bounds))
            sm.set_editor_property("negative_bounds_extension", ue.Vector(pad_bounds, pad_bounds, pad_bounds))
        except Exception:
            pass

    if gen_lods:
        try:
            lod_opts = ue.StaticMeshReductionOptions()
            s0 = ue.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0)
            s1 = ue.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35)
            s2 = ue.StaticMeshReductionSettings(percent_triangles=0.28, screen_size=0.14)
            lod_opts.reduction_settings = [s0, s1, s2]
            lod_opts.auto_compute_lod_screen_size = False
            SMES.set_lods(sm, lod_opts)
        except Exception as exc:
            ue.log_warning(f"LOD generation warning on {fbx_name}: {exc}")

    try:
        SMES.remove_collisions(sm)
    except Exception:
        pass

    EAL.save_loaded_asset(sm, only_if_is_dirty=False)
    b = sm.get_bounding_box()
    size = b.max - b.min
    try:
        tris = int(SMES.get_number_triangles(sm, 0))
    except Exception:
        tris = -1
    ue.log(f"[MESH-V3] {pkg}: tris_l0={tris}, size=({size.x:.1f},{size.y:.1f},{size.z:.1f})")
    return pkg, tris, [round(float(size.x), 1), round(float(size.y), 1), round(float(size.z), 1)]


def main():
    tex_turb = import_vfx_texture("T_HM_Orb_Turbulence_RGBA")
    tex_tend = import_vfx_texture("T_HM_Orb_TendrilPlasma_RGBA")

    m_core = build_singularity_core_mat(tex_turb)
    m_corona = build_corona_flares_mat(tex_turb, tex_tend)
    m_lens = build_gravitational_lens_mat(tex_turb)
    m_ether = build_dark_ether_swirl_mat(tex_tend, tex_turb)
    m_fils = build_energy_filaments_mat(tex_tend)
    m_siphon = build_ground_siphon_mat(tex_tend, tex_turb)
    m_sparks = build_converging_sparks_mat(tex_tend)

    specs = [
        ("SM_HM_Orb_SingularityCore", m_core, True, 18.0),
        ("SM_HM_Orb_CoronaFlares", m_corona, True, 24.0),
        ("SM_HM_Orb_GravitationalLens", m_lens, True, 12.0),
        ("SM_HM_Orb_DarkEtherSwirl", m_ether, True, 32.0),
        ("SM_HM_Orb_EnergyFilaments", m_fils, True, 24.0),
        ("SM_HM_Orb_GroundSiphon", m_siphon, True, 24.0),
        ("SM_HM_Orb_ConvergingSparks", m_sparks, False, 56.0),
    ]

    meshes_info = {}
    for mesh_name, mat_asset, gen_lods, pad in specs:
        pkg, tris, sz = import_mesh(mesh_name, mat_asset, gen_lods=gen_lods, pad_bounds=pad)
        meshes_info[mesh_name] = {"package": pkg, "tris_l0": tris, "size_cm": sz}

    receipt = {
        "version": "V3_PhotorealisticSingularity",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "textures": [f"{TEX_DIR}/T_HM_Orb_Turbulence_RGBA", f"{TEX_DIR}/T_HM_Orb_TendrilPlasma_RGBA"],
        "materials": [
            f"{MAT_DIR}/M_HM_Orb_SingularityCore",
            f"{MAT_DIR}/M_HM_Orb_CoronaFlares",
            f"{MAT_DIR}/M_HM_Orb_GravitationalLens",
            f"{MAT_DIR}/M_HM_Orb_DarkEtherSwirl",
            f"{MAT_DIR}/M_HM_Orb_EnergyFilaments",
            f"{MAT_DIR}/M_HM_Orb_GroundSiphon",
            f"{MAT_DIR}/M_HM_Orb_ConvergingSparks",
        ],
        "meshes": meshes_info,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"[OK] Saved V3 import receipt -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
