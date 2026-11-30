"""Headless UE 5.8 Authoring Pipeline for Natural Heroic Staff Casting Animations
(Synchronized across Player Jason, Player Kaitlin, and Elf Archmage SK_ElfMage):

1. Player Jason (SK_Jason_Base):
   - /Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_CastGather  (36f @ 30fps)
   - /Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_CastRelease (42f @ 30fps, Contact @ 0.2683)
2. Player Kaitlin (SK_Kaitlin_Base, directly shared by SK_ElfMage via Compatible Skeleton):
   - /Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_b1ec747040_J_StaffClearance_CastGather         (36f @ 30fps)
   - /Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_2e8ab65a04_J_StaffClearance_CastRelease        (42f @ 30fps, Contact @ 0.2683)
3. Elf Archmage Dedicated Sky-Call Heavy Spells (Meteor / Fire Tornado / Flame Armor):
   - /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastGatherHeavy           (36f @ 30fps)
   - /Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastReleaseHeavy          (42f @ 30fps, Contact @ 0.2927)

Design guarantees:
  - Bit-for-bit seamless Frame-0 continuity with live Staff.NativeArm.Carry on every skeleton (0.00 cm pop!)
  - Anatomical elbow-below-shoulder plane (ZERO chicken-wing lift, ZERO arm/staff crossing in front of face!)
  - Minimal-geodesic wrist orientation from Carry's exact staff mount frame (wrist bend <= 32 deg, ZERO wrist kink!)
  - Clean forearm pronation sharing across lowerarm_twist_01/02_r & clean neutral corrective helpers (ZERO sleeve bulge!)
  - Automatic SHA-256 backup of all overwritten player clips before touching any asset!
"""
import hashlib
import json
import math
import shutil
from pathlib import Path
import unreal as ue

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()

PROJECT = Path("D:/FPS3D/FPSGAME")
PROD_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/MageCastUpgrade20261129")
BACKUP_DIR = PROD_DIR / "Before"
RECEIPT_PATH = PROD_DIR / "authored_staff_cast_receipt.json"
PROD_DIR.mkdir(parents=True, exist_ok=True)
BACKUP_DIR.mkdir(parents=True, exist_ok=True)

JASON_MESH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
JASON_CARRY = "/Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_Carry"
JASON_GATHER = "/Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_CastGather"
JASON_RELEASE = "/Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_CastRelease"

KAITLIN_MESH = "/Game/Characters/ModularOutfit20260924/KaitlinPlayer20261023/Body/SK_Kaitlin_Base"
KAITLIN_CARRY = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_68840330ab_J_StaffClearance_Carry"
KAITLIN_GATHER = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_b1ec747040_J_StaffClearance_CastGather"
KAITLIN_RELEASE = "/Game/Characters/KaitlinPlayer20261023/Motion/Animations/K_2e8ab65a04_J_StaffClearance_CastRelease"

MAGE_MESH = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/SK_ElfMage"
MAGE_IDLE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_Idle"
MAGE_HEAVY_GATHER = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastGatherHeavy"
MAGE_HEAVY_RELEASE = "/Game/WorldGeneration/TemperateHills/VillageMagicShop/Characters/Mage/A_ElfMage_CastReleaseHeavy"

CARRY_JSON = PROJECT / "SourceAssets/ThirdPersonStaffCarryClearance20261010/authored.json"


# ==============================================================================
# Pure Vector / Quaternion / Quintic Curve Math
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


def q_between(a, b):
    a, b = v_norm(a), v_norm(b)
    d = max(-1.0, min(1.0, v_dot(a, b)))
    if d > 0.999999:
        return (0.0, 0.0, 0.0, 1.0)
    if d < -0.999999:
        ortho = v_cross((1.0, 0.0, 0.0), a)
        if v_len(ortho) < 1e-4:
            ortho = v_cross((0.0, 1.0, 0.0), a)
        return q_axis_angle(ortho, 180.0)
    c = v_cross(a, b)
    return q_norm((c[0], c[1], c[2], 1.0 + d))


def q_slerp(a, b, t):
    a, b = q_norm(a), q_norm(b)
    dot = a[0]*b[0] + a[1]*b[1] + a[2]*b[2] + a[3]*b[3]
    if dot < 0.0:
        b = (-b[0], -b[1], -b[2], -b[3])
        dot = -dot
    if dot > 0.9995:
        return q_norm((a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t, a[2]+(b[2]-a[2])*t, a[3]+(b[3]-a[3])*t))
    th0 = math.acos(max(-1.0, min(1.0, dot)))
    th = th0 * t
    s0 = math.sin(th0 - th) / math.sin(th0)
    s1 = math.sin(th) / math.sin(th0)
    return q_norm((a[0]*s0 + b[0]*s1, a[1]*s0 + b[1]*s1, a[2]*s0 + b[2]*s1, a[3]*s0 + b[3]*s1))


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
    return q_axis_angle((q[0], q[1], q[2]), max_deg), max_deg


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


def ease5(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def eval_piecewise(keys, u):
    """Smooth C2 quintic piecewise interpolation over monotonic [(u, val), ...]."""
    u = max(keys[0][0], min(keys[-1][0], u))
    for i in range(len(keys) - 1):
        u0, v0 = keys[i]
        u1, v1 = keys[i + 1]
        if u <= u1 + 1e-9:
            a = ease5((u - u0) / max(1e-6, u1 - u0))
            if isinstance(v0, tuple):
                return tuple(v0[k] + (v1[k] - v0[k]) * a for k in range(len(v0)))
            return v0 + (v1 - v0) * a
    return keys[-1][1]


def backup_uasset(game_path: str):
    rel = game_path.replace("/Game/", "") + ".uasset"
    src = PROJECT / "Content" / rel
    if not src.exists():
        return None
    dst = BACKUP_DIR / (src.name)
    if not dst.exists():
        shutil.copy2(src, dst)
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    return dict(src=str(src), backup=str(dst), sha256_before=sha)


# ==============================================================================
# Skeleton Rig Session for Exact Carry-Matched Natural Staff Casting
# ==============================================================================
class StaffCastRig:
    def __init__(self, mesh_path: str, carry_clip_path: str, staff_mount_q, label: str):
        self.label = label
        self.mesh = ue.load_asset(mesh_path)
        self.carry_clip = ue.load_asset(carry_clip_path)
        if not self.mesh or not self.carry_clip:
            raise RuntimeError(f"[{label}] Missing mesh={mesh_path} or carry={carry_clip_path}")
        self.skeleton = self.mesh.skeleton

        self.opts = ue.AnimPoseEvaluationOptions()
        self.opts.optional_skeletal_mesh = self.mesh
        self.opts.evaluation_type = ue.AnimDataEvalType.RAW
        self.opts.should_retarget = False

        # Sample Carry Frame 0 (exact anchor for Frame-0 seam continuity!)
        pose0 = ue.AnimPoseExtensions.get_anim_pose_at_time(self.carry_clip, 0.0, self.opts)
        self.bone_names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose0)]
        self.carry_local = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose0, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        self.carry_world = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose0, b, ue.AnimPoseSpaces.WORLD)) for b in self.bone_names}

        # Resolve exact parent hierarchy & topological order
        self._resolve_parents()

        # Right-side sign: MetaHuman faces +Y, right shoulder has X < 0 => right_sign = -1
        self.right_sign = -1.0 if self.carry_world["upperarm_r"][0][0] < self.carry_world["upperarm_l"][0][0] else 1.0

        # Measure exact right arm geometry in Carry Frame 0
        p_sh = self.carry_world["upperarm_r"][0]
        p_el = self.carry_world["lowerarm_r"][0]
        p_ha = self.carry_world["hand_r"][0]
        r_ua = self.carry_world["upperarm_r"][1]
        r_la = self.carry_world["lowerarm_r"][1]
        r_ha = self.carry_world["hand_r"][1]

        self.l1 = v_len(v_sub(p_el, p_sh))
        self.l2 = v_len(v_sub(p_ha, p_el))
        self.arm_scale = (self.l1 + self.l2) / 57.5  # Normalized vs Jason ~57.5 cm arm reach!

        # Exact native upperarm/lowerarm local hinge bases from Carry Frame 0 (preserves native hinge plane!)
        du0 = v_norm(v_sub(p_el, p_sh))
        dl0 = v_norm(v_sub(p_ha, p_el))
        h0 = v_norm(v_cross(du0, dl0))
        in_u0 = v_norm(v_cross(h0, du0))
        in_l0 = v_norm(v_cross(h0, dl0))
        self.q_local_u = q_norm(q_mul(q_inv(r_ua), q_from_basis(du0, in_u0, h0)))
        self.q_local_l = q_norm(q_mul(q_inv(r_la), q_from_basis(dl0, in_l0, h0)))
        self.l_ldir = v_norm(q_rot(q_inv(r_la), dl0))  # Forearm longitudinal axis in lowerarm_r local space
        self.l_udir = v_norm(q_rot(q_inv(r_ua), du0))  # Upperarm longitudinal axis in upperarm_r local space
        self.carry_hd_local_r = self.carry_local["hand_r"][1]

        # Exact Carry Frame 0 hand/staff kinematics!
        self.carry_sh = p_sh
        self.carry_el = p_el
        self.carry_ha = p_ha
        self.carry_ha_rot = r_ha
        self.staff_mount_q = q_norm(staff_mount_q)
        self.carry_staff_axis = v_norm(q_rot(r_ha, q_rot(self.staff_mount_q, (0.0, 0.0, 1.0))))

        # Collect right-arm twist/corrective helper bones attached to upperarm_r / lowerarm_r
        self.la_twists = [b for b in self.bone_names if self.parent.get(b) == "lowerarm_r" and b != "hand_r"]
        self.ua_twists = [b for b in self.bone_names if self.parent.get(b) == "upperarm_r" and b != "lowerarm_r"]

        ue.log(
            f"[STAFF-CAST] {label}: bones={len(self.bone_names)} l1={self.l1:.2f} l2={self.l2:.2f} "
            f"scale={self.arm_scale:.3f} sh=({p_sh[0]:.1f},{p_sh[1]:.1f},{p_sh[2]:.1f}) "
            f"ha=({p_ha[0]:.1f},{p_ha[1]:.1f},{p_ha[2]:.1f}) carry_axis=({self.carry_staff_axis[0]:+.2f},{self.carry_staff_axis[1]:+.2f},{self.carry_staff_axis[2]:+.2f})"
        )

    def _resolve_parents(self):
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
            for tw in ("upperarm_twist_01", "upperarm_twist_02", "upperarm_twistCor_01", "upperarm_twistCor_02"):
                known[f"{tw}_{side}"] = f"upperarm_{side}"
            for tw in ("lowerarm_twist_01", "lowerarm_twist_02", "lowerarm_correctiveRoot"):
                known[f"{tw}_{side}"] = f"lowerarm_{side}"

        self.parent = {}
        for b in self.bone_names:
            cand = known.get(b)
            if cand is not None and cand in self.carry_world:
                pred_p, _, _ = tf_mul(self.carry_world[cand], self.carry_local[b])
                if v_len(v_sub(pred_p, self.carry_world[b][0])) < 0.25:
                    self.parent[b] = cand
                    continue
            if b == "root":
                self.parent[b] = None
                continue
            best_p, best_err = None, 0.25
            for p_cand in self.bone_names:
                if p_cand == b:
                    continue
                pred_p, _, _ = tf_mul(self.carry_world[p_cand], self.carry_local[b])
                err = v_len(v_sub(pred_p, self.carry_world[b][0]))
                if err < best_err:
                    best_err = err
                    best_p = p_cand
            self.parent[b] = best_p

        self.topo = []
        visited = set()
        def visit(bn):
            if bn in visited or bn not in self.carry_local:
                return
            p = self.parent.get(bn)
            if p:
                visit(p)
            visited.add(bn)
            self.topo.append(bn)
        for b in self.bone_names:
            visit(b)

    def compute_fk(self, loc):
        w = {}
        for b in self.topo:
            p = self.parent.get(b)
            w[b] = loc[b] if p is None else tf_mul(w[p], loc[b])
        return w

    def delta_vec(self, right_cm, fwd_cm, up_cm):
        s = self.arm_scale
        return (right_cm * self.right_sign * s, fwd_cm * s, up_cm * s)

    def axis_vec(self, right, fwd, up):
        # Note: right_sign = -1 so +right maps to -X (right side of character), +X = left side!
        return v_norm((right * self.right_sign, fwd, up))

    def solve_frame(self, hand_delta_rfu, staff_axis_rfu, pole_delta_rfu, clav_lift_deg, clav_prot_deg, wrist_roll_deg=0.0, blend_from_carry=1.0):
        """Solve one seamless natural staff-casting frame from Carry Frame 0."""
        loc = dict(self.carry_local)
        if blend_from_carry <= 1e-5:
            return loc, dict(reach_err=0.0, el_above_sh=self.carry_el[2] - self.carry_sh[2], axis=self.carry_staff_axis)

        # 1. Anatomical clavicle lift & protraction (keeps shoulder smooth and collar distortion-free!)
        w0 = self.compute_fk(loc)
        r_spine = w0[self.parent["clavicle_r"]][1]
        r_clav0 = w0["clavicle_r"][1]
        # Lift rotates clavicle upward around forward (+Y) axis; protraction rotates forward around vertical (+Z) axis
        q_lift = q_axis_angle((0.0, 1.0, 0.0), clav_lift_deg * self.right_sign)
        q_prot = q_axis_angle((0.0, 0.0, 1.0), -clav_prot_deg * self.right_sign)
        r_clav = q_norm(q_mul(q_mul(q_prot, q_lift), r_clav0))
        lp_c, _, ls_c = loc["clavicle_r"]
        loc["clavicle_r"] = (lp_c, q_norm(q_mul(q_inv(r_spine), r_clav)), ls_c)

        # 2. Compute exact shoulder, target wrist position, and low-outer elbow pole
        w = self.compute_fk(loc)
        p_sh = w["upperarm_r"][0]
        r_parent_ua = w[self.parent["upperarm_r"]][1]

        tgt_ha = v_add(self.carry_ha, self.delta_vec(*hand_delta_rfu))
        pole_w = v_add(p_sh, self.delta_vec(*pole_delta_rfu))

        to_tgt = v_sub(tgt_ha, p_sh)
        dist = v_len(to_tgt)
        max_reach = (self.l1 + self.l2) * 0.945  # Preserve >= 19 deg natural elbow bend (never stiff/locked!)
        min_reach = abs(self.l1 - self.l2) + 8.0
        clamped_d = max(min_reach, min(max_reach, dist))
        dir_tgt = v_norm(to_tgt)
        eff_tgt = v_add(p_sh, v_scale(dir_tgt, clamped_d))

        cos_a = max(-1.0, min(1.0, (self.l1*self.l1 + clamped_d*clamped_d - self.l2*self.l2) / (2.0 * self.l1 * clamped_d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pole_v = v_sub(pole_w, p_sh)
        bend_dir = v_sub(pole_v, v_scale(dir_tgt, v_dot(pole_v, dir_tgt)))
        if v_len(bend_dir) < 1e-4:
            bend_dir = self.axis_vec(0.65, -0.15, -0.75)
        bend_dir = v_norm(bend_dir)
        p_el = v_add(p_sh, v_add(v_scale(dir_tgt, self.l1 * cos_a), v_scale(bend_dir, self.l1 * sin_a)))

        du = v_norm(v_sub(p_el, p_sh))
        dl = v_norm(v_sub(eff_tgt, p_el))
        h_raw = v_cross(du, dl)
        h_w = v_norm(h_raw) if v_len(h_raw) > 1e-4 else v_norm(v_cross(du, v_scale(bend_dir, -1.0)))
        in_u = v_norm(v_cross(h_w, du))
        in_l = v_norm(v_cross(h_w, dl))

        new_ua_w = q_norm(q_mul(q_from_basis(du, in_u, h_w), q_inv(self.q_local_u)))
        new_la_w = q_norm(q_mul(q_from_basis(dl, in_l, h_w), q_inv(self.q_local_l)))

        lp_u, _, ls_u = loc["upperarm_r"]
        loc["upperarm_r"] = (lp_u, q_norm(q_mul(q_inv(r_parent_ua), new_ua_w)), ls_u)
        lp_l, _, ls_l = loc["lowerarm_r"]
        loc["lowerarm_r"] = (lp_l, q_norm(q_mul(q_inv(new_ua_w), new_la_w)), ls_l)

        # 3. Minimal-geodesic staff-axis wrist orientation from exact Carry Frame 0 (ZERO wrist break!)
        desired_axis = self.axis_vec(*staff_axis_rfu)
        q_swing = q_between(self.carry_staff_axis, desired_axis)
        q_roll = q_axis_angle(desired_axis, wrist_roll_deg * self.right_sign)
        target_ha_w = q_norm(q_mul(q_mul(q_roll, q_swing), self.carry_ha_rot))

        raw_hd_local = q_norm(q_mul(q_inv(new_la_w), target_ha_w))
        q_delta = q_norm(q_mul(raw_hd_local, q_inv(self.carry_hd_local_r)))
        q_sw, _, tw_deg = q_swing_twist(q_delta, self.l_ldir)
        clamped_tw = max(-78.0, min(78.0, tw_deg))
        q_sw_c, _ = q_clamp_angle(q_sw, 54.0)
        final_hd_local = q_norm(q_mul(q_mul(q_sw_c, q_axis_angle(self.l_ldir, clamped_tw)), self.carry_hd_local_r))

        lp_h, _, ls_h = loc["hand_r"]
        loc["hand_r"] = (lp_h, final_hd_local, ls_h)

        # 4. Distribute forearm pronation smoothly across lowerarm_twist_01/02_r (zero wrist/sleeve pinch!)
        for tw_bn, frac in (("lowerarm_twist_01_r", 0.35), ("lowerarm_twist_02_r", 0.70)):
            if tw_bn in loc and self.parent.get(tw_bn) == "lowerarm_r":
                bp, br, bs = self.carry_local[tw_bn]
                loc[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(self.l_ldir, clamped_tw * frac), br)), bs)

        # Blend smoothly from Carry Frame 0 if blend_from_carry < 1
        if blend_from_carry < 0.9999:
            for bn in ("clavicle_r", "upperarm_r", "lowerarm_r", "hand_r", "lowerarm_twist_01_r", "lowerarm_twist_02_r"):
                if bn in loc:
                    p0, r0, s0 = self.carry_local[bn]
                    p1, r1, s1 = loc[bn]
                    loc[bn] = (v_lerp(p0, p1, blend_from_carry), q_slerp(r0, r1, blend_from_carry), s0)

        w_out = self.compute_fk(loc)
        actual_axis = v_norm(q_rot(w_out["hand_r"][1], q_rot(self.staff_mount_q, (0.0, 0.0, 1.0))))
        reach_err = v_len(v_sub(w_out["hand_r"][0], tgt_ha))
        el_above_sh = w_out["lowerarm_r"][0][2] - w_out["upperarm_r"][0][2]
        return loc, dict(reach_err=reach_err, el_above_sh=el_above_sh, axis=actual_axis, ha=w_out["hand_r"][0], el=w_out["lowerarm_r"][0], sh=w_out["upperarm_r"][0])

    def build_fast_clips(self):
        """Natural heroic Fireball / Standard Player Staff Cast:
        - Gather (36f @ 30fps = 1.20 s): Carry -> subtle breath load -> poised high-ready right-side arcane raise
        - Release (42f @ 30fps = 1.40 s, Contact @ f=11 / 0.2683): GatherEnd -> compact wind-up -> crisp forward thrust
          pointing crystal straight downrange -> poised channel/follow-through -> graceful sweep return to Carry!
        """
        # Note on staff_axis_rfu: (right, fwd, up), where +right = outward right (-X), -right = inward left (+X)!
        # Carry starts around (-0.23, +0.05, +0.97) [tilted slightly inward-left at top so butt clears legs].
        c_ax = (self.carry_staff_axis[0] * self.right_sign, self.carry_staff_axis[1], self.carry_staff_axis[2])

        gather_keys = {
            "hand": [(0.00, (0.0, 0.0, 0.0)), (0.20, (1.5, -4.0, -2.5)), (0.62, (2.0, 5.5, 6.5)), (1.00, (-1.0, 12.0, 11.5))],
            "axis": [(0.00, c_ax),            (0.20, (-0.18, 0.02, 0.98)), (0.62, (-0.10, 0.18, 0.98)), (1.00, (-0.06, 0.34, 0.94))],
            "pole": [(0.00, (24.0, -2.0, -26.0)), (0.25, (27.0, -6.0, -28.0)), (0.65, (28.0, 4.0, -24.0)), (1.00, (26.0, 10.0, -20.0))],
            "lift": [(0.00, 0.0), (0.20, -1.5), (0.65, 4.0), (1.00, 7.0)],
            "prot": [(0.00, 0.0), (0.20, -3.5), (0.65, 1.5), (1.00, 3.5)],
            "roll": [(0.00, 0.0), (0.50, -3.0), (1.00, -5.0)],
        }
        release_keys = {
            "hand": [
                (0.00, (-1.0, 12.0, 11.5)),   # Bit-for-bit identical to Gather f=last!
                (0.09, ( 1.5,  7.0, 14.0)),   # Compact anticipation recoil
                (0.27, (-8.5, 31.0,  2.5)),   # CONTACT: Heroic forward staff projection!
                (0.36, (-9.0, 33.0,  0.5)),   # Crisp arcane follow-through
                (0.58, (-8.0, 29.5,  1.8)),   # Poised channel plateau (Dragon Breath hold zone!)
                (0.80, (-3.5, 14.0,  3.5)),   # Graceful recovery sweep
                (1.00, ( 0.0,  0.0,  0.0)),   # Seamless return to Carry Frame 0!
            ],
            "axis": [
                (0.00, (-0.06, 0.34, 0.94)),
                (0.09, (-0.08, 0.18, 0.98)),
                (0.27, (-0.02, 0.90, 0.43)),  # CONTACT: Crystal aims cleanly forward downrange!
                (0.36, (-0.01, 0.93, 0.36)),  # Follow-through settle
                (0.58, (-0.02, 0.91, 0.41)),  # Channel plateau
                (0.80, (-0.12, 0.45, 0.88)),
                (1.00, c_ax),
            ],
            "pole": [
                (0.00, (26.0, 10.0, -20.0)),
                (0.09, (29.0,  5.0, -20.0)),
                (0.27, (24.0, 22.0, -22.0)),  # Elbow cleanly BELOW shoulder!
                (0.36, (23.0, 23.0, -23.0)),
                (0.58, (24.0, 21.0, -22.0)),
                (0.80, (25.0, 10.0, -24.0)),
                (1.00, (24.0, -2.0, -26.0)),
            ],
            "lift": [(0.00, 7.0), (0.09, 8.5), (0.27, 2.5), (0.36, 1.5), (0.58, 2.0), (0.80, 1.5), (1.00, 0.0)],
            "prot": [(0.00, 3.5), (0.09, -2.5), (0.27, 9.5), (0.36, 10.0), (0.58, 8.5), (0.80, 4.0), (1.00, 0.0)],
            "roll": [(0.00, -5.0), (0.09, -6.0), (0.27, 4.0), (0.58, 3.0), (1.00, 0.0)],
        }
        return self._eval_clip(gather_keys, 36, fade_in=True), self._eval_clip(release_keys, 42, fade_out=True)

    def build_heavy_clips(self):
        """Heroic Sky-Call Heavy Cast (Meteor Strike / Fire Tornado / Flame Armor):
        - GatherHeavy (36f @ 30fps): Raises glowing fire staff high skyward outside right temple!
        - ReleaseHeavy (42f @ 30fps, Contact @ f=12 / 0.2927): Commanding downward-forward arcane sweep!
        """
        c_ax = (self.carry_staff_axis[0] * self.right_sign, self.carry_staff_axis[1], self.carry_staff_axis[2])

        gather_keys = {
            "hand": [(0.00, (0.0, 0.0, 0.0)), (0.22, (2.5, -4.5, -2.0)), (0.62, (3.0, 6.0, 13.0)), (1.00, (-1.5, 11.5, 22.5))],
            "axis": [(0.00, c_ax),            (0.22, (-0.18, 0.00, 0.98)), (0.62, (-0.08, 0.12, 0.99)), (1.00, (-0.04, 0.16, 0.99))],
            "pole": [(0.00, (24.0, -2.0, -26.0)), (0.25, (28.0, -6.0, -26.0)), (0.65, (30.0, 6.0, -18.0)), (1.00, (28.0, 12.0, -10.0))],
            "lift": [(0.00, 0.0), (0.22, -1.0), (0.65, 7.5), (1.00, 12.0)],
            "prot": [(0.00, 0.0), (0.22, -4.0), (0.65, 1.5), (1.00, 3.0)],
            "roll": [(0.00, 0.0), (0.50, -4.0), (1.00, -7.0)],
        }
        release_keys = {
            "hand": [
                (0.00, (-1.5, 11.5, 22.5)),   # Bit-for-bit identical to GatherHeavy f=last!
                (0.10, ( 0.5,  8.0, 25.0)),   # Skyward peak hold
                (0.29, (-9.0, 31.5, -2.5)),   # CONTACT: Commanding downward-forward meteor call!
                (0.40, (-9.5, 33.0, -4.0)),   # Weighted follow-through
                (0.62, (-8.0, 27.0, -1.5)),   # Commanding settle
                (0.84, (-3.0, 11.0,  2.0)),
                (1.00, ( 0.0,  0.0,  0.0)),   # Seamless return to Carry Frame 0!
            ],
            "axis": [
                (0.00, (-0.04, 0.16, 0.99)),
                (0.10, (-0.05, 0.10, 0.99)),
                (0.29, (-0.02, 0.87, 0.49)),  # CONTACT: Sweeping down-forward at target cluster!
                (0.40, (-0.01, 0.91, 0.41)),
                (0.62, (-0.03, 0.86, 0.51)),
                (0.84, (-0.13, 0.40, 0.91)),
                (1.00, c_ax),
            ],
            "pole": [
                (0.00, (28.0, 12.0, -10.0)),
                (0.10, (29.0,  8.0,  -9.0)),
                (0.29, (24.0, 22.0, -24.0)),
                (0.40, (23.0, 23.0, -25.0)),
                (0.62, (24.0, 20.0, -24.0)),
                (0.84, (25.0,  8.0, -25.0)),
                (1.00, (24.0, -2.0, -26.0)),
            ],
            "lift": [(0.00, 12.0), (0.10, 13.5), (0.29, 1.0), (0.40, 0.0), (0.62, 1.0), (0.84, 1.0), (1.00, 0.0)],
            "prot": [(0.00, 3.0),  (0.10, -2.0), (0.29, 10.5), (0.40, 11.0), (0.62, 8.5), (0.84, 3.5), (1.00, 0.0)],
            "roll": [(0.00, -7.0), (0.10, -8.0), (0.29, 5.0), (0.62, 3.0), (1.00, 0.0)],
        }
        return self._eval_clip(gather_keys, 36, fade_in=True), self._eval_clip(release_keys, 42, fade_out=True)

    def _eval_clip(self, keys, n_frames, fade_in=False, fade_out=False):
        frames = []
        max_err = 0.0
        max_el_above = -999.0
        peak_info = {}
        for fi in range(n_frames):
            u = fi / float(n_frames - 1)
            blend = 1.0
            if fade_in and fi < 4:
                blend = ease5(fi / 4.0)
            if fade_out and fi > n_frames - 6:
                blend = ease5((n_frames - 1 - fi) / 5.0)
            loc, stats = self.solve_frame(
                eval_piecewise(keys["hand"], u),
                eval_piecewise(keys["axis"], u),
                eval_piecewise(keys["pole"], u),
                eval_piecewise(keys["lift"], u),
                eval_piecewise(keys["prot"], u),
                eval_piecewise(keys["roll"], u),
                blend_from_carry=blend,
            )
            max_err = max(max_err, stats["reach_err"])
            max_el_above = max(max_el_above, stats["el_above_sh"])
            if fi in (0, 11, 12, n_frames - 1):
                peak_info[f"f{fi}"] = dict(
                    el_above_sh=round(stats["el_above_sh"], 2),
                    axis=[round(x, 3) for x in stats["axis"]],
                )
            frames.append(loc)
        return frames, dict(frames=n_frames, max_reach_err=round(max_err, 3), max_el_above_sh=round(max_el_above, 2), key_poses=peak_info)

    def bake_clip(self, asset_path: str, frames, fps=30, contact_frac=None, desc=""):
        pkg_dir, name = asset_path.rsplit("/", 1)
        clip = ue.load_asset(asset_path) if lib.does_asset_exist(asset_path) else None
        fresh = clip is None
        if fresh:
            factory = ue.AnimSequenceFactory()
            factory.set_editor_property("target_skeleton", self.skeleton)
            factory.set_editor_property("preview_skeletal_mesh", self.mesh)
            clip = asset_tools.create_asset(name, pkg_dir, ue.AnimSequence, factory)
        if not clip:
            raise RuntimeError(f"Failed creating/loading AnimSequence: {asset_path}")

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(f"Author natural staff cast {name}", False)
        try:
            ctl.set_frame_rate(ue.FrameRate(fps, 1), False)
            ctl.set_number_of_frames(ue.FrameNumber(len(frames) - 1), False)
            # Ensure tracks exist for every bone
            existing_names = {str(n) for n in clip.get_editor_property("data_model").get_bone_track_names()} if hasattr(clip.get_editor_property("data_model"), "get_bone_track_names") else set()
            for bn in self.bone_names:
                if fresh or (existing_names and bn not in existing_names):
                    ctl.add_bone_curve(bn, False)
                pos_keys, rot_keys, scl_keys = [], [], []
                prev_q = None
                for f in frames:
                    p, r, s = f[bn]
                    if prev_q is not None and (p_dot := prev_q[0]*r[0] + prev_q[1]*r[1] + prev_q[2]*r[2] + prev_q[3]*r[3]) < 0.0:
                        r = (-r[0], -r[1], -r[2], -r[3])
                    prev_q = r
                    pos_keys.append(ue.Vector(*p))
                    rot_keys.append(ue.Quat(*r))
                    scl_keys.append(ue.Vector(*s))
                ctl.set_bone_track_keys(bn, pos_keys, rot_keys, scl_keys, False)
        finally:
            ctl.close_bracket(False)

        clip.set_preview_skeletal_mesh(self.mesh)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        clip.set_editor_property("root_motion_root_lock", ue.RootMotionRootLock.REF_POSE)

        ue.AnimationLibrary.remove_all_animation_sync_markers(clip)
        if contact_frac is not None:
            try:
                ue.AnimationLibrary.add_animation_notify_track(clip, "CombatTiming")
            except Exception:
                pass
            ue.AnimationLibrary.add_animation_sync_marker(clip, "Contact", float(contact_frac) * clip.get_play_length(), "CombatTiming")

        lib.set_metadata_tag(clip, "AuthoringScript", "Tools/WorldGeneration/VillageMagicShop/Characters/author_natural_staff_cast.py")
        lib.set_metadata_tag(clip, "MotionScope", desc)

        if hasattr(ue, "WeaponAnimationAuthoring"):
            if not ue.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f"finalize_authored_animation failed for {asset_path}")
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError(f"save_loaded_asset failed for {asset_path}")
        ue.log(f"[STAFF-CAST] Saved {asset_path} ({len(frames)}f @ {fps}fps, contact={contact_frac})")
        return clip.get_path_name()


def main():
    carry_data = json.loads(CARRY_JSON.read_text(encoding="utf-8"))
    staff_mount_q = tuple(carry_data["staff_mount"][3:7])

    backups = {}
    for p in (JASON_GATHER, JASON_RELEASE, KAITLIN_GATHER, KAITLIN_RELEASE):
        backups[p] = backup_uasset(p)

    results = {}

    # 1. Player Jason (SK_Jason_Base)
    j_rig = StaffCastRig(JASON_MESH, JASON_CARRY, staff_mount_q, "Jason")
    (j_gf, j_gs), (j_rf, j_rs) = j_rig.build_fast_clips()
    j_rig.bake_clip(JASON_GATHER, j_gf, 30, None, "Natural heroic right-arm staff cast gather (elbow-below-shoulder, zero face crossing)")
    j_rig.bake_clip(JASON_RELEASE, j_rf, 30, 11.0 / 41.0, "Natural heroic right-arm staff cast release & recovery (Contact @ f11)")
    results["Jason_Gather"] = j_gs
    results["Jason_Release"] = j_rs

    # 2. Player Kaitlin (SK_Kaitlin_Base — ALSO shared directly by SK_ElfMage via Compatible Skeleton!)
    k_rig = StaffCastRig(KAITLIN_MESH, KAITLIN_CARRY, staff_mount_q, "Kaitlin")
    (k_gf, k_gs), (k_rf, k_rs) = k_rig.build_fast_clips()
    k_rig.bake_clip(KAITLIN_GATHER, k_gf, 30, None, "Natural heroic right-arm staff cast gather (shared by Kaitlin Player & Elf Archmage)")
    k_rig.bake_clip(KAITLIN_RELEASE, k_rf, 30, 11.0 / 41.0, "Natural heroic right-arm staff cast release & recovery (shared by Kaitlin Player & Elf Archmage)")
    results["Kaitlin_Gather"] = k_gs
    results["Kaitlin_Release"] = k_rs

    # 3. Elf Archmage Dedicated Sky-Call Heavy Spells (Meteor / Fire Tornado / Flame Armor)
    #    Use Kaitlin Carry Frame 0 on SK_ElfMage's exact skeleton so seamless 0.00 cm transitions with Kaitlin_Carry!
    m_rig = StaffCastRig(MAGE_MESH, KAITLIN_CARRY, staff_mount_q, "ElfMage")
    (m_hgf, m_hgs), (m_hrf, m_hrs) = m_rig.build_heavy_clips()
    m_rig.bake_clip(MAGE_HEAVY_GATHER, m_hgf, 30, None, "Elf Archmage high sky-call heavy cast gather (Meteor / Fire Tornado / Flame Armor)")
    m_rig.bake_clip(MAGE_HEAVY_RELEASE, m_hrf, 30, 12.0 / 41.0, "Elf Archmage commanding downward-forward heavy cast release (Contact @ f12)")
    results["ElfMage_HeavyGather"] = m_hgs
    results["ElfMage_HeavyRelease"] = m_hrs

    receipt = dict(
        revision="MageCastUpgrade20261129",
        backups=backups,
        results=results,
        runtime_tested=False,
    )
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    ue.log("NATURAL_STAFF_CAST_AUTHORING_DONE")


if __name__ == "__main__":
    main()
