"""Step 3b: Polish M_DE50_SovereignPyre_Core ACES Filmic contrast:
  - Idle (PyrePressure=0, PyreArmed=0): rich dark machined bronze-brass inside the 3 turbine vents
  - Pressure (0..1): deep zero-blue molten lava-amber (stays fiery rich orange under UE 5.8 ACES!)
  - Armed (1.0): blazing forged furnace orange-gold glow with pulsing ember heat
  - Tritium (UV.x >= 0.5): crisp emerald-green 3-dot iron sights
  - Retains all 4 scalar params: PyrePressure, PyreArmed, AdsDim, WeaponWetness!
"""
import unreal as u

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

mat = u.load_asset("/Game/Weapons/DesertEagle/SovereignPyre_20261227/Materials/M_DE50_SovereignPyre_Core")
assert isinstance(mat, u.Material), "Missing M_DE50_SovereignPyre_Core"
L.delete_all_material_expressions(mat)
mat.set_editor_property("used_with_skeletal_mesh", True)
mat.set_editor_property("used_with_static_lighting", True)

def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci

def create_custom(desc: str, code: str, inputs: dict, out_dim: int, x: int, y: int):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_dim}"))
    ex.set_editor_property("inputs", [make_custom_input(k) for k in inputs.keys()])
    for name, (src, pin) in inputs.items():
        assert L.connect_material_expressions(src, pin, ex, name), f"Wire failed {desc}.{name}"
    return ex

def mk_scalar(pname, default, x, y):
    sp = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, x, y)
    sp.set_editor_property("parameter_name", pname)
    sp.set_editor_property("default_value", float(default))
    return sp

c_uv   = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -560, 0)
c_uv.set_editor_property("coordinate_index", 0)
c_time = L.create_material_expression(mat, u.MaterialExpressionTime, -560, 120)

p_press = mk_scalar("PyrePressure",  0.0, -560, 220)
p_armed = mk_scalar("PyreArmed",     0.0, -560, 320)
p_ads   = mk_scalar("AdsDim",        0.0, -560, 420)
p_cwet  = mk_scalar("WeaponWetness", 0.0, -560, 540)

CORE_BC_HLSL = """
float isTrit = step(0.5, UV.x);
float heat = saturate(Pressure * 0.6 + Armed);
// Cold idle: deep dark burnished antique bronze inside vents (high contrast against 24K gold shroud!)
float3 bronzeCold = float3(0.24, 0.13, 0.045);
float3 bronzeHot  = float3(0.75, 0.28, 0.04);
float3 coreBC     = lerp(bronzeCold, bronzeHot, heat);
float3 tritBC     = float3(0.08, 0.94, 0.24);
return lerp(coreBC, tritBC, isTrit) * (1.0 - saturate(Wet) * 0.14);
""".strip()

CORE_RGH_HLSL = """
float isTrit = step(0.5, UV.x);
float baseR = lerp(0.32, 0.16, isTrit);
return lerp(baseR, 0.07, saturate(Wet));
""".strip()

CORE_MET_HLSL = """
float isTrit = step(0.5, UV.x);
float heat = saturate(Pressure * 0.4 + Armed * 0.8);
return lerp(lerp(0.92, 0.35, heat), 0.05, isTrit);
""".strip()

CORE_EMIT_HLSL = """
float isTrit = step(0.5, UV.x);
float p = saturate(Pressure);
float a = saturate(Armed);
float dim = lerp(1.0, 0.55, saturate(AdsDim));
float pulse = 0.86 + 0.14 * sin(T * (3.5 + p * 4.5 + a * 7.0));
// Pure zero-blue deep ember -> magma orange -> blazing furnace orange-gold (stays rich saturated orange under ACES!)
float3 colEmber  = float3(1.00, 0.11, 0.002);
float3 colMagma  = float3(1.00, 0.24, 0.006);
float3 coreCol   = lerp(colEmber, colMagma, saturate(p * 0.55 + a * 0.70));
float coreStr    = (0.04 + p * 6.5 + a * 11.5) * pulse * dim;
float3 tritEmit  = float3(0.06, 1.00, 0.24) * 4.4;
return lerp(coreCol * coreStr, tritEmit, isTrit);
""".strip()

n_cbc  = create_custom("CoreBaseColor", CORE_BC_HLSL,  {"UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, ""), "Wet": (p_cwet, "")}, 3, 60, -180)
n_cmet = create_custom("CoreMetallic",  CORE_MET_HLSL, {"UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, "")}, 1, 60, -40)
n_crgh = create_custom("CoreRoughness", CORE_RGH_HLSL, {"UV": (c_uv, ""), "Wet": (p_cwet, "")}, 1, 60, 80)
n_cemi = create_custom("CoreEmissive",  CORE_EMIT_HLSL, {
    "UV": (c_uv, ""), "Pressure": (p_press, ""), "Armed": (p_armed, ""), "AdsDim": (p_ads, ""), "T": (c_time, "")
}, 3, 60, 240)

assert L.connect_material_property(n_cbc,  "", u.MaterialProperty.MP_BASE_COLOR)
assert L.connect_material_property(n_cmet, "", u.MaterialProperty.MP_METALLIC)
assert L.connect_material_property(n_crgh, "", u.MaterialProperty.MP_ROUGHNESS)
assert L.connect_material_property(n_cemi, "", u.MaterialProperty.MP_EMISSIVE_COLOR)

L.recompile_material(mat)
assert E.save_loaded_asset(mat, False)
u.log("CORE_MAT_ACES_POLISHED_OK")
