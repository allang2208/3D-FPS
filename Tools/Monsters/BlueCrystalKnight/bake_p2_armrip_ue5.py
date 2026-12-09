"""Headless UE 5.8 Native Animation Baker for Boss 侵蚀骑士·Анна Phase 2 Arm-Rip & Sky-Throw (`A_Anna_P2_RipLeftArm`).
Bakes 252 frames (4.200s @ 60fps, EVEN frame count, 342 bones) from user-selected Colab Arm-Rip V2 #2 (seed 642)
+ sky-throw choreography directly onto `/Game/Monsters/MineZombies/BlueCrystalKnight/Animations/A_Anna_P2_RipLeftArm`
with `set_retarget_source_asset(SK_BlueCrystalKnight)` & sync markers (`SwordPlant`, `ArmSever`, `ArmThrowRelease`, `SwordRegrab`).
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import unreal as u

MASTER_JSON = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BlueCrystalKnight"
    r"\MotionsColab_ArmRipV2\Masters\A_Anna_P2_RipLeftArm_60fps.json"
)
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\BlueCrystalKnight\V1_20261208")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "p2_armrip_throw_import_receipt.json"

ROOT = "/Game/Monsters/MineZombies/BlueCrystalKnight"
SK_PATH = f"{ROOT}/Meshes/SK_BlueCrystalKnight"
DEST_FOLDER = f"{ROOT}/Animations"
ASSET_NAME = "A_Anna_P2_RipLeftArm"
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
    ctl.open_bracket("BakeAnnaP2ArmRipThrow60fps", False)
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

    u.AnimationLibrary.add_animation_notify_track(seq, "AnnaPhase2Events")
    for marker, sec in events.items():
        u.AnimationLibrary.add_animation_sync_marker(seq, marker, float(sec), "AnnaPhase2Events")

    EAL.set_metadata_tag(seq, "Anna.MotionSource", "Colab HY-Motion-1.0-Lite ArmRipV2 #2 (seed 642) + SkyThrowV1 #4 (seed 704) + Kaitlin-LongGrip IK")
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

    min_foot_z = 999.0
    release_hand_z = 0.0
    for f in (0, 25, 51, 96, 129, 158, 177, 223, 251, 276, 300):
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq, f / float(fps), eval_opts)
        fl = u.AnimPoseExtensions.get_bone_pose(pose, "foot_l", u.AnimPoseSpaces.WORLD)
        fr = u.AnimPoseExtensions.get_bone_pose(pose, "foot_r", u.AnimPoseSpaces.WORLD)
        min_foot_z = min(min_foot_z, float(fl.translation.z), float(fr.translation.z))
        if f == 177:
            hr = u.AnimPoseExtensions.get_bone_pose(pose, "hand_r", u.AnimPoseSpaces.WORLD)
            release_hand_z = float(hr.translation.z)

    receipt = {
        "feature": "BlueCrystalKnight_P2ArmRipThrow_ColabV2_Cand2_Plus_SkyThrowV1_Cand4",
        "asset": seq.get_path_name(),
        "skeleton": skel.get_path_name(),
        "retarget_source": sk_knight.get_path_name(),
        "fps": fps,
        "num_frames": n_frames,
        "play_length_sec": round(float(seq.get_play_length()), 4),
        "events_sec": events,
        "source_colab_armrip_seed": 642,
        "source_colab_skythrow_seed": 704,
        "master_sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "compressed_readback": {
            "min_foot_z_cm": round(min_foot_z, 3),
            "throw_release_hand_r_z_cm": round(release_hand_z, 2),
        },
        "runtime_tested": False,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(
        f"[ANNA P2 ARM-RIP + SKY-THROW BAKED PASS] {seq.get_path_name()} "
        f"len={seq.get_play_length():.3f}s release_hand_r_z={release_hand_z:.1f}cm min_foot_z={min_foot_z:.2f}cm"
    )


if __name__ == "__main__":
    main()
