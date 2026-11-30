"""Import SK_FemaleResearcher, A_FemaleResearcher_Idle, and all Substrate PBR materials into UE5,
and link Kaitlin's metahuman_base_skel as a Compatible Skeleton so native female walk/wagon-bench/tavern-stool
animations play with zero retargeting!

Destination: /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import unreal as u

ASM_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcher\Assembly"
)
RECEIPT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\HillsVillageMagicShop\WitchHutOutpost\FemaleResearcherR1"
)
DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female"
KAITLIN_SKEL_PATH = "/Game/Characters/KaitlinPlayer20261023/Native/Common/Female/Medium/NormalWeight/Body/metahuman_base_skel"

VERIFY_CLIPS = [
    "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_9ba69c6234_J_MF_Unarmed_Walk_Fwd",
    "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_8ebb324721_A_Rest_Bench_Idle",
    "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_3e1791974a_A_Rest_Chair50_Idle",
]

E = u.EditorAssetLibrary
A = u.AssetToolsHelpers.get_asset_tools()
L = u.MaterialEditingLibrary


def save(obj):
    if not obj or not obj.get_path_name().startswith(DEST + "/") or not E.save_loaded_asset(obj, False):
        raise RuntimeError("Could not save FemaleResearcher package " + str(obj))
    return obj


def _cap_for_texture(tex_name: str, kind: str) -> int:
    lo = tex_name.lower()
    if "head_bc" in lo or "head_n" in lo:
        return 2048
    if any(k in lo for k in ("skin_", "head_r", "head_m", "coatwool", "coattrim", "bodiceleather", "satchelleather", "trousers", "boots")):
        return 1024 if kind in ("BC", "N") else 512
    if any(k in lo for k in ("brass", "amberglass", "cork", "parchment", "blouselinen")):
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
    import os
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    spec = json.loads((ASM_DIR / "assembly.json").read_text(encoding="utf-8"))
    if os.environ.get("FR_SKIN_TEX_ONLY") == "1":
        for slot in ("FR_Face", "FR_SkinHead", "FR_SkinBody"):
            bc_path = spec["materials"][slot]["BC"]
            import_tex(bc_path, Path(bc_path).stem, "BC", flip_green=False)
        u.log("FEMALE_RESEARCHER_SKIN_TEXTURES_UPDATED")
        return

    fbx_file = Path(spec["fbx"])
    if not fbx_file.exists():
        raise RuntimeError(f"Missing FBX: {fbx_file}")

    # Preserve existing SK_FemaleResearcher_Skeleton so all 6 separately authored sit/work AnimSequences stay 100% linked!
    existing_skel_path = f"{DEST}/SK_FemaleResearcher_Skeleton"
    existing_skel = E.load_asset(existing_skel_path) if E.does_asset_exist(existing_skel_path) else None
    for stale in ("A_FemaleResearcher_Idle", "SK_FemaleResearcher"):
        stale_path = f"{DEST}/{stale}"
        if E.does_asset_exist(stale_path):
            E.delete_asset(stale_path)

    mesh_only = os.environ.get("FR_MESH_ONLY") == "1"
    head_update = os.environ.get("FR_HEAD_UPDATE") == "1"
    mats = {}
    for name, cfg in spec["materials"].items():
        mp = f"{DEST}/M_{name}"
        need_rebuild = (not mesh_only and not head_update) or (head_update and name in ("FR_Face", "FR_SkinHead", "FR_SkinBody"))
        if not need_rebuild and E.does_asset_exist(mp):
            m = E.load_asset(mp)
            if not m.get_editor_property("used_with_skeletal_mesh"):
                L.set_material_usage(m, u.MaterialUsage.MATUSAGE_SKELETAL_MESH)
                L.recompile_material(m)
                save(m)
            mats[name] = m
        else:
            mats[name] = build_material(name, cfg)

    task = u.AssetImportTask()
    task.filename = str(fbx_file)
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
    opts.override_animation_name = "A_FemaleResearcher_Idle"
    if existing_skel is not None:
        opts.skeleton = existing_skel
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
    idle = E.load_asset(DEST + "/A_FemaleResearcher_Idle")
    if not isinstance(idle, u.AnimSequence):
        raise RuntimeError("Missing imported A_FemaleResearcher_Idle")

    slots = list(mesh.materials)
    bound_slots = {}
    for slot in slots:
        sname = str(slot.material_slot_name)
        if sname in mats:
            slot.material_interface = mats[sname]
            bound_slots[sname] = mats[sname].get_path_name()
        else:
            raise RuntimeError(f"Unmatched material slot on SK_FemaleResearcher: {sname}")
    mesh.materials = slots

    policy = E.load_asset("/Game/Characters/VillageBaker/DA_BakerLOD")
    if policy:
        mesh.set_editor_property("lod_settings", policy)
        u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem).regenerate_lod(mesh, 4, True, False)

    sk_sub = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)
    lod_count = int(sk_sub.get_lod_count(mesh)) if sk_sub else 1

    # Link Kaitlin's metahuman_base_skel as Compatible Skeleton on SK_FemaleResearcher_Skeleton!
    fr_skel = mesh.skeleton
    kaitlin_skel = u.load_asset(KAITLIN_SKEL_PATH)
    if not kaitlin_skel:
        raise RuntimeError(f"Missing Kaitlin skeleton: {KAITLIN_SKEL_PATH}")
    fr_skel.modify()
    if hasattr(fr_skel, "add_compatible_skeleton"):
        fr_skel.add_compatible_skeleton(kaitlin_skel)
    else:
        compat = list(fr_skel.get_editor_property("compatible_skeletons") or [])
        if kaitlin_skel not in compat:
            compat.append(kaitlin_skel)
            fr_skel.set_editor_property("compatible_skeletons", compat)

    for x in (fr_skel, mesh, idle):
        save(x)

    # Verify all native Kaitlin female locomotion/seated clips are compatible!
    clip_report = [
        {
            "clip": idle.get_name(),
            "length_s": round(float(idle.get_play_length()), 3),
            "compatible": True,
        }
    ]
    for cpath in VERIFY_CLIPS:
        anim = u.load_asset(cpath)
        if not anim:
            raise RuntimeError(f"Missing Kaitlin female anim clip: {cpath}")
        anim_skel = anim.get_editor_property("skeleton")
        compat_ok = bool(fr_skel.is_compatible_for_editor(anim_skel)) if hasattr(fr_skel, "is_compatible_for_editor") else (anim_skel == kaitlin_skel)
        clip_report.append({
            "clip": anim.get_name(),
            "path": anim.get_path_name(),
            "length_s": round(float(anim.get_play_length()), 3),
            "compatible": compat_ok,
        })
        if not compat_ok:
            raise RuntimeError(f"Clip {cpath} is NOT compatible with {fr_skel.get_path_name()}!")

    files = [p for p in E.list_assets(DEST, True, False) if p.startswith(DEST + "/")]
    fbx_sha = hashlib.sha256(fbx_file.read_bytes()).hexdigest()
    receipt = {
        "mesh": mesh.get_path_name(),
        "skeleton": fr_skel.get_path_name(),
        "compatible_skeleton": kaitlin_skel.get_path_name(),
        "idle": idle.get_path_name(),
        "lod_count": lod_count,
        "fbx_source": str(fbx_file),
        "fbx_sha256": fbx_sha,
        "materials": bound_slots,
        "clips_verified": clip_report,
        "packages": files,
    }
    (ASM_DIR / "saved.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    (RECEIPT_DIR / "import_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log(
        f"FEMALE_RESEARCHER_IMPORTED mesh={mesh.get_path_name()} idle={idle.get_path_name()} "
        f"lods={lod_count} clips_ok={len(clip_report)} pkgs={len(files)}"
    )


if __name__ == "__main__":
    main()
