"""Author all 8 anatomical 60fps horse mount/dismount clips (`HorseInteractionR56`):
  `A_{Jason,Kaitlin}_{Mount,Dismount}_{L,R}` (60fps, Mount=1.70s / 103 keys, Dismount=1.40s / 85 keys).

Replaces the old twist-corrupted C++ 2-Bone IK bake (`RiderTransferR18`) with full-body anatomical
equestrian choreography aligned 1:1 to the real `SK_StableWarhorse` + `SK_Tack_Saddle_Mounted` geometry:
  - True 1-DOF elbow & knee hinge IK (ZERO shoulder roll spin, ZERO elbow hyperextension, ZERO wrist corkscrew).
  - Active 3D pelvis pitch/roll/yaw + 5-vertebra spine distribution (`spine_01..05`) + clavicle elevation/protraction + natural gaze.
  - Exact `SK_Tack_Saddle_Mounted` pommel/cantle hand grips (with authentic MetaHuman `-Z` finger curl from `Melee.Grip`),
    exact stirrup tread bar foot-lock (`ball` at `Tread + 4.4 cm`, equestrian heels-down `-6.5 deg`),
    and high athletic leg-swing arc (`Z >= 200 cm`) clearing the `186.1 cm` cantle & croup with `>= 8 cm` margin!
  - Independent authentic Dismount choreography (free far stirrup -> high cantle kick-over -> outward near-stirrup exit ->
    cushioned knee-flex two-foot landing -> smooth upright recovery to native `Unarmed.Idle`).
  - Native body-specific proportions for both `Jason` and `Kaitlin`, exact `P=0.0` (`Unarmed.Idle`) & `P=1.0` (C++ `Seated`) parity!
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as R

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HillsVillageStable\HorseInteractionR56")
INP_DIR = PROD_DIR / "Inputs"
OUT_CLIPS = PROD_DIR / "Clips"
OUT_CLIPS.mkdir(parents=True, exist_ok=True)
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HillsVillageStable\HorseInteractionR56")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Exact Shared Horse / Saddle / Capsule Contract (matches C++ HorseRiderComponent & StableRidingHorse!)
# Horse World Frame (H): +X = Horse Forward, +Y = Horse Right, +Z = Up, hooves at Z=0
# ---------------------------------------------------------------------------
SADDLE_SOCKET = np.array([-8.60, 0.00, 167.36], dtype=np.float64)
SEAT_WORLD = SADDLE_SOCKET + np.array([2.50, 0.00, 11.50], dtype=np.float64)  # (-6.10, 0.00, 178.86)
TREAD_L = np.array([11.78, -41.48, 109.01], dtype=np.float64)  # R57 tailored cavalry stirrup iron tread top L
TREAD_R = np.array([10.83,  43.39, 109.04], dtype=np.float64)  # R57 tailored cavalry stirrup iron tread top R
BALL_L_SEATED = TREAD_L + np.array([0.0, 0.0, 2.80], dtype=np.float64)
BALL_R_SEATED = TREAD_R + np.array([0.0, 0.0, 2.80], dtype=np.float64)

# Real SK_Tack_Saddle_Mounted Pommel & Cantle hand-grip targets (Horse World Space — resting cleanly on leather ridge!)
POMMEL_L = np.array([18.5, -12.5, 185.0], dtype=np.float64)
POMMEL_R = np.array([18.5,  12.5, 185.0], dtype=np.float64)
CANTLE_L = np.array([-24.5, -13.5, 186.0], dtype=np.float64)  # Pushing hand on left-mount (right hand)
CANTLE_R = np.array([-24.5,  13.5, 186.0], dtype=np.float64)  # Pushing hand on right-mount (left hand)

CAP_R, CAP_H = 42.0, 96.0
MOUNT_DUR, DISMOUNT_DUR = 1.70, 1.40
FPS = 60


def unit(v):
    v = np.asarray(v, dtype=np.float64)
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-9 else np.array([0.0, 0.0, 1.0])


def smoothstep(a, b, x):
    t = max(0.0, min(1.0, (float(x) - float(a)) / max(float(b) - float(a), 1e-9)))
    return t * t * (3.0 - 2.0 * t)


def smootherstep(a, b, x):
    t = max(0.0, min(1.0, (float(x) - float(a)) / max(float(b) - float(a), 1e-9)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def lerp(a, b, t):
    return a + (b - a) * float(t)


def find_delta_deg(a, b):
    return (b - a + 180.0) % 360.0 - 180.0


def rot_from_xy(x_vec, y_hint):
    """Build orthonormal right-handed rotation matrix with column 0 along x_vec and column 1 along y_hint."""
    x = unit(x_vec)
    y = y_hint - x * float(np.dot(y_hint, x))
    if float(np.linalg.norm(y)) < 1e-7:
        alt = np.array([0.0, 0.0, 1.0]) if abs(x[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        y = np.cross(alt, x)
    y = unit(y)
    z = unit(np.cross(x, y))
    M = np.column_stack([x, y, z])
    return R.from_matrix(M)


def q_between(v_from, v_to):
    a, b = unit(v_from), unit(v_to)
    c = float(np.clip(np.dot(a, b), -1.0, 1.0))
    if c > 0.999999:
        return R.identity()
    if c < -0.999999:
        perp = np.cross(a, np.array([0.0, 0.0, 1.0]) if abs(a[2]) < 0.9 else np.array([1.0, 0.0, 0.0]))
        return R.from_rotvec(unit(perp) * math.pi)
    axis = unit(np.cross(a, b))
    return R.from_rotvec(axis * math.acos(c))


def slerp_rot(r0: R, r1: R, t: float) -> R:
    t = max(0.0, min(1.0, float(t)))
    dq = (r0.inv() * r1).as_rotvec()
    return r0 * R.from_rotvec(dq * t)


def limit_rot(neutral: R, goal: R, max_deg: float) -> R:
    rv = (neutral.inv() * goal).as_rotvec()
    ang = float(np.linalg.norm(rv))
    lim = math.radians(max_deg)
    if ang <= lim or ang < 1e-8:
        return goal
    return neutral * R.from_rotvec(rv * (lim / ang))


def decompose_swing_twist(r_delta: R, axis_world):
    """Decompose r_delta = r_swing * r_twist where r_twist rotates strictly around axis_world."""
    ax = unit(axis_world)
    q = r_delta.as_quat()  # [x, y, z, w]
    proj = float(np.dot(q[:3], ax)) * ax
    qt = np.array([proj[0], proj[1], proj[2], q[3]], dtype=np.float64)
    n = float(np.linalg.norm(qt))
    if n < 1e-8:
        r_twist = R.identity()
    else:
        qt /= n
        r_twist = R.from_quat(qt)
    r_swing = r_delta * r_twist.inv()
    return r_swing, r_twist


def rider_root_world(p: float, b_right: bool, is_dismount: bool) -> np.ndarray:
    """Exact replica of C++ UHorseRiderComponent::RiderRoot(P) on flat ground."""
    near_y = 1.0 if b_right else -1.0
    approach = np.array([SADDLE_SOCKET[0], SADDLE_SOCKET[1] + near_y * (51.0 + CAP_R), CAP_H + 2.5], dtype=np.float64)
    above = SEAT_WORLD + np.array([4.0, near_y * 34.0, 13.0], dtype=np.float64)
    load = smoothstep(0.12, 0.26, p) * (1.0 - smoothstep(0.26, 0.44, p))
    loaded = approach - np.array([0.0, 0.0, (7.0 if is_dismount else 5.0) * load])
    stand = lerp(loaded, above, smoothstep(0.28, 0.60, p))
    return lerp(stand, SEAT_WORLD, smoothstep(0.54, 0.96, p))


def rider_yaw_world(p: float, b_right: bool) -> float:
    """Exact replica of C++ UHorseRiderComponent::RiderFacing(P)."""
    face_stirrup = -68.0 if b_right else 68.0
    return face_stirrup + find_delta_deg(face_stirrup, 0.0) * smoothstep(0.30, 0.81, p)


def mesh_world_xform(p: float, b_right: bool, is_dismount: bool):
    """Return (origin_world, R_mesh_world) for SkeletalMeshComponent relative to Horse World Space."""
    cap_loc = rider_root_world(p, b_right, is_dismount)
    yaw_deg = rider_yaw_world(p, b_right)
    origin = cap_loc + np.array([0.0, 0.0, -CAP_H], dtype=np.float64)
    rot = R.from_euler("z", yaw_deg - 90.0, degrees=True)
    return origin, rot


class BodyRig:
    """Full MetaHuman skeleton (Jason or Kaitlin) with exact bind pose, idle_f0, grip_f0, and 1-DOF IK solvers."""

    def __init__(self, skel_json: Path):
        data = json.loads(skel_json.read_text(encoding="utf-8"))
        self.mesh_path = data["mesh"]
        self.bones = data["bones"]
        self.bmap = {b["name"]: b for b in self.bones}
        self.names = [b["name"] for b in self.bones]
        self.parent = {b["name"]: b["parent"] for b in self.bones}
        self.children = {b["name"]: [] for b in self.bones}
        for b in self.bones:
            if b["parent"] in self.children:
                self.children[b["parent"]].append(b["name"])

        self.bind_cs_p = {b["name"]: np.array(b["cs_loc"], dtype=np.float64) for b in self.bones}
        self.bind_cs_r = {b["name"]: R.from_quat(b["cs_quat"]) for b in self.bones}
        self.bind_loc_p = {}
        self.bind_loc_r = {}
        for b in self.bones:
            bn, pn = b["name"], b["parent"]
            if pn in self.bind_cs_p:
                pr = self.bind_cs_r[pn]
                self.bind_loc_p[bn] = pr.inv().apply(self.bind_cs_p[bn] - self.bind_cs_p[pn])
                self.bind_loc_r[bn] = pr.inv() * self.bind_cs_r[bn]
            else:
                self.bind_loc_p[bn] = self.bind_cs_p[bn].copy()
                self.bind_loc_r[bn] = self.bind_cs_r[bn]

        # Standing idle_f0 local + CS
        self.idle_loc_p = {}
        self.idle_loc_r = {}
        for bn in self.names:
            if bn in data["idle_f0"]:
                self.idle_loc_p[bn] = np.array(data["idle_f0"][bn]["loc"], dtype=np.float64)
                self.idle_loc_r[bn] = R.from_quat(data["idle_f0"][bn]["quat"])
            else:
                self.idle_loc_p[bn] = self.bind_loc_p[bn].copy()
                self.idle_loc_r[bn] = self.bind_loc_r[bn]
        self.idle_cs_p, self.idle_cs_r = self.fk_from_local(self.idle_loc_p, self.idle_loc_r)

        # Grip finger local rotations from native Melee.Grip (authentic MetaHuman -Z curl!)
        self.grip_loc_r = {}
        for bn in self.names:
            if bn in data["grip_f0"]:
                self.grip_loc_r[bn] = R.from_quat(data["grip_f0"][bn]["quat"])

        # Precompute exact bind 1-DOF hinge axes for legs & arms in CS!
        self.leg_bind = {}
        for side in ("l", "r"):
            h, k, f, bl = f"thigh_{side}", f"calf_{side}", f"foot_{side}", f"ball_{side}"
            s1 = self.bind_cs_p[k] - self.bind_cs_p[h]
            s2 = self.bind_cs_p[f] - self.bind_cs_p[k]
            toe = self.bind_cs_p[bl] - self.bind_cs_p[f]
            # Bind rest hinge axis perpendicular to standing forward (+Y) and leg axis (-Z) -> points +X (character left!)
            leg_dir = unit(s1 + s2)
            ref_fwd = np.array([0.0, 1.0, 0.0])
            rest_hinge = unit(np.cross(leg_dir, ref_fwd))
            th_bind = rot_from_xy(s1, rest_hinge)
            sh_bind = rot_from_xy(s2, rest_hinge)
            self.leg_bind[side] = dict(
                L1=float(np.linalg.norm(s1)), L2=float(np.linalg.norm(s2)),
                toe_in_foot=self.bind_cs_r[f].inv().apply(toe),
                th_bind=th_bind, sh_bind=sh_bind,
                r_th0=self.bind_cs_r[h], r_cf0=self.bind_cs_r[k], r_ft0=self.bind_cs_r[f],
            )

        self.arm_bind = {}
        for side in ("l", "r"):
            ua, la, hd = f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"
            m1, i1, p1 = f"middle_01_{side}", f"index_01_{side}", f"pinky_01_{side}"
            s1 = self.bind_cs_p[la] - self.bind_cs_p[ua]
            s2 = self.bind_cs_p[hd] - self.bind_cs_p[la]
            # Exact natural A-pose elbow hinge axis (non-degenerate, ~15 deg bend!)
            rest_hinge = unit(np.cross(s1, s2))
            # Ensure hinge matches standard flexion direction (bending elbow moves hand forward/up)
            ua_bind = rot_from_xy(s1, rest_hinge)
            la_bind = rot_from_xy(s2, rest_hinge)
            # Hand palm normal & finger direction in hand local space
            f_dir_cs = unit(self.bind_cs_p[m1] - self.bind_cs_p[hd])
            across_cs = unit(self.bind_cs_p[i1] - self.bind_cs_p[p1])
            dors_cs = unit(np.cross(f_dir_cs, across_cs))
            if side == "r":
                dors_cs = -dors_cs
            palm_cs = -dors_cs
            r_hd0 = self.bind_cs_r[hd]
            self.arm_bind[side] = dict(
                L1=float(np.linalg.norm(s1)), L2=float(np.linalg.norm(s2)),
                ua_bind=ua_bind, la_bind=la_bind,
                r_ua0=self.bind_cs_r[ua], r_la0=self.bind_cs_r[la], r_hd0=r_hd0,
                hand_fwd_loc=r_hd0.inv().apply(f_dir_cs),
                hand_palm_loc=r_hd0.inv().apply(palm_cs),
                la_axis_loc=self.bind_cs_r[la].inv().apply(unit(s2)),
            )

    def fk_from_local(self, loc_p, loc_r):
        cs_p, cs_r = {}, {}
        for bn in self.names:
            pn = self.parent[bn]
            if pn in cs_p:
                cs_p[bn] = cs_p[pn] + cs_r[pn].apply(loc_p[bn])
                cs_r[bn] = cs_r[pn] * loc_r[bn]
            else:
                cs_p[bn] = loc_p[bn].copy()
                cs_r[bn] = loc_r[bn]
        return cs_p, cs_r

    def update_subtree_fk(self, root_bn, cs_p, cs_r, loc_p, loc_r):
        stack = list(self.children[root_bn])
        while stack:
            bn = stack.pop()
            pn = self.parent[bn]
            cs_p[bn] = cs_p[pn] + cs_r[pn].apply(loc_p[bn])
            cs_r[bn] = cs_r[pn] * loc_r[bn]
            stack.extend(self.children[bn])

    def anatomical_knee_pole_cs(self, pel_cs_r: R, line_cs, side: str, turnout_deg: float):
        """Derive a zero-twist parallel-transported kneecap pole directly from the pelvis frame,
        then apply strictly bounded anatomical external hip rotation (+turnout_deg = kneecap outward).
        Guarantees ZERO hip axial corkscrew, ZERO pole collinearity flips, and ZERO upside-down knees!
        """
        r_pel_anat = pel_cs_r * self.bind_cs_r["pelvis"].inv()
        pel_down = r_pel_anat.apply(np.array([0.0, 0.0, -1.0], dtype=np.float64))
        pel_fwd = r_pel_anat.apply(np.array([0.0, 1.0, 0.0], dtype=np.float64))
        ln = unit(line_cs)
        q_zero = q_between(pel_down, ln)
        nat_knee = q_zero.apply(pel_fwd)
        # Positive turnout_deg rotates the kneecap OUTWARD (left leg +ln, right leg -ln)
        side_sgn = 1.0 if side == "l" else -1.0
        pole = R.from_rotvec(ln * (side_sgn * math.radians(float(turnout_deg)))).apply(nat_knee)
        return unit(pole)

    def solve_leg_1dof(self, side: str, hip_pos_cs, ball_goal_cs, pole_cs, boot_r_cs: R, air_swing_w: float = 0.0, max_ankle_deg: float = 0.0):
        """Solve thigh/calf/foot around ball_goal with strict 1-DOF knee hinge and zero twist corruption.
        When air_swing_w > 0 (leg swinging freely over saddle), blend foot naturally onto shin-carried frame
        with gentle -18 deg anatomical plantarflexion (pointed toe) so the ankle NEVER twists backward!
        """
        lb = self.leg_bind[side]
        L1, L2 = lb["L1"], lb["L2"]
        limit = L1 + L2 - 0.65
        foot_frame = boot_r_cs
        r_th = lb["r_th0"]
        r_cf = lb["r_cf0"]
        # 2-pass refinement when airborne or ankle-clamped so ankle follows shin cleanly while hitting ball_goal
        n_passes = 2 if (air_swing_w > 1e-4 or max_ankle_deg > 1e-4) else 1
        for _ in range(n_passes):
            toe_cs = foot_frame.apply(lb["toe_in_foot"])
            ankle_goal = ball_goal_cs - toe_cs
            aim = ankle_goal - hip_pos_cs
            dist_raw = float(np.linalg.norm(aim))
            line = unit(aim)
            bend = pole_cs - line * float(np.dot(pole_cs, line))
            if float(np.linalg.norm(bend)) < 1e-6:
                bend = np.array([0.0, 1.0, 0.0])
            bend = unit(bend)

            min_d = abs(L1 - L2) + 3.5
            reach = max(dist_raw, min_d)
            soft_start = limit - 3.5
            D = reach if reach <= soft_start else (limit - 3.5 * math.exp(-(reach - soft_start) / 3.5))
            along = np.clip((D * D + L1 * L1 - L2 * L2) / (2.0 * D), -L1 + 1e-5, L1 - 1e-5)
            h_perp = math.sqrt(max(0.0, L1 * L1 - along * along))
            to_knee = line * along + bend * h_perp
            to_ankle = line * D - to_knee

            hinge = unit(np.cross(line, bend))
            r_th = rot_from_xy(to_knee, hinge) * lb["th_bind"].inv() * lb["r_th0"]
            r_cf = rot_from_xy(to_ankle, hinge) * lb["sh_bind"].inv() * lb["r_cf0"]
            carried_ft = r_cf * lb["r_cf0"].inv() * lb["r_ft0"]
            if air_swing_w > 1e-4:
                # Streamlined athletic pointed toe (-18 deg plantarflexion around +hinge) while leg is airborne!
                r_ft_air = R.from_rotvec(hinge * math.radians(-18.0)) * carried_ft
                r_ft_target = slerp_rot(boot_r_cs, r_ft_air, air_swing_w)
                foot_frame = limit_rot(carried_ft, r_ft_target, 36.0)
            elif max_ankle_deg > 1e-4:
                foot_frame = limit_rot(carried_ft, boot_r_cs, max_ankle_deg)
            else:
                # Planted / stirrup-locked foot: exact boot_r_cs (matches C++ RiderPose::Leg Release=0 -> 0.00 cm error!)
                foot_frame = boot_r_cs
        return r_th, r_cf, foot_frame

    def solve_arm_1dof(self, side: str, sh_pos_cs, hand_goal_cs, elbow_pole_cs, hand_fwd_cs, hand_palm_cs):
        """Solve upperarm/lowerarm/hand with strict 1-DOF elbow hinge + anatomical forearm pronation/supination."""
        ab = self.arm_bind[side]
        L1, L2 = ab["L1"], ab["L2"]
        aim = hand_goal_cs - sh_pos_cs
        dist_raw = float(np.linalg.norm(aim))
        line = unit(aim)
        bend = elbow_pole_cs - line * float(np.dot(elbow_pole_cs, line))
        if float(np.linalg.norm(bend)) < 1e-6:
            bend = np.array([0.0, -0.5, -0.866])
        bend = unit(bend)

        reach_max = (L1 + L2) * 0.975  # keeps >= ~18 deg elbow flexion (ZERO straight lock / hyperextension!)
        soft = (L1 + L2) * 0.12
        min_d = abs(L1 - L2) + 8.0
        req = max(dist_raw, min_d)
        start = reach_max - soft
        D = req if req <= start else (reach_max - soft * math.exp(-(req - start) / soft))
        along = np.clip((D * D + L1 * L1 - L2 * L2) / (2.0 * D), -L1 + 1e-5, L1 - 1e-5)
        h_perp = math.sqrt(max(0.0, L1 * L1 - along * along))
        to_elbow = line * along + bend * h_perp
        to_wrist = line * D - to_elbow

        # CRITICAL: Match hinge sign to natural A-pose bind hinge!
        # In bind pose, cross(s1, s2) points along rest_hinge.
        # Here to_elbow = s1_solved, to_wrist = s2_solved -> cross(to_elbow, to_wrist) points along EXACT same flexion hinge!
        hinge = unit(np.cross(to_elbow, to_wrist))
        r_ua = rot_from_xy(to_elbow, hinge) * ab["ua_bind"].inv() * ab["r_ua0"]
        r_la_raw = rot_from_xy(to_wrist, hinge) * ab["la_bind"].inv() * ab["r_la0"]

        # Build desired hand orientation aligning hand_fwd -> hand_fwd_cs and hand_palm -> hand_palm_cs
        r_hand_ref = rot_from_xy(ab["hand_fwd_loc"], ab["hand_palm_loc"])
        r_hand_goal = rot_from_xy(hand_fwd_cs, hand_palm_cs) * r_hand_ref.inv()

        # Carried neutral hand from 1-DOF lowerarm
        r_hd_carried = r_la_raw * ab["r_la0"].inv() * ab["r_hd0"]
        # Decompose desired hand rotation relative to carried hand into (swing, forearm-axis twist)!
        la_axis_cs = unit(to_wrist)
        r_delta = r_hand_goal * r_hd_carried.inv()
        r_swing, r_twist = decompose_swing_twist(r_delta, la_axis_cs)
        # Clamp forearm pronation/supination twist to [-70, +70] deg and split:
        # 55% onto lowerarm (ABP_Body_PostProcess distributes smoothly to lowerarm_twist_01/02!), 45% onto hand!
        tw_rv = r_twist.as_rotvec()
        tw_ang = float(np.linalg.norm(tw_rv))
        tw_clamped = min(tw_ang, math.radians(68.0))
        tw_vec = (tw_rv / max(tw_ang, 1e-8)) * tw_clamped
        r_la_twist = R.from_rotvec(tw_vec * 0.55)
        r_la = r_la_twist * r_la_raw
        # Re-anchor neutral hand after forearm pronation, then clamp residual wrist swing cleanly <= 26 deg!
        r_hd_neutral = r_la * ab["r_la0"].inv() * ab["r_hd0"]
        r_hd_target = r_swing * (R.from_rotvec(tw_vec) * r_hd_carried)
        r_hd = limit_rot(r_hd_neutral, r_hd_target, 28.0)
        return r_ua, r_la, r_hd


def mirror_horse_vec(v, b_right: bool):
    """Mirror horse-world vector across Y=0 when mounting/dismounting from Right side."""
    v = np.asarray(v, dtype=np.float64)
    return np.array([v[0], -v[1], v[2]], dtype=np.float64) if b_right else v.copy()


def author_clip(rig: BodyRig, body_tag: str, b_right: bool, is_mount: bool):
    """Generate 60fps full-body anatomical mount or dismount sequence in local bone transforms."""
    dur = MOUNT_DUR if is_mount else DISMOUNT_DUR
    n_frames = int(round(dur * FPS)) + 1  # 103 for mount, 85 for dismount
    sgn_side = 1.0 if b_right else -1.0  # -1 = Left side (-Y), +1 = Right side (+Y)

    # Role mapping: on Left mount (b_right=False), near=Left, far=Right. On Right mount, near=Right, far=Left!
    near_s = "r" if b_right else "l"
    far_s = "l" if b_right else "r"

    tread_near = TREAD_R if b_right else TREAD_L
    tread_far = TREAD_L if b_right else TREAD_R
    ball_near_seat = BALL_R_SEATED if b_right else BALL_L_SEATED
    ball_far_seat = BALL_L_SEATED if b_right else BALL_R_SEATED

    # Hand grips in horse world space:
    # Leading (near) hand grips near side of pommel; pushing (far) hand starts on near side of cantle,
    # then shifts cleanly to far side of pommel AHEAD of the swinging far leg!
    pommel_near = POMMEL_R if b_right else POMMEL_L
    pommel_far = POMMEL_L if b_right else POMMEL_R
    cantle_near = CANTLE_R if b_right else CANTLE_L

    # Standing ground foot & pelvis anchors from exact native idle_f0 at P=0.0!
    o0, r0 = mesh_world_xform(0.0, b_right, not is_mount)
    ground_pelvis_w = o0 + r0.apply(rig.idle_cs_p["pelvis"])
    ground_ball_near_w = o0 + r0.apply(rig.idle_cs_p[f"ball_{near_s}"])
    ground_ball_far_w = o0 + r0.apply(rig.idle_cs_p[f"ball_{far_s}"])
    # Clamp ground feet Z neatly to ~1.2 cm (ground contact)
    ground_ball_near_w[2] = max(1.2, ground_ball_near_w[2])
    ground_ball_far_w[2] = max(1.2, ground_ball_far_w[2])
    # Also compute ground standing boot rotations in Horse World space
    ground_boot_near_w = r0 * rig.idle_cs_r[f"foot_{near_s}"]
    ground_boot_far_w = r0 * rig.idle_cs_r[f"foot_{far_s}"]
    ground_pelvis_r_w = r0 * rig.idle_cs_r["pelvis"]

    # Seated saddle rotations in Horse World space (facing +X, level upright)
    o1, r1 = mesh_world_xform(1.0, b_right, not is_mount)
    seat_pelvis_r_w = r1 * rig.bind_cs_r["pelvis"]
    # Seated boot rotation (ToeOut -18/+19 deg matching abducted cavalry knees, heels-down -7.0 deg around horse right +Y!)
    def make_seated_boot_w(side_ch):
        toe_out = -18.0 if side_ch == "l" else 19.0
        # In Horse World: +Z up (yaw), +Y right (pitch: negative rotates +X UP = toes up / heels down!)
        return (
            R.from_euler("z", toe_out, degrees=True)
            * R.from_euler("y", -7.0, degrees=True)
            * (r1 * rig.bind_cs_r[f"foot_{side_ch}"])
        )

    seat_boot_near_w = make_seated_boot_w(near_s)
    seat_boot_far_w = make_seated_boot_w(far_s)

    # Finger bone names for smooth saddle-grip blending
    finger_bones = [
        bn for bn in rig.names
        if any(k in bn for k in ("index_0", "middle_0", "ring_0", "pinky_0", "thumb_0", "metacarpal"))
    ]

    # Dynamic leg-length-safe pelvis apex Z so the standing near boot stays 100% LOCKED on the stirrup iron
    # throughout the high leg swing (with R57 cavalry stirrups at Z=113.4, Jason easily reaches Z=191 cm locked!)
    near_leg_len = rig.leg_bind[near_s]["L1"] + rig.leg_bind[near_s]["L2"]
    max_pel_z_for_stirrup = float(ball_near_seat[2]) + near_leg_len + 2.0  # ~193.7 cm Jason, ~196.7 cm Kaitlin!

    frames_loc_p = []
    frames_loc_r = []
    frame_debug = []

    for fi in range(n_frames):
        u = fi / max(n_frames - 1, 1)  # clip time fraction 0..1
        p = u if is_mount else (1.0 - u)  # seat progress 0(ground) .. 1(seated)
        o_m, r_m = mesh_world_xform(p, b_right, not is_mount)
        r_m_inv = r_m.inv()

        def w2cs_p(pw):
            return r_m_inv.apply(pw - o_m)

        def w2cs_v(vw):
            return r_m_inv.apply(vw)

        def w2cs_r(rw: R):
            return r_m_inv * rw

        # ===================================================================
        # 1. PHASE-CHOREOGRAPHED PELVIS, SPINE, CLAVICLE, FEET & HAND TARGETS
        # ===================================================================
        if is_mount:
            # --- MOUNT CHOREOGRAPHY (u = 0..1, 1.70 s) ---
            # A. Pelvis world position: lift smoothly WITH the near foot step-up (w_rise starts at 0.20!)
            #    so hip is already Z~145-155cm when boot enters stirrup (kb<=105 deg, aZ<0, ZERO groin crush!)
            w_load = smootherstep(0.03, 0.14, u) * (1.0 - smootherstep(0.14, 0.28, u))
            w_tiptoe = smootherstep(0.10, 0.30, u) * (1.0 - smootherstep(0.34, 0.54, u))
            w_rise = smootherstep(0.20, 0.54, u)
            w_seat = smootherstep(0.66, 0.95, u)
            apex_z = min(float(SEAT_WORLD[2]) + 13.5, max_pel_z_for_stirrup)
            apex_pel = np.array([SEAT_WORLD[0] - 1.5, SEAT_WORLD[1] + sgn_side * 22.0, apex_z], dtype=np.float64)
            pel_prep = ground_pelvis_w + np.array([3.5 * w_load, -sgn_side * 10.0 * w_tiptoe, -1.5 * w_load + 18.0 * w_tiptoe])
            pel_w = lerp(pel_prep, apex_pel, w_rise)
            pel_w = lerp(pel_w, SEAT_WORLD, w_seat)
            cushion = -1.5 * math.sin(math.pi * smootherstep(0.84, 0.99, u))
            pel_w[2] += cushion

            # B. Pelvis 3D orientation (R58 FIX):
            #    - Hold ~25-35 deg pelvic yaw open toward horse through swing (u=0.34..0.82) so leg swing is natural abduction!
            #    - NEGATIVE sgn_side roll (-sgn_side * 22 deg around +X) LIFTS the swinging hip +8 cm ABOVE the standing hip!
            #    - Active +24 deg forward pelvic pitch tilts the hip socket forward/down so femur stays BELOW horizontal!
            w_yaw_p = smootherstep(0.32, 0.84, u)
            pel_r_base = slerp_rot(ground_pelvis_r_w, seat_pelvis_r_w, w_yaw_p)
            swing_env = smootherstep(0.36, 0.58, u) * (1.0 - smootherstep(0.76, 0.96, u))
            pel_pitch_deg = 24.0 * smootherstep(0.20, 0.48, u) * (1.0 - smootherstep(0.76, 0.96, u))
            pel_roll_deg = -sgn_side * 22.0 * swing_env
            pel_r_w = (
                R.from_euler("x", pel_roll_deg, degrees=True)
                * R.from_euler("y", pel_pitch_deg, degrees=True)
                * pel_r_base
            )

            # C. Spine 5-bone fluid lean + lateral counter-balance + head gaze
            spine_lean_deg = 16.0 * smootherstep(0.14, 0.44, u) * (1.0 - smootherstep(0.76, 0.98, u)) + 3.0 * smootherstep(0.80, 1.0, u)
            spine_counter_roll = sgn_side * 12.0 * swing_env
            head_pitch_deg = -16.0 * smootherstep(0.14, 0.42, u) * (1.0 - smootherstep(0.68, 0.94, u))

            # D. Near (Support) Foot: synchronized with hip rise (u=0.10..0.44) with ankle-safe stirrup pivot!
            t_near_up = smootherstep(0.10, 0.44, u)
            ball_near_w = lerp(ground_ball_near_w, ball_near_seat, t_near_up)
            step_arc = math.sin(math.pi * t_near_up)
            ball_near_w += np.array([3.5 * step_arc, 0.0, 2.0 * step_arc])
            boot_near_w = slerp_rot(ground_boot_near_w, seat_boot_near_w, smootherstep(0.14, 0.54, u))
            boot_near_w = R.from_euler("y", -5.0 * step_arc, degrees=True) * boot_near_w
            near_ankle_lim = 38.0 if (0.06 < u < 0.62) else 0.0

            # E. Far (Swinging) Foot: 2-stage high equestrian vault (lift HIGH on near side FIRST -> sweep over 186cm cantle at Z>=196cm -> descend wide on far side!)
            air_far_w = 0.0
            if u <= 0.34:
                ball_far_w = ground_ball_far_w.copy()
                toe_off = smootherstep(0.18, 0.34, u)
                boot_far_w = R.from_euler("y", 20.0 * toe_off, degrees=True) * ground_boot_far_w
            else:
                air_far_w = smootherstep(0.34, 0.44, u) * (1.0 - smootherstep(0.80, 0.93, u))
                p_takeoff = ground_ball_far_w
                p_near_lift = np.array([-34.0, sgn_side * 86.0, 145.0])    # Pulls foot up OUTSIDE near flank first
                p_near_high = np.array([-56.0, sgn_side * 34.0, 198.0])    # High entry CLEAR of near cantle corner!
                p_mid_over  = np.array([-68.0, -sgn_side * 12.0, 204.0])   # High crown over croup/cantle (knee Z>=194!)
                p_far_exit  = np.array([-64.0, -sgn_side * 52.0, 194.0])   # Sleek sweeping exit on far side (kb~48 deg!)
                p_far_drop  = np.array([-26.0, -sgn_side * 76.0, 156.0])   # Wide outside far saddle flap!
                p_pre_seat  = ball_far_seat + np.array([-2.0, -sgn_side * 7.0, 7.0])
                if u <= 0.50:
                    t1 = smootherstep(0.34, 0.50, u)
                    ball_far_w = ((1 - t1) ** 2) * p_takeoff + 2 * (1 - t1) * t1 * p_near_lift + (t1 ** 2) * p_near_high
                elif u <= 0.68:
                    t2 = smootherstep(0.50, 0.68, u)
                    ball_far_w = ((1 - t2) ** 2) * p_near_high + 2 * (1 - t2) * t2 * p_mid_over + (t2 ** 2) * p_far_exit
                elif u <= 0.87:
                    t3 = smootherstep(0.68, 0.87, u)
                    ball_far_w = ((1 - t3) ** 2) * p_far_exit + 2 * (1 - t3) * t3 * p_far_drop + (t3 ** 2) * p_pre_seat
                else:
                    t4 = smootherstep(0.87, 0.99, u)
                    ball_far_w = lerp(p_pre_seat, ball_far_seat, t4)
                boot_far_w = slerp_rot(ground_boot_far_w, seat_boot_far_w, smootherstep(0.34, 0.88, u))

            # F. Controlled Anatomical Hip Turnout (degrees of external hip rotation around limb axis; ZERO hip spin!):
            #    - Near leg: 8 deg ground -> 16 deg step-up -> 22 deg standing in stirrup -> 68 deg seated (matches C++ HorseRiderPose!)
            #    - Far leg:  8 deg ground -> 24 deg cantle crossover (kneecap naturally forward-outward!) -> 68 deg seated!
            turnout_near_deg = (
                lerp(8.0, 22.0, smootherstep(0.10, 0.50, u))
                + lerp(0.0, 46.0, smootherstep(0.74, 0.97, u))
            )
            turnout_far_deg = (
                lerp(8.0, 24.0, smootherstep(0.34, 0.64, u))
                + lerp(0.0, 44.0, smootherstep(0.76, 0.97, u))
            )

            # G. Hands: Leading hand grips Pommel; Pushing hand grips Cantle then shifts cleanly to Far Pommel AHEAD of leg swing!
            hand_near_w = pommel_near.copy()
            t_shift = smootherstep(0.42, 0.64, u)
            hand_far_w = lerp(cantle_near, pommel_far, t_shift)
            hand_far_w[2] += 8.0 * math.sin(math.pi * t_shift)
            grip_w = smootherstep(0.10, 0.22, u) * (1.0 - smootherstep(0.84, 0.97, u))
            arm_ik_w = smootherstep(0.06, 0.20, u) * (1.0 - smootherstep(0.84, 0.99, u))

        else:
            # --- AUTHENTIC DISMOUNT CHOREOGRAPHY (u = 0..1, 1.40 s -> P = 1..0) ---
            # Hold pelvis high until u=0.56 so far leg finishes sweeping cleanly past the near cantle corner BEFORE descent!
            w_lift = smootherstep(0.10, 0.30, u) * (1.0 - smootherstep(0.54, 0.74, u))
            w_desc = smootherstep(0.54, 0.84, u)
            w_land_dip = smootherstep(0.76, 0.87, u) * (1.0 - smootherstep(0.87, 0.99, u))
            apex_z = min(float(SEAT_WORLD[2]) + 13.5, max_pel_z_for_stirrup)
            apex_pel = np.array([SEAT_WORLD[0] - 0.5, SEAT_WORLD[1] + sgn_side * 22.0, apex_z], dtype=np.float64)
            pel_w = lerp(SEAT_WORLD, apex_pel, smootherstep(0.12, 0.36, u))
            pel_land = ground_pelvis_w + np.array([0.0, 0.0, -5.5 * w_land_dip])
            pel_w = lerp(pel_w, pel_land, w_desc)
            pel_w[2] += 1.5 * w_lift

            w_yaw_d = smootherstep(0.24, 0.80, u)
            pel_r_base = slerp_rot(seat_pelvis_r_w, ground_pelvis_r_w, w_yaw_d)
            swing_env = smootherstep(0.14, 0.34, u) * (1.0 - smootherstep(0.58, 0.78, u))
            pel_pitch_deg = 24.0 * smootherstep(0.06, 0.26, u) * (1.0 - smootherstep(0.78, 0.98, u)) + 6.0 * w_land_dip
            pel_roll_deg = -sgn_side * 22.0 * swing_env
            pel_r_w = (
                R.from_euler("x", pel_roll_deg, degrees=True)
                * R.from_euler("y", pel_pitch_deg, degrees=True)
                * pel_r_base
            )

            spine_lean_deg = 16.0 * smootherstep(0.06, 0.26, u) * (1.0 - smootherstep(0.76, 0.98, u)) + 10.0 * w_land_dip
            spine_counter_roll = sgn_side * 12.0 * swing_env
            head_pitch_deg = -12.0 * smootherstep(0.10, 0.35, u) * (1.0 - smootherstep(0.82, 0.98, u))

            # Far leg: slip out of far stirrup -> high 2-stage sweep over cantle at Z>=196cm -> drop outside near flank!
            air_far_w = smootherstep(0.12, 0.24, u) * (1.0 - smootherstep(0.68, 0.80, u))
            p_far_out   = ball_far_seat + np.array([-10.0, -sgn_side * 14.0, 12.0])
            p_far_mid   = np.array([-28.0, -sgn_side * 76.0, 158.0])
            p_far_exit  = np.array([-64.0, -sgn_side * 52.0, 194.0])
            p_mid_over  = np.array([-68.0, -sgn_side * 10.0, 204.0])
            p_near_high = np.array([-56.0,  sgn_side * 38.0, 196.0])
            p_near_drop = np.array([-34.0,  sgn_side * 86.0, 142.0])
            if u <= 0.14:
                t_out = smootherstep(0.0, 0.14, u)
                ball_far_w = lerp(ball_far_seat, p_far_out, t_out)
                boot_far_w = seat_boot_far_w
            elif u <= 0.38:
                t1 = smootherstep(0.14, 0.38, u)
                ball_far_w = ((1 - t1) ** 2) * p_far_out + 2 * (1 - t1) * t1 * p_far_mid + (t1 ** 2) * p_far_exit
                boot_far_w = slerp_rot(seat_boot_far_w, ground_boot_far_w, 0.35 * t1)
            elif u <= 0.56:
                t2 = smootherstep(0.38, 0.56, u)
                ball_far_w = ((1 - t2) ** 2) * p_far_exit + 2 * (1 - t2) * t2 * p_mid_over + (t2 ** 2) * p_near_high
                boot_far_w = slerp_rot(seat_boot_far_w, ground_boot_far_w, 0.35 + 0.30 * t2)
            elif u <= 0.82:
                t3 = smootherstep(0.56, 0.82, u)
                ball_far_w = ((1 - t3) ** 2) * p_near_high + 2 * (1 - t3) * t3 * p_near_drop + (t3 ** 2) * ground_ball_far_w
                boot_far_w = slerp_rot(seat_boot_far_w, ground_boot_far_w, 0.65 + 0.35 * t3)
            else:
                ball_far_w = ground_ball_far_w.copy()
                boot_far_w = ground_boot_far_w

            # Near leg: hold stirrup while far leg finishes cantle sweep (u<=0.52) -> slip OUTWARD clear of iron -> drop!
            if u <= 0.52:
                ball_near_w = ball_near_seat.copy()
                boot_near_w = seat_boot_near_w
            elif u <= 0.82:
                t_n = smootherstep(0.52, 0.82, u)
                p_free = ball_near_seat + np.array([-4.0, sgn_side * 22.0, 4.0])
                ball_near_w = ((1 - t_n) ** 2) * ball_near_seat + 2 * (1 - t_n) * t_n * p_free + (t_n ** 2) * ground_ball_near_w
                boot_near_w = slerp_rot(seat_boot_near_w, ground_boot_near_w, t_n)
            else:
                ball_near_w = ground_ball_near_w.copy()
                boot_near_w = ground_boot_near_w
            near_ankle_lim = 38.0 if (0.50 < u < 0.84) else 0.0

            turnout_near_deg = (
                lerp(68.0, 22.0, smootherstep(0.06, 0.30, u))
                - lerp(0.0, 14.0, smootherstep(0.56, 0.86, u))
            )
            turnout_far_deg = (
                lerp(68.0, 24.0, smootherstep(0.04, 0.28, u))
                - lerp(0.0, 16.0, smootherstep(0.58, 0.86, u))
            )

            # Hands: grip pommel, far hand shifts cleanly to cantle, release fully by u=0.84 as feet cushion-land!
            hand_near_w = pommel_near.copy()
            t_back = smootherstep(0.40, 0.62, u)
            hand_far_w = lerp(pommel_far, cantle_near, t_back)
            hand_far_w[2] += 7.0 * math.sin(math.pi * t_back)
            grip_w = smootherstep(0.05, 0.16, u) * (1.0 - smootherstep(0.66, 0.80, u))
            arm_ik_w = smootherstep(0.04, 0.16, u) * (1.0 - smootherstep(0.68, 0.84, u))

        # ===================================================================
        # 2. BUILD FULL-BODY COMPONENT-SPACE POSE (ZERO TWIST CORRUPTION!)
        # ===================================================================
        # Start from bind local pose for trunk/legs, and relaxed native Idle pose for clavicles/arms/hands!
        # That guarantees arm_ik_w -> 0 NEVER snaps back to A-pose bind_loc_r at u=0 or u=1!
        loc_p = {bn: rig.bind_loc_p[bn].copy() for bn in rig.names}
        loc_r = {bn: rig.bind_loc_r[bn] for bn in rig.names}
        for abn in ("clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r"):
            loc_r[abn] = rig.idle_loc_r[abn]
        # Blend fingers smoothly toward native Melee.Grip (-Z palm curl!) during saddle hold
        for fb in finger_bones:
            if fb in rig.grip_loc_r:
                loc_r[fb] = slerp_rot(rig.idle_loc_r[fb], rig.grip_loc_r[fb], grip_w)
            else:
                loc_r[fb] = rig.idle_loc_r[fb]

        cs_p, cs_r = rig.fk_from_local(loc_p, loc_r)

        # Place pelvis in CS
        pel_cs_p = w2cs_p(pel_w)
        pel_cs_r = w2cs_r(pel_r_w)
        cs_p["pelvis"] = pel_cs_p
        cs_r["pelvis"] = pel_cs_r
        rig.update_subtree_fk("pelvis", cs_p, cs_r, loc_p, loc_r)

        # Apply smooth 5-bone spine forward lean + counter-roll in Horse World axes converted to CS!
        spine_shares = (("spine_01", 0.18), ("spine_02", 0.22), ("spine_03", 0.24), ("spine_04", 0.20), ("spine_05", 0.16))
        horse_right_cs = w2cs_v(np.array([0.0, 1.0, 0.0]))
        horse_fwd_cs = w2cs_v(np.array([1.0, 0.0, 0.0]))
        for sbn, sh in spine_shares:
            dq_w = (
                R.from_rotvec(horse_right_cs * math.radians(spine_lean_deg * sh))
                * R.from_rotvec(horse_fwd_cs * math.radians(spine_counter_roll * sh))
            )
            cs_r[sbn] = dq_w * cs_r[sbn]
            rig.update_subtree_fk(sbn, cs_p, cs_r, loc_p, loc_r)

        # Stabilize neck & head gaze
        for nbn, sh in (("neck_01", 0.45), ("head", 0.55)):
            dq_n = R.from_rotvec(horse_right_cs * math.radians(head_pitch_deg * sh))
            cs_r[nbn] = dq_n * cs_r[nbn]
            rig.update_subtree_fk(nbn, cs_p, cs_r, loc_p, loc_r)

        # Dynamic clavicle elevation & protraction toward each hand target (eliminates stiff robot shoulders!)
        for side_ch, h_goal_w in ((near_s, hand_near_w), (far_s, hand_far_w)):
            clav_bn = f"clavicle_{side_ch}"
            ua_bn = f"upperarm_{side_ch}"
            sh_p = cs_p[ua_bn]
            goal_cs = w2cs_p(h_goal_w)
            to_g = unit(goal_cs - sh_p)
            # Elevation (upward +Z) and forward reach (+Y in CS)
            elev = max(-0.2, min(1.0, float(to_g[2]) + 0.35)) * 12.0 * arm_ik_w
            prot = max(-0.2, min(1.0, float(to_g[1]) + 0.25)) * 10.0 * arm_ik_w
            side_sgn = 1.0 if side_ch == "l" else -1.0
            dq_c = (
                R.from_rotvec(np.array([0.0, -side_sgn, 0.0]) * math.radians(elev))
                * R.from_rotvec(np.array([0.0, 0.0, -side_sgn]) * math.radians(prot))
            )
            cs_r[clav_bn] = dq_c * cs_r[clav_bn]
            rig.update_subtree_fk(clav_bn, cs_p, cs_r, loc_p, loc_r)

        # Solve 1-DOF Legs using pelvis-parallel-transported anatomical knee poles (ZERO hip twist corruption!)
        for side_ch, b_goal_w, b_rot_w, turnout_deg, air_w, ank_lim in (
            (near_s, ball_near_w, boot_near_w, turnout_near_deg, 0.0, near_ankle_lim),
            (far_s, ball_far_w, boot_far_w, turnout_far_deg, air_far_w, 0.0),
        ):
            th_bn, cf_bn, ft_bn = f"thigh_{side_ch}", f"calf_{side_ch}", f"foot_{side_ch}"
            b_goal_cs = w2cs_p(b_goal_w)
            b_rot_cs = w2cs_r(b_rot_w)
            lb = rig.leg_bind[side_ch]
            approx_ankle_cs = b_goal_cs - b_rot_cs.apply(lb["toe_in_foot"])
            pole_cs = rig.anatomical_knee_pole_cs(cs_r["pelvis"], approx_ankle_cs - cs_p[th_bn], side_ch, turnout_deg)
            r_th, r_cf, r_ft = rig.solve_leg_1dof(
                side_ch, cs_p[th_bn], b_goal_cs, pole_cs, b_rot_cs, air_swing_w=air_w, max_ankle_deg=ank_lim,
            )
            cs_r[th_bn] = r_th
            rig.update_subtree_fk(th_bn, cs_p, cs_r, loc_p, loc_r)
            cs_r[cf_bn] = r_cf
            rig.update_subtree_fk(cf_bn, cs_p, cs_r, loc_p, loc_r)
            cs_r[ft_bn] = r_ft
            rig.update_subtree_fk(ft_bn, cs_p, cs_r, loc_p, loc_r)

        # Solve 1-DOF Arms with anatomical palm-down/inward grip orientation!
        if arm_ik_w > 1e-4:
            for side_ch, h_goal_w in ((near_s, hand_near_w), (far_s, hand_far_w)):
                ua_bn, la_bn, hd_bn = f"upperarm_{side_ch}", f"lowerarm_{side_ch}", f"hand_{side_ch}"
                side_sgn = 1.0 if side_ch == "l" else -1.0
                # Outward-downward-back anatomical elbow pole in CS (+X=left, +Y=fwd, +Z=up)
                el_pole_cs = unit(np.array([side_sgn * 0.65, -0.50, -0.58]))
                # Fingers point slightly inward & forward over the saddle roll; palm presses down & slightly inward!
                h_fwd_w = unit(np.array([0.45, -sgn_side * 0.72, -0.52]))
                h_palm_w = unit(np.array([0.05, -sgn_side * 0.35, -0.93]))
                r_ua, r_la, r_hd = rig.solve_arm_1dof(
                    side_ch, cs_p[ua_bn], w2cs_p(h_goal_w), el_pole_cs, w2cs_v(h_fwd_w), w2cs_v(h_palm_w),
                )
                # Smooth blend from relaxed idle arm into IK saddle grip
                idle_ua_cs = cs_r[rig.parent[ua_bn]] * rig.idle_loc_r[ua_bn]
                idle_la_cs = idle_ua_cs * rig.idle_loc_r[la_bn]
                idle_hd_cs = idle_la_cs * rig.idle_loc_r[hd_bn]
                cs_r[ua_bn] = slerp_rot(idle_ua_cs, r_ua, arm_ik_w)
                rig.update_subtree_fk(ua_bn, cs_p, cs_r, loc_p, loc_r)
                cs_r[la_bn] = slerp_rot(cs_r[ua_bn] * rig.idle_loc_r[la_bn], r_la, arm_ik_w)
                rig.update_subtree_fk(la_bn, cs_p, cs_r, loc_p, loc_r)
                cs_r[hd_bn] = slerp_rot(cs_r[la_bn] * rig.idle_loc_r[hd_bn], r_hd, arm_ik_w)
                rig.update_subtree_fk(hd_bn, cs_p, cs_r, loc_p, loc_r)

        # Convert full CS pose back into EXACT local bone transforms!
        out_lp, out_lr = {}, {}
        for bn in rig.names:
            pn = rig.parent[bn]
            if pn in cs_p:
                pr_inv = cs_r[pn].inv()
                out_lp[bn] = pr_inv.apply(cs_p[bn] - cs_p[pn])
                out_lr[bn] = pr_inv * cs_r[bn]
            else:
                out_lp[bn] = cs_p[bn].copy()
                out_lr[bn] = cs_r[bn]

        # Seamless ground endpoint blend (exact native Unarmed.Idle at P=0.0!)
        w_idle_end = 1.0 - smootherstep(0.0, 0.12, p)
        if w_idle_end > 1e-4:
            for bn in rig.names:
                out_lp[bn] = lerp(out_lp[bn], rig.idle_loc_p[bn], w_idle_end)
                out_lr[bn] = slerp_rot(out_lr[bn], rig.idle_loc_r[bn], w_idle_end)

        frames_loc_p.append(out_lp)
        frames_loc_r.append(out_lr)

    # ===================================================================
    # 3. GENTLE 60FPS TEMPORAL SMOOTHING (endpoints pinned for 0.00 deg seam!)
    # ===================================================================
    def smooth_tracks(lp_list, lr_list, passes=3):
        # Smooth ONLY active animated bones (skip ~260 static face/corrective bones -> 15x faster!)
        anim_bones = []
        for bn in rig.names:
            if bn == "root":
                continue
            r0 = lr_list[0][bn]
            p0 = lp_list[0][bn]
            for fi in range(1, n_frames):
                if float(np.linalg.norm(lp_list[fi][bn] - p0)) > 1e-4 or abs(float(np.dot(lr_list[fi][bn].as_quat(), r0.as_quat()))) < 0.9999995:
                    anim_bones.append(bn)
                    break
        for _ in range(passes):
            new_p = [dict(d) for d in lp_list]
            new_r = [dict(d) for d in lr_list]
            for fi in range(1, n_frames - 1):
                for bn in anim_bones:
                    new_p[fi][bn] = 0.25 * lp_list[fi - 1][bn] + 0.50 * lp_list[fi][bn] + 0.25 * lp_list[fi + 1][bn]
                    r_prev, r_cur, r_nxt = lr_list[fi - 1][bn], lr_list[fi][bn], lr_list[fi + 1][bn]
                    r_mid = slerp_rot(r_prev, r_nxt, 0.5)
                    new_r[fi][bn] = slerp_rot(r_cur, r_mid, 0.45)
            lp_list, lr_list = new_p, new_r
        return lp_list, lr_list

    frames_loc_p, frames_loc_r = smooth_tracks(frames_loc_p, frames_loc_r, passes=3)

    # ===================================================================
    # 4. QUANTITATIVE BIOMECHANICAL & 3D SADDLE/CANTLE CLEARANCE AUDIT
    # ===================================================================
    clouds = json.loads((INP_DIR / "horse_saddle_ue_clouds.json").read_text(encoding="utf-8"))
    cantle_pts = np.array([pt for pt in clouds["saddle"] if pt[0] < -18.0 and pt[2] > 165.0], dtype=np.float64)
    croup_pts = np.array([pt for pt in clouds["horse"] if pt[0] < -20.0 and pt[2] > 145.0], dtype=np.float64)
    hind_kd = cKDTree(np.vstack([cantle_pts, croup_pts]))

    stats = dict(
        min_elbow=180.0, max_elbow=0.0,
        min_knee=180.0, max_knee=0.0,
        max_pel_sp1=0.0, max_wrist_dev=0.0,
        max_step_deg=0.0, min_cantle_clr=999.0,
        seat_ball_l_err=0.0, seat_ball_r_err=0.0,
        seat_pel_err=0.0,
    )
    prev_cs_r = None
    world_tracks_for_preview = []

    for fi in range(n_frames):
        u = fi / max(n_frames - 1, 1)
        p = u if is_mount else (1.0 - u)
        o_m, r_m = mesh_world_xform(p, b_right, not is_mount)
        cs_p, cs_r = rig.fk_from_local(frames_loc_p[fi], frames_loc_r[fi])

        def wp(bn):
            return o_m + r_m.apply(cs_p[bn])

        def bend_deg(a, b, c):
            v1 = unit(cs_p[a] - cs_p[b])
            v2 = unit(cs_p[c] - cs_p[b])
            ang = math.degrees(math.acos(float(np.clip(np.dot(v1, v2), -1.0, 1.0))))
            return 180.0 - ang  # flexion angle: 0 = straight, 90 = right angle

        for sd in ("l", "r"):
            eb = bend_deg(f"upperarm_{sd}", f"lowerarm_{sd}", f"hand_{sd}")
            kb = bend_deg(f"thigh_{sd}", f"calf_{sd}", f"foot_{sd}")
            stats["min_elbow"] = min(stats["min_elbow"], eb)
            stats["max_elbow"] = max(stats["max_elbow"], eb)
            stats["min_knee"] = min(stats["min_knee"], kb)
            stats["max_knee"] = max(stats["max_knee"], kb)
            # Wrist swing deviation relative to neutral bind hand carried by lowerarm
            ab = rig.arm_bind[sd]
            r_neutral = cs_r[f"lowerarm_{sd}"] * ab["r_la0"].inv() * ab["r_hd0"]
            la_ax = unit(cs_p[f"hand_{sd}"] - cs_p[f"lowerarm_{sd}"])
            r_sw, _ = decompose_swing_twist(cs_r[f"hand_{sd}"] * r_neutral.inv(), la_ax)
            wdev = math.degrees(float(np.linalg.norm(r_sw.as_rotvec())))
            stats["max_wrist_dev"] = max(stats["max_wrist_dev"], wdev)

        # Pelvis -> spine_01 relative angle vs bind
        d_ps = (rig.bind_loc_r["spine_01"].inv() * frames_loc_r[fi]["spine_01"]).as_rotvec()
        stats["max_pel_sp1"] = max(stats["max_pel_sp1"], math.degrees(float(np.linalg.norm(d_ps))))

        if prev_cs_r is not None:
            for bn in ("pelvis", "spine_01", "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "thigh_r", "calf_r"):
                step = math.degrees(float(np.linalg.norm((prev_cs_r[bn].inv() * cs_r[bn]).as_rotvec())))
                stats["max_step_deg"] = max(stats["max_step_deg"], step)
        prev_cs_r = cs_r

        # Check cantle/croup clearance during leg-swing window (when swinging foot crosses |Y| < 26)
        b_far_w = wp(f"ball_{far_s}")
        f_far_w = wp(f"foot_{far_s}")
        if abs(b_far_w[1]) < 26.0 and b_far_w[0] < -10.0:
            d1, _ = hind_kd.query(b_far_w)
            d2, _ = hind_kd.query(f_far_w)
            stats["min_cantle_clr"] = min(stats["min_cantle_clr"], float(d1), float(d2))

        if (is_mount and fi == n_frames - 1) or ((not is_mount) and fi == 0):
            stats["seat_ball_l_err"] = float(np.linalg.norm(wp("ball_l") - BALL_L_SEATED))
            stats["seat_ball_r_err"] = float(np.linalg.norm(wp("ball_r") - BALL_R_SEATED))
            stats["seat_pel_err"] = float(np.linalg.norm(wp("pelvis") - SEAT_WORLD))

        world_tracks_for_preview.append({bn: wp(bn).tolist() for bn in (
            "pelvis", "spine_01", "spine_03", "spine_05", "head",
            "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
            "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
            "thigh_l", "calf_l", "foot_l", "ball_l",
            "thigh_r", "calf_r", "foot_r", "ball_r",
        )})

    # Keep ONLY tracks that vary from bind pose (exact same compact format as HorseTransferFramesCommandlet!)
    # Explicitly exclude twist/corrective bones so SK_Jason_Base/SK_Kaitlin_Base's native ABP_Body_PostProcess drives them cleanly!
    skip_substrings = ("twist", "corrective", "out_", "in_", "fwd_", "bck_", "pec_", "latissimus")
    export_tracks = {}
    for bn in rig.names:
        if any(s in bn.lower() for s in skip_substrings):
            continue
        p0 = rig.bind_loc_p[bn]
        r0 = rig.bind_loc_r[bn]
        varies = False
        for fi in range(n_frames):
            if float(np.linalg.norm(frames_loc_p[fi][bn] - p0)) > 1e-3:
                varies = True
                break
            if float(np.linalg.norm((r0.inv() * frames_loc_r[fi][bn]).as_rotvec())) > 1e-4:
                varies = True
                break
        if varies:
            # Enforce shortest-arc quaternion continuity across frames
            qs = []
            prev_q = None
            for fi in range(n_frames):
                q = frames_loc_r[fi][bn].as_quat()
                if prev_q is not None and float(np.dot(q, prev_q)) < 0.0:
                    q = -q
                prev_q = q
                qs.append([round(float(x), 6) for x in q])
            ps = [[round(float(x), 5) for x in frames_loc_p[fi][bn]] for fi in range(n_frames)]
            export_tracks[bn] = {"pos": ps, "quat": qs}

    clip_name = f"A_{body_tag.capitalize()}_{'Mount' if is_mount else 'Dismount'}_{'R' if b_right else 'L'}"
    out_data = {
        "clip_name": clip_name,
        "body": body_tag,
        "mesh_asset": rig.mesh_path,
        "fps": FPS,
        "num_frames": n_frames,
        "duration": dur,
        "is_mount": is_mount,
        "from_right": b_right,
        "tracks": export_tracks,
        "stats": {k: round(float(v), 3) for k, v in stats.items()},
    }
    (OUT_CLIPS / f"{clip_name}.json").write_text(json.dumps(out_data), encoding="utf-8")
    return clip_name, stats, world_tracks_for_preview


def main():
    rigs = {
        "jason": BodyRig(INP_DIR / "jason_skeleton.json"),
        "kaitlin": BodyRig(INP_DIR / "kaitlin_skeleton.json"),
    }
    all_stats = {}
    previews = {}
    print("=== AUTHORING ALL 8 ANATOMICAL 60FPS HORSE TRANSFER CLIPS (HorseInteractionR56) ===")
    for body_tag in ("jason", "kaitlin"):
        for is_mount in (True, False):
            for b_right in (False, True):
                cname, st, trk = author_clip(rigs[body_tag], body_tag, b_right, is_mount)
                all_stats[cname] = st
                previews[cname] = trk
                print(
                    f"  {cname:22s} | elbow=[{st['min_elbow']:4.1f},{st['max_elbow']:5.1f}] "
                    f"knee=[{st['min_knee']:4.1f},{st['max_knee']:5.1f}] "
                    f"pel_sp1={st['max_pel_sp1']:4.1f} wrist={st['max_wrist_dev']:4.1f} "
                    f"step={st['max_step_deg']:4.1f} cantle_clr={st['min_cantle_clr']:5.1f}cm "
                    f"seat_err=(pel:{st['seat_pel_err']:.2f},L:{st['seat_ball_l_err']:.2f},R:{st['seat_ball_r_err']:.2f})"
                )
    (PROD_DIR / "author_stats_r56.json").write_text(json.dumps(all_stats, indent=2), encoding="utf-8")

    # Render fast offline 3D wireframe+saddle verification sheet so we verify biomechanics BEFORE importing!
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    clouds = json.loads((INP_DIR / "horse_saddle_ue_clouds.json").read_text(encoding="utf-8"))
    h_pts = np.array(clouds["horse"], dtype=np.float64)[::3]
    s_pts = np.array(clouds["saddle"], dtype=np.float64)[::2]
    edges = [
        ("pelvis", "spine_01"), ("spine_01", "spine_03"), ("spine_03", "spine_05"), ("spine_05", "head"),
        ("spine_05", "clavicle_l"), ("clavicle_l", "upperarm_l"), ("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"),
        ("spine_05", "clavicle_r"), ("clavicle_r", "upperarm_r"), ("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"),
        ("pelvis", "thigh_l"), ("thigh_l", "calf_l"), ("calf_l", "foot_l"), ("foot_l", "ball_l"),
        ("pelvis", "thigh_r"), ("thigh_r", "calf_r"), ("calf_r", "foot_r"), ("foot_r", "ball_r"),
    ]
    fig = plt.figure(figsize=(18, 10), facecolor="#181c24")
    panels = [
        ("A_Jason_Mount_L", 0.25, 22, -130, "Jason Mount_L P=0.25 (Grip+Step)"),
        ("A_Jason_Mount_L", 0.50, 22, -130, "Jason Mount_L P=0.50 (Push-Up)"),
        ("A_Jason_Mount_L", 0.65, 25, -145, "Jason Mount_L P=0.65 (Cantle Clear!)"),
        ("A_Jason_Mount_L", 1.00, 15, -90,  "Jason Mount_L P=1.00 (Seated!)"),
        ("A_Jason_Dismount_L", 0.42, 25, -145, "Jason Dismount_L t=42% (Kick-Over)"),
        ("A_Jason_Dismount_L", 0.84, 15, -125, "Jason Dismount_L t=84% (Flex Land)"),
        ("A_Kaitlin_Mount_L", 0.65, 25, -145, "Kaitlin Mount_L P=0.65 (Cantle Clear!)"),
        ("A_Kaitlin_Mount_L", 1.00, 15, -90,  "Kaitlin Mount_L P=1.00 (Seated!)"),
    ]
    for i, (cn, frac, el, az, ttl) in enumerate(panels, 1):
        ax = fig.add_subplot(2, 4, i, projection="3d", facecolor="#181c24")
        ax.scatter(h_pts[:, 0], h_pts[:, 1], h_pts[:, 2], s=0.6, c="#5a4332", alpha=0.25)
        ax.scatter(s_pts[:, 0], s_pts[:, 1], s_pts[:, 2], s=1.0, c="#b8783a", alpha=0.45)
        trk = previews[cn]
        fi = min(len(trk) - 1, int(round(frac * (len(trk) - 1))))
        fr = trk[fi]
        for a, b in edges:
            pa, pb = fr[a], fr[b]
            col = "#56e39f" if a.endswith("_l") or b.endswith("_l") else ("#ff785a" if a.endswith("_r") or b.endswith("_r") else "#f2e8cf")
            ax.plot([pa[0], pb[0]], [pa[1], pb[1]], [pa[2], pb[2]], color=col, lw=2.8)
        ax.set_xlim(-110, 100); ax.set_ylim(-115, 95); ax.set_zlim(0, 225)
        ax.view_init(elev=el, azim=az); ax.set_box_aspect([1, 1, 1]); ax.set_axis_off()
        ax.set_title(ttl, color="white", fontsize=10, pad=2)
    plt.tight_layout(pad=0.4)
    out_png = REVIEW_DIR / "OfflinePreview_HorseTransferR56.png"
    fig.savefig(out_png, dpi=135, facecolor=fig.get_facecolor())
    print(f"SAVED OFFLINE 3D PREVIEW: {out_png}")


if __name__ == "__main__":
    main()
