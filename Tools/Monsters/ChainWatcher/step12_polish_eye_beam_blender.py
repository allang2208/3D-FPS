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


def main():
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--stitch", action="store_true")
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

    # Plant BOTH stance feet dead-flush onto floor via 2-Bone Analytical Leg IK (fixes right foot +5.8cm hover!)
    for m in disabled_mods:
        m.show_viewport = True
    s10.plant_both_stance_feet_ik(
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

    # Ground evaluated mesh cleanly BEFORE solving 6-chain floor collision!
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

    MASTERS_DIR.mkdir(parents=True, exist_ok=True)
    EYE_ARCH_DIR.mkdir(parents=True, exist_ok=True)
    out_fbx = MASTERS_DIR / "A_ChainWatcher_AttackEyeBeam.fbx"
    s10.export_armature_fbx(arm, out_fbx)
    shutil.copy2(str(out_fbx), str(EYE_ARCH_DIR / out_fbx.name))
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
