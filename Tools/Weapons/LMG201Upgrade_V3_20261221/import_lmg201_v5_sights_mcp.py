r"""Targeted Live-Editor MCP / Headless Importer for QJB-201 V5 Delta Force Iron Sights & Set 7 (AuxSightsBipod).
Updates ONLY the 8 modified Set 7 packages:
  - 3x 4K textures: /Game/Weapons/LMG201Upgrade_20261221/Textures/T_LMG201_V3_AuxSightsBipod_{BaseColor,NormalDX,ORM}_4K
  - 5x 4-LOD StaticMeshes: /Game/Weapons/LMG201/Production20260927/SM_LMG201_{FrontSight,RearSight,BipodBase,BipodLegA,BipodLegB}
Safe to run inside a live UE 5.8 Editor via Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript!
"""
import json
from pathlib import Path
import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221")
TEX_SRC  = PROD_DIR / "Textures" / "AuxSightsBipod"
AUX_DIR  = PROD_DIR / "AuxFBX"
OUT_REC  = Path(r"D:\FPS3D\FPSGAME\Work\LMG201Upgrade_V3_20261221\lmg201_v5_sights_import_receipt.json")
OUT_REC.parent.mkdir(parents=True, exist_ok=True)

TEX_DST  = "/Game/Weapons/LMG201Upgrade_20261221/Textures"
MAT_PATH = "/Game/Weapons/LMG201Upgrade_20261221/Materials/M_LMG201_V3_AuxSightsBipod"
SM_DST   = "/Game/Weapons/LMG201/Production20260927"

SET7_MESHES = [
    "SM_LMG201_FrontSight",
    "SM_LMG201_RearSight",
    "SM_LMG201_BipodBase",
    "SM_LMG201_BipodLegA",
    "SM_LMG201_BipodLegB",
]
LOD_SPEC = (
    (1.00, 1.00),
    (0.38, 0.30),
    (0.14, 0.12),
    (0.05, 0.04),
)

A = u.AssetToolsHelpers.get_asset_tools()
E = u.EditorAssetLibrary

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.Texture 0")

saved = []


def persist(asset):
    if not E.save_loaded_asset(asset, False):
        raise RuntimeError("Save failed: " + asset.get_path_name())
    saved.append(asset.get_path_name().split(".")[0])


def import_one(src_file, dst_path, dst_name, options=None, factory=None):
    task = u.AssetImportTask()
    task.filename = str(src_file)
    task.destination_path = dst_path
    task.destination_name = dst_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    if options is not None:
        task.options = options
    if factory is not None:
        task.factory = factory
    A.import_asset_tasks([task])
    if not task.imported_object_paths:
        raise RuntimeError(f"Import failed: {src_file}")
    obj = u.load_asset(dst_path + "/" + dst_name)
    if not obj:
        raise RuntimeError(f"Load failed: {dst_path}/{dst_name}")
    return obj


# 1. Re-import 3x 4K Set 7 textures
tex_rep = {}
for ch, is_srgb, comp, lod_grp in (
    ("BaseColor", True,  "TC_DEFAULT",   "TEXTUREGROUP_WEAPON"),
    ("NormalDX",  False, "TC_NORMALMAP", "TEXTUREGROUP_WEAPON_NORMAL_MAP"),
    ("ORM",       False, "TC_MASKS",     "TEXTUREGROUP_WEAPON"),
):
    tname = f"T_LMG201_V3_AuxSightsBipod_{ch}_4K"
    fn = TEX_SRC / f"{tname}.png"
    assert fn.exists(), f"Missing texture: {fn}"
    t = import_one(fn, TEX_DST, tname)
    t.set_editor_property("srgb", is_srgb)
    t.set_editor_property("compression_settings", getattr(u.TextureCompressionSettings, comp))
    t.set_editor_property("lod_group", getattr(u.TextureGroup, lod_grp))
    t.set_editor_property("never_stream", False)
    if ch == "NormalDX":
        t.set_editor_property("flip_green_channel", False)
    persist(t)
    tex_rep[tname] = {
        "w": int(t.blueprint_get_size_x()),
        "h": int(t.blueprint_get_size_y()),
        "never_stream": bool(t.get_editor_property("never_stream")),
    }

mat = u.load_asset(MAT_PATH)
assert mat is not None, f"Missing material: {MAT_PATH}"

# 2. Re-import ALL 5 Set 7 StaticMeshes (Delta Force Sights + matching UV Bipod!) with 4 LODs
sm_sub = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
sm_rep = {}
for name in SET7_MESHES:
    fbx_p = AUX_DIR / f"{name}.fbx"
    assert fbx_p.exists(), f"Missing FBX: {fbx_p}"

    sm_opts = u.FbxImportUI()
    sm_opts.automated_import_should_detect_type = False
    sm_opts.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    sm_opts.import_mesh = True
    sm_opts.import_as_skeletal = False
    sm_opts.import_materials = False
    sm_opts.import_textures = False
    sm_opts.reset_to_fbx_on_material_conflict = True
    sm_data = sm_opts.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.reorder_material_to_fbx_order = True

    sm = import_one(fbx_p, SM_DST, name, options=sm_opts, factory=u.FbxFactory())
    st_mats = list(sm.static_materials)
    for si, smat in enumerate(st_mats):
        smat.material_interface = mat
        st_mats[si] = smat
    sm.set_editor_property("static_materials", st_mats)

    red = u.StaticMeshReductionOptions()
    red.auto_compute_lod_screen_size = False
    red.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=frac, screen_size=sz)
        for frac, sz in LOD_SPEC
    ]
    n_lods = int(sm_sub.set_lods(sm, red))
    assert n_lods == 4, f"Expected 4 LODs on {name}, got {n_lods}"
    bb = sm.get_bounding_box()
    tris = [int(sm.get_num_triangles(i)) for i in range(n_lods)]
    persist(sm)
    sm_rep[name] = {
        "lods": n_lods,
        "tris": tris,
        "min_cm": [round(float(x), 3) for x in bb.min.to_tuple()],
        "max_cm": [round(float(x), 3) for x in bb.max.to_tuple()],
        "mat": mat.get_path_name(),
    }

receipt = {"ok": True, "textures": tex_rep, "meshes": sm_rep, "saved": saved}
OUT_REC.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("LMG201_V5_SIGHTS_IMPORT_OK:", json.dumps(sm_rep))
