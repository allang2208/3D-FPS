"""Author /Game/Weapons/GunplayFX/Impacts/M_ImpactSparkV2 for hard-surface sparks.

Drop-in PerInstanceCustomData(0..3 = RGB + Alpha) ISM-compatible additive material:
  - Teardrop incandescent white-gold head + molten tapering tail (SparkCoreV2.hlsl)
  - TemporalResponsivenessOutput = 1.0 + ResponsiveAA = True (zero TSR ghosting!)
  - EyeAdaptationInverse (consistent vivid brightness in daylight & dark interiors)
  - DepthFade = 0.8 (clean intersection softness)

Leaves existing M_ImpactSparkV1 completely untouched.
"""
import json
from pathlib import Path
import unreal

ROOT = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
DEST = "/Game/Weapons/GunplayFX/Impacts"
ASSET_NAME = "M_ImpactSparkV2"
TARGET = f"{DEST}/{ASSET_NAME}"
HLSL = ROOT / "SourceAssets/SurfaceImpacts20260914/SparkCoreV2.hlsl"
TAG = "Gunplay.ImpactSparkV2"

LIB = unreal.MaterialEditingLibrary
ASSETS = unreal.EditorAssetLibrary
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def node(mat, cls, x=0, y=0):
    return LIB.create_material_expression(mat, cls, x, y)


def wire(src, dst, pin="", out=""):
    if isinstance(pin, int):
        pin = str(LIB.get_material_expression_input_names(dst)[pin])
    if not LIB.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError(f"Failed to wire {src.get_name()} -> {dst.get_name()}:{pin}")


def main():
    code = HLSL.read_text(encoding="utf-8")
    if ASSETS.does_asset_exist(TARGET):
        mat = ASSETS.load_asset(TARGET)
        tag_val = str(ASSETS.get_metadata_tag(mat, TAG))
        if tag_val and tag_val != "FPSGAME_SPARK_V2":
            raise RuntimeError(f"Refusing to overwrite unowned asset: {TARGET}")
        nodes = list(LIB.get_material_expressions(mat))
        updated = False
        for n in nodes:
            if isinstance(n, unreal.MaterialExpressionCustom):
                n.set_editor_property("code", code)
                updated = True
        if not updated:
            raise RuntimeError(f"Custom node not found in existing {TARGET}")
    else:
        mat = TOOLS.create_asset(ASSET_NAME, DEST, unreal.Material, unreal.MaterialFactoryNew())
        if not mat:
            raise RuntimeError(f"Failed to create {TARGET}")

        mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        mat.set_editor_property("two_sided", True)
        mat.set_editor_property("disable_depth_test", False)
        mat.set_editor_property("enable_responsive_aa", True)
        try:
            mat.set_editor_property("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_DOF)
        except Exception:
            pass
        LIB.set_base_material_usage(mat, unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, True)

        rgb_inst = node(mat, unreal.MaterialExpressionPerInstanceCustomData3Vector, -1200, -240)
        rgb_inst.set_editor_property("data_index", 0)
        rgb_inst.set_editor_property("const_default_value", unreal.LinearColor(1.0, 0.56, 0.12, 1.0))

        alpha_inst = node(mat, unreal.MaterialExpressionPerInstanceCustomData, -1200, -80)
        alpha_inst.set_editor_property("data_index", 3)
        alpha_inst.set_editor_property("const_default_value", 1.0)

        color_interp = node(mat, unreal.MaterialExpressionVertexInterpolator, -920, -240)
        alpha_interp = node(mat, unreal.MaterialExpressionVertexInterpolator, -920, -80)
        wire(rgb_inst, color_interp, 0)
        wire(alpha_inst, alpha_interp, 0)

        uv = node(mat, unreal.MaterialExpressionTextureCoordinate, -920, 80)

        shape = node(mat, unreal.MaterialExpressionCustom, -620, -120)
        shape.set_editor_property("description", "Gunplay V2 incandescent teardrop impact spark")
        shape.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
        shape.set_editor_property("code", code)
        pins = []
        for pname in ("UV", "Color", "Alpha"):
            p = unreal.CustomInput()
            p.set_editor_property("input_name", pname)
            pins.append(p)
        shape.set_editor_property("inputs", pins)
        wire(uv, shape, "UV")
        wire(color_interp, shape, "Color")
        wire(alpha_interp, shape, "Alpha")

        rgb = node(mat, unreal.MaterialExpressionComponentMask, -360, -180)
        rgb.set_editor_property("r", True)
        rgb.set_editor_property("g", True)
        rgb.set_editor_property("b", True)
        rgb.set_editor_property("a", False)
        wire(shape, rgb, "")

        inv_exp = node(mat, unreal.MaterialExpressionEyeAdaptationInverse, -360, -320)
        emissive = node(mat, unreal.MaterialExpressionMultiply, -140, -220)
        wire(rgb, emissive, "A")
        wire(inv_exp, emissive, "B")

        alpha = node(mat, unreal.MaterialExpressionComponentMask, -360, -20)
        alpha.set_editor_property("r", False)
        alpha.set_editor_property("g", False)
        alpha.set_editor_property("b", False)
        alpha.set_editor_property("a", True)
        wire(shape, alpha, "")

        depth_fade = node(mat, unreal.MaterialExpressionDepthFade, -140, -20)
        depth_fade.set_editor_property("fade_distance_default", 0.8)
        wire(alpha, depth_fade, "Opacity")

        if not LIB.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError("Failed to connect Emissive")
        if not LIB.connect_material_property(depth_fade, "", unreal.MaterialProperty.MP_OPACITY):
            raise RuntimeError("Failed to connect Opacity")

        tr_out = node(mat, unreal.MaterialExpressionTemporalResponsivenessOutput, -140, 200)
        tr_val = node(mat, unreal.MaterialExpressionConstant, -380, 200)
        tr_val.set_editor_property("r", 1.0)
        wire(tr_val, tr_out, "")

    errors = LIB.recompile_material(mat)
    if errors:
        raise RuntimeError(f"M_ImpactSparkV2 compile failed: {errors}")
    stats = LIB.get_statistics(mat)
    ASSETS.set_metadata_tag(mat, TAG, "FPSGAME_SPARK_V2")
    if not ASSETS.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save {TARGET}")

    info = {
        "asset": mat.get_path_name(),
        "blend_mode": str(mat.get_editor_property("blend_mode")),
        "ps_instructions": int(stats.num_pixel_shader_instructions),
        "vs_instructions": int(stats.num_vertex_shader_instructions),
        "responsive_aa": bool(mat.get_editor_property("enable_responsive_aa")),
    }
    receipt = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/ue5_impact_spark_v2_receipt.json")
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(info, indent=2), encoding="utf-8")
    unreal.log("IMPACT_SPARK_V2_SAVED " + json.dumps(info))


if __name__ == "__main__":
    main()
