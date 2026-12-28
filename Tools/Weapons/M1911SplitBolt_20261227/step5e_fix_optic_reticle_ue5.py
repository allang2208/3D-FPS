"""Step 5e (Game R3 — V2 Precision Calibration): Upgrade M_SB2_OpticReticle to a razor-thin,
low-bloom, sharp-apex electric ice-blue chevron whose exact upper apex tip sits at p = (0.0, 0.0)
(exact collimated optical-infinity +X bore axis SightRear -> SightFront, 0.000 deg POA=POI!).
One-way holographic combiner visible strictly from shooter eye side (d.x > 0).
"""
import unreal as u

PKG_MAT = "/Game/Weapons/M1911/SplitBolt_20261227/Materials"
E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

mor = u.load_asset(f"{PKG_MAT}/M_SB2_OpticReticle")
assert isinstance(mor, u.Material), "Missing M_SB2_OpticReticle"
L.delete_all_material_expressions(mor)

mor.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
mor.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
mor.set_editor_property("two_sided", True)
mor.set_editor_property("used_with_skeletal_mesh", False)
mor.set_editor_property("used_with_static_lighting", True)

rt_uv   = L.create_material_expression(mor, u.MaterialExpressionTextureCoordinate, -640, -100)
rt_camw = L.create_material_expression(mor, u.MaterialExpressionCameraVectorWS, -880, 100)
rt_xfm  = L.create_material_expression(mor, u.MaterialExpressionTransform, -640, 100)
rt_xfm.set_editor_property("transform_source_type", u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD)
rt_xfm.set_editor_property("transform_type", u.MaterialVectorCoordTransform.TRANSFORM_LOCAL)
assert L.connect_material_expressions(rt_camw, "", rt_xfm, ""), "wire CamWS->Local"

def sparam(name, val, x, y):
    p = L.create_material_expression(mor, u.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(val))
    return p

rt_par = sparam("AngularScale", 16.5, -640, 260)
rt_brt = sparam("ReticleBrightness", 1.0, -640, 360)

RETICLE_HLSL = """
// Centered quad coordinates q in [-1, +1]^2; UE FBX flips V (UV.y=0 is TOP +Z, UV.y=1 is BOTTOM -Z).
// Used strictly to clip the collimated hologram cleanly inside the frameless sapphire aperture!
float2 q = float2((UV.x - 0.5) * 2.0, (0.5 - UV.y) * 2.0);
float winMask = 1.0 - smoothstep(0.84, 0.96, max(abs(q.x), abs(q.y)));

// True optical-infinity collimated holographic projection:
// CamLocal points pixel->camera; d = -normalize(CamLocal) is the eye->pixel->infinity viewing ray!
// Optic local axes: +X forward (SightRear->SightFront), +Y right, +Z up (SightUp).
// Eye behind optic => d.x > 0 (visible); looking into muzzle/front => d.x < 0 (hidden one-way combiner!).
float3 d = -normalize(CamLocal);
float eyeSide = smoothstep(0.05, 0.25, d.x);

// Pure ray-angle projection p=(0,0) wherever the eye->pixel ray is parallel to bore axis +X!
// Result: 0.000 mm optical parallax at infinity + exact POA=POI at the chevron apex tip p=(0,0)!
float2 p = float2(d.y, d.z) / max(d.x, 0.35) * AngScale;

// 1. Razor-Thin Precision Inverted-V Chevron — EXACT APEX TIP calibrated to p = (0.0, 0.0)!
//    Centerline starts at (0, -0.0055) so the sharp outer tip vertex sits dead-on (0.0, 0.0)
//    with zero upward rounded-cap overshoot; legs sweep 45 deg down to (+/-0.145, -0.1505),
//    staying clean and well above Factory / Split-Bolt / Deadeye iron sights.
float2 pa = float2(abs(p.x), p.y);
float2 a = float2(0.0, -0.0055);
float2 b = float2(0.145, -0.1505);
float2 ab = b - a;
float tChev = clamp(dot(pa - a, ab) / dot(ab, ab), 0.0, 1.0);
float dChevRaw = length((pa - a) - ab * tChev);

// Miter-sharpen the top vertex so the chevron tip is a crisp pointed needle at p=(0,0) instead of a round dome!
float dTipPlane = (pa.y + pa.x * 0.72) * 0.86;
float dChev = max(dChevRaw, dTipPlane);

// 2. Whisper-thin horizontal elevation datum ticks strictly aligned to y = 0.0 (exact tip elevation!)
float2 ps = float2(clamp(abs(p.x), 0.225, 0.345), 0.0);
float dStadia = length(float2(abs(p.x) - ps.x, p.y));

// Razor-sharp core (~2.5x thinner than R3 v1) + tightly controlled optical halo (zero ACES bloom blob!)
float coreChev   = 1.0 - smoothstep(0.0048, 0.0112, dChev);
float coreStadia = (1.0 - smoothstep(0.0032, 0.0078, dStadia)) * 0.58;
float core = saturate(max(coreChev, coreStadia));

float haloChev   = pow(1.0 - smoothstep(0.0055, 0.0360, dChev), 2.85);
float haloStadia = pow(1.0 - smoothstep(0.0040, 0.0220, dStadia), 2.85) * 0.38;
float halo = saturate(max(haloChev, haloStadia));

// Calibrated luminance: crisp & legible against bright daylight sky while razor-sharp in dark interiors!
float3 colCore = float3(0.54, 0.97, 1.00) * 6.2;
float3 colHalo = float3(0.04, 0.58, 1.00) * 1.25;
return (colCore * core + colHalo * halo) * winMask * eyeSide * max(Bright, 0.2);
""".strip()

ex = L.create_material_expression(mor, u.MaterialExpressionCustom, -180, 40)
ex.set_editor_property("description", "HolographicOpticalInfinityReticleV2")
ex.set_editor_property("code", RETICLE_HLSL)
ex.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
ins = []
for k in ("UV", "CamLocal", "AngScale", "Bright"):
    ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
ex.set_editor_property("inputs", ins)
assert L.connect_material_expressions(rt_uv,  "", ex, "UV")
assert L.connect_material_expressions(rt_xfm, "", ex, "CamLocal")
assert L.connect_material_expressions(rt_par, "", ex, "AngScale")
assert L.connect_material_expressions(rt_brt, "", ex, "Bright")

rt_one = L.create_material_expression(mor, u.MaterialExpressionConstant, -180, 240)
rt_one.set_editor_property("r", 1.0)
assert L.connect_material_property(ex, "", u.MaterialProperty.MP_EMISSIVE_COLOR)
assert L.connect_material_property(rt_one, "", u.MaterialProperty.MP_OPACITY)

L.recompile_material(mor)
assert E.save_loaded_asset(mor, False)
u.log("STEP5E_OPTIC_RETICLE_V2_APEX_CALIBRATED_OK")
if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    u.SystemLibrary.quit_editor()
