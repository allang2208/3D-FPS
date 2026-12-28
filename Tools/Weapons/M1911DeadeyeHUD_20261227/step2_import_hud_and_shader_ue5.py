"""Step 2 (M1911DeadeyeHUD_20261227 — UE 5.8 Headless D3D12 SM6):
1. Import the 4 zero-fringe 3D Baroque HUD textures into /Game/Weapons/M1911/DeadeyeBounty_20261227/HUD/:
   - T_N9DE_HUD_Frame       (2048x768, sRGB, TC_EditorIcon, TEXTUREGROUP_UI, NeverStream, NoMipmaps, TA_Clamp)
   - T_N9DE_HUD_LitOverlay  (2048x768, sRGB, TC_EditorIcon, TEXTUREGROUP_UI, NeverStream, NoMipmaps, TA_Clamp)
   - T_N9DE_HUD_FrameMask   (2048x768, Linear, TC_Masks, TEXTUREGROUP_UI, NeverStream, NoMipmaps, TA_Clamp)
   - T_N9DE_HUD_HaloRing    (512x512, sRGB, TC_EditorIcon, TEXTUREGROUP_UI, NeverStream, NoMipmaps, TA_Clamp)
2. Author single-drawcall MD_UI GPU shader /Game/Weapons/M1911/DeadeyeBounty_20261227/HUD/M_N9DE_DeadeyeHUD
   - 100% HWRT/SM6 compliant: 4 native MaterialExpressionTextureSample nodes (ZERO Texture2DSample in HLSL!)
   - VertexColor tint & alpha multiplication so Slate Dormant (0.62) & ADS (0.86) opacity works cleanly on GPU.
   - 7 Scalar Params: LitCount, ArmedAlpha, LastLitIdx, IgnitionT, FinaleT, FinaleWeakpoint, AnimTime.
3. Render 8 LIVE UE 5.8 D3D12 SM6 hardware-blended RT captures (4 states x Dark & Daylight backdrops) via
   RenderingLibrary.draw_material_to_render_target + export_render_target for WYSIWYG QA verification.
"""
import json
from pathlib import Path
import unreal as u

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeHUD_20261227")
TEX_SRC = PROD / "Textures_HUD"
QA_TMP = PROD / "UE58_QA_Passes"
QA_TMP.mkdir(parents=True, exist_ok=True)

DEST_DIR = "/Game/Weapons/M1911/DeadeyeBounty_20261227/HUD"
META = json.loads((PROD / "hud_layout_meta.json").read_text(encoding="utf-8"))

ASSET_TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary


def import_ui_texture(filename: str, asset_name: str, is_mask: bool = False):
    src = str(TEX_SRC / filename)
    task = u.AssetImportTask()
    task.filename = src
    task.destination_path = DEST_DIR
    task.destination_name = asset_name
    task.replace_existing = True
    task.automated = True
    task.save = True
    ASSET_TOOLS.import_asset_tasks([task])

    pkg = f"{DEST_DIR}/{asset_name}"
    tex = u.load_asset(pkg)
    assert tex is not None, f"Failed to import {pkg}"

    tex.set_editor_property("srgb", not is_mask)
    tex.set_editor_property(
        "compression_settings",
        u.TextureCompressionSettings.TC_MASKS if is_mask else u.TextureCompressionSettings.TC_EDITOR_ICON,
    )
    tex.set_editor_property("lod_group", u.TextureGroup.TEXTUREGROUP_UI)
    tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property("never_stream", True)
    tex.set_editor_property("address_x", u.TextureAddress.TA_CLAMP)
    tex.set_editor_property("address_y", u.TextureAddress.TA_CLAMP)
    EAL.save_asset(pkg, only_if_is_dirty=False)
    u.log(f"[DeadeyeHUD] Imported UI texture: {pkg} (mask={is_mask})")
    return tex


t_frame = import_ui_texture("T_N9DE_HUD_Frame.png",      "T_N9DE_HUD_Frame",      is_mask=False)
t_lit   = import_ui_texture("T_N9DE_HUD_LitOverlay.png", "T_N9DE_HUD_LitOverlay", is_mask=False)
t_mask  = import_ui_texture("T_N9DE_HUD_FrameMask.png",  "T_N9DE_HUD_FrameMask",  is_mask=True)
t_halo  = import_ui_texture("T_N9DE_HUD_HaloRing.png",   "T_N9DE_HUD_HaloRing",   is_mask=False)

# ===========================================================================
# AUTHOR M_N9DE_DeadeyeHUD (MD_UI, BLEND_Translucent, 4 native TextureSamples)
# ===========================================================================
mat_pkg = f"{DEST_DIR}/M_N9DE_DeadeyeHUD"
if EAL.does_asset_exist(mat_pkg):
    EAL.delete_asset(mat_pkg)

mat = ASSET_TOOLS.create_asset("M_N9DE_DeadeyeHUD", DEST_DIR, u.Material, u.MaterialFactoryNew())
assert mat is not None, "Failed to create M_N9DE_DeadeyeHUD"

mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
MEL.delete_all_material_expressions(mat)


def make_expr(cls, x, y):
    return MEL.create_material_expression(mat, cls, x, y)


def make_scalar(name, default_val, x, y):
    p = make_expr(u.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(default_val))
    return p


def make_tex_sample(tex, is_mask, x, y):
    s = make_expr(u.MaterialExpressionTextureSample, x, y)
    s.set_editor_property("texture", tex)
    s.set_editor_property(
        "sampler_type",
        u.MaterialSamplerType.SAMPLERTYPE_MASKS if is_mask else u.MaterialSamplerType.SAMPLERTYPE_COLOR,
    )
    return s


def make_custom(desc, output_type, code, input_names, x, y):
    c = make_expr(u.MaterialExpressionCustom, x, y)
    c.set_editor_property("description", desc)
    c.set_editor_property("output_type", output_type)
    c.set_editor_property("code", code)
    ins = []
    for nm in input_names:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", nm)
        ins.append(ci)
    c.set_editor_property("inputs", ins)
    return c


def wire(src, sp, dst, dp):
    ok = MEL.connect_material_expressions(src, sp, dst, dp)
    assert ok, f"Failed wire: {src.get_name()}.{sp} -> {dst.get_name()}.{dp}"


uv_node = make_expr(u.MaterialExpressionTextureCoordinate, -1100, -100)
vc_node = make_expr(u.MaterialExpressionVertexColor, -400, 480)

p_lit     = make_scalar("LitCount",        0.0, -900,  80)
p_armed   = make_scalar("ArmedAlpha",      0.0, -900, 160)
p_last    = make_scalar("LastLitIdx",     -1.0, -900, 240)
p_igt     = make_scalar("IgnitionT",       1.0, -900, 320)
p_fint    = make_scalar("FinaleT",         1.0, -900, 400)
p_finwp   = make_scalar("FinaleWeakpoint", 0.0, -900, 480)
p_time    = make_scalar("AnimTime",        0.0, -900, 560)

# Exact mathematical coordinates from hud_layout_meta.json
u7 = META["round_u"][6]
v7 = META["round_v"]
halo_uv_code = f"""
float2 dPx = float2((UV.x - {u7:.7f}) * 2048.0, (UV.y - {v7:.7f}) * 768.0);
float ang = AnimTime * 0.72;
float ca = cos(ang);
float sa = sin(ang);
float2 rPx = float2(dPx.x * ca - dPx.y * sa, dPx.x * sa + dPx.y * ca);
return rPx / 304.0 + 0.5;
"""
c_halo_uv = make_custom("RotateHaloUV", u.CustomMaterialOutputType.CMOT_FLOAT2, halo_uv_code, ["UV", "AnimTime"], -820, -280)
wire(uv_node, "", c_halo_uv, "UV")
wire(p_time,  "", c_halo_uv, "AnimTime")

# 4 Native TextureSample nodes (100% HWRT / SM6 compliant)
s_frame = make_tex_sample(t_frame, False, -560, -480)
s_lit   = make_tex_sample(t_lit,   False, -560, -260)
s_mask  = make_tex_sample(t_mask,  True,  -560,  -40)
s_halo  = make_tex_sample(t_halo,  False, -560,  180)
wire(uv_node,   "", s_frame, "UVs")
wire(uv_node,   "", s_lit,   "UVs")
wire(uv_node,   "", s_mask,  "UVs")
wire(c_halo_uv, "", s_halo,  "UVs")

# Main Pure-Math Baroque Deadeye HUD Evaluator (returns float4(FinalRGB, FinalAlpha))
main_hlsl = f"""
float2 p = float2(UV.x * 2048.0, UV.y * 768.0);
float roundY = {META["round_y"]:.4f};
float pipY   = {META["pip_y"]:.4f};
float roundR = {META["round_r"]:.4f};
float pipR   = {META["pip_r_gem"]:.4f};
float stepX  = {META["round_step"]:.4f};

float finActive = step(FinaleT, 0.995);
float finBurst  = finActive * pow(saturate(1.0 - FinaleT), 1.65);
float finFlash  = finActive * pow(saturate(1.0 - FinaleT * 1.45), 2.2);
float effLit    = lerp(LitCount, 7.0, finActive);
float pulseFast = 0.5 + 0.5 * sin(AnimTime * 7.8);
float pulseSlow = 0.5 + 0.5 * sin(AnimTime * 3.1);

float slotBlend = 0.0;
float3 addGlow  = float3(0.0, 0.0, 0.0);
float  addAlpha = 0.0;

// Evaluate all 7 .45 ACP cartridge bases + 7 upper faceted amber crown gems
[unroll]
for (int i = 0; i < 7; ++i)
{{
    float rx = 1024.0 + (float(i) - 3.0) * stepX;
    float2 drV = p - float2(rx, roundY);
    float  dr  = length(drV);
    float2 dpV = p - float2(rx, pipY);
    float  dp  = length(dpV);

    float mRound = smoothstep(roundR + 7.0, roundR + 1.0, dr);
    float mPip   = smoothstep(pipR + 9.0, pipR + 2.0, dp);
    float mSlot  = max(mRound, mPip);

    float isLit = smoothstep(float(i) - 0.05, float(i) + 0.15, effLit - 0.5);
    slotBlend = max(slotBlend, mSlot * isLit);

    // Subtle warm amber jewel halo on lit crown gems + molten gold breath on lit cartridges
    if (isLit > 0.01)
    {{
        float gemHalo = exp(-(dp * dp) / 760.0) * (0.42 + 0.10 * pulseSlow + 0.55 * finBurst);
        float bulHalo = exp(-(dr * dr) / 8600.0) * (0.09 + 0.44 * finBurst);
        addGlow  += float3(1.00, 0.64, 0.11) * (gemHalo + bulHalo) * isLit;
        addAlpha  = max(addAlpha, (gemHalo * 0.55 + bulHalo * 0.40) * isLit);
    }}

    // Newly ignited cartridge: 45-deg molten-gold sheen sweep + 4-point diamond primer glint + expanding ring!
    float isJust = step(abs(float(i) - LastLitIdx), 0.25) * step(IgnitionT, 0.995);
    if (isJust > 0.5)
    {{
        float igPop = pow(saturate(1.0 - IgnitionT), 1.85);
        float diag  = (drV.x * 0.7071 - drV.y * 0.7071) / (roundR * 1.15);
        float sweepCenter = -1.35 + 2.70 * IgnitionT;
        float sweep = exp(-pow(diag - sweepCenter, 2.0) * 14.0) * mRound * saturate(1.0 - IgnitionT * 0.65);

        // Crisp 4-point jeweler starburst at primer center
        float ax = abs(drV.x) / 62.0;
        float ay = abs(drV.y) / 62.0;
        float star4 = (exp(-ax * 2.4) * exp(-ay * 18.0) + exp(-ay * 2.4) * exp(-ax * 18.0)) * igPop;
        float coreGlint = exp(-(dr * dr) / 520.0) * igPop;

        // Expanding golden shock hairline ring
        float ringR = 24.0 + 78.0 * IgnitionT;
        float ring  = exp(-pow((dr - ringR) / 6.0, 2.0)) * igPop * 0.85;

        float3 igCol = float3(1.00, 0.88, 0.44) * (sweep * 0.95 + coreGlint * 1.15 + ring * 0.80)
                     + float3(1.00, 0.96, 0.78) * (star4 * 1.25);
        addGlow  += igCol;
        addAlpha  = max(addAlpha, saturate(ring * 0.55 + star4 * 0.65 + coreGlint * 0.45));
    }}

    // 6/7 Armed: Round #7 raised 3D sheriff-star primer gently pre-warms like a chambered ember!
    if (i == 6 && ArmedAlpha > 0.01 && finActive < 0.5)
    {{
        float preWarm = ArmedAlpha * (0.28 + 0.36 * pulseFast);
        float starCore = exp(-(dr * dr) / 1400.0) * preWarm;
        float rimGlow  = exp(-pow((dr - roundR * 1.02) / 11.0, 2.0)) * ArmedAlpha * (0.28 + 0.24 * pulseFast);
        slotBlend = max(slotBlend, mRound * ArmedAlpha * (0.18 + 0.22 * pulseFast));
        addGlow  += float3(1.00, 0.70, 0.16) * (starCore * 0.72 + rimGlow * 0.62);
        addAlpha  = max(addAlpha, rimGlow * 0.45);
    }}
}}

// Base layered composite: Unlit Baroque Frame -> Lit 24K Molten Bullets & Glowing Crown Gems
float3 col = lerp(FrameRGB, LitRGB, slotBlend);
float  alp = max(FrameA, LitA * slotBlend);

// Bottom 3D Sheriff Star & Top Fleur-de-lis Crown light up smoothly when Armed or Finale!
float accentBlend = saturate(ArmedAlpha * (0.45 + 0.30 * pulseFast) + finBurst * 1.15);
col = lerp(col, LitRGB, FrameMaskRGB.g * accentBlend * 0.78);

// Traveling 45-degree 18K gold specular sheen across Baroque acanthus scrollwork (FrameMaskRGB.r)
float activeFrame = saturate(step(0.5, LitCount) * 0.65 + ArmedAlpha + finActive);
float sweepPhase  = frac(AnimTime * 0.31);
float scrollDiag  = UV.x * 1.25 - UV.y * 0.35;
float sheenPos    = -0.35 + 1.95 * sweepPhase;
float goldSheen   = exp(-pow((scrollDiag - sheenPos) * 6.8, 2.0)) * FrameMaskRGB.r * FrameMaskA * activeFrame;
addGlow += float3(1.00, 0.84, 0.40) * goldSheen * (0.42 + 0.40 * ArmedAlpha);
addGlow += float3(1.00, 0.74, 0.22) * FrameMaskRGB.r * (ArmedAlpha * (0.07 + 0.07 * pulseFast) + finBurst * 0.32);
addGlow += float3(1.00, 0.82, 0.34) * FrameMaskRGB.g * (ArmedAlpha * (0.16 + 0.16 * pulseFast) + finBurst * 0.46);

// 6/7 Armed Rotating Baroque Filigree Halo Ring around Round #7 (clamped strictly inside 304x304 box!)
float inHaloBox = step(0.015, HaloUV.x) * step(HaloUV.x, 0.985) * step(0.015, HaloUV.y) * step(HaloUV.y, 0.985);
float haloVis   = ArmedAlpha * (1.0 - finActive) * inHaloBox;
if (haloVis > 0.005)
{{
    float ha = HaloA * haloVis * (0.86 + 0.14 * pulseFast);
    // Warm golden diamond-prong twinkle on the rotating halo ring
    float3 hCol = HaloRGB * (1.12 + 0.24 * pulseFast) + float3(0.18, 0.12, 0.02) * HaloA;
    col = lerp(col, hCol, ha);
    alp = max(alp, ha);
}}

// 7/7 FINALE DETONATION BURST: horizontal anamorphic gold wing-flare + rising golden ember sparks!
if (finActive > 0.5)
{{
    float wpBoost = lerp(1.0, 1.38, saturate(FinaleWeakpoint));
    // Sweeping horizontal anamorphic golden flare across all 7 cartridges
    float fx = (p.x - 1024.0) / (680.0 + 520.0 * FinaleT);
    float fy = (p.y - roundY) / (15.0 + 10.0 * (1.0 - FinaleT));
    float anamorphic = exp(-fx * fx * 2.0) * exp(-fy * fy) * finBurst * wpBoost;
    float wideHaze   = exp(-fx * fx * 1.4) * exp(-pow((p.y - roundY) / 72.0, 2.0)) * finBurst * 0.32 * wpBoost;

    // Extra crisp white-gold diamond cross starburst at center when Weakpoint x2 triggers!
    float cx_ = abs(p.x - 1024.0) / 360.0;
    float cy_ = abs(p.y - roundY) / 210.0;
    float wpCross = (exp(-cx_ * 3.0) * exp(-cy_ * 14.0) + exp(-cy_ * 3.0) * exp(-cx_ * 22.0)) * finFlash * saturate(FinaleWeakpoint);

    addGlow  += float3(1.00, 0.86, 0.42) * (anamorphic * 0.92 + wideHaze)
              + float3(1.00, 0.96, 0.78) * (wpCross * 1.15);
    addAlpha  = max(addAlpha, saturate(anamorphic * 0.75 + wideHaze * 0.55 + wpCross * 0.75));

    // 10 deterministic rising sparkling golden ember motes drifting upward & fading cleanly
    [unroll]
    for (int e = 0; e < 10; ++e)
    {{
        float fe = float(e);
        float seedX = frac(sin(fe * 12.9898 + 1.3) * 43758.5453);
        float seedS = frac(sin(fe * 78.2330 + 4.7) * 23421.6312);
        float ex = 440.0 + seedX * 1168.0 + sin(FinaleT * 6.5 + fe * 2.1) * 18.0;
        float ey = roundY + 35.0 * (seedS - 0.5) - FinaleT * (120.0 + 150.0 * seedS);
        float ed = length(p - float2(ex, ey));
        float sparkle = (0.55 + 0.45 * sin(AnimTime * 22.0 + fe * 3.7)) * finBurst;
        float mote = exp(-(ed * ed) / (26.0 + 18.0 * seedS)) * sparkle * wpBoost;
        addGlow  += float3(1.00, 0.88, 0.46) * mote * 1.25;
        addAlpha  = max(addAlpha, mote * 0.75);
    }}
}}

float3 finalRGB = col + addGlow;
float  finalA   = saturate(max(alp, addAlpha));
return float4(finalRGB, finalA);
"""

c_main = make_custom(
    "EvalDeadeyeHUD",
    u.CustomMaterialOutputType.CMOT_FLOAT4,
    main_hlsl,
    [
        "UV", "FrameRGB", "FrameA", "LitRGB", "LitA", "FrameMaskRGB", "FrameMaskA",
        "HaloRGB", "HaloA", "HaloUV",
        "LitCount", "ArmedAlpha", "LastLitIdx", "IgnitionT", "FinaleT", "FinaleWeakpoint", "AnimTime",
    ],
    -140, -140,
)
wire(uv_node,   "",  c_main, "UV")
wire(s_frame,   "",  c_main, "FrameRGB")
wire(s_frame,   "A", c_main, "FrameA")
wire(s_lit,     "",  c_main, "LitRGB")
wire(s_lit,     "A", c_main, "LitA")
wire(s_mask,    "",  c_main, "FrameMaskRGB")
wire(s_mask,    "A", c_main, "FrameMaskA")
wire(s_halo,    "",  c_main, "HaloRGB")
wire(s_halo,    "A", c_main, "HaloA")
wire(c_halo_uv, "",  c_main, "HaloUV")
wire(p_lit,     "",  c_main, "LitCount")
wire(p_armed,   "",  c_main, "ArmedAlpha")
wire(p_last,    "",  c_main, "LastLitIdx")
wire(p_igt,     "",  c_main, "IgnitionT")
wire(p_fint,    "",  c_main, "FinaleT")
wire(p_finwp,   "",  c_main, "FinaleWeakpoint")
wire(p_time,    "",  c_main, "AnimTime")

# Split float4 -> RGB & A, and multiply by Slate VertexColor (tint + dormant/ADS opacity!)
mask_rgb = make_expr(u.MaterialExpressionComponentMask, 140, -160)
mask_rgb.set_editor_property("r", True); mask_rgb.set_editor_property("g", True)
mask_rgb.set_editor_property("b", True); mask_rgb.set_editor_property("a", False)

mask_a = make_expr(u.MaterialExpressionComponentMask, 140, 20)
mask_a.set_editor_property("r", False); mask_a.set_editor_property("g", False)
mask_a.set_editor_property("b", False); mask_a.set_editor_property("a", True)

wire(c_main, "", mask_rgb, "")
wire(c_main, "", mask_a,   "")

mul_rgb = make_expr(u.MaterialExpressionMultiply, 320, -140)
mul_a   = make_expr(u.MaterialExpressionMultiply, 320,   40)
wire(mask_rgb, "",  mul_rgb, "A")
wire(vc_node,  "",  mul_rgb, "B")
wire(mask_a,   "",  mul_a,   "A")
wire(vc_node,  "A", mul_a,   "B")

MEL.connect_material_property(mul_rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
MEL.connect_material_property(mul_a,   "", u.MaterialProperty.MP_OPACITY)

MEL.layout_material_expressions(mat)
MEL.recompile_material(mat)
EAL.save_asset(mat_pkg, only_if_is_dirty=False)
u.log(f"[DeadeyeHUD] Compiled & saved MD_UI shader: {mat_pkg}")

# ===========================================================================
# LIVE UE 5.8 D3D12 SM6 HARDWARE-BLENDED 4-STATE SHADER QA CAPTURES
# ===========================================================================
world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
rt = u.RenderingLibrary.create_render_target2d(world, 1024, 384, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)

# Also build a temporary alpha-scaled MID wrapper test for Dormant (62%) vs Full (100%)
qa_states = [
    ("01_dormant",  {"LitCount": 0.0, "ArmedAlpha": 0.0, "LastLitIdx": -1.0, "IgnitionT": 1.0,  "FinaleT": 1.0,  "FinaleWeakpoint": 0.0, "AnimTime": 0.4}),
    ("02_stack3",   {"LitCount": 3.0, "ArmedAlpha": 0.0, "LastLitIdx":  2.0, "IgnitionT": 0.22, "FinaleT": 1.0,  "FinaleWeakpoint": 0.0, "AnimTime": 1.2}),
    ("03_armed6",   {"LitCount": 6.0, "ArmedAlpha": 1.0, "LastLitIdx": -1.0, "IgnitionT": 1.0,  "FinaleT": 1.0,  "FinaleWeakpoint": 0.0, "AnimTime": 2.4}),
    ("04_finale7",  {"LitCount": 7.0, "ArmedAlpha": 1.0, "LastLitIdx":  6.0, "IgnitionT": 1.0,  "FinaleT": 0.18, "FinaleWeakpoint": 1.0, "AnimTime": 3.1}),
]
bg_modes = [
    ("dark",     u.LinearColor(0.010, 0.014, 0.024, 1.0)),
    ("daylight", u.LinearColor(0.380, 0.450, 0.540, 1.0)),
]

mid = u.MaterialInstanceDynamic.create(mat, world)
for st_name, params in qa_states:
    for k, v in params.items():
        mid.set_scalar_parameter_value(k, float(v))
    for bg_name, bg_col in bg_modes:
        u.RenderingLibrary.clear_render_target2d(world, rt, bg_col)
        u.RenderingLibrary.draw_material_to_render_target(world, rt, mid)
        out_name = f"qa_{st_name}_{bg_name}.png"
        u.RenderingLibrary.export_render_target(world, rt, str(QA_TMP), out_name)
        u.log(f"[DeadeyeHUD] Exported LIVE D3D12 RT pass: {out_name}")

u.log("STEP2_UE58_DEADEYE_HUD_SHADER_COMPLETE")
u.SystemLibrary.quit_editor()
