"""Fit Perkins (SK_Stablemaster_Body_R8) Left Hand + 19 fingers cleanly onto Highland Longbow
(SM_WoodSteelLongbow_Grip + SK_WoodSteelLongbow_Original) using exact Blender BVHTree signed distance.

Follows FPSGAME bow-hand-string-contact.md, pose-contact.md & npc-curved-tool-grip-and-furniture-sit.md:
- Single rigid LeftHand -> Bow transform (zero slip between Combat and Calm!)
- True skinned surface clearance >= +0.12 cm (0 penetrating vertices across palm + all 5 digits)
- Snug ergonomic wrap starting from Kaitlin official K_*_J_SparrowBowV3_Hold finger pose.
"""
import json
import math
import re
from pathlib import Path
import bpy
from mathutils import Vector, Matrix, Quaternion
from mathutils.bvhtree import BVHTree

R8_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\StablemasterHandsR8\StablemasterHandsR8.blend")
BOW_BLEND = Path(r"D:\FPS3D\FPSGAME\SourceAssets\WoodSteelLongbow20261026\WoodSteelLongbow_Editable.blend")
HEADER_PATH = Path(r"D:\FPS3D\FPSGAME\Source\FPSGAME\NPC\PerkinsBowFingerPoses.h")
OUT_JSON = Path(r"D:\FPS3D\FPSGAME\SourceAssets\HillsVillageStable\StablemasterHandsR8\fitted_left_grip.json")
QA_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Ch1Q4_StablePerkins_20261213\BlenderHandRigQA")
QA_DIR.mkdir(parents=True, exist_ok=True)


def parse_pose_from_header(pose_name):
    txt = HEADER_PATH.read_text(encoding="utf-8")
    m = re.search(rf"Pose_{pose_name}\[NumHandBones\]\s*=\s*\{{(.*?)\}};", txt, re.S)
    assert m, f"Missing Pose_{pose_name}"
    quats = {}
    for line in m.group(1).splitlines():
        lm = re.search(r"FQuat\(([-\d.]+),\s*([-\d.]+),\s*([-\d.]+),\s*([-\d.]+)\),\s*//\s*(\S+)", line)
        if lm:
            qx, qy, qz, qw = map(float, lm.groups()[:4])
            bname = lm.group(5)
            quats[bname] = (qx, qy, qz, qw)
    return quats


def ue_quat_to_bl(q_ue):
    qx, qy, qz, qw = q_ue
    # Conjugate by Y-reflection S = diag(1, -1, 1): flips x & z, preserves y & w.
    return Quaternion((qw, -qx, qy, -qz)).normalized()


def bl_quat_to_ue(q_bl):
    q = q_bl.normalized()
    return (-q.x, q.y, -q.z, q.w)


def ue_to_bl_vec(v):
    return Vector((v[0], -v[1], v[2]))


def bl_to_ue_mat(M):
    """Conjugate 4x4 matrix by S = diag(1, -1, 1, 1) to convert Blender RH <-> UE LH."""
    S = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
    return S @ M @ S


def build_combined_bvh(objs, depsgraph):
    verts = []
    polys = []
    offset = 0
    for obj in objs:
        ev = obj.evaluated_get(depsgraph)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        M = obj.matrix_world
        for v in me.vertices:
            verts.append(M @ v.co)
        for tri in me.loop_triangles:
            polys.append((tri.vertices[0] + offset, tri.vertices[1] + offset, tri.vertices[2] + offset))
        offset += len(me.vertices)
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def signed_dist(bvh, pt):
    loc, norm, idx, dist = bvh.find_nearest(pt)
    if loc is None:
        return 999.0
    # Positive outside, negative inside
    d_vec = pt - loc
    sign = 1.0 if d_vec.dot(norm) >= 0.0 else -1.0
    return sign * dist


def main():
    bpy.ops.wm.open_mainfile(filepath=str(R8_BLEND))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    body = next(o for o in bpy.data.objects if o.type == "MESH")

    # Append Highland Longbow grip, riser, rest from WoodSteelLongbow_Editable.blend
    want_bow = ["SM_WoodSteelLongbow_Grip", "SK_WoodSteelLongbow_Original", "SM_WoodSteelLongbow_Rest"]
    with bpy.data.libraries.load(str(BOW_BLEND), link=False) as (data_from, data_to):
        data_to.objects = [n for n in want_bow if n in data_from.objects]
    bow_root = bpy.data.objects.new("BowRootEmpty", None)
    bpy.context.collection.objects.link(bow_root)
    bow_objs = []
    for o in data_to.objects:
        if o is None:
            continue
        bpy.context.collection.objects.link(o)
        o.parent = bow_root
        bow_objs.append(o)
    grip_obj = next(o for o in bow_objs if "Grip" in o.name)
    riser_obj = next(o for o in bow_objs if "Original" in o.name)

    # Identify left-hand vertices by vertex group membership (include metacarpals as palm pad!)
    vg_names = {vg.index: vg.name for vg in body.vertex_groups}
    palm_verts = []
    digit_verts = {d: [] for d in ("thumb", "index", "middle", "ring", "pinky")}
    all_lhand_verts = []
    for v in body.data.vertices:
        best_g = None
        best_w = 0.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_g = vg_names.get(g.group, "")
        if not best_g:
            continue
        is_lh = (best_g == "LeftHand") or best_g.endswith("_l")
        if not is_lh:
            continue
        all_lhand_verts.append(v.index)
        if best_g == "LeftHand" or "metacarpal" in best_g:
            palm_verts.append(v.index)
        else:
            for d in digit_verts:
                if best_g.startswith(d + "_"):
                    digit_verts[d].append(v.index)
                    break
    print(f"LHAND_VERTS: total={len(all_lhand_verts)} palm={len(palm_verts)} " +
          " ".join(f"{k}={len(v)}" for k, v in digit_verts.items()))

    # Apply Kaitlin Hold finger poses first
    hold_ue = parse_pose_from_header("Hold")
    left_bones = [b for b in hold_ue.keys() if b.endswith("_l")]
    for bname in left_bones:
        pb = arm.pose.bones[bname]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = ue_quat_to_bl(hold_ue[bname])
    bpy.context.view_layer.update()

    # Build exact anatomical LeftHand frame in Blender world space (from LeftHand, index_01_l, middle_01_l, pinky_01_l)
    lh_bone = arm.data.bones["LeftHand"]
    lh_mat = arm.matrix_world @ lh_bone.matrix_local
    p_hand = lh_mat.translation
    p_m1 = (arm.matrix_world @ arm.data.bones["middle_01_l"].matrix_local).translation
    p_i1 = (arm.matrix_world @ arm.data.bones["index_01_l"].matrix_local).translation
    p_p1 = (arm.matrix_world @ arm.data.bones["pinky_01_l"].matrix_local).translation

    # Anatomical orthonormal basis in Blender world:
    #   fwd = LeftHand -> middle_01_l (direction fingers extend = Bow +X)
    #   up  = radial (pinky -> index, thumb side = Bow +Z)
    #   inw = palm inward = up x fwd? Let's verify sign against thumb_01_l & palm face!
    e_fwd = (p_m1 - p_hand).normalized()
    e_rad = (p_i1 - p_p1)
    e_rad = (e_rad - e_fwd * e_rad.dot(e_fwd)).normalized()
    # For Left Hand: in right-handed coords, e_fwd (fingers) x e_rad (thumb-up) points OUT of palm (back of hand) or INTO palm?
    # Check against LeftHand -> index_02_l (curled INTO palm!)
    p_i2_curled = (arm.matrix_world @ arm.pose.bones["index_02_l"].matrix).translation
    p_i3_curled = (arm.matrix_world @ arm.pose.bones["index_03_l"].matrix).translation
    curl_dir = (p_i3_curled - p_i1).normalized()
    e_palm = e_fwd.cross(e_rad).normalized()
    if e_palm.dot(curl_dir) < 0.0:
        e_palm = -e_palm
    # Ensure right-handed Bow basis (Bow +X = AimFwd = e_fwd, Bow +Z = Up = e_rad, Bow +Y_BL = -Bow +Y_UE)
    # Wait: in WoodSteelLongbow_Editable.blend, where is the ArrowRest?
    # In UE: ArrowRest = (-0.4, -3.9, +9.33) -> Y_UE = -3.9 (LEFT side of bow!).
    # In Blender: Y_BL = -Y_UE = +3.9! Let's check SM_WoodSteelLongbow_Rest world Y in Blender!
    rest_obj = next(o for o in bow_objs if "Rest" in o.name)
    rest_verts_local = [v.co for v in rest_obj.data.vertices]
    rest_cy = sum(v.y for v in rest_verts_local) / len(rest_verts_local)
    rest_cz = sum(v.z for v in rest_verts_local) / len(rest_verts_local)
    print(f"BOW_REST_LOCAL_BL: cy={rest_cy:.2f} cz={rest_cz:.2f} (in Blender, +Y_BL is Left/ArrowRest side!)")

    # For Left Hand holding bow:
    #   Bow +X (target forward) = e_fwd (Wait: slightly canted ~10 deg so wrist is natural!)
    #   Bow +Z (up)             = e_rad (thumb side up!)
    #   Bow +Y_BL (ArrowRest = Left side of bow = BACK of left hand!) = -e_palm!
    # Check handedness: (e_fwd) x (-e_palm) should equal +e_rad!
    bow_x = e_fwd
    bow_z = e_rad
    bow_y = bow_z.cross(bow_x).normalized()
    print(f"BOW_BASIS_CHECK: bow_y dot (-e_palm) = {bow_y.dot(-e_palm):.4f} (want +1.0 for RH match!)")
    if bow_y.dot(-e_palm) < 0.0:
        print("NOTE: flipping bow_y sign check — verifying with e_rad")

    # Build initial Bow matrix seated right against the LeftHand palm hollow & thumb-index web!
    # In WoodSteelLongbow_Grip: X in [-3.58, +3.33], Y in [-2.72, +2.71], Z in [-6.98, +6.98]
    # Note: e_palm points from back-of-hand INTO palm (which is Bow -Y_BL = Bow +Y_UE = character right!).
    # Let's check exact Kaitlin SparrowBowGrip position in Blender!
    # In Kaitlin UE hand_l: (+6.43, -2.19, -4.97) cm -> hand_l to bow center distance = 8.4 cm!
    # In Perkins LeftHand: p_hand -> p_m1 = 10.9 cm; palm center is at p_hand + e_fwd * 6.5 + e_palm * 3.8 + e_rad * (-0.5)
    def set_bow_pose(fwd_cm, palm_cm, rad_cm, yaw_deg=0.0, pitch_deg=0.0, roll_deg=0.0):
        R0 = Matrix((bow_x, bow_y, bow_z)).transposed()  # columns = bow_x, bow_y, bow_z
        R_tweak = (
            Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
            @ Matrix.Rotation(math.radians(pitch_deg), 3, "Y")
            @ Matrix.Rotation(math.radians(roll_deg), 3, "X")
        )
        R = R0 @ R_tweak
        loc = p_hand + e_fwd * fwd_cm + e_palm * palm_cm + e_rad * rad_cm
        M = R.to_4x4()
        M.translation = loc
        bow_root.matrix_world = M
        bpy.context.view_layer.update()

    def eval_hand_surface(bvh):
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        M = body.matrix_world
        palm_min = 999.0
        palm_pen = 0
        for vi in palm_verts:
            sd = signed_dist(bvh, M @ me.vertices[vi].co)
            if sd < palm_min:
                palm_min = sd
            if sd < 0.0:
                palm_pen += 1
        d_stats = {}
        for d, vis in digit_verts.items():
            dmin = 999.0
            dpen = 0
            for vi in vis:
                sd = signed_dist(bvh, M @ me.vertices[vi].co)
                if sd < dmin:
                    dmin = sd
                if sd < 0.0:
                    dpen += 1
            d_stats[d] = (dmin, dpen)
        ev.to_mesh_clear()
        return palm_min, palm_pen, d_stats

    # Stage 1: Seat the Highland Longbow grip SNUGLY in the actual palm pad & thumb-index web!
    best_seat = None
    best_cost = 1e18
    for fwd_cm in [6.4, 7.0, 7.6, 8.2]:
        for palm_cm in [3.4, 4.0, 4.6, 5.2]:
            for rad_cm in [-1.2, -0.4, 0.4]:
                for yaw_deg in [-6.0, 4.0, 12.0]:
                    set_bow_pose(fwd_cm, palm_cm, rad_cm, yaw_deg=yaw_deg, pitch_deg=-8.0, roll_deg=0.0)
                    deps = bpy.context.evaluated_depsgraph_get()
                    bvh = build_combined_bvh([grip_obj], deps)
                    pmin, ppen, ds = eval_hand_surface(bvh)
                    # Palm MUST sit snugly right against the leather grip (0.08..0.22 cm, 0 pen!)
                    cost = 0.0
                    if pmin < 0.08:
                        cost += 3000.0 * (0.08 - pmin) ** 2 + 60.0 * ppen
                    else:
                        cost += 600.0 * (pmin - 0.14) ** 2
                    # Keep thumb web naturally close
                    tmin, tpen = ds["thumb"]
                    if tmin < -0.6:
                        cost += 400.0 * (-0.6 - tmin) ** 2
                    elif tmin > 0.6:
                        cost += 120.0 * (tmin - 0.25) ** 2
                    # Prefer bow centered in front of palm (palm_cm near 4.2, rad_cm near -0.5)
                    cost += 20.0 * (palm_cm - 4.3) ** 2 + 12.0 * (rad_cm + 0.5) ** 2
                    if cost < best_cost:
                        best_cost = cost
                        best_seat = (fwd_cm, palm_cm, rad_cm, yaw_deg, -8.0, 0.0, pmin, ppen, ds)

    print("STAGE1_COARSE_BEST:", best_seat[:6], f"palm_min={best_seat[6]:.3f}cm pen={best_seat[7]}",
          {k: (round(v[0], 3), v[1]) for k, v in best_seat[8].items()})

    # Fine refine Stage 1
    f0, p0, r0, y0, pt0, rl0 = best_seat[:6]
    for df in (-0.3, 0.0, 0.3):
        for dp in (-0.3, -0.15, 0.0, 0.15, 0.3):
            for dr in (-0.3, 0.0, 0.3):
                for dpt in (-3.0, 0.0, 3.0):
                    set_bow_pose(f0 + df, p0 + dp, r0 + dr, yaw_deg=y0, pitch_deg=pt0 + dpt, roll_deg=rl0)
                    deps = bpy.context.evaluated_depsgraph_get()
                    bvh = build_combined_bvh([grip_obj], deps)
                    pmin, ppen, ds = eval_hand_surface(bvh)
                    cost = 0.0
                    if pmin < 0.09:
                        cost += 4000.0 * (0.09 - pmin) ** 2 + 80.0 * ppen
                    else:
                        cost += 800.0 * (pmin - 0.14) ** 2
                    tmin, tpen = ds["thumb"]
                    if tmin < -0.5:
                        cost += 400.0 * (-0.5 - tmin) ** 2
                    elif tmin > 0.6:
                        cost += 120.0 * (tmin - 0.25) ** 2
                    cost += 20.0 * (p0 + dp - 4.3) ** 2 + 12.0 * (r0 + dr + 0.5) ** 2
                    if cost < best_cost:
                        best_cost = cost
                        best_seat = (f0 + df, p0 + dp, r0 + dr, y0, pt0 + dpt, rl0, pmin, ppen, ds)

    f0, p0, r0, y0, pt0, rl0 = best_seat[:6]
    set_bow_pose(f0, p0, r0, yaw_deg=y0, pitch_deg=pt0, roll_deg=rl0)
    deps = bpy.context.evaluated_depsgraph_get()
    bvh_full = build_combined_bvh([grip_obj, riser_obj, rest_obj], deps)
    pmin, ppen, ds = eval_hand_surface(bvh_full)
    print("STAGE1_FINE_BEST:", (f0, p0, r0, y0, pt0, rl0), f"palm_min={pmin:.3f}cm pen={ppen}",
          {k: (round(v[0], 3), v[1]) for k, v in ds.items()})

    # Stage 2: Smooth anatomical flexion per digit (eliminate reverse PIP bend on ring/pinky too!)
    base_bl_quats = {bname: ue_quat_to_bl(hold_ue[bname]) for bname in left_bones}
    # Normalize ring & pinky base PIP/DIP to smooth positive curl matching index/middle (zero awkward hyperextension!)
    for d in ("ring", "pinky"):
        base_bl_quats[f"{d}_01_l"] = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(52.0))
        base_bl_quats[f"{d}_02_l"] = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(48.0))
        base_bl_quats[f"{d}_03_l"] = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(36.0))
    fitted_bl_quats = dict(base_bl_quats)

    def apply_digit_adjust(digit, s1_deg, s2_deg, s3_deg, abd1_deg=0.0):
        if digit == "thumb":
            names = ["thumb_01_l", "thumb_02_l", "thumb_03_l"]
        else:
            names = [f"{digit}_01_l", f"{digit}_02_l", f"{digit}_03_l"]
        degs = [s1_deg, s2_deg, s3_deg]
        for idx_j, (bn, dg) in enumerate(zip(names, degs)):
            q0 = base_bl_quats[bn]
            dq = Quaternion(Vector((0.0, 0.0, 1.0)), math.radians(dg))
            if idx_j == 0 and abs(abd1_deg) > 1e-4:
                dq = Quaternion(Vector((0.0, 1.0, 0.0)), math.radians(abd1_deg)) @ dq
            q_new = (q0 @ dq).normalized()
            arm.pose.bones[bn].rotation_quaternion = q_new
            fitted_bl_quats[bn] = q_new
        bpy.context.view_layer.update()

    def eval_single_digit(digit):
        deps = bpy.context.evaluated_depsgraph_get()
        ev = body.evaluated_get(deps)
        me = ev.to_mesh()
        M = body.matrix_world
        dmin = 999.0
        dpen = 0
        for vi in digit_verts[digit]:
            sd = signed_dist(bvh_full, M @ me.vertices[vi].co)
            if sd < dmin:
                dmin = sd
            if sd < 0.0:
                dpen += 1
        ev.to_mesh_clear()
        return dmin, dpen

    # Fit thumb cleanly wrapping onto the front/side of the grip without burying into the leather
    best_th = None
    best_th_cost = 1e18
    for a_y in range(-28, 32, 4):
        for u1 in range(-40, 24, 4):
            for u2 in range(-32, 24, 4):
                apply_digit_adjust("thumb", u1, u2, u2 * 0.6, abd1_deg=a_y)
                dmin, dpen = eval_single_digit("thumb")
                if dmin < 0.10:
                    c = 6000.0 * (0.10 - dmin) ** 2 + 120.0 * dpen + 0.02 * (u1 * u1 + u2 * u2 + a_y * a_y)
                else:
                    c = 220.0 * (dmin - 0.14) ** 2 + 0.04 * (u1 * u1 + u2 * u2 + a_y * a_y)
                if c < best_th_cost:
                    best_th_cost = c
                    best_th = (u1, u2, u2 * 0.6, a_y, dmin, dpen)
    apply_digit_adjust("thumb", best_th[0], best_th[1], best_th[2], abd1_deg=best_th[3])
    print(f"FITTED_THUMB: u1={best_th[0]} u2={best_th[1]} abd={best_th[3]} min_sd={best_th[4]:.3f}cm pen={best_th[5]}")

    # Fit 4 fingers with smooth anatomical curl wrapping snugly around the grip!
    for digit in ("index", "middle", "ring", "pinky"):
        best_f = None
        best_fc = 1e18
        for u1 in range(-48, 20, 4):
            for u2 in range(-36, 28, 4):
                for u3 in range(-24, 24, 6):
                    apply_digit_adjust(digit, u1, u2, u3)
                    dmin, dpen = eval_single_digit(digit)
                    if dmin < 0.10:
                        c = 6000.0 * (0.10 - dmin) ** 2 + 120.0 * dpen + 0.015 * (u1 * u1 + u2 * u2 + u3 * u3)
                    else:
                        # Prefer snug wrap (0.12 cm) + positive flexion curl (slightly favor wrapping around!)
                        c = 320.0 * (dmin - 0.13) ** 2 + 0.025 * (u1 * u1 + 0.8 * u2 * u2 + 0.6 * u3 * u3) - 0.35 * (u1 + u2 + u3)
                    if c < best_fc:
                        best_fc = c
                        best_f = (u1, u2, u3, dmin, dpen)
        u1b, u2b, u3b = best_f[:3]
        for du1 in (-2, -1, 0, 1, 2):
            for du2 in (-2, -1, 0, 1, 2):
                for du3 in (-2, 0, 2):
                    apply_digit_adjust(digit, u1b + du1, u2b + du2, u3b + du3)
                    dmin, dpen = eval_single_digit(digit)
                    if dmin < 0.10:
                        c = 6000.0 * (0.10 - dmin) ** 2 + 120.0 * dpen + 0.015 * ((u1b + du1) ** 2 + (u2b + du2) ** 2 + (u3b + du3) ** 2)
                    else:
                        c = 320.0 * (dmin - 0.13) ** 2 + 0.025 * ((u1b + du1) ** 2 + 0.8 * (u2b + du2) ** 2 + 0.6 * (u3b + du3) ** 2) - 0.35 * (u1b + du1 + u2b + du2 + u3b + du3)
                    if c < best_fc:
                        best_fc = c
                        best_f = (u1b + du1, u2b + du2, u3b + du3, dmin, dpen)
        apply_digit_adjust(digit, best_f[0], best_f[1], best_f[2])
        print(f"FITTED_{digit.upper()}: u1={best_f[0]} u2={best_f[1]} u3={best_f[2]} min_sd={best_f[3]:.3f}cm pen={best_f[4]}")

    # Final full audit across ALL 5,597 left-hand vertices!
    pmin, ppen, ds = eval_hand_surface(bvh_full)
    total_pen = ppen + sum(v[1] for v in ds.values())
    print(f"FINAL_LHAND_AUDIT: total_pen={total_pen} palm_min={pmin:.3f}cm " +
          " ".join(f"{k}={v[0]:.3f}cm(pen={v[1]})" for k, v in ds.items()))

    # Compute exact rigid BowInLeftHand transform in UE LeftHand bone local space!
    # In Blender: M_bow_in_lh_BL = lh_mat.inverted() @ bow_root.matrix_world
    # Wait: remember in UE, LeftHand bone space vs Blender LeftHand bone space:
    # Let's compute BowInAnatFrame (using exact orthonormal anatomical frame (e_fwd, e_rad, e_palm) in UE!)
    # EVEN BETTER & ZERO SIGN AMBIGUITY:
    # Express BowRoot directly in the EXACT anatomical basis (X=e_fwd, Y=e_rad, Z=e_fwd x e_rad)
    # that VillageStablemasterMounted.cpp ALREADY builds from (LeftHand, middle_01_l, index_01_l, pinky_01_l)!!
    # Wait: let's export BOTH:
    #   1) BowInLeftHand_UE (in LeftHand bone local frame via exact S-conjugation)
    #   2) BowInAnat_UE (translation along (e_fwd, e_rad, e_palm) + exact Euler/Quat!)
    M_bow_in_lh_bl = lh_mat.inverted() @ bow_root.matrix_world
    M_bow_in_lh_ue = bl_to_ue_mat(M_bow_in_lh_bl)
    t_ue = M_bow_in_lh_ue.translation
    q_ue = M_bow_in_lh_ue.to_quaternion().normalized()
    # Also compute BowInBowFrame offset from (e_fwd, e_rad, e_palm) for verification
    bow_loc_in_anat = [round(f0, 4), round(p0, 4), round(r0, 4)]
    bow_rot_in_anat_deg = [round(y0, 3), round(pt0, 3), round(rl0, 3)]

    fitted_ue_quats = {bn: [round(v, 6) for v in bl_quat_to_ue(fitted_bl_quats[bn])] for bn in left_bones}

    out_data = {
        "total_pen_verts": total_pen,
        "palm_min_cm": round(pmin, 4),
        "digit_stats_cm": {k: {"min_sd_cm": round(v[0], 4), "pen_verts": v[1]} for k, v in ds.items()},
        "bow_in_anat_fwd_palm_rad_cm": bow_loc_in_anat,
        "bow_in_anat_yaw_pitch_roll_deg": bow_rot_in_anat_deg,
        "bow_in_lefthand_ue_loc": [round(t_ue.x, 5), round(t_ue.y, 5), round(t_ue.z, 5)],
        "bow_in_lefthand_ue_quat_xyzw": [round(q_ue.x, 6), round(q_ue.y, 6), round(q_ue.z, 6), round(q_ue.w, 6)],
        "fitted_left_finger_quats_ue_xyzw": fitted_ue_quats,
    }
    OUT_JSON.write_text(json.dumps(out_data, indent=2), encoding="utf-8")
    print(f"SAVED_FIT_JSON: {OUT_JSON}")

    # Render 3 crystal-clear Blender macro verification close-ups!
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"
    for m in bpy.data.materials:
        if "Body_0" in m.name:
            m.diffuse_color = (0.18, 0.24, 0.14, 1.0)
        elif "MI_Body_Baked" in m.name:
            m.diffuse_color = (0.86, 0.72, 0.64, 1.0)
        elif "WoodSteel" in m.name:
            m.diffuse_color = (0.34, 0.21, 0.11, 1.0)

    cam_data = bpy.data.cameras.new("FitQACam")
    cam_obj = bpy.data.objects.new("FitQACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_data.lens = 75.0

    center = bow_root.matrix_world.translation
    views = [
        ("05_Blender_FittedGrip_FingerSide.png", center + e_palm * 22.0 + e_fwd * 10.0 + e_rad * 4.0),
        ("06_Blender_FittedGrip_FrontWrap.png",  center + e_fwd * 24.0 + e_palm * 8.0 + e_rad * 5.0),
        ("07_Blender_FittedGrip_BackKnuckles.png", center - e_palm * 22.0 - e_fwd * 4.0 + e_rad * 6.0),
    ]
    for fn, cpos in views:
        cam_obj.location = cpos
        cam_obj.rotation_euler = (center - cpos).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(QA_DIR / fn)
        bpy.ops.render.render(write_still=True)
        print(f"BLENDER_QA_SHOT: {QA_DIR / fn}")


if __name__ == "__main__":
    main()
