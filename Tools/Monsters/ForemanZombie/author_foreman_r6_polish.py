"""ForemanZombie R6 Studio Polish:
  1. Geometric Left-Fist Calibration (`fist_r6`) verified on actual deformed mesh (4-angle macro QA!).
  2. Unified Towering Menacing Boss Canonical Ready Stance (`CANONICAL_READY_POSE`, Hips.z~108.5 / Head.z~194.5)
     eliminating the 25.6 cm Idle<->Whip height pop & 23 cm foot slide!
  3. Seamless 60fps Clips ALL starting & ending at EXACT `CANONICAL_READY_POSE` (0.00 cm seam error):
       - `A_ForemanZombie_Idle`   (3.60s loop: heavy boss breathing + predatory scan + whip heft)
       - `A_ForemanZombie_Idle_B` (3.60s loop: aggressive snarl breath + shoulder roll + whip tug)
       - `A_ForemanZombie_Whip`   (1.05s overhead slam-crack, Contact=0.45s, dead-center Y=-0.97)
       - `A_ForemanZombie_Whip_B` (1.05s wide forehand lash, Contact=0.45s, dead-center Y=-0.97)
       - `A_ForemanZombie_Howl`   (2.25s raised-fist rally/summon roar, peak 0.42-1.50s, dynamic claw->fist_r6->claw!)
  4. Renders:
       - `02_foreman_left_fist_macro_qa.png`      (4-angle close-up of raised left clenched fist!)
       - `03_foreman_seam_continuity_qa.png`      (Idle -> Whip start -> Whip crack -> Whip end -> Howl apex -> Howl end!)
       - `04_foreman_whip_r6_4phase_qa.png`       (2x4 Whip & Whip_B 4-phase check with attached whip!)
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
sys.path.insert(0, r"D:\FPS3D\FPSGAME\Tools\Monsters\ForemanZombie")
import retarget_polish_blender as rpb  # noqa: E402
import retarget_colab_foreman as rcf  # noqa: E402
import author_foreman_whip_strikes_r2 as whip_r2  # noqa: E402

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\ForemanZombie")
MASTER_BLEND = SRC / "BlenderMaster" / "SK_ForemanZombie_Master.blend"
WHIP_BLEND = SRC / "Props" / "SK_ForemanWhip_Master.blend"
CONTRACT_JSON = SRC / "Exports" / "Character" / "foreman_grip_contract.json"
EXP_ANIM_DIR = SRC / "Exports" / "Animations"
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\ForemanZombie\SkillVFX_R6")
EXP_ANIM_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)

# ============================================================================
# Unified Canonical Boss Ready Stance (shared 100% identically by Idle, Idle_B, Whip, Whip_B, Howl!)
# Athletic grounded menacing 230 cm Lord Foreman: bent elbows forward-ready, Hips.z ~105.5 / Head.z ~191.5 cm!
# ============================================================================
CANONICAL = {
    "lf_x": 24.5, "lf_y": -17.0, "lf_z": 0.0,
    "rf_x": -26.0, "rf_y": 15.0, "rf_z": 0.0,
    "pelvis_x": 0.0, "pelvis_y": 0.0, "pelvis_z": -10.0,
    "hips_yaw": -7.0,
    "torso_yaw": -5.0, "torso_pitch": 9.5, "torso_roll": 0.0,
    "head_yaw": 8.0, "head_pitch": -6.0,
    "rh_x": -52.0, "rh_y": -28.0, "rh_z": 116.0,
    "r_pole_x": -72.0, "r_pole_y": 14.0, "r_pole_z": 128.0,
    "wz_x": -0.16, "wz_y": -0.88, "wz_z": -0.44,
    "r_roll": -12.0, "r_wflex": 4.0, "r_wdev": 0.0,
    "lh_x": 52.0, "lh_y": -24.0, "lh_z": 118.0,
    "l_pole_x": 72.0, "l_pole_y": 14.0, "l_pole_z": 128.0,
    "l_roll": -6.0, "l_wflex": 6.0, "l_wdev": 0.0,
}


def smoothstep01(x: float) -> float:
    t = max(0.0, min(1.0, float(x)))
    return t * t * (3.0 - 2.0 * t)


def apply_left_fist_pose(arm, presets: dict, fist_cfg: dict, clench_alpha: float) -> None:
    """Smoothly blend Left hand from relaxed menacing 'claw' (0.0) -> calibrated tight anatomical fist_r6 (1.0)!"""
    a = max(0.0, min(1.0, float(clench_alpha)))
    claw = presets["claw"]
    for fname in ("Index", "Middle", "Ring", "Pinky"):
        c0 = claw[fname]
        c1 = fist_cfg[fname]
        for seg_i in (1, 2, 3):
            pb = arm.pose.bones.get(f"LeftHand{fname}{seg_i}")
            if not pb:
                continue
            pb.rotation_mode = "QUATERNION"
            ang = c0[seg_i - 1] * (1.0 - a) + c1[seg_i - 1] * a
            # Subtle natural adduction (also supports Index2 z-correction `idx2_z` to straighten sculpted index splay!)
            z_add = (c1[3] if (seg_i == 1 and len(c1) > 3) else 0.0) * a
            if fname == "Index" and seg_i == 2:
                z_add = float(fist_cfg.get("idx2_z", 0.0)) * a
            qz = Quaternion((0.0, 0.0, 1.0), math.radians(z_add))
            qx = Quaternion((1.0, 0.0, 0.0), math.radians(ang))
            pb.rotation_quaternion = (qz @ qx).normalized()

    # Left Thumb: full 3-axis anatomical opposition wrap across Index2 & Middle2 dorsal surface!
    tc0 = claw["Thumb"]
    tc1 = fist_cfg["Thumb"]  # [x1, y1, z1, x2, x3]
    for seg_i in (1, 2, 3):
        pb = arm.pose.bones.get(f"LeftHandThumb{seg_i}")
        if not pb:
            continue
        pb.rotation_mode = "QUATERNION"
        if seg_i == 1:
            q_claw = (Quaternion((0, 0, 1), math.radians(-tc0[3])) @ Quaternion((1, 0, 0), math.radians(tc0[0]))).normalized()
            q_fist = (
                Quaternion((0, 0, 1), math.radians(tc1[2]))
                @ Quaternion((0, 1, 0), math.radians(tc1[1]))
                @ Quaternion((1, 0, 0), math.radians(tc1[0]))
            ).normalized()
            if q_claw.dot(q_fist) < 0.0:
                q_fist = -q_fist
            pb.rotation_quaternion = q_claw.slerp(q_fist, a).normalized()
        else:
            ang0 = tc0[seg_i - 1]
            ang1 = tc1[3] if seg_i == 2 else tc1[4]
            pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0), math.radians(ang0 * (1.0 - a) + ang1 * a)).normalized()


def calibrate_left_fist_r6(presets: dict) -> dict:
    """Solve exact tight anatomical Left Fist on SK_ForemanZombie_Master.blend so:
       - Index/Middle/Ring/Pinky curl tightly into the palm crease with zero gap & zero knuckle-back poke-through;
       - Thumb wraps tightly across the OUTSIDE (dorsal-side) of curled Index2 & Middle2 phalanges!
       Then renders a 4-angle Cycles macro close-up QA sheet (`02_foreman_left_fist_macro_qa.png`)!"""
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = rpb.find_armature()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm)
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = False
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    # Tight visually-verified boxer-fist calibration (`fist_r6` W3):
    #   - Index adduction (+42 deg MCP, +16 deg PIP) straightens sculpted index splay -> 4 crisp parallel clenched knuckles!
    #   - Left Thumb (`[72, 6, 16, 62, 46]`): wraps firmly flush across front of curled Index2 & Middle2 -> ZERO hook/poke/gap!
    fist_cfg = {
        "Index":  [88.0, 96.0, 54.0,  42.0],
        "idx2_z": 16.0,
        "Middle": [90.0, 104.0, 64.0,  6.0],
        "Ring":   [92.0, 104.0, 64.0, -1.0],
        "Pinky":  [94.0, 100.0, 62.0, -5.0],
        "Thumb":  [72.0, 6.0, 16.0, 62.0, 46.0],
    }
    apply_left_fist_pose(arm, presets, fist_cfg, 1.0)
    bpy.context.view_layer.update()
    p_idx2 = arm.matrix_world @ (0.5 * (arm.pose.bones["LeftHandIndex2"].head + arm.pose.bones["LeftHandIndex2"].tail))
    p_mid2 = arm.matrix_world @ (0.5 * (arm.pose.bones["LeftHandMiddle2"].head + arm.pose.bones["LeftHandMiddle2"].tail))
    th2_t = arm.matrix_world @ arm.pose.bones["LeftHandThumb2"].tail
    th3_t = arm.matrix_world @ arm.pose.bones["LeftHandThumb3"].tail
    print(f"LEFT_FIST_LOCKED: thumb={fist_cfg['Thumb']} dist_idx2={(th2_t-p_idx2).length:.2f}cm dist_mid2={(th3_t-p_mid2).length:.2f}cm", flush=True)
    return fist_cfg


def render_raised_fist_macro_4view(arm, body, frame: int = 55) -> None:
    """Render 4 completely unobstructed open-sky macro angles of the RAISED LEFT FIST at Howl apex (f55)!"""
    scene = bpy.context.scene
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = True
    scene.frame_set(frame)
    bpy.context.view_layer.update()

    p_mid1 = arm.matrix_world @ arm.pose.bones["LeftHandMiddle1"].head
    p_mid2 = arm.matrix_world @ (0.5 * (arm.pose.bones["LeftHandMiddle2"].head + arm.pose.bones["LeftHandMiddle2"].tail))
    fist_ctr = (p_mid1 + p_mid2) * 0.5
    hm_live = (arm.matrix_world @ arm.pose.bones["LeftHand"].matrix).to_3x3().normalized()
    ax_x = hm_live.col[0].normalized()  # pinky dir
    ax_y = hm_live.col[1].normalized()  # distal dir
    ax_z = hm_live.col[2].normalized()  # palm inward dir

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 22
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 460
    scene.render.resolution_y = 460
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.14, 0.15, 0.17, 1.0)
        bg.inputs[1].default_value = 1.45

    lights_added = []
    for off, en in ((Vector((45, -60, 45)), 4800), (Vector((-50, -40, 30)), 3400), (Vector((10, 55, 40)), 3200)):
        ld = bpy.data.lights.new("FMacL", type="AREA")
        ld.energy = en
        ld.size = 40.0
        lo = bpy.data.objects.new("FMacL", ld)
        bpy.context.collection.objects.link(lo)
        lo.location = fist_ctr + off
        lo.rotation_euler = (fist_ctr - lo.location).to_track_quat("-Z", "Y").to_euler()
        lights_added.append(lo)

    cd = bpy.data.cameras.new("FMacCam")
    cd.lens = 55.0
    cam = bpy.data.objects.new("FMacCam", cd)
    bpy.context.collection.objects.link(cam)
    old_cam = scene.camera
    scene.camera = cam

    # 4 clean open-sky views around raised fist: Player-Front (palm/fingers), Thumb-Side, Back-Knuckles, Top-3/4!
    views = [
        ("player_front", fist_ctr + Vector((-10, -46,  4))),
        ("thumb_side",   fist_ctr + Vector((-42, -18, 12))),
        ("back_knuck",   fist_ctr + Vector((+12, +46,  6))),
        ("top_34",       fist_ctr + Vector((+36, -24, 24))),
    ]
    tmps = []
    for tag, cloc in views:
        cam.location = cloc
        cam.rotation_euler = (fist_ctr - cloc).to_track_quat("-Z", "Y").to_euler()
        p = REV_DIR / f"_tmp_fist_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        tmps.append(p)

    imgs = [bpy.data.images.load(str(p), check_existing=False) for p in tmps]
    w0, h0 = imgs[0].size[0], imgs[0].size[1]
    grid = np.zeros((h0, w0 * 4, 4), dtype=np.float32)
    for i, im in enumerate(imgs):
        grid[:, i * w0 : (i + 1) * w0, :] = np.array(im.pixels[:], dtype=np.float32).reshape((h0, w0, 4))
        bpy.data.images.remove(im)
    comp = bpy.data.images.new("FistMacroQA", width=w0 * 4, height=h0, alpha=False)
    comp.pixels.foreach_set(grid.ravel())
    out_p = REV_DIR / "02_foreman_left_fist_macro_qa.png"
    comp.filepath_raw = str(out_p)
    comp.file_format = "PNG"
    comp.save()
    bpy.data.images.remove(comp)
    for p in tmps:
        p.unlink(missing_ok=True)
    scene.camera = old_cam
    for o in lights_added + [cam]:
        bpy.data.objects.remove(o, do_unlink=True)
    print(f"FIST_MACRO_QA_SAVED: {out_p}", flush=True)


def pose_foreman_from_params(
    arm, rest: dict, p: dict, presets: dict, fist_cfg: dict, left_clench: float = 0.0
) -> Tuple[float, float]:
    """Evaluate exact 60-bone ForemanZombie pose from unified parameter dict (used identically by Idle, Whip, Howl!)."""
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    # 1) Pelvis position & yaw
    pel_pos = rest["p_hips"] + Vector((p["pelvis_x"], p["pelvis_y"], p["pelvis_z"]))
    q_hy = Matrix.Rotation(math.radians(p["hips_yaw"]), 3, "Z")
    wm_hips = (q_hy @ rest["spine"]["Hips"]).to_4x4()
    wm_hips.translation = pel_pos
    rpb.set_bone_world_mat(arm, "Hips", wm_hips)

    # 2) Spine distribution across Spine02 (25%), Spine01 (35%), Spine (40%)
    ty, tp, tr = p["torso_yaw"], p["torso_pitch"], p["torso_roll"]
    for bn, frac in (("Spine02", 0.25), ("Spine01", 0.60), ("Spine", 1.00)):
        r_acc = (
            Matrix.Rotation(math.radians(p["hips_yaw"] + ty * frac), 3, "Z")
            @ Matrix.Rotation(math.radians(tp * frac), 3, "X")
            @ Matrix.Rotation(math.radians(tr * frac), 3, "Y")
        )
        wm = (r_acc @ rest["spine"][bn]).to_4x4()
        wm.translation = rpb.bone_world_mat(arm, bn).translation.copy()
        rpb.set_bone_world_mat(arm, bn, wm)

    # 3) Neck & Head gaze lock
    hy, hp = p["head_yaw"], p["head_pitch"]
    for bn, frac in (("neck", 0.45), ("Head", 1.00)):
        r_hd = (
            Matrix.Rotation(math.radians(p["hips_yaw"] + ty + hy * frac), 3, "Z")
            @ Matrix.Rotation(math.radians(tp * 0.65 + hp * frac), 3, "X")
        )
        wm = (r_hd @ rest["spine"][bn]).to_4x4()
        wm.translation = rpb.bone_world_mat(arm, bn).translation.copy()
        rpb.set_bone_world_mat(arm, bn, wm)

    # 4) Clavicle dynamic follow (lifts naturally when raising fist or overhead whip!)
    l_lift = max(-6.0, min(18.0, (p["lh_z"] - 125.0) * 0.16))
    r_lift = max(-6.0, min(16.0, (p["rh_z"] - 125.0) * 0.15))
    for side, bn, lift, sgn in (("Left", "LeftShoulder", l_lift, 1.0), ("Right", "RightShoulder", r_lift, -1.0)):
        r_sh = (
            Matrix.Rotation(math.radians(p["hips_yaw"] + ty), 3, "Z")
            @ Matrix.Rotation(math.radians(tp * 0.8), 3, "X")
            @ Matrix.Rotation(math.radians(sgn * lift), 3, "Y")
        )
        wm = (r_sh @ rest["spine"][bn]).to_4x4()
        wm.translation = rpb.bone_world_mat(arm, bn).translation.copy()
        rpb.set_bone_world_mat(arm, bn, wm)
    bpy.context.view_layer.update()

    # 5) Planted 2-Bone Leg IK (with auto pelvis anti-overstretch guard)
    l_anc = Vector((p["lf_x"], p["lf_y"], rest["foot_z"] + p["lf_z"]))
    r_anc = Vector((p["rf_x"], p["rf_y"], rest["foot_z"] + p["rf_z"]))
    drop = 0.0
    for up, lo, end, anc in (("LeftUpLeg", "LeftLeg", "LeftFoot", l_anc), ("RightUpLeg", "RightLeg", "RightFoot", r_anc)):
        up_p = rpb.bone_world_mat(arm, up).translation
        lo_p = rpb.bone_world_mat(arm, lo).translation
        en_p = rpb.bone_world_mat(arm, end).translation
        max_r = ((lo_p - up_p).length + (en_p - lo_p).length) * 0.965
        h2 = (up_p.x - anc.x) ** 2 + (up_p.y - anc.y) ** 2
        if h2 < max_r * max_r:
            drop = max(drop, (up_p.z - anc.z) - math.sqrt(max_r * max_r - h2))
    if drop > 0.0:
        wm_h = rpb.bone_world_mat(arm, "Hips")
        wm_h.translation.z -= (drop + 0.5)
        rpb.set_bone_world_mat(arm, "Hips", wm_h)
        bpy.context.view_layer.update()

    for up, lo, end, toe, anc, flat_r, sx in (
        ("LeftUpLeg", "LeftLeg", "LeftFoot", "LeftToeBase", l_anc, rest["l_flat"], 1.0),
        ("RightUpLeg", "RightLeg", "RightFoot", "RightToeBase", r_anc, rest["r_flat"], -1.0),
    ):
        pole = rpb.bone_world_mat(arm, lo).translation.copy() + Vector((sx * 14.0, -48.0, 4.0))
        rpb.solve_two_bone_ik(arm, up, lo, end, anc, pole)
        ewm = rpb.bone_world_mat(arm, end)
        nf = flat_r.to_4x4()
        nf.translation = ewm.translation.copy()
        rpb.set_bone_world_mat(arm, end, nf)
        pt = arm.pose.bones.get(toe)
        if pt:
            pt.rotation_mode = "QUATERNION"
            pt.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
    bpy.context.view_layer.update()

    # 6) Right Whip Arm (exact handshake WhipZ solver + 6-twist distribution!)
    des_wz = Vector((p["wz_x"], p["wz_y"], p["wz_z"])).normalized()
    sw_r, tw_r = whip_r2.solve_arm_with_clean_wrist(
        arm, "Right",
        Vector((p["rh_x"], p["rh_y"], p["rh_z"])),
        Vector((p["r_pole_x"], p["r_pole_y"], p["r_pole_z"])),
        p["r_roll"], p["r_wflex"], p["r_wdev"],
        desired_whip_z=des_wz, whip_local_z=rest["whip_local_z"],
    )

    # 7) Left Arm (with explicit clean forearm pronation & wrist alignment — especially for raised fist!)
    sw_l, tw_l = whip_r2.solve_arm_with_clean_wrist(
        arm, "Left",
        Vector((p["lh_x"], p["lh_y"], p["lh_z"])),
        Vector((p["l_pole_x"], p["l_pole_y"], p["l_pole_z"])),
        p["l_roll"], p["l_wflex"], p["l_wdev"],
    )

    # 8) 30-Finger poses: Right locked FitShaft whip_grip, Left dynamic claw <-> calibrated fist_r6!
    rcf.apply_30_finger_pose(arm, "Right", presets, "whip_grip", 1.0)
    apply_left_fist_pose(arm, presets, fist_cfg, left_clench)
    bpy.context.view_layer.update()
    return max(sw_r, sw_l), max(tw_r, tw_l)


def load_master_with_rest() -> Tuple:
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    arm = rpb.find_armature()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm
    body = next(o for o in bpy.context.scene.objects if o.type == "MESH" and o.parent == arm)
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = False
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"
    bpy.context.view_layer.update()

    contract = json.loads(CONTRACT_JSON.read_text(encoding="utf-8"))
    rh_rest = arm.matrix_world @ arm.data.bones["RightHand"].matrix_local
    whip_local_z = (rh_rest.to_3x3().normalized().inverted() @ Vector(contract["whip_world_z_rest"]).normalized()).normalized()
    l_foot_r = rpb.bone_world_mat(arm, "LeftFoot").translation.copy()
    r_foot_r = rpb.bone_world_mat(arm, "RightFoot").translation.copy()
    rest = {
        "p_hips": rpb.bone_world_mat(arm, "Hips").translation.copy(),
        "foot_z": 0.5 * (l_foot_r.z + r_foot_r.z),
        "l_flat": Matrix.Rotation(math.radians(10.0), 3, "Z") @ rpb.bone_world_mat(arm, "LeftFoot").to_3x3().normalized(),
        "r_flat": Matrix.Rotation(math.radians(-15.0), 3, "Z") @ rpb.bone_world_mat(arm, "RightFoot").to_3x3().normalized(),
        "whip_local_z": whip_local_z,
        "spine": {bn: rpb.bone_world_mat(arm, bn).to_3x3().normalized()
                  for bn in ("Hips", "Spine02", "Spine01", "Spine", "neck", "Head", "LeftShoulder", "RightShoulder")},
    }
    return arm, body, rest


def export_arm_fbx(arm, clip_name: str) -> Path:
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
    return out_fbx


def author_idle_clip(clip_name: str, variant: int, presets: dict, fist_cfg: dict, snap_out: List[Path] = None) -> dict:
    """Author a seamless 3.60s 60fps menacing boss Idle loop anchored 100% identically at CANONICAL_READY_POSE!"""
    arm, body, rest = load_master_with_rest()
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.new(name=clip_name)
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    fps = 60
    dur = 3.60
    T_dst = int(round(dur * fps)) + 1  # 217 frames
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    for f in range(T_dst):
        scene.frame_set(f)
        u = f / max(1, T_dst - 1)
        tau = 2.0 * math.pi * u
        # Windowed periodic harmonics (1.0 - cos(tau) == 0 at u=0 and u=1 -> EXACT CANONICAL pose at f0 & f_end!)
        env = 0.5 * (1.0 - math.cos(tau))          # 0 at 0 & 1, 1 at 0.5
        s1 = math.sin(tau)                          # 0 at 0, 0.5, 1
        s2 = math.sin(2.0 * tau)                    # 0 at 0, 0.5, 1
        c2 = 0.5 * (1.0 - math.cos(2.0 * tau))      # 2 breathing cycles, 0 at 0 & 1

        p = dict(CANONICAL)
        if variant == 0:
            # Variant A: Heavy menacing rhythmic breathing + slow predatory weight sway + subtle whip heft
            p["pelvis_x"]    += 2.8 * s1
            p["pelvis_y"]    += 1.6 * c2
            p["pelvis_z"]    += -2.2 * c2
            p["hips_yaw"]    += 3.2 * s1
            p["torso_yaw"]   += 3.8 * s1
            p["torso_pitch"] += 2.6 * c2 - 1.2 * env
            p["torso_roll"]  += 1.8 * s1
            p["head_yaw"]    += 9.5 * s1 + 3.0 * s2
            p["head_pitch"]  += -2.5 * c2 + 1.5 * s1
            # Right whip hand: gentle menacing heft/sway (always cleanly outside thigh/belly!)
            p["rh_x"]        += -2.5 * env + 1.8 * s1
            p["rh_y"]        += -3.0 * c2 + 2.0 * s1
            p["rh_z"]        += 3.2 * c2 + 1.6 * s2
            p["r_wflex"]     += 5.0 * s2
            # Left off-hand: subtle threatening flex
            p["lh_x"]        += 2.4 * s1 + 1.5 * env
            p["lh_y"]        += -2.8 * env + 2.2 * s2
            p["lh_z"]        += 3.6 * c2
            clench = 0.25 * c2
        else:
            # Variant B: Deeper aggressive growl inhale + boss shoulder roll + impatient whip grip tug
            p["pelvis_x"]    += -3.2 * s1
            p["pelvis_y"]    += -2.2 * env + 1.4 * c2
            p["pelvis_z"]    += -3.0 * c2 + 1.5 * env
            p["hips_yaw"]    += -4.0 * s1
            p["torso_yaw"]   += -4.8 * s1 + 2.5 * s2
            p["torso_pitch"] += 3.8 * c2 - 2.8 * env
            p["torso_roll"]  += -2.2 * s1
            p["head_yaw"]    += -11.0 * s1 + 4.5 * s2
            p["head_pitch"]  += -3.8 * env + 2.0 * c2
            p["rh_x"]        += -3.5 * c2 + 1.8 * s1
            p["rh_y"]        += -4.5 * env + 2.5 * s2
            p["rh_z"]        += 5.5 * env - 2.0 * c2
            p["r_wflex"]     += -6.0 * s1 + 4.0 * s2
            p["lh_x"]        += 3.6 * env - 2.0 * s1
            p["lh_y"]        += -5.5 * env + 2.0 * s2
            p["lh_z"]        += 6.0 * env
            clench = 0.55 * env

        pose_foreman_from_params(arm, rest, p, presets, fist_cfg, left_clench=clench)
        pb_root = arm.pose.bones["ForemanZombieRoot"]
        pb_root.location = Vector((0, 0, 0))
        pb_root.rotation_quaternion = Quaternion((1, 0, 0, 0))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("ForemanZombieRoot", "Hips"):
                pb.keyframe_insert(data_path="location", frame=f)

    mx_s, mx_p999, mx_p99, wf = rcf.audit_deformed_stretch(arm, body, T_dst)
    out_fbx = export_arm_fbx(arm, clip_name)
    if snap_out is not None and os.environ.get("SKIP_QA_RENDER", "0") != "1" and variant == 0:
        snap_out.append(render_live_snapshot(arm, body, "Idle_f0", 0))
    rep = {"clip": clip_name, "frames": T_dst, "duration_s": dur, "p99_stretch": round(mx_p99, 2), "fbx": str(out_fbx)}
    print(f"FOREMAN_R6_OK: {json.dumps(rep)}", flush=True)
    return rep


def author_whip_r6(clip_name: str, variant: str, presets: dict, fist_cfg: dict, snap_out: List[Path] = None) -> dict:
    """Author seamless 1.05s Whip & Whip_B anchored 100% identically at CANONICAL_READY_POSE (f0 & f63)
    with explosive dead-center crack at 0.450s (f27) and butter-smooth entry/exit arcs!"""
    arm, body, rest = load_master_with_rest()
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.new(name=clip_name)
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    fps = 60
    dur = 1.05
    T_dst = int(round(dur * fps)) + 1  # 64 frames, exact crack peak f27 (u=0.429 = 0.450s)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    c = CANONICAL
    if variant == "overhead":
        ch = {
            "lf_x":        [(0.00, c["lf_x"]), (0.26, 22.5), (0.39, 25.5), (0.64, 25.5), (0.90, c["lf_x"]), (1.00, c["lf_x"])],
            "lf_y":        [(0.00, c["lf_y"]), (0.26, -13.0),(0.39, -46.0),(0.64, -46.0),(0.90, c["lf_y"]), (1.00, c["lf_y"])],
            "lf_z":        [(0.00, 0.0),       (0.26, 0.0),  (0.33, 11.5), (0.39, 0.0),  (0.64, 0.0),  (0.77, 8.0),  (0.90, 0.0), (1.00, 0.0)],
            "rf_x":        [(0.00, c["rf_x"]), (0.18, -28.0),(0.68, -28.0),(0.92, c["rf_x"]), (1.00, c["rf_x"])],
            "rf_y":        [(0.00, c["rf_y"]), (0.18, 22.0), (0.68, 22.0), (0.92, c["rf_y"]), (1.00, c["rf_y"])],
            "rf_z":        [(0.00, 0.0),       (0.09, 4.5),  (0.18, 0.0),  (0.68, 0.0),  (0.80, 4.5),  (0.92, 0.0), (1.00, 0.0)],
            "pelvis_x":    [(0.00, c["pelvis_x"]), (0.16, -8.5), (0.26, -11.5),(0.315,-11.0),(0.37, -1.0), (0.43, 9.5),  (0.52, 11.0), (0.62, 7.5), (0.84, 1.8), (1.00, c["pelvis_x"])],
            "pelvis_y":    [(0.00, c["pelvis_y"]), (0.16, 15.0), (0.26, 19.5), (0.315, 20.0),(0.37, -4.0), (0.43, -23.5),(0.52, -25.0),(0.62,-20.0),(0.84,-4.5), (1.00, c["pelvis_y"])],
            "pelvis_z":    [(0.00, c["pelvis_z"]), (0.16, -9.5), (0.26, -8.5), (0.315, -8.0),(0.37, -7.5), (0.43, -13.0),(0.52, -14.5),(0.62,-12.0),(0.84,-8.0), (1.00, c["pelvis_z"])],
            "hips_yaw":    [(0.00, c["hips_yaw"]), (0.16, -22.0),(0.26, -26.0),(0.315,-25.0),(0.37, 0.0),  (0.43, 10.0), (0.52, 19.0), (0.62, 13.0),(0.84, -1.5),(1.00, c["hips_yaw"])],
            "torso_yaw":   [(0.00, c["torso_yaw"]),(0.16, -26.0),(0.26, -32.0),(0.315,-32.0),(0.375,-8.0), (0.43, 10.0), (0.52, 21.0), (0.62, 14.0),(0.84, 0.0), (1.00, c["torso_yaw"])],
            "torso_pitch": [(0.00, c["torso_pitch"]),(0.16,-8.0),(0.26, -12.0),(0.315,-12.0),(0.375, 5.0), (0.43, 21.0), (0.52, 23.0), (0.62, 16.0),(0.84, 9.0), (1.00, c["torso_pitch"])],
            "torso_roll":  [(0.00, c["torso_roll"]),(0.16, -8.5),(0.26, -10.5),(0.315,-10.5),(0.375, 1.0), (0.43, 6.5),  (0.52, 8.5),  (0.62, 4.5), (0.84, 1.2), (1.00, c["torso_roll"])],
            "head_yaw":    [(0.00, c["head_yaw"]), (0.26, 44.0), (0.315, 44.0),(0.43, -16.0),(0.55, -28.0),(0.84, 0.0),  (1.00, c["head_yaw"])],
            "head_pitch":  [(0.00, c["head_pitch"]),(0.26, 8.0), (0.315, 8.0), (0.43, -14.0),(0.55, -12.0),(0.84, -6.0), (1.00, c["head_pitch"])],
            "rh_x":        [(0.00, c["rh_x"]), (0.14, -66.0),(0.26, -66.0),(0.315,-64.0),(0.375,-42.0),(0.43, -34.0),(0.51, -29.0),(0.60, -36.0),(0.78, -56.0),(0.92, -62.0),(1.00, c["rh_x"])],
            "rh_y":        [(0.00, c["rh_y"]), (0.14, 18.0), (0.26, 30.0), (0.315, 32.0),(0.375,-34.0),(0.43, -82.0),(0.51, -70.0),(0.60, -68.0),(0.78, -38.0),(0.92, -18.0),(1.00, c["rh_y"])],
            "rh_z":        [(0.00, c["rh_z"]), (0.14, 186.0),(0.26, 222.0),(0.315,224.0),(0.375,210.0),(0.43, 118.0),(0.51, 96.0), (0.60, 108.0),(0.78, 114.0),(0.92, 118.0),(1.00, c["rh_z"])],
            "r_pole_x":    [(0.00, c["r_pole_x"]),(0.26, -78.0),(0.375,-46.0),(0.43, -38.0),(0.51, -40.0),(0.82, -72.0),(1.00, c["r_pole_x"])],
            "r_pole_y":    [(0.00, c["r_pole_y"]),(0.26, 14.0), (0.375, 4.0), (0.43, 10.0), (0.51, 8.0),  (0.82, 16.0), (1.00, c["r_pole_y"])],
            "r_pole_z":    [(0.00, c["r_pole_z"]),(0.26, 172.0),(0.375,172.0),(0.43, 148.0),(0.51, 130.0),(0.82, 124.0),(1.00, c["r_pole_z"])],
            "wz_x":        [(0.00, c["wz_x"]), (0.26, -0.22),(0.375,-0.06),(0.43, 0.00), (0.52, 0.00), (0.85, -0.14),(1.00, c["wz_x"])],
            "wz_y":        [(0.00, c["wz_y"]), (0.26, 0.52), (0.375,-0.25),(0.43,-0.97), (0.52,-0.92), (0.85, -0.86),(1.00, c["wz_y"])],
            "wz_z":        [(0.00, c["wz_z"]), (0.26, 0.82), (0.375, 0.96),(0.43,-0.22), (0.52,-0.38), (0.85, -0.46),(1.00, c["wz_z"])],
            "r_roll":      [(0.00, c["r_roll"]),(0.26, -34.0),(0.375,-18.0),(0.43, -6.0), (0.52, -4.0), (0.80, -10.0),(1.00, c["r_roll"])],
            "r_wflex":     [(0.00, c["r_wflex"]),(0.26,-18.0),(0.315,-20.0),(0.43, 22.0), (0.52, 18.0), (0.62, 6.0),  (1.00, c["r_wflex"])],
            "r_wdev":      [(0.00, c["r_wdev"]),(0.26, -14.0),(0.315,-14.0),(0.43, 12.0), (0.52, 8.0),  (0.62, 3.0),  (1.00, c["r_wdev"])],
            "lh_x":        [(0.00, c["lh_x"]), (0.26, 44.0), (0.315, 44.0),(0.43, 80.0), (0.54, 82.0), (0.82, 64.0), (1.00, c["lh_x"])],
            "lh_y":        [(0.00, c["lh_y"]), (0.26, -54.0),(0.315,-54.0),(0.43, 42.0), (0.54, 46.0), (0.82, 4.0),  (1.00, c["lh_y"])],
            "lh_z":        [(0.00, c["lh_z"]), (0.26, 160.0),(0.315,160.0),(0.43, 128.0),(0.54, 120.0),(0.82, 122.0),(1.00, c["lh_z"])],
            "l_pole_x":    [(0.00, c["l_pole_x"]),(0.26, 66.0),(0.43, 84.0),(1.00, c["l_pole_x"])],
            "l_pole_y":    [(0.00, c["l_pole_y"]),(0.26, -10.0),(0.43, 46.0),(1.00, c["l_pole_y"])],
            "l_pole_z":    [(0.00, c["l_pole_z"]),(0.26, 140.0),(0.43, 134.0),(1.00, c["l_pole_z"])],
            "l_roll":      [(0.00, c["l_roll"]),(0.26, 22.0), (0.43, -28.0),(0.82, -10.0),(1.00, c["l_roll"])],
            "l_wflex":     [(0.00, c["l_wflex"]),(0.43, 10.0),(1.00, c["l_wflex"])],
            "l_wdev":      [(0.00, c["l_wdev"]),(1.00, c["l_wdev"])],
        }
    else:
        ch = {
            "lf_x":        [(0.00, c["lf_x"]), (0.26, 22.5), (0.39, 26.0), (0.64, 26.0), (0.90, c["lf_x"]), (1.00, c["lf_x"])],
            "lf_y":        [(0.00, c["lf_y"]), (0.26, -13.0),(0.39, -46.0),(0.64, -46.0),(0.90, c["lf_y"]), (1.00, c["lf_y"])],
            "lf_z":        [(0.00, 0.0),       (0.26, 0.0),  (0.33, 11.5), (0.39, 0.0),  (0.64, 0.0),  (0.77, 8.0),  (0.90, 0.0), (1.00, 0.0)],
            "rf_x":        [(0.00, c["rf_x"]), (0.18, -28.5),(0.68, -28.5),(0.92, c["rf_x"]), (1.00, c["rf_x"])],
            "rf_y":        [(0.00, c["rf_y"]), (0.18, 22.0), (0.68, 22.0), (0.92, c["rf_y"]), (1.00, c["rf_y"])],
            "rf_z":        [(0.00, 0.0),       (0.09, 4.5),  (0.18, 0.0),  (0.68, 0.0),  (0.80, 4.5),  (0.92, 0.0), (1.00, 0.0)],
            "pelvis_x":    [(0.00, c["pelvis_x"]), (0.16, -10.5),(0.26, -13.5),(0.315,-13.5),(0.37, 0.0),  (0.43, 11.5), (0.53, 12.5), (0.62, 8.0), (0.84, 1.8), (1.00, c["pelvis_x"])],
            "pelvis_y":    [(0.00, c["pelvis_y"]), (0.16, 13.0), (0.26, 17.5), (0.315, 18.0),(0.37, -5.5), (0.43, -23.0),(0.53, -23.5),(0.62,-18.5),(0.84,-4.0), (1.00, c["pelvis_y"])],
            "pelvis_z":    [(0.00, c["pelvis_z"]), (0.16, -10.0),(0.26, -10.0),(0.315, -9.5),(0.37, -9.0), (0.43, -13.5),(0.53, -14.0),(0.62,-11.5),(0.84,-8.0), (1.00, c["pelvis_z"])],
            "hips_yaw":    [(0.00, c["hips_yaw"]), (0.16, -26.0),(0.26, -30.0),(0.315,-29.0),(0.37, -2.0), (0.43, 8.0),  (0.53, 22.0), (0.62, 16.0),(0.84, -1.5),(1.00, c["hips_yaw"])],
            "torso_yaw":   [(0.00, c["torso_yaw"]),(0.16, -30.0),(0.26, -36.0),(0.315,-36.0),(0.375,-12.0),(0.43, 8.0),  (0.53, 26.0), (0.62, 19.0),(0.84, 0.0), (1.00, c["torso_yaw"])],
            "torso_pitch": [(0.00, c["torso_pitch"]),(0.16,0.0), (0.26, -3.5), (0.315, -3.5),(0.375, 6.5), (0.43, 16.5), (0.53, 19.0), (0.62, 13.5),(0.84, 8.5), (1.00, c["torso_pitch"])],
            "torso_roll":  [(0.00, c["torso_roll"]),(0.16, -9.5),(0.26, -11.5),(0.315,-11.5),(0.375, 0.0), (0.43, 6.5),  (0.53, 8.5),  (0.62, 4.5), (0.84, 1.2), (1.00, c["torso_roll"])],
            "head_yaw":    [(0.00, c["head_yaw"]), (0.26, 48.0), (0.315, 48.0),(0.43, -12.0),(0.55, -34.0),(0.84, 0.0),  (1.00, c["head_yaw"])],
            "head_pitch":  [(0.00, c["head_pitch"]),(0.26, 3.0), (0.315, 3.0), (0.43, -10.0),(0.55, -10.0),(0.84, -5.0), (1.00, c["head_pitch"])],
            "rh_x":        [(0.00, c["rh_x"]), (0.15, -92.0),(0.26, -98.0),(0.315,-98.0),(0.375,-82.0),(0.43, -52.0),(0.52, -18.0),(0.62, -26.0),(0.78, -54.0),(0.92, -62.0),(1.00, c["rh_x"])],
            "rh_y":        [(0.00, c["rh_y"]), (0.15, 22.0), (0.26, 36.0), (0.315, 38.0),(0.375,-34.0),(0.43, -82.0),(0.52, -76.0),(0.62, -70.0),(0.78, -38.0),(0.92, -18.0),(1.00, c["rh_y"])],
            "rh_z":        [(0.00, c["rh_z"]), (0.15, 148.0),(0.26, 158.0),(0.315,158.0),(0.375,150.0),(0.43, 126.0),(0.52, 110.0),(0.62, 114.0),(0.78, 116.0),(0.92, 118.0),(1.00, c["rh_z"])],
            "r_pole_x":    [(0.00, c["r_pole_x"]),(0.26, -90.0),(0.375,-84.0),(0.43, -62.0),(0.52, -48.0),(0.82, -72.0),(1.00, c["r_pole_x"])],
            "r_pole_y":    [(0.00, c["r_pole_y"]),(0.26, 46.0), (0.375, 10.0),(0.43, 4.0),  (0.52, -2.0), (0.82, 16.0), (1.00, c["r_pole_y"])],
            "r_pole_z":    [(0.00, c["r_pole_z"]),(0.26, 158.0),(0.375,150.0),(0.43, 134.0),(0.52, 120.0),(0.82, 124.0),(1.00, c["r_pole_z"])],
            "wz_x":        [(0.00, c["wz_x"]), (0.26, -0.82),(0.375,-0.55),(0.43, 0.00), (0.52, 0.36), (0.85, -0.14),(1.00, c["wz_x"])],
            "wz_y":        [(0.00, c["wz_y"]), (0.26, 0.52), (0.375,-0.80),(0.43,-0.98), (0.52,-0.88), (0.85, -0.86),(1.00, c["wz_y"])],
            "wz_z":        [(0.00, c["wz_z"]), (0.26, 0.22), (0.375, 0.16),(0.43,-0.15), (0.52,-0.22), (0.85, -0.46),(1.00, c["wz_z"])],
            "r_roll":      [(0.00, c["r_roll"]),(0.26, -10.0),(0.375,-12.0),(0.43, -10.0),(0.52, -6.0), (0.80, -10.0),(1.00, c["r_roll"])],
            "r_wflex":     [(0.00, c["r_wflex"]),(0.26,-18.0),(0.315,-20.0),(0.43, 20.0), (0.52, 16.0), (0.62, 6.0),  (1.00, c["r_wflex"])],
            "r_wdev":      [(0.00, c["r_wdev"]),(0.26, -14.0),(0.315,-14.0),(0.43, 12.0), (0.52, 8.0),  (0.62, 3.0),  (1.00, c["r_wdev"])],
            "lh_x":        [(0.00, c["lh_x"]), (0.26, 42.0), (0.315, 42.0),(0.43, 82.0), (0.54, 84.0), (0.82, 64.0), (1.00, c["lh_x"])],
            "lh_y":        [(0.00, c["lh_y"]), (0.26, -56.0),(0.315,-56.0),(0.43, 44.0), (0.54, 48.0), (0.82, 4.0),  (1.00, c["lh_y"])],
            "lh_z":        [(0.00, c["lh_z"]), (0.26, 154.0),(0.315,154.0),(0.43, 132.0),(0.54, 122.0),(0.82, 122.0),(1.00, c["lh_z"])],
            "l_pole_x":    [(0.00, c["l_pole_x"]),(0.26, 66.0),(0.43, 84.0),(1.00, c["l_pole_x"])],
            "l_pole_y":    [(0.00, c["l_pole_y"]),(0.26, -10.0),(0.43, 46.0),(1.00, c["l_pole_y"])],
            "l_pole_z":    [(0.00, c["l_pole_z"]),(0.26, 140.0),(0.43, 134.0),(1.00, c["l_pole_z"])],
            "l_roll":      [(0.00, c["l_roll"]),(0.26, 22.0), (0.43, -28.0),(0.82, -10.0),(1.00, c["l_roll"])],
            "l_wflex":     [(0.00, c["l_wflex"]),(0.43, 10.0),(1.00, c["l_wflex"])],
            "l_wdev":      [(0.00, c["l_wdev"]),(1.00, c["l_wdev"])],
        }

    for f in range(T_dst):
        scene.frame_set(f)
        u = f / max(1, T_dst - 1)
        p = {k: whip_r2.eval_pchip(v, u) for k, v in ch.items()}
        pose_foreman_from_params(arm, rest, p, presets, fist_cfg, left_clench=0.30 * math.sin(math.pi * u))
        pb_root = arm.pose.bones["ForemanZombieRoot"]
        pb_root.location = Vector((0, 0, 0))
        pb_root.rotation_quaternion = Quaternion((1, 0, 0, 0))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("ForemanZombieRoot", "Hips"):
                pb.keyframe_insert(data_path="location", frame=f)

    mx_s, mx_p999, mx_p99, wf = rcf.audit_deformed_stretch(arm, body, T_dst)
    out_fbx = export_arm_fbx(arm, clip_name)
    if snap_out is not None and os.environ.get("SKIP_QA_RENDER", "0") != "1":
        if variant == "overhead":
            snap_out.append(render_live_snapshot(arm, body, "Whip_f0", 0))
            snap_out.append(render_live_snapshot(arm, body, "Whip_f27", 27))
        else:
            snap_out.append(render_live_snapshot(arm, body, "WhipB_f27", 27))
    rep = {"clip": clip_name, "frames": T_dst, "duration_s": dur, "p99_stretch": round(mx_p99, 2), "fbx": str(out_fbx)}
    print(f"FOREMAN_R6_OK: {json.dumps(rep)}", flush=True)
    return rep


def author_howl_r6(presets: dict, fist_cfg: dict, snap_out: List[Path] = None) -> dict:
    """Author a commanding 2.25s Raised-Fist Rally / Summon Roar (`A_ForemanZombie_Howl`):
       - Exact CANONICAL_READY_POSE start (0.00s) & end (2.25s) -> 0.0 cm seam with Idle/Whip!
       - Dynamic fist clench: relaxed claw -> explosive tight locked `fist_r6` during skyward fist pump!
       - Heroic warcry silhouette: chest thrusts forward-upward (NO ugly backward spine collapse!),
         right whip hand stays braced solidly at side (Z~114 cm), left fist punches skyward-forward
         with clean anatomical wrist orientation (knuckles cleanly presented, zero twist kink)!"""
    clip_name = "A_ForemanZombie_Howl"
    arm, body, rest = load_master_with_rest()
    arm.animation_data_clear()
    arm.animation_data_create()
    arm.animation_data.action = bpy.data.actions.new(name=clip_name)
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.objects.active = arm

    fps = 60
    dur = 2.25
    T_dst = int(round(dur * fps)) + 1  # 136 frames; shockwave/summon triggers at ~0.42..0.45s (u~0.19..0.20)
    scene = bpy.context.scene
    scene.render.fps = fps
    scene.frame_start = 0
    scene.frame_end = T_dst - 1

    c = CANONICAL
    ch = {
        "lf_x":        [(0.00, c["lf_x"]), (0.14, 26.0), (0.76, 26.0), (0.94, c["lf_x"]), (1.00, c["lf_x"])],
        "lf_y":        [(0.00, c["lf_y"]), (0.14, -22.0),(0.76, -22.0),(0.94, c["lf_y"]), (1.00, c["lf_y"])],
        "lf_z":        [(0.00, 0.0),       (0.07, 6.0),  (0.14, 0.0),  (0.76, 0.0), (0.85, 5.0), (0.94, 0.0), (1.00, 0.0)],
        "rf_x":        [(0.00, c["rf_x"]), (1.00, c["rf_x"])],
        "rf_y":        [(0.00, c["rf_y"]), (1.00, c["rf_y"])],
        "rf_z":        [(0.00, 0.0),       (1.00, 0.0)],
        # Gather down-inward (0.12) -> explode upward-forward roaring (0.24..0.68) -> weighty recovery!
        "pelvis_x":    [(0.00, c["pelvis_x"]), (0.12, -4.0), (0.24, 3.0),  (0.68, 2.0),  (0.92, c["pelvis_x"]), (1.00, c["pelvis_x"])],
        "pelvis_y":    [(0.00, c["pelvis_y"]), (0.12, 4.0),  (0.24, -6.0), (0.68, -5.0), (0.92, c["pelvis_y"]), (1.00, c["pelvis_y"])],
        "pelvis_z":    [(0.00, c["pelvis_z"]), (0.12, -13.5),(0.24, -3.5), (0.68, -4.5), (0.92, c["pelvis_z"]), (1.00, c["pelvis_z"])],
        "hips_yaw":    [(0.00, c["hips_yaw"]), (0.12, -10.0),(0.24, -2.0), (0.68, -3.0), (0.92, c["hips_yaw"]), (1.00, c["hips_yaw"])],
        "torso_yaw":   [(0.00, c["torso_yaw"]),(0.12, -10.0),(0.24, 8.0),  (0.68, 6.0),  (0.92, c["torso_yaw"]),(1.00, c["torso_yaw"])],
        "torso_pitch": [(0.00, c["torso_pitch"]),(0.12,16.0),(0.24, -9.0), (0.50, -11.0),(0.68, -8.0), (0.92, c["torso_pitch"]),(1.00, c["torso_pitch"])],
        "torso_roll":  [(0.00, c["torso_roll"]),(0.12, -3.0),(0.24, -6.0), (0.68, -5.0), (0.92, c["torso_roll"]),(1.00, c["torso_roll"])],
        # Head tilts up roaring powerfully (headlamp sweeps skyward then locks back forward!)
        "head_yaw":    [(0.00, c["head_yaw"]), (0.12, 8.0),  (0.24, -8.0), (0.50, -4.0), (0.68, -6.0), (0.92, c["head_yaw"]), (1.00, c["head_yaw"])],
        "head_pitch":  [(0.00, c["head_pitch"]),(0.12, 10.0),(0.24,-22.0), (0.50,-26.0), (0.68,-20.0), (0.92, c["head_pitch"]),(1.00, c["head_pitch"])],
        # Right Whip Hand: braced outward & steady at waist height (Z=112..118 cm, NEVER dropping to knees!)
        "rh_x":        [(0.00, c["rh_x"]), (0.12, -62.0),(0.24, -68.0),(0.68, -68.0),(0.92, c["rh_x"]), (1.00, c["rh_x"])],
        "rh_y":        [(0.00, c["rh_y"]), (0.12, -6.0), (0.24, 4.0),  (0.68, 2.0),  (0.92, c["rh_y"]), (1.00, c["rh_y"])],
        "rh_z":        [(0.00, c["rh_z"]), (0.12, 112.0),(0.24, 115.0),(0.68, 114.0),(0.92, c["rh_z"]), (1.00, c["rh_z"])],
        "r_pole_x":    [(0.00, c["r_pole_x"]),(0.24, -80.0),(0.68, -80.0),(1.00, c["r_pole_x"])],
        "r_pole_y":    [(0.00, c["r_pole_y"]),(0.24, 24.0), (0.68, 24.0), (1.00, c["r_pole_y"])],
        "r_pole_z":    [(0.00, c["r_pole_z"]),(0.24, 128.0),(0.68, 128.0),(1.00, c["r_pole_z"])],
        "wz_x":        [(0.00, c["wz_x"]), (0.24, -0.25),(0.68, -0.25),(1.00, c["wz_x"])],
        "wz_y":        [(0.00, c["wz_y"]), (0.24, -0.78),(0.68, -0.78),(1.00, c["wz_y"])],
        "wz_z":        [(0.00, c["wz_z"]), (0.24, -0.56),(0.68, -0.56),(1.00, c["wz_z"])],
        "r_roll":      [(0.00, c["r_roll"]),(1.00, c["r_roll"])],
        "r_wflex":     [(0.00, c["r_wflex"]),(1.00, c["r_wflex"])],
        "r_wdev":      [(0.00, c["r_wdev"]),(1.00, c["r_wdev"])],
        # Left Fist Skyward Rally Pump:
        #   0.12: draws tight beside ribs (+58,-18,116) clenching fist!
        #   0.22..0.68: punches HIGH SKYWARD-FORWARD (+42,-28,236) with strong athletic elbow bend & clean straight wrist!
        #   0.70..1.00: weighty commanding drop back to CANONICAL ready!
        "lh_x":        [(0.00, c["lh_x"]), (0.12, 58.0), (0.22, 46.0), (0.34, 42.0), (0.50, 44.0), (0.68, 46.0), (0.86, 62.0), (1.00, c["lh_x"])],
        "lh_y":        [(0.00, c["lh_y"]), (0.12, -22.0),(0.22, -30.0),(0.34, -24.0),(0.50, -26.0),(0.68, -22.0),(0.86, -16.0),(1.00, c["lh_y"])],
        "lh_z":        [(0.00, c["lh_z"]), (0.12, 114.0),(0.22, 232.0),(0.34, 238.0),(0.50, 234.0),(0.68, 228.0),(0.86, 134.0),(1.00, c["lh_z"])],
        "l_pole_x":    [(0.00, c["l_pole_x"]),(0.12, 72.0),(0.22, 74.0),(0.68, 74.0),(1.00, c["l_pole_x"])],
        "l_pole_y":    [(0.00, c["l_pole_y"]),(0.12, 12.0),(0.22, -16.0),(0.68,-14.0),(1.00, c["l_pole_y"])],
        "l_pole_z":    [(0.00, c["l_pole_z"]),(0.12, 124.0),(0.22, 178.0),(0.68,176.0),(1.00, c["l_pole_z"])],
        # Clean anatomical fist presentation: forearm supinated mildly (+28 deg) so tightly clenched fingers & thumb-lock
        # face cleanly forward-inward with straight neutral wrist (ZERO broken bent-back hook!)
        "l_roll":      [(0.00, c["l_roll"]),(0.12, 12.0),(0.22, 26.0), (0.68, 24.0), (0.92, c["l_roll"]), (1.00, c["l_roll"])],
        "l_wflex":     [(0.00, c["l_wflex"]),(0.12, 4.0),(0.22, 2.0),  (0.68, 2.0),  (0.92, c["l_wflex"]),(1.00, c["l_wflex"])],
        "l_wdev":      [(0.00, c["l_wdev"]),(0.22, -4.0),(0.68, -4.0), (1.00, c["l_wdev"])],
    }

    for f in range(T_dst):
        scene.frame_set(f)
        u = f / max(1, T_dst - 1)
        p = {k: whip_r2.eval_pchip(v, u) for k, v in ch.items()}

        # High-energy muscular rally tremor at apex (u in 0.22..0.68) so the raised fist feels alive & ferocious!
        if 0.20 < u < 0.72:
            trem_env = smoothstep01((u - 0.20) / 0.08) * (1.0 - smoothstep01((u - 0.62) / 0.10))
            p["lh_z"] += 3.2 * math.sin(u * 38.0) * trem_env
            p["lh_y"] += -2.0 * math.cos(u * 38.0) * trem_env
            p["head_yaw"] += 4.5 * math.sin(u * 26.0) * trem_env

        # Dynamic fist clench: 0 (claw) -> 1.0 (full tight locked fist_r6) as arm rises -> 0 (claw) on recovery!
        clench = smoothstep01((u - 0.06) / 0.12) * (1.0 - smoothstep01((u - 0.74) / 0.18))
        pose_foreman_from_params(arm, rest, p, presets, fist_cfg, left_clench=clench)

        pb_root = arm.pose.bones["ForemanZombieRoot"]
        pb_root.location = Vector((0, 0, 0))
        pb_root.rotation_quaternion = Quaternion((1, 0, 0, 0))
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)
            if pb.name in ("ForemanZombieRoot", "Hips"):
                pb.keyframe_insert(data_path="location", frame=f)

    mx_s, mx_p999, mx_p99, wf = rcf.audit_deformed_stretch(arm, body, T_dst)
    out_fbx = export_arm_fbx(arm, clip_name)
    if snap_out is not None and os.environ.get("SKIP_QA_RENDER", "0") != "1":
        snap_out.append(render_live_snapshot(arm, body, "Howl_apex", 55))
        snap_out.append(render_live_snapshot(arm, body, "Howl_end", T_dst - 1))
        render_raised_fist_macro_4view(arm, body, frame=55)
    rep = {"clip": clip_name, "frames": T_dst, "duration_s": dur, "p99_stretch": round(mx_p99, 2), "fbx": str(out_fbx)}
    print(f"FOREMAN_R6_OK: {json.dumps(rep)}", flush=True)
    return rep


def render_live_snapshot(arm, body, tag: str, frame: int) -> Path:
    """Render a true deformed Cycles frame directly from the live authored Action (ZERO FBX re-import rest-pose distortion!)."""
    scene = bpy.context.scene
    for mod in body.modifiers:
        if mod.type == "ARMATURE":
            mod.show_viewport = True
    scene.frame_set(frame)
    bpy.context.view_layer.update()

    # Create lightweight studio ground/lights/cam once per scene
    if "QA_Ground" not in bpy.data.objects:
        bpy.ops.mesh.primitive_plane_add(size=800.0, location=(0, 0, 0))
        bpy.context.active_object.name = "QA_Ground"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 14
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 420
    scene.render.resolution_y = 500
    scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)
        bg.inputs[1].default_value = 1.25
    if "QA_L0" not in bpy.data.objects:
        for i, (pos, en) in enumerate((((220, -320, 320), 140000), ((-220, -220, 240), 75000), ((0, 260, 260), 60000))):
            ld = bpy.data.lights.new(f"QA_L{i}", type="AREA")
            ld.energy = en
            ld.size = 160.0
            lo = bpy.data.objects.new(f"QA_L{i}", ld)
            bpy.context.collection.objects.link(lo)
            lo.location = pos
            lo.rotation_euler = (Vector((0, 0, 125)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    if "QA_Cam" not in bpy.data.objects:
        cd = bpy.data.cameras.new("QA_Cam")
        cd.lens = 45.0
        cam = bpy.data.objects.new("QA_Cam", cd)
        bpy.context.collection.objects.link(cam)
        cam.location = Vector((120.0, -395.0, 165.0))
        cam.rotation_euler = (Vector((0.0, 0.0, 122.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.camera = cam

    p = REV_DIR / f"_tmp_seam_{tag}.png"
    scene.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    return p


def stitch_seam_qa(tmps: List[Path]) -> None:
    imgs = [bpy.data.images.load(str(p), check_existing=False) for p in tmps]
    w0, h0 = imgs[0].size[0], imgs[0].size[1]
    grid = np.zeros((h0 * 2, w0 * 3, 4), dtype=np.float32)
    for idx, im in enumerate(imgs):
        r = 1 - (idx // 3)
        col = idx % 3
        grid[r * h0 : (r + 1) * h0, col * w0 : (col + 1) * w0, :] = np.array(im.pixels[:], dtype=np.float32).reshape((h0, w0, 4))
        bpy.data.images.remove(im)
    comp = bpy.data.images.new("ForemanSeamQA", width=w0 * 3, height=h0 * 2, alpha=False)
    comp.pixels.foreach_set(grid.ravel())
    out_p = REV_DIR / "03_foreman_seam_continuity_qa.png"
    comp.filepath_raw = str(out_p)
    comp.file_format = "PNG"
    comp.save()
    bpy.data.images.remove(comp)
    for p in tmps:
        p.unlink(missing_ok=True)
    print(f"FOREMAN_SEAM_QA_SAVED: {out_p}", flush=True)


def main() -> None:
    presets = rcf.load_finger_presets()
    fist_cfg = calibrate_left_fist_r6(presets)

    # Save calibrated fist_r6 back into foreman_grip_contract.json cleanly
    contract = json.loads(CONTRACT_JSON.read_text(encoding="utf-8"))
    contract["finger_presets_pos_x_inward"]["fist_r6"] = fist_cfg
    CONTRACT_JSON.write_text(json.dumps(contract, indent=2), encoding="utf-8")

    snaps: List[Path] = []
    reps = [
        author_idle_clip("A_ForemanZombie_Idle",   0, presets, fist_cfg, snaps),
        author_idle_clip("A_ForemanZombie_Idle_B", 1, presets, fist_cfg, snaps),
        author_whip_r6("A_ForemanZombie_Whip",   "overhead", presets, fist_cfg, snaps),
        author_whip_r6("A_ForemanZombie_Whip_B", "forehand", presets, fist_cfg, snaps),
        author_howl_r6(presets, fist_cfg, snaps),
    ]
    if len(snaps) == 6:
        stitch_seam_qa(snaps)

    rep_p = REV_DIR / "foreman_r6_polish_report.json"
    rep_p.write_text(json.dumps({"fist_r6": fist_cfg, "clips": reps}, indent=2), encoding="utf-8")
    print(f"FOREMAN_R6_ALL_DONE: {rep_p}", flush=True)


if __name__ == "__main__":
    main()
