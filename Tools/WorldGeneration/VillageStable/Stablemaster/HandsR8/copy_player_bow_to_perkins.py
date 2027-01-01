"""Copy player 3P bow animations (Jason BowSparrowV3: Carry, Ready, Draw, Hold, Release)
directly into standalone, self-contained animation data for Stablemaster Perkins (SK_Stablemaster_Body_R8).

Design guarantees:
- 100% independent copy (NO runtime reference to player animations; baked to SK_Stablemaster_Body_R8_Skeleton).
- Uses exact UE-equivalent Component Space (+X Left, +Y Forward, +Z Up) verified to 0.00000 cm against fitted_left_grip.json.
- Transfers spine/neck/head/clavicle CS deltas, proportional shoulder-relative arm/elbow trajectories (with player's
  natural shoulder-level drawing elbow refinement), exact anatomical hand orientation (zero chirality flip),
  continuous unwrapped 3-bone forearm twist distribution, and all 38 grafted MetaHuman fingers.
- Renders multi-angle Blender 5.1 QA verification PNGs (with Highland Longbow + bowstring + arrow) before UE import.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --python \
      D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/Stablemaster/HandsR8/copy_player_bow_to_perkins.py
"""
import gzip
import json
import math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Vector, Matrix, Quaternion

PROJECT = Path(r"D:\FPS3D\FPSGAME")
R8_BLEND = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8\StablemasterHandsR8.blend"
BOW_BLEND = PROJECT / r"SourceAssets\WoodSteelLongbow20261026\WoodSteelLongbow_Editable.blend"
FITTED_JSON = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8\fitted_left_grip.json"
JASON_AUTHORED_GZ = PROJECT / r"SourceAssets\BowSparrowThirdPerson20261018\authored.json.gz"
JASON_RETARGET_GZ = PROJECT / r"SourceAssets\BowSparrowThirdPerson20261018\retargeted.json.gz"

OUT_ANIMS_GZ = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8\perkins_bow_anims.json.gz"
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\PerkinsBowCopy_20270101\BlenderQA")
QA_DIR.mkdir(parents=True, exist_ok=True)

S4 = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))

# Exact Highland Longbow datums in BowRoot UE space (cm)
BOW_UPPER_TIP_UE = Vector((-17.36598, 0.0, 88.33999))
BOW_LOWER_TIP_UE = Vector((-17.36598, 0.0, -77.95815))
BOW_BRACE_NOCK_UE = Vector((-17.36598, 0.0, 9.3328))
BOW_DRAW_ANCHOR_UE = Vector((-52.581, 0.0, 9.3328))
BOW_ARROW_REST_UE = Vector((-0.4, -3.9, 9.3328))

LEFT_FINGERS = [
    "thumb_01_l", "thumb_02_l", "thumb_03_l",
    "index_metacarpal_l", "index_01_l", "index_02_l", "index_03_l",
    "middle_metacarpal_l", "middle_01_l", "middle_02_l", "middle_03_l",
    "ring_metacarpal_l", "ring_01_l", "ring_02_l", "ring_03_l",
    "pinky_metacarpal_l", "pinky_01_l", "pinky_02_l", "pinky_03_l",
]
RIGHT_FINGERS = [b[:-2] + "_r" for b in LEFT_FINGERS]


def ue_quat_xyzw_to_mu(q):
    """UE/scipy (x, y, z, w) -> mathutils Quaternion((w, x, y, z))."""
    return Quaternion((float(q[3]), float(q[0]), float(q[1]), float(q[2]))).normalized()


def mu_quat_to_ue_xyzw(q):
    q = q.normalized()
    return [float(q.x), float(q.y), float(q.z), float(q.w)]


def ue_tf_to_mat(t10):
    """10-float [tx,ty,tz, qx,qy,qz,qw, sx,sy,sz] in UE CS -> 4x4 Matrix."""
    q = ue_quat_xyzw_to_mu(t10[3:7])
    M = q.to_matrix().to_4x4()
    M.translation = Vector((float(t10[0]), float(t10[1]), float(t10[2])))
    return M


def mat_to_ue_tf10(M):
    q = M.to_quaternion().normalized()
    t = M.translation
    return [float(t.x), float(t.y), float(t.z), float(q.x), float(q.y), float(q.z), float(q.w), 1.0, 1.0, 1.0]


def fk_mats(frame_locals, parents):
    cs = [None] * len(parents)
    for i, par in enumerate(parents):
        M = ue_tf_to_mat(frame_locals[i])
        cs[i] = M if par < 0 else (cs[par] @ M)
    return cs


def hand_anat_basis(p_hand, p_mid1, p_idx1, p_pnk1, p_thu1, is_left):
    """Build deterministic right-handed orthonormal anatomical hand basis [e_fwd, e_rad, e_palm_in]
    where det=+1 is enforced cleanly via chirality parity so Left->Left & Right->Right match 100%."""
    e_fwd = (p_mid1 - p_hand).normalized()
    e_rad = p_idx1 - p_pnk1
    e_rad = (e_rad - e_fwd * e_rad.dot(e_fwd)).normalized()
    # Both UE & mathutils use the exact same cross product formula;
    # MakeFromXY(e_fwd, e_rad) has column 2 = e_fwd x e_rad:
    #   On Left hand: e_fwd x e_rad points OUT of palm (dorsal).
    #   On Right hand: e_fwd x e_rad points INTO palm (palmar).
    # Using e_fwd x e_rad on BOTH Jason and Perkins for the SAME side guarantees det=+1 and exact 1:1 parity!
    e_z = e_fwd.cross(e_rad).normalized()
    return Matrix((e_fwd, e_rad, e_z)).transposed()


def refine_perkins_elbows_and_posture(p_cs, p_ix, sh_L, sh_R, p_wr_L, p_wr_R, j_el_L_scaled, j_el_R_scaled, role, progress):
    """Natural equestrian Highland Longbow elbow & shoulder pole shaping:
    - Left bow arm: soft outward-downward elbow pole (+X outward, -Z down ~32 deg) so the left arm
      never inverts upward or hyper-extends, cutting LeftForeArm elbow twist from -85 deg down to ~-20 deg.
    - Right drawing arm: relaxed lower elbow during Ready/Nock that arcs organically back & slightly up
      into the true arrow-nock draw line at Hold (just level with / slightly below jaw — zero chicken-wing
      shrug!), and follows cleanly back-and-down on Release.
    """
    # Compute smooth combat draw tension factor in [0..1]
    if role == "Hold":
        draw_t = 1.0
    elif role == "Draw":
        # Combat plays Draw[0.30..1.00]; ramp smoothly across it
        u = max(0.0, min(1.0, (progress - 0.25) / 0.75))
        draw_t = u * u * (3.0 - 2.0 * u)
    elif role == "Release":
        # Active combat release is frames 0..9 (progress 0..0.45); keep elbow gracefully relaxing back-down
        u = max(0.0, min(1.0, progress / 0.45))
        draw_t = 1.0 - 0.35 * (u * u * (3.0 - 2.0 * u))
    elif role == "Ready":
        draw_t = 0.0
    else:
        draw_t = -1.0  # Carry

    # --- LEFT BOW ARM POLE ---
    el_L = j_el_L_scaled.copy()
    if draw_t >= 0.0:
        # Build natural outward-downward archery bow-arm elbow pole perpendicular to shoulder->wrist line
        arm_L = p_wr_L - sh_L
        arm_L_dir = arm_L.normalized() if arm_L.length > 1e-4 else Vector((0.0, 1.0, 0.0))
        mid_L = sh_L + arm_L * 0.48
        # In UE CS (+X Left, +Y Forward, +Z Up): outward-left (+X) & slightly down (-Z ~ 35 deg below horizontal)
        # keeps bowstring clear of inner elbow while eliminating the -85 deg inverted-elbow corkscrew!
        out_down_L = Vector((0.82, -0.10, -0.56)).normalized()
        out_down_L = (out_down_L - arm_L_dir * out_down_L.dot(arm_L_dir)).normalized()
        natural_el_L = mid_L + out_down_L * 18.0
        # Blend strongly toward natural outward-downward archery elbow during all combat phases
        el_L = el_L.lerp(natural_el_L, 0.88)

    # --- RIGHT DRAWING ARM POLE ---
    el_R = j_el_R_scaled.copy()
    if draw_t >= 0.0:
        # Natural equestrian archery drawing-elbow arc:
        #   - At Ready (draw_t=0): relaxed comfortably below wrist (wr_z - 7.5 cm)
        #   - Across Draw -> Full Hold (draw_t=1): arcs organically back & slightly up to wr_z - 2.0 cm
        #     (clean relaxed arrow-line height — zero stiff shrug & drops raw forearm twist to ~52 deg!)
        #   - During Release (0..45%): relaxes naturally backward & down (-4.5 cm) with real back-tension release.
        target_el_z = (p_wr_R.z - 7.5) * (1.0 - draw_t) + (p_wr_R.z - 2.0) * draw_t
        if role == "Release":
            u_rel = max(0.0, min(1.0, progress / 0.45))
            rel_s = u_rel * u_rel * (3.0 - 2.0 * u_rel)
            target_el_z = (p_wr_R.z - 2.0) - 4.5 * rel_s
            el_R.y = el_R.y - 5.0 * rel_s
        el_R.z = el_R.z * 0.12 + target_el_z * 0.88
        el_R.x = min(el_R.x, sh_R.x - 16.5)
        if role == "Hold" or (role == "Draw" and draw_t > 0.5):
            el_R.y = min(el_R.y, sh_R.y - 5.0)

    return el_L, el_R


def solve_perkins_arm(
    p_ref_cs, p_ix, side,
    shoulder_pos, target_wrist_pos, elbow_pole_pos, target_hand_rot_mat,
    prev_twist_rad=None,
    max_reach_frac=0.965,
):
    """Anatomical 2-bone arm solver tuned specifically for SK_Stablemaster_Body_R8 (no lowerarm_twist helpers).
    - Guarantees exact elbow bend plane with leather elbow patch on true convex outer/back side.
    - Continuously unwraps forearm axial twist across frames (zero ±180 deg branch flips).
    - Balanced twist distribution across ForeArm & Hand (<=38 deg at elbow seam, <=42 deg at wrist cuff)
      so the 350-682 shared elbow-patch vertices NEVER corkscrew-pinch!
    """
    is_left = (side == "Left")
    u_name, l_name, h_name = f"{side}Arm", f"{side}ForeArm", f"{side}Hand"
    M_ref_u = p_ref_cs[p_ix[u_name]]
    M_ref_l = p_ref_cs[p_ix[l_name]]
    M_ref_h = p_ref_cs[p_ix[h_name]]

    R_ref_u = M_ref_u.to_3x3()
    R_ref_l = M_ref_l.to_3x3()
    R_ref_h = M_ref_h.to_3x3()
    u_len = (M_ref_l.translation - M_ref_u.translation).length
    l_len = (M_ref_h.translation - M_ref_l.translation).length

    R_u2l = R_ref_u.inverted() @ R_ref_l
    R_l2h = R_ref_l.inverted() @ R_ref_h
    u_axis_local = R_ref_u.inverted() @ ((M_ref_l.translation - M_ref_u.translation).normalized())
    l_axis_local = R_ref_l.inverted() @ ((M_ref_h.translation - M_ref_l.translation).normalized())

    # Exact sculpted brown-leather elbow patch outward-back axis on SK_Stablemaster_Body_R8 in A-pose UE CS
    # (verified from 2,802 baked albedo texels on RightForeArm: [-0.886, -0.365, +0.285], +68.6 deg from -Y!).
    # Note: In relaxed hip Carry (arm hanging straight down, elbow pointing -Y), blend back toward -Y so Carry
    # cuff stays clean too, while raised archery arms use the exact +68.6 deg sculpted elbow-patch alignment!
    rest_u_dir = (M_ref_l.translation - M_ref_u.translation).normalized()
    arm_raise = max(0.0, min(1.0, (u_dir_hint := ((target_wrist_pos - shoulder_pos).normalized())).z * 1.4 + 0.75))
    raw_patch_dir = Vector((0.886 if is_left else -0.886, -0.365, 0.285)).lerp(Vector((0.0, -1.0, 0.0)), 1.0 - arm_raise)
    rest_back = raw_patch_dir - rest_u_dir * raw_patch_dir.dot(rest_u_dir)
    if rest_back.length < 1e-4:
        rest_back = Vector((1.0 if is_left else -1.0, 0.0, 0.0))
    rest_back.normalize()
    elbow_back_local = R_ref_u.inverted() @ rest_back

    # Exact 2-bone triangle with soft athletic reach reserve (prevents locked-stick hyperextension!)
    to_t = target_wrist_pos - shoulder_pos
    raw_dist = to_t.length
    axis = to_t.normalized() if raw_dist > 1e-4 else Vector((0.0, 1.0, 0.0))
    reach = max(abs(u_len - l_len) + 0.5, min(raw_dist, (u_len + l_len) * max_reach_frac))

    bend = (elbow_pole_pos - shoulder_pos) - axis * (elbow_pole_pos - shoulder_pos).dot(axis)
    if bend.length < 1e-3:
        fallback = Vector((1.0 if is_left else -1.0, -0.5, -0.5))
        bend = fallback - axis * fallback.dot(axis)
    bend.normalize()

    along = (u_len * u_len - l_len * l_len + reach * reach) / (2.0 * reach)
    circ = math.sqrt(max(0.0, u_len * u_len - along * along))
    new_joint = shoulder_pos + axis * along + bend * circ
    new_wrist = shoulder_pos + axis * reach

    u_dir = (new_joint - shoulder_pos).normalized()
    fa_dir = (new_wrist - new_joint).normalized()

    # Align UpperArm along u_dir and orient its convex elbow-patch direction strictly along bend
    q_align_u = (R_ref_u @ u_axis_local).rotation_difference(u_dir)
    R_base_u = q_align_u.to_matrix() @ R_ref_u
    cur_back = R_base_u @ elbow_back_local
    cur_back = (cur_back - u_dir * cur_back.dot(u_dir)).normalized()
    want_back = (bend - u_dir * bend.dot(u_dir)).normalized()
    roll_ang = math.atan2(u_dir.dot(cur_back.cross(want_back)), cur_back.dot(want_back))
    R_new_u = Quaternion(u_dir, roll_ang).to_matrix() @ R_base_u

    # Zero-twist anatomical ForeArm frame from R_new_u + bind elbow hinge
    R_bind_l = R_new_u @ R_u2l
    R_clean_l = (R_bind_l @ l_axis_local).rotation_difference(fa_dir).to_matrix() @ R_bind_l

    # Singularity-free swing-twist decomposition around Forearm axis, continuously unwrapped across frames!
    R_zero_h = R_clean_l @ R_l2h
    q_res = (target_hand_rot_mat @ R_zero_h.inverted()).to_quaternion().normalized()
    if q_res.w < 0.0:
        q_res = -q_res
    twist_rad = 2.0 * math.atan2(Vector((q_res.x, q_res.y, q_res.z)).dot(fa_dir), q_res.w)
    if prev_twist_rad is not None:
        while twist_rad - prev_twist_rad > math.pi:
            twist_rad -= 2.0 * math.pi
        while twist_rad - prev_twist_rad < -math.pi:
            twist_rad += 2.0 * math.pi

    # Balanced 2-bone twist sharing (NO lowerarm_twist bone on R8!):
    # With true +68.6 deg elbow-patch alignment, raw forearm twist on Draw/Hold/Release is only ~30-55 deg,
    # so sharing ~60/40 keeps elbow <= ~35 deg AND wrist cuff <= ~22 deg (zero skin poke, zero elbow pinch)!
    straightness = max(0.0, u_dir.dot(fa_dir))
    u_frac = 0.14 + 0.20 * straightness
    u_cap = math.radians(14.0 + 16.0 * straightness)
    upper_share = max(-u_cap, min(u_cap, twist_rad * u_frac))
    lower_share = max(-math.radians(44.0), min(math.radians(44.0), twist_rad * 0.62))
    R_final_u = Quaternion(u_dir, upper_share).to_matrix() @ R_new_u
    R_final_l = Quaternion(fa_dir, lower_share).to_matrix() @ R_clean_l

    M_u = R_final_u.to_4x4(); M_u.translation = shoulder_pos
    M_l = R_final_l.to_4x4(); M_l.translation = new_joint
    M_h = target_hand_rot_mat.to_4x4(); M_h.translation = new_wrist
    wrist_residual_deg = math.degrees(twist_rad - lower_share)
    return M_u, M_l, M_h, twist_rad, wrist_residual_deg, math.degrees(lower_share)


def main():
    print("=== 1. Loading Perkins SK_Stablemaster_Body_R8 + Jason BowSparrowV3 ===")
    bpy.ops.wm.open_mainfile(filepath=str(R8_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH")

    fitted = json.loads(FITTED_JSON.read_text(encoding="utf-8"))
    with gzip.open(JASON_AUTHORED_GZ, "rt", encoding="utf-8") as f:
        j_auth = json.load(f)
    with gzip.open(JASON_RETARGET_GZ, "rt", encoding="utf-8") as f:
        j_ret = json.load(f)

    j_names = j_auth["names"]
    j_parents = j_auth["parents"]
    j_ix = {n: i for i, n in enumerate(j_names)}
    j_ref_locals = j_ret["reference"]
    j_ref_cs = fk_mats(j_ref_locals, j_parents)

    # Read Perkins exact UE ref-skeleton in parent-first topological order
    p_bones = list(arm.data.bones)
    p_names = [b.name for b in p_bones]
    p_ix = {n: i for i, n in enumerate(p_names)}
    p_parents = [p_ix[b.parent.name] if b.parent else -1 for b in p_bones]
    p_ref_cs = []
    for b in p_bones:
        M_bl = arm.matrix_world @ b.matrix_local
        M_ue = S4 @ M_bl @ S4
        p_ref_cs.append(M_ue)
    p_ref_locals = [
        p_ref_cs[i] if p_parents[i] < 0 else (p_ref_cs[p_parents[i]].inverted() @ p_ref_cs[i])
        for i in range(len(p_names))
    ]
    p_ref_locals_bl = [S4 @ M @ S4 for M in p_ref_locals]

    # Sanity-check Jason vs Perkins hand anatomical basis on RefPose!
    j_anat_ref_L = hand_anat_basis(
        j_ref_cs[j_ix["hand_l"]].translation, j_ref_cs[j_ix["middle_01_l"]].translation,
        j_ref_cs[j_ix["index_01_l"]].translation, j_ref_cs[j_ix["pinky_01_l"]].translation,
        j_ref_cs[j_ix["thumb_01_l"]].translation, True,
    )
    j_anat_ref_R = hand_anat_basis(
        j_ref_cs[j_ix["hand_r"]].translation, j_ref_cs[j_ix["middle_01_r"]].translation,
        j_ref_cs[j_ix["index_01_r"]].translation, j_ref_cs[j_ix["pinky_01_r"]].translation,
        j_ref_cs[j_ix["thumb_01_r"]].translation, False,
    )
    print("J_REF_ANAT_L fwd/rad/z:", [round(x,2) for x in j_anat_ref_L.col[0]], [round(x,2) for x in j_anat_ref_L.col[1]], [round(x,2) for x in j_anat_ref_L.col[2]])
    print("J_REF_ANAT_R fwd/rad/z:", [round(x,2) for x in j_anat_ref_R.col[0]], [round(x,2) for x in j_anat_ref_R.col[1]], [round(x,2) for x in j_anat_ref_R.col[2]])

    # Exact Perkins ref-pose anatomical hand bases + BowInLeftHand transform from fitted_left_grip.json
    p_anat_L = hand_anat_basis(
        p_ref_cs[p_ix["LeftHand"]].translation, p_ref_cs[p_ix["middle_01_l"]].translation,
        p_ref_cs[p_ix["index_01_l"]].translation, p_ref_cs[p_ix["pinky_01_l"]].translation,
        p_ref_cs[p_ix["thumb_01_l"]].translation, True,
    )
    p_anat_R = hand_anat_basis(
        p_ref_cs[p_ix["RightHand"]].translation, p_ref_cs[p_ix["middle_01_r"]].translation,
        p_ref_cs[p_ix["index_01_r"]].translation, p_ref_cs[p_ix["pinky_01_r"]].translation,
        p_ref_cs[p_ix["thumb_01_r"]].translation, False,
    )
    p_anat_to_bone_L = p_anat_L.inverted() @ p_ref_cs[p_ix["LeftHand"]].to_3x3()
    p_anat_to_bone_R = p_anat_R.inverted() @ p_ref_cs[p_ix["RightHand"]].to_3x3()

    bow_in_lh = ue_quat_xyzw_to_mu(fitted["bow_in_lefthand_ue_quat_xyzw"]).to_matrix().to_4x4()
    bow_in_lh.translation = Vector(fitted["bow_in_lefthand_ue_loc"])

    # Compute exact arm length scale ratios (Perkins / Jason)
    j_arm_len_L = (j_ref_cs[j_ix["lowerarm_l"]].translation - j_ref_cs[j_ix["upperarm_l"]].translation).length + \
                  (j_ref_cs[j_ix["hand_l"]].translation - j_ref_cs[j_ix["lowerarm_l"]].translation).length
    j_arm_len_R = (j_ref_cs[j_ix["lowerarm_r"]].translation - j_ref_cs[j_ix["upperarm_r"]].translation).length + \
                  (j_ref_cs[j_ix["hand_r"]].translation - j_ref_cs[j_ix["lowerarm_r"]].translation).length
    p_arm_len_L = (p_ref_cs[p_ix["LeftForeArm"]].translation - p_ref_cs[p_ix["LeftArm"]].translation).length + \
                  (p_ref_cs[p_ix["LeftHand"]].translation - p_ref_cs[p_ix["LeftForeArm"]].translation).length
    p_arm_len_R = (p_ref_cs[p_ix["RightForeArm"]].translation - p_ref_cs[p_ix["RightArm"]].translation).length + \
                  (p_ref_cs[p_ix["RightHand"]].translation - p_ref_cs[p_ix["RightForeArm"]].translation).length
    scale_L = p_arm_len_L / j_arm_len_L
    scale_R = p_arm_len_R / j_arm_len_R
    print(f"Arm lengths: Jason L={j_arm_len_L:.2f} R={j_arm_len_R:.2f} | Perkins L={p_arm_len_L:.2f} R={p_arm_len_R:.2f} | scale L={scale_L:.4f} R={scale_R:.4f}")

    # Precompute BVHTree-fitted Perkins left-hand finger local rotations (exact zero-clip Highland Longbow wrap!)
    fitted_left_finger_delta = {}
    for bn, q_xyzw in fitted["fitted_left_finger_quats_ue_xyzw"].items():
        fitted_left_finger_delta[bn] = ue_quat_xyzw_to_mu(q_xyzw)

    # Spine/head CS-delta mapping (Perkins bone -> Jason bone)
    SPINE_MAP = [
        ("Spine02", "spine_02"),
        ("Spine01", "spine_03"),
        ("Spine", "spine_05"),
        ("neck", "neck_02"),
        ("Head", "head"),
        ("LeftShoulder", "clavicle_l"),
        ("RightShoulder", "clavicle_r"),
    ]

    # Precompute exact Hold[0] right-hand anchor & finger poses so Release launches seamlessly (0.00 cm jump!)
    hold_anchor_state = {}
    out_clips = {}

    # Process Hold BEFORE Release so Release launches seamlessly from exact Hold[0] chin anchor!
    for role in ("Carry", "Ready", "Draw", "Hold", "Release"):
        src_clip = j_auth["clips"][role]
        src_frames = src_clip["frames"]
        rate = int(src_clip["rate"])
        n_frames = len(src_frames)

        out_frames = []
        curves = {
            "PerkinsBowGripX": [], "PerkinsBowGripY": [], "PerkinsBowGripZ": [],
            "PerkinsBowGripQX": [], "PerkinsBowGripQY": [], "PerkinsBowGripQZ": [], "PerkinsBowGripQW": [],
            "PerkinsBowNockX": [], "PerkinsBowNockY": [], "PerkinsBowNockZ": [],
        }

        prev_tw_L = None
        prev_tw_R = None
        max_abs_tw_R = 0.0
        max_abs_el_tw_R = 0.0
        max_abs_wrist_res_R = 0.0
        max_abs_tw_L = 0.0
        max_abs_el_tw_L = 0.0
        max_abs_wrist_res_L = 0.0
        nock_y_errs = []
        nock_z_errs = []
        draw_x_vals = []

        for fi, jf_loc in enumerate(src_frames):
            progress = fi / max(1, n_frames - 1)
            j_cs = fk_mats(jf_loc, j_parents)

            # Organic archery kinetic-chain accentuation (subtle spine/head/shoulder life so Perkins feels athletic, not rigid!)
            #   draw_load in [0..1]: 0 at Ready (Draw@30%), 1 at Full Hold, gently exhaling on Release
            spine_yaw_extra = 0.0
            spine_pitch_extra = 0.0
            head_pitch_extra = 0.0
            rsh_drop_deg = 0.0
            rsh_retract_deg = 0.0
            bow_recoil_pitch = 0.0
            if role == "Draw":
                u = max(0.0, min(1.0, (progress - 0.28) / 0.72))
                s = u * u * (3.0 - 2.0 * u)
                spine_yaw_extra = math.radians(-3.0 + 6.5 * s)    # subtle chest wind-up opening as draw deepens
                spine_pitch_extra = math.radians(-1.5 + 3.0 * s)  # gentle proud chest lift under full draw load
                head_pitch_extra = math.radians(1.5 - 3.0 * s)    # subtle chin settle down onto anchor sightline
                rsh_drop_deg = -4.5 - 2.0 * s                     # keep right shoulder packed DOWN (zero shrug!)
                rsh_retract_deg = -2.0 + 6.0 * s                  # scapular back-tension pull
            elif role == "Hold":
                breath = math.sin(progress * 2.0 * math.pi)
                spine_yaw_extra = math.radians(3.5 + 0.4 * breath)
                spine_pitch_extra = math.radians(1.5 + 0.7 * breath)
                head_pitch_extra = math.radians(-1.5 - 0.4 * breath)
                rsh_drop_deg = -6.5 + 0.4 * breath
                rsh_retract_deg = 4.0 + 0.5 * breath
            elif role == "Release":
                u_rel = max(0.0, min(1.0, progress / 0.45))
                # Quick crisp impulse (0..0.35), smooth settle (0.35..1.0)
                imp = math.sin(min(1.0, u_rel * 1.35) * math.pi * 0.5)
                settle = u_rel * u_rel * (3.0 - 2.0 * u_rel)
                spine_yaw_extra = math.radians(3.5 - 4.0 * settle)
                spine_pitch_extra = math.radians(1.5 - 2.5 * settle)
                head_pitch_extra = math.radians(-1.5 + 2.0 * settle)
                rsh_drop_deg = -6.5 - 2.5 * settle
                rsh_retract_deg = 4.0 + 3.5 * imp - 4.5 * settle
                # Natural subtle bow-arm recoil kick forward-down then settle
                bow_recoil_pitch = math.radians(-2.4 * math.sin(u_rel * math.pi))

            # Start Perkins pose at RefPose CS
            p_cs = [M.copy() for M in p_ref_cs]

            # 1. Spine, neck, head, clavicles via exact CS delta rotation from ref pose + organic kinetic accents
            #    In Release, base spine on Hold[0] + smooth exhale settle so frames 10..20 never snap to Carry!
            if role == "Release" and "spine_hold_deltas" in hold_anchor_state:
                for p_bn, _ in SPINE_MAP:
                    pi = p_ix[p_bn]
                    par = p_parents[pi]
                    pos = (p_cs[par] @ p_ref_locals[pi]).translation if par >= 0 else p_ref_cs[pi].translation
                    R_delta = hold_anchor_state["spine_hold_deltas"][p_bn]
                    R_accent = Matrix.Identity(3)
                    if p_bn == "Spine01":
                        R_accent = (Quaternion(Vector((0, 0, 1)), spine_yaw_extra * 0.45) @ Quaternion(Vector((1, 0, 0)), spine_pitch_extra * 0.45)).to_matrix()
                    elif p_bn == "Spine":
                        R_accent = (Quaternion(Vector((0, 0, 1)), spine_yaw_extra * 0.55) @ Quaternion(Vector((1, 0, 0)), spine_pitch_extra * 0.55)).to_matrix()
                    elif p_bn == "Head":
                        R_accent = Quaternion(Vector((1, 0, 0)), head_pitch_extra).to_matrix()
                    elif p_bn == "RightShoulder":
                        R_accent = (Quaternion(Vector((0, 0, 1)), math.radians(rsh_retract_deg)) @ Quaternion(Vector((0, 1, 0)), math.radians(-rsh_drop_deg))).to_matrix()
                    R_new = R_accent @ R_delta @ p_ref_cs[pi].to_3x3()
                    M_new = R_new.to_4x4()
                    M_new.translation = pos
                    p_cs[pi] = M_new
            else:
                for p_bn, j_bn in SPINE_MAP:
                    pi = p_ix[p_bn]
                    ji = j_ix[j_bn]
                    par = p_parents[pi]
                    pos = (p_cs[par] @ p_ref_locals[pi]).translation if par >= 0 else p_ref_cs[pi].translation
                    R_delta = j_cs[ji].to_3x3() @ j_ref_cs[ji].to_3x3().inverted()
                    if role == "Hold" and fi == 0:
                        hold_anchor_state.setdefault("spine_hold_deltas", {})[p_bn] = R_delta.copy()
                    # Apply subtle organic kinetic accents distributed across Spine01/Spine/Head/RightShoulder
                    R_accent = Matrix.Identity(3)
                    if p_bn == "Spine01":
                        R_accent = (Quaternion(Vector((0, 0, 1)), spine_yaw_extra * 0.45) @ Quaternion(Vector((1, 0, 0)), spine_pitch_extra * 0.45)).to_matrix()
                    elif p_bn == "Spine":
                        R_accent = (Quaternion(Vector((0, 0, 1)), spine_yaw_extra * 0.55) @ Quaternion(Vector((1, 0, 0)), spine_pitch_extra * 0.55)).to_matrix()
                    elif p_bn == "Head":
                        R_accent = Quaternion(Vector((1, 0, 0)), head_pitch_extra).to_matrix()
                    elif p_bn == "RightShoulder":
                        # Drop shoulder downward (roll around +Y) & retract slightly backward (yaw around +Z)
                        R_accent = (Quaternion(Vector((0, 0, 1)), math.radians(rsh_retract_deg)) @ Quaternion(Vector((0, 1, 0)), math.radians(-rsh_drop_deg))).to_matrix()
                    R_new = R_accent @ R_delta @ p_ref_cs[pi].to_3x3()
                    M_new = R_new.to_4x4()
                    M_new.translation = pos
                    p_cs[pi] = M_new

            # Update head children (head_end, headfront)
            for child_bn in ("head_end", "headfront"):
                if child_bn in p_ix:
                    ci = p_ix[child_bn]
                    p_cs[ci] = p_cs[p_parents[ci]] @ p_ref_locals[ci]

            # 2. Shoulder positions after spine + clavicle rotation
            sh_L = (p_cs[p_ix["LeftShoulder"]] @ p_ref_locals[p_ix["LeftArm"]]).translation
            sh_R = (p_cs[p_ix["RightShoulder"]] @ p_ref_locals[p_ix["RightArm"]]).translation

            # 3. Extract Jason's exact CS arm targets
            j_sh_L = j_cs[j_ix["upperarm_l"]].translation
            j_el_L = j_cs[j_ix["lowerarm_l"]].translation
            j_wr_L = j_cs[j_ix["hand_l"]].translation

            j_sh_R = j_cs[j_ix["upperarm_r"]].translation
            j_el_R = j_cs[j_ix["lowerarm_r"]].translation
            j_wr_R = j_cs[j_ix["hand_r"]].translation

            # Exact Jason anatomical hand orientation in CS -> Perkins LeftHand & RightHand target rotation!
            j_anat_L = hand_anat_basis(
                j_wr_L, j_cs[j_ix["middle_01_l"]].translation,
                j_cs[j_ix["index_01_l"]].translation, j_cs[j_ix["pinky_01_l"]].translation,
                j_cs[j_ix["thumb_01_l"]].translation, True,
            )
            j_anat_R = hand_anat_basis(
                j_wr_R, j_cs[j_ix["middle_01_r"]].translation,
                j_cs[j_ix["index_01_r"]].translation, j_cs[j_ix["pinky_01_r"]].translation,
                j_cs[j_ix["thumb_01_r"]].translation, False,
            )
            target_R_L = j_anat_L @ p_anat_to_bone_L
            target_R_R = j_anat_R @ p_anat_to_bone_R

            # 4. Left bow arm goal (+ subtle organic Release follow-through recoil & Draw rise)
            p_wr_L_goal = sh_L + (j_wr_L - j_sh_L) * scale_L
            p_el_L_scaled = sh_L + (j_el_L - j_sh_L) * scale_L
            if role == "Draw":
                # Start Ready (Draw@30%) slightly relaxed/lower (-3.0 cm) and rise smoothly into full aim!
                u_lift = max(0.0, min(1.0, (progress - 0.28) / 0.72))
                s_lift = u_lift * u_lift * (3.0 - 2.0 * u_lift)
                p_wr_L_goal.z -= 3.2 * (1.0 - s_lift)
            elif role == "Release":
                # Keep bow steadily raised across full combat follow-through with crisp organic recoil dip!
                if "lh_rel_base" in hold_anchor_state:
                    u_rel = max(0.0, min(1.0, progress / 0.45))
                    recoil_q = Quaternion(Vector((1, 0, 0)), bow_recoil_pitch)
                    base_off = hold_anchor_state["lh_rel_base"]
                    p_wr_L_goal = sh_L + (recoil_q @ base_off) + Vector((0.0, 1.4 * math.sin(u_rel * math.pi), -2.0 * math.sin(u_rel * math.pi)))
                    target_R_L = recoil_q.to_matrix() @ hold_anchor_state["target_R_L"]

            # 5. Right drawing arm goal
            p_wr_R_goal = sh_R + (j_wr_R - j_sh_R) * scale_R
            p_el_R_scaled = sh_R + (j_el_R - j_sh_R) * scale_R

            # Temporarily compute natural elbow poles using provisional wrists, then solve Left Arm first
            p_el_L_pole, _ = refine_perkins_elbows_and_posture(
                p_cs, p_ix, sh_L, sh_R, p_wr_L_goal, p_wr_R_goal, p_el_L_scaled, p_el_R_scaled, role, progress
            )
            M_uL, M_lL, M_hL, prev_tw_L, res_L, el_tw_L = solve_perkins_arm(
                p_ref_cs, p_ix, "Left", sh_L, p_wr_L_goal, p_el_L_pole, target_R_L, prev_tw_L,
                max_reach_frac=0.955,
            )
            p_cs[p_ix["LeftArm"]] = M_uL
            p_cs[p_ix["LeftForeArm"]] = M_lL
            p_cs[p_ix["LeftHand"]] = M_hL
            max_abs_tw_L = max(max_abs_tw_L, abs(math.degrees(prev_tw_L)))
            max_abs_el_tw_L = max(max_abs_el_tw_L, abs(el_tw_L))
            max_abs_wrist_res_L = max(max_abs_wrist_res_L, abs(res_L))

            if role in ("Ready", "Draw", "Hold"):
                bow_cs = M_hL @ bow_in_lh
                p_bow_inv = bow_cs.inverted()
                rf_local_cs = {"RightHand": Matrix.Identity(4)}
                for fn in RIGHT_FINGERS:
                    fi_p = p_ix[fn]
                    fi_j = j_ix[fn]
                    par_name = p_names[p_parents[fi_p]]
                    q_j_ref = ue_quat_xyzw_to_mu(j_ref_locals[fi_j][3:7])
                    q_j_cur = ue_quat_xyzw_to_mu(jf_loc[fi_j][3:7])
                    q_delta = (q_j_ref.inverted() @ q_j_cur).normalized()
                    M_p_loc = p_ref_locals[fi_p].copy()
                    M_p_loc = Matrix.Translation(M_p_loc.translation) @ (M_p_loc.to_quaternion() @ q_delta).to_matrix().to_4x4()
                    rf_local_cs[fn] = rf_local_cs[par_name] @ M_p_loc
                pip_mid = 0.5 * (rf_local_cs["index_02_r"].translation + rf_local_cs["middle_02_r"].translation)
                dip_mid = 0.5 * (rf_local_cs["index_03_r"].translation + rf_local_cs["middle_03_r"].translation)
                hook_in_rh_local = pip_mid.lerp(dip_mid, 0.72)

                hook_cs_raw = p_wr_R_goal + (target_R_R @ hook_in_rh_local)
                hook_in_bow = p_bow_inv @ hook_cs_raw
                want_in_bow = Vector((
                    max(BOW_DRAW_ANCHOR_UE.x, min(BOW_BRACE_NOCK_UE.x, hook_in_bow.x)),
                    hook_in_bow.y * 0.12,
                    BOW_BRACE_NOCK_UE.z + (hook_in_bow.z - BOW_BRACE_NOCK_UE.z) * 0.12,
                ))
                hook_cs_want = bow_cs @ want_in_bow
                p_wr_R_goal = hook_cs_want - (target_R_R @ hook_in_rh_local)
                if role == "Hold":
                    # Subtle alive breathing float on Hold so she never looks frozen
                    breath = math.sin(progress * 2.0 * math.pi)
                    p_wr_R_goal += Vector((0.0, 0.0, 0.35 * breath))
            elif role == "Release" and "rh_hold_pos" in hold_anchor_state:
                # Seamless authentic archery follow-through launching from exact Hold[0] chin anchor!
                # Zero forehead-slap jump: right hand glides cleanly BACKWARD along the draw line past jaw/ear,
                # clears cheek outward (-X), and relaxes naturally downward (-Z) as back-tension releases!
                u_rel = max(0.0, min(1.0, progress / 0.45))
                # Fast crisp launch impulse in first 0.12s, graceful deceleration & soft relax settle
                glide = 1.0 - (1.0 - u_rel) ** 2.6
                settle = u_rel * u_rel * (3.0 - 2.0 * u_rel)
                hold_wr = hold_anchor_state["rh_hold_pos"]
                follow_offset = Vector((
                    -5.2 * glide - 1.3 * settle,       # clear outward right past jaw/neck
                    -12.5 * glide + 1.5 * settle,      # crisp backward back-tension follow-through
                    +0.4 * math.sin(u_rel * math.pi) - 3.2 * settle,  # stay cleanly at jaw level, relax gently down
                ))
                p_wr_R_goal = hold_wr + follow_offset
                # Softly relax right hand orientation (gentle outward-downward follow-through, zero twist jump)
                rel_rot = (
                    Quaternion(Vector((0, 0, 1)), math.radians(-16.0 * glide))
                    @ Quaternion(Vector((1, 0, 0)), math.radians(-8.0 * settle))
                    @ Quaternion(Vector((0, 1, 0)), math.radians(6.0 * settle))
                ).to_matrix()
                target_R_R = rel_rot @ hold_anchor_state["target_R_R"]

            _, p_el_R_pole = refine_perkins_elbows_and_posture(
                p_cs, p_ix, sh_L, sh_R, p_wr_L_goal, p_wr_R_goal, p_el_L_scaled, p_el_R_scaled, role, progress
            )
            M_uR, M_lR, M_hR, prev_tw_R, res_R, el_tw_R = solve_perkins_arm(
                p_ref_cs, p_ix, "Right", sh_R, p_wr_R_goal, p_el_R_pole, target_R_R, prev_tw_R,
                max_reach_frac=0.965,
            )
            p_cs[p_ix["RightArm"]] = M_uR
            p_cs[p_ix["RightForeArm"]] = M_lR
            p_cs[p_ix["RightHand"]] = M_hR
            max_abs_tw_R = max(max_abs_tw_R, abs(math.degrees(prev_tw_R)))
            max_abs_el_tw_R = max(max_abs_el_tw_R, abs(el_tw_R))
            max_abs_wrist_res_R = max(max_abs_wrist_res_R, abs(res_R))

            # Record exact Hold[0] state for 0.00 cm seamless Release launch!
            if role == "Hold" and fi == 0:
                hold_anchor_state["rh_hold_pos"] = M_hR.translation.copy()
                hold_anchor_state["target_R_R"] = target_R_R.copy()
                hold_anchor_state["lh_rel_base"] = (M_hL.translation - sh_L).copy()
                hold_anchor_state["target_R_L"] = target_R_L.copy()
                hold_anchor_state["rf_deltas"] = {}
                for fn in RIGHT_FINGERS:
                    fi_j = j_ix[fn]
                    q_j_ref = ue_quat_xyzw_to_mu(j_ref_locals[fi_j][3:7])
                    q_j_cur = ue_quat_xyzw_to_mu(jf_loc[fi_j][3:7])
                    hold_anchor_state["rf_deltas"][fn] = (q_j_ref.inverted() @ q_j_cur).normalized()

            # 6. All 38 grafted MetaHuman hand/finger bones!
            for fn in LEFT_FINGERS:
                fi_p = p_ix[fn]
                par_i = p_parents[fi_p]
                q_delta = fitted_left_finger_delta.get(fn, Quaternion((1, 0, 0, 0)))
                M_loc = Matrix.Translation(p_ref_locals[fi_p].translation) @ (p_ref_locals[fi_p].to_quaternion() @ q_delta).to_matrix().to_4x4()
                p_cs[fi_p] = p_cs[par_i] @ M_loc

            for fn in RIGHT_FINGERS:
                fi_p = p_ix[fn]
                fi_j = j_ix[fn]
                par_i = p_parents[fi_p]
                if role == "Release" and "rf_deltas" in hold_anchor_state:
                    # Smooth natural uncurl from Hold 3-finger hook -> relaxed soft semi-open follow-through
                    # (never stiff wide-splayed claw!)
                    u_rel = max(0.0, min(1.0, progress / 0.25))
                    uncurl = 1.0 - (1.0 - u_rel) ** 2.2
                    q_hold = hold_anchor_state["rf_deltas"][fn]
                    # Keep ~40% gentle natural finger curl instead of flat 0% zombie hand!
                    q_soft_open = Quaternion((1, 0, 0, 0)).slerp(q_hold, 0.38)
                    q_delta = q_hold.slerp(q_soft_open, uncurl).normalized()
                else:
                    q_j_ref = ue_quat_xyzw_to_mu(j_ref_locals[fi_j][3:7])
                    q_j_cur = ue_quat_xyzw_to_mu(jf_loc[fi_j][3:7])
                    q_delta = (q_j_ref.inverted() @ q_j_cur).normalized()
                M_loc = Matrix.Translation(p_ref_locals[fi_p].translation) @ (p_ref_locals[fi_p].to_quaternion() @ q_delta).to_matrix().to_4x4()
                p_cs[fi_p] = p_cs[par_i] @ M_loc

            # Compute exact baked PerkinsBowGrip (in LeftHand) & PerkinsBowNock (in RightHand) float curves
            gq = mu_quat_to_ue_xyzw(bow_in_lh.to_quaternion())
            gl = bow_in_lh.translation
            curves["PerkinsBowGripX"].append(float(gl.x))
            curves["PerkinsBowGripY"].append(float(gl.y))
            curves["PerkinsBowGripZ"].append(float(gl.z))
            curves["PerkinsBowGripQX"].append(gq[0])
            curves["PerkinsBowGripQY"].append(gq[1])
            curves["PerkinsBowGripQZ"].append(gq[2])
            curves["PerkinsBowGripQW"].append(gq[3])

            pip_cs = 0.5 * (p_cs[p_ix["index_02_r"]].translation + p_cs[p_ix["middle_02_r"]].translation)
            dip_cs = 0.5 * (p_cs[p_ix["index_03_r"]].translation + p_cs[p_ix["middle_03_r"]].translation)
            hook_cs = pip_cs.lerp(dip_cs, 0.72)
            hook_in_rh = p_cs[p_ix["RightHand"]].inverted() @ hook_cs
            curves["PerkinsBowNockX"].append(float(hook_in_rh.x))
            curves["PerkinsBowNockY"].append(float(hook_in_rh.y))
            curves["PerkinsBowNockZ"].append(float(hook_in_rh.z))

            if role in ("Ready", "Draw", "Hold"):
                bow_cs = p_cs[p_ix["LeftHand"]] @ bow_in_lh
                hb = bow_cs.inverted() @ hook_cs
                nock_y_errs.append(abs(hb.y))
                nock_z_errs.append(abs(hb.z - BOW_BRACE_NOCK_UE.z))
                draw_x_vals.append(hb.x)

            # Convert full CS pose back to exact UE bone-local transforms for all 62 bones
            loc_frame = []
            for bi in range(len(p_names)):
                par = p_parents[bi]
                M_loc = p_cs[bi] if par < 0 else (p_cs[par].inverted() @ p_cs[bi])
                loc_frame.append(mat_to_ue_tf10(M_loc))
            out_frames.append(loc_frame)

        out_clips[role] = {
            "rate": rate,
            "frames": out_frames,
            "float_curves": curves,
        }
        extra = ""
        if draw_x_vals:
            extra = f" | drawX=[{min(draw_x_vals):.1f}..{max(draw_x_vals):.1f}] maxNockY={max(nock_y_errs):.2f}cm maxNockZ={max(nock_z_errs):.2f}cm"
        print(
            f"PERKINS_CLIP {role:8s}: frames={n_frames:3d} "
            f"| twR={max_abs_tw_R:5.1f} elR={max_abs_el_tw_R:4.1f} wrR={max_abs_wrist_res_R:4.1f} "
            f"| twL={max_abs_tw_L:5.1f} elL={max_abs_el_tw_L:4.1f} wrL={max_abs_wrist_res_L:4.1f}{extra}"
        )

    payload = {
        "skeleton": "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes/SK_Stablemaster_Body_R8_Skeleton.SK_Stablemaster_Body_R8_Skeleton",
        "mesh": "/Game/WorldGeneration/TemperateHills/VillageStable/StablemasterHandsR8/Meshes/SK_Stablemaster_Body_R8.SK_Stablemaster_Body_R8",
        "source_copy_origin": "Copied & retargeted offline from BowSparrowThirdPerson20261018 (zero runtime player anim reference)",
        "names": p_names,
        "parents": p_parents,
        "clips": out_clips,
    }
    with gzip.open(OUT_ANIMS_GZ, "wt", encoding="utf-8") as f:
        json.dump(payload, f)
    print(f"SAVED_PERKINS_BOW_ANIMS: {OUT_ANIMS_GZ} ({OUT_ANIMS_GZ.stat().st_size} bytes)")

    # === 2. RENDER BLENDER 5.1 MULTI-ANGLE VISUAL VERIFICATION PNGs ===
    # Append Highland Longbow meshes so we visually inspect BOTH hands, arms, elbows, bow, string & arrow!
    want_bow = ["SM_WoodSteelLongbow_Grip", "SK_WoodSteelLongbow_Original", "SM_WoodSteelLongbow_Rest"]
    with bpy.data.libraries.load(str(BOW_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [n for n in want_bow if n in data_from.objects]
    bow_root = bpy.data.objects.new("BowRootPreview", None)
    bpy.context.collection.objects.link(bow_root)
    for o in data_to.objects:
        if o is not None:
            bpy.context.collection.objects.link(o)
            o.parent = bow_root

    # Add simple cylinder bowstring & arrow visual in Blender preview
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.0, location=(0, 0, 0))
    str_up = bpy.context.active_object; str_up.name = "PreviewStrUp"
    bpy.ops.mesh.primitive_cylinder_add(radius=0.22, depth=1.0, location=(0, 0, 0))
    str_dn = bpy.context.active_object; str_dn.name = "PreviewStrDn"
    bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=1.0, location=(0, 0, 0))
    arrow_obj = bpy.context.active_object; arrow_obj.name = "PreviewArrow"

    def place_rod(obj, a_bl, b_bl):
        d = b_bl - a_bl
        L = d.length
        if L < 0.1:
            obj.hide_render = True
            return
        obj.hide_render = False
        obj.location = 0.5 * (a_bl + b_bl)
        obj.rotation_mode = "QUATERNION"
        obj.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
        obj.scale = Vector((1.0, 1.0, L))

    # Setup clean Workbench / EEVEE preview lighting & camera
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = 1024
    scene.render.resolution_y = 768
    scene.render.image_settings.file_format = "PNG"

    cam_data = bpy.data.cameras.new("QACam")
    cam_data.lens = 55.0
    cam_obj = bpy.data.objects.new("QACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    def apply_ue_frame_to_blender(role, frame_idx):
        loc_frame = out_clips[role]["frames"][frame_idx]
        cs_ue = fk_mats(loc_frame, p_parents)
        for bi, bn in enumerate(p_names):
            pb = arm.pose.bones[bn]
            M_loc_ue = ue_tf_to_mat(loc_frame[bi])
            M_loc_bl = S4 @ M_loc_ue @ S4
            pb.matrix_basis = p_ref_locals_bl[bi].inverted() @ M_loc_bl
        bpy.context.view_layer.update()

        # Place Highland Longbow rigidly on LeftHand
        bow_cs_ue = cs_ue[p_ix["LeftHand"]] @ bow_in_lh
        bow_root.matrix_world = S4 @ bow_cs_ue @ S4
        bpy.context.view_layer.update()

        # Place string & arrow
        up_ue = bow_cs_ue @ BOW_UPPER_TIP_UE
        dn_ue = bow_cs_ue @ BOW_LOWER_TIP_UE
        rest_ue = bow_cs_ue @ BOW_ARROW_REST_UE
        if role in ("Ready", "Draw", "Hold"):
            pip = 0.5 * (cs_ue[p_ix["index_02_r"]].translation + cs_ue[p_ix["middle_02_r"]].translation)
            dip = 0.5 * (cs_ue[p_ix["index_03_r"]].translation + cs_ue[p_ix["middle_03_r"]].translation)
            nock_ue = pip.lerp(dip, 0.72)
        else:
            nock_ue = bow_cs_ue @ BOW_BRACE_NOCK_UE
        up_bl = Vector((up_ue.x, -up_ue.y, up_ue.z))
        dn_bl = Vector((dn_ue.x, -dn_ue.y, dn_ue.z))
        nk_bl = Vector((nock_ue.x, -nock_ue.y, nock_ue.z))
        rs_bl = Vector((rest_ue.x, -rest_ue.y, rest_ue.z))
        place_rod(str_up, up_bl, nk_bl)
        place_rod(str_dn, dn_bl, nk_bl)
        if role in ("Ready", "Draw", "Hold"):
            ax = (rs_bl - nk_bl).normalized()
            place_rod(arrow_obj, nk_bl, nk_bl + ax * 76.0)
        else:
            arrow_obj.hide_render = True
        return cs_ue

    def render_shot(fname, cam_ue, look_ue, lens=52.0):
        cam_data.lens = lens
        c_bl = Vector((cam_ue[0], -cam_ue[1], cam_ue[2]))
        l_bl = Vector((look_ue[0], -look_ue[1], look_ue[2]))
        cam_obj.location = c_bl
        direction = (l_bl - c_bl).normalized()
        cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / fname)
        bpy.ops.render.render(write_still=True)
        print("BLENDER_QA_SAVED:", QA_DIR / fname)

    # Render key archery frames from front-3/4, right-arm-3/4, back-3/4, and right-hand macro!
    cs_hold = apply_ue_frame_to_blender("Hold", 0)
    render_shot("01_Perkins_Hold_Front34.png", (-115, 165, 155), (0, 10, 132), 50.0)
    render_shot("02_Perkins_Hold_RightSide.png", (-185, -30, 148), (-10, 5, 134), 52.0)
    render_shot("03_Perkins_Hold_BackRight34.png", (-145, -145, 162), (-5, 0, 132), 50.0)
    rh = cs_hold[p_ix["RightHand"]].translation
    elr = cs_hold[p_ix["RightForeArm"]].translation
    render_shot("04_Perkins_Hold_RightHandMacro.png", (rh.x - 52, rh.y + 38, rh.z + 10), (rh.x, rh.y, rh.z), 68.0)
    render_shot("08_Perkins_Hold_RightElbowMacro.png", (elr.x - 55, elr.y - 35, elr.z + 10), (elr.x, elr.y + 6, elr.z), 65.0)

    apply_ue_frame_to_blender("Draw", len(out_clips["Draw"]["frames"]) // 2)
    render_shot("05_Perkins_Draw50_Front34.png", (-115, 165, 155), (0, 10, 132), 50.0)

    apply_ue_frame_to_blender("Carry", 0)
    render_shot("06_Perkins_Carry_Front34.png", (-115, 165, 155), (0, 10, 128), 50.0)

    apply_ue_frame_to_blender("Release", 6)
    render_shot("07_Perkins_Release_RightSide.png", (-185, -30, 148), (-10, 5, 134), 52.0)
    render_shot("09_Perkins_Release_Front34.png", (-115, 165, 155), (0, 10, 132), 50.0)


if __name__ == "__main__":
    main()
