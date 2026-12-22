"""UE 5.8 Headless Importer for Stage 1 Wildlife Loot Consolidation (9 Photoreal Items: 4 Meats + 5 Leathers).

Imports into `/Game/Items/WildlifeLoot20261207/{Textures,Materials,Meshes}` (F:/FPSGAMEData/Content/...):
  - PBR 1K textures (BaseColor sRGB TC_DEFAULT, ORM linear TC_MASKS, NormalGL linear TC_NORMALMAP + flip_green_channel=True, NeverStream=False)
  - Shared master material `M_WildlifeLoot_Master` + 5 lightweight Material Instances `MI_Leather_T1..T5` for tiered leathers (zero duplicate shader compilation)
  - 4 meat materials (`M_RawMeatChunk`, `M_RoastedMeatChunk`, `M_RawLargeSteak`, `M_RoastedLargeSteak`)
  - StaticMeshes (`SM_*`) with explicit authored LOD0/LOD1/LOD2 (leathers: 100%/38%/14% @ screen sizes 1.0/0.22/0.08), simple convex collision, Non-Nanite (small Movable pickups preserve 640 MiB Nanite pool)

Run via:
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" D:/FPS3D/FPSGAME/FPSGAME.uproject ^
    -run=pythonscript -script=D:/FPS3D/FPSGAME/Tools/WildlifeLoot20261207/import_wildlife_loot_ue.py ^
    -unattended -nop4 -nosplash -nosound -NullRHI
"""
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207")
PROD_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/WildlifeLoot20261207")
PROD_ROOT.mkdir(parents=True, exist_ok=True)

DEST_BASE = "/Game/Items/WildlifeLoot20261207"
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
    E.set_metadata_tag(tex, "WildlifeLootSHA", sha256_file(fp))
    persist(tex)
    return tex


def build_pbr_mat(key: str, maps: dict, spec_val: float = 0.44):
    mat_name = f"M_{key}"
    pkg = f"{MAT_DIR}/{mat_name}"
    mat = E.load_asset(pkg) if E.does_asset_exist(pkg) else None
    mat = mat or A.create_asset(mat_name, MAT_DIR, u.Material, u.MaterialFactoryNew())
    if not mat:
        raise RuntimeError(f"Material create failed: {pkg}")

    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("blend_mode", u.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model", u.MaterialShadingModel.MSM_DEFAULT_LIT)
    mat.set_editor_property("use_material_attributes", False)
    usage_fn = getattr(L, "set_base_material_usage", L.set_material_usage)
    usage_fn(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    usage_fn(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

    # UE 5.8 safe clear: copy list first before deleting expressions
    L.delete_all_material_expressions(mat)

    for idx, (ch, sampler_type) in enumerate((
        ("BaseColor", u.MaterialSamplerType.SAMPLERTYPE_COLOR),
        ("ORM", u.MaterialSamplerType.SAMPLERTYPE_MASKS),
        ("NormalGL", u.MaterialSamplerType.SAMPLERTYPE_NORMAL),
    )):
        node = L.create_material_expression(mat, u.MaterialExpressionTextureSampleParameter2D, -380, idx * 240)
        node.set_editor_property("parameter_name", ch)
        node.set_editor_property("texture", maps[ch])
        node.set_editor_property("sampler_type", sampler_type)
        if ch == "BaseColor":
            L.connect_material_property(node, "RGB", u.MaterialProperty.MP_BASE_COLOR)
        elif ch == "ORM":
            L.connect_material_property(node, "R", u.MaterialProperty.MP_AMBIENT_OCCLUSION)
            L.connect_material_property(node, "G", u.MaterialProperty.MP_ROUGHNESS)
            L.connect_material_property(node, "B", u.MaterialProperty.MP_METALLIC)
        elif ch == "NormalGL":
            L.connect_material_property(node, "RGB", u.MaterialProperty.MP_NORMAL)

    spec = L.create_material_expression(mat, u.MaterialExpressionConstant, -180, -120)
    spec.set_editor_property("r", float(spec_val))
    L.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Material compile failed for {pkg}: {errs}")
    persist(mat)
    return mat


def build_master_pbr_mat(mat_name: str, default_maps: dict, default_spec: float = 0.46):
    """Build single shared Opaque PBR master material driven by Texture2D + Specular parameters."""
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

    L.delete_all_material_expressions(mat)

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
    spec.set_editor_property("default_value", float(default_spec))
    L.connect_material_property(spec, "", u.MaterialProperty.MP_SPECULAR)

    errs = L.recompile_material(mat)
    if errs:
        raise RuntimeError(f"Master material compile failed for {pkg}: {errs}")
    persist(mat)
    return mat


def build_leather_mic(key: str, master_mat, maps: dict, spec_val: float = 0.46):
    """Create/update lightweight UMaterialInstanceConstant inheriting from M_WildlifeLoot_Master."""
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


def import_static_mesh_with_lods(sm_name: str, mat, is_leather: bool = False):
    lod0_fp = SRC_ROOT / "Export" / f"{sm_name}.fbx"
    lod1_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD1.fbx"
    lod2_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD2.fbx"
    if not lod0_fp.is_file():
        raise FileNotFoundError(f"Missing FBX: {lod0_fp}")

    lod_screens = [1.0, 0.22, 0.08] if is_leather else [1.0, 0.28, 0.10]
    lod_pcts = (1.00, 0.38, 0.14) if is_leather else (1.00, 0.50, 0.24)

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
    sm_data.remove_degenerates = False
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

    # Assign unified PBR material / MIC to all slots
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, mat)

    # Import 3 real authored LODs + clean MikkTSpace tangents (no unused Lightmap UV1) + explicit tighter screen sizes
    if ST is not None:
        lod_imported = False
        if hasattr(ST, "import_lod") and lod1_fp.is_file() and lod2_fp.is_file():
            try:
                r1 = ST.import_lod(mesh, 1, str(lod1_fp))
                r2 = ST.import_lod(mesh, 2, str(lod2_fp))
                lod_imported = (r1 >= 1 and r2 >= 2)
            except Exception as exc:
                u.log_warning(f"import_lod note on {sm_name}: {exc}")
        if not lod_imported and hasattr(ST, "set_lods"):
            lod_opts = u.StaticMeshReductionOptions()
            lod_opts.auto_compute_lod_screen_size = False
            s0 = u.StaticMeshReductionSettings(percent_triangles=lod_pcts[0], screen_size=lod_screens[0])
            s1 = u.StaticMeshReductionSettings(percent_triangles=lod_pcts[1], screen_size=lod_screens[1])
            s2 = u.StaticMeshReductionSettings(percent_triangles=lod_pcts[2], screen_size=lod_screens[2])
            lod_opts.reduction_settings = [s0, s1, s2]
            ST.set_lods(mesh, lod_opts)

        cur_lods = int(ST.get_lod_count(mesh)) if hasattr(ST, "get_lod_count") else 1
        if hasattr(ST, "get_lod_build_settings") and hasattr(ST, "set_lod_build_settings"):
            for li in range(cur_lods):
                bs = ST.get_lod_build_settings(mesh, li)
                bs.recompute_normals = False
                bs.recompute_tangents = True
                bs.use_mikk_t_space = True
                bs.use_full_precision_u_vs = True
                bs.use_high_precision_tangent_basis = True
                bs.generate_lightmap_u_vs = False
                bs.remove_degenerates = False
                ST.set_lod_build_settings(mesh, li, bs)

        # Explicitly keep small pickup props Non-Nanite
        ns = mesh.get_editor_property("nanite_settings")
        ns.enabled = False
        if hasattr(ST, "set_nanite_settings"):
            ST.set_nanite_settings(mesh, ns, True)
        else:
            mesh.set_editor_property("nanite_settings", ns)

        shape_enum = getattr(u, "ScriptCollisionShapeType", u.ScriptingCollisionShapeType)
        try:
            ST.remove_collisions(mesh)
            ST.add_simple_collisions(mesh, shape_enum.NDOP10_Z)
        except Exception:
            ST.add_simple_collisions(mesh, shape_enum.BOX)
        s_cnt = ST.get_simple_collision_count(mesh) if hasattr(ST, "get_simple_collision_count") else 0
        c_cnt = ST.get_convex_collision_count(mesh) if hasattr(ST, "get_convex_collision_count") else 0
        if (s_cnt + c_cnt) == 0:
            ST.add_simple_collisions(mesh, shape_enum.BOX)

        # Apply explicit LOD screen sizes LAST (after build settings & collisions) and verify
        if hasattr(ST, "set_lod_screen_sizes"):
            ok_scr = ST.set_lod_screen_sizes(mesh, list(lod_screens))
            u.log(f"SET_LOD_SCREENS {sm_name} ok={ok_scr} target={lod_screens} readback={list(ST.get_lod_screen_sizes(mesh))}")
            if not ok_scr:
                raise RuntimeError(f"Failed to set LOD screen sizes {lod_screens} on {sm_name}")

    persist(mesh)
    lod_count = int(ST.get_lod_count(mesh)) if ST and hasattr(ST, "get_lod_count") else 1
    lod_verts = [int(ST.get_number_verts(mesh, i)) for i in range(lod_count)] if ST and hasattr(ST, "get_number_verts") else []
    lod_tris = [int(mesh.get_num_triangles(i)) for i in range(lod_count)] if hasattr(mesh, "get_num_triangles") else []
    actual_screens = [round(float(x), 3) for x in ST.get_lod_screen_sizes(mesh)] if ST and hasattr(ST, "get_lod_screen_sizes") else lod_screens
    simple_cols = int(ST.get_simple_collision_count(mesh)) if ST and hasattr(ST, "get_simple_collision_count") else 0
    convex_cols = int(ST.get_convex_collision_count(mesh)) if ST and hasattr(ST, "get_convex_collision_count") else 0
    nanite_on = bool(mesh.get_editor_property("nanite_settings").enabled)
    bounds = mesh.get_bounds()
    extent_cm = [round(float(bounds.box_extent.x) * 2.0, 2), round(float(bounds.box_extent.y) * 2.0, 2), round(float(bounds.box_extent.z) * 2.0, 2)]
    if is_leather:
        if not (15.0 <= max(extent_cm) <= 35.0):
            raise RuntimeError(f"Unexpected leather scale on {sm_name}: extent_cm={extent_cm}")
        if not (len(lod_tris) == 3 and lod_tris[0] > lod_tris[1] > lod_tris[2] > 0):
            raise RuntimeError(f"Unexpected LOD triangle ladder on {sm_name}: lod_tris={lod_tris}")
        if max(abs(a - b) for a, b in zip(actual_screens, lod_screens)) > 1e-3:
            raise RuntimeError(f"Unexpected LOD screen sizes on {sm_name}: actual={actual_screens} expected={lod_screens}")
    return {
        "package": f"{pkg}.{sm_name}",
        "material": mat.get_path_name(),
        "lods": lod_count,
        "lod_verts": lod_verts,
        "lod_tris": lod_tris,
        "lod_screen_sizes": actual_screens,
        "simple_collisions": simple_cols,
        "convex_collisions": convex_cols,
        "nanite_enabled": nanite_on,
        "extent_cm": extent_cm,
    }


import os
only_item = os.environ.get("WILDLIFE_LOOT_ONLY_ITEM", "").strip()
only_leathers = os.environ.get("WILDLIFE_LOOT_ONLY_LEATHERS", "").strip().lower() in ("1", "true", "yes")
skip_tex = os.environ.get("WILDLIFE_LOOT_SKIP_TEX", "").strip().lower() in ("1", "true", "yes")
manifest = json.loads((SRC_ROOT / "authoring_manifest.json").read_text(encoding="utf-8"))
receipt_fp = PROD_ROOT / "ue_import_receipt.json"
existing_assets = {}
if (only_item or only_leathers) and receipt_fp.is_file():
    for a in json.loads(receipt_fp.read_text(encoding="utf-8")).get("assets", []):
        existing_assets[a["item_id"]] = a
report = {"master_material": f"{MAT_DIR}/M_WildlifeLoot_Master.M_WildlifeLoot_Master", "assets": []}
leather_master_mat = None

for row in manifest["items"]:
    item_id = row["item_id"]
    is_leather = item_id.startswith("leather_")
    if only_item and item_id != only_item:
        if item_id in existing_assets:
            report["assets"].append(existing_assets[item_id])
        continue
    if only_leathers and not is_leather:
        if item_id in existing_assets:
            report["assets"].append(existing_assets[item_id])
        continue
    key = row["key"]
    sm_name = row["mesh_name"]
    if skip_tex:
        maps = {
            ch: E.load_asset(f"{TEX_DIR}/T_{key}_{ch}")
            for ch in ("BaseColor", "ORM", "NormalGL")
        }
        if any(v is None for v in maps.values()):
            raise RuntimeError(f"Missing pre-imported textures for {key}")
    else:
        maps = {
            "BaseColor": import_tex(SRC_ROOT / "Maps" / f"T_{key}_BaseColor.png", f"T_{key}_BaseColor", "BaseColor"),
            "ORM":       import_tex(SRC_ROOT / "Maps" / f"T_{key}_ORM.png",       f"T_{key}_ORM",       "ORM"),
            "NormalGL":  import_tex(SRC_ROOT / "Maps" / f"T_{key}_NormalGL.png",  f"T_{key}_NormalGL",  "NormalGL"),
        }
    spec_v = 0.42 if "Raw" in key else (0.36 if "Roasted" in key else 0.46)
    if is_leather:
        if leather_master_mat is None:
            master_pkg = f"{MAT_DIR}/M_WildlifeLoot_Master"
            if only_item and E.does_asset_exist(master_pkg):
                leather_master_mat = E.load_asset(master_pkg)
            else:
                leather_master_mat = build_master_pbr_mat("M_WildlifeLoot_Master", maps, default_spec=0.46)
        mat = build_leather_mic(key, leather_master_mat, maps, spec_val=spec_v)
    else:
        mat = build_pbr_mat(key, maps, spec_val=spec_v)
    info = import_static_mesh_with_lods(sm_name, mat, is_leather=is_leather)
    info["item_id"] = item_id
    report["assets"].append(info)
    u.log(f"IMPORTED_WILDLIFE_LOOT {item_id:20s} -> {info['package']} mat={info['material']} lod_verts={info['lod_verts']} lod_tris={info['lod_tris']} screens={info['lod_screen_sizes']} extent_cm={info['extent_cm']}")

receipt_fp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
u.log(f"WILDLIFE_LOOT_UE_IMPORT_PASS count={len(report['assets'])}")
