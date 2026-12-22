"""
Elden-Ring-Inspired Fluid Wolf Combat Kit (Production Solvers for ForestWolf / SKEL_CanineMaster).
Legacy melee solvers in canine_batch2_solver.py are preserved untouched; this module authors 3 organic,
non-stiff FromSoftware-rhythm attacks featuring:
  - Cascading spine/chest/neck/head phase lag (eliminates "all-at-once robotic twinning")
  - "Living hold" creeping tension + pre-burst 2-frame counter-dip (true elastic whip launch)
  - Broken symmetry on rear-up & landing (staggered paw impacts + double-cushion weight settle)
  - Strict zero/near-zero joint clamping and exact neutral start/end velocity continuity

Attacks:
  1) ER_DoubleSnapBite (78f / 1.30s): Low predator bow-coil living hold -> 4.0x serpentine R->L carving bite
     -> cat-like recoil pivot -> full-commitment L->R finisher chomp -> wide 4-paw skid-brake & reset!
     Two live hit windows: [0.42, 0.56] & [0.72, 0.88]
  2) ER_RearSlamStrike (72f / 1.20s): Asymmetric direwolf towering rear-up (FR 58cm high-lead / FL 34cm guard,
     ZERO begging-dog symmetry!) + living apex creep + counter-dip -> 9-frame meteor crash (FR cleaves first,
     FL double-slams 3f later + jaw clamp) -> heavy double-bounce cushion & reset!
     Hit window: [0.46, 0.66]
  3) ER_DashCarveBite  (58f / 0.967s): Aerodynamic low gather -> all-4-paw airborne torpedo streak with
     serpentine carving jaw snap (-24 -> +28 deg) -> staggered FL->FR skid-brake dive & elastic recover!
     Hit window: [0.22, 0.44]
"""
from __future__ import annotations

import numpy as np
from canine_quadruped_solver import FPS, WolfRigModel, smoothstep, world_euler_rot
from canine_batch2_solver import aperiodic_keys_curve, aperiodic_pulse, solve_canine_limb_v2


def _shift_u(u: np.ndarray, dt_s: float, dur_s: float) -> np.ndarray:
    """Shift normalized timeline u backwards by dt_s seconds (clamped [0, 1]) for cascading wave follow-through."""
    return np.clip(u - (dt_s / max(dur_s, 1e-4)), 0.0, 1.0)


# ---------------------------------------------------------------------------
# 1. ER_DoubleSnapBite (78f / 1.30s — Cascading Serpentine Double Carving Bite!)
# ---------------------------------------------------------------------------
def build_er_double_snap_bite(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """Fluid Elden Ring two-beat predator bite:
    - Living creeping low predator-bow coil (0.00..0.38s) + sharp 2f counter-dip @ 0.37s
    - 4.0x serpentine R->L carving strike (0.39..0.52s) with cascading pelvis->spine->chest->neck->head whip
    - Elastic FL-pivot cat-arch recoil (0.52..0.68s) loading opposite side
    - Full-commitment L->R finisher lunge-chomp (0.69..0.85s) + wide forward-braced 4-paw skid-brake!
    """
    n = 78
    dur = n / float(FPS)  # 1.30s
    u = np.linspace(0.0, 1.0, n)

    # Pelvis drives FIRST (lead curve); pre-burst counter-dip at u=0.285 & u=0.535 creates explosive elasticity!
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045,  0.000), (0.160, -0.036), (0.285, -0.062),
            (0.395, +0.056), (0.525, +0.068), (0.650, -0.060), (0.765, -0.022),
            (0.890, -0.004), (0.955,  0.000), (1.000,  0.000),
        ], sigma=0.52),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045, +0.005), (0.165, +0.075), (0.290, +0.110),
            (0.395, -0.215), (0.520, -0.115), (0.645, -0.285), (0.750, -0.220),
            (0.875, -0.025), (0.955,  0.000), (1.000,  0.000),
        ], sigma=0.50),
        aperiodic_keys_curve(u, [
            (0.000, -0.015), (0.045, -0.018), (0.175, -0.072), (0.295, -0.102),
            (0.385, +0.052), (0.460, -0.052), (0.540, -0.082), (0.625, +0.058),
            (0.715, -0.095), (0.790, -0.052), (0.855, -0.062), (0.945, -0.015), (1.000, -0.015),
        ], sigma=0.50),
    ])

    # Cascading time-shifted bases (pelvis=0ms, sp1=+22ms, sp2=+42ms, sp3=+58ms, chest=+72ms, neck=+95ms, head=+115ms!)
    u_s1 = _shift_u(u, 0.022, dur)
    u_s2 = _shift_u(u, 0.042, dur)
    u_s3 = _shift_u(u, 0.058, dur)
    u_ch = _shift_u(u, 0.072, dur)
    u_nk = _shift_u(u, 0.095, dur)
    u_hd = _shift_u(u, 0.115, dur)

    def _pitch_wave(uu):
        # Predator bow (rump up / chest low: +8 deg -> counter-dip -13 deg -> dive +13 -> recoil -12 -> finisher +14 -> brake)
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.165,  -8.5), (0.295, -14.0), (0.395, +12.5),
            (0.525, -11.5), (0.640, +14.0), (0.745,  +6.5), (0.855,  +2.0), (0.955, 0.0), (1.000, 0.0),
        ], sigma=0.52)

    def _arch_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.170, +14.0), (0.295, +21.0), (0.395, -20.0),
            (0.530, +17.5), (0.645, -21.0), (0.750, +12.0), (0.880,  +2.5), (0.960, 0.0), (1.000, 0.0),
        ], sigma=0.52)

    def _yaw_wave(uu):
        # Living creeping coil (-28 -> -40 deg right) -> 4x whip (+34 left + overshoot +37!) ->
        # re-cock (+35) -> finisher smash (-38 right + tiny recoil ripple +6!) -> neutral!
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.045,  -3.0), (0.170, -28.0), (0.295, -40.0),
            (0.405, +35.0), (0.455, +37.0), (0.535, +34.0), (0.645, -38.0),
            (0.735, -26.0), (0.835,  +5.0), (0.935,   0.0), (1.000,   0.0),
        ], sigma=0.45)

    def _roll_wave(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.170, -14.0), (0.295, -22.0), (0.405, +24.0),
            (0.535, +20.0), (0.645, -26.0), (0.765, -10.0), (0.920,   0.0), (1.000,   0.0),
        ], sigma=0.48)

    pel_pitch = _pitch_wave(u)
    neck_reach = aperiodic_keys_curve(u_nk, [
        (0.000,  +5.0), (0.175,  -4.0), (0.295,  -7.0), (0.395, +28.0),
        (0.525,  +2.0), (0.640, +30.0), (0.760, +15.0), (0.930,  +5.0), (1.000,  +5.0),
    ], sigma=0.48)

    # Subtle living snarl head micro-tremor during telegraph hold (u=0.16..0.30)!
    snarl_tremor = 1.6 * np.sin(2.0 * np.pi * 11.0 * u * dur) * aperiodic_pulse(u, 0.24, 0.08, 0.06)

    # Normalized 8-bone weights sum to EXACTLY 1.00 at head, with cascading phase lag!
    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.05 * _yaw_wave(u),    0.05 * _roll_wave(u)),
        "spine_01": world_euler_rot(_arch_wave(u_s1) * 0.28, 0.06 * _yaw_wave(u_s1), 0.06 * _roll_wave(u_s1)),
        "spine_02": world_euler_rot(_arch_wave(u_s2) * 0.38, 0.08 * _yaw_wave(u_s2), 0.08 * _roll_wave(u_s2)),
        "spine_03": world_euler_rot(_arch_wave(u_s3) * 0.34, 0.09 * _yaw_wave(u_s3), 0.09 * _roll_wave(u_s3)),
        "chest":    world_euler_rot(-0.22 * _pitch_wave(u_ch) + 2.0, 0.10 * _yaw_wave(u_ch), 0.10 * _roll_wave(u_ch)),
        "neck_01":  world_euler_rot(neck_reach * 0.62 - 0.24 * _pitch_wave(u_nk), 0.20 * _yaw_wave(u_nk), 0.20 * _roll_wave(u_nk)),
        "neck_02":  world_euler_rot(neck_reach * 0.38 - 0.14 * _pitch_wave(u_nk), 0.21 * _yaw_wave(u_nk), 0.20 * _roll_wave(u_nk)),
        "head":     world_euler_rot(-neck_reach * 0.80 + snarl_tremor, 0.21 * _yaw_wave(u_hd), 0.22 * _roll_wave(u_hd) + snarl_tremor * 0.8),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")

        if front:
            # Asymmetric dynamic predatory paw footwork (NEVER twin-synchronized!):
            # Hit 1 (R->L): FL reaches boldly forward first to pivot (+30cm), FR sweeps higher/later!
            # Hit 2 (L->R): FR explodes forward (+36cm) into wide skid-brake slam, FL catches 3f later!
            st1 = 0.000 if is_left else 0.036
            st2 = 0.036 if is_left else 0.000
            st_r = 0.000 if is_left else 0.042
            air1  = smoothstep(0.305 + st1, 0.345 + st1, u) * (1.0 - smoothstep(0.415 + st1, 0.460 + st1, u))
            air2  = smoothstep(0.550 + st2, 0.590 + st2, u) * (1.0 - smoothstep(0.665 + st2, 0.710 + st2, u))
            air_r = smoothstep(0.790 + st_r, 0.830 + st_r, u) * (1.0 - smoothstep(0.905 + st_r, 0.945 + st_r, u))
            air_f = np.clip(np.maximum(np.maximum(air1, air2), air_r), 0.0, 1.0)

            contact_u = (
                0.0038
                + (0.165 if is_left else 0.210) * aperiodic_pulse(u, 0.382 + st1, 0.036, 0.038)
                + (0.215 if not is_left else 0.165) * aperiodic_pulse(u, 0.628 + st2, 0.036, 0.038)
                + 0.075 * aperiodic_pulse(u, 0.868 + st_r, 0.038, 0.040)
            )
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.180, -0.045), (0.295, -0.068),
                (0.445 + st1 * 0.5, +0.295 if is_left else +0.215),
                (0.540, +0.185 if is_left else +0.135),
                (0.695 + st2 * 0.5, +0.355 if not is_left else +0.285),
                (0.785, +0.300 if not is_left else +0.240),
                (0.940,  0.000), (1.000,  0.000),
            ], sigma=0.52)
            gc = np.clip(1.0 - air_f, 0.0, 1.0)
            sole_p = -34.0 * np.maximum(air1, air2) - 22.0 * air_r
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +26.0), (0.250, +38.0), (0.382 + st1, -52.0), (0.475 + st1, +40.0),
                (0.628 + st2, -54.0), (0.725 + st2, +44.0), (0.868 + st_r, -30.0),
                (0.955, +26.0), (1.000, +26.0),
            ], sigma=0.55)
            st_tgt = None
            knee_f = contact_f - 0.058 * gc + 0.048 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.028 * (1.0 - gc)
            # Dynamic athletic outward brake splay on both catches!
            splay = (
                (+8.5 if is_left else -8.5) * aperiodic_pulse(u, 0.725, 0.06, 0.10)
                + (+6.0 if is_left else -4.0) * aperiodic_pulse(u, 0.46, 0.05, 0.07)
                + (-2.5 if is_left else +2.5) * gc
            )
            limb_mode = "pounce_front"
        else:
            # Hind legs drive BOTH explosive leaps with staggered athletic follow-up steps (zero clamps!)
            st = 0.000 if is_left else 0.045
            air_step = smoothstep(0.435 + st, 0.475 + st, u) * (1.0 - smoothstep(0.545 + st, 0.585 + st, u))
            air_ret  = smoothstep(0.765 + st * 0.85, 0.805 + st * 0.85, u) * (1.0 - smoothstep(0.895 + st * 0.85, 0.935 + st * 0.85, u))
            air_h = np.clip(np.maximum(air_step, air_ret), 0.0, 1.0)
            contact_u = (
                0.0038
                + 0.092 * aperiodic_pulse(u, 0.510 + st, 0.038, 0.038)
                + 0.068 * aperiodic_pulse(u, 0.850 + st * 0.85, 0.040, 0.042)
            )
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.425 + st, 0.000), (0.580 + st, +0.215),
                (0.760 + st * 0.85, +0.205), (0.935 + st * 0.85, 0.000), (1.000, 0.000),
            ], sigma=0.55)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -26.0 * air_h
            coil1 = aperiodic_pulse(u, 0.28, 0.11, 0.055)
            drive1 = aperiodic_pulse(u, 0.385, 0.042, 0.055)
            drive2 = aperiodic_pulse(u, 0.625, 0.042, 0.065)
            j_tgt = 68.0 + 16.0 * coil1 - 34.0 * np.maximum(drive1, drive2) + 18.0 * air_h
            st_tgt = -54.0 - 10.0 * coil1 + 26.0 * np.maximum(drive1, drive2) - 12.0 * air_h
            knee_f = contact_f - 0.060 * gc - 0.012 * coil1 + 0.095 * np.maximum(drive1, drive2)
            knee_u = contact_u + 0.154 - 0.020 * np.maximum(drive1, drive2)
            splay = np.zeros(n)
            limb_mode = "action"

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_p), mode=limb_mode, periodic=False,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            root_splay_deg=splay, lower_roll_follow=0.60, max_nfev=280,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    # Two crisp predatory 52-deg jaw clamps (2-step snarl open during living hold -> 3-frame snap shut!)
    jaw_open = aperiodic_keys_curve(u, [
        (0.000,  4.0), (0.120, 22.0), (0.260, 44.0), (0.365, 52.0), (0.415,  2.0),
        (0.490, 16.0), (0.565, 50.0), (0.615, 52.0), (0.665,  2.0), (0.785, 16.0),
        (0.925,  5.0), (1.000,  4.0),
    ], sigma=0.35)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000,  6.0), (0.160, 32.0), (0.750, 32.0), (0.930,  8.0), (1.000,  6.0),
    ], sigma=0.60)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 52.0)),
        "tongue_02": world_euler_rot(-8.5 * (jaw_open / 52.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["frames"] = n
    metrics["duration_s"] = round(dur, 3)
    metrics["loop"] = False
    metrics["contact_windows_s"] = [[0.42, 0.56], [0.72, 0.88]]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# 2. ER_RearSlamStrike (72f / 1.20s — Asymmetric Direwolf Towering Rear-Up & Double-Slam!)
# ---------------------------------------------------------------------------
def build_er_rear_slam_strike(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """Fluid Elden Ring towering rear-up crush (ZERO begging-dog symmetry, ZERO FL clamps!):
    - Asymmetric weight shift onto left haunch + open -22 deg chest twist while rearing to -30 deg
    - FR lifts HIGH & WIDE-OUTSIDE (58 cm) as the lead weapon; FL stays staggered LOWER (34 cm) guarding chest!
    - Living creeping apex (0.24..0.37s) + crisp 2f haunch counter-dip @ 0.37s -> 9-frame meteor dive!
    - Staggered FR-first cleave slam (0.50s) -> FL double-slam 3f later (0.55s) + double-bounce cushion!
    """
    n = 72
    dur = n / float(FPS)  # 1.20s
    u = np.linspace(0.0, 1.0, n)

    u_s1 = _shift_u(u, 0.020, dur)
    u_s2 = _shift_u(u, 0.038, dur)
    u_s3 = _shift_u(u, 0.055, dur)
    u_ch = _shift_u(u, 0.068, dur)
    u_nk = _shift_u(u, 0.088, dur)
    u_hd = _shift_u(u, 0.105, dur)

    # 1. Pelvis: weight shifts onto left haunch (+4.8cm X), pulls back (+11cm Y), creeps higher then counter-dips (-8cm)
    #    before rocketing forward (-23cm Y) and absorbing a heavy double-bounce ground impact!
    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045,  0.000), (0.220, +0.042), (0.365, +0.052),
            (0.495, -0.030), (0.640, -0.015), (0.860,  0.000), (1.000,  0.000),
        ], sigma=0.52),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.045, +0.005), (0.215, +0.095), (0.365, +0.118),
            (0.495, -0.225), (0.620, -0.215), (0.780, -0.060), (0.935,  0.000), (1.000,  0.000),
        ], sigma=0.52),
        aperiodic_keys_curve(u, [
            # Creeping tension (-5.5 -> -7.5cm pre-launch counter-dip!) -> airborne surge (+6.2cm) ->
            # double-bounce earth slam cushion (-11.2 -> -6.8 -> -8.2cm) -> smooth neutral!
            (0.000, -0.015), (0.045, -0.018), (0.210, -0.055), (0.320, -0.050),
            (0.375, -0.078), (0.445, +0.062), (0.535, -0.112), (0.610, -0.068),
            (0.680, -0.082), (0.835, -0.025), (0.950, -0.015), (1.000, -0.015),
        ], sigma=0.52),
    ])

    def _rear_pitch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.045,  -2.0), (0.215, -24.5), (0.365, -30.5),
            (0.440,  -6.0), (0.515, +13.5), (0.625,  +8.5), (0.820,  +1.5), (0.955, 0.0), (1.000, 0.0),
        ], sigma=0.52)

    def _rear_arch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.220,  -9.0), (0.365, -13.0), (0.450, -15.0),
            (0.540, +14.5), (0.665,  +8.5), (0.855,  +1.5), (0.960,   0.0), (1.000, 0.0),
        ], sigma=0.52)

    def _rear_yaw(uu):
        # Strong predatory asymmetry (-22 deg open coil -> +22 deg diagonal smash through!)
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.225, -17.0), (0.365, -22.0), (0.505, +22.0),
            (0.655, +12.0), (0.880,   0.0), (1.000,   0.0),
        ], sigma=0.50)

    def _rear_roll(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.225, -13.0), (0.365, -17.0), (0.505, +15.0),
            (0.675,  +6.0), (0.895,   0.0), (1.000,   0.0),
        ], sigma=0.50)

    pel_pitch = _rear_pitch(u)
    neck_p = aperiodic_keys_curve(u_nk, [
        (0.000,  +5.0), (0.225, +17.0), (0.365, +21.0), (0.500, +25.0),
        (0.655, +15.0), (0.880,  +6.0), (1.000,  +5.0),
    ], sigma=0.52)
    roar_tremor = 1.5 * np.sin(2.0 * np.pi * 12.0 * u * dur) * aperiodic_pulse(u, 0.31, 0.08, 0.06)

    # Approximate net world yaw/roll arriving at chest for sharp predatory head lock-on!
    chest_y = 0.12 * _rear_yaw(u) + 0.18 * _rear_yaw(u_s1) + 0.22 * _rear_yaw(u_s2) + 0.24 * _rear_yaw(u_s3) + 0.24 * _rear_yaw(u_ch)
    chest_r = 0.14 * _rear_roll(u) + 0.18 * _rear_roll(u_s1) + 0.22 * _rear_roll(u_s2) + 0.22 * _rear_roll(u_s3) + 0.24 * _rear_roll(u_ch)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.12 * _rear_yaw(u), 0.14 * _rear_roll(u)),
        "spine_01": world_euler_rot(_rear_arch(u_s1) * 0.28, 0.18 * _rear_yaw(u_s1), 0.18 * _rear_roll(u_s1)),
        "spine_02": world_euler_rot(_rear_arch(u_s2) * 0.38, 0.22 * _rear_yaw(u_s2), 0.22 * _rear_roll(u_s2)),
        "spine_03": world_euler_rot(_rear_arch(u_s3) * 0.34, 0.24 * _rear_yaw(u_s3), 0.22 * _rear_roll(u_s3)),
        "chest":    world_euler_rot(2.0 - 0.15 * _rear_pitch(u_ch), 0.24 * _rear_yaw(u_ch), 0.24 * _rear_roll(u_ch)),
        "neck_01":  world_euler_rot(neck_p * 0.60 - 0.44 * _rear_pitch(u_nk), -0.30 * chest_y, -0.26 * chest_r),
        "neck_02":  world_euler_rot(neck_p * 0.40 - 0.30 * _rear_pitch(u_nk), -0.32 * chest_y, -0.28 * chest_r),
        "head":     world_euler_rot(-neck_p * 0.85 - 0.18 * _rear_pitch(u_hd) + roar_tremor, -0.34 * chest_y, -0.34 * chest_r + roar_tremor * 0.6),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")

        if front:
            # BROKEN SYMMETRY (zero begging-dog twin paws, zero FL elbow clamps!):
            # FR lifts FIRST (u=0.055) & HIGH (+58 cm wide-cocked lead weapon!) -> cleaves forward (+58cm) & slams @ u=0.50!
            # FL lifts LATER (u=0.145) & LOWER (+34 cm tucked close guard) -> follows through & double-slams @ u=0.55!
            if not is_left:  # FR lead striking weapon
                air_slam = smoothstep(0.055, 0.130, u) * (1.0 - smoothstep(0.455, 0.510, u))
                air_ret  = smoothstep(0.700, 0.750, u) * (1.0 - smoothstep(0.855, 0.910, u))
                air_f = np.clip(np.maximum(air_slam, air_ret), 0.0, 1.0)
                contact_u = 0.0038 + aperiodic_keys_curve(u, [
                    (0.000, 0.000), (0.055, 0.000), (0.215, 0.500), (0.365, 0.585),
                    (0.440, 0.410), (0.505, 0.000), (0.700, 0.000), (0.805, 0.078),
                    (0.910, 0.000), (1.000, 0.000),
                ], sigma=0.50)
                contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                    (0.000, 0.000), (0.055, 0.000), (0.215, +0.100), (0.365, +0.180),
                    (0.440, +0.520), (0.505, +0.305), (0.700, +0.290), (0.905, 0.000), (1.000, 0.000),
                ], sigma=0.50)
                sole_p = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.060, 0.0), (0.220, -32.0), (0.365, -36.0),
                    (0.440, -24.0), (0.505, 0.0), (0.700, 0.0), (0.805, -24.0), (0.910, 0.0), (1.000, 0.0),
                ], sigma=0.52)
                j_tgt = aperiodic_keys_curve(u, [
                    (0.000, +26.0), (0.060, +26.0), (0.220, -46.0), (0.365, -50.0),
                    (0.440, +20.0), (0.530, +44.0), (0.700, +30.0), (0.805, -30.0), (0.915, +26.0), (1.000, +26.0),
                ], sigma=0.52)
                splay = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.225, -24.0), (0.365, -26.0), (0.455, +12.0),
                    (0.555, -7.0), (0.855, 0.0), (1.000, 0.0),
                ], sigma=0.52)
                claw_yaw = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.365, -14.0), (0.465, +18.0), (0.640, 0.0), (1.000, 0.0),
                ], sigma=0.52)
            else:  # FL staggered trailing guard & double-slam (early smooth liftoff @ u=0.075 eliminates ALL elbow clamps!)
                air_slam = smoothstep(0.075, 0.150, u) * (1.0 - smoothstep(0.495, 0.550, u))
                air_ret  = smoothstep(0.750, 0.795, u) * (1.0 - smoothstep(0.895, 0.945, u))
                air_f = np.clip(np.maximum(air_slam, air_ret), 0.0, 1.0)
                contact_u = 0.0038 + aperiodic_keys_curve(u, [
                    (0.000, 0.000), (0.075, 0.000), (0.225, 0.300), (0.375, 0.395),
                    (0.460, 0.285), (0.545, 0.000), (0.750, 0.000), (0.848, 0.072),
                    (0.945, 0.000), (1.000, 0.000),
                ], sigma=0.52)
                contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                    (0.000, 0.000), (0.075, 0.000), (0.225, +0.050), (0.375, +0.115),
                    (0.460, +0.385), (0.545, +0.235), (0.750, +0.220), (0.940, 0.000), (1.000, 0.000),
                ], sigma=0.52)
                sole_p = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.080, 0.0), (0.235, -32.0), (0.380, -36.0),
                    (0.465, -22.0), (0.545, 0.0), (0.750, 0.0), (0.848, -22.0), (0.945, 0.0), (1.000, 0.0),
                ], sigma=0.52)
                j_tgt = aperiodic_keys_curve(u, [
                    (0.000, +26.0), (0.080, +28.0), (0.240, -46.0), (0.380, -50.0),
                    (0.470, +14.0), (0.570, +40.0), (0.750, +28.0), (0.848, -28.0), (0.950, +26.0), (1.000, +26.0),
                ], sigma=0.52)
                splay = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.270, +10.0), (0.385, +12.0), (0.485, +14.0),
                    (0.585, +9.0), (0.875, 0.0), (1.000, 0.0),
                ], sigma=0.52)
                claw_yaw = aperiodic_keys_curve(u, [
                    (0.000, 0.0), (0.385, +5.0), (0.490, -8.0), (0.665, 0.0), (1.000, 0.0),
                ], sigma=0.52)

            gc = np.clip(1.0 - air_f, 0.0, 1.0)
            knee_f = contact_f - 0.058 * gc + 0.045 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.028 * (1.0 - gc)
            bw, _, met = solve_canine_limb_v2(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
                sole_pitch_target_rad=np.deg2rad(sole_p), mode="pounce_front", periodic=False,
                joint_target_deg=j_tgt, root_splay_deg=splay, root_yaw_deg=claw_yaw,
                lower_yaw_follow=0.76, lower_roll_follow=0.68, max_nfev=280,
            )
        else:
            st = 0.000 if is_left else 0.050
            step_m = 0.200 if is_left else 0.175
            air_fwd = smoothstep(0.475 + st, 0.520 + st, u) * (1.0 - smoothstep(0.605 + st, 0.650 + st, u))
            air_ret = smoothstep(0.750 + st * 0.8, 0.790 + st * 0.8, u) * (1.0 - smoothstep(0.890 + st * 0.8, 0.935 + st * 0.8, u))
            air_h = np.clip(np.maximum(air_fwd, air_ret), 0.0, 1.0)
            contact_u = (
                0.0038
                + 0.088 * aperiodic_pulse(u, 0.562 + st, 0.040, 0.040)
                + 0.065 * aperiodic_pulse(u, 0.842 + st * 0.8, 0.040, 0.042)
            )
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000, 0.000), (0.465 + st, 0.000), (0.645 + st, step_m),
                (0.745 + st * 0.8, step_m), (0.930 + st * 0.8, 0.000), (1.000, 0.000),
            ], sigma=0.55)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -26.0 * air_h
            rear_c = aperiodic_pulse(u, 0.31, 0.14, 0.07)
            drive_c = aperiodic_pulse(u, 0.44, 0.042, 0.060)
            j_tgt = 68.0 + 14.0 * rear_c - 34.0 * drive_c + 18.0 * air_h
            st_tgt = -54.0 - 9.0 * rear_c + 26.0 * drive_c - 12.0 * air_h
            knee_f = contact_f - 0.060 * gc - 0.012 * rear_c + 0.095 * drive_c
            knee_u = contact_u + 0.154 - 0.020 * drive_c
            bw, _, met = solve_canine_limb_v2(
                rig, pk, w_pos, w_delta,
                np.column_stack([knee_u, knee_f]),
                np.column_stack([contact_u, contact_f]),
                ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
                sole_pitch_target_rad=np.deg2rad(sole_p), mode="action", periodic=False,
                joint_target_deg=j_tgt, stifle_target_deg=st_tgt, max_nfev=280,
            )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(u, [
        (0.000,  4.0), (0.120, 26.0), (0.260, 46.0), (0.425, 51.0),
        (0.505,  3.0), (0.635, 10.0), (0.855,  5.0), (1.000,  4.0),
    ], sigma=0.38)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000,  6.0), (0.165, 32.0), (0.655, 30.0), (0.900,  8.0), (1.000,  6.0),
    ], sigma=0.60)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 51.0)),
        "tongue_02": world_euler_rot(-8.5 * (jaw_open / 51.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["frames"] = n
    metrics["duration_s"] = round(dur, 3)
    metrics["loop"] = False
    metrics["contact_window_s"] = [0.46, 0.66]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics


# ---------------------------------------------------------------------------
# 3. ER_DashCarveBite (58f / 0.967s — Elden Ring Low Torpedo Carve-Bite & Staggered Skid!)
# ---------------------------------------------------------------------------
def build_er_dash_carve_bite(rig: WolfRigModel) -> tuple[dict[str, np.ndarray], dict]:
    """Fluid Elden Ring charging lunge-bite (replaces AttackRunBite; pairs with C++ 135cm swept dash):
    - Sleek low-compressed sprint gather (0.00..0.17s) with cocked neck (-24 deg)
    - Explosive airborne horizontal streak (0.17..0.40s) with cascading serpentine carving snap (-24 -> +30 deg, 52->2 deg!)
    - Asymmetric staggered FL->FR braking touchdown & deep -12cm skid absorption -> elastic stand!
    """
    n = 58
    dur = n / float(FPS)  # 0.967s
    u = np.linspace(0.0, 1.0, n)

    u_s1 = _shift_u(u, 0.018, dur)
    u_s2 = _shift_u(u, 0.034, dur)
    u_s3 = _shift_u(u, 0.048, dur)
    u_ch = _shift_u(u, 0.060, dur)
    u_nk = _shift_u(u, 0.078, dur)
    u_hd = _shift_u(u, 0.095, dur)

    pelvis_off = np.column_stack([
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.165, -0.042), (0.335, +0.048), (0.500, -0.024),
            (0.760,  0.000), (1.000,  0.000),
        ], sigma=0.52),
        aperiodic_keys_curve(u, [
            (0.000,  0.000), (0.165, +0.105), (0.325, -0.275), (0.460, -0.205),
            (0.650, -0.065), (0.880,  0.000), (1.000,  0.000),
        ], sigma=0.52),
        aperiodic_keys_curve(u, [
            (0.000, -0.018), (0.165, -0.090), (0.295, +0.125), (0.405, +0.032),
            (0.515, -0.105), (0.630, -0.058), (0.720, -0.064), (0.895, -0.015), (1.000, -0.015),
        ], sigma=0.52),
    ])

    def _dash_pitch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  -3.0), (0.165, -16.5), (0.310, +11.5), (0.440, +8.5),
            (0.560,  -7.5), (0.820,  -1.5), (1.000,  0.0),
        ], sigma=0.52)

    def _dash_arch(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,  +2.0), (0.165, +20.0), (0.310, -21.0), (0.460, +10.5),
            (0.630,  +7.0), (0.860,  +1.5), (1.000,  0.0),
        ], sigma=0.52)

    def _dash_yaw(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.165, -24.0), (0.330, +30.0), (0.465, -24.0),
            (0.660,  +8.0), (0.880,   0.0), (1.000,   0.0),
        ], sigma=0.48)

    def _dash_roll(uu):
        return aperiodic_keys_curve(uu, [
            (0.000,   0.0), (0.165, -15.0), (0.330, +22.0), (0.475, -18.0),
            (0.680,  +5.0), (0.900,   0.0), (1.000,   0.0),
        ], sigma=0.48)

    pel_pitch = _dash_pitch(u)
    neck_r = aperiodic_keys_curve(u_nk, [
        (0.000,  +6.0), (0.165,  +2.0), (0.320, +27.0), (0.480, +16.0),
        (0.780,  +7.0), (1.000,  +5.0),
    ], sigma=0.52)

    torso_loc = {
        "pelvis":   world_euler_rot(pel_pitch, 0.05 * _dash_yaw(u), 0.05 * _dash_roll(u)),
        "spine_01": world_euler_rot(_dash_arch(u_s1) * 0.28, 0.06 * _dash_yaw(u_s1), 0.06 * _dash_roll(u_s1)),
        "spine_02": world_euler_rot(_dash_arch(u_s2) * 0.38, 0.08 * _dash_yaw(u_s2), 0.08 * _dash_roll(u_s2)),
        "spine_03": world_euler_rot(_dash_arch(u_s3) * 0.34, 0.09 * _dash_yaw(u_s3), 0.09 * _dash_roll(u_s3)),
        "chest":    world_euler_rot(-2.0, 0.10 * _dash_yaw(u_ch), 0.10 * _dash_roll(u_ch)),
        "neck_01":  world_euler_rot(neck_r * 0.62 - 0.28 * _dash_pitch(u_nk), 0.20 * _dash_yaw(u_nk), 0.20 * _dash_roll(u_nk)),
        "neck_02":  world_euler_rot(neck_r * 0.38 - 0.16 * _dash_pitch(u_nk), 0.21 * _dash_yaw(u_nk), 0.20 * _dash_roll(u_nk)),
        "head":     world_euler_rot(-neck_r * 0.80, 0.21 * _dash_yaw(u_hd), 0.22 * _dash_roll(u_hd)),
    }
    w_pos, w_delta = rig.eval_torso_fk(n, pelvis_off, torso_loc)

    limb_w = {}
    metrics = {}
    for pk in ("FL", "FR", "HL", "HR"):
        info = rig.limb_info[pk]
        front = info["front"]
        rest_s = info["rest_sole_uf"]
        is_left = (info["side"] == "L")

        if front:
            # Staggered airborne reach (FL leads takeoff & touchdown by 3f -> natural rotary gallop brake!)
            st = 0.000 if is_left else 0.050
            air_b = smoothstep(0.155 + st, 0.220 + st, u) * (1.0 - smoothstep(0.395 + st, 0.465 + st, u))
            contact_u = 0.0038 + (0.265 if is_left else 0.230) * air_b
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.155, -0.072), (0.310 + st * 0.5, +0.340 if is_left else +0.275),
                (0.495 + st * 0.5, +0.220 if is_left else +0.175), (0.780, +0.025), (1.000, 0.000),
            ], sigma=0.52)
            gc = np.clip(1.0 - air_b, 0.0, 1.0)
            sole_p = -36.0 * air_b
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +24.0), (0.155, +36.0), (0.275 + st, -54.0), (0.405 + st, -12.0),
                (0.515 + st, +42.0), (0.640, +34.0), (0.860, +26.0), (1.000, +24.0),
            ], sigma=0.58)
            st_tgt = None
            knee_f = contact_f - 0.058 * gc + 0.042 * (1.0 - gc)
            knee_u = contact_u + 0.100 * gc + 0.036 * (1.0 - gc)
            splay = (+9.0 if is_left else -9.0) * air_b + (+5.0 if is_left else -5.0) * aperiodic_pulse(u, 0.52, 0.07, 0.10)
            limb_mode = "pounce_front"
        else:
            st = 0.000 if is_left else 0.042
            air_h = smoothstep(0.210 + st, 0.270 + st, u) * (1.0 - smoothstep(0.455 + st, 0.525 + st, u))
            contact_u = 0.0038 + 0.205 * air_h
            contact_f = rest_s[1] + aperiodic_keys_curve(u, [
                (0.000,  0.000), (0.155, +0.058), (0.330 + st * 0.4, -0.295),
                (0.535 + st * 0.4, +0.075), (0.840, 0.000), (1.000, 0.000),
            ], sigma=0.56)
            gc = np.clip(1.0 - air_h, 0.0, 1.0)
            sole_p = -34.0 * air_h
            j_tgt = aperiodic_keys_curve(u, [
                (0.000, +68.0), (0.150, +88.0), (0.295, +18.0), (0.455, +106.0),
                (0.580, +82.0), (0.840, +70.0), (1.000, +68.0),
            ], sigma=0.60)
            st_tgt = aperiodic_keys_curve(u, [
                (0.000, -56.0), (0.150, -76.0), (0.295, -20.0), (0.455, -82.0),
                (0.580, -72.0), (0.840, -58.0), (1.000, -56.0),
            ], sigma=0.60)
            hock_rel_f = aperiodic_keys_curve(u, [
                (0.000, -0.062), (0.155, -0.070), (0.305, +0.120), (0.510, -0.062), (1.000, -0.062),
            ], sigma=0.60)
            knee_f = contact_f + hock_rel_f
            knee_u = contact_u + 0.148
            splay = np.zeros(n)
            limb_mode = "pounce"

        bw, _, met = solve_canine_limb_v2(
            rig, pk, w_pos, w_delta,
            np.column_stack([knee_u, knee_f]),
            np.column_stack([contact_u, contact_f]),
            ground_contact=gc, flat_stance=gc, breakover=np.zeros(n),
            sole_pitch_target_rad=np.deg2rad(sole_p), mode=limb_mode, periodic=False,
            joint_target_deg=j_tgt, stifle_target_deg=st_tgt,
            root_splay_deg=splay, lower_roll_follow=0.58, max_nfev=280,
        )
        limb_w[pk] = bw
        metrics[pk] = met

    jaw_open = aperiodic_keys_curve(u, [
        (0.000, 10.0), (0.130, 36.0), (0.275, 52.0), (0.340,  2.0),
        (0.500,  4.0), (0.690, 16.0), (0.900,  6.0), (1.000,  4.0),
    ], sigma=0.36)
    ear_pin = aperiodic_keys_curve(u_hd, [
        (0.000, 12.0), (0.155, 32.0), (0.540, 30.0), (0.840, 10.0), (1.000,  6.0),
    ], sigma=0.60)
    extra = {
        "jaw":       world_euler_rot(jaw_open),
        "tongue_01": world_euler_rot(-5.5 * (jaw_open / 52.0)),
        "tongue_02": world_euler_rot(-8.5 * (jaw_open / 52.0)),
        "ear_01_l":  world_euler_rot(-ear_pin, +18.0 * (ear_pin / 32.0), +15.0 * (ear_pin / 32.0)),
        "ear_02_l":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
        "ear_01_r":  world_euler_rot(-ear_pin, -18.0 * (ear_pin / 32.0), -15.0 * (ear_pin / 32.0)),
        "ear_02_r":  world_euler_rot(-6.0 * (ear_pin / 32.0), 0.0, 0.0),
    }
    packed = rig.pack_blender_pose_track(n, pelvis_off, w_delta, limb_w, extra)
    metrics["frames"] = n
    metrics["duration_s"] = round(dur, 3)
    metrics["loop"] = False
    metrics["contact_window_s"] = [0.22, 0.44]
    metrics["max_jaw_deg"] = round(float(jaw_open.max()), 1)
    return packed, metrics
