"""Headless UE 5.8 authoring script for:
  1. /Game/Monsters/ScorchedFireMage/Materials/MI_ScorchedFireMage_PassiveShield
     (MaterialInstanceConstant parented to shared V3 /Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield)
  2. /Game/Monsters/DrownedNun/Materials/M_DN_Ward
     (Upgraded in-place Hydro-Glass Fusion shader combining original Clearwater/DrownedNun water film,
      activation rise, and 4-slot radial bullet ripples with V3 L+O+G caustics/curtain, center-view
      readability window, #2/#3/#4 hydro-pressure cracks/thickness offset/gleaming facets & break separation).
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import unreal as u

SCRIPT_DIR = Path(__file__).resolve().parent
NUN_HLSL_PATH = SCRIPT_DIR / "drowned_nun_ward_v2.ush"
BATCH_DIR = Path(os.environ.get("SHIELD_BATCH", r"F:\FPSGAMEData\ArtProduction\VFX\ArcaneGlassShield\V1_20261223"))
BATCH_DIR.mkdir(parents=True, exist_ok=True)

MASTER_PATH = "/Game/Monsters/MineZombies/SharedVFX/M_ArcaneGlassShield"
PAVEL_FOLDER = "/Game/Monsters/ScorchedFireMage/Materials"
PAVEL_MI_NAME = "MI_ScorchedFireMage_PassiveShield"
PAVEL_MI_PATH = f"{PAVEL_FOLDER}/{PAVEL_MI_NAME}"

NUN_FOLDER = "/Game/Monsters/DrownedNun/Materials"
NUN_MAT_NAME = "M_DN_Ward"
NUN_MAT_PATH = f"{NUN_FOLDER}/{NUN_MAT_NAME}"
NUN_DROP_NAME = "M_DN_WardDroplet"
NUN_DROP_PATH = f"{NUN_FOLDER}/{NUN_DROP_NAME}"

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
    u.log_warning(f"[PavelAndNunShield][SAVED] {label} -> {asset.get_path_name()}")


def build_pavel_instance():
    master = u.load_asset(MASTER_PATH)
    if not master:
        raise RuntimeError(f"Missing shared master material: {MASTER_PATH}")

    mi = u.load_asset(PAVEL_MI_PATH) if EAL.does_asset_exist(PAVEL_MI_PATH) else TOOLS.create_asset(
        PAVEL_MI_NAME, PAVEL_FOLDER, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew()
    )
    if not mi:
        raise RuntimeError(f"Failed creating/loading {PAVEL_MI_PATH}")

    mi.modify()
    MEL.set_material_instance_parent(mi, master)

    # Midnight-cobalt sapphire crystal palette matching Pavel's blue-crystal corruption & 76-line punch VFX
    vectors = {
        "BaseTint": (0.022, 0.132, 0.410, 1.0),
        "RimTint": (0.255, 0.745, 1.000, 1.0),
        "CausticTint": (0.640, 0.935, 1.000, 1.0),
        "CurtainTint": (0.180, 0.530, 1.000, 1.0),
        "CrackTint": (0.880, 0.975, 1.000, 1.0),
        "FacetTint": (0.450, 0.840, 1.000, 1.0),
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
    save_strict(mi, "MI_ScorchedFireMage_PassiveShield")
    return mi


def build_drowned_nun_ward_v2():
    if not NUN_HLSL_PATH.is_file():
        raise RuntimeError(f"Missing HLSL: {NUN_HLSL_PATH}")
    hlsl_code = NUN_HLSL_PATH.read_text(encoding="utf-8")

    mat = u.load_asset(NUN_MAT_PATH) if EAL.does_asset_exist(NUN_MAT_PATH) else TOOLS.create_asset(
        NUN_MAT_NAME, NUN_FOLDER, u.Material, u.MaterialFactoryNew()
    )
    if not mat:
        raise RuntimeError(f"Failed creating/loading {NUN_MAT_PATH}")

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

    world_pos = node(
        mat, "WorldPosition", -1800, -640,
        world_position_shader_offset=u.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS,
    )
    local_pos = node(
        mat, "TransformPosition", -1380, -640,
        transform_source_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD,
        transform_type=u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE,
    )
    wire(world_pos, local_pos, "")

    pins = {
        "LocalPoint": local_pos,
        "NormalWS": node(mat, "VertexNormalWS", -1380, -460),
        "Camera": node(mat, "CameraVectorWS", -1380, -320),
        "Age": node(mat, "ScalarParameter", -1380, -180, parameter_name="WardAge", default_value=1.0),
        "WardLifeSec": node(mat, "ScalarParameter", -1380, -90, parameter_name="WardLifeSec", default_value=5.0),
        "WardRatio": node(mat, "ScalarParameter", -1380, 0, parameter_name="WardRatio", default_value=1.0),
        "DamageRatio": node(mat, "ScalarParameter", -1380, 90, parameter_name="DamageRatio", default_value=0.0),
        "BreakFlash": node(mat, "ScalarParameter", -1380, 180, parameter_name="BreakFlash", default_value=0.0),
    }

    for i in range(4):
        vp = node(
            mat, "VectorParameter", -1800, 320 + i * 240,
            parameter_name=f"Ripple{i}",
            default_value=u.LinearColor(0.0, 0.0, 0.0, -10.0),
        )
        rgba = node(mat, "AppendVector", -1380, 340 + i * 240)
        wire(vp, rgba, "A", "")
        wire(vp, rgba, "B", "A")
        pins[f"Hit{i}"] = rgba

    sh = node(
        mat, "Custom", -780, 60,
        code=hlsl_code,
        output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,
        desc="DN_HydroGlassWard_V2_Clearwater_LOG_Crack4",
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
    assign(node(mat, "Constant", -380, -180, r=0.32), "SPECULAR")

    # Soft DepthFade floor contact
    fade_dist = node(mat, "ScalarParameter", -600, 340, parameter_name="FloorFadeDistance", default_value=18.0)
    depth_fade = node(mat, "DepthFade", -340, 240, fade_distance_default=18.0)
    wire(sh, depth_fade, "Opacity", "OpacityOut")
    wire(fade_dist, depth_fade, "FadeDistance")
    assign(depth_fade, "OPACITY")

    # Clamped EyeAdaptationInverse guard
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
        raise RuntimeError(f"M_DN_Ward compile error: {err}")
    save_strict(mat, "M_DN_Ward")
    return mat


def build_drowned_nun_droplet_material():
    """Glossy Clearwater hydro-crystal shard material for DrownedNun WardSplashISM (ISM-enabled)."""
    mat = u.load_asset(NUN_DROP_PATH) if EAL.does_asset_exist(NUN_DROP_PATH) else TOOLS.create_asset(
        NUN_DROP_NAME, NUN_FOLDER, u.Material, u.MaterialFactoryNew()
    )
    if not mat:
        raise RuntimeError(f"Failed creating/loading {NUN_DROP_PATH}")

    mat.modify()
    MEL.delete_all_material_expressions(mat)
    for prop, val in dict(
        blend_mode=u.BlendMode.BLEND_TRANSLUCENT,
        shading_model=u.MaterialShadingModel.MSM_DEFAULT_LIT,
        two_sided=False,
        used_with_instanced_static_meshes=True,
        used_with_nanite=False,
        tangent_space_normal=False,
        translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING,
        refraction_method=u.RefractionMode.RM_PIXEL_NORMAL_OFFSET,
    ).items():
        mat.set_editor_property(prop, val)

    nrm = node(mat, "VertexNormalWS", -920, -240)
    cam = node(mat, "CameraVectorWS", -920, -100)
    code = r"""
float3 N = normalize(NormalWS.xyz);
float3 V = normalize(Camera.xyz);
float ndv = saturate(abs(dot(N, V)));
float fr = pow(1.0 - ndv, 2.4);
float3 refl = reflect(-V, N);
float sp = pow(saturate(dot(refl, normalize(float3(0.42, -0.51, 0.75)))), 42.0);
float3 deepTeal = float3(0.025, 0.220, 0.255);
float3 aqua = float3(0.320, 0.860, 0.920);
float3 pearl = float3(0.860, 0.975, 0.990);
OpacityOut = clamp(0.42 + 0.46 * fr + 0.24 * sp, 0.35, 0.92);
RoughOut = 0.055;
RefractOut = 1.0 + 0.045 * (0.4 + 0.6 * fr);
GlowOut = aqua * (0.28 + 0.72 * fr) + pearl * (0.95 * sp + 0.42 * pow(fr, 2.0));
return lerp(deepTeal, pearl, saturate(0.38 * fr + 0.55 * sp));
"""
    sh = node(mat, "Custom", -580, -120, code=code, output_type=u.CustomMaterialOutputType.CMOT_FLOAT3, desc="DN_WardDroplet_Clearwater")
    ins = []
    for k in ("NormalWS", "Camera"):
        ci = u.CustomInput(); ci.set_editor_property("input_name", k); ins.append(ci)
    sh.set_editor_property("inputs", ins)
    outs = []
    for onm, otype in (
        ("OpacityOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("RoughOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("RefractOut", u.CustomMaterialOutputType.CMOT_FLOAT1),
        ("GlowOut", u.CustomMaterialOutputType.CMOT_FLOAT3),
    ):
        co = u.CustomOutput(); co.set_editor_property("output_name", onm); co.set_editor_property("output_type", otype); outs.append(co)
    sh.set_editor_property("additional_outputs", outs)
    wire(nrm, sh, "NormalWS")
    wire(cam, sh, "Camera")
    assign(sh, "BASE_COLOR", "return")
    assign(sh, "OPACITY", "OpacityOut")
    assign(sh, "ROUGHNESS", "RoughOut")
    assign(sh, "REFRACTION", "RefractOut")
    assign(node(mat, "Constant", -320, -220, r=0.45), "SPECULAR")

    ea = node(mat, "EyeAdaptation", -520, 120)
    one_c = node(mat, "Constant", -520, 40, r=1.0)
    inv_ea = node(mat, "Divide", -380, 80)
    wire(one_c, inv_ea, "A"); wire(ea, inv_ea, "B")
    clamp_ea = node(mat, "Clamp", -250, 80, min_default=0.45, max_default=1.75)
    wire(inv_ea, clamp_ea, "")
    em_mul = node(mat, "Multiply", -120, 40)
    wire(sh, em_mul, "A", "GlowOut"); wire(clamp_ea, em_mul, "B")
    assign(em_mul, "EMISSIVE_COLOR")

    err = MEL.recompile_material(mat)
    if err:
        raise RuntimeError(f"M_DN_WardDroplet compile error: {err}")
    save_strict(mat, "M_DN_WardDroplet")
    return mat


def main():
    t0 = time.time()
    pavel_mi = build_pavel_instance()
    nun_mat = build_drowned_nun_ward_v2()
    nun_drop = build_drowned_nun_droplet_material()
    receipt = {
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "pavel_instance": pavel_mi.get_path_name(),
        "drowned_nun_ward": nun_mat.get_path_name(),
        "drowned_nun_droplet": nun_drop.get_path_name(),
        "drowned_nun_hlsl": str(NUN_HLSL_PATH),
    }
    receipt_path = BATCH_DIR / "pavel_and_nun_shields_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"PAVEL_NUN_SHIELD_AUTHOR_COMPLETE {receipt_path}", flush=True)


if __name__ == "__main__":
    main()
