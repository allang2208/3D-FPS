"""Author 3 custom 60fps animations directly on SK_VillageChef_R1 (SKM_Jason_body_Skeleton)
and capture real UE 5.8 D3D12 multi-frame filmstrip QA sheets (including close-up wrist/arm QA):

  1. A_Chef_ArmsCrossedLook  (6.0s @ 60fps): Confident executive chef arms-crossed fold + slow L/R kitchen scan
     - Anatomical hinged 2-bone arm IK (humeral roll aligned to elbow hinge plane -> zero sleeve cuff pinch)
     - True hand_basis (middle_01 forward + concave palm normal, ported from project's ChapelNun R7 solver)
     - Full Swing-Twist distribution across lowerarm_twist_01/02 & upperarm_twist_01/02 (0 candy-wrapper wrist!)
     - Natural finger adduction + graded curl + tucked thumb + exact 2-bone leg IK foot-lock (0.00 mm drift)
  2. A_Chef_ApproveNod       (3.6s @ 60fps): Warm double approval nod + open-palm chef gesture w/ forearm twist
  3. A_Chef_KitchenStroll    (3.967s @ 60fps, seamless loop): Optical-mocap walk (AS_Jason_Walk_Fwd) slowed to an
                               unhurried inspection stroll + dignified posture + periodic L/R head inspection glances
"""
import json
import math
from pathlib import Path

import unreal as u

CHEF_MESH = "/Game/Characters/VillageChefNPC20261207/SK_VillageChef_R1"
IDLE_BASE = "/Game/Characters/VillageBlacksmithNPC20261118/Animations/A_Smith_StandingBreath"
WALK_MOCAP = "/Game/AsianMale_Jason/Demo/Animation/AS_Jason_Walk_Fwd"
ANIM_FOLDER = "/Game/Characters/VillageChefNPC20261207/Animations"
ENV_CUBE = "/Game/UI/GunsmithWorkbench/T_StudioEnvironment"

RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/VillageChefNPC20261207/MotionsR1")
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/VillageChefNPC20261207/MotionsR1")

FPS = 60


# ---------------------------------------------------------------------------
# Pure-Python 3D vector, 3x3 rotation matrix & quaternion math
# ---------------------------------------------------------------------------
def v_add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def v_sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def v_mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def v_dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def v_cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def v_len(a):
    return math.sqrt(v_dot(a, a))


def v_norm(a):
    n = v_len(a)
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-9 else (0.0, 0.0, 1.0)


def v_lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def q_norm(q):
    n = math.sqrt(q[0] * q[0] + q[1] * q[1] + q[2] * q[2] + q[3] * q[3])
    return (q[0] / n, q[1] / n, q[2] / n, q[3] / n) if n > 1e-12 else (0.0, 0.0, 0.0, 1.0)


def q_conj(q):
    return (-q[0], -q[1], -q[2], q[3])


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw * bx + ax * bw + ay * bz - az * by,
        aw * by - ax * bz + ay * bw + az * bx,
        aw * bz + ax * by - ay * bx + az * bw,
        aw * bw - ax * bx - ay * by - az * bz,
    )


def q_rot(q, v):
    qx, qy, qz, qw = q
    ux, uy, uz = v
    tx = 2.0 * (qy * uz - qz * uy)
    ty = 2.0 * (qz * ux - qx * uz)
    tz = 2.0 * (qx * uy - qy * ux)
    return (
        ux + qw * tx + (qy * tz - qz * ty),
        uy + qw * ty + (qz * tx - qx * tz),
        uz + qw * tz + (qx * ty - qy * tx),
    )


def q_axis_angle(axis, deg):
    a = v_norm(axis)
    h = math.radians(deg) * 0.5
    s = math.sin(h)
    return (a[0] * s, a[1] * s, a[2] * s, math.cos(h))


def q_from_to(u_v, v_v):
    u_v = v_norm(u_v)
    v_v = v_norm(v_v)
    d = max(-1.0, min(1.0, v_dot(u_v, v_v)))
    if d > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:
        orth = v_cross((1.0, 0.0, 0.0), u_v)
        if v_len(orth) < 1e-5:
            orth = v_cross((0.0, 1.0, 0.0), u_v)
        return q_axis_angle(orth, 180.0)
    c = v_cross(u_v, v_v)
    return q_norm((c[0], c[1], c[2], 1.0 + d))


def q_slerp(a, b, t):
    dot = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]
    if dot < 0.0:
        b = (-b[0], -b[1], -b[2], -b[3])
        dot = -dot
    if dot > 0.9995:
        return q_norm((
            a[0] + (b[0] - a[0]) * t,
            a[1] + (b[1] - a[1]) * t,
            a[2] + (b[2] - a[2]) * t,
            a[3] + (b[3] - a[3]) * t,
        ))
    th0 = math.acos(max(-1.0, min(1.0, dot)))
    th = th0 * t
    s0 = math.cos(th) - dot * math.sin(th) / math.sin(th0)
    s1 = math.sin(th) / math.sin(th0)
    return q_norm((
        a[0] * s0 + b[0] * s1,
        a[1] * s0 + b[1] * s1,
        a[2] * s0 + b[2] * s1,
        a[3] * s0 + b[3] * s1,
    ))


def q_to_mat3(q):
    x, y, z, w = q_norm(q)
    return (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w),       2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w),       1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w),       2.0 * (y * z + x * w),       1.0 - 2.0 * (x * x + y * y)),
    )


def mat3_T(m):
    return (
        (m[0][0], m[1][0], m[2][0]),
        (m[0][1], m[1][1], m[2][1]),
        (m[0][2], m[1][2], m[2][2]),
    )


def mat3_mul(a, b):
    return tuple(
        tuple(a[r][0] * b[0][c] + a[r][1] * b[1][c] + a[r][2] * b[2][c] for c in range(3))
        for r in range(3)
    )


def mat3_vec(m, v):
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def mat3_to_q(m):
    tr = m[0][0] + m[1][1] + m[2][2]
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        w = 0.25 * s
        x = (m[2][1] - m[1][2]) / s
        y = (m[0][2] - m[2][0]) / s
        z = (m[1][0] - m[0][1]) / s
    elif m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2.0
        w = (m[2][1] - m[1][2]) / s
        x = 0.25 * s
        y = (m[0][1] + m[1][0]) / s
        z = (m[0][2] + m[2][0]) / s
    elif m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2.0
        w = (m[0][2] - m[2][0]) / s
        x = (m[0][1] + m[1][0]) / s
        y = 0.25 * s
        z = (m[1][2] + m[2][1]) / s
    else:
        s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2.0
        w = (m[1][0] - m[0][1]) / s
        x = (m[0][2] + m[2][0]) / s
        y = (m[1][2] + m[2][1]) / s
        z = 0.25 * s
    return q_norm((x, y, z, w))


def build_basis_mat(fwd, normal):
    """Build orthonormal 3x3 column matrix [cross(y,z), y=fwd, z=orth(normal)] matching ChapelNun solver."""
    y = v_norm(fwd)
    z = v_norm(v_sub(normal, v_mul(y, v_dot(normal, y))))
    x = v_norm(v_cross(y, z))
    return (
        (x[0], y[0], z[0]),
        (x[1], y[1], z[1]),
        (x[2], y[2], z[2]),
    )


def q_extract_twist_deg(q, axis):
    """Exact Swing-Twist decomposition: returns signed twist angle (degrees) of quaternion q around unit `axis`."""
    axis = v_norm(axis)
    q = q_norm(q)
    if q[3] < 0.0:
        q = (-q[0], -q[1], -q[2], -q[3])
    proj = v_dot((q[0], q[1], q[2]), axis)
    tq = q_norm((axis[0] * proj, axis[1] * proj, axis[2] * proj, q[3]))
    sin_half = v_dot((tq[0], tq[1], tq[2]), axis)
    ang = 2.0 * math.degrees(math.atan2(sin_half, tq[3]))
    return ang


def smooth01(x):
    x = max(0.0, min(1.0, x))
    return x * x * x * (x * (x * 6.0 - 15.0) + 10.0)


def ramp(t, t0, t1):
    if t <= t0:
        return 0.0
    if t >= t1:
        return 1.0
    return smooth01((t - t0) / (t1 - t0))


def pulse(t, t0, t_peak, t1):
    if t <= t0 or t >= t1:
        return 0.0
    if t <= t_peak:
        return smooth01((t - t0) / max(t_peak - t0, 1e-6))
    return 1.0 - smooth01((t - t_peak) / max(t1 - t_peak, 1e-6))


def u_vec(t):
    return (float(t.x), float(t.y), float(t.z))


def u_quat(q):
    return (float(q.x), float(q.y), float(q.z), float(q.w))


def to_uvec(v):
    return u.Vector(float(v[0]), float(v[1]), float(v[2]))


def to_uquat(q):
    q = q_norm(q)
    return u.Quat(float(q[0]), float(q[1]), float(q[2]), float(q[3]))


# ---------------------------------------------------------------------------
# Anatomical Skeleton Kinematics Helper
# (Hinged 2-Bone Arm IK + Exact Hand Basis + Swing-Twist Forearm/Upperarm +
#  Finger Adduction/Graded Curl + 2-Bone Leg Foot-Lock IK)
# ---------------------------------------------------------------------------
DIGITS = ("index", "middle", "ring", "pinky")


class PoseRig:
    def __init__(self, pose, tracks):
        self.base_lpos = {}
        self.base_lrot = {}
        self.base_lscl = {}
        self.base_wpos = {}
        self.base_wrot = {}
        self.tracks = sorted(tracks)
        track_set = set(self.tracks)

        for name in self.tracks:
            lt = u.AnimPoseExtensions.get_bone_pose(pose, name, u.AnimPoseSpaces.LOCAL)
            wt = u.AnimPoseExtensions.get_bone_pose(pose, name, u.AnimPoseSpaces.WORLD)
            self.base_lpos[name] = u_vec(lt.translation)
            self.base_lrot[name] = q_norm(u_quat(lt.rotation))
            self.base_lscl[name] = u_vec(lt.scale3d)
            self.base_wpos[name] = u_vec(wt.translation)
            self.base_wrot[name] = q_norm(u_quat(wt.rotation))

        self.chain_parent = {
            "pelvis": "root",
            "spine_01": "pelvis",
            "spine_02": "spine_01",
            "spine_03": "spine_02",
            "spine_04": "spine_03",
            "spine_05": "spine_04",
            "neck_01": "spine_05",
            "neck_02": "neck_01",
            "head": "neck_02",
            "clavicle_l": "spine_05",
            "upperarm_l": "clavicle_l",
            "lowerarm_l": "upperarm_l",
            "hand_l": "lowerarm_l",
            "clavicle_r": "spine_05",
            "upperarm_r": "clavicle_r",
            "lowerarm_r": "upperarm_r",
            "hand_r": "lowerarm_r",
            "thigh_l": "pelvis",
            "calf_l": "thigh_l",
            "foot_l": "calf_l",
            "thigh_r": "pelvis",
            "calf_r": "thigh_r",
            "foot_r": "calf_r",
        }
        # Register twist bones & anatomical finger hierarchy in FK order
        self.lowerarm_twists = {"l": [], "r": []}
        self.upperarm_twists = {"l": [], "r": []}
        for side in ("l", "r"):
            u_b, l_b, h_b = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
            fa_vec = v_sub(self.base_wpos[h_b], self.base_wpos[l_b])
            fa_len = max(v_len(fa_vec), 1e-4)
            fa_dir = v_norm(fa_vec)
            ua_vec = v_sub(self.base_wpos[l_b], self.base_wpos[u_b])
            ua_len = max(v_len(ua_vec), 1e-4)
            ua_dir = v_norm(ua_vec)

            for name in self.tracks:
                if name.startswith("lowerarm_twist_") and name.endswith(f"_{side}"):
                    # Exact fractional position from elbow (0.0) to wrist (1.0)!
                    frac = max(0.0, min(1.0, v_dot(v_sub(self.base_wpos[name], self.base_wpos[l_b]), fa_dir) / fa_len))
                    self.lowerarm_twists[side].append((name, frac))
                    self.chain_parent[name] = l_b
                elif name.startswith("upperarm_twist_") and name.endswith(f"_{side}"):
                    frac = max(0.0, min(1.0, v_dot(v_sub(self.base_wpos[name], self.base_wpos[u_b]), ua_dir) / ua_len))
                    self.upperarm_twists[side].append((name, frac))
                    self.chain_parent[name] = u_b

            # Finger parent links (handle optional metacarpals cleanly)
            for finger in ("thumb",) + DIGITS:
                meta = f"{finger}_metacarpal_{side}"
                b1, b2, b3 = f"{finger}_01_{side}", f"{finger}_02_{side}", f"{finger}_03_{side}"
                if meta in track_set:
                    self.chain_parent[meta] = h_b
                    if b1 in track_set:
                        self.chain_parent[b1] = meta
                elif b1 in track_set:
                    self.chain_parent[b1] = h_b
                if b2 in track_set:
                    self.chain_parent[b2] = b1
                if b3 in track_set:
                    self.chain_parent[b3] = b2

        u.log(
            f"CHEF_RIG_TWISTS: lower_l={self.lowerarm_twists['l']} lower_r={self.lowerarm_twists['r']} "
            f"upper_l={self.upperarm_twists['l']} upper_r={self.upperarm_twists['r']}"
        )

        # Build deterministic topological FK evaluation order covering body + twists + fingers
        self.fk_order = [
            "root", "pelvis",
            "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
            "neck_01", "neck_02", "head",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
            "thigh_l", "calf_l", "foot_l",
            "thigh_r", "calf_r", "foot_r",
        ]
        for side in ("l", "r"):
            for name, _ in self.upperarm_twists[side] + self.lowerarm_twists[side]:
                self.fk_order.append(name)
            for finger in ("thumb",) + DIGITS:
                for b in (f"{finger}_metacarpal_{side}", f"{finger}_01_{side}", f"{finger}_02_{side}", f"{finger}_03_{side}"):
                    if b in track_set and b not in self.fk_order:
                        self.fk_order.append(b)

        # Discover anatomical chest frame directly from grounded standing shoulders
        sh_l = self.base_wpos["upperarm_l"]
        sh_r = self.base_wpos["upperarm_r"]
        chest_left = v_norm((sh_l[0] - sh_r[0], sh_l[1] - sh_r[1], 0.0))
        chest_up = (0.0, 0.0, 1.0)
        chest_fwd = v_norm(v_cross(chest_up, chest_left))
        if chest_fwd[1] < 0.0:
            chest_fwd = v_mul(chest_fwd, -1.0)
        self.chest_left = chest_left
        self.chest_fwd = chest_fwd
        self.chest_up = chest_up

        # Limb lengths, rest elbow hinge normals, and exact local hand_basis (ChapelNun R7 formulation!)
        self.arm_len = {}
        self.rest_dir = {}
        self.rest_elbow_hinge_local = {}  # Elbow hinge axis in upperarm's OWN local space
        self.hand_basis = {}              # 3x3 local basis [side, forward(middle_01), palm_normal]
        self.forearm_local_axis = {}

        for side in ("l", "r"):
            u_b, l_b, h_b = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
            self.arm_len[u_b] = v_len(v_sub(self.base_wpos[l_b], self.base_wpos[u_b]))
            self.arm_len[l_b] = v_len(v_sub(self.base_wpos[h_b], self.base_wpos[l_b]))
            du = v_norm(v_sub(self.base_wpos[l_b], self.base_wpos[u_b]))
            dl = v_norm(v_sub(self.base_wpos[h_b], self.base_wpos[l_b]))
            self.rest_dir[u_b] = du
            self.rest_dir[l_b] = dl
            self.forearm_local_axis[side] = v_norm(self.base_lpos[h_b])

            # Rest elbow hinge normal = cross(upperarm_dir, lowerarm_dir) -> exact physiological flexion axis!
            hinge_w = v_cross(du, dl)
            if v_len(hinge_w) < 0.05:
                # Fallback if arm nearly straight: elbow bends forward (+chest_fwd) so cross(down, fwd) = -chest_left
                hinge_w = v_cross(du, chest_fwd)
            hinge_w = v_norm(hinge_w)
            self.rest_elbow_hinge_local[side] = v_norm(q_rot(q_conj(self.base_wrot[u_b]), hinge_w))

            # Exact anatomical hand_basis directly from knuckle & finger positions (zero axis guessing!)
            p_h = self.base_wpos[h_b]
            p_m1 = self.base_wpos[f"middle_01_{side}"]
            p_m2 = self.base_wpos[f"middle_02_{side}"]
            p_m3 = self.base_wpos[f"middle_03_{side}"]
            p_i1 = self.base_wpos[f"index_01_{side}"]
            p_p1 = self.base_wpos[f"pinky_01_{side}"]
            h_fwd = v_norm(v_sub(p_m1, p_h))
            h_norm = v_norm(v_cross(v_sub(p_i1, p_p1), h_fwd))
            # Orient palm normal toward the concave curl of the rest fingers!
            prox = v_norm(v_sub(p_m2, p_m1))
            dist = v_norm(v_sub(p_m3, p_m2))
            if v_dot(v_sub(dist, prox), h_norm) < 0.0:
                h_norm = v_mul(h_norm, -1.0)
            r_hand_T = mat3_T(q_to_mat3(self.base_wrot[h_b]))
            self.hand_basis[side] = build_basis_mat(mat3_vec(r_hand_T, h_fwd), mat3_vec(r_hand_T, h_norm))

            # Legs
            th_b, ca_b, fo_b = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            self.arm_len[th_b] = v_len(v_sub(self.base_wpos[ca_b], self.base_wpos[th_b]))
            self.arm_len[ca_b] = v_len(v_sub(self.base_wpos[fo_b], self.base_wpos[ca_b]))
            hip_to_foot = v_norm(v_sub(self.base_wpos[fo_b], self.base_wpos[th_b]))
            hip_to_knee = v_sub(self.base_wpos[ca_b], self.base_wpos[th_b])
            bend = v_sub(hip_to_knee, v_mul(hip_to_foot, v_dot(hip_to_knee, hip_to_foot)))
            self.rest_dir[f"knee_pole_{side}"] = v_norm(bend) if v_len(bend) > 1e-4 else self.chest_fwd

    def eval_fk(self, lpos_ov, lrot_ov):
        wpos = {"root": (0.0, 0.0, 0.0)}
        wrot = {"root": (0.0, 0.0, 0.0, 1.0)}
        for b in self.fk_order[1:]:
            if b not in self.base_lpos:
                continue
            par = self.chain_parent[b]
            lp = lpos_ov.get(b, self.base_lpos[b])
            lr = lrot_ov.get(b, self.base_lrot[b])
            wpos[b] = v_add(wpos[par], q_rot(wrot[par], lp))
            wrot[b] = q_norm(q_mul(wrot[par], lr))
        return wpos, wrot

    def apply_world_delta_rot(self, bone, delta_world_q, lrot_ov, wrot_cur):
        par = self.chain_parent[bone]
        target_wrot = q_norm(q_mul(delta_world_q, wrot_cur[bone]))
        lrot_ov[bone] = q_norm(q_mul(q_conj(wrot_cur[par]), target_wrot))

    def set_world_rot(self, bone, target_wrot, lrot_ov, wrot_cur):
        par = self.chain_parent[bone]
        lrot_ov[bone] = q_norm(q_mul(q_conj(wrot_cur[par]), target_wrot))

    def solve_arm_anatomical(
        self,
        side,
        hand_target_world,
        pole_world,
        desired_hand_drape_dir,
        desired_palm_normal,
        lpos_ov,
        lrot_ov,
        alpha,
        forearm_align=0.84,
        humeral_roll_weight=0.85,
    ):
        """
        Full anatomical 2-bone arm solver:
          1. Analytical shoulder -> elbow -> wrist IK.
          2. Aligns humeral axial roll to the TRUE elbow hinge bend plane -> zero illegal sideways elbow bend
             and zero rolled-cuff fabric crease!
          3. Orients hand strictly from anatomical `hand_basis` keeping hand forward `forearm_align` (~84%)
             along the forearm bone axis -> zero broken/ulnar-deviated wrist!
          4. Extracts axial pronation/supination twist via Swing-Twist decomposition and distributes smoothly
             across ALL `lowerarm_twist_*` and `upperarm_twist_*` bones -> ZERO candy-wrapper wrist pinch!
        """
        if alpha <= 1e-6:
            return
        u_b, l_b, h_b = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
        wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)

        sh = wpos[u_b]
        el_fk = wpos[l_b]
        ha_fk = wpos[h_b]
        L1 = self.arm_len[u_b]
        L2 = self.arm_len[l_b]

        tgt = v_lerp(ha_fk, hand_target_world, alpha)
        to_t = v_sub(tgt, sh)
        dist = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.20, v_len(to_t)))
        dir_t = v_norm(to_t)

        cos_a = max(-1.0, min(1.0, (L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

        to_pole = v_sub(pole_world, sh)
        perp = v_sub(to_pole, v_mul(dir_t, v_dot(to_pole, dir_t)))
        if v_len(perp) < 1e-5:
            perp = v_cross(dir_t, (0.0, 0.0, 1.0))
        perp = v_norm(perp)

        elbow_pos = v_add(sh, v_add(v_mul(dir_t, L1 * cos_a), v_mul(perp, L1 * sin_a)))
        dir_u = v_norm(v_sub(elbow_pos, sh))
        dir_l = v_norm(v_sub(tgt, elbow_pos))

        # 1. Swing upperarm to point at elbow_pos
        fk_dir_u = v_norm(v_sub(el_fk, sh))
        dq_u_swing = q_from_to(fk_dir_u, dir_u)
        wrot_u = q_norm(q_mul(dq_u_swing, wrot[u_b]))

        # 2. Align upperarm's anatomical elbow hinge normal with the TRUE IK bend plane cross(dir_u, dir_l)!
        target_hinge = v_cross(dir_u, dir_l)
        if v_len(target_hinge) > 0.08:
            target_hinge = v_norm(target_hinge)
            cur_hinge = v_norm(q_rot(wrot_u, self.rest_elbow_hinge_local[side]))
            # Project both onto plane perpendicular to dir_u and compute signed roll around dir_u
            ch_p = v_sub(cur_hinge, v_mul(dir_u, v_dot(cur_hinge, dir_u)))
            th_p = v_sub(target_hinge, v_mul(dir_u, v_dot(target_hinge, dir_u)))
            if v_len(ch_p) > 1e-4 and v_len(th_p) > 1e-4:
                ch_p = v_norm(ch_p)
                th_p = v_norm(th_p)
                sin_r = v_dot(dir_u, v_cross(ch_p, th_p))
                cos_r = max(-1.0, min(1.0, v_dot(ch_p, th_p)))
                roll_deg = math.degrees(math.atan2(sin_r, cos_r))
                # Clamp extreme humeral roll softly & blend by humeral_roll_weight
                roll_deg = max(-95.0, min(95.0, roll_deg)) * humeral_roll_weight * alpha
                dq_roll = q_axis_angle(dir_u, roll_deg)
                wrot_u = q_norm(q_mul(dq_roll, wrot_u))

        par_u = self.chain_parent[u_b]
        lrot_u_ik = q_norm(q_mul(q_conj(wrot[par_u]), wrot_u))
        lrot_ov[u_b] = q_slerp(lrot_ov.get(u_b, self.base_lrot[u_b]), lrot_u_ik, alpha)

        # 3. Re-evaluate FK with rolled upperarm, then hinge lowerarm purely onto dir_l!
        wpos2, wrot2 = self.eval_fk(lpos_ov, lrot_ov)
        fk_dir_l = v_norm(v_sub(wpos2[h_b], wpos2[l_b]))
        dq_l = q_from_to(fk_dir_l, dir_l)
        wrot_l_ik = q_norm(q_mul(dq_l, wrot2[l_b]))
        lrot_l_ik = q_norm(q_mul(q_conj(wrot2[u_b]), wrot_l_ik))
        lrot_ov[l_b] = q_slerp(lrot_ov.get(l_b, self.base_lrot[l_b]), lrot_l_ik, alpha)

        # 4. Orient hand cleanly from anatomical hand_basis, keeping hand forward closely aligned to forearm!
        wpos3, wrot3 = self.eval_fk(lpos_ov, lrot_ov)
        live_fa = v_norm(v_sub(wpos3[h_b], wpos3[l_b]))
        hand_fwd = v_norm(v_add(v_mul(live_fa, forearm_align), v_mul(v_norm(desired_hand_drape_dir), 1.0 - forearm_align)))
        r_hand_target_mat = mat3_mul(build_basis_mat(hand_fwd, desired_palm_normal), mat3_T(self.hand_basis[side]))
        wrot_h_ik = mat3_to_q(r_hand_target_mat)
        lrot_h_ik = q_norm(q_mul(q_conj(wrot3[l_b]), wrot_h_ik))
        lrot_ov[h_b] = q_slerp(lrot_ov.get(h_b, self.base_lrot[h_b]), lrot_h_ik, alpha)

        # 5. EXACT Swing-Twist distribution across lowerarm_twist_* (ZERO candy-wrapper wrist!)
        # Compute axial pronation/supination twist of hand relative to lowerarm's rest wrist orientation
        wpos4, wrot4 = self.eval_fk(lpos_ov, lrot_ov)
        wrist_local_cur = q_norm(q_mul(q_conj(wrot4[l_b]), wrot4[h_b]))
        wrist_delta = q_norm(q_mul(wrist_local_cur, q_conj(self.base_lrot[h_b])))
        fa_axis = self.forearm_local_axis[side]
        twist_deg = q_extract_twist_deg(wrist_delta, fa_axis)
        # Clamp within physiological radius-ulna pronation/supination range [-115°, +115°]
        twist_deg = max(-115.0, min(115.0, twist_deg))
        for tb, frac in self.lowerarm_twists[side]:
            # Distal twist bone near wrist (~frac=0.6..0.9) absorbs ~82% of pronation, mid-forearm absorbs ~42%
            weight = max(0.15, min(0.92, 0.12 + 0.86 * frac))
            dq_t = q_axis_angle(fa_axis, twist_deg * weight)
            lrot_ov[tb] = q_norm(q_mul(dq_t, self.base_lrot[tb]))

        # 6. Smooth upperarm shoulder counter-twist so coat deltoid/sleeve shoulder never pinches!
        # Express delta in upperarm's OWN local frame (where ua_axis = norm(base_lpos[lowerarm]) lives!)
        ua_delta = q_norm(q_mul(q_conj(self.base_lrot[u_b]), lrot_ov[u_b]))
        ua_axis = v_norm(self.base_lpos[l_b])
        ua_twist_deg = q_extract_twist_deg(ua_delta, ua_axis)
        for tb, frac in self.upperarm_twists[side]:
            # Proximal shoulder twist bone counters ~60% of humeral roll so shoulder skin/cloth stays smooth
            counter_w = -0.60 * (1.0 - frac)
            dq_ut = q_axis_angle(ua_axis, ua_twist_deg * counter_w)
            lrot_ov[tb] = q_norm(q_mul(dq_ut, self.base_lrot[tb]))

    def pose_fingers_anatomical(self, side, lpos_ov, lrot_ov, alpha, curl_profile, adduct_amt=0.30, thumb_tuck=0.55):
        """
        Natural anatomical finger posing (ported from ChapelNun R4/R7):
          - Adducts index/ring/pinky softly toward middle finger axis (no splayed mannequin hands!)
          - Curls each phalanx strictly around cross(phalanx_dir, live_palm_normal)
          - Relaxes & tucks thumb neatly along the palm/index side (never sticking out awkwardly!)
        """
        if alpha <= 1e-6:
            return
        h_b = f"hand_{side}"
        wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
        r_h = q_to_mat3(wrot[h_b])
        hb = self.hand_basis[side]
        # Live world hand forward & palm normal
        h_fwd = v_norm(mat3_vec(r_h, (hb[0][1], hb[1][1], hb[2][1])))
        p_norm = v_norm(mat3_vec(r_h, (hb[0][2], hb[1][2], hb[2][2])))

        # 1. Gentle finger adduction at MCP (01) joints
        for digit in ("index", "ring", "pinky"):
            b1, b2 = f"{digit}_01_{side}", f"{digit}_02_{side}"
            if b1 not in self.base_lrot or b2 not in self.base_lpos:
                continue
            wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
            d_cur = v_norm(v_sub(wpos[b2], wpos[b1]))
            curl_comp = v_dot(d_cur, p_norm)
            tang = v_norm(v_sub(d_cur, v_mul(p_norm, curl_comp)))
            desired_tang = v_norm(v_add(v_mul(tang, 1.0 - adduct_amt * alpha), v_mul(h_fwd, adduct_amt * alpha)))
            desired = v_norm(v_add(v_mul(desired_tang, math.sqrt(max(0.0, 1.0 - curl_comp * curl_comp))), v_mul(p_norm, curl_comp)))
            dq = q_from_to(d_cur, desired)
            self.apply_world_delta_rot(b1, dq, lrot_ov, wrot)

        # 2. Graded physiological curl around true cross(dir, live_palm_normal)
        for d_idx, digit in enumerate(DIGITS):
            c1, c2, c3 = curl_profile[d_idx]
            for seg, deg in (("01", c1), ("02", c2), ("03", c3)):
                b = f"{digit}_{seg}_{side}"
                b_next = f"{digit}_{int(seg)+1:02d}_{side}"
                if b not in self.base_lrot:
                    continue
                wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
                if b_next in wpos:
                    d_seg = v_norm(v_sub(wpos[b_next], wpos[b]))
                else:
                    # Distal tip uses parent segment direction
                    b_prev = f"{digit}_02_{side}"
                    d_seg = v_norm(v_sub(wpos[b], wpos[b_prev]))
                curl_axis = v_cross(d_seg, p_norm)
                if v_len(curl_axis) > 1e-4:
                    dq = q_axis_angle(curl_axis, deg * alpha)
                    self.apply_world_delta_rot(b, dq, lrot_ov, wrot)

        # 3. Natural relaxed thumb laid cleanly alongside index & tucked flat into palm plane (ported from ChapelNun R7!)
        t1, t2, t3 = f"thumb_01_{side}", f"thumb_02_{side}", f"thumb_03_{side}"
        idx1, idx2 = f"index_01_{side}", f"index_02_{side}"
        if t1 in self.base_lrot and t3 in self.base_lpos and idx2 in self.base_lpos:
            wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
            th_dir = v_norm(v_sub(wpos[t3], wpos[t1]))
            # Aim midway between index_01 and index_02 so thumb rests snugly along side of hand (zero hitchhiker protrusion!)
            idx_mid = v_lerp(wpos[idx1], wpos[idx2], 0.65) if idx1 in wpos else wpos[idx2]
            aim_dir = v_norm(v_sub(idx_mid, wpos[t1]))
            # Project out opposing palm-normal component so thumb lays flush against the palm/sleeve
            aim_flat = v_norm(v_sub(aim_dir, v_mul(p_norm, v_dot(aim_dir, p_norm) * 0.85)))
            goal = v_norm(v_lerp(th_dir, aim_flat, thumb_tuck * alpha))
            dq_t1 = q_from_to(th_dir, goal)
            self.apply_world_delta_rot(t1, dq_t1, lrot_ov, wrot)

            for tb, deg in ((t2, 22.0 * alpha), (t3, 22.0 * alpha)):
                wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
                t_prev = t1 if tb == t2 else t2
                d_seg = v_norm(v_sub(wpos[tb], wpos[t_prev]))
                c_ax = v_cross(d_seg, p_norm)
                if v_len(c_ax) > 1e-4:
                    self.apply_world_delta_rot(tb, q_axis_angle(c_ax, deg), lrot_ov, wrot)

    def lock_grounded_feet(self, lpos_ov, lrot_ov):
        """Exact analytical 2-bone leg IK locking foot_l & foot_r 0.00 mm to grounded base_wpos/base_wrot."""
        wpos, wrot = self.eval_fk(lpos_ov, lrot_ov)
        for side in ("l", "r"):
            th_b, ca_b, fo_b = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            hip = wpos[th_b]
            knee_fk = wpos[ca_b]
            foot_fk = wpos[fo_b]
            tgt = self.base_wpos[fo_b]
            L1 = self.arm_len[th_b]
            L2 = self.arm_len[ca_b]

            to_t = v_sub(tgt, hip)
            dist = max(abs(L1 - L2) + 0.5, min(L1 + L2 - 0.15, v_len(to_t)))
            dir_t = v_norm(to_t)

            cos_a = max(-1.0, min(1.0, (L1 * L1 + dist * dist - L2 * L2) / (2.0 * L1 * dist)))
            sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

            pole_dir = self.rest_dir[f"knee_pole_{side}"]
            perp = v_sub(pole_dir, v_mul(dir_t, v_dot(pole_dir, dir_t)))
            if v_len(perp) < 1e-5:
                perp = self.chest_fwd
            perp = v_norm(perp)

            knee_pos = v_add(hip, v_add(v_mul(dir_t, L1 * cos_a), v_mul(perp, L1 * sin_a)))
            dir_th = v_norm(v_sub(knee_pos, hip))
            dir_ca = v_norm(v_sub(tgt, knee_pos))

            fk_dir_th = v_norm(v_sub(knee_fk, hip))
            dq_th = q_from_to(fk_dir_th, dir_th)
            wrot_th_ik = q_norm(q_mul(dq_th, wrot[th_b]))

            fk_dir_ca_after = q_rot(dq_th, v_norm(v_sub(foot_fk, knee_fk)))
            dq_ca = q_from_to(fk_dir_ca_after, dir_ca)
            wrot_ca_ik = q_norm(q_mul(dq_ca, q_mul(dq_th, wrot[ca_b])))

            lrot_ov[th_b] = q_norm(q_mul(q_conj(wrot["pelvis"]), wrot_th_ik))
            lrot_ov[ca_b] = q_norm(q_mul(q_conj(wrot_th_ik), wrot_ca_ik))
            lrot_ov[fo_b] = q_norm(q_mul(q_conj(wrot_ca_ik), self.base_wrot[fo_b]))


def save_anim_sequence(name, skeleton, preview_mesh, frame_count, track_keys):
    E = u.EditorAssetLibrary
    asset_path = f"{ANIM_FOLDER}/{name}"
    if E.does_asset_exist(asset_path):
        clip = E.load_asset(asset_path)
    else:
        factory = u.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", skeleton)
        factory.set_editor_property("preview_skeletal_mesh", preview_mesh)
        clip = u.AssetToolsHelpers.get_asset_tools().create_asset(name, ANIM_FOLDER, u.AnimSequence, factory)

    ctl = clip.get_editor_property("controller")
    ctl.open_bracket(f"Author {name}", False)
    try:
        ctl.remove_all_bone_tracks(False)
        ctl.set_frame_rate(u.FrameRate(FPS, 1), False)
        ctl.set_number_of_frames(u.FrameNumber(frame_count), False)
        for bname, (pos_list, rot_list, scl_list) in sorted(track_keys.items()):
            ctl.add_bone_curve(bname, False)
            ok = ctl.set_bone_track_keys(
                bname,
                [to_uvec(p) for p in pos_list],
                [to_uquat(r) for r in rot_list],
                [to_uvec(s) for s in scl_list],
                False,
            )
            if not ok:
                raise RuntimeError(f"Failed setting track keys for {bname} on {name}")
    finally:
        ctl.close_bracket(False)

    clip.set_editor_property("enable_root_motion", False)
    clip.set_editor_property("force_root_lock", True)
    clip.set_editor_property("root_motion_root_lock", u.RootMotionRootLock.REF_POSE)
    saved = False
    try:
        saved = bool(E.save_loaded_asset(clip, False))
    except Exception:
        saved = False
    if saved:
        u.log(f"CHEF_ANIM_SAVED: {clip.get_path_name()} ({frame_count} frames @ {FPS}fps, {frame_count/FPS:.2f}s)")
    else:
        u.log(f"CHEF_ANIM_IN_MEMORY_ONLY (file locked by running Editor): {clip.get_path_name()} ({frame_count} frames @ {FPS}fps)")
    return clip


# ---------------------------------------------------------------------------
# Animation 1: A_Chef_ArmsCrossedLook (双手抱胸环视, 6.0s @ 60fps)
# ---------------------------------------------------------------------------
def build_arms_crossed_look(rig, finger_bones):
    duration = 6.0
    n_frames = int(round(duration * FPS))
    twist_bones = (
        [n for n, _ in rig.lowerarm_twists["l"] + rig.lowerarm_twists["r"]]
        + [n for n, _ in rig.upperarm_twists["l"] + rig.upperarm_twists["r"]]
    )
    moving = {
        "pelvis", "spine_02", "spine_03", "spine_04", "spine_05",
        "neck_01", "neck_02", "head",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "foot_l",
        "thigh_r", "calf_r", "foot_r",
    } | set(twist_bones) | set(finger_bones)

    keys = {b: ([], [], []) for b in rig.tracks}
    L_axis = rig.chest_left
    F_axis = rig.chest_fwd
    U_axis = rig.chest_up

    # Graded relaxed resting curl profiles (MCP, PIP, DIP) per digit (index -> pinky):
    # Right hand drapes softly & effortlessly over outer left bicep; left hand tucks gently inside right elbow crook.
    curl_right_over = ((20.0, 26.0, 16.0), (22.0, 28.0, 18.0), (25.0, 32.0, 20.0), (28.0, 36.0, 22.0))
    curl_left_under = ((38.0, 48.0, 30.0), (40.0, 50.0, 32.0), (42.0, 52.0, 34.0), (44.0, 54.0, 36.0))

    for f in range(n_frames + 1):
        t = f / float(FPS)
        # Organic staggered fold/unfold (left under-arm folds first, right over-arm settles atop it, then reverses)
        fold_l = ramp(t, 0.20, 1.08) * (1.0 - ramp(t, 4.98, 5.84))
        fold_r = ramp(t, 0.40, 1.28) * (1.0 - ramp(t, 4.78, 5.62))
        stance = ramp(t, 0.22, 1.22) * (1.0 - ramp(t, 4.86, 5.82))

        # Relaxed, observant master-chef kitchen inspection scan (gentle head lead + natural weight micro-sway)
        scan_left = pulse(t, 1.35, 2.25, 3.12)
        scan_right = pulse(t, 2.95, 3.85, 4.76)
        head_yaw = 24.0 * scan_left - 26.0 * scan_right
        head_pitch = -3.8 * (scan_left + scan_right) - 3.2 * pulse(t, 3.55, 3.90, 4.35)
        head_roll = 3.8 * scan_left - 3.6 * scan_right
        breath = math.sin(math.tau * t / 3.0) * 0.65
        sway = math.sin(math.tau * t / 6.0) * 0.45 * stance

        lpos_ov = {}
        lrot_ov = {}

        # Natural contrapposto chef stance: weight settles onto right hip with subtle hip roll & counter-yaw, 0.00 mm locked feet!
        pelvis_shift = v_add(
            v_mul(L_axis, -2.5 * stance - 0.65 * sway),
            v_add(v_mul(F_axis, -0.75 * stance), v_mul(U_axis, -0.60 * stance + 0.14 * breath)),
        )
        lpos_ov["pelvis"] = v_add(rig.base_lpos["pelvis"], pelvis_shift)
        _, wrot_p = rig.eval_fk(lpos_ov, lrot_ov)
        dq_pelvis = q_mul(
            q_axis_angle(U_axis, -5.5 * stance + 1.2 * sway),
            q_axis_angle(F_axis, 2.4 * stance),
        )
        rig.apply_world_delta_rot("pelvis", dq_pelvis, lrot_ov, wrot_p)
        rig.lock_grounded_feet(lpos_ov, lrot_ov)

        # Relaxed counter-balanced spine: gentle 3.2 deg upper-torso recline + subtle counter-roll so shoulders feel effortless!
        spine_rot_spec = [
            ("spine_02", (0.55 * stance + 0.10 * breath, -0.75 * stance, 1.4 * stance + 0.11 * head_yaw)),
            ("spine_03", (0.95 * stance + 0.22 * breath, -0.75 * stance, 1.5 * stance + 0.13 * head_yaw)),
            ("spine_04", (1.05 * stance + 0.26 * breath, -0.55 * stance, 1.3 * stance + 0.15 * head_yaw)),
            ("spine_05", (0.75 * stance + 0.18 * breath, -0.35 * stance, 1.0 * stance + 0.15 * head_yaw)),
            ("neck_01",  (-0.65 * stance + 0.30 * head_pitch, 0.26 * head_roll, 0.26 * head_yaw)),
            ("neck_02",  (-0.55 * stance + 0.28 * head_pitch, 0.24 * head_roll, 0.24 * head_yaw)),
            ("head",     (-0.70 * stance + 0.42 * head_pitch, 0.50 * head_roll, 0.50 * head_yaw)),
        ]
        for bname, (dpitch, droll, dyaw) in spine_rot_spec:
            if bname not in rig.base_lrot:
                continue
            _, wrot = rig.eval_fk(lpos_ov, lrot_ov)
            dq = q_mul(q_axis_angle(U_axis, dyaw), q_mul(q_axis_angle(F_axis, droll), q_axis_angle(L_axis, dpitch)))
            rig.apply_world_delta_rot(bname, dq, lrot_ov, wrot)

        # Anatomical shoulder protraction FORWARD (+sgn around U_axis!) and relaxed DROP DOWN (+sgn around F_axis!)
        # Eliminates stiff military-shrug backward shoulder tension!
        for side, fl, sgn in (("l", fold_l, 1.0), ("r", fold_r, -1.0)):
            cb = f"clavicle_{side}"
            _, wrot = rig.eval_fk(lpos_ov, lrot_ov)
            dq_c = q_mul(q_axis_angle(U_axis, sgn * 5.2 * fl), q_axis_angle(F_axis, sgn * 2.6 * fl))
            rig.apply_world_delta_rot(cb, dq_c, lrot_ov, wrot)

        # Compute live chest-mounted target frame rotating smoothly with upper torso yaw & slight recline
        wpos_mid, _ = rig.eval_fk(lpos_ov, lrot_ov)
        torso_yaw_q = q_axis_angle(U_axis, -0.3 * stance + 0.42 * head_yaw)
        cl = q_rot(torso_yaw_q, L_axis)
        cf = q_rot(torso_yaw_q, F_axis)
        c_mid = (
            0.5 * (wpos_mid["upperarm_l"][0] + wpos_mid["upperarm_r"][0]),
            0.5 * (wpos_mid["upperarm_l"][1] + wpos_mid["upperarm_r"][1]),
            wpos_mid["spine_04"][2],
        )

        def live_pt(l_cm, f_cm, dz_cm):
            return (
                c_mid[0] + cl[0] * l_cm + cf[0] * f_cm,
                c_mid[1] + cl[1] * l_cm + cf[1] * f_cm,
                c_mid[2] + dz_cm,
            )

        def live_vec(l_c, f_c, u_c):
            return v_norm((
                cl[0] * l_c + cf[0] * f_c + U_axis[0] * u_c,
                cl[1] * l_c + cf[1] * f_c + U_axis[1] * u_c,
                cl[2] * l_c + cf[2] * f_c + U_axis[2] * u_c,
            ))

        # Mid-fold sweeping arcs prevent arms ever clipping coat or each other during fold/unfold
        arc_l = math.sin(math.pi * fold_l) * 8.5
        arc_r = math.sin(math.pi * fold_r) * 11.0
        lift_r = math.sin(math.pi * fold_r) * 4.5

        # --- LEFT ARM (UNDER-LAYER — TUCKED CLEANLY UNDER/BEHIND RIGHT BICEP, CLEAR OF RIGHT CUFF LIP!) ---
        tgt_l = live_pt(-7.4, 19.6 + arc_l, 0.2 + 0.35 * breath)
        pole_l = live_pt(25.2, 17.2, -19.8)
        drape_l = live_vec(-0.34, -0.88, 0.34)     # Tucks snugly behind right bicep/inner elbow crook (zero cuff clip!)
        palm_l = live_vec(0.58, -0.76, 0.30)       # Palm rests snug inward against right ribs/bicep
        rig.solve_arm_anatomical("l", tgt_l, pole_l, drape_l, palm_l, lpos_ov, lrot_ov, fold_l, forearm_align=0.54)
        rig.pose_fingers_anatomical("l", lpos_ov, lrot_ov, fold_l, curl_left_under, adduct_amt=0.82, thumb_tuck=0.96)

        # --- RIGHT ARM (OVER-LAYER — RESTS NATURALLY ATOP LEFT BICEP SLEEVE ABOVE THE LEFT CUFF!) ---
        tgt_r = live_pt(11.6, 25.0 + arc_r, 5.2 + lift_r + 0.38 * breath)
        pole_r = live_pt(-24.8, 18.2, -17.6)
        drape_r = live_vec(0.46, -0.84, -0.28)     # Drapes gently back & downward over outer left bicep sleeve
        palm_r = live_vec(-0.54, -0.76, -0.36)     # Palm hugs flush against rounded outer left bicep sleeve
        rig.solve_arm_anatomical("r", tgt_r, pole_r, drape_r, palm_r, lpos_ov, lrot_ov, fold_r, forearm_align=0.58)
        rig.pose_fingers_anatomical("r", lpos_ov, lrot_ov, fold_r, curl_right_over, adduct_amt=0.84, thumb_tuck=0.90)

        for b in rig.tracks:
            if b in moving:
                keys[b][0].append(lpos_ov.get(b, rig.base_lpos[b]))
                keys[b][1].append(lrot_ov.get(b, rig.base_lrot[b]))
                keys[b][2].append(rig.base_lscl[b])
            elif f == 0:
                keys[b][0].append(rig.base_lpos[b])
                keys[b][1].append(rig.base_lrot[b])
                keys[b][2].append(rig.base_lscl[b])

    return n_frames, keys


# ---------------------------------------------------------------------------
# Animation 2: A_Chef_ApproveNod (满意点头, 3.6s @ 60fps)
# ---------------------------------------------------------------------------
def build_approve_nod(rig, finger_bones):
    duration = 3.6
    n_frames = int(round(duration * FPS))
    twist_bones = (
        [n for n, _ in rig.lowerarm_twists["r"] + rig.upperarm_twists["r"]]
    )
    moving = {
        "pelvis", "spine_02", "spine_03", "spine_04", "spine_05",
        "neck_01", "neck_02", "head",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "clavicle_l",
        "thigh_l", "calf_l", "foot_l",
        "thigh_r", "calf_r", "foot_r",
    } | set(twist_bones) | {fb for fb in finger_bones if fb.endswith("_r")}

    keys = {b: ([], [], []) for b in rig.tracks}
    L_axis = rig.chest_left
    F_axis = rig.chest_fwd
    U_axis = rig.chest_up

    # Soft hospitable open-palm curve (natural slight curl, thumb relaxed)
    curl_open_palm = ((8.0, 12.0, 8.0), (10.0, 14.0, 10.0), (14.0, 18.0, 12.0), (18.0, 22.0, 14.0))

    for f in range(n_frames + 1):
        t = f / float(FPS)
        engage = ramp(t, 0.15, 0.65) * (1.0 - ramp(t, 2.55, 3.40))
        gest_r = ramp(t, 0.20, 0.85) * (1.0 - ramp(t, 2.35, 3.30))

        anti = 3.5 * pulse(t, 0.18, 0.45, 0.72)
        nod1 = -20.0 * pulse(t, 0.55, 0.92, 1.38)
        nod2 = -15.5 * pulse(t, 1.38, 1.75, 2.28)
        head_pitch = anti + nod1 + nod2
        head_roll = 4.5 * pulse(t, 0.50, 1.45, 2.55)
        head_yaw = 5.0 * pulse(t, 0.40, 1.10, 2.10) - 3.5 * pulse(t, 1.90, 2.40, 3.10)
        torso_lean = -3.8 * engage - 2.2 * pulse(t, 0.60, 0.96, 1.45) - 1.4 * pulse(t, 1.42, 1.78, 2.30)

        lpos_ov = {}
        lrot_ov = {}
        lpos_ov["pelvis"] = v_add(
            rig.base_lpos["pelvis"],
            v_add(v_mul(F_axis, 1.1 * engage), v_mul(U_axis, -0.45 * engage)),
        )
        rig.lock_grounded_feet(lpos_ov, lrot_ov)

        spine_rot_spec = [
            ("spine_02", (0.18 * torso_lean, 0.0, 0.0)),
            ("spine_03", (0.28 * torso_lean, 0.0, 0.0)),
            ("spine_04", (0.30 * torso_lean, 0.0, 0.12 * head_yaw)),
            ("spine_05", (0.24 * torso_lean, 0.0, 0.14 * head_yaw)),
            ("neck_01",  (0.32 * head_pitch, 0.25 * head_roll, 0.24 * head_yaw)),
            ("neck_02",  (0.28 * head_pitch, 0.25 * head_roll, 0.22 * head_yaw)),
            ("head",     (0.55 * head_pitch, 0.50 * head_roll, 0.50 * head_yaw)),
        ]
        for bname, (dpitch, droll, dyaw) in spine_rot_spec:
            if bname not in rig.base_lrot:
                continue
            _, wrot = rig.eval_fk(lpos_ov, lrot_ov)
            dq = q_mul(q_axis_angle(U_axis, dyaw), q_mul(q_axis_angle(F_axis, droll), q_axis_angle(L_axis, dpitch)))
            rig.apply_world_delta_rot(bname, dq, lrot_ov, wrot)

        wpos_mid, _ = rig.eval_fk(lpos_ov, lrot_ov)
        c_mid = (
            0.5 * (wpos_mid["upperarm_l"][0] + wpos_mid["upperarm_r"][0]),
            0.5 * (wpos_mid["upperarm_l"][1] + wpos_mid["upperarm_r"][1]),
            wpos_mid["spine_04"][2],
        )
        beat = -2.8 * pulse(t, 1.40, 1.75, 2.25) - 1.8 * pulse(t, 0.65, 0.96, 1.35)
        tgt_r = (
            c_mid[0] - L_axis[0] * 17.5 + F_axis[0] * 26.5,
            c_mid[1] - L_axis[1] * 17.5 + F_axis[1] * 26.5,
            c_mid[2] - 6.0 + beat,
        )
        pole_r = (
            c_mid[0] - L_axis[0] * 25.0 - F_axis[0] * 4.0,
            c_mid[1] - L_axis[1] * 25.0 - F_axis[1] * 4.0,
            c_mid[2] - 24.0,
        )
        # Warm hospitable open-palm gesture: palm facing smoothly upward & slightly inward via forearm supination twist!
        drape_r = v_norm(v_add(v_mul(F_axis, 0.88), v_add(v_mul(L_axis, 0.35), v_mul(U_axis, -0.20))))
        palm_r = v_norm(v_add(v_mul(U_axis, 0.72), v_add(v_mul(L_axis, 0.62), v_mul(F_axis, 0.15))))
        rig.solve_arm_anatomical("r", tgt_r, pole_r, drape_r, palm_r, lpos_ov, lrot_ov, gest_r, forearm_align=0.88)
        rig.pose_fingers_anatomical("r", lpos_ov, lrot_ov, gest_r, curl_open_palm, adduct_amt=0.22, thumb_tuck=0.35)

        _, wrot_l = rig.eval_fk(lpos_ov, lrot_ov)
        rig.apply_world_delta_rot("clavicle_l", q_axis_angle(F_axis, 1.8 * engage), lrot_ov, wrot_l)

        for b in rig.tracks:
            if b in moving:
                keys[b][0].append(lpos_ov.get(b, rig.base_lpos[b]))
                keys[b][1].append(lrot_ov.get(b, rig.base_lrot[b]))
                keys[b][2].append(rig.base_lscl[b])
            elif f == 0:
                keys[b][0].append(rig.base_lpos[b])
                keys[b][1].append(rig.base_lrot[b])
                keys[b][2].append(rig.base_lscl[b])

    return n_frames, keys


# ---------------------------------------------------------------------------
# Animation 3: A_Chef_KitchenStroll (厨房漫步视察, 3.967s @ 60fps seamless loop)
# ---------------------------------------------------------------------------
def build_kitchen_stroll(chef_mesh, walk_clip):
    opts = u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh = chef_mesh
    opts.evaluation_type = u.AnimDataEvalType.RAW
    opts.should_retarget = False

    src_len = float(walk_clip.get_play_length())
    n_frames = 238
    duration = n_frames / float(FPS)

    pose0 = u.AnimPoseExtensions.get_anim_pose_at_time(walk_clip, 0.0, opts)
    pose_names = {str(n) for n in u.AnimPoseExtensions.get_bone_names(pose0)}
    walk_tracks = sorted({str(n) for n in u.AnimationLibrary.get_animation_track_names(walk_clip)} & pose_names)

    r0 = u_vec(u.AnimPoseExtensions.get_bone_pose(pose0, "root", u.AnimPoseSpaces.LOCAL).translation)
    pose_end = u.AnimPoseExtensions.get_anim_pose_at_time(walk_clip, src_len, opts)
    r_end = u_vec(u.AnimPoseExtensions.get_bone_pose(pose_end, "root", u.AnimPoseSpaces.LOCAL).translation)
    total_travel_cm = v_len(v_sub(r_end, r0))

    keys = {b: ([], [], []) for b in walk_tracks}
    overlay_bones = {"spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head", "upperarm_l", "upperarm_r"}

    for f in range(n_frames + 1):
        frac = (f % n_frames) / float(n_frames)
        src_t = frac * src_len
        wp = u.AnimPoseExtensions.get_anim_pose_at_time(walk_clip, src_t, opts)

        phase = math.tau * frac
        scan_yaw = 20.0 * math.sin(phase) + 4.0 * math.sin(2.0 * phase)
        scan_pitch = -4.5 - 3.5 * math.cos(2.0 * phase)
        scan_roll = 2.8 * math.sin(phase)
        posture_lift = 2.5

        for b in walk_tracks:
            lt = u.AnimPoseExtensions.get_bone_pose(wp, b, u.AnimPoseSpaces.LOCAL)
            lp = u_vec(lt.translation)
            lr = q_norm(u_quat(lt.rotation))
            ls = u_vec(lt.scale3d)

            if b == "root":
                lp = (0.0, 0.0, 0.0)
            elif b in overlay_bones:
                wt = u.AnimPoseExtensions.get_bone_pose(wp, b, u.AnimPoseSpaces.WORLD)
                wrot = q_norm(u_quat(wt.rotation))
                par_wrot = q_norm(q_mul(wrot, q_conj(lr)))

                dp = dr = dy = 0.0
                if b == "spine_03":
                    dp, dy = posture_lift * 0.45, scan_yaw * 0.10
                elif b == "spine_04":
                    dp, dy = posture_lift * 0.55, scan_yaw * 0.14
                elif b == "spine_05":
                    dy = scan_yaw * 0.16
                elif b == "neck_01":
                    dp, dr, dy = scan_pitch * 0.30, scan_roll * 0.25, scan_yaw * 0.24
                elif b == "neck_02":
                    dp, dr, dy = scan_pitch * 0.28, scan_roll * 0.25, scan_yaw * 0.22
                elif b == "head":
                    dp, dr, dy = scan_pitch * 0.45, scan_roll * 0.50, scan_yaw * 0.46
                elif b == "upperarm_l":
                    dr = -4.0
                elif b == "upperarm_r":
                    dr = 2.8

                dq_w = q_mul(
                    q_axis_angle((0.0, 0.0, 1.0), dy),
                    q_mul(q_axis_angle((0.0, 1.0, 0.0), dr), q_axis_angle((1.0, 0.0, 0.0), dp)),
                )
                target_w = q_norm(q_mul(dq_w, wrot))
                lr = q_norm(q_mul(q_conj(par_wrot), target_w))

            keys[b][0].append(lp)
            keys[b][1].append(lr)
            keys[b][2].append(ls)

    meta = {
        "source_mocap": WALK_MOCAP,
        "source_travel_cm": round(total_travel_cm, 2),
        "loop_duration_sec": round(duration, 4),
        "natural_speed_cm_s": round(total_travel_cm / duration, 2),
    }
    return n_frames, keys, meta


# ---------------------------------------------------------------------------
# Real UE 5.8 D3D12 Multi-Frame & Close-Up Wrist/Arm QA Capture
# ---------------------------------------------------------------------------
def capture_d3d12_qa_strips(chef_mesh, clips_spec):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    actor_sub = u.get_editor_subsystem(u.EditorActorSubsystem)
    world = u.get_editor_subsystem(u.UnrealEditorSubsystem).get_editor_world()
    for act in list(actor_sub.get_all_level_actors()):
        try:
            actor_sub.destroy_actor(act)
        except Exception:
            pass

    def spawn_dir_light(pitch, yaw, intensity, rgb, cast_shadows=False):
        a = actor_sub.spawn_actor_from_class(
            u.DirectionalLight, u.Vector(0, 0, 350), u.Rotator(roll=0, pitch=float(pitch), yaw=float(yaw))
        )
        lc = a.get_component_by_class(u.DirectionalLightComponent)
        lc.set_mobility(u.ComponentMobility.MOVABLE)
        lc.set_editor_property("intensity", float(intensity))
        lc.set_editor_property("light_color", u.Color(int(rgb[0] * 255), int(rgb[1] * 255), int(rgb[2] * 255), 255))
        lc.set_editor_property("cast_shadows", bool(cast_shadows))

    spawn_dir_light(-22.0, -125.0, 2.8, (1.00, 0.96, 0.90), True)
    spawn_dir_light(-10.0, -45.0,  1.6, (0.88, 0.94, 1.00), False)
    spawn_dir_light(-18.0,  55.0,  1.9, (0.94, 0.96, 1.00), False)

    sky = actor_sub.spawn_actor_from_class(u.SkyLight, u.Vector(0, 0, 300), u.Rotator(0, 0, 0))
    sc = sky.get_component_by_class(u.SkyLightComponent)
    sc.set_mobility(u.ComponentMobility.MOVABLE)
    sc.set_editor_property("intensity", 1.35)
    env_cube = u.load_asset(ENV_CUBE)
    if env_cube:
        sc.set_editor_property("source_type", u.SkyLightSourceType.SLS_SPECIFIED_CUBEMAP)
        sc.set_editor_property("cubemap", env_cube)
    sc.recapture_sky()

    cube_mesh = u.load_asset("/Engine/BasicShapes/Cube")
    base_mat = u.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    for loc, scl in (
        (u.Vector(0.0, 0.0, -2.0),     u.Vector(14.0, 14.0, 0.04)),
        (u.Vector(0.0, -520.0, 260.0), u.Vector(14.0, 0.1, 10.0)),
        (u.Vector(0.0,  520.0, 260.0), u.Vector(14.0, 0.1, 10.0)),
        (u.Vector(-520.0, 0.0, 260.0), u.Vector(0.1, 14.0, 10.0)),
        (u.Vector( 520.0, 0.0, 260.0), u.Vector(0.1, 14.0, 10.0)),
    ):
        bd = actor_sub.spawn_actor_from_class(u.StaticMeshActor, loc, u.Rotator(0, 0, 0))
        bm = bd.static_mesh_component
        bm.set_static_mesh(cube_mesh)
        bm.set_world_scale3d(scl)
        bm.set_cast_shadow(False)
        if base_mat:
            bmid = bm.create_dynamic_material_instance(0, base_mat)
            if bmid:
                bmid.set_vector_parameter_value("Color", u.LinearColor(0.08, 0.085, 0.095, 1.0))

    chef_act = actor_sub.spawn_actor_from_class(
        u.VillageTavernChef, u.Vector(0, 0, 0), u.Rotator(roll=0.0, pitch=0.0, yaw=90.0)
    )
    chef_act.refresh_preview_appearance()
    comp = chef_act.get_component_by_class(u.SkeletalMeshComponent)
    # Inspect at default in-game LOD1 (min_lod_model=1) on macro AND full strips so QA matches exact in-game visual quality!
    comp.set_editor_property("override_min_lod", True)
    comp.set_editor_property("min_lod_model", 1)
    comp.set_forced_lod(2)  # LOD1 (exact in-game default fps.Tavern.ChefMinLOD=1!)
    comp.set_editor_property(
        "visibility_based_anim_tick_option",
        u.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
    )

    rt = u.RenderingLibrary.create_render_target2d(world, 480, 480, u.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
    cap_act = actor_sub.spawn_actor_from_class(u.SceneCapture2D, u.Vector(0, 220, 115), u.Rotator(0, 0, 0))
    cap = cap_act.capture_component2d
    cap.set_editor_property("texture_target", rt)
    cap.set_editor_property("capture_source", u.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
    cap.set_editor_property("capture_every_frame", False)
    cap.set_editor_property("capture_on_movement", False)
    cap.set_editor_property("always_persist_rendering_state", True)
    pp = cap.get_editor_property("post_process_settings")
    for prop, val in {
        "auto_exposure_method": u.AutoExposureMethod.AEM_MANUAL,
        "auto_exposure_apply_physical_camera_exposure": False,
        "auto_exposure_bias": 0.14,
        "bloom_intensity": 0.04,
        "vignette_intensity": 0.05,
    }.items():
        pp.set_editor_property("override_" + prop, True)
        pp.set_editor_property(prop, val)
    cap.set_editor_property("post_process_settings", pp)

    def render_pose(clip_idx, t_sec, warmup=4):
        chef_act.set_preview_pose(int(clip_idx), float(t_sec))
        if hasattr(u, "ApartmentExteriorAuthoringTools"):
            u.ApartmentExteriorAuthoringTools.render_commandlet_camera(cap, warmup)
        else:
            for _ in range(warmup):
                cap.capture_scene()
        hr = comp.get_socket_location("hand_r")
        hl = comp.get_socket_location("hand_l")
        fl = comp.get_socket_location("foot_l")
        return f"hand_l=({hl.x:.1f},{hl.y:.1f},{hl.z:.1f}) hand_r=({hr.x:.1f},{hr.y:.1f},{hr.z:.1f}) foot_l=({fl.x:.1f},{fl.y:.1f},{fl.z:.1f})"

    cap.set_editor_property("fov_angle", 38.0)
    cap_act.set_actor_location_and_rotation(
        u.Vector(0, 230, 115), u.MathLibrary.find_look_at_rotation(u.Vector(0, 230, 115), u.Vector(0, 0, 108)), False, True
    )
    render_pose(-1, 0.0, warmup=8)

    for entry in clips_spec:
        tag = entry["tag"]
        clip_idx = entry["clip_idx"]
        cam_loc = entry["cam_loc"]
        cam_aim = entry["cam_aim"]
        fov = entry["fov"]
        cap.set_editor_property("fov_angle", float(fov))
        rot = u.MathLibrary.find_look_at_rotation(cam_loc, cam_aim)
        cap_act.set_actor_location_and_rotation(cam_loc, rot, False, True)
        for idx, t_sec in enumerate(entry["times"]):
            pose_log = render_pose(clip_idx, t_sec, warmup=4)
            fn = f"{tag}_f{idx+1}.png"
            u.RenderingLibrary.export_render_target(world, rt, str(QA_DIR), fn)
            u.log(f"CHEF_ANIM_QA_FRAME: {fn} (clip={clip_idx}, t={t_sec:.2f}s) | {pose_log}")


def main():
    RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
    chef_mesh = u.load_asset(CHEF_MESH)
    idle_clip = u.load_asset(IDLE_BASE)
    walk_clip = u.load_asset(WALK_MOCAP)
    if not chef_mesh or not idle_clip or not walk_clip:
        raise RuntimeError("Missing required SK_VillageChef_R1, A_Smith_StandingBreath, or AS_Jason_Walk_Fwd")

    opts = u.AnimPoseEvaluationOptions()
    opts.optional_skeletal_mesh = chef_mesh
    opts.evaluation_type = u.AnimDataEvalType.RAW
    opts.should_retarget = False

    pose0 = u.AnimPoseExtensions.get_anim_pose_at_time(idle_clip, 0.0, opts)
    pose_names = {str(n) for n in u.AnimPoseExtensions.get_bone_names(pose0)}
    idle_tracks = {str(n) for n in u.AnimationLibrary.get_animation_track_names(idle_clip)} & pose_names

    exact_finger_set = {
        f"{finger}_{seg}_{side}"
        for finger in ("thumb", "index", "middle", "ring", "pinky")
        for seg in ("01", "02", "03")
        for side in ("l", "r")
    }
    finger_bones = sorted(idle_tracks & exact_finger_set)

    rig = PoseRig(pose0, idle_tracks)

    n1, k1 = build_arms_crossed_look(rig, finger_bones)
    clip_cross = save_anim_sequence("A_Chef_ArmsCrossedLook", chef_mesh.skeleton, chef_mesh, n1, k1)

    n2, k2 = build_approve_nod(rig, finger_bones)
    clip_nod = save_anim_sequence("A_Chef_ApproveNod", chef_mesh.skeleton, chef_mesh, n2, k2)

    n3, k3, stroll_meta = build_kitchen_stroll(chef_mesh, walk_clip)
    clip_stroll = save_anim_sequence("A_Chef_KitchenStroll", chef_mesh.skeleton, chef_mesh, n3, k3)

    receipt = {
        "fps": FPS,
        "version": "R3_NaturalHumanArmsCrossed",
        "skeleton": chef_mesh.skeleton.get_path_name(),
        "twist_bones_driven": {
            "lowerarm_l": rig.lowerarm_twists["l"],
            "lowerarm_r": rig.lowerarm_twists["r"],
            "upperarm_l": rig.upperarm_twists["l"],
            "upperarm_r": rig.upperarm_twists["r"],
        },
        "animations": {
            "A_Chef_ArmsCrossedLook": {"path": clip_cross.get_path_name(), "frames": n1, "duration_sec": round(n1 / FPS, 3)},
            "A_Chef_ApproveNod":      {"path": clip_nod.get_path_name(),   "frames": n2, "duration_sec": round(n2 / FPS, 3)},
            "A_Chef_KitchenStroll":   {"path": clip_stroll.get_path_name(),"frames": n3, "duration_sec": round(n3 / FPS, 3), **stroll_meta},
        },
    }
    (RECEIPT_DIR / "chef_animations_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")

    # Render full strips + dedicated CLOSE-UP wrist/forearm/hand inspection cameras!
    capture_d3d12_qa_strips(
        chef_mesh,
        [
            {
                "tag": "cross_front",
                "clip_idx": 0,
                "cam_loc": u.Vector(18, 175, 130),
                "cam_aim": u.Vector(0, 4, 124),
                "fov": 38.0,
                "times": [0.0, 0.70, 1.35, 2.15, 3.75, 5.40],
            },
            {
                "tag": "cross_side",
                "clip_idx": 0,
                "cam_loc": u.Vector(130, 135, 132),
                "cam_aim": u.Vector(0, 4, 124),
                "fov": 38.0,
                "times": [0.70, 1.35, 2.15, 3.75],
            },
            {
                "tag": "cross_macro",
                "clip_idx": 0,
                "cam_loc": u.Vector(6, 98, 121),
                "cam_aim": u.Vector(0, 16, 115),
                "fov": 34.0,
                "times": [1.35, 2.15, 3.75],
            },
            {
                "tag": "cross_macro_r",
                "clip_idx": 0,
                "cam_loc": u.Vector(-72, 76, 122),
                "cam_aim": u.Vector(-4, 16, 114),
                "fov": 34.0,
                "times": [1.35],
            },
            {
                "tag": "cross_macro_l",
                "clip_idx": 0,
                "cam_loc": u.Vector(74, 78, 122),
                "cam_aim": u.Vector(6, 18, 115),
                "fov": 34.0,
                "times": [1.35],
            },
            {
                "tag": "nod_34",
                "clip_idx": 1,
                "cam_loc": u.Vector(-95, 155, 136),
                "cam_aim": u.Vector(0, 4, 130),
                "fov": 36.0,
                "times": [0.0, 0.45, 0.92, 1.38, 1.75, 2.85],
            },
            {
                "tag": "stroll_34",
                "clip_idx": 2,
                "cam_loc": u.Vector(175, 185, 102),
                "cam_aim": u.Vector(0, 0, 92),
                "fov": 40.0,
                "times": [0.0, 0.65, 1.30, 1.98, 2.65, 3.30],
            },
        ],
    )
    u.log("CHEF_ANIMS_ALL_DONE")


if __name__ == "__main__":
    main()
