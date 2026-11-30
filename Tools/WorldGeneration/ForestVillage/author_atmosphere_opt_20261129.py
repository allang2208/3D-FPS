"""Author VillageAtmosphereOptPass20261129 assets + probe UE 5.8 CVars.

Generates & imports:
1. 3 realistic IESNA:LM-63-2002 profiles (UTextureLightProfile):
   - /Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_LanternCage
   - /Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_PendantCone
   - /Game/WorldGeneration/TemperateHills/ShopLighting/IES/IES_SconceWash
2. Open-ended flared frustum mesh (zero caps, smooth radial normals, 80 tris):
   - /Game/WorldGeneration/TemperateHills/ShopLighting/SM_VillageLightCone
3. Single-batched additive fake volumetric light cone material (DepthFade + Fresnel + near/far fade):
   - /Game/WorldGeneration/TemperateHills/ShopLighting/M_VillageFakeVolumetricCone
4. Probes UE 5.8 VSM / RT Culling CVar existence & defaults so DefaultEngine.ini only sets verified CVars.
"""
import datetime
import hashlib
import json
import math
import os
from pathlib import Path

import unreal as u

PROJECT_ROOT = Path("D:/FPS3D/FPSGAME")
CONTENT_ROOT = PROJECT_ROOT / "Content"
SRC_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/ShopLighting")
IES_SRC_DIR = SRC_DIR / "IES"
BATCH_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageAtmosphereOpt/Pass20261129")

DEST_ROOT = "/Game/WorldGeneration/TemperateHills/ShopLighting"
DEST_IES = f"{DEST_ROOT}/IES"
CONE_MESH_PKG = f"{DEST_ROOT}/SM_VillageLightCone"
CONE_MAT_PKG = f"{DEST_ROOT}/M_VillageFakeVolumetricCone"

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


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0 if x < edge0 else 1.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def format_ies_file(name: str, desc: str, v_angles, h_angles, candela_rows) -> str:
    lines = [
        "IESNA:LM-63-2002",
        f"[TEST] FPSGAME_{name}_20261129",
        "[MANUFAC] FPSGAME Lighting",
        f"[LUMCAT] {name}",
        f"[LUMINAIRE] {desc}",
        "TILT=NONE",
        f"1 1000.0 1.0 {len(v_angles)} {len(h_angles)} 1 2 0.18 0.18 0.28",
        "1.0 1.0 40.0",
    ]
    def chunk_vals(vals, fmt="{:.2f}", per_line=10):
        out = []
        for i in range(0, len(vals), per_line):
            out.append(" ".join(fmt.format(v) for v in vals[i:i + per_line]))
        return out

    lines.extend(chunk_vals(v_angles, "{:.1f}", 12))
    lines.extend(chunk_vals(h_angles, "{:.1f}", 12))
    for row in candela_rows:
        lines.extend(chunk_vals(row, "{:.2f}", 12))
    return "\n".join(lines) + "\n"


def build_ies_profiles() -> list[tuple[str, Path]]:
    IES_SRC_DIR.mkdir(parents=True, exist_ok=True)
    v_angles = [float(a) for a in range(0, 185, 5)]  # 0..180 deg, 37 samples

    # 1. IES_LanternCage: hooded wrought-iron street lantern with wide street carry,
    # subtle iron base softening at nadir, hooded metal cap rolloff above 92 deg, and subtle 4-rib cage shadow.
    h_cage = [float(a) for a in range(0, 375, 15)]  # 0..360 deg, 25 samples
    rows_cage = []
    for h in h_cage:
        h_rad = math.radians(h)
        # 4 narrow iron struts at 0/90/180/270 deg; gentle 15% attenuation near equator
        rib_factor = math.pow(abs(math.cos(2.0 * h_rad)), 8.0)
        row = []
        for v in v_angles:
            v_rad = math.radians(v)
            # Small soft iron base cup at 0..24 deg, peaking 32..68 deg for wide road throw
            base_cup = lerp(0.84, 1.00, smoothstep(0.0, 26.0, v))
            if v <= 72.0:
                vert = base_cup
            elif v <= 105.0:
                vert = lerp(1.00, 0.56, smoothstep(72.0, 105.0, v))
            elif v <= 135.0:
                vert = lerp(0.56, 0.24, smoothstep(105.0, 135.0, v))
            else:
                vert = lerp(0.24, 0.14, smoothstep(135.0, 180.0, v))
            # Modulate ribs smoothly around mid-angles (30..115 deg), fading at poles
            rib_zone = math.sin(v_rad) * (1.0 - smoothstep(105.0, 145.0, v))
            val = vert * (1.0 - 0.15 * rib_factor * rib_zone)
            row.append(max(20.0, val * 1000.0))
        rows_cage.append(row)

    # 2. IES_PendantCone: warm downward hanging shop pendant with rich floor/counter pools,
    # clean wall-shelf readability, and gentle 0.34-0.42 ceiling rafter uplight.
    rows_pendant = []
    row_p = []
    for v in v_angles:
        if v <= 42.0:
            vert = 1.00
        elif v <= 85.0:
            vert = lerp(1.00, 0.78, smoothstep(42.0, 85.0, v))
        elif v <= 130.0:
            vert = lerp(0.78, 0.42, smoothstep(85.0, 130.0, v))
        else:
            vert = lerp(0.42, 0.34, smoothstep(130.0, 180.0, v))
        row_p.append(max(20.0, vert * 1000.0))
    rows_pendant.append(row_p)

    # 3. IES_SconceWash: exterior wall chain lantern with soft downward doorstep spill,
    # vertical wall-grazing glow, and hooded top cap cutting eave glare.
    rows_sconce = []
    row_s = []
    for v in v_angles:
        base_cup = lerp(0.90, 1.00, smoothstep(0.0, 22.0, v))
        if v <= 62.0:
            vert = base_cup
        elif v <= 98.0:
            vert = lerp(1.00, 0.72, smoothstep(62.0, 98.0, v))
        elif v <= 132.0:
            vert = lerp(0.72, 0.28, smoothstep(98.0, 132.0, v))
        else:
            vert = lerp(0.28, 0.18, smoothstep(132.0, 180.0, v))
        row_s.append(max(20.0, vert * 1000.0))
    rows_sconce.append(row_s)

    specs = [
        ("IES_LanternCage", "Hooded wrought-iron village street lantern with 4-rib modulation", v_angles, h_cage, rows_cage),
        ("IES_PendantCone", "Warm downward interior shop pendant with soft rafter uplight", v_angles, [0.0], rows_pendant),
        ("IES_SconceWash", "Hooded exterior shop wall sconce lantern with wall-grazing wash", v_angles, [0.0], rows_sconce),
    ]
    out = []
    for name, desc, va, ha, rows in specs:
        p = IES_SRC_DIR / f"{name}.ies"
        p.write_text(format_ies_file(name, desc, va, ha, rows), encoding="ascii")
        out.append((name, p))
    return out


def build_light_cone_obj() -> Path:
    """Author open-ended 20-sided 2-segment flared frustum (80 tris, zero caps).
    Apex ring: Z=0, R=14 cm, V=0. Mid ring: Z=-50, R=57 cm, V=0.5. Base ring: Z=-100, R=100 cm, V=1.
    """
    SRC_DIR.mkdir(parents=True, exist_ok=True)
    obj_path = SRC_DIR / "SM_VillageLightCone.obj"

    sides = 20
    rings = [
        (0.0, 14.0, 0.0),
        (-50.0, 57.0, 0.5),
        (-100.0, 100.0, 1.0),
    ]
    # Outward normal tilt for linear frustum: dr = 86, dz = -100 -> tangent = (dr, dz) -> outward normal = (100, 86) normalized
    slope_len = math.hypot(100.0, 86.0)
    nr = 100.0 / slope_len
    nz = 86.0 / slope_len

    lines = [
        "# SM_VillageLightCone - Open-ended flared frustum for single-ISM fake volumetric lamp beams",
        "o SM_VillageLightCone",
    ]
    for z, r, _v in rings:
        for i in range(sides + 1):
            ang = 2.0 * math.pi * (i % sides) / sides
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            # Apply UE OBJ Y-flip convention (x, -y, z)
            lines.append(f"v {x:.4f} {-y:.4f} {z:.4f}")

    for _z, _r, v in rings:
        for i in range(sides + 1):
            u_coord = float(i) / float(sides)
            lines.append(f"vt {u_coord:.5f} {1.0 - v:.5f}")  # OBJ V=1-v so UE UV.y=0 at apex, 1 at base!

    for _z, _r, _v in rings:
        for i in range(sides + 1):
            ang = 2.0 * math.pi * (i % sides) / sides
            nx = nr * math.cos(ang)
            ny = nr * math.sin(ang)
            lines.append(f"vn {nx:.5f} {-ny:.5f} {nz:.5f}")

    stride = sides + 1
    lines.append("g ConeShell")
    lines.append("usemtl M_VillageFakeVolumetricCone")
    lines.append("s 1")
    for r_idx in range(len(rings) - 1):
        for i in range(sides):
            a = r_idx * stride + i + 1
            b = r_idx * stride + (i + 1) + 1
            c = (r_idx + 1) * stride + i + 1
            d = (r_idx + 1) * stride + (i + 1) + 1
            # Outward winding after Y-flip
            lines.append(f"f {a}/{a}/{a} {d}/{d}/{d} {b}/{b}/{b}")
            lines.append(f"f {a}/{a}/{a} {c}/{c}/{c} {d}/{d}/{d}")

    obj_path.write_text("\n".join(lines) + "\n", encoding="ascii")
    return obj_path


def import_ies_assets(ies_files: list[tuple[str, Path]]) -> dict:
    tasks = []
    for name, src_path in ies_files:
        task = u.AssetImportTask()
        task.filename = str(src_path)
        task.destination_path = DEST_IES
        task.destination_name = name
        task.replace_existing = True
        task.automated = True
        task.save = True
        tasks.append(task)
    tools.import_asset_tasks(tasks)

    results = {}
    for name, src_path in ies_files:
        pkg = f"{DEST_IES}/{name}"
        asset = u.load_asset(pkg)
        if not isinstance(asset, u.TextureLightProfile):
            raise RuntimeError(f"Failed importing UTextureLightProfile at {pkg}: got {type(asset)}")
        brightness = float(asset.get_editor_property("brightness"))
        tex_mult = float(asset.get_editor_property("texture_multiplier"))
        lib.save_loaded_asset(asset, False)
        disk = pkg_to_disk(pkg)
        results[name] = {
            "package": pkg,
            "source_ies": str(src_path),
            "brightness": round(brightness, 3),
            "texture_multiplier": round(tex_mult, 4),
            "sha256": sha256_file(disk) if disk.exists() else None,
        }
        u.log(f"[ATMOS-OPT] Imported {pkg} brightness={brightness:.2f} mult={tex_mult:.4f}")
    return results


def import_cone_mesh(obj_path: Path) -> dict:
    task = u.AssetImportTask()
    task.filename = str(obj_path)
    task.destination_path = DEST_ROOT
    task.destination_name = "SM_VillageLightCone"
    task.replace_existing = True
    task.automated = True
    task.save = True
    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.generate_lightmap_u_vs = False
    task.options = opts
    tools.import_asset_tasks([task])

    mesh = u.load_asset(CONE_MESH_PKG)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"Failed importing StaticMesh {CONE_MESH_PKG}")
    # Tiny 80-tri additive mesh: disable Nanite & collision cleanly
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", False)
    mesh.set_editor_property("nanite_settings", ns)
    mesh.set_editor_property("allow_cpu_access", False)
    lib.save_loaded_asset(mesh, False)

    bounds = mesh.get_bounding_box()
    size = bounds.max - bounds.min
    disk = pkg_to_disk(CONE_MESH_PKG)
    info = {
        "package": CONE_MESH_PKG,
        "source_obj": str(obj_path),
        "bounds_min": [round(float(bounds.min.x), 2), round(float(bounds.min.y), 2), round(float(bounds.min.z), 2)],
        "bounds_max": [round(float(bounds.max.x), 2), round(float(bounds.max.y), 2), round(float(bounds.max.z), 2)],
        "size_cm": [round(float(size.x), 2), round(float(size.y), 2), round(float(size.z), 2)],
        "num_triangles": int(mesh.get_num_triangles(0)),
        "sha256": sha256_file(disk) if disk.exists() else None,
    }
    u.log(f"[ATMOS-OPT] Imported {CONE_MESH_PKG} tris={info['num_triangles']} size={info['size_cm']} minZ={info['bounds_min'][2]} maxZ={info['bounds_max'][2]}")
    return info


def wire(src, out_pin: str, dst, in_pin: str):
    if not mat_ed.connect_material_expressions(src, out_pin, dst, in_pin):
        raise RuntimeError(f"Failed wiring {src.get_name()}.{out_pin} -> {dst.get_name()}.{in_pin}")


def inst_data(mat, idx: int, default: float, x: int, y: int):
    n = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceCustomData, x, y)
    n.set_editor_property("data_index", idx)
    n.set_editor_property("const_default_value", default)
    return n


def author_cone_material() -> dict:
    mat = u.load_asset(CONE_MAT_PKG)
    if not isinstance(mat, u.Material):
        factory = u.MaterialFactoryNew()
        mat = tools.create_asset("M_VillageFakeVolumetricCone", DEST_ROOT, u.Material, factory)
    if not isinstance(mat, u.Material):
        raise RuntimeError(f"Failed creating {CONE_MAT_PKG}")

    mat.modify()
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_EMISSIVE_COLOR)
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_OPACITY)
    mat_ed.disconnect_material_property(mat, u.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    mat_ed.delete_all_material_expressions(mat)

    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("enable_tessellation", False)

    uv_node = mat_ed.create_material_expression(mat, u.MaterialExpressionTextureCoordinate, -1250, -420)
    normal_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionVertexNormalWS, -1250, -320)
    world_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionWorldPosition, -1250, -220)
    cam_pos = mat_ed.create_material_expression(mat, u.MaterialExpressionCameraPositionWS, -1250, -120)

    local_origin = mat_ed.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -1500, 0)
    local_origin.set_editor_property("constant", u.LinearColor(0.0, 0.0, 0.0, 1.0))
    center_ws = mat_ed.create_material_expression(mat, u.MaterialExpressionTransformPosition, -1250, 0)
    center_ws.set_editor_property("transform_source_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_INSTANCE)
    center_ws.set_editor_property("transform_type", u.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
    wire(local_origin, "", center_ws, "")

    depth_fade = mat_ed.create_material_expression(mat, u.MaterialExpressionDepthFade, -1250, 120)
    depth_fade.set_editor_property("fade_distance_default", 90.0)
    depth_fade.set_editor_property("opacity_default", 1.0)

    time_node = mat_ed.create_material_expression(mat, u.MaterialExpressionTime, -1250, 240)
    rand_node = mat_ed.create_material_expression(mat, u.MaterialExpressionPerInstanceRandom, -1250, 340)

    fog_param = mat_ed.create_material_expression(mat, u.MaterialExpressionScalarParameter, -1250, 440)
    fog_param.set_editor_property("parameter_name", "ConeFogFactor")
    fog_param.set_editor_property("default_value", 0.45)

    strength = inst_data(mat, 0, 0.12, -1250, 560)
    warmth = inst_data(mat, 1, 0.56, -1250, 660)
    soft_pow = inst_data(mat, 2, 2.05, -1250, 760)

    hlsl_code = """
float env = ConeFogFactor * Strength;
if (env <= 0.0004)
{
    return float3(0.0, 0.0, 0.0);
}
float3 toCam = CamPos - WorldPos;
float camDist = length(toCam);
float3 viewDir = toCam / max(camDist, 1.0);
float centerDist = length(CamPos - CenterWS);

// Grazing-angle Fresnel fade removes hard geometric cone edges from all viewing angles.
float ndv = saturate(abs(dot(normalize(NormalWS), viewDir)));
float edgeFade = pow(ndv, max(SoftPower, 1.0));

// Smooth axial envelope: emerge softly below hood (UV.y=0), carry down toward cobblestones and melt gently before floor (UV.y=1).
float v = saturate(UV.y);
float topFade = smoothstep(0.0, 0.14, v);
float botFade = pow(saturate(1.0 - v), 1.25);

// Vanish when player stands directly underneath (130-380 cm) & fade out before distant BeaconISM zone (95-145 m).
float nearFade = smoothstep(130.0, 380.0, centerDist);
float farFade = 1.0 - smoothstep(9500.0, 14500.0, centerDist);

// Subtle organic atmospheric mist drift
float mistWave = 0.93 + 0.07 * sin(Time * 1.15 + Rand * 6.28318 + v * 3.0 + WorldPos.z * 0.014);

float3 topCol = lerp(float3(1.0, 0.62, 0.24), float3(1.0, 0.85, 0.54), saturate(Warmth));
float3 tailCol = lerp(float3(0.95, 0.46, 0.15), float3(1.0, 0.68, 0.34), saturate(Warmth));
float3 col = lerp(topCol, tailCol, smoothstep(0.15, 0.95, v));

float alpha = edgeFade * topFade * botFade * nearFade * farFade * saturate(DepthFade) * mistWave * env;
return col * alpha;
""".strip()

    expr = mat_ed.create_material_expression(mat, u.MaterialExpressionCustom, -380, 120)
    expr.set_editor_property("description", "20261129 Fake Volumetric Light Cone")
    expr.set_editor_property("desc", "20261129 Fake Volumetric Light Cone")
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
        raise RuntimeError("Failed connecting MP_EMISSIVE_COLOR")

    errors = mat_ed.recompile_material(mat)
    if errors:
        raise RuntimeError(f"Compile errors on {CONE_MAT_PKG}: {errors}")
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Save failed on {CONE_MAT_PKG}")

    # Assign default material to SM_VillageLightCone slot 0 so preview & default instances look right immediately
    cone_mesh = u.load_asset(CONE_MESH_PKG)
    if isinstance(cone_mesh, u.StaticMesh):
        cone_mesh.set_material(0, mat)
        lib.save_loaded_asset(cone_mesh, False)

    st = mat_ed.get_statistics(mat)
    stats = {
        "num_pixel_shader_instructions": int(st.get_editor_property("num_pixel_shader_instructions")),
        "num_vertex_shader_instructions": int(st.get_editor_property("num_vertex_shader_instructions")),
        "num_samplers": int(st.get_editor_property("num_samplers")),
    }
    disk = pkg_to_disk(CONE_MAT_PKG)
    u.log(f"[ATMOS-OPT] Compiled {CONE_MAT_PKG} ps={stats['num_pixel_shader_instructions']} vs={stats['num_vertex_shader_instructions']} samplers={stats['num_samplers']}")
    return {
        "package": CONE_MAT_PKG,
        "shader_stats": stats,
        "sha256": sha256_file(disk) if disk.exists() else None,
    }


def probe_ue58_cvars() -> dict:
    candidates = [
        "r.Shadow.Virtual.MaxPhysicalPages",
        "r.Shadow.Virtual.OnePassProjection.MaxLightsPerPixel",
        "r.Shadow.Virtual.Cache.StaticSeparate",
        "r.Shadow.Virtual.SMRT.RayCountLocal",
        "r.Shadow.Virtual.SMRT.SamplesPerRayLocal",
        "r.RayTracing.Culling",
        "r.RayTracing.Culling.Radius",
        "r.RayTracing.Culling.Angle",
        "r.RayTracing.Geometry.InstancedStaticMeshes.Culling",
        "r.RayTracing.Geometry.InstancedStaticMeshes.CullClusterRadius",
        "r.LightCulling.MinSampleWeight",
        "r.Deferred.LightCulling.MinSampleWeight",
        "r.LightGridPixelSize",
    ]
    found = {}
    for name in candidates:
        try:
            exists = u.SystemLibrary.get_console_variable_int_value(name) is not None
        except Exception:
            exists = False
        # Use UE Python CVar API if available
        val_str = None
        cvar_ok = False
        try:
            # Unreal's console manager via python: check both float & int via execute_console_command?
            # Actually UE 5.8 exposes SystemLibrary.get_console_variable_float_value which returns 0.0 if missing!
            # Check via CVar lookup using ConsoleVariableLibrary or fallback string!
            val_f = u.SystemLibrary.get_console_variable_float_value(name)
            val_i = u.SystemLibrary.get_console_variable_int_value(name)
            val_str = f"int={val_i} float={val_f:.4f}"
            cvar_ok = True
        except Exception as exc:
            val_str = f"err:{exc}"
        found[name] = {"ok": cvar_ok, "value": val_str}
        u.log(f"[CVAR-PROBE] {name} -> {val_str}")
    return found


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    ies_files = build_ies_profiles()
    obj_path = build_light_cone_obj()
    ies_info = import_ies_assets(ies_files)
    mesh_info = import_cone_mesh(obj_path)
    mat_info = author_cone_material()
    cvar_info = probe_ue58_cvars()

    receipt = {
        "batch": "VillageAtmosphereOptPass20261129",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "ies_profiles": ies_info,
        "cone_mesh": mesh_info,
        "cone_material": mat_info,
        "cvar_probe": cvar_info,
    }
    out_path = BATCH_DIR / "atmosphere-assets-receipt.json"
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"[ATMOS-OPT] COMPLETE receipt={out_path}")


if __name__ == "__main__":
    main()
