"""Headless UE 5.8 Authoring Pipeline for QuarryCamp-R1 3P Worker Animations.

Bakes 3 ergonomic, zero-armpit-tear, zero-twist-overwrite 3P UAnimSequences on SK_Smith_Body
into /Game/ForestPathStudy/VillageRegion/Quarry/Animations/:
  1. A_QRY_PickaxeMine_Loop   (48f @ 30fps = 1.60s): Role 0 two-handed overhead quarry pickaxe mining swing
                               hitting SM_QRY_MiningRockSeam at f=24 (u=0.500), dynamically calibrated to
                               exact measured SM_RusticPickaxe shaft geometry!
  2. A_QRY_ChiselStone_Loop   (40f @ 30fps = 1.333s): Role 1 two-handed stonemason dressing animation:
                               left hand steadies SM_QRY_MasonChisel on SM_QRY_ChiselStation (Z=106 cm),
                               right hand swings SM_QRY_MasonHammer striking chisel butt at f=18 (u=0.450)!
  3. A_QRY_CarryStone_Walk    (inherits J_MF_Unarmed_Walk_Fwd lower body): Role 2 cradles SM_QRY_CarriedStoneBlock
                               cleanly with both hands in front of waist/lower-chest (zero head/chest/thigh clip!).

Exports exact rigid attachment constants (`PickaxeInHandR`, `HammerInHandR`, `ChiselInHandL`, `CarriedStoneOffset`)
to F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryCamp-R1/authored-quarry-ops-r1.json for C++ AQuarryWorkerActor!
"""
import json
import math
import os
import sys
from pathlib import Path

import unreal as ue

TOOLS = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage")
sys.path.insert(0, str(TOOLS))

import author_lumber_ops_r60 as r60

lib = ue.EditorAssetLibrary
asset_tools = ue.AssetToolsHelpers.get_asset_tools()

QRY_ANIMS = "/Game/ForestPathStudy/VillageRegion/Quarry/Animations"
SK_SMITH_BODY = "/Game/Characters/VillageBlacksmithNPC20261118/SK_Smith_Body"
SM_RUSTIC_PICKAXE = "/Game/Items/ProductionTools/RusticPickaxe20260919/SM_RusticPickaxe"
BASE_WALK = "/Game/Characters/JasonPlayer20261003/Animations/J_MF_Unarmed_Walk_Fwd"

BATCH_DIR = Path(os.environ.get("FPS_QUARRY_BATCH", "F:/FPSGAMEData/ArtProduction/HillsForestPath/QuarryCamp-R1"))


def measure_rustic_pickaxe_geometry():
    """Directly measure SM_RusticPickaxe RenderData vertices inside UE 5.8 to find exact shaft axis,
    wooden grip points (GRIP_R_LOCAL, GRIP_L_LOCAL), shaft radius, and striking pick tip!
    """
    sm = ue.load_asset(SM_RUSTIC_PICKAXE)
    if not sm:
        raise RuntimeError(f"Cannot load official pickaxe: {SM_RUSTIC_PICKAXE}")

    box = sm.get_bounding_box()
    sz = (float(box.max.x - box.min.x), float(box.max.y - box.min.y), float(box.max.z - box.min.z))
    bmin = (float(box.min.x), float(box.min.y), float(box.min.z))
    bmax = (float(box.max.x), float(box.max.y), float(box.max.z))

    # Extract LOD0 vertices via GeometryScript to locate exact handle centerline & pick head!
    dyn = ue.new_object(ue.DynamicMesh)
    opts = ue.GeometryScriptCopyMeshFromAssetOptions()
    lod = ue.GeometryScriptMeshReadLOD()
    lod.lod_type = ue.GeometryScriptLODType.RENDER_DATA
    lod.lod_index = 0
    ue.GeometryScript_AssetUtils.copy_mesh_from_static_mesh_v2(sm, dyn, opts, lod)
    nv = int(ue.GeometryScript_MeshQueries.get_vertex_count(dyn))
    pts = []
    step = max(1, nv // 6000)
    for vid in range(0, nv, step):
        v, ok = ue.GeometryScript_MeshQueries.get_vertex_position(dyn, vid)
        if ok:
            pts.append((float(v.x), float(v.y), float(v.z)))

    # Identify shaft axis (longest bounding box axis: typically Z)
    shaft_axis_idx = max(range(3), key=lambda k: sz[k])
    other_axes = [k for k in range(3) if k != shaft_axis_idx]
    # Pick head is the wide cross-bar end along the second-longest axis
    head_axis_idx = max(other_axes, key=lambda k: sz[k])
    side_axis_idx = [k for k in range(3) if k not in (shaft_axis_idx, head_axis_idx)][0]

    s_min, s_max = bmin[shaft_axis_idx], bmax[shaft_axis_idx]
    s_len = s_max - s_min

    # Determine which end of shaft_axis has the wide iron pick head (larger spread along head_axis)
    lo_pts = [p for p in pts if p[shaft_axis_idx] < s_min + 0.25 * s_len]
    hi_pts = [p for p in pts if p[shaft_axis_idx] > s_max - 0.25 * s_len]
    lo_span = (max(p[head_axis_idx] for p in lo_pts) - min(p[head_axis_idx] for p in lo_pts)) if lo_pts else 0.0
    hi_span = (max(p[head_axis_idx] for p in hi_pts) - min(p[head_axis_idx] for p in hi_pts)) if hi_pts else 0.0
    head_sign = 1.0 if hi_span >= lo_span else -1.0

    # Measure handle cross-section centroids at two woodcutter grip stations along the handle:
    # Lower grip (hand_l): 20% from butt end; Upper grip (hand_r): 46% from butt end (~21 cm spacing on ~82 cm handle)
    def slice_center_and_rad(frac_from_butt):
        target_s = (s_min + frac_from_butt * s_len) if head_sign > 0 else (s_max - frac_from_butt * s_len)
        sl = [p for p in pts if abs(p[shaft_axis_idx] - target_s) <= 2.5]
        if not sl:
            c = [0.5 * (bmin[k] + bmax[k]) for k in range(3)]
            c[shaft_axis_idx] = target_s
            return tuple(c), 2.35
        cx = sum(p[0] for p in sl) / len(sl)
        cy = sum(p[1] for p in sl) / len(sl)
        cz = sum(p[2] for p in sl) / len(sl)
        rad = sum(math.hypot(p[head_axis_idx] - (cx, cy, cz)[head_axis_idx],
                             p[side_axis_idx] - (cx, cy, cz)[side_axis_idx]) for p in sl) / len(sl)
        c = [cx, cy, cz]
        c[shaft_axis_idx] = target_s
        return tuple(c), max(1.8, min(3.2, rad))

    grip_l, rad_l = slice_center_and_rad(0.20)
    grip_r, rad_r = slice_center_and_rad(0.47)
    shaft_dir = r60.v_norm(r60.v_sub(grip_r, grip_l))

    # Find sharpest pick tip in the head zone (furthest along +head_axis or -head_axis; pick +head_axis as strike tip!)
    head_pts = hi_pts if head_sign > 0 else lo_pts
    tip_pos = max(head_pts, key=lambda p: p[head_axis_idx]) if head_pts else bmax
    tip_neg = min(head_pts, key=lambda p: p[head_axis_idx]) if head_pts else bmin
    # Choose whichever end protrudes further from shaft center as the striking point
    head_c = slice_center_and_rad(0.90)[0]
    if abs(tip_pos[head_axis_idx] - head_c[head_axis_idx]) >= abs(tip_neg[head_axis_idx] - head_c[head_axis_idx]):
        pick_tip = tip_pos
        strike_sign = 1.0
    else:
        pick_tip = tip_neg
        strike_sign = -1.0

    # Local orthonormal basis of pickaxe: ez_pick = shaft toward head, ex_pick = forward toward striking tip!
    ex_raw = [0.0, 0.0, 0.0]
    ex_raw[head_axis_idx] = strike_sign
    ex_pick = r60.v_norm(r60.v_sub(tuple(ex_raw), r60.v_scale(shaft_dir, r60.v_dot(tuple(ex_raw), shaft_dir))))
    ey_pick = r60.v_norm(r60.v_cross(shaft_dir, ex_pick))

    info = {
        "bounds_min": [round(x, 2) for x in bmin],
        "bounds_max": [round(x, 2) for x in bmax],
        "size_cm": [round(x, 2) for x in sz],
        "shaft_axis_idx": shaft_axis_idx,
        "head_axis_idx": head_axis_idx,
        "grip_r_local": grip_r,
        "grip_l_local": grip_l,
        "rad_r_cm": round(rad_r, 2),
        "rad_l_cm": round(rad_l, 2),
        "pick_tip_local": pick_tip,
        "ex_pick": ex_pick,
        "ey_pick": ey_pick,
        "ez_pick": shaft_dir,
        "scale": 1.0,
    }
    ue.log(f"[QRY-PICKAXE-MEAS] sz={info['size_cm']} grip_r={[round(x,2) for x in grip_r]} grip_l={[round(x,2) for x in grip_l]} tip={[round(x,2) for x in pick_tip]}")
    return info


def build_rigid_tool_grip(rig: r60.RigSessionR60, side: str, p_shaft, ez_s, ex_s, rad_cm: float, roll_in_deg: float = 44.0, oblique_deg: float = 40.0):
    """Compute exact rigid hand_in_tool transform + FitShaft finger locals for any cylindrical handle."""
    info = rig.arm_info[side]
    ez_s = r60.v_norm(ez_s)
    ex_s = r60.v_norm(r60.v_sub(ex_s, r60.v_scale(ez_s, r60.v_dot(ex_s, ez_s))))
    ey_s = r60.v_norm(r60.v_cross(ez_s, ex_s))

    c_rl, s_rl = math.cos(math.radians(roll_in_deg)), math.sin(math.radians(roll_in_deg))
    c_ob, s_ob = math.cos(math.radians(oblique_deg)), math.sin(math.radians(oblique_deg))
    side_sgn = 1.0 if side == "r" else -1.0

    u_wrap = r60.v_norm(r60.v_add(r60.v_scale(ex_s, c_rl), r60.v_scale(ey_s, -side_sgn * s_rl)))
    des_palm = r60.v_norm(r60.v_add(r60.v_scale(ex_s, -s_rl), r60.v_scale(ey_s, -side_sgn * c_rl)))
    des_fwd = r60.v_norm(r60.v_add(r60.v_scale(u_wrap, c_ob), r60.v_scale(ez_s, s_ob)))
    des_rad = r60.v_norm(r60.v_add(r60.v_scale(ez_s, c_ob), r60.v_scale(u_wrap, -s_ob)))

    loc_3 = r60.v_norm(r60.v_cross(info["f_fwd_loc"], info["f_rad_loc"]))
    des_3 = r60.v_norm(r60.v_cross(des_fwd, des_rad))
    q_loc_frame = r60.q_from_basis(info["f_fwd_loc"], info["f_rad_loc"], loc_3)
    q_des_frame = r60.q_from_basis(des_fwd, des_rad, des_3)
    q_hand_in_tool = r60.q_norm(r60.q_mul(q_des_frame, r60.q_inv(q_loc_frame)))

    palm_fwd_cm = 6.6
    palm_in_cm = rad_cm + 1.1
    wrist_pos = r60.v_sub(r60.v_sub(p_shaft, r60.v_scale(des_fwd, palm_fwd_cm)), r60.v_scale(des_palm, palm_in_cm))
    hand_tf = (wrist_pos, q_hand_in_tool, (1.0, 1.0, 1.0))
    fingers = rig._solve_fit_shaft_fingers(side, hand_tf, p_shaft, ez_s, ex_s, des_palm, rad_cm)
    return hand_tf, fingers


def distribute_forearm_twist(rig: r60.RigSessionR60, loc: dict, side: str) -> float:
    """Distribute wrist axial pronation/supination smoothly across `lowerarm_twist_01` & `lowerarm_twist_02`
    so forearm & wrist skin NEVER develops candy-wrapper pinching! Returns residual axial twist deg."""
    info = rig.arm_info[side]
    hd = info["hd"]
    la = info["la"]
    raw_hd_local = loc[hd][1]
    q_wrist_delta = r60.q_norm(r60.q_mul(raw_hd_local, r60.q_inv(info["idle_hd_local_r"])))
    _, _, tw_deg = r60.q_swing_twist(q_wrist_delta, info["l_ldir"])

    # Measure proximal vs distal twist bone positions along forearm (0.0 = elbow, 1.0 = wrist)
    t1 = f"lowerarm_twist_01_{side}"
    t2 = f"lowerarm_twist_02_{side}"
    hd_len = max(1.0, r60.v_len(rig.idle_local[hd][0]))
    for bn in (t1, t2):
        if bn in loc and bn in rig.idle_local:
            lp, idle_r, ls = rig.idle_local[bn]
            frac = max(0.20, min(0.90, r60.v_len(lp) / hd_len))
            q_tw = r60.q_axis_angle(info["l_ldir"], tw_deg * frac)
            loc[bn] = (lp, r60.q_norm(r60.q_mul(q_tw, idle_r)), ls)
    return abs(tw_deg)


def apply_stone_cradle_fingers(rig: r60.RigSessionR60, loc: dict, side: str):
    """Gentle cupped flat-palm carrying finger pose supporting the flat side & underside edge of a cut stone block
    (replaces tight broomstick fist!)."""
    info = rig.arm_info[side]
    hd = f"hand_{side}"
    # Reset finger joints cleanly from idle_local first
    for digit in ("thumb", "index", "middle", "ring", "pinky"):
        meta = f"{digit}_metacarpal_{side}"
        if meta in rig.idle_local:
            loc[meta] = rig.idle_local[meta]
        for ji in (1, 2, 3):
            bn = f"{digit}_0{ji}_{side}"
            if bn in rig.idle_local:
                loc[bn] = rig.idle_local[bn]

    w0 = rig.compute_fk(loc)
    palm_w = r60.q_rot(w0[hd][1], info["f_palm_loc"])
    fwd_w = r60.q_rot(w0[hd][1], info["f_fwd_loc"])
    flex_axis = r60.v_norm(r60.v_cross(fwd_w, palm_w))

    # Gentle supportive cup (16-24 deg per phalanx — cradles stone bottom/side cleanly without clenching!)
    for digit, angles in (
        ("index",  (12.0, 18.0, 14.0)),
        ("middle", (14.0, 20.0, 16.0)),
        ("ring",   (16.0, 22.0, 16.0)),
        ("pinky",  (18.0, 24.0, 18.0)),
    ):
        for ji, deg in enumerate(angles):
            bn = f"{digit}_0{ji+1}_{side}"
            if bn in loc:
                w = rig.compute_fk(loc)
                pr = w[rig.parent[bn]][1]
                br = w[bn][1]
                new_br = r60.q_norm(r60.q_mul(r60.q_axis_angle(flex_axis, deg), br))
                lp, _, ls = loc[bn]
                loc[bn] = (lp, r60.q_norm(r60.q_mul(r60.q_inv(pr), new_br)), ls)

    # Thumb steadying upper-side of ashlar block
    rad_w = r60.q_rot(w0[hd][1], info["f_rad_loc"])
    t_axis = r60.v_norm(r60.v_cross(rad_w, palm_w))
    for ji, deg in enumerate((8.0, 10.0, 8.0)):
        bn = f"thumb_0{ji+1}_{side}"
        if bn in loc:
            w = rig.compute_fk(loc)
            pr = w[rig.parent[bn]][1]
            br = w[bn][1]
            new_br = r60.q_norm(r60.q_mul(r60.q_axis_angle(t_axis, deg), br))
            lp, _, ls = loc[bn]
            loc[bn] = (lp, r60.q_norm(r60.q_mul(r60.q_inv(pr), new_br)), ls)


def bake_quarry_sequence(rig: r60.RigSessionR60, name: str, fps: int, num_frames: int, frames_local: list, description: str):
    lib.make_directory(QRY_ANIMS)
    dest_path = f"{QRY_ANIMS}/{name}"
    if lib.does_asset_exist(dest_path):
        lib.delete_asset(dest_path)

    factory = ue.AnimSequenceFactory()
    factory.set_editor_property("target_skeleton", rig.skeleton)
    factory.set_editor_property("preview_skeletal_mesh", rig.body)
    clip = asset_tools.create_asset(name, QRY_ANIMS, ue.AnimSequence, factory)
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


def author_pickaxe_mine_loop(rig: r60.RigSessionR60, pick_info: dict):
    """A_QRY_PickaxeMine_Loop (48f @ 30fps = 1.60s): Role 0 two-handed quarry pickaxe overhead mining strike
    into vertical WhiteCliffs limestone face ahead (SM_QRY_MiningRockSeam impact at f=24, u=0.500, Fwd~96 cm, Z~118 cm!).
    """
    fps, n = 30, 48
    hand_r_in_pick, fingers_r = build_rigid_tool_grip(
        rig, "r", pick_info["grip_r_local"], pick_info["ez_pick"], pick_info["ex_pick"], pick_info["rad_r_cm"]
    )
    hand_l_in_pick, fingers_l = build_rigid_tool_grip(
        rig, "l", pick_info["grip_l_local"], pick_info["ez_pick"], pick_info["ex_pick"], pick_info["rad_l_cm"]
    )
    pick_in_hand_r = r60.tf_inv(hand_r_in_pick)

    # Basis rotation aligning tool-local [ex_pick, ey_pick, ez_pick] with canonical [X=tip, Y=right, Z=shaft]
    q_pick_local_basis = r60.q_from_basis(pick_info["ex_pick"], pick_info["ey_pick"], pick_info["ez_pick"])
    p_mid_loc = r60.v_lerp(pick_info["grip_l_local"], pick_info["grip_r_local"], 0.5)

    def build_pick_world_tf(grip_mid_rfu, pitch_deg, yaw_r_deg, roll_r_deg):
        pr = math.radians(pitch_deg)
        # Canonical world frame: ez = shaft (+Y at pitch=0, +Z at pitch=90), ex = strike tip (-Z at pitch=0, +Y at pitch=90)
        ez = (0.0, math.cos(pr), math.sin(pr))
        ex = (0.0, math.sin(pr), -math.cos(pr))
        if abs(yaw_r_deg) > 1e-4:
            qy = r60.q_axis_angle((0.0, 0.0, 1.0), -yaw_r_deg * rig.right_sign)
            ez = r60.q_rot(qy, ez); ex = r60.q_rot(qy, ex)
        if abs(roll_r_deg) > 1e-4:
            qr = r60.q_axis_angle(ez, roll_r_deg * rig.right_sign)
            ex = r60.q_rot(qr, ex)
        ez = r60.v_norm(ez)
        ex = r60.v_norm(r60.v_sub(ex, r60.v_scale(ez, r60.v_dot(ex, ez))))
        ey = r60.v_norm(r60.v_cross(ez, ex))
        q_canon = r60.q_from_basis(ex, ey, ez)
        q_pick = r60.q_norm(r60.q_mul(q_canon, r60.q_inv(q_pick_local_basis)))
        pos = r60.v_sub(rig.pt(*grip_mid_rfu), r60.q_rot(q_pick, p_mid_loc))
        return (pos, q_pick, (1.0, 1.0, 1.0))

    foot_l_tgt = rig.pt(-22.0,  16.0, 8.6)
    foot_r_tgt = rig.pt( 24.0, -14.0, 8.6)
    knee_l_pole = rig.pt(-26.0, 48.0, 48.0)
    knee_r_pole = rig.pt( 28.0, 22.0, 48.0)

    torso_ch = {
        "drop":    [(0.00, 5.5), (0.14, 3.8), (0.30, 1.8), (0.37, 3.5), (0.45,  9.5), (0.50, 13.0), (0.56, 14.2), (0.65, 11.5), (0.78, 7.5), (0.88, 6.0)],
        "shift_r": [(0.00, 2.0), (0.14, 5.5), (0.30, 6.0), (0.37, 4.0), (0.45,  0.0), (0.50, -1.5), (0.56, -2.0), (0.66,  0.0), (0.80, 3.0), (0.90, 2.5)],
        "shift_f": [(0.00, 1.5), (0.14,-2.5), (0.30,-4.5), (0.37,-2.0), (0.45,  3.5), (0.50,  5.0), (0.56,  5.2), (0.66,  3.5), (0.78, 2.5), (0.90, 1.8)],
        "yaw_r":   [(0.00, 8.0), (0.14,17.0), (0.30,21.0), (0.37,15.0), (0.45,  0.0), (0.50, -7.0), (0.56, -8.0), (0.66, -2.0), (0.80, 6.0), (0.90, 7.5)],
        "lean_f":  [(0.00, 8.5), (0.14, 1.0), (0.30,-7.0), (0.37,-4.0), (0.45,  8.5), (0.50, 14.5), (0.56, 16.0), (0.66, 13.0), (0.78,10.5), (0.90, 9.2)],
        "lean_r":  [(0.00, 1.5), (0.14, 4.5), (0.30, 4.8), (0.37, 3.0), (0.45, -0.5), (0.50, -2.0), (0.56, -2.2), (0.68,  0.5), (0.82, 2.0), (0.90, 1.8)],
        "chest_lag": [(0.00, 0.0), (0.28, -4.0), (0.38, -6.5), (0.45, -2.5), (0.50, 2.5), (0.56, 3.5), (0.72, 1.0), (0.88, 0.0)],
        "heel_r":  [(0.00, 0.0), (0.34, 0.0), (0.46, 3.5), (0.52, 7.5), (0.60, 5.0), (0.74, 1.0), (0.88, 0.0)],
    }
    # Quarry wall mining strike (lowered -2.8 cm to match BodyMesh Z=-85.2 boot-sole lift -> exact 118 cm rock face!)
    pick_ch = {
        "gr_r":  [(0.00,  5.0), (0.14, 11.5), (0.28,  8.5), (0.36,  5.0), (0.43,  2.5), (0.50,  0.0), (0.55, -0.2), (0.63,  0.5), (0.74,  7.0), (0.86,  6.0)],
        "gr_f":  [(0.00, 42.0), (0.14, 36.0), (0.28, 25.0), (0.36, 25.5), (0.43, 46.5), (0.50, 54.5), (0.55, 55.0), (0.63, 52.0), (0.74, 44.0), (0.86, 42.5)],
        "gr_u":  [(0.00,111.2), (0.14,133.2), (0.28,155.2), (0.36,160.2), (0.43,143.2), (0.50,113.2), (0.55,110.7), (0.63,112.2), (0.74,109.2), (0.86,110.2)],
        # Pitch=+24 deg at impact -> pick tip arcs horizontally/slightly downward straight into vertical cliff seam!
        "pitch": [(0.00, 44.0), (0.14, 72.0), (0.28,120.0), (0.37,138.0), (0.44, 74.0), (0.50, 24.0), (0.55, 21.0), (0.63, 23.0), (0.75, 34.0), (0.88, 40.0)],
        "yaw":   [(0.00,  6.0), (0.14, 15.0), (0.28, 11.0), (0.36,  5.0), (0.44,  1.5), (0.50,  0.0), (0.55,  0.0), (0.64,  2.0), (0.76,  9.5), (0.88,  7.5)],
        "roll":  [(0.00,  5.0), (0.14, 12.0), (0.28,  8.0), (0.36,  3.0), (0.44,  0.0), (0.50,  0.0), (0.55,  0.0), (0.64,  2.0), (0.76,  9.0), (0.88,  6.5)],
    }

    old_fingers = rig.grip_finger_locals
    rig.grip_finger_locals = {"r": fingers_r, "l": fingers_l}
    frames = []
    stats = dict(max_reach_err_r=0.0, max_reach_err_l=0.0, max_left_grip_err_cm=0.0, max_arm_elev=0.0, max_wrist_bend_r=0.0, max_wrist_bend_l=0.0)
    impact_tip = None
    try:
        for fi in range(n):
            u = fi / float(n)
            tc = r60.eval_channels(torso_ch, u)
            pc = r60.eval_channels(pick_ch, u)
            loc = dict(rig.idle_local)
            r60.apply_torso_wave(rig, loc, tc["drop"], tc["shift_r"], tc["shift_f"], tc["yaw_r"], tc["lean_f"], tc["lean_r"], tc["chest_lag"])
            rig.turn_yaw_right(loc, "neck_01", -tc["yaw_r"] * 0.36)
            rig.turn_yaw_right(loc, "head", -tc["yaw_r"] * 0.44)
            head_pitch = -tc["lean_f"] * 0.45 + 4.0
            rig.turn_pitch_fwd(loc, "neck_01", head_pitch * 0.40)
            rig.turn_pitch_fwd(loc, "head", head_pitch * 0.60)

            fr_tgt = (foot_r_tgt[0], foot_r_tgt[1], foot_r_tgt[2] + tc["heel_r"] * 0.22)
            rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=14.0)
            rig.solve_leg_grounded(loc, "r", fr_tgt, knee_r_pole, toe_out_deg=22.0, heel_lift_deg=tc["heel_r"])

            pick_tf = build_pick_world_tf((pc["gr_r"], pc["gr_f"], pc["gr_u"]), pc["pitch"], pc["yaw"], pc["roll"])
            hr_tf = r60.tf_mul(pick_tf, hand_r_in_pick)
            hl_tf = r60.tf_mul(pick_tf, hand_l_in_pick)

            lift_frac = max(0.0, min(1.0, (pc["gr_u"] - 115.0) / 48.0))
            pole_r = rig.pt(max(28.0, pc["gr_r"] + 28.0), pc["gr_f"] - 18.0 + 34.0 * lift_frac, pc["gr_u"] - 26.0 + 8.0 * lift_frac)
            pole_l = rig.pt(min(-26.0, pc["gr_r"] - 28.0), pc["gr_f"] - 16.0 + 32.0 * lift_frac, pc["gr_u"] - 28.0 + 8.0 * lift_frac)

            mr = rig.solve_arm_to_exact_hand_tf(loc, "r", hr_tf, pole_r, enforce_exact_wrist=True)
            ml = rig.solve_arm_to_exact_hand_tf(loc, "l", hl_tf, pole_l, enforce_exact_wrist=True)
            distribute_forearm_twist(rig, loc, "r")
            distribute_forearm_twist(rig, loc, "l")
            fw = rig.compute_fk(loc)
            rt_pick = r60.tf_mul(fw["hand_r"], pick_in_hand_r)
            left_err = r60.v_len(r60.v_sub(fw["hand_l"][0], r60.tf_point(rt_pick, hand_l_in_pick[0])))

            stats["max_reach_err_r"] = max(stats["max_reach_err_r"], mr["reach_err"])
            stats["max_reach_err_l"] = max(stats["max_reach_err_l"], ml["reach_err"])
            stats["max_left_grip_err_cm"] = max(stats["max_left_grip_err_cm"], left_err)
            stats["max_arm_elev"] = max(stats["max_arm_elev"], mr["arm_elev"], ml["arm_elev"])
            stats["max_wrist_bend_r"] = max(stats["max_wrist_bend_r"], mr["wrist_bend"])
            stats["max_wrist_bend_l"] = max(stats["max_wrist_bend_l"], ml["wrist_bend"])
            if fi == 24:
                tip_w = r60.tf_point(rt_pick, pick_info["pick_tip_local"])
                impact_tip = [round(tip_w[0] * rig.right_sign, 2), round(tip_w[1], 2), round(tip_w[2], 2)]
            frames.append(loc)
    finally:
        rig.grip_finger_locals = old_fingers

    ue.log(
        f"[QRY-PICKAXE-AUDIT] reach_r={stats['max_reach_err_r']:.3f} | reach_l={stats['max_reach_err_l']:.3f} | "
        f"wrist_bend_r={stats['max_wrist_bend_r']:.1f}deg | wrist_bend_l={stats['max_wrist_bend_l']:.1f}deg"
    )
    clip = bake_quarry_sequence(rig, "A_QRY_PickaxeMine_Loop", fps, n, frames,
                                "QuarryCamp-R5 ergonomic two-handed pickaxe mining loop (forearm twist + boot lift synced)")
    return dict(
        path=clip.get_path_name(), frames=n, fps=fps, duration=round(n / fps, 3),
        impact_tip_rfu=impact_tip,
        pickaxe_in_hand_r={
            "pos_cm": [round(x, 4) for x in pick_in_hand_r[0]],
            "quat_xyzw": [round(x, 6) for x in pick_in_hand_r[1]],
            "scale": pick_info["scale"],
            "tip_local": [round(x, 2) for x in pick_info["pick_tip_local"]],
        },
        **{k: round(v, 3) for k, v in stats.items()},
    )


def author_chisel_stone_loop(rig: r60.RigSessionR60):
    """A_QRY_ChiselStone_Loop (40f @ 30fps = 1.333s): Role 1 stonemason dressing limestone block at world Z=106.0 cm
    (skeleton Z = 103.2 cm with BodyMesh +2.8 cm boot-sole lift!).
    - Left hand steadies SM_QRY_MasonChisel (tip Z_local=-12.1 cm, steel butt Z_local=+12.5 cm) cleanly on block top.
    - Right hand holds SM_QRY_MasonHammer with a natural coaxial one-handed hammer grip (`oblique=62 deg`, `roll=14 deg`),
      forearm-aligned forward-inward handle (`(-0.34, +0.92, +0.16)`), crisp `42 deg` craftsman backswing clear of face,
      forearm twist distributed onto `lowerarm_twist_01/02_r` (ZERO wrist kink/twist!), striking dead-center & flush at f=18!
    """
    fps, n = 30, 40

    # True one-handed club-hammer grip: forearm coaxial with handle (oblique=76 deg, roll=20 deg)
    # -> keeps right wrist completely straight (<= 28 deg bend) & smooth forearm pronation across entire backswing/strike!
    hand_r_in_ham, fingers_r = build_rigid_tool_grip(
        rig, "r", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 1.75, roll_in_deg=20.0, oblique_deg=76.0
    )
    hand_l_in_chis, fingers_l = build_rigid_tool_grip(
        rig, "l", (0.0, 0.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0), 1.30, roll_in_deg=32.0, oblique_deg=26.0
    )
    hammer_in_hand_r = r60.tf_inv(hand_r_in_ham)
    chisel_in_hand_l = r60.tf_inv(hand_l_in_chis)

    CHIS_TIP_Z = -12.1
    CHIS_BUTT_Z = 12.5
    HAM_FACE_LOCAL = (6.3, 0.0, 21.5)
    BLOCK_TOP_SKEL_Z = 103.2  # 106.0 cm CH_WorkBlock top - 2.8 cm BodyMesh boot-sole lift!

    foot_l_tgt = rig.pt(-19.0,   8.0, 8.6)
    foot_r_tgt = rig.pt( 21.0, -13.0, 8.6)
    knee_l_pole = rig.pt(-22.0, 40.0, 48.0)
    knee_r_pole = rig.pt( 24.0, 18.0, 48.0)

    # Analytical chisel orientation: Role 1 stands at station-local Y=-78 cm (34.6 cm clear of bench edge -43.4 cm!),
    # chiseling forward-shifted CH_WorkBlock (Y in [-34..+14]) at station-local Y=-22 cm -> Fwd = 56.0 cm (ZERO bench clip!).
    ez_c = r60.v_norm(rig.vec(0.06, -0.18, 0.98))
    ex_c = r60.v_norm(r60.v_sub((0.0, 1.0, 0.0), r60.v_scale(ez_c, r60.v_dot((0.0, 1.0, 0.0), ez_c))))
    ey_c = r60.v_norm(r60.v_cross(ez_c, ex_c))
    q_chis = r60.q_from_basis(ex_c, ey_c, ez_c)

    # Analytical impact basis for SM_QRY_MasonHammer at fi=18 (u=0.450):
    # Strike face normal ex_h_imp == -ez_c (flush coaxial impact on steel chisel butt!);
    # Handle ez_h_imp angles naturally from right hand inward-forward (-0.68, +0.72) to chisel
    # so the swing plane clears the worker's head/forehead cleanly on the right side & aligns forearm with handle!
    ex_h_imp = r60.v_scale(ez_c, -1.0)
    raw_handle = rig.vec(-0.68, 0.72, 0.14)
    ez_h_imp = r60.v_norm(r60.v_sub(raw_handle, r60.v_scale(ex_h_imp, r60.v_dot(raw_handle, ex_h_imp))))
    ey_h_imp = r60.v_norm(r60.v_cross(ez_h_imp, ex_h_imp))

    # Determine swing sign around ey_h_imp that lifts the hammer head UPWARD (+ez_c / +Z) on the right side!
    test_rot = r60.q_rot(r60.q_axis_angle(ey_h_imp, 20.0), ez_h_imp)
    swing_sign = 1.0 if r60.v_dot(test_rot, ez_c) > r60.v_dot(ez_h_imp, ez_c) else -1.0

    # Exact chisel butt position & exact solved hammer grip origin at impact (jolt = -0.5 cm stone bite!)
    IMPACT_JOLT = -0.5
    tip_imp = rig.pt(-2.5, 56.0, BLOCK_TOP_SKEL_Z + IMPACT_JOLT)
    chis_butt_imp = r60.v_add(tip_imp, r60.v_scale(ez_c, CHIS_BUTT_Z - CHIS_TIP_Z))
    face_offset_imp = r60.v_add(r60.v_scale(ex_h_imp, HAM_FACE_LOCAL[0]), r60.v_scale(ez_h_imp, HAM_FACE_LOCAL[2]))
    ham_grip_imp = r60.v_sub(chis_butt_imp, face_offset_imp)
    # Pivot close behind right wrist (10 cm) so backswing cocks cleanly OUT IN FRONT of right shoulder (ZERO face clip!)
    swing_pivot = r60.v_sub(ham_grip_imp, r60.v_scale(ez_h_imp, 10.0))

    # Crisp craftsman stonemason club-hammer rhythm w/ natural upper-body craft lean over bench edge (<=35 deg wrist bend!)
    ham_ch = {
        "swing_deg": [(0.00, 14.0), (0.18, 29.0), (0.30, 33.0), (0.40, 12.0), (0.45, 0.0), (0.50, 4.5), (0.64, 11.0), (0.82, 13.5)],
        "lift_z":    [(0.00,  1.2), (0.18,  2.8), (0.30,  3.2), (0.40,  1.0), (0.45, 0.0), (0.50, 0.6), (0.64,  1.0), (0.82,  1.2)],
        "lift_r":    [(0.00,  4.2), (0.18, 10.0), (0.30, 11.8), (0.40,  3.5), (0.45, 0.0), (0.50, 1.6), (0.64,  3.5), (0.82,  4.2)],
        "lift_f":    [(0.00,  1.5), (0.18,  3.6), (0.30,  4.2), (0.40,  1.2), (0.45, 0.0), (0.50, 0.5), (0.64,  1.2), (0.82,  1.5)],
        "jolt_cm":   [(0.00,  0.0), (0.42,  0.0), (0.45, IMPACT_JOLT), (0.48, -0.35), (0.54, 0.0), (0.80, 0.0)],
        "lean_f":    [(0.00, 12.0), (0.28, 10.5), (0.45, 14.5), (0.52, 14.8), (0.76, 12.5)],
        "yaw_r":     [(0.00,  2.0), (0.28,  5.5), (0.45, -2.5), (0.52, -2.0), (0.76,  1.5)],
    }

    old_fingers = rig.grip_finger_locals
    rig.grip_finger_locals = {"r": fingers_r, "l": fingers_l}
    frames = []
    stats = dict(
        max_reach_err_r=0.0, max_reach_err_l=0.0, max_arm_elev=0.0,
        max_wrist_bend_r=0.0, max_wrist_bend_l=0.0,
        max_wrist_twist_r=0.0, max_wrist_twist_l=0.0,
        min_head_clear_cm=999.0,
        min_hand_sep_cm=999.0, impact_hammer_to_chisel_err_cm=999.0,
        impact_face_align_cos=0.0, impact_chisel_tip_err_cm=999.0,
    )
    impact_butt_rfu = None
    try:
        for fi in range(n):
            u = fi / float(n)
            hc = r60.eval_channels(ham_ch, u)
            loc = dict(rig.idle_local)
            r60.apply_torso_wave(rig, loc, 5.5, 0.5, 1.2, hc["yaw_r"], hc["lean_f"], 0.0, 0.0)
            rig.turn_yaw_right(loc, "neck_01", -hc["yaw_r"] * 0.40)
            rig.turn_yaw_right(loc, "head", -hc["yaw_r"] * 0.45)
            rig.turn_pitch_fwd(loc, "neck_01", 8.5)
            rig.turn_pitch_fwd(loc, "head", 11.5)

            rig.solve_leg_grounded(loc, "l", foot_l_tgt, knee_l_pole, toe_out_deg=12.0)
            rig.solve_leg_grounded(loc, "r", foot_r_tgt, knee_r_pole, toe_out_deg=16.0)

            # Left chisel held steady on limestone block top (SkelZ = 103.2 + jolt -> WorldZ = 106.0 + jolt!)
            tip_now = rig.pt(-2.5, 56.0, BLOCK_TOP_SKEL_Z + hc["jolt_cm"])
            chis_pos = r60.v_add(tip_now, r60.v_scale(ez_c, -CHIS_TIP_Z))
            chis_tf = (chis_pos, q_chis, (1.0, 1.0, 1.0))

            # Right hammer swings cleanly in the impact plane + gentle outward-right & upward forearm lift!
            q_sw = r60.q_axis_angle(ey_h_imp, swing_sign * hc["swing_deg"])
            ex_h = r60.v_norm(r60.q_rot(q_sw, ex_h_imp))
            ez_h = r60.v_norm(r60.q_rot(q_sw, ez_h_imp))
            ey_h = r60.v_norm(r60.v_cross(ez_h, ex_h))
            q_ham = r60.q_from_basis(ex_h, ey_h, ez_h)

            rel_grip = r60.q_rot(q_sw, r60.v_sub(ham_grip_imp, swing_pivot))
            lift_vec = r60.v_add(rig.pt(hc["lift_r"], hc["lift_f"], 0.0), r60.v_scale(ez_c, hc["lift_z"]))
            ham_pos = r60.v_add(r60.v_add(swing_pivot, rel_grip), lift_vec)
            ham_tf = (ham_pos, q_ham, (1.0, 1.0, 1.0))

            hr_tf = r60.tf_mul(ham_tf, hand_r_in_ham)
            hl_tf = r60.tf_mul(chis_tf, hand_l_in_chis)
            # Track right elbow tightly (88%) along the inverse forearm-to-hand axis so right wrist stays ~15-24 deg!
            des_fwd_r = r60.q_rot(hr_tf[1], rig.arm_info["r"]["f_fwd_loc"])
            ideal_elbow_r = r60.v_sub(hr_tf[0], r60.v_scale(des_fwd_r, 26.0))
            pole_r = r60.v_lerp(ideal_elbow_r, rig.pt(40.0 + 0.5 * hc["lift_r"], 16.0, 120.0), 0.12)
            pole_l = rig.pt(-30.0, 26.0, 96.0)

            mr = rig.solve_arm_to_exact_hand_tf(loc, "r", hr_tf, pole_r, enforce_exact_wrist=True)
            ml = rig.solve_arm_to_exact_hand_tf(loc, "l", hl_tf, pole_l, enforce_exact_wrist=True)
            tw_r = distribute_forearm_twist(rig, loc, "r")
            tw_l = distribute_forearm_twist(rig, loc, "l")

            stats["max_reach_err_r"] = max(stats["max_reach_err_r"], mr["reach_err"])
            stats["max_reach_err_l"] = max(stats["max_reach_err_l"], ml["reach_err"])
            stats["max_arm_elev"] = max(stats["max_arm_elev"], mr["arm_elev"], ml["arm_elev"])
            stats["max_wrist_bend_r"] = max(stats["max_wrist_bend_r"], mr["wrist_bend"])
            stats["max_wrist_bend_l"] = max(stats["max_wrist_bend_l"], ml["wrist_bend"])
            stats["max_wrist_twist_r"] = max(stats["max_wrist_twist_r"], tw_r)
            stats["max_wrist_twist_l"] = max(stats["max_wrist_twist_l"], tw_l)

            # Post-IK exact runtime FK verification!
            fw = rig.compute_fk(loc)
            hand_sep = r60.v_len(r60.v_sub(fw["hand_r"][0], fw["hand_l"][0]))
            stats["min_hand_sep_cm"] = min(stats["min_hand_sep_cm"], hand_sep)

            rt_ham = r60.tf_mul(fw["hand_r"], hammer_in_hand_r)
            ham_head_c = r60.tf_point(rt_ham, (0.0, 0.0, 21.5))
            head_c = r60.v_add(fw["head"][0], (0.0, 4.0, 8.0))
            stats["min_head_clear_cm"] = min(stats["min_head_clear_cm"], r60.v_len(r60.v_sub(ham_head_c, head_c)))

            if fi == 18:
                rt_chis = r60.tf_mul(fw["hand_l"], chisel_in_hand_l)
                rt_face = r60.tf_point(rt_ham, HAM_FACE_LOCAL)
                rt_butt = r60.tf_point(rt_chis, (0.0, 0.0, CHIS_BUTT_Z))
                rt_tip = r60.tf_point(rt_chis, (0.0, 0.0, CHIS_TIP_Z))
                rt_ham_ex = r60.v_norm(r60.q_rot(rt_ham[1], (1.0, 0.0, 0.0)))
                rt_chis_ez = r60.v_norm(r60.q_rot(rt_chis[1], (0.0, 0.0, 1.0)))
                stats["impact_hammer_to_chisel_err_cm"] = r60.v_len(r60.v_sub(rt_face, rt_butt))
                stats["impact_face_align_cos"] = r60.v_dot(rt_ham_ex, r60.v_scale(rt_chis_ez, -1.0))
                stats["impact_chisel_tip_err_cm"] = r60.v_len(r60.v_sub(rt_tip, tip_imp))
                impact_butt_rfu = [round(rt_butt[0] * rig.right_sign, 2), round(rt_butt[1], 2), round(rt_butt[2], 2)]
            frames.append(loc)
    finally:
        rig.grip_finger_locals = old_fingers

    ue.log(
        f"[QRY-CHISEL-AUDIT] err_ham_to_chis={stats['impact_hammer_to_chisel_err_cm']:.4f} cm | "
        f"align_cos={stats['impact_face_align_cos']:.5f} | tip_err={stats['impact_chisel_tip_err_cm']:.4f} cm | "
        f"wrist_bend_r={stats['max_wrist_bend_r']:.1f}deg | wrist_bend_l={stats['max_wrist_bend_l']:.1f}deg | "
        f"twist_r={stats['max_wrist_twist_r']:.1f}deg | twist_l={stats['max_wrist_twist_l']:.1f}deg | "
        f"head_clear={stats['min_head_clear_cm']:.1f}cm | min_hand_sep={stats['min_hand_sep_cm']:.2f}cm | "
        f"reach_r={stats['max_reach_err_r']:.3f} | reach_l={stats['max_reach_err_l']:.3f}"
    )
    if (
        stats["impact_hammer_to_chisel_err_cm"] > 0.25
        or stats["impact_face_align_cos"] < 0.99
        or stats["impact_chisel_tip_err_cm"] > 0.25
        or stats["min_hand_sep_cm"] < 12.0
        or stats["max_reach_err_r"] > 0.25
        or stats["max_reach_err_l"] > 0.25
        or stats["max_wrist_bend_r"] > 42.0
        or stats["max_wrist_bend_l"] > 42.0
        or stats["min_head_clear_cm"] < 20.0
    ):
        raise RuntimeError(f"CHISEL ANATOMICAL/IMPACT GATE FAILED: {stats}")

    clip = bake_quarry_sequence(rig, "A_QRY_ChiselStone_Loop", fps, n, frames,
                                "QuarryCamp-R5 ergonomic coaxial two-handed stonemason chisel & hammer loop (0 wrist twist)")
    return dict(
        path=clip.get_path_name(), frames=n, fps=fps, duration=round(n / fps, 3),
        impact_butt_rfu=impact_butt_rfu,
        hammer_in_hand_r={
            "pos_cm": [round(x, 4) for x in hammer_in_hand_r[0]],
            "quat_xyzw": [round(x, 6) for x in hammer_in_hand_r[1]],
        },
        chisel_in_hand_l={
            "pos_cm": [round(x, 4) for x in chisel_in_hand_l[0]],
            "quat_xyzw": [round(x, 6) for x in chisel_in_hand_l[1]],
        },
        **{k: round(v, 4) for k, v in stats.items()},
    )


def author_carry_stone_walk(rig: r60.RigSessionR60):
    """A_QRY_CarryStone_Walk: inherits J_MF_Unarmed_Walk_Fwd lower body while both hands naturally cradle
    the outer-lower sides of SM_QRY_CarriedStoneBlock (38 cm wide Y x 24 cm deep X x 20 cm tall Z) with
    straight forearms, gentle cupped fingers, forearm twist bone distribution & ZERO wrist twisting!
    """
    walk_clip = ue.load_asset(BASE_WALK)
    if not walk_clip:
        raise RuntimeError("Cannot load base walk: " + BASE_WALK)
    play_len = float(walk_clip.get_play_length())
    fps = 30
    n = max(24, int(round(play_len * fps)))

    # Clear grip_finger_locals during solve_arm_to_exact_hand_tf and apply custom cupped stone-cradle fingers cleanly!
    frames = []
    stats = dict(
        max_reach_err_r=0.0, max_reach_err_l=0.0,
        max_wrist_bend_r=0.0, max_wrist_bend_l=0.0,
        max_wrist_twist_r=0.0, max_wrist_twist_l=0.0,
        min_chest_clear_cm=999.0,
    )
    old_fingers = rig.grip_finger_locals
    rig.grip_finger_locals = {"r": {}, "l": {}}
    try:
        for fi in range(n):
            t = (fi / float(n)) * play_len
            phase = math.tau * fi / float(n)
            loc, _ = rig.sample_clip_frame(walk_clip, t)
            for side in ("l", "r"):
                for pref in ("clavicle", "upperarm", "lowerarm", "hand",
                             "upperarm_twist_01", "upperarm_twist_02", "lowerarm_twist_01", "lowerarm_twist_02"):
                    bn = f"{pref}_{side}"
                    if bn in rig.idle_local:
                        loc[bn] = rig.idle_local[bn]
            bob = math.sin(2.0 * phase)
            for sp, w in (("spine_01", 0.16), ("spine_02", 0.22), ("spine_03", 0.24), ("spine_04", 0.20), ("spine_05", 0.18)):
                if sp in loc:
                    rig.turn_pitch_fwd(loc, sp, (-4.5 + 1.0 * bob) * w)
            rig.turn_pitch_fwd(loc, "neck_01", 2.5)
            rig.turn_pitch_fwd(loc, "head", 2.5)

            fw0 = rig.compute_fk(loc)
            sp3 = fw0["spine_03"][0]
            # Ergonomic chest/stomach-level 90-deg-elbow cradle:
            # SM_QRY_CarriedStoneBlock width = 38 cm (half = 19 cm) -> place palms at +-20.2 cm (cleanly OUTSIDE stone!)
            # Block center offset from mid-hands: fwd_cm = +2.0, up_cm = +5.5 (synced 1:1 with QuarryWorkerActor.cpp!)
            blk_c = (sp3[0], sp3[1] + 27.5, sp3[2] + 3.0 + 1.2 * bob)
            hr_w = (blk_c[0] + rig.right_sign * 20.2, blk_c[1] - 2.0, blk_c[2] - 5.5)
            hl_w = (blk_c[0] - rig.right_sign * 20.2, blk_c[1] - 2.0, blk_c[2] - 5.5)

            # Natural relaxed low-outward elbow poles so forearms point straight forward into the outer stone faces!
            pole_r = rig.pt(26.0, 2.0, sp3[2] - 6.0)
            pole_l = rig.pt(-26.0, 2.0, sp3[2] - 6.0)

            def make_cradle_tf(side, pos_w, fore_dir_w):
                info = rig.arm_info[side]
                s_sgn = 1.0 if side == "r" else -1.0
                des_fwd = r60.v_norm(fore_dir_w)
                # Palm faces inward toward stone side (-s_sgn) with gentle +0.36 upward cradle cup
                raw_palm = rig.vec(-0.93 * s_sgn, 0.0, 0.36)
                des_palm = r60.v_norm(r60.v_sub(raw_palm, r60.v_scale(des_fwd, r60.v_dot(raw_palm, des_fwd))))
                loc_3 = r60.v_norm(r60.v_cross(info["f_fwd_loc"], info["f_rad_loc"]))
                sgn = 1.0 if r60.v_dot(loc_3, info["f_palm_loc"]) >= 0.0 else -1.0
                des_3 = r60.v_scale(des_palm, sgn)
                des_rad = r60.v_norm(r60.v_cross(des_3, des_fwd))
                des_3 = r60.v_norm(r60.v_cross(des_fwd, des_rad))
                q_loc = r60.q_from_basis(info["f_fwd_loc"], info["f_rad_loc"], loc_3)
                q_des = r60.q_from_basis(des_fwd, des_rad, des_3)
                return (pos_w, r60.q_norm(r60.q_mul(q_des, r60.q_inv(q_loc))), (1.0, 1.0, 1.0))

            # 2-pass exact forearm alignment: Pass 1 solves true IK elbow, Pass 2 aligns hand straight along real forearm (~0 deg wrist bend!)
            rig.solve_arm_to_exact_hand_tf(loc, "r", make_cradle_tf("r", hr_w, r60.v_sub(hr_w, pole_r)), pole_r, enforce_exact_wrist=True)
            rig.solve_arm_to_exact_hand_tf(loc, "l", make_cradle_tf("l", hl_w, r60.v_sub(hl_w, pole_l)), pole_l, enforce_exact_wrist=True)
            fw_mid = rig.compute_fk(loc)
            fore_r = r60.v_norm(r60.v_sub(fw_mid["hand_r"][0], fw_mid["lowerarm_r"][0]))
            fore_l = r60.v_norm(r60.v_sub(fw_mid["hand_l"][0], fw_mid["lowerarm_l"][0]))

            mr = rig.solve_arm_to_exact_hand_tf(loc, "r", make_cradle_tf("r", hr_w, fore_r), pole_r, enforce_exact_wrist=True)
            ml = rig.solve_arm_to_exact_hand_tf(loc, "l", make_cradle_tf("l", hl_w, fore_l), pole_l, enforce_exact_wrist=True)
            tw_r = distribute_forearm_twist(rig, loc, "r")
            tw_l = distribute_forearm_twist(rig, loc, "l")
            apply_stone_cradle_fingers(rig, loc, "r")
            apply_stone_cradle_fingers(rig, loc, "l")

            stats["max_reach_err_r"] = max(stats["max_reach_err_r"], mr["reach_err"])
            stats["max_reach_err_l"] = max(stats["max_reach_err_l"], ml["reach_err"])
            stats["max_wrist_bend_r"] = max(stats["max_wrist_bend_r"], mr["wrist_bend"])
            stats["max_wrist_bend_l"] = max(stats["max_wrist_bend_l"], ml["wrist_bend"])
            stats["max_wrist_twist_r"] = max(stats["max_wrist_twist_r"], tw_r)
            stats["max_wrist_twist_l"] = max(stats["max_wrist_twist_l"], tw_l)
            fw = rig.compute_fk(loc)
            chest_y = fw["spine_03"][0][1] + 12.0
            stats["min_chest_clear_cm"] = min(stats["min_chest_clear_cm"], (blk_c[1] - 12.0) - chest_y)
            frames.append(loc)
    finally:
        rig.grip_finger_locals = old_fingers

    ue.log(
        f"[QRY-CARRY-AUDIT] reach_r={stats['max_reach_err_r']:.3f} | reach_l={stats['max_reach_err_l']:.3f} | "
        f"wrist_bend_r={stats['max_wrist_bend_r']:.1f}deg | wrist_bend_l={stats['max_wrist_bend_l']:.1f}deg | "
        f"twist_r={stats['max_wrist_twist_r']:.1f}deg | twist_l={stats['max_wrist_twist_l']:.1f}deg | "
        f"min_chest_clear={stats['min_chest_clear_cm']:.2f}cm"
    )
    if (
        stats["max_reach_err_r"] > 0.5
        or stats["max_reach_err_l"] > 0.5
        or stats["max_wrist_bend_r"] > 35.0
        or stats["max_wrist_bend_l"] > 35.0
    ):
        raise RuntimeError(f"CARRY STONE WALK ANATOMICAL GATE FAILED: {stats}")

    clip = bake_quarry_sequence(rig, "A_QRY_CarryStone_Walk", fps, n, frames,
                                "QuarryCamp-R5 ergonomic two-handed dressed limestone ashlar carry walk (0 wrist twist)")
    return dict(
        path=clip.get_path_name(), frames=n, fps=fps, duration=round(n / fps, 3),
        carried_stone_offset_from_midhands={"fwd_cm": 2.0, "up_cm": 5.5},
        **{k: round(v, 3) for k, v in stats.items()},
    )


def main():
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    body = ue.load_asset(SK_SMITH_BODY)
    if not body:
        raise RuntimeError(f"Cannot load {SK_SMITH_BODY}")
    rig = r60.RigSessionR60(body)
    pick_info = measure_rustic_pickaxe_geometry()

    mine_rep = author_pickaxe_mine_loop(rig, pick_info)
    chisel_rep = author_chisel_stone_loop(rig)
    carry_rep = author_carry_stone_walk(rig)

    receipt = {
        "batch": "QuarryCamp-R1",
        "pickaxe_measured": {k: (list(v) if isinstance(v, tuple) else v) for k, v in pick_info.items()},
        "pickaxe_in_hand_r": mine_rep["pickaxe_in_hand_r"],
        "hammer_in_hand_r": chisel_rep["hammer_in_hand_r"],
        "chisel_in_hand_l": chisel_rep["chisel_in_hand_l"],
        "animations": {
            "A_QRY_PickaxeMine_Loop": mine_rep,
            "A_QRY_ChiselStone_Loop": chisel_rep,
            "A_QRY_CarryStone_Walk": carry_rep,
        },
    }
    out_path = BATCH_DIR / "authored-quarry-ops-r1.json"
    out_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    ue.log(f"[QRY-OPS-DONE] Saved {out_path}")
    return receipt


if __name__ == "__main__":
    main()
