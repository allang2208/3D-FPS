"""Author V21 3P warhammer 3-hit combo & confirmed-hit recoveries directly on top of the pre-modification mocap baseline.

Baseline assets preserved (100% real Paragon Kwang mocap strike poses & fitted two-hand grips, zero synthetic pose replacement):
  - Jason:   J_Hammer_Natural_Slash1 (V17), J_Hammer_Natural_Slash2 (V17), J_Hammer_Aligned_Slash3 (V18), Idle: J_Hammer_Idle (V16)
  - Kaitlin: KGrip_548af5a2b51b96d2_Warhammer_FullBody_Slash1, KGrip_15ca303c1c2d1702_Warhammer_FullBody_Slash2,
             KGrip_442b5debaf8bade6_Warhammer_FullBody_Slash3, Idle: K_Hammer_Idle
"""
import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation as R

STAGE = Path('F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V21_FromBaseline')
FPS = 120
SWING = 1.75
CONTACT = 0.97
RECOVER = 0.80
N_SWING = round(SWING * FPS) + 1      # 211 frames (0.0000 .. 1.7500s)
N_RECOVER = round(RECOVER * FPS) + 1  # 97 frames (0.0000 .. 0.8000s)


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def mul(a, b):
    ax, ay, az, aw = a[0], a[1], a[2], a[3]
    bx, by, bz, bw = b[0], b[1], b[2], b[3]
    q = np.array([
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    ], dtype=np.float64)
    return q / max(float(np.linalg.norm(q)), 1e-12)


def qinv(q):
    return np.array([-q[0], -q[1], -q[2], q[3]], dtype=np.float64)


def rot(q, v):
    qv = q[:3]
    uv = np.cross(qv, v)
    uuv = np.cross(qv, uv)
    return v + 2.0 * (q[3] * uv + uuv)


def compose(a, b):
    return np.r_[a[:3] + rot(a[3:7], b[:3]), mul(a[3:7], b[3:7])]


def inverse(a):
    qi = qinv(a[3:7])
    return np.r_[rot(qi, -a[:3]), qi]


def between(a, b):
    a, b = unit(a), unit(b)
    dot = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if dot < -0.99999:
        axis = np.cross(a, [1.0, 0.0, 0.0])
        if np.linalg.norm(axis) < 0.01:
            axis = np.cross(a, [0.0, 1.0, 0.0])
        return np.r_[unit(axis), 0.0]
    return unit(np.r_[np.cross(a, b), 1.0 + dot])


def build_fast_chain(ix, parents):
    target_names = [
        'pelvis', 'head',
        'upperarm_r', 'lowerarm_r', 'hand_r', 'lowerarm_twist_01_r', 'lowerarm_twist_02_r',
        'upperarm_l', 'lowerarm_l', 'hand_l', 'lowerarm_twist_01_l', 'lowerarm_twist_02_l',
    ]
    needed = set()
    for n in target_names:
        if n in ix:
            cur = ix[n]
            while cur >= 0 and cur not in needed:
                needed.add(cur)
                cur = parents[cur]
    return sorted(needed)


def fk_subset(local, parents, chain):
    w = {}
    for i in chain:
        p = parents[i]
        li = local[i]
        if p < 0:
            w[i] = li.copy()
        else:
            wp = w[p]
            pos = wp[:3] + rot(wp[3:7], li[:3] * wp[7:])
            q = mul(wp[3:7], li[3:7])
            sc = wp[7:] * li[7:]
            w[i] = np.r_[pos, q, sc]
    return w


def slerp_quat(q0, q1, u):
    u = float(np.clip(u, 0.0, 1.0))
    if u <= 1e-7:
        return np.asarray(q0, dtype=np.float64).copy()
    if u >= 1.0 - 1e-7:
        return np.asarray(q1, dtype=np.float64).copy()
    q0 = np.asarray(q0, dtype=np.float64)
    q1 = np.asarray(q1, dtype=np.float64)
    if np.dot(q0, q1) < 0.0:
        q1 = -q1
    d = float(np.clip(np.dot(q0, q1), -1.0, 1.0))
    if d > 0.99995:
        return unit((1.0 - u) * q0 + u * q1)
    th = math.acos(d)
    st = math.sin(th)
    return unit((math.sin((1.0 - u) * th) / st) * q0 + (math.sin(u * th) / st) * q1)


def slerp_quats_batch(q0, q1, u):
    u = float(np.clip(u, 0.0, 1.0))
    if u <= 1e-7:
        return q0.copy()
    if u >= 1.0 - 1e-7:
        return q1.copy()
    q1c = q1.copy()
    flip = np.sum(q0 * q1c, axis=1) < 0.0
    q1c[flip] *= -1.0
    dots = np.clip(np.sum(q0 * q1c, axis=1), -1.0, 1.0)
    out = np.empty_like(q0)
    lin = dots > 0.99995
    if np.any(lin):
        m = (1.0 - u) * q0[lin] + u * q1c[lin]
        out[lin] = m / np.linalg.norm(m, axis=1, keepdims=True)
    rem = ~lin
    if np.any(rem):
        theta = np.arccos(dots[rem])
        sin_t = np.sin(theta)
        w0 = np.sin((1.0 - u) * theta) / sin_t
        w1 = np.sin(u * theta) / sin_t
        m = w0[:, None] * q0[rem] + w1[:, None] * q1c[rem]
        out[rem] = m / np.linalg.norm(m, axis=1, keepdims=True)
    return out


def stabilize_sequence(frames, ref_frame=None):
    a = np.asarray(frames, dtype=np.float64).copy()
    if ref_frame is not None:
        flip0 = np.sum(ref_frame[:, 3:7] * a[0, :, 3:7], axis=1) < 0.0
        a[0, flip0, 3:7] *= -1.0
    for i in range(1, len(a)):
        flip = np.sum(a[i - 1, :, 3:7] * a[i, :, 3:7], axis=1) < 0.0
        a[i, flip, 3:7] *= -1.0
    return a


def hseg(u, m0, m1):
    u = float(np.clip(u, 0.0, 1.0))
    return (u**3 - 2.0 * u**2 + u) * m0 + (-2.0 * u**3 + 3.0 * u**2) + (u**3 - u**2) * m1


def hermite_knots(knots, t):
    if t <= knots[0][0]:
        return float(knots[0][1])
    for (t0, y0, s0), (t1, y1, s1) in zip(knots, knots[1:]):
        if t <= t1:
            dt = t1 - t0
            u = (t - t0) / max(dt, 1e-9)
            return (
                (2.0 * u**3 - 3.0 * u**2 + 1.0) * y0
                + (u**3 - 2.0 * u**2 + u) * dt * s0
                + (-2.0 * u**3 + 3.0 * u**2) * y1
                + (u**3 - u**2) * dt * s1
            )
    return float(knots[-1][1])


def write_world_rot_sub(local, w, parents, idx, q):
    p = parents[idx]
    local[idx, 3:7] = mul(qinv(w[p][3:7]), q) if p >= 0 else q


def calibrate_anatomical_elbow_dirs(bent_frame, ix, parents, chain):
    w = fk_subset(bent_frame, parents, chain)
    dirs = {}
    for s in ('r', 'l'):
        a, b, c = [ix[n + '_' + s] for n in ('upperarm', 'lowerarm', 'hand')]
        ray = unit(w[c][:3] - w[a][:3])
        eb = w[b][:3] - w[a][:3]
        perp = unit(eb - ray * np.dot(eb, ray))
        dirs[s] = rot(qinv(w[a][3:7]), perp)
    return dirs


def solve_arm_swing_and_measure_twist(local, ix, parents, chain, side, goal, elbow_dirs_local, explicit_bend=None):
    """Step 1 of two-pass arm fit: swings upperarm & lowerarm to reach goal[:3] and returns raw residual twist angle in (-pi, pi)."""
    a, b, c = [ix[n + '_' + side] for n in ('upperarm', 'lowerarm', 'hand')]
    w = fk_subset(local, parents, chain)
    shoulder = w[a][:3]
    l1 = float(np.linalg.norm(w[b][:3] - shoulder))
    l2 = float(np.linalg.norm(w[c][:3] - w[b][:3]))
    ray_vec = goal[:3] - shoulder
    reach = float(np.linalg.norm(ray_vec))
    reach_clamped = float(np.clip(reach, abs(l1 - l2) + 1e-4, l1 + l2 - 1e-4))
    ray = ray_vec / max(reach, 1e-9)
    if abs(reach - reach_clamped) > 1e-7:
        goal = goal.copy()
        goal[:3] = shoulder + ray * reach_clamped
        reach = reach_clamped

    if explicit_bend is not None:
        bend = unit(explicit_bend - ray * np.dot(explicit_bend, ray))
    else:
        elbow_rel = w[b][:3] - shoulder
        perp_geom = elbow_rel - ray * np.dot(elbow_rel, ray)
        geom_len = float(np.linalg.norm(perp_geom))
        if geom_len >= 0.25:
            bend = perp_geom / geom_len
        else:
            anat_world = rot(w[a][3:7], elbow_dirs_local[side])
            bend = unit(anat_world - ray * np.dot(anat_world, ray))

    along = (l1 * l1 - l2 * l2 + reach * reach) / (2.0 * reach)
    elbow = shoulder + ray * along + bend * math.sqrt(max(0.0, l1 * l1 - along * along))

    write_world_rot_sub(local, w, parents, a, mul(between(w[b][:3] - shoulder, elbow - shoulder), w[a][3:7]))
    w = fk_subset(local, parents, chain)
    write_world_rot_sub(local, w, parents, b, mul(between(w[c][:3] - w[b][:3], goal[:3] - w[b][:3]), w[b][3:7]))
    w = fk_subset(local, parents, chain)

    axis = unit(goal[:3] - w[b][:3])
    diff = mul(goal[3:7], qinv(w[c][3:7]))
    if diff[3] < 0.0:
        diff = -diff
    angle = (2.0 * math.atan2(np.dot(diff[:3], axis), diff[3]) + math.pi) % (2.0 * math.pi) - math.pi
    return angle, axis, l2, goal


def apply_forearm_twist_and_hand(local, ix, parents, chain, side, angle_clean, axis, l2, goal):
    """Step 2 of two-pass arm fit: applies unwrapped zero-endpoint twist angle_clean to lowerarm & twist helpers, then locks hand."""
    b, c = ix['lowerarm_' + side], ix['hand_' + side]
    w = fk_subset(local, parents, chain)
    tw = angle_clean * 0.70
    rot_tw = R.from_rotvec(axis * tw).as_quat()
    write_world_rot_sub(local, w, parents, b, mul(rot_tw, w[b][3:7]))
    after = fk_subset(local, parents, chain)
    write_world_rot_sub(local, after, parents, c, goal[3:7])

    for stem in ('lowerarm_twist_01_' + side, 'lowerarm_twist_02_' + side):
        if stem in ix:
            j = ix[stem]
            station = float(np.clip(np.linalg.norm(w[j][:3] - w[b][:3]) / max(l2, 1e-6), 0.0, 1.0))
            desired = mul(R.from_rotvec(axis * tw * station).as_quat(), w[j][3:7])
            write_world_rot_sub(local, fk_subset(local, parents, chain), parents, j, desired)


def fit_arm_single(local, ix, parents, chain, side, goal, elbow_dirs_local):
    angle, axis, l2, goal_c = solve_arm_swing_and_measure_twist(local, ix, parents, chain, side, goal, elbow_dirs_local)
    apply_forearm_twist_and_hand(local, ix, parents, chain, side, angle, axis, l2, goal_c)


def repair_single_frame_elbow_glitch(frames, glitch_fi, ix, parents, chain, elbow_dirs_local, side='r'):
    out_seq = frames.copy()
    w_orig = fk_subset(out_seq[glitch_fi], parents, chain)
    goal = w_orig[ix['hand_' + side]][:7].copy()

    seed = out_seq[glitch_fi].copy()
    arm_stems = [f'{st}_{side}' for st in ('upperarm', 'lowerarm', 'hand', 'lowerarm_twist_01', 'lowerarm_twist_02')]
    arm_idxs = [ix[n] for n in arm_stems if n in ix]
    seed[arm_idxs, 3:7] = slerp_quats_batch(out_seq[glitch_fi - 1][arm_idxs, 3:7], out_seq[glitch_fi + 1][arm_idxs, 3:7], 0.5)

    fit_arm_single(seed, ix, parents, chain, side, goal, elbow_dirs_local)
    out_seq[glitch_fi] = seed
    return stabilize_sequence(out_seq, frames[0])


def sample_mocap(frames, f_idx, ix, parents, chain, elbow_dirs_local):
    n = len(frames)
    f_clamped = float(np.clip(f_idx, 0.0, n - 1.0))
    i0 = int(math.floor(f_clamped))
    i1 = min(i0 + 1, n - 1)
    alpha = f_clamped - i0
    if alpha <= 1e-7 or i0 == i1:
        return frames[i0].copy()

    f0, f1 = frames[i0], frames[i1]
    out = f0.copy()
    out[:, :3] = (1.0 - alpha) * f0[:, :3] + alpha * f1[:, :3]
    out[:, 3:7] = slerp_quats_batch(f0[:, 3:7], f1[:, 3:7], alpha)
    out[:, 7:] = (1.0 - alpha) * f0[:, 7:] + alpha * f1[:, 7:]

    w0 = fk_subset(f0, parents, chain)
    w1 = fk_subset(f1, parents, chain)
    rel0 = compose(inverse(w0[ix['hand_r']][:7]), w0[ix['hand_l']][:7])
    rel1 = compose(inverse(w1[ix['hand_r']][:7]), w1[ix['hand_l']][:7])
    sep = (1.0 - alpha) * np.linalg.norm(rel0[:3]) + alpha * np.linalg.norm(rel1[:3])
    rel_pos = unit((1.0 - alpha) * rel0[:3] + alpha * rel1[:3]) * sep
    rel_rot = slerp_quat(rel0[3:7], rel1[3:7], alpha)
    rel = np.r_[rel_pos, rel_rot]

    w = fk_subset(out, parents, chain)
    goal_l = compose(w[ix['hand_r']][:7], rel)
    sh_l = w[ix['upperarm_l']][:3]
    l_max = (np.linalg.norm(w[ix['lowerarm_l']][:3] - sh_l) + np.linalg.norm(w[ix['hand_l']][:3] - w[ix['lowerarm_l']][:3])) * 0.9999
    if np.linalg.norm(goal_l[:3] - sh_l) <= l_max:
        fit_arm_single(out, ix, parents, chain, 'l', goal_l, elbow_dirs_local)
    return out


def make_upper_mask(names, parents):
    ix = {n: i for i, n in enumerate(names)}
    arm_roots = {ix[n] for n in ('clavicle_l', 'clavicle_r') if n in ix}
    mask = np.zeros(len(names), dtype=bool)
    for i in range(len(names)):
        cur = i
        while cur >= 0:
            if cur in arm_roots:
                mask[i] = True
                break
            cur = parents[cur]
    return mask


def endpoint_pole(w, ix, s, elbow_dirs_local):
    a, b, c = [ix[n + '_' + s] for n in ('upperarm', 'lowerarm', 'hand')]
    ray = unit(w[c][:3] - w[a][:3])
    eb = w[b][:3] - w[a][:3]
    perp = eb - ray * np.dot(eb, ray)
    if np.linalg.norm(perp) >= 0.25:
        return ray, unit(perp)
    anat = rot(w[a][3:7], elbow_dirs_local[s])
    return ray, unit(anat - ray * np.dot(anat, ray))


def blend_segment(pose_a, pose_b, u_arms, u_bodies, clearance_cm, ix, parents, chain, elbow_dirs_local, arm_mask):
    """Blend an entire transition segment [u=0 .. u=1] with parallel-transported elbow poles & unwrapped zero-endpoint twist."""
    wa = fk_subset(pose_a, parents, chain)
    wb = fk_subset(pose_b, parents, chain)
    hr_a, hl_a = wa[ix['hand_r']][:7], wa[ix['hand_l']][:7]
    hr_b, hl_b = wb[ix['hand_r']][:7], wb[ix['hand_l']][:7]
    rel_a = compose(inverse(hr_a), hl_a)
    rel_b = compose(inverse(hr_b), hl_b)
    poles_end = {s: (endpoint_pole(wa, ix, s, elbow_dirs_local), endpoint_pole(wb, ix, s, elbow_dirs_local)) for s in ('r', 'l')}

    count = len(u_arms)
    pre_frames = []
    rays_seq = {'r': [], 'l': []}
    goals_seq = {'r': [], 'l': []}

    for k, (ua, ub) in enumerate(zip(u_arms, u_bodies)):
        ua = float(np.clip(ua, 0.0, 1.0))
        ub = float(np.clip(ub, 0.0, 1.0))
        if ua <= 1e-7 and ub <= 1e-7:
            pre_frames.append(('exact_a', pose_a.copy()))
            for s in ('r', 'l'):
                rays_seq[s].append(poles_end[s][0][0].copy())
                goals_seq[s].append(wa[ix['hand_' + s]][:7].copy())
            continue
        if ua >= 1.0 - 1e-7 and ub >= 1.0 - 1e-7:
            pre_frames.append(('exact_b', pose_b.copy()))
            for s in ('r', 'l'):
                rays_seq[s].append(poles_end[s][1][0].copy())
                goals_seq[s].append(wb[ix['hand_' + s]][:7].copy())
            continue

        out = pose_a.copy()
        for mask_sel, u in ((~arm_mask, ub), (arm_mask, ua)):
            idxs = np.where(mask_sel)[0]
            out[idxs, :3] = (1.0 - u) * pose_a[idxs, :3] + u * pose_b[idxs, :3]
            out[idxs, 3:7] = slerp_quats_batch(pose_a[idxs, 3:7], pose_b[idxs, 3:7], u)
            out[idxs, 7:] = (1.0 - u) * pose_a[idxs, 7:] + u * pose_b[idxs, 7:]

        w = fk_subset(out, parents, chain)
        bow = (math.sin(math.pi * ua) ** 1.25) * np.asarray(clearance_cm, dtype=np.float64)
        goal_r_pos = (1.0 - ua) * hr_a[:3] + ua * hr_b[:3] + bow
        goal_r_rot = w[ix['hand_r']][3:7].copy()
        goal_r = np.r_[goal_r_pos, goal_r_rot]

        sep = (1.0 - ua) * np.linalg.norm(rel_a[:3]) + ua * np.linalg.norm(rel_b[:3])
        rel_dir = unit((1.0 - ua) * rel_a[:3] + ua * rel_b[:3])
        rel_rot = slerp_quat(rel_a[3:7], rel_b[3:7], ua)
        goal_l = compose(goal_r, np.r_[rel_dir * sep, rel_rot])

        goals = {'r': goal_r, 'l': goal_l}
        shoulders = {s: w[ix['upperarm_' + s]][:3] for s in ('r', 'l')}
        limits = {}
        for s in ('r', 'l'):
            u_i, l_i, h_i = ix['upperarm_' + s], ix['lowerarm_' + s], ix['hand_' + s]
            tot = np.linalg.norm(w[l_i][:3] - w[u_i][:3]) + np.linalg.norm(w[h_i][:3] - w[l_i][:3])
            ra = np.linalg.norm(wa[h_i][:3] - wa[u_i][:3])
            rb = np.linalg.norm(wb[h_i][:3] - wb[u_i][:3])
            end_reach = (1.0 - ua) * ra + ua * rb
            mid_soft_cap = tot * (0.99995 - 0.018 * math.sin(math.pi * ua))
            limits[s] = min(mid_soft_cap, max(tot * 0.965, end_reach + 0.002))

        shift = np.zeros(3, dtype=np.float64)
        for _ in range(40):
            moved = False
            for s in ('r', 'l'):
                v = goals[s][:3] + shift - shoulders[s]
                d = float(np.linalg.norm(v))
                if d > limits[s]:
                    shift -= v * (1.0 - limits[s] / d)
                    moved = True
            if not moved:
                break

        pre_frames.append(('blend', out))
        for s in ('r', 'l'):
            g = goals[s].copy()
            g[:3] += shift
            rays_seq[s].append(unit(g[:3] - shoulders[s]))
            goals_seq[s].append(g)

    # Incremental frame-to-frame parallel transport (~1.5 deg/step -> zero antipodal singularity!) + smooth holonomy closure
    u_arr = np.asarray(u_arms, dtype=np.float64)
    smooth_u = u_arr * u_arr * (3.0 - 2.0 * u_arr)
    poles_seq = {'r': [], 'l': []}
    for s in ('r', 'l'):
        (ray_prev, p_cur), (ray_b, p_b) = poles_end[s]
        transported = []
        for r_k in rays_seq[s]:
            p_cur = rot(between(ray_prev, r_k), p_cur)
            p_cur = unit(p_cur - r_k * np.dot(p_cur, r_k))
            transported.append(p_cur)
            ray_prev = r_k
        p_end_t = rot(between(ray_prev, ray_b), p_cur)
        p_end_t = unit(p_end_t - ray_b * np.dot(p_end_t, ray_b))
        holonomy = math.atan2(np.dot(ray_b, np.cross(p_end_t, p_b)), float(np.clip(np.dot(p_end_t, p_b), -1.0, 1.0)))
        for k, (r_k, p_k) in enumerate(zip(rays_seq[s], transported)):
            poles_seq[s].append(rot(R.from_rotvec(r_k * (smooth_u[k] * holonomy)).as_quat(), p_k))

    staged = []
    raw_angles = {'r': np.zeros(count), 'l': np.zeros(count)}
    for k, (tag, out) in enumerate(pre_frames):
        if tag != 'blend':
            staged.append((tag, out, None))
            continue
        info = {}
        for s in ('r', 'l'):
            ang, axis, l2, gc = solve_arm_swing_and_measure_twist(
                out, ix, parents, chain, s, goals_seq[s][k], elbow_dirs_local, explicit_bend=poles_seq[s][k]
            )
            raw_angles[s][k] = ang
            info[s] = (axis, l2, gc)
        staged.append(('blend', out, info))

    # Unwrap residual twist angles across the entire segment and remove any net 2*pi*N winding smoothly!
    clean_angles = {}
    u_arr = np.asarray(u_arms, dtype=np.float64)
    smooth_u = u_arr * u_arr * (3.0 - 2.0 * u_arr)
    for s in ('r', 'l'):
        unwrapped = np.unwrap(raw_angles[s])
        # Anchor start to 0.0 and remove any net 2*pi*N winding at u->1
        unwrapped -= 2.0 * math.pi * round(unwrapped[0] / (2.0 * math.pi))
        winding = round(unwrapped[-1] / (2.0 * math.pi))
        clean_angles[s] = unwrapped - (2.0 * math.pi * winding) * smooth_u

    result = []
    for k, (tag, pose, info) in enumerate(staged):
        if tag != 'blend':
            result.append(pose)
            continue
        for s in ('r', 'l'):
            axis, l2, gc = info[s]
            apply_forearm_twist_and_hand(pose, ix, parents, chain, s, float(clean_angles[s][k]), axis, l2, gc)
        result.append(pose)
    return result


def apply_hit_shudder(local, ix, parents, chain, elbow_dirs_local, t_sec, hit_stop_sec, strength):
    if t_sec <= 1e-6 or t_sec >= hit_stop_sec + 0.06:
        return local
    env = math.sin(2.0 * math.pi * 26.0 * t_sec) * math.exp(-t_sec / 0.042) * (1.0 - np.clip(t_sec / (hit_stop_sec + 0.06), 0.0, 1.0))
    if abs(env) < 1e-5:
        return local
    out = local.copy()
    w = fk_subset(out, parents, chain)
    hr = w[ix['hand_r']][:7].copy()
    hl = w[ix['hand_l']][:7].copy()
    rel = compose(inverse(hr), hl)
    delta_pos = np.array([0.0, -1.35 * strength * env, 0.55 * strength * env])
    delta_rot = R.from_euler('x', math.radians(-1.6 * strength * env)).as_quat()
    goal_r = np.r_[hr[:3] + delta_pos, mul(delta_rot, hr[3:7])]
    goal_l = compose(goal_r, rel)
    shoulders = {s: w[ix['upperarm_' + s]][:3] for s in ('r', 'l')}
    for s, g in (('r', goal_r), ('l', goal_l)):
        u_i, l_i, h_i = ix['upperarm_' + s], ix['lowerarm_' + s], ix['hand_' + s]
        tot = np.linalg.norm(w[l_i][:3] - w[u_i][:3]) + np.linalg.norm(w[h_i][:3] - w[l_i][:3])
        v = g[:3] - shoulders[s]
        if np.linalg.norm(v) > tot * 0.999:
            g[:3] = shoulders[s] + unit(v) * (tot * 0.999)
        fit_arm_single(out, ix, parents, chain, s, g, elbow_dirs_local)
    return out


def compute_hip_curves(frames, idle_frame, ix, parents, chain):
    idle_hip = R.from_quat(fk_subset(idle_frame, parents, chain)[ix['pelvis']][3:7])
    hips = [R.from_quat(fk_subset(f, parents, chain)[ix['pelvis']][3:7]) for f in frames]
    effort = np.asarray([(q * idle_hip.inv()).as_rotvec() for q in hips]) * 0.18
    effort = np.clip(effort, -np.radians([3.0, 2.0, 7.0]), np.radians([3.0, 2.0, 7.0]))
    t = np.linspace(0.0, 1.0, len(frames))
    u = np.clip(t / 0.10, 0.0, 1.0)
    v = np.clip((1.0 - t) / 0.16, 0.0, 1.0)
    effort *= ((u * u * (3.0 - 2.0 * u)) * (v * v * (3.0 - 2.0 * v)))[:, None]
    return {f'HammerHip{ax}': np.round(effort[:, k], 7).tolist() for k, ax in enumerate(('X', 'Y', 'Z'))}


def author_body(body_name, b_data):
    names = b_data['names']
    parents = b_data['parents']
    ix = {n: i for i, n in enumerate(names)}
    chain = build_fast_chain(ix, parents)
    arm_mask = make_upper_mask(names, parents)

    idle = np.asarray(b_data['idle'], dtype=np.float64)
    m1 = stabilize_sequence(b_data['clips']['Slash1']['frames'], idle)
    elbow_dirs_local = calibrate_anatomical_elbow_dirs(m1[4], ix, parents, chain)

    m2_raw = stabilize_sequence(b_data['clips']['Slash2']['frames'], m1[19])
    m2 = repair_single_frame_elbow_glitch(m2_raw, 14, ix, parents, chain, elbow_dirs_local, side='r')
    m3 = stabilize_sequence(b_data['clips']['Slash3']['frames'], m2[26])

    stage_specs = [
        dict(
            name='Slash1',
            mocap=m1,
            f_mocap_start=1.0,
            source_asset=b_data['clips']['Slash1']['asset'],
            entry_pose=idle,
            t_mocap_start=0.48,
            entry_m0=0.30,
            entry_m1=0.78,
            entry_clearance=[-6.0, -4.0, +5.0],
            knots=[
                (0.48, 1.0, 12.0),
                (0.74, 3.5,  7.5),   # HoldClip[0] = 0.74s
                (0.84, 4.4, 22.0),   # ApexClip[0] = 0.84s
                (0.97, 12.0, 82.0),  # Contact     = 0.97s
                (1.06, 18.4, 46.0),  # ChainClip[0]= 1.05s
                (1.24, 26.0, 12.0),
            ],
            exit_m0=0.45,
            exit_clearance=[+10.0, +32.0, -4.0],
            hit_stop=0.08,
            hit_cushion_end=0.26,
            hit_mocap_end=17.8,
            hit_strength=1.0,
            hit_exit_clearance=[+8.0, +28.0, -2.0],
        ),
        dict(
            name='Slash2',
            mocap=m2,
            f_mocap_start=0.0,
            source_asset=b_data['clips']['Slash2']['asset'],
            entry_pose=m1[19].copy(),
            t_mocap_start=0.40,
            entry_m0=0.60,
            entry_m1=0.82,
            entry_clearance=[+6.0, -4.0, +3.0],
            knots=[
                (0.40, 0.0, 13.0),
                (0.80, 4.2,  8.0),   # HoldClip[1] = 0.80s
                (0.86, 4.9, 24.0),   # ApexClip[1] = 0.86s
                (0.97, 12.0, 84.0),  # Contact     = 0.97s
                (1.08, 18.5, 42.0),
                (1.33, 26.0, 10.0),  # ChainClip[1]= 1.35s
            ],
            exit_m0=0.40,
            exit_clearance=[-8.0, +24.0, -2.0],
            hit_stop=0.07,
            hit_cushion_end=0.26,
            hit_mocap_end=17.5,
            hit_strength=1.0,
            hit_exit_clearance=[-6.0, +22.0, -2.0],
        ),
        dict(
            name='Slash3',
            mocap=m3,
            f_mocap_start=0.0,
            source_asset=b_data['clips']['Slash3']['asset'],
            entry_pose=m2[26].copy(),
            t_mocap_start=0.50,
            entry_m0=0.75,
            entry_m1=0.85,
            entry_clearance=[-4.0, -2.0, +3.0],
            knots=[
                (0.50, 0.0, 14.0),
                (0.68, 2.8, 16.0),   # HoldClip[2] = 0.68s
                (0.83, 5.8, 24.0),   # ApexClip[2] = 0.83s
                (0.97, 12.0, 78.0),  # Contact     = 0.97s
                (1.07, 18.2, 44.0),  # ChainClip[2]= 1.05s
                (1.25, 25.5, 10.0),
            ],
            exit_m0=0.35,
            exit_clearance=[+6.0, +36.0, +4.0],
            hit_stop=0.12,
            hit_cushion_end=0.30,
            hit_mocap_end=16.8,
            hit_strength=1.35,
            hit_exit_clearance=[+6.0, +26.0, +4.0],
        ),
    ]

    authored_clips = {}
    metrics = {}

    for sp in stage_specs:
        cname = sp['name']
        mocap = sp['mocap']
        t_ms = sp['t_mocap_start']
        f_ms = sp['f_mocap_start']
        t_me = sp['knots'][-1][0]
        f_me = sp['knots'][-1][1]

        pose_m_start = sample_mocap(mocap, f_ms, ix, parents, chain, elbow_dirs_local)
        pose_m_end = sample_mocap(mocap, f_me, ix, parents, chain, elbow_dirs_local)
        entry_p = stabilize_sequence([sp['entry_pose']], pose_m_start)[0]
        idle_for_exit = stabilize_sequence([idle], pose_m_end)[0]

        # 1) Entry segment [0 .. t_ms] (including virtual u=1 endpoint so winding unwrapping knows exact endpoint!)
        ent_indices = [i for i in range(N_SWING) if (i / float(FPS)) < t_ms]
        ent_ua = [hseg((i / float(FPS)) / t_ms, sp['entry_m0'], sp['entry_m1']) for i in ent_indices] + [1.0]
        ent_ub = [0.0 if i == 0 else hseg(min(1.0, (i / float(FPS) + 0.025) / t_ms), sp['entry_m0'] + 0.12, sp['entry_m1']) for i in ent_indices] + [1.0]
        ent_frames = blend_segment(entry_p, pose_m_start, ent_ua, ent_ub, sp['entry_clearance'], ix, parents, chain, elbow_dirs_local, arm_mask)[:-1]

        # 2) Pure mocap segment [t_ms .. t_me]
        moc_indices = [i for i in range(N_SWING) if t_ms <= (i / float(FPS)) <= t_me]
        moc_frames = [sample_mocap(mocap, hermite_knots(sp['knots'], i / float(FPS)), ix, parents, chain, elbow_dirs_local) for i in moc_indices]

        # 3) Exit segment (t_me .. SWING] (prepend virtual u=0 start so winding unwrapping anchors at pose_m_end!)
        ext_indices = [i for i in range(N_SWING) if (i / float(FPS)) > t_me]
        ext_ua = [0.0] + [hseg(((i / float(FPS)) - t_me) / (SWING - t_me), sp['exit_m0'], 0.0) for i in ext_indices]
        ext_ub = [0.0] + [1.0 if i == N_SWING - 1 else hseg(min(1.0, ((i / float(FPS)) - t_me + 0.025) / (SWING - t_me)), sp['exit_m0'] + 0.08, 0.0) for i in ext_indices]
        ext_frames = blend_segment(pose_m_end, idle_for_exit, ext_ua, ext_ub, sp['exit_clearance'], ix, parents, chain, elbow_dirs_local, arm_mask)[1:]

        swing_arr = stabilize_sequence(ent_frames + moc_frames + ext_frames, idle)

        # Build matched 0.80s confirmed-hit Recover clip starting at exact Contact M[12.0]
        contact_pose = sample_mocap(mocap, 12.0, ix, parents, chain, elbow_dirs_local)
        hs = sp['hit_stop']
        tc = sp['hit_cushion_end']
        f_hit_end = sp['hit_mocap_end']
        hit_knots = [
            (0.00, 12.0, 8.0),
            (hs,   12.7, 16.0),
            (tc,   f_hit_end, 10.0),
        ]
        pose_hit_end = sample_mocap(mocap, f_hit_end, ix, parents, chain, elbow_dirs_local)
        idle_for_hit = stabilize_sequence([idle], pose_hit_end)[0]

        rec_moc_indices = [i for i in range(N_RECOVER) if (i / float(FPS)) <= tc]
        rec_moc_frames = []
        for i in rec_moc_indices:
            t = i / float(FPS)
            if i == 0:
                rec_moc_frames.append(contact_pose.copy())
            else:
                p = sample_mocap(mocap, hermite_knots(hit_knots, t), ix, parents, chain, elbow_dirs_local)
                rec_moc_frames.append(apply_hit_shudder(p, ix, parents, chain, elbow_dirs_local, t, hs, sp['hit_strength']))

        rec_ext_indices = [i for i in range(N_RECOVER) if (i / float(FPS)) > tc]
        rec_ua = [0.0] + [hseg(((i / float(FPS)) - tc) / (RECOVER - tc), 0.42, 0.0) for i in rec_ext_indices]
        rec_ub = [0.0] + [1.0 if i == N_RECOVER - 1 else hseg(min(1.0, ((i / float(FPS)) - tc + 0.02) / (RECOVER - tc)), 0.50, 0.0) for i in rec_ext_indices]
        rec_ext_frames = blend_segment(pose_hit_end, idle_for_hit, rec_ua, rec_ub, sp['hit_exit_clearance'], ix, parents, chain, elbow_dirs_local, arm_mask)[1:]

        rec_arr = stabilize_sequence(rec_moc_frames + rec_ext_frames, swing_arr[116])

        swing_curves = compute_hip_curves(swing_arr, idle, ix, parents, chain)
        rec_curves = compute_hip_curves(rec_arr, idle, ix, parents, chain)

        authored_clips[cname] = dict(
            rate=FPS,
            contact=round(CONTACT / SWING, 6),
            release=round(1.03 / SWING, 6),
            source=sp['source_asset'],
            float_curves=swing_curves,
            frames=np.round(swing_arr, 7).tolist(),
        )
        authored_clips[cname + 'Recover'] = dict(
            rate=FPS,
            contact=0.0,
            release=round((hs + 0.14) / RECOVER, 6),
            source=sp['source_asset'],
            float_curves=rec_curves,
            frames=np.round(rec_arr, 7).tolist(),
        )

        ws = [fk_subset(f, parents, chain) for f in swing_arr]
        wr = [fk_subset(f, parents, chain) for f in rec_arr]
        w_idle = fk_subset(idle, parents, chain)
        hrs = np.array([w[ix['hand_r']][:3] for w in ws])
        hls = np.array([w[ix['hand_l']][:3] for w in ws])
        haft_u = (hls - hrs) / np.maximum(np.linalg.norm(hls - hrs, axis=1, keepdims=True), 1e-8)
        heads = hrs + haft_u * 68.0
        seps = np.linalg.norm(hls - hrs, axis=1)
        v_hr = np.linalg.norm(np.diff(hrs, axis=0), axis=1) * FPS
        v_head = np.linalg.norm(np.diff(heads, axis=0), axis=1) * FPS
        v_rig = np.maximum(v_hr, 0.55 * v_head)

        non_finger = [j for j, n in enumerate(names) if not any(k in n for k in ('thumb', 'index', 'middle', 'ring', 'pinky', 'metacarpal'))]
        max_deg_step = 0.0
        max_deg_bone = ''
        max_deg_fi = 0
        for fi, (a_f, b_f) in enumerate(zip(swing_arr, swing_arr[1:])):
            dots = np.clip(np.abs(np.sum(a_f[non_finger, 3:7] * b_f[non_finger, 3:7], axis=1)), 0.0, 1.0)
            degs = np.degrees(2.0 * np.arccos(dots))
            k = int(np.argmax(degs))
            if degs[k] > max_deg_step:
                max_deg_step = float(degs[k])
                max_deg_bone = names[non_finger[k]]
                max_deg_fi = fi

        rec_max_deg_step = 0.0
        rec_max_bone = ''
        rec_max_fi = 0
        for fi, (a_f, b_f) in enumerate(zip(rec_arr, rec_arr[1:])):
            dots = np.clip(np.abs(np.sum(a_f[non_finger, 3:7] * b_f[non_finger, 3:7], axis=1)), 0.0, 1.0)
            degs = np.degrees(2.0 * np.arccos(dots))
            k = int(np.argmax(degs))
            if degs[k] > rec_max_deg_step:
                rec_max_deg_step = float(degs[k])
                rec_max_bone = names[non_finger[k]]
                rec_max_fi = fi

        dead_holds = []
        run_start = None
        for fi, spd in enumerate(v_rig):
            t_s = fi / float(FPS)
            if 0.05 <= t_s <= 1.68 and spd < 25.0:
                if run_start is None:
                    run_start = fi
            else:
                if run_start is not None and (fi - run_start) >= 10:
                    dead_holds.append([round(run_start / FPS, 3), round(fi / FPS, 3)])
                run_start = None

        hr_at_097 = 0.6 * hrs[116] + 0.4 * hrs[117]
        metrics[cname] = dict(
            swing_frames=len(swing_arr),
            recover_frames=len(rec_arr),
            start_gap_from_idle_cm=round(float(np.linalg.norm(hrs[0] - w_idle[ix['hand_r']][:3])), 4) if cname == 'Slash1' else None,
            end_gap_from_idle_cm=round(float(np.linalg.norm(hrs[-1] - w_idle[ix['hand_r']][:3])), 4),
            recover_end_gap_from_idle_cm=round(float(np.linalg.norm(wr[-1][ix['hand_r']][:3] - w_idle[ix['hand_r']][:3])), 4),
            recover_start_vs_contact_097s_cm=round(float(np.linalg.norm(wr[0][ix['hand_r']][:3] - hr_at_097)), 4),
            grip_sep_min_cm=round(float(seps.min()), 3),
            grip_sep_max_cm=round(float(seps.max()), 3),
            peak_hand_r_speed_cm_s=round(float(v_hr.max()), 1),
            peak_hammer_head_speed_cm_s=round(float(v_head.max()), 1),
            min_active_rig_speed_cm_s=round(float(v_rig[6:202].min()), 1),
            dead_holds_over_80ms=dead_holds,
            max_rot_step_deg_per_frame_120hz=round(max_deg_step, 2),
            max_rot_step_detail=f'{max_deg_bone}@f{max_deg_fi}',
            recover_max_rot_step_deg_per_frame_120hz=round(rec_max_deg_step, 2),
            recover_max_rot_step_detail=f'{rec_max_bone}@f{rec_max_fi}',
        )
        print(f'V21_AUTHORED {body_name} {cname}: {json.dumps(metrics[cname])}', flush=True)

    s1_chain_w = fk_subset(np.asarray(authored_clips['Slash1']['frames'][round(1.05 * FPS)]), parents, chain)
    s1_hit_w   = fk_subset(np.asarray(authored_clips['Slash1Recover']['frames'][round(0.26 * FPS)]), parents, chain)
    s2_start_w = fk_subset(np.asarray(authored_clips['Slash2']['frames'][0]), parents, chain)
    s2_chain_w = fk_subset(np.asarray(authored_clips['Slash2']['frames'][round(1.35 * FPS)]), parents, chain)
    s3_start_w = fk_subset(np.asarray(authored_clips['Slash3']['frames'][0]), parents, chain)

    chain_metrics = dict(
        slash1_miss_105_to_slash2_000_cm=round(float(np.linalg.norm(s1_chain_w[ix['hand_r']][:3] - s2_start_w[ix['hand_r']][:3])), 2),
        slash1_hit_026_to_slash2_000_cm=round(float(np.linalg.norm(s1_hit_w[ix['hand_r']][:3] - s2_start_w[ix['hand_r']][:3])), 2),
        slash2_miss_135_to_slash3_000_cm=round(float(np.linalg.norm(s2_chain_w[ix['hand_r']][:3] - s3_start_w[ix['hand_r']][:3])), 2),
    )
    print(f'V21_CHAIN_SEAMS {body_name}: {json.dumps(chain_metrics)}', flush=True)

    payload = dict(
        mesh=b_data['mesh'],
        skeleton=b_data['skeleton'],
        idle_asset=b_data['idle_asset'],
        names=names,
        provenance='Pre-modification Paragon Kwang mocap baseline (NaturalComboV17/Slash3AlignmentV18/KGrip_*) retimed to V7 arc rhythm with continuous Idle/combo handoffs and matched 0.80s hit recoveries',
        authoring_script='SourceAssets/WarhammerThirdPersonCombo20261128/author_combo_v21.py',
        clips=authored_clips,
    )
    (STAGE / f'{body_name}-actions.json').write_text(json.dumps(payload, separators=(',', ':')), encoding='utf-8')
    return dict(clips=metrics, chain_handoffs=chain_metrics)


def main():
    baseline = json.loads((STAGE / 'baseline-clips.json').read_text(encoding='utf-8'))
    report = dict(version='V21_FromBaseline', fps=FPS, swing_seconds=SWING, contact_seconds=CONTACT, recover_seconds=RECOVER, bodies={}, runtime_tested=False)
    for body_name in ('jason', 'kaitlin'):
        report['bodies'][body_name] = author_body(body_name, baseline['bodies'][body_name])
    (STAGE / 'authoring-report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('WARHAMMER_V21_AUTHOR_COMPLETE', flush=True)


if __name__ == '__main__':
    main()
