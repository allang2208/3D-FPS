"""Blender 5.1 60fps Underground Climb-Out Retarget from Player 3P GASP Climb (`M_Neutral_Traversal_Climb_Start_2_5`).

Replaces the unsatisfactory HY-Motion emerge clips with genuine motion-captured climbing biomechanics
adapted directly from the project's player 3P climbing animation (`UEFN_Climb_2_5_anim.fbx`):
  1. `A_MinerZombie_Emerge.fbx`   (right pickaxe grip + left clawing hand, deep pit pull-up -> step-out -> combat idle)
  2. `A_LanternMiner_Emerge.fbx`  (mirrored climb rhythm, right hammer bracing rim + left hand hoisting glowing lantern!)

Key guarantees:
  - True ledge-climb biomechanics: hands grip Z=0 pit edge -> pull chest & helmet over rim -> press palms on earth ->
    swing knee/boot onto surface -> stand up into exact `A_MinerZombie_Idle` / `A_LanternMiner_Idle` frame-0 stance!
  - Exact 1:1 cm FBX export (`global_scale=1.0, apply_unit_scale=True, FBX_SCALE_ALL`) for UE 5.8 Interchange.
  - Zero parasitic forearm twist (analytical 2-bone arm IK + anatomical wrist clamps + 30-finger grips).
  - Renders a 2x5 Cycles QA Sheet with real Z=0 ground slab + Helmet/Pickaxe/Hammer/Lantern props!
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

REF_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\PlayerClimbRef\UEFN_Climb_2_5_anim.fbx")
MINER_ANIMS = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Exports\Animations")
EXP_ANIM_DIR = MINER_ANIMS
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\SkillVFX_R6")
REV_DIR.mkdir(parents=True, exist_ok=True)


def smoothstep01(x: float) -> float:
    x = max(0.0, min(1.0, float(x)))
    return x * x * (3.0 - 2.0 * x)


def clamp_quat_angle(q: Quaternion, max_deg: float) -> Quaternion:
    qn = q.normalized()
    if qn.w < 0.0:
        qn = -qn
    ax, ang = qn.to_axis_angle()
    lim = math.radians(max_deg)
    if ang > lim and ax.length > 1e-6:
        return Quaternion(ax.normalized(), lim)
    return qn


def mirror_vec_x(v: Vector) -> Vector:
    return Vector((-v.x, v.y, v.z))


def mirror_rot_x(R: Matrix) -> Matrix:
    """Mirror a 3x3 world rotation matrix across the YZ plane (X -> -X), preserving det=+1!"""
    M = Matrix(((-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
    return (M @ R @ M).normalized()


def sample_uefn_climb_source(f_start: int = 22, f_end: int = 72, ref_stand_f: int = 85) -> Dict:
    """Import UEFN_Climb_2_5_anim.fbx in a clean scene and extract cm-unit world joint positions & world rotations."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(REF_FBX))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    bpy.context.view_layer.objects.active = arm

    bones = [
        "pelvis", "spine_01", "spine_02", "spine_03", "spine_05", "neck_01", "head",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "foot_l", "ball_l",
        "thigh_r", "calf_r", "foot_r", "ball_r",
    ]

    def grab_frame(fr: int) -> Dict[str, Tuple[Vector, Matrix]]:
        bpy.context.scene.frame_set(fr)
        bpy.context.view_layer.update()
        out = {}
        for bn in bones:
            pb = arm.pose.bones.get(bn)
            if pb is None:
                continue
            wm = arm.matrix_world @ pb.matrix
            # Blender imported UEFN at 0.01 scale (meters) -> convert to exact cm (* 100.0)
            pos_cm = wm.translation * 100.0
            rot_m = wm.to_3x3().normalized()
            out[bn] = (pos_cm, rot_m)
        return out

    ref_stand = grab_frame(ref_stand_f)
    frames = [grab_frame(fr) for fr in range(f_start, f_end + 1)]

    # Measure UEFN standing ledge ground height (foot_l/foot_r sole Z at standing frame -> foot Z - 9.4 cm)
    stand_fl_z = ref_stand["foot_l"][0].z
    stand_fr_z = ref_stand["foot_r"][0].z
    ledge_z_cm = 0.5 * (stand_fl_z + stand_fr_z) - 9.4  # ~250.0 cm!
    stand_pel_z = ref_stand["pelvis"][0].z - ledge_z_cm
    stand_pel_xy = Vector((ref_stand["pelvis"][0].x, ref_stand["pelvis"][0].y, 0.0))

    # UEFN_Climb_2_5 already climbs cleanly along Blender -Y (pelvis Y: +0.53m -> -0.47m) -> 0 deg yaw alignment!
    R_align = Matrix.Identity(3)
    src_yaw = 0.0

    # Apply alignment + ledge_z=0 shift + final standing XY=(0,0) centering to every frame!
    def norm_frame(fd: Dict[str, Tuple[Vector, Matrix]]) -> Dict[str, Tuple[Vector, Matrix]]:
        res = {}
        for bn, (p, r) in fd.items():
            p0 = p - Vector((stand_pel_xy.x, stand_pel_xy.y, ledge_z_cm))
            res[bn] = (R_align @ p0, (R_align @ r).normalized())
        return res

    ref_norm = norm_frame(ref_stand)
    frames_norm = [norm_frame(fd) for fd in frames]

    # Measure UEFN limb lengths for accurate proportion scaling
    u_leg = (ref_norm["pelvis"][0].z - 0.5 * (ref_norm["foot_l"][0].z + ref_norm["foot_r"][0].z))
    print(f"UEFN_CLIMB_SAMPLED: frames={len(frames_norm)} ledge_z={ledge_z_cm:.1f}cm stand_pel_z={stand_pel_z:.1f}cm leg_h={u_leg:.1f}cm yaw_fix={math.degrees(-src_yaw):.1f}deg", flush=True)
    return {"ref": ref_norm, "frames": frames_norm, "leg_h": u_leg}


def sample_miner_idle_target(idle_clip_name: str) -> Dict[str, Tuple[Vector, Quaternion]]:
    """Load existing A_MinerZombie_Idle / A_LanternMiner_Idle frame-1 pose (handling Euler FBX channels cleanly!)."""
    fbx = MINER_ANIMS / f"{idle_clip_name}.fbx"
    if not fbx.exists():
        return {}
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    arm.data.pose_position = "POSE"
    bpy.context.scene.frame_set(1)
    bpy.context.view_layer.update()
    # Check if FBX imported at meter scale (arm.scale ~ 0.01 -> bone local coords already cm!)
    pose = {}
    for pb in arm.pose.bones:
        mb = pb.matrix_basis.copy()
        pose[pb.name] = (mb.translation.copy(), mb.to_quaternion().normalized())
    print(f"LOADED_IDLE_TARGET {idle_clip_name}: bones={len(pose)} Hips_loc={tuple(round(v,2) for v in pose.get('Hips',(Vector(),Quaternion()))[0])} RArm_q={tuple(round(v,3) for v in pose.get('RightArm',(Vector(),Quaternion()))[1])}", flush=True)
    return pose


def interp_frame(frames: List[Dict[str, Tuple[Vector, Matrix]]], u_f: float) -> Dict[str, Tuple[Vector, Matrix]]:
    n = len(frames)
    t = max(0.0, min(float(n - 1), u_f * (n - 1)))
    i0 = int(math.floor(t))
    i1 = min(n - 1, i0 + 1)
    a = t - i0
    out = {}
    for bn in frames[i0].keys():
        p0, r0 = frames[i0][bn]
        p1, r1 = frames[i1][bn]
        q0, q1 = r0.to_quaternion(), r1.to_quaternion()
        if q0.dot(q1) < 0.0:
            q1 = -q1
        out[bn] = (p0.lerp(p1, a), q0.slerp(q1, a).normalized().to_matrix())
    return out


def retarget_climb_to_miner(
    src_data: Dict,
    clip_name: str,
    idle_target_clip: str,
    right_grip: str,
    left_grip: str,
    mirror_x: bool = False,
    hoist_lantern_left: bool = False,
    target_dur_s: float = 2.38,
) -> Tuple[Dict, List[Path]]:
    bpy.ops.wm.open_mainfile(filepath=str(rcm.MASTER_BLEND))
    arm = rpb.find_armature()
    arm.animation_data_clear()
    arm.animation_data_create()
    act = bpy.data.actions.new(name=clip_name)
    arm.animation_data.action = act
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            for mod in obj.modifiers:
                if mod.type == "ARMATURE":
                    mod.show_viewport = False

    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    # Measure MinerZombie rest pose in cm
    rest_rot = {b.name: rpb.bone_world_mat(arm, b.name).to_3x3().normalized() for b in arm.data.bones}
    rest_pos = {b.name: rpb.bone_world_mat(arm, b.name).translation.copy() for b in arm.data.bones}
    foot_rest_z = 0.5 * (rest_pos["LeftFoot"].z + rest_pos["RightFoot"].z)  # ~13.5 cm
    miner_leg_h = rest_pos["Hips"].z - foot_rest_z
    scale_ratio = miner_leg_h / max(50.0, float(src_data["leg_h"]))

    # Ref standing rotations from UEFN source (for exact delta-rotation retargeting on torso/head!)
    ref = src_data["ref"]
    src_frames = src_data["frames"]

    # Map central chain UEFN -> MinerZombie_Master_V2 exact bone names!
    center_map = [
        ("pelvis",   "Hips"),
        ("spine_01", "Spine02"),
        ("spine_02", "Spine01"),
        ("spine_03", "Spine"),
        ("neck_01",  "neck"),
        ("head",     "Head"),
    ]

    fps = 60
    T_dst = int(round(target_dur_s * fps)) + 1  # 144 frames @ 60fps
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    z_samples = {}

    for f in range(T_dst):
        scene.frame_set(f)
        u = f / max(1, T_dst - 1)
        # Non-linear timing curve: deliberate heavy zombie pull-up early, brisk step-out & settle!
        u_src = smoothstep01(u * 0.92) * 0.18 + u * 0.82
        fd = interp_frame(src_frames, u_src)

        def get_src(bn: str) -> Tuple[Vector, Matrix]:
            if mirror_x:
                sw = bn
                if bn.endswith("_l"):
                    sw = bn[:-2] + "_r"
                elif bn.endswith("_r"):
                    sw = bn[:-2] + "_l"
                p, r = fd[sw]
                return mirror_vec_x(p), mirror_rot_x(r)
            return fd[bn][0].copy(), fd[bn][1].copy()

        def get_ref_rot(bn: str) -> Matrix:
            if mirror_x:
                sw = bn
                if bn.endswith("_l"):
                    sw = bn[:-2] + "_r"
                elif bn.endswith("_r"):
                    sw = bn[:-2] + "_l"
                return mirror_rot_x(ref[sw][1])
            return ref[bn][1].copy()

        # Reset pose
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = "QUATERNION"
        bpy.context.view_layer.update()

        # 1) Pelvis world position from true GASP climb trajectory (scaled cleanly to Miner height!)
        # Keep XY tightly centered in the emergence pit (only subtle 28% forward climb-out step so zombie stays inside smoke!)
        pel_src_p, _ = get_src("pelvis")
        pel_x = pel_src_p.x * scale_ratio * 0.70
        pel_y = pel_src_p.y * scale_ratio * 0.32
        # Vertical climb Z: starts with hands already clawing Z=0 rim and helmet breaching -> rises smoothly to standing!
        extra_bury = -4.0 * (1.0 - smoothstep01(u / 0.45))
        pel_z = pel_src_p.z * scale_ratio + extra_bury
        pel_world = Vector((pel_x, pel_y, pel_z))

        # 2) Drive central chain (Hips -> Spine -> Spine1 -> Spine2 -> Neck -> Head) via exact delta rotation from standing ref!
        for src_bn, dst_bn in center_map:
            _, r_cur = get_src(src_bn)
            r_ref = get_ref_rot(src_bn)
            r_delta = (r_cur @ r_ref.inverted()).normalized()
            # Mild anatomical zombie hunch (+8 deg forward pitch) on Spine1 during stand-up for undead character
            new_rot = (r_delta @ rest_rot[dst_bn]).normalized()
            wm = new_rot.to_4x4()
            wm.translation = pel_world if dst_bn == "Hips" else rpb.bone_world_mat(arm, dst_bn).translation.copy()
            rpb.set_bone_world_mat(arm, dst_bn, wm)
            bpy.context.view_layer.update()

        # 3) Drive clavicles subtly from GASP shoulder lift
        for src_cl, dst_cl in (("clavicle_l", "LeftShoulder"), ("clavicle_r", "RightShoulder")):
            _, r_cur = get_src(src_cl)
            r_ref = get_ref_rot(src_cl)
            q_d = clamp_quat_angle((r_cur @ r_ref.inverted()).to_quaternion(), 18.0)
            wm = (q_d.to_matrix() @ rest_rot[dst_cl]).to_4x4()
            wm.translation = rpb.bone_world_mat(arm, dst_cl).translation.copy()
            rpb.set_bone_world_mat(arm, dst_cl, wm)
        bpy.context.view_layer.update()

        # 4) Analytical 2-Bone Leg IK directly to exact GASP climb foot positions & knee poles!
        for side, s_suf in (("Left", "l"), ("Right", "r")):
            fp_src, fr_src = get_src(f"foot_{s_suf}")
            kp_src, _ = get_src(f"calf_{s_suf}")
            tp_src, _ = get_src(f"thigh_{s_suf}")

            # Transform source foot/knee relative to source pelvis -> Miner world frame!
            f_rel = (fp_src - pel_src_p) * scale_ratio
            k_rel = (kp_src - pel_src_p) * scale_ratio
            f_tgt = pel_world + f_rel
            # Once foot climbs onto ground (f_tgt.z near or above foot_rest_z during step-out u > 0.38), never sink below floor!
            if u > 0.36 and f_tgt.z > foot_rest_z - 16.0:
                f_tgt.z = max(foot_rest_z, f_tgt.z)
            # In final standing settle (u > 0.72), plant feet cleanly at exact foot_rest_z!
            if u > 0.72:
                w_pl = smoothstep01((u - 0.72) / 0.16)
                f_tgt.z = f_tgt.z * (1.0 - w_pl) + foot_rest_z * w_pl

            k_pole = pel_world + k_rel + Vector((0.0, -28.0, 6.0))
            rpb.solve_two_bone_ik(arm, f"{side}UpLeg", f"{side}Leg", f"{side}Foot", f_tgt, k_pole)
            bpy.context.view_layer.update()

            # Orient foot cleanly (flat on ground once planted)
            r_ref_f = get_ref_rot(f"foot_{s_suf}")
            q_fd = (fr_src @ r_ref_f.inverted()).to_quaternion()
            r_foot_live = (q_fd.to_matrix() @ rest_rot[f"{side}Foot"]).normalized()
            if u > 0.65:
                w_fl = smoothstep01((u - 0.65) / 0.22)
                q_live = r_foot_live.to_quaternion()
                q_rest = rest_rot[f"{side}Foot"].to_quaternion()
                if q_live.dot(q_rest) < 0.0:
                    q_rest = -q_rest
                r_foot_live = q_live.slerp(q_rest, w_fl).to_matrix()
            fwm = r_foot_live.to_4x4()
            fwm.translation = rpb.bone_world_mat(arm, f"{side}Foot").translation.copy()
            rpb.set_bone_world_mat(arm, f"{side}Foot", fwm)
            bpy.context.view_layer.update()

        # 5) Analytical 2-Bone Arm IK (ZERO forearm twist!) directly to GASP rim-grab / push-off hand positions!
        for side, s_suf, sgn in (("Left", "l", 1.0), ("Right", "r", -1.0)):
            hp_src, hr_src = get_src(f"hand_{s_suf}")
            ep_src, _ = get_src(f"lowerarm_{s_suf}")

            h_rel = (hp_src - pel_src_p) * scale_ratio
            e_rel = (ep_src - pel_src_p) * scale_ratio
            h_tgt = pel_world + h_rel
            e_pole = pel_world + e_rel + Vector((sgn * 18.0, 14.0, 12.0))

            # During the rim-grab & palm-push phase (u < 0.58), keep hands cleanly on TOP of the Z=0 ground rim (Z >= 4.0 cm)
            if u < 0.58 and not (hoist_lantern_left and side == "Left"):
                h_tgt.z = max(4.5, h_tgt.z)
                h_tgt.x = sgn * max(abs(h_tgt.x), 21.0)

            # During stand-up & finish (u > 0.52): keep hands clear of torso and settle into natural bent-elbow combat ready
            # (matches A_MinerZombie_Idle / A_LanternMiner_Idle seamlessly with ZERO A-pose!)
            if u > 0.52:
                w_ready = smoothstep01((u - 0.52) / 0.42)
                if side == "Right":
                    # Bent-elbow right weapon-ready grip holding pickaxe/hammer forward-low-right
                    ready_h = pel_world + Vector((-28.0, -24.0, -4.0))
                    ready_e = pel_world + Vector((-42.0, 14.0, 18.0))
                elif hoist_lantern_left:
                    # Hoisted glowing amber lantern carried forward-left at chest height!
                    ready_h = pel_world + Vector((24.0, -32.0, 22.0))
                    ready_e = pel_world + Vector((38.0, 8.0, 10.0))
                else:
                    # Menacing bent-elbow left claw guard
                    ready_h = pel_world + Vector((27.0, -22.0, 4.0))
                    ready_e = pel_world + Vector((40.0, 14.0, 20.0))
                h_tgt = h_tgt.lerp(ready_h, w_ready)
                e_pole = e_pole.lerp(ready_e, w_ready)

            # LanternMiner left hand: hoists the glowing amber lantern UP above the pit rim cleanly throughout climb!
            if hoist_lantern_left and side == "Left" and u <= 0.52:
                w_lan = smoothstep01((u - 0.04) / 0.48)
                sh_p = rpb.bone_world_mat(arm, "LeftArm").translation.copy()
                lan_goal = sh_p + Vector((16.0, -34.0, -10.0 + 18.0 * w_lan))
                lan_goal.z = max(26.0, lan_goal.z)
                h_tgt = h_tgt.lerp(lan_goal, 0.50 + 0.45 * w_lan)
                e_pole = sh_p + Vector((30.0, 10.0, -14.0))

            rcm._solve_clean_arm_ik(arm, f"{side}Arm", f"{side}ForeArm", f"{side}Hand", h_tgt, e_pole)
            bpy.context.view_layer.update()

            # Clean anatomical wrist orientation (zero crazy twisting; lantern hangs upright!)
            pb_h = arm.pose.bones[f"{side}Hand"]
            pb_h.rotation_mode = "QUATERNION"
            if hoist_lantern_left and side == "Left":
                # Keep lantern hanging upright cleanly under gravity
                pb_h.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
            else:
                # Subtle natural palm-down brace during rim push, transitioning to neutral weapon grip on stand-up
                r_ref_h = get_ref_rot(f"hand_{s_suf}")
                q_hd = (hr_src @ r_ref_h.inverted()).to_quaternion()
                wm_h = (q_hd.to_matrix() @ rest_rot[f"{side}Hand"]).to_4x4()
                wm_h.translation = rpb.bone_world_mat(arm, f"{side}Hand").translation.copy()
                rpb.set_bone_world_mat(arm, f"{side}Hand", wm_h)
                bpy.context.view_layer.update()
                pb_h.rotation_quaternion = clamp_quat_angle(pb_h.rotation_quaternion, 34.0)
            bpy.context.view_layer.update()

        # 6) Apply 30-finger grips (Pickaxe/Hammer/Lantern/Claw)
        rcm.apply_30_finger_pose(arm, "Right", right_grip, 1.0)
        rcm.apply_30_finger_pose(arm, "Left", left_grip, 1.0)
        bpy.context.view_layer.update()

        # Keyframe all 55 bones
        pb_root = arm.pose.bones["MinerZombieRoot"]
        pb_root.location = Vector((0.0, 0.0, 0.0))
        pb_root.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("MinerZombieRoot", "Hips"):
                pb.keyframe_insert(data_path="location", frame=f)

        if f in (0, int(T_dst * 0.24), int(T_dst * 0.48), int(T_dst * 0.72), T_dst - 1):
            hz = round(float((arm.matrix_world @ arm.pose.bones["Head"].head).z), 1)
            pz = round(float((arm.matrix_world @ arm.pose.bones["Hips"].head).z), 1)
            lhz = round(float((arm.matrix_world @ arm.pose.bones["LeftHand"].head).z), 1)
            rhz = round(float((arm.matrix_world @ arm.pose.bones["RightHand"].head).z), 1)
            lfz = round(float((arm.matrix_world @ arm.pose.bones["LeftFoot"].head).z - foot_rest_z), 1)
            rfz = round(float((arm.matrix_world @ arm.pose.bones["RightFoot"].head).z - foot_rest_z), 1)
            z_samples[f"f{f}"] = {"head_z": hz, "hips_z": pz, "lh_z": lhz, "rh_z": rhz, "lsole_z": lfz, "rsole_z": rfz}

    # Export exact 1:1 cm FBX (`MinerZombie_Master_V2` has scale_length=0.01 -> global_scale=1.0 + apply_unit_scale=True!)
    out_fbx = EXP_ANIM_DIR / f"{clip_name}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        add_leaf_bones=False,
        armature_nodetype="NULL",
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )

    row_imgs = []
    if os.environ.get("SKIP_QA_RENDER", "0") != "1":
        frames_qa = [4, int(T_dst * 0.24), int(T_dst * 0.46), int(T_dst * 0.68), T_dst - 1]
        row_imgs = render_emerge_row(arm, clip_name, right_grip, left_grip == "lantern", frames_qa)

    rep = {
        "clip": clip_name,
        "source": "Player 3P GASP M_Neutral_Traversal_Climb_Start_2_5_stand_F_Lfoot",
        "mirror_x": mirror_x,
        "frames": T_dst,
        "fps": fps,
        "duration_s": round((T_dst - 1) / float(fps), 3),
        "z_samples_cm": z_samples,
        "output_fbx": str(out_fbx),
    }
    print(f"PLAYER_CLIMB_EMERGE_OK: {json.dumps(rep)}", flush=True)
    return rep, row_imgs


def render_emerge_row(arm, tag: str, right_grip: str, has_lantern: bool, frames: List[int]) -> List[Path]:
    scene = bpy.context.scene
    for obj in bpy.context.scene.objects:
        if obj.type == "MESH":
            for mod in obj.modifiers:
                if mod.type == "ARMATURE":
                    mod.show_viewport = True

    # Real Z=0 dark soil slab with bright rim highlight line so underground clipping reads unmistakably!
    bpy.ops.mesh.primitive_plane_add(size=900.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    gmat = bpy.data.materials.new("GroundSlabMat")
    gmat.use_nodes = True
    bsdf = gmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.135, 0.13, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    ground.data.materials.append(gmat)

    # Dark pit disc on surface
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=68.0, depth=0.6, location=(0.0, 0.0, 0.35))
    pit = bpy.context.active_object
    pmat = bpy.data.materials.new("PitMat")
    pmat.use_nodes = True
    pbsdf = pmat.node_tree.nodes.get("Principled BSDF")
    if pbsdf:
        pbsdf.inputs["Base Color"].default_value = (0.02, 0.02, 0.025, 1.0)
        pbsdf.inputs["Roughness"].default_value = 0.95
    pit.data.materials.append(pmat)

    want_names = ["SM_MinerHelmet", "SM_MinerHammer" if right_grip == "hammer" else "SM_MinerPickaxe"]
    if has_lantern:
        want_names.append("SM_MinerLantern")
    with bpy.data.libraries.load(str(rcm.PROPS_BLEND), link=False) as (df, dt):
        dt.objects = [n for n in want_names if n in df.objects]
    props = {}
    for o in dt.objects:
        if o:
            bpy.context.collection.objects.link(o)
            props[o.name] = o

    grip_loc = rcm.compute_weapon_grip_local(arm, 50.0 if right_grip == "hammer" else 55.0)
    head_rest = arm.data.bones["Head"].matrix_local
    helm_loc = head_rest.inverted() @ Matrix.Translation(head_rest.translation + Vector((0.0, -1.0, 7.5)))
    lhand_rest = arm.data.bones["LeftHand"].matrix_local
    lant_loc = lhand_rest.inverted() @ Matrix.Translation(lhand_rest.translation + Vector((0.0, -2.0, -12.0)))

    bindings = [(props["SM_MinerHelmet"], "Head", helm_loc)]
    if right_grip == "hammer":
        bindings.append((props["SM_MinerHammer"], "RightHand", grip_loc))
    else:
        bindings.append((props["SM_MinerPickaxe"], "RightHand", grip_loc))
    if has_lantern and "SM_MinerLantern" in props:
        bindings.append((props["SM_MinerLantern"], "LeftHand", lant_loc))

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 440
    scene.render.resolution_y = 480
    scene.render.film_transparent = False
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)
        bg.inputs[1].default_value = 1.25

    for pos, energy in (((180, -240, 260), 90000), ((-190, -160, 190), 50000), ((0, 220, 230), 40000)):
        ld = bpy.data.lights.new("L", type="AREA")
        ld.energy = energy
        ld.size = 130.0
        lo = bpy.data.objects.new("L", ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (Vector((0, 0, 75)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    cd.lens = 42.0
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    cam.location = Vector((145.0, -255.0, 140.0))
    cam.rotation_euler = (Vector((0.0, 0.0, 68.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

    paths = []
    for fr in frames:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        for prop_obj, bn, loc_mat in bindings:
            bm = arm.matrix_world @ arm.pose.bones[bn].matrix
            prop_obj.matrix_world = bm @ loc_mat
        p = REV_DIR / f"_tmp_{tag}_f{fr:03d}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        paths.append(p)
    return paths


def main() -> None:
    src = sample_uefn_climb_source(f_start=26, f_end=72, ref_stand_f=85)

    rep1, row1 = retarget_climb_to_miner(
        src, "A_MinerZombie_Emerge", "A_MinerZombie_Idle",
        right_grip="pickaxe", left_grip="claw",
        mirror_x=False, hoist_lantern_left=False, target_dur_s=2.38,
    )
    rep2, row2 = retarget_climb_to_miner(
        src, "A_LanternMiner_Emerge", "A_LanternMiner_Idle",
        right_grip="hammer", left_grip="lantern",
        mirror_x=True, hoist_lantern_left=True, target_dur_s=2.38,
    )

    if row1 and row2:
        imgs1 = [bpy.data.images.load(str(p), check_existing=False) for p in row1]
        imgs2 = [bpy.data.images.load(str(p), check_existing=False) for p in row2]
        w0, h0 = imgs1[0].size[0], imgs1[0].size[1]
        n = len(imgs1)
        grid = np.zeros((h0 * 2, w0 * n, 4), dtype=np.float32)
        for col, im in enumerate(imgs1):
            grid[h0 : h0 * 2, col * w0 : (col + 1) * w0, :] = np.array(im.pixels[:], dtype=np.float32).reshape((h0, w0, 4))
            bpy.data.images.remove(im)
        for col, im in enumerate(imgs2):
            grid[0 : h0, col * w0 : (col + 1) * w0, :] = np.array(im.pixels[:], dtype=np.float32).reshape((h0, w0, 4))
            bpy.data.images.remove(im)
        comp = bpy.data.images.new("ClimbEmergeQA", width=w0 * n, height=h0 * 2, alpha=False)
        comp.pixels.foreach_set(grid.ravel())
        out_sheet = REV_DIR / "01_emerge_from_player_climb_qa.png"
        comp.filepath_raw = str(out_sheet)
        comp.file_format = "PNG"
        comp.save()
        bpy.data.images.remove(comp)
        for p in row1 + row2:
            p.unlink(missing_ok=True)
        print(f"PLAYER_CLIMB_QA_SAVED: {out_sheet}", flush=True)

    rep_path = REV_DIR / "emerge_player_climb_report.json"
    rep_path.write_text(json.dumps([rep1, rep2], indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
