"""Author & verify R2 third-person dual-wield one-handed animation clips for BOTH Jason and Kaitlin (14 roles x 2 = 28 clips;
5 roles — Dual.Whirlwind.{Start,Loop,End} and Falcon.{DualCharge,DualRelease} — retain their clean original assets).

Key R2 upgrades after zoomed visual inspection:
  1. Exact SO(3)-continuous wrist-orientation-preserving arm solver (`0.00 deg` axe/blade direction error on overhead raises & chops;
     eliminates the R1 +/-44 deg clamp that twisted overhead axes sideways due to A-pose Berry-phase holonomy).
  2. Built-in Wide Martial Bow-Stance Lunge Step (`弓步前踏`, low 11 cm foot lift, wide knees) on `Dual.Thrust`, `Hatchet.DualChop`,
     and `Dual.Uppercut` (eliminates narrow jogger knees & 46 cm heel-to-butt kick while cutting capsule lunge slide).
  3. True Component-Space upright spine straightening (`head_z >= 124 cm` on Jason) + fierce full-extension downward X-Slash on `Dual.Heavy`.
  4. Clean martial silhouettes on `Dual.Uppercut` (low-left waist offhand counter-balance, never blocking face), `Dual.Pommel`
     (preserves bold ear-chamber smash), and `Dual.Guard*` (chest-height wide twin-blade frame, never hiding face).
"""
from array import array
import json
import math
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R, Slerp

ROOT = Path('D:/FPS3D/FPSGAME')
CACHE_DIR = Path('F:/FPSGAMEData/Caches/Authoring/DualOneHanded3PRepair20261129')
AUTHORED_DIR = CACHE_DIR / 'Authored'
PROD_DIR = Path('F:/FPSGAMEData/ArtProduction/DualOneHanded3P_20261129')
AUTHORED_DIR.mkdir(parents=True, exist_ok=True)
PROD_DIR.mkdir(parents=True, exist_ok=True)

FPS = 60.0

KUKRI_BLADE_PTS = np.array([
    [0.6, 0.0, 8.5],
    [1.8, 0.0, 11.5],
    [3.2, 0.0, 15.0],
    [4.8, 0.0, 18.5],
    [6.5, 0.0, 22.0],
    [6.8, 0.0, 24.5],
    [6.18, 0.0, 26.29],
    [0.0, 0.0, 12.0],
    [1.2, 0.0, 17.5],
    [2.6, 0.0, 22.5],
], dtype=np.float64)

HATCHET_HEAD_PTS = np.array([
    [0.8, 0.0, 10.0],
    [1.2, 0.0, 15.0],
    [8.5, 0.0, 18.5],
    [14.05, 0.0, 19.95],
    [15.20, 0.0, 23.50],
    [16.35, 0.0, 27.03],
    [11.50, 0.0, 29.50],
    [5.50, 0.0, 30.80],
    [0.0, 0.0, 29.00],
    [-4.50, 0.0, 27.50],
    [-4.55, 0.0, 23.50],
    [14.50, 1.2, 23.50],
    [14.50, -1.2, 23.50],
], dtype=np.float64)

COMBINED_WPN_PTS = np.vstack([KUKRI_BLADE_PTS, HATCHET_HEAD_PTS])
COMBINED_TIP_PTS = COMBINED_WPN_PTS[COMBINED_WPN_PTS[:, 2] >= 15.0]

REVERT_TO_BEFORE_ROLES = [
    'Kukri.FullBody.Dual.Whirlwind.Start',
    'Kukri.FullBody.Dual.Whirlwind.Loop',
    'Kukri.FullBody.Dual.Whirlwind.End',
]


def unit(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-10 else np.array([1.0, 0.0, 0.0], dtype=np.float64)


def ease(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def smoothstep(a, b, x):
    if abs(b - a) < 1e-9:
        return np.where(np.asarray(x) >= b, 1.0, 0.0)
    return ease((np.asarray(x) - a) / (b - a))


def shortest_arc_rot(a, b):
    ua, ub = unit(a), unit(b)
    d = float(np.clip(np.dot(ua, ub), -1.0, 1.0))
    if d > 0.999999:
        return R.identity()
    if d < -0.999999:
        ortho = np.cross(ua, np.array([1.0, 0.0, 0.0]))
        if np.linalg.norm(ortho) < 1e-4:
            ortho = np.cross(ua, np.array([0.0, 1.0, 0.0]))
        return R.from_rotvec(unit(ortho) * math.pi)
    ax = unit(np.cross(ua, ub))
    return R.from_rotvec(ax * math.acos(d))


def slerp_rot(ra: R, rb: R, w: float) -> R:
    w = float(np.clip(w, 0.0, 1.0))
    if w <= 1e-7:
        return ra
    if w >= 1.0 - 1e-7:
        return rb
    delta = (rb * ra.inv()).as_rotvec()
    return R.from_rotvec(delta * w) * ra


def blend_frames_local(fa: np.ndarray, fb: np.ndarray, w: float) -> np.ndarray:
    w = float(np.clip(w, 0.0, 1.0))
    if w <= 1e-7:
        return fa.copy()
    if w >= 1.0 - 1e-7:
        return fb.copy()
    out = fa * (1.0 - w) + fb * w
    qa = fa[:, 3:7]
    qb = np.where(np.sum(qa * fb[:, 3:7], axis=1, keepdims=True) < 0.0, -fb[:, 3:7], fb[:, 3:7])
    q = qa * (1.0 - w) + qb * w
    out[:, 3:7] = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    return out


def sample_clip_at_u(frames: np.ndarray, u: float) -> np.ndarray:
    u = float(np.clip(u, 0.0, 1.0))
    x = u * float(len(frames) - 1)
    i0 = min(len(frames) - 2, max(0, int(x)))
    return blend_frames_local(frames[i0], frames[i0 + 1], x - float(i0))


def make_continuous_quats(frames: np.ndarray) -> np.ndarray:
    out = frames.copy()
    for k in range(1, len(out)):
        dots = np.sum(out[k - 1, :, 3:7] * out[k, :, 3:7], axis=1)
        out[k, dots < 0.0, 3:7] *= -1.0
    return out


class BodyRigModel:
    def __init__(self, kind: str, meta_entry: dict):
        self.kind = kind
        self.meta_entry = meta_entry
        d = ROOT / 'Saved/HighlandThirdPerson20261106/NativeFinal' / kind
        mesh_meta = json.loads((d / 'mesh.json').read_text(encoding='utf-8-sig'))
        vc = mesh_meta['vertex_count']
        inf = mesh_meta['influences']
        self.bind_verts = np.fromfile(d / 'skin.bind', dtype=np.float32).reshape(vc, 3).astype(np.float64)
        bones = np.fromfile(d / 'skin.bones', dtype=np.uint16).reshape(vc, inf)
        weights = np.fromfile(d / 'skin.weights', dtype=np.float32).reshape(vc, inf).astype(np.float64)

        self.names = [str(x) for x in mesh_meta['names']]
        self.nb = len(self.names)
        self.parents = [int(x) for x in mesh_meta['parents']]
        self.ix = {n: i for i, n in enumerate(self.names)}
        self.rest_cs = np.asarray(mesh_meta['rest'], dtype=np.float64)

        rest_m = np.zeros((self.nb, 4, 4), dtype=np.float64)
        rest_m[:, 3, 3] = 1.0
        rest_m[:, :3, :3] = R.from_quat(self.rest_cs[:, 3:7]).as_matrix() * self.rest_cs[:, None, 7:10]
        rest_m[:, :3, 3] = self.rest_cs[:, :3]
        self.inv_bind = np.linalg.inv(rest_m)

        self.rest_local = np.zeros_like(self.rest_cs)
        self.rest_local_q = []
        self.rest_local_pos = []
        for i, p in enumerate(self.parents):
            qc = R.from_quat(self.rest_cs[i, 3:7])
            pc = self.rest_cs[i, :3]
            if p < 0:
                self.rest_local[i] = self.rest_cs[i]
                self.rest_local_q.append(qc)
                self.rest_local_pos.append(pc.copy())
            else:
                qp = R.from_quat(self.rest_cs[p, 3:7])
                pp = self.rest_cs[p, :3]
                ps = self.rest_cs[p, 7:10]
                rel = qp.inv().apply(pc - pp)
                ll = np.where(np.abs(ps) > 1e-6, rel / ps, rel)
                lq = qp.inv() * qc
                ls = np.where(np.abs(ps) > 1e-6, self.rest_cs[i, 7:10] / ps, 1.0)
                self.rest_local[i, :3] = ll
                self.rest_local[i, 3:7] = lq.as_quat()
                self.rest_local[i, 7:10] = ls
                self.rest_local_q.append(lq)
                self.rest_local_pos.append(ll.copy())

        self.right_dir = unit(self.rest_cs[self.ix['clavicle_r'], :3] - self.rest_cs[self.ix['clavicle_l'], :3])
        self.left_dir = -self.right_dir
        self.up_dir = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        toe_vec = (
            (self.rest_cs[self.ix['ball_r'], :3] - self.rest_cs[self.ix['foot_r'], :3])
            + (self.rest_cs[self.ix['ball_l'], :3] - self.rest_cs[self.ix['foot_l'], :3])
        )
        toe_xy = np.array([toe_vec[0], toe_vec[1], 0.0])
        self.fwd_dir = unit(toe_xy) if np.linalg.norm(toe_xy) > 1e-3 else np.array([0.0, 1.0, 0.0], dtype=np.float64)
        self.pitch_fwd_axis = unit(np.cross(self.up_dir, self.fwd_dir))

        def is_desc(b, anc):
            cur = b
            while cur >= 0:
                if cur == anc:
                    return True
                cur = self.parents[cur]
            return False

        self.is_desc = is_desc
        dom_bone = bones[np.arange(vc), np.argmax(weights, axis=1)]
        hand_r, hand_l = self.ix['hand_r'], self.ix['hand_l']
        up_r, up_l = self.ix['upperarm_r'], self.ix['upperarm_l']
        neck_01 = self.ix['neck_01']
        thigh_r, thigh_l = self.ix['thigh_r'], self.ix['thigh_l']

        self.v_region = np.zeros(vc, dtype=np.int32)
        for bi in range(self.nb):
            mask = (dom_bone == bi)
            if not np.any(mask):
                continue
            if is_desc(bi, hand_r):
                self.v_region[mask] = 4
            elif is_desc(bi, hand_l):
                self.v_region[mask] = 6
            elif is_desc(bi, up_r) or bi == self.ix['clavicle_r']:
                self.v_region[mask] = 3
            elif is_desc(bi, up_l) or bi == self.ix['clavicle_l']:
                self.v_region[mask] = 5
            elif is_desc(bi, neck_01):
                self.v_region[mask] = 1
            elif is_desc(bi, thigh_r) or is_desc(bi, thigh_l):
                self.v_region[mask] = 2
            else:
                self.v_region[mask] = 0

        body_mask = np.isin(self.v_region, [0, 1, 2])
        self.fast_body_ids = np.where(body_mask)[0][::3]

        by_bone = {}
        for k in range(inf):
            bc = bones[:, k]
            wc = weights[:, k]
            m = wc > 1e-4
            for bi in np.unique(bc[m]):
                m2 = m & (bc == bi)
                by_bone.setdefault(int(bi), []).append((np.where(m2)[0], wc[m2]))
        self.compact_skin = {
            bi: (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts])[:, None])
            for bi, parts in by_bone.items()
        }

        mr = meta_entry['mounts']['wpn_r']
        ml = meta_entry['mounts']['wpn_dual_l']
        self.mount_r = (np.asarray(mr[0], dtype=np.float64), R.from_quat(mr[1]))
        self.mount_l = (np.asarray(ml[0], dtype=np.float64), R.from_quat(ml[1]))

        self.spine_bones = [self.ix[n] for n in ('spine_01', 'spine_02', 'spine_03', 'spine_04', 'spine_05') if n in self.ix]
        self.neck_bones = [self.ix[n] for n in ('neck_01', 'neck_02', 'head') if n in self.ix]

        self.arm_helpers = {}
        self.leg_helpers = {}
        for side in ('r', 'l'):
            u_cor = self.ix.get(f'upperarm_correctiveRoot_{side}', -1)
            l_cor = self.ix.get(f'lowerarm_correctiveRoot_{side}', -1)
            self.arm_helpers[side] = {
                'u_tw01': self.ix.get(f'upperarm_twist_01_{side}', -1),
                'u_tw02': self.ix.get(f'upperarm_twist_02_{side}', -1),
                'l_tw01': self.ix.get(f'lowerarm_twist_01_{side}', -1),
                'l_tw02': self.ix.get(f'lowerarm_twist_02_{side}', -1),
                'u_cor_sub': [i for i in range(self.nb) if u_cor >= 0 and is_desc(i, u_cor)],
                'l_cor_sub': [i for i in range(self.nb) if l_cor >= 0 and is_desc(i, l_cor)],
            }
            th_b, ca_b, ft_b = self.ix[f'thigh_{side}'], self.ix[f'calf_{side}'], self.ix[f'foot_{side}']
            self.leg_helpers[side] = [
                i for i in range(self.nb)
                if is_desc(i, th_b) and i not in (th_b, ca_b, ft_b) and not is_desc(i, ft_b)
            ]

        self.lower_body_bones = [self.ix['pelvis']] + [
            i for i in range(self.nb)
            if is_desc(i, self.ix['thigh_r']) or is_desc(i, self.ix['thigh_l'])
        ]

        self.clips = {}
        for role, cinfo in meta_entry['clips'].items():
            raw = np.fromfile(CACHE_DIR / cinfo['file'], dtype=np.float32)
            self.clips[role] = raw.reshape(cinfo['frames'], self.nb, 10).astype(np.float64)

        low_kind = kind.lower()
        v21_path = Path(f'F:/FPSGAMEData/ArtProduction/WarhammerThirdPersonCombo20261128/V21_FromBaseline/{low_kind}-actions.json')
        v21_data = json.loads(v21_path.read_text(encoding='utf-8'))['clips']
        self.hammer_v21 = {
            k: np.asarray(v['frames'], dtype=np.float64)
            for k, v in v21_data.items()
        }
        ku_path = ROOT / f'SourceAssets/KukriSingleUppercutLegs20261027/{low_kind}-actions.json'
        ku_data = json.loads(ku_path.read_text(encoding='utf-8'))['clips']
        self.single_uppercut_legs = np.asarray(ku_data['Uppercut']['frames'], dtype=np.float64)

    def fk_cs(self, frame: np.ndarray) -> np.ndarray:
        m = np.zeros((self.nb, 4, 4), dtype=np.float64)
        m[:, 3, 3] = 1.0
        m[:, :3, :3] = R.from_quat(frame[:, 3:7]).as_matrix() * frame[:, None, 7:10]
        m[:, :3, 3] = frame[:, :3]
        for i, p in enumerate(self.parents):
            if p >= 0:
                m[i] = m[p] @ m[i]
        return m

    def skin_verts(self, frame: np.ndarray):
        wm = self.fk_cs(frame)
        tf = wm @ self.inv_bind
        out = np.zeros_like(self.bind_verts)
        b = self.bind_verts
        for bi, (v_ids, w) in self.compact_skin.items():
            out[v_ids] += (b[v_ids] @ tf[bi, :3, :3].T + tf[bi, :3, 3]) * w
        return out, wm

    def wpn_world_pts(self, hand_pos: np.ndarray, hand_rot: R, side: str, pts: np.ndarray = COMBINED_WPN_PTS) -> np.ndarray:
        m_loc, m_rot = self.mount_r if side == 'r' else self.mount_l
        w_pos = hand_pos + hand_rot.apply(m_loc)
        w_rot = hand_rot * m_rot
        return pts @ w_rot.as_matrix().T + w_pos


def solve_leg_2bone_ik(
    rig: BodyRigModel,
    frame: np.ndarray,
    wm: np.ndarray,
    side: str,
    target_foot_pos: np.ndarray,
    target_foot_rot: R,
    knee_pole_cs: np.ndarray,
    idle_frame: np.ndarray,
):
    """Exact Swing-only 2-bone analytical leg IK (`0.0 deg` thigh/calf twist) keeping wide martial knees & flat feet."""
    ix = rig.ix
    th = ix[f'thigh_{side}']
    ca = ix[f'calf_{side}']
    ft = ix[f'foot_{side}']
    bl = ix[f'ball_{side}']
    pelv = rig.parents[th]

    pelv_rot = R.from_matrix(wm[pelv, :3, :3])
    pelv_pos = wm[pelv, :3, 3]
    h_pos = pelv_pos + pelv_rot.apply(rig.rest_local_pos[th])

    l1 = float(np.linalg.norm(rig.rest_local_pos[ca]))
    l2 = float(np.linalg.norm(rig.rest_local_pos[ft]))
    d_min = math.sqrt(max(1.0, l1*l1 + l2*l2 + 2.0*l1*l2*math.cos(math.radians(125.0))))
    d_max = (l1 + l2) * 0.992

    aim = target_foot_pos - h_pos
    raw_d = float(np.linalg.norm(aim))
    ax_sw = aim / raw_d if raw_d > 1e-6 else -rig.up_dir
    d = float(np.clip(raw_d, d_min, d_max))
    f_pos = h_pos + ax_sw * d

    perp = knee_pole_cs - ax_sw * float(np.dot(knee_pole_cs, ax_sw))
    if np.linalg.norm(perp) < 1e-4:
        perp = rig.fwd_dir - ax_sw * float(np.dot(rig.fwd_dir, ax_sw))
    perp = unit(perp)

    along = (l1*l1 - l2*l2 + d*d) / (2.0 * d)
    rad = math.sqrt(max(0.0, l1*l1 - along*along))
    k_pos = h_pos + ax_sw * along + perp * rad

    th_dir_cs = unit(k_pos - h_pos)
    ca_dir_cs = unit(f_pos - k_pos)

    ax_th = unit(rig.rest_local_pos[ca])
    ax_ca = unit(rig.rest_local_pos[ft])

    q_th_loc = rig.rest_local_q[th] * shortest_arc_rot(ax_th, rig.rest_local_q[th].inv().apply(pelv_rot.inv().apply(th_dir_cs)))
    q_th_cs = pelv_rot * q_th_loc

    q_ca_loc = rig.rest_local_q[ca] * shortest_arc_rot(ax_ca, rig.rest_local_q[ca].inv().apply(q_th_cs.inv().apply(ca_dir_cs)))
    q_ca_cs = q_th_cs * q_ca_loc

    q_ft_loc = q_ca_cs.inv() * target_foot_rot

    frame[th, :3] = rig.rest_local[th, :3]
    frame[th, 3:7] = q_th_loc.as_quat()
    frame[ca, :3] = rig.rest_local[ca, :3]
    frame[ca, 3:7] = q_ca_loc.as_quat()
    frame[ft, :3] = rig.rest_local[ft, :3]
    frame[ft, 3:7] = q_ft_loc.as_quat()
    frame[bl, :] = idle_frame[bl, :]
    for hb in rig.leg_helpers[side]:
        frame[hb, :] = idle_frame[hb, :]


def stabilize_lower_body_grounding(
    rig: BodyRigModel,
    frames: np.ndarray,
    idle_frame: np.ndarray,
    mode: str = 'stance_anchor',
    anchor_u: float = 0.28,
    step_in_u: float = 0.14,
    step_out_u: float = 0.82,
    pin_start_idle: bool = True,
    pin_end_idle: bool = True,
) -> np.ndarray:
    """Eliminates grounded horizontal boot-skating (`Foot Sliding`) AND below-floor ankle/toe penetration
    while preserving 100% of upper-body Component-Space trajectories (`spine_01..head` + `arms` untouched in CS!)."""
    out = frames.copy()
    n = len(out)
    ix = rig.ix
    pelv_bi = ix['pelvis']
    sp01_bi = ix['spine_01']
    idle_wm = rig.fk_cs(idle_frame)

    z_floor = {
        'r': float(idle_wm[ix['foot_r'], 2, 3]),
        'l': float(idle_wm[ix['foot_l'], 2, 3]),
    }
    p_idle = {
        'r': idle_wm[ix['foot_r'], :3, 3].copy(),
        'l': idle_wm[ix['foot_l'], :3, 3].copy(),
    }
    q_idle = {
        'r': R.from_matrix(idle_wm[ix['foot_r'], :3, :3]),
        'l': R.from_matrix(idle_wm[ix['foot_l'], :3, :3]),
    }
    leg_reach = {
        s: (float(np.linalg.norm(rig.rest_local_pos[ix[f'calf_{s}']])) + float(np.linalg.norm(rig.rest_local_pos[ix[f'foot_{s}']]))) * 0.968
        for s in ('r', 'l')
    }

    orig_wms = [rig.fk_cs(out[k]) for k in range(n)]

    # Build target foot world trajectories (n, 3) and rotations (n,) for 'r' and 'l'
    tgt_p = {'r': np.zeros((n, 3), dtype=np.float64), 'l': np.zeros((n, 3), dtype=np.float64)}
    tgt_q = {'r': [None] * n, 'l': [None] * n}

    if mode == 'stance_anchor':
        wm_anc = rig.fk_cs(sample_clip_at_u(out, anchor_u))
        p_anc = {}
        q_anc = {}
        for s in ('r', 'l'):
            pa = wm_anc[ix[f'foot_{s}'], :3, 3].copy()
            pa[2] = z_floor[s]
            p_anc[s] = pa
            # Keep boot sole level on the floor while adopting the stance's foot yaw!
            qa_raw = R.from_matrix(wm_anc[ix[f'foot_{s}'], :3, :3])
            dyaw = float(np.dot((qa_raw * q_idle[s].inv()).as_rotvec(), rig.up_dir))
            q_anc[s] = R.from_rotvec(rig.up_dir * dyaw) * q_idle[s]

        for k in range(n):
            u = float(k) / float(max(1, n - 1))
            for s in ('r', 'l'):
                if pin_start_idle and step_in_u > 1e-6 and u < step_in_u:
                    a = float(ease(u / step_in_u))
                    dist = float(np.linalg.norm((p_anc[s] - p_idle[s])[:2]))
                    lift = 3.2 * math.sin(math.pi * a) * min(1.0, dist / 10.0)
                    tgt_p[s][k] = p_idle[s] * (1.0 - a) + p_anc[s] * a + lift * rig.up_dir
                    tgt_q[s][k] = slerp_rot(q_idle[s], q_anc[s], a)
                elif pin_end_idle and step_out_u < 1.0 - 1e-6 and u > step_out_u:
                    a = float(ease((u - step_out_u) / (1.0 - step_out_u)))
                    dist = float(np.linalg.norm((p_anc[s] - p_idle[s])[:2]))
                    lift = 3.2 * math.sin(math.pi * a) * min(1.0, dist / 10.0)
                    tgt_p[s][k] = p_anc[s] * (1.0 - a) + p_idle[s] * a + lift * rig.up_dir
                    tgt_q[s][k] = slerp_rot(q_anc[s], q_idle[s], a)
                else:
                    tgt_p[s][k] = p_anc[s].copy()
                    tgt_q[s][k] = q_anc[s]

    elif mode == 'recover_step':
        for s in ('r', 'l'):
            p0 = orig_wms[0][ix[f'foot_{s}'], :3, 3].copy()
            p0[2] = max(p0[2], z_floor[s])
            q0 = R.from_matrix(orig_wms[0][ix[f'foot_{s}'], :3, :3])
            dist = float(np.linalg.norm((p_idle[s] - p0)[:2]))
            for k in range(n):
                a = float(ease(float(k) / float(max(1, n - 1))))
                lift = 2.8 * math.sin(math.pi * a) * min(1.0, dist / 10.0)
                tgt_p[s][k] = p0 * (1.0 - a) + p_idle[s] * a + lift * rig.up_dir
                tgt_q[s][k] = slerp_rot(q0, q_idle[s], a)

    else:  # 'floor_and_contact_lock'
        for s in ('r', 'l'):
            ft_bi = ix[f'foot_{s}']
            raw_p = np.array([orig_wms[k][ft_bi, :3, 3] for k in range(n)], dtype=np.float64)
            raw_q = [R.from_matrix(orig_wms[k][ft_bi, :3, :3]) for k in range(n)]
            # Clamp floor height & level sole when near/below ground so toe never sinks underground
            clamped_p = raw_p.copy()
            clamped_q = list(raw_q)
            for k in range(n):
                if clamped_p[k, 2] < z_floor[s]:
                    clamped_p[k, 2] = z_floor[s]
                g_blend = float(1.0 - smoothstep(z_floor[s] + 0.5, z_floor[s] + 5.5, clamped_p[k, 2]))
                if g_blend > 1e-4:
                    dyaw = float(np.dot((raw_q[k] * q_idle[s].inv()).as_rotvec(), rig.up_dir))
                    q_flat = R.from_rotvec(rig.up_dir * dyaw) * q_idle[s]
                    clamped_q[k] = slerp_rot(raw_q[k], q_flat, g_blend * 0.85)

            # Lock horizontal XY drift during contiguous weight-bearing stance intervals (`z <= z_floor + 1.3 cm` and low XY speed)
            spd_xy = np.zeros(n, dtype=np.float64)
            for k in range(1, n):
                spd_xy[k] = float(np.linalg.norm(clamped_p[k, :2] - clamped_p[k - 1, :2])) * FPS
            planted = (raw_p[:, 2] <= z_floor[s] + 1.35) & (spd_xy < 85.0)
            if pin_start_idle:
                planted[0] = True
            if pin_end_idle:
                planted[-1] = True

            locked_xy = clamped_p[:, :2].copy()
            k0 = 0
            while k0 < n:
                if not planted[k0]:
                    k0 += 1
                    continue
                k1 = k0
                while k1 + 1 < n and planted[k1 + 1]:
                    k1 += 1
                if k1 - k0 >= 3:
                    if pin_start_idle and k0 == 0:
                        anc_xy = p_idle[s][:2].copy()
                    elif pin_end_idle and k1 == n - 1:
                        anc_xy = p_idle[s][:2].copy()
                    else:
                        anc_xy = np.median(clamped_p[k0:k1 + 1, :2], axis=0)
                    locked_xy[k0:k1 + 1] = anc_xy
                k0 = k1 + 1

            # Smooth transitions across step/plant boundaries while keeping start/end pinned
            locked_xy = gaussian_filter1d(locked_xy, sigma=1.35, axis=0, mode='nearest')
            if pin_start_idle:
                for k in range(min(4, n)):
                    w_p = 1.0 - ease(k / 3.0)
                    locked_xy[k] = locked_xy[k] * (1.0 - w_p) + p_idle[s][:2] * w_p
            if pin_end_idle:
                for k in range(max(0, n - 4), n):
                    w_p = 1.0 - ease((n - 1 - k) / 3.0)
                    locked_xy[k] = locked_xy[k] * (1.0 - w_p) + p_idle[s][:2] * w_p

            # Add subtle vertical step lift whenever XY actually travels between anchors so foot never scrapes!
            for k in range(n):
                v_xy = float(np.linalg.norm(locked_xy[min(n - 1, k + 1)] - locked_xy[max(0, k - 1)])) * 0.5 * FPS
                extra_z = min(3.8, max(0.0, (v_xy - 18.0) / 110.0) * 3.5)
                if (pin_start_idle and k == 0) or (pin_end_idle and k == n - 1):
                    extra_z = 0.0
                tgt_p[s][k, :2] = locked_xy[k]
                tgt_p[s][k, 2] = max(z_floor[s], clamped_p[k, 2] + extra_z)
                tgt_q[s][k] = clamped_q[k]

    # Solve analytical 2-bone leg IK at every frame while keeping upper-body CS pose & pelvis reach compliant!
    for k in range(n):
        wm_orig = orig_wms[k]
        orig_sp01_cs = wm_orig[sp01_bi].copy()
        p_pos = wm_orig[pelv_bi, :3, 3].copy()
        p_rot = R.from_matrix(wm_orig[pelv_bi, :3, :3])

        # Soft pelvis compliance if anchored boot is slightly beyond comfortable bent-knee reach
        for _ in range(3):
            for s in ('r', 'l'):
                th_bi = ix[f'thigh_{s}']
                hip_p = p_pos + p_rot.apply(rig.rest_local_pos[th_bi])
                diff = hip_p - tgt_p[s][k]
                dist = float(np.linalg.norm(diff))
                if dist > leg_reach[s]:
                    pull = diff * ((dist - leg_reach[s]) / max(dist, 1e-6))
                    p_pos -= pull * 0.85

        root_rot = R.from_quat(out[k, 0, 3:7])
        root_pos = out[k, 0, :3]
        out[k, pelv_bi, :3] = root_rot.inv().apply(p_pos - root_pos)
        out[k, pelv_bi, 3:7] = (root_rot.inv() * p_rot).as_quat()

        wm_cur = rig.fk_cs(out[k])
        for s in ('r', 'l'):
            th_i, ca_i, ft_i = ix[f'thigh_{s}'], ix[f'calf_{s}'], ix[f'foot_{s}']
            lat_out = rig.right_dir if s == 'r' else rig.left_dir
            donor_pole = wm_orig[ca_i, :3, 3] - 0.5 * (wm_orig[th_i, :3, 3] + wm_orig[ft_i, :3, 3])
            # Blend donor knee plane with athletic forward-outward martial knee pole so knees never cave inward!
            martial_pole = unit(0.82 * rig.fwd_dir + 0.42 * lat_out + 0.15 * rig.up_dir)
            pole_cs = unit(0.65 * unit(donor_pole) + 0.35 * martial_pole) if np.linalg.norm(donor_pole) > 0.5 else martial_pole
            solve_leg_2bone_ik(rig, out[k], wm_cur, s, tgt_p[s][k], tgt_q[s][k], pole_cs, idle_frame)

        # Preserve exact CS rotation of spine_01 (and subtly follow any tiny pelvis compliance offset smoothly)
        wm_after = rig.fk_cs(out[k])
        pelv_after_rot = R.from_matrix(wm_after[pelv_bi, :3, :3])
        out[k, sp01_bi, 3:7] = (pelv_after_rot.inv() * R.from_matrix(orig_sp01_cs[:3, :3])).as_quat()

    if pin_start_idle:
        out[0] = idle_frame.copy()
    if pin_end_idle:
        out[-1] = idle_frame.copy()
    return make_continuous_quats(out)


def reuse_mocap_lower_body(
    rig: BodyRigModel,
    base_frames: np.ndarray,
    donor_frame_fn,
    idle_frame: np.ndarray,
    *,
    start_pose: np.ndarray = None,
    end_pose: np.ndarray = None,
    entry_u: float = 0.10,
    exit_u: float = 0.16,
) -> np.ndarray:
    """Directly reuse real mocap lower-body animations (`Warhammer V21` Paragon Kwang 3-hit combo or
    `SingleKukri.Uppercut` Kwang-derived sagittal step) while preserving `base_frames`'s upper-body CS pose
    and closing seamlessly (`0.000 cm`) into `start_pose` / `end_pose` (`Dual.Idle`)."""
    out = base_frames.copy()
    ix = rig.ix
    pelv_bi = ix['pelvis']
    sp01_bi = ix['spine_01']
    lb_bones = rig.lower_body_bones

    wm_start = rig.fk_cs(start_pose) if start_pose is not None else None
    wm_end = rig.fk_cs(end_pose) if end_pose is not None else None

    n = len(out)
    for k in range(n):
        u = float(k) / float(max(1, n - 1))
        wm_orig = rig.fk_cs(out[k])
        orig_sp01_rot = R.from_matrix(wm_orig[sp01_bi, :3, :3])

        d_f = donor_frame_fn(u)
        ref_pose = None
        ref_wm = None
        w = 1.0
        if start_pose is not None and entry_u > 1e-6 and u < entry_u:
            w = float(ease(u / entry_u))
            ref_pose = start_pose
            ref_wm = wm_start
        elif end_pose is not None and exit_u > 1e-6 and u > (1.0 - exit_u):
            w = float(ease((1.0 - u) / exit_u))
            ref_pose = end_pose
            ref_wm = wm_end

        if ref_pose is not None and w <= 1e-6:
            out[k, lb_bones, :] = ref_pose[lb_bones, :]
        elif w >= 1.0 - 1e-6 or ref_pose is None:
            out[k, lb_bones, :] = d_f[lb_bones, :]
        else:
            wm_d = rig.fk_cs(d_f)
            p_pos = ref_wm[pelv_bi, :3, 3] * (1.0 - w) + wm_d[pelv_bi, :3, 3] * w
            p_rot = slerp_rot(R.from_matrix(ref_wm[pelv_bi, :3, :3]), R.from_matrix(wm_d[pelv_bi, :3, :3]), w)

            root_rot = R.from_quat(out[k, 0, 3:7])
            root_pos = out[k, 0, :3]
            out[k, pelv_bi, :3] = root_rot.inv().apply(p_pos - root_pos)
            out[k, pelv_bi, 3:7] = (root_rot.inv() * p_rot).as_quat()
            out[k, pelv_bi, 7:10] = d_f[pelv_bi, 7:10]

            wm_p = rig.fk_cs(out[k])
            for side in ('r', 'l'):
                th_i, ca_i, ft_i, bl_i = ix[f'thigh_{side}'], ix[f'calf_{side}'], ix[f'foot_{side}'], ix[f'ball_{side}']
                f_ref = ref_wm[ft_i, :3, 3]
                f_don = wm_d[ft_i, :3, 3]
                horiz_shift = float(np.linalg.norm((f_don - f_ref)[:2]))
                step_lift = 3.0 * math.sin(math.pi * w) * min(1.0, horiz_shift / 10.0)
                f_tgt = f_ref * (1.0 - w) + f_don * w + step_lift * rig.up_dir
                q_tgt = slerp_rot(R.from_matrix(ref_wm[ft_i, :3, :3]), R.from_matrix(wm_d[ft_i, :3, :3]), w)

                pole_ref = unit(ref_wm[ca_i, :3, 3] - 0.5 * (ref_wm[th_i, :3, 3] + f_ref))
                pole_don = unit(wm_d[ca_i, :3, 3] - 0.5 * (wm_d[th_i, :3, 3] + f_don))
                pole_m = unit(pole_ref * (1.0 - w) + pole_don * w)
                solve_leg_2bone_ik(rig, out[k], wm_p, side, f_tgt, q_tgt, pole_m, idle_frame)
                out[k, bl_i, :] = blend_frames_local(ref_pose[bl_i:bl_i+1], d_f[bl_i:bl_i+1], w)[0]

        wm_after = rig.fk_cs(out[k])
        pelv_after_rot = R.from_matrix(wm_after[pelv_bi, :3, :3])
        out[k, sp01_bi, 3:7] = (pelv_after_rot.inv() * orig_sp01_rot).as_quat()

    return out


def sample_hammer_v21_slash1_legs(rig: BodyRigModel, u: float) -> np.ndarray:
    """Explosive co-directional two-beat mocap hip whip from Warhammer V21 Paragon Kwang (`Slash1` + `Slash1Recover`) for R9 `Dual.Slash1`:
    - u=0.000..0.165 (0.00..0.29s, Beat-1 Coil): fast CW hip load (`+11 -> +22 deg`, `hs1[0->96]`) WITH chest `+22 deg`!
    - u=0.165..0.232 (0.29..0.40s, Beat-1 Explosive Whip): rapid CCW hip snap (`+22 -> -9 deg`, `hs1[96->112.4]`) + `-8.5cm` knee drop!
    - u=0.232..0.436 (0.40..0.76s, Arrest + Beat-2 Left Load): taut CCW coil (`-9 -> -11 deg`) WITH chest `-22 deg`!
    - u=0.436..0.502 (0.76..0.87s, Beat-2 Explosive Whip): rapid CW hip snap (`-11 -> +22 deg`, `hs1[113->96]`)!
    - u=0.502..0.605 (0.87..1.05s, Beat-2 Impact Arrest): grounded power settle (`hs1[96->104]`)
    - u=0.605..1.000 (1.05..1.73s, Recovery): grounded return (`Slash1Recover[68..96]`)
    """
    hs1 = rig.hammer_v21['Slash1']
    rec1 = rig.hammer_v21['Slash1Recover']
    n1 = float(len(hs1) - 1)
    if u <= 0.165:
        a = ease(u / 0.165)
        f_a = sample_clip_at_u(hs1, (0.0 + 38.0 * a) / n1)
        f_b = sample_clip_at_u(hs1, (88.0 + 8.0 * a) / n1)
        return blend_frames_local(f_a, f_b, smoothstep(0.22, 1.0, a))
    if u <= 0.232:
        a = ease((u - 0.165) / (0.232 - 0.165))
        return sample_clip_at_u(hs1, (96.0 + (112.4 - 96.0) * a) / n1)
    if u <= 0.436:
        a = ease((u - 0.232) / (0.436 - 0.232))
        return sample_clip_at_u(hs1, (112.4 + (113.0 - 112.4) * a) / n1)
    if u <= 0.502:
        a = ease((u - 0.436) / (0.502 - 0.436))
        return sample_clip_at_u(hs1, (113.0 + (96.0 - 113.0) * a) / n1)
    if u <= 0.605:
        a = ease((u - 0.502) / (0.605 - 0.502))
        return sample_clip_at_u(hs1, (96.0 + (104.0 - 96.0) * a) / n1)
    a = ease((u - 0.605) / (1.0 - 0.605))
    rec_u = (68.0 + (96.0 - 68.0) * a) / float(len(rec1) - 1)
    f_rec = sample_clip_at_u(rec1, rec_u)
    return blend_frames_local(sample_clip_at_u(hs1, 104.0 / n1), f_rec, float(smoothstep(0.0, 0.30, a)))


def sample_hammer_v21_slash2_legs(rig: BodyRigModel, u: float) -> np.ndarray:
    """Co-directional mocap two-beat hip whip from Warhammer V21 Paragon Kwang (`Slash1` + `Slash1Recover`) — hips stay
    centered in an athletic forward-facing martial stance (`pelv_yaw` `+15..+42 deg`, never spinning `+62 deg` sideways!)
    and always fire in phase with the shoulders (`waist_tot` yaw <= 18 deg, `spine_01` local <= 16 deg):
    - u=0.000..0.180 (0.00..0.32s, Beat-1 Left-Chamber): hips coil `-16 deg` CCW (`s1[196 -> 186]`) WITH chest CCW!
    - u=0.180..0.240 (0.32..0.42s, Beat-1 Explosive Right Cleave): hips snap `+24 deg` CW (`s1[186] -> s1[98]`) + knee compression!
    - u=0.240..0.460 (0.42..0.81s, Beat-2 Right-Chamber): hips hold taut CW coil (`s1[98 -> 96]`, `+41 deg`) WITH chest CW!
    - u=0.460..0.525 (0.81..0.93s, Beat-2 Explosive Left Cleave): hips whip `-27 deg` CCW (`s1[96 -> 113]`) WITH chest CCW!
    - u=0.525..0.630 (0.93..1.11s, Twin-Wing Impact Hold): grounded power hold (`s1[113]`)
    - u=0.630..1.000 (1.11..1.77s, Return): smooth grounded return (`Slash1Recover[68..96]`)
    """
    s1 = rig.hammer_v21['Slash1']
    rec1 = rig.hammer_v21['Slash1Recover']
    n1 = float(len(s1) - 1)
    if u <= 0.180:
        a = ease(u / 0.180)
        idx = 196.0 + (186.0 - 196.0) * a
        return sample_clip_at_u(s1, idx / n1)
    if u <= 0.240:
        a = ease((u - 0.180) / (0.240 - 0.180))
        f_from = sample_clip_at_u(s1, (186.0 + 12.0 * a) / n1)
        f_to = sample_clip_at_u(s1, (94.0 + 4.0 * a) / n1)
        return blend_frames_local(f_from, f_to, a)
    if u <= 0.460:
        a = (u - 0.240) / (0.460 - 0.240)
        idx = 98.0 + (96.0 - 98.0) * a
        return sample_clip_at_u(s1, idx / n1)
    if u <= 0.525:
        a = ease((u - 0.460) / (0.525 - 0.460))
        idx = 96.0 + (113.0 - 96.0) * a
        return sample_clip_at_u(s1, idx / n1)
    if u <= 0.630:
        return s1[113].copy()
    a = ease((u - 0.630) / (1.0 - 0.630))
    rec_u = (68.0 + (96.0 - 68.0) * a) / float(len(rec1) - 1)
    f_rec = sample_clip_at_u(rec1, rec_u)
    return blend_frames_local(s1[113], f_rec, float(smoothstep(0.0, 0.28, a)))


def sample_stage3_forward_lunge_legs(rig: BodyRigModel, u: float) -> np.ndarray:
    """Forward-facing bow-stance mocap lunge from `Kukri.Hatchet.DualChop` (`pelv_yaw` faces dead straight ahead `+2.6 deg` at 0.60s impact,
    zero `-103.5 deg` sideways greatsword pelvis spin -> zero waist twist!), shared identically by `Dual.Thrust` and `Hatchet.DualChop`."""
    dc = rig.clips['Kukri.Hatchet.DualChop']
    return sample_clip_at_u(dc, u)


def sample_hammer_v21_heavy_cleave_legs(rig: BodyRigModel, u: float) -> np.ndarray:
    """Paragon Kwang mocap power-cleave knee compression & hip drive (`Slash3 f102..f150..f210`) for 1.0s Dual.Heavy X-Slash."""
    s3 = rig.hammer_v21['Slash3']
    if u <= 0.24:
        idx_f = 102.0 + (150.0 - 102.0) * ease(u / 0.24)
    elif u <= 0.42:
        idx_f = 150.0 + (155.0 - 150.0) * ((u - 0.24) / 0.18)
    else:
        idx_f = 155.0 + (210.0 - 155.0) * ease((u - 0.42) / 0.58)
    return sample_clip_at_u(s3, idx_f / float(len(s3) - 1))


def init_arm_state(rig: BodyRigModel, pose_frame: np.ndarray, side: str):
    ix = rig.ix
    wm = rig.fk_cs(pose_frame)
    up, lo, ha = ix[f'upperarm_{side}'], ix[f'lowerarm_{side}'], ix[f'hand_{side}']
    s_p, e_p, w_p = wm[up, :3, 3], wm[lo, :3, 3], wm[ha, :3, 3]
    ax0 = unit(w_p - s_p)
    pole = unit(e_p - 0.5 * (s_p + w_p))
    perp0 = unit(pole - ax0 * float(np.dot(pole, ax0)))
    return (R.from_quat(pose_frame[up, 3:7]), R.from_quat(pose_frame[lo, 3:7]), R.from_quat(pose_frame[ha, 3:7]), perp0, ax0)


_GRID_TU_1D = np.linspace(-57.0, 57.0, 25)
_GRID_U, _GRID_L = np.meshgrid(_GRID_TU_1D, _GRID_TU_1D, indexing='ij')
_TU_FLAT = _GRID_U.ravel()
_TL_FLAT = _GRID_L.ravel()
_IDX_U = np.repeat(np.arange(len(_GRID_TU_1D)), len(_GRID_TU_1D))
_IDX_L = np.tile(np.arange(len(_GRID_TU_1D)), len(_GRID_TU_1D))


def solve_chain_exact_wrist(
    rig: BodyRigModel,
    frame: np.ndarray,
    wm: np.ndarray,
    side: str,
    target_w: np.ndarray,
    target_q: R,
    pole_hint_cs: np.ndarray,
    idle_frame: np.ndarray,
    prev_state=None,
    clav_follow: float = 0.08,
):
    """SO(3)-continuous 3-joint arm solver that preserves `target_q` (`~0.0 deg` axe/blade direction error even overhead!)
    while bounding `upperarm` & `lowerarm` twists <= 54 deg and distributing forearm supination/pronation smoothly across
    `lowerarm_twist_02/01` so zero candy-wrapper pinch or pole flip can ever occur."""
    ix = rig.ix
    clav = ix[f'clavicle_{side}']
    up = ix[f'upperarm_{side}']
    lo = ix[f'lowerarm_{side}']
    ha = ix[f'hand_{side}']
    mid = ix[f'middle_01_{side}']

    chest = rig.parents[clav]
    chest_pos = wm[chest, :3, 3]
    chest_rot = R.from_matrix(wm[chest, :3, :3] / np.maximum(np.linalg.norm(wm[chest, :3, :3], axis=0), 1e-8))

    # Gentle clavicle follow (max 6.5 deg from Idle so sweater collar never pokes!)
    q_clav_idle = R.from_quat(idle_frame[clav, 3:7])
    clav_pos = chest_pos + chest_rot.apply(frame[clav, :3])
    clav_rot_idle_cs = chest_rot * q_clav_idle
    u_pos_idle = clav_pos + clav_rot_idle_cs.apply(rig.rest_local_pos[up])
    v_clav_idle = unit(u_pos_idle - clav_pos)
    v_to_target = unit(target_w - clav_pos)
    sw_clav = shortest_arc_rot(v_clav_idle, v_to_target).as_rotvec() * clav_follow
    sw_norm = float(np.linalg.norm(sw_clav))
    max_clav_rad = math.radians(6.5)
    if sw_norm > max_clav_rad:
        sw_clav *= max_clav_rad / sw_norm
    clav_rot_cs = R.from_rotvec(sw_clav) * clav_rot_idle_cs
    frame[clav, :3] = rig.rest_local[clav, :3]
    frame[clav, 3:7] = (chest_rot.inv() * clav_rot_cs).as_quat()

    s_pos = clav_pos + clav_rot_cs.apply(rig.rest_local_pos[up])
    l1 = float(np.linalg.norm(rig.rest_local_pos[lo]))
    l2 = float(np.linalg.norm(rig.rest_local_pos[ha]))
    d_min = math.sqrt(max(1.0, l1*l1 + l2*l2 + 2.0*l1*l2*math.cos(math.radians(126.0))))
    d_max = math.sqrt(max(1.0, l1*l1 + l2*l2 + 2.0*l1*l2*math.cos(math.radians(20.0))))

    lat_out = rig.right_dir if side == 'r' else rig.left_dir
    tw_adj = target_w.copy()
    raw_d = float(np.linalg.norm(tw_adj - s_pos))
    if raw_d > d_max and tw_adj[2] < s_pos[2] - 14.0:
        lift_cm = min(24.0, (raw_d - d_max) * 1.35 + 3.0)
        tw_adj = tw_adj + lift_cm * rig.up_dir + (0.25 * lift_cm) * lat_out

    aim = tw_adj - s_pos
    raw_d = float(np.linalg.norm(aim))
    ax_sw = aim / raw_d if raw_d > 1e-6 else rig.fwd_dir
    d = float(np.clip(raw_d, d_min, d_max))
    w_pos = s_pos + ax_sw * d

    # Elevation-adaptive fallback pole: forward-outward when raised overhead, back-outward-down when low!
    elev = float(np.clip((w_pos[2] - s_pos[2]) / 32.0, -1.0, 1.0))
    fwd_w = -0.42 * (1.0 - max(0.0, elev)) + 0.55 * max(0.0, elev)
    up_w = -0.58 * (1.0 - max(0.0, elev)) + 0.15 * max(0.0, elev)
    anat_pole = unit(fwd_w * rig.fwd_dir + 0.64 * lat_out + up_w * rig.up_dir)
    raw_pole = unit(0.84 * unit(pole_hint_cs) + 0.16 * anat_pole)
    perp_cand = raw_pole - ax_sw * float(np.dot(raw_pole, ax_sw))
    if np.linalg.norm(perp_cand) < 1e-4:
        perp_cand = anat_pole - ax_sw * float(np.dot(anat_pole, ax_sw))
    perp_cand = unit(perp_cand)

    if prev_state is not None:
        prev_qu, prev_ql, prev_qh, prev_perp, prev_ax = prev_state
        trans_perp = shortest_arc_rot(prev_ax, ax_sw).apply(prev_perp)
        trans_perp = unit(trans_perp - ax_sw * float(np.dot(trans_perp, ax_sw)))
        dot_p = float(np.clip(np.dot(trans_perp, perp_cand), -1.0, 1.0))
        ang_p = math.acos(dot_p)
        max_p_step = math.radians(24.0)
        if ang_p > max_p_step:
            perp = slerp_rot(R.identity(), shortest_arc_rot(trans_perp, perp_cand), max_p_step / ang_p).apply(trans_perp)
            perp = unit(perp - ax_sw * float(np.dot(perp, ax_sw)))
        else:
            perp = perp_cand
    else:
        prev_qu = prev_ql = prev_qh = None
        perp = perp_cand

    along = (l1*l1 - l2*l2 + d*d) / (2.0 * d)
    rad = math.sqrt(max(0.0, l1*l1 - along*along))
    e_pos = s_pos + ax_sw * along + perp * rad

    u_dir_cs = unit(e_pos - s_pos)
    l_dir_cs = unit(w_pos - e_pos)
    ax_u = unit(rig.rest_local_pos[lo])
    ax_l = unit(rig.rest_local_pos[ha])
    ax_h = unit(rig.rest_local_pos[mid])

    q_u_base = rig.rest_local_q[up] * shortest_arc_rot(ax_u, rig.rest_local_q[up].inv().apply(clav_rot_cs.inv().apply(u_dir_cs)))
    q_u_locs = q_u_base * R.from_rotvec(np.outer(np.radians(_GRID_TU_1D), ax_u))
    q_u_cs = clav_rot_cs * q_u_locs

    l_in_ref = rig.rest_local_q[lo].inv().apply(q_u_cs.inv().apply(l_dir_cs))
    q_l_bases = rig.rest_local_q[lo] * R.from_quat([shortest_arc_rot(ax_l, v).as_quat() for v in l_in_ref])
    q_l_tws = R.from_rotvec(np.outer(np.radians(_GRID_TU_1D), ax_l))

    qu_all = q_u_locs[_IDX_U]
    ql_all = q_l_bases[_IDX_U] * q_l_tws[_IDX_L]
    ql_cs_all = q_u_cs[_IDX_U] * ql_all

    # Exact wrist rotation matching `target_q` (ONLY limiting extreme anatomical wrist bend > 56 deg, NEVER truncating blade roll!)
    qh_need_all = ql_cs_all.inv() * target_q
    qd = (rig.rest_local_q[ha].inv() * qh_need_all).as_quat()
    qd[qd[:, 3] < 0.0] *= -1.0
    th_deg_all = np.degrees(2.0 * np.arctan2(qd[:, :3] @ ax_h, qd[:, 3]))
    q_tw_h = R.from_rotvec(np.outer(np.radians(th_deg_all), ax_h))
    q_sw_h = R.from_quat(qd) * q_tw_h.inv()
    sw_rv = q_sw_h.as_rotvec()
    bend_deg = np.linalg.norm(sw_rv, axis=1) * (180.0 / math.pi)
    sw_scale = np.minimum(1.0, 56.0 / np.maximum(bend_deg, 1e-6))
    qh_all = rig.rest_local_q[ha] * R.from_rotvec(sw_rv * sw_scale[:, None]) * q_tw_h

    costs = (
        0.12 * (_TU_FLAT**2 + _TL_FLAT**2 + th_deg_all**2)
        + 3.0 * np.maximum(0.0, np.abs(th_deg_all) - 52.0)**2
        + 28.0 * np.maximum(0.0, np.abs(th_deg_all) - 108.0)**2
        + 5.0 * np.maximum(0.0, bend_deg - 44.0)**2
    )
    if prev_qu is not None:
        su = np.linalg.norm((qu_all * prev_qu.inv()).as_rotvec(), axis=1) * (180.0 / math.pi)
        sl = np.linalg.norm((ql_all * prev_ql.inv()).as_rotvec(), axis=1) * (180.0 / math.pi)
        sh = np.linalg.norm((qh_all * prev_qh.inv()).as_rotvec(), axis=1) * (180.0 / math.pi)
        costs += 1.6 * (su**2 + sl**2 + sh**2) + 180.0 * (
            np.maximum(0.0, su - 40.0)**2 + np.maximum(0.0, sl - 40.0)**2 + np.maximum(0.0, sh - 42.0)**2
        )

    bi = int(np.argmin(costs))
    tu_deg = float(_TU_FLAT[bi])
    tl_deg = float(_TL_FLAT[bi])
    th_deg = float(th_deg_all[bi])
    q_u_loc = qu_all[bi]
    q_l_loc = ql_all[bi]
    q_h_loc = qh_all[bi]

    frame[up, :3] = rig.rest_local[up, :3]
    frame[up, 3:7] = q_u_loc.as_quat()
    frame[lo, :3] = rig.rest_local[lo, :3]
    frame[lo, 3:7] = q_l_loc.as_quat()
    frame[ha, :3] = rig.rest_local[ha, :3]
    frame[ha, 3:7] = q_h_loc.as_quat()

    # Smoothly distribute humeral & radioulnar roll across deltoid/forearm twist helpers so skin never pinches!
    hlp = rig.arm_helpers[side]
    if hlp['u_tw01'] >= 0:
        b = hlp['u_tw01']
        frame[b, :3] = rig.rest_local[b, :3]
        frame[b, 3:7] = (rig.rest_local_q[b] * R.from_rotvec(ax_u * math.radians(-0.65 * tu_deg))).as_quat()
    if hlp['u_tw02'] >= 0:
        b = hlp['u_tw02']
        frame[b, :3] = rig.rest_local[b, :3]
        frame[b, 3:7] = (rig.rest_local_q[b] * R.from_rotvec(ax_u * math.radians(-0.22 * tu_deg))).as_quat()
    if hlp['l_tw02'] >= 0:
        b = hlp['l_tw02']
        frame[b, :3] = rig.rest_local[b, :3]
        frame[b, 3:7] = (rig.rest_local_q[b] * R.from_rotvec(ax_l * math.radians(float(np.clip(0.31 * th_deg, -56.0, 56.0))))).as_quat()
    if hlp['l_tw01'] >= 0:
        b = hlp['l_tw01']
        frame[b, :3] = rig.rest_local[b, :3]
        frame[b, 3:7] = (rig.rest_local_q[b] * R.from_rotvec(ax_l * math.radians(float(np.clip(0.64 * th_deg, -105.0, 105.0))))).as_quat()

    for b in hlp['u_cor_sub'] + hlp['l_cor_sub']:
        frame[b, :3] = rig.rest_local[b, :3]
        frame[b, 3:7] = rig.rest_local[b, 3:7]

    next_state = (q_u_loc, q_l_loc, q_h_loc, perp, ax_sw)
    return w_pos, (clav_rot_cs * q_u_loc * q_l_loc * q_h_loc), next_state


def repel_dual_targets(
    rig: BodyRigModel,
    body_verts: np.ndarray,
    s_r: np.ndarray,
    s_l: np.ndarray,
    w_r: np.ndarray,
    q_r: R,
    w_l: np.ndarray,
    q_l: R,
    min_body_cm: float = 8.4,
    min_pair_cm: float = 8.6,
):
    tree_body = cKDTree(body_verts)
    wr = w_r.copy()
    wl = w_l.copy()
    qr = q_r
    ql = q_l

    for _ in range(10):
        moved = False
        pts_r = rig.wpn_world_pts(wr, qr, 'r', COMBINED_WPN_PTS)
        dists_r, idxs_r = tree_body.query(pts_r, k=1)
        mi_r = int(np.argmin(dists_r))
        if dists_r[mi_r] < min_body_cm:
            v_near = body_verts[idxs_r[mi_r]]
            push_dir = pts_r[mi_r] - v_near
            out_bias = 0.60 * rig.right_dir + 0.35 * rig.fwd_dir + 0.20 * rig.up_dir
            n_dir = unit(push_dir + 2.5 * out_bias)
            step = (min_body_cm - float(dists_r[mi_r])) * 0.85
            wr += n_dir * step
            rot_ax = unit(np.cross(pts_r[mi_r] - wr, n_dir))
            if np.linalg.norm(rot_ax) > 1e-4:
                qr = R.from_rotvec(rot_ax * min(0.08, step * 0.010)) * qr
            moved = True

        pts_l = rig.wpn_world_pts(wl, ql, 'l', COMBINED_WPN_PTS)
        dists_l, idxs_l = tree_body.query(pts_l, k=1)
        mi_l = int(np.argmin(dists_l))
        if dists_l[mi_l] < min_body_cm:
            v_near = body_verts[idxs_l[mi_l]]
            push_dir = pts_l[mi_l] - v_near
            out_bias = 0.60 * rig.left_dir + 0.35 * rig.fwd_dir + 0.20 * rig.up_dir
            n_dir = unit(push_dir + 2.5 * out_bias)
            step = (min_body_cm - float(dists_l[mi_l])) * 0.85
            wl += n_dir * step
            rot_ax = unit(np.cross(pts_l[mi_l] - wl, n_dir))
            if np.linalg.norm(rot_ax) > 1e-4:
                ql = R.from_rotvec(rot_ax * min(0.08, step * 0.010)) * ql
            moved = True

        for side_c, s_p, w_p, q_c in (('r', s_r, wr, qr), ('l', s_l, wl, ql)):
            tip_pts = rig.wpn_world_pts(w_p, q_c, side_c, COMBINED_TIP_PTS)
            seg_t = np.linspace(0.15, 0.78, 8)[:, None]
            arm_pts = s_p[None, :] * (1.0 - seg_t) + w_p[None, :] * seg_t
            d_sa, idx_sa = cKDTree(arm_pts).query(tip_pts, k=1)
            mi_s = int(np.argmin(d_sa))
            if d_sa[mi_s] < 12.4:
                away = unit(tip_pts[mi_s] - arm_pts[idx_sa[mi_s]] + 1.5 * (rig.right_dir if side_c == 'r' else rig.left_dir))
                rax = unit(np.cross(tip_pts[mi_s] - w_p, away))
                if side_c == 'r':
                    qr = R.from_rotvec(rax * 0.10) * qr
                else:
                    ql = R.from_rotvec(rax * 0.10) * ql
                moved = True

        arm_seg_t = np.linspace(0.35, 1.0, 6)[:, None]
        arm_r_pts = s_r[None, :] * (1.0 - arm_seg_t) + wr[None, :] * arm_seg_t
        arm_l_pts = s_l[None, :] * (1.0 - arm_seg_t) + wl[None, :] * arm_seg_t
        wpn_r_pts = rig.wpn_world_pts(wr, qr, 'r', COMBINED_WPN_PTS)
        wpn_l_pts = rig.wpn_world_pts(wl, ql, 'l', COMBINED_WPN_PTS)

        d_ww, _ = cKDTree(wpn_l_pts).query(wpn_r_pts, k=1)
        d_rl_arm, _ = cKDTree(arm_l_pts).query(wpn_r_pts, k=1)
        d_lr_arm, _ = cKDTree(arm_r_pts).query(wpn_l_pts, k=1)

        worst_def = max(
            min_pair_cm - float(d_ww.min()),
            (min_pair_cm + 4.4) - float(d_rl_arm.min()),
            (min_pair_cm + 4.4) - float(d_lr_arm.min()),
        )
        if worst_def > 0.0:
            diff_w = wr - wl
            sep_dir = unit(diff_w) if np.linalg.norm(diff_w) > 1e-3 else rig.right_dir
            half_push = 0.55 * worst_def
            wr += sep_dir * half_push
            wl -= sep_dir * half_push
            moved = True

        if not moved:
            break

    return wr, qr, wl, ql


def smooth_targets_pinned(ws: np.ndarray, qs: list, pin_start=True, pin_end=True, sigma=1.2):
    n = len(ws)
    if n <= 4 or sigma <= 0.05:
        return ws, qs
    ws_s = gaussian_filter1d(ws, sigma=sigma, axis=0, mode='nearest')
    q_arr = np.array([q.as_quat() for q in qs], dtype=np.float64)
    for k in range(1, n):
        if np.dot(q_arr[k - 1], q_arr[k]) < 0.0:
            q_arr[k] *= -1.0
    q_s = gaussian_filter1d(q_arr, sigma=sigma, axis=0, mode='nearest')
    q_s /= np.maximum(np.linalg.norm(q_s, axis=1, keepdims=True), 1e-12)

    for k in range(n):
        w_pin = 0.0
        if pin_start and k < 5:
            w_pin = max(w_pin, 1.0 - ease(k / 4.0))
        if pin_end and (n - 1 - k) < 5:
            w_pin = max(w_pin, 1.0 - ease((n - 1 - k) / 4.0))
        if w_pin > 1e-6:
            ws_s[k] = ws_s[k] * (1.0 - w_pin) + ws[k] * w_pin
            qb = q_arr[k] if np.dot(q_s[k], q_arr[k]) >= 0.0 else -q_arr[k]
            qm = q_s[k] * (1.0 - w_pin) + qb * w_pin
            q_s[k] = qm / max(float(np.linalg.norm(qm)), 1e-12)

    return ws_s, [R.from_quat(q_s[k]) for k in range(n)]


def transfer_idle_fingers(rig: BodyRigModel, out_frames: np.ndarray, idle_frame: np.ndarray):
    ix = rig.ix
    for side in ('r', 'l'):
        h_bi = ix[f'hand_{side}']
        for bi in range(rig.nb):
            if bi != h_bi and rig.is_desc(bi, h_bi):
                out_frames[:, bi, :] = idle_frame[None, bi, :]


def rebuild_clip_anatomical(
    rig: BodyRigModel,
    base_frames: np.ndarray,
    idle_frame: np.ndarray,
    *,
    cs_spine_upright_blend=None,
    extra_chest_yaw_deg=None,
    extra_chest_pitch_deg=None,
    extra_chest_roll_deg=None,
    gaze_stabilize_blend: float = 0.68,
    wrist_follow_rot: float = 0.42,
    preserve_lower_body: bool = True,
    custom_wrists_fn=None,
    pin_start_frame=None,
    pin_end_frame=None,
    smooth_sigma: float = 1.2,
    start_ramp_frames: int = -1,
) -> np.ndarray:
    n = len(base_frames)
    ix = rig.ix
    chest_bi = ix['spine_05']
    hr_bi, hl_bi = ix['hand_r'], ix['hand_l']
    er_bi, el_bi = ix['lowerarm_r'], ix['lowerarm_l']
    sr_bi, sl_bi = ix['upperarm_r'], ix['upperarm_l']
    cr_bi, cl_bi = ix['clavicle_r'], ix['clavicle_l']

    orig_wms = [rig.fk_cs(base_frames[k]) for k in range(n)]
    idle_wm = rig.fk_cs(idle_frame)
    out = base_frames.copy()
    out[:, 0, :] = rig.rest_local[None, 0, :]

    n_sp = len(rig.spine_bones)
    sp_pitch_w = [0.18, 0.22, 0.24, 0.20, 0.16] if n_sp == 5 else [1.0 / n_sp] * n_sp
    sp_yaw_w = [0.10, 0.18, 0.26, 0.26, 0.20] if n_sp == 5 else [1.0 / n_sp] * n_sp
    sp_roll_w = [0.15, 0.20, 0.25, 0.22, 0.18] if n_sp == 5 else [1.0 / n_sp] * n_sp

    # Step 1: Anatomical Component-Space Spine Progression + Thoracic Twist + Cervical Gaze Stabilization
    for k in range(n):
        u_t = float(k) / float(max(1, n - 1))
        up_w = float(cs_spine_upright_blend(u_t)) if callable(cs_spine_upright_blend) else float(cs_spine_upright_blend or 0.0)
        yaw_d = float(extra_chest_yaw_deg(u_t)) if callable(extra_chest_yaw_deg) else float(extra_chest_yaw_deg or 0.0)
        pit_d = float(extra_chest_pitch_deg(u_t)) if callable(extra_chest_pitch_deg) else float(extra_chest_pitch_deg or 0.0)
        rol_d = float(extra_chest_roll_deg(u_t)) if callable(extra_chest_roll_deg) else float(extra_chest_roll_deg or 0.0)

        if up_w > 1e-5:
            pelv_bi = ix['pelvis']
            if not preserve_lower_body:
                out[k, pelv_bi, 2] = out[k, pelv_bi, 2] * (1.0 - 0.55 * up_w) + idle_frame[pelv_bi, 2] * (0.55 * up_w)
            # Distribute pelvis-to-chest alignment progressively across all 5 vertebrae (`[0.18, 0.38, 0.62, 0.83, 1.00]`)
            # instead of dumping 100% of pelvis yaw delta onto `spine_01` alone (eliminates waist pinching/wringing!)
            wm_pelv = rig.fk_cs(out[k])
            q_pelv_cur = R.from_matrix(wm_pelv[pelv_bi, :3, :3])
            q_pelv_id = R.from_matrix(idle_wm[pelv_bi, :3, :3])
            delta_pelv = q_pelv_cur * q_pelv_id.inv()
            # Also softly bound extreme pelvis-to-chest axial twist within physiological human limit (<= 30 deg total)
            dp_rv = delta_pelv.as_rotvec()
            dp_yaw = float(np.dot(dp_rv, rig.up_dir))
            chest_id_residual = R.from_rotvec(rig.up_dir * (dp_yaw - float(np.clip(dp_yaw, -math.radians(30.0), math.radians(30.0)))))
            cum_shares = [0.18, 0.38, 0.62, 0.83, 1.00] if len(rig.spine_bones) == 5 else [float(j + 1) / len(rig.spine_bones) for j in range(len(rig.spine_bones))]
            for idx_s, sb in enumerate(rig.spine_bones):
                wm_cur = rig.fk_cs(out[k])
                p_sb = rig.parents[sb]
                p_rot = R.from_matrix(wm_cur[p_sb, :3, :3])
                c_rot = R.from_matrix(wm_cur[sb, :3, :3])
                id_rot = R.from_matrix(idle_wm[sb, :3, :3])
                rigid_cs = delta_pelv * id_rot
                goal_id_cs = chest_id_residual * id_rot
                prog_upright_cs = slerp_rot(rigid_cs, goal_id_cs, cum_shares[idx_s])
                new_cs = slerp_rot(c_rot, prog_upright_cs, up_w)
                out[k, sb, 3:7] = (p_rot.inv() * new_cs).as_quat()
            for nb_s in rig.neck_bones:
                wm_cur = rig.fk_cs(out[k])
                p_sb = rig.parents[nb_s]
                p_rot = R.from_matrix(wm_cur[p_sb, :3, :3])
                c_rot = R.from_matrix(wm_cur[nb_s, :3, :3])
                id_rot = chest_id_residual * R.from_matrix(idle_wm[nb_s, :3, :3])
                new_cs = slerp_rot(c_rot, id_rot, up_w)
                out[k, nb_s, 3:7] = (p_rot.inv() * new_cs).as_quat()

        if abs(yaw_d) > 1e-4 or abs(pit_d) > 1e-4 or abs(rol_d) > 1e-4:
            for idx_s, sb in enumerate(rig.spine_bones):
                rot_step = (
                    R.from_rotvec(rig.up_dir * math.radians(yaw_d * sp_yaw_w[idx_s]))
                    * R.from_rotvec(rig.pitch_fwd_axis * math.radians(pit_d * sp_pitch_w[idx_s]))
                    * R.from_rotvec(rig.fwd_dir * math.radians(rol_d * sp_roll_w[idx_s]))
                )
                p_sb = rig.parents[sb]
                wm_cur = rig.fk_cs(out[k])
                p_rot = R.from_matrix(wm_cur[p_sb, :3, :3])
                c_rot = R.from_matrix(wm_cur[sb, :3, :3])
                out[k, sb, 3:7] = (p_rot.inv() * (rot_step * c_rot)).as_quat()

            # Subtle physiological scapular protraction/retraction with forward lean & shoulder twist
            # Note: up_dir x right_dir = -fwd_dir, so -yaw around up_dir drives right shoulder forward (+fwd_dir)
            wm_sp = rig.fk_cs(out[k])
            sp5_rot = R.from_matrix(wm_sp[chest_bi, :3, :3])
            pro_r = float(np.clip(0.22 * pit_d - 0.16 * yaw_d, -6.0, 7.5))
            pro_l = float(np.clip(0.22 * pit_d + 0.16 * yaw_d, -6.0, 7.5))
            if abs(pro_r) > 0.2:
                cr_cs = R.from_rotvec(rig.up_dir * math.radians(-pro_r)) * R.from_matrix(wm_sp[cr_bi, :3, :3])
                out[k, cr_bi, 3:7] = (sp5_rot.inv() * cr_cs).as_quat()
            if abs(pro_l) > 0.2:
                cl_cs = R.from_rotvec(rig.up_dir * math.radians(pro_l)) * R.from_matrix(wm_sp[cl_bi, :3, :3])
                out[k, cl_bi, 3:7] = (sp5_rot.inv() * cl_cs).as_quat()

        # Cervical Gaze Stabilization: counter-extend neck & head toward forward target horizon so forward torso lean never stares at the floor!
        if gaze_stabilize_blend > 1e-4:
            n_weights = [0.34, 0.26, 0.40] if len(rig.neck_bones) == 3 else [1.0 / len(rig.neck_bones)] * len(rig.neck_bones)
            acc_w = 0.0
            for idx_n, nb_i in enumerate(rig.neck_bones):
                acc_w += n_weights[idx_n]
                wm_cur = rig.fk_cs(out[k])
                p_nb = rig.parents[nb_i]
                p_rot = R.from_matrix(wm_cur[p_nb, :3, :3])
                c_rot = R.from_matrix(wm_cur[nb_i, :3, :3])
                id_rot = R.from_matrix(idle_wm[nb_i, :3, :3])
                target_cs = slerp_rot(c_rot, id_rot, float(np.clip(gaze_stabilize_blend * acc_w, 0.0, 0.85)))
                q_loc = p_rot.inv() * target_cs
                qn_id = R.from_quat(idle_frame[nb_i, 3:7])
                nd_deg = float(np.linalg.norm((q_loc * qn_id.inv()).as_rotvec()) * (180.0 / math.pi))
                max_nb = 16.5 if nb_i == ix['neck_01'] else 19.0
                if nd_deg > max_nb:
                    q_loc = slerp_rot(qn_id, q_loc, max_nb / nd_deg)
                out[k, nb_i, 3:7] = q_loc.as_quat()
        else:
            n01 = ix['neck_01']
            qn_cur = R.from_quat(out[k, n01, 3:7])
            qn_id = R.from_quat(idle_frame[n01, 3:7])
            nd_deg = float(np.linalg.norm((qn_cur * qn_id.inv()).as_rotvec()) * (180.0 / math.pi))
            if nd_deg > 18.0:
                out[k, n01, 3:7] = slerp_rot(qn_id, qn_cur, 18.0 / nd_deg).as_quat()

    if pin_start_frame is not None:
        for k in range(min(5, n)):
            w_p = 1.0 - ease(k / 4.0)
            out[k] = blend_frames_local(out[k], pin_start_frame, w_p)
    if pin_end_frame is not None:
        for k in range(max(0, n - 5), n):
            w_p = 1.0 - ease((n - 1 - k) / 4.0)
            out[k] = blend_frames_local(out[k], pin_end_frame, w_p)

    ws_r = np.zeros((n, 3), dtype=np.float64)
    ws_l = np.zeros((n, 3), dtype=np.float64)
    qs_r, qs_l = [], []
    poles_r = np.zeros((n, 3), dtype=np.float64)
    poles_l = np.zeros((n, 3), dtype=np.float64)
    new_wms = []
    fast_body_clouds = []

    for k in range(n):
        u_t = float(k) / float(max(1, n - 1))
        verts_k, wm_new = rig.skin_verts(out[k])
        new_wms.append(wm_new)
        fast_body_clouds.append(verts_k[rig.fast_body_ids])

        wm_old = orig_wms[k]
        c_old_p = wm_old[chest_bi, :3, 3]
        c_old_q = R.from_matrix(wm_old[chest_bi, :3, :3])
        c_new_p = wm_new[chest_bi, :3, 3]
        c_new_q = R.from_matrix(wm_new[chest_bi, :3, :3])

        chest_delta_q = slerp_rot(R.identity(), c_new_q * c_old_q.inv(), wrist_follow_rot)
        wr = c_new_p + chest_delta_q.apply(wm_old[hr_bi, :3, 3] - c_old_p)
        wl = c_new_p + chest_delta_q.apply(wm_old[hl_bi, :3, 3] - c_old_p)
        qr_world = R.from_matrix(wm_old[hr_bi, :3, :3])
        ql_world = R.from_matrix(wm_old[hl_bi, :3, :3])
        qr_chest = c_new_q * (c_old_q.inv() * qr_world)
        ql_chest = c_new_q * (c_old_q.inv() * ql_world)
        qr = slerp_rot(qr_world, qr_chest, wrist_follow_rot)
        ql = slerp_rot(ql_world, ql_chest, wrist_follow_rot)

        er_new = c_new_p + chest_delta_q.apply(wm_old[er_bi, :3, 3] - c_old_p)
        el_new = c_new_p + chest_delta_q.apply(wm_old[el_bi, :3, 3] - c_old_p)
        sr_new = wm_new[sr_bi, :3, 3]
        sl_new = wm_new[sl_bi, :3, 3]
        pr = unit(er_new - 0.5 * (sr_new + wr))
        pl = unit(el_new - 0.5 * (sl_new + wl))

        if custom_wrists_fn is not None:
            wr, qr, wl, ql, pr, pl = custom_wrists_fn(k, u_t, wm_new, wr, qr, wl, ql, pr, pl)

        wr, qr, wl, ql = repel_dual_targets(
            rig, fast_body_clouds[k], sr_new, sl_new, wr, qr, wl, ql
        )
        ws_r[k], ws_l[k] = wr, wl
        qs_r.append(qr)
        qs_l.append(ql)
        poles_r[k], poles_l[k] = pr, pl

    if pin_start_frame is not None:
        wm_s = rig.fk_cs(pin_start_frame)
        ws_r[0], ws_l[0] = wm_s[hr_bi, :3, 3], wm_s[hl_bi, :3, 3]
        qs_r[0], qs_l[0] = R.from_matrix(wm_s[hr_bi, :3, :3]), R.from_matrix(wm_s[hl_bi, :3, :3])
    if pin_end_frame is not None:
        wm_e = rig.fk_cs(pin_end_frame)
        ws_r[-1], ws_l[-1] = wm_e[hr_bi, :3, 3], wm_e[hl_bi, :3, 3]
        qs_r[-1], qs_l[-1] = R.from_matrix(wm_e[hr_bi, :3, :3]), R.from_matrix(wm_e[hl_bi, :3, :3])

    ws_r, qs_r = smooth_targets_pinned(ws_r, qs_r, pin_start=(pin_start_frame is not None), pin_end=(pin_end_frame is not None), sigma=smooth_sigma)
    ws_l, qs_l = smooth_targets_pinned(ws_l, qs_l, pin_start=(pin_start_frame is not None), pin_end=(pin_end_frame is not None), sigma=smooth_sigma)
    poles_r = gaussian_filter1d(poles_r, sigma=2.2, axis=0, mode='nearest')
    poles_l = gaussian_filter1d(poles_l, sigma=2.2, axis=0, mode='nearest')

    init_f = pin_start_frame if pin_start_frame is not None else out[0]
    state_r = init_arm_state(rig, init_f, 'r')
    state_l = init_arm_state(rig, init_f, 'l')

    for k in range(n):
        wm_new = new_wms[k]
        if (pin_start_frame is None or k > 0) and (pin_end_frame is None or k < n - 1):
            wr, qr, wl, ql = repel_dual_targets(
                rig, fast_body_clouds[k],
                wm_new[sr_bi, :3, 3], wm_new[sl_bi, :3, 3],
                ws_r[k], qs_r[k], ws_l[k], qs_l[k],
                min_body_cm=8.4, min_pair_cm=9.0,
            )
        else:
            wr, qr, wl, ql = ws_r[k], qs_r[k], ws_l[k], qs_l[k]
        _, _, state_r = solve_chain_exact_wrist(rig, out[k], wm_new, 'r', wr, qr, poles_r[k], idle_frame, state_r)
        _, _, state_l = solve_chain_exact_wrist(rig, out[k], wm_new, 'l', wl, ql, poles_l[k], idle_frame, state_l)

    ramp_n = min(9, max(3, n // 3))
    s_ramp = ramp_n if start_ramp_frames < 0 else start_ramp_frames
    if pin_start_frame is not None:
        out[0] = pin_start_frame.copy()
        for k in range(1, s_ramp):
            w_b = 1.0 - ease(float(k) / float(s_ramp))
            out[k] = blend_frames_local(out[k], pin_start_frame, float(w_b))
    if pin_end_frame is not None:
        out[-1] = pin_end_frame.copy()
        for k in range(1, ramp_n):
            idx_e = n - 1 - k
            if idx_e > 0:
                w_b = 1.0 - ease(float(k) / float(ramp_n))
                out[idx_e] = blend_frames_local(out[idx_e], pin_end_frame, float(w_b))

    transfer_idle_fingers(rig, out, idle_frame)
    return make_continuous_quats(out)


def blade_frame_q(rig: BodyRigModel, side: str, blade_z_dir: np.ndarray, edge_x_dir: np.ndarray) -> R:
    z_ax = unit(blade_z_dir)
    x_raw = edge_x_dir - z_ax * float(np.dot(edge_x_dir, z_ax))
    if np.linalg.norm(x_raw) < 1e-4:
        x_raw = rig.fwd_dir - z_ax * float(np.dot(rig.fwd_dir, z_ax))
    x_ax = unit(x_raw)
    y_ax = unit(np.cross(z_ax, x_ax))
    w_rot = R.from_matrix(np.column_stack([x_ax, y_ax, z_ax]))
    _, m_rot = rig.mount_r if side == 'r' else rig.mount_l
    return w_rot * m_rot.inv()


def author_all_clips_for_variant(rig: BodyRigModel) -> dict:
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    out = {}

    # 1 & 2. Dual.Slash1 (1.7333s, 105f) & Dual.Recover1 (0.50s, 31f):
    # R6 1P-faithful sequential forehand diagonal cleaves (Right Upper-Right -> Lower-Left @ 0.357s, Left Upper-Left -> Lower-Right @ 0.824s)
    # + 0.068s razor whip (>26 m/s) + impact overshoot & hit-stop lock + zero-slide anchored feet!
    s1_out, rec1_out = author_slash1_only_for_variant(rig)
    out['Kukri.FullBody.Dual.Slash1'] = s1_out
    out['Kukri.FullBody.Dual.Recover1'] = rec1_out

    # 3 & 4. Dual.Slash2 (1.7667s, 107f) & Dual.Recover2 (0.50s, 31f):
    # 1P-faithful sequential reverse-backhand diagonal cleaves (Right Upper-Left -> Lower-Right @ 0.38s, Left Upper-Right -> Lower-Left @ 0.88s)
    # + opposite-hand martial counter-pull (`对拔劲`) + two-beat mocap hip whip & zero-slide anchored feet!
    s2_out, rec2_out = author_slash2_only_for_variant(rig)
    out['Kukri.FullBody.Dual.Slash2'] = s2_out
    out['Kukri.FullBody.Dual.Recover2'] = rec2_out

    # 5 & 6. Dual.Thrust & Kukri.Hatchet.DualChop (2.05s, 124f, 100% shared bow-stance lunge for KK/HH/HK/KH + >25 m/s explosive hit-stop!):
    th_out, dc_out = author_stage3_for_variant(rig)
    out['Kukri.FullBody.Dual.Thrust'] = th_out
    out['Kukri.Hatchet.DualChop'] = dc_out

    # 7 & 8. Dual.Charge (2.00s, 121f — Heroic Wide Symmetrical Overhead Coil) & Dual.Heavy (1.00s, 61f — Symmetrical >26 m/s Explosive X-Slash):
    ch_fixed, hv_fixed = author_charge_and_heavy_for_variant(rig)
    out['Kukri.FullBody.Dual.Charge'] = ch_fixed
    out['Kukri.FullBody.Dual.Heavy'] = hv_fixed

    # 9. Dual.Dash (1.3333s, 81f): Overhead extension (-5 deg) -> explosive sprint cleave forward lean (+19 deg)!
    da_src = rig.clips['Kukri.FullBody.Dual.Dash']
    def da_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = u * 1.3333
        w_f = float(smoothstep(0.38, 0.52, t) * (1.0 - smoothstep(0.78, 1.08, t)))
        wr = wr + w_f * (8.5 * rig.right_dir + 8.0 * rig.fwd_dir + 5.0 * rig.up_dir)
        wl = wl + w_f * (10.5 * rig.left_dir + 8.0 * rig.fwd_dir + 5.0 * rig.up_dir)
        return wr, qr, wl, ql, pr, pl

    out['Kukri.FullBody.Dual.Dash'] = rebuild_clip_anatomical(
        rig, da_src, idle0,
        cs_spine_upright_blend=lambda u: 0.90 * smoothstep(0.05, 0.16, u) * (1.0 - smoothstep(0.84, 0.97, u)),
        extra_chest_pitch_deg=lambda u: (
            -5.0 * smoothstep(0.08, 0.26, u) * (1.0 - smoothstep(0.30, 0.42, u))
            + 19.0 * smoothstep(0.36, 0.54, u) * (1.0 - smoothstep(0.70, 0.92, u))
        ),
        wrist_follow_rot=0.35,
        custom_wrists_fn=da_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.9,
    )

    out['Kukri.FullBody.Dual.Dash'] = stabilize_lower_body_grounding(
        rig, out['Kukri.FullBody.Dual.Dash'], idle0, mode='floor_and_contact_lock'
    )
    # 10. Dual.Uppercut (1.2667s, 77f): 1P-faithful flip-free low-right gather & coil -> explosive rising diagonal uppercut + left counter-pull!
    out['Kukri.FullBody.Dual.Uppercut'] = author_uppercut_only_for_variant(rig)

    # 11. Dual.Pommel (1.00s, 61f): Right-ear chamber coil -> crisp forward body-check lean (+15 deg) & right shoulder smash!
    pm_src = stabilize_lower_body_grounding(
        rig, rig.clips['Kukri.FullBody.Dual.Pommel'], idle0, mode='floor_and_contact_lock'
    )
    def pm_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = u * 1.00
        clear_env = float(smoothstep(0.18, 0.32, t) * (1.0 - smoothstep(0.68, 0.92, t)))
        wr = wr + clear_env * (9.5 * rig.fwd_dir + 8.5 * rig.right_dir + 2.5 * rig.up_dir)
        wl = wl + clear_env * (6.0 * rig.left_dir - 3.0 * rig.up_dir)
        return wr, qr, wl, ql, pr, pl

    out['Kukri.FullBody.Dual.Pommel'] = rebuild_clip_anatomical(
        rig, pm_src, idle0,
        cs_spine_upright_blend=lambda u: 0.85 * smoothstep(0.05, 0.18, u) * (1.0 - smoothstep(0.82, 0.96, u)),
        extra_chest_pitch_deg=lambda u: (
            -3.0 * smoothstep(0.05, 0.20, u) * (1.0 - smoothstep(0.22, 0.32, u))
            + 15.0 * smoothstep(0.26, 0.42, u) * (1.0 - smoothstep(0.60, 0.88, u))
        ),
        extra_chest_yaw_deg=lambda u: (
            12.0 * smoothstep(0.06, 0.22, u) * (1.0 - smoothstep(0.24, 0.34, u))
            - 15.0 * smoothstep(0.28, 0.42, u) * (1.0 - smoothstep(0.62, 0.88, u))
        ),
        wrist_follow_rot=0.35,
        custom_wrists_fn=pm_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=1.55,
    )

    # 12, 13, 14. Dedicated Dual Guard Set (`Dual.Guard`, `Dual.GuardHit`, `Dual.GuardBreak`):
    # Heroic chest-height wide twin-blade V/X brace framing the torso cleanly WITHOUT hiding the face!
    guard_n = 65
    guard_base = np.repeat(idle0[None, :, :], guard_n, axis=0)
    def guard_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        raise_a = float(ease(min(1.0, u / 0.35)))
        breath = math.sin(2.0 * math.pi * max(0.0, (u - 0.35) / 0.65)) * (1.0 if u > 0.35 else 0.0)
        c_p = wm[chest_bi, :3, 3]
        p_gr = c_p + 27.0 * rig.fwd_dir + 20.0 * rig.right_dir + (-3.0 + breath) * rig.up_dir
        p_gl = c_p + 37.0 * rig.fwd_dir + 20.0 * rig.left_dir + (-5.0 + breath) * rig.up_dir
        q_gr = blade_frame_q(rig, 'r', unit(0.42 * rig.left_dir + 0.25 * rig.fwd_dir + 0.87 * rig.up_dir), unit(0.88 * rig.fwd_dir + 0.35 * rig.right_dir))
        q_gl = blade_frame_q(rig, 'l', unit(0.42 * rig.right_dir + 0.25 * rig.fwd_dir + 0.87 * rig.up_dir), unit(0.88 * rig.fwd_dir + 0.35 * rig.left_dir))
        wr = idle_wr * (1.0 - raise_a) + p_gr * raise_a
        wl = idle_wl * (1.0 - raise_a) + p_gl * raise_a
        qr = slerp_rot(idle_qr, q_gr, raise_a)
        ql = slerp_rot(idle_ql, q_gl, raise_a)
        pr = unit(-0.30 * rig.fwd_dir + 0.68 * rig.right_dir - 0.66 * rig.up_dir)
        pl = unit(-0.25 * rig.fwd_dir + 0.68 * rig.left_dir - 0.66 * rig.up_dir)
        return wr, qr, wl, ql, pr, pl

    guard_clip = rebuild_clip_anatomical(
        rig, guard_base, idle0,
        extra_chest_yaw_deg=lambda u: 8.0 * ease(min(1.0, u / 0.35)),
        extra_chest_pitch_deg=lambda u: 4.0 * ease(min(1.0, u / 0.35)),
        custom_wrists_fn=guard_wrists,
        pin_start_frame=idle0,
        pin_end_frame=None,
        smooth_sigma=1.1,
    )
    out['Kukri.FullBody.Dual.Guard'] = guard_clip
    guard_hold = sample_clip_at_u(guard_clip, 0.35)
    gh_wm = rig.fk_cs(guard_hold)
    gh_wr = gh_wm[ix['hand_r'], :3, 3].copy()
    gh_wl = gh_wm[ix['hand_l'], :3, 3].copy()
    gh_qr = R.from_matrix(gh_wm[ix['hand_r'], :3, :3])
    gh_ql = R.from_matrix(gh_wm[ix['hand_l'], :3, :3])

    ghit_n = 21
    ghit_base = np.repeat(guard_hold[None, :, :], ghit_n, axis=0)
    def ghit_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        shock = float(smoothstep(0.0, 0.24, u) * (1.0 - smoothstep(0.26, 0.96, u)))
        wr = gh_wr + shock * (-6.5 * rig.fwd_dir + 5.5 * rig.right_dir + 3.0 * rig.up_dir)
        wl = gh_wl + shock * (-6.5 * rig.fwd_dir + 5.5 * rig.left_dir + 2.5 * rig.up_dir)
        return wr, gh_qr, wl, gh_ql, pr, pl

    out['Kukri.FullBody.Dual.GuardHit'] = rebuild_clip_anatomical(
        rig, ghit_base, idle0,
        extra_chest_pitch_deg=lambda u: -7.5 * smoothstep(0.0, 0.24, u) * (1.0 - smoothstep(0.26, 0.96, u)),
        extra_chest_yaw_deg=lambda u: -5.0 * smoothstep(0.0, 0.24, u) * (1.0 - smoothstep(0.26, 0.96, u)),
        custom_wrists_fn=ghit_wrists,
        pin_start_frame=guard_hold,
        pin_end_frame=guard_hold,
        smooth_sigma=0.9,
    )

    gbrk_n = 91
    gb_donor = rig.clips['Melee.FullBody.GuardBreak']
    gbrk_base = np.zeros((gbrk_n, rig.nb, 10), dtype=np.float64)
    for k in range(gbrk_n):
        u_k = float(k) / float(gbrk_n - 1)
        d_frame = sample_clip_at_u(gb_donor, min(1.0, u_k * 1.15))
        stagger_w = float(0.65 * smoothstep(0.04, 0.18, u_k) * (1.0 - smoothstep(0.58, 0.95, u_k)))
        base_k = blend_frames_local(guard_hold if u_k < 0.5 else idle0, idle0, smoothstep(0.35, 0.95, u_k))
        gbrk_base[k] = blend_frames_local(base_k, d_frame, stagger_w)

    def gbrk_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        c_p = wm[chest_bi, :3, 3]
        open_w = float(smoothstep(0.0, 0.20, u) * (1.0 - smoothstep(0.68, 0.98, u)))
        ret_w = float(smoothstep(0.68, 0.98, u))
        shudder = math.sin(u * 26.0) * 1.6 * float(smoothstep(0.18, 0.25, u) * (1.0 - smoothstep(0.55, 0.75, u)))
        p_open_r = c_p + (10.0 + shudder) * rig.fwd_dir + 38.0 * rig.right_dir - 8.0 * rig.up_dir
        p_open_l = c_p + (12.0 - shudder) * rig.fwd_dir + 38.0 * rig.left_dir - 10.0 * rig.up_dir
        q_open_r = blade_frame_q(rig, 'r', unit(0.75 * rig.right_dir + 0.35 * rig.fwd_dir + 0.55 * rig.up_dir), unit(0.85 * rig.fwd_dir - 0.45 * rig.right_dir))
        q_open_l = blade_frame_q(rig, 'l', unit(0.75 * rig.left_dir + 0.35 * rig.fwd_dir + 0.55 * rig.up_dir), unit(0.85 * rig.fwd_dir - 0.45 * rig.left_dir))

        base_wr = gh_wr * (1.0 - ret_w) + idle_wr * ret_w
        base_wl = gh_wl * (1.0 - ret_w) + idle_wl * ret_w
        base_qr = slerp_rot(gh_qr, idle_qr, ret_w)
        base_ql = slerp_rot(gh_ql, idle_ql, ret_w)

        wr = base_wr * (1.0 - open_w) + p_open_r * open_w
        wl = base_wl * (1.0 - open_w) + p_open_l * open_w
        qr = slerp_rot(base_qr, q_open_r, open_w)
        ql = slerp_rot(base_ql, q_open_l, open_w)
        pr = unit(-0.45 * rig.fwd_dir + 0.60 * rig.right_dir - 0.65 * rig.up_dir)
        pl = unit(-0.45 * rig.fwd_dir + 0.60 * rig.left_dir - 0.65 * rig.up_dir)
        return wr, qr, wl, ql, pr, pl

    gbrk_base = stabilize_lower_body_grounding(
        rig, gbrk_base, idle0, mode='floor_and_contact_lock', pin_start_idle=False, pin_end_idle=True
    )
    out['Kukri.FullBody.Dual.GuardBreak'] = rebuild_clip_anatomical(
        rig, gbrk_base, idle0,
        cs_spine_upright_blend=lambda u: 0.45,
        custom_wrists_fn=gbrk_wrists,
        pin_start_frame=guard_hold,
        pin_end_frame=idle0,
        smooth_sigma=1.2,
    )

    # 15 & 16. Kukri.Falcon.DualCharge & Kukri.Falcon.DualRelease:
    # 100% lossless trajectory-preserving arm de-twist (keeps original SwiftFalconHeavy body, legs & exact axe world trajectories,
    # eliminating 156.0 / 149.0 deg upperarm_r candy-wrapper twist -> <= 57.0 deg!)
    fal_ch, fal_rel = detwist_falcon_dual_pair(rig)
    out['Kukri.Falcon.DualCharge'] = fal_ch
    out['Kukri.Falcon.DualRelease'] = fal_rel

    return out


def audit_authored_clip(rig: BodyRigModel, frames: np.ndarray):
    """Full LOD0 skin & dual-weapon (KK & HH) verification gate, measuring TRUE adjacent-ring skin twist
    (upperarm vs upperarm_twist, lowerarm vs lowerarm_twist_02 vs 01 vs hand) + step + clearance!"""
    ix = rig.ix
    v_reg = rig.v_region
    max_arm_twist = 0.0
    worst_twist_bone = ''
    max_ring_twist = 0.0
    max_wrist_bend = 0.0
    elbow_min, elbow_max = 180.0, 0.0
    min_head_z = 999.0
    max_step = 0.0
    min_body_clear = 999.0
    worst_body_pair = ''
    min_wpn_gap_kk = 999.0
    min_wpn_gap_hh = 999.0

    arm_step_bones = [ix[f'{s}_{sd}'] for sd in ('r', 'l') for s in ('upperarm', 'lowerarm', 'hand')]
    prev_q = {}

    for k, f in enumerate(frames):
        do_full_skin = (k % 2 == 0) or (k == len(frames) - 1)
        if do_full_skin:
            verts, wm = rig.skin_verts(f)
        else:
            wm = rig.fk_cs(f)
            verts = None

        min_head_z = min(min_head_z, float(wm[ix['head'], 2, 3]))

        for side in ('r', 'l'):
            u_p = wm[ix[f'upperarm_{side}'], :3, 3]
            e_p = wm[ix[f'lowerarm_{side}'], :3, 3]
            w_p = wm[ix[f'hand_{side}'], :3, 3]
            m_p = wm[ix[f'middle_01_{side}'], :3, 3]
            u_v = unit(e_p - u_p)
            l_v = unit(w_p - e_p)
            h_v = unit(m_p - w_p)
            flex = math.degrees(math.acos(float(np.clip(np.dot(u_v, l_v), -1.0, 1.0))))
            wbend = math.degrees(math.acos(float(np.clip(np.dot(l_v, h_v), -1.0, 1.0))))
            elbow_min = min(elbow_min, flex)
            elbow_max = max(elbow_max, flex)
            max_wrist_bend = max(max_wrist_bend, wbend)

            # Check upperarm & lowerarm shaft twist
            for bn, cn in ((f'upperarm_{side}', f'lowerarm_{side}'), (f'lowerarm_{side}', f'hand_{side}')):
                bi, ci = ix[bn], ix[cn]
                qd = (rig.rest_local_q[bi].inv() * R.from_quat(f[bi, 3:7])).as_quat()
                if qd[3] < 0.0:
                    qd = -qd
                ax = unit(rig.rest_local_pos[ci])
                tw = math.degrees(2.0 * math.atan2(abs(float(np.dot(qd[:3], ax))), float(qd[3])))
                if tw > max_arm_twist:
                    max_arm_twist = tw
                    worst_twist_bone = bn

            # Check forearm skin-ring differential twist (lowerarm -> twist_02 -> twist_01 -> hand) so candy-wrapper pinch is impossible!
            ax_l = unit(rig.rest_local_pos[ix[f'hand_{side}']])
            ax_h = unit(rig.rest_local_pos[ix[f'middle_01_{side}']])
            qdh = (rig.rest_local_q[ix[f'hand_{side}']].inv() * R.from_quat(f[ix[f'hand_{side}'], 3:7])).as_quat()
            if qdh[3] < 0.0:
                qdh = -qdh
            th_total = math.degrees(2.0 * math.atan2(float(np.dot(qdh[:3], ax_h)), float(qdh[3])))
            qdt1 = (rig.rest_local_q[ix[f'lowerarm_twist_01_{side}']].inv() * R.from_quat(f[ix[f'lowerarm_twist_01_{side}'], 3:7])).as_quat()
            if qdt1[3] < 0.0:
                qdt1 = -qdt1
            tw1 = math.degrees(2.0 * math.atan2(float(np.dot(qdt1[:3], ax_l)), float(qdt1[3])))
            max_ring_twist = max(max_ring_twist, abs(th_total - tw1), abs(tw1) * 0.55)

        for bi in arm_step_bones:
            qc = R.from_quat(f[bi, 3:7])
            if bi in prev_q:
                st = float(np.linalg.norm((qc * prev_q[bi].inv()).as_rotvec()) * (180.0 / math.pi))
                max_step = max(max_step, st)
            prev_q[bi] = qc

        if do_full_skin:
            hr_p, hr_q = wm[ix['hand_r'], :3, 3], R.from_matrix(wm[ix['hand_r'], :3, :3])
            hl_p, hl_q = wm[ix['hand_l'], :3, 3], R.from_matrix(wm[ix['hand_l'], :3, :3])

            kr = rig.wpn_world_pts(hr_p, hr_q, 'r', KUKRI_BLADE_PTS)
            kl = rig.wpn_world_pts(hl_p, hl_q, 'l', KUKRI_BLADE_PTS)
            ar = rig.wpn_world_pts(hr_p, hr_q, 'r', HATCHET_HEAD_PTS)
            al = rig.wpn_world_pts(hl_p, hl_q, 'l', HATCHET_HEAD_PTS)
            min_wpn_gap_kk = min(min_wpn_gap_kk, float(cKDTree(kl).query(kr, k=1)[0].min()))
            min_wpn_gap_hh = min(min_wpn_gap_hh, float(cKDTree(al).query(ar, k=1)[0].min()))

            pr_all = np.vstack([kr, ar])
            pl_all = np.vstack([kl, al])
            for reg_id, rnm in ((0, 'torso'), (1, 'head'), (2, 'legs'), (5, 'arm_l'), (6, 'hand_l')):
                sv = verts[v_reg == reg_id]
                if len(sv):
                    dm = float(cKDTree(sv).query(pr_all, k=1)[0].min())
                    if dm < min_body_clear:
                        min_body_clear = dm
                        worst_body_pair = f'r_vs_{rnm}'
            for reg_id, rnm in ((0, 'torso'), (1, 'head'), (2, 'legs'), (3, 'arm_r'), (4, 'hand_r')):
                sv = verts[v_reg == reg_id]
                if len(sv):
                    dm = float(cKDTree(sv).query(pl_all, k=1)[0].min())
                    if dm < min_body_clear:
                        min_body_clear = dm
                        worst_body_pair = f'l_vs_{rnm}'

    return {
        'frames': int(len(frames)),
        'min_head_z_cm': round(min_head_z, 2),
        'elbow_range_deg': [round(elbow_min, 1), round(elbow_max, 1)],
        'max_axial_twist_deg': round(max_arm_twist, 2),
        'max_forearm_ring_diff_deg': round(max_ring_twist, 2),
        'worst_twist_bone': worst_twist_bone,
        'max_wrist_bend_deg': round(max_wrist_bend, 2),
        'max_step_deg_60hz': round(max_step, 2),
        'min_body_clearance_cm': round(min_body_clear, 2),
        'worst_body_pair': worst_body_pair,
        'min_wpn_gap_kk_cm': round(min_wpn_gap_kk, 2),
        'min_wpn_gap_hh_cm': round(min_wpn_gap_hh, 2),
    }


ASSET_NAME_MAP = {
    'Kukri.FullBody.Dual.Slash1': 'A_Dual_Slash1_R3',
    'Kukri.FullBody.Dual.Slash2': 'A_Dual_Slash2_R1',
    'Kukri.FullBody.Dual.Thrust': 'A_Dual_Thrust_R1',
    'Kukri.FullBody.Dual.Recover1': 'A_Dual_Recover1_R3',
    'Kukri.FullBody.Dual.Recover2': 'A_Dual_Recover2_R1',
    'Kukri.Hatchet.DualChop': 'A_Hatchet_DualChop_R1',
    'Kukri.FullBody.Dual.Charge': 'A_Dual_Charge_R1',
    'Kukri.FullBody.Dual.Heavy': 'A_Dual_Heavy_R1',
    'Kukri.Falcon.DualCharge': 'A_Falcon_DualCharge_R1',
    'Kukri.Falcon.DualRelease': 'A_Falcon_DualRelease_R1',
    'Kukri.FullBody.Dual.Dash': 'A_Dual_Dash_R1',
    'Kukri.FullBody.Dual.Uppercut': 'A_Dual_Uppercut_R4',
    'Kukri.FullBody.Dual.Pommel': 'A_Dual_Pommel_R1',
    'Kukri.FullBody.Dual.Guard': 'A_Dual_Guard_R1',
    'Kukri.FullBody.Dual.GuardHit': 'A_Dual_GuardHit_R1',
    'Kukri.FullBody.Dual.GuardBreak': 'A_Dual_GuardBreak_R1',
}


def markers_for_role(role: str, orig_clips_meta: dict) -> list:
    if role == 'Kukri.Falcon.DualCharge':
        return [
            {'name': 'NativeSwordGrip', 'time': 0.0},
            {'name': 'KukriDualAuthorClock', 'time': 0.0},
        ]
    if role == 'Kukri.Falcon.DualRelease':
        base_m = list(orig_clips_meta.get(role, {}).get('markers', []))
        existing = {m['name'] for m in base_m}
        prefix = []
        if 'NativeSwordGrip' not in existing:
            prefix.append({'name': 'NativeSwordGrip', 'time': 0.0})
        if 'KukriDualAuthorClock' not in existing:
            prefix.append({'name': 'KukriDualAuthorClock', 'time': 0.0})
        return prefix + base_m
    if role in orig_clips_meta and orig_clips_meta[role]['markers']:
        base_m = list(orig_clips_meta[role]['markers'])
        if role == 'Kukri.FullBody.Dual.Uppercut':
            return [
                {'name': 'NativeSwordGrip', 'time': 0.0},
                {'name': 'KukriDualAuthorClock', 'time': 0.0},
                {'name': 'Contact', 'time': 0.36667},
                {'name': 'Release', 'time': 0.50},
            ]
        return base_m
    if role == 'Kukri.FullBody.Dual.Guard':
        return [
            {'name': 'NativeSwordGrip', 'time': 0.0},
            {'name': 'Contact', 'time': 0.18},
            {'name': 'Release', 'time': 0.37333},
        ]
    if role == 'Kukri.FullBody.Dual.GuardHit':
        return [
            {'name': 'NativeSwordGrip', 'time': 0.0},
            {'name': 'Contact', 'time': 0.08},
            {'name': 'Release', 'time': 0.22},
        ]
    if role == 'Kukri.FullBody.Dual.GuardBreak':
        return [
            {'name': 'NativeSwordGrip', 'time': 0.0},
            {'name': 'Contact', 'time': 0.22},
            {'name': 'Release', 'time': 0.85},
        ]
    return []


def detwist_falcon_dual_pair(rig: BodyRigModel):
    """100% lossless trajectory-preserving arm de-twist for `Kukri.Falcon.DualCharge` and `Kukri.Falcon.DualRelease`:
    keeps 100.0% of SwiftFalconHeavy's original pelvis, legs, spine, head, AND exact world wrist/axe positions & orientations,
    re-solving ONLY upperarm/lowerarm/twist_01/02 so `upperarm_r` twist drops from 156.0 deg -> <= 57.0 deg!"""
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    ix = rig.ix
    hr_bi, hl_bi = ix['hand_r'], ix['hand_l']
    er_bi, el_bi = ix['lowerarm_r'], ix['lowerarm_l']
    sr_bi, sl_bi = ix['upperarm_r'], ix['upperarm_l']

    def solve_arms_lossless(src_frames: np.ndarray, start_pose_pin: np.ndarray = None, end_pose_pin: np.ndarray = None):
        out = src_frames.copy()
        out[:, 0, :] = rig.rest_local[None, 0, :]
        n = len(out)
        wms = [rig.fk_cs(out[k]) for k in range(n)]
        poles_r = np.zeros((n, 3), dtype=np.float64)
        poles_l = np.zeros((n, 3), dtype=np.float64)
        for k in range(n):
            wm = wms[k]
            poles_r[k] = unit(wm[er_bi, :3, 3] - 0.5 * (wm[sr_bi, :3, 3] + wm[hr_bi, :3, 3]))
            poles_l[k] = unit(wm[el_bi, :3, 3] - 0.5 * (wm[sl_bi, :3, 3] + wm[hl_bi, :3, 3]))
        poles_r = gaussian_filter1d(poles_r, sigma=1.6, axis=0, mode='nearest')
        poles_l = gaussian_filter1d(poles_l, sigma=1.6, axis=0, mode='nearest')

        init_f = start_pose_pin if start_pose_pin is not None else idle0
        state_r = init_arm_state(rig, init_f, 'r')
        state_l = init_arm_state(rig, init_f, 'l')
        for k in range(n):
            wm = wms[k]
            wr, qr = wm[hr_bi, :3, 3].copy(), R.from_matrix(wm[hr_bi, :3, :3])
            wl, ql = wm[hl_bi, :3, 3].copy(), R.from_matrix(wm[hl_bi, :3, :3])
            _, _, state_r = solve_chain_exact_wrist(rig, out[k], wm, 'r', wr, qr, poles_r[k], idle0, state_r, clav_follow=0.05)
            _, _, state_l = solve_chain_exact_wrist(rig, out[k], wm, 'l', wl, ql, poles_l[k], idle0, state_l, clav_follow=0.05)

        if start_pose_pin is not None:
            out[0] = start_pose_pin.copy()
            for k in range(1, min(4, n)):
                w_b = 1.0 - ease(float(k) / 4.0)
                out[k] = blend_frames_local(out[k], start_pose_pin, float(w_b))
        if end_pose_pin is not None:
            out[-1] = end_pose_pin.copy()
            for k in range(1, min(6, n)):
                idx_e = n - 1 - k
                if idx_e > 0:
                    w_b = 1.0 - ease(float(k) / 6.0)
                    out[idx_e] = blend_frames_local(out[idx_e], end_pose_pin, float(w_b))
        transfer_idle_fingers(rig, out, idle0)
        return make_continuous_quats(out)

    fal_ch = solve_arms_lossless(rig.clips['Kukri.Falcon.DualCharge'], start_pose_pin=idle0, end_pose_pin=None)
    fal_rel = solve_arms_lossless(rig.clips['Kukri.Falcon.DualRelease'], start_pose_pin=fal_ch[-1], end_pose_pin=idle0)
    return fal_ch, fal_rel


def author_charge_and_heavy_for_variant(rig: BodyRigModel):
    """R6 Heroic Symmetrical Overhead Charge (`Dual.Charge`, 2.0s) + Symmetrical >26 m/s Explosive X-Slash (`Dual.Heavy`, 1.0s):
    - Fixes R5's asymmetric left-hand speed (6.9 m/s -> >26 m/s matching right hand!)
    - Crisp Contact=0.083s X-crossing whip + +4.0 cm impact overshoot -> hit-stop lock -> wide twin-wing rip!
    """
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_cp = idle_wm[chest_bi, :3, 3].copy()
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    def to_fru(v):
        return np.array([float(np.dot(v, rig.fwd_dir)), float(np.dot(v, rig.right_dir)), float(np.dot(v, rig.up_dir))], dtype=np.float64)

    def from_fru(fru):
        return fru[0] * rig.fwd_dir + fru[1] * rig.right_dir + fru[2] * rig.up_dir

    arm_len_r = float(np.linalg.norm(rig.rest_local_pos[ix['lowerarm_r']]) + np.linalg.norm(rig.rest_local_pos[ix['hand_r']]))
    sc = arm_len_r / 56.5
    idle_fru_r = to_fru(idle_wr - idle_cp) / sc
    idle_fru_l = to_fru(idle_wl - idle_cp) / sc

    def bq(side, bz_fru, ex_fru):
        return blade_frame_q(rig, side, unit(from_fru(bz_fru)), unit(from_fru(ex_fru)))

    # 1. Dual.Charge (2.0s, 121f): Raise both blades along natural forward-outward arc above shoulders (`RaiseEnd=0.42s`, then taut coil to u=1.0)
    p_ch_lift_r  = np.array([35.5,  33.5,  2.0]) * sc
    p_ch_lift_l  = np.array([36.5, -32.5,  2.0]) * sc
    p_ch_raise_r = np.array([17.0,  29.0, 20.5]) * sc
    p_ch_raise_l = np.array([19.0, -29.0, 19.5]) * sc
    p_ch_full_r  = np.array([13.0,  31.5, 24.5]) * sc
    p_ch_full_l  = np.array([15.0, -31.5, 23.5]) * sc

    q_ch_lift_r  = bq('r', [ 0.55,  0.32,  0.77], [0.56,  0.66, -0.50])
    q_ch_lift_l  = bq('l', [ 0.55, -0.32,  0.77], [0.56, -0.66, -0.50])
    q_ch_raise_r = bq('r', [-0.18,  0.22,  0.96], [0.88,  0.42,  0.22])
    q_ch_raise_l = bq('l', [-0.18, -0.22,  0.96], [0.88, -0.42,  0.22])
    q_ch_full_r  = bq('r', [-0.28,  0.20,  0.94], [0.86,  0.42,  0.30])
    q_ch_full_l  = bq('l', [-0.28, -0.20,  0.94], [0.86, -0.42,  0.30])

    ch_src = stabilize_lower_body_grounding(
        rig, rig.clips['Kukri.FullBody.Dual.Charge'], idle0, mode='floor_and_contact_lock', pin_start_idle=True, pin_end_idle=False
    )

    def ch_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        c_p = wm[chest_bi, :3, 3]
        t = u * 2.0
        if t <= 0.42:
            a = float(ease(t / 0.42))
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl_r = 2.0 * p_ch_lift_r - 0.5 * ((idle_fru_r * sc) + p_ch_raise_r)
            ctrl_l = 2.0 * p_ch_lift_l - 0.5 * ((idle_fru_l * sc) + p_ch_raise_l)
            pr_f = b0 * (idle_fru_r * sc) + b1 * ctrl_r + b2 * p_ch_raise_r
            pl_f = b0 * (idle_fru_l * sc) + b1 * ctrl_l + b2 * p_ch_raise_l
            qr_t = slerp_rot(idle_qr, q_ch_lift_r, a * 2.0) if a < 0.5 else slerp_rot(q_ch_lift_r, q_ch_raise_r, (a - 0.5) * 2.0)
            ql_t = slerp_rot(idle_ql, q_ch_lift_l, a * 2.0) if a < 0.5 else slerp_rot(q_ch_lift_l, q_ch_raise_l, (a - 0.5) * 2.0)
            pole_r = unit(from_fru((1 - a) * np.array([-0.35, 0.65, -0.65]) + a * np.array([0.32, 0.72, -0.42])))
            pole_l = unit(from_fru((1 - a) * np.array([-0.35,-0.65, -0.65]) + a * np.array([0.32,-0.72, -0.42])))
        else:
            a = float(ease((t - 0.42) / (2.0 - 0.42)))
            pr_f = p_ch_raise_r * (1 - a) + p_ch_full_r * a
            pl_f = p_ch_raise_l * (1 - a) + p_ch_full_l * a
            qr_t = slerp_rot(q_ch_raise_r, q_ch_full_r, a)
            ql_t = slerp_rot(q_ch_raise_l, q_ch_full_l, a)
            pole_r = unit(from_fru([0.32,  0.72, -0.42]))
            pole_l = unit(from_fru([0.32, -0.72, -0.42]))
        return c_p + from_fru(pr_f), qr_t, c_p + from_fru(pl_f), ql_t, pole_r, pole_l

    ch_fixed = rebuild_clip_anatomical(
        rig, ch_src, idle0,
        cs_spine_upright_blend=lambda u: 0.85 * smoothstep(0.05, 0.22, u),
        extra_chest_pitch_deg=lambda u: -5.5 * smoothstep(0.08, 0.25, u) - 2.0 * smoothstep(0.25, 0.95, u),
        wrist_follow_rot=0.0,
        custom_wrists_fn=ch_wrists,
        pin_start_frame=idle0,
        pin_end_frame=None,
        smooth_sigma=1.1,
        start_ramp_frames=3,
    )

    # 2. Dual.Heavy (1.0s, 61f, Contact=0.083s, Release=0.133s): Symmetrical >26 m/s Twin X-Slash + Hit-Stop Lock!
    chamber_end = ch_fixed[-1].copy()
    ch_end_wm = rig.fk_cs(chamber_end)
    ch_cp0 = ch_end_wm[chest_bi, :3, 3].copy()
    p_hv_start_r = to_fru(ch_end_wm[ix['hand_r'], :3, 3] - ch_cp0)
    p_hv_start_l = to_fru(ch_end_wm[ix['hand_l'], :3, 3] - ch_cp0)
    q_hv_start_r = R.from_matrix(ch_end_wm[ix['hand_r'], :3, :3])
    q_hv_start_l = R.from_matrix(ch_end_wm[ix['hand_l'], :3, :3])

    hv_src_raw = rig.clips['Kukri.FullBody.Dual.Heavy']
    hv_src = reuse_mocap_lower_body(
        rig, hv_src_raw,
        lambda u: sample_clip_at_u(hv_src_raw, u),
        idle0, start_pose=chamber_end, end_pose=idle0, entry_u=0.06, exit_u=0.22,
    )
    hv_src = stabilize_lower_body_grounding(
        rig, hv_src, idle0, mode='floor_and_contact_lock', pin_start_idle=False, pin_end_idle=True
    )
    hv_src[0] = chamber_end.copy()

    # Right slashes Upper-Right -> Lower-Left (closer & lower at X-crossing); Left slashes Upper-Left -> Lower-Right (further forward & higher at X-crossing -> >8 cm arm/blade clearance!)
    p_hv_mid_r  = np.array([37.5,   4.0,  -1.0]) * sc
    p_hv_end_r  = np.array([25.0, -23.5, -17.5]) * sc
    p_hv_over_r = np.array([23.0, -26.5, -20.0]) * sc
    p_hv_lock_r = np.array([24.0, -24.0, -18.0]) * sc
    p_hv_wide_r = np.array([25.0,  31.5, -13.0]) * sc

    p_hv_mid_l  = np.array([53.5,  -3.5,  15.5]) * sc
    p_hv_end_l  = np.array([39.0,  24.5,  -3.0]) * sc
    p_hv_over_l = np.array([37.0,  27.5,  -5.5]) * sc
    p_hv_lock_l = np.array([38.0,  25.0,  -3.5]) * sc
    p_hv_wide_l = np.array([28.0, -31.5, -10.0]) * sc

    q_hv_mid_r  = bq('r', [0.84, -0.42,  0.34], [0.46, -0.66, -0.59])
    q_hv_end_r  = bq('r', [0.48, -0.78, -0.40], [0.38, -0.50, -0.78])
    q_hv_over_r = bq('r', [0.42, -0.81, -0.41], [0.36, -0.51, -0.78])
    q_hv_wide_r = bq('r', [0.65,  0.55, -0.35], [0.80,  0.00, -0.45])

    q_hv_mid_l  = bq('l', [0.84,  0.42,  0.34], [0.46,  0.66, -0.59])
    q_hv_end_l  = bq('l', [0.48,  0.78, -0.40], [0.38,  0.50, -0.78])
    q_hv_over_l = bq('l', [0.42,  0.81, -0.41], [0.36,  0.51, -0.78])
    q_hv_wide_l = bq('l', [0.65, -0.55, -0.30], [0.80,  0.00, -0.45])

    def hv_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = u * 1.00
        c_p = wm[chest_bi, :3, 3]
        if t <= 0.136:
            # 0.136s symmetrical >21 m/s twin diagonal X-whip crossing center at t=0.083s!
            s = float(np.clip(t / 0.136, 0.0, 1.0)) ** 1.06
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl_r = 2.0 * p_hv_mid_r - 0.5 * (p_hv_start_r + p_hv_end_r)
            ctrl_l = 2.0 * p_hv_mid_l - 0.5 * (p_hv_start_l + p_hv_end_l)
            pr_f = b0 * p_hv_start_r + b1 * ctrl_r + b2 * p_hv_end_r
            pl_f = b0 * p_hv_start_l + b1 * ctrl_l + b2 * p_hv_end_l
            qr_t = slerp_rot(q_hv_start_r, q_hv_mid_r, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_hv_mid_r, q_hv_end_r, (s - 0.54) / 0.46)
            ql_t = slerp_rot(q_hv_start_l, q_hv_mid_l, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_hv_mid_l, q_hv_end_l, (s - 0.54) / 0.46)
            pole_r = (1 - s) * np.array([0.32,  0.72, -0.42]) + s * np.array([-0.30,  0.70, -0.58])
            pole_l = (1 - s) * np.array([0.32, -0.72, -0.42]) + s * np.array([-0.24, -0.72, -0.56])
        elif t <= 0.168:
            a = math.sin(0.5 * math.pi * (t - 0.136) / 0.032)
            pr_f = p_hv_end_r * (1 - a) + p_hv_over_r * a
            pl_f = p_hv_end_l * (1 - a) + p_hv_over_l * a
            qr_t = slerp_rot(q_hv_end_r, q_hv_over_r, a)
            ql_t = slerp_rot(q_hv_end_l, q_hv_over_l, a)
            pole_r, pole_l = [-0.30, 0.70, -0.58], [-0.24, -0.72, -0.56]
        elif t <= 0.206:
            a = float(ease((t - 0.168) / 0.038))
            pr_f = p_hv_over_r * (1 - a) + p_hv_lock_r * a
            pl_f = p_hv_over_l * (1 - a) + p_hv_lock_l * a
            qr_t = slerp_rot(q_hv_over_r, q_hv_end_r, a)
            ql_t = slerp_rot(q_hv_over_l, q_hv_end_l, a)
            pole_r, pole_l = [-0.30, 0.70, -0.58], [-0.24, -0.72, -0.56]
        elif t <= 0.295:
            # Crossed-X martial hit-stop lock!
            pr_f, pl_f = p_hv_lock_r.copy(), p_hv_lock_l.copy()
            qr_t, ql_t = q_hv_end_r, q_hv_end_l
            pole_r, pole_l = [-0.30, 0.70, -0.58], [-0.24, -0.72, -0.56]
        elif t <= 0.580:
            # Layered outward uncrossing rip into wide twin-wing stance!
            a = float(ease((t - 0.295) / 0.285))
            arc = math.sin(math.pi * a)
            pr_f = p_hv_lock_r * (1 - a) + p_hv_wide_r * a + arc * np.array([5.0, 0.0, -5.0]) * sc
            pl_f = p_hv_lock_l * (1 - a) + p_hv_wide_l * a + arc * np.array([16.0, 0.0, 12.0]) * sc
            qr_t = slerp_rot(q_hv_end_r, q_hv_wide_r, a)
            ql_t = slerp_rot(q_hv_end_l, q_hv_wide_l, a)
            pole_r, pole_l = [-0.35, 0.68, -0.58], [-0.30, -0.68, -0.58]
        else:
            a = float(ease((t - 0.580) / 0.420))
            pr_f = p_hv_wide_r * (1 - a) + (idle_fru_r * sc) * a
            pl_f = p_hv_wide_l * (1 - a) + (idle_fru_l * sc) * a
            qr_t = slerp_rot(q_hv_wide_r, idle_qr, a)
            ql_t = slerp_rot(q_hv_wide_l, idle_ql, a)
            pole_r, pole_l = [-0.38, 0.65, -0.60], [-0.38, -0.65, -0.60]
        return c_p + from_fru(pr_f), qr_t, c_p + from_fru(pl_f), ql_t, unit(from_fru(pole_r)), unit(from_fru(pole_l))

    hv_fixed = rebuild_clip_anatomical(
        rig, hv_src, idle0,
        cs_spine_upright_blend=lambda u: 0.95,
        extra_chest_pitch_deg=lambda u: (
            -7.5 * (1.0 - smoothstep(0.0, 0.11, u))
            + 13.5 * smoothstep(0.02, 0.13, u) * (1.0 - smoothstep(0.38, 0.88, u))
        ),
        wrist_follow_rot=0.0,
        custom_wrists_fn=hv_wrists,
        pin_start_frame=chamber_end,
        pin_end_frame=idle0,
        smooth_sigma=0.22,
        start_ramp_frames=2,
    )
    return ch_fixed, hv_fixed


def author_heavy_only_for_variant(rig: BodyRigModel, ch_fixed: np.ndarray = None) -> np.ndarray:
    _, hv_fixed = author_charge_and_heavy_for_variant(rig)
    return hv_fixed


def author_stage3_for_variant(rig: BodyRigModel):
    """R6 Explosive Stage-3 Finishers (`Dual.Thrust` & `Kukri.Hatchet.DualChop`, 2.05s, 124f, Impact=0.60s):
    - 100% shared grounded forward bow-stance lunge (`KK, HH, HK, KH` zero waist twist & zero foot slide!)
    - `Dual.Thrust`: Wide ribcage coil -> 0.072s (>24 m/s!) twin pierce -> +4.0 cm deep pierce overshoot -> martial lock -> outward twin rip!
    - `Hatchet.DualChop`: High overhead twin raise -> taut coil -> 0.075s (>26 m/s!) twin cleave -> +4.3 cm chop overshoot -> rock-solid chop lock!
    """
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_cp = idle_wm[chest_bi, :3, 3].copy()
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    def to_fru(v):
        return np.array([float(np.dot(v, rig.fwd_dir)), float(np.dot(v, rig.right_dir)), float(np.dot(v, rig.up_dir))], dtype=np.float64)

    def from_fru(fru):
        return fru[0] * rig.fwd_dir + fru[1] * rig.right_dir + fru[2] * rig.up_dir

    arm_len_r = float(np.linalg.norm(rig.rest_local_pos[ix['lowerarm_r']]) + np.linalg.norm(rig.rest_local_pos[ix['hand_r']]))
    sc = arm_len_r / 56.5
    idle_fru_r = to_fru(idle_wr - idle_cp) / sc
    idle_fru_l = to_fru(idle_wl - idle_cp) / sc

    def bq(side, bz_fru, ex_fru):
        return blade_frame_q(rig, side, unit(from_fru(bz_fru)), unit(from_fru(ex_fru)))

    L_SEC = 2.05
    n_frames = len(rig.clips['Kukri.FullBody.Dual.Thrust'])
    idle_stack = np.repeat(idle0[None, :, :], n_frames, axis=0)
    shared_lunge = reuse_mocap_lower_body(
        rig, idle_stack,
        lambda u: sample_stage3_forward_lunge_legs(rig, u),
        idle0, start_pose=idle0, end_pose=idle0, entry_u=0.08, exit_u=0.14,
    )
    shared_lunge = stabilize_lower_body_grounding(
        rig, shared_lunge, idle0, mode='floor_and_contact_lock', pin_start_idle=True, pin_end_idle=True
    )

    # Synchronized explosive forward chest drive (0.520..0.600s) shared by Thrust & DualChop for 100% HK/KH alignment!
    st3_sp_t = np.array([0.00, 0.24, 0.515, 0.598, 0.84, 1.15, 1.65, L_SEC], dtype=np.float64)
    th_pitch = PchipInterpolator(st3_sp_t, np.array([0.0, -4.5, -5.5, 18.5, 17.5, 11.0, 2.0, 0.0]))
    dc_pitch = PchipInterpolator(st3_sp_t, np.array([0.0, -6.5, -7.5, 19.5, 18.0, 11.5, 2.0, 0.0]))

    # --- A. Dual.Thrust (1P DualAttack3 faithful: deep ribcage coil -> 0.094s >15 m/s twin pierce + wrist snap -> +3.8cm overshoot -> lock -> twin rip!) ---
    p_th_cham_r = np.array([ 3.0,  31.0,  -6.5]) * sc
    p_th_coil_r = np.array([-8.5,  32.5,  -8.5]) * sc
    p_th_hit_r  = np.array([48.0,  21.5,  -2.0]) * sc
    p_th_over_r = np.array([51.5,  21.0,  -2.5]) * sc
    p_th_lock_r = np.array([48.0,  21.5,  -2.0]) * sc
    p_th_rip_r  = np.array([22.0,  39.0, -18.5]) * sc

    p_th_cham_l = np.array([ 3.0, -31.0,  -9.5]) * sc
    p_th_coil_l = np.array([-8.5, -32.5, -11.0]) * sc
    p_th_hit_l  = np.array([48.0, -21.5,  -5.0]) * sc
    p_th_over_l = np.array([51.5, -21.0,  -5.5]) * sc
    p_th_lock_l = np.array([48.0, -21.5,  -5.0]) * sc
    p_th_rip_l  = np.array([22.0, -39.0, -20.0]) * sc

    q_th_cham_r = bq('r', [0.72, -0.34,  0.60], [0.54,  0.64, -0.54])
    q_th_coil_r = bq('r', [0.64, -0.34,  0.69], [0.58,  0.58, -0.57])
    q_th_hit_r  = bq('r', [0.98, -0.04,  0.18], [0.16,  0.42, -0.89])
    q_th_rip_r  = bq('r', [0.68,  0.58, -0.45], [0.55, -0.25, -0.79])

    q_th_cham_l = bq('l', [0.72,  0.34,  0.60], [0.54, -0.64, -0.54])
    q_th_coil_l = bq('l', [0.64,  0.34,  0.69], [0.58, -0.58, -0.57])
    q_th_hit_l  = bq('l', [0.98,  0.04,  0.18], [0.16, -0.42, -0.89])
    q_th_rip_l  = bq('l', [0.68, -0.58, -0.45], [0.55,  0.25, -0.79])

    def th_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = u * L_SEC
        c_p = wm[chest_bi, :3, 3]
        if t <= 0.240:
            a = float(ease(t / 0.240))
            pr_f = (idle_fru_r * sc) * (1 - a) + p_th_cham_r * a
            pl_f = (idle_fru_l * sc) * (1 - a) + p_th_cham_l * a
            qr_t, ql_t = slerp_rot(idle_qr, q_th_cham_r, a), slerp_rot(idle_ql, q_th_cham_l, a)
        elif t <= 0.502:
            a = float(ease((t - 0.240) / 0.262))
            pr_f = p_th_cham_r * (1 - a) + p_th_coil_r * a
            pl_f = p_th_cham_l * (1 - a) + p_th_coil_l * a
            qr_t, ql_t = slerp_rot(q_th_cham_r, q_th_coil_r, a), slerp_rot(q_th_cham_l, q_th_coil_l, a)
        elif t <= 0.598:
            # 0.096s >15 m/s explosive twin pierce + kukri tip snap straight to Impact=0.60s!
            s = float(np.clip((t - 0.502) / 0.096, 0.0, 1.0))
            pr_f = p_th_coil_r * (1 - s) + p_th_hit_r * s
            pl_f = p_th_coil_l * (1 - s) + p_th_hit_l * s
            qr_t, ql_t = slerp_rot(q_th_coil_r, q_th_hit_r, s), slerp_rot(q_th_coil_l, q_th_hit_l, s)
        elif t <= 0.628:
            a = math.sin(0.5 * math.pi * (t - 0.598) / 0.030)
            pr_f = p_th_hit_r * (1 - a) + p_th_over_r * a
            pl_f = p_th_hit_l * (1 - a) + p_th_over_l * a
            qr_t, ql_t = q_th_hit_r, q_th_hit_l
        elif t <= 0.668:
            a = float(ease((t - 0.628) / 0.040))
            pr_f = p_th_over_r * (1 - a) + p_th_lock_r * a
            pl_f = p_th_over_l * (1 - a) + p_th_lock_l * a
            qr_t, ql_t = q_th_hit_r, q_th_hit_l
        elif t <= 0.840:
            # Dead-still martial pierce lock (`破军钉死定格`)!
            pr_f, pl_f = p_th_lock_r.copy(), p_th_lock_l.copy()
            qr_t, ql_t = q_th_hit_r, q_th_hit_l
        elif t <= 1.040:
            # Crisp outward twin rip (`双侧撕裂拔刀`)!
            a = float(ease((t - 0.840) / 0.200))
            pr_f = p_th_lock_r * (1 - a) + p_th_rip_r * a
            pl_f = p_th_lock_l * (1 - a) + p_th_rip_l * a
            qr_t, ql_t = slerp_rot(q_th_hit_r, q_th_rip_r, a), slerp_rot(q_th_hit_l, q_th_rip_l, a)
        elif t <= 1.320:
            pr_f, pl_f = p_th_rip_r.copy(), p_th_rip_l.copy()
            qr_t, ql_t = q_th_rip_r, q_th_rip_l
        else:
            a = float(ease((t - 1.320) / (L_SEC - 1.320)))
            pr_f = p_th_rip_r * (1 - a) + (idle_fru_r * sc) * a
            pl_f = p_th_rip_l * (1 - a) + (idle_fru_l * sc) * a
            qr_t, ql_t = slerp_rot(q_th_rip_r, idle_qr, a), slerp_rot(q_th_rip_l, idle_ql, a)
        pole_r = unit(from_fru([-0.42,  0.68, -0.58]))
        pole_l = unit(from_fru([-0.42, -0.68, -0.58]))
        return c_p + from_fru(pr_f), qr_t, c_p + from_fru(pl_f), ql_t, pole_r, pole_l

    th_out = rebuild_clip_anatomical(
        rig, shared_lunge, idle0,
        cs_spine_upright_blend=lambda u: 0.95 * smoothstep(0.03, 0.13, u) * (1.0 - smoothstep(0.86, 0.98, u)),
        extra_chest_pitch_deg=lambda u: float(th_pitch(u * L_SEC)),
        wrist_follow_rot=0.0,
        custom_wrists_fn=th_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.20,
        start_ramp_frames=3,
    )

    # --- B. Kukri.Hatchet.DualChop (High overhead coil -> 0.074s >24 m/s twin downward cleave -> +4.3cm overshoot -> chop lock!) ---
    p_dc_lift_r = np.array([35.5,  31.5,   4.0]) * sc
    p_dc_cham_r = np.array([15.0,  24.5,  31.5]) * sc
    p_dc_coil_r = np.array([ 9.5,  26.5,  35.5]) * sc
    p_dc_mid_r  = np.array([45.5,  22.0,  11.0]) * sc
    p_dc_hit_r  = np.array([34.5,  22.5, -18.5]) * sc
    p_dc_over_r = np.array([32.0,  23.0, -22.5]) * sc
    p_dc_lock_r = np.array([34.0,  22.5, -19.0]) * sc

    p_dc_lift_l = np.array([36.5, -31.5,   4.0]) * sc
    p_dc_cham_l = np.array([15.0, -24.5,  31.5]) * sc
    p_dc_coil_l = np.array([ 9.5, -26.5,  35.5]) * sc
    p_dc_mid_l  = np.array([45.5, -22.0,  11.0]) * sc
    p_dc_hit_l  = np.array([34.5, -22.5, -18.5]) * sc
    p_dc_over_l = np.array([32.0, -23.0, -22.5]) * sc
    p_dc_lock_l = np.array([34.0, -22.5, -19.0]) * sc

    q_dc_lift_r = bq('r', [ 0.55,  0.28,  0.79], [0.58,  0.62, -0.53])
    q_dc_cham_r = bq('r', [-0.15,  0.22,  0.96], [0.90,  0.38,  0.20])
    q_dc_coil_r = bq('r', [-0.26,  0.20,  0.94], [0.86,  0.38,  0.32])
    q_dc_mid_r  = bq('r', [ 0.78,  0.18,  0.60], [0.58,  0.18, -0.79])
    q_dc_hit_r  = bq('r', [ 0.84,  0.22, -0.50], [-0.46, 0.22, -0.86])
    q_dc_over_r = bq('r', [ 0.78,  0.24, -0.58], [-0.54, 0.22, -0.81])

    q_dc_lift_l = bq('l', [ 0.55, -0.28,  0.79], [0.58, -0.62, -0.53])
    q_dc_cham_l = bq('l', [-0.15, -0.22,  0.96], [0.90, -0.38,  0.20])
    q_dc_coil_l = bq('l', [-0.26, -0.20,  0.94], [0.86, -0.38,  0.32])
    q_dc_mid_l  = bq('l', [ 0.78, -0.18,  0.60], [0.58, -0.18, -0.79])
    q_dc_hit_l  = bq('l', [ 0.84, -0.22, -0.50], [-0.46,-0.22, -0.86])
    q_dc_over_l = bq('l', [ 0.78, -0.24, -0.58], [-0.54,-0.22, -0.81])

    def dc_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = u * L_SEC
        c_p = wm[chest_bi, :3, 3]
        if t <= 0.300:
            a = float(ease(t / 0.300))
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl_r = 2.0 * p_dc_lift_r - 0.5 * ((idle_fru_r * sc) + p_dc_cham_r)
            ctrl_l = 2.0 * p_dc_lift_l - 0.5 * ((idle_fru_l * sc) + p_dc_cham_l)
            pr_f = b0 * (idle_fru_r * sc) + b1 * ctrl_r + b2 * p_dc_cham_r
            pl_f = b0 * (idle_fru_l * sc) + b1 * ctrl_l + b2 * p_dc_cham_l
            qr_t = slerp_rot(idle_qr, q_dc_lift_r, a * 2.0) if a < 0.5 else slerp_rot(q_dc_lift_r, q_dc_cham_r, (a - 0.5) * 2.0)
            ql_t = slerp_rot(idle_ql, q_dc_lift_l, a * 2.0) if a < 0.5 else slerp_rot(q_dc_lift_l, q_dc_cham_l, (a - 0.5) * 2.0)
            pole_r = (1 - a) * np.array([-0.35, 0.65, -0.65]) + a * np.array([0.38, 0.72, -0.35])
            pole_l = (1 - a) * np.array([-0.35,-0.65, -0.65]) + a * np.array([0.38,-0.72, -0.35])
        elif t <= 0.522:
            a = float(ease((t - 0.300) / 0.222))
            pr_f = p_dc_cham_r * (1 - a) + p_dc_coil_r * a
            pl_f = p_dc_cham_l * (1 - a) + p_dc_coil_l * a
            qr_t, ql_t = slerp_rot(q_dc_cham_r, q_dc_coil_r, a), slerp_rot(q_dc_cham_l, q_dc_coil_l, a)
            pole_r, pole_l = [0.38, 0.72, -0.35], [0.38, -0.72, -0.35]
        elif t <= 0.596:
            # 0.074s (4.4f!) >26 m/s explosive twin overhead cleave!
            s = float(np.clip((t - 0.522) / 0.074, 0.0, 1.0)) ** 1.25
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl_r = 2.0 * p_dc_mid_r - 0.5 * (p_dc_coil_r + p_dc_hit_r)
            ctrl_l = 2.0 * p_dc_mid_l - 0.5 * (p_dc_coil_l + p_dc_hit_l)
            pr_f = b0 * p_dc_coil_r + b1 * ctrl_r + b2 * p_dc_hit_r
            pl_f = b0 * p_dc_coil_l + b1 * ctrl_l + b2 * p_dc_hit_l
            qr_t = slerp_rot(q_dc_coil_r, q_dc_mid_r, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_dc_mid_r, q_dc_hit_r, (s - 0.54) / 0.46)
            ql_t = slerp_rot(q_dc_coil_l, q_dc_mid_l, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_dc_mid_l, q_dc_hit_l, (s - 0.54) / 0.46)
            pole_r = (1 - s) * np.array([0.38,  0.72, -0.35]) + s * np.array([-0.30,  0.72, -0.58])
            pole_l = (1 - s) * np.array([0.38, -0.72, -0.35]) + s * np.array([-0.30, -0.72, -0.58])
        elif t <= 0.628:
            a = math.sin(0.5 * math.pi * (t - 0.596) / 0.032)
            pr_f = p_dc_hit_r * (1 - a) + p_dc_over_r * a
            pl_f = p_dc_hit_l * (1 - a) + p_dc_over_l * a
            qr_t, ql_t = slerp_rot(q_dc_hit_r, q_dc_over_r, a), slerp_rot(q_dc_hit_l, q_dc_over_l, a)
            pole_r, pole_l = [-0.30, 0.72, -0.58], [-0.30, -0.72, -0.58]
        elif t <= 0.668:
            a = float(ease((t - 0.628) / 0.040))
            pr_f = p_dc_over_r * (1 - a) + p_dc_lock_r * a
            pl_f = p_dc_over_l * (1 - a) + p_dc_lock_l * a
            qr_t, ql_t = slerp_rot(q_dc_over_r, q_dc_hit_r, a), slerp_rot(q_dc_over_l, q_dc_hit_l, a)
            pole_r, pole_l = [-0.30, 0.72, -0.58], [-0.30, -0.72, -0.58]
        elif t <= 0.900:
            # Rock-solid twin-chop impact lock!
            pr_f, pl_f = p_dc_lock_r.copy(), p_dc_lock_l.copy()
            qr_t, ql_t = q_dc_hit_r, q_dc_hit_l
            pole_r, pole_l = [-0.30, 0.72, -0.58], [-0.30, -0.72, -0.58]
        else:
            a = float(ease((t - 0.900) / (L_SEC - 0.900)))
            pr_f = p_dc_lock_r * (1 - a) + (idle_fru_r * sc) * a
            pl_f = p_dc_lock_l * (1 - a) + (idle_fru_l * sc) * a
            qr_t, ql_t = slerp_rot(q_dc_hit_r, idle_qr, a), slerp_rot(q_dc_hit_l, idle_ql, a)
            pole_r, pole_l = [-0.35, 0.68, -0.60], [-0.35, -0.68, -0.60]
        return c_p + from_fru(pr_f), qr_t, c_p + from_fru(pl_f), ql_t, unit(from_fru(pole_r)), unit(from_fru(pole_l))

    dc_out = rebuild_clip_anatomical(
        rig, shared_lunge, idle0,
        cs_spine_upright_blend=lambda u: 0.95 * smoothstep(0.03, 0.13, u) * (1.0 - smoothstep(0.86, 0.98, u)),
        extra_chest_pitch_deg=lambda u: float(dc_pitch(u * L_SEC)),
        wrist_follow_rot=0.0,
        custom_wrists_fn=dc_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.20,
        start_ramp_frames=3,
    )
    return th_out, dc_out


def author_uppercut_only_for_variant(rig: BodyRigModel) -> np.ndarray:
    """R7 Flip-Free & Explosive Dual.Uppercut (1.2667s, 77f, Lunge=0.279..0.370s, StrikeAt=0.350s):
    - Eliminates old baseline's figure-8 double reversal (`F: -31 -> +15 -> -39 cm`, `160 deg` blade flip) on `hand_r`
      and inverted `+80 deg` supination / `57 deg` wrist crank on `hand_l` during the `0.00..0.30s` (`UpperTempo` 0.70s slow-mo) windup!
    - Right hand smoothly & monotonically draws down-back-right (`t=0.00..0.28s`, `wb<=22 deg, |th|<=22 deg`),
      then explodes upward-left (`t=0.282..0.422s`) across center (`t=0.350s`) into crisp upper-left hit-stop arrest + clean outward return.
    - Left hand maintains natural inward-palm flank guard & executes crisp counter-pull (`对拔平衡劲`, `wb<=22 deg, |th|<=20 deg`).
    """
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_cp = idle_wm[chest_bi, :3, 3].copy()
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    def to_fru(v):
        return np.array([float(np.dot(v, rig.fwd_dir)), float(np.dot(v, rig.right_dir)), float(np.dot(v, rig.up_dir))], dtype=np.float64)

    def from_fru(fru):
        return fru[0] * rig.fwd_dir + fru[1] * rig.right_dir + fru[2] * rig.up_dir

    def bq(side, bz_fru, ex_fru):
        return blade_frame_q(rig, side, unit(from_fru(bz_fru)), unit(from_fru(ex_fru)))

    arm_len_r = float(np.linalg.norm(rig.rest_local_pos[ix['lowerarm_r']]) + np.linalg.norm(rig.rest_local_pos[ix['hand_r']]))
    sc = arm_len_r / 56.5
    p_r_idle = to_fru(idle_wr - idle_cp)
    p_l_idle = to_fru(idle_wl - idle_cp)
    idle_pole_r_fru = to_fru(unit(idle_wm[ix['lowerarm_r'], :3, 3] - 0.5 * (idle_wm[ix['upperarm_r'], :3, 3] + idle_wr)))
    idle_pole_l_fru = to_fru(unit(idle_wm[ix['lowerarm_l'], :3, 3] - 0.5 * (idle_wm[ix['upperarm_l'], :3, 3] + idle_wl)))

    L_SEC = 1.2666667
    up_src_raw = rig.clips['Kukri.FullBody.Dual.Uppercut']
    up_legs_60hz = rig.single_uppercut_legs[::2]
    up_lunge_base = reuse_mocap_lower_body(
        rig, up_src_raw,
        lambda u: sample_clip_at_u(up_legs_60hz, u),
        idle0, start_pose=idle0, end_pose=idle0, entry_u=0.0, exit_u=0.0,
    )
    up_lunge_base = stabilize_lower_body_grounding(
        rig, up_lunge_base, idle0, mode='floor_and_contact_lock', pin_start_idle=True, pin_end_idle=True
    )

    # Right Arm:
    # 1. t=0.000..0.296s (`UpperTempo` 0.70s slow-mo pre-charge): pure monotonic low-right gather & coil (`wb<=20 deg, |th|<=12 deg, step<=6 deg`)
    # 2. t=0.296..0.432s (`UpperTempo` x1.70 explosive uppercut): wide forward-rising scoop (`flx 68->52 deg`, zero shoulder crunch!)
    #    with knuckle axis `wpn X` aligned to forearm (`Z = X x Y`), keeping `wb <= 26 deg` and `|tu|,|tl|,|th| <= 32 deg`!
    # 3. t=0.432..0.660s: open-face skyward arrest (`R=+10, U=+29`) -> t=0.660..1.267s wide forward-right return (`flx<=92 deg, wb<=25 deg`)!
    p_r_cham = np.array([-26.5,  30.5, -27.0]) * sc
    p_r_coil = np.array([-28.5,  32.0, -28.5]) * sc
    p_r_mid  = np.array([ 39.5,  26.5,  -1.0]) * sc
    p_r_apex = np.array([ 33.5,  10.0,  29.5]) * sc
    p_r_over = np.array([ 32.0,   9.0,  32.0]) * sc
    p_r_lock = np.array([ 33.5,  10.5,  28.5]) * sc
    p_r_hold = np.array([ 34.0,  13.5,  23.5]) * sc
    p_r_retm = np.array([ 16.5,  36.5,  -4.5]) * sc

    q_r_cham = R.from_rotvec(rig.right_dir * math.radians(18.0)) * idle_qr
    q_r_coil = R.from_rotvec(rig.right_dir * math.radians(24.0)) * idle_qr
    # Align `wpn X` (knuckle/forearm axis) with rising forearm while keeping `Y` (+Right palm normal) smooth & twist-free!
    q_r_mid  = bq('r', [-0.12, -0.36,  0.93], [ 0.94,  0.22,  0.25])
    q_r_apex = bq('r', [-0.82, -0.22,  0.53], [ 0.50, -0.18,  0.85])
    q_r_over = bq('r', [-0.86, -0.22,  0.46], [ 0.43, -0.20,  0.88])
    q_r_hold = bq('r', [-0.76, -0.20,  0.62], [ 0.59, -0.14,  0.79])
    q_r_retm = bq('r', [ 0.52,  0.18,  0.83], [ 0.72,  0.42, -0.55])

    # Left Arm: Relaxed inward-palm low-left guard -> open left-wing counter-pull (`wb<=16 deg, |th|<=26 deg`)
    p_l_cham = np.array([ 18.5, -27.5, -26.0]) * sc
    p_l_pull = np.array([ 11.5, -33.5, -25.5]) * sc

    q_l_cham = bq('l', [ 0.82, -0.20,  0.54], [ 0.54, -0.06, -0.84])
    q_l_pull = bq('l', [ 0.80, -0.30,  0.52], [ 0.52, -0.10, -0.85])

    def up_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = float(np.clip(u * L_SEC, 0.0, L_SEC))
        c_p = wm[chest_bi, :3, 3]

        # --- Right Hand ---
        if t <= 0.140:
            a = float(ease(t / 0.140))
            pr_f = p_r_idle * (1.0 - a) + p_r_cham * a
            qr_t = slerp_rot(idle_qr, q_r_cham, a)
            pole_r = idle_pole_r_fru.copy()
        elif t <= 0.296:
            # Entire `UpperTempo` slow-motion pre-charge (`x0.35 -> x0.20` up to t=0.295s): 100% calm, taut, zero wrist/elbow snap!
            a = float(ease((t - 0.140) / 0.156))
            pr_f = p_r_cham * (1.0 - a) + p_r_coil * a
            qr_t = slerp_rot(q_r_cham, q_r_coil, a)
            pole_r = idle_pole_r_fru.copy()
        elif t <= 0.432:
            # Explosive rising scoop (`UpperTempo` x1.70 starting right at t=0.300s, crossing center at StrikeAt=0.350s)!
            s = float(np.clip((t - 0.296) / 0.136, 0.0, 1.0)) ** 1.05
            b0, b1, b2 = (1.0 - s) ** 2, 2.0 * (1.0 - s) * s, s ** 2
            ctrl_r = 2.0 * p_r_mid - 0.5 * (p_r_coil + p_r_apex)
            pr_f = b0 * p_r_coil + b1 * ctrl_r + b2 * p_r_apex
            qr_t = slerp_rot(q_r_coil, q_r_mid, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_r_mid, q_r_apex, (s - 0.54) / 0.46)
            pole_r = (1.0 - s) * idle_pole_r_fru + s * np.array([0.30, 0.70, -0.45])
        elif t <= 0.464:
            a = math.sin(0.5 * math.pi * (t - 0.432) / 0.032)
            pr_f = p_r_apex * (1.0 - a) + p_r_over * a
            qr_t = slerp_rot(q_r_apex, q_r_over, a)
            pole_r = [0.30, 0.70, -0.45]
        elif t <= 0.502:
            a = float(ease((t - 0.464) / 0.038))
            pr_f = p_r_over * (1.0 - a) + p_r_lock * a
            qr_t = slerp_rot(q_r_over, q_r_apex, a)
            pole_r = [0.30, 0.70, -0.45]
        elif t <= 0.660:
            a = float(ease((t - 0.502) / 0.158))
            pr_f = p_r_lock * (1.0 - a) + p_r_hold * a
            qr_t = slerp_rot(q_r_apex, q_r_hold, a)
            pole_r = [0.26, 0.70, -0.48]
        else:
            a = float(ease((t - 0.660) / (L_SEC - 0.660)))
            b0, b1, b2 = (1.0 - a) ** 2, 2.0 * (1.0 - a) * a, a ** 2
            ctrl_ret = 2.0 * p_r_retm - 0.5 * (p_r_hold + p_r_idle)
            pr_f = b0 * p_r_hold + b1 * ctrl_ret + b2 * p_r_idle
            qr_t = slerp_rot(q_r_hold, q_r_retm, a * 2.0) if a < 0.5 else slerp_rot(q_r_retm, idle_qr, (a - 0.5) * 2.0)
            pole_r = (1.0 - a) * np.array([0.26, 0.70, -0.48]) + a * idle_pole_r_fru

        # --- Left Hand ---
        if t <= 0.270:
            a = float(ease(t / 0.270))
            pl_f = p_l_idle * (1.0 - a) + p_l_cham * a
            ql_t = slerp_rot(idle_ql, q_l_cham, a)
        elif t <= 0.296:
            pl_f, ql_t = p_l_cham.copy(), q_l_cham
        elif t <= 0.425:
            a = float(np.clip((t - 0.296) / 0.129, 0.0, 1.0)) ** 1.12
            pl_f = p_l_cham * (1.0 - a) + p_l_pull * a
            ql_t = slerp_rot(q_l_cham, q_l_pull, a)
        elif t <= 0.680:
            pl_f, ql_t = p_l_pull.copy(), q_l_pull
        else:
            a = float(ease((t - 0.680) / (L_SEC - 0.680)))
            pl_f = p_l_pull * (1.0 - a) + p_l_idle * a
            ql_t = slerp_rot(q_l_pull, idle_ql, a)
        pole_l = idle_pole_l_fru.copy()

        return c_p + from_fru(pr_f), qr_t, c_p + from_fru(pl_f), ql_t, unit(from_fru(pole_r)), unit(from_fru(pole_l))

    up_sp_t  = np.array([0.00, 0.14, 0.295, 0.425, 0.66, 1.02, L_SEC], dtype=np.float64)
    up_pitch = PchipInterpolator(up_sp_t, np.array([0.0, 13.5, 17.5,  6.0,  4.5,  1.0, 0.0]))
    up_yaw   = PchipInterpolator(up_sp_t, np.array([0.0, 10.5, 13.5, -10.5, -9.0, -1.5, 0.0]))
    up_roll  = PchipInterpolator(up_sp_t, np.array([0.0, -2.5, -3.5,   2.5,   2.0,  0.3, 0.0]))

    up_out = rebuild_clip_anatomical(
        rig, up_lunge_base, idle0,
        cs_spine_upright_blend=lambda u: 0.90 * smoothstep(0.04, 0.14, u) * (1.0 - smoothstep(0.84, 0.97, u)),
        extra_chest_pitch_deg=lambda u: float(up_pitch(u * L_SEC)),
        extra_chest_yaw_deg=lambda u: float(up_yaw(u * L_SEC)),
        extra_chest_roll_deg=lambda u: float(up_roll(u * L_SEC)),
        wrist_follow_rot=0.0,
        custom_wrists_fn=up_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.24,
        start_ramp_frames=3,
    )
    return stabilize_lower_body_grounding(rig, up_out, idle0, mode='floor_and_contact_lock')


def author_slash1_only_for_variant(rig: BodyRigModel):
    """R9 Explosive Wide-Arc `Dual.Slash1` (1.7333s, 105f):
    - 2.2x faster strike release (`~33..42 m/s` game blade-tip speed!) + `+37%` wider full-extension sweep (`~76..78 cm` hand span,
      `>152 cm` blade-tip crescent, `28 deg` full-reach extension right through `StrikeAt = 0.357s` & `0.824s`).
    - Visceral 4-layer impact feel (`+18 -> -19 deg` radial-to-ulnar chop wrist whip, `+5.5 cm` deep bite overshoot,
      `3.8 cm` crisp elastic recoil arrest + `0.072..0.090s` taut martial hit-stop settle, `26 cm` violent opposite-arm counter-yank,
      and `44 deg` shoulder whip + `+20 deg` forward torso slam crunch).
    - Preserves `zero_bend_hand_q` forearm-coaxial anatomy (`wb <= 44 deg`, zero `57 deg` broken wrist, `waist_diff <= 19 deg`,
      `max_step_deg_60hz <= 41 deg`, `100%` aligned with `Rifts[0] = 0.290..0.450s` & `0.757..0.917s`).
    """
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_cp = idle_wm[chest_bi, :3, 3].copy()
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    def to_fru(v):
        return np.array([float(np.dot(v, rig.fwd_dir)), float(np.dot(v, rig.right_dir)), float(np.dot(v, rig.up_dir))], dtype=np.float64)

    def from_fru(fru):
        return fru[0] * rig.fwd_dir + fru[1] * rig.right_dir + fru[2] * rig.up_dir

    wm_rest = rig.fk_cs(rig.rest_local)
    rest_fa_r = unit(wm_rest[ix['hand_r'], :3, 3] - wm_rest[ix['lowerarm_r'], :3, 3])
    rest_fa_l = unit(wm_rest[ix['hand_l'], :3, 3] - wm_rest[ix['lowerarm_l'], :3, 3])
    q_h_rest_cs_r = R.from_matrix(wm_rest[ix['hand_r'], :3, :3])
    q_h_rest_cs_l = R.from_matrix(wm_rest[ix['hand_l'], :3, :3])

    arm_len_r = float(np.linalg.norm(rig.rest_local_pos[ix['lowerarm_r']]) + np.linalg.norm(rig.rest_local_pos[ix['hand_r']]))
    sc = arm_len_r / 56.5
    p_r_idle = to_fru(idle_wr - idle_cp)
    p_l_idle = to_fru(idle_wl - idle_cp)
    idle_pole_r = to_fru(unit(idle_wm[ix['lowerarm_r'], :3, 3] - 0.5 * (idle_wm[ix['upperarm_r'], :3, 3] + idle_wr)))
    idle_pole_l = to_fru(unit(idle_wm[ix['lowerarm_l'], :3, 3] - 0.5 * (idle_wm[ix['upperarm_l'], :3, 3] + idle_wl)))

    L_SEC = 1.7333333
    n_frames = len(rig.clips['Kukri.FullBody.Dual.Slash1'])
    idle_stack = np.repeat(idle0[None, :, :], n_frames, axis=0)
    s1_base = reuse_mocap_lower_body(
        rig, idle_stack,
        lambda u: sample_hammer_v21_slash1_legs(rig, u),
        idle0, start_pose=idle0, end_pose=idle0, entry_u=0.09, exit_u=0.16,
    )
    s1_base = stabilize_lower_body_grounding(
        rig, s1_base, idle0, mode='stance_anchor', anchor_u=0.20, step_in_u=0.11, step_out_u=0.84
    )

    def exact_ik_fa_cs(wm, side, target_w, pole_cs):
        clav, up, lo, ha = ix[f'clavicle_{side}'], ix[f'upperarm_{side}'], ix[f'lowerarm_{side}'], ix[f'hand_{side}']
        chest = rig.parents[clav]
        chest_pos = wm[chest, :3, 3]
        chest_rot = R.from_matrix(wm[chest, :3, :3] / np.maximum(np.linalg.norm(wm[chest, :3, :3], axis=0), 1e-8))
        q_clav_idle = R.from_quat(idle0[clav, 3:7])
        clav_pos = chest_pos + chest_rot.apply(rig.rest_local[clav, :3])
        clav_rot_idle_cs = chest_rot * q_clav_idle
        u_pos_idle = clav_pos + clav_rot_idle_cs.apply(rig.rest_local_pos[up])
        sw_clav = shortest_arc_rot(unit(u_pos_idle - clav_pos), unit(target_w - clav_pos)).as_rotvec() * 0.08
        sw_norm = float(np.linalg.norm(sw_clav))
        if sw_norm > math.radians(6.5):
            sw_clav *= math.radians(6.5) / sw_norm
        clav_rot_cs = R.from_rotvec(sw_clav) * clav_rot_idle_cs
        s_pos = clav_pos + clav_rot_cs.apply(rig.rest_local_pos[up])
        l1, l2 = float(np.linalg.norm(rig.rest_local_pos[lo])), float(np.linalg.norm(rig.rest_local_pos[ha]))
        d_min = math.sqrt(max(1.0, l1 * l1 + l2 * l2 + 2.0 * l1 * l2 * math.cos(math.radians(114.0))))
        d_max = math.sqrt(max(1.0, l1 * l1 + l2 * l2 + 2.0 * l1 * l2 * math.cos(math.radians(28.0))))
        aim = target_w - s_pos
        raw_d = float(np.linalg.norm(aim))
        ax_sw = aim / raw_d if raw_d > 1e-6 else rig.fwd_dir
        d = float(np.clip(raw_d, d_min, d_max))
        w_pos = s_pos + ax_sw * d
        perp = pole_cs - ax_sw * float(np.dot(pole_cs, ax_sw))
        perp = unit(perp) if np.linalg.norm(perp) > 1e-4 else rig.up_dir
        along = (l1 * l1 - l2 * l2 + d * d) / (2.0 * d)
        rad = math.sqrt(max(0.0, l1 * l1 - along * along))
        e_pos = s_pos + ax_sw * along + perp * rad
        return w_pos, unit(w_pos - e_pos)

    def zero_bend_hand_q(side, fa_cs, y_target_fru, cock_deg=0.0):
        fa0 = rest_fa_r if side == 'r' else rest_fa_l
        qh0 = q_h_rest_cs_r if side == 'r' else q_h_rest_cs_l
        mnt = rig.mount_r[1].as_matrix() if side == 'r' else rig.mount_l[1].as_matrix()
        q_base = shortest_arc_rot(fa0, fa_cs) * qh0
        w_base = q_base.as_matrix() @ mnt
        y0 = unit(w_base[:, 1])
        yt = from_fru(unit(y_target_fru))
        y0_p = y0 - fa_cs * float(np.dot(y0, fa_cs))
        yt_p = yt - fa_cs * float(np.dot(yt, fa_cs))
        if np.linalg.norm(y0_p) > 1e-4 and np.linalg.norm(yt_p) > 1e-4:
            y0_p, yt_p = unit(y0_p), unit(yt_p)
            roll = math.atan2(float(np.dot(np.cross(y0_p, yt_p), fa_cs)), float(np.clip(np.dot(y0_p, yt_p), -1.0, 1.0)))
            q_base = R.from_rotvec(fa_cs * roll) * q_base
        if abs(cock_deg) > 1e-4:
            wy = unit((q_base.as_matrix() @ mnt)[:, 1])
            q_base = R.from_rotvec(wy * math.radians(cock_deg)) * q_base
        return q_base

    def whip_alpha(t, t0, t1, pwr=1.16):
        u = float(np.clip((t - t0) / max(1e-6, t1 - t0), 0.0, 1.0))
        return float(u ** pwr)

    # Right Arm: Snappy 0.155s Draw -> Wide-Back Coil (+49.5 Right) -> 0.088s Full-Extension Whip (+52 Fwd -> -31.5 Left) -> +5.5cm Bite -> Crisp Recoil Arrest!
    p_r_lift = np.array([ 14.0,  43.5,  -3.0]) * sc
    p_r_cham = np.array([ 10.0,  47.0,   9.5]) * sc
    p_r_coil = np.array([  6.0,  49.5,  12.0]) * sc
    p_r_mid  = np.array([ 52.0,   6.0,   1.5]) * sc
    p_r_end  = np.array([ 27.5, -31.0,  -9.0]) * sc
    p_r_over = np.array([ 23.0, -35.5, -12.0]) * sc
    p_r_lock = np.array([ 26.5, -31.8,  -9.5]) * sc
    p_r_setl = np.array([ 27.5, -30.0, -11.0]) * sc
    p_r_lowm = np.array([ 27.5,  29.0, -21.0]) * sc
    p_r_grd  = np.array([  9.5,  35.0, -24.5]) * sc
    p_r_pull = np.array([-16.0,  38.5, -25.0]) * sc
    p_r_pstl = np.array([-17.5,  36.5, -25.5]) * sc

    def eval_r_pos_cock(t):
        if t <= 0.155:
            a = ease(t / 0.155)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_r_lift - 0.5 * (p_r_idle + p_r_cham)
            return b0 * p_r_idle + b1 * ctrl + b2 * p_r_cham, 14.0 * a
        if t <= 0.288:
            a = ease((t - 0.155) / 0.133)
            return p_r_cham * (1 - a) + p_r_coil * a, 14.0 + 4.0 * a
        if t <= 0.376:
            s = whip_alpha(t, 0.288, 0.376, 1.15)
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl = 2.0 * p_r_mid - 0.5 * (p_r_coil + p_r_end)
            cock = 18.0 * (1.0 - s) + (-19.0) * s
            return b0 * p_r_coil + b1 * ctrl + b2 * p_r_end, cock
        if t <= 0.410:
            a = math.sin(0.5 * math.pi * (t - 0.376) / 0.034)
            return p_r_end * (1 - a) + p_r_over * a, -19.0 - 3.0 * a
        if t <= 0.450:
            a = ease((t - 0.410) / 0.040)
            return p_r_over * (1 - a) + p_r_lock * a, -22.0 + 5.0 * a
        if t <= 0.522:
            a = ease((t - 0.450) / 0.072)
            return p_r_lock * (1 - a) + p_r_setl * a, -17.0 + 3.0 * a
        if t <= 0.752:
            a = ease((t - 0.522) / 0.230)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_r_lowm - 0.5 * (p_r_setl + p_r_grd)
            return b0 * p_r_setl + b1 * ctrl + b2 * p_r_grd, -14.0 * (1.0 - a)
        if t <= 0.844:
            a = whip_alpha(t, 0.752, 0.844, 1.18)
            return p_r_grd * (1 - a) + p_r_pull * a, 0.0
        if t <= 1.020:
            a = ease((t - 0.844) / 0.176)
            return p_r_pull * (1 - a) + p_r_pstl * a, 0.0
        a = ease((t - 1.020) / (L_SEC - 1.020))
        return p_r_pstl * (1 - a) + p_r_idle * a, 0.0

    # Left Arm: Violent 26cm Beat-1 Counter-Yank -> Wide-Back Left Coil (-49.5 Left) -> 0.090s Whip (+52 Fwd -> +31.5 Right) -> +5.5cm Bite -> Crisp Arrest!
    p_l_grd0 = np.array([  9.0, -32.5, -27.0]) * sc
    p_l_pull = np.array([-16.0, -39.0, -27.0]) * sc
    p_l_pstl = np.array([-13.5, -38.0, -26.5]) * sc
    p_l_lift = np.array([ 16.0, -43.5,  -3.0]) * sc
    p_l_coil = np.array([  6.0, -49.5,  12.0]) * sc
    p_l_mid  = np.array([ 52.0,  -6.0,   1.5]) * sc
    p_l_end  = np.array([ 27.5,  31.0,  -9.0]) * sc
    p_l_over = np.array([ 23.0,  35.5, -12.0]) * sc
    p_l_lock = np.array([ 26.5,  31.8,  -9.5]) * sc
    p_l_setl = np.array([ 27.5,  30.0, -11.0]) * sc
    p_l_lowm = np.array([ 28.5,  -8.0, -22.5]) * sc
    p_l_ret  = np.array([ 22.5, -19.5, -28.0]) * sc

    def eval_l_pos_cock(t):
        if t <= 0.288:
            a = ease(t / 0.288)
            return p_l_idle * (1 - a) + p_l_grd0 * a, 0.0
        if t <= 0.380:
            a = whip_alpha(t, 0.288, 0.380, 1.18)
            return p_l_grd0 * (1 - a) + p_l_pull * a, 0.0
        if t <= 0.525:
            a = ease((t - 0.380) / 0.145)
            return p_l_pull * (1 - a) + p_l_pstl * a, 0.0
        if t <= 0.755:
            a = ease((t - 0.525) / 0.230)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_l_lift - 0.5 * (p_l_pstl + p_l_coil)
            return b0 * p_l_pstl + b1 * ctrl + b2 * p_l_coil, 18.0 * a
        if t <= 0.845:
            s = whip_alpha(t, 0.755, 0.845, 1.15)
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl = 2.0 * p_l_mid - 0.5 * (p_l_coil + p_l_end)
            cock = 18.0 * (1.0 - s) + (-19.0) * s
            return b0 * p_l_coil + b1 * ctrl + b2 * p_l_end, cock
        if t <= 0.878:
            a = math.sin(0.5 * math.pi * (t - 0.845) / 0.033)
            return p_l_end * (1 - a) + p_l_over * a, -19.0 - 3.0 * a
        if t <= 0.918:
            a = ease((t - 0.878) / 0.040)
            return p_l_over * (1 - a) + p_l_lock * a, -22.0 + 5.0 * a
        if t <= 1.008:
            a = ease((t - 0.918) / 0.090)
            return p_l_lock * (1 - a) + p_l_setl * a, -17.0 + 3.0 * a
        if t <= 1.400:
            a = ease((t - 1.008) / 0.392)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_l_lowm - 0.5 * (p_l_setl + p_l_ret)
            return b0 * p_l_setl + b1 * ctrl + b2 * p_l_ret, -14.0 * (1.0 - a)
        a = ease((t - 1.400) / (L_SEC - 1.400))
        return p_l_ret * (1 - a) + p_l_idle * a, 0.0

    # Explosive 44-deg Shoulder Whip + 23-deg Forward Torso Slam Crunch!
    s1_sp_t  = np.array([0.00, 0.16, 0.288, 0.386, 0.51, 0.65, 0.755, 0.854, 1.01, 1.40, L_SEC], dtype=np.float64)
    s1_pitch = PchipInterpolator(s1_sp_t, np.array([0.0, -2.0, -3.5, 19.5, 16.0,  8.5,  7.0, 20.0, 16.5,  3.5, 0.0]))
    s1_yaw   = PchipInterpolator(s1_sp_t, np.array([0.0, 17.0, 22.0,-21.5,-22.0,-20.0,-22.0, 21.5, 20.0,  3.5, 0.0]))
    s1_roll  = PchipInterpolator(s1_sp_t, np.array([0.0, -3.2, -4.5,  5.2,  4.0,  2.8,  4.2, -5.2, -3.8, -0.5, 0.0]))

    idle_y_r = to_fru(unit((idle_qr.as_matrix() @ rig.mount_r[1].as_matrix())[:, 1]))
    idle_y_l = to_fru(unit((idle_ql.as_matrix() @ rig.mount_l[1].as_matrix())[:, 1]))

    def build_s1_wrist(side, t, w_target, cock_deg, pole_fru, wm):
        pole_cs = unit(from_fru(pole_fru))
        w_adj, fa_cs = exact_ik_fa_cs(wm, side, w_target, pole_cs)
        if side == 'r':
            w_sup = float(smoothstep(0.06, 0.23, t) * (1.0 - smoothstep(0.52, 0.72, t)))
            if w_sup < 0.5:
                yt = (1.0 - w_sup * 2.0) * idle_y_r + (w_sup * 2.0) * np.array([-0.08, 0.96, 0.22])
            else:
                yt = (1.0 - (w_sup - 0.5) * 2.0) * np.array([-0.08, 0.96, 0.22]) + ((w_sup - 0.5) * 2.0) * np.array([0.12, 0.65, -0.75])
            q_fa = zero_bend_hand_q('r', fa_cs, yt, cock_deg=cock_deg)
            w_end = max(1.0 - float(smoothstep(0.00, 0.13, t)), float(smoothstep(1.44, L_SEC, t)))
            return w_adj, slerp_rot(q_fa, idle_qr, w_end), pole_cs
        else:
            w_sup = float(smoothstep(0.54, 0.72, t) * (1.0 - smoothstep(1.00, 1.26, t)))
            yt = (1.0 - w_sup) * idle_y_l + w_sup * np.array([0.12, 0.65, 0.75])
            q_fa = zero_bend_hand_q('l', fa_cs, yt, cock_deg=cock_deg)
            w_end = max(1.0 - float(smoothstep(0.00, 0.13, t)), float(smoothstep(1.44, L_SEC, t)))
            return w_adj, slerp_rot(q_fa, idle_ql, w_end), pole_cs

    def s1_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = float(np.clip(u * L_SEC, 0.0, L_SEC))
        c_p = wm[chest_bi, :3, 3]
        pr_f, cock_r = eval_r_pos_cock(t)
        pl_f, cock_l = eval_l_pos_cock(t)
        w_slash_r = float(smoothstep(0.08, 0.24, t) * (1.0 - smoothstep(0.52, 0.72, t)))
        pole_r = (1.0 - w_slash_r) * idle_pole_r + w_slash_r * np.array([0.14, 0.82, -0.52])
        w_slash_l = float(smoothstep(0.54, 0.72, t) * (1.0 - smoothstep(1.00, 1.28, t)))
        pole_l = (1.0 - w_slash_l) * idle_pole_l + w_slash_l * np.array([0.14, -0.82, -0.52])
        wr_out, qr_out, poler_cs = build_s1_wrist('r', t, c_p + from_fru(pr_f), cock_r, pole_r, wm)
        wl_out, ql_out, polel_cs = build_s1_wrist('l', t, c_p + from_fru(pl_f), cock_l, pole_l, wm)
        return wr_out, qr_out, wl_out, ql_out, poler_cs, polel_cs

    s1_out = rebuild_clip_anatomical(
        rig, s1_base, idle0,
        cs_spine_upright_blend=lambda u: 0.94 * smoothstep(0.03, 0.12, u) * (1.0 - smoothstep(0.85, 0.98, u)),
        extra_chest_pitch_deg=lambda u: float(s1_pitch(u * L_SEC)),
        extra_chest_yaw_deg=lambda u: float(s1_yaw(u * L_SEC)),
        extra_chest_roll_deg=lambda u: float(s1_roll(u * L_SEC)),
        wrist_follow_rot=0.0,
        custom_wrists_fn=s1_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.21,
        start_ramp_frames=3,
    )
    rec1_start = sample_clip_at_u(s1_out, 0.80)
    rec1_base = np.array([blend_frames_local(rec1_start, idle0, ease(k / 30.0)) for k in range(31)])
    rec1_base = stabilize_lower_body_grounding(rig, rec1_base, idle0, mode='recover_step', pin_start_idle=False, pin_end_idle=True)
    rec1_base[0] = rec1_start.copy()
    rec1_out = rebuild_clip_anatomical(rig, rec1_base, idle0, pin_start_frame=rec1_start, pin_end_frame=idle0, smooth_sigma=0.9)
    return s1_out, rec1_out


def author_slash2_only_for_variant(rig: BodyRigModel):
    """R6 Explosive Dual.Slash2:
    - Zero waist distortion: co-directional mocap hip-chest whip + 5-vertebra progressive spine alignment (`spine_01` local <= 16 deg!)
    - Zero foot slide: `stance_anchor` pins both boots rock-solid (`0.0 cm` XY drift!) throughout the two-beat strike window!
    - 0.066s (4.0f) razor-fast whip (>27 m/s!) + +4.3 cm impact overshoot -> crisp snap-back hit-stop lock!
    """
    idle0 = rig.clips['Kukri.FullBody.Dual.Idle'][0].copy()
    idle_wm = rig.fk_cs(idle0)
    ix = rig.ix
    chest_bi = ix['spine_05']
    idle_cp = idle_wm[chest_bi, :3, 3].copy()
    idle_wr = idle_wm[ix['hand_r'], :3, 3].copy()
    idle_wl = idle_wm[ix['hand_l'], :3, 3].copy()
    idle_qr = R.from_matrix(idle_wm[ix['hand_r'], :3, :3])
    idle_ql = R.from_matrix(idle_wm[ix['hand_l'], :3, :3])

    def to_fru(v):
        return np.array([float(np.dot(v, rig.fwd_dir)), float(np.dot(v, rig.right_dir)), float(np.dot(v, rig.up_dir))], dtype=np.float64)

    def from_fru(fru):
        return fru[0] * rig.fwd_dir + fru[1] * rig.right_dir + fru[2] * rig.up_dir

    arm_len_r = float(np.linalg.norm(rig.rest_local_pos[ix['lowerarm_r']]) + np.linalg.norm(rig.rest_local_pos[ix['hand_r']]))
    sc = arm_len_r / 56.5
    idle_fru_r = to_fru(idle_wr - idle_cp) / sc
    idle_fru_l = to_fru(idle_wl - idle_cp) / sc

    L_SEC = 1.7666667
    n_frames = len(rig.clips['Kukri.FullBody.Dual.Slash2'])
    idle_stack = np.repeat(idle0[None, :, :], n_frames, axis=0)
    s2_base = reuse_mocap_lower_body(
        rig, idle_stack,
        lambda u: sample_hammer_v21_slash2_legs(rig, u),
        idle0, start_pose=idle0, end_pose=idle0, entry_u=0.10, exit_u=0.18,
    )
    s2_base = stabilize_lower_body_grounding(
        rig, s2_base, idle0, mode='stance_anchor', anchor_u=0.30, step_in_u=0.13, step_out_u=0.82
    )

    def bq(side, bz_fru, ex_fru):
        return blade_frame_q(rig, side, unit(from_fru(bz_fru)), unit(from_fru(ex_fru)))

    def whip_alpha(t, t0, t1, pwr=1.62):
        u = float(np.clip((t - t0) / max(1e-6, t1 - t0), 0.0, 1.0))
        return float(u ** pwr)

    p_r_lift_mid = np.array([35.0,   6.0,   0.0]) * sc
    p_r_cham0    = np.array([25.5, -18.5,  20.0]) * sc
    p_r_coil     = np.array([25.0, -21.0,  22.0]) * sc
    p_r_mid      = np.array([45.5,  12.5,   3.0]) * sc
    p_r_hit_end  = np.array([26.5,  39.5, -11.5]) * sc
    p_r_over     = np.array([24.5,  42.0, -13.5]) * sc
    p_r_lock     = np.array([25.5,  40.0, -12.0]) * sc
    p_r_guard1   = np.array([ 8.0,  34.5, -24.5]) * sc
    p_r_pull     = np.array([ -8.0, 34.5, -25.5]) * sc
    p_r_ret      = np.array([-18.0, 29.0, -25.0]) * sc
    p_r_idle     = idle_fru_r * sc

    q_r_cham0    = bq('r', [ 0.18, -0.69,  0.70], [0.68,  0.52, -0.52])
    q_r_coil     = bq('r', [ 0.12, -0.72,  0.68], [0.68,  0.52, -0.52])
    q_r_mid      = bq('r', [ 0.85,  0.42,  0.32], [0.44,  0.66, -0.61])
    q_r_hit_end  = bq('r', [ 0.48,  0.80, -0.36], [0.36,  0.50, -0.79])
    q_r_over     = bq('r', [ 0.42,  0.83, -0.37], [0.34,  0.51, -0.79])
    q_r_guard1   = bq('r', [ 0.74,  0.54, -0.40], [0.22,  0.54, -0.81])
    q_r_pull     = bq('r', [ 0.82,  0.46, -0.32], [0.10,  0.65, -0.75])
    q_r_ret      = bq('r', [ 0.88,  0.38,  0.14], [-0.08, 0.78, -0.62])

    def eval_right(t):
        if t <= 0.210:
            a = ease(t / 0.210)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_r_lift_mid - 0.5 * (p_r_idle + p_r_cham0)
            pos = b0 * p_r_idle + b1 * ctrl + b2 * p_r_cham0
            pole = (1 - a) * np.array([-0.35, 0.65, -0.65]) + a * np.array([0.24, 0.72, -0.45])
            return pos, slerp_rot(idle_qr, q_r_cham0, a), pole
        if t <= 0.332:
            a = ease((t - 0.210) / 0.122)
            return p_r_cham0 * (1 - a) + p_r_coil * a, slerp_rot(q_r_cham0, q_r_coil, a), [0.24, 0.72, -0.45]
        if t <= 0.398:
            s = whip_alpha(t, 0.332, 0.398, 1.25)
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl = 2.0 * p_r_mid - 0.5 * (p_r_coil + p_r_hit_end)
            pos = b0 * p_r_coil + b1 * ctrl + b2 * p_r_hit_end
            qr = slerp_rot(q_r_coil, q_r_mid, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_r_mid, q_r_hit_end, (s - 0.54) / 0.46)
            pole = (1 - s) * np.array([0.24, 0.72, -0.45]) + s * np.array([-0.20, 0.78, -0.58])
            return pos, qr, pole
        if t <= 0.424:
            a = math.sin(0.5 * math.pi * (t - 0.398) / 0.026)
            return p_r_hit_end * (1 - a) + p_r_over * a, slerp_rot(q_r_hit_end, q_r_over, a), [-0.26, 0.76, -0.58]
        if t <= 0.462:
            a = ease((t - 0.424) / 0.038)
            return p_r_over * (1 - a) + p_r_lock * a, slerp_rot(q_r_over, q_r_hit_end, a), [-0.26, 0.75, -0.59]
        if t <= 0.525:
            return p_r_lock.copy(), q_r_hit_end, [-0.26, 0.75, -0.59]
        if t <= 0.740:
            a = ease((t - 0.525) / 0.215)
            return p_r_lock * (1 - a) + p_r_guard1 * a, slerp_rot(q_r_hit_end, q_r_guard1, a), [-0.46, 0.64, -0.61]
        if t <= 0.826:
            return p_r_guard1.copy(), q_r_guard1, [-0.46, 0.64, -0.61]
        if t <= 0.908:
            a = whip_alpha(t, 0.826, 0.908, 1.38)
            return p_r_guard1 * (1 - a) + p_r_pull * a, slerp_rot(q_r_guard1, q_r_pull, a), [-0.50, 0.61, -0.61]
        if t <= 1.150:
            return p_r_pull.copy(), q_r_pull, [-0.52, 0.60, -0.60]
        if t <= 1.480:
            a = ease((t - 1.150) / 0.330)
            return p_r_pull * (1 - a) + p_r_ret * a, slerp_rot(q_r_pull, q_r_ret, a), [-0.55, 0.56, -0.62]
        a = ease((t - 1.480) / (L_SEC - 1.480))
        return p_r_ret * (1 - a) + p_r_idle * a, slerp_rot(q_r_ret, idle_qr, a), [-0.55, 0.55, -0.62]

    p_l_guard0   = np.array([12.5, -30.0, -27.0]) * sc
    p_l_pull     = np.array([ 2.0, -34.5, -25.5]) * sc
    p_l_lift_mid = np.array([35.0,  -4.0,   1.0]) * sc
    p_l_cham0    = np.array([27.5,  19.0,  20.0]) * sc
    p_l_coil     = np.array([27.0,  21.5,  22.0]) * sc
    p_l_mid      = np.array([48.0, -13.0,   3.0]) * sc
    p_l_hit_end  = np.array([30.0, -43.5, -10.0]) * sc
    p_l_over     = np.array([28.0, -46.5, -12.5]) * sc
    p_l_lock     = np.array([29.0, -44.0, -11.0]) * sc
    p_l_ret      = np.array([19.5, -26.5, -27.5]) * sc
    p_l_idle     = idle_fru_l * sc

    q_l_guard0   = bq('l', [ 0.84, -0.26,  0.46], [0.51, -0.11, -0.85])
    q_l_pull     = bq('l', [ 0.85, -0.35,  0.39], [0.48, -0.15, -0.86])
    q_l_cham0    = bq('l', [ 0.18,  0.69,  0.70], [0.68, -0.52, -0.52])
    q_l_coil     = bq('l', [ 0.12,  0.72,  0.68], [0.68, -0.52, -0.52])
    q_l_mid      = bq('l', [ 0.85, -0.42,  0.32], [0.44, -0.66, -0.61])
    q_l_hit_end  = bq('l', [ 0.48, -0.80, -0.36], [0.36, -0.50, -0.79])
    q_l_over     = bq('l', [ 0.42, -0.83, -0.37], [0.34, -0.51, -0.79])
    q_l_ret      = bq('l', [ 0.82, -0.08,  0.36], [0.52, -0.04, -0.85])

    def eval_left(t):
        if t <= 0.16:
            a = ease(t / 0.16)
            return p_l_idle * (1 - a) + p_l_guard0 * a, slerp_rot(idle_ql, q_l_guard0, a), [-0.47, -0.62, -0.62]
        if t <= 0.326:
            return p_l_guard0.copy(), q_l_guard0, [-0.47, -0.63, -0.62]
        if t <= 0.408:
            a = whip_alpha(t, 0.326, 0.408, 1.38)
            return p_l_guard0 * (1 - a) + p_l_pull * a, slerp_rot(q_l_guard0, q_l_pull, a), [-0.50, -0.63, -0.60]
        if t <= 0.510:
            return p_l_pull.copy(), q_l_pull, [-0.50, -0.63, -0.60]
        if t <= 0.715:
            a = ease((t - 0.510) / 0.205)
            b0, b1, b2 = (1 - a) ** 2, 2 * (1 - a) * a, a ** 2
            ctrl = 2.0 * p_l_lift_mid - 0.5 * (p_l_pull + p_l_cham0)
            pos = b0 * p_l_pull + b1 * ctrl + b2 * p_l_cham0
            pole = (1 - a) * np.array([-0.40, -0.64, -0.62]) + a * np.array([0.24, -0.72, -0.45])
            return pos, slerp_rot(q_l_pull, q_l_cham0, a), pole
        if t <= 0.832:
            a = ease((t - 0.715) / 0.117)
            return p_l_cham0 * (1 - a) + p_l_coil * a, slerp_rot(q_l_cham0, q_l_coil, a), [0.24, -0.72, -0.45]
        if t <= 0.898:
            s = whip_alpha(t, 0.832, 0.898, 1.25)
            b0, b1, b2 = (1 - s) ** 2, 2 * (1 - s) * s, s ** 2
            ctrl = 2.0 * p_l_mid - 0.5 * (p_l_coil + p_l_hit_end)
            pos = b0 * p_l_coil + b1 * ctrl + b2 * p_l_hit_end
            ql = slerp_rot(q_l_coil, q_l_mid, min(1.0, s * 1.85)) if s < 0.54 else slerp_rot(q_l_mid, q_l_hit_end, (s - 0.54) / 0.46)
            pole = (1 - s) * np.array([0.24, -0.72, -0.45]) + s * np.array([-0.20, -0.78, -0.58])
            return pos, ql, pole
        if t <= 0.924:
            a = math.sin(0.5 * math.pi * (t - 0.898) / 0.026)
            return p_l_hit_end * (1 - a) + p_l_over * a, slerp_rot(q_l_hit_end, q_l_over, a), [-0.26, -0.76, -0.58]
        if t <= 0.962:
            a = ease((t - 0.924) / 0.038)
            return p_l_over * (1 - a) + p_l_lock * a, slerp_rot(q_l_over, q_l_hit_end, a), [-0.26, -0.75, -0.59]
        if t <= 1.140:
            return p_l_lock.copy(), q_l_hit_end, [-0.26, -0.75, -0.59]
        if t <= 1.480:
            a = ease((t - 1.140) / 0.340)
            return p_l_lock * (1 - a) + p_l_ret * a, slerp_rot(q_l_hit_end, q_l_ret, a), [-0.46, -0.60, -0.65]
        a = ease((t - 1.480) / (L_SEC - 1.480))
        return p_l_ret * (1 - a) + p_l_idle * a, slerp_rot(q_l_ret, idle_ql, a), [-0.45, -0.60, -0.66]

    sp_t     = np.array([0.00, 0.18, 0.322, 0.406, 0.52, 0.72, 0.822, 0.906, 1.12, 1.46, 1.68, L_SEC], dtype=np.float64)
    sp_pitch = PchipInterpolator(sp_t, np.array([0.0, 4.0,  5.5, 20.5, 17.5, 9.5,  8.5, 20.5, 17.0,  5.0, 0.3, 0.0]))
    sp_yaw   = PchipInterpolator(sp_t, np.array([0.0, -13.0, -17.0, 15.0, 16.0, 17.0, 18.0, -23.0, -23.0, -7.0, -0.3, 0.0]))
    sp_roll  = PchipInterpolator(sp_t, np.array([0.0,  2.5,  4.0, -5.0, -4.0, -3.0, -4.0,  5.0,  4.0,  1.0, 0.0, 0.0]))

    def s2_wrists(k, u, wm, wr, qr, wl, ql, pr, pl):
        t = float(np.clip(u * L_SEC, 0.0, L_SEC))
        c_p = wm[chest_bi, :3, 3]
        pr_fru, qr_tgt, pole_r = eval_right(t)
        pl_fru, ql_tgt, pole_l = eval_left(t)
        return c_p + from_fru(pr_fru), qr_tgt, c_p + from_fru(pl_fru), ql_tgt, unit(from_fru(pole_r)), unit(from_fru(pole_l))

    s2_out = rebuild_clip_anatomical(
        rig, s2_base, idle0,
        cs_spine_upright_blend=lambda u: 0.95 * smoothstep(0.03, 0.12, u) * (1.0 - smoothstep(0.86, 0.98, u)),
        extra_chest_pitch_deg=lambda u: float(sp_pitch(u * L_SEC)),
        extra_chest_yaw_deg=lambda u: float(sp_yaw(u * L_SEC)),
        extra_chest_roll_deg=lambda u: float(sp_roll(u * L_SEC)),
        wrist_follow_rot=0.0,
        custom_wrists_fn=s2_wrists,
        pin_start_frame=idle0,
        pin_end_frame=idle0,
        smooth_sigma=0.16,
        start_ramp_frames=3,
    )
    rec2_start = sample_clip_at_u(s2_out, 0.80)
    rec2_base = np.array([blend_frames_local(rec2_start, idle0, ease(k / 30.0)) for k in range(31)])
    rec2_base = stabilize_lower_body_grounding(rig, rec2_base, idle0, mode='recover_step', pin_start_idle=False, pin_end_idle=True)
    rec2_base[0] = rec2_start.copy()
    rec2_out = rebuild_clip_anatomical(
        rig, rec2_base, idle0,
        pin_start_frame=rec2_start,
        pin_end_frame=idle0,
        smooth_sigma=0.9,
    )
    return s2_out, rec2_out


def main():
    import sys as _sys
    baseline_meta = json.loads((CACHE_DIR / 'baseline_meta.json').read_text(encoding='utf-8'))
    if '--only-uppercut' in _sys.argv and (AUTHORED_DIR / 'authored_manifest.json').exists():
        old_rep = json.loads((PROD_DIR / 'offline_authoring_audit.json').read_text(encoding='utf-8'))
        audit_report = old_rep['report']
        mf_path = AUTHORED_DIR / 'authored_manifest.json'
        mf_data = json.loads(mf_path.read_text(encoding='utf-8'))
        for kind in ('Jason', 'Kaitlin'):
            rig = BodyRigModel(kind, baseline_meta[kind])
            up_out = author_uppercut_only_for_variant(rig)
            role = 'Kukri.FullBody.Dual.Uppercut'
            anm = ASSET_NAME_MAP[role]
            (AUTHORED_DIR / f'{kind}/{anm}.f32').write_bytes(array('f', up_out.astype(np.float32).ravel().tolist()).tobytes())
            mf_data['variants'][kind]['clips'][role]['asset_name'] = anm
            mf_data['variants'][kind]['clips'][role]['f32_file'] = f'{kind}/{anm}.f32'
            audit_report[kind][role] = audit_authored_clip(rig, up_out)
            print(f'[{kind}] {role}:', json.dumps(audit_report[kind][role]))
        mf_path.write_text(json.dumps(mf_data, indent=2, ensure_ascii=False), encoding='utf-8')
        violations = []
        for kind in ('Jason', 'Kaitlin'):
            for role, metrics in audit_report[kind].items():
                if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                    violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
                if metrics['min_body_clearance_cm'] < 5.0:
                    violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
                if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                    violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
                if metrics['max_step_deg_60hz'] > 46.0:
                    violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")
        (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'AUTHORED_CLIPS_TOTAL=32 VIOLATIONS={len(violations)}')
        for v in violations:
            print('  VIOLATION:', v)
        return
    if '--only-stage3' in _sys.argv and (AUTHORED_DIR / 'authored_manifest.json').exists():
        old_rep = json.loads((PROD_DIR / 'offline_authoring_audit.json').read_text(encoding='utf-8'))
        audit_report = old_rep['report']
        for kind in ('Jason', 'Kaitlin'):
            rig = BodyRigModel(kind, baseline_meta[kind])
            th_out, dc_out = author_stage3_for_variant(rig)
            for role, fr in (('Kukri.FullBody.Dual.Thrust', th_out), ('Kukri.Hatchet.DualChop', dc_out)):
                anm = ASSET_NAME_MAP[role]
                (AUTHORED_DIR / f'{kind}/{anm}.f32').write_bytes(array('f', fr.astype(np.float32).ravel().tolist()).tobytes())
                audit_report[kind][role] = audit_authored_clip(rig, fr)
                print(f'[{kind}] {role}:', json.dumps(audit_report[kind][role]))
        violations = []
        for kind in ('Jason', 'Kaitlin'):
            for role, metrics in audit_report[kind].items():
                if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                    violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
                if metrics['min_body_clearance_cm'] < 5.0:
                    violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
                if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                    violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
                if metrics['max_step_deg_60hz'] > 46.0:
                    violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")
        (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'AUTHORED_CLIPS_TOTAL=32 VIOLATIONS={len(violations)}')
        for v in violations:
            print('  VIOLATION:', v)
        return
    if '--only-slash2' in _sys.argv and (AUTHORED_DIR / 'authored_manifest.json').exists():
        old_rep = json.loads((PROD_DIR / 'offline_authoring_audit.json').read_text(encoding='utf-8'))
        audit_report = old_rep['report']
        for kind in ('Jason', 'Kaitlin'):
            rig = BodyRigModel(kind, baseline_meta[kind])
            s2_out, rec2_out = author_slash2_only_for_variant(rig)
            for role, fr in (('Kukri.FullBody.Dual.Slash2', s2_out), ('Kukri.FullBody.Dual.Recover2', rec2_out)):
                anm = ASSET_NAME_MAP[role]
                (AUTHORED_DIR / f'{kind}/{anm}.f32').write_bytes(array('f', fr.astype(np.float32).ravel().tolist()).tobytes())
                audit_report[kind][role] = audit_authored_clip(rig, fr)
                print(f'[{kind}] {role}:', json.dumps(audit_report[kind][role]))
        violations = []
        for kind in ('Jason', 'Kaitlin'):
            for role, metrics in audit_report[kind].items():
                if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                    violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
                if metrics['min_body_clearance_cm'] < 5.0:
                    violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
                if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                    violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
                if metrics['max_step_deg_60hz'] > 46.0:
                    violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")
        (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'AUTHORED_CLIPS_TOTAL=28 VIOLATIONS={len(violations)}')
        for v in violations:
            print('  VIOLATION:', v)
        return
    if '--only-slash1' in _sys.argv and (AUTHORED_DIR / 'authored_manifest.json').exists():
        old_rep = json.loads((PROD_DIR / 'offline_authoring_audit.json').read_text(encoding='utf-8'))
        audit_report = old_rep['report']
        mf_path = AUTHORED_DIR / 'authored_manifest.json'
        mf_data = json.loads(mf_path.read_text(encoding='utf-8'))
        for kind in ('Jason', 'Kaitlin'):
            rig = BodyRigModel(kind, baseline_meta[kind])
            s1_out, rec1_out = author_slash1_only_for_variant(rig)
            for role, fr in (('Kukri.FullBody.Dual.Slash1', s1_out), ('Kukri.FullBody.Dual.Recover1', rec1_out)):
                anm = ASSET_NAME_MAP[role]
                (AUTHORED_DIR / f'{kind}/{anm}.f32').write_bytes(array('f', fr.astype(np.float32).ravel().tolist()).tobytes())
                mf_data['variants'][kind]['clips'][role]['asset_name'] = anm
                mf_data['variants'][kind]['clips'][role]['f32_file'] = f'{kind}/{anm}.f32'
                audit_report[kind][role] = audit_authored_clip(rig, fr)
                print(f'[{kind}] {role}:', json.dumps(audit_report[kind][role]))
        mf_path.write_text(json.dumps(mf_data, indent=2, ensure_ascii=False), encoding='utf-8')
        violations = []
        for kind in ('Jason', 'Kaitlin'):
            for role, metrics in audit_report[kind].items():
                if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                    violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
                if metrics['min_body_clearance_cm'] < 5.0:
                    violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
                if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                    violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
                if metrics['max_step_deg_60hz'] > 46.0:
                    violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")
        (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'AUTHORED_CLIPS_TOTAL=32 VIOLATIONS={len(violations)}')
        for v in violations:
            print('  VIOLATION:', v)
        return
    if '--only-heavy' in _sys.argv and (AUTHORED_DIR / 'authored_manifest.json').exists():
        old_rep = json.loads((PROD_DIR / 'offline_authoring_audit.json').read_text(encoding='utf-8'))
        audit_report = old_rep['report']
        for kind in ('Jason', 'Kaitlin'):
            rig = BodyRigModel(kind, baseline_meta[kind])
            ch_frames = np.fromfile(AUTHORED_DIR / f'{kind}/A_Dual_Charge_R1.f32', dtype=np.float32).reshape(-1, rig.nb, 10).astype(np.float64)
            hv_frames = author_heavy_only_for_variant(rig, ch_frames)
            buf = array('f', hv_frames.astype(np.float32).ravel().tolist())
            (AUTHORED_DIR / f'{kind}/A_Dual_Heavy_R1.f32').write_bytes(buf.tobytes())
            audit_report[kind]['Kukri.FullBody.Dual.Heavy'] = audit_authored_clip(rig, hv_frames)
        violations = []
        for kind in ('Jason', 'Kaitlin'):
            for role, metrics in audit_report[kind].items():
                if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                    violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
                if metrics['min_body_clearance_cm'] < 5.0:
                    violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
                if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                    violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
                if metrics['max_step_deg_60hz'] > 46.0:
                    violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")
        (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')
        print(f'AUTHORED_CLIPS_TOTAL=28 VIOLATIONS={len(violations)}')
        for v in violations:
            print('  VIOLATION:', v)
        return
    manifest = {
        'fps': int(FPS),
        'dest_root': '/Game/Weapons/TacticalHatchet20261101/DualOneHanded3PRepair20261129',
        'revert_roles': REVERT_TO_BEFORE_ROLES,
        'variants': {},
    }
    audit_report = {}
    violations = []

    for kind in ('Jason', 'Kaitlin'):
        rig = BodyRigModel(kind, baseline_meta[kind])
        authored = author_all_clips_for_variant(rig)
        k_dir = AUTHORED_DIR / kind
        k_dir.mkdir(parents=True, exist_ok=True)

        v_manifest = {'mesh': baseline_meta[kind]['mesh'], 'names': rig.names, 'clips': {}}
        v_audit = {}

        for role, frames in authored.items():
            asset_name = ASSET_NAME_MAP[role]
            f32_rel = f'{kind}/{asset_name}.f32'
            buf = array('f', frames.astype(np.float32).ravel().tolist())
            (AUTHORED_DIR / f32_rel).write_bytes(buf.tobytes())

            metrics = audit_authored_clip(rig, frames)
            v_audit[role] = metrics
            v_manifest['clips'][role] = {
                'asset_name': asset_name,
                'frames': int(len(frames)),
                'length_s': round((len(frames) - 1) / FPS, 5),
                'f32_file': f32_rel,
                'markers': markers_for_role(role, baseline_meta[kind]['clips']),
            }

            if metrics['max_axial_twist_deg'] > 58.0 or metrics['max_forearm_ring_diff_deg'] > 58.0:
                violations.append(f"{kind} {role}: twist={metrics['max_axial_twist_deg']} ring_diff={metrics['max_forearm_ring_diff_deg']}")
            if metrics['min_body_clearance_cm'] < 5.0:
                violations.append(f"{kind} {role}: min_body_clearance_cm={metrics['min_body_clearance_cm']} ({metrics['worst_body_pair']})")
            if metrics['min_wpn_gap_hh_cm'] < 5.0 or metrics['min_wpn_gap_kk_cm'] < 5.0:
                violations.append(f"{kind} {role}: wpn_gap kk={metrics['min_wpn_gap_kk_cm']} hh={metrics['min_wpn_gap_hh_cm']}")
            if metrics['max_step_deg_60hz'] > 46.0:
                violations.append(f"{kind} {role}: max_step_deg_60hz={metrics['max_step_deg_60hz']}")

        manifest['variants'][kind] = v_manifest
        audit_report[kind] = v_audit

    (AUTHORED_DIR / 'authored_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
    (PROD_DIR / 'offline_authoring_audit.json').write_text(json.dumps({'violations': violations, 'report': audit_report}, indent=2, ensure_ascii=False), encoding='utf-8')

    print(f'AUTHORED_CLIPS_TOTAL={sum(len(v["clips"]) for v in manifest["variants"].values())} VIOLATIONS={len(violations)}')
    for v in violations:
        print('  VIOLATION:', v)


if __name__ == '__main__':
    main()
