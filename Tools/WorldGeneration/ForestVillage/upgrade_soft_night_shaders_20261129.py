"""Upgrade M_VillageFakeVolumetricCone, M_VillageWarmWindow & M_VillageDistantBeacon with EyeAdaptationInverse
compensation for VillageSoftNightRecal20261129.

Fixes the milky-white fog cone & bright window blowout seen in real 21:06 PIE with UDS Night Auto Exposure:
- M_VillageFakeVolumetricCone: multiplies emissive by lerp(1.0, clamp(EyeAdaptationInverse, 0.08, 4.0), 0.90),
  warmer oil-lantern amber palette, softer top/bottom/Fresnel fades so cones stay whisper-thin translucent mist.
- M_VillageWarmWindow & M_VillageDistantBeacon: adds gentle lerp(1.0, clamp(EyeAdaptationInverse, 0.25, 2.5), 0.65)
  so distant shop windows & halos stay rich warm amber instead of clipping white under night Auto Exposure.

Backs up all three .uasset files with SHA-256 before modifying. Never touches any .umap.
"""
import datetime
import hashlib
import json
import shutil
from pathlib import Path

import unreal as u

CONTENT_ROOT = Path("D:/FPS3D/FPSGAME/Content")
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageSoftNightRecal/Pass20261129")
BEFORE_DIR = BATCH_DIR / "Before/Content/WorldGeneration/TemperateHills/ShopLighting"

CONE_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone"
WINDOW_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageWarmWindow"
BEACON_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageDistantBeacon"

mat_ed = u.MaterialEditingLibrary
lib = u.EditorAssetLibrary


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def pkg_to_disk(pkg: str) -> Path:
    return CONTENT_ROOT / (pkg.replace("/Game/", "", 1) + ".uasset")


def backup_asset(pkg: str) -> dict:
    src = pkg_to_disk(pkg)
    BEFORE_DIR.mkdir(parents=True, exist_ok=True)
    dst = BEFORE_DIR / src.name
    shutil.copy2(src, dst)
    return {"source": str(src), "backup": str(dst), "sha256_before": sha256_file(dst)}


def wire(src, out_pin: str, dst, in_pin: str):
    if not mat_ed.connect_material_expressions(src, out_pin, dst, in_pin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{out_pin} -> {dst.get_name()}.{in_pin}")


def inst_data(mat, idx: int, default: float, x: int, y: int):
    n = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, x, y)
    n.set_editor_property("data_index", idx)
    n.set_editor_property("const_default_value", default)
    return n


def upgrade_cone_material() -> dict:
    binfo = backup_asset(CONE_PKG)
    mat = u.load_asset(CONE_PKG)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed loading {CONE_PKG}")

    mat.modify()
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_OPACITY)
    mat_ed.delete_all_material_expressions(mat)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("enable_tessellation", False)

    uv_node = mat_ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1250, -440)
    normal_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1250, -340)
    world_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1250, -240)
    cam_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1250, -140)

    local_origin = mat_ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1500, -20)
    local_origin.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    center_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -1250, -20)
    center_ws.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    center_ws.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    wire(local_origin, "", center_ws, "")

    depth_fade = mat_ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -1250, 100)
    depth_fade.set_editor_property("fade_distance_default", 110.0)
    depth_fade.set_editor_property("opacity_default", 1.0)

    time_node = mat_ed.create_material_expression(mat, u.MaterialExpressionTime, -1250, 220)
    rand_node = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1250, 320)

    fog_param = mat_ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1250, 420)
    fog_param.set_editor_property("parameter_name", "ConeFogFactor")
    fog_param.set_editor_property("default_value", 0.32)

    strength = inst_data(mat, 0, 0.09, -1250, 540)
    warmth = inst_data(mat, 1, 0.54, -1250, 640)
    soft_pow = inst_data(mat, 2, 2.35, -1250, 740)
    eye_inv = mat_ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -1250, 860)

    hlsl_code = """
float env = ConeFogFactor * Strength;
if (env <= 0.0003)
{
    return float3(0.0, 0.0, 0.0);
}
float3 toCam = CamPos - WorldPos;
float camDist = length(toCam);
float3 viewDir = toCam / max(camDist, 1.0);
float centerDist = length(CamPos - CenterWS);

// High-power grazing Fresnel eliminates solid cone walls from all angles.
float ndv = saturate(abs(dot(normalize(NormalWS), viewDir)));
float edgeFade = pow(ndv, max(SoftPower, 2.0));

// Silky axial envelope: gentle emerge below lantern cap, rapid melt before touching walls or ground.
float v = saturate(UV.y);
float topFade = smoothstep(0.04, 0.26, v);
float botFade = pow(saturate(1.0 - v), 1.95);

// Vanish close up (160-420 cm) so player never walks through mist geometry; fade out cleanly beyond 90-140 m.
float nearFade = smoothstep(160.0, 420.0, centerDist);
float farFade = 1.0 - smoothstep(9000.0, 14000.0, centerDist);

float mistWave = 0.94 + 0.06 * sin(Time * 1.05 + Rand * 6.28318 + v * 2.8 + WorldPos.z * 0.012);

// Rich warm oil-lantern amber (avoids milky white-grey haze under night Auto Exposure).
float3 topCol = lerp(float3(1.0, 0.48, 0.13), float3(1.0, 0.70, 0.30), saturate(Warmth));
float3 tailCol = lerp(float3(0.90, 0.36, 0.09), float3(0.96, 0.54, 0.20), saturate(Warmth));
float3 col = lerp(topCol, tailCol, smoothstep(0.12, 0.92, v));

// EyeAdaptationInverse lock keeps mist veil delicate and translucent at 21:06 midnight & rain.
float expScale = lerp(1.0, clamp(EyeInv.x, 0.08, 4.0), 0.90);
float alpha = edgeFade * topFade * botFade * nearFade * farFade * saturate(DepthFade) * mistWave * env * expScale;
return col * alpha;
""".strip()

    expr = mat_ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, 120)
    expr.set_editor_property("description", "20261129 Soft EyeInv Fake Volumetric Light Cone")
    expr.set_editor_property("desc", "20261129 Soft EyeInv Fake Volumetric Light Cone")
    expr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)

    pins = [
        ("UV", uv_node, ""),
        ("NormalWS", normal_ws, ""),
        ("WorldPos", world_pos, ""),
        ("CamPos", cam_pos, ""),
        ("CenterWS", center_ws, ""),
        ("DepthFade", depth_fade, ""),
        ("Time", time_node, ""),
        ("Rand", rand_node, ""),
        ("ConeFogFactor", fog_param, ""),
        ("Strength", strength, ""),
        ("Warmth", warmth, ""),
        ("SoftPower", soft_pow, ""),
        ("EyeInv", eye_inv, ""),
    ]
    inputs = []
    for pname, _, _ in pins:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        inputs.append(ci)
    expr.set_editor_property("inputs", inputs)
    expr.set_editor_property("code", hlsl_code)
    for pname, src, out_pin in pins:
        wire(src, out_pin, expr, pname)

    if not mat_ed.connect_material_property(expr, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Failed connecting MP_EMISSIVE_COLOR on Cone")

    errors = mat_ed.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Compile errors on {CONE_PKG}: {errors}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Save failed on {CONE_PKG}")

    st = mat_ed.get_statistics(mat)
    binfo["sha256_after"] = sha256_file(pkg_to_disk(CONE_PKG))
    binfo["ps"] = int(st.get_editor_property("num_pixel_shader_instructions"))
    binfo["samplers"] = int(st.get_editor_property("num_samplers"))
    u.log(f"[SOFT-NIGHT-SHADER] Upgraded {CONE_PKG} ps={binfo['ps']} samplers={binfo['samplers']}")
    return binfo


def add_eye_inv_guard(pkg: str, blend: float, min_c: float, max_c: float) -> dict:
    """Wrap existing emissive Custom node output with a gentle EyeAdaptationInverse lerp without altering custom HLSL."""
    binfo = backup_asset(pkg)
    mat = u.load_asset(pkg)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed loading {pkg}")

    mat.modify()
    # Find existing emissive source expression (either Custom node or previous EyeInv multiply wrapper)
    emissive_src = mat_ed.get_material_property_input_node(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    if not emissive_src:
        raise RuntimeError(f"No MP_EMISSIVE_COLOR input found on {pkg}")

    # Remove any prior SoftNightEyeInvGuard node cleanly so script is 100% idempotent
    raw_src = emissive_src
    if isinstance(emissive_src, u.MaterialExpressionCustom) and "SoftNightEyeInvGuard" in str(emissive_src.get_editor_property("description")):
        # Reuse existing guard node in place
        guard = emissive_src
        code = f"return EmissiveIn * lerp(1.0, clamp(EyeInv.x, {min_c:.3f}, {max_c:.3f}), {blend:.3f});"
        guard.set_editor_property("code", code)
    else:
        eye_inv = mat_ed.create_material_expression(mat, u.MaterialExpressionEyeAdaptationInverse, -220, 420)
        guard = mat_ed.create_material_expression(mat, u.MaterialExpressionCustom, -60, 180)
        guard.set_editor_property("description", "SoftNightEyeInvGuard")
        guard.set_editor_property("desc", "SoftNightEyeInvGuard")
        guard.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
        ci_in = u.CustomInput()
        ci_in.set_editor_property("input_name", "EmissiveIn")
        ci_eye = u.CustomInput()
        ci_eye.set_editor_property("input_name", "EyeInv")
        guard.set_editor_property("inputs", [ci_in, ci_eye])
        guard.set_editor_property("code", f"return EmissiveIn * lerp(1.0, clamp(EyeInv.x, {min_c:.3f}, {max_c:.3f}), {blend:.3f});")
        wire(raw_src, "", guard, "EmissiveIn")
        wire(eye_inv, "", guard, "EyeInv")
        if not mat_ed.connect_material_property(guard, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
            raise RuntimeError(f"Failed wiring guard to MP_EMISSIVE_COLOR on {pkg}")

    errors = mat_ed.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Compile errors on {pkg}: {errors}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Save failed on {pkg}")

    st = mat_ed.get_statistics(mat)
    binfo["sha256_after"] = sha256_file(pkg_to_disk(pkg))
    binfo["ps"] = int(st.get_editor_property("num_pixel_shader_instructions"))
    binfo["samplers"] = int(st.get_editor_property("num_samplers"))
    u.log(f"[SOFT-NIGHT-SHADER] Guarded {pkg} blend={blend} ps={binfo['ps']} samplers={binfo['samplers']}")
    return binfo


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    res = {
        "batch": "VillageSoftNightRecal20261129",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "cone": upgrade_cone_material(),
        "window": add_eye_inv_guard(WINDOW_PKG, 0.65, 0.25, 2.50),
        "beacon": add_eye_inv_guard(BEACON_PKG, 0.65, 0.25, 2.50),
    }
    out = BATCH_DIR / "soft-night-shaders-receipt.json"
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"[SOFT-NIGHT-SHADER] COMPLETE receipt={out}")


if __name__ == "__main__":
    main()
