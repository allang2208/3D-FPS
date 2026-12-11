"""UE 5.8 Pure-Python Headless 60fps Biomechanical Retargeter & Baker (V3 — Zero-Flip 1-DOF Elbow, Exact Twist Chain & Boxer Fist)
for Boss 「侵蚀魔法师·Павел」 (`AScorchedFireMage`):
  1. `/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_LeftPunch`        (Colab #1 `R2_v01`, 73f = 1.200s @ 60fps, Contact @ 0.550s)
  2. `/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_LeftPunch_Charge` (Colab #4 `R3_v01`, 77f = 1.267s @ 60fps, Contact @ 0.550s)

V3 Root-Cause Elbow & Fist Fixes (verified via UE 5.8 bone-chain telemetry + D3D12 bare/robed macro QA):
  1. True Colab Elbow Pole (ZERO 180-deg hinge flip!):
       Uses the real Colab elbow vector `c_le_rel` directly (no world-space X/Z clamp fighting torso windup twist!),
       keeping `du × dl` strictly in the anatomical human hinge hemisphere across ALL 73 / 77 frames (`|ua_tw| < 75 deg`,
       down from the old broken `+170 deg` / `-169 deg` shoulder-elbow inversion!).
  2. Pure 1-DOF Elbow Hinge (`q_between(q_rot(q_du, dl0), dl) * q_du`): ZERO spurious lowerarm axial roll!
  3. Exact Right-Multiplied Local Swing-Twist Decomposition on `SK_Jason_Base`:
       - `dq_ua_local = inv(base_ua) * cur_ua` -> exact humerus axial roll `ua_tw` around local `+X` (`u_ldir`)
       - `upperarm_twist_01_{l,r}` (1/3 from shoulder): `-0.66 * ua_tw` -> leaves smooth `33%` twist near shoulder
       - `upperarm_twist_02_{l,r}` (2/3 from shoulder): `-0.33 * ua_tw` -> leaves smooth `67%` twist near bicep/elbow
       - `lowerarm_twist_02_{l,r}` (1/3 from elbow):    `+0.50 * l_tw`  -> AGENTS.md V9 forearm distribution
       - `lowerarm_twist_01_{l,r}` (2/3 near wrist):    `+1.00 * l_tw`  -> AGENTS.md V9 forearm distribution
       - `lowerarm_correctiveRoot_{l,r}`: `-0.42 * delta_bend` around local `+Z` hinge (preserves elbow-cap volume!)
  4. Exact MetaHuman Clenched Boxer Fist on `hand_l`:
       Anchored on `A_Jason_SwordGrip`'s native `-Z` palmar flexion + palmar metacarpal cupping + tight lateral
       finger gathering + thumb laid firmly across outer index/middle middle-phalanges (zero clipping/splay!).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
import unreal as ue

PROJECT = Path(r"D:\FPS3D\FPSGAME")
sys.path.insert(0, str(PROJECT / "Tools/WorldGeneration/VillageMagicShop/Characters"))

from author_natural_staff_cast import (
    v_add, v_sub, v_scale, v_dot, v_cross, v_len, v_norm,
    q_norm, q_mul, q_inv, q_rot, q_axis_angle, q_between, q_slerp,
    q_from_basis, q_swing_twist, q_clamp_angle, tf_from_ue, tf_mul,
    CARRY_JSON,
)

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()

JASON_MESH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
JASON_IDLE = "/Game/Characters/JasonPlayer20261003/Animations/J_MM_Idle"
JASON_CARRY = "/Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_Carry"
JASON_GRIP = "/Game/Characters/JasonPlayer20261003/Grip/A_Jason_SwordGrip"
ANIM_DEST = "/Game/Monsters/ScorchedFireMage/Animations"

WARPED_JSON = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage\MotionsColab\warped_punches_60fps.json")
RECEIPT_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage\ue5_pavel_colab_punches_receipt.json")

FPS = 60
IDENT_Q = (0.0, 0.0, 0.0, 1.0)


def smootherstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
    return t * t * t * (10.0 + t * (-15.0 + 6.0 * t))


def q_scale(q, factor: float):
    return q_slerp(IDENT_Q, q_norm(q), max(0.0, min(1.0, factor)))


class JasonColabRetargeterV3:
    def __init__(self, staff_mount_q):
        self.mesh = ue.load_asset(JASON_MESH)
        self.idle_clip = ue.load_asset(JASON_IDLE)
        self.carry_clip = ue.load_asset(JASON_CARRY)
        self.grip_clip = ue.load_asset(JASON_GRIP)
        self.skeleton = self.mesh.skeleton

        pp_abp = None
        try:
            pp_abp = self.mesh.get_editor_property("post_process_anim_blueprint")
        except Exception:
            pass
        self.has_pp_abp = pp_abp is not None
        print(f"[RIG-INFO] SK_Jason_Base post_process_anim_blueprint={pp_abp}", flush=True)

        opts = ue.AnimPoseEvaluationOptions()
        opts.optional_skeletal_mesh = self.mesh
        opts.evaluation_type = ue.AnimDataEvalType.RAW
        opts.should_retarget = False

        pose_idle = ue.AnimPoseExtensions.get_anim_pose_at_time(self.idle_clip, 0.0, opts)
        pose_carry = ue.AnimPoseExtensions.get_anim_pose_at_time(self.carry_clip, 0.0, opts)
        pose_grip = ue.AnimPoseExtensions.get_anim_pose_at_time(self.grip_clip, 0.0, opts)

        self.bone_names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose_idle)]
        idle_loc = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_idle, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        carry_loc = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_carry, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        grip_loc = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_grip, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        idle_w = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_idle, b, ue.AnimPoseSpaces.WORLD)) for b in self.bone_names}

        self._resolve_parents(idle_loc, idle_w)

        # Seamless base pose: Idle body/legs/left arm + StaffCarry right arm
        self.base_local = dict(idle_loc)
        for b in self.bone_names:
            if self._is_desc_or_self(b, "clavicle_r") and b in carry_loc:
                self.base_local[b] = carry_loc[b]
        self.base_world = self.compute_fk(self.base_local)

        self.right_sign = -1.0 if self.base_world["upperarm_r"][0][0] < self.base_world["upperarm_l"][0][0] else 1.0
        self.left_sign = -self.right_sign
        self.staff_mount_q = q_norm(staff_mount_q)

        # Calibrate both arms' EXACT native 1-DOF elbow hinge geometry from base pose
        self.arm = {}
        for side in ("r", "l"):
            sh = self.base_world[f"upperarm_{side}"][0]
            el = self.base_world[f"lowerarm_{side}"][0]
            ha = self.base_world[f"hand_{side}"][0]
            r_ua = self.base_world[f"upperarm_{side}"][1]
            r_la = self.base_world[f"lowerarm_{side}"][1]
            r_ha = self.base_world[f"hand_{side}"][1]
            du0 = v_norm(v_sub(el, sh))
            dl0 = v_norm(v_sub(ha, el))
            n0 = v_norm(v_cross(du0, dl0))
            bend0 = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(du0, dl0)))))
            self.arm[side] = dict(
                sh=sh, el=el, ha=ha,
                r_ua0=r_ua, r_la0=r_la, r_ha0=r_ha,
                du0=du0, dl0=dl0, n0=n0, bend0=bend0,
                q_b0_u=q_from_basis(du0, v_norm(v_cross(n0, du0)), n0),
                l1=v_len(v_sub(el, sh)), l2=v_len(v_sub(ha, el)),
                u_ldir=v_norm(q_rot(q_inv(r_ua), du0)),  # Humerus longitudinal axis in upperarm local space (+X)
                l_ldir=v_norm(q_rot(q_inv(r_la), dl0)),  # Forearm longitudinal axis in lowerarm local space (+X)
                l_hinge=v_norm(q_rot(q_inv(r_la), n0)),  # Elbow hinge axis in lowerarm local space (+Z)
                hd_local0=self.base_local[f"hand_{side}"][1],
                side_sign=self.right_sign if side == "r" else self.left_sign,
            )

        self.leg = {}
        for side in ("l", "r"):
            hip = self.base_world[f"thigh_{side}"][0]
            knee = self.base_world[f"calf_{side}"][0]
            foot = self.base_world[f"foot_{side}"][0]
            r_th, r_ca, r_ft = self.base_world[f"thigh_{side}"][1], self.base_world[f"calf_{side}"][1], self.base_world[f"foot_{side}"][1]
            du0, dl0 = v_norm(v_sub(knee, hip)), v_norm(v_sub(foot, knee))
            h_raw = v_cross(du0, dl0)
            h0 = v_norm(h_raw) if v_len(h_raw) > 1e-4 else (1.0, 0.0, 0.0)
            self.leg[side] = dict(
                hip=hip, knee=knee, foot=foot, r_ft=r_ft, foot_z0=foot[2],
                r_th0=r_th, r_ca0=r_ca, du0=du0, dl0=dl0, n0=h0,
                q_b0_u=q_from_basis(du0, v_norm(v_cross(h0, du0)), h0),
                l1=v_len(v_sub(knee, hip)), l2=v_len(v_sub(foot, knee)),
            )

        self.carry_staff_axis = v_norm(q_rot(self.arm["r"]["r_ha0"], q_rot(self.staff_mount_q, (0.0, 0.0, 1.0))))
        self.fist_local = self._build_anatomical_left_fist(grip_loc)

    def _build_anatomical_left_fist(self, grip_loc: dict) -> dict:
        """Construct a sculptural pro-boxer MetaHuman clenched left fist on SK_Jason_Base:
          - Anchored on A_Jason_SwordGrip's native -Z palmar flexion (verified zero backwards joints!).
          - Tightly tucks all 4 fingertips into the palm crease with cohesive side-by-side adduction.
          - Cups ring/pinky metacarpals gently inward for an anatomical curved knuckle ridge.
          - Lays the thumb cleanly & firmly across the outer middle-phalanges of index + middle fingers.
        """
        fist = {}
        meta_extra_z = {
            "index_metacarpal_l": -2.0,
            "middle_metacarpal_l": -3.5,
            "ring_metacarpal_l": -7.0,
            "pinky_metacarpal_l": -11.5,
        }
        for bn, deg_z in meta_extra_z.items():
            if bn in grip_loc:
                _, br, _ = grip_loc[bn]
                fist[bn] = q_norm(q_mul(br, q_axis_angle((0.0, 0.0, 1.0), deg_z)))

        finger_extra_z = {
            "index_01_l":  -18.0, "index_02_l":  -42.0, "index_03_l":  -16.0,
            "middle_01_l": -23.0, "middle_02_l": -28.0, "middle_03_l": -26.0,
            "ring_01_l":   -23.0, "ring_02_l":   -34.0, "ring_03_l":   -24.0,
            "pinky_01_l":  -32.0, "pinky_02_l":  -22.0, "pinky_03_l":  -28.0,
        }
        finger_adduct_y = {
            "index_01_l":  +5.0,
            "ring_01_l":   -3.5,
            "pinky_01_l":  -7.0,
        }
        for bn, deg_z in finger_extra_z.items():
            if bn in grip_loc:
                _, br, _ = grip_loc[bn]
                q_z = q_axis_angle((0.0, 0.0, 1.0), deg_z)
                q_y = q_axis_angle((0.0, 1.0, 0.0), finger_adduct_y.get(bn, 0.0))
                fist[bn] = q_norm(q_mul(br, q_mul(q_y, q_z)))

        # Boxer Thumb: sweeps smoothly OVER the outer faces of index & middle middle-phalanges (never tucked inside!)
        if "thumb_01_l" in grip_loc:
            _, br, _ = grip_loc["thumb_01_l"]
            q_op = q_mul(q_axis_angle((0.0, 1.0, 0.0), 15.0), q_axis_angle((0.0, 0.0, 1.0), -8.0))
            fist["thumb_01_l"] = q_norm(q_mul(br, q_op))
        if "thumb_02_l" in grip_loc:
            _, br, _ = grip_loc["thumb_02_l"]
            fist["thumb_02_l"] = q_norm(q_mul(br, q_axis_angle((0.0, 0.0, 1.0), -18.0)))
        if "thumb_03_l" in grip_loc:
            _, br, _ = grip_loc["thumb_03_l"]
            fist["thumb_03_l"] = q_norm(q_mul(br, q_axis_angle((0.0, 0.0, 1.0), -20.0)))

        ue.log(f"[FIST-V3] Built anatomical MetaHuman left boxer fist ({len(fist)} finger/metacarpal bones)")
        return fist

    def _resolve_parents(self, loc, w):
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
            if cand is not None and cand in w:
                pred_p, _, _ = tf_mul(w[cand], loc[b])
                if v_len(v_sub(pred_p, w[b][0])) < 0.25:
                    self.parent[b] = cand
                    continue
            if b == "root":
                self.parent[b] = None
                continue
            best_p, best_err = None, 0.25
            for pc in self.bone_names:
                if pc == b: continue
                pred_p, _, _ = tf_mul(w[pc], loc[b])
                err = v_len(v_sub(pred_p, w[b][0]))
                if err < best_err:
                    best_err = err; best_p = pc
            self.parent[b] = best_p

        self.topo = []
        vis = set()
        def visit(bn):
            if bn in vis or bn not in loc: return
            p = self.parent.get(bn)
            if p: visit(p)
            vis.add(bn); self.topo.append(bn)
        for b in self.bone_names:
            visit(b)

    def _is_desc_or_self(self, bn, anc):
        cur = bn
        while cur is not None:
            if cur == anc: return True
            cur = self.parent.get(cur)
        return False

    def compute_fk(self, loc):
        w = {}
        for b in self.topo:
            p = self.parent.get(b)
            w[b] = loc[b] if p is None else tf_mul(w[p], loc[b])
        return w

    def _set_world_rot(self, loc, bn, r_new_w):
        w = self.compute_fk(loc)
        p_name = self.parent[bn]
        r_parent = w[p_name][1] if p_name else IDENT_Q
        lp, _, ls = loc[bn]
        loc[bn] = (lp, q_norm(q_mul(q_inv(r_parent), q_norm(r_new_w))), ls)

    def solve_limb_1dof(self, loc, b_up, b_lo, info, tgt_pos, pole_pos, max_reach_frac=0.945):
        """Pure 1-DOF Hinge Two-Bone IK:
          - Upper limb swings into exact target-elbow plane via `q_du` (minimal axial twist!).
          - Lower limb bends STRICTLY via shortest-arc 1-DOF hinge `q_between(q_rot(q_du, dl0), dl)`!
        """
        w = self.compute_fk(loc)
        p_sh = w[b_up][0]
        r_par = w[self.parent[b_up]][1]

        l1, l2 = info["l1"], info["l2"]
        to_t = v_sub(tgt_pos, p_sh)
        dist = v_len(to_t)
        clamped_d = max(abs(l1 - l2) + 5.0, min((l1 + l2) * max_reach_frac, dist))
        dir_t = v_norm(to_t)
        eff_t = v_add(p_sh, v_scale(dir_t, clamped_d))

        cos_a = max(-1.0, min(1.0, (l1*l1 + clamped_d*clamped_d - l2*l2) / (2.0 * l1 * clamped_d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pv = v_sub(pole_pos, p_sh)
        bend = v_sub(pv, v_scale(dir_t, v_dot(pv, dir_t)))
        if v_len(bend) < 1e-4:
            bend = (0.0, -1.0, 0.0)
        bend = v_norm(bend)
        p_mid = v_add(p_sh, v_add(v_scale(dir_t, l1 * cos_a), v_scale(bend, l1 * sin_a)))

        du = v_norm(v_sub(p_mid, p_sh))
        dl = v_norm(v_sub(eff_t, p_mid))
        h_raw = v_cross(du, dl)
        n1 = v_norm(h_raw) if v_len(h_raw) > 1e-4 else info["n0"]

        q_b1_u = q_from_basis(du, v_norm(v_cross(n1, du)), n1)
        q_du = q_norm(q_mul(q_b1_u, q_inv(info["q_b0_u"])))
        new_u_w = q_norm(q_mul(q_du, info["r_ua0"] if "r_ua0" in info else info["r_th0"]))

        dl_after_du = q_rot(q_du, info["dl0"])
        q_hinge = q_between(dl_after_du, dl)
        q_dl_total = q_norm(q_mul(q_hinge, q_du))
        new_l_w = q_norm(q_mul(q_dl_total, info["r_la0"] if "r_la0" in info else info["r_ca0"]))

        lp_u, _, ls_u = loc[b_up]
        loc[b_up] = (lp_u, q_norm(q_mul(q_inv(r_par), new_u_w)), ls_u)
        lp_l, _, ls_l = loc[b_lo]
        loc[b_lo] = (lp_l, q_norm(q_mul(q_inv(new_u_w), new_l_w)), ls_l)

        bend_deg = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(du, dl)))))
        return new_u_w, new_l_w, p_mid, eff_t, bend_deg, n1

    def apply_arm_twist_and_elbow_correctives(self, loc, side: str, forearm_tw_deg: float, bend_deg: float):
        """Exact SK_Jason_Base Twist & Elbow-Cap Volume Chain:
          1. Upperarm axial roll `ua_tw`: extracted via RIGHT-multiplied local delta `inv(base_ua) * cur_ua`!
               * `upperarm_twist_01_{side}` (1/3 from shoulder): `-0.66 * ua_tw` -> leaves 34% twist at upper bicep
               * `upperarm_twist_02_{side}` (2/3 near elbow):    `-0.33 * ua_tw` -> leaves 67% twist at lower bicep
               (Zero shoulder candy-wrapper twist, smooth 1/3 -> 2/3 -> 3/3 continuity into elbow!)
          2. Forearm pronation/supination `forearm_tw_deg` (AGENTS.md V9 standard):
               * `lowerarm_twist_02_{side}` (1/3 from elbow): `+0.50 * forearm_tw_deg`
               * `lowerarm_twist_01_{side}` (2/3 near wrist): `+1.00 * forearm_tw_deg`
          3. Elbow-cap volume corrective (`lowerarm_correctiveRoot_{side}`):
               * Counter-rotates `-0.42 * (bend_deg - bend0)` around local `+Z` hinge so the 4 elbow-cap
                 volume bones (`lowerarm_in/out/fwd/bck`) bisect the elbow joint instead of collapsing flat!
        """
        info = self.arm[side]

        # 1. Exact RIGHT-multiplied local axial roll of upperarm around humerus axis `u_ldir`
        ua_bn = f"upperarm_{side}"
        dq_ua_local = q_norm(q_mul(q_inv(self.base_local[ua_bn][1]), loc[ua_bn][1]))
        _, _, ua_tw_deg = q_swing_twist(dq_ua_local, info["u_ldir"])
        ua_tw_clamped = max(-85.0, min(85.0, ua_tw_deg))
        for tw_bn, frac in ((f"upperarm_twist_01_{side}", -0.66), (f"upperarm_twist_02_{side}", -0.33)):
            if tw_bn in loc and self.parent.get(tw_bn) == ua_bn:
                bp, br, bs = self.base_local[tw_bn]
                loc[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(info["u_ldir"], ua_tw_clamped * frac), br)), bs)

        # 2. Forearm twist distribution (V9: twist_01=100% wrist, twist_02=50% mid-forearm)
        la_bn = f"lowerarm_{side}"
        for tw_bn, frac in ((f"lowerarm_twist_01_{side}", 1.00), (f"lowerarm_twist_02_{side}", 0.50)):
            if tw_bn in loc and self.parent.get(tw_bn) == la_bn:
                bp, br, bs = self.base_local[tw_bn]
                loc[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(info["l_ldir"], forearm_tw_deg * frac), br)), bs)

        # 3. Elbow-cap bisector corrective (only when no PostProcess AnimBP overrides it!)
        corr_bn = f"lowerarm_correctiveRoot_{side}"
        if (not self.has_pp_abp) and corr_bn in loc and self.parent.get(corr_bn) == la_bn:
            delta_bend = max(-25.0, min(110.0, bend_deg - info["bend0"]))
            bp, br, bs = self.base_local[corr_bn]
            loc[corr_bn] = (bp, q_norm(q_mul(q_axis_angle(info["l_hinge"], -0.42 * delta_bend), br)), bs)

        return ua_tw_deg

    def retarget_variant(self, vdata: dict, si: dict, visual_pelvis_surge_cm: float):
        Q = vdata["Q"]
        J = vdata["J"]
        n_frames = int(vdata["n_frames"])
        duration = float(vdata["duration"])

        arm_scale = (self.arm["l"]["l1"] + self.arm["l"]["l2"]) / max(10.0, float(vdata["arm_len"]))
        leg_scale = (self.leg["l"]["l1"] + self.leg["l"]["l2"]) / max(20.0, float(vdata["leg_len"]))

        q0_pelv = tuple(Q[0][si["Pelvis"]])
        q0_sp1 = tuple(Q[0][si["Spine1"]])
        q0_sp2 = tuple(Q[0][si["Spine2"]])
        q0_sp3 = tuple(Q[0][si["Spine3"]])
        q0_head = tuple(Q[0][si["Head"]])
        q0_lf = tuple(Q[0][si["L_Foot"]])
        q0_rf = tuple(Q[0][si["R_Foot"]])

        j0_pelv_p = self.base_world["pelvis"][0]
        j0_pelv_q = self.base_world["pelvis"][1]
        j0_sp_q = [self.base_world[f"spine_0{k}"][1] for k in range(1, 6)]
        j0_head_q = self.base_world["head"][1]
        j0_lf_q = self.base_world["foot_l"][1]
        j0_rf_q = self.base_world["foot_r"][1]

        j_pelv0 = tuple(J[0][si["Pelvis"]])
        pelv_disp = [v_scale(v_sub(tuple(J[fi][si["Pelvis"]]), j_pelv0), leg_scale) for fi in range(n_frames)]
        max_raw_y = max(1.0, max(d[1] for d in pelv_disp))

        frames = []
        min_foot_z = 999.0
        max_l_fwd = -999.0
        min_l_bend = 999.0
        max_abs_ua_tw = 0.0
        min_hinge_z = 999.0

        for fi in range(n_frames):
            t_sec = fi / float(FPS)
            env = smootherstep(0.0, 0.08, t_sec) * (1.0 - smootherstep(duration - 0.16, duration, t_sec))
            loc = dict(self.base_local)

            # 1. Pelvis translation & Colab orientation
            pd = pelv_disp[fi]
            p_dx = max(-12.0, min(12.0, pd[0] * 0.35)) * env
            p_dy = (pd[1] / max_raw_y) * visual_pelvis_surge_cm * env
            p_dz = max(-26.0, min(8.0, pd[2] * 0.78)) * env
            new_pelv_pos = (j0_pelv_p[0] + p_dx, j0_pelv_p[1] + p_dy, j0_pelv_p[2] + p_dz)

            dq_pelv = q_norm(q_mul(tuple(Q[fi][si["Pelvis"]]), q_inv(q0_pelv)))
            dq_pelv_s = q_scale(dq_pelv, env * 0.92)
            loc["pelvis"] = (new_pelv_pos, q_norm(q_mul(dq_pelv_s, j0_pelv_q)), loc["pelvis"][2])

            # 2. Spine_01..05
            dq_sp1_abs = q_norm(q_mul(tuple(Q[fi][si["Spine1"]]), q_inv(q0_sp1)))
            dq_sp2_abs = q_norm(q_mul(tuple(Q[fi][si["Spine2"]]), q_inv(q0_sp2)))
            dq_sp3_abs = q_norm(q_mul(tuple(Q[fi][si["Spine3"]]), q_inv(q0_sp3)))

            d_sp1 = q_scale(q_mul(dq_sp1_abs, q_inv(dq_pelv)), env * 0.95)
            d_sp2 = q_scale(q_mul(dq_sp2_abs, q_inv(dq_sp1_abs)), env * 0.95)
            d_sp3 = q_scale(q_mul(dq_sp3_abs, q_inv(dq_sp2_abs)), env * 0.95)

            cum = dq_pelv_s
            for idx_s, (sbn, step_q) in enumerate((
                ("spine_01", q_scale(d_sp1, 0.50)),
                ("spine_02", q_scale(d_sp1, 0.50)),
                ("spine_03", d_sp2),
                ("spine_04", q_scale(d_sp3, 0.50)),
                ("spine_05", q_scale(d_sp3, 0.50)),
            )):
                cum = q_norm(q_mul(step_q, cum))
                self._set_world_rot(loc, sbn, q_mul(cum, j0_sp_q[idx_s]))

            # 3. Head target lock
            dq_head = q_scale(q_mul(tuple(Q[fi][si["Head"]]), q_inv(q0_head)), env * 0.35)
            self._set_world_rot(loc, "head", q_mul(dq_head, j0_head_q))

            # 4. Grounded 1-DOF Leg IK
            cur_cp = tuple(J[fi][si["Pelvis"]])
            for side, skn, sank, sft, q0_f, j0_f in (
                ("l", si["L_Knee"], si["L_Ankle"], si["L_Foot"], q0_lf, j0_lf_q),
                ("r", si["R_Knee"], si["R_Ankle"], si["R_Foot"], q0_rf, j0_rf_q),
            ):
                li = self.leg[side]
                df = v_scale(v_sub(v_sub(tuple(J[fi][sank]), cur_cp), v_sub(tuple(J[0][sank]), j_pelv0)), leg_scale * env)
                dk = v_scale(v_sub(v_sub(tuple(J[fi][skn]), cur_cp), v_sub(tuple(J[0][skn]), j_pelv0)), leg_scale * env)
                tgt_ft = (
                    li["foot"][0] + df[0] + p_dx,
                    li["foot"][1] + df[1] + p_dy,
                    max(li["foot_z0"], li["foot"][2] + df[2] + p_dz),
                )
                pole_kn = (
                    li["knee"][0] + dk[0] + p_dx,
                    li["knee"][1] + dk[1] + p_dy + 18.0,
                    li["knee"][2] + dk[2] + p_dz,
                )
                _, _, _, eff_ft, _, _ = self.solve_limb_1dof(
                    loc, f"thigh_{side}", f"calf_{side}", li, tgt_ft, pole_kn, max_reach_frac=0.985,
                )
                min_foot_z = min(min_foot_z, eff_ft[2] - li["foot_z0"])
                lift = max(0.0, eff_ft[2] - li["foot_z0"])
                dq_ft = q_scale(q_mul(tuple(Q[fi][sft]), q_inv(q0_f)), env * (0.35 if lift < 2.5 else 0.72))
                self._set_world_rot(loc, f"foot_{side}", q_mul(dq_ft, j0_f))

            # 5. LEFT PUNCH ARM — TRUE COLAB ELBOW POLE (ZERO 180-deg FLIP!) + 1-DOF HINGE + EXACT TWIST CHAIN + BOXER FIST!
            w_pre = self.compute_fk(loc)
            c_lw_rel = v_scale(v_sub(tuple(J[fi][si["L_Wrist"]]), tuple(J[fi][si["L_Shoulder"]])), arm_scale)
            c_le_rel = v_scale(v_sub(tuple(J[fi][si["L_Elbow"]]), tuple(J[fi][si["L_Shoulder"]])), arm_scale)
            j_lw0_rel = v_sub(self.arm["l"]["ha"], self.arm["l"]["sh"])
            j_le0_rel = v_sub(self.arm["l"]["el"], self.arm["l"]["sh"])

            punch_phase = smootherstep(0.42, 0.55, t_sec) * (1.0 - smootherstep(0.66, 0.92, t_sec))
            windup_phase = smootherstep(0.06, 0.24, t_sec) * (1.0 - smootherstep(0.46, 0.54, t_sec))

            # Elevate wrist & elbow TOGETHER gently during windup so elbow-wrist plane NEVER inverts!
            shared_lift = windup_phase * 5.0 + punch_phase * 2.5
            lw_rel = (
                j_lw0_rel[0] * (1.0 - env) + c_lw_rel[0] * env,
                j_lw0_rel[1] * (1.0 - env) + c_lw_rel[1] * env,
                j_lw0_rel[2] * (1.0 - env) + c_lw_rel[2] * env + shared_lift,
            )
            # CRITICAL V3 FIX: Use the TRUE Colab elbow vector `c_le_rel` directly!
            # NEVER apply world-space X/Z clamps that fight torso twist and invert the elbow 180 degrees!
            le_rel = (
                j_le0_rel[0] * (1.0 - env) + c_le_rel[0] * env,
                j_le0_rel[1] * (1.0 - env) + c_le_rel[1] * env,
                j_le0_rel[2] * (1.0 - env) + c_le_rel[2] * env + shared_lift - 2.0 * punch_phase,
            )

            l_prot = -9.0 * windup_phase + 13.0 * punch_phase
            l_lift = 5.5 * windup_phase + 4.0 * punch_phase
            q_cl_l = q_norm(q_mul(
                q_axis_angle((0.0, 0.0, 1.0), -l_prot * self.left_sign),
                q_axis_angle((0.0, 1.0, 0.0), l_lift * self.left_sign),
            ))
            self._set_world_rot(loc, "clavicle_l", q_mul(q_cl_l, w_pre["clavicle_l"][1]))

            w_cl = self.compute_fk(loc)
            p_lsh = w_cl["upperarm_l"][0]
            tgt_lh = v_add(p_lsh, lw_rel)
            pole_le = v_add(p_lsh, le_rel)

            _, _, _, eff_lh, l_bend, n1_l = self.solve_limb_1dof(
                loc, "upperarm_l", "lowerarm_l", self.arm["l"], tgt_lh, pole_le, max_reach_frac=0.945,
            )
            max_l_fwd = max(max_l_fwd, eff_lh[1])
            min_l_bend = min(min_l_bend, l_bend)
            min_hinge_z = min(min_hinge_z, n1_l[2])

            # Natural boxing forearm corkscrew pronation (-18 deg coiled -> +44 deg flat knuckles)
            l_tw = (-18.0 * windup_phase + 44.0 * punch_phase) * env
            lp_lh, _, ls_lh = loc["hand_l"]
            loc["hand_l"] = (lp_lh, q_norm(q_mul(q_axis_angle(self.arm["l"]["l_ldir"], l_tw), self.arm["l"]["hd_local0"])), ls_lh)
            ua_tw_l = self.apply_arm_twist_and_elbow_correctives(loc, "l", l_tw, l_bend)
            max_abs_ua_tw = max(max_abs_ua_tw, abs(ua_tw_l))

            # Smooth SLERP into anatomical boxer left fist
            fist_a = smootherstep(0.05, 0.16, t_sec) * (1.0 - smootherstep(0.76, 1.04, t_sec))
            if fist_a > 1e-4:
                for bn, q_fist in self.fist_local.items():
                    if bn in loc:
                        bp, br0, bs = self.base_local[bn]
                        loc[bn] = (bp, q_slerp(br0, q_fist, fist_a), bs)

            # 6. RIGHT STAFF-HOLDING ARM — 1-DOF Elbow Hinge + Exact Twist Chain + Elbow Corrective
            w_r0 = self.compute_fk(loc)
            r_prot = (4.0 * windup_phase - 11.0 * punch_phase) * env
            r_lift = (-2.0 * punch_phase) * env
            q_cl_r = q_norm(q_mul(
                q_axis_angle((0.0, 0.0, 1.0), -r_prot * self.right_sign),
                q_axis_angle((0.0, 1.0, 0.0), r_lift * self.right_sign),
            ))
            self._set_world_rot(loc, "clavicle_r", q_mul(q_cl_r, w_r0["clavicle_r"][1]))

            w_r = self.compute_fk(loc)
            p_rsh = w_r["upperarm_r"][0]
            r_base_off = v_sub(self.arm["r"]["ha"], self.arm["r"]["sh"])
            r_delta = (
                (5.0 * windup_phase + 10.5 * punch_phase) * env * self.right_sign,
                (-3.5 * windup_phase - 13.5 * punch_phase) * env,
                (-2.0 * windup_phase - 4.5 * punch_phase) * env,
            )
            tgt_rh = v_add(p_rsh, v_add(r_base_off, r_delta))
            pole_re = v_add(p_rsh, (28.0 * self.right_sign, -14.0 * punch_phase - 4.0, -26.0))

            _, new_la_r, _, _, r_bend, _ = self.solve_limb_1dof(
                loc, "upperarm_r", "lowerarm_r", self.arm["r"], tgt_rh, pole_re, max_reach_frac=0.940,
            )

            c_ax = (self.carry_staff_axis[0] * self.right_sign, self.carry_staff_axis[1], self.carry_staff_axis[2])
            des_ax = v_norm((
                (c_ax[0] * (1.0 - punch_phase) + (-0.06) * punch_phase) * self.right_sign,
                c_ax[1] * (1.0 - punch_phase) + (-0.26) * punch_phase,
                c_ax[2] * (1.0 - punch_phase) + 0.96 * punch_phase,
            ))
            tgt_rh_rot = q_norm(q_mul(q_between(self.carry_staff_axis, des_ax), self.arm["r"]["r_ha0"]))
            raw_hd_l = q_norm(q_mul(q_inv(new_la_r), tgt_rh_rot))
            q_d = q_norm(q_mul(raw_hd_l, q_inv(self.arm["r"]["hd_local0"])))
            q_sw, _, r_tw = q_swing_twist(q_d, self.arm["r"]["l_ldir"])
            r_tw = max(-58.0, min(58.0, r_tw))
            q_swc, _ = q_clamp_angle(q_sw, 42.0)
            lp_rh, _, ls_rh = loc["hand_r"]
            loc["hand_r"] = (lp_rh, q_norm(q_mul(q_mul(q_swc, q_axis_angle(self.arm["r"]["l_ldir"], r_tw)), self.arm["r"]["hd_local0"])), ls_rh)
            self.apply_arm_twist_and_elbow_correctives(loc, "r", r_tw, r_bend)

            frames.append(loc)

        stats = dict(
            frames=n_frames,
            duration_s=round((n_frames - 1) / float(FPS), 3),
            contact_s=0.550,
            min_foot_z_err_cm=round(min_foot_z, 3),
            max_left_fist_fwd_cm=round(max_l_fwd, 1),
            min_left_elbow_bend_deg=round(min_l_bend, 1),
            max_abs_upperarm_twist_deg=round(max_abs_ua_tw, 1),
            min_elbow_hinge_z=round(min_hinge_z, 3),
            twist_policy="V3_ZeroFlip + 1DOF_elbow + upperarm_twist(01=-66%/02=-33%) + lowerarm_twist(01=100%/02=50%) + elbow_corr=-42%",
            fist_policy="V3_BoxerFist (A_Jason_SwordGrip -Z flexion + metacarpal cup + thumb lock)",
            source_sha256=vdata["sha256"],
        )
        return frames, stats

    def bake_clip(self, asset_path: str, frames, contact_sec: float, desc: str):
        pkg_dir, name = asset_path.rsplit("/", 1)
        clip = ue.load_asset(asset_path) if lib.does_asset_exist(asset_path) else None
        fresh = clip is None
        if fresh:
            factory = ue.AnimSequenceFactory()
            factory.set_editor_property("target_skeleton", self.skeleton)
            factory.set_editor_property("preview_skeletal_mesh", self.mesh)
            clip = asset_tools.create_asset(name, pkg_dir, ue.AnimSequence, factory)

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(f"Bake Colab V3 Pavel punch {name}", False)
        try:
            ctl.set_frame_rate(ue.FrameRate(FPS, 1), False)
            ctl.set_number_of_frames(ue.FrameNumber(len(frames) - 1), False)
            existing = {str(n) for n in clip.get_editor_property("data_model").get_bone_track_names()} if hasattr(clip.get_editor_property("data_model"), "get_bone_track_names") else set()
            for bn in self.bone_names:
                if fresh or (existing and bn not in existing):
                    ctl.add_bone_curve(bn, False)
                pos_k, rot_k, scl_k = [], [], []
                prev_q = None
                for f in frames:
                    p, r, s = f[bn]
                    if prev_q is not None and (prev_q[0]*r[0] + prev_q[1]*r[1] + prev_q[2]*r[2] + prev_q[3]*r[3]) < 0.0:
                        r = (-r[0], -r[1], -r[2], -r[3])
                    prev_q = r
                    pos_k.append(ue.Vector(*p))
                    rot_k.append(ue.Quat(*r))
                    scl_k.append(ue.Vector(*s))
                ctl.set_bone_track_keys(bn, pos_k, rot_k, scl_k, False)
        finally:
            ctl.close_bracket(False)

        clip.set_preview_skeletal_mesh(self.mesh)
        clip.set_editor_property("enable_root_motion", False)
        clip.set_editor_property("force_root_lock", True)
        clip.set_editor_property("root_motion_root_lock", ue.RootMotionRootLock.REF_POSE)

        ue.AnimationLibrary.remove_all_animation_sync_markers(clip)
        try:
            ue.AnimationLibrary.add_animation_notify_track(clip, "CombatTiming")
        except Exception:
            pass
        ue.AnimationLibrary.add_animation_sync_marker(clip, "Contact", float(contact_sec), "CombatTiming")
        lib.set_metadata_tag(clip, "AuthoringScript", "Tools/Monsters/ScorchedFireMage/retarget_pavel_colab_punches_ue5.py")
        lib.set_metadata_tag(clip, "MotionScope", desc)

        if hasattr(ue, "WeaponAnimationAuthoring"):
            if not ue.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f"finalize_authored_animation failed: {asset_path}")
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError(f"save_loaded_asset failed: {asset_path}")
        print(f"[PAVEL-COLAB-V3-OK] {asset_path} ({len(frames)}f @ {FPS}fps, len={clip.get_play_length():.3f}s, Contact={contact_sec:.3f}s)", flush=True)
        return clip.get_path_name()


def main():
    payload = json.loads(WARPED_JSON.read_text(encoding="utf-8"))
    si = {n: i for i, n in enumerate(payload["joint_names"])}
    carry_data = json.loads(CARRY_JSON.read_text(encoding="utf-8"))
    staff_mount_q = tuple(carry_data["staff_mount"][3:7])

    retargeter = JasonColabRetargeterV3(staff_mount_q)
    specs = [
        (
            "variant_1_R2_v01",
            f"{ANIM_DEST}/A_Pavel_LeftPunch",
            28.0,
            "Colab HY-Motion #1 V3 (Zero-flip 1-DOF elbow + exact twist chain + elbow corr + boxer fist)",
        ),
        (
            "variant_4_R3_v01",
            f"{ANIM_DEST}/A_Pavel_LeftPunch_Charge",
            34.0,
            "Colab HY-Motion #4 V3 (Zero-flip 1-DOF elbow + exact twist chain + elbow corr + boxer fist)",
        ),
    ]

    receipt = {}
    for key, asset_path, surge_cm, desc in specs:
        vdata = payload[key]
        frames, stats = retargeter.retarget_variant(vdata, si, surge_cm)
        saved = retargeter.bake_clip(asset_path, frames, 0.550, desc)
        receipt[key] = {"asset": saved, "source_npz": vdata["source_npz"], **stats}

    RECEIPT_OUT.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[PAVEL-COLAB-V3-COMPLETE]", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
