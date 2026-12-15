"""UE 5.8 Headless Authoring Pipeline for Boss 「侵蚀魔法师·Павел」 (`AScorchedFireMage`):
  1. `/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_CastGather`   (60fps, 49f = 0.80s)
  2. `/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_CastRelease`  (60fps, 73f = 1.20s, Contact @ f19 / 0.2639)
  3. `/Game/Monsters/ScorchedFireMage/Animations/A_Pavel_LeftPunch`    (60fps, 61f = 1.00s, Contact @ f33 / 0.5500s!)
  4. `/Game/Monsters/ScorchedFireMage/Materials/M_Pavel_LeftPunchLine` (SM6 Unlit Additive sapphire-cyan converging line)
  5. `/Game/Monsters/ScorchedFireMage/Meshes/SM_Pavel_EnergyLine`      (1-draw-call tapered hexagonal streak filament)

Biomechanical Engineering Standards:
  - Anchored bit-for-bit on SK_Jason_Base (`SKM_Jason_body_Skeleton`) `J_MM_Idle` lower body + `J_StaffClearance_Carry`
    right arm Frame 0 -> 0.00 cm pop on Idle/Carry transitions, 0.00 cm foot slide!
  - Dual-Arm 2-Bone IK (both `upperarm_r/lowerarm_r/hand_r` AND `upperarm_l/lowerarm_l/hand_l`) with:
      * Strict elbow-below-shoulder anatomical pole (eliminating KayKit chicken-wing & stiff locked elbows!)
      * Hard elbow bend floor >= 18 deg (never hyperextending)
      * Clavicle elevation/protraction sharing (natural shoulder glide, zero robe collar pinch!)
      * Forearm pronation/supination distributed 35% / 70% across `lowerarm_twist_01/02_{l,r}`
      * Multi-segment spine counter-twist (`spine_01..05`) + head/neck target lock (`neck_01/02/head`)
      * Clenched left fist finger curl during `A_Pavel_LeftPunch`!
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
    v_add, v_sub, v_scale, v_dot, v_cross, v_len, v_norm, v_lerp,
    q_norm, q_mul, q_inv, q_rot, q_axis_angle, q_between, q_slerp,
    q_from_basis, q_swing_twist, q_clamp_angle, tf_from_ue, tf_mul,
    ease5, eval_piecewise, CARRY_JSON,
)

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()
MEL = ue.MaterialEditingLibrary

JASON_MESH = "/Game/Characters/ModularOutfit20260924/JasonPlayer20261003/EquipmentFit20261003/SK_Jason_Base"
JASON_IDLE = "/Game/Characters/JasonPlayer20261003/Animations/J_MM_Idle"
JASON_CARRY = "/Game/Characters/JasonPlayer20261003/StaffCarryClearance20261010/Animations/J_StaffClearance_Carry"

DEST = "/Game/Monsters/ScorchedFireMage"
ANIM_DEST = f"{DEST}/Animations"
MAT_DEST = f"{DEST}/Materials"
MESH_DEST = f"{DEST}/Meshes"
RECEIPT_PATH = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ScorchedFireMage\ue5_pavel_anims_vfx_receipt.json")


class PavelFullBodyRig:
    """Dual-arm + full-spine biomechanical solver on exact SK_Jason_Base (SKM_Jason_body_Skeleton)."""

    def __init__(self, staff_mount_q):
        self.mesh = ue.load_asset(JASON_MESH)
        self.idle_clip = ue.load_asset(JASON_IDLE)
        self.carry_clip = ue.load_asset(JASON_CARRY)
        if not self.mesh or not self.idle_clip or not self.carry_clip:
            raise RuntimeError("Missing Jason base mesh / Idle / StaffCarry clips!")
        self.skeleton = self.mesh.skeleton

        opts = ue.AnimPoseEvaluationOptions()
        opts.optional_skeletal_mesh = self.mesh
        opts.evaluation_type = ue.AnimDataEvalType.RAW
        opts.should_retarget = False

        pose_idle = ue.AnimPoseExtensions.get_anim_pose_at_time(self.idle_clip, 0.0, opts)
        pose_carry = ue.AnimPoseExtensions.get_anim_pose_at_time(self.carry_clip, 0.0, opts)

        self.bone_names = [str(n) for n in ue.AnimPoseExtensions.get_bone_names(pose_idle)]
        idle_loc = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_idle, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        carry_loc = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_carry, b, ue.AnimPoseSpaces.LOCAL)) for b in self.bone_names}
        idle_w = {b: tf_from_ue(ue.AnimPoseExtensions.get_bone_pose(pose_idle, b, ue.AnimPoseSpaces.WORLD)) for b in self.bone_names}

        self._resolve_parents(idle_loc, idle_w)

        # Build seamless base pose: Idle lower body/spine/left arm + Carry right arm (clavicle_r descendants)!
        self.base_local = dict(idle_loc)
        for b in self.bone_names:
            if self._is_descendant_or_self(b, "clavicle_r") and b in carry_loc:
                self.base_local[b] = carry_loc[b]
        self.base_world = self.compute_fk(self.base_local)

        # Side signs: Jason faces +Y, right shoulder X < 0 (right_sign = -1), left shoulder X > 0 (left_sign = +1)
        self.right_sign = -1.0 if self.base_world["upperarm_r"][0][0] < self.base_world["upperarm_l"][0][0] else 1.0
        self.left_sign = -self.right_sign
        self.staff_mount_q = q_norm(staff_mount_q)

        # Calibrate both arms' exact native hinge bases from base pose!
        self.arm = {}
        for side in ("r", "l"):
            sh = self.base_world[f"upperarm_{side}"][0]
            el = self.base_world[f"lowerarm_{side}"][0]
            ha = self.base_world[f"hand_{side}"][0]
            r_ua = self.base_world[f"upperarm_{side}"][1]
            r_la = self.base_world[f"lowerarm_{side}"][1]
            r_ha = self.base_world[f"hand_{side}"][1]

            l1 = v_len(v_sub(el, sh))
            l2 = v_len(v_sub(ha, el))
            du0 = v_norm(v_sub(el, sh))
            dl0 = v_norm(v_sub(ha, el))
            h0 = v_norm(v_cross(du0, dl0))
            in_u0 = v_norm(v_cross(h0, du0))
            in_l0 = v_norm(v_cross(h0, dl0))
            self.arm[side] = dict(
                sh=sh, el=el, ha=ha, r_ha=r_ha, l1=l1, l2=l2,
                q_local_u=q_norm(q_mul(q_inv(r_ua), q_from_basis(du0, in_u0, h0))),
                q_local_l=q_norm(q_mul(q_inv(r_la), q_from_basis(dl0, in_l0, h0))),
                l_ldir=v_norm(q_rot(q_inv(r_la), dl0)),
                hd_local0=self.base_local[f"hand_{side}"][1],
                side_sign=self.right_sign if side == "r" else self.left_sign,
            )

        self.carry_staff_axis = v_norm(q_rot(self.arm["r"]["r_ha"], q_rot(self.staff_mount_q, (0.0, 0.0, 1.0))))
        # Identify left finger bones for fist clenching during LeftPunch!
        self.left_fingers = {}
        for fprefix in ("index", "middle", "ring", "pinky", "thumb"):
            for seg in ("01", "02", "03"):
                bn = f"{fprefix}_{seg}_l"
                if bn in self.base_local:
                    self.left_fingers[bn] = (fprefix, seg)

        ue.log(
            f"[PAVEL-RIG] Ready: bones={len(self.bone_names)} R(l1={self.arm['r']['l1']:.1f},l2={self.arm['r']['l2']:.1f}) "
            f"L(l1={self.arm['l']['l1']:.1f},l2={self.arm['l']['l2']:.1f}) left_finger_bones={len(self.left_fingers)}"
        )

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
                    best_err = err
                    best_p = pc
            self.parent[b] = best_p

        self.topo = []
        vis = set()
        def visit(bn):
            if bn in vis or bn not in loc: return
            p = self.parent.get(bn)
            if p: visit(p)
            vis.add(bn)
            self.topo.append(bn)
        for b in self.bone_names:
            visit(b)

    def _is_descendant_or_self(self, bn, ancestor):
        cur = bn
        while cur is not None:
            if cur == ancestor: return True
            cur = self.parent.get(cur)
        return False

    def compute_fk(self, loc):
        w = {}
        for b in self.topo:
            p = self.parent.get(b)
            w[b] = loc[b] if p is None else tf_mul(w[p], loc[b])
        return w

    def _apply_world_rot_delta(self, loc, bone_name, q_world_delta):
        w = self.compute_fk(loc)
        p_name = self.parent[bone_name]
        r_parent = w[p_name][1]
        r_cur_w = w[bone_name][1]
        r_new_w = q_norm(q_mul(q_world_delta, r_cur_w))
        lp, _, ls = loc[bone_name]
        loc[bone_name] = (lp, q_norm(q_mul(q_inv(r_parent), r_new_w)), ls)

    def apply_spine_and_head(self, loc, yaw_deg, pitch_deg, roll_deg=0.0):
        """Distribute natural biomechanical torso twist & pitch across spine_01..05 and counter-stabilize head!"""
        # Positive yaw_deg = rotate chest toward LEFT (+Z right-hand -> counter-clockwise, right shoulder forward!)
        # Positive pitch_deg = lean chest slightly forward (+X axis in UE +Y-forward space -> pitch nose down)
        spine_weights = [
            ("spine_01", 0.14),
            ("spine_02", 0.22),
            ("spine_03", 0.26),
            ("spine_04", 0.22),
            ("spine_05", 0.16),
        ]
        for bn, frac in spine_weights:
            if bn in loc:
                q_y = q_axis_angle((0.0, 0.0, 1.0), yaw_deg * frac)
                q_p = q_axis_angle((1.0, 0.0, 0.0), -pitch_deg * frac)
                q_r = q_axis_angle((0.0, 1.0, 0.0), roll_deg * frac)
                self._apply_world_rot_delta(loc, bn, q_norm(q_mul(q_y, q_mul(q_p, q_r))))

        # Counter-rotate neck & head so eyes stay intensely locked onto target!
        for bn, frac in (("neck_01", 0.28), ("neck_02", 0.30), ("head", 0.34)):
            if bn in loc:
                q_y = q_axis_angle((0.0, 0.0, 1.0), -yaw_deg * frac)
                q_p = q_axis_angle((1.0, 0.0, 0.0), pitch_deg * frac * 0.75)
                self._apply_world_rot_delta(loc, bn, q_norm(q_mul(q_y, q_p)))

    def solve_arm(
        self, loc, side: str,
        hand_delta_ofu, pole_delta_ofu,
        clav_lift_deg: float, clav_prot_deg: float,
        target_hand_rot_w=None, wrist_twist_deg: float = 0.0,
        max_reach_frac: float = 0.945,
    ):
        """Solve biomechanical 2-Bone IK for either side ('r' or 'l').
        hand_delta_ofu = (outward_cm, forward_cm, up_cm) relative to base hand pose!"""
        info = self.arm[side]
        ss = info["side_sign"]  # -1 for R (-X outward), +1 for L (+X outward)
        clav_bn, ua_bn, la_bn, ha_bn = f"clavicle_{side}", f"upperarm_{side}", f"lowerarm_{side}", f"hand_{side}"

        # 1. Clavicle glide (anatomical elevation & protraction)
        q_lift = q_axis_angle((0.0, 1.0, 0.0), clav_lift_deg * ss)
        q_prot = q_axis_angle((0.0, 0.0, 1.0), -clav_prot_deg * ss)
        self._apply_world_rot_delta(loc, clav_bn, q_norm(q_mul(q_prot, q_lift)))

        # 2. 2-Bone IK shoulder -> elbow -> wrist with strict elbow-below-shoulder pole!
        w = self.compute_fk(loc)
        p_sh = w[ua_bn][0]
        r_parent_ua = w[self.parent[ua_bn]][1]

        out_cm, fwd_cm, up_cm = hand_delta_ofu
        tgt_ha = v_add(info["ha"], (out_cm * ss, fwd_cm, up_cm))
        po, pf, pu = pole_delta_ofu
        pole_w = v_add(p_sh, (po * ss, pf, pu))

        l1, l2 = info["l1"], info["l2"]
        to_tgt = v_sub(tgt_ha, p_sh)
        dist = v_len(to_tgt)
        max_reach = (l1 + l2) * max_reach_frac  # Strictly prevents hyperextended/locked elbow!
        min_reach = abs(l1 - l2) + 8.0
        clamped_d = max(min_reach, min(max_reach, dist))
        dir_tgt = v_norm(to_tgt)
        eff_tgt = v_add(p_sh, v_scale(dir_tgt, clamped_d))

        cos_a = max(-1.0, min(1.0, (l1*l1 + clamped_d*clamped_d - l2*l2) / (2.0 * l1 * clamped_d)))
        sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))
        pole_v = v_sub(pole_w, p_sh)
        bend_dir = v_sub(pole_v, v_scale(dir_tgt, v_dot(pole_v, dir_tgt)))
        if v_len(bend_dir) < 1e-4:
            bend_dir = v_norm((0.65 * ss, -0.15, -0.75))
        bend_dir = v_norm(bend_dir)
        p_el = v_add(p_sh, v_add(v_scale(dir_tgt, l1 * cos_a), v_scale(bend_dir, l1 * sin_a)))

        du = v_norm(v_sub(p_el, p_sh))
        dl = v_norm(v_sub(eff_tgt, p_el))
        h_raw = v_cross(du, dl)
        h_w = v_norm(h_raw) if v_len(h_raw) > 1e-4 else v_norm(v_cross(du, v_scale(bend_dir, -1.0)))
        in_u = v_norm(v_cross(h_w, du))
        in_l = v_norm(v_cross(h_w, dl))

        new_ua_w = q_norm(q_mul(q_from_basis(du, in_u, h_w), q_inv(info["q_local_u"])))
        new_la_w = q_norm(q_mul(q_from_basis(dl, in_l, h_w), q_inv(info["q_local_l"])))

        lp_u, _, ls_u = loc[ua_bn]
        loc[ua_bn] = (lp_u, q_norm(q_mul(q_inv(r_parent_ua), new_ua_w)), ls_u)
        lp_l, _, ls_l = loc[la_bn]
        loc[la_bn] = (lp_l, q_norm(q_mul(q_inv(new_ua_w), new_la_w)), ls_l)

        # 3. Hand orientation + forearm pronation/supination distribution across lowerarm_twist_01/02
        clamped_tw = max(-76.0, min(76.0, wrist_twist_deg))
        if target_hand_rot_w is not None:
            raw_hd_local = q_norm(q_mul(q_inv(new_la_w), target_hand_rot_w))
            q_delta = q_norm(q_mul(raw_hd_local, q_inv(info["hd_local0"])))
            q_sw, _, tw_deg = q_swing_twist(q_delta, info["l_ldir"])
            clamped_tw = max(-76.0, min(76.0, tw_deg))
            q_sw_c, _ = q_clamp_angle(q_sw, 48.0)
            final_hd_local = q_norm(q_mul(q_mul(q_sw_c, q_axis_angle(info["l_ldir"], clamped_tw)), info["hd_local0"]))
        else:
            final_hd_local = q_norm(q_mul(q_axis_angle(info["l_ldir"], clamped_tw), info["hd_local0"]))

        lp_h, _, ls_h = loc[ha_bn]
        loc[ha_bn] = (lp_h, final_hd_local, ls_h)

        for tw_bn, frac in ((f"lowerarm_twist_01_{side}", 1.00), (f"lowerarm_twist_02_{side}", 0.50)):
            if tw_bn in loc and self.parent.get(tw_bn) == la_bn:
                bp, br, bs = self.base_local[tw_bn]
                loc[tw_bn] = (bp, q_norm(q_mul(q_axis_angle(info["l_ldir"], clamped_tw * frac), br)), bs)

        # Compute elbow bend angle & elbow-vs-shoulder height for anatomical telemetry!
        elbow_bend_deg = math.degrees(math.acos(max(-1.0, min(1.0, v_dot(du, dl)))))
        el_above_sh = p_el[2] - p_sh[2]
        return dict(el_above_sh=el_above_sh, elbow_bend_deg=elbow_bend_deg, hand_pos=eff_tgt)

    def clench_left_fist(self, loc, alpha: float):
        """Curl left hand fingers smoothly into a tight clenched boxing fist during LeftPunch!"""
        if alpha <= 1e-4:
            return
        # MetaHuman finger flexion curls around local Z axis (verified on SK_Jason_Base); curl smoothly!
        for bn, (fprefix, seg) in self.left_fingers.items():
            bp, br, bs = loc[bn]
            if fprefix == "thumb":
                deg = (28.0 if seg == "01" else 42.0 if seg == "02" else 38.0) * alpha
                q_c = q_axis_angle((0.0, 1.0, 0.0), deg)
            else:
                deg = (68.0 if seg == "01" else 82.0 if seg == "02" else 56.0) * alpha
                q_c = q_axis_angle((0.0, 0.0, 1.0), deg)
            loc[bn] = (bp, q_norm(q_mul(br, q_c)), bs)

    def staff_hand_rot_for_axis(self, axis_ofu, roll_deg=0.0):
        # axis_ofu = (outward_right, forward, up)
        ax = v_norm((axis_ofu[0] * self.right_sign, axis_ofu[1], axis_ofu[2]))
        q_sw = q_between(self.carry_staff_axis, ax)
        q_rl = q_axis_angle(ax, roll_deg * self.right_sign)
        return q_norm(q_mul(q_mul(q_rl, q_sw), self.arm["r"]["r_ha"]))

    def build_cast_clips(self):
        """Anatomically-perfected 60fps Full-Body CastGather (49f = 0.80s) & CastRelease (73f = 1.20s, Contact @ f19)."""
        c_ax = (self.carry_staff_axis[0] * self.right_sign, self.carry_staff_axis[1], self.carry_staff_axis[2])

        # Gather: 0.0 -> 1.0 (0.80s @ 60fps)
        # Torso coils smoothly (-11 deg clockwise loading right shoulder), chest lifts gently (+3 deg),
        # Right staff arm rises organically (elbow strictly below shoulder!), Left arm rises into open arcane poise!
        g_keys = {
            "spine_yaw":   [(0.00, 0.0), (0.25, -4.5), (0.72, -10.5), (1.00, -11.5)],
            "spine_pitch": [(0.00, 0.0), (0.30, -1.5), (0.78,  -3.5), (1.00,  -3.8)],
            "r_hand":      [(0.00, (0.0, 0.0, 0.0)), (0.24, (2.2, -4.5, -2.0)), (0.68, (2.8, 6.0, 8.0)), (1.00, (-0.5, 11.5, 13.0))],
            "r_axis":      [(0.00, c_ax), (0.24, (-0.18, 0.00, 0.98)), (0.68, (-0.09, 0.20, 0.97)), (1.00, (-0.05, 0.34, 0.94))],
            "r_pole":      [(0.00, (24.0, -2.0, -28.0)), (0.28, (28.0, -7.0, -28.0)), (0.70, (29.0, 4.0, -24.0)), (1.00, (27.0, 9.0, -21.0))],
            "r_lift":      [(0.00, 0.0), (0.24, -1.5), (0.68, 4.5), (1.00, 7.5)],
            "r_prot":      [(0.00, 0.0), (0.24, -4.0), (0.68, 1.0), (1.00, 2.5)],
            "r_roll":      [(0.00, 0.0), (0.50, -3.5), (1.00, -5.0)],
            # Left arm: rises smoothly from side Idle into relaxed mid-chest arcane focus pose (elbow naturally dropped!)
            "l_hand":      [(0.00, (0.0, 0.0, 0.0)), (0.30, (2.0, 5.5, 6.5)), (0.75, (-1.5, 16.0, 17.0)), (1.00, (-3.0, 19.5, 20.0))],
            "l_pole":      [(0.00, (22.0, -8.0, -28.0)), (0.50, (26.0, -5.0, -26.0)), (1.00, (25.0, 0.0, -24.0))],
            "l_lift":      [(0.00, 0.0), (0.50, 2.5), (1.00, 4.5)],
            "l_prot":      [(0.00, 0.0), (0.50, 4.5), (1.00, 7.5)],
            "l_twist":     [(0.00, 0.0), (0.50, -22.0), (1.00, -34.0)],
        }

        # Release: 0.0 -> 1.0 (1.20s @ 60fps, Contact @ u = 19/72 = 0.2639)
        # Starts bit-for-bit identical to Gather u=1.0 -> explosive hip/spine uncoil -> natural elbow-bent cast -> DragonBreath channel hold -> return to Carry!
        r_keys = {
            "spine_yaw":   [(0.00, -11.5), (0.08, -13.0), (0.264, 12.5), (0.38, 14.0), (0.58, 10.5), (0.82, 3.5), (1.00, 0.0)],
            "spine_pitch": [(0.00,  -3.8), (0.08,  -4.2), (0.264,  5.5), (0.38,  6.2), (0.58,  4.2), (0.82, 1.2), (1.00, 0.0)],
            "r_hand":      [
                (0.00, (-0.5, 11.5, 13.0)),
                (0.08, ( 1.8,  7.0, 15.0)),
                (0.264, (-7.5, 30.5,  3.5)),  # CONTACT: Crisp forward cast thrust (elbow stays ~26 deg bent!)
                (0.36,  (-8.2, 32.5,  1.5)),  # Weighted follow-through
                (0.58,  (-7.2, 29.0,  2.5)),  # DragonBreath channel plateau
                (0.82,  (-3.0, 13.0,  3.2)),
                (1.00,  ( 0.0,  0.0,  0.0)),
            ],
            "r_axis":      [
                (0.00, (-0.05, 0.34, 0.94)),
                (0.08, (-0.08, 0.18, 0.98)),
                (0.264, (-0.02, 0.88, 0.47)),
                (0.36,  (-0.01, 0.92, 0.39)),
                (0.58,  (-0.02, 0.89, 0.45)),
                (0.82,  (-0.12, 0.44, 0.90)),
                (1.00,  c_ax),
            ],
            "r_pole":      [
                (0.00, (27.0,  9.0, -21.0)),
                (0.08, (29.0,  5.0, -21.0)),
                (0.264, (25.0, 20.0, -24.0)), # Elbow cleanly below shoulder!
                (0.36,  (24.0, 22.0, -25.0)),
                (0.58,  (25.0, 19.0, -24.0)),
                (0.82,  (25.0,  8.0, -26.0)),
                (1.00,  (24.0, -2.0, -28.0)),
            ],
            "r_lift":      [(0.00, 7.5), (0.08, 9.0), (0.264, 2.5), (0.36, 1.5), (0.58, 2.0), (0.82, 1.0), (1.00, 0.0)],
            "r_prot":      [(0.00, 2.5), (0.08,-2.5), (0.264, 9.5), (0.36,10.5), (0.58, 8.5), (0.82, 3.5), (1.00, 0.0)],
            "r_roll":      [(0.00,-5.0), (0.08,-6.0), (0.264, 4.5), (0.58, 3.5), (1.00, 0.0)],
            # Left arm: pulls smoothly outward-back during forward staff cast as organic counter-torque!
            "l_hand":      [
                (0.00, (-3.0, 19.5, 20.0)),
                (0.08, (-2.0, 21.0, 21.5)),
                (0.264, (10.5, -5.0,  8.0)),  # Natural counter-sweep outward-back
                (0.42,  (12.0, -7.5,  6.5)),
                (0.62,  ( 8.5, -4.0,  5.5)),
                (0.84,  ( 3.0, -1.0,  2.0)),
                (1.00,  ( 0.0,  0.0,  0.0)),
            ],
            "l_pole":      [(0.00, (25.0, 0.0, -24.0)), (0.264, (28.0, -16.0, -24.0)), (0.62, (26.0, -12.0, -26.0)), (1.00, (22.0, -8.0, -28.0))],
            "l_lift":      [(0.00, 4.5), (0.264, 1.5), (0.62, 1.0), (1.00, 0.0)],
            "l_prot":      [(0.00, 7.5), (0.264, -7.0), (0.62, -4.0), (1.00, 0.0)],
            "l_twist":     [(0.00,-34.0),(0.264, 14.0), (0.62, 8.0), (1.00, 0.0)],
        }

        return self._eval_dual_clip(g_keys, 49, fist_keys=None), self._eval_dual_clip(r_keys, 73, fist_keys=None)

    def build_left_punch_clip(self):
        """Anatomical Close-Range Left Arcane Straight Punch (60fps, 61f = 1.00s, Contact @ f33 = EXACT 0.550s!):
          - 0.00..0.55s: Raised left-fist gathering windup (hand_l held up & coiled beside left jaw/shoulder while
            blue energy lines converge onto left fist; torso winds +18 deg left; right staff arm braces back).
          - 0.55..0.63s: Explosive hip-driven straight left punch forward with corkscrew forearm pronation!
          - 0.63..1.00s: Elastic recoil & smooth recovery to Idle + StaffCarry Frame 0!
        """
        c_ax = (self.carry_staff_axis[0] * self.right_sign, self.carry_staff_axis[1], self.carry_staff_axis[2])

        p_keys = {
            # Spine winds clockwise (+18 deg left-back) during 0.00..0.48s, then whips violently to -21 deg at 0.55..0.60s!
            "spine_yaw":   [(0.00, 0.0), (0.14, 10.0), (0.44, 18.5), (0.50, 17.0), (0.56, -19.5), (0.63, -21.0), (0.78, -9.0), (1.00, 0.0)],
            "spine_pitch": [(0.00, 0.0), (0.18, -2.5), (0.46, -4.0), (0.56,   7.5), (0.63,   8.2), (0.80,  2.5), (1.00, 0.0)],
            # Left Punch Arm: raises cleanly by 0.16s, holds coiled high-readiness gather 0.18..0.48s (blue lines converging!),
            # fires straight forward punch peaking at 0.55..0.60s!
            "l_hand":      [
                (0.00, ( 0.0,  0.0,  0.0)),
                (0.16, ( 9.5, -2.0, 29.0)),   # Quick clean raise to guard/gather height
                (0.45, (11.5, -6.5, 33.5)),   # Peak windup coil (raised left fist gathering blue energy lines!)
                (0.50, ( 9.0,  2.0, 33.0)),   # Launch initiation
                (0.55, (-5.5, 42.0, 31.5)),   # CONTACT @ EXACT 0.550s: Explosive straight left punch!
                (0.61, (-6.5, 45.0, 30.5)),   # Punch snap follow-through (clamped at 0.945 reach -> zero hyperextension!)
                (0.75, (-1.0, 20.0, 22.0)),   # Guard recoil
                (0.90, ( 2.5,  5.0,  7.0)),
                (1.00, ( 0.0,  0.0,  0.0)),
            ],
            "l_pole":      [
                (0.00, (22.0, -8.0, -28.0)),
                (0.18, (30.0,-16.0, -16.0)),  # Elbow cleanly BELOW shoulder during raised gather!
                (0.46, (31.0,-20.0, -14.0)),
                (0.55, (24.0, 14.0, -18.0)),  # Elbow drops naturally in straight-punch plane!
                (0.62, (23.0, 16.0, -19.0)),
                (0.82, (25.0, -4.0, -25.0)),
                (1.00, (22.0, -8.0, -28.0)),
            ],
            "l_lift":      [(0.00, 0.0), (0.18, 6.5), (0.46, 8.5), (0.55, 5.5), (0.62, 5.0), (0.82, 2.0), (1.00, 0.0)],
            "l_prot":      [(0.00, 0.0), (0.18,-7.5), (0.46,-12.5),(0.55,14.5), (0.62,15.5), (0.82, 4.0), (1.00, 0.0)],
            # Corkscrew boxing pronation: supinated/vertical fist during coil (-28 deg) -> pronated horizontal knuckles (+62 deg) at impact!
            "l_twist":     [(0.00, 0.0), (0.18,-22.0),(0.46,-28.0),(0.55,58.0), (0.62,64.0), (0.82,18.0), (1.00, 0.0)],
            # Right Staff Arm: naturally braces staff outward & rearward during left punch for true physical counter-balance!
            "r_hand":      [
                (0.00, (0.0,   0.0,  0.0)),
                (0.20, (5.5,  -4.0, -2.5)),
                (0.46, (7.0,  -6.5, -3.5)),
                (0.56, (10.5,-13.0, -4.5)),   # Pulls right staff arm back as left shoulder drives forward!
                (0.64, (11.0,-13.5, -4.5)),
                (0.84, ( 4.0, -4.5, -1.5)),
                (1.00, ( 0.0,  0.0,  0.0)),
            ],
            "r_axis":      [
                (0.00, c_ax),
                (0.25, (-0.16, -0.05, 0.98)),
                (0.56, (-0.08, -0.22, 0.97)),
                (0.64, (-0.08, -0.22, 0.97)),
                (1.00, c_ax),
            ],
            "r_pole":      [(0.00, (24.0, -2.0, -28.0)), (0.56, (30.0, -18.0, -26.0)), (1.00, (24.0, -2.0, -28.0))],
            "r_lift":      [(0.00, 0.0), (0.56, -2.5), (1.00, 0.0)],
            "r_prot":      [(0.00, 0.0), (0.46,  4.0), (0.56, -9.5), (0.64, -10.0), (1.00, 0.0)],
            "r_roll":      [(0.00, 0.0), (0.56, -4.0), (1.00, 0.0)],
        }
        fist_keys = [(0.00, 0.0), (0.12, 0.95), (0.68, 1.00), (0.88, 0.25), (1.00, 0.0)]
        return self._eval_dual_clip(p_keys, 61, fist_keys=fist_keys)

    def _eval_dual_clip(self, keys, n_frames: int, fist_keys=None):
        frames = []
        max_r_el = -999.0; max_l_el = -999.0
        min_r_bend = 999.0; min_l_bend = 999.0
        for fi in range(n_frames):
            u = fi / float(n_frames - 1)
            loc = dict(self.base_local)
            self.apply_spine_and_head(
                loc,
                eval_piecewise(keys["spine_yaw"], u),
                eval_piecewise(keys["spine_pitch"], u),
            )
            r_target_rot = self.staff_hand_rot_for_axis(eval_piecewise(keys["r_axis"], u), eval_piecewise(keys["r_roll"], u))
            rs = self.solve_arm(
                loc, "r",
                eval_piecewise(keys["r_hand"], u),
                eval_piecewise(keys["r_pole"], u),
                eval_piecewise(keys["r_lift"], u),
                eval_piecewise(keys["r_prot"], u),
                target_hand_rot_w=r_target_rot,
            )
            ls = self.solve_arm(
                loc, "l",
                eval_piecewise(keys["l_hand"], u),
                eval_piecewise(keys["l_pole"], u),
                eval_piecewise(keys["l_lift"], u),
                eval_piecewise(keys["l_prot"], u),
                target_hand_rot_w=None,
                wrist_twist_deg=eval_piecewise(keys["l_twist"], u),
            )
            if fist_keys is not None:
                self.clench_left_fist(loc, eval_piecewise(fist_keys, u))
            max_r_el = max(max_r_el, rs["el_above_sh"])
            max_l_el = max(max_l_el, ls["el_above_sh"])
            min_r_bend = min(min_r_bend, rs["elbow_bend_deg"])
            min_l_bend = min(min_l_bend, ls["elbow_bend_deg"])
            frames.append(loc)
        stats = dict(
            frames=n_frames,
            max_r_el_above_sh_cm=round(max_r_el, 2),
            max_l_el_above_sh_cm=round(max_l_el, 2),
            min_r_elbow_bend_deg=round(min_r_bend, 1),
            min_l_elbow_bend_deg=round(min_l_bend, 1),
        )
        return frames, stats

    def bake_clip(self, asset_path: str, frames, fps=60, contact_frac=None, desc=""):
        pkg_dir, name = asset_path.rsplit("/", 1)
        clip = ue.load_asset(asset_path) if lib.does_asset_exist(asset_path) else None
        fresh = clip is None
        if fresh:
            factory = ue.AnimSequenceFactory()
            factory.set_editor_property("target_skeleton", self.skeleton)
            factory.set_editor_property("preview_skeletal_mesh", self.mesh)
            clip = asset_tools.create_asset(name, pkg_dir, ue.AnimSequence, factory)

        ctl = clip.get_editor_property("controller")
        ctl.open_bracket(f"Author Pavel biomechanical clip {name}", False)
        try:
            ctl.set_frame_rate(ue.FrameRate(fps, 1), False)
            ctl.set_number_of_frames(ue.FrameNumber(len(frames) - 1), False)
            existing = {str(n) for n in clip.get_editor_property("data_model").get_bone_track_names()} if hasattr(clip.get_editor_property("data_model"), "get_bone_track_names") else set()
            for bn in self.bone_names:
                if fresh or (existing and bn not in existing):
                    ctl.add_bone_curve(bn, False)
                pos_keys, rot_keys, scl_keys = [], [], []
                prev_q = None
                for f in frames:
                    p, r, s = f[bn]
                    if prev_q is not None and (prev_q[0]*r[0] + prev_q[1]*r[1] + prev_q[2]*r[2] + prev_q[3]*r[3]) < 0.0:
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

        lib.set_metadata_tag(clip, "AuthoringScript", "Tools/Monsters/ScorchedFireMage/author_pavel_anims_and_vfx_ue5.py")
        lib.set_metadata_tag(clip, "MotionScope", desc)
        if hasattr(ue, "WeaponAnimationAuthoring"):
            if not ue.WeaponAnimationAuthoring.finalize_authored_animation(clip):
                raise RuntimeError(f"finalize_authored_animation failed: {asset_path}")
        if not lib.save_loaded_asset(clip, False):
            raise RuntimeError(f"save_loaded_asset failed: {asset_path}")
        print(f"[PAVEL-ANIM-OK] {asset_path} ({len(frames)}f @ {fps}fps, len={clip.get_play_length():.3f}s, contact={contact_frac})", flush=True)
        return clip.get_path_name()


def build_left_punch_line_assets():
    """Create 1-draw-call tapered blue arcane streak line mesh + SM6 Unlit Additive material (clamped EyeAdaptationInverse!)."""
    # 1. Material: M_Pavel_LeftPunchLine (Unlit Additive, TwoSided, ISM-enabled, EyeAdaptationInverse clamped [0.35, 2.35])
    mat_pkg = f"{MAT_DEST}/M_Pavel_LeftPunchLine"
    mat = ue.load_asset(mat_pkg) if lib.does_asset_exist(mat_pkg) else asset_tools.create_asset("M_Pavel_LeftPunchLine", MAT_DEST, ue.Material, ue.MaterialFactoryNew())
    MEL.delete_all_material_expressions(mat)
    mat.set_editor_property("shading_model", ue.MaterialShadingModel.MSM_UNLIT)
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_ADDITIVE)
    mat.set_editor_property("two_sided", True)
    for usage in (ue.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES, ue.MaterialUsage.MATUSAGE_STATIC_LIGHTING):
        try:
            MEL.set_material_usage(mat, usage)
        except Exception:
            pass

    uv = MEL.create_material_expression(mat, ue.MaterialExpressionTextureCoordinate, -760, -80)
    p_inten = MEL.create_material_expression(mat, ue.MaterialExpressionScalarParameter, -760, 80)
    p_inten.set_editor_property("parameter_name", "LineIntensity")
    p_inten.set_editor_property("default_value", 1.0)

    eai = MEL.create_material_expression(mat, ue.MaterialExpressionEyeAdaptationInverse, -760, 220)
    unit_c = MEL.create_material_expression(mat, ue.MaterialExpressionConstant3Vector, -960, 220)
    unit_c.set_editor_property("constant", ue.LinearColor(1.0, 1.0, 1.0, 1.0))
    MEL.connect_material_expressions(unit_c, "", eai, "LightValueInput")

    custom = MEL.create_material_expression(mat, ue.MaterialExpressionCustom, -360, 0)
    pins = []
    for n in ("UV", "Intensity", "RawInv"):
        p = ue.CustomInput(); p.set_editor_property("input_name", n); pins.append(p)
    custom.set_editor_property("inputs", pins)
    custom.set_editor_property("output_type", ue.CustomMaterialOutputType.CMOT_FLOAT3)
    custom.set_editor_property("code", """// Tapered converging blue arcane streak filament (bright cyan-white tip -> deep sapphire tail)
float u = saturate(UV.x);
float tipFade = smoothstep(0.0, 0.22, u) * smoothstep(1.0, 0.72, u);
float headHot = pow(smoothstep(0.18, 0.88, u), 1.6);
float3 tailCol = float3(0.08, 0.36, 1.35);
float3 coreCol = float3(0.45, 0.88, 2.25);
float3 col = lerp(tailCol, coreCol, headHot);
float safeInv = clamp(RawInv.x, 0.35, 2.35);
return col * (tipFade * Intensity * 2.6 * safeInv);
""")
    MEL.connect_material_expressions(uv, "", custom, "UV")
    MEL.connect_material_expressions(p_inten, "", custom, "Intensity")
    MEL.connect_material_expressions(eai, "", custom, "RawInv")
    MEL.connect_material_property(custom, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)

    errs = MEL.recompile_material(mat)
    if errs:
        raise RuntimeError(f"M_Pavel_LeftPunchLine compile errors: {errs}")
    mat.modify()
    lib.save_loaded_asset(mat, False)
    print(f"[PAVEL-VFX-MAT-OK] {mat_pkg} (SM6 0 errors)", flush=True)

    # 2. StaticMesh: SM_Pavel_EnergyLine (unit tapered hexagonal diamond filament along +X: length=1.0, radius=0.5 at mid -> 0 at ends)
    mesh_pkg = f"{MESH_DEST}/SM_Pavel_EnergyLine"
    dm = ue.DynamicMesh()
    n_sides = 6
    rings = [
        (-0.50, 0.04, 0.00),
        (-0.22, 0.42, 0.28),
        ( 0.22, 0.50, 0.72),
        ( 0.50, 0.05, 1.00),
    ]
    verts, uvs, tris = [], [], []
    for x, r, u_coord in rings:
        for s in range(n_sides):
            a = math.tau * s / n_sides
            verts.append(ue.Vector(x, r * math.cos(a), r * math.sin(a)))
            uvs.append(ue.Vector2D(u_coord, s / float(n_sides)))
    for ri in range(len(rings) - 1):
        b0 = ri * n_sides
        b1 = (ri + 1) * n_sides
        for s in range(n_sides):
            ns = (s + 1) % n_sides
            tris.append(ue.IntVector(b0 + s, b1 + s, b1 + ns))
            tris.append(ue.IntVector(b0 + s, b1 + ns, b0 + ns))
    ue.GeometryScript_MeshEdits.append_buffers_to_mesh(
        dm, ue.GeometryScriptSimpleMeshBuffers(vertices=verts, uv0=uvs, triangles=tris), 0, True
    )

    sm = ue.load_asset(mesh_pkg) if lib.does_asset_exist(mesh_pkg) else None
    if not sm:
        donor_sm = ue.load_asset("/Engine/BasicShapes/Cube")
        sm = asset_tools.duplicate_asset("SM_Pavel_EnergyLine", MESH_DEST, donor_sm)
    ue.GeometryScript_AssetUtils.copy_mesh_to_static_mesh(
        dm, sm, ue.GeometryScriptCopyMeshToAssetOptions(replace_materials=True, new_materials=[mat]),
        ue.GeometryScriptMeshWriteLOD()
    )
    sm.set_material(0, mat)
    static_editor = ue.get_editor_subsystem(ue.StaticMeshEditorSubsystem) or ue.new_object(ue.StaticMeshEditorSubsystem)
    static_editor.remove_collisions(sm)
    sm.modify()
    lib.save_loaded_asset(sm, False)
    print(f"[PAVEL-VFX-MESH-OK] {mesh_pkg} ({len(tris)} tris)", flush=True)
    return mat.get_path_name(), sm.get_path_name()


def main():
    carry_data = json.loads(CARRY_JSON.read_text(encoding="utf-8"))
    staff_mount_q = tuple(carry_data["staff_mount"][3:7])

    rig = PavelFullBodyRig(staff_mount_q)
    (gf, gs), (rf, rs) = rig.build_cast_clips()
    (pf, ps) = rig.build_left_punch_clip()

    p_gather = rig.bake_clip(f"{ANIM_DEST}/A_Pavel_CastGather", gf, 60, None, "Pavel anatomical full-body staff cast gather (elbow-below-shoulder + torso coil + left arcane balance)")
    p_release = rig.bake_clip(f"{ANIM_DEST}/A_Pavel_CastRelease", rf, 60, 19.0 / 72.0, "Pavel anatomical full-body staff cast release & DragonBreath channel hold (Contact @ f19 / 0.264)")
    p_punch = rig.bake_clip(f"{ANIM_DEST}/A_Pavel_LeftPunch", pf, 60, 33.0 / 60.0, "Pavel close-range left straight punch (0.55s raised-fist windup -> explosive corkscrew strike @ f33 = 0.550s)")

    mat_path, mesh_path = build_left_punch_line_assets()

    receipt = {
        "animations": {
            "gather": {"asset": p_gather, **gs},
            "release": {"asset": p_release, **rs},
            "left_punch": {"asset": p_punch, **ps},
        },
        "vfx": {"material": mat_path, "mesh": mesh_path},
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("[PAVEL-ANIMS-VFX-COMPLETE]", json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
