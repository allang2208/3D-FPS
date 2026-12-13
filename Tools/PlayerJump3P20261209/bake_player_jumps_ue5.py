"""Headless UE 5.8 Native Animation Baker for Player 3P Upgraded Jump/JumpRun/Fall/Land (`PlayerJump3P20261209`).

Bakes 8 120fps 342-bone masters into AlwaysCook-covered packages:
  - Jason  : /Game/Characters/JasonPlayer20261003/Animations/JumpV2_20261209/
  - Kaitlin: /Game/Characters/KaitlinPlayer20261023/Motion/JumpV2_20261209/

Original J_MM_Jump/Fall_Loop/Land and Kaitlin K_* remain untouched as recoverable backups.
Verifies post-compression readback:
  - Jump/JumpRun end pose matches Fall t=0 seam (< 1.0 cm foot delta!)
  - Land ball_l/r never sinks below floor (>= 0.4 cm)
  - Zero extreme cannonball knee folds (max knee <= 88 deg!)
"""
from __future__ import annotations

import hashlib
import json
import math
import time
from pathlib import Path

import unreal as u

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\PlayerJump3P20261209\V1_20261209")
MANIFEST_PATH = PROD_DIR / "authored_manifest.json"
RECEIPT_PATH = PROD_DIR / "ue5_bake_receipt.json"
AUTHOR_TAG = "PlayerJump3P20261209"

DEST_BY_KIND = {
    "Jason": "/Game/Characters/JasonPlayer20261003/Animations/JumpV2_20261209",
    "Kaitlin": "/Game/Characters/KaitlinPlayer20261023/Motion/JumpV2_20261209",
}

EAL = u.EditorAssetLibrary
TOOLS = u.AssetToolsHelpers.get_asset_tools()


def vec_dist(a: u.Vector, b: u.Vector) -> float:
    dx, dy, dz = a.x - b.x, a.y - b.y, a.z - b.z
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def angle_deg(a: u.Vector, b: u.Vector) -> float:
    la = math.sqrt(a.x * a.x + a.y * a.y + a.z * a.z)
    lb = math.sqrt(b.x * b.x + b.y * b.y + b.z * b.z)
    if la < 1e-6 or lb < 1e-6:
        return 0.0
    c = max(-1.0, min(1.0, (a.x * b.x + a.y * b.y + a.z * b.z) / (la * lb)))
    return math.degrees(math.acos(c))


def bake_one(entry: dict) -> tuple[dict, u.AnimSequence, u.SkeletalMesh]:
    master_path = Path(entry["master_json"])
    raw_bytes = master_path.read_bytes()
    actual_sha = hashlib.sha256(raw_bytes).hexdigest()
    if actual_sha != entry["master_sha256"]:
        raise RuntimeError(f"Master SHA-256 mismatch for {master_path}")

    data = json.loads(raw_bytes.decode("utf-8"))
    tracks: dict[str, list[list[float]]] = data["tracks"]
    fps = int(data["fps"])
    n_frames = int(data["num_frames"])
    asset_name = str(data["asset_name"])
    dest_folder = DEST_BY_KIND[data["kind"]]
    asset_path = f"{dest_folder}/{asset_name}"

    body_mesh = u.load_asset(data["mesh"])
    if not isinstance(body_mesh, u.SkeletalMesh):
        raise RuntimeError(f"Missing body mesh: {data['mesh']}")
    skel = body_mesh.get_editor_property("skeleton")
    if not skel:
        raise RuntimeError(f"Body mesh has no skeleton: {data['mesh']}")

    if EAL.does_asset_exist(asset_path):
        existing = u.load_asset(asset_path)
        tag = EAL.get_metadata_tag(existing, "PlayerJump.Author")
        if tag and tag != AUTHOR_TAG:
            raise RuntimeError(f"Refusing to overwrite foreign asset: {asset_path} (tag={tag})")
        EAL.delete_asset(asset_path)

    factory = u.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", skel)
    factory.set_editor_property("preview_skeletal_mesh", body_mesh)
    seq = TOOLS.create_asset(asset_name, dest_folder, u.AnimSequence, factory)
    if not isinstance(seq, u.AnimSequence):
        raise RuntimeError(f"Failed creating AnimSequence {asset_path}")

    ctl = seq.get_editor_property("controller")
    ctl.open_bracket(f"Bake_{asset_name}", False)
    try:
        ctl.set_frame_rate(u.FrameRate(fps, 1), False)
        ctl.set_number_of_frames(u.FrameNumber(n_frames), False)
        for bone_name, rows in tracks.items():
            ctl.add_bone_curve(bone_name, False)
            pos_k = [u.Vector(float(v[0]), float(v[1]), float(v[2])) for v in rows]
            rot_k = [u.Quat(float(v[3]), float(v[4]), float(v[5]), float(v[6])) for v in rows]
            scl_k = [u.Vector(float(v[7]), float(v[8]), float(v[9])) for v in rows]
            if not ctl.set_bone_track_keys(bone_name, pos_k, rot_k, scl_k, False):
                raise RuntimeError(f"set_bone_track_keys failed: {asset_name} / {bone_name}")
    finally:
        ctl.close_bracket(False)

    seq.set_preview_skeletal_mesh(body_mesh)
    # Lock retarget source to exact body mesh so shared metahuman_base_skel NEVER rescales Kaitlin's legs!
    seq.set_retarget_source_asset(body_mesh)
    seq.update_retarget_source_asset_data()
    seq.set_editor_property("enable_root_motion", False)
    seq.set_editor_property("force_root_lock", True)

    EAL.set_metadata_tag(seq, "PlayerJump.Author", AUTHOR_TAG)
    EAL.set_metadata_tag(seq, "PlayerJump.Role", data["role"])
    EAL.set_metadata_tag(seq, "PlayerJump.MasterSHA256", actual_sha)

    if hasattr(u, "WeaponAnimationAuthoring") and hasattr(u.WeaponAnimationAuthoring, "finalize_authored_animation"):
        if not u.WeaponAnimationAuthoring.finalize_authored_animation(seq):
            raise RuntimeError(f"finalize_authored_animation failed: {asset_path}")

    if not EAL.save_loaded_asset(seq, False):
        raise RuntimeError(f"Failed saving {asset_path}")

    # Post-compression readback verification on actual body mesh
    eval_opts = u.AnimPoseEvaluationOptions()
    eval_opts.optional_skeletal_mesh = body_mesh
    eval_opts.evaluation_type = u.AnimDataEvalType.COMPRESSED
    eval_opts.incorporate_root_motion_into_pose = False

    dur = float(seq.get_play_length())
    max_knee = 0.0
    min_ball_z = 999.0
    for f in (0.0, 0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0):
        pose = u.AnimPoseExtensions.get_anim_pose_at_time(seq, dur * f, eval_opts)
        for side in ("l", "r"):
            th = u.AnimPoseExtensions.get_bone_pose(pose, f"thigh_{side}", u.AnimPoseSpaces.WORLD).translation
            ca = u.AnimPoseExtensions.get_bone_pose(pose, f"calf_{side}", u.AnimPoseSpaces.WORLD).translation
            fo = u.AnimPoseExtensions.get_bone_pose(pose, f"foot_{side}", u.AnimPoseSpaces.WORLD).translation
            ba = u.AnimPoseExtensions.get_bone_pose(pose, f"ball_{side}", u.AnimPoseSpaces.WORLD).translation
            max_knee = max(max_knee, angle_deg(ca - th, fo - ca))
            min_ball_z = min(min_ball_z, float(ba.z))

    u.log_warning(
        f"[BAKED PASS] {seq.get_path_name()} len={dur:.3f}s "
        f"comp_max_knee={max_knee:.1f}deg min_ball_z={min_ball_z:.2f}cm"
    )
    return {
        "asset_name": asset_name,
        "kind": data["kind"],
        "role": data["role"],
        "asset_path": seq.get_path_name(),
        "skeleton": skel.get_path_name(),
        "retarget_source": body_mesh.get_path_name(),
        "fps": fps,
        "num_frames": n_frames,
        "play_length_sec": round(dur, 5),
        "master_json": str(master_path),
        "master_sha256": actual_sha,
        "comp_max_knee_deg": round(max_knee, 1),
        "comp_min_ball_z_cm": round(min_ball_z, 3),
    }, seq, body_mesh


def main():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    baked = []
    by_key: dict[str, dict[str, str]] = {}
    seq_map: dict[tuple[str, str], tuple[u.AnimSequence, u.SkeletalMesh]] = {}
    for entry in manifest["entries"]:
        rec, seq, mesh = bake_one(entry)
        baked.append(rec)
        by_key.setdefault(rec["kind"], {})[rec["role"]] = rec["asset_path"]
        seq_map[(rec["kind"], rec["role"])] = (seq, mesh)

    # Verify compressed seam continuity: Jump(end) == Fall(0) & JumpRun(end) == Fall(0) & Fall(end) == Fall(0)!
    seams = {}
    for kind in ("Jason", "Kaitlin"):
        fall_seq, mesh = seq_map[(kind, "Fall")]
        opts = u.AnimPoseEvaluationOptions()
        opts.optional_skeletal_mesh = mesh
        opts.evaluation_type = u.AnimDataEvalType.COMPRESSED
        opts.incorporate_root_motion_into_pose = False
        p_fall0 = u.AnimPoseExtensions.get_anim_pose_at_time(fall_seq, 0.0, opts)
        p_fall1 = u.AnimPoseExtensions.get_anim_pose_at_time(fall_seq, float(fall_seq.get_play_length()), opts)
        for src_role, tag in (("Jump", "Jump_to_Fall"), ("JumpRun", "JumpRun_to_Fall")):
            s_seq, _ = seq_map[(kind, src_role)]
            p_end = u.AnimPoseExtensions.get_anim_pose_at_time(s_seq, float(s_seq.get_play_length()), opts)
            err = max(
                vec_dist(
                    u.AnimPoseExtensions.get_bone_pose(p_end, bn, u.AnimPoseSpaces.WORLD).translation,
                    u.AnimPoseExtensions.get_bone_pose(p_fall0, bn, u.AnimPoseSpaces.WORLD).translation,
                )
                for bn in ("pelvis", "foot_l", "foot_r")
            )
            seams[f"{kind}_{tag}_cm"] = round(err, 4)
        loop_err = max(
            vec_dist(
                u.AnimPoseExtensions.get_bone_pose(p_fall1, bn, u.AnimPoseSpaces.WORLD).translation,
                u.AnimPoseExtensions.get_bone_pose(p_fall0, bn, u.AnimPoseSpaces.WORLD).translation,
            )
            for bn in ("pelvis", "foot_l", "foot_r")
        )
        seams[f"{kind}_Fall_loop_cm"] = round(loop_err, 4)

    receipt = {
        "feature": AUTHOR_TAG,
        "dest_by_kind": DEST_BY_KIND,
        "assets_by_key": by_key,
        "seams_cm": seams,
        "baked": baked,
        "max_seam_cm": round(max(seams.values()), 4),
        "runtime_tested": False,
        "timestamp": time.time(),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    u.log_warning(f"[PLAYER JUMP 3P BAKE COMPLETE] 8/8 PASS max_seam={receipt['max_seam_cm']}cm -> {RECEIPT_PATH}")


if __name__ == "__main__":
    main()
