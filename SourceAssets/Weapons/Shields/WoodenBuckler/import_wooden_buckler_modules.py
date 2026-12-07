"""Headless UE 5.8 importer for the 4 modular Wooden Buckler parts (+ strap-free thrown grip).

Package destination (physically F:/FPSGAMEData/Content/Weapons/Shields/WoodenBuckler20261128/Modules/):
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_WoodBody           [slot: M_WoodenBuckler_Wood, Sockets: Grip/BossFront]
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_Boss_Factory       [slot: M_WoodenBuckler_Boss]
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_Rim_Factory        [slot: M_WoodenBuckler_Rim]
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_GripStrap_Factory  [slot: M_WoodenBuckler_GripStrap]
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_GripOnly_Factory   [slot: M_WoodenBuckler_GripStrap]

All 5 assets reuse existing /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler
and its 2K PBR textures, preserving existing SM_WoodenBuckler / SM_WoodenBuckler_Thrown intact.

Run via UnrealEditor-Cmd (headless):
  "E:/Program Files (x86)/UE_5.8/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ^
    D:/FPS3D/FPSGAME/FPSGAME.uproject -run=pythonscript ^
    -script=D:/FPS3D/FPSGAME/SourceAssets/Weapons/Shields/WoodenBuckler/import_wooden_buckler_modules.py ^
    -LocalDataCachePath=F:/FPSGAMEData/Caches/DerivedDataCache ^
    -ZenDataPath=F:/FPSGAMEData/Caches/DerivedDataCache/Zen ^
    -ini:Engine:[VirtualTextureChunkDDCCache]:Path=F:/FPSGAMEData/Caches/DerivedDataCache/VT ^
    -unattended -nosplash -NullRHI
"""
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_DIR = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Modules")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerModSplit20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
MAT_PATH = f"{PKG_ROOT}/Materials/M_WoodenBuckler"
REVISION = "WoodenBucklerModSplit20261206-V1"

PARTS = [
    ("SM_WoodenBuckler_WoodBody", "M_WoodenBuckler_Wood", True),
    ("SM_WoodenBuckler_Boss_Factory", "M_WoodenBuckler_Boss", False),
    ("SM_WoodenBuckler_Rim_Factory", "M_WoodenBuckler_Rim", False),
    ("SM_WoodenBuckler_GripStrap_Factory", "M_WoodenBuckler_GripStrap", False),
    ("SM_WoodenBuckler_GripOnly_Factory", "M_WoodenBuckler_GripStrap", False),
]

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
if SM_SUB is None and hasattr(u, "StaticMeshEditorSubsystem"):
    try:
        SM_SUB = u.StaticMeshEditorSubsystem()
    except Exception:
        SM_SUB = None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_socket(static_mesh, name: str, loc: tuple, rot: tuple = (0.0, 0.0, 0.0)):
    existing = static_mesh.find_socket(name)
    if existing is None:
        existing = u.StaticMeshSocket(static_mesh)
        existing.set_editor_property("socket_name", name)
        static_mesh.add_socket(existing)
    existing.set_editor_property("relative_location", u.Vector(*loc))
    existing.set_editor_property("relative_rotation", u.Rotator(*rot))
    existing.set_editor_property("relative_scale", u.Vector(1.0, 1.0, 1.0))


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


def main():
    mat = u.load_asset(MAT_PATH)
    if not mat:
        raise RuntimeError(f"Base buckler material missing: {MAT_PATH}")

    meta_file = SRC_DIR / "buckler_modules_meta.json"
    meta = json.loads(meta_file.read_text("utf-8")) if meta_file.exists() else {}

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")

    receipt = {
        "revision": REVISION,
        "package_root": MOD_PKG,
        "material": mat.get_path_name(),
        "complete": False,
        "assets": {},
    }

    try:
        for asset_name, slot_name, is_root in PARTS:
            fbx_path = SRC_DIR / f"{asset_name}.fbx"
            if not fbx_path.exists():
                raise RuntimeError(f"Missing modular FBX: {fbx_path}")

            pkg_path = f"{MOD_PKG}/{asset_name}"
            if L.does_asset_exist(pkg_path):
                L.delete_asset(pkg_path)

            mesh = import_static_mesh(fbx_path, asset_name, 1.0)
            bb = mesh.get_bounding_box()
            span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
            if span < 5.0:
                L.delete_asset(pkg_path)
                u.log(f"SHIELD_MOD_SCALE_FIX {asset_name} raw_span={span:.4f} -> scale=100.0")
                mesh = import_static_mesh(fbx_path, asset_name, 100.0)

            # Write back struct values explicitly so MaterialSlotName & MaterialInterface persist!
            slots = mesh.get_editor_property("static_materials")
            for i, slot in enumerate(slots):
                slot.material_interface = mat
                slot.material_slot_name = slot_name
                slots[i] = slot
            mesh.set_editor_property("static_materials", slots)

            # 3 LODs (100% / 55% / 25%) + Box collision on WoodBody carrier
            red_opts = u.StaticMeshReductionOptions()
            red_opts.reduction_settings = [
                u.StaticMeshReductionSettings(percent_triangles=1.0, screen_size=1.0),
                u.StaticMeshReductionSettings(percent_triangles=0.55, screen_size=0.35),
                u.StaticMeshReductionSettings(percent_triangles=0.25, screen_size=0.12),
            ]
            red_opts.auto_compute_lod_screen_size = False
            if SM_SUB is not None:
                SM_SUB.set_lods(mesh, red_opts)
                SM_SUB.remove_collisions(mesh)
                if is_root:
                    col_enum = getattr(u, "ScriptCollisionShapeType", getattr(u, "ScriptingCollisionShapeType", None))
                    SM_SUB.add_simple_collisions(mesh, col_enum.BOX)
            elif hasattr(u, "EditorStaticMeshLibrary"):
                u.EditorStaticMeshLibrary.set_lods(mesh, red_opts)
                u.EditorStaticMeshLibrary.remove_collisions(mesh)
                if is_root:
                    u.EditorStaticMeshLibrary.add_simple_collisions(mesh, u.ScriptingCollisionShapeType.BOX)

            if is_root:
                ensure_socket(mesh, "Grip", (0.0, 0.0, 0.0))
                ensure_socket(mesh, "BossFront", (14.505, 0.0, 0.0))

            L.set_metadata_tag(mesh, "Shield.Revision", REVISION)
            L.set_metadata_tag(mesh, "Shield.AuthorSource", str(fbx_path))
            L.set_metadata_tag(mesh, "Shield.MaterialSlot", slot_name)

            if not L.save_loaded_asset(mesh, False):
                raise RuntimeError(f"Failed to save {pkg_path}")

            reloaded = u.load_asset(pkg_path)
            if not reloaded:
                raise RuntimeError(f"Readback failed for {pkg_path}")
            rbb = reloaded.get_bounding_box()
            rsize = [round(rbb.max.x - rbb.min.x, 2), round(rbb.max.y - rbb.min.y, 2), round(rbb.max.z - rbb.min.z, 2)]
            lods = int(SM_SUB.get_lod_count(reloaded) if SM_SUB else reloaded.get_num_lods())
            verts0 = int(SM_SUB.get_number_verts(reloaded, 0) if SM_SUB else 0)
            rslots = [str(s.material_slot_name) for s in reloaded.get_editor_property("static_materials")]
            if lods < 3:
                raise RuntimeError(f"{asset_name} expected >=3 LODs, got {lods}")
            if slot_name not in rslots:
                raise RuntimeError(f"{asset_name} missing slot {slot_name}, got {rslots}")

            uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{asset_name}.uasset"
            receipt["assets"][asset_name] = {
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
                "sockets": ["Grip", "BossFront"] if is_root else [],
            }
            u.log(f"SHIELD_MOD_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} slots={rslots}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")

    receipt["complete"] = True
    receipt_path = RECEIPT_DIR / "import_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"SHIELD_MOD_ALL_SAVED count={len(receipt['assets'])} receipt={receipt_path}")


if __name__ == "__main__":
    main()
