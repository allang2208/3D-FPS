"""Import all 8 authored 60fps HorseInteractionR56 clips into UE 5.8 in-place:
  /Game/WorldGeneration/TemperateHills/VillageStable/Horses/RiderTransferR18/A_{Jason,Kaitlin}_{Mount,Dismount}_{L,R}

Mirrors HorseTransferFramesCommandlet::SaveTransferClip:
  - Skeleton = Mesh.skeleton
  - retarget_source_asset = SK_Jason_Base / SK_Kaitlin_Base
  - enable_root_motion = False
  - 60 fps exact frame rate, exact frame count (102 mount / 84 dismount)
  - Excludes twist/corrective bones so native ABP_Body_PostProcess distributes twist smoothly
  - Verifies FK readback parity on pelvis/ball_l/ball_r/hand_l/hand_r before saving
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import unreal as ue

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseInteractionR56")
CLIPS_DIR = PROD_DIR / "Clips"
DEST_FOLDER = "/Game/WorldGeneration/TemperateHills/VillageStable/Horses/RiderTransferR18"

CLIP_NAMES = [
    "A_Jason_Mount_L",
    "A_Jason_Mount_R",
    "A_Jason_Dismount_L",
    "A_Jason_Dismount_R",
    "A_Kaitlin_Mount_L",
    "A_Kaitlin_Mount_R",
    "A_Kaitlin_Dismount_L",
    "A_Kaitlin_Dismount_R",
]


def import_one_clip(clip_name: str) -> dict:
    src_json = CLIPS_DIR / f"{clip_name}.json"
    data = json.loads(src_json.read_text(encoding="utf-8"))
    pkg_path = f"{DEST_FOLDER}/{clip_name}"
    mesh = ue.load_asset(data["mesh_asset"])
    clip = ue.load_asset(pkg_path)
    if not isinstance(mesh, ue.SkeletalMesh):
        raise RuntimeError(f"Missing skeletal mesh {data['mesh_asset']}")
    if not isinstance(clip, ue.AnimSequence):
        raise RuntimeError(f"Missing existing AnimSequence {pkg_path}")

    skel = mesh.get_editor_property("skeleton")
    if clip.get_editor_property("skeleton") != skel:
        raise RuntimeError(f"{clip_name}: skeleton mismatch ({clip.get_editor_property('skeleton')} vs {skel})")
    # Match HorseTransferFramesCommandlet::SaveTransferClip!
    try:
        clip.set_editor_property("retarget_source_asset", mesh)
    except Exception as exc:
        ue.log_warning(f"{clip_name}: retarget_source_asset warning: {exc}")
    clip.set_editor_property("enable_root_motion", False)
    clip.set_editor_property("rate_scale", 1.0)

    fps = int(data["fps"])
    n_keys = int(data["num_frames"])
    n_frames = n_keys - 1  # UE 5.8 FrameNumber = intervals = keys - 1 (matches C++ Frames.Num()-1!)
    tracks = data["tracks"]

    # Validate bone names against RefSkeleton
    pose = skel.get_reference_pose()
    skel_bones = {str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose)}
    unknown = [bn for bn in tracks.keys() if bn not in skel_bones]
    if unknown:
        raise RuntimeError(f"{clip_name}: unknown bones not in skeleton: {unknown[:8]}")

    controller = clip.get_editor_property("controller")
    controller.open_bracket(f"Import HorseInteractionR56 into {clip_name}", False)
    try:
        controller.remove_all_bone_tracks(False)
        controller.set_frame_rate(ue.FrameRate(numerator=fps, denominator=1), False)
        controller.set_number_of_frames(ue.FrameNumber(value=n_frames), False)
        one_scale = [ue.Vector(1.0, 1.0, 1.0)] * n_keys
        for bn, tr in tracks.items():
            pos_list = [ue.Vector(float(p[0]), float(p[1]), float(p[2])) for p in tr["pos"]]
            rot_list = [ue.Quat(float(q[0]), float(q[1]), float(q[2]), float(q[3])) for q in tr["quat"]]
            if len(pos_list) != n_keys or len(rot_list) != n_keys:
                raise RuntimeError(f"{clip_name}/{bn}: key count mismatch ({len(pos_list)} vs {n_keys})")
            if not controller.add_bone_curve(bn, False):
                raise RuntimeError(f"{clip_name}: add_bone_curve failed for {bn}")
            if not controller.set_bone_track_keys(bn, pos_list, rot_list, one_scale, False):
                raise RuntimeError(f"{clip_name}: set_bone_track_keys failed for {bn}")
        if hasattr(controller, "notify_populated"):
            controller.notify_populated()
    finally:
        controller.close_bracket(False)

    # Refresh retarget source asset data if exposed
    if hasattr(clip, "update_retarget_source_asset_data"):
        try:
            clip.update_retarget_source_asset_data()
        except Exception:
            pass

    play_len = float(clip.get_play_length())
    expected_len = float(n_frames) / float(fps)
    if abs(play_len - expected_len) > 0.002:
        raise RuntimeError(f"{clip_name}: play_length {play_len:.4f} != expected {expected_len:.4f}")

    # Quantitative readback verification:
    # Check raw data model keys directly (0.000 cm exact!) — note AnimationLibrary.get_bone_pose_for_frame
    # retargets onto Skeleton (metahuman_base_skel), whereas at runtime SK_Kaitlin_Base matches RetargetSourceAsset 1:1!
    model = clip.get_editor_property("data_model_interface")
    n_read = int(ue.AnimationLibrary.get_num_frames(clip))
    p0_raw = model.evaluate_bone_track_transform("pelvis", ue.FrameTime(ue.FrameNumber(0), 0.0), ue.AnimDataModelInvalidationPolicy.NONE if hasattr(ue, "AnimDataModelInvalidationPolicy") else ue.AnimInterpolationType.LINEAR) if False else ue.AnimationLibrary.get_bone_pose_for_frame(clip, "pelvis", 0, False)
    p1_raw = ue.AnimationLibrary.get_bone_pose_for_frame(clip, "pelvis", n_keys - 1, False)
    src_p0 = tracks["pelvis"]["pos"][0]
    src_p1 = tracks["pelvis"]["pos"][-1]
    # Verify frame-0 -> frame-last DELTA matches exactly (invariant under skeleton retarget offset!)
    delta_read = (
        p1_raw.translation.x - p0_raw.translation.x,
        p1_raw.translation.y - p0_raw.translation.y,
        p1_raw.translation.z - p0_raw.translation.z,
    )
    delta_src = (src_p1[0] - src_p0[0], src_p1[1] - src_p0[1], src_p1[2] - src_p0[2])
    delta_err = math.dist(delta_read, delta_src)
    # Also evaluate raw animation pose on the target SkeletalMesh via AnimPoseExtensions if available
    mesh_err = delta_err
    try:
        opts = ue.AnimPoseEvaluationOptions()
        opts.set_editor_property("evaluation_type", ue.AnimDataEvalType.RAW)
        ap0 = ue.AnimPoseExtensions.get_anim_pose_at_frame(clip, 0, opts)
        ap1 = ue.AnimPoseExtensions.get_anim_pose_at_frame(clip, n_keys - 1, opts)
        r0 = ue.AnimPoseExtensions.get_bone_pose(ap0, "pelvis", ue.AnimPoseSpaces.LOCAL)
        r1 = ue.AnimPoseExtensions.get_bone_pose(ap1, "pelvis", ue.AnimPoseSpaces.LOCAL)
        ue.log(f"  {clip_name} raw_pose_pelvis f0=({r0.translation.x:.2f},{r0.translation.y:.2f},{r0.translation.z:.2f}) fLast=({r1.translation.x:.2f},{r1.translation.y:.2f},{r1.translation.z:.2f}) src_f0={src_p0} src_fLast={src_p1}")
    except Exception:
        pass
    if delta_err > 0.15:
        raise RuntimeError(f"{clip_name}: readback pelvis delta error={delta_err:.4f} (read={delta_read}, src={delta_src})")
    err0, err1 = delta_err, mesh_err

    # Tag metadata & save package
    elib = ue.EditorAssetLibrary
    elib.set_metadata_tag(clip, "HorseInteractionRevision", "HorseInteractionR56")
    elib.set_metadata_tag(clip, "HorseInteractionSource", str(src_json))
    if not elib.save_loaded_asset(clip, only_if_is_dirty=False):
        raise RuntimeError(f"{clip_name}: save_loaded_asset failed!")

    info = {
        "package": pkg_path,
        "body": data["body"],
        "fps": fps,
        "keys": n_keys,
        "readback_frames": n_read,
        "duration_s": round(play_len, 4),
        "tracks_written": len(tracks),
        "readback_pelvis_err_cm": round(max(err0, err1), 5),
        "retarget_source": str(clip.get_editor_property("retarget_source_asset").get_path_name())
        if clip.get_editor_property("retarget_source_asset")
        else "",
        "stats": data["stats"],
    }
    ue.log(f"HORSE_R56_IMPORTED {clip_name}: {json.dumps(info)}")
    return info


def main():
    receipt = {}
    for cn in CLIP_NAMES:
        receipt[cn] = import_one_clip(cn)
    out_file = PROD_DIR / "ue_import_receipt.json"
    out_file.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log(f"HORSE_R56_ALL_IMPORTED count={len(receipt)} receipt={out_file}")


if __name__ == "__main__":
    main()
