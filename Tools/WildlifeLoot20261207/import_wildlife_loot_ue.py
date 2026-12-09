"""UE 5.8 Headless Importer for Stage 1 Wildlife Loot Consolidation (8 Photoreal Items).

Imports into `/Game/Items/WildlifeLoot20261207/{Textures,Materials,Meshes}` (F:/FPSGAMEData/Content/...):
  - 24 PBR 1K textures (BaseColor sRGB TC_DEFAULT, ORM linear TC_MASKS, NormalGL linear TC_NORMALMAP + flip_green_channel=True, NeverStream=False)
  - 8 unified single-draw-call Opaque PBR materials (M_RawMeatChunk, M_RoastedMeatChunk, M_RawLargeSteak, M_RoastedLargeSteak, M_Leather_T1..T4)
  - 8 StaticMeshes (SM_*) with explicit authored LOD0/LOD1/LOD2, simple box/convex collision, Non-Nanite (small Movable pickups preserve 640 MiB Nanite pool)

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
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_STATIC_MESH)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)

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


def import_static_mesh_with_lods(sm_name: str, mat):
    lod0_fp = SRC_ROOT / "Export" / f"{sm_name}.fbx"
    lod1_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD1.fbx"
    lod2_fp = SRC_ROOT / "Export" / f"{sm_name}_LOD2.fbx"
    if not lod0_fp.is_file():
        raise FileNotFoundError(f"Missing FBX: {lod0_fp}")

    opts = u.FbxImportUI()
    opts.import_mesh = True
    opts.import_as_skeletal = False
    opts.import_materials = False
    opts.import_textures = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opts.automated_import_should_detect_type = False
    sm_data = opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.generate_lightmap_u_vs = True
    sm_data.auto_generate_collision = False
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

    # Assign unified PBR material to all slots
    for i in range(len(mesh.static_materials)):
        mesh.set_material(i, mat)

    # Explicitly keep small pickup props Non-Nanite with 3 clean authored LODs
    ns = mesh.get_editor_property("nanite_settings")
    ns.enabled = False
    mesh.set_editor_property("nanite_settings", ns)

    # Generate 3 real LODs (100% / 50% / 24%) + clean simple collision on commandlet & editor alike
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
            s0 = u.StaticMeshReductionSettings(percent_triangles=1.00, screen_size=1.00)
            s1 = u.StaticMeshReductionSettings(percent_triangles=0.50, screen_size=0.28)
            s2 = u.StaticMeshReductionSettings(percent_triangles=0.24, screen_size=0.10)
            lod_opts.reduction_settings = [s0, s1, s2]
            ST.set_lods(mesh, lod_opts)
        elif lod_imported and hasattr(ST, "set_lod_screen_sizes"):
            try:
                ST.set_lod_screen_sizes(mesh, [1.0, 0.28, 0.10])
            except Exception as exc:
                u.log_warning(f"set_lod_screen_sizes note on {sm_name}: {exc}")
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

    persist(mesh)
    lod_count = ST.get_lod_count(mesh) if ST and hasattr(ST, "get_lod_count") else 1
    lod_tris = [ST.get_number_verts(mesh, i) for i in range(lod_count)] if ST and hasattr(ST, "get_number_verts") else []
    simple_cols = ST.get_simple_collision_count(mesh) if ST and hasattr(ST, "get_simple_collision_count") else 0
    convex_cols = ST.get_convex_collision_count(mesh) if ST and hasattr(ST, "get_convex_collision_count") else 0
    nanite_on = bool(mesh.get_editor_property("nanite_settings").enabled)
    bounds = mesh.get_bounds()
    return {
        "package": f"{pkg}.{sm_name}",
        "material": mat.get_path_name(),
        "lods": lod_count,
        "lod_verts": lod_tris,
        "simple_collisions": simple_cols,
        "convex_collisions": convex_cols,
        "nanite_enabled": nanite_on,
        "extent_cm": [round(float(bounds.box_extent.x) * 2.0, 2), round(float(bounds.box_extent.y) * 2.0, 2), round(float(bounds.box_extent.z) * 2.0, 2)],
    }


manifest = json.loads((SRC_ROOT / "authoring_manifest.json").read_text(encoding="utf-8"))
report = {"assets": []}

for row in manifest["items"]:
    key = row["key"]
    sm_name = row["mesh_name"]
    maps = {
        "BaseColor": import_tex(SRC_ROOT / "Maps" / f"T_{key}_BaseColor.png", f"T_{key}_BaseColor", "BaseColor"),
        "ORM":       import_tex(SRC_ROOT / "Maps" / f"T_{key}_ORM.png",       f"T_{key}_ORM",       "ORM"),
        "NormalGL":  import_tex(SRC_ROOT / "Maps" / f"T_{key}_NormalGL.png",  f"T_{key}_NormalGL",  "NormalGL"),
    }
    spec_v = 0.42 if "Raw" in key else (0.36 if "Roasted" in key else 0.46)
    mat = build_pbr_mat(key, maps, spec_val=spec_v)
    info = import_static_mesh_with_lods(sm_name, mat)
    info["item_id"] = row["item_id"]
    report["assets"].append(info)
    u.log(f"IMPORTED_WILDLIFE_LOOT {row['item_id']:20s} -> {info['package']} lods={info['lods']} extent_cm={info['extent_cm']}")

(PROD_ROOT / "ue_import_receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
u.log(f"WILDLIFE_LOOT_UE_IMPORT_PASS count={len(report['assets'])}")
