"""Retarget J_Knockdown_Standing onto Kaitlin via RTG_Jason_Kaitlin, verify floor clearance,
extract Kaitlin's furniture_camera_tracks/Knockdown eye path, and publish into player_body.json.

Run via headless UE 5.8 Python commandlet with UE_SKIP_UBT_SDK_SETUP=1.
"""
from __future__ import annotations

import hashlib
import json
import math
import runpy
import time
from pathlib import Path

import unreal as u

ROOT = Path(u.Paths.project_dir()).resolve()
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\PlayerKnockdown3P20261209")
PROD_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = PROD_DIR / "kaitlin_knockdown_receipt.json"

JASON_CLIP_PATH = "/Game/Characters/JasonPlayer20261003/Knockdown20261114/Animations/J_Knockdown_Standing"
JASON_MESH_PATH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
KAITLIN_MESH_PATH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"
RTG_PATH = "/Game/Characters/KaitlinPlayer20261023/Motion/Rig/RTG_Jason_Kaitlin"
DEST_DIR = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations"
FINAL_NAME = "K_Knockdown_Standing"
FINAL_ASSET = f"{DEST_DIR}/{FINAL_NAME}"
AUTHOR_TAG = "PlayerKnockdown3P20261209"

EAL = u.EditorAssetLibrary


def finish_compression() -> None:
    try:
        u.AssetCompilingManager.get_asset_compiling_manager().finish_all_compilation()
    except Exception:
        pass
    time.sleep(0.25)


def sample_clip_world(mesh: u.SkeletalMesh, clip: u.AnimSequence, n_samples: int) -> tuple[list[dict], u.Quat]:
    """Sample bone component-space transforms across [0, duration] using a temporary preview actor."""
    eas = u.get_editor_subsystem(u.EditorActorSubsystem)
    actor = eas.spawn_actor_from_class(u.SkeletalMeshActor, u.Vector(0, 0, 0), u.Rotator(0, 0, 0))
    comp = actor.skeletal_mesh_component
    comp.set_skeletal_mesh_asset(mesh)
    comp.set_update_animation_in_editor(True)
    comp.set_editor_property("visibility_based_anim_tick_option", u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES)

    # Read bind head orientation in component space before playing clip
    bind_head_q = comp.get_socket_transform("head", u.RelativeTransformSpace.RTS_COMPONENT).rotation

    dur = float(clip.get_play_length())
    bones_to_track = ["pelvis", "spine_03", "spine_05", "head", "foot_l", "foot_r", "ball_l", "ball_r", "hand_l", "hand_r"]
    rows = []
    for k in range(n_samples):
        t = dur * k / max(1, n_samples - 1)
        # Double-call flushes the single-node evaluator immediately onto exact time t (zero 1-frame lag).
        comp.override_animation_data(clip, is_looping=False, is_playing=True, position=t, play_rate=0.0)
        comp.set_position(t, False)
        comp.override_animation_data(clip, is_looping=False, is_playing=True, position=t, play_rate=0.0)
        row = {"t": round(t, 4)}
        for b in bones_to_track:
            tr = comp.get_socket_transform(b, u.RelativeTransformSpace.RTS_COMPONENT)
            row[b] = [round(float(tr.translation.x), 3), round(float(tr.translation.y), 3), round(float(tr.translation.z), 3)]
            if b == "head":
                row["head_q"] = tr.rotation
        rows.append(row)

    actor.destroy_actor()
    return rows, bind_head_q


def main() -> None:
    jason_clip = u.load_asset(JASON_CLIP_PATH)
    jason_mesh = u.load_asset(JASON_MESH_PATH)
    kaitlin_mesh = u.load_asset(KAITLIN_MESH_PATH)
    rtg = u.load_asset(RTG_PATH)
    if not (jason_clip and jason_mesh and kaitlin_mesh and rtg):
        raise RuntimeError(f"Missing assets: clip={jason_clip} jason={jason_mesh} kaitlin={kaitlin_mesh} rtg={rtg}")

    # Prefer the exact target skeletal mesh configured on RTG_Jason_Kaitlin if available
    rtg_source = jason_mesh
    rtg_target = kaitlin_mesh
    try:
        src_rig = rtg.get_source_ik_rig()
        tgt_rig = rtg.get_target_ik_rig()
        if src_rig and src_rig.get_preview_mesh():
            rtg_source = src_rig.get_preview_mesh()
        if tgt_rig and tgt_rig.get_preview_mesh():
            rtg_target = tgt_rig.get_preview_mesh()
    except Exception:
        pass
    u.log(f"KAITLIN_KNOCKDOWN_RTG source={rtg_source.get_path_name()} target={rtg_target.get_path_name()}")

    # Remove previous output owned by us if present
    if EAL.does_asset_exist(FINAL_ASSET):
        existing = u.load_asset(FINAL_ASSET)
        tag = EAL.get_metadata_tag(existing, "PlayerKnockdownAuthor")
        if tag and tag != AUTHOR_TAG:
            raise RuntimeError(f"Refusing to overwrite foreign asset {FINAL_ASSET} (tag={tag})")
        EAL.delete_asset(FINAL_ASSET)

    tmp_prefix = "K_KnockdownTmp_"
    tmp_asset = f"{DEST_DIR}/{tmp_prefix}J_Knockdown_Standing"
    if EAL.does_asset_exist(tmp_asset):
        EAL.delete_asset(tmp_asset)

    inputs = u.IKRetargetBatchOperationInputs()
    inputs.assets_to_retarget = [EAL.find_asset_data(jason_clip.get_path_name())]
    inputs.source_mesh = rtg_source
    inputs.target_mesh = rtg_target
    inputs.ik_retarget_asset = rtg
    inputs.prefix = tmp_prefix
    inputs.target_path = DEST_DIR
    inputs.include_referenced_assets = False
    inputs.overwrite_existing_files = True

    results = u.IKRetargetBatchOperation.run_batch_retarget(inputs)
    finish_compression()

    outputs = [d.get_asset() for d in results if str(d.asset_class_path.asset_name) == "AnimSequence"]
    if len(outputs) != 1:
        raise RuntimeError(f"Expected 1 retargeted AnimSequence, got {len(outputs)}")
    k_clip = outputs[0]

    # Copy root lock / playback properties from Jason clip
    for prop in ("enable_root_motion", "force_root_lock", "root_motion_root_lock", "rate_scale"):
        val = jason_clip.get_editor_property(prop)
        if k_clip.get_editor_property(prop) != val:
            k_clip.set_editor_property(prop, val)

    # Rename to clean permanent path K_Knockdown_Standing
    if k_clip.get_path_name().split(".")[0] != FINAL_ASSET:
        if not EAL.rename_asset(k_clip.get_path_name().split(".")[0], FINAL_ASSET):
            raise RuntimeError(f"Failed renaming {k_clip.get_path_name()} -> {FINAL_ASSET}")
        k_clip = u.load_asset(FINAL_ASSET)

    # Ensure preview mesh matches Kaitlin body mesh
    k_clip.set_preview_skeletal_mesh(kaitlin_mesh)
    EAL.set_metadata_tag(k_clip, "PlayerKnockdownAuthor", AUTHOR_TAG)
    EAL.set_metadata_tag(k_clip, "PlayerKnockdownSource", jason_clip.get_path_name())
    finish_compression()

    # Sample retargeted clip on Kaitlin body mesh (79 samples = 30 Hz @ 2.60 s)
    n_samples = 79
    rows, bind_head_q = sample_clip_world(kaitlin_mesh, k_clip, n_samples)

    # Compute floor clearance metrics
    support = {"pelvis": 9.0, "spine_03": 10.0, "spine_05": 9.0, "head": 9.5, "foot_l": 5.5, "foot_r": 5.5, "ball_l": 1.5, "ball_r": 1.5}
    min_clearance = {}
    lifts = []
    for b, req in support.items():
        min_z = min(r[b][2] for r in rows)
        min_clearance[b] = round(min_z - req, 3)
    for r in rows:
        need = 0.0
        for b, req in support.items():
            need = max(need, req - r[b][2])
        lifts.append(need)

    max_needed_lift = max(lifts)
    u.log(f"KAITLIN_KNOCKDOWN_CLEARANCE_RAW min_clearance={min_clearance} max_needed_lift={max_needed_lift:.2f}cm")

    # Apply smooth upward-only pelvis lift only if Kaitlin's body/feet genuinely sink > 2.0 cm below support
    if max_needed_lift > 2.0:
        # Smooth lift curve (box filter radius 2) so motion stays continuous and only lifts
        smooth_lifts = []
        for i in range(len(lifts)):
            vals = [lifts[j] for j in range(max(0, i - 2), min(len(lifts), i + 3))]
            smooth_lifts.append(max(lifts[i], sum(vals) / len(vals)))
        # Ensure endpoints (standing start/end) stay unshifted
        for i in range(min(3, len(smooth_lifts))):
            w = i / 3.0
            smooth_lifts[i] *= w
            smooth_lifts[-1 - i] *= w

        ctl = k_clip.get_editor_property("controller")
        dm = ctl.get_model()
        n_keys = dm.get_number_of_keys()
        pelvis_pos = []
        pelvis_rot = []
        pelvis_scl = []
        for k in range(n_keys):
            tr = dm.get_bone_track_transform("pelvis", u.FrameNumber(k))
            frac = k / max(1, n_keys - 1)
            fidx = frac * (len(smooth_lifts) - 1)
            i0 = int(math.floor(fidx))
            i1 = min(len(smooth_lifts) - 1, i0 + 1)
            lift = smooth_lifts[i0] + (smooth_lifts[i1] - smooth_lifts[i0]) * (fidx - i0)
            p = tr.translation
            pelvis_pos.append(u.Vector(p.x, p.y, p.z + lift))
            pelvis_rot.append(tr.rotation)
            pelvis_scl.append(tr.scale3d)
        ctl.open_bracket("GroundKaitlinKnockdown", False)
        try:
            ctl.set_bone_track_keys("pelvis", pelvis_pos, pelvis_rot, pelvis_scl, False)
        finally:
            ctl.close_bracket(False)
        finish_compression()
        rows, bind_head_q = sample_clip_world(kaitlin_mesh, k_clip, n_samples)
        for b, req in support.items():
            min_clearance[b] = round(min(r[b][2] for r in rows) - req, 3)
        u.log(f"KAITLIN_KNOCKDOWN_CLEARANCE_LIFTED min_clearance={min_clearance}")

    if not EAL.save_loaded_asset(k_clip, False):
        raise RuntimeError(f"Failed saving {FINAL_ASSET}")

    # Build Kaitlin furniture_camera_tracks/Knockdown using identical head + (head_q * bind_head_q.inv()) * (0, 7, 6) formula
    def q_tuple(q: u.Quat) -> tuple[float, float, float, float]:
        n = math.sqrt(q.x * q.x + q.y * q.y + q.z * q.z + q.w * q.w) or 1.0
        return (q.x / n, q.y / n, q.z / n, q.w / n)

    def q_mul(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> tuple[float, float, float, float]:
        ax, ay, az, aw = a
        bx, by, bz, bw = b
        return (
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
            aw * bw - ax * bx - ay * by - az * bz,
        )

    def q_rot(q: tuple[float, float, float, float], v: tuple[float, float, float]) -> tuple[float, float, float]:
        qx, qy, qz, qw = q
        vx, vy, vz = v
        tx = 2.0 * (qy * vz - qz * vy)
        ty = 2.0 * (qz * vx - qx * vz)
        tz = 2.0 * (qx * vy - qy * vx)
        return (
            vx + qw * tx + (qy * tz - qz * ty),
            vy + qw * ty + (qz * tx - qx * tz),
            vz + qw * tz + (qx * ty - qy * tx),
        )

    bx, by, bz, bw = q_tuple(bind_head_q)
    bind_inv = (-bx, -by, -bz, bw)
    eyes = []
    for r in rows:
        dq = q_mul(q_tuple(r["head_q"]), bind_inv)
        ox, oy, oz = q_rot(dq, (0.0, 7.0, 6.0))
        hp = r["head"]
        eyes.append([round(hp[0] + ox, 3), round(hp[1] + oy, 3), round(hp[2] + oz, 3)])

    max_eye_step = max(
        math.dist(eyes[i], eyes[i - 1]) for i in range(1, len(eyes))
    )
    dur = float(k_clip.get_play_length())
    obj_path = k_clip.get_path_name()
    eye_track = {"animation": obj_path, "duration": round(dur, 4), "eyes": eyes}

    disk_uasset = ROOT / "Content" / (FINAL_ASSET.removeprefix("/Game/") + ".uasset")
    sha = hashlib.sha256(disk_uasset.read_bytes()).hexdigest() if disk_uasset.exists() else ""

    # Publish into player_body.json via field-scoped config_transaction.py
    pb_path = ROOT / "Content/ColdSteelData/player_body.json"
    before = pb_path.read_bytes()
    candidate = json.loads(before.decode("utf-8-sig"))
    kaitlin_node = candidate["body_variants"]["kaitlin"]
    kaitlin_node["clips"]["Knockdown"] = obj_path
    kaitlin_node.setdefault("furniture_camera_tracks", {})["Knockdown"] = eye_track
    commit = runpy.run_path(str(ROOT / "Tools/PlayerBody/config_transaction.py"))["commit"]
    tx_receipt = commit(
        pb_path,
        before,
        candidate,
        owned_paths=[
            ("body_variants", "kaitlin", "clips", "Knockdown"),
            ("body_variants", "kaitlin", "furniture_camera_tracks", "Knockdown"),
        ],
        producer=__file__,
    )

    receipt = {
        "asset": obj_path,
        "duration": round(dur, 4),
        "samples": n_samples,
        "sha256": sha,
        "max_needed_lift_cm": round(max_needed_lift, 3),
        "min_clearance_cm": min_clearance,
        "eye_start_cm": eyes[0],
        "eye_lowest_cm": min(eyes, key=lambda e: e[2]),
        "eye_end_cm": eyes[-1],
        "max_eye_step_cm": round(max_eye_step, 2),
        "config_tx": str(tx_receipt),
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    u.log(f"KAITLIN_KNOCKDOWN_DONE asset={obj_path} dur={dur:.3f}s max_eye_step={max_eye_step:.2f}cm clear={min_clearance}")


if __name__ == "__main__":
    main()
