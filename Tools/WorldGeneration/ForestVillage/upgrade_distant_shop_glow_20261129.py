"""Upgrade M_VillageWarmWindow for VillageDistantInteriorLight20261129 (0 samplers, 1 draw call).

Improvements over HillsPerfOpt-R55:
1. Tightens nearFade from (0.88..1.85)*MinFadeCm to (0.85..1.42)*MinFadeCm so there is ZERO
   28m-55m dark hole between Tier-0 interior lights (32m) and Tier-2 emissive windows.
2. Adds ShapeType = 3.0 (Open Shop Arcade / Storefront / Doorway Interior Glow Backdrop):
   - No dark window mullions (pure soft eaves-shaded warm shop interior glow with horizontal
     post-edge feathering and gentle floor/hearth bounce gradient).
3. Keeps 0 texture samplers, BlendMode=BLEND_ADDITIVE, ShadingModel=MSM_UNLIT (~55 PS instructions)
   and backs up the previous M_VillageWarmWindow.uasset with SHA-256 receipt.
"""
import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
BATCH_DIR = Path(os.environ.get(
    "VILLAGE_DISTANT_LIGHT_BATCH",
    "F:/FPSGAMEData/ArtProduction/VillageDistantLight/Pass20261129",
))
BEFORE_CONTENT = BATCH_DIR / "Before" / "Content"
WINDOW_PKG = "/Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageWarmWindow"

lib = u.EditorAssetLibrary
mat_ed = u.MaterialEditingLibrary
tools = u.AssetToolsHelpers.get_asset_tools()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pkg_to_disk(pkg_path: str) -> Path:
    clean = pkg_path.split(".")[0]
    return CONTENT_ROOT / (clean[6:] + ".uasset")


def wire(src, out_pin: str, dst, in_pin: str):
    if not mat_ed.connect_material_expressions(src, out_pin, dst, in_pin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{out_pin} -> {dst.get_name()}.{in_pin}")


def inst_data(mat, idx: int, default: float, x: int, y: int):
    n = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, x, y)
    n.set_editor_property("data_index", idx)
    n.set_editor_property("const_default_value", default)
    return n


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    BEFORE_CONTENT.mkdir(parents=True, exist_ok=True)

    disk_path = pkg_to_disk(WINDOW_PKG)
    backup_dst = BEFORE_CONTENT / disk_path.relative_to(CONTENT_ROOT)
    if disk_path.exists() and not backup_dst.exists():
        backup_dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(disk_path, backup_dst)
    before_sha = sha256_file(backup_dst) if backup_dst.exists() else None

    mat = u.load_asset(WINDOW_PKG)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Missing material {WINDOW_PKG}")

    mat.modify()
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    for old_expr in list(mat_ed.get_material_expressions(mat)):
        mat_ed.delete_material_expression(mat, old_expr)
    mat_ed.delete_all_material_expressions(mat)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("enable_tessellation", False)

    world_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1250, -320)
    cam_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1250, -160)
    local_origin = mat_ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1500, 0)
    local_origin.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))

    center_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -1250, 0)
    center_ws.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    center_ws.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    wire(local_origin, "", center_ws, "")

    cam_to_center = mat_ed.create_material_expression(mat, u.MaterialExpressionSubtract, -920, -140)
    wire(center_ws, "", cam_to_center, "A")
    wire(cam_pos, "", cam_to_center, "B")

    center_offset = mat_ed.create_material_expression(mat, u.MaterialExpressionSubtract, -920, -280)
    wire(world_pos, "", center_offset, "A")
    wire(center_ws, "", center_offset, "B")

    normal_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1250, -60)
    rand_node = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1250, 720)
    time_node = mat_ed.create_material_expression(mat, u.MaterialExpressionTime, -1250, 820)
    night_param = mat_ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1250, 920)
    night_param.set_editor_property("parameter_name", "NightIntensity")
    night_param.set_editor_property("default_value", 1.0)

    shape_type = inst_data(mat, 0, 0.0, -1250, 160)
    warmth = inst_data(mat, 1, 0.62, -1250, 260)
    strength = inst_data(mat, 2, 1.25, -1250, 360)
    min_fade_cm = inst_data(mat, 3, 2700.0, -1250, 460)
    half_width_cm = inst_data(mat, 4, 48.0, -1250, 560)
    half_height_cm = inst_data(mat, 5, 56.0, -1250, 660)

    emissive_code = """
float dist = length(CamToCenter);
float nearFade = smoothstep(MinFadeCm * 0.85, MinFadeCm * 1.42, dist);
float farFade = 1.0 - smoothstep(115000.0, 148000.0, dist);
float env = NightIntensity * nearFade * farFade;
if (env <= 0.0005)
{
    return float3(0.0, 0.0, 0.0);
}
float uAbs = saturate(length(CenterOffset.xy) / max(HalfWidthCm, 1.0));
float v = clamp(CenterOffset.z / max(HalfHeightCm, 1.0), -1.0, 1.0);
float mask = 0.0;
float tracery = 1.0;
float interiorGrad = 1.0;
if (ShapeType > 2.5)
{
    // Open shop doorway / timber arcade / storefront interior glow (no dark window mullions)
    float sideSoft = 1.0 - smoothstep(0.68, 1.0, uAbs);
    float bottomSoft = smoothstep(-1.0, -0.78, v);
    float topEave = 1.0 - smoothstep(0.55, 1.0, v);
    mask = sideSoft * bottomSoft * topEave;
    interiorGrad = lerp(1.15, 0.58, saturate((v + 0.65) * 0.65)) * (1.0 - 0.18 * uAbs * uAbs);
}
else if (ShapeType > 1.5)
{
    float rad = length(float2(uAbs, v));
    mask = 1.0 - smoothstep(0.86, 0.96, rad);
    float ring = smoothstep(0.04, 0.11, abs(rad - 0.50));
    float crossBars = smoothstep(0.04, 0.10, uAbs) * smoothstep(0.04, 0.10, abs(v));
    tracery = lerp(0.28, 1.0, min(ring, crossBars));
    interiorGrad = lerp(1.18, 0.65, saturate((v + 0.5) * 0.72));
}
else if (ShapeType > 0.5)
{
    float archHalfW = (v > 0.12) ? pow(saturate(1.0 - (v - 0.12) / 0.88), 0.72) : 1.0;
    mask = (1.0 - smoothstep(archHalfW - 0.08, archHalfW, uAbs))
        * smoothstep(-1.0, -0.90, v)
        * (1.0 - smoothstep(0.92, 1.0, v));
    float mullion = smoothstep(0.04, 0.11, uAbs);
    float leadH = smoothstep(0.025, 0.075, abs(frac((v + 1.0) * 1.5) - 0.5));
    tracery = lerp(0.30, 1.0, min(mullion, leadH));
    interiorGrad = lerp(1.18, 0.62, saturate((v + 0.5) * 0.72)) * (1.0 - 0.22 * uAbs * uAbs);
}
else
{
    mask = (1.0 - smoothstep(0.88, 0.98, uAbs))
        * smoothstep(-0.98, -0.88, v)
        * (1.0 - smoothstep(0.88, 0.98, v));
    float mullion = smoothstep(0.03, 0.09, uAbs);
    float transom = smoothstep(0.03, 0.09, abs(v - 0.28));
    tracery = lerp(0.25, 1.0, min(mullion, transom));
    interiorGrad = lerp(1.18, 0.62, saturate((v + 0.5) * 0.72)) * (1.0 - 0.22 * uAbs * uAbs);
}
float3 viewDir = normalize(-CamToCenter);
float facing = pow(saturate(abs(dot(normalize(NormalWS), viewDir))), 0.32);
float flicker = 0.95 + 0.05 * sin(Time * 1.9 + Rand * 6.28318);
float distBoost = lerp(1.0, 1.95, smoothstep(8500.0, 75000.0, dist));
float3 warmCol = lerp(float3(1.0, 0.52, 0.16), float3(1.0, 0.84, 0.46), saturate(Warmth));
return warmCol * (Strength * mask * tracery * interiorGrad * facing * flicker * distBoost * env);
""".strip()

    expr = mat_ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, 180)
    expr.set_editor_property("description", "20261129 Warm Window & Open Arcade Emissive")
    expr.set_editor_property("desc", "20261129 Warm Window & Open Arcade Emissive")
    expr.set_editor_property("output_type", u.CustomMaterialOutputType.CMOT_FLOAT3)
    pins = [
        ("CamToCenter", cam_to_center, ""),
        ("CenterOffset", center_offset, ""),
        ("NormalWS", normal_ws, ""),
        ("Time", time_node, ""),
        ("Rand", rand_node, ""),
        ("NightIntensity", night_param, ""),
        ("ShapeType", shape_type, ""),
        ("Warmth", warmth, ""),
        ("Strength", strength, ""),
        ("MinFadeCm", min_fade_cm, ""),
        ("HalfWidthCm", half_width_cm, ""),
        ("HalfHeightCm", half_height_cm, ""),
    ]
    inputs = []
    for pname, _, _ in pins:
        ci = u.CustomInput()
        ci.set_editor_property("input_name", pname)
        inputs.append(ci)
    expr.set_editor_property("inputs", inputs)
    expr.set_editor_property("code", emissive_code)
    for pname, src, out_pin in pins:
        wire(src, out_pin, expr, pname)

    if not mat_ed.connect_material_property(expr, "", u.MaterialProperty.MP_EMISSIVE_COLOR):
        raise RuntimeError("Failed connecting MP_EMISSIVE_COLOR")

    errors = mat_ed.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Compile errors on {WINDOW_PKG}: {errors}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Save failed on {WINDOW_PKG}")

    st = mat_ed.get_statistics(mat)
    stats = {
        "num_pixel_shader_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
        "num_vertex_shader_instructions": int(st.get_editor_property("num_vertex_shader_instructions")),
        "num_samplers": int(st.get_editor_property("num_samplers")),
    }
    if stats["num_samplers"] > 1:
        raise RuntimeError(f"Expected <=1 samplers, got {stats['num_samplers']}")

    receipt = {
        "batch": "VillageDistantInteriorLight20261129",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "package": WINDOW_PKG,
        "before_sha256": before_sha,
        "after_sha256": sha256_file(disk_path),
        "backup_path": str(backup_dst),
        "shader_stats": stats,
    }
    (BATCH_DIR / "shader-upgrade-receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"[DISTANT-LIGHT-SHADER] SAVED {WINDOW_PKG} ps={stats['num_pixel_shader_instructions']} vs={stats['num_vertex_shader_instructions']} samplers={stats['num_samplers']}")


if __name__ == "__main__":
    main()
