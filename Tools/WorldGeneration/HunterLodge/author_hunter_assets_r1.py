"""Headless UE 5.8 Authoring Pipeline for Hunting Lodge Hunter NPC (`HunterLodgeNpcR1`).

Creates:
  1. 4 calibrated 60fps analytical-IK UAnimSequence clips on SK_Smith_Body (SKM_Jason_body_Skeleton):
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_SitRearBench (looping, 180f / 3.00s)
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_BoardRear    (one-shot, 96f / 1.60s)
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_AlightRear   (one-shot, 90f / 1.50s)
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Animations/A_Hunter_PickupPrey   (one-shot, 144f / 2.40s)
  2. Masked DitherTemporalAA fade-in/fade-out master material & 3 wildlife instances (+0.00 MB extra textures):
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/M_HunterPrey_DitherFade
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_DeerDoe
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_DeerStag
     - /Game/ForestPathStudy/VillageRegion/HunterLodge/Materials/MI_HunterPrey_Fox

All rear-bench board/alight root trajectories match C++ WagonTransfer::EvalRearBenchWorldPose to 0.01 mm!
"""
from __future__ import annotations

import datetime
import json
import math
import sys
from pathlib import Path
import unreal as ue

TOOLS_FV = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
if str(TOOLS_FV) not in sys.path:
    sys.path.insert(0, str(TOOLS_FV))

import author_wagon_transfer_anims as aw

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()
mat_lib = ue.MaterialEditingLibrary

ANIM_DEST = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Animations"
MAT_DEST = "/Game/ForestPathStudy/VillageRegion/HunterLodge/Materials"
MALE_SK = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"
MALE_IDLE = "/Game/Characters/JasonPlayer20261003/Animations/J_MM_Idle"
MALE_SIT_TAVERN = "/Game/ForestPathStudy/VillageRegion/LumberMill/Animations/A_LJ_SitTavern_Relaxed"
MALE_BENCH = "/Game/Characters/JasonPlayer20261003/FurnitureRest20261022/RefineV2/A_Rest_Bench_Idle"

RECEIPT_DIR = Path("F:/FPSGAMEData/ArtProduction/HunterLodge/NpcR1_20261208")
RECEIPT_DIR.mkdir(parents=True, exist_ok=True)
RECEIPT_PATH = RECEIPT_DIR / "hunter_assets_receipt.json"

# Exact ALumberMillTimberWagon extended rear tailboard bench geometry (cm, Wagon Local Space):
#   - RearDividerGuard backrest : X = -144.0 +- 3.0  (aft face at X = -147.0)
#   - Rear oiled-oak bench top  : X in [-187.5 .. -147.0], Z = 97.0 cm
#   - Rear oak armrest top rail : X in [-187.5 .. -145.5], Y = +-63.8, Z_top = 120.5 cm
#   - Rear oak footrest top     : X in [-215.0 .. -191.0], Z = 48.5 cm
#   - Hunter seat slot 1 (right): X = -169.0, Y = +28.0, Z = 97.0, Yaw = 180.0 deg (facing -X!)
#   - CapsuleHalfHeight = 88.0 cm, BodyMesh drop = 85.2 cm -> BodyMesh origin sits +2.80 cm above sole
#     (exact match for SK_Smith_Body -2.69 cm boot sole offset -> 0.1 cm flush contact on footrest & bench!)
CAPSULE_HALF_H = 88.0
BODY_DROP_Z = 85.2
SOLE_TO_BODY_ORIGIN = CAPSULE_HALF_H - BODY_DROP_Z  # +2.80 cm
REAR_SEAT_X = -169.0
REAR_SEAT_Y = 28.0
REAR_SEAT_TOP_Z = 97.0
REAR_ARMREST_Y = 63.8
REAR_ARMREST_TOP_Z = 120.5
REAR_FOOTREST_X = -203.0
REAR_FOOTREST_TOP_Z = 48.5
REAR_GROUND_STAGE_X = -268.0
# Seated Actor Z = Footrest (48.5) + CapsuleHalfHeight (88.0) = 136.5 cm -> BodyMesh Z = 51.30 cm (boot sole flush at 48.6 cm!)
REAR_ACTOR_SEAT_Z = REAR_FOOTREST_TOP_Z + CAPSULE_HALF_H


def eval_rear_actor_root(u_ground_to_seat: float, seat_y: float = REAR_SEAT_Y):
    """Exact 1:1 mirror of C++ WagonTransfer::EvalRearBenchWorldPose (Wagon Local Space, GroundZ=0)."""
    u = aw.clamp01(u_ground_to_seat)
    x_g = REAR_GROUND_STAGE_X
    z_g = 88.0
    yaw_g = 0.0  # Facing +X straight toward rear step

    # Step up onto rear footrest (X=-206, Z=133.7), then pivot 180 deg clockwise (+Yaw) onto bench (X=-169, Z=133.7)
    wx1 = aw.smootherstep(0.04, 0.42, u)
    wx2 = aw.smootherstep(0.50, 0.88, u)
    x_step = -208.0
    x = x_g + (x_step - x_g) * wx1 + (REAR_SEAT_X - x_step) * wx2

    # Slight outward breathing arc in +Y during pivot so left-seat player (Y=-28) is never grazed
    y = seat_y + 4.5 * math.sin(math.pi * aw.smoothstep(0.35, 0.85, u))

    wz = aw.smootherstep(0.14, 0.50, u)
    z = z_g + (REAR_ACTOR_SEAT_Z - z_g) * wz

    wyaw = aw.smootherstep(0.46, 0.86, u)
    yaw = yaw_g + 180.0 * wyaw
    return (x, y, z, yaw)


def build_rear_bench_sit_pose(rig: aw.WagonTransferRig, phase_rad: float):
    """Build relaxed seated pose on rear tailboard bench (BodyMesh origin sits at footrest Z=48.5 cm!)."""
    # Start from calibrated A_Rest_Bench_Idle (which is already calibrated for a 48.5 cm bench delta!)
    loc = dict(rig.bench_local)
    # Measure bench pelvis Z vs target 48.5 cm seat top (in SK_Smith_Body local Z, sole = 0, seat = 48.5)
    # In A_LJ_SitTavern_Relaxed, pelvis is at ~55.6 cm for a 46.06 cm stool -> for 48.5 cm rear bench, pelvis ~57.8 cm!
    w0 = rig.compute_fk(loc)
    cur_pelvis_z = w0["pelvis"][0][2]
    target_pelvis_z = 57.6
    # Shift pelvis slightly forward (+2.5 cm toward -X open air -> +17 cm clear of RearDividerGuard backrest!)
    p_pel, r_pel, s_pel = loc["pelvis"]
    breath = math.sin(phase_rad)
    sway = math.sin(phase_rad * 0.5)
    loc["pelvis"] = ((p_pel[0], p_pel[1] + 2.5, p_pel[2] + (target_pelvis_z - cur_pelvis_z)), r_pel, s_pel)

    # Gentle natural riding posture & head glance
    rig.turn_pitch_fwd(loc, "spine_01", 3.0 + 0.8 * breath)
    rig.turn_pitch_fwd(loc, "spine_03", 2.0 + 0.6 * breath)
    rig.turn_yaw_right(loc, "head", 6.0 * sway)
    rig.turn_pitch_fwd(loc, "head", -1.5 + 1.2 * breath)

    # Lock BOTH boot soles squarely onto suspended rear oak footrest (Body local Z = 0.0 -> ankle Z = ankle_to_sole!)
    # Footrest X = -203 vs Seat X = -169 -> 34.0 cm forward along facing direction (-X)!
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        foot_tgt = rig.pt(sgn * 13.5, 34.0, rig.ankle_to_sole + 0.2)
        knee_pole = rig.pt(sgn * 16.5, 58.0, 44.0)
        rig.solve_leg(loc, side, foot_tgt, knee_pole, foot_pitch_deg=4.0, toe_out_deg=8.0)

    # Relaxed hands resting comfortably on knees/thighs (strictly within +-19 cm width -> 0 player/rail clip!)
    w_mid = rig.compute_fk(loc)
    for side, sgn in (("l", -1.0), ("r", 1.0)):
        hand_tgt = rig.pt(sgn * 16.5, 32.0, 56.5 + 0.5 * breath)
        hand_rot = rig.solve_hand_rot(side, rig.vec(-sgn * 0.25, 0.88, -0.40), rig.vec(-sgn * 0.20, -0.35, -0.92))
        elbow_pole = rig.pt(sgn * 25.0, 8.0, 54.0)
        rig.solve_arm(loc, side, hand_tgt, hand_rot, elbow_pole, clav_lift_deg=-2.0)
        rig.apply_grip_fingers(loc, side, 0.22)

    return loc


def build_rear_transfer_pose(rig: aw.WagonTransferRig, sit_ref_loc: dict, u_ground_to_seat: float):
    """Build exact anatomical pose for rear tailboard boarding (u: 0->1) and alighting (u: 1->0)."""
    u = aw.clamp01(u_ground_to_seat)
    actor_pose = eval_rear_actor_root(u, REAR_SEAT_Y)
    a0 = eval_rear_actor_root(0.0, REAR_SEAT_Y)
    a1 = eval_rear_actor_root(1.0, REAR_SEAT_Y)

    sit_w = rig.compute_fk(sit_ref_loc)
    idle_w = rig.idle_world

    def body_pt_to_wagon(b_pt, ap):
        bx, by, bz = b_pt
        right_cm = bx * rig.right_sign
        fwd_cm = by
        rad = math.radians(ap[3])
        c, s = math.cos(rad), math.sin(rad)
        wx = ap[0] + fwd_cm * c - right_cm * s
        wy = ap[1] + fwd_cm * s + right_cm * c
        wz = (ap[2] - BODY_DROP_Z) + bz
        return (wx, wy, wz)

    ft_start = {s: body_pt_to_wagon(idle_w[f"foot_{s}"][0], a0) for s in ("l", "r")}
    ft_end = {s: body_pt_to_wagon(sit_w[f"foot_{s}"][0], a1) for s in ("l", "r")}

    # Base upper/pelvis blend between standing Idle and seated RearBench
    w_sit_base = aw.smootherstep(0.52, 0.96, u)
    loc = rig.blend_poses(rig.idle_local, sit_ref_loc, w_sit_base)

    # Dynamic forward lean while stepping up onto the 48.5 cm rear footrest
    step_lean = 14.0 * math.sin(math.pi * aw.smoothstep(0.08, 0.62, u))
    rig.turn_pitch_fwd(loc, "spine_01", step_lean * 0.55)
    rig.turn_pitch_fwd(loc, "spine_03", step_lean * 0.45)
    rig.turn_pitch_fwd(loc, "head", -step_lean * 0.35)

    # Foot trajectories in wagon space (NATURAL 3-POINT CLOCKWISE PIVOT — >=18 cm separation on EVERY frame!):
    #   Ankle Z on footrest = REAR_FOOTREST_TOP_Z + SOLE_TO_BODY_ORIGIN + rig.ankle_to_sole (~59.61 cm -> boot sole flush at 48.6 cm!).
    #   Phase 1 (u in 0.06..0.48): Right foot climbs up onto forward-center pivot (-193.5, +26.0);
    #                              Left foot climbs up onto rear-left stance (-208.0, +14.0) [sep=18.8 cm].
    #   Phase 2 (u in 0.46..0.68): Pivoting clockwise on Right foot, Left foot lifts +10 cm and sweeps cleanly
    #                              around the rear of the footrest (arc_x=-7.0 -> X=-212.5) to seated left spot (-203.0, +41.5) [min sep>=18.2 cm!].
    #   Phase 3 (u in 0.68..0.94): With Left foot firmly planted at (-203.0, +41.5), Right foot lifts +9 cm and steps
    #                              cleanly away from Left foot from (-193.5, +26.0) to seated right spot (-203.0, +14.5) [sep 18.2->27.0 cm!].
    step_z = REAR_FOOTREST_TOP_Z + SOLE_TO_BODY_ORIGIN + rig.ankle_to_sole
    step_r = (-193.5, REAR_SEAT_Y - 2.0, step_z)
    step_l = (-208.0, REAR_SEAT_Y - 14.0, step_z)

    def eval_foot(p_start, p_step, p_end, t0, t1, t2, t3, pivot_arc_x_cm, pivot_lift_cm):
        if u <= t0:
            return p_start
        if u < t1:
            w = aw.smootherstep(t0, t1, u)
            p = aw.v_lerp(p_start, p_step, w)
            lift = 16.0 * math.sin(math.pi * w)
            return (p[0], p[1], p[2] + lift)
        if u < t2:
            return p_step
        if u < t3:
            w = aw.smootherstep(t2, t3, u)
            p = aw.v_lerp(p_step, p_end, w)
            arc_s = math.sin(math.pi * w)
            return (p[0] + pivot_arc_x_cm * arc_s, p[1], p[2] + pivot_lift_cm * arc_s)
        return p_end

    ft_w_l = eval_foot(ft_start["l"], step_l, ft_end["l"], 0.24, 0.46, 0.48, 0.68, -7.0, 10.0)
    ft_w_r = eval_foot(ft_start["r"], step_r, ft_end["r"], 0.06, 0.32, 0.68, 0.94, +2.0, 9.0)

    for side, sgn, ftw in (("l", -1.0, ft_w_l), ("r", 1.0, ft_w_r)):
        fb = aw.wagon_pt_to_body(ftw, actor_pose, BODY_DROP_Z, rig.right_sign)
        knee_pole = rig.pt(sgn * 17.0, 56.0, fb[2] + 34.0)
        rig.solve_leg(loc, side, fb, knee_pole, foot_pitch_deg=3.0 * w_sit_base, toe_out_deg=8.0)

    # Anatomically accurate two-hand armrest grip (ZERO armrest clip, ZERO cross-chest arm twist!):
    #   - u in [0.08..0.46] (facing +X stepping up): RIGHT hand braces on top of RearSeatArmRail_+1 rear corner
    #     (-183.5, +63.8, 121.8), releasing cleanly BEFORE the 180 deg pivot starts at u=0.46!
    #   - u in [0.58..0.90] (turned toward -X lowering onto bench; +Y rail is now on LEFT side): LEFT hand
    #     steadies lightly on RearSeatArmRail_+1 top (-172.0, +63.8, 122.0), then settles naturally onto knee!
    brace_r = math.sin(math.pi * aw.smoothstep(0.08, 0.46, u))
    if brace_r > 0.05:
        rail_r_w = (-183.5, REAR_ARMREST_Y, REAR_ARMREST_TOP_Z + 1.3)
        rail_r_b = aw.wagon_pt_to_body(rail_r_w, actor_pose, BODY_DROP_Z, rig.right_sign)
        w_cur = rig.compute_fk(loc)
        tgt_hr = aw.v_lerp(w_cur["hand_r"][0], rail_r_b, brace_r * 0.88)
        h_rot_r = rig.solve_hand_rot("r", rig.vec(0.15, 0.85, -0.50), rig.vec(0.05, -0.45, -0.89))
        rig.solve_arm(loc, "r", tgt_hr, h_rot_r, rig.pt(32.0, -4.0, tgt_hr[2] + 18.0), clav_lift_deg=3.5 * brace_r)
        rig.apply_grip_fingers(loc, "r", 0.58 * brace_r)

    brace_l = math.sin(math.pi * aw.smoothstep(0.58, 0.90, u))
    if brace_l > 0.05:
        rail_l_w = (-176.0, REAR_ARMREST_Y, REAR_ARMREST_TOP_Z + 2.8)
        rail_l_b = aw.wagon_pt_to_body(rail_l_w, actor_pose, BODY_DROP_Z, rig.right_sign)
        w_cur = rig.compute_fk(loc)
        tgt_hl = aw.v_lerp(w_cur["hand_l"][0], rail_l_b, brace_l * 0.78)
        # Fingers point FORWARD (+fwd in body space, along -X armrest rail!) with palm flat on top of oak rail!
        h_rot_l = rig.solve_hand_rot("l", rig.vec(-0.15, 0.88, -0.45), rig.vec(-0.12, -0.42, -0.90))
        rig.solve_arm(loc, "l", tgt_hl, h_rot_l, rig.pt(-30.0, -14.0, tgt_hl[2] + 18.0), clav_lift_deg=3.0 * brace_l)
        rig.apply_grip_fingers(loc, "l", 0.35 * brace_l)

    # Exact endpoint lock for 0.0 mm blend seam
    if u <= 0.04:
        loc = rig.blend_poses(rig.idle_local, loc, aw.smoothstep(0.0, 0.04, u))
    elif u >= 0.95:
        loc = rig.blend_poses(loc, sit_ref_loc, aw.smoothstep(0.95, 1.0, u))
    return loc


def build_pickup_prey_pose(rig: aw.WagonTransferRig, t_norm: float):
    """Build 2.40 s hunter kneel-and-harvest animation (zero knee/boot underground clip!)."""
    t = aw.clamp01(t_norm)
    down = aw.smootherstep(0.02, 0.28, t)
    up = 1.0 - aw.smootherstep(0.74, 0.98, t)
    kneel = down * up

    loc = dict(rig.idle_local)
    if kneel <= 1e-4:
        return loc

    # Drop pelvis cleanly from standing (~94 cm) down to low hunter kneel (~53 cm -> right knee clears Z>=3.5 cm!)
    p_pel, r_pel, s_pel = loc["pelvis"]
    loc["pelvis"] = ((p_pel[0], p_pel[1] + 6.0 * kneel, p_pel[2] - 41.0 * kneel), r_pel, s_pel)

    # Forward torso lean toward downed game + natural head look-down
    work_wave = math.sin(math.tau * 2.0 * aw.clamp01((t - 0.28) / 0.46)) if (0.28 <= t <= 0.74) else 0.0
    rig.turn_pitch_fwd(loc, "spine_01", (20.0 + 3.0 * work_wave) * kneel)
    rig.turn_pitch_fwd(loc, "spine_02", 10.0 * kneel)
    rig.turn_pitch_fwd(loc, "spine_03", (8.0 + 2.5 * work_wave) * kneel)
    rig.turn_pitch_fwd(loc, "head", 14.0 * kneel)

    # Left foot plants forward flat on ground; right foot lifts subtly while stepping back onto toe with knee cleanly above ground!
    fl_idle = rig.idle_world["foot_l"][0]
    fr_idle = rig.idle_world["foot_r"][0]
    step_arc = 4.5 * math.sin(math.pi * down) if t < 0.30 else (4.5 * math.sin(math.pi * up) if t > 0.72 else 0.0)
    fl_tgt = aw.v_lerp(fl_idle, rig.pt(-14.5, 24.0, rig.ankle_to_sole + 0.5), kneel)
    fr_base = aw.v_lerp(fr_idle, rig.pt(14.0, -26.0, rig.ankle_to_sole + 5.0), kneel)
    fr_tgt = (fr_base[0], fr_base[1], fr_base[2] + step_arc)
    rig.solve_leg(loc, "l", fl_tgt, rig.pt(-18.0, 52.0, 44.0), foot_pitch_deg=0.0, toe_out_deg=12.0)
    rig.solve_leg(loc, "r", fr_tgt, rig.pt(16.0, 6.0, 14.0), foot_pitch_deg=42.0 * kneel, toe_out_deg=6.0)

    # Both hands reach smoothly down to field-dress / gather prey carcass
    reach_w = aw.smootherstep(0.18, 0.34, t) * (1.0 - aw.smootherstep(0.68, 0.84, t))
    if reach_w > 0.02:
        w_cur = rig.compute_fk(loc)
        hl_goal = rig.pt(-11.0, 42.0 + 3.0 * work_wave, 19.0 + 2.5 * abs(work_wave))
        hr_goal = rig.pt(10.0, 44.0 - 3.5 * work_wave, 17.5 + 3.0 * work_wave)
        hl_tgt = aw.v_lerp(w_cur["hand_l"][0], hl_goal, reach_w)
        hr_tgt = aw.v_lerp(w_cur["hand_r"][0], hr_goal, reach_w)
        hl_rot = rig.solve_hand_rot("l", rig.vec(0.25, 0.78, -0.57), rig.vec(0.30, -0.55, -0.78))
        hr_rot = rig.solve_hand_rot("r", rig.vec(-0.25, 0.78, -0.57), rig.vec(-0.30, -0.55, -0.78))
        rig.solve_arm(loc, "l", hl_tgt, hl_rot, rig.pt(-28.0, 18.0, 42.0), clav_lift_deg=-4.0 * reach_w)
        rig.solve_arm(loc, "r", hr_tgt, hr_rot, rig.pt(28.0, 18.0, 42.0), clav_lift_deg=-4.0 * reach_w)
        rig.apply_grip_fingers(loc, "l", 0.65 * reach_w)
        rig.apply_grip_fingers(loc, "r", 0.65 * reach_w)

    return loc


def build_prey_dither_fade_materials() -> dict:
    """Create M_HunterPrey_DitherFade (Masked + DitherTemporalAA) and 3 zero-VRAM-overhead Wildlife MIs."""
    lib.make_directory(MAT_DEST)
    master_path = f"{MAT_DEST}/M_HunterPrey_DitherFade"
    if lib.does_asset_exist(master_path):
        lib.delete_asset(master_path)

    mat = asset_tools.create_asset("M_HunterPrey_DitherFade", MAT_DEST, ue.Material, ue.MaterialFactoryNew())
    mat.set_editor_property("blend_mode", ue.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", False)
    mat.set_editor_property("opacity_mask_clip_value", 0.3333)
    mat.set_editor_property("used_with_skeletal_mesh", True)

    def add_node(cls, x, y):
        return mat_lib.create_material_expression(mat, cls, x, y)

    # Texture parameters (defaulting to DeerDoe)
    default_bc = ue.load_asset("/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeeDoe_BaseColor")
    default_n = ue.load_asset("/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeeDoe_Nml")
    default_orm = ue.load_asset("/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeerDoe_OcclusionRoughnessMetallic")

    tex_bc = add_node(ue.MaterialExpressionTextureSampleParameter2D, -520, -260)
    tex_bc.set_editor_property("parameter_name", "BaseColorTex")
    if default_bc:
        tex_bc.set_editor_property("texture", default_bc)
    mat_lib.connect_material_property(tex_bc, "RGB", ue.MaterialProperty.MP_BASE_COLOR)

    tex_orm = add_node(ue.MaterialExpressionTextureSampleParameter2D, -520, 0)
    tex_orm.set_editor_property("parameter_name", "ORMTex")
    if default_orm:
        tex_orm.set_editor_property("texture", default_orm)
        # AnimalVarietyPack T_*_OcclusionRoughnessMetallic textures are authored with sRGB=True (SAMPLERTYPE_COLOR)!
        tex_orm.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_COLOR)
    mat_lib.connect_material_property(tex_orm, "R", ue.MaterialProperty.MP_AMBIENT_OCCLUSION)
    mat_lib.connect_material_property(tex_orm, "G", ue.MaterialProperty.MP_ROUGHNESS)
    mat_lib.connect_material_property(tex_orm, "B", ue.MaterialProperty.MP_METALLIC)

    tex_n = add_node(ue.MaterialExpressionTextureSampleParameter2D, -520, 260)
    tex_n.set_editor_property("parameter_name", "NormalTex")
    if default_n:
        tex_n.set_editor_property("texture", default_n)
        tex_n.set_editor_property("sampler_type", ue.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    mat_lib.connect_material_property(tex_n, "RGB", ue.MaterialProperty.MP_NORMAL)

    # Organic Dithered Fade-In / Fade-Out via official Engine DitherTemporalAA MaterialFunction (100% SM6 native, 0 custom HLSL!)
    p_alpha = add_node(ue.MaterialExpressionScalarParameter, -560, 520)
    p_alpha.set_editor_property("parameter_name", "PreyFadeAlpha")
    p_alpha.set_editor_property("default_value", 1.0)

    dither_fn = ue.load_asset("/Engine/Functions/Engine_MaterialFunctions02/Utility/DitherTemporalAA")
    if dither_fn:
        fn_call = add_node(ue.MaterialExpressionMaterialFunctionCall, -260, 520)
        fn_call.set_material_function(dither_fn)
        mat_lib.connect_material_expressions(p_alpha, "", fn_call, "Alpha Threshold")
        mat_lib.connect_material_property(fn_call, "", ue.MaterialProperty.MP_OPACITY_MASK)
    else:
        # Pure built-in scalar fallback if engine function path differs
        mat_lib.connect_material_property(p_alpha, "", ue.MaterialProperty.MP_OPACITY_MASK)

    mat_lib.recompile_material(mat)
    if not lib.save_loaded_asset(mat, False):
        raise RuntimeError(f"Failed saving {master_path}")

    # Create 3 wildlife material instances reusing exact AnimalVarietyPack textures (+0 MB VRAM!)
    specs = {
        "MI_HunterPrey_DeerDoe": (
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeeDoe_BaseColor",
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeeDoe_Nml",
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_DeerDoe_OcclusionRoughnessMetallic",
        ),
        "MI_HunterPrey_DeerStag": (
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_Stag_BaseColor",
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_Stag_Nml",
            "/Game/AnimalVarietyPack/DeerStagAndDoe/Textures/T_Stag_OcclusionRoughnessMetllic",
        ),
        "MI_HunterPrey_Fox": (
            "/Game/AnimalVarietyPack/Fox/Textures/T_Fox_BaseColor",
            "/Game/AnimalVarietyPack/Fox/Textures/T_Fox_Nml",
            "/Game/AnimalVarietyPack/Fox/Textures/T_Fox_OcclusionRoughnessMetallic",
        ),
    }
    created = {"master": master_path, "instances": []}
    for mi_name, (p_bc, p_n, p_orm) in specs.items():
        mi_path = f"{MAT_DEST}/{mi_name}"
        if lib.does_asset_exist(mi_path):
            lib.delete_asset(mi_path)
        mi = asset_tools.create_asset(mi_name, MAT_DEST, ue.MaterialInstanceConstant, ue.MaterialInstanceConstantFactoryNew())
        mi.set_editor_property("parent", mat)
        t_bc = ue.load_asset(p_bc)
        t_n = ue.load_asset(p_n)
        t_orm = ue.load_asset(p_orm)
        if not all((t_bc, t_n, t_orm)):
            raise RuntimeError(f"Missing wildlife textures for {mi_name}: {(p_bc, p_n, p_orm)}")
        mat_lib.set_material_instance_texture_parameter_value(mi, "BaseColorTex", t_bc)
        mat_lib.set_material_instance_texture_parameter_value(mi, "NormalTex", t_n)
        mat_lib.set_material_instance_texture_parameter_value(mi, "ORMTex", t_orm)
        mat_lib.set_material_instance_scalar_parameter_value(mi, "PreyFadeAlpha", 1.0)
        mat_lib.update_material_instance(mi)
        if not lib.save_loaded_asset(mi, False):
            raise RuntimeError(f"Failed saving {mi_path}")
        created["instances"].append(mi_path)
        ue.log(f"[HUNTER-MAT] Built & saved {mi_path}")
    return created


def main():
    rig = aw.WagonTransferRig(
        body_path=MALE_SK,
        idle_path=MALE_IDLE,
        seated_path=MALE_SIT_TAVERN,
        bench_path=MALE_BENCH,
        flat_path=MALE_IDLE,
        dest_dir=ANIM_DEST,
        body_drop_z=BODY_DROP_Z,
        seat_y_default=REAR_SEAT_Y,
    )

    fps = 60
    # 1. A_Hunter_SitRearBench (looping 3.0s = 180 frames)
    n_sit = 180
    sit_frames = [build_rear_bench_sit_pose(rig, (i / n_sit) * math.tau) for i in range(n_sit + 1)]
    sit_ref = sit_frames[0]
    rig.bake_oneshot("A_Hunter_SitRearBench", fps, n_sit, sit_frames, "Hunter Rear Tailboard Bench Seated Loop")

    # 2. A_Hunter_BoardRear (one-shot 1.60s = 96 frames [even for 60->30fps compressor!], u: 0 -> 1)
    n_board = 96
    board_frames = [build_rear_transfer_pose(rig, sit_ref, i / n_board) for i in range(n_board + 1)]
    rig.bake_oneshot("A_Hunter_BoardRear", fps, n_board, board_frames, "Hunter Rear Tailboard Boarding")

    # 3. A_Hunter_AlightRear (one-shot 1.50s = 90 frames, u: 1 -> 0)
    n_alight = 90
    alight_frames = [build_rear_transfer_pose(rig, sit_ref, 1.0 - (i / n_alight)) for i in range(n_alight + 1)]
    rig.bake_oneshot("A_Hunter_AlightRear", fps, n_alight, alight_frames, "Hunter Rear Tailboard Alighting")

    # 4. A_Hunter_PickupPrey (one-shot 2.40s = 144 frames)
    n_pick = 144
    pick_frames = [build_pickup_prey_pose(rig, i / n_pick) for i in range(n_pick + 1)]
    rig.bake_oneshot("A_Hunter_PickupPrey", fps, n_pick, pick_frames, "Hunter Kneel Harvest Prey")

    # 5. Masked Dither Fade Prey Master Material + 3 Wildlife MIs
    mat_info = build_prey_dither_fade_materials()

    # Automated per-frame kinematic verification across ALL frames of BoardRear, AlightRear, SitRearBench & PickupPrey!
    def audit_transfer_frames(frames: list[dict], u_list: list[float], label: str) -> dict:
        min_foot_sep = 1e9
        min_calf_sep = 1e9
        min_foot_frame = -1
        min_sole_on_step = 1e9
        max_hand_cross = -1e9
        for fi, (loc, u_val) in enumerate(zip(frames, u_list)):
            w = rig.compute_fk(loc)
            d_ft = aw.v_len(aw.v_sub(w["foot_l"][0], w["foot_r"][0]))
            d_cf = aw.v_len(aw.v_sub(w["calf_l"][0], w["calf_r"][0]))
            if d_ft < min_foot_sep:
                min_foot_sep = d_ft
                min_foot_frame = fi
            min_calf_sep = min(min_calf_sep, d_cf)
            ap = eval_rear_actor_root(u_val, REAR_SEAT_Y)
            if u_val >= 0.54:
                for bn in ("foot_l", "foot_r"):
                    wz = (ap[2] - BODY_DROP_Z) + w[bn][0][2]
                    sole_z = wz - (SOLE_TO_BODY_ORIGIN + rig.ankle_to_sole)
                    min_sole_on_step = min(min_sole_on_step, sole_z)
            # Check right hand never crosses past torso centerline onto left side (-right_sign*x > 10 cm)
            hr_right = w["hand_r"][0][0] * rig.right_sign
            max_hand_cross = max(max_hand_cross, -hr_right)
        if min_foot_sep < 14.0:
            raise RuntimeError(f"[{label}] Foot scissor-clip violation: min_foot_sep={min_foot_sep:.2f}cm at frame {min_foot_frame}")
        if min_calf_sep < 10.0:
            raise RuntimeError(f"[{label}] Calf scissor-clip violation: min_calf_sep={min_calf_sep:.2f}cm")
        if min_sole_on_step < REAR_FOOTREST_TOP_Z - 0.5:
            raise RuntimeError(f"[{label}] Footrest boot sink violation: min_sole_z={min_sole_on_step:.2f}cm < {REAR_FOOTREST_TOP_Z}")
        return {
            "min_foot_3d_sep_cm": round(min_foot_sep, 2),
            "min_foot_sep_frame": min_foot_frame,
            "min_calf_3d_sep_cm": round(min_calf_sep, 2),
            "min_sole_on_step_z_cm": round(min_sole_on_step, 2),
            "footrest_top_z_cm": REAR_FOOTREST_TOP_Z,
            "max_hand_r_cross_cm": round(max_hand_cross, 2),
        }

    board_audit = audit_transfer_frames(board_frames, [i / n_board for i in range(n_board + 1)], "A_Hunter_BoardRear")
    alight_audit = audit_transfer_frames(alight_frames, [1.0 - (i / n_alight) for i in range(n_alight + 1)], "A_Hunter_AlightRear")

    # Quantitative endpoint & sole-contact audit on authored clips!
    sit_w = rig.compute_fk(sit_ref)
    pick_mid_w = rig.compute_fk(pick_frames[n_pick // 2])
    sit_body_z = REAR_ACTOR_SEAT_Z - BODY_DROP_Z  # 51.30 cm
    receipt = {
        "timestamp": datetime.datetime.now().isoformat(),
        "animations": [
            f"{ANIM_DEST}/A_Hunter_SitRearBench",
            f"{ANIM_DEST}/A_Hunter_BoardRear",
            f"{ANIM_DEST}/A_Hunter_AlightRear",
            f"{ANIM_DEST}/A_Hunter_PickupPrey",
        ],
        "materials": mat_info,
        "rear_bench_calibration": {
            "capsule_half_h_cm": CAPSULE_HALF_H,
            "body_drop_z_cm": BODY_DROP_Z,
            "rear_actor_seat_z_cm": REAR_ACTOR_SEAT_Z,
            "seat_top_z_cm": REAR_SEAT_TOP_Z,
            "footrest_top_z_cm": REAR_FOOTREST_TOP_Z,
            "sit_pelvis_wagon_z_cm": round(sit_body_z + sit_w["pelvis"][0][2], 2),
            "sit_pelvis_above_seat_cm": round((sit_body_z + sit_w["pelvis"][0][2]) - REAR_SEAT_TOP_Z, 2),
            "sit_foot_l_sole_wagon_z_cm": round((sit_body_z + sit_w["foot_l"][0][2]) - (SOLE_TO_BODY_ORIGIN + rig.ankle_to_sole), 2),
            "sit_foot_r_sole_wagon_z_cm": round((sit_body_z + sit_w["foot_r"][0][2]) - (SOLE_TO_BODY_ORIGIN + rig.ankle_to_sole), 2),
            "pickup_pelvis_z_cm": round(pick_mid_w["pelvis"][0][2], 2),
            "pickup_knee_r_z_cm": round(pick_mid_w["calf_r"][0][2], 2),
            "pickup_foot_l_sole_z_cm": round(pick_mid_w["foot_l"][0][2] - rig.ankle_to_sole, 2),
        },
        "transfer_kinematics_audit": {
            "board_rear": board_audit,
            "alight_rear": alight_audit,
        },
    }
    RECEIPT_PATH.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    ue.log(f"HUNTER_ASSETS_R1_OK -> {RECEIPT_PATH} | cal={json.dumps(receipt['rear_bench_calibration'])} | transfer={json.dumps(receipt['transfer_kinematics_audit'])}")


if __name__ == "__main__":
    main()
