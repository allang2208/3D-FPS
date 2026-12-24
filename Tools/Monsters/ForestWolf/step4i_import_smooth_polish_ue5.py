"""
Stage 4i: Headless UE 5.8 (-NullRHI) Import of ALL 8 Smooth-Polished 60fps ForestWolf Clips
and DA_ForestWolf_AnimSet Sync + Interpolation/Sampling Rate Verification!

Imports:
  - A_ForestWolf_Run              (30f / 0.5000s loop, 565 cm/s)
  - A_ForestWolf_RunTurnLeft      (30f / 0.5000s loop, 565 cm/s)
  - A_ForestWolf_RunTurnRight     (30f / 0.5000s loop, 565 cm/s)
  - A_ForestWolf_AttackBite       (50f / 0.8167s)
  - A_ForestWolf_AttackClaw       (56f / 0.9167s)
  - A_ForestWolf_ER_DoubleSnapBite(64f / 1.0500s)
  - A_ForestWolf_ER_DashCarveBite (52f / 0.8500s)
  - A_ForestWolf_AttackPounce     (64f / 1.0500s)
"""
from __future__ import annotations

import json
import time
from pathlib import Path
import unreal as u

ANIM_DIR  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ForestWolf/Animations")
RECEIPT   = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage4_UE5/stage4i_smooth_polish_receipt.json")
DEST_ROOT = "/Game/Monsters/ForestWolf"
DST_ANIM  = f"{DEST_ROOT}/Animations"

u.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

EAL   = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()

IMPORT_CLIPS = (
    "A_ForestWolf_Run",
    "A_ForestWolf_RunTurnLeft",
    "A_ForestWolf_RunTurnRight",
    "A_ForestWolf_AttackBite",
    "A_ForestWolf_AttackClaw",
    "A_ForestWolf_ER_DoubleSnapBite",
    "A_ForestWolf_ER_DashCarveBite",
    "A_ForestWolf_AttackPounce",
)


def must_load(path: str):
    a = u.load_asset(path)
    if not a:
        raise RuntimeError(f"Missing UE asset: {path}")
    return a


def import_anim(src_fbx: Path, asset_name: str, skel, preview_sk) -> dict:
    if not src_fbx.exists():
        raise FileNotFoundError(src_fbx)
    opts = u.FbxImportUI()
    opts.automated_import_should_detect_type = False
    opts.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    opts.import_mesh = False
    opts.import_as_skeletal = False
    opts.import_animations = True
    opts.import_materials = False
    opts.import_textures = False
    opts.skeleton = skel

    ad = opts.anim_sequence_import_data
    ad.set_editor_property("animation_length", u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property("use_default_sample_rate", False)
    ad.set_editor_property("custom_sample_rate", 60)
    ad.set_editor_property("import_bone_tracks", True)
    ad.set_editor_property("remove_redundant_keys", False)
    ad.set_editor_property("convert_scene", True)
    ad.set_editor_property("convert_scene_unit", True)
    ad.set_editor_property("import_uniform_scale", 1.0)

    task = u.AssetImportTask()
    task.filename = str(src_fbx)
    task.destination_path = DST_ANIM
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.replace_existing_settings = True
    task.save = False
    task.options = opts
    TOOLS.import_asset_tasks([task])

    seq = must_load(f"{DST_ANIM}/{asset_name}")
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)
    seq.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
    try:
        seq.set_preview_mesh(preview_sk)
    except Exception:
        pass
    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {asset_name}")
    plen = round(float(seq.get_play_length()), 4)
    interp = str(seq.get_editor_property("interpolation"))
    n_keys = int(seq.get_number_of_sampled_keys()) if hasattr(seq, "get_number_of_sampled_keys") else -1
    print(f"[UE-POLISH-SAVED] {asset_name:34s} play_length={plen:.4f}s keys={n_keys} interp={interp}", flush=True)
    return {"name": asset_name, "play_length_s": plen, "sampled_keys": n_keys, "interpolation": interp}


def main():
    t0 = time.time()
    sk   = must_load(f"{DEST_ROOT}/SK_ForestWolf")
    skel = must_load(f"{DEST_ROOT}/SK_ForestWolf_Skeleton")
    da   = must_load(f"{DEST_ROOT}/DA_ForestWolf_AnimSet")

    imported = [import_anim(ANIM_DIR / f"{cname}.fbx", cname, skel, sk) for cname in IMPORT_CLIPS]

    # Verify interpolation == LINEAR on ALL existing locomotion & idle clips too!
    for extra_name in ("A_ForestWolf_Idle", "A_ForestWolf_Walk", "A_ForestWolf_Trot",
                       "A_ForestWolf_WalkTurnLeft", "A_ForestWolf_WalkTurnRight",
                       "A_ForestWolf_TurnInPlaceLeft", "A_ForestWolf_TurnInPlaceRight"):
        es = must_load(f"{DST_ANIM}/{extra_name}")
        if es.get_editor_property("interpolation") != u.AnimInterpolationType.LINEAR:
            es.set_editor_property("interpolation", u.AnimInterpolationType.LINEAR)
            EAL.save_loaded_asset(es, False)

    idle_seq = must_load(f"{DST_ANIM}/A_ForestWolf_Idle")
    walk_seq = must_load(f"{DST_ANIM}/A_ForestWolf_Walk")
    trot_seq = must_load(f"{DST_ANIM}/A_ForestWolf_Trot")
    run_seq  = must_load(f"{DST_ANIM}/A_ForestWolf_Run")
    if not u.ForestWolfMonster.configure_forest_wolf_anim_set(da, sk, idle_seq, walk_seq, trot_seq, run_seq):
        raise RuntimeError("configure_forest_wolf_anim_set failed!")

    non_melee = (
        "WalkTurnLeft", "WalkTurnRight", "RunTurnLeft", "RunTurnRight",
        "TurnInPlaceLeft", "TurnInPlaceRight", "IdleAlert", "Howl",
        "HitFront", "HitLeft", "HitRight", "StunLoop", "Death",
    )
    clip_map = {u.Name(k): must_load(f"{DST_ANIM}/A_ForestWolf_{k}") for k in non_melee}
    clip_map[u.Name("AttackBite")]      = must_load(f"{DST_ANIM}/A_ForestWolf_ER_DoubleSnapBite")
    clip_map[u.Name("AttackRunBite")]   = must_load(f"{DST_ANIM}/A_ForestWolf_ER_DashCarveBite")
    clip_map[u.Name("AttackClaw")]      = must_load(f"{DST_ANIM}/A_ForestWolf_AttackClaw")
    clip_map[u.Name("AttackQuickBite")] = must_load(f"{DST_ANIM}/A_ForestWolf_AttackBite")
    clip_map[u.Name("AttackPounce")]    = must_load(f"{DST_ANIM}/A_ForestWolf_AttackPounce")

    if not u.ForestWolfMonster.configure_forest_wolf_batch2_actions(da, clip_map):
        raise RuntimeError("configure_forest_wolf_batch2_actions failed!")
    da.set_editor_property("full_turn_yaw_rate", 200.0)
    if not EAL.save_loaded_asset(da, False):
        raise RuntimeError("Failed saving DA_ForestWolf_AnimSet")

    actions = da.get_editor_property("actions")
    slots = {}
    for slot_name in ("Idle", "Walk", "Trot", "Run", "RunTurnLeft", "RunTurnRight",
                      "AttackBite", "AttackRunBite", "AttackClaw", "AttackQuickBite", "AttackPounce"):
        entry = actions[u.Name(slot_name)]
        seq = entry.get_editor_property("sequence")
        slots[slot_name] = {
            "sequence": seq.get_name() if seq else None,
            "play_length_s": round(float(seq.get_play_length()), 4) if seq else 0.0,
            "blend_s": round(float(entry.get_editor_property("blend_seconds")), 3),
            "contact_start_s": round(float(entry.get_editor_property("contact_start_seconds")), 3),
            "contact_end_s": round(float(entry.get_editor_property("contact_end_seconds")), 3),
        }

    receipt = {
        "speeds_cms": {
            "walk": float(da.get_editor_property("walk_speed")),
            "trot": float(da.get_editor_property("trot_speed")),
            "run":  float(da.get_editor_property("run_speed")),
        },
        "imported": imported,
        "slots": slots,
        "elapsed_s": round(time.time() - t0, 2),
    }
    RECEIPT.parent.mkdir(parents=True, exist_ok=True)
    RECEIPT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[SMOOTH-POLISH-UE5-OK]", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
