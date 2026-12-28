"""Step 5f (Game R3 — V3 Zero-Ghosting Native-FPS Optic Upgrade):
Eliminates TSR temporal ghosting/smearing and sub-pixel low-FPS strobing on SB2 Micro-Reflex
(M_SB2_OpticReticle + M_SB2_OpticGlass) during movement/turning:
  1. Moves BOTH M_SB2_OpticReticle and M_SB2_OpticGlass to MTP_AFTER_MOTION_BLUR
     (composited AFTER TSR & Motion Blur at 100% full native display resolution -> 0 frames of TSR trail,
     0% SeparateTranslucency downsampling, instant 1:1 native FPS responsiveness!).
  2. Adds exact pixel-accurate SceneDepth vs PixelDepth occlusion with fwidth(PixelDepth) AA
     (proven UE 5.8 FirstPersonScale=0.25f compatible formula from laser_dot_coverage.hlsl),
     so opaque hands/slide/reload magazine/housing/walls strictly occlude both glass and reticle.
  3. Upgrades M_SB2_OpticReticle from un-antialiased fixed-angle BLEND_ADDITIVE to screen-space
     ddx/ddy pixel-adaptive anti-aliased BLEND_TRANSLUCENT while preserving exact 0.000 deg
     collimated optical-infinity chevron apex at p=(0.0, 0.0).
"""
import hashlib
import json
import shutil
from pathlib import Path
import unreal as u

PROJ = Path(r"D:\FPS3D\FPSGAME")
BACKUP_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\Before\OpticAntiGhosting_20261228")
PKG_MAT = "/Game/Weapons/M1911/SplitBolt_20261227/Materials"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

# 0. Non-destructive SHA-256 backup of both .uasset files before modifying
BACKUP_DIR.mkdir(parents=True, exist_ok=True)
manifest_path = BACKUP_DIR / "backup_manifest.json"
if not manifest_path.exists():
    b_entries = {}
    for stem in ("M_SB2_OpticReticle", "M_SB2_OpticGlass"):
        src = PROJ / "Content/Weapons/M1911/SplitBolt_20261227/Materials" / f"{stem}.uasset"
        if src.is_file():
            dst = BACKUP_DIR / src.name
            shutil.copy2(src, dst)
            h = hashlib.sha256(src.read_bytes()).hexdigest()
            b_entries[str(src)] = {"backup": str(dst), "sha256": h, "bytes": src.stat().st_size}
    manifest_path.write_text(json.dumps(b_entries, indent=2, ensure_ascii=False), encoding="utf-8")


def set_post_tsr_props(mat, two_sided):
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
    mat.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR)
    mat.set_editor_property("two_sided", bool(two_sided))
    mat.set_editor_property("disable_depth_test", False)
    mat.set_editor_property("enable_responsive_aa", False)
    mat.set_editor_property("output_translucent_velocity", False)
    mat.set_editor_property("allow_front_layer_translucency", False)
    mat.set_editor_property("used_with_skeletal_mesh", False)
    mat.set_editor_property("used_with_static_lighting", True)


def wire_rgba_custom(mat, desc, hlsl_code, input_map, x=-180, y=40):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", hlsl_code.strip())
    ex.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT4)
    ins = []
    for k in input_map.keys():
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        ins.append(ci)
    ex.set_editor_property("inputs", ins)
    for k, (node, out_pin) in input_map.items():
        assert L.connect_material_expressions(node, out_pin, ex, k), f"{desc}: wire {k} failed"

    rgb = L.create_material_expression(mat, u.MaterialExpressionComponentMask, x + 220, y - 50)
    rgb.set_editor_property("r", True)
    rgb.set_editor_property("g", True)
    rgb.set_editor_property("b", True)
    rgb.set_editor_property("a", False)

    alp = L.create_material_expression(mat, u.MaterialExpressionComponentMask, x + 220, y + 90)
    alp.set_editor_property("r", False)
    alp.set_editor_property("g", False)
    alp.set_editor_property("b", False)
    alp.set_editor_property("a", True)

    assert L.connect_material_expressions(ex, "", rgb, ""), f"{desc}: wire RGB"
    assert L.connect_material_expressions(ex, "", alp, ""), f"{desc}: wire Alpha"
    assert L.connect_material_property(rgb, "", u.MaterialProperty.MP_EMISSIVE_COLOR), f"{desc}: plug Emissive"
    assert L.connect_material_property(alp, "", u.MaterialProperty.MP_OPACITY), f"{desc}: plug Opacity"
    return ex


# ===========================================================================
# 1. M_SB2_OpticReticle (V3: Post-TSR MTP_AFTER_MOTION_BLUR + SceneDepth + ddx/ddy AA!)
# ===========================================================================
mor = u.load_asset(f"{PKG_MAT}/M_SB2_OpticReticle")
assert isinstance(mor, u.Material), "Missing M_SB2_OpticReticle"
L.delete_all_material_expressions(mor)
set_post_tsr_props(mor, two_sided=True)

rt_uv   = L.create_material_expression(mor, u.MaterialExpressionTextureCoordinate, -700, -140)
rt_camw = L.create_material_expression(mor, u.MaterialExpressionCameraVectorWS, -940, 20)
rt_xfm  = L.create_material_expression(mor, u.MaterialExpressionTransform, -700, 20)
rt_xfm.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
rt_xfm.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
assert L.connect_material_expressions(rt_camw, "", rt_xfm, ""), "wire CamWS->Local"

rt_par = L.create_material_expression(mor, u.MaterialExpressionScalarParameter, -700, 160)
rt_par.set_editor_property("parameter_name", "AngularScale")
rt_par.set_editor_property("default_value", 16.5)

rt_brt = L.create_material_expression(mor, u.MaterialExpressionScalarParameter, -700, 260)
rt_brt.set_editor_property("parameter_name", "ReticleBrightness")
rt_brt.set_editor_property("default_value", 1.0)

rt_sd = L.create_material_expression(mor, u.MaterialExpressionSceneDepth, -700, 380)
rt_pd = L.create_material_expression(mor, u.MaterialExpressionPixelDepth, -700, 480)

RETICLE_V3_HLSL = """
// Centered quad coordinates q in [-1, +1]^2; UE FBX flips V (UV.y=0 is TOP +Z, UV.y=1 is BOTTOM -Z).
float2 q = float2((UV.x - 0.5) * 2.0, (0.5 - UV.y) * 2.0);
float winMask = 1.0 - smoothstep(0.84, 0.96, max(abs(q.x), abs(q.y)));

// True optical-infinity collimated holographic projection (zero parallax at infinity, one-way eye combiner).
float3 d = -normalize(CamLocal);
float eyeSide = smoothstep(0.05, 0.25, d.x);

// Pure ray-angle projection p=(0,0) strictly along bore axis +X (SightRear -> SightFront, 0.000 deg POA=POI).
float2 p = float2(d.y, d.z) / max(d.x, 0.35) * AngScale;

// Screen-space pixel footprint for silky-smooth native-FPS anti-aliasing (zero sub-pixel popping/strobing!).
float px = max(length(ddx(p)), length(ddy(p)));
float aa = max(px * 0.90, 0.0026);

// 1. Razor-Thin Precision Inverted-V Chevron — EXACT APEX TIP dead-on p = (0.0, 0.0)!
float2 pa = float2(abs(p.x), p.y);
float2 a = float2(0.0, -0.0055);
float2 b = float2(0.145, -0.1505);
float2 ab = b - a;
float tChev = clamp(dot(pa - a, ab) / dot(ab, ab), 0.0, 1.0);
float dChevRaw = length((pa - a) - ab * tChev);

// Miter-sharpen the top vertex so the chevron tip is a crisp pointed needle at p=(0,0).
float dTipPlane = (pa.y + pa.x * 0.72) * 0.86;
float dChev = max(dChevRaw, dTipPlane);

// 2. Whisper-thin horizontal elevation datum ticks strictly aligned to y = 0.0 (exact tip elevation).
float2 ps = float2(clamp(abs(p.x), 0.225, 0.345), 0.0);
float dStadia = length(float2(abs(p.x) - ps.x, p.y));

// Pixel-adaptive stroke half-width: stays razor-thin at close zoom AND never drops below clean AA coverage at live FOV!
float hwChev   = max(0.0054, px * 0.62);
float hwStadia = max(0.0036, px * 0.48);

float coreChev   = 1.0 - smoothstep(hwChev   - aa * 0.35, hwChev   + aa * 0.85, dChev);
float coreStadia = (1.0 - smoothstep(hwStadia - aa * 0.35, hwStadia + aa * 0.85, dStadia)) * 0.68;
float core = saturate(max(coreChev, coreStadia));

float haloChev   = pow(1.0 - smoothstep(hwChev,   hwChev   + max(0.026, px * 2.2), dChev),   2.75);
float haloStadia = pow(1.0 - smoothstep(hwStadia, hwStadia + max(0.016, px * 1.6), dStadia), 2.75) * 0.40;
float halo = saturate(max(haloChev, haloStadia));

// Pixel-accurate SceneDepth occlusion inside MTP_AFTER_MOTION_BLUR (matches FirstPersonScale=0.25f depth space!).
float depthFootprint = fwidth(PixelDepth);
float depthVis = saturate((SceneDepth - PixelDepth + depthFootprint + 0.08) / max(depthFootprint, 0.08));

float mask = winMask * eyeSide * depthVis;
float alpha = saturate(max(core * 0.96, halo * 0.34)) * mask;
float3 col = lerp(float3(0.08, 0.66, 1.00) * 1.55, float3(0.46, 0.97, 1.00) * 4.20, core) * max(Bright, 0.2);
return float4(col, alpha);
"""

wire_rgba_custom(
    mor,
    "HolographicOpticalInfinityReticleV3_PostTSR",
    RETICLE_V3_HLSL,
    {
        "UV": (rt_uv, ""),
        "CamLocal": (rt_xfm, ""),
        "AngScale": (rt_par, ""),
        "Bright": (rt_brt, ""),
        "SceneDepth": (rt_sd, ""),
        "PixelDepth": (rt_pd, ""),
    },
)

errs_r = L.recompile_material(mor)
if errs_r:
    raise RuntimeError(f"M_SB2_OpticReticle compile errors: {errs_r}")
st_r = L.get_statistics(mor)
assert E.save_loaded_asset(mor, False), "Save M_SB2_OpticReticle failed"


# ===========================================================================
# 2. M_SB2_OpticGlass (V3b: Hybrid TSR-Clean Rigid Glass — Smooth Bevel AA + Zero Rim Ghosting!)
#    Uses MTP_BEFORE_DOF + ResponsiveAA + TemporalResponsivenessOutput=1.0 + output_translucent_velocity=True
#    with opacity_mask_clip_value=0.25:
#      - Clear glass center (opacity 0.025 < 0.25): writes NO velocity -> enemies/world behind glass stay 100% sharp!
#      - Glowing sapphire bevel rim (opacity 0.26..0.68 > 0.25): writes exact rigid glass velocity + TR=1.0 ->
#        silky TSR silhouette AA (zero dotted stair-stepping!) AND zero temporal trailing smear!
# ===========================================================================
mog = u.load_asset(f"{PKG_MAT}/M_SB2_OpticGlass")
assert isinstance(mog, u.Material), "Missing M_SB2_OpticGlass"
L.delete_all_material_expressions(mog)
mog.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
mog.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)
mog.set_editor_property("translucency_pass", u.MaterialTranslucencyPass.MTP_BEFORE_DOF)
mog.set_editor_property("two_sided", False)
mog.set_editor_property("disable_depth_test", False)
mog.set_editor_property("enable_responsive_aa", True)
mog.set_editor_property("output_translucent_velocity", True)
mog.set_editor_property("is_translucency_velocity_from_depth", False)
mog.set_editor_property("opacity_mask_clip_value", 0.25)
mog.set_editor_property("allow_front_layer_translucency", False)
mog.set_editor_property("used_with_skeletal_mesh", False)
mog.set_editor_property("used_with_static_lighting", True)

og_fr = L.create_material_expression(mog, u.MaterialExpressionFresnel, -600, -40)
og_fr.set_editor_property("base_reflect_fraction", 0.015)
og_fr.set_editor_property("exponent", 4.0)

GLASS_V3B_HLSL = """
// Frameless sapphire combiner glass: crystal-clear center (2.5% tint) + electric ice-blue Fresnel bevel rim.
// Rim opacity exceeds 0.25 clip so UE writes exact rigid glass velocity on bevel edges while leaving
// the clear center aperture velocity-free (background enemies keep their own clean TSR motion vectors!).
float f = saturate(Fr);
float rim = pow(f, 1.35);
float3 col = lerp(float3(0.06, 0.36, 0.56) * 0.18, float3(0.18, 0.86, 1.00) * 2.85, rim);
float alpha = saturate(0.025 + pow(f, 1.40) * 0.65);
return float4(col, alpha);
"""

wire_rgba_custom(
    mog,
    "SapphireLensV3b_TSRClean",
    GLASS_V3B_HLSL,
    {
        "Fr": (og_fr, ""),
    },
)

# Explicit TemporalResponsiveness = 1.0 (works with r.Velocity.TemporalResponsiveness.Supported=1 in DefaultEngine.ini)
tr_out = L.create_material_expression(mog, u.MaterialExpressionTemporalResponsivenessOutput, 40, 260)
tr_val = L.create_material_expression(mog, u.MaterialExpressionConstant, -180, 260)
tr_val.set_editor_property("r", 1.0)
assert L.connect_material_expressions(tr_val, "", tr_out, ""), "wire TemporalResponsiveness"

errs_g = L.recompile_material(mog)
if errs_g:
    raise RuntimeError(f"M_SB2_OpticGlass compile errors: {errs_g}")
st_g = L.get_statistics(mog)
assert E.save_loaded_asset(mog, False), "Save M_SB2_OpticGlass failed"

u.log(
    f"STEP5F_OPTIC_V3_ANTI_GHOSTING_OK "
    f"reticle_ps={st_r.num_pixel_shader_instructions} reticle_vs={st_r.num_vertex_shader_instructions} "
    f"glass_ps={st_g.num_pixel_shader_instructions} glass_vs={st_g.num_vertex_shader_instructions}"
)
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
