"""Headless UE 5.8 (-NullRHI) Importer for:
  1. Elite Monster 「刚被侵蚀的研究员」 (SK_FreshlyCorruptedResearcher):
     - Imports 3-LOD SkeletalMesh (`LOD0 / LOD1 / LOD2`), Skeleton, PhysicsAsset
     - Binds 3 existing Zero-Extra-VRAM materials (`M_Obs_AssistantFemale_Outfit`,
       `MI_CrystalResearcher_HostRock`, `MI_CrystalResearcher_Crystal`)
     - Calls C++ `AFreshlyCorruptedResearcher::PrepareFreshResearcherPhysics(sk, True)` to bake
       the 25-body Hybrid PhysicsAsset (21 female soft-body + 20 joints + 4 rigid head-crystal hulls!)
     - Imports all 8 retargeted 60fps combat/locomotion animations onto `SK_FreshlyCorruptedResearcher_Skeleton`
  2. Wandering Lost Researcher NPC Placeholder Clip (`A_LostResearcher_WanderTwitch`):
     - Imports onto existing `SK_Obs_AssistantFemale_Body_Skeleton` at
       `/Game/Monsters/MineZombies/FreshlyCorruptedResearcher/Animations/A_LostResearcher_WanderTwitch`
       (clean 1-file drop-in replacement target for upcoming Colab HY-Motion zombie-twitching wander clip!)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import unreal as u

SRC_ROOT     = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/FreshlyCorruptedResearcher")
CHAR_EXP_DIR = SRC_ROOT / "Exports" / "Character"
ANIM_EXP_DIR = SRC_ROOT / "Exports" / "Animations"
RECEIPT_PATH = SRC_ROOT / "ue5_fresh_researcher_import_receipt.json"

DEST_ROOT = "/Game/Monsters/MineZombies/FreshlyCorruptedResearcher"
DST_MESH  = f"{DEST_ROOT}/Meshes"
DST_ANIM  = f"{DEST_ROOT}/Animations"

MAT_OUTFIT   = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/Materials/M_Obs_AssistantFemale_Outfit"
MAT_HOSTROCK = "/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_HostRock"
MAT_CRYSTAL  = "/Game/Monsters/MineZombies/BlueCrystalResearcher/Materials/MI_CrystalResearcher_Crystal"
OBS_FEMALE_SKEL = "/Game/ForestPathStudy/VillageRegion/MountainObservatory/Assistants/SK_Obs_AssistantFemale_Body_Skeleton"

EAL    = u.EditorAssetLibrary
TOOLS  = u.AssetToolsHelpers.get_asset_tools()
SK_SUB = u.get_editor_subsystem(u.SkeletalMeshEditorSubsystem)

COMBAT_CLIPS = [
    "A_FreshResearcher_Idle",
    "A_FreshResearcher_Walk",
    "A_FreshResearcher_NeedleVolley",
    "A_FreshResearcher_VeinErupt",
    "A_FreshResearcher_ResonancePulse",
    "A_FreshResearcher_Hit",
    "A_FreshResearcher_Stagger",
    "A_FreshResearcher_Death",
]


def must_load(path: str):
    a = u.load_asset(path)
    if a is None:
        raise RuntimeError(f"Failed to load asset: {path}")
    return a


def save_strict(asset, label: str) -> None:
    if not EAL.save_loaded_asset(asset, only_if_is_dirty=False):
        raise RuntimeError(f"save_loaded_asset FAILED: {label} ({asset.get_path_name()})")


def import_anim_fbx(src_fbx: Path, dst_dir: str, dst_name: str, skel) -> dict:
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    ao = opts.anim_sequence_import_data
    for k, v in (
        ("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME),
        ("import_meshes_in_bone_hierarchy", False),
        ("use_default_sample_rate", False),
        ("custom_sample_rate", 60),
        ("import_bone_tracks", True),
        ("remove_redundant_keys", False),
        ("convert_scene", True),
        ("convert_scene_unit", False),
        ("import_uniform_scale", 1.0),
    ):
        try:
            ao.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = dst_dir
    task.destination_name = dst_name
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    anim = must_load(f"{dst_dir}/{dst_name}")
    save_strict(anim, dst_name)
    return {
        "path": anim.get_path_name(),
        "duration_sec": round(float(anim.get_play_length()), 4),
    }


def main() -> None:
    t0 = time.time()
    print("[UE-FRESH] START import_fresh_researcher_ue5.py", flush=True)
    # Use legacy FBX importer deterministically (matches SymbioticHeart / BlueCrystalResearcher pipeline)
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

    EAL.make_directory(DST_MESH)
    EAL.make_directory(DST_ANIM)

    mat_outfit   = must_load(MAT_OUTFIT)
    mat_hostrock = must_load(MAT_HOSTROCK)
    mat_crystal  = must_load(MAT_CRYSTAL)

    # 1) Import SK_FreshlyCorruptedResearcher LOD0 + Skeleton + PhysicsAsset
    lod0_fbx = CHAR_EXP_DIR / "SK_FreshlyCorruptedResearcher_LOD0.fbx"
    if not lod0_fbx.exists():
        raise FileNotFoundError(lod0_fbx)

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.import_mesh = True
    opts.import_as_skeletal = True
    opts.import_animations = False
    opts.import_materials = False
    opts.import_textures = False
    opts.create_physics_asset = True
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_SKELETAL_MESH
    sd = opts.skeletal_mesh_import_data
    sd.convert_scene = True
    sd.convert_scene_unit = False
    sd.import_uniform_scale = 1.0
    sd.normal_import_method = u.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS_AND_TANGENTS
    for k, v in (
        ("use_t0_as_ref_pose", True),
        ("preserve_smoothing_groups", True),
        ("import_morph_targets", False),
    ):
        try:
            sd.set_editor_property(k, v)
        except Exception:
            pass

    task = u.AssetImportTask()
    task.filename = str(lod0_fbx)
    task.destination_path = DST_MESH
    task.destination_name = "SK_FreshlyCorruptedResearcher"
    task.replace_existing = True
    task.automated = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    sk = must_load(f"{DST_MESH}/SK_FreshlyCorruptedResearcher")
    skel = sk.get_editor_property("skeleton")
    phys = sk.get_editor_property("physics_asset")
    if skel is None or phys is None:
        raise RuntimeError("Missing Skeleton or PhysicsAsset on SK_FreshlyCorruptedResearcher!")

    # Bind exact 3 zero-extra-VRAM materials by slot name
    mats_prop = list(sk.get_editor_property("materials"))
    bound_names = []
    for idx, slot in enumerate(mats_prop):
        sname = str(slot.material_slot_name)
        if "HostRock" in sname:
            slot.material_interface = mat_hostrock
        elif "Crystal" in sname:
            slot.material_interface = mat_crystal
        else:
            slot.material_interface = mat_outfit
        mats_prop[idx] = slot
        bound_names.append(f"{sname}->{slot.material_interface.get_name()}")
    sk.set_editor_property("materials", mats_prop)

    # Import LOD1 & LOD2 cleanly
    lods_imported = []
    for lod_idx in (1, 2):
        lod_fbx = CHAR_EXP_DIR / f"SK_FreshlyCorruptedResearcher_LOD{lod_idx}.fbx"
        if lod_fbx.exists():
            res = SK_SUB.import_lod(sk, lod_idx, str(lod_fbx))
            lods_imported.append({"lod": lod_idx, "result": int(res)})

    # Bake 25-body female soft-body + 4-head-crystal rigid PhysicsAsset via native C++ baker!
    phys_baked = bool(u.FreshlyCorruptedResearcher.prepare_fresh_researcher_physics(sk, True))
    if not phys_baked:
        raise RuntimeError("PrepareFreshResearcherPhysics returned False!")

    save_strict(skel, "SK_FreshlyCorruptedResearcher_Skeleton")
    save_strict(phys, "SK_FreshlyCorruptedResearcher_PhysicsAsset")
    save_strict(sk,   "SK_FreshlyCorruptedResearcher")

    # 2) Import all 8 retargeted combat/locomotion animations onto SK_FreshlyCorruptedResearcher_Skeleton
    combat_anims = {}
    for cname in COMBAT_CLIPS:
        combat_anims[cname] = import_anim_fbx(ANIM_EXP_DIR / f"{cname}.fbx", DST_ANIM, cname, skel)
        print(f"[UE-FRESH] ANIM_OK {cname} dur={combat_anims[cname]['duration_sec']}s", flush=True)

    # 3) Import A_LostResearcher_WanderTwitch onto existing SK_Obs_AssistantFemale_Body_Skeleton!
    obs_skel = must_load(OBS_FEMALE_SKEL)
    wander_rec = import_anim_fbx(
        ANIM_EXP_DIR / "A_LostResearcher_WanderTwitch.fbx",
        DST_ANIM,
        "A_LostResearcher_WanderTwitch",
        obs_skel,
    )
    print(f"[UE-FRESH] WANDER_ANIM_OK dur={wander_rec['duration_sec']}s", flush=True)

    bounds = sk.get_bounds()
    o, e = bounds.origin, bounds.box_extent
    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "skeletal_mesh": sk.get_path_name(),
        "skeleton": skel.get_path_name(),
        "physics_asset": phys.get_path_name(),
        "physics_baked": phys_baked,
        "lod_count": int(SK_SUB.get_lod_count(sk)),
        "lods_imported": lods_imported,
        "bounds_height_cm": round(float(e.z * 2.0), 2),
        "materials_bound": bound_names,
        "combat_animations": combat_anims,
        "wander_animation": wander_rec,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print("UE_FRESH_IMPORT_RECEIPT=" + json.dumps(receipt), flush=True)
    print("[UE-FRESH] DONE", flush=True)


if __name__ == "__main__":
    main()
