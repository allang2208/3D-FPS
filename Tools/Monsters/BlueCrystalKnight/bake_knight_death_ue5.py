"""Headless UE 5.8 Native Animation Baker for Boss 侵蚀骑士·Анна Researcher-Style Death (`A_Anna_Death`).
Bakes 110 frames (1.833s @ 60fps, EVEN frame count, 342 bones) directly onto
`/Game/Monsters/MineZombies/BlueCrystalKnight/Animations/A_Anna_Death`
with `set_retarget_source_asset(SK_BlueCrystalKnight)` & sync markers (`OverloadCrack`, `RagdollHandoff`, `KneesFloor`, `TorsoRest`).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import unreal as u

MASTER_JSON = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight\MotionsDeath\A_Anna_Death_60fps.json"
)
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalKnight\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "knight_death_anim_import_receipt.json"

ROOT = "/Game/Monsters/MineZombies/BlueCrystalKnight"
SK_PATH = f"{ROOT}/Meshes/SK_BlueCrystalKnight"
DEST_FOLDER = f"{ROOT}/Animations"
ASSET_NAME = "A_Anna_Death"
ASSET_PATH = f"{DEST_FOLDER}/{ASSET_NAME}"

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def main():
    if not MASTER_JSON.exists():
        raise RuntimeError(f"Missing master JSON: {MASTER_JSON}")

    raw_bytes = MASTER_JSON.read_bytes()
    data = json.loads(raw_bytes.decode("utf-8"))
    tracks: dict[str, list[list[float]]] = data["tracks"]
    fps = int(data["fps"])
    n_frames = int(data["num_frames"])
    events = data.get("events_sec", {})

    sk_knight = u.load_asset(SK_PATH)
    if not isinstance(sk_knight, u.SkeletalMesh):
        raise RuntimeError(f"Missing SK_BlueCrystalKnight at {SK_PATH}")
    skel = sk_knight.get_editor_property("skeleton")

    if EAL.does_asset_exist(ASSET_PATH):
        EAL.delete_asset(ASSET_PATH)

    factory = u.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", skel)
    factory.set_editor_property("preview_skeletal_mesh", sk_knight)
    seq = TOOLS.create_asset(ASSET_NAME, DEST_FOLDER, u.AnimSequence, factory)
    if not isinstance(seq, u.AnimSequence):
        raise RuntimeError(f"Failed creating AnimSequence {ASSET_PATH}")

    ctl = seq.get_editor_property("controller")
    ctl.open_bracket("BakeAnnaDeath60fps", False)
    try:
        ctl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctl.set_number_of_frames(u.FrameNumber(n_frames), False)
        for bone_name, rows in tracks.items():
            ctl.add_bone_curve(bone_name, False)
            pos_k = [u.Vector(float(v[0]), float(v[1]), float(v[2])) for v in rows]
            rot_k = [u.Quat(float(v[3]), float(v[4]), float(v[5]), float(v[6])) for v in rows]
            scl_k = [u.Vector(float(v[7]), float(v[8]), float(v[9])) for v in rows]
            if not ctl.set_bone_track_keys(bone_name, pos_k, rot_k, scl_k, False):
                raise RuntimeError(f"set_bone_track_keys failed for {bone_name}")
    finally:
        ctl.close_bracket(False)

    seq.set_preview_skeletal_mesh(sk_knight)
    seq.set_retarget_source_asset(sk_knight)
    seq.update_retarget_source_asset_data()
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)

    u.AnimationLibrary.add_animation_notify_track(seq, "AnnaDeathEvents")
    for marker, sec in events.items():
        u.AnimationLibrary.add_animation_sync_marker(seq, marker, float(sec), "AnnaDeathEvents")

    EAL.set_metadata_tag(seq, "Anna.MotionSource", "Researcher-Style Overload Fracture + Knees-First Armored Collapse (342-bone Kaitlin Rig)")
    EAL.set_metadata_tag(seq, "Anna.MasterSHA256", hashlib.sha256(raw_bytes).hexdigest())

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError("finalize_authored_animation failed")

    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {ASSET_PATH}")

    # Compressed pose readback check
    eval_opts = u.AnimPoseEvaluationOptions()
    eval_opts.optional_skeletal_mesh = sk_knight
    eval_opts.evaluation_type = u.AnimDataEvalType.COMPRESSED
    eval_opts.incorporate_root_motion_into_pose = False

    readback = {}
    for f in (0, 22, 47, 84, n_frames):
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq, f / float(fps), eval_opts)
        pel = u.AnimPoseExtensions.get_bone_pose(pose, "pelvis", u.AnimPoseSpaces.WORLD)
        hd = u.AnimPoseExtensions.get_bone_pose(pose, "head", u.AnimPoseSpaces.WORLD)
        fl = u.AnimPoseExtensions.get_bone_pose(pose, "foot_l", u.AnimPoseSpaces.WORLD)
        fr = u.AnimPoseExtensions.get_bone_pose(pose, "foot_r", u.AnimPoseSpaces.WORLD)
        readback[f"f{f:03d}"] = {
            "pelvis_z": round(float(pel.translation.z), 2),
            "head_z": round(float(hd.translation.z), 2),
            "min_foot_z": round(min(float(fl.translation.z), float(fr.translation.z)), 2),
        }

    receipt = {
        "feature": "BlueCrystalKnight_DeathAnim_ResearcherStyle_V1",
        "asset": seq.get_path_name(),
        "skeleton": skel.get_path_name(),
        "retarget_source": sk_knight.get_path_name(),
        "fps": fps,
        "num_frames": n_frames,
        "play_length_sec": round(float(seq.get_play_length()), 4),
        "events_sec": events,
        "master_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "compressed_readback": readback,
        "runtime_tested": False,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[ANNA DEATH ANIM BAKED PASS] {seq.get_path_name()} len={seq.get_play_length():.3f}s readback={readback}")


if __name__ == "__main__":
    main()
