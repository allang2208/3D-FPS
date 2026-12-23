"""Headless UE 5.8 authoring script for reusable Arcane Glass Shield materials.

Creates (+0 MB texture VRAM, pure 3D unit-sphere HLSL, SM6 clean):
  1. /Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield
     Master translucent refractive shield material combining:
       - Video 1 R (L+O+G): Liquid Glass + Underwater Caustic Web + Sweeping Back Curtain
       - Video 2 #4: Multi-thickness Branching & Hairline Cracks + Snell Glass-Thickness Offset
                     + Individually Glowing Fractured Polygonal Facets
       - Soft DepthFade floor contact & clamped EyeAdaptationInverse night/cavern safety
  2. /Game/Monsters/MineZombies/BlueCrystalKnight/Materials/MI_BlueCrystalKnight_PassiveShield
     Tuned midnight-sapphire & ice-cyan MaterialInstanceConstant piloted on Boss 侵蚀骑士·Анна.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
HLSL_PATH = SCRIPT_DIR / "arcane_glass_shield.ush"
BATCH_DIR = Path(os.environ.get("SHIELD_BATCH", r"F:\FPSGAMEData\ArtProduction\VFX\ArcaneGlassShield\V1_20261223"))
BATCH_DIR.mkdir(parents=True, exist_ok=True)

MASTER_FOLDER = "/Game/Monsters/MineZombies/SharedVFX"
MASTER_NAME = "M_ArcaneGlassShield"
MASTER_PATH = f"{MASTER_FOLDER}/{MASTER_NAME}"

KNIGHT_FOLDER = "/Game/Monsters/MineZombies/BlueCrystalKnight/Materials"
KNIGHT_MI_NAME = "MI_BlueCrystalKnight_PassiveShield"
KNIGHT_MI_PATH = f"{KNIGHT_FOLDER}/{KNIGHT_MI_NAME}"

EAL = u.EditorAssetLibrary
MEL = u.MaterialEditingLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def node(mat, kind: str, x: int, y: int, **props):
    expr = MEL.create_material_expression(mat, getattr(u, "MaterialExpression" + kind), x, y)
    for k, v in props.items():
        expr.set_editor_property(k, v)
    return expr


def wire(src, dst, dst_pin: str = "", src_pin: str = ""):
    if not MEL.connect_material_expressions(src, src_pin, dst, dst_pin):
        raise RuntimeError(f"Wire failed: {src}({src_pin}) -> {dst}({dst_pin})")


def assign(mat_expr, prop_name: str, src_pin: str = ""):
    if not MEL.connect_material_property(mat_expr, src_pin, getattr(u.MaterialProperty, "MP_" + prop_name)):
        raise RuntimeError(f"Assign failed: {mat_expr}({src_pin}) -> MP_{prop_name}")


def save_strict(asset, label: str):
    if not EAL.save_loaded_asset(asset, False):
        raise RuntimeError(f"Save failed for {label}: {asset.get_path_name()}")
    u.log_warning(f"[ArcaneGlassShield][SAVED] {label} -> {asset.get_path_name()}")


def build_master_material():
    if not HLSL_PATH.is_file():
        raise RuntimeError(f"Missing HLSL file: {HLSL_PATH}")
    hlsl_code = HLSL_PATH.read_text(encoding="utf-8")

    mat = u.load_asset(MASTER_PATH) if EAL.does_asset_exist(MASTER_PATH) else TOOLS.create_asset(
        MASTER_NAME, MASTER_FOLDER, u.Material, u.MaterialFactoryNew()
    )
    if not mat:
        raise RuntimeError(f"Failed creating/loading {MASTER_PATH}")

    mat.modify()
    MEL.delete_all_material_expressions(mat)

    for prop, val in dict(
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT,
        two_sided=False,
        used_with_nanite=False,
        tangent_space_normal=False,
        translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
        refraction_method=u.RefractionMode.RM_PIXEL_NORMAL_OFFSET,
    ).items():
        mat.set_editor_property(prop, val)

    # Core geometry / view inputs
    world_pos = node(
        mat, "WorldPosition", -1900, -760,
        world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    local_pos = node(
        mat, "TransformPosition", -1480, -760,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE,
    )
    wire(world_pos, local_pos, "")

    pins = {
        "LocalPoint": local_pos,
        "NormalWS": node(mat, "VertexNormalWS", -1480, -580),
        "Camera": node(mat, "CameraVectorWS", -1480, -440),
    }

    # Scalar runtime + preset parameters
    scalar_defs = [
        ("ShieldTime", 0.0, -300),
        ("ShieldRatio", 1.0, -210),
        ("DamageRatio", 0.0, -120),
        ("RegenPulse", 0.0, -30),
        ("BreakFlash", 0.0, 60),
        ("FadeAlpha", 0.0, 150),
        ("WeightLiquid", 1.0, 240),
        ("WeightCaustic", 1.0, 330),
        ("WeightCurtain", 1.0, 420),
        ("WeightAurora", 0.0, 510),
        ("WeightCrack", 1.0, 600),
        ("WeightFacetGlow", 1.0, 690),
        ("IdleOpacityScale", 1.0, 780),
        ("EmissiveScale", 1.0, 870),
        ("GlassThickness", 0.055, 960),
        ("CrackScale", 4.4, 1050),
    ]
    for pname, default_val, py in scalar_defs:
        pins[pname] = node(
            mat, "ScalarParameter", -1480, py,
            parameter_name=pname,
            default_value=float(default_val),
        )

    # Theme palette vector parameters
    color_defs = [
        ("BaseTint", (0.032, 0.165, 0.420, 1.0), -760),
        ("RimTint", (0.300, 0.780, 1.000, 1.0), -580),
        ("CausticTint", (0.640, 0.940, 1.000, 1.0), -400),
        ("CurtainTint", (0.220, 0.580, 1.000, 1.0), -220),
        ("CrackTint", (0.860, 0.965, 1.000, 1.0), -40),
        ("FacetTint", (0.480, 0.850, 1.000, 1.0), 140),
    ]
    for pname, rgba, py in color_defs:
        pins[pname] = node(
            mat, "VectorParameter", -1900, py,
            parameter_name=pname,
            default_value=u.LinearColor(*rgba),
        )

    # 4-slot impact ring buffer (RGB = actor-local unit direction, A = signed HitTime)
    for i in range(4):
        vp = node(
            mat, "VectorParameter", -1900, 360 + i * 240,
            parameter_name=f"Hit{i}",
            default_value=u.LinearColor(0.0, 0.0, 0.0, -10.0),
        )
        rgba = node(mat, "AppendVector", -1480, 380 + i * 240)
        wire(vp, rgba, "A", "")
        wire(vp, rgba, "B", "A")
        pins[f"Hit{i}"] = rgba

    # Main Custom HLSL node
    sh = node(
        mat, "Custom", -820, 80,
        code=hlsl_code,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        desc="ArcaneGlassShield_V1_LOG_CrackFacet4",
    )
    custom_inputs = []
    for k in pins:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", k)
        custom_inputs.append(ci)
    sh.set_editor_property("inputs", custom_inputs)

    custom_outputs = []
    for out_name, out_type in (
        ("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("RoughOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("NormalOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
        ("RefractOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("GlowOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ):
        co = u.CustomOutput()
        co.set_editor_property("output_name", out_name)
        co.set_editor_property("output_type", out_type)
        custom_outputs.append(co)
    sh.set_editor_property("additional_outputs", custom_outputs)

    for k, expr in pins.items():
        wire(expr, sh, k)

    assign(sh, "BASE_COLOR", "return")
    assign(sh, "ROUGHNESS", "RoughOut")
    assign(sh, "NORMAL", "NormalOut")
    assign(sh, "REFRACTION", "RefractOut")
    assign(node(mat, "Constant", -380, -180, r=0.38), "SPECULAR")

    # Soft DepthFade floor contact (prevents harsh ground clipping line)
    fade_dist = node(mat, "ScalarParameter", -600, 360, parameter_name="FloorFadeDistance", default_value=18.0)
    depth_fade = node(mat, "DepthFade", -340, 260, fade_distance_default=18.0)
    wire(sh, depth_fade, "Opacity", "OpacityOut")
    wire(fade_dist, depth_fade, "FadeDistance")
    assign(depth_fade, "OPACITY")

    # Clamped EyeAdaptationInverse guard so emissive looks crisp in both dark caverns and bright daylight
    ea = node(mat, "EyeAdaptation", -620, -20)
    one_c = node(mat, "Constant", -620, -100, r=1.0)
    inv_ea = node(mat, "Divide", -460, -60)
    wire(one_c, inv_ea, "A")
    wire(ea, inv_ea, "B")
    clamp_ea = node(mat, "Clamp", -320, -60, min_default=0.45, max_default=1.75)
    wire(inv_ea, clamp_ea, "")
    em_mul = node(mat, "Multiply", -160, 0)
    wire(sh, em_mul, "A", "GlowOut")
    wire(clamp_ea, em_mul, "B")
    assign(em_mul, "EMISSIVE_COLOR")

    err = MEL.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_ArcaneGlassShield compile error: {err}")
    save_strict(mat, "M_ArcaneGlassShield")
    return mat


def build_knight_instance(master_mat):
    mi = u.load_asset(KNIGHT_MI_PATH) if EAL.does_asset_exist(KNIGHT_MI_PATH) else TOOLS.create_asset(
        KNIGHT_MI_NAME, KNIGHT_FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    if not mi:
        raise RuntimeError(f"Failed creating/loading {KNIGHT_MI_PATH}")

    mi.modify()
    MEL.set_material_instance_parent(mi, master_mat)

    # Pilot palette tuned for Boss 「侵蚀骑士·Анна」 (midnight sapphire + ice-cyan crystal energy)
    vectors = {
        "BaseTint": (0.024, 0.145, 0.420, 1.0),
        "RimTint": (0.280, 0.780, 1.000, 1.0),
        "CausticTint": (0.660, 0.945, 1.000, 1.0),
        "CurtainTint": (0.180, 0.560, 1.000, 1.0),
        "CrackTint": (0.880, 0.975, 1.000, 1.0),
        "FacetTint": (0.460, 0.860, 1.000, 1.0),
    }
    for pname, rgba in vectors.items():
        MEL.set_material_instance_vector_parameter_value(mi, pname, u.LinearColor(*rgba))

    scalars = {
        "WeightLiquid": 1.0,
        "WeightCaustic": 1.0,
        "WeightCurtain": 1.0,
        "WeightAurora": 0.0,
        "WeightCrack": 1.0,
        "WeightFacetGlow": 1.0,
        "IdleOpacityScale": 0.90,
        "EmissiveScale": 1.05,
        "GlassThickness": 0.048,
        "CrackScale": 3.8,
        "FloorFadeDistance": 20.0,
    }
    for pname, val in scalars.items():
        MEL.set_material_instance_scalar_parameter_value(mi, pname, float(val))

    MEL.update_material_instance(mi)
    save_strict(mi, "MI_BlueCrystalKnight_PassiveShield")
    return mi


def main():
    t0 = time.time()
    master = build_master_material()
    knight_mi = build_knight_instance(master)
    receipt = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "hlsl": str(HLSL_PATH),
        "master_material": master.get_path_name(),
        "knight_instance": knight_mi.get_path_name(),
        "runtime_tested": False,
    }
    receipt_path = BATCH_DIR / "arcane_glass_shield_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ARCANE_SHIELD_AUTHOR_COMPLETE {receipt_path}", flush=True)


if __name__ == "__main__":
    main()
