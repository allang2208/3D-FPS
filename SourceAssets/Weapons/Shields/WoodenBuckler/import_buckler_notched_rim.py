"""Headless UE 5.8 importer for Wooden Buckler Notched Lightweight Rim (凹槽轻量改造):
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_Rim_Notched
      (slot M_WoodenBuckler_Rim -> M_WoodenBuckler, 3 LODs, NoCollision)
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_WoodBody_Notched
      (slot M_WoodenBuckler_Wood -> M_WoodenBuckler, 3 LODs, BOX collision, Grip & BossFront sockets)
"""
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerNotchedRim20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
MAT_PATH = f"{PKG_ROOT}/Materials/M_WoodenBuckler"
REVISION = "WoodenBucklerNotchedRim20261206-V1"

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
        raise RuntimeError(f"Failed to import {MOD_PKG}/{asset_name}")
    return asset


def process_module(fbx_path: Path, asset_name: str, mat, slot_name: str, is_root_wood: bool):
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX source: {fbx_path}")

    mesh = import_static_mesh(fbx_path, asset_name, 1.0)
    bb = mesh.get_bounding_box()
    span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
    if span < 5.0:
        u.log(f"NOTCHED_RIM_SCALE_FIX {asset_name} raw_span={span:.4f} -> scale=100.0")
        mesh = import_static_mesh(fbx_path, asset_name, 100.0)

    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        slot.material_interface = mat
        slot.material_slot_name = slot_name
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

    sockets_out = []
    if is_root_wood:
        col_enum = getattr(u, "ScriptCollisionShapeType", getattr(u, "ScriptingCollisionShapeType", None))
        SM_SUB.add_simple_collisions(mesh, col_enum.BOX)
        ensure_socket(mesh, "Grip", (0.0, 0.0, 0.0))
        ensure_socket(mesh, "BossFront", (14.505, 0.0, 0.0))
        sockets_out = ["Grip", "BossFront"]

    L.set_metadata_tag(mesh, "Shield.Revision", REVISION)
    L.set_metadata_tag(mesh, "Shield.AuthorSource", str(fbx_path))
    L.set_metadata_tag(mesh, "Shield.MaterialSlot", slot_name)

    if not L.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Failed to save {MOD_PKG}/{asset_name}")

    reloaded = u.load_asset(f"{MOD_PKG}/{asset_name}")
    rbb = reloaded.get_bounding_box()
    rsize = [round(rbb.max.x - rbb.min.x, 2), round(rbb.max.y - rbb.min.y, 2), round(rbb.max.z - rbb.min.z, 2)]
    lods = int(SM_SUB.get_lod_count(reloaded))
    verts0 = int(SM_SUB.get_number_verts(reloaded, 0))
    rslots = [str(s.material_slot_name) for s in reloaded.get_editor_property("static_materials")]
    if lods < 3 or slot_name not in rslots:
        raise RuntimeError(f"Readback check failed for {asset_name}: lods={lods} slots={rslots}")
    if is_root_wood and (reloaded.find_socket("Grip") is None or reloaded.find_socket("BossFront") is None):
        raise RuntimeError(f"Missing Grip/BossFront sockets on {asset_name}")

    uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{asset_name}.uasset"
    u.log(f"NOTCHED_RIM_MESH_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} verts0={verts0} slots={rslots} sockets={sockets_out}")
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
        "sockets": sockets_out,
    }


def main():
    mat = u.load_asset(MAT_PATH)
    if not mat:
        raise RuntimeError(f"Missing base material: {MAT_PATH}")

    receipt = {
        "revision": REVISION,
        "complete": False,
        "assets": {},
    }

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        receipt["assets"]["SM_WoodenBuckler_Rim_Notched"] = process_module(
            MOD_DIR / "SM_WoodenBuckler_Rim_Notched.fbx",
            "SM_WoodenBuckler_Rim_Notched",
            mat,
            "M_WoodenBuckler_Rim",
            is_root_wood=False,
        )
        receipt["assets"]["SM_WoodenBuckler_WoodBody_Notched"] = process_module(
            MOD_DIR / "SM_WoodenBuckler_WoodBody_Notched.fbx",
            "SM_WoodenBuckler_WoodBody_Notched",
            mat,
            "M_WoodenBuckler_Wood",
            is_root_wood=True,
        )
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")

    receipt["complete"] = True
    receipt_path = RECEIPT_DIR / "import_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"NOTCHED_RIM_IMPORT_ALL_DONE receipt={receipt_path}")


if __name__ == "__main__":
    main()
