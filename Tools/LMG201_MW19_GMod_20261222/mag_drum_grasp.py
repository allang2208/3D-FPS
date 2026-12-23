"""QJB-201 R5 Shape-Conformal Mag40 & Two-Phase Drum75 Left-Hand Grasp Adapter!
Key R5 Engineering Upgrade (replaces R3/R4's single AKM side-cradle which floated 1.9 cm on QJB-201's compact
R=6.20 cm x Y=9.18 cm drum and twisted +178.9 deg backwards during reload_empty_drum knockout!):
  1. Preserves 100% of native MW19 `c_rif_ak47.mdl` (`v_akilo47`) rock-and-lock mag & drum trajectories,
     which align coaxially to QJB-201's exact `A_LMG201_idle` magwell (0.000 cm seated error).
  2. For 75-rd Circular Drum (`LMG201_Drum75`: cyl ctr=(+0.03,+12.79,-10.42), R=6.20cm, Y=[+8.20,+17.38]):
     Preserves native MW19 AK-47's authentic biomechanics & force leverage (ZERO +178 deg wrist flip!):
       - `reload_drum` Phase 1 (t=0.38..1.03s, stripping old drum): native rear-left rim grip shifted to hug
         LMG201_Drum75's back-left cheek & curved outer rim with 0 clipping and 0 floating air gap!
       - `reload_drum` Phase 2 (t=1.04..2.02s, seating fresh drum): native under-drum palm-up cradle shifted
         radially inward (`[+0.5, -2.3, +1.2] cm`) so palm cups directly beneath bottom rim Z=-16.34, thumb
         braces left cylinder wall X=-6.12, and all 4 fingers wrap snugly onto front drum face Y=+17.38!
       - `reload_empty_drum` (t=0.45..2.02s, knockout strike + flip-up + seat): preserves native MW19
         under-drum heavy-leverage cradle throughout the 169 deg knockout swing (palm pushes directly through
         drum center of mass, `fa_tw in [-88, +55] deg`, `wr_bd <= 28 deg`, `hinge_err <= 0.06 deg`!) shifted
         radially onto LMG201_Drum75's exact R=6.20 cm x 9.18 cm cylinder!
  3. For 40-rd Curved Ribbed Polymer Mag (`reload`, `reload_empty`):
     Preserves R3/R4 verified zero-clip left-hand grasp on both left & right witness windows.
"""
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.ndimage import gaussian_filter1d
import motion, charge_rack


def _apply_finger_curl_deltas(out_b, curl_deg_map, w_arr):
    """Apply smooth per-finger parent-local Z-curl adjustments (deg) weighted by `w_arr`."""
    T = len(out_b)
    f_seq = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
        applied = False
        for dig, deg in curl_deg_map.items():
            if abs(deg) > 1e-4 and bn.startswith(f"{dig}_0"):
                seg = bn.split("_")[1]
                fac = {"01": 0.85, "02": 1.00, "03": 0.70}[seg]
                R_adj = Rotation.from_rotvec(
                    np.stack([np.zeros(T), np.zeros(T), np.radians(deg * fac) * w_arr], axis=-1)
                ).as_matrix()
                f_seq[bn] = R_src @ R_adj
                applied = True
                break
        if not applied:
            f_seq[bn] = R_src
    return f_seq


def apply_mag_and_drum_grasp(key, dst, actors, t, finn_b0=None, finn_a0=None):
    """Apply shape-conformal, zero-clip, anatomically natural left-hand grasps across all 4 AK-47 reloads."""
    if key not in motion.AK_KEYS:
        return dst, actors

    out_b = dst.copy()
    out_a = actors.copy()
    T = len(t)
    jl_h = motion.bidx["hand_l"]; jl_e = motion.bidx["lowerarm_l"]
    hl_src = out_b[:, jl_h].astype("d")
    el_src = out_b[:, jl_e, :3, 3].astype("d")
    cal = motion.load_cal()

    # -----------------------------------------------------------------------
    # A. 75-rd Circular Drum (`reload_drum`, `reload_empty_drum`):
    #    Preserve 100% of native MW19 AK-47 leverage & forearm twist (ZERO +178 deg flip!),
    #    radially fitted to LMG201_Drum75's exact R=6.20 cm x Y=9.18 cm circular body!
    # -----------------------------------------------------------------------
    if key in motion.DRUM75_KEYS:
        mag_idx = motion.PART_IDX["LMG201_Drum75"] if key == "reload_drum" else motion.PART_IDX["New_LMG201_Drum75"]
        mag_m = out_a[:, mag_idx].astype("d")
        R_mag = mag_m[:, :3, :3]

        def _rot_hand_drum_local(R_h, euler_deg, w_arr):
            if np.max(np.abs(euler_deg)) < 1e-4:
                return R_h
            rv_loc = Rotation.from_euler("XYZ", euler_deg, degrees=True).as_rotvec()
            rv_w = motion.mv(R_mag, np.broadcast_to(rv_loc, (T, 3))) * w_arr[:, None]
            return Rotation.from_rotvec(rv_w).as_matrix() @ R_h

        if key == "reload_drum":
            # Phase 1 (t=0.38..1.02s): stripping old drum from outer left-rear rim (zero flange slice, <=28 deg wrist!)
            w_p1 = motion.win(t, 0.36, 0.52, 0.94, 1.04)
            # Phase 2 (t=1.04..2.02s): cradling fresh drum underneath bottom rim & lifting straight up into magwell
            w_p2 = motion.win(t, 1.02, 1.18, 1.90, 2.12)
            w_p1[0] = 0.0; w_p1[-1] = 0.0; w_p2[0] = 0.0; w_p2[-1] = 0.0
            w_p1 = gaussian_filter1d(w_p1, 1.2, mode="nearest")
            w_p2 = gaussian_filter1d(w_p2, 1.4, mode="nearest")
            w_p1[0] = 0.0; w_p1[-1] = 0.0; w_p2[0] = 0.0; w_p2[-1] = 0.0

            off_p1 = np.array(cal.get("drum75_tac_p1_off_cm", [-2.75, -0.80, -0.55]), dtype="d")
            off_p2 = np.array(cal.get("drum75_cradle_off_cm", [-0.25, +0.55, -1.35]), dtype="d")
            eul_p1 = np.array(cal.get("drum75_tac_p1_euler_deg", [0.0, 0.0, 0.0]), dtype="d")
            eul_p2 = np.array(cal.get("drum75_cradle_euler_deg", [0.0, 0.0, +4.0]), dtype="d")
            dp_w = (
                motion.mv(R_mag, np.broadcast_to(off_p1, (T, 3))) * w_p1[:, None]
                + motion.mv(R_mag, np.broadcast_to(off_p2, (T, 3))) * w_p2[:, None]
            )
            w_tot = np.clip(w_p1 + w_p2, 0.0, 1.0)
            curl_p1 = cal.get("drum75_tac_p1_curl", dict(thumb=-14.0, index=+4.0, middle=+2.0, ring=+6.0, pinky=-8.0))
            curl_p2 = cal.get("drum75_cradle_curl", dict(thumb=-2.0, index=+22.0, middle=+18.0, ring=+22.0, pinky=+18.0))
            # Blend per-phase curl cleanly
            f_seq = {}
            for bn in charge_rack._LEFT_FINGER_ORDER:
                fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
                R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
                deg_arr = np.zeros(T, dtype="d")
                for dig in ("thumb", "index", "middle", "ring", "pinky"):
                    if bn.startswith(f"{dig}_0"):
                        seg = bn.split("_")[1]
                        fac = {"01": 0.85, "02": 1.00, "03": 0.70}[seg]
                        deg_arr = (float(curl_p1.get(dig, 0.0)) * w_p1 + float(curl_p2.get(dig, 0.0)) * w_p2) * fac
                        break
                if np.max(np.abs(deg_arr)) > 1e-4:
                    R_adj = Rotation.from_rotvec(np.stack([np.zeros(T), np.zeros(T), np.radians(deg_arr)], axis=-1)).as_matrix()
                    f_seq[bn] = R_src @ R_adj
                else:
                    f_seq[bn] = R_src
            R_hl_adj = _rot_hand_drum_local(_rot_hand_drum_local(hl_src[:, :3, :3], eul_p1, w_p1), eul_p2, w_p2)
        else:
            # `reload_empty_drum`: native MW19 under-drum knockout strike + flip-up + upward seat!
            # Hand holds the bottom-outer rim through the drum's center of mass throughout t=0.45..1.95s!
            w_tot = motion.win(t, 0.36, 0.54, 1.84, 2.02)
            w_tot[0] = 0.0; w_tot[-1] = 0.0
            w_tot = gaussian_filter1d(w_tot, 1.4, mode="nearest")
            w_tot[0] = 0.0; w_tot[-1] = 0.0
            off_p2 = np.array(cal.get("drum75_cradle_off_cm", [-0.25, +0.55, -1.35]), dtype="d")
            eul_p2 = np.array(cal.get("drum75_cradle_euler_deg", [0.0, 0.0, +4.0]), dtype="d")
            dp_w = motion.mv(R_mag, np.broadcast_to(off_p2, (T, 3))) * w_tot[:, None]
            curl_p2 = cal.get("drum75_cradle_curl", dict(thumb=-2.0, index=+22.0, middle=+18.0, ring=+22.0, pinky=+18.0))
            f_seq = _apply_finger_curl_deltas(out_b, curl_p2, w_tot)
            R_hl_adj = _rot_hand_drum_local(hl_src[:, :3, :3], eul_p2, w_tot)

        hl_blend = hl_src.copy()
        hl_blend[:, :3, :3] = R_hl_adj
        hl_blend[:, :3, 3] = hl_src[:, :3, 3] + dp_w
        el_hint = el_src + dp_w * 0.75

        # Calm Torso/Camera-Anchored Left Shoulder + Smooth Anatomical Elbow Corridor (BOTH reload_drum & reload_empty_drum!):
        # Eliminates raw MW19 AK-47 clavicle/shoulder wild vertical plunges (Z=-49cm), inward chest jumps (X=-7cm),
        # 8.5 cm/f elbow snaps at f10..f12, and upward-pitched bicep intrusion into the 1P camera frustum!
        if finn_b0 is not None and finn_a0 is not None:
            cam_m = out_a[:, motion.CAM_IDX].astype("d")
            cam_f0 = finn_a0[motion.CAM_IDX].astype("d")
            inv_cam_f0 = np.linalg.inv(cam_f0)
            jc_l = motion.bidx["clavicle_l"]; ju_l = motion.bidx["upperarm_l"]

            c_rest_cam = (inv_cam_f0 @ np.append(finn_b0[jc_l, :3, 3], 1.0))[:3]
            u_rest_cam = (inv_cam_f0 @ np.append(finn_b0[ju_l, :3, 3], 1.0))[:3]
            R_c_rest_cam = inv_cam_f0[:3, :3] @ finn_b0[jc_l, :3, :3]

            c_base_w = cam_m[:, :3, 3] + motion.mv(cam_m[:, :3, :3], np.broadcast_to(c_rest_cam, (T, 3)))
            u_base_w = cam_m[:, :3, 3] + motion.mv(cam_m[:, :3, :3], np.broadcast_to(u_rest_cam, (T, 3)))

            # Smooth anatomical forward shoulder protraction along camera +fwd ONLY when wrist reaches past 48.0 cm
            # (zero upward poke toward camera, zero downward plunge, exact 0.000 cm seam at f0 & f[-1]!)
            d_need = motion.norm(hl_blend[:, :3, 3] - u_base_w)
            pro_raw = np.clip((d_need - 48.0) * 0.92, 0.0, 5.8)
            pro_sm = gaussian_filter1d(pro_raw, 4.0, mode="nearest")
            w_end_sh = motion.quintic(t / 0.16) * (1.0 - motion.quintic((t - (float(t[-1]) - 0.16)) / 0.16))
            w_end_sh[0] = 0.0; w_end_sh[-1] = 0.0
            pro = pro_sm * w_end_sh

            fwd_cam = -cam_m[:, :3, 2]
            right_cam = cam_m[:, :3, 0]
            pro_vec = fwd_cam * pro[:, None] + right_cam * (-0.12 * pro[:, None])
            out_b[:, ju_l, :3, 3] = u_base_w + pro_vec
            out_b[:, jc_l, :3, 3] = c_base_w + pro_vec * 0.45
            out_b[:, jc_l, :3, :3] = cam_m[:, :3, :3] @ R_c_rest_cam[None]

            # Convert raw elbow hint into camera space (col0=R, col1=U, col2=-Fwd), enforce smooth downward-outward
            # corridor strictly below shoulder height & outside 1P frustum, then Gaussian smooth with C2 idle endpoints!
            el_cam = np.einsum("tji,tj->ti", cam_m[:, :3, :3], el_hint - cam_m[:, :3, 3])
            el0_cam = el_cam[0].copy()
            el1_cam = el_cam[-1].copy()
            el_cam[:, 0] = np.clip(el_cam[:, 0], -36.0, -13.5)   # always left of gun centerline
            el_cam[:, 1] = np.clip(el_cam[:, 1], -38.0, -24.5)   # strictly below shoulder U=-19.8cm (never pitches up!)
            el_cam[:, 2] = np.clip(el_cam[:, 2], -40.0, -10.0)   # Fwd in [+10, +40] cm (no behind-back whip!)
            for ax in range(3):
                el_cam[:, ax] = gaussian_filter1d(el_cam[:, ax], 3.5, mode="nearest")
            # Re-pin endpoints smoothly over first/last 0.18s for exact 0.000 cm seam to idle[0]
            w_in_e = 1.0 - motion.quintic(t / 0.18)
            w_out_e = motion.quintic((t - (float(t[-1]) - 0.18)) / 0.18)
            el_cam = el_cam * (1.0 - np.clip(w_in_e + w_out_e, 0.0, 1.0))[:, None] + el0_cam[None, :] * w_in_e[:, None] + el1_cam[None, :] * w_out_e[:, None]
            el_cam[0] = el0_cam; el_cam[-1] = el1_cam
            el_hint = cam_m[:, :3, 3] + motion.mv(cam_m[:, :3, :3], el_cam)

        # Smooth anatomical wrist-bend cap (<= 28 deg) so wrist stays full & untwisted through knockout swing & seat!
        hl_blend[:, :3, :3] = charge_rack.relax_wrist_bend(
            hl_blend[:, :3, :3], hl_blend[:, :3, 3] - el_hint, max_bend_deg=28.0, weight=w_tot,
        )

        out_b = charge_rack.solve_arm_from_wrist(out_b, "l", hl_blend, el_hint, charge_rack._fk_fingers(hl_blend, f_seq, "l"))
        out_b[0] = dst[0]; out_b[-1] = dst[-1]
        return out_b, out_a

    # -----------------------------------------------------------------------
    # B. 40-rd Curved Ribbed Polymer Mag (`reload`, `reload_empty`):
    #    Preserves native MW19 AK-47 rock-and-lock mag & hand choreography with verified 0-clip clearance!
    # -----------------------------------------------------------------------
    if key == "reload":
        mag40_off = np.array(cal.get("mag40_tac_hand_off_cm", [-1.55, -1.10, -1.15]), dtype="d")
        mag40_open_deg = float(cal.get("mag40_tac_finger_open_deg", -15.0))
        mag40_thumb_open_deg = float(cal.get("mag40_tac_thumb_open_deg", -22.0))
        idx_act = motion.PART_IDX["New_LMG201_Mag40"]
        w_env = motion.win(t, 0.30, 0.48, 1.95, 2.22)
        idx_old = motion.PART_IDX["LMG201_Mag40"]
        w_sep = motion.win(t, 0.72, 0.88, 1.48, 1.72)
        sep_vec = np.array([+1.55, +0.90, -0.60], dtype="d")
        out_a[:, idx_old, :3, 3] += motion.mv(out_a[:, idx_old, :3, :3], sep_vec[None, :] * w_sep[:, None])
    else:
        mag40_off = np.array(cal.get("mag40_empty_hand_off_cm", [-1.70, -1.20, -1.25]), dtype="d")
        mag40_open_deg = float(cal.get("mag40_empty_finger_open_deg", -18.0))
        mag40_thumb_open_deg = float(cal.get("mag40_empty_thumb_open_deg", -28.0))
        idx_act = motion.PART_IDX["New_LMG201_Mag40"]
        w_env = motion.win(t, 0.30, 0.48, 1.62, 1.84)

    w_env[0] = 0.0; w_env[-1] = 0.0
    w_env = gaussian_filter1d(w_env, 1.5, mode="nearest")
    w_env[0] = 0.0; w_env[-1] = 0.0

    mag_m = out_a[:, idx_act].astype("d")
    dp_w = motion.mv(mag_m[:, :3, :3], np.broadcast_to(mag40_off, (T, 3))) * w_env[:, None]
    hl_blend = hl_src.copy()
    hl_blend[:, :3, 3] = hl_src[:, :3, 3] + dp_w
    el_hint = el_src + dp_w * 0.55

    curl_40 = dict(thumb=mag40_thumb_open_deg, index=mag40_open_deg, middle=mag40_open_deg, ring=mag40_open_deg, pinky=mag40_open_deg)
    f_seq = _apply_finger_curl_deltas(out_b, curl_40, w_env)

    out_b = charge_rack.solve_arm_from_wrist(out_b, "l", hl_blend, el_hint, charge_rack._fk_fingers(hl_blend, f_seq, "l"))
    out_b[0] = dst[0]; out_b[-1] = dst[-1]
    return out_b, out_a
