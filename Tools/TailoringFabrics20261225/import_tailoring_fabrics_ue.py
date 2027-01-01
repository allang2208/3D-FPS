r"""UE 5.8 Headless Importer for 5 Photoreal Tailoring Fabric Bolts.

Imports into `/Game/Items/TailoringFabrics20261225/{Textures,Materials,Meshes}` (F:/FPSGAMEData/Content/...):
  - 15 PBR 1K textures (BaseColor sRGB TC_DEFAULT, ORM linear TC_MASKS, NormalGL linear TC_NORMALMAP + flip_green_channel=True, NeverStream=False)
  - 1 shared SM6 Opaque master material `M_TailorFabricBolt_Master` + 5 lightweight Material Instances `MI_TailorFabricBolt_*` (zero duplicate shader compilation)
  - 5 StaticMeshes `SM_TailorFabric_{Linen,Canvas,Leather,Runesilk,Starweave}` with 3 authored LODs (100%/36%/14% @ screen sizes 1.0/0.22/0.08),
    simple convex collision (NDOP10_Z), MikkTSpace tangents, Non-Nanite (small Movable pickup preserves 640 MiB Nanite pool)
  - Writes SHA-256 import receipt to `F:/FPSGAMEData/ArtProduction/TailoringFabrics20261225/ue_import_<ticket>.json`

Run via V4.2 queue (MANDATORY per AGENTS.md):
  Set-Location D:/FPS3D/FPSGAME
  .\Tools\Build\Invoke-UEPython.ps1 -ScriptPath D:/FPS3D/FPSGAME/Tools/TailoringFabrics20261225/import_tailoring_fabrics_ue.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Build"))
import ue_python_queue

ue_python_queue.require_ue_ticket(__file__, writes=True)

SRC_ROOT = Path(os.getenv("FPS_FABRIC_SOURCE", "F:/FPSGAMEData/ArtProduction/SourceAssets/Items/TailoringFabrics20261225")).resolve()
PROD_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/TailoringFabrics20261225")

DEST_BASE = "/Game/Items/TailoringFabrics20261225"
TEX_DIR = f"{DEST_BASE}/Textures"
MAT_DIR = f"{DEST_BASE}/Materials"
MESH_DIR = f"{DEST_BASE}/Meshes"

u.load_module("StaticMeshEditor")
E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary
ST = u.get_editor_subsystem(u.StaticMeshEditorSubsystem) or u.EditorStaticMeshLibrary

PENDING = {}


def sha256_file(fp: Path) -> str:
    return hashlib.sha256(fp.read_bytes()).hexdigest()


def stage_asset(asset):
    name = asset.get_path_name()
    if not name.startswith(DEST_BASE + "/") or name in PENDING:
        raise RuntimeError(f"Unexpected or duplicate target: {name}")
    PENDING[name] = asset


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
    if [str(p).split(".")[0] for p in task.imported_object_paths] != [asset_path]:
        raise RuntimeError(f"Unexpected texture import result: {asset_path}")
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
    stage_asset(tex)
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
    usage_fn = getattr(L, "set_base_material_usage", None) or L.set_material_usage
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
    stage_asset(mat)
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
    stage_asset(mi)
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
    if [str(p).split(".")[0] for p in task.imported_object_paths] != [pkg]:
        raise RuntimeError(f"Unexpected mesh import result: {pkg}")
    mesh = E.load_asset(pkg)
    if not isinstance(mesh, u.StaticMesh):
        raise RuntimeError(f"StaticMesh import failed: {pkg}")

    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, mat)

    if ST is not None:
        if ST.import_lod(mesh, 1, str(lod1_fp)) != 1 or ST.import_lod(mesh, 2, str(lod2_fp)) != 2:
            raise RuntimeError(f"Authored LOD import failed for {sm_name}")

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

        shape_enum = getattr(u, "ScriptCollisionShapeType", None) or u.ScriptingCollisionShapeType
        ST.remove_collisions(mesh)
        ST.add_simple_collisions(mesh, shape_enum.NDOP10_Z)

        if hasattr(ST, "set_lod_screen_sizes"):
            ok_scr = ST.set_lod_screen_sizes(mesh, list(lod_screens))
            if not ok_scr:
                raise RuntimeError(f"Failed setting LOD screen sizes on {sm_name}")

    stage_asset(mesh)
    lod_count = int(ST.get_lod_count(mesh)) if ST and hasattr(ST, "get_lod_count") else 1
    lod_tris = [int(mesh.get_num_triangles(i)) for i in range(lod_count)]
    actual_screens = [round(float(x), 3) for x in ST.get_lod_screen_sizes(mesh)] if ST and hasattr(ST, "get_lod_screen_sizes") else lod_screens
    bounds = mesh.get_bounds()
    bmin = bounds.origin - bounds.box_extent
    extent_cm = [round(float(bounds.box_extent.x) * 2.0, 2), round(float(bounds.box_extent.y) * 2.0, 2), round(float(bounds.box_extent.z) * 2.0, 2)]
    if actual_screens != lod_screens:
        raise RuntimeError(f"Unexpected LOD thresholds on {sm_name}: {actual_screens}")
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
    "tailor_fabric_runesilk": 0.44,
    "tailor_fabric_starweave": 0.48,
}


# Ordered binary SHA-256 digests of the approved FBX and texture triplets.
# Update only for a newly approved edition.
SOURCE_DIGEST = {
    "Linen": "ca126b2b0a37ac17533042f0ecafc8bdf39dffcf03b27efcf632471046279608",
    "Canvas": "4a213ade5f7e5b9f17d3a6cd09f74065e30f78cebf614aa41885cb3324839fd9",
    "Leather": "3814a8d213944d7e79d8c036149a4f7a9f7d0be2fdfa3527b72290d51bd643df",
    "Runesilk": "5d1eba0f9fec1cd7c7d1fd4712294cf8a1254b19fad38429c038ac4f39e3291d",
    "Starweave": "deb9ce4ee44351b4e3f832fcd381bed0320ef70f8a1803dd1e88b5830c563f9a"
}


def preflight():
    records = json.loads((SRC_ROOT / "authoring_manifest.json").read_text(encoding="utf-8"))["items"]
    if [row["item_id"] for row in records] != list(SPEC_BY_ID):
        raise ValueError("Expected exactly the five approved fabrics in tier order")
    for row in records:
        stem = row["item_id"].removeprefix("tailor_fabric_").capitalize()
        key = "TailorFabric_" + stem
        mesh = "SM_" + key
        if row["key"] != key or row["mesh_name"] != mesh or row["scheme"] != "SchemeB_FoldedFabricStack_20261229":
            raise ValueError(f"Unapproved fabric target {row['item_id']}")
        paths = [SRC_ROOT / "Export" / f"{mesh}{suffix}.fbx" for suffix in ("", "_LOD1", "_LOD2")]
        paths += [SRC_ROOT / "Maps" / f"T_{key}_{c}.png" for c in ("BaseColor", "ORM", "NormalGL")]
        if any(path.resolve() != path for path in paths):
            raise ValueError(f"Unexpected link in fabric inputs for {stem}")
        fingerprint = hashlib.sha256(b"".join(hashlib.sha256(path.read_bytes()).digest() for path in paths))
        if fingerprint.hexdigest() != SOURCE_DIGEST[stem]:
            raise ValueError(f"Invalid geometry or PBR edition for {stem}")
    if not ST or any(not hasattr(ST, name) for name in ("import_lod", "set_lod_screen_sizes", "get_lod_screen_sizes")):
        raise RuntimeError("Authored LOD import and threshold readback are required")
    return records


def main():
    records = preflight()
    receipt_fp = PROD_ROOT / ("ue_import_" + os.environ["FPSGAME_QUEUE_BATCH"] + ".json")
    if receipt_fp.exists():
        raise FileExistsError(receipt_fp)
    PROD_ROOT.mkdir(parents=True, exist_ok=True)
    for folder in (DEST_BASE, TEX_DIR, MAT_DIR, MESH_DIR):
        if not E.does_directory_exist(folder) and not E.make_directory(folder):
            raise RuntimeError(f"Could not create {folder}")
    report = {
        "batch": "TailoringFabrics20261225",
        "master_material": f"{MAT_DIR}/M_TailorFabricBolt_Master.M_TailorFabricBolt_Master",
        "assets": [],
    }
    master_mat = None

    for row in records:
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
        mic = build_fabric_mic(key, master_mat, maps, spec_val=SPEC_BY_ID[item_id])
        info = import_static_mesh_with_lods(sm_name, mic)
        if (info["lod_tris"] != [row["lods"][f"LOD{i}"] for i in range(3)]
                or info["nanite_enabled"] or info["convex_collisions"] < 1):
            raise RuntimeError(f"Runtime mesh settings diverged from the approved edition: {item_id}")
        info["item_id"] = item_id
        info["label_cn"] = row.get("label_cn", "")
        report["assets"].append(info)
        u.log(
            f"IMPORTED_TAILOR_FABRIC {item_id:24s} -> {info['package']} "
            f"lod_tris={info['lod_tris']} screens={info['lod_screen_sizes']} extent_cm={info['extent_cm']} min_z={info['min_z_cm']}"
        )

    # Never issue a save for a partial import. UE package I/O is not transactional.
    if preflight() != records or len(PENDING) != 26:
        raise RuntimeError("Source changed or target package set incomplete")
    ue_python_queue.require_ue_ticket(__file__, writes=True)
    if not E.save_loaded_assets(list(PENDING.values()), False):
        raise RuntimeError("Package save failed. Inspect this ticket before another import.")
    report["source_digest"] = SOURCE_DIGEST
    with receipt_fp.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    u.log(f"TAILORING_FABRICS_UE_IMPORT_PASS count={len(report['assets'])}")


if __name__ == "__main__":
    main()
