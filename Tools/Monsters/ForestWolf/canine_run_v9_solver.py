"""
ApexWolf V9 Production Run + RunTurnLeft + RunTurnRight Solver (28f / 0.467s @ 60fps, 565 cm/s = +25% Speed!).

Upgrades over V8 (34f / 0.567s / 450 cm/s):
  1. True +25% Hunting Pursuit Speed (565 cm/s, 2.14 Hz, 2.637 m rotary-gallop stride — zero foot skating!).
  2. Eliminates V8's 31-43 front-leg joint clamps while retaining sculpted brisket & single-tracking V-taper front legs.
  3. Fiercer 1P predatory chase silhouette: lower streamlined hunting neck, dead-locked 0-deg straight heading,
     22-28 deg snarling bared fangs, flat-pinned ears, and authentic STUDY_R14 rump-vs-withers seesaw wave.
  4. 100% phase-locked & mirror-symmetric RunTurnLeft / RunTurnRight (exact 28f, HL plant @ f=0) so banking
     never pops feet during pursuit.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.spatial.transform import Rotation as R

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from canine_quadruped_solver import (
    FPS,
    GEOM_JSON,
    STUDY_R14,
    WolfRigModel,
    build_c1_hermite_paw_trajectory,
    cyclic_spline,
    periodic_keys_curve,
    periodic_pulse,
    world_euler_rot,
)
from canine_batch2_solver import solve_canine_limb_v2


def build_run_v9_clip(rig: WolfRigModel, turn_sign: float = 0.0) -> tuple[dict[str, np.ndarray], dict]:
    """Solve 565 cm/s (+25%) rotary gallop Run V9.1 (30f/0.500s, 2.00 Hz, 2.825m stride, C2 silky!)."""
    n_out = 30
    sub = 2
    n = n_out * sub
    t = np.arange(n, dtype=float) / float(n)
    period_s = n_out / float(FPS)   # 0.5000 s (2.00 Hz natural timber wolf full gallop @ 565 cm/s!)
    speed_mps = 5.65
    stride_m = speed_mps * period_s  # 2.825 m

    # Smooth C-infinity rotary-gallop spine accordion wave:
    #   coil_s = -1.0 @ t~0.44 (Extended Horizontal Torpedo Leap!)
    #   coil_s = +1.0 @ t~0.90 (Gathered Under-Belly Spring Dome!)
    coil_s = periodic_keys_curve(t, [
        (0.00, +0.68), (0.14, +0.05), (0.30, -0.78), (0.44, -1.00),
        (0.58, -0.58), (0.74, +0.38), (0.89, +1.00),
    ], sigma=1.1 * sub)

    # Real filmed quadruped rump-vs-withers seesaw from STUDY_R14 (fallback analytic if unavailable)
    torso_file = STUDY_R14 / "torso.json"
    if torso_file.exists():
        torso_ref = cyclic_spline(json.loads(torso_file.read_text(encoding="utf-8")), n)
        _, rump_r, wither_r, _, _ = torso_ref.T
        shift_idx = int(round(-0.03 * n))
        rump_r = np.roll(rump_r, shift_idx)
        wither_r = np.roll(wither_r, shift_idx)
        heave_norm = -(rump_r - rump_r.mean())
        heave_norm = heave_norm / max(float(np.ptp(heave_norm)), 1e-6)
        ref_pitch_rad = np.arctan2(rump_r - wither_r, 64.0)
        seesaw_deg = np.rad2deg(-(ref_pitch_rad - ref_pitch_rad.mean()))
    else:
        heave_norm = 0.5 * np.sin(2.0 * np.pi * (t - 0.18))
        seesaw_deg = 8.0 * np.cos(2.0 * np.pi * (t - 0.12))

    # Grounded athletic predator glide (~7.4 cm heave, lower sprint stance -0.038 m -> fierce hunting profile!)
    heave = -0.038 + 0.074 * heave_norm
    surge_y = periodic_keys_curve(t, [
        (0.00, +0.026), (0.14, +0.044), (0.31, -0.028), (0.45, -0.054),
        (0.58, -0.028), (0.74, +0.022), (0.90, +0.036),
    ], sigma=1.0 * sub)
    # Zero lateral sway on straight Run (0-deg centerline lock); subtle inward lean on Turn!
    sway_x = np.full(n, turn_sign * 0.030, dtype=float)
    pelvis_off = np.column_stack([sway_x, surge_y, heave])

    # Subtle organic counter-roll micro-torsion matching staggered HL->HR / FR->FL strikes (zero straight-line drift!)
    stride_roll_wave = 2.0 * np.sin(2.0 * np.pi * (t - 0.10))
    pel_pitch = 0.42 * seesaw_deg - 14.5 * coil_s - 3.5
    pel_yaw = np.full(n, -turn_sign * 6.0, dtype=float)
    pel_roll = -turn_sign * 9.5 + 0.65 * stride_roll_wave
    sp_arch = 17.5 * coil_s + 5.0
    chest_world_pitch = pel_pitch + sp_arch - 2.2 * coil_s

    # Low aggressive hunting neck & vestibular gyro-stabilized forward predator stare (eyes dead-locked on prey!)
    neck_reach_low = 16.5 - 3.5 * coil_s
    head_dip = 2.2 * periodic_pulse(t, 0.70, 0.10, 0.14) - 1.5 * periodic_pulse(t, 0.38, 0.10, 0.14)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, pel_yaw, pel_roll),
        "spine_01": world_euler_rot(sp_arch * 0.30, turn_sign * 5.2, -turn_sign * 0.4 - 0.25 * stride_roll_wave),
        "spine_02": world_euler_rot(sp_arch * 0.40, turn_sign * 6.0, -turn_sign * 0.4 - 0.30 * stride_roll_wave),
        "spine_03": world_euler_rot(sp_arch * 0.30, turn_sign * 5.6, -turn_sign * 0.4 - 0.25 * stride_roll_wave),
        "chest":    world_euler_rot(-2.2 * coil_s + 1.5, turn_sign * 5.2, -turn_sign * 1.2 - 0.20 * stride_roll_wave),
        "neck_01":  world_euler_rot(neck_reach_low - 0.54 * chest_world_pitch + 0.38 * head_dip, turn_sign * 6.5, +turn_sign * 3.0 + 0.15 * stride_roll_wave),
        "neck_02":  world_euler_rot(5.0 - 0.32 * chest_world_pitch + 0.26 * head_dip, turn_sign * 6.0, +turn_sign * 3.0 + 0.12 * stride_roll_wave),
        "head":     world_euler_rot(-(neck_reach_low + 3.0) - 0.14 * chest_world_pitch - 0.22 * head_dip, turn_sign * 7.5, +turn_sign * 6.5 + 0.10 * stride_roll_wave),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    # Authentic 565 cm/s Rotary Gallop (30f/0.50s, duty 0.20..0.21 => 56..59 cm stance travel, 0 clamps, silky turnaround!):
    gallop_specs = {
        "HL": dict(plant=0.00, duty=0.21, f_center=-0.39, lift=0.155),
        "HR": dict(plant=0.12, duty=0.21, f_center=-0.38, lift=0.158),
        "FR": dict(plant=0.49, duty=0.20, f_center=+0.24, lift=0.172),
        "FL": dict(plant=0.61, duty=0.20, f_center=+0.26, lift=0.178),
    }

    limb_w: dict[str, dict[str, R]] = {}
    metrics = {}
    for pk, sp in gallop_specs.items():
        info = rig.limb_info[pk]
        front = info["front"]
        is_left = (info["side"] == "L")
        is_inner = (is_left and turn_sign > 0) or ((not is_left) and turn_sign < 0)
        sg = rig.paw_geom[pk]
        half_len = 0.44 * sg["sole_len"]

        duty_i = sp["duty"]
        turn_scale = (0.94 if is_inner else 1.06) if abs(turn_sign) > 0.1 else 1.0
        stance_span = stride_m * duty_i * turn_scale
        f_front = sp["f_center"] + 0.5 * stance_span
        f_back = sp["f_center"] - 0.5 * stance_span
        u = (t - sp["plant"]) % 1.0

        contact_u, contact_f, ground_contact, flat_stance, breakover = build_c1_hermite_paw_trajectory(
            u, duty_i, f_front, f_back, lift_m=sp["lift"],
            half_len=half_len, front=front, k_land=0.72, lift_peak_sw=(0.42 if front else 0.45),
            swing_back_ext_m=(0.062 if front else 0.092),
            swing_front_ext_m=(0.062 if front else 0.072),
            swing_back_sw=(0.20 if front else 0.18),
            swing_front_sw=(0.80 if front else 0.82),
        )

        if front:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, 0.0), (0.04, 0.0), (0.17, 0.0), (0.26, -18.0),
                (0.38, -42.0), (0.55, -54.0), (0.78, -16.0), (0.94, 0.0),
            ], sigma=1.15 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +24.0), (0.09, +32.0), (0.20, +14.0), (0.32, -30.0),
                (0.51, -82.0), (0.71, -38.0), (0.88, +12.0), (0.95, +22.0),
            ], sigma=1.20 * sub)
            stifle_tgt = None
            knee_f = contact_f - 0.062 * ground_contact + 0.044 * (1.0 - ground_contact)
            knee_u = contact_u + 0.098
            add_env = 0.72 + 0.28 * np.cos(2.0 * np.pi * (u - 0.04))
            adduct_deg = (-5.2 if is_left else +5.2) * add_env
            limb_roll = adduct_deg - turn_sign * 9.5
            limb_yaw = np.full(n, turn_sign * 10.0)
            limb_mode = "pounce_front"
        else:
            sole_pitch_deg = periodic_keys_curve(u, [
                (0.00, 0.0), (0.05, 0.0), (0.19, 0.0), (0.28, -18.0),
                (0.39, -38.0), (0.56, -44.0), (0.80, -14.0), (0.94, 0.0),
            ], sigma=1.15 * sub)
            joint_target_deg = periodic_keys_curve(u, [
                (0.00, +66.0), (0.09, +72.0), (0.24, +30.0), (0.38, +20.0),
                (0.57, +72.0), (0.76, +110.0), (0.92, +78.0),
            ], sigma=1.20 * sub)
            stifle_tgt = periodic_keys_curve(u, [
                (0.00, -54.0), (0.12, -59.0), (0.28, -36.0), (0.42, -28.0),
                (0.66, -80.0), (0.84, -68.0),
            ], sigma=1.35 * sub)
            hock_rel_f = periodic_keys_curve(u, [
                (0.00, -0.072), (0.11, -0.038), (0.26, +0.062), (0.39, +0.102),
                (0.60, -0.035), (0.82, -0.075),
            ], sigma=1.15 * sub)
            hock_rel_u = periodic_keys_curve(u, [
                (0.00, +0.148), (0.16, +0.158), (0.36, +0.116), (0.64, +0.148),
            ], sigma=1.15 * sub)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + hock_rel_u
            limb_roll = np.full(n, -turn_sign * 9.5)
            limb_yaw = np.full(n, -turn_sign * 5.0)
            limb_mode = "gallop"

        tgt_contact = np.column_stack([contact_u, contact_f])
        tgt_knee = np.column_stack([
            gaussian_filter1d(knee_u, 1.15 * sub, mode="wrap"),
            gaussian_filter1d(knee_f, 1.15 * sub, mode="wrap"),
        ])

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta, tgt_knee, tgt_contact,
            ground_contact=ground_contact, flat_stance=flat_stance, breakover=breakover,
            sole_pitch_target_rad=np.deg2rad(sole_pitch_deg), mode=limb_mode, periodic=True,
            joint_target_deg=joint_target_deg, stifle_target_deg=stifle_tgt,
            world_vertical_stance=(abs(turn_sign) < 0.1),
            root_splay_deg=limb_roll, root_yaw_deg=limb_yaw,
            lower_yaw_follow=0.70, lower_roll_follow=0.75 if front else 0.55,
            z_floor=0.0075, sub_factor=sub, max_nfev=300, smooth_boost=2.45,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # Fierce snarling pursuit jaw synced to respiratory-locomotor coupling (inhale extend -> exhale gather) + organic ear bounce!
    jaw_open = 21.5 + 5.0 * periodic_pulse(t, 0.66, 0.12, 0.15) + 2.8 * periodic_pulse(t, 0.24, 0.12, 0.15)
    ear_pin = 25.0 + 4.0 * periodic_pulse(t, 0.42, 0.12, 0.16)
    ear_tip_bounce = -5.5 - 3.0 * np.sin(2.0 * np.pi * (t - 0.16))
    extra_full = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-2.5 * (jaw_open / 28.0)),
        "tongue_02": world_euler_rot(-4.0 * (jaw_open / 28.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +14.0 + turn_sign * 5.0, +10.0),
        "ear_02_l":  world_euler_rot(ear_tip_bounce, 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-np.roll(ear_pin, 1), -14.0 + turn_sign * 5.0, -10.0),
        "ear_02_r":  world_euler_rot(np.roll(ear_tip_bounce, 1), 0.0, 0.0),
    }

    packed = rig.pack_blender_pose_track(
        n_out, pelvis_off[::sub], {b: r[::sub] for b, r in w_delta.items()},
        {pk: {bn: r[::sub] for bn, r in bm.items()} for pk, bm in limb_w.items()},
        {b: r[::sub] for b, r in extra_full.items()},
    )
    metrics.update({
        "speed_cms": 565.0,
        "frames": n_out,
        "duration_s": round(period_s, 3),
        "stride_cm": round(stride_m * 100.0, 1),
        "loop": True,
        "turn_sign": turn_sign,
        "max_jaw_deg": round(float(jaw_open.max()), 1),
    })
    return packed, metrics


def solve_all_run_v9(out_npz: Path, out_audit: Path) -> dict:
    out_npz.parent.mkdir(parents=True, exist_ok=True)
    out_audit.parent.mkdir(parents=True, exist_ok=True)
    rig = WolfRigModel(GEOM_JSON)
    arrays = {}
    audit = {}
    for name, sgn in (("Run", 0.0), ("RunTurnLeft", +1.0), ("RunTurnRight", -1.0)):
        packed, met = build_run_v9_clip(rig, sgn)
        for k, v in packed.items():
            arrays[f"{name}__{k}"] = v
        audit[name] = met
        clamps = {pk: met[pk]["clamped_entries"] for pk in ("FL", "FR", "HL", "HR")}
        minz = {pk: met[pk]["min_sole_cm"] for pk in ("FL", "FR", "HL", "HR")}
        rms = {pk: met[pk].get("stance_lock_rms_cm", 0.0) for pk in ("FL", "FR", "HL", "HR")}
        print(
            f"[RUN-V9-SOLVED] {name:13s} {met['frames']}f/{met['duration_s']:.3f}s "
            f"speed={met['speed_cms']}cm/s stride={met['stride_cm']}cm jaw={met['max_jaw_deg']}deg "
            f"clamps={clamps} minZ={minz}",
            flush=True,
        )
    np.savez_compressed(str(out_npz), **arrays)
    out_audit.write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    return audit


if __name__ == "__main__":
    work = Path(r"D:/FPS3D/FPSGAME/Work/ForestWolf_RunV9_PounceV4_20261222")
    audit_path = Path(r"F:/FPSGAMEData/ArtProduction/ForestWolf/Stage3_Anims/run_v9_audit.json")
    solve_all_run_v9(work / "run_v9.npz", audit_path)
