"""Headless UE 5.8 importer for SM_WoodenBuckler_GripStrap_ForgedSteel (held) and
SM_WoodenBuckler_GripOnly_ForgedSteel (thrown) — 「锻钢皮革握把 (forged_steel_leather_grip)」.

Destination (physically F:/FPSGAMEData/Content/Weapons/Shields/WoodenBuckler20261128/Modules/):
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_GripStrap_ForgedSteel
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_GripOnly_ForgedSteel
Both reuse existing materials (+0 MB extra texture/material footprint):
  - Slot M_WoodenBuckler_GripIron    -> /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler
  - Slot M_WoodenBuckler_GripLeather -> /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler_GripLeather
  - 3 LODs (100% / 55% / 25%), NoCollision (carried by SM_WoodenBuckler_WoodBody)
"""
import hashlib
import json
from pathlib import Path
import unreal as u

MOD_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Modules")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerForgedSteelGrip20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
IRON_MAT_PATH = f"{PKG_ROOT}/Materials/M_WoodenBuckler"
LEATHER_MAT_PATH = f"{PKG_ROOT}/Materials/M_WoodenBuckler_GripLeather"
SLOT_IRON = "M_WoodenBuckler_GripIron"
SLOT_LEATHER = "M_WoodenBuckler_GripLeather"
REVISION = "WoodenBucklerForgedSteelGrip20261206-V1"

TARGETS = [
    ("SM_WoodenBuckler_GripStrap_ForgedSteel", MOD_DIR / "SM_WoodenBuckler_GripStrap_ForgedSteel.fbx"),
    ("SM_WoodenBuckler_GripOnly_ForgedSteel", MOD_DIR / "SM_WoodenBuckler_GripOnly_ForgedSteel.fbx"),
]

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
if SM_SUB is None and hasattr(u, "StaticMeshEditorSubsystem"):
    SM_SUB = u.StaticMeshEditorSubsystem()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def import_static_mesh(fbx_path: Path, asset_name: str, scale_factor: float):
    opt = u.FbxImportUI()
    opt.automated_import_should_detect_type = False
    opt.mesh_type_to_import = u.FBXImportType.FBXIT_STATIC_MESH
    opt.import_as_skeletal = False
    opt.import_mesh = True
    opt.import_animations = False
    opt.import_materials = False
    opt.import_textures = False
    sm_data = opt.static_mesh_import_data
    sm_data.combine_meshes = True
    sm_data.auto_generate_collision = False
    sm_data.generate_lightmap_u_vs = True
    sm_data.convert_scene_unit = True
    sm_data.import_uniform_scale = scale_factor
    sm_data.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    sm_data.normal_generation_method = u.FBXNormalGenerationMethod.MIKK_T_SPACE
    sm_data.vertex_color_import_option = u.VertexColorImportOption.REPLACE

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = MOD_PKG
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opt
    task.factory = u.FbxFactory()
    A.import_asset_tasks([task])
    asset = u.load_asset(f"{MOD_PKG}/{asset_name}")
    if not asset:
        raise RuntimeError(f"Failed to import {MOD_PKG}/{asset_name} from {fbx_path}")
    return asset


def process_mesh(asset_name: str, fbx_path: Path, mat_iron, mat_leather):
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX: {fbx_path}")

    pkg_path = f"{MOD_PKG}/{asset_name}"
    if L.does_asset_exist(pkg_path):
        L.delete_asset(pkg_path)

    mesh = import_static_mesh(fbx_path, asset_name, 1.0)
    bb = mesh.get_bounding_box()
    span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
    if span < 5.0:
        L.delete_asset(pkg_path)
        u.log(f"FORGED_STEEL_GRIP_SCALE_FIX {asset_name} raw_span={span:.4f} -> scale=100.0")
        mesh = import_static_mesh(fbx_path, asset_name, 100.0)

    slots = mesh.get_editor_property("static_materials")
    if len(slots) != 2:
        raise RuntimeError(f"Expected 2 material slots on {asset_name}, got {len(slots)}")
    for i, slot in enumerate(slots):
        sname = str(slot.material_slot_name)
        if "Leather" in sname:
            slot.material_slot_name = SLOT_LEATHER
            slot.material_interface = mat_leather
        else:
            slot.material_slot_name = SLOT_IRON
            slot.material_interface = mat_iron
        slots[i] = slot
    mesh.set_editor_property("static_materials", slots)

    red_opts = u.StaticMeshReductionOptions()
    red_opts.reduction_settings = [
        u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
        u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35),
        u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.12),
    ]
    red_opts.auto_compute_lod_screen_size = False
    SM_SUB.set_lods(mesh, red_opts)
    SM_SUB.remove_collisions(mesh)

    L.set_metadata_tag(mesh, "Shield.Revision", REVISION)
    L.set_metadata_tag(mesh, "Shield.AuthorSource", str(fbx_path))
    L.set_metadata_tag(mesh, "Shield.MaterialSlots", f"{SLOT_IRON},{SLOT_LEATHER}")

    if not L.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Failed to save {pkg_path}")

    reloaded = u.load_asset(pkg_path)
    if not reloaded:
        raise RuntimeError(f"Readback failed for {pkg_path}")
    rbb = reloaded.get_bounding_box()
    rsize = [round(rbb.max.x - rbb.min.x, 2), round(rbb.max.y - rbb.min.y, 2), round(rbb.max.z - rbb.min.z, 2)]
    lods = int(SM_SUB.get_lod_count(reloaded))
    verts0 = int(SM_SUB.get_number_verts(reloaded, 0))
    rslots = {str(s.material_slot_name): (s.material_interface.get_path_name() if s.material_interface else "")
              for s in reloaded.get_editor_property("static_materials")}
    if lods < 3:
        raise RuntimeError(f"Expected >=3 LODs on {asset_name}, got {lods}")
    if SLOT_IRON not in rslots or SLOT_LEATHER not in rslots or not all(rslots.values()):
        raise RuntimeError(f"Invalid material slots on {asset_name}: {rslots}")

    uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{asset_name}.uasset"
    u.log(f"FORGED_STEEL_GRIP_UE_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} slots={rslots}")
    return {
        "package": reloaded.get_path_name(),
        "fbx_source": str(fbx_path),
        "fbx_sha256": sha256_file(fbx_path),
        "uasset_disk": str(uasset_disk),
        "uasset_bytes": uasset_disk.stat().st_size if uasset_disk.exists() else 0,
        "uasset_sha256": sha256_file(uasset_disk) if uasset_disk.exists() else "",
        "material_slots": rslots,
        "lod_count": lods,
        "lod0_verts": verts0,
        "bounds_min_cm": [round(rbb.min.x, 2), round(rbb.min.y, 2), round(rbb.min.z, 2)],
        "bounds_max_cm": [round(rbb.max.x, 2), round(rbb.max.y, 2), round(rbb.max.z, 2)],
        "size_cm": rsize,
    }


def main():
    mat_iron = u.load_asset(IRON_MAT_PATH)
    mat_leather = u.load_asset(LEATHER_MAT_PATH)
    if not mat_iron or not mat_leather:
        raise RuntimeError(f"Missing required materials: {IRON_MAT_PATH}, {LEATHER_MAT_PATH}")

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        entries = {}
        for asset_name, fbx_path in TARGETS:
            entries[asset_name] = process_mesh(asset_name, fbx_path, mat_iron, mat_leather)

        receipt = {
            "revision": REVISION,
            "complete": True,
            "materials_reused": {
                SLOT_IRON: mat_iron.get_path_name(),
                SLOT_LEATHER: mat_leather.get_path_name(),
            },
            "meshes": entries,
        }
        receipt_path = RECEIPT_DIR / "import_receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"FORGED_STEEL_GRIP_RECEIPT_WRITTEN {receipt_path}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")


if __name__ == "__main__":
    main()
