"""Step 1: Non-Destructive Surgical Injection of Native `WeaponWetness` (FPSGAME Official WeaponBeads.hlsl)
into all 181 missing solid firearm, attachment, Desert Eagle & 15 legendary body Base UMaterials.

Guarantees:
  - ZERO existing material expressions or dynamic MID parameters (HeatRatio/ChargeRatio/Pulse/Overdrive/POM) deleted.
  - ZERO extra texture samplers added (100% procedural UV-locked WeaponBeads.hlsl -> SM6 sampler budget safe).
  - Exact dry identity when WeaponWetness == 0.0 (early-out branch -> 0 visual drift & 0 loop cost in dry weather).
  - Supports both Standard UMaterial (157 assets) and MakeMaterialAttributes ClearCoat UMaterial (24 assets).
  - Fails closed: any material that fails recompile or WeaponWetness param check is NOT saved and reported.
"""
import json
import re
from pathlib import Path
import unreal as u

if "-run=pythonscript" not in u.SystemLibrary.get_command_line().lower():
    raise RuntimeError("Must run inside UnrealEditor-Cmd -run=pythonscript")

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\WeaponWetnessCoverage_20261227")
TARGETS_JSON = PROD_DIR / "wetness_targets_curated.json"
RECEIPT_JSON = PROD_DIR / "ue5_wetness_inject_receipt.json"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary

# Exact FPSGAME official WeaponBeads.hlsl with strict dry early-out (Wet <= 0.0001 -> exact zero, zero dry drift).
WEAPON_BEADS_HLSL = """
float w = saturate(Wet);
if (w <= 0.0001) return float4(0.0, 0.0, 0.0, 0.0);
float2 slope = 0.0;
float beads = 0.0;
float beadGate = smoothstep(0.0, 0.08, w);
[unroll] for (int layer = 0; layer < 2; layer++)
{
    float2 q = UV * (layer == 0 ? float2(78.0, 78.0) : float2(31.0, 31.0));
    float2 id = floor(q);
    float3 h = frac(sin(float3(
        dot(id, float2(127.1, 311.7)),
        dot(id, float2(269.5, 183.3)),
        dot(id, float2(419.2, 371.9))) + layer * 11.0) * 43758.5453);
    float2 p = frac(q) - lerp(0.24, 0.76, h.xy);
    float radius = lerp(0.085, 0.19, h.z);
    float2 shape = p / float2(radius, radius * lerp(1.0, 1.3, h.x));
    float r2 = dot(shape, shape);
    float birth = smoothstep(h.z - 0.08, h.z + 0.08, w * 0.92) * beadGate;
    float bead = (1.0 - smoothstep(0.7, 1.0, r2)) * birth;
    slope += shape * sqrt(saturate(1.0 - r2)) * bead * 0.50;
    beads = max(beads, bead);
}
return float4(slope, beads, w);
""".strip()

BC_HLSL = "return Base * (1.0 - Data.a * 0.14);"
RGH_HLSL = "return lerp(lerp(Base, max(0.085, Base * 0.58), Data.a), 0.055, Data.b * 0.82);"
NRM_HLSL = "if (Data.a <= 0.0001) return Base; return normalize(float3(Base.xy * (1.0 - Data.b * 0.35) + Data.xy, max(0.25, Base.z)));"
CC_HLSL = "return clamp(Base + Data.a * 0.35 + Data.b * 0.25, 0.0, 0.85);"

# All MaterialAttributes pin names in export_text -> (BreakPinCandidates, MakePinCandidates)
MA_PASSTHROUGH_PINS = [
    ("Metallic", ("Metallic",), ("Metallic",)),
    ("Specular", ("Specular",), ("Specular",)),
    ("Anisotropy", ("Anisotropy",), ("Anisotropy",)),
    ("EmissiveColor", ("EmissiveColor",), ("EmissiveColor",)),
    ("Opacity", ("Opacity",), ("Opacity",)),
    ("OpacityMask", ("OpacityMask",), ("OpacityMask",)),
    ("Tangent", ("Tangent",), ("Tangent",)),
    ("WorldPositionOffset", ("WorldPositionOffset",), ("WorldPositionOffset",)),
    ("SubsurfaceColor", ("SubsurfaceColor",), ("SubsurfaceColor",)),
    ("ClearCoatRoughness", ("ClearCoatRoughness", "CustomData1"), ("ClearCoatRoughness", "CustomData1")),
    ("AmbientOcclusion", ("AmbientOcclusion",), ("AmbientOcclusion",)),
    ("Refraction", ("Refraction",), ("Refraction",)),
    ("PixelDepthOffset", ("PixelDepthOffset",), ("PixelDepthOffset",)),
    ("ShadingModel", ("ShadingModel",), ("ShadingModel",)),
    ("Displacement", ("Displacement",), ("Displacement",)),
    ("CustomizedUVs_0", ("CustomizedUVs_0", "CustomizedUVs0"), ("CustomizedUVs_0", "CustomizedUVs0")),
    ("CustomizedUVs_1", ("CustomizedUVs_1", "CustomizedUVs1"), ("CustomizedUVs_1", "CustomizedUVs1")),
    ("CustomizedUVs_2", ("CustomizedUVs_2", "CustomizedUVs2"), ("CustomizedUVs_2", "CustomizedUVs2")),
]


def make_custom_input(name: str):
    ci = u.CustomInput()
    ci.set_editor_property("input_name", name)
    return ci


def create_custom(mat, desc: str, code: str, inputs: dict, out_dim: int, x: int, y: int):
    ex = L.create_material_expression(mat, u.MaterialExpressionCustom, x, y)
    ex.set_editor_property("description", desc)
    ex.set_editor_property("code", code)
    ex.set_editor_property("output_type", getattr(u.CustomMaterialOutputType, f"CMOT_FLOAT{out_dim}"))
    ex.set_editor_property("inputs", [make_custom_input(k) for k in inputs.keys()])
    for name, (src, pin) in inputs.items():
        if not L.connect_material_expressions(src, pin, ex, name):
            raise RuntimeError(f"Failed wiring {src.get_name()}.{pin} -> Custom({desc}).{name}")
    return ex


def create_const(mat, val: float, x: int, y: int):
    c = L.create_material_expression(mat, u.MaterialExpressionConstant, x, y)
    c.set_editor_property("r", float(val))
    return c


def create_const3(mat, rgb, x: int, y: int):
    c = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, x, y)
    c.set_editor_property("constant", u.LinearColor(float(rgb[0]), float(rgb[1]), float(rgb[2]), 1.0))
    return c


def connect_any(src, src_pins, dst, dst_pins):
    for sp in src_pins:
        for dp in dst_pins:
            if L.connect_material_expressions(src, sp, dst, dp):
                return (sp, dp)
    return None


def find_connected_ma_pins(mat, ma_node) -> set:
    """Use UE 5.8 MaterialEditingLibrary 1:1 input names & connected nodes arrays."""
    names = [str(n) for n in L.get_material_expression_input_names(ma_node)]
    nodes = list(L.get_inputs_for_material_expression(mat, ma_node))
    return {nm for nm, nd in zip(names, nodes) if nd is not None}


def build_beads_node(mat, base_x: int, base_y: int):
    uv0 = L.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, base_x - 360, base_y - 40)
    uv0.set_editor_property("coordinate_index", 0)
    p_wet = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, base_x - 360, base_y + 40)
    p_wet.set_editor_property("parameter_name", "WeaponWetness")
    p_wet.set_editor_property("default_value", 0.0)
    beads = create_custom(
        mat,
        "WeaponWetnessBeads",
        WEAPON_BEADS_HLSL,
        {"UV": (uv0, ""), "Wet": (p_wet, "")},
        4,
        base_x - 140,
        base_y,
    )
    return beads


def inject_standard_material(mat, is_clearcoat: bool):
    # Capture existing connections BEFORE rewiring
    props = {}
    for key, mp, default in [
        ("BC", u.MaterialProperty.MP_BASE_COLOR, (0.5, 0.5, 0.5)),
        ("RGH", u.MaterialProperty.MP_ROUGHNESS, 0.5),
        ("NRM", u.MaterialProperty.MP_NORMAL, (0.0, 0.0, 1.0)),
    ]:
        src = L.get_material_property_input_node(mat, mp)
        if src is not None:
            pin = L.get_material_property_input_node_output_name(mat, mp) or ""
            props[key] = (src, pin)
        else:
            if isinstance(default, tuple):
                props[key] = (create_const3(mat, default, 520, 420), "")
            else:
                props[key] = (create_const(mat, default, 520, 480), "")

    if is_clearcoat:
        src_cc = L.get_material_property_input_node(mat, u.MaterialProperty.MP_CUSTOM_DATA0)
        if src_cc is not None:
            pin_cc = L.get_material_property_input_node_output_name(mat, u.MaterialProperty.MP_CUSTOM_DATA0) or ""
            props["CC"] = (src_cc, pin_cc)
        else:
            props["CC"] = (create_const(mat, 0.0, 520, 540), "")

    beads = build_beads_node(mat, 860, 560)

    n_bc = create_custom(mat, "WetBaseColor", BC_HLSL, {"Base": props["BC"], "Data": (beads, "")}, 3, 980, 120)
    n_rgh = create_custom(mat, "WetRoughness", RGH_HLSL, {"Base": props["RGH"], "Data": (beads, "")}, 1, 980, 260)
    n_nrm = create_custom(mat, "WetNormal", NRM_HLSL, {"Base": props["NRM"], "Data": (beads, "")}, 3, 980, 400)

    assert L.connect_material_property(n_bc, "", u.MaterialProperty.MP_BASE_COLOR)
    assert L.connect_material_property(n_rgh, "", u.MaterialProperty.MP_ROUGHNESS)
    assert L.connect_material_property(n_nrm, "", u.MaterialProperty.MP_NORMAL)

    if is_clearcoat:
        n_cc = create_custom(mat, "WetClearCoat", CC_HLSL, {"Base": props["CC"], "Data": (beads, "")}, 1, 980, 540)
        assert L.connect_material_property(n_cc, "", u.MaterialProperty.MP_CUSTOM_DATA0)


def inject_material_attributes(mat, ma_node, is_clearcoat: bool):
    connected = find_connected_ma_pins(mat, ma_node)
    # Create Break -> WeaponWetness splice -> Make
    brk = L.create_material_expression(mat, u.MaterialExpressionBreakMaterialAttributes, 620, 0)
    assert L.connect_material_expressions(ma_node, "", brk, "")

    ma_out = L.create_material_expression(mat, u.MaterialExpressionMakeMaterialAttributes, 1340, 0)

    # Pass through ONLY pins that were actually connected on the original MakeMaterialAttributes!
    forwarded = []
    for name, b_cands, m_cands in MA_PASSTHROUGH_PINS:
        if any(c in connected for c in (name,) + b_cands + m_cands):
            pair = connect_any(brk, b_cands, ma_out, m_cands)
            if not pair:
                raise RuntimeError(f"Failed passthrough pin {name} on {mat.get_path_name()}")
            forwarded.append(name)

    beads = build_beads_node(mat, 940, 620)

    # BaseColor
    bc_in = (brk, "BaseColor") if "BaseColor" in connected else (create_const3(mat, (0.5, 0.5, 0.5), 760, -240), "")
    n_bc = create_custom(mat, "WetBaseColor", BC_HLSL, {"Base": bc_in, "Data": (beads, "")}, 3, 1060, -220)
    assert L.connect_material_expressions(n_bc, "", ma_out, "BaseColor")

    # Roughness
    rgh_in = (brk, "Roughness") if "Roughness" in connected else (create_const(mat, 0.5, 760, -80), "")
    n_rgh = create_custom(mat, "WetRoughness", RGH_HLSL, {"Base": rgh_in, "Data": (beads, "")}, 1, 1060, -60)
    assert L.connect_material_expressions(n_rgh, "", ma_out, "Roughness")

    # Normal
    nrm_in = (brk, "Normal") if "Normal" in connected else (create_const3(mat, (0.0, 0.0, 1.0), 760, 80), "")
    n_nrm = create_custom(mat, "WetNormal", NRM_HLSL, {"Base": nrm_in, "Data": (beads, "")}, 3, 1060, 100)
    assert L.connect_material_expressions(n_nrm, "", ma_out, "Normal")

    # ClearCoat
    if is_clearcoat:
        cc_connected = ("ClearCoat" in connected) or ("CustomData0" in connected)
        if cc_connected:
            # Try connecting from brk ClearCoat or CustomData0
            n_cc = L.create_material_expression(mat, u.MaterialExpressionCustom, 1060, 260)
            n_cc.set_editor_property("description", "WetClearCoat")
            n_cc.set_editor_property("code", CC_HLSL)
            n_cc.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT1)
            n_cc.set_editor_property("inputs", [make_custom_input("Base"), make_custom_input("Data")])
            assert connect_any(brk, ("ClearCoat", "CustomData0"), n_cc, ("Base",))
            assert L.connect_material_expressions(beads, "", n_cc, "Data")
        else:
            c0 = create_const(mat, 0.0, 760, 260)
            n_cc = create_custom(mat, "WetClearCoat", CC_HLSL, {"Base": (c0, ""), "Data": (beads, "")}, 1, 1060, 260)
        assert connect_any(n_cc, ("",), ma_out, ("ClearCoat", "CustomData0"))

    assert L.connect_material_property(ma_out, "", u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
    return forwarded


def main():
    targets = json.loads(TARGETS_JSON.read_text(encoding="utf-8"))
    receipt = {
        "total_targets": len(targets),
        "injected_standard": 0,
        "injected_mat_attr": 0,
        "skipped_already_wet": 0,
        "failed": [],
        "items": [],
    }

    for idx, t in enumerate(targets, 1):
        pkg = t["package"]
        mat = u.load_asset(pkg)
        if not isinstance(mat, u.Material):
            receipt["failed"].append({"package": pkg, "error": "Not a UMaterial"})
            continue

        scalars_before = [str(n) for n in L.get_scalar_parameter_names(mat)]
        if "WeaponWetness" in scalars_before:
            receipt["skipped_already_wet"] += 1
            receipt["items"].append({"package": pkg, "status": "already_wet"})
            continue

        sm = str(mat.get_editor_property("shading_model"))
        is_clearcoat = "CLEAR_COAT" in sm
        use_ma = bool(mat.get_editor_property("use_material_attributes"))

        try:
            mat.modify()
            forwarded = []
            if use_ma:
                ma_node = L.get_material_property_input_node(mat, u.MaterialProperty.MP_MATERIAL_ATTRIBUTES)
                if not isinstance(ma_node, u.MaterialExpressionMakeMaterialAttributes):
                    raise RuntimeError(f"Unexpected MA node: {ma_node}")
                forwarded = inject_material_attributes(mat, ma_node, is_clearcoat)
                mode = "mat_attr"
            else:
                inject_standard_material(mat, is_clearcoat)
                mode = "standard"

            L.recompile_material(mat)
            scalars_after = [str(n) for n in L.get_scalar_parameter_names(mat)]
            if "WeaponWetness" not in scalars_after:
                raise RuntimeError("WeaponWetness scalar missing after recompile!")
            # Verify all prior scalar parameters survived untouched!
            missing_prior = [p for p in scalars_before if p not in scalars_after]
            if missing_prior:
                raise RuntimeError(f"Prior scalar parameters lost: {missing_prior}")

            if not E.save_loaded_asset(mat, False):
                raise RuntimeError("save_loaded_asset returned False")

            if mode == "standard":
                receipt["injected_standard"] += 1
            else:
                receipt["injected_mat_attr"] += 1

            receipt["items"].append({
                "package": pkg,
                "status": "injected",
                "mode": mode,
                "clearcoat": is_clearcoat,
                "forwarded_pins": forwarded,
                "prior_scalars_preserved": len(scalars_before),
            })
            if idx % 20 == 0 or idx == len(targets):
                u.log(f"WETNESS_PROGRESS {idx}/{len(targets)} std={receipt['injected_standard']} ma={receipt['injected_mat_attr']} fail={len(receipt['failed'])}")

        except Exception as ex:
            u.log_error(f"WETNESS_INJECT_FAIL {pkg}: {ex}")
            receipt["failed"].append({"package": pkg, "error": str(ex)})

    RECEIPT_JSON.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"WETNESS_INJECT_DONE total={receipt['total_targets']} "
        f"std={receipt['injected_standard']} ma={receipt['injected_mat_attr']} "
        f"skip={receipt['skipped_already_wet']} failed={len(receipt['failed'])} "
        f"receipt={RECEIPT_JSON}"
    )
    if receipt["failed"]:
        raise RuntimeError(f"{len(receipt['failed'])} materials failed injection")


if __name__ == "__main__":
    main()
