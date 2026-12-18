"""Step 21: Import Upgraded Colab Chase C4 V2 (60fps) into /Game/Monsters/ChainWatcher/Animations/A_ChainWatcher_Chase
shared by BOTH AChainWatcherMonster (提灯观者) and AEyelessWatcherMonster (无眼观者).

Safe to execute inside a live running UE 5.8 Editor via Tools/AssetPipeline/mcp_call_codex.ps1 -PythonScript
OR headlessly via UnrealEditor-Cmd.exe -run=pythonscript (never calls quit_editor()).
"""
from __future__ import annotations

import json
from pathlib import Path
import unreal as u

FBX_PATH     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabChaseUpgrade_20261218\Masters\A_ChainWatcher_Chase_C4_V2.fbx")
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\ChainWatcher\ColabChaseUpgrade_20261218\ue5_chase_v2_import_receipt.json")
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)

DEST_ROOT = "/Game/Monsters/ChainWatcher"
ANIM_DEST = f"{DEST_ROOT}/Animations"
ANIM_NAME = "A_ChainWatcher_Chase"

TOOLS = u.AssetToolsHelpers.get_asset_tools()
EAL   = u.EditorAssetLibrary


def main():
    if not FBX_PATH.exists():
        raise RuntimeError(f"Missing FBX: {FBX_PATH}")

    u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
    EAL.make_directory(ANIM_DEST)

    sk_lantern = u.load_asset(f"{DEST_ROOT}/SK_ChainWatcher")
    sk_eyeless = u.load_asset(f"{DEST_ROOT}/Eyeless/SK_EyelessWatcher")
    sk_skel    = u.load_asset(f"{DEST_ROOT}/SK_ChainWatcher_Skeleton")
    if not sk_lantern or not sk_eyeless or not sk_skel:
        raise RuntimeError("Missing SK_ChainWatcher, SK_EyelessWatcher, or SK_ChainWatcher_Skeleton!")

    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_as_skeletal = False
    opts.import_mesh = False
    opts.import_materials = False
    opts.import_textures = False
    opts.import_animations = True
    opts.skeleton = sk_skel

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("do_not_import_curve_with_zero", False)
    ad.set_editor_property("delete_existing_morph_target_curves", False)

    task = u.AssetImportTask()
    task.filename = str(FBX_PATH)
    task.destination_path = ANIM_DEST
    task.destination_name = ANIM_NAME
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = u.load_asset(f"{ANIM_DEST}/{ANIM_NAME}")
    if not seq:
        raise RuntimeError(f"Anim FBX import failed: {ANIM_DEST}/{ANIM_NAME}")

    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    try:
        seq.set_preview_mesh(sk_lantern)
    except Exception:
        pass
    if not EAL.save_loaded_asset(seq, False):
        if not u.EditorLoadingAndSavingUtils.save_dirty_packages(False, True):
            raise RuntimeError(f"Failed saving {ANIM_NAME}")

    try:
        n_frames = int(u.AnimationLibrary.get_num_frames(seq))
    except Exception:
        n_frames = int(round(float(seq.get_play_length()) * 60.0)) + 1

    seq_skel = seq.get_editor_property("skeleton")
    lantern_skel = sk_lantern.get_editor_property("skeleton")
    eyeless_skel = sk_eyeless.get_editor_property("skeleton")
    shared_ok = (seq_skel == sk_skel) and (lantern_skel == sk_skel) and (eyeless_skel == sk_skel)

    receipt = {
        "asset": seq.get_path_name(),
        "source_fbx": str(FBX_PATH),
        "backup_prev_fbx": r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher\ColabChaseUpgrade_20261218\Backup_PrevChase_20261218\A_ChainWatcher_Chase_PrevMotionBricks.fbx",
        "play_length_s": round(float(seq.get_play_length()), 4),
        "num_frames": n_frames,
        "enable_root_motion": bool(seq.get_editor_property("enable_root_motion")),
        "force_root_lock": bool(seq.get_editor_property("force_root_lock")),
        "skeleton": seq_skel.get_path_name() if seq_skel else "NONE",
        "shared_by_lantern_watcher": bool(lantern_skel == sk_skel),
        "shared_by_eyeless_watcher": bool(eyeless_skel == sk_skel),
        "shared_ok": bool(shared_ok),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
    u.log("STEP21_CHASE_V2_IMPORT=" + json.dumps(receipt, ensure_ascii=False))
    if not shared_ok:
        raise RuntimeError("Skeleton mismatch between Chase anim, SK_ChainWatcher, and SK_EyelessWatcher!")


if __name__ == "__main__":
    main()
