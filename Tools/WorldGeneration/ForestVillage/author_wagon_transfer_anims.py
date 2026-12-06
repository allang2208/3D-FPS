"""Headless UE 5.8 Authoring Pipeline for Dedicated 60fps Wagon Boarding & Alighting Clips.

Authors 8 non-looping analytical-IK UAnimSequence assets calibrated 1:1 to the shared
3-wagon cockpit geometry (LumberMill / Quarry / IronMine):
  - Front wheel hub step:  X=112, Y=+-82, Z=48 cm (wheel tire top Z=74.88 cm)
  - Oak footboard top:     X=[124.5..159.5], Y=[-58..+58], Z=94.0 cm
  - Oak driver bench top:  X=[92..124], Y=[-58..+58], Z=136.0 cm
  - Wooden armrest rails:  X=[96..124], Y=+-58, Z=148.0 cm
  - Front dash top rail:   X=158, Y=[-58..+58], Z=138.0 cm

Output Assets (all 60 fps, non-looping, EnableRootMotion=False, ForceRootLock=True):
  Male (SK_Smith_Body / SKM_Jason_body_Skeleton — shared by LumberMill, Quarry, IronMine drivers):
    1. /Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_BoardWagon_L   (105f, 1.75 s)
    2. /Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_BoardWagon_R   (105f, 1.75 s)
    3. /Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_AlightWagon_L  ( 99f, 1.65 s)
    4. /Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_AlightWagon_R  ( 99f, 1.65 s)
  Female Researcher (SK_FemaleResearcher / SK_FemaleResearcher_Skeleton):
    5. /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonBoard_L  (105f, 1.75 s)
    6. /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonBoard_R  (105f, 1.75 s)
    7. /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonAlight_L ( 99f, 1.65 s)
    8. /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female/A_FemaleResearcher_WagonAlight_R ( 99f, 1.65 s)

Exact Root Trajectory Contract (duplicated identically in C++ FWagonTransferCurve::Eval):
  - u in [0, 1] maps Standing Ground beside wagon (u=0) -> Seated Bench (u=1).
  - For Alighting (t_alight in [0, 1]), curve parameter u = 1.0 - t_alight.
  - Endpoints blend seamlessly with exact frame 0 of Idle (u=0) and DriveWagon / WagonSit (u=1) for 0-pop transitions.
"""
from __future__ import annotations

import datetime
import json
import math
from pathlib import Path
import unreal as ue

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()

MALE_DEST = "/Game/ForestPathStudy/VillageRegion/LumberMill/Animations"
MALE_SK = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"
MALE_IDLE = "/Game/Characters/JasonPlayer20261003/Animations/J_MM_Idle"
MALE_DRIVE = f"{MALE_DEST}/A_LJ_DriveWagon_Idle"
MALE_BENCH = "/Game/Characters/JasonPlayer20261003/FurnitureRest20261022/RefineV2/A_Rest_Bench_Idle"

FEMALE_DEST = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female"
FEMALE_SK = f"{FEMALE_DEST}/SK_FemaleResearcher"
FEMALE_IDLE = f"{FEMALE_DEST}/A_FemaleResearcher_Idle"
FEMALE_SIT = f"{FEMALE_DEST}/A_FemaleResearcher_WagonSit"
FEMALE_BENCH = "/Game/Characters/KaitlinPlayer20261023/ChairReuse20261024/K_A_Rest_Bench_Idle"
FEMALE_FLAT = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_8ebb324721_A_Rest_Bench_Idle"

RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsForestPath/WagonTransferAnims20261206")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = RECEIPT_DIR / "receipt.json"


# ==============================================================================
# Vector / Quaternion / Smoothstep Math
# ==============================================================================
def v_add(a, b): return (a[0] + b[0], a[1] + b[1], a[2] + b[2])
def v_sub(a, b): return (a[0] - b[0], a[1] - b[1], a[2] - b[2])
def v_scale(a, s): return (a[0] * s, a[1] * s, a[2] * s)
def v_dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def v_cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
def v_len(a): return math.sqrt(v_dot(a, a))
def v_norm(a):
    l = v_len(a)
    return (a[0] / l, a[1] / l, a[2] / l) if l > 1e-8 else (0.0, 0.0, 1.0)
def v_lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def clamp01(x): return 0.0 if x <= 0.0 else (1.0 if x >= 1.0 else x)


def smoothstep(a, b, x):
    if abs(b - a) < 1e-8:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * (3.0 - 2.0 * t)


def smootherstep(a, b, x):
    if abs(b - a) < 1e-8:
        return 1.0 if x >= b else 0.0
    t = clamp01((x - a) / (b - a))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def q_norm(q):
    l = math.sqrt(q[0]*q[0] + q[1]*q[1] + q[2]*q[2] + q[3]*q[3])
    return (q[0]/l, q[1]/l, q[2]/l, q[3]/l) if l > 1e-9 else (0.0, 0.0, 0.0, 1.0)


def q_mul(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (
        aw*bx + ax*bw + ay*bz - az*by,
        aw*by - ax*bz + ay*bw + az*bx,
        aw*bz + ax*by - ay*bx + az*bw,
        aw*bw - ax*bx - ay*by - az*bz,
    )


def q_inv(q): return (-q[0], -q[1], -q[2], q[3])


def q_slerp(a, b, t):
    a, b = q_norm(a), q_norm(b)
    dot = a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3]
    if dot < 0.0:
        b = (-b[0], -b[1], -b[2], -b[3])
        dot = -dot
    if dot > 0.9995:
        return q_norm((a[0] + t*(b[0]-a[0]), a[1] + t*(b[1]-a[1]), a[2] + t*(b[2]-a[2]), a[3] + t*(b[3]-a[3])))
    th = math.acos(max(-1.0, min(1.0, dot)))
    s0 = math.sin((1.0 - t) * th) / math.sin(th)
    s1 = math.sin(t * th) / math.sin(th)
    return q_norm((a[0]*s0 + b[0]*s1, a[1]*s0 + b[1]*s1, a[2]*s0 + b[2]*s1, a[3]*s0 + b[3]*s1))


def q_rot(q, v):
    qx, qy, qz, qw = q
    vx, vy, vz = v
    tx = 2.0 * (qy * vz - qz * vy)
    ty = 2.0 * (qz * vx - qx * vz)
    tz = 2.0 * (qx * vy - qy * vx)
    return (
        vx + qw * tx + (qy * tz - qz * ty),
        vy + qw * ty + (qz * tx - qx * tz),
        vz + qw * tz + (qx * ty - qy * tx),
    )


def q_axis_angle(axis, deg):
    u = v_norm(axis)
    h = math.radians(deg) * 0.5
    s = math.sin(h)
    return (u[0] * s, u[1] * s, u[2] * s, math.cos(h))


def q_from_basis(ex, ey, ez):
    if v_dot(v_cross(ex, ey), ez) < 0.0:
        ez = v_scale(ez, -1.0)
    m00, m01, m02 = ex[0], ey[0], ez[0]
    m10, m11, m12 = ex[1], ey[1], ez[1]
    m20, m21, m22 = ex[2], ey[2], ez[2]
    tr = m00 + m11 + m22
    if tr > 0.0:
        s = math.sqrt(tr + 1.0) * 2.0
        return q_norm(((m21 - m12) / s, (m02 - m20) / s, (m10 - m01) / s, 0.25 * s))
    elif m00 > m11 and m00 > m22:
        s = math.sqrt(1.0 + m00 - m11 - m22) * 2.0
        return q_norm((0.25 * s, (m01 + m10) / s, (m02 + m20) / s, (m21 - m12) / s))
    elif m11 > m22:
        s = math.sqrt(1.0 + m11 - m00 - m22) * 2.0
        return q_norm(((m01 + m10) / s, 0.25 * s, (m12 + m21) / s, (m02 - m20) / s))
    else:
        s = math.sqrt(1.0 + m22 - m00 - m11) * 2.0
        return q_norm(((m02 + m20) / s, (m12 + m21) / s, 0.25 * s, (m10 - m01) / s))


def q_swing_twist(q, axis):
    q = q_norm(q)
    if q[3] < 0.0:
        q = (-q[0], -q[1], -q[2], -q[3])
    ax = v_norm(axis)
    proj = q[0]*ax[0] + q[1]*ax[1] + q[2]*ax[2]
    tw = q_norm((ax[0]*proj, ax[1]*proj, ax[2]*proj, q[3]))
    sw = q_norm(q_mul(q, q_inv(tw)))
    tw_sin = tw[0]*ax[0] + tw[1]*ax[1] + tw[2]*ax[2]
    tw_deg = math.degrees(2.0 * math.atan2(tw_sin, tw[3]))
    return sw, tw, tw_deg


def q_clamp_angle(q, max_deg):
    q = q_norm(q)
    if q[3] < 0.0:
        q = (-q[0], -q[1], -q[2], -q[3])
    ang = math.degrees(2.0 * math.acos(max(-1.0, min(1.0, q[3]))))
    if ang <= max_deg or ang < 1e-4:
        return q, ang
    ax = v_norm((q[0], q[1], q[2]))
    return q_axis_angle(ax, max_deg), max_deg


def tf_from_ue(t: ue.Transform):
    p = (float(t.translation.x), float(t.translation.y), float(t.translation.z))
    r = q_norm((float(t.rotation.x), float(t.rotation.y), float(t.rotation.z), float(t.rotation.w)))
    s = (float(t.scale3d.x), float(t.scale3d.y), float(t.scale3d.z))
    return (p, r, s)


def tf_mul(parent, local):
    pp, pr, ps = parent
    lp, lr, ls = local
    sp = (lp[0] * ps[0], lp[1] * ps[1], lp[2] * ps[2])
    wp = v_add(pp, q_rot(pr, sp))
    wr = q_norm(q_mul(pr, lr))
    ws = (ps[0] * ls[0], ps[1] * ls[1], ps[2] * ls[2])
    return (wp, wr, ws)


def tf_inv(tf):
    p, r, s = tf
    ir = q_inv(r)
    is_ = (1.0/s[0] if abs(s[0]) > 1e-8 else 1.0,
           1.0/s[1] if abs(s[1]) > 1e-8 else 1.0,
           1.0/s[2] if abs(s[2]) > 1e-8 else 1.0)
    ip = q_rot(ir, (-p[0], -p[1], -p[2]))
    return ((ip[0]*is_[0], ip[1]*is_[1], ip[2]*is_[2]), ir, is_)


def tf_point(tf, pt):
    p, r, s = tf
    return v_add(p, q_rot(r, (pt[0]*s[0], pt[1]*s[1], pt[2]*s[2])))


# ==============================================================================
# Shared Exact Actor Root Curve (1:1 identical to C++ FWagonTransferCurve::Eval)
# ==============================================================================
def eval_actor_root_wagon(u_ground_to_seat: float, side_sign: float, seat_y: float):
    """Return (actor_x, actor_y, actor_z, actor_yaw_deg) in Wagon Local Space."""
    u = clamp01(u_ground_to_seat)
    x_ground = 128.0
    y_ground = side_sign * 134.0
    z_ground = 88.0
    yaw_ground = -side_sign * 90.0  # Left (-1) faces +90 (+Y); Right (+1) faces -90 (-Y)

    x_seat = 102.0
    z_seat = 173.0
    z_hub = 132.0

    # 3-stage biomechanical Y: ground staging (134) -> step in beside wheel (100) -> hub stand (66) -> bench seat
    w_y1 = smootherstep(0.02, 0.24, u)
    w_y2 = smootherstep(0.28, 0.58, u)
    w_y3 = smootherstep(0.58, 0.88, u)
    y_step_in = side_sign * 100.0
    y_hub_stand = side_sign * 66.0
    y = y_ground + (y_step_in - y_ground) * w_y1 + (y_hub_stand - y_step_in) * w_y2 + (seat_y - y_hub_stand) * w_y3

    w_x_fwd = smoothstep(0.18, 0.62, u)
    w_x_back = smoothstep(0.66, 0.94, u)
    x = x_ground + 8.0 * math.sin(math.pi * w_x_fwd) + (x_seat - x_ground) * w_x_back

    # 2-stage Z: ground (88) -> wheel-hub stand (132) -> crouched bench settle (173)
    w_z1 = smootherstep(0.26, 0.56, u)
    w_z2 = smootherstep(0.56, 0.84, u)
    z = z_ground + (z_hub - z_ground) * w_z1 + (z_seat - z_hub) * w_z2

    w_yaw = smootherstep(0.60, 0.90, u)
    yaw = yaw_ground * (1.0 - w_yaw)
    return (x, y, z, yaw)


def wagon_pt_to_body(wagon_pt, actor_pose, body_drop_z: float, right_sign: float):
    ax, ay, az, yaw_deg = actor_pose
    dx = wagon_pt[0] - ax
    dy = wagon_pt[1] - ay
    dz = wagon_pt[2] - (az - body_drop_z)
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    fwd = dx * c + dy * s
    right = -dx * s + dy * c
    return (right * right_sign, fwd, dz)


def wagon_vec_to_body(wagon_vec, yaw_deg: float, right_sign: float):
    rad = math.radians(yaw_deg)
    c, s = math.cos(rad), math.sin(rad)
    fwd = wagon_vec[0] * c + wagon_vec[1] * s
    right = -wagon_vec[0] * s + wagon_vec[1] * c
    return v_norm((right * right_sign, fwd, wagon_vec[2]))


# ==============================================================================
# Analytical IK Rig Session (Works for BOTH SK_Smith_Body & SK_FemaleResearcher)
# ==============================================================================
class WagonTransferRig:
    def __init__(self, body_path, idle_path, seated_path, bench_path, flat_path, dest_dir, body_drop_z, seat_y_default):
        self.dest_dir = dest_dir
        self.body_drop_z = body_drop_z
        self.seat_y_default = seat_y_default
        self.body = ue.load_asset(body_path)
        self.idle_clip = ue.load_asset(idle_path)
        self.seated_clip = ue.load_asset(seated_path)
        self.bench_clip = ue.load_asset(bench_path)
        self.flat_clip = ue.load_asset(flat_path) if flat_path else self.idle_clip
        if not all((self.body, self.idle_clip, self.seated_clip, self.bench_clip)):
            raise RuntimeError(f"Missing required assets for {body_path}")
        self.skeleton = self.body.skeleton
        self.opts = ue.AnimPoseEvaluationOptions()
        self.opts.optional_skeletal_mesh = self.body
        self.opts.evaluation_type = ue.AnimDataEvalType.RAW
        self.opts.should_retarget = False

        pose = ue.AnimPoseExtensions.get_anim_pose_at_time(self.idle_clip, 0.0, self.opts)
        self.bone_names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose)]
        self._resolve_parents(pose)

        self.idle_local, self.idle_world = self.sample_clip_frame(self.idle_clip, 0.0)
        self.seated_local, self.seated_world = self.sample_clip_frame(self.seated_clip, 0.0)
        self.bench_local, self.bench_world = self.sample_clip_frame(self.bench_clip, 0.0)
        self.flat_local, self.flat_world = self.sample_clip_frame(self.flat_clip, 0.0)

        self.right_sign = -1.0 if (self.idle_world["upperarm_r"][0][0] < self.idle_world["upperarm_l"][0][0]) else 1.0
        self.ankle_to_sole = float(self.idle_world["foot_l"][0][2])
        self._calibrate_limbs()
        ue.log(f"[WAGON-ANIM] Rig ready {self.body.get_name()}: bones={len(self.bone_names)} right_sign={self.right_sign} ankle_z={self.ankle_to_sole:.2f}cm")

    def pt(self, right_cm, fwd_cm, up_cm):
        return (right_cm * self.right_sign, fwd_cm, up_cm)

    def vec(self, right, fwd, up):
        return v_norm((right * self.right_sign, fwd, up))

    def _resolve_parents(self, pose):
        locals_map = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        worlds_map = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose, b, ue.AnimPoseSpaces.WORLD)) for b in self.bone_names}
        known = {
            "root": None, "pelvis": "root",
            "spine_01": "pelvis", "spine_02": "spine_01", "spine_03": "spine_02",
            "spine_04": "spine_03", "spine_05": "spine_04",
            "neck_01": "spine_05", "neck_02": "neck_01", "head": "neck_02",
            "clavicle_l": "spine_05", "upperarm_l": "clavicle_l", "lowerarm_l": "upperarm_l", "hand_l": "lowerarm_l",
            "clavicle_r": "spine_05", "upperarm_r": "clavicle_r", "lowerarm_r": "upperarm_r", "hand_r": "lowerarm_r",
            "thigh_l": "pelvis", "calf_l": "thigh_l", "foot_l": "calf_l", "ball_l": "foot_l",
            "thigh_r": "pelvis", "calf_r": "thigh_r", "foot_r": "calf_r", "ball_r": "foot_r",
        }
        for side in ("l", "r"):
            for digit in ("thumb", "index", "middle", "ring", "pinky"):
                meta = f"{digit}_metacarpal_{side}"
                j1, j2, j3 = f"{digit}_01_{side}", f"{digit}_02_{side}", f"{digit}_03_{side}"
                if meta in locals_map:
                    known[meta] = f"hand_{side}"
                    known[j1] = meta
                else:
                    known[j1] = f"hand_{side}"
                known[j2] = j1
                known[j3] = j2
            for tw in ("upperarm_twist_01", "upperarm_twist_02", "lowerarm_twist_01", "lowerarm_twist_02"):
                known[f"{tw}_{side}"] = f"{'upperarm' if 'upperarm' in tw else 'lowerarm'}_{side}"
            for tw in ("thigh_twist_01", "thigh_twist_02", "calf_twist_01", "calf_twist_02"):
                known[f"{tw}_{side}"] = f"{'thigh' if 'thigh' in tw else 'calf'}_{side}"

        self.parent = {}
        for b in self.bone_names:
            cand = known.get(b)
            if cand is not None and cand in worlds_map:
                pred_p, _, _ = tf_mul(worlds_map[cand], locals_map[b])
                if v_len(v_sub(pred_p, worlds_map[b][0])) < 0.25:
                    self.parent[b] = cand
                    continue
            if b == "root":
                self.parent[b] = None
                continue
            best_p, best_err = None, 0.25
            for p_cand in self.bone_names:
                if p_cand == b:
                    continue
                pred_p, _, _ = tf_mul(worlds_map[p_cand], locals_map[b])
                err = v_len(v_sub(pred_p, worlds_map[b][0]))
                if err < best_err:
                    best_err = err
                    best_p = p_cand
            self.parent[b] = best_p

        self.topo = []
        visited = set()
        def visit(bn):
            if bn in visited or bn not in locals_map:
                return
            p = self.parent.get(bn)
            if p:
                visit(p)
            visited.add(bn)
            self.topo.append(bn)
        for b in self.bone_names:
            visit(b)

    def sample_clip_frame(self, clip, time_sec):
        pose = ue.AnimPoseExtensions.get_anim_pose_at_time(clip, time_sec, self.opts)
        loc, wld = {}, {}
        for b in self.bone_names:
            loc[b] = tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose, b, ue.AnimPoseSpaces.LOCAL))
            wld[b] = tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose, b, ue.AnimPoseSpaces.WORLD))
        return loc, wld

    def compute_fk(self, local_map):
        world = {}
        for b in self.topo:
            p = self.parent.get(b)
            world[b] = local_map[b] if (p is None or p not in world) else tf_mul(world[p], local_map[b])
        return world

    def _calibrate_chain_frame(self, world_pose, b_u, b_l, b_e):
        p_u, r_u, _ = world_pose[b_u]
        p_l, r_l, _ = world_pose[b_l]
        p_e, _, _ = world_pose[b_e]
        v_u = v_sub(p_l, p_u)
        v_l = v_sub(p_e, p_l)
        l1, l2 = v_len(v_u), v_len(v_l)
        u_dir_w, l_dir_w = v_norm(v_u), v_norm(v_l)
        hinge_w = v_norm(v_cross(u_dir_w, l_dir_w))
        u_in_w = v_norm(v_cross(hinge_w, u_dir_w))
        l_in_w = v_norm(v_cross(hinge_w, l_dir_w))

        u_ldir = v_norm(q_rot(q_inv(r_u), u_dir_w))
        u_lin = v_norm(q_rot(q_inv(r_u), u_in_w))
        u_lh = v_norm(q_rot(q_inv(r_u), hinge_w))
        l_ldir = v_norm(q_rot(q_inv(r_l), l_dir_w))
        l_lin = v_norm(q_rot(q_inv(r_l), l_in_w))
        l_lh = v_norm(q_rot(q_inv(r_l), hinge_w))
        return dict(
            l1=l1, l2=l2, u_ldir=u_ldir, l_ldir=l_ldir,
            q_local_u=q_from_basis(u_ldir, u_lin, u_lh),
            q_local_l=q_from_basis(l_ldir, l_lin, l_lh),
        )

    def _calibrate_limbs(self):
        self.arm_info = {}
        self.leg_info = {}
        for side in ("l", "r"):
            ua, la, hd = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
            chain = self._calibrate_chain_frame(self.bench_world, ua, la, hd)
            hd_inv = tf_inv(self.idle_world[hd])
            p_idx = tf_point(hd_inv, self.idle_world[f"index_01_{side}"][0])
            p_mid = tf_point(hd_inv, self.idle_world[f"middle_01_{side}"][0])
            p_pnk = tf_point(hd_inv, self.idle_world[f"pinky_01_{side}"][0])
            p_m3 = tf_point(hd_inv, self.idle_world[f"middle_03_{side}"][0])
            f_fwd = v_norm(p_mid)
            rad_raw = v_sub(p_idx, p_pnk)
            f_rad = v_norm(v_sub(rad_raw, v_scale(f_fwd, v_dot(rad_raw, f_fwd))))
            curl_vec = v_sub(p_m3, p_mid)
            palm_raw = v_sub(curl_vec, v_scale(f_fwd, v_dot(curl_vec, f_fwd)))
            palm_raw = v_sub(palm_raw, v_scale(f_rad, v_dot(palm_raw, f_rad)))
            f_palm = v_norm(palm_raw)
            palm_in_idle_w = q_rot(self.idle_world[hd][1], f_palm)
            inward_body_w = self.vec(-1.0 if side == "r" else 1.0, 0.0, 0.0)
            if v_dot(palm_in_idle_w, inward_body_w) < 0.0:
                f_palm = v_scale(f_palm, -1.0)
            self.arm_info[side] = dict(
                ua=ua, la=la, hd=hd,
                f_fwd_loc=f_fwd, f_rad_loc=f_rad, f_palm_loc=f_palm,
                bench_hd_local_r=self.bench_local[hd][1],
                idle_hd_local_r=self.idle_local[hd][1],
                **chain,
            )
            th, cf, ft = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            self.leg_info[side] = dict(th=th, cf=cf, ft=ft, **self._calibrate_chain_frame(self.seated_world, th, cf, ft))

    def apply_world_turn(self, local_map, bone, axis_world, deg):
        if bone not in local_map or abs(deg) < 1e-6:
            return
        w = self.compute_fk(local_map)
        p = self.parent.get(bone)
        pr = w[p][1] if (p and p in w) else (0.0, 0.0, 0.0, 1.0)
        br = w[bone][1]
        new_br = q_norm(q_mul(q_axis_angle(axis_world, deg), br))
        lp, _, ls = local_map[bone]
        local_map[bone] = (lp, q_norm(q_mul(q_inv(pr), new_br)), ls)

    def turn_pitch_fwd(self, local_map, bone, deg_fwd):
        self.apply_world_turn(local_map, bone, (1.0, 0.0, 0.0), -deg_fwd)

    def turn_lean_right(self, local_map, bone, deg_right):
        self.apply_world_turn(local_map, bone, (0.0, 1.0, 0.0), deg_right * self.right_sign)

    def turn_yaw_right(self, local_map, bone, deg_right):
        self.apply_world_turn(local_map, bone, (0.0, 0.0, 1.0), -deg_right * self.right_sign)

    def solve_hand_rot(self, side, hand_fwd_w, palm_down_w):
        info = self.arm_info[side]
        df = v_norm(hand_fwd_w)
        dp = v_norm(v_sub(palm_down_w, v_scale(df, v_dot(palm_down_w, df))))
        loc_3 = v_norm(v_cross(info["f_fwd_loc"], info["f_rad_loc"]))
        sgn = 1.0 if v_dot(loc_3, info["f_palm_loc"]) >= 0.0 else -1.0
        des_3 = v_scale(dp, sgn)
        dr = v_norm(v_cross(des_3, df))
        des_3 = v_norm(v_cross(df, dr))
        q_loc = q_from_basis(info["f_fwd_loc"], info["f_rad_loc"], loc_3)
        q_des = q_from_basis(df, dr, des_3)
        return q_norm(q_mul(q_des, q_inv(q_loc)))

    def solve_arm(self, local_map, side, target_pos_w, target_rot_w, pole_w, clav_lift_deg=0.0):
        clav = f"clavicle_{side}"
        side_sgn = 1.0 if side == "r" else -1.0
        if clav in local_map:
            local_map[clav] = self.idle_local[clav]
            self.turn_lean_right(local_map, clav, -side_sgn * clav_lift_deg)
            self.turn_yaw_right(local_map, clav, -side_sgn * 4.5)

        info = self.arm_info[side]
        ua, la, hd = info["ua"], info["la"], info["hd"]
        l1, l2 = info["l1"], info["l2"]

        world = self.compute_fk(local_map)
        p_ua = world[ua][0]
        r_parent_ua = world[self.parent[ua]][1]

        to_tgt = v_sub(target_pos_w, p_ua)
        dist = v_len(to_tgt)
        max_reach = (l1 + l2) * 0.972
        min_reach = abs(l1 - l2) + 8.0
        clamped_dist = max(min_reach, min(max_reach, dist))
        dir_tgt = v_norm(to_tgt)
        eff_tgt = v_add(p_ua, v_scale(dir_tgt, clamped_dist))

        cos_a = max(-1.0, min(1.0, (l1*l1 + clamped_dist*clamped_dist - l2*l2) / (2.0 * l1 * clamped_dist)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pole_v = v_sub(pole_w, p_ua)
        bend_dir = v_sub(pole_v, v_scale(dir_tgt, v_dot(pole_v, dir_tgt)))
        if v_len(bend_dir) < 1e-4:
            bend_dir = self.vec(side_sgn, -0.35, -0.65)
        bend_dir = v_norm(bend_dir)
        p_elbow = v_add(p_ua, v_add(v_scale(dir_tgt, l1 * cos_a), v_scale(bend_dir, l1 * sin_a)))

        d_u = v_norm(v_sub(p_elbow, p_ua))
        d_l = v_norm(v_sub(eff_tgt, p_elbow))
        h_raw = v_cross(d_u, d_l)
        h_w = v_norm(h_raw) if v_len(h_raw) > 1e-4 else v_norm(v_cross(d_u, v_scale(bend_dir, -1.0)))
        in_u = v_norm(v_cross(h_w, d_u))
        in_l = v_norm(v_cross(h_w, d_l))

        new_ua_w = q_norm(q_mul(q_from_basis(d_u, in_u, h_w), q_inv(info["q_local_u"])))
        new_la_w = q_norm(q_mul(q_from_basis(d_l, in_l, h_w), q_inv(info["q_local_l"])))

        lp_ua, _, ls_ua = local_map[ua]
        local_map[ua] = (lp_ua, q_norm(q_mul(q_inv(r_parent_ua), new_ua_w)), ls_ua)
        lp_la, _, ls_la = local_map[la]
        local_map[la] = (lp_la, q_norm(q_mul(q_inv(new_ua_w), new_la_w)), ls_la)

        raw_hd_local = q_norm(q_mul(q_inv(new_la_w), target_rot_w))
        q_delta = q_norm(q_mul(raw_hd_local, q_inv(info["bench_hd_local_r"])))
        q_sw, _, tw_deg = q_swing_twist(q_delta, info["l_ldir"])
        clamped_tw = max(-85.0, min(85.0, tw_deg))
        q_tw_c = q_axis_angle(info["l_ldir"], clamped_tw)
        q_sw_c, _ = q_clamp_angle(q_sw, 52.0)
        final_hd = q_norm(q_mul(q_mul(q_sw_c, q_tw_c), info["bench_hd_local_r"]))
        lp_hd, _, ls_hd = local_map[hd]
        local_map[hd] = (lp_hd, final_hd, ls_hd)

        q_from_idle = q_norm(q_mul(final_hd, q_inv(info["idle_hd_local_r"])))
        _, _, tot_tw = q_swing_twist(q_from_idle, info["l_ldir"])
        tot_tw = max(-90.0, min(90.0, tot_tw))
        for tw_bn, frac in ((f"lowerarm_twist_01_{side}", 0.36), (f"lowerarm_twist_02_{side}", 0.72)):
            if tw_bn in local_map and self.parent.get(tw_bn) == la and self.parent.get(hd) == la:
                bp, br, bs = self.idle_local[tw_bn]
                local_map[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(info["l_ldir"], tot_tw * frac), br)), bs)

        w2 = self.compute_fk(local_map)
        return v_len(v_sub(w2[hd][0], target_pos_w))

    def apply_grip_fingers(self, local_map, side, strength: float):
        if strength <= 1e-3:
            return
        w = self.compute_fk(local_map)
        info = self.arm_info[side]
        hd = f"hand_{side}"
        palm_w = q_rot(w[hd][1], info["f_palm_loc"])
        fwd_w = q_rot(w[hd][1], info["f_fwd_loc"])
        flex_axis = v_norm(v_cross(fwd_w, palm_w))
        for digit, angles in (
            ("index",  (32.0, 44.0, 26.0)),
            ("middle", (36.0, 48.0, 28.0)),
            ("ring",   (40.0, 50.0, 30.0)),
            ("pinky",  (42.0, 52.0, 32.0)),
        ):
            for ji, deg in enumerate(angles):
                bn = f"{digit}_0{ji+1}_{side}"
                if bn in local_map:
                    w = self.compute_fk(local_map)
                    pr = w[self.parent[bn]][1]
                    br = w[bn][1]
                    new_br = q_norm(q_mul(q_axis_angle(flex_axis, deg * strength), br))
                    lp, _, ls = local_map[bn]
                    local_map[bn] = (lp, q_norm(q_mul(q_inv(pr), new_br)), ls)

    def solve_leg(self, local_map, side, foot_target_w, knee_pole_w, foot_pitch_deg=0.0, toe_out_deg=10.0):
        info = self.leg_info[side]
        th, cf, ft = info["th"], info["cf"], info["ft"]
        l1, l2 = info["l1"], info["l2"]

        world = self.compute_fk(local_map)
        p_hip = world[th][0]
        r_pelvis = world[self.parent[th]][1]
        to_ft = v_sub(foot_target_w, p_hip)
        dist = max(abs(l1 - l2) + 8.0, min((l1 + l2) * 0.985, v_len(to_ft)))
        dir_ft = v_norm(to_ft)
        eff_ft = v_add(p_hip, v_scale(dir_ft, dist))

        cos_a = max(-1.0, min(1.0, (l1*l1 + dist*dist - l2*l2) / (2.0 * l1 * dist)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pv = v_sub(knee_pole_w, p_hip)
        bend = v_sub(pv, v_scale(dir_ft, v_dot(pv, dir_ft)))
        bend = v_norm(bend if v_len(bend) > 1e-4 else (0.0, 1.0, 0.0))
        p_knee = v_add(p_hip, v_add(v_scale(dir_ft, l1 * cos_a), v_scale(bend, l1 * sin_a)))

        d_u = v_norm(v_sub(p_knee, p_hip))
        d_l = v_norm(v_sub(eff_ft, p_knee))
        h_raw = v_cross(d_u, d_l)
        h_w = v_norm(h_raw) if v_len(h_raw) > 1e-4 else v_norm(v_cross(d_u, v_scale(bend, -1.0)))
        in_u = v_norm(v_cross(h_w, d_u))
        in_l = v_norm(v_cross(h_w, d_l))

        new_th_w = q_norm(q_mul(q_from_basis(d_u, in_u, h_w), q_inv(info["q_local_u"])))
        new_cf_w = q_norm(q_mul(q_from_basis(d_l, in_l, h_w), q_inv(info["q_local_l"])))

        lp_th, _, ls_th = local_map[th]
        local_map[th] = (lp_th, q_norm(q_mul(q_inv(r_pelvis), new_th_w)), ls_th)
        lp_cf, _, ls_cf = local_map[cf]
        local_map[cf] = (lp_cf, q_norm(q_mul(q_inv(new_th_w), new_cf_w)), ls_cf)

        side_sgn = 1.0 if side == "r" else -1.0
        foot_w = self.flat_world[ft][1]
        foot_w = q_norm(q_mul(q_axis_angle((1.0, 0.0, 0.0), foot_pitch_deg), foot_w))
        foot_w = q_norm(q_mul(q_axis_angle((0.0, 0.0, 1.0), -side_sgn * toe_out_deg * self.right_sign), foot_w))
        lp_ft, _, ls_ft = local_map[ft]
        local_map[ft] = (lp_ft, q_norm(q_mul(q_inv(new_cf_w), foot_w)), ls_ft)
        w2 = self.compute_fk(local_map)
        return v_len(v_sub(w2[ft][0], foot_target_w))

    def blend_poses(self, a_loc, b_loc, alpha: float):
        if alpha <= 1e-5:
            return dict(a_loc)
        if alpha >= 1.0 - 1e-5:
            return dict(b_loc)
        out = {}
        for bn in self.bone_names:
            ap, ar, as_ = a_loc[bn]
            bp, br, bs_ = b_loc[bn]
            out[bn] = (v_lerp(ap, bp, alpha), q_slerp(ar, br, alpha), v_lerp(as_, bs_, alpha))
        return out

    def bake_oneshot(self, name: str, fps: int, num_frames: int, frames_local: list[dict], description: str):
        """Bake non-looping one-shot AnimSequence with num_frames+1 keys (index 0..num_frames)."""
        lib.make_directory(self.dest_dir)
        dest_path = f"{self.dest_dir}/{name}"
        if lib.does_asset_exist(dest_path):
            lib.delete_asset(dest_path)

        factory = ue.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", self.skeleton)
        factory.set_editor_property("preview_skeletal_mesh", self.body)
        clip = asset_tools.create_asset(name, self.dest_dir, ue.AnimSequence, factory)
        if not clip:
            raise RuntimeError("Failed creating AnimSequence: " + name)

        assert len(frames_local) == num_frames + 1, f"Expected {num_frames+1} keys, got {len(frames_local)}"
        tracks = sorted(frames_local[0].keys())

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(description, False)
        try:
            ctl.set_frame_rate(ue.FrameRate(fps, 1), False)
            ctl.set_number_of_frames(ue.FrameNumber(num_frames), False)
            for bn in tracks:
                ps, rs, ss = [], [], []
                prev_q = None
                for fdict in frames_local:
                    p, r, s = fdict[bn]
                    if prev_q is not None and (prev_q[0]*r[0] + prev_q[1]*r[1] + prev_q[2]*r[2] + prev_q[3]*r[3]) < 0.0:
                        r = (-r[0], -r[1], -r[2], -r[3])
                    prev_q = r
                    ps.append(ue.Vector(p[0], p[1], p[2]))
                    rs.append(ue.Quat(r[0], r[1], r[2], r[3]))
                    ss.append(ue.Vector(s[0], s[1], s[2]))
                ctl.add_bone_curve(bn, False)
                if not ctl.set_bone_track_keys(bn, ps, rs, ss, False):
                    raise RuntimeError(f"{name}: failed setting keys for bone {bn}")
        finally:
            ctl.close_bracket(False)

        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        clip.set_editor_property("root_motion_root_lock", ue.RootMotionRootLock.REF_POSE)
        if hasattr(ue, "WeaponAnimationAuthoring"):
            if not ue.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError("Native animation finalization failed: " + clip.get_path_name())
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError("Save failed: " + clip.get_path_name())
        return clip


# ==============================================================================
# Biomechanical Wagon Climb / Descend Frame Evaluator
# ==============================================================================
def build_transfer_pose(rig: WagonTransferRig, u_ground_to_seat: float, side_sign: float, b_alighting: bool):
    """Build exact anatomical pose at u in [0, 1] (0 = grounded standing, 1 = seated on bench).

    side_sign = -1.0 -> Left/Port side (-Y);  side_sign = +1.0 -> Right/Starboard side (+Y).
    When standing on Left (-Y) facing +Y:
      - Lead (rear/seat-side) limb is RIGHT ('r') -> grips SeatArmRail & steps onto front wheel hub!
      - Trail (front/dash-side) limb is LEFT ('l') -> braces FrontDashGuard & swings cleanly onto footboard!
    When standing on Right (+Y) facing -Y:
      - Lead (rear/seat-side) limb is LEFT ('l') -> grips SeatArmRail & steps onto front wheel hub!
      - Trail (front/dash-side) limb is RIGHT ('r') -> braces FrontDashGuard & swings cleanly onto footboard!
    """
    u = clamp01(u_ground_to_seat)
    seat_y = side_sign * abs(rig.seat_y_default)
    actor_pose = eval_actor_root_wagon(u, side_sign, seat_y)
    ax, ay, az, yaw_deg = actor_pose

    # Exact endpoint anchors in wagon space for 0.0 mm blend seam with Idle (u=0) and Seated (u=1)
    idle_w = rig.idle_world
    seat_w = rig.seated_world
    a0 = eval_actor_root_wagon(0.0, side_sign, seat_y)
    a1 = eval_actor_root_wagon(1.0, side_sign, seat_y)

    def body_pt_to_wagon(b_pt, ap):
        bx, by, bz = b_pt
        right_cm = bx * rig.right_sign
        fwd_cm = by
        rad = math.radians(ap[3])
        c, s = math.cos(rad), math.sin(rad)
        wx = ap[0] + fwd_cm * c - right_cm * s
        wy = ap[1] + fwd_cm * s + right_cm * c
        wz = (ap[2] - rig.body_drop_z) + bz
        return (wx, wy, wz)

    lead_side = "r" if side_sign < 0.0 else "l"
    trail_side = "l" if side_sign < 0.0 else "r"

    # Compute exact start (ground idle) & end (seated footboard) foot positions in wagon space
    ft_start = {s: body_pt_to_wagon(idle_w[f"foot_{s}"][0], a0) for s in ("l", "r")}
    ft_end = {s: body_pt_to_wagon(seat_w[f"foot_{s}"][0], a1) for s in ("l", "r")}

    # Key intermediate physical wagon contact targets (all verified against build_lumber_wagon_r52.py!):
    #   - Ground step-in spot:  Y=side_sign*100, sole Z=0 (natural step close to wheel hub before lifting!)
    #   - Wheel hub / step rim: X=116, Y=side_sign*82, sole Z=48 -> ankle Z = 48 + ankle_to_sole
    #   - Near-edge footboard:  X=134..142, Y=side_sign*34..42, sole Z=94.5 -> ankle Z = 94.5 + ankle_to_sole
    g_step_trail = (ft_start[trail_side][0], side_sign * 100.0, ft_start[trail_side][2])
    hub_step = (116.0, side_sign * 82.0, 48.0 + rig.ankle_to_sole)
    fb_lead = (134.0, side_sign * 42.0, 94.5 + rig.ankle_to_sole)
    fb_trail = (142.0, side_sign * 34.0, 94.5 + rig.ankle_to_sole)

    # Foot trajectories (piecewise smoothstep + parabolic lift clearance so boots NEVER scrape wheel/footboard!)
    foot_wagon = {}
    foot_pitch = {"l": 0.0, "r": 0.0}

    # Lead foot: Ground (0..0.08) -> lift onto Wheel Hub (0.08..0.28) -> planted on Hub (0.28..0.56) ->
    #            step up onto Footboard near edge (0.56..0.76) -> settle into Seated footboard pos (0.76..0.94)
    if u < 0.28:
        t = smootherstep(0.08, 0.28, u)
        p = v_lerp(ft_start[lead_side], hub_step, t)
        lift = 10.0 * math.sin(math.pi * t)
        foot_wagon[lead_side] = (p[0], p[1], p[2] + lift)
        foot_pitch[lead_side] = 15.0 * math.sin(math.pi * t)
    elif u < 0.56:
        foot_wagon[lead_side] = hub_step
        foot_pitch[lead_side] = 4.0
    elif u < 0.76:
        t = smootherstep(0.56, 0.76, u)
        p = v_lerp(hub_step, fb_lead, t)
        lift = 12.0 * math.sin(math.pi * t)
        foot_wagon[lead_side] = (p[0], p[1], p[2] + lift)
        foot_pitch[lead_side] = 12.0 * math.sin(math.pi * t)
    else:
        t = smootherstep(0.76, 0.94, u)
        foot_wagon[lead_side] = v_lerp(fb_lead, ft_end[lead_side], t)
        foot_pitch[lead_side] = 0.0

    # Trailing foot: step in on Ground (0.02..0.20) -> planted beside wheel (0.20..0.30) ->
    #                swing UP clearly over wheel tire onto near Footboard (0.30..0.56) ->
    #                planted on Footboard (0.56..0.74) -> settle into Seated footboard pos (0.74..0.94)
    if u < 0.20:
        t = smootherstep(0.02, 0.20, u)
        p = v_lerp(ft_start[trail_side], g_step_trail, t)
        foot_wagon[trail_side] = (p[0], p[1], p[2] + 8.0 * math.sin(math.pi * t))
        foot_pitch[trail_side] = 8.0 * math.sin(math.pi * t)
    elif u < 0.30:
        foot_wagon[trail_side] = g_step_trail
        foot_pitch[trail_side] = -6.0 * smoothstep(0.22, 0.30, u)
    elif u < 0.56:
        t = smootherstep(0.30, 0.56, u)
        p = v_lerp(g_step_trail, fb_trail, t)
        lift = 16.0 * math.sin(math.pi * t)
        foot_wagon[trail_side] = (p[0], p[1], p[2] + lift)
        foot_pitch[trail_side] = 16.0 * math.sin(math.pi * t)
    elif u < 0.74:
        foot_wagon[trail_side] = fb_trail
        foot_pitch[trail_side] = 0.0
    else:
        t = smootherstep(0.74, 0.94, u)
        foot_wagon[trail_side] = v_lerp(fb_trail, ft_end[trail_side], t)
        foot_pitch[trail_side] = 0.0

    # Hand grip contacts in wagon space (grab once stepped in, release smoothly as pivoting onto seat!):
    #   - Lead hand grabs SeatArmRail top (X=112, Y=side_sign*58, Z=149.0) during climb [0.08..0.62]
    #   - Trail hand braces FrontDashGuard top rail (X=152, Y=side_sign*54, Z=139.0) during climb [0.10..0.58]
    rail_grip = (112.0, side_sign * 58.0, 149.0)
    dash_grip = (152.0, side_sign * 54.0, 139.0)
    hd_start = {s: body_pt_to_wagon(idle_w[f"hand_{s}"][0], a0) for s in ("l", "r")}
    hd_end = {s: body_pt_to_wagon(seat_w[f"hand_{s}"][0], a1) for s in ("l", "r")}

    def eval_hand_target(side_key, grip_pt, t_on0, t_on1, t_off0, t_off1):
        if u < t_on1:
            t = smootherstep(t_on0, t_on1, u)
            p = v_lerp(hd_start[side_key], grip_pt, t)
            return (p[0], p[1], p[2] + 5.0 * math.sin(math.pi * t)), t
        elif u < t_off0:
            return grip_pt, 1.0
        else:
            t = smootherstep(t_off0, t_off1, u)
            p = v_lerp(grip_pt, hd_end[side_key], t)
            return (p[0], p[1], p[2] + 4.0 * math.sin(math.pi * t)), 1.0 - t

    hand_wagon = {}
    hand_grip_w = {}
    hand_wagon[lead_side], hand_grip_w[lead_side] = eval_hand_target(lead_side, rail_grip, 0.08, 0.28, 0.62, 0.88)
    hand_wagon[trail_side], hand_grip_w[trail_side] = eval_hand_target(trail_side, dash_grip, 0.10, 0.30, 0.58, 0.86)

    # Start from Idle local pose & shape pelvis + spine + head for dynamic climbing/descending weight shift
    loc = dict(rig.idle_local)
    idle_pel_p = rig.idle_world["pelvis"][0]
    seat_pel_p = rig.seated_world["pelvis"][0]

    # Pelvis crouch/heave curve in body space:
    #   - Athletic knee bend begins right on approach step-in (u=0.02..0.52) so hips never hyper-extend legs
    #   - Transitions cleanly into crouched footboard/seated pelvis height (0.46 -> 0.86) so shoulders stay at armrest height!
    crouch = -10.5 * math.sin(math.pi * smoothstep(0.02, 0.52, u))
    if b_alighting:
        # Extra grounded knee-absorption cushion just as boots touch ground (u ~ 0.12)
        crouch -= 5.0 * math.sin(math.pi * smoothstep(0.02, 0.24, u))
    w_sit_pel = smootherstep(0.46, 0.86, u)
    pel_z = idle_pel_p[2] * (1.0 - w_sit_pel) + seat_pel_p[2] * w_sit_pel + crouch * (1.0 - w_sit_pel)
    pel_y = idle_pel_p[1] * (1.0 - w_sit_pel) + seat_pel_p[1] * w_sit_pel + 4.0 * math.sin(math.pi * smoothstep(0.10, 0.60, u))
    pel_x = idle_pel_p[0] * (1.0 - w_sit_pel) + seat_pel_p[0] * w_sit_pel
    _, pel_r, pel_s = loc["pelvis"]
    loc["pelvis"] = ((pel_x, pel_y, pel_z), pel_r, pel_s)

    # Forward torso lean during climb/descend effort (peaks ~22 deg mid-climb, settles smoothly to 0 at endpoints)
    effort_bell = math.sin(math.pi * smoothstep(0.04, 0.88, u))
    torso_fwd = 22.0 * effort_bell
    torso_yaw = -side_sign * 10.0 * math.sin(math.pi * smoothstep(0.30, 0.82, u))
    torso_lean = -side_sign * 5.0 * effort_bell
    for bn, wf, wy, wr in (
        ("spine_01", 0.24, 0.25, 0.25),
        ("spine_02", 0.24, 0.25, 0.25),
        ("spine_03", 0.22, 0.22, 0.22),
        ("spine_04", 0.16, 0.16, 0.16),
        ("spine_05", 0.14, 0.12, 0.12),
    ):
        if bn in loc:
            rig.turn_pitch_fwd(loc, bn, torso_fwd * wf)
            rig.turn_yaw_right(loc, bn, torso_yaw * wy)
            rig.turn_lean_right(loc, bn, torso_lean * wr)

    # Head looks naturally at step/footboard during climb, then up toward road ahead as sitting down
    head_pitch = (14.0 if b_alighting else 8.0) * effort_bell
    head_yaw = side_sign * 16.0 * math.sin(math.pi * smoothstep(0.20, 0.78, u))
    for bn, wp, wy in (("neck_01", 0.30, 0.30), ("neck_02", 0.28, 0.28), ("head", 0.42, 0.42)):
        if bn in loc:
            rig.turn_pitch_fwd(loc, bn, head_pitch * wp)
            rig.turn_yaw_right(loc, bn, head_yaw * wy)

    # Solve both legs in BodyMesh space from exact wagon-space foot contacts!
    max_foot_err = 0.0
    for s in ("l", "r"):
        ft_b = wagon_pt_to_body(foot_wagon[s], actor_pose, rig.body_drop_z, rig.right_sign)
        s_sgn = 1.0 if s == "r" else -1.0
        knee_pole_b = rig.pt(s_sgn * 18.0, 58.0, ft_b[2] + 36.0)
        err = rig.solve_leg(loc, s, ft_b, knee_pole_b, foot_pitch_deg=foot_pitch[s], toe_out_deg=10.0)
        max_foot_err = max(max_foot_err, err)

    # Solve both arms in BodyMesh space from exact wagon-space rail/dash grip contacts!
    max_hand_err = 0.0
    for s in ("l", "r"):
        hd_b = wagon_pt_to_body(hand_wagon[s], actor_pose, rig.body_drop_z, rig.right_sign)
        s_sgn = 1.0 if s == "r" else -1.0
        grip_w = hand_grip_w[s]
        # Palm faces downward/inward over the wooden rail!
        fwd_w = rig.vec(-s_sgn * 0.18, 0.94, -0.26)
        palm_w = rig.vec(-s_sgn * 0.22, -0.10, -0.96)
        hd_rot = rig.solve_hand_rot(s, fwd_w, palm_w)
        pole_b = rig.pt(s_sgn * 34.0, -14.0, hd_b[2] - 24.0)
        err = rig.solve_arm(loc, s, hd_b, hd_rot, pole_b, clav_lift_deg=8.0 * grip_w)
        rig.apply_grip_fingers(loc, s, grip_w * 0.85)
        max_hand_err = max(max_hand_err, err)

    # Exact seamless endpoint blends so frame 0 == Idle (or Seated) and final frame == Seated (or Idle) with 0.000 mm pop!
    if u < 0.10:
        a_idle = 1.0 - smootherstep(0.0, 0.10, u)
        loc = rig.blend_poses(loc, rig.idle_local, a_idle)
    elif u > 0.88:
        a_seat = smootherstep(0.88, 1.0, u)
        loc = rig.blend_poses(loc, rig.seated_local, a_seat)

    return loc, max_foot_err, max_hand_err


def author_clip(rig: WagonTransferRig, name: str, side_sign: float, b_alighting: bool, fps: int = 60):
    # Exact multiples of 12 frames @ 60 fps (108f = 1.80s, 96f = 1.60s) -> exact integers at 60/30/20/15/12/10 fps (0.0 subframe)!
    duration = 1.60 if b_alighting else 1.80
    num_frames = int(round(duration * fps))
    frames = []
    worst_foot_err = 0.0
    worst_hand_err = 0.0
    for fi in range(num_frames + 1):
        t = fi / float(num_frames)
        u = (1.0 - t) if b_alighting else t
        loc, ferr, herr = build_transfer_pose(rig, u, side_sign, b_alighting)
        frames.append(loc)
        worst_foot_err = max(worst_foot_err, ferr)
        worst_hand_err = max(worst_hand_err, herr)

    side_lbl = "Right (+Y)" if side_sign > 0.0 else "Left (-Y)"
    action_lbl = "AlightWagon" if b_alighting else "BoardWagon"
    clip = rig.bake_oneshot(
        name, fps, num_frames, frames,
        f"Dedicated 60fps analytical-IK {action_lbl} ({side_lbl}) calibrated to 3-wagon cockpit geometry",
    )
    rec = dict(
        name=name,
        package=clip.get_path_name(),
        fps=fps,
        frames=num_frames,
        duration_sec=round(duration, 3),
        side=side_lbl,
        action=action_lbl,
        max_foot_ik_err_cm=round(worst_foot_err, 2),
        max_hand_ik_err_cm=round(worst_hand_err, 2),
    )
    ue.log(f"[WAGON-ANIM-OK] {name} ({num_frames}f @ {fps}fps = {duration:.2f}s) foot_err={worst_foot_err:.2f}cm hand_err={worst_hand_err:.2f}cm")
    return rec


def main():
    results = []

    # 1. Male Drivers (SK_Smith_Body / SKM_Jason_body_Skeleton — shared by LumberMill, Quarry & IronMine)
    male_rig = WagonTransferRig(
        body_path=MALE_SK,
        idle_path=MALE_IDLE,
        seated_path=MALE_DRIVE,
        bench_path=MALE_BENCH,
        flat_path=MALE_IDLE,
        dest_dir=MALE_DEST,
        body_drop_z=85.2,
        seat_y_default=0.0,
    )
    results.append(author_clip(male_rig, "A_LJ_BoardWagon_L",  -1.0, False))
    results.append(author_clip(male_rig, "A_LJ_BoardWagon_R",  +1.0, False))
    results.append(author_clip(male_rig, "A_LJ_AlightWagon_L", -1.0, True))
    results.append(author_clip(male_rig, "A_LJ_AlightWagon_R", +1.0, True))

    # 2. Female Witch's Hut Researcher (SK_FemaleResearcher / SK_FemaleResearcher_Skeleton)
    female_rig = WagonTransferRig(
        body_path=FEMALE_SK,
        idle_path=FEMALE_IDLE,
        seated_path=FEMALE_SIT,
        bench_path=FEMALE_BENCH,
        flat_path=FEMALE_FLAT,
        dest_dir=FEMALE_DEST,
        body_drop_z=88.0,
        seat_y_default=+26.0,
    )
    results.append(author_clip(female_rig, "A_FemaleResearcher_WagonBoard_L",  -1.0, False))
    results.append(author_clip(female_rig, "A_FemaleResearcher_WagonBoard_R",  +1.0, False))
    results.append(author_clip(female_rig, "A_FemaleResearcher_WagonAlight_L", -1.0, True))
    results.append(author_clip(female_rig, "A_FemaleResearcher_WagonAlight_R", +1.0, True))

    receipt = {
        "batch": "WagonTransferAnims20261206",
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "clips": results,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WAGON_TRANSFER_ANIMS_ALL_OK count={len(results)} receipt={RECEIPT_PATH}")


if __name__ == "__main__":
    main()
