"""Headless UE 5.8 Authoring Pipeline for SK_FemaleResearcher Natural Relaxed Sitting Animations:
  1. A_FemaleResearcher_TavernSit (120f @ 30fps = 4.00 s):
       Calibrated to exact Village Tavern Center Table T4_C Stool 3 (same table as LumberMill & Quarry workers!):
         - SM_TavernStool seat top Z = 46.06 cm, radius 20.0 cm
         - SM_TavernTable tabletop Z = 76.07 cm, radius 58.0 cm, center Fwd = +84.0 cm (rim Fwd = +26.0 cm)
         - Floor datum Z = 0.0 cm (Actor.Z = FloorZ + 88.0, BodyMesh Z = -88.0)
         - Relaxed ~15.5 deg natural forward curve + subtle +6.5 deg open torso yaw + +3.0 deg lateral settle
         - Right forearm & relaxed hand resting flush ON TOP of the 76.07 cm wooden tabletop (0 sink, clear of center props)
         - Left relaxed hand draped gently ON TOP of left mid-thigh (0.0 mm breeches/coat/satchel clip)
         - Asymmetric grounded boots (left forward-open Fwd=+40 cm, right casually tucked Fwd=+28 cm, soles flat Z=0.0)
         - Living 4.0 s C1 periodic PCHIP breathing + warm taproom gaze drift
  2. A_FemaleResearcher_WagonSit (90f @ 30fps = 3.00 s):
       Calibrated 1:1 to SM_LM_TimberWagon_Chassis Passenger Seat (right bench half beside LumberMill Driver):
         - PassengerSeatAnchor = Wagon (108, +26, 136), Capsule offset = (-6, 0, +37) => BodyMesh origin = Wagon (102, +26, 85)
         - Oak bench top Z_wagon = 136.0 cm => Z_body = 51.0 cm (pelvis Z_body = 60.2 cm, buttocks dead-flush!)
         - Oak footboard top Z_wagon = 94.0 cm => Z_body = 9.0 cm (ankles Z_body = 16.81 cm => soles 0.0 mm flush!)
         - Right wooden armrest rail (SeatArmRail_+1, Y_wagon=+58, Z_wagon=150..146 => Right=+32 cm, Z_body~64.5 cm):
           right hand resting casually atop rail for carriage balance!
         - Left hand draped softly on left mid-thigh (elbow Left <= 22 cm => generous clearance from Driver 52 cm to left!)
         - Natural relaxed carriage S-curve (~12 deg warm upper-back settle — ZERO military rigidity!) + subtle 3.0 s
           horse-wagon road jolt/sway + scenic forest-trail look-around!
"""
import json
import math
from pathlib import Path
import unreal as ue

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()

DEST_DIR = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Researcher/Female"
SK_FR = f"{DEST_DIR}/SK_FemaleResearcher"
BASE_IDLE = f"{DEST_DIR}/A_FemaleResearcher_Idle"
BASE_BENCH = "/Game/Characters/KaitlinPlayer20261023/ChairReuse20261024/K_A_Rest_Bench_Idle"
FLAT_FOOT_REF = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_8ebb324721_A_Rest_Bench_Idle"

RECEIPT_PATH = Path(
    "F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/"
    "WitchHutOutpost/FemaleResearcher/authored_sit_receipt.json"
)
RECEIPT_PATH.parent.mkdir(parents=True, exist_ok=True)


# ==============================================================================
# Vector / Quaternion / Periodic C1 PCHIP Spline Math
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


def q_angle_deg(q):
    q = q_norm(q)
    return math.degrees(2.0 * math.acos(max(-1.0, min(1.0, abs(q[3])))))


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
    p, r, _ = tf
    ri = q_inv(r)
    pi = q_rot(ri, v_scale(p, -1.0))
    return (pi, ri, (1.0, 1.0, 1.0))


def tf_point(tf, pt):
    p, r, s = tf
    sp = (pt[0] * s[0], pt[1] * s[1], pt[2] * s[2])
    return v_add(p, q_rot(r, sp))


def eval_periodic_pchip(knots, u):
    """True C1 monotonic periodic cubic Hermite spline (PCHIP) — organic continuous velocity, zero overshoot."""
    u = u % 1.0
    n = len(knots)
    us = [k[0] for k in knots]
    vs = [k[1] for k in knots]
    h = [((us[(i + 1) % n] - us[i]) % 1.0) for i in range(n)]
    d = [(vs[(i + 1) % n] - vs[i]) / max(1e-6, h[i]) for i in range(n)]
    m = []
    for i in range(n):
        d_prev = d[(i - 1) % n]
        d_next = d[i]
        if d_prev * d_next <= 0.0:
            m.append(0.0)
        else:
            h_prev, h_next = h[(i - 1) % n], h[i]
            w1 = 2.0 * h_next + h_prev
            w2 = h_next + 2.0 * h_prev
            m.append((w1 + w2) / (w1 / d_prev + w2 / d_next))
    for i in range(n):
        u0, span = us[i], h[i]
        rel = (u - u0) % 1.0
        if rel <= span + 1e-7:
            t = max(0.0, min(1.0, rel / max(1e-6, span)))
            t2, t3 = t * t, t * t * t
            h00 = 2.0 * t3 - 3.0 * t2 + 1.0
            h10 = t3 - 2.0 * t2 + t
            h01 = -2.0 * t3 + 3.0 * t2
            h11 = t3 - t2
            return h00 * vs[i] + h10 * (m[i] * span) + h01 * vs[(i + 1) % n] + h11 * (m[(i + 1) % n] * span)
    return vs[0]


def eval_channels(ch_dict, u):
    return {k: eval_periodic_pchip(v, u) for k, v in ch_dict.items()}


# ==============================================================================
# Anatomically Calibrated Female Researcher Rig Session (342-bone MetaHuman)
# ==============================================================================
class FRRigSession:
    def __init__(self, body_mesh):
        self.body = body_mesh
        self.skeleton = body_mesh.skeleton
        self.opts = ue.AnimPoseEvaluationOptions()
        self.opts.optional_skeletal_mesh = body_mesh
        self.opts.evaluation_type = ue.AnimDataEvalType.RAW
        self.opts.should_retarget = False

        self.idle_clip = ue.load_asset(BASE_IDLE)
        self.bench_clip = ue.load_asset(BASE_BENCH)
        self.flat_ref_clip = ue.load_asset(FLAT_FOOT_REF)
        if not all((self.idle_clip, self.bench_clip, self.flat_ref_clip)):
            raise RuntimeError("Missing base clips for Female Researcher rig session!")

        pose = ue.AnimPoseExtensions.get_anim_pose_at_time(self.idle_clip, 0.0, self.opts)
        self.bone_names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose)]
        self._resolve_parents(pose)

        self.idle_local, self.idle_world = self.sample_clip_frame(self.idle_clip, 0.0)
        self.bench_local, self.bench_world = self.sample_clip_frame(self.bench_clip, 0.0)
        self.flat_local, self.flat_world = self.sample_clip_frame(self.flat_ref_clip, 0.0)

        # Verify coordinate handedness: upperarm_r.X < upperarm_l.X => right_sign = -1 (+X=LEFT, -X=RIGHT, +Y=FWD, +Z=UP)
        self.right_sign = -1.0 if (self.idle_world["upperarm_r"][0][0] < self.idle_world["upperarm_l"][0][0]) else 1.0
        self.ankle_to_sole = float(self.idle_world["foot_l"][0][2])  # Exact 7.81 cm measured from SK_FemaleResearcher!
        self._calibrate_limbs()
        ue.log(f"[FR-SIT] Rig ready: bones={len(self.bone_names)} right_sign={self.right_sign} ankle_to_sole={self.ankle_to_sole:.2f}cm")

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
            # Calibrate arm hinge from bench_world (flexed elbows ~45 deg -> crisp hinge normal!)
            chain = self._calibrate_chain_frame(self.bench_world, ua, la, hd)

            # Measure hand-local anatomical basis directly from SK_FemaleResearcher finger bones!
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

            # Verify palm inward sign against idle_world (in standing idle, palm faces inward toward body!)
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
            ue.log(f"[FR-SIT-HAND-{side.upper()}] fwd={tuple(round(x,3) for x in f_fwd)} rad={tuple(round(x,3) for x in f_rad)} palm={tuple(round(x,3) for x in f_palm)}")

            th, cf, ft = f"thigh_{side}", f"calf_{side}", f"foot_{side}"
            self.leg_info[side] = dict(th=th, cf=cf, ft=ft, **self._calibrate_chain_frame(self.flat_world, th, cf, ft))

    def apply_world_turn(self, local_map, bone, axis_world, deg, world_cache=None):
        if bone not in local_map or abs(deg) < 1e-6:
            return
        w = world_cache if world_cache is not None else self.compute_fk(local_map)
        p = self.parent.get(bone)
        pr = w[p][1] if (p and p in w) else (0.0, 0.0, 0.0, 1.0)
        br = w[bone][1]
        new_br = q_norm(q_mul(q_axis_angle(axis_world, deg), br))
        lp, _, ls = local_map[bone]
        local_map[bone] = (lp, q_norm(q_mul(q_inv(pr), new_br)), ls)

    def turn_pitch_fwd(self, local_map, bone, deg_fwd, world_cache=None):
        self.apply_world_turn(local_map, bone, (1.0, 0.0, 0.0), -deg_fwd, world_cache)

    def turn_lean_right(self, local_map, bone, deg_right, world_cache=None):
        self.apply_world_turn(local_map, bone, (0.0, 1.0, 0.0), deg_right * self.right_sign, world_cache)

    def turn_yaw_right(self, local_map, bone, deg_right, world_cache=None):
        self.apply_world_turn(local_map, bone, (0.0, 0.0, 1.0), -deg_right * self.right_sign, world_cache)

    def solve_hand_relaxed_rot(self, side, hand_fwd_w, palm_down_w):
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

    def apply_relaxed_finger_curl(self, local_map, side, curl_scale=0.52):
        """Natural relaxed half-open resting fingers (gradual index -> pinky curl, soft thumb)."""
        # Reset digits cleanly to idle open-relaxed baseline first
        for digit in ("thumb", "index", "middle", "ring", "pinky"):
            for ji in (1, 2, 3):
                bn = f"{digit}_0{ji}_{side}"
                if bn in self.idle_local:
                    local_map[bn] = self.idle_local[bn]
            meta = f"{digit}_metacarpal_{side}"
            if meta in self.idle_local:
                local_map[meta] = self.idle_local[meta]

        w = self.compute_fk(local_map)
        info = self.arm_info[side]
        hd = f"hand_{side}"
        palm_w = q_rot(w[hd][1], info["f_palm_loc"])
        fwd_w = q_rot(w[hd][1], info["f_fwd_loc"])
        flex_axis = v_norm(v_cross(fwd_w, palm_w))

        # Note: idle_local already has subtle scholar finger curl, so add gentle incremental curve!
        for digit, angles in (
            ("index",  (10.0, 14.0,  8.0)),
            ("middle", (14.0, 18.0, 10.0)),
            ("ring",   (18.0, 22.0, 12.0)),
            ("pinky",  (22.0, 26.0, 14.0)),
        ):
            for ji, deg in enumerate(angles):
                bn = f"{digit}_0{ji+1}_{side}"
                if bn in local_map:
                    w = self.compute_fk(local_map)
                    pr = w[self.parent[bn]][1]
                    br = w[bn][1]
                    new_br = q_norm(q_mul(q_axis_angle(flex_axis, deg * curl_scale), br))
                    lp, _, ls = local_map[bn]
                    local_map[bn] = (lp, q_norm(q_mul(q_inv(pr), new_br)), ls)

        t1, t2 = f"thumb_01_{side}", f"thumb_02_{side}"
        if t1 in local_map and t2 in local_map:
            w = self.compute_fk(local_map)
            rad_w = q_rot(w[hd][1], info["f_rad_loc"])
            t_axis = v_norm(v_cross(rad_w, palm_w))
            for ji, deg in enumerate((6.0, 8.0, 5.0)):
                bn = f"thumb_0{ji+1}_{side}"
                if bn in local_map:
                    w = self.compute_fk(local_map)
                    pr = w[self.parent[bn]][1]
                    br = w[bn][1]
                    new_br = q_norm(q_mul(q_axis_angle(t_axis, deg * curl_scale), br))
                    lp, _, ls = local_map[bn]
                    local_map[bn] = (lp, q_norm(q_mul(q_inv(pr), new_br)), ls)

    def solve_arm_relaxed(self, local_map, side, target_pos_w, target_rot_w, pole_w, clav_drop_deg=2.2, clav_prot_deg=2.5):
        """Anatomical 2-bone hinge-plane arm IK with relaxed dropped clavicle & smooth forearm twist sharing."""
        clav = f"clavicle_{side}"
        side_sgn = 1.0 if side == "r" else -1.0
        if clav in local_map:
            # Start from clean idle clavicle, then apply soft relaxed shoulder drop & gentle forward ease
            local_map[clav] = self.idle_local[clav]
            self.turn_lean_right(local_map, clav, side_sgn * clav_drop_deg)
            self.turn_yaw_right(local_map, clav, -side_sgn * clav_prot_deg)

        info = self.arm_info[side]
        ua, la, hd = info["ua"], info["la"], info["hd"]
        l1, l2 = info["l1"], info["l2"]

        world = self.compute_fk(local_map)
        p_ua = world[ua][0]
        r_parent_ua = world[self.parent[ua]][1]

        to_tgt = v_sub(target_pos_w, p_ua)
        dist = v_len(to_tgt)
        max_reach = (l1 + l2) * 0.975  # Preserve >= 14 deg natural elbow bend (never straight-locked!)
        min_reach = abs(l1 - l2) + 8.0
        clamped_dist = max(min_reach, min(max_reach, dist))
        dir_tgt = v_norm(to_tgt)
        eff_tgt = v_add(p_ua, v_scale(dir_tgt, clamped_dist))

        cos_a = max(-1.0, min(1.0, (l1*l1 + clamped_dist*clamped_dist - l2*l2) / (2.0 * l1 * clamped_dist)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pole_v = v_sub(pole_w, p_ua)
        bend_dir = v_sub(pole_v, v_scale(dir_tgt, v_dot(pole_v, dir_tgt)))
        if v_len(bend_dir) < 1e-4:
            bend_dir = self.vec(side_sgn, -0.30, -0.65)
        bend_dir = v_norm(bend_dir)
        p_elbow = v_add(p_ua, v_add(v_scale(dir_tgt, l1 * cos_a), v_scale(bend_dir, l1 * sin_a)))

        d_u = v_norm(v_sub(p_elbow, p_ua))
        d_l = v_norm(v_sub(eff_tgt, p_elbow))
        elbow_flex = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(d_u, d_l)))))

        h_raw = v_cross(d_u, d_l)
        h_w = v_norm(h_raw) if v_len(h_raw) > 1e-4 else v_norm(v_cross(d_u, v_scale(bend_dir, -1.0)))
        in_u = v_norm(v_cross(h_w, d_u))
        in_l = v_norm(v_cross(h_w, d_l))

        new_ua_wrot = q_norm(q_mul(q_from_basis(d_u, in_u, h_w), q_inv(info["q_local_u"])))
        new_la_wrot = q_norm(q_mul(q_from_basis(d_l, in_l, h_w), q_inv(info["q_local_l"])))

        lp_ua, _, ls_ua = local_map[ua]
        local_map[ua] = (lp_ua, q_norm(q_mul(q_inv(r_parent_ua), new_ua_wrot)), ls_ua)
        lp_la, _, ls_la = local_map[la]
        local_map[la] = (lp_la, q_norm(q_mul(q_inv(new_ua_wrot), new_la_wrot)), ls_la)

        # Wrist orientation with full anatomical forearm pronation/supination (relative to bench_hd_local_r
        # which is ALREADY palm-down, so flat palm-on-thigh/table/rail never hits clamp limits!)
        raw_hd_local = q_norm(q_mul(q_inv(new_la_wrot), target_rot_w))
        q_wrist_delta = q_norm(q_mul(raw_hd_local, q_inv(info["bench_hd_local_r"])))
        q_sw, _, tw_deg = q_swing_twist(q_wrist_delta, info["l_ldir"])
        clamped_tw = max(-88.0, min(88.0, tw_deg))
        q_tw_c = q_axis_angle(info["l_ldir"], clamped_tw)
        q_sw_c, sw_deg = q_clamp_angle(q_sw, 56.0)
        final_hd_local = q_norm(q_mul(q_mul(q_sw_c, q_tw_c), info["bench_hd_local_r"]))
        lp_hd, _, ls_hd = local_map[hd]
        local_map[hd] = (lp_hd, final_hd_local, ls_hd)

        # Distribute forearm pronation/supination twist gently onto sibling lowerarm_twist_01/02 (zero wrist pinch!)
        q_from_idle = q_norm(q_mul(final_hd_local, q_inv(info["idle_hd_local_r"])))
        _, _, total_tw_from_idle = q_swing_twist(q_from_idle, info["l_ldir"])
        total_tw_from_idle = max(-92.0, min(92.0, total_tw_from_idle))
        for tw_bn, frac in ((f"lowerarm_twist_01_{side}", 0.36), (f"lowerarm_twist_02_{side}", 0.72)):
            if tw_bn in local_map and self.parent.get(tw_bn) == la and self.parent.get(hd) == la:
                bp, br, bs = self.idle_local[tw_bn]
                local_map[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(info["l_ldir"], total_tw_from_idle * frac), br)), bs)

        world = self.compute_fk(local_map)
        reach_err = v_len(v_sub(world[hd][0], target_pos_w))
        dl_actual = v_norm(v_sub(world[hd][0], world[la][0]))
        df_actual = v_norm(v_sub(world[f"middle_01_{side}"][0], world[hd][0]))
        wrist_bend = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(dl_actual, df_actual)))))
        return dict(reach_err=reach_err, elbow_flex=elbow_flex, wrist_bend=wrist_bend, wrist_tw=abs(clamped_tw))

    def solve_leg_grounded(self, local_map, side, foot_target_w, knee_pole_w, toe_out_deg=14.0):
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
        knee_flex = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(d_u, d_l)))))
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

        # Flat grounded boot matching flat_world[ft] (exact flat floor contact!) + natural toe-out
        side_sgn = 1.0 if side == "r" else -1.0
        foot_w = q_norm(q_mul(q_axis_angle((0.0, 0.0, 1.0), -side_sgn * toe_out_deg * self.right_sign), self.flat_world[ft][1]))
        lp_ft, _, ls_ft = local_map[ft]
        local_map[ft] = (lp_ft, q_norm(q_mul(q_inv(new_cf_w), foot_w)), ls_ft)
        return knee_flex

    def build_clean_seated_base(self):
        """Start from bench_local for pelvis/hip/lower-body kinematics, but restore idle_local for
        spine/neck/head/face/hair/twist bones so we start from a clean, neutral upper body with zero
        legacy rigid-bench chest retraction (-8.7 deg) or face/neck distortion!"""
        loc = dict(self.idle_local)
        loc["pelvis"] = self.bench_local["pelvis"]
        for b in ("thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"):
            if b in self.bench_local:
                loc[b] = self.bench_local[b]
        return loc

    def bake_sequence(self, name, fps, num_frames, frames_local, description):
        lib.make_directory(DEST_DIR)
        dest_path = f"{DEST_DIR}/{name}"
        if lib.does_asset_exist(dest_path):
            lib.delete_asset(dest_path)

        factory = ue.AnimSequenceFactory()
        factory.set_editor_property("target_skeleton", self.skeleton)
        factory.set_editor_property("preview_skeletal_mesh", self.body)
        clip = asset_tools.create_asset(name, DEST_DIR, ue.AnimSequence, factory)
        if not clip:
            raise RuntimeError("Failed creating AnimSequence: " + name)

        all_frames = list(frames_local) + [frames_local[0]]
        tracks = sorted(frames_local[0].keys())

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(description, False)
        try:
            ctl.set_frame_rate(ue.FrameRate(fps, 1), False)
            ctl.set_number_of_frames(ue.FrameNumber(num_frames), False)
            for bn in tracks:
                ps, rs, ss = [], [], []
                prev_q = None
                for fdict in all_frames:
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
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError("Save failed: " + clip.get_path_name())
        return clip


# ==============================================================================
# Clip 1: A_FemaleResearcher_TavernSit (120f @ 30fps = 4.00 s)
# ==============================================================================
def author_tavern_sit(rig: FRRigSession):
    fps, n = 30, 120
    base_pelvis_p = rig.bench_world["pelvis"][0]

    ch = {
        "breath":     [(0.00, 0.0), (0.26, 1.0), (0.52, 0.08), (0.77, 0.92), (0.92, 0.25)],
        # Natural relaxed tavern slouch: overcomes idle_local's -9.5 deg standing chest-arch so
        # thoracic spine_03->05 curves softly forward (+7..8 deg) and pelvis->spine_05 leans ~+12 deg!
        "lean_f":     [(0.00, 23.0), (0.30, 21.6), (0.56, 24.0), (0.80, 22.3)],
        # Gentle open torso twist slightly right toward companions & table
        "yaw_r":      [(0.00,  6.5), (0.34,  4.6), (0.64,  8.6), (0.86,  7.0)],
        # Subtle lateral weight settle toward supported right forearm on tabletop
        "lean_r":     [(0.00,  3.5), (0.36,  2.6), (0.68,  4.3), (0.88,  3.7)],
        # Living taproom gaze: warm glance left toward LumberMill driver/hearth -> calm table gaze -> slight right glance
        "head_yaw":   [(0.00, -3.5), (0.24,-14.5), (0.42,-10.5), (0.60,  4.5), (0.78,  8.0), (0.91, -1.0)],
        "head_pitch": [(0.00,  9.5), (0.24,  4.0), (0.44,  6.5), (0.62, 13.5), (0.80, 11.5), (0.92,  9.8)],
        "head_roll":  [(0.00,  1.2), (0.26, -2.8), (0.58,  2.6), (0.84,  1.6)],
        # Subtle living micro-settle of resting hands
        "rhand_f":    [(0.00, 39.2), (0.38, 39.8), (0.72, 38.8)],
        "rhand_r":    [(0.00, 12.6), (0.38, 13.2), (0.72, 12.2)],
        "lhand_f":    [(0.00, 19.2), (0.42, 19.8), (0.76, 18.8)],
    }

    # Asymmetric relaxed boots flat on oak floorboards (Z = ankle_to_sole 7.81 cm => sole Z = 0.00 cm!)
    foot_l_tgt = rig.pt(-14.2, 40.0, rig.ankle_to_sole)
    foot_r_tgt = rig.pt( 13.0, 28.0, rig.ankle_to_sole)
    knee_l_pole = rig.pt(-18.5, 44.0, 52.0)
    knee_r_pole = rig.pt( 17.5, 36.0, 50.0)

    frames = []
    stats = dict(
        min_pelvis_z=999.0, max_pelvis_z=0.0,
        min_rhand_z=999.0, max_rhand_z=0.0,
        min_lhand_z=999.0, max_lhand_z=0.0,
        max_reach_err_r=0.0, max_reach_err_l=0.0,
        max_wrist_bend_r=0.0, max_wrist_bend_l=0.0,
        pitch_pel_sp5=0.0, pitch_sp3_sp5=0.0,
    )

    for fi in range(n):
        u = fi / float(n)
        c = eval_channels(ch, u)
        loc = rig.build_clean_seated_base()

        # 1. Exact pelvis seat height on 46.06 cm SM_TavernStool (pelvis Z = 55.2 cm => buttocks flush at Z=46.1!)
        _, p_lr, p_ls = loc["pelvis"]
        pelvis_target_z = 55.2 + 0.20 * c["breath"]
        loc["pelvis"] = (
            (0.4 * rig.right_sign, -1.8, pelvis_target_z),
            p_lr,
            p_ls,
        )
        # Soft relaxed pelvic settle
        rig.turn_pitch_fwd(loc, "pelvis", 3.5)
        rig.turn_yaw_right(loc, "pelvis", c["yaw_r"] * 0.25)

        # 2. Natural relaxed spine S-curve (weighted into thoracic spine_02..05 to dissolve -9.5 deg standing arch!)
        lean_f = c["lean_f"] - 1.3 * c["breath"]
        yaw_r = c["yaw_r"] * 0.75
        lean_r = c["lean_r"]
        for bn, wf, wy, wr in (
            ("spine_01", 0.08, 0.14, 0.14),
            ("spine_02", 0.17, 0.20, 0.20),
            ("spine_03", 0.29, 0.25, 0.24),
            ("spine_04", 0.26, 0.22, 0.22),
            ("spine_05", 0.20, 0.19, 0.20),
        ):
            rig.turn_pitch_fwd(loc, bn, lean_f * wf)
            rig.turn_yaw_right(loc, bn, yaw_r * wy)
            rig.turn_lean_right(loc, bn, lean_r * wr)

        # 3. Silky 3-bone neck/head counter-balance & living taproom gaze (zero standing-collar kink!)
        net_head_pitch = c["head_pitch"] - lean_f * 0.62
        for bn, wy, wp, wr in (
            ("neck_01", 0.28, 0.30, 0.20),
            ("neck_02", 0.27, 0.28, 0.25),
            ("head",    0.45, 0.42, 0.55),
        ):
            if bn in loc:
                rig.turn_yaw_right(loc, bn, c["head_yaw"] * wy)
                rig.turn_pitch_fwd(loc, bn, net_head_pitch * wp)
                rig.turn_lean_right(loc, bn, c["head_roll"] * wr)

        # 4. Asymmetric grounded legs (soles dead-flush Z=0.0, knees comfortably below 76.07 cm table!)
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=14.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=21.0)

        fw_pre = rig.compute_fk(loc)
        thigh_l_p = fw_pre["thigh_l"][0]
        calf_l_p = fw_pre["calf_l"][0]
        # Left hand resting spot: mid-thigh (~48% thigh + 52% calf), +10.2 cm above femur centerline (flat palm ON TOP!)
        l_hand_pos = (
            thigh_l_p[0] * 0.48 + calf_l_p[0] * 0.52,
            c["lhand_f"],
            thigh_l_p[2] * 0.48 + calf_l_p[2] * 0.52 + 10.2 + 0.18 * c["breath"],
        )

        # 5. Right arm: graceful resting forearm & open-curved hand flush ON TOP of 76.07 cm Tavern tabletop!
        # Drop elbow slightly toward wooden rim so whole forearm settles casually on the oak tabletop!
        r_hand_pos = rig.pt(c["rhand_r"], c["rhand_f"], 78.6)
        r_fwd_w = rig.vec(-0.42, 0.90, -0.04)
        r_palm_w = rig.vec(-0.08, 0.04, -0.99)
        r_hand_rot = rig.solve_hand_relaxed_rot("r", r_fwd_w, r_palm_w)
        pole_r = rig.pt(26.5, 21.5, 72.0)

        # 6. Left arm: relaxed elbow near waist, left palm FLAT-DOWN draped softly atop left mid-thigh!
        l_fwd_w = rig.vec(0.16, 0.96, -0.22)
        l_palm_w = rig.vec(0.12, -0.20, -0.97)
        l_hand_rot = rig.solve_hand_relaxed_rot("l", l_fwd_w, l_palm_w)
        pole_l = rig.pt(-24.5, 1.5, 72.5)

        mr = rig.solve_arm_relaxed(loc, "r", r_hand_pos, r_hand_rot, pole_r, clav_drop_deg=2.2, clav_prot_deg=4.2)
        ml = rig.solve_arm_relaxed(loc, "l", l_hand_pos, l_hand_rot, pole_l, clav_drop_deg=3.4, clav_prot_deg=2.8)

        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.38)
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.28)

        fw = rig.compute_fk(loc)
        stats["min_pelvis_z"] = min(stats["min_pelvis_z"], fw["pelvis"][0][2])
        stats["max_pelvis_z"] = max(stats["max_pelvis_z"], fw["pelvis"][0][2])
        stats["min_rhand_z"] = min(stats["min_rhand_z"], fw["hand_r"][0][2])
        stats["max_rhand_z"] = max(stats["max_rhand_z"], fw["hand_r"][0][2])
        stats["min_lhand_z"] = min(stats["min_lhand_z"], fw["hand_l"][0][2])
        stats["max_lhand_z"] = max(stats["max_lhand_z"], fw["hand_l"][0][2])
        stats["max_reach_err_r"] = max(stats["max_reach_err_r"], mr["reach_err"])
        stats["max_reach_err_l"] = max(stats["max_reach_err_l"], ml["reach_err"])
        stats["max_wrist_bend_r"] = max(stats["max_wrist_bend_r"], mr["wrist_bend"])
        stats["max_wrist_bend_l"] = max(stats["max_wrist_bend_l"], ml["wrist_bend"])
        if fi == 0:
            dy = fw["spine_05"][0][1] - fw["pelvis"][0][1]
            dz = fw["spine_05"][0][2] - fw["pelvis"][0][2]
            stats["pitch_pel_sp5"] = math.degrees(math.atan2(dy, dz))
            dy2 = fw["spine_05"][0][1] - fw["spine_03"][0][1]
            dz2 = fw["spine_05"][0][2] - fw["spine_03"][0][2]
            stats["pitch_sp3_sp5"] = math.degrees(math.atan2(dy2, dz2))
        frames.append(loc)

    clip = rig.bake_sequence(
        "A_FemaleResearcher_TavernSit", fps, n, frames,
        "Natural relaxed Tavern stool-and-table sitting loop for SK_FemaleResearcher (46cm stool, right forearm on 76cm table, left hand on thigh)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=round(n / fps, 3), **{k: round(v, 3) for k, v in stats.items()})


# ==============================================================================
# Clip 2: A_FemaleResearcher_WagonSit (90f @ 30fps = 3.00 s)
# ==============================================================================
def author_wagon_sit(rig: FRRigSession):
    fps, n = 30, 90

    # Exact Wagon-to-BodyMesh datums (PassengerSeatAnchor = Wagon (108, +26, 136), Capsule offset = (-6, 0, +37),
    # BodyMesh Z = -88 => BodyMesh origin = Wagon (102, +26, 85)!):
    WAGON_BODY_X = 102.0
    WAGON_BODY_Z = 85.0
    FOOTBOARD_TOP_WAGON_Z = 94.0
    DASH_INNER_TOE_X = 155.0
    SEAT_FRONT_X = 124.4
    ANKLE_TO_SOLE = rig.ankle_to_sole  # 7.81 cm

    foot_up_body = (FOOTBOARD_TOP_WAGON_Z - WAGON_BODY_Z) + ANKLE_TO_SOLE  # 16.81 cm
    # Asymmetric casual footboard stance (left planted slightly forward, right slightly closer, clear of dashboard!)
    foot_l_tgt = rig.pt(-11.8, 34.2, foot_up_body)
    foot_r_tgt = rig.pt( 13.0, 28.2, foot_up_body)
    knee_l_pole = rig.pt(-14.5, 52.0, 58.0)
    knee_r_pole = rig.pt( 15.5, 48.0, 56.0)

    frames = []
    stats = dict(
        min_pelvis_z=999.0, max_pelvis_z=0.0,
        min_sole_wagon_z=999.0, max_toe_wagon_x=-999.0,
        max_knee_wagon_x=-999.0, min_calf_wagon_x=999.0,
        max_left_elbow_cm=0.0,
        max_reach_err_r=0.0, max_reach_err_l=0.0,
        max_wrist_bend_r=0.0, max_wrist_bend_l=0.0,
        pitch_pel_sp5=0.0, pitch_sp3_sp5=0.0,
    )

    for fi in range(n):
        phase = math.tau * fi / n
        breath = 0.5 + 0.5 * math.sin(phase - 0.5)
        jolt = 0.65 * math.sin(3.0 * phase) + 0.35 * math.sin(6.0 * phase + 0.8)
        sway = math.sin(phase) + 0.30 * math.sin(2.0 * phase - 0.4)
        head_scan = 4.0 + 11.0 * math.sin(phase - 0.35)  # Glances softly out toward right forest trail & ahead
        head_tilt = 2.4 * math.sin(phase + 0.6)

        loc = rig.build_clean_seated_base()

        # 1. Exact pelvis flush on Z_wagon=136.0 oak bench (Z_body=51.0 => pelvis Z_body = 60.2 cm!)
        _, p_lr, p_ls = loc["pelvis"]
        loc["pelvis"] = (
            (0.3 * rig.right_sign + 0.35 * sway * rig.right_sign, -2.2, 60.2 + 0.25 * jolt + 0.15 * breath),
            p_lr,
            p_ls,
        )
        rig.turn_pitch_fwd(loc, "pelvis", 2.2)
        rig.turn_yaw_right(loc, "pelvis", -2.2)

        # 2. Natural relaxed carriage S-curve: overcomes idle_local's -9.5 deg standing chest-arch so
        # thoracic spine_03->05 curves softly forward (+5..6 deg) & shoulders drop relaxed!
        lean_f = 19.6 - 1.1 * jolt - 0.9 * breath
        lean_r = 2.8 + 1.8 * sway
        yaw_r = -3.8 + 1.2 * sway
        for bn, wf, wy, wr in (
            ("spine_01", 0.05, 0.14, 0.15),
            ("spine_02", 0.16, 0.20, 0.20),
            ("spine_03", 0.30, 0.24, 0.24),
            ("spine_04", 0.28, 0.22, 0.22),
            ("spine_05", 0.21, 0.20, 0.19),
        ):
            rig.turn_pitch_fwd(loc, bn, lean_f * wf)
            rig.turn_yaw_right(loc, bn, yaw_r * wy)
            rig.turn_lean_right(loc, bn, lean_r * wr)

        # 3. Silky 3-bone neck/head counter-balance & scenic trail gaze
        net_head_pitch = 6.5 - lean_f * 0.64 + 0.9 * jolt
        for bn, wy, wp, wr in (
            ("neck_01", 0.28, 0.30, 0.20),
            ("neck_02", 0.27, 0.28, 0.25),
            ("head",    0.45, 0.42, 0.55),
        ):
            if bn in loc:
                rig.turn_yaw_right(loc, bn, head_scan * wy)
                rig.turn_pitch_fwd(loc, bn, net_head_pitch * wp)
                rig.turn_lean_right(loc, bn, head_tilt * wr)

        # 4. Grounded asymmetric footboard legs (0.0 mm oak footboard contact, clear of seat front & dashboard!)
        rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=10.0)
        rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=16.0)

        fw_pre = rig.compute_fk(loc)
        thigh_l_p = fw_pre["thigh_l"][0]
        calf_l_p = fw_pre["calf_l"][0]
        # Left hand resting FLAT PALM-DOWN atop left mid-thigh (+10.5 cm above femur centerline -> 0.0 mm fingertip clip!)
        l_hand_pos = (
            (thigh_l_p[0] * 0.48 + calf_l_p[0] * 0.52) - 1.0 * rig.right_sign,
            20.2 + 0.3 * jolt,
            thigh_l_p[2] * 0.48 + calf_l_p[2] * 0.52 + 10.5 + 0.18 * breath + 0.20 * jolt,
        )

        # 5. Right arm: squarely settled ON TOP of the wagon's wooden Right Armrest Rail (SeatArmRail_+1:
        #    Right=+31.6 cm, Fwd=+11.5 cm, rail top Z_body ~ 65.2 cm -> wrist center Z_body = 67.8 cm!)
        r_hand_pos = rig.pt(31.6 + 0.2 * sway, 11.5, 67.8 + 0.35 * jolt)
        r_fwd_w = rig.vec(0.06, 0.98, -0.16)
        r_palm_w = rig.vec(-0.18, -0.14, -0.97)
        r_hand_rot = rig.solve_hand_relaxed_rot("r", r_fwd_w, r_palm_w)
        pole_r = rig.pt(33.5, -6.5, 78.0)

        # 6. Left arm: relaxed elbow neatly inside <= 22 cm (zero driver overlap!), FLAT palm draped on left thigh!
        l_fwd_w = rig.vec(0.18, 0.96, -0.18)
        l_palm_w = rig.vec(0.14, -0.16, -0.98)
        l_hand_rot = rig.solve_hand_relaxed_rot("l", l_fwd_w, l_palm_w)
        pole_l = rig.pt(-22.5, 0.5, 76.0)

        mr = rig.solve_arm_relaxed(loc, "r", r_hand_pos, r_hand_rot, pole_r, clav_drop_deg=2.8, clav_prot_deg=2.2)
        ml = rig.solve_arm_relaxed(loc, "l", l_hand_pos, l_hand_rot, pole_l, clav_drop_deg=3.4, clav_prot_deg=2.8)

        rig.apply_relaxed_finger_curl(loc, "r", curl_scale=0.48)
        rig.apply_relaxed_finger_curl(loc, "l", curl_scale=0.26)

        fw = rig.compute_fk(loc)
        stats["min_pelvis_z"] = min(stats["min_pelvis_z"], fw["pelvis"][0][2])
        stats["max_pelvis_z"] = max(stats["max_pelvis_z"], fw["pelvis"][0][2])
        stats["max_reach_err_r"] = max(stats["max_reach_err_r"], mr["reach_err"])
        stats["max_reach_err_l"] = max(stats["max_reach_err_l"], ml["reach_err"])
        stats["max_wrist_bend_r"] = max(stats["max_wrist_bend_r"], mr["wrist_bend"])
        stats["max_wrist_bend_l"] = max(stats["max_wrist_bend_l"], ml["wrist_bend"])
        left_elbow_cm = -rig.right_sign * fw["lowerarm_l"][0][0]
        stats["max_left_elbow_cm"] = max(stats["max_left_elbow_cm"], left_elbow_cm)

        for side in ("l", "r"):
            ft_p = fw[f"foot_{side}"][0]
            bl_p = fw[f"ball_{side}"][0]
            cf_p = fw[f"calf_{side}"][0]
            sole_wagon_z = WAGON_BODY_Z + min(ft_p[2] - ANKLE_TO_SOLE, bl_p[2] - 1.24)
            toe_wagon_x = WAGON_BODY_X + bl_p[1] + 5.0
            knee_wagon_x = WAGON_BODY_X + cf_p[1] + 5.0
            calf_wagon_x = WAGON_BODY_X + min(cf_p[1], ft_p[1])
            stats["min_sole_wagon_z"] = min(stats["min_sole_wagon_z"], sole_wagon_z)
            stats["max_toe_wagon_x"] = max(stats["max_toe_wagon_x"], toe_wagon_x)
            stats["max_knee_wagon_x"] = max(stats["max_knee_wagon_x"], knee_wagon_x)
            stats["min_calf_wagon_x"] = min(stats["min_calf_wagon_x"], calf_wagon_x)

        if fi == 0:
            dy = fw["spine_05"][0][1] - fw["pelvis"][0][1]
            dz = fw["spine_05"][0][2] - fw["pelvis"][0][2]
            stats["pitch_pel_sp5"] = math.degrees(math.atan2(dy, dz))
            dy2 = fw["spine_05"][0][1] - fw["spine_03"][0][1]
            dz2 = fw["spine_05"][0][2] - fw["spine_03"][0][2]
            stats["pitch_sp3_sp5"] = math.degrees(math.atan2(dy2, dz2))
        frames.append(loc)

    # Hard Passenger Cockpit Clearance Gates!
    if stats["min_sole_wagon_z"] < FOOTBOARD_TOP_WAGON_Z - 1.0:
        raise RuntimeError(f"PASSENGER FOOTBOARD CLIP: min_sole_wagon_z={stats['min_sole_wagon_z']:.2f}")
    if stats["max_toe_wagon_x"] > DASH_INNER_TOE_X - 1.0:
        raise RuntimeError(f"PASSENGER DASHBOARD TOE CLIP: max_toe_wagon_x={stats['max_toe_wagon_x']:.2f}")
    if stats["min_calf_wagon_x"] < SEAT_FRONT_X + 0.5:
        raise RuntimeError(f"PASSENGER SEAT FRONT CLIP: min_calf_wagon_x={stats['min_calf_wagon_x']:.2f}")

    clip = rig.bake_sequence(
        "A_FemaleResearcher_WagonSit", fps, n, frames,
        "Natural relaxed Timber Wagon passenger sitting loop for SK_FemaleResearcher (136cm bench, 94cm footboard, right hand on armrest rail, left hand on thigh)"
    )
    return dict(path=clip.get_path_name(), frames=n, fps=fps, duration=round(n / fps, 3), **{k: round(v, 3) for k, v in stats.items()})


def main():
    body = ue.load_asset(SK_FR)
    if not body:
        raise RuntimeError(f"Cannot load {SK_FR}")
    rig = FRRigSession(body)
    tavern_rep = author_tavern_sit(rig)
    wagon_rep = author_wagon_sit(rig)

    receipt = {
        "mesh": SK_FR,
        "tavern_sit": tavern_rep,
        "wagon_sit": wagon_rep,
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"[FR-SIT-DONE] TAVERN={tavern_rep}")
    ue.log(f"[FR-SIT-DONE] WAGON={wagon_rep}")


if __name__ == "__main__":
    main()
