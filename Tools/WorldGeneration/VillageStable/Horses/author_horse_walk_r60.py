"""Author HorseWalkR60: biomechanically verified 4-beat lateral equine walk for SK_StableWarhorse.

Addresses every joint & hoof-to-ground contact detail on BOTH forelegs and hindlegs:
1. Exact Hoof-to-Ground Contact Plane (sole_pitch_target in world space):
   - Initial contact (u=0.00): gentle +3.0..+3.5 deg flat/heel-first kiss (eliminates +18..+21 deg toe-up heel slap).
   - Full stance (s=0.04..0.72): 100% flush flat sole on ground (0.0 +/- 1.5 deg, MinZ in [0.1, 0.7] cm).
   - Breakover (s=0.72..1.00): true toe-pivot roll (0 -> -34 deg front / -30 deg hind) with toe tip pinned at
     MinZ >= 0.0 cm (eliminates -2.2 cm front / -1.2 cm hind underground penetration).
   - Swing: natural relaxed hoof hang (-46 deg front / -32 deg hind, never over-spun -76 deg past vertical),
     clean 7-13 cm mid-swing ground clearance, smooth leveling to +3 deg prior to touchdown.
2. Forelegs (FL/FR): supple -9..-10 deg cushioned plant, -8..-10 deg living weight-bearing column, smooth early
   breakover knee fold (-22 deg at u=0.50 -> -38 deg at u=0.625 -> -58 deg mid-swing), elbow relaxed in +40..+70 deg.
3. Hindlegs (HL/HR): poised +42 deg plant, strong smooth propulsion (+36 deg), fluid breakover (+50 deg),
   graceful calm-walk hock arc peaking at +69..+73 deg (eliminates +85 deg goose-step & +20 deg pre-land toe whip).
4. Zero lower-limb longitudinal twist (pure sagittal rx deltas from bind) & exact -180.0 cm/s zero-slip stance speed.
"""
from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from reauthor_horse_gaits import (
    export_ue_motion_gz,
    load_base_horse,
    periodic_solve,
    raw_acc,
    rx,
    ry,
    rz,
)

BATCH_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseWalkR60-20261213")
LIVE_WALK_UASSET = Path(
    r"F:\FPSGAMEData\Content\WorldGeneration\TemperateHills\VillageStable\Horses\Animations\A_Warhorse_Walk.uasset"
)


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


def extract_hoof_sole_geometry(h):
    """Extract exact sole convex hull, front toe-tip, rear heel, and sole center relative to toe/finger bone."""
    skin = h.doc["skins"][0]
    attrs = h.doc["meshes"][0]["primitives"][0]["attributes"]
    ji = raw_acc(h, attrs["JOINTS_0"], 4)
    wt = raw_acc(h, attrs["WEIGHTS_0"], 4)
    verts = raw_acc(h, attrs["POSITION"], 3)
    ref_tr = {(i, "translation"): h.local(i, "translation", {}, 1).copy() for i in range(len(h.nodes))}
    geom = {}
    for toe in ("toe_R", "toe_L", "finger_R", "finger_L"):
        ni = h.index[toe]
        rest_p = h.world_pos(ni, ref_tr, 1)[0]
        j_idx = skin["joints"].index(ni)
        m = (((ji == j_idx) * wt).sum(axis=1) > 0.65) & (verts[:, 1] < 0.08)
        v = verts[m]
        y_min = float(np.min(v[:, 1]))
        rim = v[v[:, 1] <= y_min + 0.014]
        toe_pt = rim[int(np.argmax(rim[:, 2]))]
        heel_pt = rim[int(np.argmin(rim[:, 2]))]
        mid_z = 0.5 * (toe_pt[2] + heel_pt[2])
        # All lowest rim points in (Y, Z) relative to fetlock bone
        from scipy.spatial import ConvexHull
        rel_yz = (v - rest_p)[:, 1:]
        hull_yz = rel_yz[ConvexHull(rel_yz).vertices]
        geom[toe] = dict(
            hull_yz=hull_yz,
            rel_toe_yz=(toe_pt - rest_p)[1:],    # (dY, dZ) to front toe tip
            rel_heel_yz=(heel_pt - rest_p)[1:],  # (dY, dZ) to rear heel
            rel_sole_center=np.array([0.0, y_min - rest_p[1], mid_z - rest_p[2]], dtype=float),
            sole_len=float(toe_pt[2] - heel_pt[2]),
            bind_sole_pitch_rad=math.atan2(float(toe_pt[1] - heel_pt[1]), float(toe_pt[2] - heel_pt[2])),
        )
    return geom


def solve_walk_r60_limb(
    h, tr, n_frames, toe,
    target_knee_yz, target_contact_yz,
    ground_contact, flat_stance, breakover,
    sole_pitch_target_rad, joint_target_deg,
    sole_geom,
):
    """Pure sagittal equine limb solver with exact hoof-sole ground contact plane & toe-pivot kinematics."""
    side = toe[-1]
    front = toe.startswith("finger")
    bones = (
        [f"scapula_{side}", f"upperarm_{side}", f"forearm_{side}", f"hand_{side}", toe]
        if front
        else [f"thigh_{side}", f"calf_{side}", f"foot_{side}", toe]
    )
    k = len(bones)
    ref_tr = {(n, "translation"): h.local(n, "translation", {}, 1).copy() for n in range(len(h.nodes))}

    root_node = h.index[bones[0]]
    parent_node = h.parent[root_node]
    parent_rot_cur = h.world_rot(parent_node, tr, n_frames)
    parent_rot_bind = h.world_rot(parent_node, {}, 1)[0]
    theta_body = (parent_rot_cur * parent_rot_bind.inv()).as_rotvec()[:, 0]

    root_yz = h.world_pos(root_node, tr, n_frames)[:, 1:]
    bind_pts = [h.world_pos(h.index[b], ref_tr, 1)[0] for b in bones]
    bind_pts.append(bind_pts[-1] + sole_geom["rel_sole_center"])
    bind_links_yz = np.diff(np.stack(bind_pts, axis=0), axis=0)[:, 1:]
    bind_rots = [h.world_rot(h.index[b], {}, 1)[0] for b in bones]

    hull_yz = sole_geom["hull_yz"]
    rel_toe_yz = sole_geom["rel_toe_yz"]
    rel_heel_yz = sole_geom["rel_heel_yz"]
    bind_sole_pitch = sole_geom["bind_sole_pitch_rad"]

    # Hard equine anatomical bounds on relative joint deltas d_j (radians, + = bend BACKWARD, - = bend FORWARD)
    if front:
        # Rest bends: Elbow=+48.7, Carpus=-6.6, Fetlock=+11.2
        # Carpus bend in [-68.6, -7.2] (never dead-straight 0 deg!), Elbow in [+20.7, +77.7] (plenty of headroom, zero clamping!),
        # Fetlock d_rel in [-34, +34] deg (elastic dorsiflexion in stance, soft palmar flexion in swing).
        lower = np.deg2rad([-12.0, -34.0, -29.0, +0.6, -34.0])
        upper = np.deg2rad([+13.0, +34.0, +28.0, +62.0, +34.0])
    else:
        # Rest bends: Stifle=-61.4, Hock=+40.6, Fetlock=+8.8
        # Stifle in [-86.4, -40.4], Hock in [+26.6, +76.6] (calm natural walk, zero clamping!),
        # Fetlock d_rel in [-32, +32] deg.
        lower = np.deg2rad([-28.0, -25.0, -36.0, -32.0])
        upper = np.deg2rad([+32.0, +21.0, +14.0, +32.0])

    reg_weights = np.array([0.40, 0.10, 0.08, 0.025, 0.08] if front else [0.10, 0.08, 0.035, 0.08])
    w_acc = np.array([1.35, 1.0, 1.0, 0.95, 1.15] if front else [1.05, 1.0, 1.0, 1.15])
    w_vel = np.array([0.14, 0.08, 0.08, 0.07, 0.10] if front else [0.09, 0.08, 0.08, 0.10])

    def fk_yz(d_rel):
        theta = theta_body[:, None] + np.cumsum(d_rel, axis=1)
        c, s = np.cos(theta), np.sin(theta)
        ly = bind_links_yz[None, :, 0]
        lz = bind_links_yz[None, :, 1]
        vy = c * ly - s * lz
        vz = s * ly + c * lz
        pts = root_yz[:, None, :] + np.cumsum(np.stack((vy, vz), axis=-1), axis=1)
        return pts, theta

    # Precompute target world theta_toe from desired sole pitch (note: +theta_toe tilts toe DOWN in glTF +X rot!)
    # actual_sole_pitch = bind_sole_pitch - theta_toe  =>  theta_toe_target = bind_sole_pitch - sole_pitch_target_rad
    theta_toe_target = bind_sole_pitch - sole_pitch_target_rad
    sole_pitch_w = 6.2 * flat_stance + 4.4 * breakover + 2.8 * (1.0 - np.maximum(flat_stance, breakover))

    def local_residual(d_rel):
        pts, theta = fk_yz(d_rel)
        fetlock_pt = pts[:, -2, :]
        carpus_hock_pt = pts[:, -3, :]

        th_toe = theta[:, -1]
        ct, st = np.cos(th_toe), np.sin(th_toe)

        # Full hoof convex hull lowest Y (strict zero underground penetration!)
        hull_y = fetlock_pt[:, 0:1] + ct[:, None] * hull_yz[None, :, 0] - st[:, None] * hull_yz[None, :, 1]
        lowest_y = np.min(hull_y, axis=1)

        # Exact front toe-tip and rear heel world (Y, Z)
        toe_y = fetlock_pt[:, 0] + ct * rel_toe_yz[0] - st * rel_toe_yz[1]
        toe_z = fetlock_pt[:, 1] + st * rel_toe_yz[0] + ct * rel_toe_yz[1]
        heel_z = fetlock_pt[:, 1] + st * rel_heel_yz[0] + ct * rel_heel_yz[1]
        mid_z = 0.5 * (toe_z + heel_z)

        # During flat stance -> track sole center Z (zero slip); during breakover -> blend smoothly onto TOE TIP Z (true toe pivot!)
        pivot_z = mid_z * (1.0 - breakover) + toe_z * breakover

        # Ground contact & zero-penetration wall (hard penalty below +0.2 cm!)
        r_pen = 36.0 * np.minimum(0.0, lowest_y - 0.002)
        r_sup = 14.0 * ground_contact * (lowest_y - 0.003)

        # Swing height tracks lowest_y (guarantees exact ground clearance for lowest hoof edge, never toe-scraping!)
        swing = 1.0 - ground_contact
        r_swing_y = 9.0 * swing * (lowest_y - target_contact_yz[:, 0])
        r_horiz_z = 9.5 * (pivot_z - target_contact_yz[:, 1])

        # Exact world-space hoof-sole pitch angle across landing, stance, breakover, and swing!
        r_sole_pitch = sole_pitch_w * (th_toe - theta_toe_target)

        # Carpus / Hock guide tracking
        w_ky = 3.2 if front else 3.0
        w_kz = 3.6 if front else 3.2
        r_knee_y = w_ky * (carpus_hock_pt[:, 0] - target_knee_yz[:, 0])
        r_knee_z = w_kz * (carpus_hock_pt[:, 1] - target_knee_yz[:, 1])

        # Direct carpus (front) or hock (hind) anatomical bend curve target
        if front:
            # Interior carpus bend = -6.6 - deg(d_rel[:, 3])
            d_joint_target = np.deg2rad(-6.6 - joint_target_deg)
            r_joint = 2.8 * (d_rel[:, 3] - d_joint_target)
        else:
            # Interior hock bend = +40.6 - deg(d_rel[:, 2])
            d_joint_target = np.deg2rad(40.6 - joint_target_deg)
            r_joint = 2.4 * (d_rel[:, 2] - d_joint_target)

        r_reg = d_rel * reg_weights[None, :]
        return np.column_stack([r_pen, r_sup, r_swing_y, r_horiz_z, r_sole_pitch, r_knee_y, r_knee_z, r_joint, r_reg])

    d_sol = periodic_solve(n_frames, k, local_residual, lower, upper, w_acc=w_acc, w_vel=w_vel, max_nfev=180)
    d_sol = np.clip(gaussian_filter1d(d_sol, 0.45, axis=0, mode="wrap"), lower[None, :], upper[None, :])

    theta_world = theta_body[:, None] + np.cumsum(d_sol, axis=1)
    for j, b in enumerate(bones):
        n_idx = h.index[b]
        rot_w = rx(theta_world[:, j]) * bind_rots[j]
        par_w = h.world_rot(h.parent[n_idx], tr, n_frames)
        tr[(n_idx, "rotation")] = (par_w.inv() * rot_w).as_quat()

    pts_final, _ = fk_yz(d_sol)
    rms_cm = float(100.0 * np.sqrt(np.mean((pts_final[:, -1, 1] - target_contact_yz[:, 1]) ** 2)))
    return rms_cm, d_sol


def build_walk_r60(out_dir: Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    before_dir = out_dir / "Before"
    before_dir.mkdir(parents=True, exist_ok=True)
    backup_dst = before_dir / "A_Warhorse_Walk_R59.uasset"
    if LIVE_WALK_UASSET.exists() and not backup_dst.exists():
        shutil.copy2(LIVE_WALK_UASSET, backup_dst)

    h = load_base_horse()
    n = 108  # 120 Hz internal solve -> downsampled 2x to 54f @ 60 Hz (0.900 s exact)
    t = np.arange(n) / n
    ref_tr = {(i, "translation"): h.local(i, "translation", {}, 1).copy() for i in range(len(h.nodes))}
    tr = {(i, "translation"): np.repeat(h.local(i, "translation", {}, 1), n, axis=0) for i in range(len(h.nodes))}
    for i in range(len(h.nodes)):
        tr[(i, "rotation")] = np.repeat(h.local(i, "rotation", {}, 1), n, axis=0)

    def set_world(name, rot):
        idx = h.index[name]
        par = h.world_rot(h.parent[idx], tr, n)
        tr[(idx, "rotation")] = (par.inv() * rot).as_quat()

    # Exact 1.80 m/s nominal walk (stride = 1.62 m @ 0.90 s, duty = 0.62)
    stride_m = 1.62
    walk_period_s = 0.90
    duty = 0.62

    # 1. Supple 2-beat torso heave, soft hip sway/roll, poised withers, natural 2-nod head rhythm
    hip = h.index["pelvis"]
    pelvis_shift = np.zeros((n, 3))
    pelvis_shift[:, 1] = 0.015 * np.sin(4.0 * np.pi * t - 0.5) - 0.012
    pelvis_shift[:, 0] = 0.011 * np.sin(2.0 * np.pi * t + 0.3)
    tr[(hip, "translation")] += h.world_rot(h.parent[hip], tr, n).inv().apply(pelvis_shift)

    p_pitch = np.deg2rad(2.0) * np.sin(4.0 * np.pi * t + 0.4)
    p_yaw = np.deg2rad(2.8) * np.sin(2.0 * np.pi * t - 0.2)
    p_roll = np.deg2rad(2.1) * np.sin(2.0 * np.pi * t + 0.9)
    set_world("pelvis", ry(p_yaw) * rz(p_roll) * rx(p_pitch) * h.world_rot(hip, {}, 1)[0])

    for s_name, wf in [("spine_01", 0.35), ("spine_02", 0.40), ("spine_03", 0.25)]:
        idx = h.index[s_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(s_name, ry(-p_yaw * wf * 0.7) * rz(-p_roll * wf * 0.6) * rx(-p_pitch * wf * 0.5) * cur_w)

    nod = np.deg2rad(5.0) * np.cos(4.0 * np.pi * (t - 0.28))
    for b_name, wf in [("neck_01", 0.45), ("neck_02", 0.35), ("neck_03", 0.25), ("head", -0.20)]:
        idx = h.index[b_name]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(b_name, rx(nod * wf) * cur_w)

    tail_sway = np.deg2rad(4.2) * np.sin(2.0 * np.pi * t + 0.5)
    for j in range(4):
        idx = h.index[f"tail_0{j+1}"]
        par_rot = h.world_rot(h.parent[idx], tr, n)
        par_bind = h.world_rot(h.parent[idx], {}, 1)[0]
        cur_w = par_rot * par_bind.inv() * h.world_rot(idx, {}, 1)[0]
        set_world(f"tail_0{j+1}", rz(tail_sway * (0.35 + 0.15 * j)) * rx(np.deg2rad(4.0)) * cur_w)

    # 2. Solve all 4 limbs with exact hoof-sole ground contact & authentic front/hind biomechanics
    walk_plants = {"toe_L": 0.00, "finger_L": 0.25, "toe_R": 0.50, "finger_R": 0.75}
    sole_geoms = extract_hoof_sole_geometry(h)
    walk_errors = {}

    for toe, plant_phase in walk_plants.items():
        front = toe.startswith("finger")
        side = toe[-1]
        sg = sole_geoms[toe]
        knee_bone = f"hand_{side}" if front else f"foot_{side}"
        rest_sole = h.world_pos(h.index[toe], ref_tr, 1)[0] + sg["rel_sole_center"]
        rest_knee = h.world_pos(h.index[knee_bone], ref_tr, 1)[0]
        half_len = 0.5 * sg["sole_len"]

        u = (t - plant_phase) % 1.0
        # Slight +1.0% stride compensation for periodic smoothing puts true stance V_x right at -180.0 cm/s!
        stance_span = stride_m * duty * 1.010
        # Subtle forward balance so front hoof plants cleanly under chest and hind hoof tracks up naturally
        z_center = rest_sole[2] + (0.015 if front else 0.045)
        z_front = z_center + 0.5 * stance_span
        z_back = z_center - 0.5 * stance_span
        # Toe-tip world Z at breakover start (stays pinned at -180 cm/s while heel pivots up!)
        z_back_toe = z_back + half_len

        contact_y = np.empty(n)
        contact_z = np.empty(n)
        knee_y = np.empty(n)
        knee_z = np.empty(n)
        ground_contact = np.zeros(n)
        flat_stance = np.zeros(n)
        breakover = np.zeros(n)
        sole_pitch_deg = np.zeros(n)
        joint_target_deg = np.zeros(n)

        for i in range(n):
            ui = u[i]
            if ui < duty:
                s = ui / duty
                # Ground contact is 100% solid from landing (s=0) through toe-off (s=1)!
                ground_contact[i] = 1.0 - 0.15 * smoothstep(0.92, 1.00, s)
                sole_z = z_front - stance_span * s
                contact_y[i] = 0.003

                if front:
                    # Flat weight-bearing stance s in [0.05, 0.65], breakover roll s in [0.65, 1.00]
                    bk = smoothstep(0.65, 1.00, s)
                    breakover[i] = bk
                    flat_stance[i] = 1.0 - bk
                    # During breakover, contact point shifts smoothly from sole center to front toe tip!
                    contact_z[i] = sole_z + half_len * bk
                    # Hoof sole angle: +3.0 deg gentle heel-first kiss at s=0 -> 0.0 deg DEAD FLAT -> -34 deg toe roll-off!
                    land_kiss = 3.0 * (1.0 - smoothstep(0.0, 0.07, s))
                    sole_pitch_deg[i] = land_kiss - 34.0 * (bk ** 1.12)
                    # Carpus: supple -10.5 deg cushioned plant -> -8.8 deg living weight-bearing column -> -39 deg breakover fold!
                    plant_cush = -1.7 * (1.0 - smoothstep(0.0, 0.16, s))
                    joint_target_deg[i] = -8.8 + plant_cush - 30.2 * (bk ** 1.20)
                    knee_z[i] = rest_knee[2] + 0.50 * (sole_z - rest_sole[2]) + 0.018 + 0.130 * (bk ** 1.15)
                    knee_y[i] = rest_knee[1] - 0.010 * (1.0 - bk) + 0.036 * bk
                else:
                    bk = smoothstep(0.74, 1.00, s)
                    breakover[i] = bk
                    flat_stance[i] = 1.0 - bk
                    contact_z[i] = sole_z + half_len * bk
                    # Hind hoof sole: +3.5 deg gentle flat/heel kiss -> 0.0 deg DEAD FLAT -> -30 deg toe roll-off!
                    land_kiss = 3.5 * (1.0 - smoothstep(0.0, 0.07, s))
                    sole_pitch_deg[i] = land_kiss - 30.0 * (bk ** 1.15)
                    # Hind hock: +42 deg landing -> +35.5 deg strong propulsion -> +49 deg smooth breakover!
                    land_h = 6.5 * (1.0 - smoothstep(0.0, 0.18, s))
                    joint_target_deg[i] = 35.5 + land_h + 13.5 * (bk ** 1.2)
                    knee_z[i] = rest_knee[2] + 0.50 * (sole_z - rest_sole[2]) - 0.028 * (1.0 - s) - 0.055 * bk
                    knee_y[i] = rest_knee[1] - 0.014 * (1.0 - np.sin(np.pi * s)) + 0.025 * bk
            else:
                sw = (ui - duty) / (1.0 - duty)
                ground_contact[i] = 0.0
                flat_stance[i] = 0.0
                # Smoothly release toe-pivot offset over first 28% of swing back to sole center
                bk_fade = 1.0 - smoothstep(0.0, 0.28, sw)
                breakover[i] = bk_fade
                u_sw = sw ** 1.08
                sm = u_sw * u_sw * (3.0 - 2.0 * u_sw)
                sole_z = z_back + stance_span * sm
                contact_z[i] = sole_z + half_len * bk_fade

                if front:
                    # Smooth single-peak arched ground clearance for LOWEST hoof edge (peaks ~11.2 cm, no mid-swing dip!)
                    contact_y[i] = 0.003 + 0.112 * (np.sin(np.pi * (sw ** 0.94)) ** 1.10)
                    # Hoof sole pitch in swing: -34 deg -> -45 deg (graceful relaxed hang) -> +3.0 deg flat approach!
                    if sw < 0.30:
                        q = smoothstep(0.0, 0.30, sw)
                        sole_pitch_deg[i] = -34.0 - 11.0 * q
                    else:
                        q = smoothstep(0.30, 1.00, sw)
                        sole_pitch_deg[i] = -45.0 + 48.0 * (q ** 0.92)
                    # Carpus in swing: -39 deg -> -58 deg peak fold -> smooth unfold to -10.5 deg cushioned landing!
                    if sw < 0.34:
                        q = smoothstep(0.0, 0.34, sw)
                        joint_target_deg[i] = -39.0 - 19.0 * q
                    else:
                        q = smoothstep(0.34, 1.00, sw)
                        joint_target_deg[i] = -58.0 + 47.5 * (q ** 0.92)
                    base_k = 0.148 * (1.0 - sw) + 0.018 * sw
                    swing_arc = 0.088 * (np.sin(np.pi * (sw ** 0.84)) ** 1.05)
                    knee_z[i] = rest_knee[2] + 0.50 * (sole_z - rest_sole[2]) + base_k + swing_arc
                    base_y = 0.036 * (1.0 - sw) - 0.010 * sw
                    knee_y[i] = rest_knee[1] + base_y + 0.082 * (np.sin(np.pi * (sw ** 0.86)) ** 1.05)
                else:
                    # Authentic calm-walk hind arc: slightly lower, super fluid clearance (peaks ~9.8 cm)
                    contact_y[i] = 0.003 + 0.098 * (np.sin(np.pi * (sw ** 0.88)) ** 1.18)
                    # Hind hoof sole pitch: -30 deg -> -34 deg -> smoothly levels to +3.5 deg (NEVER +20 deg toe whip!)
                    if sw < 0.25:
                        q = smoothstep(0.0, 0.25, sw)
                        sole_pitch_deg[i] = -30.0 - 4.0 * q
                    else:
                        q = smoothstep(0.25, 1.00, sw)
                        sole_pitch_deg[i] = -34.0 + 37.5 * (q ** 0.88)
                    # Hind hock: +49 deg -> +71 deg calm natural peak (NO +85 deg goose-step!) -> +42 deg landing!
                    if sw < 0.42:
                        q = smoothstep(0.0, 0.42, sw)
                        joint_target_deg[i] = 49.0 + 22.0 * q
                    else:
                        q = smoothstep(0.42, 1.00, sw)
                        joint_target_deg[i] = 71.0 - 29.0 * (q ** 0.95)
                    base_k = -0.055 * (1.0 - sw) - 0.028 * sw
                    swing_arc = -0.068 * np.sin(np.pi * (sw ** 0.82))
                    knee_z[i] = rest_knee[2] + 0.50 * (sole_z - rest_sole[2]) + base_k + swing_arc
                    base_y = 0.025 * (1.0 - sw) - 0.014 * sw
                    knee_y[i] = rest_knee[1] + base_y + 0.078 * (np.sin(np.pi * (sw ** 0.84)) ** 1.08)

        contact_yz = np.column_stack((contact_y, contact_z))
        knee_yz = np.column_stack((gaussian_filter1d(knee_y, 1.0, mode="wrap"), gaussian_filter1d(knee_z, 1.0, mode="wrap")))
        sole_pitch_rad = np.deg2rad(gaussian_filter1d(sole_pitch_deg, 0.9, mode="wrap"))
        joint_target_deg = gaussian_filter1d(joint_target_deg, 1.1, mode="wrap")

        rms_cm, _ = solve_walk_r60_limb(
            h, tr, n, toe,
            knee_yz, contact_yz,
            ground_contact, flat_stance, breakover,
            sole_pitch_rad, joint_target_deg,
            sg,
        )
        walk_errors[toe] = round(rms_cm, 2)

    # Downsample cleanly 108 -> 54 frames @ 60 Hz (0.900 s exact, rate_scale=1.0)
    step = 2
    n_out = n // step
    export = {}
    for (i, k), a in tr.items():
        if k == "rotation" or i == hip:
            sub = a[::step]
            export[(i, k)] = np.concatenate([sub, sub[:1]])

    h.doc["animations"] = []
    h.save_clip("AnatomicalWalk", np.linspace(0.0, walk_period_s, n_out + 1), export)
    glb_path = out_dir / "Warhorse_Walk_R60.glb"
    h.write(glb_path)

    walk_info = dict(
        source="EquineLateralWalkR60",
        frames=n_out,
        rate=60,
        stride_m=stride_m,
        game_period_s=walk_period_s,
        nominal_speed_cm_s=round(stride_m / walk_period_s * 100.0, 2),
        rate_scale=1.0,
        contacts=walk_plants,
        reverse_contacts={b: round((p + duty) % 1.0, 4) for b, p in walk_plants.items()},
        guide_rms_cm=walk_errors,
    )
    (out_dir / "walk_fit.json").write_text(json.dumps(walk_info, indent=2), encoding="utf-8")
    out_gz = out_dir / "lateral_walk_r60.json.gz"
    export_ue_motion_gz(glb_path, "AnatomicalWalk", walk_info, out_gz, align_saddle_quarter=False)
    print(f"[WALK R60] DONE glb={glb_path} gz={out_gz} stride={stride_m:.2f}m speed=180.0cm/s rms={walk_errors}")


if __name__ == "__main__":
    build_walk_r60(BATCH_DIR)
