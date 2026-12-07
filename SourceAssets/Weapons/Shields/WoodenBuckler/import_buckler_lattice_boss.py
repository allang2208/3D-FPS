"""Headless UE 5.8 importer for SM_WoodenBuckler_Boss_Lattice (镂空网格盾芯).

Destination (physically F:/FPSGAMEData/Content/Weapons/Shields/WoodenBuckler20261128/Modules/):
  /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_Boss_Lattice
    - Material: /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler
    - Slot Name: M_WoodenBuckler_Boss
    - 3 LODs (100% / 55% / 25%), NoCollision (carried by SM_WoodenBuckler_WoodBody)
"""
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Modules\SM_WoodenBuckler_Boss_Lattice.fbx")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerLatticeBoss20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
MAT_PATH = f"{PKG_ROOT}/Materials/M_WoodenBuckler"
ASSET_NAME = "SM_WoodenBuckler_Boss_Lattice"
SLOT_NAME = "M_WoodenBuckler_Boss"
REVISION = "WoodenBucklerLatticeBoss20261206-V1"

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


def main():
    if not SRC_FBX.exists():
        raise RuntimeError(f"Missing FBX: {SRC_FBX}")
    mat = u.load_asset(MAT_PATH)
    if not mat:
        raise RuntimeError(f"Missing base material: {MAT_PATH}")

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")

    try:
        pkg_path = f"{MOD_PKG}/{ASSET_NAME}"
        if L.does_asset_exist(pkg_path):
            L.delete_asset(pkg_path)

        mesh = import_static_mesh(SRC_FBX, ASSET_NAME, 1.0)
        bb = mesh.get_bounding_box()
        span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
        if span < 5.0:
            L.delete_asset(pkg_path)
            u.log(f"LATTICE_BOSS_SCALE_FIX raw_span={span:.4f} -> scale=100.0")
            mesh = import_static_mesh(SRC_FBX, ASSET_NAME, 100.0)

        slots = mesh.get_editor_property("static_materials")
        for i, slot in enumerate(slots):
            slot.material_interface = mat
            slot.material_slot_name = SLOT_NAME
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
        L.set_metadata_tag(mesh, "Shield.AuthorSource", str(SRC_FBX))
        L.set_metadata_tag(mesh, "Shield.MaterialSlot", SLOT_NAME)

        if not L.save_loaded_asset(mesh, False):
            raise RuntimeError(f"Failed to save {pkg_path}")

        reloaded = u.load_asset(pkg_path)
        if not reloaded:
            raise RuntimeError(f"Readback failed for {pkg_path}")
        rbb = reloaded.get_bounding_box()
        rsize = [round(rbb.max.x - rbb.min.x, 2), round(rbb.max.y - rbb.min.y, 2), round(rbb.max.z - rbb.min.z, 2)]
        lods = int(SM_SUB.get_lod_count(reloaded))
        verts0 = int(SM_SUB.get_number_verts(reloaded, 0))
        rslots = [str(s.material_slot_name) for s in reloaded.get_editor_property("static_materials")]
        if lods < 3:
            raise RuntimeError(f"Expected >=3 LODs, got {lods}")
        if SLOT_NAME not in rslots:
            raise RuntimeError(f"Missing slot {SLOT_NAME}, got {rslots}")

        uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{ASSET_NAME}.uasset"
        receipt = {
            "revision": REVISION,
            "complete": True,
            "package": reloaded.get_path_name(),
            "material": mat.get_path_name(),
            "fbx_source": str(SRC_FBX),
            "fbx_sha256": sha256_file(SRC_FBX),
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
        receipt_path = RECEIPT_DIR / "import_receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"LATTICE_BOSS_UE_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} slots={rslots} receipt={receipt_path}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")


if __name__ == "__main__":
    main()
