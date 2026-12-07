"""Headless UE 5.8 importer for Wooden Buckler Serrated Bladed Rim (锯刃旋锋包边):
  * /Game/Weapons/Shields/WoodenBuckler20261128/Textures/Materials/T_WoodenBuckler_SerratedRim_BaseColor (sRGB, TC_Default)
  * /Game/Weapons/Shields/WoodenBuckler20261128/Textures/Materials/T_WoodenBuckler_SerratedRim_ORM       (Linear, TC_Masks)
  * /Game/Weapons/Shields/WoodenBuckler20261128/Textures/Materials/T_WoodenBuckler_SerratedRim_Normal    (Linear, TC_Normalmap)
  * /Game/Weapons/Shields/WoodenBuckler20261128/Materials/M_WoodenBuckler_SerratedRim
      - Standard SM6 PBR UV0 shader (BaseColor, AO/Roughness/Metallic from ORM, DirectX Normal)
  * /Game/Weapons/Shields/WoodenBuckler20261128/Modules/SM_WoodenBuckler_Rim_Serrated
      - Slot M_WoodenBuckler_Rim -> M_WoodenBuckler_SerratedRim
      - 3 LODs (100% / 55% / 25%), NoCollision (carried by intact circular SM_WoodenBuckler_WoodBody)
"""
import hashlib
import json
from pathlib import Path
import unreal as u

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
MAT_TEX_DIR = ROOT / "Textures" / "Materials"
CONTENT_ROOT = Path(r"F:\FPSGAMEData\Content")
RECEIPT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\WoodenBucklerSerratedRim20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)

PKG_ROOT = "/Game/Weapons/Shields/WoodenBuckler20261128"
MOD_PKG = f"{PKG_ROOT}/Modules"
MAT_PKG = f"{PKG_ROOT}/Materials"
TEX_MAT_PKG = f"{PKG_ROOT}/Textures/Materials"

MAT_NAME = "M_WoodenBuckler_SerratedRim"
MAT_PATH = f"{MAT_PKG}/{MAT_NAME}"
MESH_NAME = "SM_WoodenBuckler_Rim_Serrated"
SLOT_NAME = "M_WoodenBuckler_Rim"
REVISION = "WoodenBucklerSerratedRim20261206-V1"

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


def import_texture(src_path: Path, asset_name: str, is_srgb: bool, compression):
    if not src_path.exists():
        raise RuntimeError(f"Missing texture source: {src_path}")
    task = u.AssetImportTask()
    task.filename = str(src_path)
    task.destination_path = TEX_MAT_PKG
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    A.import_asset_tasks([task])

    tex = u.load_asset(f"{TEX_MAT_PKG}/{asset_name}")
    if not tex:
        raise RuntimeError(f"Failed to import texture {TEX_MAT_PKG}/{asset_name}")
    tex.set_editor_property("srgb", is_srgb)
    tex.set_editor_property("compression_settings", compression)
    L.set_metadata_tag(tex, "Shield.Revision", REVISION)
    L.set_metadata_tag(tex, "Shield.AuthorSource", str(src_path))
    if not L.save_loaded_asset(tex, False):
        raise RuntimeError(f"Failed to save texture {TEX_MAT_PKG}/{asset_name}")
    uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Textures" / "Materials" / f"{asset_name}.uasset"
    u.log(f"SERRATED_RIM_TEX_SAVED {tex.get_path_name()} srgb={is_srgb} size={tex.blueprint_get_size_x()}x{tex.blueprint_get_size_y()}")
    return tex, {
        "package": tex.get_path_name(),
        "source": str(src_path),
        "source_sha256": sha256_file(src_path),
        "uasset_disk": str(uasset_disk),
        "uasset_bytes": uasset_disk.stat().st_size if uasset_disk.exists() else 0,
        "uasset_sha256": sha256_file(uasset_disk) if uasset_disk.exists() else "",
        "size": [int(tex.blueprint_get_size_x()), int(tex.blueprint_get_size_y())],
        "srgb": is_srgb,
    }


def build_serrated_rim_material(tex_bc, tex_orm, tex_nrm):
    if L.does_asset_exist(MAT_PATH):
        mat = u.load_asset(MAT_PATH)
        M.delete_all_material_expressions(mat)
    else:
        factory = u.MaterialFactoryNew()
        mat = A.create_asset(MAT_NAME, MAT_PKG, u.Material, factory)
    if not mat:
        raise RuntimeError(f"Failed to create material {MAT_PATH}")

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

    uv = node("TextureCoordinate", -720, 0)

    # BaseColor
    s_bc = node("TextureSample", -460, -240, texture=tex_bc, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_COLOR)
    wire(uv, s_bc, "UVs")
    wire_out((s_bc, "RGB"), "BASE_COLOR")

    # ORM: R=AO, G=Roughness, B=Metallic
    s_orm = node("TextureSample", -460, 40, texture=tex_orm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_MASKS)
    wire(uv, s_orm, "UVs")
    wire_out((s_orm, "R"), "AMBIENT_OCCLUSION")
    wire_out((s_orm, "G"), "ROUGHNESS")
    wire_out((s_orm, "B"), "METALLIC")

    # Normal (DirectX)
    s_nrm = node("TextureSample", -460, 340, texture=tex_nrm, sampler_type=u.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    wire(uv, s_nrm, "UVs")
    wire_out((s_nrm, "RGB"), "NORMAL")

    M.recompile_material(mat)
    L.set_metadata_tag(mat, "Shield.Revision", REVISION)
    if not L.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed to save material {MAT_PATH}")
    uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Materials" / f"{MAT_NAME}.uasset"
    u.log(f"SERRATED_RIM_MAT_SAVED {mat.get_path_name()}")
    return mat, {
        "package": mat.get_path_name(),
        "uasset_disk": str(uasset_disk),
        "uasset_bytes": uasset_disk.stat().st_size if uasset_disk.exists() else 0,
        "uasset_sha256": sha256_file(uasset_disk) if uasset_disk.exists() else "",
    }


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


def process_mesh(fbx_path: Path, mat):
    if not fbx_path.exists():
        raise RuntimeError(f"Missing FBX source: {fbx_path}")

    mesh = import_static_mesh(fbx_path, MESH_NAME, 1.0)
    bb = mesh.get_bounding_box()
    span = max(bb.max.x - bb.min.x, bb.max.y - bb.min.y, bb.max.z - bb.min.z)
    if span < 5.0:
        u.log(f"SERRATED_RIM_SCALE_FIX raw_span={span:.4f} -> scale=100.0")
        mesh = import_static_mesh(fbx_path, MESH_NAME, 100.0)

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
    L.set_metadata_tag(mesh, "Shield.AuthorSource", str(fbx_path))
    L.set_metadata_tag(mesh, "Shield.MaterialSlot", SLOT_NAME)

    if not L.save_loaded_asset(mesh, False):
        raise RuntimeError(f"Failed to save {MOD_PKG}/{MESH_NAME}")

    reloaded = u.load_asset(f"{MOD_PKG}/{MESH_NAME}")
    rbb = reloaded.get_bounding_box()
    rsize = [round(rbb.max.x - rbb.min.x, 2), round(rbb.max.y - rbb.min.y, 2), round(rbb.max.z - rbb.min.z, 2)]
    lods = int(SM_SUB.get_lod_count(reloaded))
    verts0 = int(SM_SUB.get_number_verts(reloaded, 0))
    rslots = [str(s.material_slot_name) for s in reloaded.get_editor_property("static_materials")]
    if lods < 3 or SLOT_NAME not in rslots:
        raise RuntimeError(f"Readback check failed: lods={lods} slots={rslots}")

    uasset_disk = CONTENT_ROOT / "Weapons" / "Shields" / "WoodenBuckler20261128" / "Modules" / f"{MESH_NAME}.uasset"
    u.log(f"SERRATED_RIM_MESH_SAVED {reloaded.get_path_name()} size={rsize} lods={lods} verts0={verts0} slots={rslots}")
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
    receipt = {
        "revision": REVISION,
        "complete": False,
        "textures": {},
        "material": {},
        "mesh": {},
    }

    tex_bc, receipt["textures"]["BaseColor"] = import_texture(
        MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_BaseColor.png",
        "T_WoodenBuckler_SerratedRim_BaseColor",
        is_srgb=True,
        compression=u.TextureCompressionSettings.TC_DEFAULT,
    )
    tex_orm, receipt["textures"]["ORM"] = import_texture(
        MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_ORM.png",
        "T_WoodenBuckler_SerratedRim_ORM",
        is_srgb=False,
        compression=u.TextureCompressionSettings.TC_MASKS,
    )
    tex_nrm, receipt["textures"]["Normal"] = import_texture(
        MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_Normal.png",
        "T_WoodenBuckler_SerratedRim_Normal",
        is_srgb=False,
        compression=u.TextureCompressionSettings.TC_NORMALMAP,
    )

    mat, receipt["material"] = build_serrated_rim_material(tex_bc, tex_orm, tex_nrm)

    flag = "Interchange.FeatureFlags.Import.FBX"
    prior_flag = u.SystemLibrary.get_console_variable_int_value(flag)
    u.SystemLibrary.execute_console_command(None, f"{flag} 0")
    try:
        receipt["mesh"] = process_mesh(MOD_DIR / f"{MESH_NAME}.fbx", mat)
    finally:
        u.SystemLibrary.execute_console_command(None, f"{flag} {prior_flag}")

    receipt["complete"] = True
    receipt_path = RECEIPT_DIR / "import_receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(f"SERRATED_RIM_IMPORT_ALL_DONE receipt={receipt_path}")


if __name__ == "__main__":
    main()
