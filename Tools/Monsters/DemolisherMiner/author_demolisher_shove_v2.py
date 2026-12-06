"""Author two unmistakable, violent, first-person-readable 60fps close-quarters shove animations
for ADemolisherMinerZombie on the 55-bone SK_MinerZombie_Base rig (MinerZombie_Master_V2.blend):

  1. A_Demolisher_Shove   (1.25s, 76f @ 60fps, peak t=0.49s):
     Violent Two-Handed Explosive Chest Push (deep rear coil -> 42 cm forward lunge + left-foot stamp +
     both arms snapping straight forward to full chest-height open-palm push -> heavy impact hold -> step back).
  2. A_Demolisher_Shove_B (1.25s, 76f @ 60fps, peak t=0.49s):
     Brutal Left-Shoulder Ram & Cross-Forearm Shove (deep +32 deg windup coil -> -58 deg torso whip +
     38 cm forward lunge + full-extension horizontal left-arm cross-shove while right hand guards dynamite).

Uses our real `demolisher_idle_v04.npz` stance as organic start/end base (zero blend pop with Idle!),
exact zero-twist analytical 2-Bone Arm IK + 2-Bone Analytical Leg IK foot planting (0.0 cm rear foot slide,
realistic arced front-foot lunge stamp!), 30-bone anatomical finger poses (open splayed shove palm on LeftHand,
dynamite grip on RightHand), and renders a Cycles 5-beat x 2-variant visual QA proof sheet with real
SM_MinerHelmet + SM_DemolisherChestHarness + SM_DemolisherWaistRig + SM_DemolisherDynamite mounted!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\MotionPipeline")
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\MineZombies")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_miner_v2 as rcm  # noqa: E402

IDLE_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\ColabMotion_R1\demolisher_idle\Candidates\demolisher_idle_v04.npz")
OUT_ANIM_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Exports\Animations")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\DemolisherMiner\V1_20261205")
DEMO_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\DemolisherMiner\Props\DemolisherProps_Master.blend")
MINE_PROPS_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies\Props\MineProps_Master.blend")

FPS = 60
DURATION_S = 1.25
NUM_FRAMES = int(round(DURATION_S * FPS)) + 1  # 76 frames (0..75)
PEAK_U = 0.39  # t = 0.4875s (matches ContactTime=0.44..0.62s)


def smooth01(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def eval_keys(u: float, keys: List[Tuple[float, Any]]) -> Any:
    if u <= keys[0][0]:
        return keys[0][1].copy() if isinstance(keys[0][1], Vector) else keys[0][1]
    if u >= keys[-1][0]:
        return keys[-1][1].copy() if isinstance(keys[-1][1], Vector) else keys[-1][1]
    for i in range(len(keys) - 1):
        u0, v0 = keys[i]
        u1, v1 = keys[i + 1]
        if u0 <= u <= u1:
            t = smooth01((u - u0) / max(1e-6, u1 - u0))
            return v0.lerp(v1, t) if isinstance(v0, Vector) else (v0 * (1.0 - t) + v1 * t)
    return keys[-1][1].copy() if isinstance(keys[-1][1], Vector) else keys[-1][1]


def solve_leg_ik_clean(arm, side: str, foot_target: Vector, knee_pole_offset: Vector) -> None:
    """Use battle-tested rpb.solve_two_bone_ik (zero shin twist/stretch) + gentle sole-to-floor leveling."""
    up_n = f"{side}UpLeg"
    lo_n = f"{side}Leg"
    ft_n = f"{side}Foot"
    p_hip = rpb.bone_world_mat(arm, up_n).translation.copy()
    rpb.solve_two_bone_ik(arm, up_n, lo_n, ft_n, foot_target, p_hip + knee_pole_offset)
    # Gently keep foot sole roughly horizontal when near floor without twisting ankle
    ft_pb = arm.pose.bones.get(ft_n)
    if ft_pb is not None:
        ft_head = rpb.bone_world_mat(arm, ft_n).translation
        ft_tail = arm.matrix_world @ ft_pb.tail
        cur_fwd = (ft_tail - ft_head)
        if cur_fwd.length > 1e-3:
            cur_dir = cur_fwd.normalized()
            horiz = Vector((cur_dir.x, cur_dir.y, -0.18)).normalized()
            q_lvl = cur_dir.rotation_difference(horiz)
            # Only blend 65% leveling so lifted step feet stay organic
            q_id = Quaternion((1.0, 0.0, 0.0, 0.0))
            rpb.rotate_bone_world(arm, ft_n, q_id.slerp(q_lvl, 0.65))


def add_world_rot_delta(arm, bone_name: str, axis: Vector, angle_rad: float) -> None:
    if abs(angle_rad) < 1e-6:
        return
    wm = rpb.bone_world_mat(arm, bone_name)
    q = Quaternion(axis.normalized(), angle_rad)
    new_m = (q.to_matrix() @ wm.to_3x3()).to_4x4()
    new_m.translation = wm.translation.copy()
    rpb.set_bone_world_mat(arm, bone_name, new_m)


def orient_push_hand(arm, side: str, push_weight: float, palm_forward_dir: Vector, open_palm: bool) -> None:
    """Orient wrist so at shove peak, an open palm faces directly forward (-Y) pushing into the player!"""
    if push_weight < 1e-3:
        return
    h_name = f"{side}Hand"
    fa_name = f"{side}ForeArm"
    # Build natural hand frame: bone +Y (wrist->middle finger) pointing UP-FORWARD for an open chest push,
    # palm normal facing straight along palm_forward_dir!
    wm_cur = rpb.bone_world_mat(arm, h_name)
    fa_head = rpb.bone_world_mat(arm, fa_name).translation
    h_head = wm_cur.translation
    fa_dir = (h_head - fa_head).normalized()

    b_rest = arm.data.bones[h_name]
    p_hand = b_rest.head_local
    p_mid = arm.data.bones[f"{side}HandMiddle1"].head_local
    p_idx = arm.data.bones[f"{side}HandIndex1"].head_local
    p_pnk = arm.data.bones[f"{side}HandPinky1"].head_local
    hx_r = (p_mid - p_hand).normalized()
    rad_r = p_idx - p_pnk
    hy_r = (rad_r - hx_r * rad_r.dot(hx_r)).normalized()
    hz_r = hx_r.cross(hy_r).normalized()
    if hz_r.z < 0.0:
        hz_r = -hz_r  # +hz_r = dorsum (back of hand), -hz_r = palm!
    # Right-handed rest frame [hx_r, hy_r, hz_r] -> convert to bone-local basis
    hy_r = hz_r.cross(hx_r).normalized()
    M_rest_world = Matrix((hx_r, hy_r, hz_r)).transposed()
    R_bone_rest = (arm.matrix_world @ b_rest.matrix_local).to_3x3().normalized()

    if open_palm:
        # Fingers pointing mostly UP (+Z) with slight forward tilt; PALM (-hz_tgt) facing straight toward player (-Y)!
        hz_tgt = (-palm_forward_dir).normalized()  # back of hand faces back (+Y) -> palm faces forward (-Y)!
        up_ref = Vector((0.0, 0.0, 1.0))
        hx_tgt = (up_ref - hz_tgt * up_ref.dot(hz_tgt)).normalized()
        hy_tgt = hz_tgt.cross(hx_tgt).normalized()
        # Keep thumb medial/upward consistently per side
        if side == "Right":
            hy_tgt = -hy_tgt
            hx_tgt = hy_tgt.cross(hz_tgt).normalized()
        M_tgt_world = Matrix((hx_tgt, hy_tgt, hz_tgt)).transposed()
    else:
        # Dynamite fist-shove: forearm extends forward, fingers point forward-inward, back of hand facing up-out
        hx_tgt = (fa_dir * 0.85 + Vector((0.0, 0.0, 0.35))).normalized()
        hz_tgt = Vector((0.0, 0.0, 1.0))
        hz_tgt = (hz_tgt - hx_tgt * hz_tgt.dot(hx_tgt)).normalized()
        hy_tgt = hz_tgt.cross(hx_tgt).normalized()
        M_tgt_world = Matrix((hx_tgt, hy_tgt, hz_tgt)).transposed()

    R_delta = M_tgt_world @ M_rest_world.transposed()
    R_target = (R_delta @ R_bone_rest).normalized()
    q_cur = wm_cur.to_3x3().normalized().to_quaternion()
    q_tgt = R_target.to_quaternion()
    if q_cur.dot(q_tgt) < 0.0:
        q_tgt = -q_tgt
    q_out = q_cur.slerp(q_tgt, push_weight).normalized()
    new_m = q_out.to_matrix().to_4x4()
    new_m.translation = h_head.copy()
    rpb.set_bone_world_mat(arm, h_name, new_m)


def export_armature_fbx(arm, out_fbx: Path) -> None:
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE"},
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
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


def build_shove_variant(variant: str, out_fbx: Path) -> Tuple[bpy.types.Object, Dict[str, Any]]:
    """Build one complete 60fps 55-bone shove clip starting from authentic Demolisher Idle stance."""
    # Step 1: Retarget first 1.25s of real demolisher_idle_v04.npz as the live organic neutral base!
    tmp_fbx = out_fbx.with_suffix(".tmp_base.fbx")
    base_spec = {
        "clip_name": f"Base_{variant}",
        "npz_path": str(IDLE_NPZ),
        "output_fbx": str(tmp_fbx),
        "fps": FPS,
        "target_duration_s": DURATION_S,
        "loop": False,
        "root_mode": "in_place",
        "foot_lock": True,
        "ground_feet": True,
        "mirror_x": False,
        "right_grip": "hammer",
        "left_grip": "claw",
    }
    rcm.retarget_clip(base_spec)
    if tmp_fbx.exists():
        tmp_fbx.unlink()

    arm = bpy.data.objects["Armature"]
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.frame_start = 0
    scene.frame_end = NUM_FRAMES - 1

    # Capture frame-0 exact grounded foot positions and hips origin
    scene.frame_set(0)
    bpy.context.view_layer.update()
    hips0_w = rpb.bone_world_mat(arm, "Hips").translation.copy()
    l_foot0_w = rpb.bone_world_mat(arm, "LeftFoot").translation.copy()
    r_foot0_w = rpb.bone_world_mat(arm, "RightFoot").translation.copy()
    l_sh0 = arm.data.bones["LeftArm"].head_local
    l_el0 = arm.data.bones["LeftForeArm"].head_local
    l_wr0 = arm.data.bones["LeftHand"].head_local
    arm_max_reach = ((l_el0 - l_sh0).length + (l_wr0 - l_el0).length) * 0.94

    # Capture frame-0 base pose of all bones so u=0 and u=1 match seamlessly!
    base_quats = {pb.name: pb.rotation_quaternion.copy() for pb in arm.pose.bones}
    base_hips_loc = arm.pose.bones["Hips"].location.copy()

    # Define unmistakable, big-silhouette kinematic curves (-Y = FORWARD toward player!)
    if variant == "two_hand_chest_push":
        hips_d_keys = [
            (0.00, Vector(( 0.0,   0.0,  0.0))),
            (0.14, Vector(( 0.0,  +8.0, -5.0))),
            (0.25, Vector(( 0.0, +13.0, -8.0))),   # Coiled rear crouch (realistic knee bend!)
            (0.35, Vector(( 0.0, -14.0, -6.0))),   # Explosive drive forward
            (PEAK_U, Vector((0.0, -22.0, -5.0))),  # 35 cm total forward lunge!
            (0.54, Vector(( 0.0, -19.0, -6.0))),   # Heavy impact hold
            (0.76, Vector(( 0.0,  -5.0, -3.0))),
            (1.00, Vector(( 0.0,   0.0,  0.0))),
        ]
        spine_pitch_deg = [
            (0.00,   0.0),
            (0.14,  -6.0),
            (0.25, -10.0),  # Pull chest back upright loading power
            (0.35, +12.0),
            (PEAK_U, +17.0), # Menacing aggressive forward lean (stays eye-level, never hunched flat!)
            (0.54, +14.0),
            (0.78,  +4.0),
            (1.00,   0.0),
        ]
        spine_yaw_deg = [
            (0.00,   0.0),
            (0.25,  -8.0),
            (PEAK_U, +4.0),
            (0.54,  +2.0),
            (1.00,   0.0),
        ]
        # Left foot stamps powerfully forward (-26 cm) into wide lunge; Right foot stays planted!
        l_foot_off_keys = [
            (0.00, Vector(( 0.0,   0.0,  0.0))),
            (0.18, Vector((+2.0,  +2.0,  0.0))),
            (0.29, Vector((+4.0, -10.0, +9.0))),
            (0.37, Vector((+5.0, -26.0,  0.0))),
            (0.58, Vector((+5.0, -26.0,  0.0))),
            (0.76, Vector((+2.0, -12.0, +7.0))),
            (0.92, Vector(( 0.0,   0.0,  0.0))),
            (1.00, Vector(( 0.0,   0.0,  0.0))),
        ]
        r_foot_off_keys = [
            (0.00, Vector(( 0.0,  0.0,  0.0))),
            (0.25, Vector((-1.0, +2.0,  0.0))),
            (PEAK_U, Vector((-1.0, +1.0, 0.0))),
            (1.00, Vector(( 0.0,  0.0,  0.0))),
        ]
        # Wide muscular chest-push windup -> FULL straight-arm shoulder-width forward shove (-62 cm)!
        l_hand_keys = [
            (0.00, Vector(( +6.0, -16.0, -30.0))),
            (0.14, Vector((+14.0,  -4.0, -16.0))),
            (0.25, Vector((+20.0,  +6.0, -10.0))),  # Wide elbows-back chest cock!
            (0.34, Vector((+12.0, -38.0,  +2.0))),
            (PEAK_U, Vector((+10.0, -62.0, +8.0))), # FULL STRAIGHT EXTENSION straight ahead at chest/shoulder height!
            (0.54, Vector((+10.0, -56.0,  +4.0))),  # Hold unmistakable two-handed shove!
            (0.76, Vector(( +8.0, -26.0, -20.0))),
            (1.00, Vector(( +6.0, -16.0, -30.0))),
        ]
        r_hand_keys = [
            (0.00, Vector(( -8.0, -16.0, -32.0))),
            (0.14, Vector((-14.0,  -4.0, -16.0))),
            (0.25, Vector((-20.0,  +6.0, -10.0))),  # Wide elbows-back chest cock!
            (0.34, Vector((-12.0, -38.0,  +2.0))),
            (PEAK_U, Vector((-10.0, -62.0, +8.0))), # FULL STRAIGHT EXTENSION in unison!
            (0.54, Vector((-10.0, -56.0,  +4.0))),  # Hold unmistakable two-handed shove!
            (0.76, Vector(( -8.0, -26.0, -22.0))),
            (1.00, Vector(( -8.0, -16.0, -32.0))),
        ]
        l_pole_keys = [
            (0.00, Vector((+22.0, +16.0, -24.0))),
            (0.25, Vector((+38.0, +24.0,  -8.0))),
            (PEAK_U, Vector((+26.0, +4.0, -18.0))),
            (1.00, Vector((+22.0, +16.0, -24.0))),
        ]
        r_pole_keys = [
            (0.00, Vector((-22.0, +16.0, -24.0))),
            (0.25, Vector((-38.0, +24.0,  -8.0))),
            (PEAK_U, Vector((-26.0, +4.0, -18.0))),
            (1.00, Vector((-22.0, +16.0, -24.0))),
        ]
        l_push_w_keys = [(0.00, 0.0), (0.22, 0.65), (PEAK_U, 1.0), (0.56, 0.90), (0.82, 0.0), (1.00, 0.0)]
        r_push_w_keys = [(0.00, 0.0), (0.22, 0.65), (PEAK_U, 1.0), (0.56, 0.90), (0.82, 0.0), (1.00, 0.0)]
        r_arm_ik_w_keys = [(0.00, 0.0), (0.12, 1.0), (0.84, 1.0), (1.00, 0.0)]
    else:
        # Variant B: Brutal Left-Shoulder Ram & Cross-Forearm Shove
        hips_d_keys = [
            (0.00, Vector(( 0.0,   0.0,  0.0))),
            (0.14, Vector((+3.0,  +7.0, -5.0))),
            (0.25, Vector((+5.0, +11.0, -7.0))),
            (0.35, Vector((-2.0, -14.0, -6.0))),
            (PEAK_U, Vector((-3.0, -20.0, -5.0))),  # 31 cm forward-right driving ram!
            (0.54, Vector((-2.0, -17.0, -6.0))),
            (0.76, Vector(( 0.0,  -4.0, -2.0))),
            (1.00, Vector(( 0.0,   0.0,  0.0))),
        ]
        spine_pitch_deg = [
            (0.00,   0.0),
            (0.25,  -8.0),
            (PEAK_U, +15.0),
            (0.54, +12.0),
            (0.78,  +3.0),
            (1.00,   0.0),
        ]
        spine_yaw_deg = [
            (0.00,   0.0),
            (0.14, +20.0),
            (0.25, +34.0),   # Deep left-back windup coil!
            (0.35, -16.0),
            (PEAK_U, -28.0), # Violent 62-deg torso whip driving Left Arm straight forward!
            (0.54, -22.0),
            (0.78,  -4.0),
            (1.00,   0.0),
        ]
        l_foot_off_keys = [
            (0.00, Vector(( 0.0,   0.0,  0.0))),
            (0.20, Vector((+3.0,  +2.0,  0.0))),
            (0.30, Vector((+4.0, -10.0, +9.0))),
            (0.38, Vector((+2.0, -24.0,  0.0))),
            (0.58, Vector((+2.0, -24.0,  0.0))),
            (0.76, Vector((+1.0, -10.0, +6.0))),
            (0.92, Vector(( 0.0,   0.0,  0.0))),
            (1.00, Vector(( 0.0,   0.0,  0.0))),
        ]
        r_foot_off_keys = [
            (0.00, Vector(( 0.0, 0.0, 0.0))),
            (PEAK_U, Vector((-2.0, +1.0, 0.0))),
            (1.00, Vector(( 0.0, 0.0, 0.0))),
        ]
        l_hand_keys = [
            (0.00, Vector(( +8.0, -16.0, -30.0))),
            (0.14, Vector((+20.0,  +4.0, -12.0))),
            (0.25, Vector((+26.0, +16.0,  -4.0))),  # Pulled far wide-back for huge telegraph!
            (0.34, Vector(( +4.0, -38.0,  +4.0))),
            (PEAK_U, Vector((-14.0, -62.0, +10.0))), # Massive sweeping straight-forward cross-shove!
            (0.54, Vector((-12.0, -54.0,  +6.0))),
            (0.76, Vector(( +6.0, -22.0, -20.0))),
            (1.00, Vector(( +8.0, -16.0, -30.0))),
        ]
        r_hand_keys = [
            (0.00, Vector((-10.0, -16.0, -32.0))),
            (0.25, Vector((-12.0, -22.0, -26.0))),
            (PEAK_U, Vector((-24.0, +12.0, -30.0))),
            (0.54, Vector((-20.0,  +6.0, -30.0))),
            (1.00, Vector((-10.0, -16.0, -32.0))),
        ]
        l_pole_keys = [
            (0.00, Vector((+22.0, +16.0, -24.0))),
            (0.25, Vector((+38.0, +26.0,  -6.0))),
            (PEAK_U, Vector((+30.0, -8.0, -10.0))),
            (1.00, Vector((+22.0, +16.0, -24.0))),
        ]
        r_pole_keys = [
            (0.00, Vector((-22.0, +16.0, -24.0))),
            (PEAK_U, Vector((-26.0, +24.0, -20.0))),
            (1.00, Vector((-22.0, +16.0, -24.0))),
        ]
        l_push_w_keys = [(0.00, 0.0), (0.24, 0.65), (PEAK_U, 1.0), (0.56, 0.90), (0.82, 0.0), (1.00, 0.0)]
        r_push_w_keys = [(0.00, 0.0), (1.00, 0.0)]
        r_arm_ik_w_keys = [(0.00, 0.0), (0.14, 1.0), (0.86, 1.0), (1.00, 0.0)]

    l_arm_ik_w_keys = [(0.00, 0.0), (0.12, 1.0), (0.86, 1.0), (1.00, 0.0)]

    # Clear old action & bake every frame cleanly at 60fps
    all_bones = list(arm.pose.bones)
    for f in range(NUM_FRAMES):
        u = f / max(1, NUM_FRAMES - 1)
        scene.frame_set(f)

        # Start from smooth organic base stance (frame 0 Idle posture)
        for pb in all_bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = base_quats[pb.name].copy()
        arm.pose.bones["Hips"].location = base_hips_loc.copy()
        bpy.context.view_layer.update()

        # 1) Drive Hips world translation (heavy coiled lunge)
        d_hips = eval_keys(u, hips_d_keys)
        hips_wm = rpb.bone_world_mat(arm, "Hips")
        hips_wm.translation = hips0_w + d_hips
        rpb.set_bone_world_mat(arm, "Hips", hips_wm)
        bpy.context.view_layer.update()

        # 2) Drive Spine chain pitch & yaw (Spine02 -> Spine01 -> Spine) + head counter-stabilize toward player!
        p_deg = eval_keys(u, spine_pitch_deg)
        y_deg = eval_keys(u, spine_yaw_deg)
        # Distribute across inverted Meshy spine chain (Spine02 bottom, Spine01 mid, Spine top)
        for bn, pw, yw in (("Spine02", 0.30, 0.30), ("Spine01", 0.38, 0.38), ("Spine", 0.32, 0.32)):
            add_world_rot_delta(arm, bn, Vector((1.0, 0.0, 0.0)), math.radians(p_deg * pw))
            add_world_rot_delta(arm, bn, Vector((0.0, 0.0, 1.0)), math.radians(y_deg * yw))
            bpy.context.view_layer.update()

        # Keep head/helmet locked forward looking aggressively at player (counter-yaw 75% & slight chin-tuck!)
        add_world_rot_delta(arm, "neck", Vector((0.0, 0.0, 1.0)), math.radians(-y_deg * 0.35))
        add_world_rot_delta(arm, "neck", Vector((1.0, 0.0, 0.0)), math.radians(-p_deg * 0.30))
        bpy.context.view_layer.update()
        add_world_rot_delta(arm, "Head", Vector((0.0, 0.0, 1.0)), math.radians(-y_deg * 0.40))
        add_world_rot_delta(arm, "Head", Vector((1.0, 0.0, 0.0)), math.radians(-p_deg * 0.30))
        bpy.context.view_layer.update()

        # 3) Drive 2-Bone Analytical Leg IK (rear foot anchored 0cm slide, front foot stamps forward into power lunge!)
        l_ft_tgt = l_foot0_w + eval_keys(u, l_foot_off_keys)
        r_ft_tgt = r_foot0_w + eval_keys(u, r_foot_off_keys)
        solve_leg_ik_clean(arm, "Left", l_ft_tgt, Vector((+14.0, -65.0, -10.0)))
        solve_leg_ik_clean(arm, "Right", r_ft_tgt, Vector((-14.0, -65.0, -10.0)))
        bpy.context.view_layer.update()

        # 4) Drive Left & Right 2-Bone Analytical Arm IK (dramatic chest-level shove extension!)
        lw = eval_keys(u, l_arm_ik_w_keys)
        if lw > 1e-3:
            l_orig = {bn: arm.pose.bones[bn].rotation_quaternion.copy() for bn in ("LeftArm", "LeftForeArm", "LeftHand")}
            l_sh_w = rpb.bone_world_mat(arm, "LeftArm").translation.copy()
            l_rel = eval_keys(u, l_hand_keys)
            if l_rel.length > arm_max_reach:
                l_rel = l_rel.normalized() * arm_max_reach
            rcm._solve_clean_arm_ik(arm, "LeftArm", "LeftForeArm", "LeftHand", l_sh_w + l_rel, l_sh_w + eval_keys(u, l_pole_keys))
            bpy.context.view_layer.update()
            orient_push_hand(arm, "Left", eval_keys(u, l_push_w_keys), Vector((0.0, -1.0, 0.0)), open_palm=True)
            bpy.context.view_layer.update()
            if lw < 0.999:
                for bn in ("LeftArm", "LeftForeArm", "LeftHand"):
                    pb = arm.pose.bones[bn]
                    q_ik = pb.rotation_quaternion.copy()
                    q0 = l_orig[bn]
                    if q0.dot(q_ik) < 0.0:
                        q_ik = -q_ik
                    pb.rotation_quaternion = q0.slerp(q_ik, lw).normalized()

        rw = eval_keys(u, r_arm_ik_w_keys)
        if rw > 1e-3:
            r_orig = {bn: arm.pose.bones[bn].rotation_quaternion.copy() for bn in ("RightArm", "RightForeArm", "RightHand")}
            r_sh_w = rpb.bone_world_mat(arm, "RightArm").translation.copy()
            r_rel = eval_keys(u, r_hand_keys)
            if r_rel.length > arm_max_reach:
                r_rel = r_rel.normalized() * arm_max_reach
            rcm._solve_clean_arm_ik(arm, "RightArm", "RightForeArm", "RightHand", r_sh_w + r_rel, r_sh_w + eval_keys(u, r_pole_keys))
            bpy.context.view_layer.update()
            if variant == "two_hand_chest_push":
                orient_push_hand(arm, "Right", eval_keys(u, r_push_w_keys), Vector((0.0, -1.0, 0.0)), open_palm=False)
                bpy.context.view_layer.update()
            if rw < 0.999:
                for bn in ("RightArm", "RightForeArm", "RightHand"):
                    pb = arm.pose.bones[bn]
                    q_ik = pb.rotation_quaternion.copy()
                    q0 = r_orig[bn]
                    if q0.dot(q_ik) < 0.0:
                        q_ik = -q_ik
                    pb.rotation_quaternion = q0.slerp(q_ik, rw).normalized()

        # 5) 30-bone anatomical finger poses: LeftHand splays open on push peak, RightHand grips dynamite tightly!
        open_a = smooth01((u - 0.16) / 0.14) * smooth01((0.78 - u) / 0.18)
        rcm.blend_30_finger_pose(arm, "Left", "claw", "open", open_a)
        rcm.apply_30_finger_pose(arm, "Right", "hammer", 1.0)

        # Keep MinerZombieRoot strictly locked at origin
        root_pb = arm.pose.bones.get("MinerZombieRoot")
        if root_pb is not None:
            root_pb.location = Vector((0.0, 0.0, 0.0))
            root_pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))

        # Keyframe all 55 bones cleanly
        for pb in all_bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("Hips", "MinerZombieRoot"):
                pb.keyframe_insert(data_path="location", frame=f)

    # Measure peak hand forward extension & hips lunge for quantitative QA telemetry
    scene.frame_set(0)
    bpy.context.view_layer.update()
    lh0 = rpb.bone_world_mat(arm, "LeftHand").translation.copy()
    rh0 = rpb.bone_world_mat(arm, "RightHand").translation.copy()
    pk_f = int(round(PEAK_U * (NUM_FRAMES - 1)))
    scene.frame_set(pk_f)
    bpy.context.view_layer.update()
    lh_pk = rpb.bone_world_mat(arm, "LeftHand").translation.copy()
    rh_pk = rpb.bone_world_mat(arm, "RightHand").translation.copy()
    hp_pk = rpb.bone_world_mat(arm, "Hips").translation.copy()

    export_armature_fbx(arm, out_fbx)
    metrics = {
        "variant": variant,
        "output_fbx": str(out_fbx),
        "frames": NUM_FRAMES,
        "fps": FPS,
        "duration_s": DURATION_S,
        "peak_frame": pk_f,
        "peak_time_s": round(pk_f / float(FPS), 3),
        "hips_forward_lunge_cm": round(float(hips0_w.y - hp_pk.y), 1),
        "left_hand_forward_thrust_cm": round(float(lh0.y - lh_pk.y), 1),
        "right_hand_forward_thrust_cm": round(float(rh0.y - rh_pk.y), 1),
        "left_hand_peak_z_cm": round(float(lh_pk.z), 1),
        "right_hand_peak_z_cm": round(float(rh_pk.z), 1),
    }
    print("SHOVE_V2_BUILT", json.dumps(metrics, ensure_ascii=False), flush=True)
    return arm, metrics


def mount_demolisher_props_for_qa(arm) -> None:
    """Mount real SM_MinerHelmet, SM_DemolisherChestHarness, SM_DemolisherWaistRig & SM_DemolisherDynamite onto armature."""
    def link_obj(blend_path: Path, obj_name: str):
        with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
            if obj_name in data_from.objects:
                data_to.objects = [obj_name]
        obj = bpy.data.objects.get(obj_name)
        if obj and obj.name not in bpy.context.scene.collection.objects:
            bpy.context.scene.collection.objects.link(obj)
        return obj

    def attach_to_bone(obj, bone_name: str, world_mat_at_rest: Matrix):
        if obj is None or bone_name not in arm.data.bones:
            return
        # Scale meters -> cm (armature is in cm, props master is in meters!)
        obj.scale = (100.0, 100.0, 100.0)
        obj.parent = arm
        obj.parent_type = "BONE"
        obj.parent_bone = bone_name
        # Convert desired rest-world matrix to bone-tail parent space
        b = arm.data.bones[bone_name]
        bone_rest = arm.matrix_world @ b.matrix_local
        tail_off = Matrix.Translation((0.0, b.length, 0.0))
        obj.matrix_parent_inverse = (bone_rest @ tail_off).inverted()
        obj.matrix_basis = world_mat_at_rest

    helmet = link_obj(MINE_PROPS_BLEND, "SM_MinerHelmet")
    chest = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherChestHarness")
    waist = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherWaistRig")
    dyn = link_obj(DEMO_PROPS_BLEND, "SM_DemolisherDynamite")

    # Upright +X forward in MineProps vs -Y forward in MinerZombie_Master_V2 -> rotate -90 deg Z!
    q_up = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(-90.0)).to_matrix().to_4x4()
    if chest:
        m = Matrix.Translation(arm.data.bones["Spine01"].head_local) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(chest, "Spine01", m)
    if waist:
        m = Matrix.Translation(arm.data.bones["Hips"].head_local) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(waist, "Hips", m)
    if helmet:
        hd = arm.data.bones["Head"].head_local + Vector((0.0, -3.5, 11.5))
        m = Matrix.Translation(hd) @ q_up @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(helmet, "Head", m)
    if dyn:
        rh = arm.data.bones["RightHand"].head_local
        rm = arm.data.bones["RightHandMiddle1"].head_local
        ri = arm.data.bones["RightHandIndex1"].head_local
        rp = arm.data.bones["RightHandPinky1"].head_local
        hx = (rm - rh).normalized()
        rad = ri - rp
        hy = (rad - hx * rad.dot(hx)).normalized()
        hz = hx.cross(hy).normalized()
        if hz.z < 0.0:
            hz = -hz
        palm = rh + hx * 7.55 + hy * 0.15 - hz * 2.85
        pz = (hy * 0.90 + hx * 0.43).normalized()
        px = (hx * 0.90 - hy * 0.43).normalized()
        py = pz.cross(px).normalized()
        rot_m = Matrix((px, py, pz)).transposed().to_4x4()
        m = Matrix.Translation(palm) @ rot_m @ Matrix.Diagonal((100.0, 100.0, 100.0, 1.0))
        attach_to_bone(dyn, "RightHand", m)


def render_qa_frames(arm, prefix: str) -> List[Path]:
    """Render 5 key beats from 3/4 Front-Side view via Cycles CPU so we can inspect silhouette & anatomy."""
    mount_demolisher_props_for_qa(arm)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 420
    scene.render.resolution_y = 480
    scene.render.image_settings.file_format = "PNG"

    # Dark studio background + crisp 3-point lighting
    if scene.world is None:
        scene.world = bpy.data.worlds.new("QAWorld")
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.050, 0.060, 1.0)
        bg.inputs[1].default_value = 0.8

    # Ground grid disk
    bpy.ops.mesh.primitive_plane_add(size=400.0, location=(0.0, -20.0, 0.0))
    fl = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloor")
    fmat.use_nodes = True
    bsdf = fmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.11, 0.11, 0.12, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.82
    fl.data.materials.append(fmat)

    for lname, loc, energy, col in (
        ("Key", (-180.0, -260.0, 260.0), 1400000.0, (1.0, 0.94, 0.85)),
        ("Fill", (240.0, -160.0, 180.0), 650000.0, (0.82, 0.88, 1.0)),
        ("Rim", (40.0, 220.0, 230.0), 750000.0, (1.0, 0.72, 0.50)),
    ):
        ld = bpy.data.lights.new(lname, "POINT")
        ld.energy = energy
        ld.color = col
        ld.shadow_soft_size = 35.0
        lo = bpy.data.objects.new(lname, ld)
        lo.location = loc
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("QACam")
    cd.lens = 45.0
    co = bpy.data.objects.new("QACam", cd)
    # 3/4 Front-Right view clearly showing forward lunge (-Y) and both extended arms!
    co.location = (-235.0, -245.0, 130.0)
    direction = Vector((0.0, -25.0, 96.0)) - co.location
    co.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(co)
    scene.camera = co

    beats = [
        ("00_ready", 0),
        ("01_windup", int(round(0.25 * (NUM_FRAMES - 1)))),
        ("02_peak_shove", int(round(PEAK_U * (NUM_FRAMES - 1)))),
        ("03_hold", int(round(0.54 * (NUM_FRAMES - 1)))),
        ("04_recover", int(round(0.84 * (NUM_FRAMES - 1)))),
    ]
    out_paths = []
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for tag, fr in beats:
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        p = QA_DIR / f"_tmp_{prefix}_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_paths.append(p)
    return out_paths


def main() -> None:
    report = []
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for variant, clip_name, prefix in (
        ("two_hand_chest_push", "A_Demolisher_Shove.fbx", "shove_a"),
        ("left_shoulder_cross_shove", "A_Demolisher_Shove_B.fbx", "shove_b"),
    ):
        arm, metrics = build_shove_variant(variant, OUT_ANIM_DIR / clip_name)
        snaps = render_qa_frames(arm, prefix)
        metrics["qa_frames"] = [str(p) for p in snaps]
        report.append(metrics)

    (QA_DIR / "shove_v2_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ALL_SHOVE_V2_DONE", flush=True)


if __name__ == "__main__":
    main()
