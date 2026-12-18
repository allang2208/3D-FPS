"""Step 14: Blender 5.1 Headless 60fps Polish + Both-Feet 2-Bone IK + V3.4 Overdamped 170kg 480Hz
Ground-Splay 6-Chain Physics for ChainWatcher Attack 3: 「裂地砸击 AOE (A_ChainWatcher_AttackGroundSlam)」.

Exact Gameplay Phase Synchronization (2.300 s = 139 frames @ 60fps):
  - 0.000 -> 0.183 s (f0..f11):   Pre-Coil Dip (knees dip, fists gather forward-low to heave upward).
  - 0.183 -> 0.750 s (f11..f45):  Towering Overhead Heave (spine arches back, both arms + 6 lanterns heave sky-high!).
  - 0.750 -> 0.883 s (f45..f53):  Apex Telegraph Hang (0.13s dramatic pause high overhead while AOE ring fills!).
  - 0.883 -> 1.067 s (f53..f64):  0.18s Explosive Vertical Smash -> EXACT GROUND IMPACT @ t = 1.067 s (f64)!
  - 1.067 -> 1.483 s (f64..f89):  Crater Impact Hold + Shockwave Micro-Shudder (0.42s heavy hit-stop weight!).
  - 1.483 -> 2.300 s (f89..f138): Heavy Deadlift Recovery seamlessly closing into unified Idle[0] anchor.

Exports:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabMotion_20261216/Masters/A_ChainWatcher_AttackGroundSlam.fbx
  - Mirrored archive: MotionBricks_GroundSlam_20261217/Masters/A_ChainWatcher_AttackGroundSlam.fbx
  - 12-tile Cycles OptiX Real-Mesh Showcase Sheet + 1:1 Real-Time Looping GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_GroundSlam_20261217/
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

if "--stitch" not in sys.argv:
    import bpy
    from mathutils import Euler, Matrix, Quaternion, Vector

TOOLS_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Monsters\ChainWatcher")
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import step4_retarget_and_polish_chain_watcher_blender as s4
import step7_polish_lantern_whip_blender as s7
import step10_polish_full_state_machine_blender as s10

SRC_ROOT      = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND  = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
SLAM_NPZ      = SRC_ROOT / "MotionBricks_GroundSlam_20261217" / "Candidates" / "cw_atk_ground_slam_v03.npz"
SLAM_ARCH_DIR = SRC_ROOT / "MotionBricks_GroundSlam_20261217" / "Masters"
MASTERS_DIR   = SRC_ROOT / "ColabMotion_20261216" / "Masters"
REV_DIR       = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_GroundSlam_20261217")
TILES_DIR     = REV_DIR / "_mesh_qa_tiles"
GIF_DIR       = REV_DIR / "_mesh_gif_tiles"

FPS = 60
OUT_FRAMES = 139  # 2.300 s @ 60fps (exact impact @ t=1.067s / f64)
IMPACT_TIME_S = 1.067
IMPACT_FRAME  = 64
FLOOR_Z = 0.000

# Exact gameplay-locked piecewise time warp (src v03 110f @ 30fps -> out 139f @ 60fps)
# Stages in v03: pre_coil [0..17], raise_apex [17..50], impact_slam [50..67], crater_hold [67..84], recover [84..109]
TIME_KNOTS: List[Tuple[float, float]] = [
    (0.000,   0.0),  # 0.000s (f0):   Idle[0] anchor
    (0.080,  17.0),  # 0.183s (f11):  Pre-coil dip complete
    (0.326,  45.0),  # 0.750s (f45):  Towering overhead apex reached
    (0.384,  50.0),  # 0.883s (f53):  Dramatic 0.13s apex hang telegraph
    (0.464,  67.0),  # 1.067s (f64):  EXACT EXPLOSIVE GROUND IMPACT (0.18s smash!)
    (0.645,  84.0),  # 1.483s (f89):  Heavy crater hold + shock settle (0.42s)
    (1.000, 109.0),  # 2.300s (f138): Heavy deadlift recovery -> Idle[0]
]


def eval_verlet_ground_slam(
    anchor_pos: np.ndarray,
    rest_dir_a: np.ndarray,
    rest_dir_b: np.ndarray,
    L_a: float,
    L_b: float,
    L_cage: float,
    torso_bot: np.ndarray,
    torso_top: np.ndarray,
    torso_radius: float,
    drag: float,
    fan_bias_world: np.ndarray,
    splay_dir_xy: np.ndarray,
    settle_start: int,
    phase_idx: int,
    floor_margin_p1: float = 0.24,
    floor_margin_p2: float = 0.17,
    substeps: int = 8,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """V3.4 Overdamped 170 kg Cast-Iron 480Hz Verlet solver for Overhead Ground Slam:
    - Heavy gravity lag during towering raise (real 170kg iron inertia)
    - Whip-down floor crash at t = 1.067s with radial outward floor splay (ZERO floor penetration!)
    - Heavy floor friction & overdamped deadlift back into Idle[0] grape cluster."""
    T = anchor_pos.shape[0]
    dt = (1.0 / float(FPS)) / float(substeps)
    g = np.array([0.0, 0.0, -68.0], dtype=np.float64)

    L2_eff = L_b + L_cage * 0.50
    p1 = anchor_pos[0] + rest_dir_a * L_a
    p2 = p1 + rest_dir_b * L2_eff
    p1_prev = p1.copy()
    p2_prev = p2.copy()

    out_p1 = np.zeros((T, 3), dtype=np.float64)
    out_p2 = np.zeros((T, 3), dtype=np.float64)
    out_p1[0] = p1
    out_p2[0] = p2

    def push_out_capsule(pt: np.ndarray, a: np.ndarray, b: np.ndarray, rad: float) -> np.ndarray:
        ab = b - a
        ab_len2 = float(np.dot(ab, ab))
        t_c = max(0.0, min(1.0, float(np.dot(pt - a, ab)) / max(ab_len2, 1e-8)))
        closest = a + ab * t_c
        diff = pt - closest
        dist = float(np.linalg.norm(diff))
        if dist < rad:
            n = diff / max(dist, 1e-6) if dist > 1e-5 else np.array([-1.0, 0.0, 0.0])
            pt = closest + n * rad
        return pt

    for f in range(1, T):
        a0, a1 = anchor_pos[f - 1], anchor_pos[f]
        tb0, tb1 = torso_bot[f - 1], torso_bot[f]
        tt0, tt1 = torso_top[f - 1], torso_top[f]

        rec_s = 0.0
        if f >= settle_start:
            rec_u = max(0.0, (f - settle_start) / float(max(1, (T - 1) - settle_start)))
            rec_s = rec_u * rec_u * (3.0 - 2.0 * rec_u)

        for s in range(1, substeps + 1):
            u = s / float(substeps)
            p0 = a0 * (1.0 - u) + a1 * u
            tb = tb0 * (1.0 - u) + tb1 * u
            tt = tt0 * (1.0 - u) + tt1 * u
            t_now = (f - 1 + u) / float(FPS)

            # During overhead apex (0.55..0.88s), keep heavy lanterns hanging cleanly outside-back of raised arm
            apex_w = math.exp(-((t_now - 0.78) / 0.17) ** 2)
            # During fast 0.18s downward smash (0.88..1.05s), centrifugal forward-outward arc clears right chest/arm!
            drop_w = math.exp(-((t_now - 0.97) / 0.065) ** 2)
            # At exact ground impact (t = 1.067s), brutal radial floor-splay shockwave spreads cages cleanly across earth!
            impact_w = math.exp(-((t_now - IMPACT_TIME_S) / 0.055) ** 2)
            hold_w = 1.0 if (1.06 <= t_now <= 1.50) else 0.0

            apex_clear = np.array([-10.5, 4.0, -4.0], dtype=np.float64) * apex_w
            drop_clear = np.array([-18.0, -22.0, -6.0], dtype=np.float64) * drop_w
            splay_vec = np.array([splay_dir_xy[0], splay_dir_xy[1], -0.25], dtype=np.float64) * (54.0 * impact_w + 12.0 * hold_w)

            f_ext_1 = g + apex_clear * 0.45 + drop_clear * 0.55 + splay_vec * 0.45 + fan_bias_world * 1.4
            f_ext_2 = g + apex_clear * 1.00 + drop_clear * 1.10 + splay_vec * 1.15 + fan_bias_world * 2.6

            # Heavy ground-contact friction kills bounce immediately when cages hit earth!
            on_floor = (p2[2] <= FLOOR_Z + floor_margin_p2 + 0.03)
            eff_drag = drag * (1.85 if on_floor else 1.0)
            damp = math.exp(-eff_drag * dt) * (1.0 - 0.14 * rec_s)

            v1 = (p1 - p1_prev) * damp
            v2 = (p2 - p2_prev) * damp
            if on_floor:
                v2[2] = min(0.0, v2[2] * 0.10)  # Zero rubber bounce off stone floor!
            p1_prev = p1.copy()
            p2_prev = p2.copy()

            p1 = p1 + v1 + f_ext_1 * (dt * dt)
            p2 = p2 + v2 + f_ext_2 * (dt * dt)

            if rec_s > 0.0:
                p1_rest = p0 + rest_dir_a * L_a
                p2_rest = p1_rest + rest_dir_b * L2_eff
                pull = 0.16 * rec_s
                p1 = p1 * (1.0 - pull) + p1_rest * pull
                p2 = p2 * (1.0 - pull) + p2_rest * pull

            for _ in range(5):
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)
                d2 = p2 - p1
                l2 = float(np.linalg.norm(d2))
                if l2 > 1e-8:
                    err = (l2 - L2_eff) / l2
                    p1 = p1 + d2 * (0.12 * err)
                    p2 = p2 - d2 * (0.88 * err)
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)

                p1 = push_out_capsule(p1, tb, tt, torso_radius * 0.85)
                p2 = push_out_capsule(p2, tb, tt, torso_radius)
                # Strict ground floor collision (keeps all 6 cages ABOVE floor Z=0 during impact & crater hold!)
                if p1[2] < FLOOR_Z + floor_margin_p1:
                    p1[2] = FLOOR_Z + floor_margin_p1
                if p2[2] < FLOOR_Z + floor_margin_p2:
                    p2[2] = FLOOR_Z + floor_margin_p2

        out_p1[f] = p1
        out_p2[f] = p2

    # Exact closure to Idle[0] rest hang over final settle frames
    for f in range(settle_start, T):
        u = (f - settle_start) / float(max(1, (T - 1) - settle_start))
        w = u * u * (3.0 - 2.0 * u)
        p0 = anchor_pos[f]
        p1_r = p0 + rest_dir_a * L_a
        p2_r = p1_r + rest_dir_b * L2_eff
        p1_m = out_p1[f] * (1.0 - w) + p1_r * w
        d1 = p1_m - p0
        out_p1[f] = p0 + d1 * (L_a / max(float(np.linalg.norm(d1)), 1e-8))
        p2_m = out_p2[f] * (1.0 - w) + p2_r * w
        d2 = p2_m - out_p1[f]
        out_p2[f] = out_p1[f] + d2 * (L2_eff / max(float(np.linalg.norm(d2)), 1e-8))

    return anchor_pos, out_p1, out_p2


def stitch_ground_slam_sheet_and_gif(manifest_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    tiles = data["tiles"]
    gif_frames = data["gif_frames"]

    try:
        font_h = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
    except Exception:
        font_h = font_s = ImageFont.load_default()

    tw, th = 420, 420
    cols, rows = 4, 3
    hdr_h = 56
    sheet = Image.new("RGB", (cols * tw, hdr_h + rows * th), (16, 19, 24))
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, sheet.width, hdr_h), fill=(22, 26, 34))
    draw.text(
        (16, 14),
        "ChainWatcher Attack 3: 裂地砸击 AOE (A_ChainWatcher_AttackGroundSlam · 2.30s @ 60fps · V3.8 过阻尼6链)",
        fill=(150, 235, 255),
        font=font_h,
    )

    for idx, tinfo in enumerate(tiles[:12]):
        r, c = divmod(idx, cols)
        im = Image.open(tinfo["path"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = c * tw, hdr_h + r * th
        sheet.paste(im, (x, y))
        draw.rectangle((x, y, x + tw, y + 28), fill=(12, 14, 20))
        is_hit = ("砸地" in tinfo["label"] or "爆裂" in tinfo["label"])
        draw.text((x + 8, y + 4), tinfo["label"], fill=(255, 190, 90) if is_hit else (155, 235, 255), font=font_s)

    out_sheet = REV_DIR / "Sheet_ChainWatcher_AttackGroundSlam_60fps_MeshQA.png"
    sheet.save(str(out_sheet))
    print(f"[STITCHED 12-TILE SHEET] {out_sheet}", flush=True)

    # 1:1 Real-Time 2.30s Looping GIF (23 frames @ 100ms = 2.30s!)
    if gif_frames:
        imgs = []
        for gf in gif_frames:
            im = Image.open(gf["path"]).convert("RGB").resize((460, 460), Image.Resampling.LANCZOS)
            gd = ImageDraw.Draw(im)
            gd.rectangle((0, 0, 460, 30), fill=(14, 16, 24))
            is_hit = ("砸地" in gf["label"])
            gd.text((10, 5), gf["label"], fill=(255, 195, 95) if is_hit else (155, 235, 255), font=font_s)
            imgs.append(im)
        out_gif = REV_DIR / "PREVIEW_ChainWatcher_AttackGroundSlam_Mesh.gif"
        imgs[0].save(str(out_gif), save_all=True, append_images=imgs[1:], duration=100, loop=0)
        print(f"[REAL-TIME LIVE MESH GIF] {out_gif} ({len(imgs)} frames @ 10fps = 2.30s)", flush=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    args = ap.parse_args(argv)

    REV_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = REV_DIR / "groundslam_mesh_qa_manifest.json"
    if args.stitch:
        stitch_ground_slam_sheet_and_gif(manifest_path)
        return

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    # Hide Chaos SimProxy so only visible V2.3 split loincloth + body render cleanly!
    for o in bpy.data.objects:
        if "LoinclothProxy" in o.name:
            o.hide_render = True
            o.hide_viewport = True

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body_obj = bpy.data.objects.get("Mesh_ChainWatcher_Body") or max(
        (o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices)
    )
    print(f"[Blend] arm={arm.name} ({len(arm.data.bones)} bones), body={body_obj.name}", flush=True)

    foot_vert_indices = [v.index for v in body_obj.data.vertices if v.co.z < 0.25]
    tpose_rot, rest_pos, scale_ratio = s4.compute_tpose_calibration(arm)
    rest_rot = {b.name: (arm.matrix_world @ arm.pose.bones[b.name].matrix).to_3x3().normalized() for b in arm.pose.bones}
    anchor_pose = s4.load_anchor()

    bone_rest_dir: Dict[str, Vector] = {}
    bone_rest_len: Dict[str, float] = {}
    for db in arm.data.bones:
        hw = arm.matrix_world @ db.head_local
        tw = arm.matrix_world @ db.tail_local
        v = tw - hw
        bone_rest_len[db.name] = max(0.05, float(v.length))
        bone_rest_dir[db.name] = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))

    # Load MotionBricks v03 commercial SMPL-H22 trajectory + real wrist elevation curve!
    Rg_b, tr_b, applied_yaw = s4.load_smpl_blender_auto_aligned(SLAM_NPZ, yaw_mode="pelvis_start")
    npz_raw = np.load(str(SLAM_NPZ), allow_pickle=True)
    j3d_src = np.asarray(npz_raw["joints3d"], dtype=np.float64)  # (110, 22, 3), Y-up meters
    wr_y_src = 0.5 * (j3d_src[:, 20, 1] + j3d_src[:, 21, 1])     # average wrist height from MotionBricks!

    Q_src = s4.hemi_align(s4.rotmat_to_quat(Rg_b))
    src_times = s4.piecewise_time_warp(OUT_FRAMES, TIME_KNOTS)
    Q_60, tr_60 = s4.resample_with_times(Q_src, tr_b, src_times)
    tr_60 = tr_60 - tr_60[0:1, :]
    Q_60 = s4.smooth_quats(Q_60, 4, cyclic=False)
    tr_60 = s4.gauss_smooth(tr_60, 4, cyclic=False)
    R_60 = s4.quat_to_rotmat(Q_60)

    # Resample real MotionBricks wrist elevation [0..1] to organically drive overhead raise timing!
    wr_y_60 = np.interp(src_times, np.arange(len(wr_y_src), dtype=np.float64), wr_y_src)
    wr_y_60 = s4.gauss_smooth(wr_y_60, 3, cyclic=False)
    y_base = float(wr_y_60[0])
    y_max  = float(np.max(wr_y_60))
    y_min  = float(np.min(wr_y_60))

    arm.animation_data_clear()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))

    disabled_mods = []
    for obj in bpy.context.scene.objects:
        if obj.type != "ARMATURE":
            for m in getattr(obj, "modifiers", []):
                if m.show_viewport:
                    m.show_viewport = False
                    disabled_mods.append(m)

    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()
    arm_mw_inv = arm.matrix_world.inverted()
    pel_rest_world = rest_pos["pelvis"]

    def set_wrot(bn: str, target_m3: Matrix, target_loc: Optional[Vector] = None):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = (arm_mw_inv @ target_loc) if target_loc is not None else cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    def smoothstep(edge0: float, edge1: float, x: float) -> float:
        u = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
        return u * u * (3.0 - 2.0 * u)

    all_bones = [pb.name for pb in arm.pose.bones]
    pose_loc: Dict[str, List[Vector]] = {bn: [] for bn in all_bones}
    pose_quat: Dict[str, List[Quaternion]] = {bn: [] for bn in all_bones}

    for f in range(OUT_FRAMES):
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
            pb.scale = Vector((1, 1, 1))
        bpy.context.view_layer.update()

        t_now = f / float(FPS)
        tr_rel = tr_60[f] * scale_ratio

        # Normalized MotionBricks-driven raise & slam intensity curves
        mb_raise = max(0.0, min(1.0, (float(wr_y_60[f]) - y_base) / max(0.05, y_max - y_base)))
        mb_low   = max(0.0, min(1.0, (y_base - float(wr_y_60[f])) / max(0.05, y_base - y_min)))

        # Crisp combat-locked phase weights (syncs exact impact @ t=1.067s / f64!)
        w_coil   = smoothstep(0.02, 0.16, t_now) * (1.0 - smoothstep(0.18, 0.36, t_now))
        w_raise  = smoothstep(0.18, 0.72, t_now) * (1.0 - smoothstep(0.88, 1.03, t_now))
        # Blend MotionBricks' organic elevation curve with crisp apex telegraph hang
        w_raise_eff = 0.55 * w_raise + 0.45 * (mb_raise * (1.0 - smoothstep(0.88, 1.05, t_now)))
        w_slam   = smoothstep(0.92, 1.067, t_now) * (1.0 - smoothstep(1.48, 2.02, t_now))
        w_impact_jolt = math.exp(-((t_now - (IMPACT_TIME_S + 0.045)) / 0.055) ** 2)
        w_shudder = math.sin((t_now - IMPACT_TIME_S) * 46.0) * math.exp(-max(0.0, t_now - IMPACT_TIME_S) / 0.16) if t_now >= IMPACT_TIME_S else 0.0

        # Extra authoritative vertical squat sink during brutal ground smash (drops pelvis deeply so BOTH fists hit earth!)
        extra_pel_drop = -0.34 * w_slam + 0.035 * w_impact_jolt
        pel_p = pel_rest_world + Vector((tr_rel[0] * 0.30, tr_rel[1] * 0.72, tr_rel[2] + extra_pel_drop))

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, s4.SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        set_wrot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        # Spine: proud back-arch during overhead heave (-14 deg extra) + brutal forward earth-crunch at slam (+22 deg extra) + impact shudder
        h_eff = 3.0 - 14.0 * w_raise_eff + 22.0 * w_slam - 4.0 * w_impact_jolt + 2.0 * w_shudder
        q_s1, q_s2, q_s3 = Qm("Spine1"), Qm("Spine2"), Qm("Spine3")
        q_hs = Quaternion(Vector((1, 0, 0)), math.radians(h_eff / 5.0))
        q_ha = Quaternion((1, 0, 0, 0))
        for bn, qs in (
            ("spine_01", q_pel.slerp(q_s1, 0.55)),
            ("spine_02", q_s1),
            ("spine_03", q_s1.slerp(q_s2, 0.65)),
            ("spine_04", q_s2.slerp(q_s3, 0.55)),
            ("spine_05", q_s3),
        ):
            q_ha = q_hs @ q_ha
            set_wrot(bn, (q_ha @ qs).to_matrix() @ tpose_rot[bn])

        # Giant eyeball stays fiercely locked forward-down onto target throughout raise & slam!
        q_nk, q_hd = Qm("Neck"), Qm("Head")
        eye_pitch_extra = 10.0 * w_raise_eff - 6.0 * w_slam + 2.2 * w_shudder
        q_eye_look = Quaternion(Vector((1, 0, 0)), math.radians(eye_pitch_extra))
        set_wrot("neck_01", (Quaternion(Vector((1, 0, 0)), math.radians(-1.0)) @ q_ha @ q_s3.slerp(q_nk, 0.5)).to_matrix() @ tpose_rot["neck_01"])
        set_wrot("neck_02", (Quaternion(Vector((1, 0, 0)), math.radians(-1.8)) @ q_ha @ q_nk).to_matrix() @ tpose_rot["neck_02"])
        set_wrot("head",    (q_eye_look @ Quaternion(Vector((1, 0, 0)), math.radians(-2.5)) @ q_ha @ q_hd).to_matrix() @ tpose_rot["head"])

        # Reference torso world frame for 100% A-pose tear-free sagittal overhead slam arm kinematics!
        sp5_m3 = (arm.matrix_world @ arm.pose.bones["spine_05"].matrix).to_3x3().normalized()
        sp5_delta_q = (sp5_m3 @ rest_rot["spine_05"].transposed()).to_quaternion()

        def set_clean_arm(side: str, clav_up_deg: float, sh_out_deg: float, sh_fwd_deg: float, sh_twist_deg: float,
                          elbow_bend_deg: float, forearm_pron_deg: float, hand_flex_deg: float):
            sgn = 1.0 if side == "l" else -1.0
            # Verified SK_ChainWatcher right-hand rule (+X=Left, -Y=Fwd, +Z=Up, rest arm=-Z):
            #   - sh_fwd > 0: Rx(-sh_fwd) swings arm FORWARD (-Y) and UP OVERHEAD (+Z) in sagittal plane (ZERO armpit tear!)
            #   - sh_out > 0: Ry(-sgn * sh_out) abducts slightly outward to clear giant eyeball head
            #   - clav_up > 0: Ry(-sgn * clav_up) elevates shoulder/trapezius naturally with overhead raise
            q_cl = sp5_delta_q @ Quaternion(Vector((0, 1, 0)), math.radians(-sgn * clav_up_deg))
            set_wrot(f"clavicle_{side}", q_cl.to_matrix() @ rest_rot[f"clavicle_{side}"])

            q_sh_local = (
                Quaternion(Vector((1, 0, 0)), math.radians(-sh_fwd_deg))
                @ Quaternion(Vector((0, 1, 0)), math.radians(-sgn * sh_out_deg))
                @ Quaternion(Vector((0, 0, 1)), math.radians(sgn * sh_twist_deg))
            )
            q_ua = sp5_delta_q @ q_sh_local
            set_wrot(f"upperarm_{side}", q_ua.to_matrix() @ rest_rot[f"upperarm_{side}"])

            # Pure single-axis forward anatomical elbow flexion (-X) + bounded natural pronation
            q_el_local = (
                Quaternion(Vector((1, 0, 0)), math.radians(-elbow_bend_deg))
                @ Quaternion(Vector((0, 0, 1)), math.radians(sgn * forearm_pron_deg))
            )
            q_la = q_ua @ q_el_local
            set_wrot(f"lowerarm_{side}", q_la.to_matrix() @ rest_rot[f"lowerarm_{side}"])

            # Solid zero-twist heavy hammer fists
            q_hd_local = Quaternion(Vector((1, 0, 0)), math.radians(-hand_flex_deg))
            q_hd = q_la @ q_hd_local
            set_wrot(f"hand_{side}", q_hd.to_matrix() @ rest_rot[f"hand_{side}"])

        # RIGHT ARM (heaving 170 kg 6-lantern iron cluster high overhead & slamming straight down onto earth!):
        # Apex: towering overhead-forward (fwd ~134°, narrow out ~12° -> terrifying titan silhouette!)
        # Impact: deep forward-down punch past knees (out +2°, fwd ~78°, elbow ~10°) -> right fist & all 6 lanterns CRUSH earth!
        r_clav = -2.0 * w_coil + 24.0 * w_raise_eff - 14.0 * w_slam + 3.5 * w_impact_jolt
        r_out  = 6.0 + 8.0 * w_coil + 6.0 * w_raise_eff - 2.0 * w_slam + 3.0 * w_impact_jolt
        r_fwd  = 6.0 + 20.0 * w_coil + 128.0 * w_raise_eff + 76.0 * w_slam - 5.0 * w_impact_jolt
        r_tw   = -4.0 * w_coil + 8.0 * w_raise_eff - 6.0 * w_slam
        r_elb  = 10.0 + 28.0 * w_coil + 22.0 * w_raise_eff + 4.0 * w_slam + 8.0 * w_impact_jolt
        r_pro  = -4.0 * w_coil + 8.0 * w_raise_eff - 4.0 * w_slam
        r_hfl  = 4.0 * w_coil + 8.0 * w_raise_eff - 8.0 * w_slam
        set_clean_arm("r", r_clav, r_out, r_fwd, r_tw, r_elb, r_pro, r_hfl)

        # LEFT ARM (massive chained brute fist smashing straight into the earth in front of knees!):
        l_clav = -2.0 * w_coil + 26.0 * w_raise_eff - 16.0 * w_slam + 4.0 * w_impact_jolt
        l_out  = 6.0 + 6.0 * w_coil + 4.0 * w_raise_eff - 4.0 * w_slam + 3.5 * w_impact_jolt
        l_fwd  = 6.0 + 22.0 * w_coil + 132.0 * w_raise_eff + 80.0 * w_slam - 6.0 * w_impact_jolt
        l_tw   = 4.0 * w_coil + 10.0 * w_raise_eff - 6.0 * w_slam
        l_elb  = 10.0 + 30.0 * w_coil + 24.0 * w_raise_eff + 2.0 * w_slam + 9.0 * w_impact_jolt
        l_pro  = 6.0 * w_coil + 10.0 * w_raise_eff + 4.0 * w_slam
        l_hfl  = 4.0 * w_coil + 10.0 * w_raise_eff - 10.0 * w_slam
        set_clean_arm("l", l_clav, l_out, l_fwd, l_tw, l_elb, l_pro, l_hfl)

        # Legs driven by MotionBricks v03 + authoritative deep sumo squat knee-flex during w_slam
        # (Rx(-deg) lifts thigh forward-up, Rx(+deg) bends calf backward -> genuinely drops hips 35cm closer to earth!)
        q_squat_hi = Quaternion(Vector((1, 0, 0)), math.radians(-26.0 * w_slam))
        q_squat_kn = Quaternion(Vector((1, 0, 0)), math.radians(+48.0 * w_slam))
        for side, sm_hi, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            sgn_leg = 1.0 if side == "l" else -1.0
            q_splay_hi = Quaternion(Vector((0, 1, 0)), math.radians(-sgn_leg * 8.0 * w_slam))
            q_hi_fin = q_squat_hi @ q_splay_hi @ (q_pel @ Quaternion((1, 0, 0, 0)).slerp(q_pel.conjugated() @ Qm(sm_hi), 0.96))
            q_kn_fin = q_squat_kn @ (q_hi_fin @ (Qm(sm_hi).conjugated() @ Qm(sm_kn)))
            q_an_fin = q_kn_fin @ (Qm(sm_kn).conjugated() @ Qm(sm_an))
            q_ft_fin = q_an_fin @ (Qm(sm_an).conjugated() @ Qm(sm_ft))
            set_wrot(f"thigh_{side}", q_hi_fin.to_matrix() @ tpose_rot[f"thigh_{side}"])
            set_wrot(f"calf_{side}",  q_kn_fin.to_matrix() @ tpose_rot[f"calf_{side}"])
            set_wrot(f"foot_{side}",  q_an_fin.to_matrix() @ tpose_rot[f"foot_{side}"])
            set_wrot(f"ball_{side}",  q_ft_fin.to_matrix() @ tpose_rot[f"ball_{side}"])

        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pose_loc[bn].append(pb.location.copy())
            pose_quat[bn].append(pb.rotation_quaternion.copy())

    # Light temporal smoothing on upper-limb quats (3-frame window keeps explosive 0.18s slam snap razor-sharp!)
    for bn in ("clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r"):
        q_arr = np.array([[q.w, q.x, q.y, q.z] for q in pose_quat[bn]], dtype=np.float64)[:, None, :]
        q_sm = s4.smooth_quats(s4.hemi_align(q_arr), 3, cyclic=False)[:, 0, :]
        pose_quat[bn] = [Quaternion(r.tolist()).normalized() for r in q_sm]

    # Seamless unified Anchor Blend to MotionBricks Idle[0]!
    b_in, b_out = 8, 18
    if anchor_pose is not None:
        for bn in all_bones:
            if bn not in anchor_pose:
                continue
            aloc, aquat = anchor_pose[bn]
            for k in range(b_in):
                u = k / float(b_in); w = u * u * (3.0 - 2.0 * u)
                pose_loc[bn][k] = aloc.lerp(pose_loc[bn][k], w)
                qt = pose_quat[bn][k]
                if aquat.dot(qt) < 0.0: qt = -qt
                pose_quat[bn][k] = aquat.slerp(qt, w)
            for k in range(b_out):
                idx = OUT_FRAMES - 1 - k
                u = k / float(b_out); w = u * u * (3.0 - 2.0 * u)
                pose_loc[bn][idx] = aloc.lerp(pose_loc[bn][idx], w)
                qt = pose_quat[bn][idx]
                if aquat.dot(qt) < 0.0: qt = -qt
                pose_quat[bn][idx] = aquat.slerp(qt, w)

    # Plant BOTH stance feet dead-flush onto floor via 2-Bone Analytical Leg IK (zero floating foot!)
    for m in disabled_mods:
        m.show_viewport = True
    s10.plant_both_stance_feet_ik(
        arm, body_obj, rest_pos, rest_rot, bone_rest_len,
        pose_loc, pose_quat, OUT_FRAMES, floor_z=FLOOR_Z, tag="AttackGroundSlam",
    )
    for m in disabled_mods:
        m.show_viewport = False

    # World-up shackle alignment on `lantern_grip_r` before 6-chain Verlet solve
    for f in range(OUT_FRAMES):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        bpy.context.view_layer.update()
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
        pel_yaw = (pel_w @ rest_rot["pelvis"].transposed()).to_euler("XYZ").z
        set_wrot("lantern_grip_r", Euler((0.0, 0.0, pel_yaw * 0.45), "XYZ").to_matrix() @ rest_rot["lantern_grip_r"])
        pose_quat["lantern_grip_r"][f] = arm.pose.bones["lantern_grip_r"].rotation_quaternion.copy()

    for m in disabled_mods:
        m.show_viewport = True

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 1
    scene.frame_end = OUT_FRAMES
    for f in range(OUT_FRAMES):
        scene.frame_set(f + 1)
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
            pb.keyframe_insert(data_path="location", frame=f + 1)
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    # Ground evaluated foot mesh cleanly BEFORE solving 6-chain floor collision!
    sample_idx = sorted(set(list(range(0, OUT_FRAMES, 2)) + [OUT_FRAMES - 1]))
    dz_samp = np.zeros(len(sample_idx), dtype=np.float64)
    deps = bpy.context.evaluated_depsgraph_get()
    for si, f in enumerate(sample_idx):
        scene.frame_set(f + 1)
        deps.update()
        dz_samp[si] = FLOOR_Z - s4.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=False)
    dz_all = s4.gauss_smooth(np.interp(np.arange(OUT_FRAMES, dtype=np.float64), np.array(sample_idx, dtype=np.float64), dz_samp), 3, cyclic=False)
    pb_pel = arm.pose.bones["pelvis"]
    for f in range(OUT_FRAMES):
        scene.frame_set(f + 1)
        pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, float(dz_all[f]))))
        pb_pel.location = pose_loc["pelvis"][f]
        pb_pel.keyframe_insert(data_path="location", frame=f + 1)

    # Measure hand & lantern anchor trajectories for 480Hz Verlet solve + telemetry!
    for m in disabled_mods:
        m.show_viewport = False

    chain_anchors = [np.zeros((OUT_FRAMES, 3), dtype=np.float64) for _ in range(6)]
    wrist_anchor  = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    torso_bot     = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    torso_top     = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    hand_l_zs, hand_r_zs = [], []

    for f in range(OUT_FRAMES):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        sp5_w = (arm.matrix_world @ arm.pose.bones["spine_05"].matrix).translation
        torso_bot[f] = [pel_w.x, pel_w.y, pel_w.z - 0.16]
        torso_top[f] = [sp5_w.x, sp5_w.y, sp5_w.z + 0.10]
        hl = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).translation
        hr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).translation
        hand_l_zs.append(float(hl.z))
        hand_r_zs.append(float(hr.z))
        for i in range(6):
            p = (arm.matrix_world @ arm.pose.bones[f"lantern_chain_0{i+1}_a"].matrix).translation
            chain_anchors[i][f] = [p.x, p.y, p.z]
        wp = (arm.matrix_world @ arm.pose.bones["wrist_chain_l_01"].matrix).translation
        wrist_anchor[f] = [wp.x, wp.y, wp.z]

    print(
        f"[Hands Z cm] L=[{min(hand_l_zs)*100:.1f}, {max(hand_l_zs)*100:.1f}] "
        f"R=[{min(hand_r_zs)*100:.1f}, {max(hand_r_zs)*100:.1f}] "
        f"@impact(f{IMPACT_FRAME}): L={hand_l_zs[IMPACT_FRAME]*100:.1f} R={hand_r_zs[IMPACT_FRAME]*100:.1f}",
        flush=True,
    )

    fan_biases = [
        np.array([-0.10,  0.08, -0.10]),
        np.array([-0.06,  0.00, -0.14]),
        np.array([-0.12, -0.08, -0.10]),
        np.array([-0.14,  0.10, -0.20]),
        np.array([-0.16, -0.10, -0.20]),
        np.array([-0.18,  0.02, -0.28]),
    ]
    # Radial outward floor-splay directions when all 6 iron lanterns smash onto the ground!
    splay_dirs = [
        np.array([-0.82, -0.57]),
        np.array([-0.25, -0.97]),
        np.array([-0.96,  0.28]),
        np.array([-0.68, -0.73]),
        np.array([-0.92, -0.39]),
        np.array([-0.45, -0.89]),
    ]
    drags = [20.5, 19.5, 19.8, 17.8, 17.2, 15.8]
    settle_start = 114  # Smooth recovery into Idle[0] over final 0.40s

    p1_all, p2_all, La_all, L2_all = [], [], [], []
    for i in range(6):
        bn_a = f"lantern_chain_0{i+1}_a"
        bn_b = f"lantern_chain_0{i+1}_b"
        bn_l = f"lantern_0{i+1}"
        La = bone_rest_len[bn_a]; Lb = bone_rest_len[bn_b]; Lc = bone_rest_len[bn_l]
        _, p1, p2 = eval_verlet_ground_slam(
            anchor_pos=chain_anchors[i],
            rest_dir_a=np.array(bone_rest_dir[bn_a], dtype=np.float64),
            rest_dir_b=np.array(bone_rest_dir[bn_b], dtype=np.float64),
            L_a=La, L_b=Lb, L_cage=Lc,
            torso_bot=torso_bot, torso_top=torso_top,
            torso_radius=0.44, drag=drags[i],
            fan_bias_world=fan_biases[i],
            splay_dir_xy=splay_dirs[i],
            settle_start=settle_start, phase_idx=i,
        )
        p1_all.append(p1); p2_all.append(p2); La_all.append(La); L2_all.append(Lb + Lc * 0.50)

    s7.separate_six_lanterns(chain_anchors, p1_all, p2_all, La_all, L2_all, min_sep=0.285, settle_start=settle_start)
    # Re-enforce floor clamp after lantern-to-lantern separation so zero lantern dips underground!
    for i in range(6):
        p1_all[i][:, 2] = np.maximum(p1_all[i][:, 2], FLOOR_Z + 0.24)
        p2_all[i][:, 2] = np.maximum(p2_all[i][:, 2], FLOOR_Z + 0.17)

    _, wp1, wp2 = eval_verlet_ground_slam(
        anchor_pos=wrist_anchor,
        rest_dir_a=np.array(bone_rest_dir["wrist_chain_l_01"], dtype=np.float64),
        rest_dir_b=np.array(bone_rest_dir["wrist_chain_l_02"], dtype=np.float64),
        L_a=bone_rest_len["wrist_chain_l_01"],
        L_b=bone_rest_len["wrist_chain_l_02"],
        L_cage=0.05,
        torso_bot=torso_bot, torso_top=torso_top,
        torso_radius=0.38, drag=11.0,
        fan_bias_world=np.array([0.14, -0.10, -0.10]),
        splay_dir_xy=np.array([0.75, -0.66]),
        settle_start=settle_start, phase_idx=7,
        floor_margin_p1=0.14, floor_margin_p2=0.09,
    )

    def set_wrot_only(bn: str, target_m3: Matrix):
        pb = arm.pose.bones.get(bn)
        if not pb:
            return
        cur_pos_local = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = cur_pos_local
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    max_lantern_z = 0.0
    min_lantern_z = 99.0
    max_reach_m = 0.0
    for f in range(OUT_FRAMES):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        da_w = Vector((wp1[f] - wrist_anchor[f]).tolist()).normalized()
        db_w = Vector((wp2[f] - wp1[f]).tolist()).normalized()
        set_wrot_only("wrist_chain_l_01", bone_rest_dir["wrist_chain_l_01"].rotation_difference(da_w).to_matrix() @ rest_rot["wrist_chain_l_01"])
        set_wrot_only("wrist_chain_l_02", bone_rest_dir["wrist_chain_l_02"].rotation_difference(db_w).to_matrix() @ rest_rot["wrist_chain_l_02"])
        for bn in ("wrist_chain_l_01", "wrist_chain_l_02"):
            arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

        for i in range(6):
            bn_a = f"lantern_chain_0{i+1}_a"
            bn_b = f"lantern_chain_0{i+1}_b"
            bn_l = f"lantern_0{i+1}"
            d_xy = float(np.linalg.norm(p2_all[i][f, :2] - torso_bot[f, :2]))
            if d_xy > max_reach_m:
                max_reach_m = d_xy
            max_lantern_z = max(max_lantern_z, float(p2_all[i][f, 2]))
            min_lantern_z = min(min_lantern_z, float(p2_all[i][f, 2]))

            da = Vector((p1_all[i][f] - chain_anchors[i][f]).tolist()).normalized()
            db = Vector((p2_all[i][f] - p1_all[i][f]).tolist()).normalized()
            qa = bone_rest_dir[bn_a].rotation_difference(da)
            qb = bone_rest_dir[bn_b].rotation_difference(db)

            # Heavy cast-iron cage angular lag (snappier 2-frame lag on vertical slam!)
            db_m1 = Vector((p2_all[i][max(0, f - 1)] - p1_all[i][max(0, f - 1)]).tolist()).normalized()
            db_m2 = Vector((p2_all[i][max(0, f - 2)] - p1_all[i][max(0, f - 2)]).tolist()).normalized()
            d_cage = (db * 0.60 + db_m1 * 0.25 + db_m2 * 0.15).normalized()
            spin_deg = 3.0 * math.sin(f * 0.16 + i * 1.1)
            ql = Quaternion(d_cage, math.radians(spin_deg)) @ bone_rest_dir[bn_l].rotation_difference(d_cage)

            set_wrot_only(bn_a, qa.to_matrix() @ rest_rot[bn_a])
            set_wrot_only(bn_b, qb.to_matrix() @ rest_rot[bn_b])
            set_wrot_only(bn_l, ql.to_matrix() @ rest_rot[bn_l])
            for bn in (bn_a, bn_b, bn_l):
                arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    for m in disabled_mods:
        m.show_viewport = True

    check_zs = []
    for f in (0, 11, 45, 53, 64, 78, 105, OUT_FRAMES - 1):
        scene.frame_set(f + 1)
        deps.update()
        check_zs.append(round((s4.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=False) - FLOOR_Z) * 100.0, 2))

    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    SLAM_ARCH_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = MASTERS_DIR / "A_ChainWatcher_AttackGroundSlam.fbx"
    s10.export_armature_fbx(arm, out_fbx)
    shutil.copy2(str(out_fbx), str(SLAM_ARCH_DIR / out_fbx.name))
    print(
        f"[EXPORTED+V3.8-480Hz] {out_fbx.name}: {OUT_FRAMES}f ({(OUT_FRAMES-1)/FPS:.3f}s), "
        f"reach={max_reach_m*100:.1f}cm, lanternZ=[{min_lantern_z*100:.1f}, {max_lantern_z*100:.1f}]cm, ground_err={check_zs}",
        flush=True,
    )

    # Render 12-tile Cycles OptiX Real-Mesh Showcase Sheet + 23-frame 1:1 Real-Time GIF!
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)
    cam_o = s4.setup_qa_cycles_renderer()
    # Slightly wider 3/4 front-left hero angle so full 3.7m towering overhead raise + ground smash stay cleanly inside frame!
    cam_o.location = Vector((-3.05, -5.35, 1.90))
    cam_o.data.lens = 36.0
    aim_dir = Vector((-0.05, -0.15, 1.55)) - cam_o.location
    cam_o.rotation_euler = aim_dir.to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 460
    scene.render.resolution_y = 460

    tile_specs = [
        (0,   "0.00s Idle锚点起手"),
        (11,  "0.18s 沉膝前收蓄势"),
        (26,  "0.43s 双臂前弧拉起"),
        (45,  "0.75s 双臂高举过顶"),
        (53,  "0.88s 凌空悬停预警"),
        (59,  "0.98s 爆发垂直下劈"),
        (64,  "1.07s ★ 裂地重砸爆裂"),
        (72,  "1.20s 震地冲击定帧"),
        (86,  "1.43s 压制地面收力"),
        (104, "1.73s 沉重拔灯起身"),
        (120, "2.00s 提灯回落稳步"),
        (138, "2.30s 无缝回Idle[0]"),
    ]
    tiles_out = []
    for ti, (fn0, lbl) in enumerate(tile_specs):
        p = TILES_DIR / f"groundslam_k{ti:02d}.png"
        scene.frame_set(fn0 + 1)
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tiles_out.append({"frame": fn0, "label": lbl, "path": str(p)})

    # 1:1 Real-Time 2.30s Looping GIF (23 frames @ 10fps = 2.30s!)
    gif_out = []
    scene.cycles.samples = 10
    for gi in range(23):
        t_s = gi * 0.10
        fn = max(1, min(OUT_FRAMES, int(round(t_s * FPS)) + 1))
        phase = "举臂预警" if t_s < 0.90 else ("爆发下劈" if t_s < 1.05 else ("★ 裂地砸地AOE" if t_s < 1.48 else "重灯起身"))
        p = GIF_DIR / f"groundslam_rt_{gi:02d}.png"
        scene.frame_set(fn)
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        gif_out.append({"frame": fn - 1, "label": f"GroundSlam ({t_s:.2f}s / 2.30s · {phase})", "path": str(p)})

    manifest = {
        "asset_name": "A_ChainWatcher_AttackGroundSlam",
        "frames": OUT_FRAMES,
        "fps": FPS,
        "duration_s": round((OUT_FRAMES - 1) / float(FPS), 3),
        "impact_time_s": IMPACT_TIME_S,
        "impact_frame": IMPACT_FRAME,
        "fbx_path": str(out_fbx),
        "peak_lantern_reach_cm": round(max_reach_m * 100.0, 1),
        "lantern_z_range_cm": [round(min_lantern_z * 100.0, 1), round(max_lantern_z * 100.0, 1)],
        "hand_l_z_range_cm": [round(min(hand_l_zs) * 100.0, 1), round(max(hand_l_zs) * 100.0, 1)],
        "hand_r_z_range_cm": [round(min(hand_r_zs) * 100.0, 1), round(max(hand_r_zs) * 100.0, 1)],
        "ground_err_cm_samples": check_zs,
        "max_abs_ground_err_cm": max(abs(x) for x in check_zs),
        "tiles": tiles_out,
        "gif_frames": gif_out,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] GroundSlam polished & rendered -> {out_fbx}", flush=True)


if __name__ == "__main__":
    main()
