"""Import SK_ElfMage, A_ElfMage_Idle, and all Substrate PBR materials into UE5.

Destination: /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

ASM_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage/Assembly")
DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage"
spec = json.loads((ASM_DIR / "assembly.json").read_text(encoding="utf-8"))

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError("Could not save ElfMage package " + str(obj))
    return obj


def _cap_for_texture(tex_name: str, kind: str) -> int:
    lo = tex_name.lower()
    if "head_bc" in lo or "head_n" in lo or "skirt_bc" in lo or "embroidery_bc" in lo:
        return 2048
    if "skin_" in lo or "head_r" in lo or "head_m" in lo or "fabric_" in lo or "skirt_" in lo:
        return 1024
    if any(k in lo for k in ("gold", "amethyst", "lining")):
        return 512 if kind == "BC" else 256
    return 1024 if kind == "BC" else 512


def import_tex(file_path: str, tex_name: str, kind: str, flip_green: bool = False):
    dest_tex_dir = DEST + "/Textures"
    task = u.AssetImportTask()
    task.filename = file_path
    task.destination_path = dest_tex_dir
    task.destination_name = tex_name
    task.automated = True
    task.replace_existing = True
    task.factory = u.TextureFactory()
    A.import_asset_tasks([task])
    objs = task.get_objects()
    if not objs:
        raise RuntimeError(f"Failed texture import: {file_path}")
    tex = objs[0]
    normal = kind == "N"
    color = kind == "BC"
    tex.modify()
    tex.srgb = color
    tex.compression_settings = (
        u.TextureCompressionSettings.TC_NORMALMAP
        if normal
        else (u.TextureCompressionSettings.TC_DEFAULT if color else u.TextureCompressionSettings.TC_MASKS)
    )
    tex.set_editor_property("max_texture_size", _cap_for_texture(tex_name, kind))
    tex.set_editor_property("never_stream", False)
    if normal:
        tex.flip_green_channel = bool(flip_green)
    return save(tex)


def build_material(slot_name: str, cfg: dict):
    mat_name = "M_" + slot_name
    mat_path = f"{DEST}/{mat_name}"
    mat = E.load_asset(mat_path) if E.does_asset_exist(mat_path) else A.create_asset(mat_name, DEST, u.Material, u.MaterialFactoryNew())
    L.delete_all_material_expressions(mat)
    L.set_material_usage(mat, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    slab = L.create_material_expression(mat, u.MaterialExpressionSubstrateShadingModels)
    flip_g = bool(cfg.get("flip_green", False))

    row = 0
    for kind in ("BC", "N", "ORM", "R", "M"):
        fpath = cfg.get(kind)
        if not fpath or not Path(fpath).exists():
            continue
        stem = Path(fpath).stem
        tex = import_tex(fpath, stem, kind, flip_green=flip_g if kind == "N" else False)
        samp = L.create_material_expression(mat, u.MaterialExpressionTextureSample, -420, 220 * row)
        samp.texture = tex
        samp.sampler_type = (
            u.MaterialSamplerType.SAMPLERTYPE_NORMAL
            if kind == "N"
            else (u.MaterialSamplerType.SAMPLERTYPE_COLOR if kind == "BC" else u.MaterialSamplerType.SAMPLERTYPE_MASKS)
        )
        if kind == "BC":
            L.connect_material_expressions(samp, "RGB", slab, "BaseColor")
        elif kind == "N":
            L.connect_material_expressions(samp, "RGB", slab, "Normal")
        elif kind == "ORM":
            L.connect_material_expressions(samp, "G", slab, "Roughness")
            L.connect_material_expressions(samp, "B", slab, "Metallic")
        elif kind == "R":
            L.connect_material_expressions(samp, "R", slab, "Roughness")
        elif kind == "M":
            L.connect_material_expressions(samp, "R", slab, "Metallic")
        row += 1

    if "rough" in cfg:
        rc = L.create_material_expression(mat, u.MaterialExpressionConstant, -320, 220 * row)
        rc.r = float(cfg["rough"])
        L.connect_material_expressions(rc, "", slab, "Roughness")
        row += 1

    em = cfg.get("emissive")
    if em:
        ec = L.create_material_expression(mat, u.MaterialExpressionConstant3Vector, -320, 220 * row)
        r, g, b, strength = em
        ec.constant = u.LinearColor(float(r * strength), float(g * strength), float(b * strength), 1.0)
        L.connect_material_expressions(ec, "", slab, "EmissiveColor")

    L.connect_material_property(slab, "", u.MaterialProperty.MP_FRONT_MATERIAL)
    L.recompile_material(mat)
    return save(mat)


def main():
    for stale in ("A_ElfMage_Idle", "SK_ElfMage", "SK_ElfMage_Skeleton"):
        stale_path = f"{DEST}/{stale}"
        if E.does_asset_exist(stale_path):
            E.delete_asset(stale_path)

    mats = {name: build_material(name, cfg) for name, cfg in spec["materials"].items()}

    task = u.AssetImportTask()
    task.filename = str(ASM_DIR / "SK_ElfMage.fbx")
    task.destination_path = DEST
    task.automated = True
    task.replace_existing = True
    task.save = False
    task.factory = u.FbxFactory()
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = False
    opts.override_animation_name = "A_ElfMage_Idle"
    sk = opts.skeletal_mesh_import_data
    sk.convert_scene = False
    sk.convert_scene_unit = True
    sk.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    opts.anim_sequence_import_data.convert_scene = False
    opts.anim_sequence_import_data.convert_scene_unit = True
    task.options = opts
    A.import_asset_tasks([task])

    objs = task.get_objects()
    mesh = next(x for x in objs if isinstance(x, u.SkeletalMesh))
    idle = E.load_asset(DEST + "/A_ElfMage_Idle")
    if not isinstance(idle, u.AnimSequence):
        raise RuntimeError("Missing imported A_ElfMage_Idle")

    slots = list(mesh.materials)
    for slot in slots:
        sname = str(slot.material_slot_name)
        if sname in mats:
            slot.material_interface = mats[sname]
        else:
            raise RuntimeError(f"Unmatched material slot on SK_ElfMage: {sname}")
    mesh.materials = slots

    policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    if policy:
        mesh.set_editor_property("lod_settings", policy)
        u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).regenerate_lod(mesh, 4, True, False)

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

    for x in (mesh.skeleton, mesh, idle):
        save(x)

    files = [p for p in E.list_assets(DEST, True, False) if p.startswith(DEST + "/")]
    (ASM_DIR / "saved.json").write_text(
        json.dumps(
            {
                "mesh": mesh.get_path_name(),
                "skeleton": mesh.skeleton.get_path_name(),
                "idle": idle.get_path_name(),
                "lod_count": lod_count,
                "packages": files,
                "runtime_tested": False,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    u.log(f"ELF_MAGE_IMPORTED mesh={mesh.get_path_name()} idle={idle.get_path_name()} lods={lod_count} pkgs={len(files)}")


if __name__ == "__main__":
    main()
