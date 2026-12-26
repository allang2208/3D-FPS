"""UE 5.8 Headless Importer for 6 Photoreal Tailoring Fabric Bolts.

Imports into `/Game/Items/TailoringFabrics20261225/{Textures,Materials,Meshes}` (F:/FPSGAMEData/Content/...):
  - 18 PBR 1K textures (BaseColor sRGB TC_DEFAULT, ORM linear TC_MASKS, NormalGL linear TC_NORMALMAP + flip_green_channel=True, NeverStream=False)
  - 1 shared SM6 Opaque master material `M_TailorFabricBolt_Master` + 6 lightweight Material Instances `MI_TailorFabricBolt_*` (zero duplicate shader compilation)
  - 6 StaticMeshes `SM_TailorFabric_{Linen,Canvas,Leather,Wool,Runesilk,Starweave}` with 3 authored LODs (100%/36%/14% @ screen sizes 1.0/0.22/0.08),
    simple convex collision (NDOP10_Z), MikkTSpace tangents, Non-Nanite (small Movable pickup preserves 640 MiB Nanite pool)
  - Writes SHA-256 import receipt to `F:/FPSGAMEData/ArtProduction/TailoringFabrics20261225/ue_import_receipt.json`

Run via:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" D:/FPS3D/FPSGAME/FPSGAME.uproject ^
    -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/TailoringFabrics20261225/import_tailoring_fabrics_ue.py ^
    -unattended -nop4 -nosplash -nosound -NullRHI
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/TailoringFabrics20261225")
PROD_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/TailoringFabrics20261225")
PROD_ROOT.mkdir(parents=True, exist_ok=True)

DEST_BASE = "/Game/Items/TailoringFabrics20261225"
TEX_DIR = f"{DEST_BASE}/Textures"
MAT_DIR = f"{DEST_BASE}/Materials"
MESH_DIR = f"{DEST_BASE}/Meshes"

u.load_module("StaticMeshEditor")
E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.EditorStaticMeshLibrary

for d in (DEST_BASE, TEX_DIR, MAT_DIR, MESH_DIR):
    if not E.does_directory_exist(d):
        E.make_directory(d)


def sha256_file(fp: Path) -> str:
    return hashlib.sha256(fp.read_bytes()).hexdigest()


def persist(asset):
    if not asset or not E.save_loaded_asset(asset, False):
        raise RuntimeError(f"Failed saving asset: {asset}")


def safe_clear_material_expressions(mat):
    """UE 5.8 safe expression clear: snapshot list before deleting so no stale expression survives."""
    exprs = list(L.get_material_expressions(mat))
    for ex in exprs:
        L.delete_material_expression(mat, ex)
    rem = list(L.get_material_expressions(mat))
    if rem:
        L.delete_all_material_expressions(mat)
        rem = list(L.get_material_expressions(mat))
    if rem:
        raise RuntimeError(f"Failed to clear material expressions on {mat.get_path_name()}: {len(rem)} left")


def import_tex(fp: Path, dest_name: str, channel: str):
    if not fp.is_file():
        raise FileNotFoundError(f"Missing texture: {fp}")
    asset_path = f"{TEX_DIR}/{dest_name}"
    task = u.AssetImportTask()
    task.filename = str(fp)
    task.destination_path = TEX_DIR
    task.destination_name = dest_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    A.import_asset_tasks([task])
    tex = E.load_asset(asset_path)
    if not tex:
        raise RuntimeError(f"Texture import failed: {asset_path}")

    comp = {
        "BaseColor": u.TextureCompressionSettings.TC_DEFAULT,
        "NormalGL": u.TextureCompressionSettings.TC_NORMALMAP,
        "ORM": u.TextureCompressionSettings.TC_MASKS,
    }[channel]
    tex.set_editor_property("srgb", channel == "BaseColor")
    tex.set_editor_property("flip_green_channel", channel == "NormalGL")
    tex.set_editor_property("compression_no_alpha", True)
    tex.set_editor_property("compression_settings", comp)
    tex.set_editor_property("never_stream", False)
    tex.set_editor_property("max_texture_size", 1024)
    if hasattr(u.TextureMipGenSettings, "TMGS_SHARPEN1"):
        tex.set_editor_property("mip_gen_settings", u.TextureMipGenSettings.TMGS_SHARPEN1)
    E.set_metadata_tag(tex, "TailoringFabricsSHA", sha256_file(fp))
    persist(tex)
    return tex


def build_master_mat(mat_name: str, default_maps: dict):
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    mat = mat or A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Master material create failed: {pkg}")

    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("use_material_attributes", False)
    usage_fn = getattr(L, "set_base_material_usage", L.set_material_usage)
    usage_fn(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    usage_fn(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

    safe_clear_material_expressions(mat)

    for idx, (ch, sampler_type) in enumerate((
        ("BaseColor", u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("ORM", u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("NormalGL", u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
    )):
        node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -380, idx * 240)
        node.set_editor_property("parameter_name", ch)
        node.set_editor_property("texture", default_maps[ch])
        node.set_editor_property("sampler_type", sampler_type)
        if ch == "BaseColor":
            L.connect_material_property(node, "RGB", u.MaterialProperty.MP_BASE_COLOR)
        elif ch == "ORM":
            L.connect_material_property(node, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
            L.connect_material_property(node, "G", u.MaterialProperty.MP_ROUGHNESS)
            L.connect_material_property(node, "B", u.MaterialProperty.MP_METALLIC)
        elif ch == "NormalGL":
            L.connect_material_property(node, "RGB", u.MaterialProperty.MP_NORMAL)

    spec = L.create_material_expression(mat, u.MaterialExpressionScalarParameter, -180, -120)
    spec.set_editor_property("parameter_name", "Specular")
    spec.set_editor_property("default_value", 0.36)
    L.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Master material compile failed for {pkg}: {errs}")
    persist(mat)
    return mat


def build_fabric_mic(key: str, master_mat, maps: dict, spec_val: float):
    mi_name = f"MI_{key}"
    pkg = f"{MAT_DIR}/{mi_name}"
    mi = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    mi = mi or A.create_asset(mi_name, MAT_DIR, u.MaterialInstanceConstant, u.MaterialInstanceConstantFactoryNew())
    if not mi:
        raise RuntimeError(f"MIC create failed: {pkg}")

    L.set_material_instance_parent(mi, master_mat)
    L.set_material_instance_texture_parameter_value(mi, "BaseColor", maps["BaseColor"])
    L.set_material_instance_texture_parameter_value(mi, "ORM", maps["ORM"])
    L.set_material_instance_texture_parameter_value(mi, "NormalGL", maps["NormalGL"])
    L.set_material_instance_scalar_parameter_value(mi, "Specular", float(spec_val))
    L.update_material_instance(mi)
    persist(mi)
    return mi


def import_static_mesh_with_lods(sm_name: str, mat):
    lod0_fp = SRC_ROOT / "Export" / f"{sm_name}.fbx"
    lod1_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD1.fbx"
    lod2_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD2.fbx"
    if not lod0_fp.is_file():
        raise FileNotFoundError(f"Missing FBX: {lod0_fp}")

    lod_screens = [1.0, 0.22, 0.08]
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.automated_import_should_detect_type = False
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.convert_scene = True
    sm_data.convert_scene_unit = True
    sm_data.transform_vertex_to_absolute = True
    sm_data.generate_lightmap_u_vs = False
    sm_data.auto_generate_collision = False
    sm_data.remove_degenerates = True
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS

    task = u.AssetImportTask()
    task.filename = str(lod0_fp)
    task.destination_path = MESH_DIR
    task.destination_name = sm_name
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.options = opts
    A.import_asset_tasks([task])

    pkg = f"{MESH_DIR}/{sm_name}"
    mesh = E.load_asset(pkg)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {pkg}")

    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, mat)

    if ST is not None:
        lod_imported = False
        if hasattr(ST, "import_lod") and lod1_fp.is_file() and lod2_fp.is_file():
            r1 = ST.import_lod(mesh, 1, str(lod1_fp))
            r2 = ST.import_lod(mesh, 2, str(lod2_fp))
            lod_imported = (r1 >= 1 and r2 >= 2)
        if not lod_imported and hasattr(ST, "set_lods"):
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = False
            lod_opts.reduction_settings = [
                u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00),
                u.StaticMeshReductionSettings(percent_triangles=0.36, screen_size=0.22),
                u.StaticMeshReductionSettings(percent_triangles=0.14, screen_size=0.08),
            ]
            ST.set_lods(mesh, lod_opts)

        cur_lods = int(ST.get_lod_count(mesh)) if hasattr(ST, "get_lod_count") else 1
        for li in range(cur_lods):
            bs = ST.get_lod_build_settings(mesh, li)
            bs.recompute_normals = False
            bs.recompute_tangents = True
            bs.use_mikk_t_space = True
            bs.use_full_precision_u_vs = True
            bs.use_high_precision_tangent_basis = True
            bs.generate_lightmap_u_vs = False
            bs.remove_degenerates = True
            ST.set_lod_build_settings(mesh, li, bs)

        # Keep small Movable pickup props Non-Nanite to protect the 640 MiB Nanite pool
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        if hasattr(ST, "set_nanite_settings"):
            ST.set_nanite_settings(mesh, ns, True)
        else:
            mesh.set_editor_property("nanite_settings", ns)

        shape_enum = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType)
        ST.remove_collisions(mesh)
        try:
            ST.add_simple_collisions(mesh, shape_enum.NDOP10_Z)
        except Exception:
            ST.add_simple_collisions(mesh, shape_enum.BOX)

        if hasattr(ST, "set_lod_screen_sizes"):
            ok_scr = ST.set_lod_screen_sizes(mesh, list(lod_screens))
            if not ok_scr:
                raise RuntimeError(f"Failed setting LOD screen sizes on {sm_name}")

    persist(mesh)
    lod_count = int(ST.get_lod_count(mesh)) if ST and hasattr(ST, "get_lod_count") else 1
    lod_tris = [int(mesh.get_num_triangles(i)) for i in range(lod_count)]
    actual_screens = [round(float(x), 3) for x in ST.get_lod_screen_sizes(mesh)] if ST and hasattr(ST, "get_lod_screen_sizes") else lod_screens
    bounds = mesh.get_bounds()
    bmin = bounds.origin - bounds.box_extent
    extent_cm = [round(float(bounds.box_extent.x) * 2.0, 2), round(float(bounds.box_extent.y) * 2.0, 2), round(float(bounds.box_extent.z) * 2.0, 2)]
    if not (20.0 <= max(extent_cm) <= 40.0):
        raise RuntimeError(f"Unexpected fabric bolt scale on {sm_name}: extent_cm={extent_cm}")
    if not (len(lod_tris) == 3 and lod_tris[0] > lod_tris[1] > lod_tris[2] > 0):
        raise RuntimeError(f"Unexpected LOD triangle ladder on {sm_name}: lod_tris={lod_tris}")
    return {
        "package": f"{pkg}.{sm_name}",
        "material": mat.get_path_name(),
        "lods": lod_count,
        "lod_tris": lod_tris,
        "lod_screen_sizes": actual_screens,
        "simple_collisions": int(ST.get_simple_collision_count(mesh)),
        "convex_collisions": int(ST.get_convex_collision_count(mesh)),
        "nanite_enabled": bool(mesh.get_editor_property("nanite_settings").enabled),
        "extent_cm": extent_cm,
        "min_z_cm": round(float(bmin.z), 3),
        "fbx_sha256": sha256_file(lod0_fp),
    }


SPEC_BY_ID = {
    "tailor_fabric_linen": 0.24,
    "tailor_fabric_canvas": 0.32,
    "tailor_fabric_leather": 0.44,
    "tailor_fabric_wool": 0.24,
    "tailor_fabric_runesilk": 0.44,
    "tailor_fabric_starweave": 0.48,
}


def main():
    manifest = json.loads((SRC_ROOT / "authoring_manifest.json").read_text(encoding="utf-8"))
    report = {
        "batch": "TailoringFabrics20261225",
        "master_material": f"{MAT_DIR}/M_TailorFabricBolt_Master.M_TailorFabricBolt_Master",
        "assets": [],
    }
    master_mat = None

    for row in manifest["items"]:
        item_id = row["item_id"]
        key = row["key"]
        sm_name = row["mesh_name"]
        maps = {
            "BaseColor": import_tex(SRC_ROOT / "Maps" / f"T_{key}_BaseColor.png", f"T_{key}_BaseColor", "BaseColor"),
            "ORM":       import_tex(SRC_ROOT / "Maps" / f"T_{key}_ORM.png",       f"T_{key}_ORM",       "ORM"),
            "NormalGL":  import_tex(SRC_ROOT / "Maps" / f"T_{key}_NormalGL.png",  f"T_{key}_NormalGL",  "NormalGL"),
        }
        if master_mat is None:
            master_mat = build_master_mat("M_TailorFabricBolt_Master", maps)
        mic = build_fabric_mic(key, master_mat, maps, spec_val=SPEC_BY_ID.get(item_id, 0.36))
        info = import_static_mesh_with_lods(sm_name, mic)
        info["item_id"] = item_id
        info["label_cn"] = row.get("label_cn", "")
        report["assets"].append(info)
        u.log(
            f"IMPORTED_TAILOR_FABRIC {item_id:24s} -> {info['package']} "
            f"lod_tris={info['lod_tris']} screens={info['lod_screen_sizes']} extent_cm={info['extent_cm']} min_z={info['min_z_cm']}"
        )

    receipt_fp = PROD_ROOT / "ue_import_receipt.json"
    receipt_fp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log(f"TAILORING_FABRICS_UE_IMPORT_PASS count={len(report['assets'])}")


if __name__ == "__main__":
    main()
