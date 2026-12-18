"""Step 5: UE 5.8 Headless (-NullRHI) Import of Polished 60fps ChainWatcher AnimSequences
into /Game/Monsters/ChainWatcher/Animations/ (compatible with SK_ChainWatcher_Skeleton).

Automatically imports all available 60fps master FBXs in:
  F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabMotion_20261216/Masters/
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import unreal as u

MASTERS_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabMotion_20261216\Masters")
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\ChainWatcher\ColabMotion_20261216")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "ue5_anims_import_receipt.json"

DEST_ROOT = "/Game/Monsters/ChainWatcher"
ANIM_DEST = f"{DEST_ROOT}/Animations"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL   = u.EditorAssetLibrary

ALL_ANIM_SPECS = [
    ("A_ChainWatcher_Idle",              True),
    ("A_ChainWatcher_Walk",              True),
    ("A_ChainWatcher_Chase",             True),
    ("A_ChainWatcher_Hit",               False),
    ("A_ChainWatcher_Death",             False),
    ("A_ChainWatcher_AttackLanternWhip", False),
    ("A_ChainWatcher_AttackEyeBeam",     False),
    ("A_ChainWatcher_AttackGroundSlam",  False),
]


def import_anim_fbx(fbx_path: Path, anim_name: str, skel, preview_mesh):
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_as_skeletal = False
    opts.import_mesh = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = True
    opts.skeleton = skel

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("do_not_import_curve_with_zero", False)
    ad.set_editor_property("delete_existing_morph_target_curves", False)

    task = u.AssetImportTask()
    task.filename = str(fbx_path)
    task.destination_path = ANIM_DEST
    task.destination_name = anim_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = u.load_asset(f"{ANIM_DEST}/{anim_name}")
    if not seq:
        raise RuntimeError(f"Anim FBX import failed: {ANIM_DEST}/{anim_name} from {fbx_path}")
    seq.set_editor_property("enable_root_motion", False)
    # Lock container root bone (root / root_001) while keeping pelvis 100% free to bob & fall!
    seq.set_editor_property("force_root_lock", True)
    try:
        seq.set_preview_mesh(preview_mesh)
    except Exception:
        pass
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {anim_name}")
    return seq


def main():
    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    EAL.make_directory(ANIM_DEST)

    sk_mesh = u.load_asset(f"{DEST_ROOT}/SK_ChainWatcher")
    sk_skel = u.load_asset(f"{DEST_ROOT}/SK_ChainWatcher_Skeleton")
    if not sk_mesh or not sk_skel:
        raise RuntimeError("Missing SK_ChainWatcher or SK_ChainWatcher_Skeleton!")

    imported = []
    for anim_name, is_loop in ALL_ANIM_SPECS:
        fbx_p = MASTERS_DIR / f"{anim_name}.fbx"
        if not fbx_p.exists():
            u.log(f"SKIP_MISSING_FBX: {fbx_p}")
            continue
        seq = import_anim_fbx(fbx_p, anim_name, sk_skel, sk_mesh)
        try:
            n_frames = int(u.AnimationLibrary.get_num_frames(seq))
        except Exception:
            n_frames = int(round(float(seq.get_play_length()) * 60.0)) + 1
        info = {
            "name": anim_name,
            "path": seq.get_path_name(),
            "loop": is_loop,
            "play_length_s": round(float(seq.get_play_length()), 4),
            "num_frames": n_frames,
        }
        imported.append(info)
        u.log("IMPORTED_CW_ANIM: " + json.dumps(info))

    if not imported:
        raise RuntimeError(f"No ChainWatcher animation FBXs found in {MASTERS_DIR}")

    physics_refreshed = False
    ragdoll_audit_pass = None
    cloth_count = 0
    try:
        cloth_count = len(list(sk_mesh.get_editor_property("mesh_clothing_assets") or []))
    except Exception:
        cloth_count = 0
    try:
        if hasattr(u, "ChainWatcherMonster") and u.ChainWatcherMonster.prepare_chain_watcher_physics(sk_mesh):
            pa = sk_mesh.get_editor_property("physics_asset")
            if pa:
                EAL.save_loaded_asset(pa, False)
            EAL.save_loaded_asset(sk_mesh, False)
            physics_refreshed = True
            u.log(f"CW_PHYSICS_ASSET_REFRESHED=PASS cloth_assets_preserved={cloth_count}")
            if hasattr(u.ChainWatcherMonster, "run_headless_ragdoll_floor_audit"):
                ragdoll_audit_pass = bool(u.ChainWatcherMonster.run_headless_ragdoll_floor_audit())
                u.log(f"CW_HEADLESS_RAGDOLL_AUDIT_PASS={ragdoll_audit_pass}")
    except Exception as exc:
        u.log_warning(f"CW_PHYSICS_ASSET_REFRESH_SKIPPED: {exc}")

    receipt = {
        "monster": "ChainWatcher",
        "dest": ANIM_DEST,
        "skeleton": sk_skel.get_path_name(),
        "animations": imported,
        "physics_refreshed": physics_refreshed,
        "cloth_assets_preserved": cloth_count,
        "headless_ragdoll_audit_pass": ragdoll_audit_pass,
        "runtime_tested": False,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log(f"STEP5_CW_UE5_ANIMS_IMPORT=PASS count={len(imported)}")
    u.SystemLibrary.quit_editor()


if __name__ == "__main__":
    main()
