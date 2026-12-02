"""FPSGAME Mutant3 Motion V3 Blender 5.1 Polisher, 30-Bone Claw Animator & Textured A/B GIF Renderer.

Reads the 11 generated HY-Motion 1.0 `.npz` clips from `RawColab/<Clip>/Candidates/`,
performs smart clip extraction / timing alignment / 60fps SLERP / smoothing / 2-bone leg IK
foot locking / second-order spring inertia / 30-bone feral claw articulation, exports clean
60fps UE5 FBXs into `Masters/`, and renders real-textured side-by-side OLD vs NEW V3 GIFs
into `F:/FPSGAMEData/ArtReviews/Mutant3MotionV3_20261201/`.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    import bpy
    from mathutils import Matrix, Quaternion, Vector
except ImportError as exc:
    raise SystemExit("Must run inside Blender 5.1 (`blender --background --python ...`).") from exc

TOOLS_MOTION = Path(r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
if str(TOOLS_MOTION) not in sys.path:
    sys.path.insert(0, str(TOOLS_MOTION))

import retarget_polish_blender as rpb  # noqa: E402


# ---------------------------------------------------------------------------
# Smart Clip Selection & Combat Timing Alignment (30fps SMPL-H before 60fps)
# ---------------------------------------------------------------------------


def pick_best_npz(cand_dir: Path, extract_mode: str, preferred_name: str = "") -> Path:
    if preferred_name:
        pref = cand_dir / preferred_name
        if pref.exists():
            return pref
    npzs = sorted(cand_dir.glob("*.npz"))
    if len(npzs) == 1:
        return npzs[0]

    best_p = npzs[0]
    best_score = -1e18
    for p in npzs:
        d = np.load(str(p), allow_pickle=True)
        j3 = np.asarray(d["joints3d"], dtype=np.float64)[:, :22, :]
        fps = float(d["fps"]) if "fps" in d else 30.0
        dt = 1.0 / max(fps, 1.0)
        # Foot slide penalty
        feet = j3[:, [7, 8, 10, 11], :]
        min_y = float(np.min(feet[:, :, 1]))
        in_c = (feet[:-1, :, 1] <= min_y + 0.06) & (feet[1:, :, 1] <= min_y + 0.06)
        slide = float(np.mean(np.linalg.norm(np.diff(feet[:, :, [0, 2]], axis=0), axis=-1)[in_c]) / dt * 100.0) if np.any(in_c) else 0.0
        # Hand expressiveness reward for attacks/pounce
        rh_vel = np.linalg.norm(np.diff(j3[:, 21, :], axis=0), axis=-1) / dt
        lh_vel = np.linalg.norm(np.diff(j3[:, 20, :], axis=0), axis=-1) / dt
        peak_arm = float(max(np.max(rh_vel), np.max(lh_vel)))
        # Pelvis vertical articulation (crouch/bounce)
        hip_span = float(np.ptp(j3[:, 0, 1]))
        if extract_mode == "align_peak":
            score = peak_arm * 2.5 + hip_span * 8.0 - slide * 0.04
        elif extract_mode == "best_cycle":
            score = hip_span * 10.0 + peak_arm * 0.8 - slide * 0.06
        else:
            score = hip_span * 12.0 + peak_arm * 0.5 - slide * 0.05
        if score > best_score:
            best_score = score
            best_p = p
    return best_p


def extract_and_retime(
    Q: np.ndarray,
    trans: np.ndarray,
    joints3d: np.ndarray,
    src_fps: float,
    clip_cfg: Dict[str, Any],
) -> Tuple[np.ndarray, np.ndarray]:
    """Slice best sub-window (best stride cycle / peak-aligned strike / active span) & retime to target_duration."""
    T = Q.shape[0]
    mode = clip_cfg.get("extract_mode", "retime_active")
    target_dur = float(clip_cfg.get("target_duration", (T - 1) / src_fps))
    dt = 1.0 / src_fps

    # Optional explicit time pre-slice [t0, t1] in seconds
    sl = clip_cfg.get("slice_sec")
    if isinstance(sl, list) and len(sl) == 2:
        i_a = max(0, min(T - 4, int(round(float(sl[0]) * src_fps))))
        i_b = max(i_a + 4, min(T - 1, int(round(float(sl[1]) * src_fps))))
        Q = Q[i_a : i_b + 1]
        trans = trans[i_a : i_b + 1]
        joints3d = joints3d[i_a : i_b + 1]
        T = Q.shape[0]

    if mode == "explicit_slice":
        out_n = max(10, int(round(target_dur * src_fps)) + 1)
        taus = np.linspace(0.0, float(T - 1), out_n)
        Q_w = np.zeros((out_n, Q.shape[1], 4), dtype=np.float64)
        tr_w = np.zeros((out_n, 3), dtype=np.float64)
        for k, tau in enumerate(taus):
            i0 = int(math.floor(tau))
            i1 = min(T - 1, i0 + 1)
            u = float(tau - i0)
            Q_w[k] = rpb.slerp_pair(Q[i0], Q[i1], u)
            tr_w[k] = trans[i0] * (1.0 - u) + trans[i1] * u
        return rpb.quat_hemisphere_align(Q_w), tr_w

    if mode == "trim_middle":
        want_n = min(T, max(12, int(round(target_dur * src_fps)) + 1))
        s = max(0, (T - want_n) // 2)
        return Q[s : s + want_n], trans[s : s + want_n]

    if mode == "best_cycle":
        # Search for cleanest periodic cycle around target_dur (or 1..2 stride period)
        min_len = max(16, int(round(min(target_dur * 0.65, 0.85) * src_fps)))
        max_len = min(T - 6, int(round(max(target_dur * 1.25, 1.55) * src_fps)))
        # Pose features: relative leg + arm joints around pelvis
        rel = joints3d - joints3d[:, 0:1, :]
        vel = np.gradient(rel, axis=0)
        feat = np.concatenate([rel[:, [1, 2, 4, 5, 7, 8, 16, 17, 18, 19], :].reshape(T, -1),
                               0.25 * vel[:, [4, 5, 7, 8], :].reshape(T, -1)], axis=-1)
        best_pair = (int(T * 0.15), min(T - 1, int(T * 0.15) + min_len))
        best_cost = 1e18
        margin = max(2, int(T * 0.10))
        for s in range(margin, max(margin + 1, T - min_len - margin)):
            for L in range(min_len, min(max_len, T - margin - s) + 1):
                e = s + L
                cost = float(np.linalg.norm(feat[e] - feat[s]))
                # Mild preference for length near target_dur
                cost += 0.15 * abs(L / src_fps - target_dur)
                if cost < best_cost:
                    best_cost = cost
                    best_pair = (s, e)
        s, e = best_pair
        return Q[s : e + 1], trans[s : e + 1]

    if mode == "align_peak":
        # Find peak striking hand speed & center window so peak hits peak_target_sec (e.g. 0.19s)
        hand = clip_cfg.get("peak_hand", "R_Wrist")
        lh_v = np.linalg.norm(np.diff(joints3d[:, 20, :], axis=0), axis=-1) / dt
        rh_v = np.linalg.norm(np.diff(joints3d[:, 21, :], axis=0), axis=-1) / dt
        if hand == "L_Wrist":
            sig = lh_v
        elif hand == "R_Wrist":
            sig = rh_v
        else:
            sig = lh_v + rh_v
        # Ignore first 2 and last 2 frames
        lo, hi = min(3, len(sig) - 1), max(4, len(sig) - 3)
        peak_f = int(lo + np.argmax(sig[lo:hi]))
        peak_t = float(clip_cfg.get("peak_target_sec", 0.19))
        # Take active burst of ~0.85..1.15s around peak, then retime cleanly to target_duration
        pre_frames = max(4, int(round(peak_t * 1.35 * src_fps)))
        post_frames = max(8, int(round((target_dur - peak_t) * 1.35 * src_fps)))
        s = max(0, peak_f - pre_frames)
        e = min(T - 1, peak_f + post_frames)
        if (e - s) < 12:
            s, e = 0, T - 1
        # Retime so peak_f maps to peak_target_sec within target_duration!
        sub_Q = Q[s : e + 1]
        sub_tr = trans[s : e + 1]
        sub_n = sub_Q.shape[0]
        rel_peak = max(1, min(sub_n - 2, peak_f - s))
        out_n = max(12, int(round(target_dur * src_fps)) + 1)
        out_peak = max(2, min(out_n - 3, int(round(peak_t * src_fps))))
        # Piecewise linear time warp preserving exact peak frame!
        tau_a = np.linspace(0.0, float(rel_peak), out_peak, endpoint=False)
        tau_b = np.linspace(float(rel_peak), float(sub_n - 1), out_n - out_peak)
        taus = np.concatenate([tau_a, tau_b])
        Q_w = np.zeros((out_n, Q.shape[1], 4), dtype=np.float64)
        tr_w = np.zeros((out_n, 3), dtype=np.float64)
        for k, tau in enumerate(taus):
            i0 = int(math.floor(tau))
            i1 = min(sub_n - 1, i0 + 1)
            u = float(tau - i0)
            Q_w[k] = rpb.slerp_pair(sub_Q[i0], sub_Q[i1], u)
            tr_w[k] = sub_tr[i0] * (1.0 - u) + sub_tr[i1] * u
        return rpb.quat_hemisphere_align(Q_w), tr_w

    # Default: retime_active (trim tiny dead ends, retime cleanly to target_duration)
    spd = np.mean(np.linalg.norm(np.diff(joints3d, axis=0), axis=-1), axis=-1) / dt
    peak_s = float(np.max(spd)) if len(spd) else 0.0
    active = np.flatnonzero(spd >= peak_s * 0.12)
    if len(active) >= 8:
        s = max(0, int(active[0]) - 2)
        e = min(T - 1, int(active[-1]) + 3)
    else:
        s, e = 0, T - 1
    sub_Q = Q[s : e + 1]
    sub_tr = trans[s : e + 1]
    sub_n = sub_Q.shape[0]
    out_n = max(10, int(round(target_dur * src_fps)) + 1)
    taus = np.linspace(0.0, float(sub_n - 1), out_n)
    Q_w = np.zeros((out_n, Q.shape[1], 4), dtype=np.float64)
    tr_w = np.zeros((out_n, 3), dtype=np.float64)
    for k, tau in enumerate(taus):
        i0 = int(math.floor(tau))
        i1 = min(sub_n - 1, i0 + 1)
        u = float(tau - i0)
        Q_w[k] = rpb.slerp_pair(sub_Q[i0], sub_Q[i1], u)
        tr_w[k] = sub_tr[i0] * (1.0 - u) + sub_tr[i1] * u
    return rpb.quat_hemisphere_align(Q_w), tr_w


# ---------------------------------------------------------------------------
# Dynamic 30-Bone Feral Claw Articulation
# ---------------------------------------------------------------------------


def animate_mutant3_claws(arm: Any, claw_style: str, n_frames: int, fps: int) -> None:
    """Animate all 30 Mutant3 `*_Claw` finger bones with organic curl/splay matching clip phase."""
    claw_bones = [pb for pb in arm.pose.bones if pb.name.endswith("_Claw")]
    if not claw_bones:
        return
    for pb in claw_bones:
        pb.rotation_mode = "QUATERNION"

    for f in range(n_frames):
        u = f / max(1.0, float(n_frames - 1))
        t_sec = f / float(fps)
        # Positive curl = tighten hooked claw inward; negative = menacing wide razor splay
        curl_l, curl_r = 0.0, 0.0
        if claw_style == "idle_breathe":
            pulse = 10.0 * math.sin(2.0 * math.pi * u * 2.0)
            curl_l = 4.0 + pulse
            curl_r = 4.0 + 10.0 * math.sin(2.0 * math.pi * u * 2.0 + 0.5)
        elif claw_style == "run_tense":
            cyc = 12.0 * math.sin(2.0 * math.pi * u * 2.0)
            curl_l = 8.0 + cyc
            curl_r = 8.0 - cyc
        elif claw_style == "sprint_rake":
            cyc = 15.0 * math.sin(2.0 * math.pi * u * 2.0)
            curl_l = -6.0 + cyc
            curl_r = -6.0 - cyc
        elif claw_style == "slash_right":
            # Tight coil -> razor splay at strike (u~0.28) -> hooked tear curl
            if u < 0.20:
                curl_r = 22.0 * (1.0 - u / 0.20)
            elif u < 0.45:
                curl_r = -22.0 * math.sin(math.pi * (u - 0.20) / 0.25)
            else:
                curl_r = 14.0 * math.sin(math.pi * (u - 0.45) / 0.55)
            curl_l = 8.0 * math.sin(math.pi * u)
        elif claw_style == "slash_left":
            if u < 0.20:
                curl_l = 22.0 * (1.0 - u / 0.20)
            elif u < 0.45:
                curl_l = -22.0 * math.sin(math.pi * (u - 0.20) / 0.25)
            else:
                curl_l = 14.0 * math.sin(math.pi * (u - 0.45) / 0.55)
            curl_r = 8.0 * math.sin(math.pi * u)
        elif claw_style == "slash_double":
            val = 20.0 * (1.0 - u / 0.22) if u < 0.22 else (-24.0 * math.sin(math.pi * (u - 0.22) / 0.28) if u < 0.50 else 18.0 * math.sin(math.pi * (u - 0.50) / 0.50))
            curl_l = curl_r = val
        elif claw_style == "windup_coil":
            curl_l = curl_r = 24.0 * math.sin(0.5 * math.pi * u)
        elif claw_style == "pounce_rake":
            # Wide outstretched downward predator rake throughout flight
            curl_l = curl_r = -20.0 + 18.0 * u * u
        elif claw_style == "land_slam":
            curl_l = curl_r = -16.0 * (1.0 - u) + 12.0 * math.sin(math.pi * u)
        elif claw_style == "stagger_flinch":
            curl_l = curl_r = -18.0 * math.sin(math.pi * min(1.0, u * 1.6))
        elif claw_style == "death_slump":
            curl_l = curl_r = -14.0 * (1.0 - math.exp(-3.0 * u))

        for pb in claw_bones:
            is_left = pb.name.startswith("Left")
            base_deg = curl_l if is_left else curl_r
            # Weight flexion along proximal (0.4), middle (1.0), distal (0.8)
            mult = 0.45 if "1_Claw" in pb.name else (1.0 if "2_Claw" in pb.name else 0.75)
            if "Thumb" in pb.name:
                mult *= 0.6
            # Verified on Mutant3_OpenClaw_Source.blend: +X opens/splays claw upward, -X curls claw inward toward palm
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(-base_deg * mult))
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)


# ---------------------------------------------------------------------------
# Blender Textured Studio Viewport Renderer (Fast OpenGL/Workbench -> PIL GIF)
# ---------------------------------------------------------------------------


def setup_studio_camera(scene: Any, res: int = 384, camera_mode: str = "standard") -> Tuple[Any, Any]:
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_shadows = True
    scene.display.shading.shadow_intensity = 0.45
    scene.display.shading.show_cavity = True
    scene.display.shading.background_type = "WORLD"
    if not scene.world:
        scene.world = bpy.data.worlds.new("StudioWorld")
    scene.world.color = (0.09, 0.11, 0.14)

    scene.render.resolution_x = res
    scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"

    # Subtle ground disc for floor contact visibility
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=2.6, fill_type="NGON", location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    floor.name = "StudioFloor"
    floor.color = (0.14, 0.16, 0.19, 1.0)

    cam_data = bpy.data.cameras.new("ReviewCam")
    cam_data.lens = 45.0
    cam_obj = bpy.data.objects.new("ReviewCam", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    # 3/4 Hero Predator Angle (Mutant3 faces -Y, +X is left)
    if camera_mode == "death":
        cam_pos = Vector((2.28, -2.88, 1.56))
        target = Vector((0.0, -0.08, 0.56))
    else:
        cam_pos = Vector((1.92, -2.42, 1.38))
        target = Vector((0.0, -0.04, 0.84))
    cam_obj.location = cam_pos
    cam_obj.rotation_euler = (target - cam_pos).to_track_quat("-Z", "Y").to_euler()
    return cam_obj, floor


def render_action_frames(blend_path: Path, action_name: str, out_dir: Path, sample_fps: int = 20, max_frames: int = 85, res: int = 384, camera_mode: str = "standard") -> List[Path]:
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    arm = bpy.data.objects["Mutant3Root"]
    act = bpy.data.actions.get(action_name)
    if not act:
        raise RuntimeError(f"Action '{action_name}' not found in {blend_path}")
    arm.animation_data_create()
    arm.animation_data.action = act
    for track in getattr(arm.animation_data, "nla_tracks", []):
        track.mute = True

    scene = bpy.context.scene
    src_fps = max(1, int(scene.render.fps))
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    total = max(1, f1 - f0)
    step = max(1, int(round(src_fps / float(sample_fps))))
    frames = list(range(f0, f1 + 1, step))
    if len(frames) > max_frames:
        idx = np.linspace(0, len(frames) - 1, max_frames).astype(int)
        frames = [frames[i] for i in idx]

    setup_studio_camera(scene, res=res, camera_mode=camera_mode)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: List[Path] = []
    for i, f in enumerate(frames):
        scene.frame_set(f)
        bpy.context.view_layer.update()
        fp = out_dir / f"f_{i:04d}.png"
        scene.render.filepath = str(fp)
        bpy.ops.render.render(write_still=True)
        paths.append(fp)
    return paths


def compose_ab_gif(old_frames: List[Path], new_frames: List[Path], clip_name: str, out_gif: Path, fps: int = 20) -> None:
    from PIL import Image, ImageDraw

    n = max(len(old_frames), len(new_frames))
    if n == 0:
        return
    im0 = Image.open(str(new_frames[0]))
    w, h = im0.size
    header = 30
    out_frames: List[Image.Image] = []
    for i in range(n):
        oi = min(len(old_frames) - 1, int(round(i * (len(old_frames) - 1) / max(1, n - 1)))) if old_frames else 0
        ni = min(len(new_frames) - 1, int(round(i * (len(new_frames) - 1) / max(1, n - 1)))) if new_frames else 0
        canvas = Image.new("RGB", (w * 2 + 4, h + header), (18, 22, 28))
        if old_frames:
            canvas.paste(Image.open(str(old_frames[oi])).convert("RGB"), (0, header))
        if new_frames:
            canvas.paste(Image.open(str(new_frames[ni])).convert("RGB"), (w + 4, header))
        d = ImageDraw.Draw(canvas)
        d.rectangle([w, header, w + 3, h + header], fill=(64, 76, 92))
        d.text((10, 8), f"{clip_name}  |  OLD (Current)", fill=(205, 165, 130))
        d.text((w + 14, 8), f"{clip_name}  |  NEW V3 (HY-Motion + 60fps IK/Claw)", fill=(120, 230, 175))
        out_frames.append(canvas)

    out_gif.parent.mkdir(parents=True, exist_ok=True)
    out_frames[0].save(
        str(out_gif),
        save_all=True,
        append_images=out_frames[1:],
        duration=int(round(1000.0 / max(1, fps))),
        loop=0,
        optimize=True,
    )


def parse_args() -> argparse.Namespace:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--spec", required=True)
    p.add_argument("--clips", default="", help="Optional comma-separated subset")
    p.add_argument("--review-dir", default=r"F:\FPSGAMEData\ArtReviews\Mutant3MotionV3_20261201")
    p.add_argument("--res", type=int, default=384)
    p.add_argument("--gif-fps", type=int, default=20)
    return p.parse_args(argv)


def main() -> None:
    args = parse_args()
    spec_path = Path(args.spec).resolve()
    batch_dir = spec_path.parent
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    review_dir = Path(args.review_dir)
    review_dir.mkdir(parents=True, exist_ok=True)
    masters_dir = batch_dir / "Masters"
    masters_dir.mkdir(parents=True, exist_ok=True)
    blends_dir = batch_dir / "PolishedBlends"
    blends_dir.mkdir(parents=True, exist_ok=True)

    wanted = {c.strip() for c in args.clips.split(",") if c.strip()} if args.clips else None
    target_rig = Path(spec["target_rig"])
    old_blend = Path(spec["old_animated_blend"])
    bone_map_path = Path(spec["bone_map"])
    summary = []

    for clip in spec["clips"]:
        name = clip["name"]
        if wanted and name not in wanted:
            continue
        cand_dir = batch_dir / "RawColab" / name / "Candidates"
        npz_path = pick_best_npz(cand_dir, clip.get("extract_mode", "retime_active"), clip.get("preferred_npz", ""))
        print(f"\n=== Polishing {name} from {npz_path.name} ===", flush=True)

        raw = np.load(str(npz_path), allow_pickle=True)
        poses = np.asarray(raw["poses"], dtype=np.float64)
        if poses.ndim == 2:
            poses = poses.reshape(poses.shape[0], -1, 3)
        poses_body = poses[:, :22, :]
        trans = np.asarray(raw["trans"], dtype=np.float64).reshape(poses.shape[0], 3)
        joints3d = np.asarray(raw["joints3d"], dtype=np.float64)[:, :22, :]
        src_fps = float(raw["fps"]) if "fps" in raw else 30.0

        yaw_off = float(clip.get("yaw_offset_deg", 0.0))
        C = rpb.smplh_to_blender_basis(yaw_off)
        R_local = rpb.axis_angle_to_rotmat(poses_body)
        R_glob_s = np.zeros_like(R_local)
        for j in range(22):
            par = rpb.SMPLH_PARENTS[j]
            R_glob_s[:, j] = R_local[:, j] if par < 0 else (R_glob_s[:, par] @ R_local[:, j])
        R_glob_b = np.einsum("ij,tnjk,lk->tnil", C, R_glob_s, C)
        trans_b = trans @ C.T
        Q_glob_b = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_glob_b))

        # Smart slice & combat timing alignment
        Q_sel, tr_sel = extract_and_retime(Q_glob_b, trans_b, joints3d, src_fps, clip)
        if clip.get("align_facing_yaw", False):
            # Remove global heading yaw offset so the attack/clip faces straight forward (-Y) on average
            R_pelv = rpb.quat_to_rotmat(Q_sel[:, 0, :])
            # Pelvis forward axis in Blender rest is -Y; R_pelv @ [0,-1,0] gives current facing in XY
            fwd_xy = R_pelv[:, :2, 1] * -1.0
            mean_fwd = np.mean(fwd_xy, axis=0)
            if np.linalg.norm(mean_fwd) > 1e-4:
                cur_yaw = math.atan2(mean_fwd[0], -mean_fwd[1])  # 0 when facing (0, -1)
                ca, sa = math.cos(-cur_yaw), math.sin(-cur_yaw)
                Rz = np.array([[ca, -sa, 0.0], [sa, ca, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)
                R_all = rpb.quat_to_rotmat(Q_sel)
                R_all = np.einsum("ij,tnjk->tnik", Rz, R_all)
                Q_sel = rpb.quat_hemisphere_align(rpb.rotmat_to_quat_wxyz(R_all))
                tr_sel = tr_sel @ Rz.T
        # 30 -> 60 FPS SLERP + Cubic root spline
        Q_60, tr_60 = rpb.resample_motion(Q_sel, tr_sel, src_fps, 60.0)
        sw = int(clip.get("smooth_window", 5))
        if sw >= 3:
            Q_60 = rpb.smooth_quaternions(Q_60, sw)
            tr_60 = rpb.smooth_array_1d(tr_60, sw)
        if clip.get("secondary_motion", True):
            for j_idx, freq, zeta in [(6, 4.8, 0.78), (9, 4.4, 0.76), (12, 4.0, 0.72), (15, 3.6, 0.70), (20, 4.5, 0.70), (21, 4.5, 0.70)]:
                Q_60[:, j_idx, :] = rpb.apply_second_order_spring(Q_60[:, j_idx, :], 60.0, freq, zeta)
        if clip.get("loop", False):
            Q_60, tr_60 = rpb.close_seamless_loop(Q_60, tr_60, 12)

        T_dst = Q_60.shape[0]
        R_60 = rpb.quat_to_rotmat(Q_60)

        # Open clean textured Mutant3_OpenClaw_Source.blend
        bpy.ops.wm.open_mainfile(filepath=str(target_rig))
        arm = bpy.data.objects["Mutant3Root"]
        arm.animation_data_clear()
        arm.data.pose_position = "POSE"
        bpy.context.view_layer.objects.active = arm

        disabled_mods = []
        for obj in bpy.context.scene.objects:
            if obj.type != "ARMATURE":
                for mod in getattr(obj, "modifiers", []):
                    if getattr(mod, "show_viewport", False):
                        mod.show_viewport = False
                        disabled_mods.append(mod)

        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()

        bone_map = rpb.resolve_bone_map(arm, bone_map_path)
        rest_rot = {}
        rest_pos = {}
        for _, rn in bone_map.items():
            wm = rpb.bone_world_mat(arm, rn)
            rest_rot[rn] = wm.to_3x3().normalized()
            rest_pos[rn] = wm.translation.copy()

        pelvis_n = bone_map["Pelvis"]
        rig_leg_h = max(0.3, rest_pos[pelvis_n].z - min(rest_pos[bone_map["L_Ankle"]].z, rest_pos[bone_map["R_Ankle"]].z))
        scale_ratio = rig_leg_h / 0.885
        rel_tr = (tr_60 - tr_60[0:1, :]) * scale_ratio
        # Slight feral grounding offset matching Mutant3's crouch base
        floor_shift = 0.0

        scene = bpy.context.scene
        scene.render.fps = 60
        scene.frame_start = 1
        scene.frame_end = T_dst

        ordered = [(idx, rpb.SMPLH_BODY_NAMES[idx]) for idx in range(22) if rpb.SMPLH_BODY_NAMES[idx] in bone_map]
        raw_l = np.zeros((T_dst, 3), dtype=np.float64)
        raw_r = np.zeros((T_dst, 3), dtype=np.float64)
        root_mode = clip.get("root_mode", "in_place")

        for f in range(T_dst):
            scene.frame_set(f + 1)
            dx, dy, dz = float(rel_tr[f, 0]), float(rel_tr[f, 1]), float(rel_tr[f, 2])
            if root_mode == "death_ground":
                # Keep XY gently centered near UE5 capsule origin so corpse stays cleanly inside capsule & review frame!
                p_pos = rest_pos[pelvis_n] + Vector((max(-0.18, min(0.18, dx * 0.25)), max(-0.18, min(0.18, dy * 0.25)), dz))
            elif root_mode == "midair":
                # Mid-air pounce: UE5 LaunchCharacter owns ballistic Z; keep pelvis centered at mid-air launch height with subtle bob
                p_pos = rest_pos[pelvis_n] + Vector((0.0, 0.0, max(-0.18, min(0.28, dz * 0.35))))
            else:
                p_pos = rest_pos[pelvis_n] + Vector((0.0, 0.0, dz))
            for j_idx, smpl_n in ordered:
                rn = bone_map[smpl_n]
                delta_m = Matrix(R_60[f, j_idx].tolist())
                t_rot = delta_m @ rest_rot[rn]
                cur = rpb.bone_world_mat(arm, rn)
                nw = t_rot.to_4x4()
                nw.translation = p_pos if smpl_n == "Pelvis" else cur.translation.copy()
                rpb.set_bone_world_mat(arm, rn, nw)
            raw_l[f] = np.array(rpb.bone_world_mat(arm, bone_map["L_Ankle"]).translation[:])
            raw_r[f] = np.array(rpb.bone_world_mat(arm, bone_map["R_Ankle"]).translation[:])
            for _, smpl_n in ordered:
                pb = arm.pose.bones[bone_map[smpl_n]]
                pb.rotation_mode = "QUATERNION"
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)
                if smpl_n == "Pelvis":
                    pb.keyframe_insert(data_path="location", frame=f + 1)

        # Ground pelvis cleanly:
        # - Grounded clips: place 5th-percentile lowest ankle at exact authored sole-ankle height (0.118m) & clamp penetration
        # - Death clip: anchor start stance at floor, follow real drop, clamp ALL body joints >= 0.115m so corpse rests ON floor!
        if root_mode == "death_ground":
            start_min_ankle = min(raw_l[0, 2], raw_r[0, 2])
            base_z_fix = 0.118 - start_min_ankle
            pb_hips = arm.pose.bones[pelvis_n]
            check_bones = [
                bone_map[k]
                for k in (
                    "Pelvis", "Spine1", "Spine2", "Spine3", "Neck", "Head",
                    "L_Shoulder", "R_Shoulder", "L_Elbow", "R_Elbow", "L_Wrist", "R_Wrist",
                    "L_Hip", "R_Hip", "L_Knee", "R_Knee", "L_Ankle", "R_Ankle",
                )
                if k in bone_map
            ]
            for f in range(T_dst):
                scene.frame_set(f + 1)
                wm = rpb.bone_world_mat(arm, pelvis_n)
                wm.translation.z += base_z_fix
                rpb.set_bone_world_mat(arm, pelvis_n, wm)
                lowest_body = min(rpb.bone_world_mat(arm, bn).translation.z for bn in check_bones)
                if lowest_body < 0.115:
                    wm = rpb.bone_world_mat(arm, pelvis_n)
                    wm.translation.z += (0.115 - lowest_body)
                    rpb.set_bone_world_mat(arm, pelvis_n, wm)
                pb_hips.keyframe_insert(data_path="location", frame=f + 1)
        elif root_mode != "midair":
            frame_min_z = np.minimum(raw_l[:, 2], raw_r[:, 2])
            ref_ankle_z = float(np.percentile(frame_min_z, 5))
            z_fix = 0.118 - ref_ankle_z
            pb_hips = arm.pose.bones[pelvis_n]
            for f in range(T_dst):
                scene.frame_set(f + 1)
                add_z = z_fix
                # Prevent any transient ankle dip below floor (0.112m)
                if frame_min_z[f] + add_z < 0.112:
                    add_z += (0.112 - (frame_min_z[f] + add_z))
                if abs(add_z) > 1e-4:
                    wm = rpb.bone_world_mat(arm, pelvis_n)
                    wm.translation.z += add_z
                    rpb.set_bone_world_mat(arm, pelvis_n, wm)
                    pb_hips.keyframe_insert(data_path="location", frame=f + 1)
                    raw_l[f, 2] += add_z
                    raw_r[f, 2] += add_z

        pre_sl = (rpb.measure_foot_slide(raw_l, 60.0), rpb.measure_foot_slide(raw_r, 60.0))
        post_sl = pre_sl

        # 2-Bone Analytical Leg IK Foot Locking
        if clip.get("foot_lock", True):
            cl = rpb.detect_contact_runs(raw_l, 60.0)
            cr = rpb.detect_contact_runs(raw_r, 60.0)
            tl, wl = rpb.compute_locked_targets(raw_l, cl, blend_frames=4)
            tr, wr = rpb.compute_locked_targets(raw_r, cr, blend_frames=4)
            pl = np.zeros_like(raw_l)
            pr = np.zeros_like(raw_r)
            for f in range(T_dst):
                scene.frame_set(f + 1)
                for up_k, lo_k, end_k, t_arr, w_arr in [
                    ("L_Hip", "L_Knee", "L_Ankle", tl, wl),
                    ("R_Hip", "R_Knee", "R_Ankle", tr, wr),
                ]:
                    w = float(w_arr[f])
                    if w > 1e-4:
                        up, lo, end = bone_map[up_k], bone_map[lo_k], bone_map[end_k]
                        cur_e = rpb.bone_world_mat(arm, end).translation.copy()
                        goal = cur_e.lerp(Vector(t_arr[f].tolist()), w)
                        pole = rpb.bone_world_mat(arm, lo).translation.copy() + Vector((0.0, -0.25, 0.0))
                        rpb.solve_two_bone_ik(arm, up, lo, end, goal, pole)
                        for bn in (up, lo, end):
                            pb = arm.pose.bones[bn]
                            pb.rotation_mode = "QUATERNION"
                            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)
                pl[f] = np.array(rpb.bone_world_mat(arm, bone_map["L_Ankle"]).translation[:])
                pr[f] = np.array(rpb.bone_world_mat(arm, bone_map["R_Ankle"]).translation[:])
            post_sl = (rpb.measure_foot_slide(pl, 60.0), rpb.measure_foot_slide(pr, 60.0))

        # Animate 30 custom feral claw bones
        animate_mutant3_claws(arm, clip.get("claw_style", "idle_breathe"), T_dst, 60)

        action_out_name = f"A_Mutant3_{name}_V3"
        if arm.animation_data and arm.animation_data.action:
            arm.animation_data.action.name = action_out_name

        # Restore mesh modifiers & save polished blend
        for mod in disabled_mods:
            mod.show_viewport = True
        blend_out = blends_dir / f"{action_out_name}.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

        # Export UE5-ready 60fps Armature FBX (matching SK_Mutant3_Claw author_open_claw.py scale contract)
        fbx_out = masters_dir / f"{action_out_name}.fbx"
        meshes = [o for o in bpy.data.objects if o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers)]
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        if meshes:
            meshes[0].select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            object_types={"ARMATURE", "MESH"} if meshes else {"ARMATURE"},
            use_mesh_modifiers=False,
            add_leaf_bones=False,
            use_armature_deform_only=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_UNITS",
            mesh_smooth_type="FACE",
            path_mode="STRIP",
        )

        # Render side-by-side real-textured OLD vs NEW V3 PNG frames (stitched into GIFs by compose_mutant3_gifs.py)
        tmp_frames = batch_dir / "_tmp_render" / name
        cam_mode = "death" if root_mode == "death_ground" else "standard"
        old_pngs = render_action_frames(old_blend, clip["old_action"], tmp_frames / "old", sample_fps=args.gif_fps, res=args.res, camera_mode=cam_mode)
        new_pngs = render_action_frames(blend_out, action_out_name, tmp_frames / "new", sample_fps=args.gif_fps, res=args.res, camera_mode=cam_mode)
        gif_out = review_dir / "GIFs" / f"AB_{name}.gif"
        print(f"DONE {name}: {T_dst}f@60fps | slide L:{pre_sl[0]:.1f}->{post_sl[0]:.1f} R:{pre_sl[1]:.1f}->{post_sl[1]:.1f} | PNGs old={len(old_pngs)} new={len(new_pngs)}", flush=True)

        summary.append(
            {
                "name": name,
                "source_npz": str(npz_path),
                "fbx": str(fbx_out),
                "blend": str(blend_out),
                "gif": str(gif_out),
                "old_pngs": [str(p) for p in old_pngs],
                "new_pngs": [str(p) for p in new_pngs],
                "frames_60fps": T_dst,
                "duration_sec": round((T_dst - 1) / 60.0, 3),
                "pre_slide_cm_s": [round(pre_sl[0], 1), round(pre_sl[1], 1)],
                "post_slide_cm_s": [round(post_sl[0], 1), round(post_sl[1], 1)],
            }
        )

    rep = review_dir / "render_manifest.json"
    rep.write_text(json.dumps({"gif_fps": args.gif_fps, "clips": summary}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nBLENDER_POLISH_AND_RENDER_DONE ({len(summary)} clips). Manifest -> {rep}")


if __name__ == "__main__":
    main()
