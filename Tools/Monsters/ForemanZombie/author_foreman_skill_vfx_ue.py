"""Author all 4 ForemanZombie Skill VFX materials in UE 5.8 (/Game/Monsters/ForemanZombie/VFX/):

  1. M_ForemanRallyWave        - Horizontal expanding semi-transparent alternating RED-and-WHITE concentric shockwave
                                 ring emitted when Foreman raises his hand to cast Rally/Inspire (Howl).
  2. M_ForemanInspireFootRing  - Continuously outward-expanding semi-transparent RED-and-WHITE concentric foot rings
                                 displayed beneath every monster buffed by Foreman's Inspire aura.
  3. M_ForemanSummonFissure    - Dark subterranean pit/rift ground aperture beneath summoning emergence points.
  4. M_ForemanSummonBlackSmoke - Volumetric rolling black subterranean coal-smoke & ash billboard material
                                 (PerInstanceCustomData: [0]=Alpha, [1]=Life01, [2]=Seed) matching FPSGAME smoke style.

Designed to run inside an isolated UE5 Host project (with T_VFX_Noise_01 & T_VFX_Smoke_01 copied in) so all 4
materials compile cleanly to SM6 with 0 errors and can be atomically published into F:/FPSGAMEData/Content/.
"""
from __future__ import annotations

import unreal as u

DEST = "/Game/Monsters/ForemanZombie/VFX"
LIB = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary

NOISE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Noise_01"
SMOKE_TEX_PATH = "/Game/Vefects/Free_Fire/Shared/Textures/T_VFX_Smoke_01"


def make_or_load_mat(name: str) -> u.Material:
    EAL.make_directory(DEST)
    full = f"{DEST}/{name}"
    if EAL.does_asset_exist(full):
        mat = u.load_asset(full)
    else:
        mat = TOOLS.create_asset(name, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_DOF)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    return mat


def node(mat, cls, x=0, y=0, **props):
    ex = LIB.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        ex.set_editor_property(k, v)
    return ex


def wire(src, dst, dst_pin, src_out=""):
    if not LIB.connect_material_expressions(src, src_out, dst, dst_pin):
        raise RuntimeError(f"Failed connecting {src} -> {dst}.{dst_pin}")


def custom_inputs(names):
    out = []
    for n in names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", n)
        out.append(ci)
    return out


def finalize(mat, name: str):
    LIB.recompile_material(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving material {name}")
    u.log(f"FOREMAN_VFX_MAT_SAVED: {mat.get_path_name()}")


def build_rally_wave(tex_noise):
    """Horizontal expanding semi-transparent RED-and-WHITE alternating concentric shockwave ring."""
    mat = make_or_load_mat("M_ForemanRallyWave")
    uv = node(mat, u.MaterialExpressionTextureCoordinate, -650, -180)
    progress = node(mat, u.MaterialExpressionScalarParameter, -650, -60, parameter_name="Progress", default_value=0.45)
    wtime = node(mat, u.MaterialExpressionScalarParameter, -650, 40, parameter_name="WaveTime", default_value=0.45)
    op_scale = node(mat, u.MaterialExpressionScalarParameter, -650, 140, parameter_name="OpacityScale", default_value=0.62)
    noise_obj = node(
        mat, u.MaterialExpressionTextureObject, -650, 260,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

// Swirling dark-tactical organic edge turbulence (breaks rigid geometric vector look)
float2 nUV1 = float2(uAng * 3.0 + WaveTime * 0.14, r * 2.2 - WaveTime * 0.65);
float2 nUV2 = float2(uAng * 6.0 - WaveTime * 0.22, r * 3.8 - WaveTime * 0.95);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV1).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV2).r;
float turb = (n1 * 0.65 + n2 * 0.35 - 0.5);

float rW = r + turb * 0.032;

// Alternating RED / WHITE / RED concentric horizontal bands near the expanding shockwave front!
// Outer leading crimson ring (r ~ 0.86)
float outerRed = exp(-pow((rW - 0.85) / 0.058, 2.0));
// Crisp alternating warm-white middle ring (r ~ 0.72)
float midWhite = exp(-pow((rW - 0.71) / 0.046, 2.0));
// Secondary trailing crimson ring (r ~ 0.57)
float innerRed = exp(-pow((rW - 0.57) / 0.044, 2.0)) * 0.82;
// Subtle trailing ivory harmonic echo (r ~ 0.44)
float echoWhite = exp(-pow((rW - 0.44) / 0.036, 2.0)) * 0.50;

// Faint dusty red-white energy wash between bands so rings feel unified
float wash = smoothstep(0.28, 0.55, r) * (1.0 - smoothstep(0.84, 0.97, r)) * (0.14 + 0.10 * n1);

// Subtle radial warcry streaks around circumference
float streak = 0.84 + 0.28 * sin(ang * 12.0 + WaveTime * 3.0 + n1 * 3.14);

// Hard outer clip to zero before square plane border (ZERO square artifacts!)
float borderClip = 1.0 - smoothstep(0.91, 0.995, r);
float centerClip = smoothstep(0.06, 0.18, r);

// Alternating crimson-red & warm ivory-white palette (calibrated HDR, non-cartoonish!)
float3 crimson = float3(1.95, 0.10, 0.07);
float3 ivory   = float3(1.65, 1.54, 1.44);
float3 washCol = float3(0.85, 0.24, 0.20);

float redW   = (outerRed + innerRed) * streak;
float whiteW = (midWhite + echoWhite) * (0.90 + 0.16 * n2);

float3 col = crimson * redW + ivory * whiteW + washCol * wash;
float peak = max(redW, whiteW);
float alpha = saturate(redW * 0.88 + whiteW * 0.82 + wash * 0.55) * borderClip * centerClip;

// Smooth cast progress fade-in & fade-out
float fadeIn  = smoothstep(0.0, 0.08, Progress);
float fadeOut = 1.0 - smoothstep(0.58, 1.0, Progress);
alpha *= fadeIn * fadeOut * OpacityScale;

// Keep color clean under translucency
col /= max(0.35, peak + wash + 0.15);
col *= (1.15 + 0.45 * peak);
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Foreman horizontal expanding red-white alternating shockwave ring",
        code=hlsl,
        inputs=custom_inputs(["UV", "Progress", "WaveTime", "OpacityScale", "NoiseTex"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(progress, cust, "Progress")
    wire(wtime, cust, "WaveTime")
    wire(op_scale, cust, "OpacityScale")
    wire(noise_obj, cust, "NoiseTex")

    rgb = node(mat, u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=14.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize(mat, "M_ForemanRallyWave")


def build_inspire_foot_ring(tex_noise):
    """Continuously outward-expanding semi-transparent RED-and-WHITE concentric foot rings on buffed monsters."""
    mat = make_or_load_mat("M_ForemanInspireFootRing")
    uv = node(mat, u.MaterialExpressionTextureCoordinate, -650, -180)
    wtime = node(mat, u.MaterialExpressionScalarParameter, -650, -60, parameter_name="WaveTime", default_value=0.35)
    fade = node(mat, u.MaterialExpressionScalarParameter, -650, 40, parameter_name="Fade", default_value=1.0)
    op_scale = node(mat, u.MaterialExpressionScalarParameter, -650, 140, parameter_name="OpacityScale", default_value=0.56)
    noise_obj = node(
        mat, u.MaterialExpressionTextureObject, -650, 260,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

float2 nUV = float2(uAng * 3.0 + WaveTime * 0.18, r * 2.5 - WaveTime * 0.72);
float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, nUV).r;
float n2 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(uAng * 5.0 - WaveTime * 0.25, r * 3.4 - WaveTime * 0.55)).r;
float turb = (n1 * 0.6 + n2 * 0.4 - 0.5) * 0.026;
float rW = r + turb;

// Two continuous phase-staggered outward-expanding red-and-white twin ripples!
float speed = 0.78;
float p1 = frac(WaveTime * speed);
float p2 = frac(WaveTime * speed + 0.5);

// Each wave expands smoothly from boot radius (0.18) -> outer rim (0.93)
float r1 = lerp(0.16, 0.92, p1);
float r2 = lerp(0.16, 0.92, p2);
float env1 = smoothstep(0.0, 0.14, p1) * (1.0 - smoothstep(0.64, 1.0, p1));
float env2 = smoothstep(0.0, 0.14, p2) * (1.0 - smoothstep(0.64, 1.0, p2));

// Alternating RED leading rim + WHITE trailing companion rim on EVERY expanding pulse!
float red1   = exp(-pow((rW - r1) / 0.048, 2.0)) * env1;
float white1 = exp(-pow((rW - (r1 - 0.085)) / 0.038, 2.0)) * env1 * smoothstep(0.08, 0.20, p1);

float red2   = exp(-pow((rW - r2) / 0.048, 2.0)) * env2;
float white2 = exp(-pow((rW - (r2 - 0.085)) / 0.038, 2.0)) * env2 * smoothstep(0.08, 0.20, p2);

// Subtle steady inner crimson-white anchor glow right around the monster's boots so buff reads immediately!
float bootGlow = exp(-pow((rW - 0.26) / 0.085, 2.0)) * 0.34;
float bootWhite = exp(-pow((rW - 0.20) / 0.045, 2.0)) * 0.24;

float borderClip = 1.0 - smoothstep(0.90, 0.995, r);
float centerClip = smoothstep(0.04, 0.13, r);

float redSum   = saturate(red1 + red2 + bootGlow) * (0.86 + 0.24 * n1);
float whiteSum = saturate(white1 + white2 + bootWhite) * (0.88 + 0.20 * n2);

float3 crimson = float3(1.85, 0.09, 0.06);
float3 ivory   = float3(1.55, 1.46, 1.38);

float3 col = crimson * redSum + ivory * whiteSum;
float peak = max(redSum, whiteSum);
col /= max(0.35, peak + 0.12);
col *= (1.05 + 0.40 * peak);

float alpha = saturate(redSum * 0.85 + whiteSum * 0.78) * borderClip * centerClip * Fade * OpacityScale;
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Continuously outward-expanding red-white semi-transparent buffed monster foot ring",
        code=hlsl,
        inputs=custom_inputs(["UV", "WaveTime", "Fade", "OpacityScale", "NoiseTex"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(wtime, cust, "WaveTime")
    wire(fade, cust, "Fade")
    wire(op_scale, cust, "OpacityScale")
    wire(noise_obj, cust, "NoiseTex")

    rgb = node(mat, u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=10.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize(mat, "M_ForemanInspireFootRing")


def build_summon_fissure(tex_noise, tex_smoke):
    """Dark subterranean ground rift / soot pit aperture beneath summoned emerging monsters."""
    mat = make_or_load_mat("M_ForemanSummonFissure")
    uv = node(mat, u.MaterialExpressionTextureCoordinate, -650, -180)
    wtime = node(mat, u.MaterialExpressionScalarParameter, -650, -60, parameter_name="WaveTime", default_value=1.0)
    fade = node(mat, u.MaterialExpressionScalarParameter, -650, 40, parameter_name="Fade", default_value=1.0)
    noise_obj = node(
        mat, u.MaterialExpressionTextureObject, -650, 160,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    smoke_obj = node(
        mat, u.MaterialExpressionTextureObject, -650, 280,
        texture=tex_smoke,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);
float uAng = frac(ang / 6.2831853 + 0.5);

float n1 = Texture2DSample(NoiseTex, NoiseTexSampler, float2(uAng * 3.0 + WaveTime * 0.08, r * 2.2 - WaveTime * 0.20)).r;
float s1 = Texture2DSample(SmokeTex, SmokeTexSampler, UV * 1.45 + float2(WaveTime * 0.06, -WaveTime * 0.08)).r;

// Ragged organic coal-earth hole aperture in center + swirling soot skirt around rim
float rWarp = r + (n1 - 0.5) * 0.16 + (s1 - 0.5) * 0.09;
float coreHole = 1.0 - smoothstep(0.32, 0.62, rWarp);
float rimMist  = smoothstep(0.28, 0.52, rWarp) * (1.0 - smoothstep(0.58, 0.94, rWarp)) * (0.45 + 0.55 * s1);
float borderClip = 1.0 - smoothstep(0.90, 0.995, r);

// Deep subterranean void black core + smoky charcoal-ash rim (matches dark horror realism)
float3 holeCol = float3(0.008, 0.007, 0.009);
float3 ashRim  = float3(0.055, 0.050, 0.048) * (0.65 + 0.55 * n1);
float3 col = lerp(ashRim, holeCol, coreHole);

float alpha = saturate(coreHole * 0.92 + rimMist * 0.68) * borderClip * Fade;
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Dark subterranean pit fissure aperture beneath summoned zombies",
        code=hlsl,
        inputs=custom_inputs(["UV", "WaveTime", "Fade", "NoiseTex", "SmokeTex"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(wtime, cust, "WaveTime")
    wire(fade, cust, "Fade")
    wire(noise_obj, cust, "NoiseTex")
    wire(smoke_obj, cust, "SmokeTex")

    rgb = node(mat, u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=10.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize(mat, "M_ForemanSummonFissure")


def build_summon_black_smoke(tex_noise, tex_smoke):
    """Volumetric rolling black subterranean smoke billow material (Instanced Static Mesh billboards + DepthFade)."""
    mat = make_or_load_mat("M_ForemanSummonBlackSmoke")
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    uv = node(mat, u.MaterialExpressionTextureCoordinate, -700, -200)
    cd_alpha = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, -90, data_index=0, const_default_value=0.75)
    cd_life = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, 0, data_index=1, const_default_value=0.35)
    cd_seed = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, 90, data_index=2, const_default_value=0.25)
    noise_obj = node(
        mat, u.MaterialExpressionTextureObject, -700, 200,
        texture=tex_noise,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )
    smoke_obj = node(
        mat, u.MaterialExpressionTextureObject, -700, 320,
        texture=tex_smoke,
        sampler_type=u.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE,
    )

    hlsl = r"""
float2 c = UV - 0.5;
float r = length(c) * 2.0;

// Per-particle random spin & rolling UV evolution so every puff looks like unique churning coal smoke!
float ang = Seed * 6.2831853 + (Seed > 0.5 ? 1.0 : -1.0) * Life01 * 1.15;
float ca = cos(ang), sa = sin(ang);
float2 rc = float2(c.x * ca - c.y * sa, c.x * sa + c.y * ca) + 0.5;

float2 uvS1 = rc * 0.92 + float2(Seed * 1.73, -Life01 * 0.24);
float2 uvN1 = rc * 1.65 + float2(-Seed * 2.17 + Life01 * 0.16, -Life01 * 0.36);

float smokeA = Texture2DSample(SmokeTex, SmokeTexSampler, uvS1).r;
float noiseB = Texture2DSample(NoiseTex, NoiseTexSampler, uvN1).r;
float billow = saturate(smokeA * 0.72 + noiseB * 0.42);

// Soft radial Gaussian envelope (ZERO hard card square borders!)
float radial = saturate(1.0 - smoothstep(0.18, 0.98, r + (noiseB - 0.5) * 0.28));
float density = smoothstep(0.14, 0.78, billow * radial);

// 3D volumetric coal-smoke shading: pitch-black dense core -> warm dark-charcoal upper/edge fold!
// Gives crisp billowing depth against both dark cavern walls AND bright outdoor terrain!
float topLight = saturate(0.5 - c.y * 0.95);
float rim = saturate(1.0 - density * 0.85) * 0.65 + topLight * 0.35;
float3 sootCore = float3(0.012, 0.012, 0.015);
float3 sootFold = float3(0.072, 0.068, 0.075);
float3 ashWisp  = float3(0.135, 0.125, 0.130);

float3 col = lerp(sootCore, sootFold, saturate(rim * 0.85 + noiseB * 0.25));
col = lerp(col, ashWisp, saturate((1.0 - radial) * 0.35 * topLight));

// Soft erosion as puff ages out cleanly
float erode = smoothstep(Life01 * 0.55, Life01 * 0.55 + 0.42, billow * radial);
float alpha = saturate(density * erode * AlphaIn);
return float4(col, alpha);
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Volumetric rolling black subterranean smoke puff with per-instance evolution",
        code=hlsl,
        inputs=custom_inputs(["UV", "AlphaIn", "Life01", "Seed", "NoiseTex", "SmokeTex"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(cd_alpha, cust, "AlphaIn")
    wire(cd_life, cust, "Life01")
    wire(cd_seed, cust, "Seed")
    wire(noise_obj, cust, "NoiseTex")
    wire(smoke_obj, cust, "SmokeTex")

    rgb = node(mat, u.MaterialExpressionComponentMask, 60, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 60, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 260, 80, fade_distance_default=26.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    LIB.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize(mat, "M_ForemanSummonBlackSmoke")


def main():
    tex_noise = u.load_asset(NOISE_TEX_PATH)
    tex_smoke = u.load_asset(SMOKE_TEX_PATH)
    if not tex_noise or not tex_smoke:
        raise RuntimeError(f"Missing shared VFX textures: noise={tex_noise} smoke={tex_smoke}")
    build_rally_wave(tex_noise)
    build_inspire_foot_ring(tex_noise)
    build_summon_fissure(tex_noise, tex_smoke)
    build_summon_black_smoke(tex_noise, tex_smoke)
    u.log("FOREMAN_SKILL_VFX_ALL_DONE")


if __name__ == "__main__":
    main()
