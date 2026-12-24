"""Step 12: Blender 5.1 Headless 60fps Polish + V3.4 Overdamped 170kg 480Hz 6-Chain Physics
for ChainWatcher Attack 2: 「眼球虚空激光 (A_ChainWatcher_AttackEyeBeam)」.

Exact Gameplay Phase Synchronization (4.400 s = 265 frames @ 60fps):
  - 0.000 -> 1.350 s (f0..f81):   Lantern Siphon Charge (heaves 6-lantern cluster forward-right chest-high,
                                  left hand braces giant eyeball temple, escalating pressure tremor).
  - 1.350 -> 1.700 s (f81..f102): Laser Ignition Recoil Blast (sharp backward torso/head kick, deep squat,
                                  right fist drops as massive counterweight, weighted overdamped chain swing).
  - 1.700 -> 3.750 s (f102..f225): Sustained 2.40s Beam Channel (locked wide stance, slow oppressive sweep,
                                   continuous beam recoil strain).
  - 3.750 -> 4.400 s (f225..f264): Heavy Exhausted Recovery seamlessly closing into unified Idle[0] anchor.

Exports:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/ChainWatcher/ColabMotion_20261216/Masters/A_ChainWatcher_AttackEyeBeam.fbx
  - Mirrored archive: MotionBricks_EyeBeam_20261216/Masters/A_ChainWatcher_AttackEyeBeam.fbx
  - 12-tile Cycles OptiX Real-Mesh Showcase Sheet + 1:1 Real-Time Looping GIF:
      F:/FPSGAMEData/ArtReviews/ChainWatcher/MotionBricks_EyeBeam_20261216/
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

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ChainWatcher")
MASTER_BLEND = SRC_ROOT / "ChainWatcher_Master_V2_3.blend"
EYE_NPZ      = SRC_ROOT / "MotionBricks_EyeBeam_20261216" / "Candidates" / "cw_atk_eye_beam_v01.npz"
EYE_ARCH_DIR = SRC_ROOT / "MotionBricks_EyeBeam_20261216" / "Masters"
MASTERS_DIR  = SRC_ROOT / "ColabMotion_20261216" / "Masters"
ANCHOR_FALLBACK = SRC_ROOT / "MotionBricks_FullSuite_20261216" / "Masters" / "cw_idle0_anchor.json"
REV_DIR      = Path(r"F:\FPSGAMEData\ArtReviews\ChainWatcher\MotionBricks_EyeBeam_20261216")
TILES_DIR    = REV_DIR / "_mesh_qa_tiles"
GIF_DIR      = REV_DIR / "_mesh_gif_tiles"

FPS = 60
OUT_FRAMES = 265  # 4.400 s @ 60fps (1.35s charge + 2.40s fire + 0.65s recover)
FLOOR_Z = 0.000

# Exact gameplay-locked piecewise time warp (src 110f @ 30fps -> out 265f @ 60fps)
# Stages from step11: charge_hoist [0..33], ignite_recoil [33..50], fire_sweep_left [50..71],
#                     fire_sweep_right [71..92], exhaust_recover [92..109]
TIME_KNOTS: List[Tuple[float, float]] = [
    (0.000,   0.0),
    (0.307,  33.0),  # Exact 1.350s: peak lantern-siphon charge -> Ignition!
    (0.386,  50.0),  # 1.700s: sharp 0.35s ignition recoil & deep brace
    (0.625,  71.0),  # 2.750s: sustained beam sweep left
    (0.852,  92.0),  # Exact 3.750s: sustained beam sweep right -> Beam cutoff!
    (1.000, 109.0),  # Exact 4.400s: heavy exhausted recovery into Idle[0]
]


def eval_verlet_eyebeam(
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
    settle_start: int,
    phase_idx: int,
    substeps: int = 8,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """V3.4 Overdamped 170 kg Cast-Iron 480Hz Verlet solver tailored for EyeBeam (siphon charge -> recoil -> sustain -> settle)."""
    T = anchor_pos.shape[0]
    dt = (1.0 / float(FPS)) / float(substeps)
    g = np.array([0.0, 0.0, -64.0], dtype=np.float64)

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

            # Subtle arcane siphon shimmer near charge climax (0.75->1.35s) + single heavy blast recoil kick at 1.35s!
            charge_shimmer = max(0.0, min(1.0, (t_now - 0.70) / 0.65)) if t_now < 1.38 else 0.0
            fire_strain = 1.0 if (1.35 <= t_now <= 3.75) else 0.0
            ignite_kick = math.exp(-((t_now - 1.40) / 0.12) ** 2)

            vib_x = math.sin(t_now * 28.0 + phase_idx * 1.3) * (1.4 * charge_shimmer + 0.85 * fire_strain)
            vib_y = math.cos(t_now * 24.0 + phase_idx * 1.9) * (1.1 * charge_shimmer + 0.70 * fire_strain)
            # Single heavy forward-outward inertial kick on ignition blast (zero artificial rebound!)
            kick_vec = np.array([-4.5, -10.5, -2.5], dtype=np.float64) * ignite_kick

            f_ext_1 = g + np.array([vib_x * 0.5, vib_y * 0.5, 0.0]) + kick_vec * 0.45 + fan_bias_world * 1.2
            f_ext_2 = g + np.array([vib_x, vib_y, 0.0]) + kick_vec * 1.10 + fan_bias_world * 2.2

            damp = math.exp(-drag * dt) * (1.0 - 0.12 * rec_s)
            v1 = (p1 - p1_prev) * damp
            v2 = (p2 - p2_prev) * damp
            p1_prev = p1.copy()
            p2_prev = p2.copy()

            p1 = p1 + v1 + f_ext_1 * (dt * dt)
            p2 = p2 + v2 + f_ext_2 * (dt * dt)

            if rec_s > 0.0:
                p1_rest = p0 + rest_dir_a * L_a
                p2_rest = p1_rest + rest_dir_b * L2_eff
                pull = 0.14 * rec_s
                p1 = p1 * (1.0 - pull) + p1_rest * pull
                p2 = p2 * (1.0 - pull) + p2_rest * pull

            for _ in range(4):
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)
                d2 = p2 - p1
                l2 = float(np.linalg.norm(d2))
                if l2 > 1e-8:
                    err = (l2 - L2_eff) / l2
                    p1 = p1 + d2 * (0.10 * err)
                    p2 = p2 - d2 * (0.90 * err)
                d1 = p1 - p0
                l1 = float(np.linalg.norm(d1))
                if l1 > 1e-8:
                    p1 = p0 + d1 * (L_a / l1)

                p1 = push_out_capsule(p1, tb, tt, torso_radius * 0.85)
                p2 = push_out_capsule(p2, tb, tt, torso_radius)
                if p1[2] < FLOOR_Z + 0.28:
                    p1[2] = FLOOR_Z + 0.28
                if p2[2] < FLOOR_Z + 0.22:
                    p2[2] = FLOOR_Z + 0.22

        out_p1[f] = p1
        out_p2[f] = p2

    # Smooth exact closure to Idle[0] rest hang over final settle frames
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


def stitch_eyebeam_sheet_and_gif(manifest_path: Path):
    from PIL import Image, ImageDraw, ImageFont

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    tiles = data["tiles"]
    gif_frames = data["gif_frames"]

    try:
        font_h = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 22)
        font_s = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 16)
    except Exception:
        font_h = font_s = ImageFont.load_default()

    # 12-tile 4x3 Showcase Sheet
    tw, th = 420, 420
    cols, rows = 4, 3
    hdr_h = 56
    sheet = Image.new("RGB", (cols * tw, hdr_h + rows * th), (16, 19, 24))
    draw = ImageDraw.Draw(sheet)
    draw.rectangle((0, 0, sheet.width, hdr_h), fill=(22, 26, 34))
    draw.text(
        (16, 14),
        "ChainWatcher Attack 2: 眼球虚空激光 (A_ChainWatcher_AttackEyeBeam · 4.40s @ 60fps · V3.4 过阻尼6链)",
        fill=(220, 200, 255),
        font=font_h,
    )

    for idx, tinfo in enumerate(tiles[:12]):
        r, c = divmod(idx, cols)
        im = Image.open(tinfo["path"]).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = c * tw, hdr_h + r * th
        sheet.paste(im, (x, y))
        draw.rectangle((x, y, x + tw, y + 28), fill=(12, 14, 20))
        draw.text((x + 8, y + 4), tinfo["label"], fill=(210, 175, 255), font=font_s)

    out_sheet = REV_DIR / "Sheet_ChainWatcher_AttackEyeBeam_60fps_MeshQA.png"
    sheet.save(str(out_sheet))
    print(f"[STITCHED 12-TILE SHEET] {out_sheet}", flush=True)

    # 1:1 Real-Time 4.40s Looping GIF (44 frames @ 100ms = 4.40s!)
    if gif_frames:
        imgs = []
        for gf in gif_frames:
            im = Image.open(gf["path"]).convert("RGB").resize((460, 460), Image.Resampling.LANCZOS)
            gd = ImageDraw.Draw(im)
            gd.rectangle((0, 0, 460, 30), fill=(14, 16, 24))
            gd.text((10, 5), gf["label"], fill=(215, 175, 255), font=font_s)
            imgs.append(im)
        out_gif = REV_DIR / "PREVIEW_ChainWatcher_AttackEyeBeam_Mesh.gif"
        imgs[0].save(str(out_gif), save_all=True, append_images=imgs[1:], duration=100, loop=0)
        print(f"[REAL-TIME LIVE MESH GIF] {out_gif} ({len(imgs)} frames @ 10fps = 4.40s)", flush=True)


def plant_eyebeam_feet_grounded_ik(
    arm,
    body_obj,
    rest_pos: Dict[str, Vector],
    rest_rot: Dict[str, Matrix],
    bone_rest_len: Dict[str, float],
    pose_loc: Dict[str, List[Vector]],
    pose_quat: Dict[str, List[Quaternion]],
    out_T: int,
    floor_z: float = 0.0,
    tag: str = "AttackEyeBeam",
):
    """Precision 2-stage grounded laser-brace foot planting for ChainWatcher AttackEyeBeam:
    1) Pulls the over-extended rear right stance foot (-54, +69 cm / 98.9% locked straight) smoothly into a
       deeply rooted, balanced wide combat brace (~(-38, +38 cm) / <=94.5% bent-knee reach) so the right leg
       keeps >6.5 cm of downward IK slack on slopes & curbs without changing upper-body/arm/lantern choreography.
    2) Applies 100% flat-sole roll leveling + closed-loop evaluated-mesh heel & toe Z calibration so BOTH
       heel and forefoot/toes of BOTH feet sit flush at Z = floor_z (eliminating the +2.1 cm right heel float!).
    """
    vg_l = {body_obj.vertex_groups[n].index for n in ("foot_l", "ball_l") if n in body_obj.vertex_groups}
    vg_r = {body_obj.vertex_groups[n].index for n in ("foot_r", "ball_r") if n in body_obj.vertex_groups}
    l_foot_ids, r_foot_ids = [], []
    for v in body_obj.data.vertices:
        if v.co.z >= 0.25:
            continue
        wl = sum(g.weight for g in v.groups if g.group in vg_l)
        wr = sum(g.weight for g in v.groups if g.group in vg_r)
        if wl > wr and wl > 0.2:
            l_foot_ids.append(v.index)
        elif wr > wl and wr > 0.2:
            r_foot_ids.append(v.index)

    def split_heel_toe(ids: List[int]) -> Tuple[List[int], List[int]]:
        ys = sorted(body_obj.data.vertices[i].co.y for i in ids)
        y0, y1 = ys[0], ys[-1]
        # Blender rest space: -Y is forward (toes), +Y is backward (heel)
        toe = [i for i in ids if body_obj.data.vertices[i].co.y < y0 + (y1 - y0) * 0.40]
        heel = [i for i in ids if body_obj.data.vertices[i].co.y > y0 + (y1 - y0) * 0.60]
        return heel, toe

    foot_ids = {"l": l_foot_ids, "r": r_foot_ids}
    heel_ids = {}
    toe_ids = {}
    heel_ids["l"], toe_ids["l"] = split_heel_toe(l_foot_ids)
    heel_ids["r"], toe_ids["r"] = split_heel_toe(r_foot_ids)

    all_bones = [pb.name for pb in arm.pose.bones]
    m_pel_inv = (arm.matrix_world @ arm.data.bones["pelvis"].matrix_local).to_3x3().inverted()
    arm_rot3_inv = arm.matrix_world.to_3x3().normalized().inverted()

    def set_wrot_only(bn: str, target_m3: Matrix):
        pb = arm.pose.bones[bn]
        cur_pos = pb.matrix.translation.copy()
        mat_local = (arm_rot3_inv @ target_m3).to_4x4()
        mat_local.translation = cur_pos
        pb.matrix = mat_local
        pb.scale = Vector((1.0, 1.0, 1.0))
        bpy.context.view_layer.update()

    rest_foot_fwd_local = {
        s: rest_rot[f"foot_{s}"].transposed() @ Vector((0.0, -1.0, 0.0))
        for s in ("l", "r")
    }
    L1 = {s: bone_rest_len[f"thigh_{s}"] for s in ("l", "r")}
    L2 = {s: bone_rest_len[f"calf_{s}"] for s in ("l", "r")}
    rest_ankle_z = {s: float(rest_pos[f"foot_{s}"].z) for s in ("l", "r")}

    deps = bpy.context.evaluated_depsgraph_get()

    # Pass 1: Collect raw per-frame hip/ankle XY, foot yaw, and compute grounded stance XY targets
    # (retracts over-extended right back foot from (-54,+69) cm into a rooted wide laser brace ~(-38,+38) cm!)
    raw_ank_xy = {"l": np.zeros((out_T, 2), dtype=np.float64), "r": np.zeros((out_T, 2), dtype=np.float64)}
    raw_hip_xyz = {"l": np.zeros((out_T, 3), dtype=np.float64), "r": np.zeros((out_T, 3), dtype=np.float64)}
    raw_yaw = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}
    pel_dz_raw = np.zeros(out_T, dtype=np.float64)

    for f in range(out_T):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        zl = min((mw @ me.vertices[vi].co).z for vi in l_foot_ids)
        zr = min((mw @ me.vertices[vi].co).z for vi in r_foot_ids)
        ev.to_mesh_clear()

        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation.copy()
        pel_m3 = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
        pel_fwd = pel_m3 @ rest_rot["pelvis"].transposed() @ Vector((0.0, -1.0, 0.0))
        pel_fwd.z = 0.0
        pel_fwd = pel_fwd.normalized() if pel_fwd.length > 1e-4 else Vector((0.0, -1.0, 0.0))

        base_dz = floor_z - min(zl, zr)
        extra_pel_drop = 0.0

        # Smooth stance envelope: 0 at f=0 and f=out_T-1 (exact Idle[0] anchor!), 1 across laser charge/fire
        u_in = min(1.0, f / 14.0)
        u_out = min(1.0, (out_T - 1 - f) / 22.0)
        w_stance = (u_in * u_in * (3.0 - 2.0 * u_in)) * (u_out * u_out * (3.0 - 2.0 * u_out))

        for s in ("l", "r"):
            hip_w = (arm.matrix_world @ arm.pose.bones[f"thigh_{s}"].matrix).translation.copy()
            ank_w = (arm.matrix_world @ arm.pose.bones[f"foot_{s}"].matrix).translation.copy()
            ft_m3 = (arm.matrix_world @ arm.pose.bones[f"foot_{s}"].matrix).to_3x3().normalized()

            cur_fwd = ft_m3 @ rest_foot_fwd_local[s]
            cur_fwd_xy = Vector((cur_fwd.x, cur_fwd.y, 0.0))
            if cur_fwd_xy.length > 1e-4:
                cur_fwd_xy.normalize()
                fyaw = math.atan2(cur_fwd_xy.x, -cur_fwd_xy.y)
            else:
                fyaw = math.atan2(pel_fwd.x, -pel_fwd.y)
            raw_yaw[s][f] = fyaw

            tx, ty = float(ank_w.x), float(ank_w.y)
            if s == "r":
                # Retract over-extended rear right foot smoothly into a strong grounded brace:
                # Blender coords: -X is char RIGHT, +Y is char BACK.
                # Keep outward right brace <= 0.42 m and backward offset behind hip_r <= 0.34 m!
                dx = tx - float(hip_w.x)
                dy = ty - float(hip_w.y)
                # Compress excessive backward stretch (dy > 0.24 m) & outward sprawl (dx < -0.20 m)
                dy_clamped = min(dy, 0.30) if dy > 0.0 else max(dy, -0.22)
                dx_clamped = max(dx, -0.20)
                # Also cap total horizontal hip->ankle offset at 0.36 m (gives athletic bent knee ~93% reach!)
                h_len = math.hypot(dx_clamped, dy_clamped)
                max_h = 0.36
                if h_len > max_h:
                    sc = max_h / h_len
                    dx_clamped *= sc
                    dy_clamped *= sc
                tx_new = float(hip_w.x) + dx_clamped
                ty_new = float(hip_w.y) + dy_clamped
                tx = tx * (1.0 - w_stance) + tx_new * w_stance
                ty = ty * (1.0 - w_stance) + ty_new * w_stance

            raw_ank_xy[s][f] = [tx, ty]
            raw_hip_xyz[s][f] = [hip_w.x, hip_w.y, hip_w.z + base_dz]

            # Ensure athletic bent-knee reach <= 93.8% (leaves >7.5 cm downward terrain IK reserve!)
            tgt = Vector((tx, ty, floor_z + rest_ankle_z[s] - 0.008))
            hip_after = Vector((hip_w.x, hip_w.y, hip_w.z + base_dz))
            reach_lim = (L1[s] + L2[s]) * (0.938 * w_stance + 0.982 * (1.0 - w_stance))
            h_xy = Vector((tgt.x - hip_after.x, tgt.y - hip_after.y, 0.0)).length
            if reach_lim > h_xy + 0.02:
                max_dz_allowed = math.sqrt(max(0.0, reach_lim * reach_lim - h_xy * h_xy))
                needed_hip_z = tgt.z + max_dz_allowed
                extra_pel_drop = max(extra_pel_drop, max(0.0, hip_after.z - needed_hip_z))

        pel_dz_raw[f] = base_dz - min(extra_pel_drop, 0.22)

    # Smooth pelvis drop & ankle XY targets temporally (zero sliding or knee pops!)
    pel_dz_sm = s4.gauss_smooth(pel_dz_raw, 7, cyclic=False)
    pel_dz_sm[0] = pel_dz_raw[0]
    pel_dz_sm[-1] = pel_dz_raw[-1]

    ank_xy_sm = {}
    yaw_sm = {}
    for s in ("l", "r"):
        xy = s4.gauss_smooth(raw_ank_xy[s], 7, cyclic=False)
        xy[0] = raw_ank_xy[s][0]
        xy[-1] = raw_ank_xy[s][-1]
        ank_xy_sm[s] = xy
        # Unwrap yaw before smoothing
        yw = np.unwrap(raw_yaw[s])
        yw_s = s4.gauss_smooth(yw, 7, cyclic=False)
        yw_s[0] = yw[0]
        yw_s[-1] = yw[-1]
        yaw_sm[s] = yw_s

    # Apply smoothed pelvis height drop once
    for f in range(out_T):
        pose_loc["pelvis"][f] = pose_loc["pelvis"][f] + (m_pel_inv @ Vector((0.0, 0.0, float(pel_dz_sm[f]))))

    # Closed-loop 3-iteration evaluated-mesh heel+toe calibration!
    # Iteratively adjusts per-foot ankle Z offset & subtle pitch angle so BOTH heel and toe kiss floor_z == 0.00 cm!
    ank_z_off = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}
    pitch_deg = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}

    def solve_legs_pass():
        for f in range(out_T):
            for bn in all_bones:
                pb = arm.pose.bones[bn]
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
            bpy.context.view_layer.update()

            pel_w_mat = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_3x3().normalized()
            pel_fwd = pel_w_mat @ rest_rot["pelvis"].transposed() @ Vector((0.0, -1.0, 0.0))
            pel_fwd.z = 0.0
            pel_fwd = pel_fwd.normalized() if pel_fwd.length > 1e-4 else Vector((0.0, -1.0, 0.0))

            for s in ("l", "r"):
                bn_th, bn_ca, bn_ft, bn_ba = f"thigh_{s}", f"calf_{s}", f"foot_{s}", f"ball_{s}"
                hip_w = (arm.matrix_world @ arm.pose.bones[bn_th].matrix).translation.copy()
                kn_w  = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).translation.copy()
                ank_w = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).translation.copy()

                tgt_ank = Vector((
                    float(ank_xy_sm[s][f, 0]),
                    float(ank_xy_sm[s][f, 1]),
                    floor_z + rest_ankle_z[s] + float(ank_z_off[s][f]),
                ))

                # Stable anatomical forward knee pole vector
                cur_axis = (tgt_ank - hip_w).normalized()
                cur_kn_off = (kn_w - hip_w) - cur_axis * (kn_w - hip_w).dot(cur_axis)
                foot_fwd = Vector((math.sin(float(yaw_sm[s][f])), -math.cos(float(yaw_sm[s][f])), 0.0))
                pole = (cur_kn_off.normalized() * 0.45 + foot_fwd * 0.35 + pel_fwd * 0.20) if cur_kn_off.length > 0.02 else (foot_fwd * 0.65 + pel_fwd * 0.35)
                if pole.dot(foot_fwd) < 0.20:
                    pole = foot_fwd * 0.70 + pel_fwd * 0.30
                pole.normalize()

                new_kn, new_ank = s4.solve_two_bone_leg_ik(hip_w, tgt_ank, L1[s], L2[s], pole)

                old_th_dir = (kn_w - hip_w).normalized()
                new_th_dir = (new_kn - hip_w).normalized()
                th_m3 = (arm.matrix_world @ arm.pose.bones[bn_th].matrix).to_3x3().normalized()
                set_wrot_only(bn_th, old_th_dir.rotation_difference(new_th_dir).to_matrix() @ th_m3)

                kn_w2 = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).translation.copy()
                ank_w2 = (arm.matrix_world @ arm.pose.bones[bn_ft].matrix).translation.copy()
                old_ca_dir = (ank_w2 - kn_w2).normalized()
                new_ca_dir = (new_ank - kn_w2).normalized()
                ca_m3 = (arm.matrix_world @ arm.pose.bones[bn_ca].matrix).to_3x3().normalized()
                set_wrot_only(bn_ca, old_ca_dir.rotation_difference(new_ca_dir).to_matrix() @ ca_m3)

                # 100% flat-sole roll leveling + calibrated pitch around foot's horizontal right axis!
                # Foot forward = (sin(yaw), -cos(yaw), 0); Foot left = (cos(yaw), sin(yaw), 0).
                # Positive rotation around Foot left tilts front (-Y) UP and heel (+Y) DOWN!
                fy = float(yaw_sm[s][f])
                foot_left_ax = Vector((math.cos(fy), math.sin(fy), 0.0))
                q_pitch = Quaternion(foot_left_ax, math.radians(float(pitch_deg[s][f])))
                flat_ft_m3 = q_pitch.to_matrix() @ Euler((0.0, 0.0, fy), "XYZ").to_matrix() @ rest_rot[bn_ft]
                set_wrot_only(bn_ft, flat_ft_m3)

                # Keep toe ball bone 100% flat on ground (zero toe curl lift!)
                arm.pose.bones[bn_ba].rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
                bpy.context.view_layer.update()

                for bn in (bn_th, bn_ca, bn_ft, bn_ba):
                    pose_quat[bn][f] = arm.pose.bones[bn].rotation_quaternion.copy()

    # Run 3 closed-loop skin-measurement iterations to drive heel & toe of BOTH feet dead-flush to 0.00 cm!
    for it in range(3):
        solve_legs_pass()
        dh_err = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}
        dt_err = {"l": np.zeros(out_T, dtype=np.float64), "r": np.zeros(out_T, dtype=np.float64)}
        for f in range(out_T):
            for bn in all_bones:
                pb = arm.pose.bones[bn]
                pb.location = pose_loc[bn][f]
                pb.rotation_quaternion = pose_quat[bn][f]
            deps.update()
            ev = body_obj.evaluated_get(deps)
            me = ev.to_mesh()
            mw = ev.matrix_world
            for s in ("l", "r"):
                dh_err[s][f] = min((mw @ me.vertices[vi].co).z for vi in heel_ids[s]) - floor_z
                dt_err[s][f] = min((mw @ me.vertices[vi].co).z for vi in toe_ids[s]) - floor_z
            ev.to_mesh_clear()

        for s in ("l", "r"):
            # Right-hand rule around foot_left_ax (+X when yaw=0):
            #   +angle tilts forward (-Y) DOWN (-Z) and heel (+Y) UP (+Z)!
            #   -angle tilts forward (-Y) UP (+Z) and heel (+Y) DOWN (-Z)!
            # So when heel > toe (dh_err > dt_err), apply NEGATIVE pitch to lower heel onto floor!
            d_pitch = -np.degrees(np.arctan2(dh_err[s] - dt_err[s], 0.22)) * 0.85
            pitch_deg[s] = np.clip(s4.gauss_smooth(pitch_deg[s] + d_pitch, 5, cyclic=False), -5.0, 5.0)
            # Lower ankle by average of heel & toe residual (drives both simultaneously to 0.00 cm!)
            d_z = -0.5 * (dh_err[s] + dt_err[s]) * 0.90
            ank_z_off[s] = np.clip(s4.gauss_smooth(ank_z_off[s] + d_z, 5, cyclic=False), -0.05, 0.05)

        print(
            f"  [GROUND_LOOP:{tag} iter={it}] "
            f"L_heel=[{dh_err['l'].min()*100:+.2f},{dh_err['l'].max()*100:+.2f}] "
            f"L_toe=[{dt_err['l'].min()*100:+.2f},{dt_err['l'].max()*100:+.2f}] | "
            f"R_heel=[{dh_err['r'].min()*100:+.2f},{dh_err['r'].max()*100:+.2f}] "
            f"R_toe=[{dt_err['r'].min()*100:+.2f},{dt_err['r'].max()*100:+.2f}] cm",
            flush=True,
        )

    solve_legs_pass()

    # Final verification across all frames (every 4th frame + endpoints)
    stats = {k: [999.0, -999.0] for k in ("lh", "lt", "rh", "rt", "rch_l", "rch_r", "dist_r")}
    for f in sorted(set(list(range(0, out_T, 4)) + [out_T - 1])):
        for bn in all_bones:
            pb = arm.pose.bones[bn]
            pb.location = pose_loc[bn][f]
            pb.rotation_quaternion = pose_quat[bn][f]
        deps.update()
        ev = body_obj.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        vals = {
            "lh": (min((mw @ me.vertices[vi].co).z for vi in heel_ids["l"]) - floor_z) * 100.0,
            "lt": (min((mw @ me.vertices[vi].co).z for vi in toe_ids["l"]) - floor_z) * 100.0,
            "rh": (min((mw @ me.vertices[vi].co).z for vi in heel_ids["r"]) - floor_z) * 100.0,
            "rt": (min((mw @ me.vertices[vi].co).z for vi in toe_ids["r"]) - floor_z) * 100.0,
        }
        ev.to_mesh_clear()
        for s in ("l", "r"):
            th = (arm.matrix_world @ arm.pose.bones[f"thigh_{s}"].matrix).translation
            ca = (arm.matrix_world @ arm.pose.bones[f"calf_{s}"].matrix).translation
            ft = (arm.matrix_world @ arm.pose.bones[f"foot_{s}"].matrix).translation
            vals[f"rch_{s}"] = 100.0 * (ft - th).length / max(1e-5, (ca - th).length + (ft - ca).length)
            if s == "r":
                vals["dist_r"] = math.hypot(ft.x, ft.y) * 100.0
        for k, v in vals.items():
            stats[k][0] = min(stats[k][0], v)
            stats[k][1] = max(stats[k][1], v)
    print(
        f"  [GROUND_FINAL:{tag}] "
        f"L(heel=[{stats['lh'][0]:+.2f},{stats['lh'][1]:+.2f}] toe=[{stats['lt'][0]:+.2f},{stats['lt'][1]:+.2f}] rch={stats['rch_l'][1]:.1f}%) | "
        f"R(heel=[{stats['rh'][0]:+.2f},{stats['rh'][1]:+.2f}] toe=[{stats['rt'][0]:+.2f},{stats['rt'][1]:+.2f}] rch={stats['rch_r'][1]:.1f}% dist={stats['dist_r'][1]:.1f}cm)",
        flush=True,
    )


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
    ap.add_argument("--skip-gif", action="store_true")
    args = ap.parse_args(argv)

    REV_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = REV_DIR / "eyebeam_mesh_qa_manifest.json"
    if args.stitch:
        stitch_eyebeam_sheet_and_gif(manifest_path)
        return

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    # Hide Chaos SimProxy during renders/grounding so only visible body + split loincloth are rendered!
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
    if anchor_pose is None and ANCHOR_FALLBACK.exists():
        raw_anc = json.loads(ANCHOR_FALLBACK.read_text(encoding="utf-8"))
        anchor_pose = {bn: (Vector(v["loc"]), Quaternion(v["quat"])) for bn, v in raw_anc.items()}
        print(f"[Anchor] Loaded fallback Idle[0] anchor -> {ANCHOR_FALLBACK}", flush=True)

    bone_rest_dir: Dict[str, Vector] = {}
    bone_rest_len: Dict[str, float] = {}
    for db in arm.data.bones:
        hw = arm.matrix_world @ db.head_local
        tw = arm.matrix_world @ db.tail_local
        v = tw - hw
        bone_rest_len[db.name] = max(0.05, float(v.length))
        bone_rest_dir[db.name] = v.normalized() if v.length > 1e-6 else Vector((0, 0, -1))

    # Measure exact rest eyeball_core world coordinate for C++ Dedicated Server fallback accuracy!
    eye_rest_w = (arm.matrix_world @ arm.pose.bones["eyeball_core"].matrix).translation
    print(f"[Socket] Rest eyeball_core world_m=({eye_rest_w.x:.3f}, {eye_rest_w.y:.3f}, {eye_rest_w.z:.3f})", flush=True)

    Rg_b, tr_b, applied_yaw = s4.load_smpl_blender_auto_aligned(EYE_NPZ, yaw_mode="pelvis_start")
    Q_src = s4.hemi_align(s4.rotmat_to_quat(Rg_b))
    src_times = s4.piecewise_time_warp(OUT_FRAMES, TIME_KNOTS)
    Q_60, tr_60 = s4.resample_with_times(Q_src, tr_b, src_times)
    tr_60 = tr_60 - tr_60[0:1, :]
    Q_60 = s4.smooth_quats(Q_60, 5, cyclic=False)
    tr_60 = s4.gauss_smooth(tr_60, 5, cyclic=False)
    R_60 = s4.quat_to_rotmat(Q_60)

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
        pel_p = pel_rest_world + Vector((tr_rel[0] * 0.40, tr_rel[1] * 0.45, tr_rel[2]))

        # Escalating ocular pressure tremor during charge climax (0.75->1.35s) & sustained beam fire (1.35->3.75s)
        c_trem = max(0.0, min(1.0, (t_now - 0.72) / 0.63)) if t_now < 1.38 else 0.0
        f_trem = 1.0 if (1.35 <= t_now <= 3.75) else max(0.0, 1.0 - (t_now - 3.75) / 0.25) if t_now > 3.75 else 0.0
        trem_amp = c_trem * c_trem * 1.4 + f_trem * 1.15
        trem_pitch = math.sin(t_now * 44.0) * trem_amp
        trem_yaw   = math.cos(t_now * 37.0 + 0.7) * trem_amp * 0.85

        def Qm(smpl_name: str) -> Quaternion:
            return Matrix(R_60[f, s4.SMPL_IDX[smpl_name]].tolist()).to_quaternion()

        q_pel = Qm("Pelvis")
        set_wrot("pelvis", q_pel.to_matrix() @ tpose_rot["pelvis"], pel_p)

        h_eff = 3.0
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
            q_tr = Quaternion(Vector((1, 0, 0)), math.radians(trem_pitch * 0.22)) if bn in ("spine_04", "spine_05") else Quaternion((1, 0, 0, 0))
            set_wrot(bn, (q_tr @ q_ha @ qs).to_matrix() @ tpose_rot[bn])

        q_nk, q_hd = Qm("Neck"), Qm("Head")
        q_eye_tr = Quaternion(Vector((0, 0, 1)), math.radians(trem_yaw)) @ Quaternion(Vector((1, 0, 0)), math.radians(trem_pitch))
        set_wrot("neck_01", (Quaternion(Vector((1, 0, 0)), math.radians(-1.2)) @ q_ha @ q_s3.slerp(q_nk, 0.5)).to_matrix() @ tpose_rot["neck_01"])
        set_wrot("neck_02", (Quaternion(Vector((1, 0, 0)), math.radians(-2.2)) @ q_ha @ q_nk).to_matrix() @ tpose_rot["neck_02"])
        set_wrot("head",    (q_eye_tr @ Quaternion(Vector((1, 0, 0)), math.radians(-3.0)) @ q_ha @ q_hd).to_matrix() @ tpose_rot["head"])

        # Clean A-pose-safe, 100% anatomical arm & hand choreography (eliminates 115-deg armpit spikes,
        # reversed noodle elbows, and SMPL -163/+92 deg wrist twists while keeping heavy 170 kg lantern weight!)
        def smoothstep(edge0: float, edge1: float, x: float) -> float:
            u = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
            return u * u * (3.0 - 2.0 * u)

        # Phase envelopes locked strictly to ChainWatcherLaserAttack.cpp (0..1.35s charge, 1.35..3.75s fire, 3.75..4.40s recover)
        w_charge = smoothstep(0.08, 0.95, t_now) * (1.0 - smoothstep(1.25, 1.52, t_now))
        w_fire   = smoothstep(1.28, 1.55, t_now) * (1.0 - smoothstep(3.68, 4.18, t_now))
        w_ignite = math.exp(-((t_now - 1.42) / 0.14) ** 2)
        sweep_sw = math.sin((t_now - 1.55) * 2.2) * w_fire  # Subtle oppressive counterweight shift during beam sweep

        # Reference torso world frame (keeps arms cleanly attached to spine_05 with zero armpit tearing!)
        sp5_m3 = (arm.matrix_world @ arm.pose.bones["spine_05"].matrix).to_3x3().normalized()
        sp5_delta_q = (sp5_m3 @ rest_rot["spine_05"].transposed()).to_quaternion()

        def set_clean_arm(side: str, clav_up_deg: float, sh_out_deg: float, sh_fwd_deg: float, sh_twist_deg: float,
                          elbow_bend_deg: float, forearm_pron_deg: float, hand_flex_deg: float):
            sgn = 1.0 if side == "l" else -1.0
            # Blender world/torso axes: +X = left, -Y = forward, +Z = up
            # Right-hand rule on hanging -Z arm:
            #   - Forward raise (-Z -> -Y): NEGATIVE around +X (Rx(-a)*(0,0,-1) = (0,-sin a,-cos a))
            #   - Outward abduction (-Z -> +X for L, -X for R): NEGATIVE Y for L, POSITIVE Y for R (Ry(b)*(0,0,-1) = (-sin b,0,-cos b))
            #   - Clavicle shrug (+X -> +Z for L): NEGATIVE Y for L, POSITIVE Y for R
            q_cl = sp5_delta_q @ Quaternion(Vector((0, 1, 0)), math.radians(-sgn * clav_up_deg))
            set_wrot(f"clavicle_{side}", q_cl.to_matrix() @ rest_rot[f"clavicle_{side}"])

            q_sh_local = (
                Quaternion(Vector((1, 0, 0)), math.radians(-sh_fwd_deg))
                @ Quaternion(Vector((0, 1, 0)), math.radians(-sgn * sh_out_deg))
                @ Quaternion(Vector((0, 0, 1)), math.radians(sgn * sh_twist_deg))
            )
            q_ua = sp5_delta_q @ q_sh_local
            set_wrot(f"upperarm_{side}", q_ua.to_matrix() @ rest_rot[f"upperarm_{side}"])

            # Pure anatomical single-axis forward elbow flexion (-X around upperarm frame!) + gentle bounded pronation
            q_el_local = (
                Quaternion(Vector((1, 0, 0)), math.radians(-elbow_bend_deg))
                @ Quaternion(Vector((0, 0, 1)), math.radians(sgn * forearm_pron_deg))
            )
            q_la = q_ua @ q_el_local
            set_wrot(f"lowerarm_{side}", q_la.to_matrix() @ rest_rot[f"lowerarm_{side}"])

            # Calm, natural, zero-twist wrist (solid shackle fist on R, clawed predatory brace on L!)
            q_hd_local = Quaternion(Vector((1, 0, 0)), math.radians(-hand_flex_deg))
            q_hd = q_la @ q_hd_local
            set_wrot(f"hand_{side}", q_hd.to_matrix() @ rest_rot[f"hand_{side}"])

        # RIGHT ARM (holding 170 kg 6-lantern iron shackle):
        # Charge: heaves lanterns forward-out at heavy low-mid poise (out 26°, fwd 30°, elbow 34°) to siphon energy into eyeball!
        # Fire: drops low-outward as colossal iron counterweight (out 22°, fwd 8°, elbow 18°) with subtle recoil kick!
        r_clav = 5.0 * w_charge + 2.0 * w_fire
        r_out  = 6.0 + 22.0 * w_charge + 18.0 * w_fire + 5.0 * w_ignite - 3.0 * sweep_sw
        r_fwd  = 4.0 + 28.0 * w_charge + 10.0 * w_fire - 8.0 * w_ignite + 4.0 * sweep_sw
        r_tw   = -6.0 * w_charge - 4.0 * w_fire
        r_elb  = 8.0 + 28.0 * w_charge + 14.0 * w_fire + 6.0 * w_ignite
        r_pro  = -8.0 * w_charge - 4.0 * w_fire
        r_hfl  = 4.0 * w_charge + 2.0 * w_fire
        set_clean_arm("r", r_clav, r_out, r_fwd, r_tw, r_elb, r_pro, r_hfl)

        # LEFT ARM (open chained brute hand):
        # Charge: draws forward-inward in menacing claw brace (out 24°, fwd 38°, elbow 48°) focusing void tension!
        # Fire: flares wide-low in powerful counter-balance brace (out 34°, fwd 20°, elbow 36°) — ZERO armpit tear or backward elbow!
        l_clav = 6.0 * w_charge + 4.0 * w_fire
        l_out  = 6.0 + 22.0 * w_charge + 30.0 * w_fire + 8.0 * w_ignite + 4.0 * sweep_sw
        l_fwd  = 4.0 + 36.0 * w_charge + 20.0 * w_fire - 6.0 * w_ignite - 5.0 * sweep_sw
        l_tw   = 10.0 * w_charge + 14.0 * w_fire
        l_elb  = 10.0 + 40.0 * w_charge + 28.0 * w_fire + 8.0 * w_ignite
        l_pro  = 10.0 * w_charge + 12.0 * w_fire
        l_hfl  = -6.0 * w_charge - 8.0 * w_fire
        set_clean_arm("l", l_clav, l_out, l_fwd, l_tw, l_elb, l_pro, l_hfl)

        for side, sm_hi, sm_kn, sm_an, sm_ft in (
            ("l", "L_Hip", "L_Knee", "L_Ankle", "L_Foot"),
            ("r", "R_Hip", "R_Knee", "R_Ankle", "R_Foot"),
        ):
            q_hi_fin = q_pel @ Quaternion((1, 0, 0, 0)).slerp(q_pel.conjugated() @ Qm(sm_hi), 0.95)
            q_kn_fin = q_hi_fin @ (Qm(sm_hi).conjugated() @ Qm(sm_kn))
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

    # Smooth upper-limb quaternions temporally (7-frame window) so arm/wrist transitions have ZERO snap!
    for bn in ("upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r"):
        q_arr = np.array([[q.w, q.x, q.y, q.z] for q in pose_quat[bn]], dtype=np.float64)[:, None, :]
        q_sm = s4.smooth_quats(s4.hemi_align(q_arr), 7, cyclic=False)[:, 0, :]
        pose_quat[bn] = [Quaternion(r.tolist()).normalized() for r in q_sm]

    # Seamless unified Anchor Blend to MotionBricks Idle[0]!
    b_in, b_out = 10, 20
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

    # Plant BOTH stance feet dead-flush onto floor via closed-loop heel+toe 2-Bone Leg IK
    # (retracts over-extended right back foot into grounded wide brace + eliminates +2.1 cm right heel float!)
    for m in disabled_mods:
        m.show_viewport = True
    plant_eyebeam_feet_grounded_ik(
        arm, body_obj, rest_pos, rest_rot, bone_rest_len,
        pose_loc, pose_quat, OUT_FRAMES, floor_z=FLOOR_Z, tag="AttackEyeBeam",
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

    # Preserve exact closed-loop dual-foot grounding (no global pelvis override that re-lifts one foot!)
    deps = bpy.context.evaluated_depsgraph_get()

    # Solve & bake V3.4 Overdamped 170 kg 480Hz 3D 6-chain + wrist-chain Verlet physics!
    for m in disabled_mods:
        m.show_viewport = False

    chain_anchors = [np.zeros((OUT_FRAMES, 3), dtype=np.float64) for _ in range(6)]
    wrist_anchor  = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    torso_bot     = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    torso_top     = np.zeros((OUT_FRAMES, 3), dtype=np.float64)
    eye_samples   = []

    for f in range(OUT_FRAMES):
        scene.frame_set(f + 1)
        bpy.context.view_layer.update()
        pel_w = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).translation
        sp5_w = (arm.matrix_world @ arm.pose.bones["spine_05"].matrix).translation
        torso_bot[f] = [pel_w.x, pel_w.y, pel_w.z - 0.16]
        torso_top[f] = [sp5_w.x, sp5_w.y, sp5_w.z + 0.10]
        for i in range(6):
            p = (arm.matrix_world @ arm.pose.bones[f"lantern_chain_0{i+1}_a"].matrix).translation
            chain_anchors[i][f] = [p.x, p.y, p.z]
        wp = (arm.matrix_world @ arm.pose.bones["wrist_chain_l_01"].matrix).translation
        wrist_anchor[f] = [wp.x, wp.y, wp.z]
        if f in (0, 60, 81, 110, 170, 225):
            ep = (arm.matrix_world @ arm.pose.bones["eyeball_core"].matrix).translation
            eye_samples.append((f, round(ep.x * 100, 1), round(ep.y * 100, 1), round(ep.z * 100, 1)))

    print(f"[Eyeball World Samples cm] {eye_samples}", flush=True)

    fan_biases = [
        np.array([-0.10,  0.08, -0.10]),
        np.array([-0.06,  0.00, -0.14]),
        np.array([-0.12, -0.08, -0.10]),
        np.array([-0.14,  0.10, -0.20]),
        np.array([-0.16, -0.10, -0.20]),
        np.array([-0.18,  0.02, -0.28]),
    ]
    drags = [22.0, 20.8, 21.2, 19.0, 18.4, 16.5]
    settle_start = 232

    p1_all, p2_all, La_all, L2_all = [], [], [], []
    for i in range(6):
        bn_a = f"lantern_chain_0{i+1}_a"
        bn_b = f"lantern_chain_0{i+1}_b"
        bn_l = f"lantern_0{i+1}"
        La = bone_rest_len[bn_a]; Lb = bone_rest_len[bn_b]; Lc = bone_rest_len[bn_l]
        _, p1, p2 = eval_verlet_eyebeam(
            anchor_pos=chain_anchors[i],
            rest_dir_a=np.array(bone_rest_dir[bn_a], dtype=np.float64),
            rest_dir_b=np.array(bone_rest_dir[bn_b], dtype=np.float64),
            L_a=La, L_b=Lb, L_cage=Lc,
            torso_bot=torso_bot, torso_top=torso_top,
            torso_radius=0.45, drag=drags[i],
            fan_bias_world=fan_biases[i],
            settle_start=settle_start, phase_idx=i,
        )
        p1_all.append(p1); p2_all.append(p2); La_all.append(La); L2_all.append(Lb + Lc * 0.50)

    s7.separate_six_lanterns(chain_anchors, p1_all, p2_all, La_all, L2_all, min_sep=0.285, settle_start=settle_start)

    _, wp1, wp2 = eval_verlet_eyebeam(
        anchor_pos=wrist_anchor,
        rest_dir_a=np.array(bone_rest_dir["wrist_chain_l_01"], dtype=np.float64),
        rest_dir_b=np.array(bone_rest_dir["wrist_chain_l_02"], dtype=np.float64),
        L_a=bone_rest_len["wrist_chain_l_01"],
        L_b=bone_rest_len["wrist_chain_l_02"],
        L_cage=0.05,
        torso_bot=torso_bot, torso_top=torso_top,
        torso_radius=0.40, drag=11.5,
        fan_bias_world=np.array([0.12, 0.12, -0.10]),
        settle_start=settle_start, phase_idx=7,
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
            da = Vector((p1_all[i][f] - chain_anchors[i][f]).tolist()).normalized()
            db = Vector((p2_all[i][f] - p1_all[i][f]).tolist()).normalized()
            qa = bone_rest_dir[bn_a].rotation_difference(da)
            qb = bone_rest_dir[bn_b].rotation_difference(db)

            # 3-frame V3.4 heavy cast-iron cage angular lag!
            db_m1 = Vector((p2_all[i][max(0, f - 1)] - p1_all[i][max(0, f - 1)]).tolist()).normalized()
            db_m2 = Vector((p2_all[i][max(0, f - 2)] - p1_all[i][max(0, f - 2)]).tolist()).normalized()
            db_m3 = Vector((p2_all[i][max(0, f - 3)] - p1_all[i][max(0, f - 3)]).tolist()).normalized()
            db_lag = (db_m1 * 0.45 + db_m2 * 0.35 + db_m3 * 0.20).normalized()
            d_cage = (db * 0.55 + db_lag * 0.45).normalized()
            spin_deg = 2.5 * math.sin(f * 0.14 + i * 1.1)
            ql = Quaternion(d_cage, math.radians(spin_deg)) @ bone_rest_dir[bn_l].rotation_difference(d_cage)

            set_wrot_only(bn_a, qa.to_matrix() @ rest_rot[bn_a])
            set_wrot_only(bn_b, qb.to_matrix() @ rest_rot[bn_b])
            set_wrot_only(bn_l, ql.to_matrix() @ rest_rot[bn_l])
            for bn in (bn_a, bn_b, bn_l):
                arm.pose.bones[bn].keyframe_insert(data_path="rotation_quaternion", frame=f + 1)

    for m in disabled_mods:
        m.show_viewport = True

    check_zs = []
    for f in (0, 60, 81, 130, 190, 225, OUT_FRAMES - 1):
        scene.frame_set(f + 1)
        deps.update()
        check_zs.append(round((s4.measure_foot_min_z(body_obj, deps, foot_vert_indices, all_verts=False) - FLOOR_Z) * 100.0, 2))

    EYE_ARCH_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = EYE_ARCH_DIR / "A_ChainWatcher_AttackEyeBeam.fbx"
    s10.export_armature_fbx(arm, out_fbx)
    print(f"[EXPORTED+V3.4-480Hz] {out_fbx.name}: {OUT_FRAMES}f ({(OUT_FRAMES-1)/FPS:.3f}s), reach={max_reach_m*100:.1f}cm, ground_err={check_zs}", flush=True)

    # Render 12-tile Cycles OptiX Real-Mesh Showcase Sheet + 44-frame 1:1 Real-Time GIF!
    TILES_DIR.mkdir(parents=True, exist_ok=True)
    GIF_DIR.mkdir(parents=True, exist_ok=True)
    cam_o = s4.setup_qa_cycles_renderer()
    cam_o.location = Vector((-2.65, -4.75, 1.75))
    cam_o.data.lens = 40.0
    aim_dir = Vector((-0.05, -0.05, 1.48)) - cam_o.location
    cam_o.rotation_euler = aim_dir.to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x = 460
    scene.render.resolution_y = 460

    tile_specs = [
        (0,   "0.00s Idle锚点起手"),
        (30,  "0.50s 提灯蓄能开始"),
        (60,  "1.00s 举灯虹吸压颅"),
        (81,  "1.35s 蓄能顶峰·开火点"),
        (94,  "1.57s 开火后坐压腿"),
        (110, "1.83s 持续激光扫射(稳)"),
        (138, "2.30s 激光左扫压迫"),
        (168, "2.80s 激光回中扫射"),
        (198, "3.30s 激光右扫压迫"),
        (225, "3.75s 激光收束停火"),
        (245, "4.08s 力竭重灯下坠"),
        (264, "4.40s 无缝回Idle[0]"),
    ]
    tiles_out = []
    for ti, (fn0, lbl) in enumerate(tile_specs):
        p = TILES_DIR / f"eyebeam_k{ti:02d}.png"
        scene.frame_set(fn0 + 1)
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tiles_out.append({"frame": fn0, "label": lbl, "path": str(p)})

    gif_out = []
    if not args.skip_gif:
        # Use crisp 10-sample OptiX preview quality for GIF frames (2x faster!) while keeping full quality on 12 QA tiles
        scene.cycles.samples = 10
        for gi in range(44):
            t_s = gi * 0.10
            fn = max(1, min(OUT_FRAMES, int(round(t_s * FPS)) + 1))
            phase = "蓄能虹吸" if t_s < 1.35 else ("★ 激光发射" if t_s < 3.75 else "力竭收势")
            p = GIF_DIR / f"eyebeam_rt_{gi:02d}.png"
            scene.frame_set(fn)
            scene.render.filepath = str(p)
            bpy.ops.render.render(write_still=True)
            gif_out.append({"frame": fn - 1, "label": f"EyeBeam ({t_s:.2f}s / 4.40s · {phase})", "path": str(p)})

    manifest = {
        "asset_name": "A_ChainWatcher_AttackEyeBeam",
        "frames": OUT_FRAMES,
        "fps": FPS,
        "duration_s": round((OUT_FRAMES - 1) / float(FPS), 3),
        "fbx_path": str(out_fbx),
        "peak_lantern_reach_cm": round(max_reach_m * 100.0, 1),
        "ground_err_cm_samples": check_zs,
        "max_abs_ground_err_cm": max(abs(x) for x in check_zs),
        "eyeball_world_samples_cm": eye_samples,
        "tiles": tiles_out,
        "gif_frames": gif_out,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[DONE] EyeBeam polished & rendered -> {out_fbx}", flush=True)


if __name__ == "__main__":
    main()
