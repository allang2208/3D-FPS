"""Create and save the shared procedural closed-helmet 1P UI master material and 3 MICs in UE 5.8.

Assets saved under /Game/Characters/ModularOutfit20260924/HelmetVisor20261203/ (always-cooked):
  - M_HelmetVisor_Master (MD_UI + BLEND_TRANSLUCENT, 0 texture samples)
  - MI_HelmetVisor_SteelArmet
  - MI_HelmetVisor_KnightPlate
  - MI_HelmetVisor_ArcaneTemplar
"""
import hashlib
import json
from pathlib import Path
import unreal as u

PROJ = Path("D:/FPS3D/FPSGAME")
HLSL_PATH = PROJ / "Tools/HelmetVisor/helmet_visor_sdf.hlsl"
RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/HelmetVisor20261203")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

DEST = "/Game/Characters/ModularOutfit20260924/HelmetVisor20261203"
MASTER_NAME = "M_HelmetVisor_Master"

E = u.EditorAssetLibrary
L = u.MaterialEditingLibrary
A = u.AssetToolsHelpers.get_asset_tools()

SCALAR_DEFAULTS = [
    ("Aspect", "HelmetAspect", 16.0 / 9.0),
    ("Opacity", "Opacity", 1.0),
    ("OpeningExpand", "OpeningExpand", 0.0),
    ("HalfWidth", "OpeningHalfWidth", 0.450),
    ("HalfHeight", "OpeningHalfHeight", 0.2385),
    ("CenterY", "OpeningCenterY", 0.50675),
    ("CornerRadius", "OpeningCornerRadius", 0.052),
    ("EdgeFeather", "EdgeFeather", 0.024),
    ("BrowDip", "BrowDip", 0.0),
    ("BrowArch", "BrowArch", 0.0),
    ("ChinRise", "ChinRise", 0.0),
    ("SidePinch", "SidePinch", 0.0),
    ("RimWidth", "RimWidth", 0.018),
    ("RimStrength", "RimStrength", 0.32),
    ("GoldRimStrength", "GoldRimStrength", 0.0),
    ("VentType", "VentType", 0.0),
    ("VentStrength", "VentStrength", 0.0),
]

VECTOR_DEFAULTS = [
    ("Motion", "HelmetMotion", u.LinearColor(0.0, 0.0, 0.0, 0.0)),
    ("ScopeCenter", "ScopeCenter", u.LinearColor(0.5, 0.5, 0.0, 0.0)),
    ("ScopeRadii", "ScopeRadii", u.LinearColor(0.0, 0.0, 0.0, 0.0)),
    ("RimTint", "RimTint", u.LinearColor(0.0085, 0.0095, 0.0110, 1.0)),
    ("GoldRimTint", "GoldRimTint", u.LinearColor(0.0, 0.0, 0.0, 1.0)),
]

INSTANCES = {
    "MI_HelmetVisor_SteelArmet": dict(
        scalars=dict(
            OpeningHalfWidth=0.450,
            OpeningHalfHeight=0.2385,
            OpeningCenterY=0.50675,
            OpeningCornerRadius=0.052,
            EdgeFeather=0.024,
            BrowDip=0.0,
            BrowArch=0.0,
            ChinRise=0.0,
            SidePinch=0.0,
            RimWidth=0.018,
            RimStrength=0.32,
            GoldRimStrength=0.0,
            VentType=0.0,
            VentStrength=0.0,
        ),
        vectors=dict(
            RimTint=(0.0085, 0.0095, 0.0110, 1.0),
            GoldRimTint=(0.0, 0.0, 0.0, 1.0),
        ),
    ),
    "MI_HelmetVisor_KnightPlate": dict(
        scalars=dict(
            OpeningHalfWidth=0.445,
            OpeningHalfHeight=0.2375,
            OpeningCenterY=0.505,
            OpeningCornerRadius=0.036,
            EdgeFeather=0.020,
            BrowDip=0.026,
            BrowArch=0.0,
            ChinRise=0.016,
            SidePinch=0.018,
            RimWidth=0.022,
            RimStrength=0.68,
            GoldRimStrength=0.0,
            VentType=1.0,
            VentStrength=0.88,
        ),
        vectors=dict(
            RimTint=(0.0105, 0.0120, 0.0145, 1.0),
            GoldRimTint=(0.0, 0.0, 0.0, 1.0),
        ),
    ),
    "MI_HelmetVisor_ArcaneTemplar": dict(
        scalars=dict(
            OpeningHalfWidth=0.452,
            OpeningHalfHeight=0.245,
            OpeningCenterY=0.502,
            OpeningCornerRadius=0.030,
            EdgeFeather=0.020,
            BrowDip=0.043,
            BrowArch=0.022,
            ChinRise=0.008,
            SidePinch=0.024,
            RimWidth=0.024,
            RimStrength=0.72,
            GoldRimStrength=0.55,
            VentType=2.0,
            VentStrength=0.92,
        ),
        vectors=dict(
            RimTint=(0.0110, 0.0135, 0.0175, 1.0),
            GoldRimTint=(0.0200, 0.0135, 0.0032, 1.0),
        ),
    ),
}


def build_master(shader_code: str, revision: str):
    path = f"{DEST}/{MASTER_NAME}"
    mat = u.load_asset(path)
    if not mat:
        mat = A.create_asset(MASTER_NAME, DEST, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Failed to create master material {path}")

    L.delete_all_material_expressions(mat)
    mat.set_editor_property("material_domain", u.MaterialDomain.MD_UI)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_TRANSLUCENT)

    def node(cls, x=0, y=0, **props):
        expr = L.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            expr.set_editor_property(k, v)
        return expr

    inputs = {}
    inputs["UV"] = (node(u.MaterialExpressionTextureCoordinate, -900, -400), "")

    y = -320
    for in_name, param_name, default_val in VECTOR_DEFAULTS:
        expr = node(
            u.MaterialExpressionVectorParameter,
            -900,
            y,
            parameter_name=param_name,
            default_value=default_val,
        )
        inputs[in_name] = (expr, "RGB")
        y += 140

    y = -400
    for in_name, param_name, default_val in SCALAR_DEFAULTS:
        expr = node(
            u.MaterialExpressionScalarParameter,
            -600,
            y,
            parameter_name=param_name,
            default_value=float(default_val),
        )
        inputs[in_name] = (expr, "")
        y += 65

    custom = node(
        u.MaterialExpressionCustom,
        -240,
        0,
        code=shader_code,
        description="Procedural closed-helmet 1P visor SDF + dark metal rim + soft bokeh vents (0 textures)",
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
    )
    pins = []
    for in_name in inputs:
        pin = u.CustomInput()
        pin.set_editor_property("input_name", in_name)
        pins.append(pin)
    custom.set_editor_property("inputs", pins)

    for in_name, (expr, out_pin) in inputs.items():
        if not L.connect_material_expressions(expr, out_pin, custom, in_name):
            raise RuntimeError(f"Failed to connect custom input: {in_name}")

    rgb_mask = node(u.MaterialExpressionComponentMask, 40, -80, r=True, g=True, b=True, a=False)
    a_mask = node(u.MaterialExpressionComponentMask, 40, 80, r=False, g=False, b=False, a=True)
    if not L.connect_material_expressions(custom, "", rgb_mask, ""):
        raise RuntimeError("Failed to connect Custom -> RGB mask")
    if not L.connect_material_expressions(custom, "", a_mask, ""):
        raise RuntimeError("Failed to connect Custom -> Alpha mask")
    if not L.connect_material_property(rgb_mask, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Failed to connect RGB mask -> EmissiveColor")
    if not L.connect_material_property(a_mask, "", u.MaterialProperty.MP_OPACITY):
        raise RuntimeError("Failed to connect Alpha mask -> Opacity")

    errors = L.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Master material compile errors: {errors}")

    E.set_metadata_tag(mat, "HelmetVisorMasterSHA", revision)
    mat.modify()
    if not E.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save master material {path}")
    return mat


def build_instance(name: str, master, spec: dict, revision: str):
    path = f"{DEST}/{name}"
    mi = u.load_asset(path)
    if not mi:
        mi = A.create_asset(name, DEST, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"Failed to create MIC {path}")

    L.set_material_instance_parent(mi, master)
    L.clear_all_material_instance_parameters(mi)
    L.update_material_instance(mi)

    avail_scalars = {str(n) for n in L.get_scalar_parameter_names(master)}
    avail_vectors = {str(n) for n in L.get_vector_parameter_names(master)}

    for k, v in spec["scalars"].items():
        if k not in avail_scalars:
            raise RuntimeError(f"{name}: scalar param {k} missing on master (available={sorted(avail_scalars)})")
        L.set_material_instance_scalar_parameter_value(mi, k, float(v))
    for k, rgba in spec["vectors"].items():
        if k not in avail_vectors:
            raise RuntimeError(f"{name}: vector param {k} missing on master (available={sorted(avail_vectors)})")
        col = u.LinearColor(float(rgba[0]), float(rgba[1]), float(rgba[2]), float(rgba[3]))
        L.set_material_instance_vector_parameter_value(mi, k, col)

    L.update_material_instance(mi)
    E.set_metadata_tag(mi, "HelmetVisorInstanceSHA", revision)
    mi.modify()
    if not E.save_loaded_asset(mi, False):
        raise RuntimeError(f"Failed to save MIC {path}")

    # Read back all scalar & vector parameters to strictly assert persistence
    verified = {}
    for k, expected in spec["scalars"].items():
        actual = float(L.get_material_instance_scalar_parameter_value(mi, k))
        if abs(actual - float(expected)) > 1e-4:
            raise RuntimeError(f"{name}: scalar {k} mismatch actual={actual} expected={expected}")
        if k in ("OpeningHalfWidth", "OpeningHalfHeight", "BrowDip", "BrowArch", "VentType", "VentStrength"):
            verified[k] = round(actual, 5)
    for k, expected in spec["vectors"].items():
        actual = L.get_material_instance_vector_parameter_value(mi, k)
        for ch, act_c, exp_c in zip("RGBA", (actual.r, actual.g, actual.b, actual.a), expected):
            if abs(act_c - float(exp_c)) > 1e-4:
                raise RuntimeError(f"{name}: vector {k}.{ch} mismatch actual={act_c} expected={exp_c}")
    return mi, verified


def main():
    shader_code = HLSL_PATH.read_text(encoding="utf-8")
    revision = hashlib.sha256(shader_code.encode("utf-8") + Path(__file__).read_bytes()).hexdigest()

    master = build_master(shader_code, revision)
    saved = {"master": master.get_path_name(), "revision": revision, "texture_samples": 0, "instances": {}}
    for name, spec in INSTANCES.items():
        mi, verified = build_instance(name, master, spec, revision)
        saved["instances"][name] = {"asset": mi.get_path_name(), "verified_scalars": verified}
        print(f"HELMET_VISOR_MIC_SAVED {name} {mi.get_path_name()} {verified}", flush=True)

    receipt_path = RECEIPT_DIR / "saved_assets.json"
    receipt_path.write_text(json.dumps(saved, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"HELMET_VISOR_ALL_SAVED {receipt_path}", flush=True)


if __name__ == "__main__":
    main()
