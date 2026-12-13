"""UE 5.8 V4 Upgrade Script for QuarryCavern Boss 「魔晶构造体」 & Foreman Summon Black Smoke Fix:
  1. Re-imports rebuilt, distortion-free 60fps `A_Construct_Pulse.fbx` onto `SK_MagicCrystalConstruct_Phase2_Skeleton`.
  2. Fixes `/Game/Monsters/ForemanZombie/VFX/M_ForemanSummonBlackSmoke` & `M_ForemanSummonFissure`
     (used by BOTH MagicCrystalConstruct Spider Summon AND ForemanZombie Summon!):
     - 100% flat inline SM6 procedural domain-warped FBM billowing obsidian/charcoal coal-smoke (ZERO structs,
       ZERO external texture risk!) routed through `MaterialExpressionEyeAdaptationInverse` -> guaranteed pitch-black /
       dark-charcoal smoke in BOTH pitch-black caves AND sunlit outdoor maps!
  3. Authors `/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_BlueScorch`
     (charred obsidian cleft + glowing electric-sapphire arcane scorch fissures for the 3x Crystal Greatsword impact!).
  4. Authors `/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials/M_MagicCrystalConstruct_CrystalDomainFloor`
     (deep royal-sapphire fractured crystal-vein ground glow replacing pale white-ice `M_FrostSurfaceSheet` in
     `AConstructGlacialDomainAttack`).
  5. Verifies `M_BlueCrystalKnight_Crystal` has `used_with_instanced_static_meshes = True` for crystal cones.
"""
from __future__ import annotations

from pathlib import Path
import unreal as u

SRC_ANIM_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MagicCrystalConstruct\Exports\Animations\A_Construct_Pulse.fbx")
SKEL_PATH    = "/Game/Monsters/MineZombies/MagicCrystalConstruct/Meshes/SK_MagicCrystalConstruct_Phase2_Skeleton"
ANIM_DEST    = "/Game/Monsters/MineZombies/MagicCrystalConstruct/Animations"
MAT_DEST     = "/Game/Monsters/MineZombies/MagicCrystalConstruct/Materials"
FOREMAN_DEST = "/Game/Monsters/ForemanZombie/VFX"
CRYSTAL_MAT  = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials/M_BlueCrystalKnight_Crystal"

LIB   = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL   = u.EditorAssetLibrary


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


def make_translucent_unlit(dest_dir: str, name: str, pass_mode=None) -> u.Material:
    EAL.make_directory(dest_dir)
    full = f"{dest_dir}/{name}"
    mat = u.load_asset(full) if EAL.does_asset_exist(full) else None
    if not isinstance(mat, u.Material):
        mat = TOOLS.create_asset(name, dest_dir, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed creating material {full}")
    LIB.delete_all_material_expressions(mat)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property(
        "translucency_pass",
        pass_mode if pass_mode is not None else u.MaterialTranslucencyPass.MTP_AFTER_DOF,
    )
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("output_translucent_velocity", False)
    return mat


def finalize_mat(mat: u.Material, label: str):
    LIB.recompile_material(mat)
    stats = LIB.get_statistics(mat)
    if not EAL.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {label}")
    u.log(
        f"V4_MAT_SAVED: {mat.get_path_name()} | vs={stats.num_vertex_shader_instructions} "
        f"ps={stats.num_pixel_shader_instructions} tex={stats.num_pixel_texture_samples}"
    )


def wire_eye_adapted_emissive(mat, rgb_expr, x=260, y=-80):
    """Multiply post-exposure target linear color by EyeAdaptationInverse so dark caves never white-out dark smoke or blow out glow."""
    inv_exp = node(mat, u.MaterialExpressionEyeAdaptationInverse, x - 140, y - 130)
    mul = node(mat, u.MaterialExpressionMultiply, x, y)
    wire(rgb_expr, mul, "A")
    wire(inv_exp, mul, "B")
    LIB.connect_material_property(mul, "", u.MaterialProperty.MP_EMISSIVE_COLOR)


# ---------------------------------------------------------------------------
# 1. Fix M_ForemanSummonBlackSmoke & M_ForemanSummonFissure (Foreman + Boss!)
# ---------------------------------------------------------------------------
def fix_foreman_black_smoke():
    mat = make_translucent_unlit(FOREMAN_DEST, "M_ForemanSummonBlackSmoke")
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
    LIB.set_base_material_usage(mat, u.MaterialUsage.MATUSAGE_NIAGARA_SPRITES, True)

    uv       = node(mat, u.MaterialExpressionTextureCoordinate, -700, -180)
    cd_alpha = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, -70, data_index=0, const_default_value=0.78)
    cd_life  = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, 30, data_index=1, const_default_value=0.35)
    cd_seed  = node(mat, u.MaterialExpressionPerInstanceCustomData, -700, 130, data_index=2, const_default_value=0.25)

    # 100% flat inline SM6 domain-warped FBM billowing obsidian/charcoal coal-smoke (ZERO structs, ZERO external textures!)
    hlsl = r"""
float2 c = UV - 0.5;
float r = length(c) * 2.0;

float dirSign = (Seed > 0.5) ? 1.0 : -1.0;
float ang = Seed * 6.2831853 + dirSign * Life01 * 1.25;
float ca = cos(ang), sa = sin(ang);
float2 rc = float2(c.x * ca - c.y * sa, c.x * sa + c.y * ca);
float2 seedOff = float2(Seed * 19.37, frac(Seed * 7.13) * 23.11);

// Octave-loop 1: low-frequency domain warp (w1)
float2 p = rc * 3.6 + seedOff + float2(Life01 * 0.45 * dirSign, -Life01 * 0.95);
float w1 = 0.0;
float amp = 0.52;
for (int k = 0; k < 3; ++k) {
    float2 pi = floor(p);
    float2 pf = frac(p);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(127.1, 311.7))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    w1 += amp * lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    p = float2(0.80 * p.x - 0.60 * p.y, 0.60 * p.x + 0.80 * p.y) * 2.03 + float2(17.1, 31.7);
    amp *= 0.50;
}

// Octave-loop 2: churning volumetric smoke billow (4 octaves)
float2 q = rc * 5.6 - seedOff * 0.5 + float2(w1 * 1.35, -Life01 * 1.35);
float billow = 0.0;
float fine = 0.0;
amp = 0.52;
for (int j = 0; j < 4; ++j) {
    float2 pi = floor(q);
    float2 pf = frac(q);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(269.5, 183.3))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(269.5, 183.3))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float nv = lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    billow += amp * nv;
    if (j >= 2) fine += amp * 2.2 * nv;
    q = float2(0.80 * q.x + 0.60 * q.y, -0.60 * q.x + 0.80 * q.y) * 2.04 + float2(9.3, 21.4);
    amp *= 0.50;
}
float cloud = saturate(billow * 0.72 + fine * 0.28);

// Soft ragged organic silhouette (ZERO hard square billboard edges!)
float rWarp = r + (w1 - 0.5) * 0.36 + (fine - 0.5) * 0.14;
float radial = 1.0 - smoothstep(0.16, 0.96, rWarp);
float edgeKill = 1.0 - smoothstep(0.84, 0.99, r);
float density = smoothstep(0.16, 0.72, cloud * radial);

// True pitch-black / obsidian-charcoal coal smoke (post-exposure linear via EyeAdaptationInverse!)
// Guaranteed rich dark black smoke even in EV=-3 caves AND EV=+3 daylight!
float topShade = saturate(0.50 - c.y * 0.85);
float foldRim  = saturate(1.0 - density * 0.82) * 0.60 + topShade * 0.40;
float3 sootCore = float3(0.0008, 0.0008, 0.0011);
float3 sootFold = float3(0.0065, 0.0062, 0.0078);
float3 ashEdge  = float3(0.0165, 0.0155, 0.0185);

float3 col = lerp(sootCore, sootFold, saturate(foldRim * 0.85 + fine * 0.25));
col = lerp(col, ashEdge, saturate((1.0 - radial) * 0.42 * topShade));

float erode = smoothstep(Life01 * 0.52, Life01 * 0.52 + 0.40, cloud * radial);
float alpha = saturate(density * erode * edgeKill * AlphaIn * 1.22);
return float4(col, alpha);
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Procedural SM6 black subterranean coal smoke (exposure-compensated)",
        code=hlsl,
        inputs=custom_inputs(["UV", "AlphaIn", "Life01", "Seed"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(cd_alpha, cust, "AlphaIn")
    wire(cd_life, cust, "Life01")
    wire(cd_seed, cust, "Seed")

    rgb = node(mat, u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 240, 80, fade_distance_default=26.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    wire_eye_adapted_emissive(mat, rgb, 260, -80)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize_mat(mat, "M_ForemanSummonBlackSmoke")


def fix_foreman_summon_fissure():
    mat = make_translucent_unlit(FOREMAN_DEST, "M_ForemanSummonFissure")
    uv    = node(mat, u.MaterialExpressionTextureCoordinate, -650, -140)
    wtime = node(mat, u.MaterialExpressionScalarParameter, -650, -20, parameter_name="WaveTime", default_value=1.0)
    fade  = node(mat, u.MaterialExpressionScalarParameter, -650, 90, parameter_name="Fade", default_value=1.0)

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);

float2 np = p * 3.4 + float2(WaveTime * 0.14, -WaveTime * 0.18);
float n1 = 0.0;
float amp = 0.52;
for (int i = 0; i < 4; ++i) {
    float2 pi = floor(np);
    float2 pf = frac(np);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(127.1, 311.7))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    n1 += amp * lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    np = float2(0.80 * np.x - 0.60 * np.y, 0.60 * np.x + 0.80 * np.y) * 2.04 + float2(13.7, 7.9);
    amp *= 0.50;
}
float n2 = 0.5 + 0.5 * sin(ang * 7.0 + n1 * 5.0 - WaveTime * 0.8);

float rWarp = r + (n1 - 0.5) * 0.24 + (n2 - 0.5) * 0.10;
float coreHole = 1.0 - smoothstep(0.30, 0.62, rWarp);
float rimMist  = smoothstep(0.26, 0.54, rWarp) * (1.0 - smoothstep(0.58, 0.94, rWarp)) * (0.45 + 0.55 * n1);
float borderClip = 1.0 - smoothstep(0.88, 0.995, r);

float3 holeCol = float3(0.0004, 0.0004, 0.0007);
float3 ashRim  = float3(0.0110, 0.0102, 0.0120) * (0.65 + 0.55 * n1);
float3 col = lerp(ashRim, holeCol, coreHole);

float alpha = saturate(coreHole * 0.94 + rimMist * 0.72) * borderClip * Fade;
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Exposure-compensated dark subterranean pit fissure",
        code=hlsl,
        inputs=custom_inputs(["UV", "WaveTime", "Fade"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(wtime, cust, "WaveTime")
    wire(fade, cust, "Fade")

    rgb = node(mat, u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 240, 80, fade_distance_default=10.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    wire_eye_adapted_emissive(mat, rgb, 260, -80)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize_mat(mat, "M_ForemanSummonFissure")


# ---------------------------------------------------------------------------
# 2. M_MagicCrystalConstruct_BlueScorch (3x Crystal Greatsword Ground Burn Scar!)
# ---------------------------------------------------------------------------
def build_blue_scorch_material():
    mat = make_translucent_unlit(MAT_DEST, "M_MagicCrystalConstruct_BlueScorch")
    uv   = node(mat, u.MaterialExpressionTextureCoordinate, -700, -180)
    time = node(mat, u.MaterialExpressionTime, -700, -80)
    heat = node(mat, u.MaterialExpressionScalarParameter, -700, 20, parameter_name="ImpactHeat", default_value=1.0)
    fade = node(mat, u.MaterialExpressionScalarParameter, -700, 120, parameter_name="ScarFade", default_value=1.0)
    seed = node(mat, u.MaterialExpressionScalarParameter, -700, 220, parameter_name="Seed", default_value=0.0)

    hlsl = r"""
float2 q = UV * 2.0 - 1.0;
float along = q.x;
float across = q.y;

float endTaper = 1.0 - smoothstep(0.70, 0.99, abs(along));
float sideEnv  = 1.0 - smoothstep(0.68, 0.99, abs(across));
float capsuleR = length(float2(along * 0.95, across * 1.05));
float borderKill = endTaper * sideEnv * (1.0 - smoothstep(0.88, 1.04, capsuleR));

// 4-octave FBM for organic burned rock margin
float2 np = float2(UV.x * 7.5 + Seed * 3.1, UV.y * 3.2 - Seed * 2.3);
float nChar = 0.0;
float nFine = 0.0;
float amp = 0.52;
for (int i = 0; i < 4; ++i) {
    float2 pi = floor(np);
    float2 pf = frac(np);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(127.1, 311.7))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453);
    float nv = lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    nChar += amp * nv;
    if (i >= 2) nFine += amp * 2.2 * nv;
    np = float2(0.80 * np.x - 0.60 * np.y, 0.60 * np.x + 0.80 * np.y) * 2.05 + float2(9.2, 13.7);
    amp *= 0.50;
}

// 3-octave ridged noise for branching arcane sapphire scorch cracks
float2 rp = float2(UV.x * 11.0 + Seed * 5.7, UV.y * 5.5 + (nChar - 0.5) * 1.1);
float ridgeVal = 0.0;
amp = 0.55;
for (int j = 0; j < 3; ++j) {
    float2 pi = floor(rp);
    float2 pf = frac(rp);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(269.5, 183.3))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(269.5, 183.3))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float nv = lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    float rg = 1.0 - abs(nv * 2.0 - 1.0);
    ridgeVal += amp * rg * rg;
    rp = float2(0.80 * rp.x + 0.60 * rp.y, -0.60 * rp.x + 0.80 * rp.y) * 2.18 + float2(5.4, 19.1);
    amp *= 0.48;
}

float wAcross = abs(across) + (nChar - 0.5) * 0.34 + (nFine - 0.5) * 0.14;
float scorchMask = (1.0 - smoothstep(0.18, 0.82, wAcross)) * (1.0 - smoothstep(0.74, 0.98, abs(along) + (nChar - 0.5) * 0.16));

float cleftW = abs(across + (nChar - 0.5) * 0.08);
float coreCleft = exp(-pow(cleftW / 0.075, 2.0)) * (1.0 - smoothstep(0.68, 0.94, abs(along)));
float veins = smoothstep(0.62, 0.92, ridgeVal) * (1.0 - smoothstep(0.08, 0.72, wAcross)) * endTaper;

float simmer = 0.82 + 0.18 * sin(Time * 5.5 + UV.x * 18.0 + nChar * 6.28);
float glowEnergy = saturate(coreCleft * 1.35 + veins * 0.95) * (0.28 + 1.35 * ImpactHeat) * simmer;

float3 charSoot   = float3(0.0025, 0.0055, 0.0160);
float3 blueScorch = float3(0.025,  0.140,  0.580);
float3 arcaneVein = float3(0.120,  0.680,  2.600);
float3 hotCore    = float3(0.650,  1.950,  4.200);

float3 col = lerp(charSoot, blueScorch, saturate((1.0 - wAcross) * 0.55 * nFine + ImpactHeat * 0.25));
col += arcaneVein * veins * (0.35 + 1.45 * ImpactHeat) * simmer;
col += hotCore * coreCleft * (0.22 + 1.30 * ImpactHeat) * simmer;

float alpha = saturate(scorchMask * 0.88 + glowEnergy * 0.65) * borderKill * ScarFade;
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Crystal Greatsword charred obsidian & glowing sapphire blue scorch trench",
        code=hlsl,
        inputs=custom_inputs(["UV", "Time", "ImpactHeat", "ScarFade", "Seed"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(time, cust, "Time")
    wire(heat, cust, "ImpactHeat")
    wire(fade, cust, "ScarFade")
    wire(seed, cust, "Seed")

    rgb = node(mat, u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 240, 80, fade_distance_default=12.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    wire_eye_adapted_emissive(mat, rgb, 260, -80)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize_mat(mat, "M_MagicCrystalConstruct_BlueScorch")


# ---------------------------------------------------------------------------
# 3. M_MagicCrystalConstruct_CrystalDomainFloor (Replaces pale-ice FrostSheet!)
# ---------------------------------------------------------------------------
def build_crystal_domain_floor_material():
    mat = make_translucent_unlit(MAT_DEST, "M_MagicCrystalConstruct_CrystalDomainFloor")
    uv     = node(mat, u.MaterialExpressionTextureCoordinate, -700, -180)
    time   = node(mat, u.MaterialExpressionTime, -700, -80)
    reveal = node(mat, u.MaterialExpressionScalarParameter, -700, 20, parameter_name="RevealRadius", default_value=1.0)
    boost  = node(mat, u.MaterialExpressionScalarParameter, -700, 120, parameter_name="EmissiveBoost", default_value=1.25)
    fade   = node(mat, u.MaterialExpressionScalarParameter, -700, 220, parameter_name="Fade", default_value=1.0)

    hlsl = r"""
float2 p = UV * 2.0 - 1.0;
float r = length(p);
float ang = atan2(p.y, p.x);

float2 np = p * 4.5 + float2(Time * 0.06, -Time * 0.05);
float2 npi = floor(np);
float2 npf = frac(np);
float2 npu = npf * npf * (3.0 - 2.0 * npf);
float n1 = lerp(
    lerp(frac(sin(dot(npi, float2(127.1, 311.7))) * 43758.5453),
         frac(sin(dot(npi + float2(1.0, 0.0), float2(127.1, 311.7))) * 43758.5453), npu.x),
    lerp(frac(sin(dot(npi + float2(0.0, 1.0), float2(127.1, 311.7))) * 43758.5453),
         frac(sin(dot(npi + float2(1.0, 1.0), float2(127.1, 311.7))) * 43758.5453), npu.x),
    npu.y);

float2 rp = p * 5.8 + float2(n1 * 0.65, -n1 * 0.45);
float cracks = 0.0;
float amp = 0.55;
for (int i = 0; i < 3; ++i) {
    float2 pi = floor(rp);
    float2 pf = frac(rp);
    float2 pu = pf * pf * (3.0 - 2.0 * pf);
    float ha = frac(sin(dot(pi, float2(269.5, 183.3))) * 43758.5453);
    float hb = frac(sin(dot(pi + float2(1.0, 0.0), float2(269.5, 183.3))) * 43758.5453);
    float hc = frac(sin(dot(pi + float2(0.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float hd = frac(sin(dot(pi + float2(1.0, 1.0), float2(269.5, 183.3))) * 43758.5453);
    float nv = lerp(lerp(ha, hb, pu.x), lerp(hc, hd, pu.x), pu.y);
    float rg = 1.0 - abs(nv * 2.0 - 1.0);
    cracks += amp * rg * rg;
    rp = float2(0.80 * rp.x + 0.60 * rp.y, -0.60 * rp.x + 0.80 * rp.y) * 2.15 + float2(7.3, 15.1);
    amp *= 0.48;
}

float radialSpoke = pow(abs(cos(ang * 4.0 + n1 * 0.7)), 6.0) * smoothstep(0.15, 0.90, r);
float waveFront = exp(-pow((r - RevealRadius) / 0.085, 2.0)) * smoothstep(0.02, 0.14, RevealRadius);
float revealed  = 1.0 - smoothstep(RevealRadius - 0.10, RevealRadius + 0.06, r);
float outerFade = 1.0 - smoothstep(0.84, 0.995, r);

float veinMask = smoothstep(0.60, 0.90, cracks);
float pulse = 0.86 + 0.14 * sin(Time * 4.2 - r * 7.0);

float3 darkCrystal = float3(0.008, 0.024, 0.085);
float3 royalVein   = float3(0.055, 0.340, 1.850);
float3 cyanEdge    = float3(0.280, 1.050, 2.850);

float3 col = darkCrystal * (0.75 + 0.45 * n1);
col += royalVein * (veinMask * 0.95 + radialSpoke * 0.55) * pulse * (0.75 + 0.65 * EmissiveBoost);
col += cyanEdge * (waveFront * 1.45 + veinMask * waveFront * 1.2) * (0.8 + 0.5 * EmissiveBoost);

float alpha = saturate((0.52 + 0.42 * veinMask + 0.45 * waveFront) * revealed * outerFade * Fade);
return float4(col, saturate(alpha));
"""
    cust = node(
        mat, u.MaterialExpressionCustom, -220, 0,
        description="Royal-sapphire fractured Magic Crystal Domain ground sheet",
        code=hlsl,
        inputs=custom_inputs(["UV", "Time", "RevealRadius", "EmissiveBoost", "Fade"]),
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    wire(uv, cust, "UV")
    wire(time, cust, "Time")
    wire(reveal, cust, "RevealRadius")
    wire(boost, cust, "EmissiveBoost")
    wire(fade, cust, "Fade")

    rgb = node(mat, u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    alp = node(mat, u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    wire(cust, rgb, str(LIB.get_material_expression_input_names(rgb)[0]))
    wire(cust, alp, str(LIB.get_material_expression_input_names(alp)[0]))

    df = node(mat, u.MaterialExpressionDepthFade, 240, 80, fade_distance_default=10.0)
    wire(alp, df, str(LIB.get_material_expression_input_names(df)[0]))

    wire_eye_adapted_emissive(mat, rgb, 260, -80)
    LIB.connect_material_property(df, "", u.MaterialProperty.MP_OPACITY)
    finalize_mat(mat, "M_MagicCrystalConstruct_CrystalDomainFloor")


# ---------------------------------------------------------------------------
# 4. Re-import fixed A_Construct_Pulse.fbx
# ---------------------------------------------------------------------------
def reimport_pulse_anim():
    if not SRC_ANIM_FBX.exists():
        raise RuntimeError(f"Missing {SRC_ANIM_FBX}")
    skel = u.load_asset(SKEL_PATH)
    if not skel:
        raise RuntimeError(f"Missing skeleton {SKEL_PATH}")

    opts = u.FbxImportUI()
    opts.set_editor_property("import_mesh", False)
    opts.set_editor_property("import_textures", False)
    opts.set_editor_property("import_materials", False)
    opts.set_editor_property("import_animations", True)
    opts.set_editor_property("mesh_type_to_import", u.FBXImportType.FBXIT_ANIMATION)
    opts.set_editor_property("skeleton", skel)
    opts.set_editor_property("automated_import_should_detect_type", False)

    anim_data = opts.get_editor_property("anim_sequence_import_data")
    anim_data.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    anim_data.set_editor_property("use_default_sample_rate", False)
    anim_data.set_editor_property("custom_sample_rate", 60)
    anim_data.set_editor_property("import_bone_tracks", True)
    anim_data.set_editor_property("remove_redundant_keys", False)
    anim_data.set_editor_property("convert_scene", True)
    anim_data.set_editor_property("convert_scene_unit", False)

    task = u.AssetImportTask()
    task.set_editor_property("filename", str(SRC_ANIM_FBX))
    task.set_editor_property("destination_path", ANIM_DEST)
    task.set_editor_property("destination_name", "A_Construct_Pulse")
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("automated", True)
    task.set_editor_property("save", True)
    task.set_editor_property("options", opts)

    TOOLS.import_asset_tasks([task])
    seq = u.load_asset(f"{ANIM_DEST}/A_Construct_Pulse")
    if not isinstance(seq, u.AnimSequence):
        raise RuntimeError("Failed re-importing A_Construct_Pulse")
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError("Failed saving A_Construct_Pulse")
    u.log(f"V4_PULSE_ANIM_SAVED: {seq.get_path_name()} len={seq.get_play_length():.3f}s")


# ---------------------------------------------------------------------------
# 5. Verify M_BlueCrystalKnight_Crystal ISM usage flag
# ---------------------------------------------------------------------------
def verify_crystal_mat_ism():
    cmat = u.load_asset(CRYSTAL_MAT)
    if not isinstance(cmat, u.Material):
        raise RuntimeError(f"Missing {CRYSTAL_MAT}")
    ism = bool(cmat.get_editor_property("used_with_instanced_static_meshes"))
    if not ism:
        LIB.set_base_material_usage(cmat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)
        LIB.recompile_material(cmat)
        EAL.save_loaded_asset(cmat, False)
        u.log(f"V4_CRYSTAL_MAT_ISM_ENABLED: {CRYSTAL_MAT}")
    else:
        u.log(f"V4_CRYSTAL_MAT_ISM_OK: {CRYSTAL_MAT} (already True)")


def main():
    fix_foreman_black_smoke()
    fix_foreman_summon_fissure()
    build_blue_scorch_material()
    build_crystal_domain_floor_material()
    reimport_pulse_anim()
    verify_crystal_mat_ism()
    u.log("CONSTRUCT_V4_UE5_ALL_DONE")


if __name__ == "__main__":
    main()
