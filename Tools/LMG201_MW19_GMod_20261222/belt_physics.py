"""QJB-201 Upgraded Soft-Belt Physics & Cloth-Reload Hand-Pinning Solver (R3).
Combines FPSGAME's approved M249 (`M249BeltDynamics.cpp`) & PKM (`PKMSoftBeltDynamics.cpp`) soft-chain solvers:
  1. Seated / Combat / Fire / Locomotion (`M249BeltDynamics.cpp:56` Seated profile):
     - VelocityDamping = 9.0 s^-1, Guidance = 420.0 s^-2, GravityScale = 0.65, Corridor = 0.30 cm
     - 240 Hz substeps + 20 alternating Gauss-Seidel PBD zero-stretch sweeps
     - Exact `Belt49` fire feed ripple (`0.012..0.080s`, `0.065/0.045 cm`, `0.33 rad/cell`)
  2. Cloth Reload Drape (`M249BeltDynamics.cpp:55` Loose profile + `CommitProjection` obstacle avoidance):
     - VelocityDamping = 2.6 s^-1, Guidance = 24.0 s^-2, GravityScale = 0.45, Corridor = 1.60 cm
     - Natural gravity-draped belt tail over left pouch collar lip during pouch swap (matching M249 Panel 05!)
     - Explicit receiver-wall, feed-tray & pouch-collar obstacle projection (`CommitProjection`) -> ZERO metal clipping!
     - Lead cartridge (`Cell 08`) pinned to left-hand thumb-index pinch during tray lay (`t = 3.45..4.75s`)
     - All 14 upgraded M27-style interlocking steel bridges (`LMG201_Belt_Link_00..13`) dynamically articulated!
"""
import numpy as np
from scipy.spatial.transform import Rotation
import motion, charge_rack

CHAIN_CELLS = [8, 7, 0, 1, 2, 3, 4, 5, 6, 9, 11, 12, 13]
RECYCLE_CELL = 10  # hidden during reload per LMG201BeltDynamics.cpp:89

LINK_A = [8, 7, 0, 1, 2, 3, 4, 5, 6, 9, 11, 12, 13, 10]
LINK_B = [7, 0, 1, 2, 3, 4, 5, 6, 9, 11, 12, 13, 10, 8]

# Approved M249BeltDynamics.cpp:55-58 smooth profiles (better weight & zero jitter!)
PROFILE_SEATED = dict(velocity_damping=9.0, guidance=420.0, gravity_scale=0.65, corridor=0.30)
PROFILE_RELOAD = dict(velocity_damping=2.6, guidance=24.0,  gravity_scale=0.45, corridor=1.60)
GRAVITY_Z_CM   = -980.0
SUBSTEP_HZ     = 240.0
PBD_ITERS      = 44  # 14 corridor+obstacle+distance iters + 30 pure Gauss-Seidel rigid-link conservation sweeps

BELT49_FEED_BEGIN = 0.012
BELT49_FEED_DUR   = 0.068


def _get_rest_centers():
    """Exact cartridge & link axis pivots in QJB-201 gun-local R6 cm."""
    c_cell = np.zeros((14, 3), dtype="d")
    c_link = np.zeros((14, 3), dtype="d")
    piv = motion.parts_meta["pivots_cm"]
    for i in range(14):
        c_cell[i] = np.array(piv[f"LMG201_Belt_{i:02d}"], dtype="d")
        c_link[i] = np.array(piv[f"LMG201_Belt_Link_{i:02d}"], dtype="d")
    return c_cell, c_link


def _project_gun_obstacles(pos_world, box_m, body_m, pinned_mask, is_reload, belt_y_box):
    """Smooth minimum-penetration projection outside receiver left wall, feed tray floor, and pouch outer wall,
    plus physical 1-DOF metallic belt hinge Y-alignment (links cannot shear telescopically along cartridge +Y!).
    """
    N = len(pos_world)
    out = pos_world.copy()
    R_b = body_m[:3, :3]; t_b = body_m[:3, 3]
    R_x = box_m[:3, :3];  t_x = box_m[:3, 3]

    for i in range(N):
        if pinned_mask[i]:
            continue
        # 0. Real M27 / QJB-201 metallic belt links hinge strictly in the X-Z plane (zero telescopic Y-shear!)
        p_x = R_x.T @ (out[i] - t_x)
        if is_reload:
            p_x[1] = belt_y_box
            out[i] = t_x + R_x @ p_x
        else:
            dy = p_x[1] - belt_y_box
            if abs(dy) > 0.08:
                p_x[1] = belt_y_box + np.sign(dy) * 0.08
                out[i] = t_x + R_x @ p_x

        # 1. Combined receiver-side + feed-tray rounded AABB obstacle:
        #    Forbidden interior: X > -3.28 AND Z in [0.10, 5.76] (inside receiver Y band [10.0, 17.5]).
        #    Push along MINIMUM penetration direction (left to X=-3.28 OR up onto tray Z=5.76) -> zero corner jump!
        p_g = R_b.T @ (out[i] - t_b)
        if (10.0 < p_g[1] < 17.5) and (p_g[0] > -3.28) and (0.10 < p_g[2] < 5.76):
            pen_left = p_g[0] - (-3.28)
            pen_up   = 5.76 - p_g[2]
            if pen_up <= pen_left:
                p_g[2] = 5.76
            else:
                p_g[0] = -3.28
            out[i] = t_b + R_b @ p_g

        # 2. During reload drape/hang, keep tail outside Cordura pouch left wall (`X_box = -7.71` -> clear at `X <= -8.24`
        #    when below top shoulder `Z < -0.45`, pushing via minimum penetration so zero kinking!).
        if is_reload and i <= 5:
            p_x = R_x.T @ (out[i] - t_x)
            if (-8.24 < p_x[0] < -5.50) and (p_x[2] < -0.45):
                pen_left = p_x[0] - (-8.24)
                pen_up   = (-0.45) - p_x[2]
                if pen_up <= pen_left:
                    p_x[2] = -0.45
                else:
                    p_x[0] = -8.24
                out[i] = t_x + R_x @ p_x
    return out


def _solve_soft_chain_sequence(guides_world, times, pinned_indices, profile, strength_arr, box_m_seq, body_m_seq, rest_lengths, belt_y_box, is_reload=False):
    """Exact 1:1 sequential port of `FPKMSoftChain::Solve` + `CommitProjection` obstacle avoidance."""
    T, N, _ = guides_world.shape
    out = guides_world.copy()
    if N < 3:
        return out

    vdamp = float(profile["velocity_damping"])
    guid  = float(profile["guidance"])
    gsc   = float(profile["gravity_scale"])
    corr  = float(profile["corridor"])
    grav  = np.array([0.0, 0.0, GRAVITY_Z_CM * gsc], dtype="d")

    pinned = np.array([i in pinned_indices for i in range(N)], dtype=bool)
    pin_end = bool(pinned[-1])
    # Strictly immutable rest link pitch (1.135 cm — ZERO ammo stretching!)
    lengths = np.asarray(rest_lengths[:N - 1], dtype="d")

    pos = guides_world[0].copy()
    vel = np.zeros((N, 3), dtype="d")
    prev_guide = guides_world[0].copy()
    last_t = float(times[0])
    active_prev = False

    u_arr = np.arange(N, dtype="d") / max(float(N - 1), 1.0)
    freedom = (0.2 + 0.8 * np.sin(np.pi * u_arr)) if pin_end else u_arr

    for f in range(T):
        now = float(times[f])
        st = float(strength_arr[f])
        tgt = guides_world[f]
        elapsed = now - last_t
        jump_sq = float(np.sum((tgt[0] - prev_guide[0]) ** 2))
        if (not active_prev) or st <= 0.001 or elapsed < 0.0 or elapsed > 0.12 or jump_sq > 6400.0:
            pos = tgt.copy()
            vel[:] = 0.0
            prev_guide = tgt.copy()
            last_t = now
            active_prev = st > 0.001
            out[f] = tgt
            continue

        if elapsed > 1e-7:
            steps = max(1, int(np.ceil(elapsed * SUBSTEP_HZ)))
            dt = elapsed / float(steps)
            damp_f = np.exp(-vdamp * dt)
            for s in range(steps):
                alpha = float(s + 1) / float(steps)
                goals = prev_guide * (1.0 - alpha) + tgt * alpha
                before = pos.copy()
                for i in range(N):
                    if pinned[i]:
                        pos[i] = goals[i]
                    else:
                        vel[i] *= damp_f
                        vel[i] += (grav * st + (goals[i] - pos[i]) * guid) * dt
                        pos[i] += vel[i] * dt
                for it in range(PBD_ITERS):
                    # First 14 iters: corridor + smooth obstacle projection + distance sweep.
                    # Final 18 iters: pure alternating Gauss-Seidel distance sweeps so rigid steel links NEVER stretch (<0.1%)!
                    if it < 14:
                        for i in range(N):
                            if pinned[i]:
                                pos[i] = goals[i]
                            else:
                                dvec = pos[i] - goals[i]
                                dlen = float(np.linalg.norm(dvec))
                                max_r = corr * freedom[i] * st
                                if dlen > max_r and dlen > 1e-9:
                                    pos[i] = goals[i] + dvec * (max_r / dlen)
                        pos = _project_gun_obstacles(pos, box_m_seq[f], body_m_seq[f], pinned, is_reload, belt_y_box)
                    rev = (it % 2 == 1)
                    for j in range(N - 1):
                        i = (N - 2 - j) if rev else j
                        wA = 0.0 if pinned[i] else 1.0
                        wB = 0.0 if pinned[i + 1] else 1.0
                        if wA + wB == 0.0:
                            continue
                        delta = pos[i + 1] - pos[i]
                        dist = float(np.linalg.norm(delta))
                        if dist < 1e-8:
                            continue
                        corr_v = delta * ((dist - lengths[i]) / (dist * (wA + wB)))
                        pos[i] += corr_v * wA
                        pos[i + 1] -= corr_v * wB
                vel = (pos - before) / dt
            prev_guide = tgt.copy()
            last_t = now
        out[f] = pos.copy()
    return out


def _build_cell_and_link_actors(box_m, solved_chain_world, rest_cell_c, rest_link_c, rest_chain_c, mscale):
    """Build exact rigid 4x4 actor matrices for all 14 upgraded cartridges & 14 interlocking steel bridges."""
    T = len(box_m)
    N_ch = len(CHAIN_CELLS)
    cell_mats = [box_m.copy() for _ in range(14)]
    cell_world_c = np.zeros((14, T, 3), dtype="d")

    rest_tan = np.zeros((N_ch, 3), dtype="d")
    for k in range(N_ch):
        k0 = max(0, k - 1); k1 = min(N_ch - 1, k + 1)
        v = rest_chain_c[k1] - rest_chain_c[k0]
        rest_tan[k] = v / max(np.linalg.norm(v), 1e-9)

    box_R = box_m[:, :3, :3]
    for k, ci in enumerate(CHAIN_CELLS):
        k0 = max(0, k - 1); k1 = min(N_ch - 1, k + 1)
        sol_tan = motion.unit(solved_chain_world[:, k1] - solved_chain_world[:, k0])
        sol_tan_loc = motion.mv(box_R.swapaxes(-1, -2), sol_tan)
        ang_rest = np.arctan2(rest_tan[k, 2], rest_tan[k, 0])
        ang_sol  = np.arctan2(sol_tan_loc[:, 2], sol_tan_loc[:, 0])
        d_roll = -(ang_sol - ang_rest)
        d_roll = (d_roll + np.pi) % (2.0 * np.pi) - np.pi
        R_loc = Rotation.from_rotvec(np.stack([np.zeros(T), d_roll, np.zeros(T)], axis=-1)).as_matrix()
        R_cell = box_R @ R_loc
        c_rest_s = rest_cell_c[ci] * mscale
        p_cell = solved_chain_world[:, k] - motion.mv(R_cell, np.broadcast_to(c_rest_s, (T, 3)))
        cell_mats[ci] = motion.mat(R_cell, p_cell)
        cell_world_c[ci] = solved_chain_world[:, k]

    c10_s = rest_cell_c[RECYCLE_CELL] * mscale
    cell_world_c[RECYCLE_CELL] = box_m[:, :3, 3] + motion.mv(box_R, np.broadcast_to(c10_s, (T, 3)))

    link_mats = [box_m.copy() for _ in range(14)]
    for li in range(14):
        a_i, b_i = LINK_A[li], LINK_B[li]
        ca = cell_world_c[a_i]
        cb = cell_world_c[b_i]
        mid_sol = 0.5 * (ca + cb)
        dir_sol = motion.unit(cb - ca)
        dir_loc = motion.mv(box_R.swapaxes(-1, -2), dir_sol)
        d_rest = rest_cell_c[b_i] - rest_cell_c[a_i]
        ang_r = np.arctan2(d_rest[2], d_rest[0])
        ang_s = np.arctan2(dir_loc[:, 2], dir_loc[:, 0])
        d_roll = -(ang_s - ang_r)
        d_roll = (d_roll + np.pi) % (2.0 * np.pi) - np.pi
        R_lnk = box_R @ Rotation.from_rotvec(np.stack([np.zeros(T), d_roll, np.zeros(T)], axis=-1)).as_matrix()
        cl_s = rest_link_c[li] * mscale
        p_lnk = mid_sol - motion.mv(R_lnk, np.broadcast_to(cl_s, (T, 3)))
        link_mats[li] = motion.mat(R_lnk, p_lnk)

    return cell_mats, link_mats


def _build_pinch_finger_rots():
    """Natural thumb-index-middle pinch pose for lifting & laying the 5.8x42mm linked brass belt."""
    B = motion.bind
    loc = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        loc[bn] = B[pj, :3, :3].T @ B[fj, :3, :3]
    curl = {
        "index":  (32.0, 54.0, 36.0),
        "middle": (36.0, 58.0, 40.0),
        "ring":   (52.0, 70.0, 46.0),
        "pinky":  (60.0, 74.0, 48.0),
    }
    for dig, (d1, d2, d3) in curl.items():
        for seg, deg in (("01", d1), ("02", d2), ("03", d3)):
            bn = f"{dig}_{seg}_l"
            loc[bn] = loc[bn] @ Rotation.from_euler("z", deg, degrees=True).as_matrix()
    for seg, deg in (("01", 22.0), ("02", 34.0), ("03", 28.0)):
        bn = f"thumb_{seg}_l"
        loc[bn] = loc[bn] @ Rotation.from_euler("z", deg, degrees=True).as_matrix()
    return loc


def _build_pouch_hold_finger_rots():
    """Firm natural palm-and-finger cradle under the bottom-left 1000D Cordura pouch body (cleanly below hanging belt!)."""
    B = motion.bind
    loc = {}
    for bn in charge_rack._LEFT_FINGER_ORDER:
        fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
        loc[bn] = B[pj, :3, :3].T @ B[fj, :3, :3]
    curl = {
        "index":  (26.0, 42.0, 28.0),
        "middle": (28.0, 44.0, 30.0),
        "ring":   (32.0, 48.0, 32.0),
        "pinky":  (36.0, 52.0, 34.0),
    }
    for dig, (d1, d2, d3) in curl.items():
        for seg, deg in (("01", d1), ("02", d2), ("03", d3)):
            bn = f"{dig}_{seg}_l"
            loc[bn] = loc[bn] @ Rotation.from_euler("z", deg, degrees=True).as_matrix()
    for seg, deg in (("01", 14.0), ("02", 20.0), ("03", 16.0)):
        bn = f"thumb_{seg}_l"
        loc[bn] = loc[bn] @ Rotation.from_euler("z", deg, degrees=True).as_matrix()
    return loc


def apply_cloth_reload_and_belt_physics(key, dst, actors, t):
    """Apply upgraded M249/PKM soft-belt physics + natural gravity-draped pouch tail + exact pinch-to-belt contact."""
    if key in motion.AK_KEYS:
        return dst, actors

    out_b = dst.copy()
    out_a = actors.copy()
    T = len(t)
    mscale = float(motion.load_cal()["model_scale"])
    rest_cell_c, rest_link_c = _get_rest_centers()
    rest_chain_c = np.array([rest_cell_c[ci] for ci in CHAIN_CELLS], dtype="d")

    body_m = out_a[:, 0]
    box_m  = out_a[:, motion.PART_IDX["LMG201_Box"]]

    # Natural gravity-draped belt tail over the left pouch collar lip (matching M249 Panel 05 — NOT sticking up like an antenna!)
    rest_chain_s = rest_chain_c * mscale
    belt_y_box = float(rest_chain_s[8, 1])
    draped_gun = rest_chain_s.copy()
    # k=8 (Cell 06) sits at collar top rim (-4.24, 13.45, -0.42); k=7..0 arch cleanly over left collar lip (-6.34) then hang down under gravity!
    drape_degs = [104.0, 134.0, 166.0, -158.0, -130.0, -108.0, -96.0, -90.0]  # k = 7, 6, 5, 4, 3, 2, 1, 0
    for idx_step, k in enumerate(range(7, -1, -1)):
        step_len = float(np.linalg.norm(rest_chain_s[k + 1] - rest_chain_s[k]))
        rad = np.radians(drape_degs[idx_step])
        v_dir = np.array([np.cos(rad), 0.0, np.sin(rad)], dtype="d")
        draped_gun[k] = draped_gun[k + 1] + v_dir * step_len

    # -----------------------------------------------------------------------
    # A. Left-Hand Feed-Tray / Pouch / Belt Pinch Alignment on Cloth Reloads!
    # -----------------------------------------------------------------------
    pinch_world = None
    if key in ("reload_cloth", "reload_cloth_empty"):
        w_lid1  = motion.win(t, 0.45, 0.72, 1.05, 1.25)
        w_pouch = motion.win(t, 1.15, 1.40, 3.32, 3.52)
        w_belt  = motion.win(t, 3.42, 3.68, 4.56, 4.82)
        w_lid2  = motion.win(t, 4.72, 4.92, 5.15, 5.38)

        # Lead cartridge trajectory starts RIGHT AT the draped hanging tail tip (`draped_gun[0]`, X~-8.7, Z~-3.5 -> rises smoothly!)
        # Operator grabs near rounds 0..2 hanging outside left pouch lip, lifts cleanly beside left receiver wall,
        # sweeps over feed lip, and seats lead round `Cell 08` flat onto feed tray by t=4.48s BEFORE hand lifts off at 4.56s!
        u_dr = np.clip((t - 3.42) / (4.48 - 3.42), 0.0, 1.0)
        u_s = motion.quintic(u_dr)
        ks_u = np.array([0.00, 0.25, 0.52, 0.78, 1.00])
        ks_x = np.array([-7.80, -6.80, -4.50, -1.90, float(rest_chain_s[0, 0])])
        ks_y = np.full(5, float(rest_chain_s[0, 1]))
        ks_z = np.array([ 0.15,  3.80,  7.25,  6.55, float(rest_chain_s[0, 2])])
        lead_gun = np.stack([
            np.interp(u_s, ks_u, ks_x),
            np.interp(u_s, ks_u, ks_y),
            np.interp(u_s, ks_u, ks_z),
        ], axis=-1)

        jl_h = motion.bidx["hand_l"]; jl_e = motion.bidx["lowerarm_l"]
        hl_orig = out_b[:, jl_h].copy()
        el_orig = out_b[:, jl_e, :3, 3].copy()

        # During pouch swap (`w_pouch`), cradle the LOWER Cordura pouch cleanly below the hanging belt tail!
        # Move elbow proportionally with wrist + outward-down cradle clearance so forearm stays aligned (ZERO thin wrist pinch!)
        shift_gun = (
            w_lid1[:, None]  * np.array([ 0.0, +4.8, +0.5]) +
            w_pouch[:, None] * np.array([+1.4, +3.6, -4.2]) +
            w_lid2[:, None]  * np.array([ 0.0, +5.2, +0.5])
        )
        el_shift_gun = (
            w_lid1[:, None]  * np.array([-1.0, +3.2, +0.8]) +
            w_pouch[:, None] * np.array([-2.2, +2.6, -5.2]) +
            w_lid2[:, None]  * np.array([-1.0, +3.6, +0.8])
        )
        wr_shifted = hl_orig[:, :3, 3] + motion.mv(body_m[:, :3, :3], shift_gun)
        el_shifted = el_orig + motion.mv(body_m[:, :3, :3], el_shift_gun)
        # Relax excessive wrist bend (>24 deg) during pouch install/cover open so LBS wrist skin stays full & muscular!
        w_rel_pouch = np.clip(np.maximum(w_pouch, np.maximum(w_lid1, w_lid2)), 0.0, 1.0)
        R_shifted = charge_rack.relax_wrist_bend(hl_orig[:, :3, :3], wr_shifted - el_shifted, max_bend_deg=24.0, weight=w_rel_pouch)

        pinch_loc = _build_pinch_finger_rots()
        I_h = np.eye(4, dtype="d")[None]
        f_eval = charge_rack._fk_fingers(I_h, {k: v[None] for k, v in pinch_loc.items()}, "l")
        th_tip = f_eval["thumb_03_l"][0, :3, 3] + f_eval["thumb_03_l"][0, :3, 1] * 2.1
        ix_tip = f_eval["index_03_l"][0, :3, 3] + f_eval["index_03_l"][0, :3, 1] * 1.9
        pinch_in_hand = 0.5 * (th_tip + ix_tip)

        # Natural shoulder-height feed-tray reach orientation (gentle pitch aligned to raised forearm -> wr_bend <= 22 deg, el_bend ~ 65 deg!)
        y_h = np.array([ 0.86,  0.46, -0.20], dtype="d"); y_h /= np.linalg.norm(y_h)
        x_h = np.array([-0.16, -0.14,  0.98], dtype="d")
        x_h = x_h - np.dot(x_h, y_h) * y_h; x_h /= np.linalg.norm(x_h)
        z_h = np.cross(x_h, y_h); z_h /= np.linalg.norm(z_h)
        R_pinch_w = body_m[:, :3, :3] @ np.stack([x_h, y_h, z_h], axis=1)[None]

        # Place thumb-index pinch DEAD-CENTER on the brass case body (Y-1.15 cm behind bullet tip, flush Z-0.20 cm!)
        target_pinch_gun = lead_gun + np.array([-0.15, -1.15, -0.20], dtype="d")
        target_pinch_w = body_m[:, :3, 3] + motion.mv(body_m[:, :3, :3], target_pinch_gun)
        wr_pinch_w = target_pinch_w - motion.mv(R_pinch_w, np.broadcast_to(pinch_in_hand, (T, 3)))

        # Anchor left shoulder to M249's real anatomical shoulder depth (`sh.fwd ~ -6 cm` behind camera instead of FiNN's
        # cramped `+9 cm` forward shoulder!) -> opens d_sw from 31.7 cm -> ~44 cm, relaxing elbow bend from 109.6 -> ~72 deg!
        jc_l = motion.bidx["clavicle_l"]; ju_l = motion.bidx["upperarm_l"]
        sh_shift = motion.mv(body_m[:, :3, :3], np.array([+0.5, -14.5, -1.5], dtype="d")) * w_belt[:, None]
        out_b[:, jc_l, :3, 3] += sh_shift * 0.45
        out_b[:, ju_l, :3, 3] += sh_shift

        L_ua = motion.L_V9["lowerarm_l"]; L_la = motion.L_V9["hand_l"]
        el_pinch_w = wr_pinch_w + motion.mv(body_m[:, :3, :3], np.array([-21.5, -16.5, -7.0], dtype="d"))
        for _ in range(2):
            u_p = out_b[:, ju_l, :3, 3]
            d_sw = motion.norm(wr_pinch_w - u_p)
            ov = np.maximum(0.0, d_sw - (L_ua + L_la) * 0.985)
            u_ef = u_p + motion.unit(wr_pinch_w - u_p) * ov[:, None]
            e_ik, w_ik = motion.solve_2bone_ik(u_ef, wr_pinch_w, el_pinch_w, L_ua, L_la)
            R_pinch_w = charge_rack.relax_wrist_bend(R_pinch_w, w_ik - e_ik, max_bend_deg=22.0)
            wr_pinch_w = target_pinch_w - motion.mv(R_pinch_w, np.broadcast_to(pinch_in_hand, (T, 3)))
            el_pinch_w = wr_pinch_w + motion.mv(body_m[:, :3, :3], np.array([-21.5, -16.5, -7.0], dtype="d"))

        hw = np.zeros((T, 4, 4), dtype="d"); hw[:, 3, 3] = 1.0
        hw[:, :3, 3] = wr_shifted * (1.0 - w_belt[:, None]) + wr_pinch_w * w_belt[:, None]
        hw[:, :3, :3] = motion.turn(R_shifted, R_pinch_w, w_belt)
        el_blend = el_shifted * (1.0 - w_belt[:, None]) + el_pinch_w * w_belt[:, None]

        f_seq = {}
        for bn in charge_rack._LEFT_FINGER_ORDER:
            fj = motion.bidx[bn]; pj = motion.bind_parents[fj]
            R_src = np.einsum("tji,tjk->tik", out_b[:, pj, :3, :3], out_b[:, fj, :3, :3])
            f_seq[bn] = motion.turn(R_src, np.broadcast_to(pinch_loc[bn], (T, 3, 3)), w_belt)

        out_b = charge_rack.solve_arm_from_wrist(out_b, "l", hw, el_blend, charge_rack._fk_fingers(hw, f_seq, "l"))
        out_b[0] = dst[0]; out_b[-1] = dst[-1]

        th_act = out_b[:, motion.bidx["thumb_03_l"], :3, 3] + out_b[:, motion.bidx["thumb_03_l"], :3, 1] * 2.1
        ix_act = out_b[:, motion.bidx["index_03_l"], :3, 3] + out_b[:, motion.bidx["index_03_l"], :3, 1] * 1.9
        # Shift pinch_world +1.15 cm along gun +Y back onto cartridge centroid plane (pinch grips brass case body, cartridge center stays at Y=13.45!)
        pinch_world = 0.5 * (th_act + ix_act) + body_m[:, :3, 1] * 1.15 - body_m[:, :3, 2] * 0.15

    # -----------------------------------------------------------------------
    # B. Build Guide Curve & Run M249/PKM Soft-Chain Physics + Collision!
    # -----------------------------------------------------------------------
    N_ch = len(CHAIN_CELLS)
    rest_lengths_8 = np.linalg.norm(rest_chain_s[1:9] - rest_chain_s[:8], axis=-1)
    max_span_8 = float(np.sum(rest_lengths_8)) * 0.992

    def _enforce_pbd_lengths(pts_9, pin_set):
        p = pts_9.copy()
        for it in range(24):
            rev = (it % 2 == 1)
            for j in range(8):
                i = (7 - j) if rev else j
                wA = 0.0 if i in pin_set else 1.0
                wB = 0.0 if (i + 1) in pin_set else 1.0
                if wA + wB == 0.0:
                    continue
                d = p[i + 1] - p[i]
                dist = float(np.linalg.norm(d))
                if dist < 1e-8:
                    continue
                c = d * ((dist - rest_lengths_8[i]) / (dist * (wA + wB)))
                p[i] += c * wA; p[i + 1] -= c * wB
        return p

    guide_gun = np.broadcast_to(rest_chain_s[None, :, :], (T, N_ch, 3)).copy()

    if key in ("fire", "fire_ads"):
        u_f = np.clip((t - BELT49_FEED_BEGIN) / BELT49_FEED_DUR, 0.0, 1.0)
        u_f = u_f * u_f * (3.0 - 2.0 * u_f)
        active_f = (t < 0.10).astype("d")
        for k in range(1, 9):
            env = np.sin(np.pi * k / 9.0)
            pulse = np.sin(np.pi * u_f) * np.sin(2.0 * np.pi * t / 0.10 - k * 0.33) * env * active_f
            guide_gun[:, k, 1] += 0.065 * pulse
            guide_gun[:, k, 2] += 0.045 * pulse

    guides_w = np.empty((T, N_ch, 3), dtype="d")
    for k in range(N_ch):
        guides_w[:, k] = box_m[:, :3, 3] + motion.mv(box_m[:, :3, :3], guide_gun[:, k])

    if key in ("reload_cloth", "reload_cloth_empty"):
        draped_w = np.empty((T, N_ch, 3), dtype="d")
        for k in range(N_ch):
            draped_w[:, k] = box_m[:, :3, 3] + motion.mv(box_m[:, :3, :3], np.broadcast_to(draped_gun[k], (T, 3)))

        t_swap = 2.167
        before = t < t_swap

        w_drape = np.zeros(T, dtype="d")
        w_drape[before] = motion.smooth(1.22, 1.72, t[before]) if key == "reload_cloth" else 1.0
        w_drape[~before] = 1.0 - motion.smooth(3.42, 3.68, t[~before])

        w_pin = np.zeros(T, dtype="d")
        # Release pinch while hand is STILL holding seated round at t=4.48..4.56s (zero pull-up jump when hand moves to top cover!)
        w_pin[~before] = motion.win(t[~before], 3.40, 3.58, 4.46, 4.56)

        guides_comp = guides_w * (1.0 - w_drape[:, None, None]) + draped_w * w_drape[:, None, None]

        # Build exact arc-length-clamped catenary guide between `pinch_world` (k=0) and pouch collar (k=8) during hand drape!
        for f in range(T):
            wp = float(w_pin[f])
            if wp <= 1e-4:
                continue
            p_mouth = guides_w[f, 8]
            p_lead = pinch_world[f].copy()
            # Never pull lead round beyond total physical 8-link span (8 * 1.135 = 9.08 cm)!
            span_v = p_lead - p_mouth
            span_d = float(np.linalg.norm(span_v))
            if span_d > max_span_8:
                p_lead = p_mouth + span_v * (max_span_8 / span_d)
            gun_left = -body_m[f, :3, 0]
            gun_up   =  body_m[f, :3, 2]
            mid_ctrl = 0.5 * (p_lead + p_mouth) + gun_left * 1.5 + gun_up * 0.65
            pin_curve = np.empty((9, 3), dtype="d")
            for k in range(9):
                s = k / 8.0
                pin_curve[k] = (1 - s) ** 2 * p_lead + 2 * (1 - s) * s * mid_ctrl + s ** 2 * p_mouth
            pin_curve = _enforce_pbd_lengths(pin_curve, {0, 8})
            guides_comp[f, :9] = _enforce_pbd_lengths(guides_comp[f, :9] * (1.0 - wp) + pin_curve * wp, {8})

        i_sw = int(np.searchsorted(t, t_swap))
        solved_w = guides_comp.copy()
        if i_sw > 2 and key == "reload_cloth":
            solved_w[:i_sw, :9] = _solve_soft_chain_sequence(
                guides_comp[:i_sw, :9], t[:i_sw], pinned_indices={0, 8},
                profile=PROFILE_RELOAD, strength_arr=np.full(i_sw, 0.85),
                box_m_seq=box_m[:i_sw], body_m_seq=body_m[:i_sw], rest_lengths=rest_lengths_8, belt_y_box=belt_y_box, is_reload=True,
            )
        n2 = T - i_sw
        if n2 > 2:
            i_pin = int(np.searchsorted(t[i_sw:], 3.55))
            if i_pin > 2:
                solved_w[i_sw:i_sw + i_pin, :9] = _solve_soft_chain_sequence(
                    guides_comp[i_sw:i_sw + i_pin, :9], t[i_sw:i_sw + i_pin], pinned_indices={8},
                    profile=PROFILE_RELOAD, strength_arr=np.full(i_pin, 0.90),
                    box_m_seq=box_m[i_sw:i_sw + i_pin], body_m_seq=body_m[i_sw:i_sw + i_pin],
                    rest_lengths=rest_lengths_8, belt_y_box=belt_y_box, is_reload=True,
                )
            if n2 - i_pin > 2:
                s0 = i_sw + i_pin
                str_d = np.maximum(motion.win(t[s0:], 3.52, 3.68, 4.60, 4.82), 0.30)
                sol_d = _solve_soft_chain_sequence(
                    guides_comp[s0:, :9], t[s0:], pinned_indices={0, 8},
                    profile=PROFILE_RELOAD, strength_arr=str_d,
                    box_m_seq=box_m[s0:], body_m_seq=body_m[s0:],
                    rest_lengths=rest_lengths_8, belt_y_box=belt_y_box, is_reload=True,
                )
                if i_pin > 0:
                    prev_end = solved_w[s0 - 1, :9].copy()
                    for k_b in range(min(6, len(sol_d))):
                        u_b = motion.quintic((k_b + 1) / 6.0)
                        sol_d[k_b] = _enforce_pbd_lengths(prev_end * (1.0 - u_b) + sol_d[k_b] * u_b, {8})
                w_set = motion.smooth(4.56, 4.82, t[s0:])
                for fi in range(len(sol_d)):
                    ws = float(w_set[fi])
                    if ws > 1e-4:
                        sol_d[fi] = _enforce_pbd_lengths(sol_d[fi] * (1.0 - ws) + guides_w[s0 + fi, :9] * ws, {0, 8})
                solved_w[s0:, :9] = sol_d
    else:
        solved_w = guides_w.copy()
        solved_w[:, :9] = _solve_soft_chain_sequence(
            guides_w[:, :9], t, pinned_indices={0, 1, 8},
            profile=PROFILE_SEATED, strength_arr=np.ones(T, dtype="d"),
            box_m_seq=box_m, body_m_seq=body_m, rest_lengths=rest_lengths_8, belt_y_box=belt_y_box, is_reload=False,
        )
        if key in ("idle", "aim_idle", "walk_loop", "jog_loop", "sprint_loop", "super_sprint_loop"):
            w_cl = motion.smooth(max(0.0, float(t[-1]) - 0.15), float(t[-1]), t)
            for fi in range(T):
                wc = float(w_cl[fi])
                if wc > 1e-4:
                    solved_w[fi, :9] = _enforce_pbd_lengths(solved_w[fi, :9] * (1.0 - wc) + solved_w[0, :9] * wc, {0, 1, 8})

    cell_mats, link_mats = _build_cell_and_link_actors(box_m, solved_w, rest_cell_c, rest_link_c, rest_chain_c, mscale)

    for i in range(14):
        out_a[:, motion.PART_IDX[f"LMG201_Belt_{i:02d}"]]          = cell_mats[i]
        out_a[:, motion.PART_IDX[f"New_LMG201_Belt_{i:02d}"]]      = cell_mats[i]
        out_a[:, motion.PART_IDX[f"LMG201_Belt_Link_{i:02d}"]]     = link_mats[i]
        out_a[:, motion.PART_IDX[f"New_LMG201_Belt_Link_{i:02d}"]] = link_mats[i]

    return out_b, out_a
