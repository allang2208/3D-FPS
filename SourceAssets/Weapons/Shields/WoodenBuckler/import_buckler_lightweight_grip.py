"""Headless UE 5.8 importer for SM_WoodenBuckler_GripStrap_Lightweight (轻型缠皮铁杆握把)
and its zero-extra-VRAM UV0 leather material M_WoodenBuckler_GripLeather.

Destination (physically F:/FPSGAMEData/Content/Weapons/Shields/WoodenBuckler20261128/):
  * /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler_GripLeather
      - Clean UV0 PBR shader reusing already-imported T_WoodenBuckler_TannedHide_{BaseColor,ORM,Normal}
      - +0 MB extra texture footprint on disk or VRAM
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_GripStrap_Lightweight
      - Slot M_WoodenBuckler_GripIron    -> /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler
      - Slot M_WoodenBuckler_GripLeather -> /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler_GripLeather
      - 3 LODs (100% / 55% / 25%), NoCollision (carried by SM_WoodenBuckler_WoodBody)
"""
import hashlib
import json
from pathlib import Path
import unreal as u

SRC_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler\Modules\SM_WoodenBuckler_GripStrap_Lightweight.fbx")
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerLightweightGrip20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
MAT_PKG = f"{PKG_ROOT}/Materials"
TEX_MAT_PKG = f"{PKG_ROOT}/Textures/Materials"

IRON_MAT_PATH = f"{MAT_PKG}/M_WoodenBuckler"
LEATHER_MAT_NAME = "M_WoodenBuckler_GripLeather"
LEATHER_MAT_PATH = f"{MAT_PKG}/{LEATHER_MAT_NAME}"
ASSET_NAME = "SM_WoodenBuckler_GripStrap_Lightweight"
SLOT_IRON = "M_WoodenBuckler_GripIron"
SLOT_LEATHER = "M_WoodenBuckler_GripLeather"
REVISION = "WoodenBucklerLightweightGrip20261206-V2"

A = u.AssetToolsHelpers.get_asset_tools()
L = u.EditorAssetLibrary
M = u.MaterialEditingLibrary
SM_SUB = u.get_editor_subsystem(u.StaticMeshEditorSubsystem)
if SM_SUB is None and hasattr(u, "StaticMeshEditorSubsystem"):
    SM_SUB = u.StaticMeshEditorSubsystem()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_grip_leather_material():
    """Create standard UV0 oiled dark-brown leather material reusing existing TannedHide textures."""
    tex_bc = u.load_asset(f"{TEX_MAT_PKG}/T_WoodenBuckler_TannedHide_BaseColor")
    tex_orm = u.load_asset(f"{TEX_MAT_PKG}/T_WoodenBuckler_TannedHide_ORM")
    tex_nrm = u.load_asset(f"{TEX_MAT_PKG}/T_WoodenBuckler_TannedHide_Normal")
    if not (tex_bc and tex_orm and tex_nrm):
        raise RuntimeError(f"Missing TannedHide source textures under {TEX_MAT_PKG}")

    if L.does_asset_exist(LEATHER_MAT_PATH):
        mat = u.load_asset(LEATHER_MAT_PATH)
        M.delete_all_material_expressions(mat)
    else:
        factory = u.MaterialFactoryNew()
        mat = A.create_asset(LEATHER_MAT_NAME, MAT_PKG, u.Material, factory)
    if not mat:
        raise RuntimeError(f"Failed to create {LEATHER_MAT_PATH}")

    def node(cls_name: str, x: int, y: int, **props):
        n = M.create_material_expression(mat, getattr(u, "MaterialExpression" + cls_name), x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(src, dst, dst_pin: str = ""):
        n, out_pin = src if isinstance(src, tuple) else (src, "")
        if not M.connect_material_expressions(n, out_pin, dst, dst_pin):
            raise RuntimeError(f"Wire failed: {n.get_name()}.{out_pin} -> {dst.get_name()}.{dst_pin}")

    def wire_out(src, prop_name: str):
        n, out_pin = src if isinstance(src, tuple) else (src, "")
        if not M.connect_material_property(n, out_pin, getattr(u.MaterialProperty, "MP_" + prop_name)):
            raise RuntimeError(f"Output wire failed: {n.get_name()}.{out_pin} -> MP_{prop_name}")

    uv = node("TextureCoordinate", -760, 0)

    # BaseColor: TannedHide oiled dark-brown full-grain leather with subtle warm chestnut calibration
    s_bc = node("TextureSample", -520, -240, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, s_bc, "UVs")
    tint = node("Constant3Vector", -520, -40, constant=u.LinearColor(1.12, 0.96, 0.85, 1.0))
    mul_bc = node("Multiply", -240, -180)
    wire((s_bc, "RGB"), mul_bc, "A")
    wire(tint, mul_bc, "B")
    wire_out(mul_bc, "BASE_COLOR")

    # Metallic = 0.0, Specular = 0.35 (matte oiled leather, zero plastic glare)
    c_met = node("Constant", -240, 20, r=0.0)
    wire_out(c_met, "METALLIC")
    c_spec = node("Constant", -240, 100, r=0.35)
    wire_out(c_spec, "SPECULAR")

    # ORM: R=AO, G=Roughness remapped to matte oiled leather band [0.62, 0.82]
    s_orm = node("TextureSample", -520, 200, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, s_orm, "UVs")
    r_min = node("Constant", -420, 380, r=0.62)
    r_max = node("Constant", -420, 450, r=0.82)
    lerp_r = node("LinearInterpolate", -220, 240)
    wire(r_min, lerp_r, "A")
    wire(r_max, lerp_r, "B")
    wire((s_orm, "G"), lerp_r, "Alpha")
    wire_out(lerp_r, "ROUGHNESS")
    wire_out((s_orm, "R"), "AMBIENT_OCCLUSION")

    # Normal: UV0 DirectX normal from T_WoodenBuckler_TannedHide_Normal
    s_nrm = node("TextureSample", -520, 520, texture=tex_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv, s_nrm, "UVs")
    wire_out((s_nrm, "RGB"), "NORMAL")

    M.recompile_material(mat)
    L.set_metadata_tag(mat, "Shield.Revision", REVISION)
    L.set_metadata_tag(mat, "Shield.AuthorSource", str(SRC_FBX))
    if not L.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save {LEATHER_MAT_PATH}")
    u.log(f"LIGHTWEIGHT_GRIP_MAT_SAVED {mat.get_path_name()}")
    return mat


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
    mat_iron = u.load_asset(IRON_MAT_PATH)
    if not mat_iron:
        raise RuntimeError(f"Missing base iron material: {IRON_MAT_PATH}")

    mat_leather = build_grip_leather_material()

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
            u.log(f"LIGHTWEIGHT_GRIP_SCALE_FIX raw_span={span:.4f} -> scale=100.0")
            mesh = import_static_mesh(SRC_FBX, ASSET_NAME, 100.0)

        slots = mesh.get_editor_property("static_materials")
        if len(slots) != 2:
            raise RuntimeError(f"Expected 2 material slots on lightweight grip, got {len(slots)}")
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
        L.set_metadata_tag(mesh, "Shield.AuthorSource", str(SRC_FBX))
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
            raise RuntimeError(f"Expected >=3 LODs, got {lods}")
        if SLOT_IRON not in rslots or SLOT_LEATHER not in rslots:
            raise RuntimeError(f"Missing expected slots ({SLOT_IRON}, {SLOT_LEATHER}), got {rslots}")
        if not all(rslots.values()):
            raise RuntimeError(f"Null material on slot: {rslots}")

        mesh_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{ASSET_NAME}.uasset"
        mat_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Materials" / f"{LEATHER_MAT_NAME}.uasset"
        receipt = {
            "revision": REVISION,
            "complete": True,
            "package": reloaded.get_path_name(),
            "materials": {
                SLOT_IRON: mat_iron.get_path_name(),
                SLOT_LEATHER: mat_leather.get_path_name(),
            },
            "fbx_source": str(SRC_FBX),
            "fbx_sha256": sha256_file(SRC_FBX),
            "uasset_disk": str(mesh_disk),
            "uasset_bytes": mesh_disk.stat().st_size if mesh_disk.exists() else 0,
            "uasset_sha256": sha256_file(mesh_disk) if mesh_disk.exists() else "",
            "leather_mat_disk": str(mat_disk),
            "leather_mat_bytes": mat_disk.stat().st_size if mat_disk.exists() else 0,
            "leather_mat_sha256": sha256_file(mat_disk) if mat_disk.exists() else "",
            "material_slots": rslots,
            "lod_count": lods,
            "lod0_verts": verts0,
            "bounds_min_cm": [round(rbb.min.x, 2), round(rbb.min.y, 2), round(rbb.min.z, 2)],
            "bounds_max_cm": [round(rbb.max.x, 2), round(rbb.max.y, 2), round(rbb.max.z, 2)],
            "size_cm": rsize,
        }
        receipt_path = RECEIPT_DIR / "import_receipt.json"
        receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
        u.log(f"LIGHTWEIGHT_GRIP_UE_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} slots={rslots} receipt={receipt_path}")
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")


if __name__ == "__main__":
    main()
