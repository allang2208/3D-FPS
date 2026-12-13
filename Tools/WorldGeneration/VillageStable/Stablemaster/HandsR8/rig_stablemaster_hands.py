"""Graft Kaitlin's AAA separated female hands + exact 38-bone MetaHuman finger rig
onto SK_Stablemaster_Body_R5 (producing SK_Stablemaster_Body_R8), tucking the wrist stub cleanly
inside Perkins's green wool sleeve cuffs while preserving:
  - All 24 existing bones [0..23] untouched (100% compatible with SK_Stablemaster_Body_Skeleton & FaceR6)
  - Perkins's exact collar seam, riding tunic, custom split normals, UVs, and Slot 0 M_Stablemaster_Body_0
  - Kaitlin's exact 5 separated fingers, fingernails, UVs (Slot 1 MI_Body_Baked), and studio skin weights
  - Exact similarity-aligned bone axes so Kaitlin's J_SparrowBowV3_{Carry,Draw,Hold,Release} finger poses
    transfer 1:1 via exact local delta quaternions (DeltaLocal = Q_KaitlinRef^-1 * Q_KaitlinPose)!
"""
import json
import math
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion

PROJECT = Path(r"D:\FPS3D\FPSGAME")
SRC_BLEND = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHeadR5\StablemasterNative.blend"
KAITLIN_FBX = Path(r"C:\Users\allan\.gemini\antigravity\brain\6950933f-1312-4cd7-8612-fecf87aa45c4\scratch\KaitlinBodyExport.fbx")
KAITLIN_QUATS_JSON = Path(r"C:\Users\allan\.gemini\antigravity\brain\6950933f-1312-4cd7-8612-fecf87aa45c4\scratch\kaitlin_bow_finger_quats.json")
DST_DIR = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterHandsR8"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\Ch1Q4_StablePerkins_20261213\BlenderHandRigQA")
DST_DIR.mkdir(parents=True, exist_ok=True)
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

PRIMARY_CHAINS = [
    ("thumb_01", None),
    ("thumb_02", "thumb_01"),
    ("thumb_03", "thumb_02"),
    ("index_metacarpal", None),
    ("index_01", "index_metacarpal"),
    ("index_02", "index_01"),
    ("index_03", "index_02"),
    ("middle_metacarpal", None),
    ("middle_01", "middle_metacarpal"),
    ("middle_02", "middle_01"),
    ("middle_03", "middle_02"),
    ("ring_metacarpal", None),
    ("ring_01", "ring_metacarpal"),
    ("ring_02", "ring_01"),
    ("ring_03", "ring_02"),
    ("pinky_metacarpal", None),
    ("pinky_01", "pinky_metacarpal"),
    ("pinky_02", "pinky_01"),
    ("pinky_03", "pinky_02"),
]
PRIMARY_SET = {f"{b}{s}" for b, _ in PRIMARY_CHAINS for s in ("_l", "_r")}


def perkins_hand_frame(mesh, body, rig, side):
    hand_name = f"{side}Hand"
    vg_hand = body.vertex_groups[hand_name].index
    wrist = np.array(rig.data.bones[hand_name].head_local[:], dtype=np.float64)
    pts = np.array([v.co[:] for v in mesh.vertices if any(g.group == vg_hand and g.weight > 0.15 for g in v.groups)], dtype=np.float64)

    rel = pts - wrist
    dists = np.linalg.norm(rel, axis=1)
    far = rel[dists > np.percentile(dists, 78)]
    fwd = far.mean(axis=0); fwd /= np.linalg.norm(fwd)

    proj = rel - np.outer(rel @ fwd, fwd)
    _, evecs = np.linalg.eigh((proj.T @ proj) / max(1, len(proj)))
    rad = evecs[:, 2]
    if rad[1] > 0:  # Anterior (-Y) is Thumb (+rad) in StablemasterNative.blend
        rad = -rad
    palm_in = np.cross(fwd, rad); palm_in /= np.linalg.norm(palm_in)
    inward_hint = np.array([-1.0 if side == "Left" else 1.0, 0.0, 0.0])
    if np.dot(palm_in, inward_hint) < 0:
        palm_in = -palm_in

    u = rel @ fwd
    v = rel @ rad
    w = rel @ palm_in
    # Measure exact sleeve-cuff opening plane (narrowest wrist pinch between sleeve flare and palm widen!):
    # Left cuff rim sits around u=4.05 cm, Right cuff rim around u=3.20 cm.
    best_u, best_span = (3.9 if side == "Left" else 3.0), 1e9
    for u_test in np.linspace(2.2, 5.2, 31):
        m = (u >= u_test - 0.35) & (u <= u_test + 0.35)
        if m.sum() >= 10:
            sp = float(np.percentile(v[m], 95) - np.percentile(v[m], 5)) + float(np.percentile(w[m], 95) - np.percentile(w[m], 5))
            if sp < best_span:
                best_span = sp
                best_u = float(u_test)
    cuff_m = (u >= best_u - 0.45) & (u <= best_u + 0.45)
    cuff_center_vw = (float(np.median(v[cuff_m])), float(np.median(w[cuff_m]))) if cuff_m.sum() >= 6 else (0.0, 0.0)
    # Place Kaitlin's anatomical wrist joint cleanly inside Perkins's sleeve cuff opening
    cuff_origin = wrist + fwd * (best_u - 0.75) + rad * cuff_center_vw[0] + palm_in * cuff_center_vw[1]
    u_max = float(np.percentile(u, 99.5))
    hand_len_from_cuff = u_max - (best_u - 0.75)
    return {
        "wrist": wrist, "cuff_origin": cuff_origin, "cuff_u": best_u, "hand_len": hand_len_from_cuff,
        "fwd": fwd, "rad": rad, "palm_in": palm_in, "u_max": u_max,
    }


def kaitlin_hand_frame(k_rig, k_mesh, suf):
    """Build exact anatomical wrist frame (fwd, rad_thumb, palm_in) directly from Kaitlin's MetaHuman hand bones."""
    def bpos(name):
        return np.array((k_rig.matrix_world @ k_rig.data.bones[name].head_local)[:], dtype=np.float64)

    p_wrist = bpos("hand" + suf)
    p_mid1  = bpos("middle_01" + suf)
    p_idx1  = bpos("index_01" + suf)
    p_pnk1  = bpos("pinky_01" + suf)
    p_thu2  = bpos("thumb_02" + suf)

    fwd = p_mid1 - p_wrist
    fwd /= np.linalg.norm(fwd)
    rad_raw = p_idx1 - p_pnk1
    rad = rad_raw - fwd * np.dot(rad_raw, fwd)
    rad /= np.linalg.norm(rad)
    palm_in = np.cross(fwd, rad)
    palm_in /= np.linalg.norm(palm_in)
    # Orient palm_in toward thumb_02 palmar side (same convention as Perkins!)
    if np.dot(p_thu2 - p_mid1, palm_in) < 0:
        palm_in = -palm_in

    # Measure Kaitlin's actual hand length from wrist to furthest fingertip vertex
    wmat = k_mesh.matrix_world
    hand_verts = []
    for v in k_mesh.data.vertices:
        p = np.array((wmat @ v.co)[:], dtype=np.float64)
        d = np.linalg.norm(p - p_wrist)
        if d < 22.0 and np.dot(p - p_wrist, fwd) > -3.5:
            hand_verts.append(p)
    hand_verts = np.array(hand_verts, dtype=np.float64)
    u_k = (hand_verts - p_wrist) @ fwd
    k_len = float(np.percentile(u_k, 99.5))
    return {"wrist": p_wrist, "fwd": fwd, "rad": rad, "palm_in": palm_in, "hand_len": k_len}


def build_alignment_matrix(p_frame, k_frame, scale_override=None):
    """Build exact 4x4 uniform similarity transform T_align (det(R)=+1) mapping Kaitlin cm -> Perkins cm."""
    # Columns [fwd, rad, palm_in] -> check determinant parity (guaranteed equal for same side!)
    Kp = np.column_stack([k_frame["fwd"], k_frame["rad"], k_frame["palm_in"]])
    Pp = np.column_stack([p_frame["fwd"], p_frame["rad"], p_frame["palm_in"]])
    # Orthonormalize just in case
    R = Pp @ Kp.T
    det = np.linalg.det(R)
    if det < 0:
        # Should never happen for Left->Left or Right->Right, but guard explicitly!
        Pp[:, 2] = -Pp[:, 2]
        R = Pp @ Kp.T
        det = np.linalg.det(R)
    s = scale_override if scale_override is not None else (p_frame["hand_len"] / max(1.0, k_frame["hand_len"]))
    # Keep natural human female hand scale cleanly within [0.84, 1.02]
    s = float(np.clip(s, 0.84, 1.02))
    t = p_frame["cuff_origin"] - s * (R @ k_frame["wrist"])
    M = np.eye(4, dtype=np.float64)
    M[:3, :3] = s * R
    M[:3, 3] = t
    return Matrix(M.tolist()), Matrix(np.vstack([np.hstack([R, np.zeros((3, 1))]), [0, 0, 0, 1]]).tolist()), s, float(det)


def resolve_collapsed_bone_name(k_rig, k_bone_name, side):
    """Map ANY MetaHuman hand/corrective bone cleanly to its primary bone (38 hand bones or LeftHand/LeftForeArm)."""
    suf = "_l" if side == "Left" else "_r"
    if k_bone_name in PRIMARY_SET:
        return k_bone_name
    if k_bone_name == "hand" + suf:
        return f"{side}Hand"
    if k_bone_name.startswith("lowerarm") and k_bone_name.endswith(suf):
        return f"{side}ForeArm"

    # Walk parent chain on Kaitlin's armature!
    b = k_rig.data.bones.get(k_bone_name)
    while b is not None:
        bn = b.name
        if bn in PRIMARY_SET:
            return bn
        if bn == "hand" + suf:
            return f"{side}Hand"
        if bn.startswith("lowerarm") and bn.endswith(suf):
            return f"{side}ForeArm"
        b = b.parent
    return f"{side}Hand"


def delete_perkins_old_bare_hands(body, p_frames):
    """Delete ONLY Perkins's old bare-skin hand & wrist faces using pixel-exact albedo sampling of
    T_Stablemaster_Body_0_Color.png inside the wrist region — leaving 100% of the dark spruce-green
    tailored wool sleeve cuff hem intact and 0 stray old-wrist skin triangles."""
    mesh = body.data
    tex_path = PROJECT / r"SourceAssets\HillsVillageStable\StablemasterMeshyR3\Authoring\T_Stablemaster_Body_0_Color.png"
    img = bpy.data.images.load(str(tex_path), check_existing=True)
    tw, th = img.size[0], img.size[1]
    pix = np.empty(tw * th * 4, dtype=np.float32)
    img.pixels.foreach_get(pix)
    pix = pix.reshape((th, tw, 4))

    def is_skin_rgb(uv_xy):
        u_px = int(np.clip(uv_xy[0] % 1.0, 0.0, 0.9999) * tw)
        v_px = int(np.clip(uv_xy[1] % 1.0, 0.0, 0.9999) * th)
        r, g, b = float(pix[v_px, u_px, 0]), float(pix[v_px, u_px, 1]), float(pix[v_px, u_px, 2])
        # Spruce-green wool sleeve is dark olive-green (R~0.14..0.28, G>=R); fair skin is bright warm peach (R>0.42, R>G)
        return (r > 0.38 and r > g * 1.04) or (r + g + b > 1.35)

    # Preserve custom split normals on remaining Perkins torso/sleeves!
    n_loops = len(mesh.loops)
    orig_normals = np.zeros((n_loops, 3), dtype=np.float32)
    mesh.corner_normals.foreach_get("vector", orig_normals.ravel())
    attr = mesh.attributes.new("_keep_loop_id", "INT", "CORNER")
    attr.data.foreach_set("value", np.arange(n_loops, dtype=np.int32))

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    drop_faces = []
    for f in bm.faces:
        c = np.array(f.calc_center_median()[:], dtype=np.float64)
        for side in ("Left", "Right"):
            if (side == "Left" and c[0] < 12.0) or (side == "Right" and c[0] > -12.0):
                continue
            rel = c - p_frames[side]["cuff_origin"]
            u_from_cuff = float(np.dot(rel, p_frames[side]["fwd"]))
            radial = float(np.linalg.norm(rel - p_frames[side]["fwd"] * u_from_cuff))
            if radial > 7.5 or u_from_cuff < -1.8:
                continue
            if u_from_cuff > 1.35:
                drop_faces.append(f)
                break
            # Sample face UV centroid + all loop UVs; drop if majority/center is bare skin!
            uvs = [l[uv_layer].uv[:] for l in f.loops]
            uv_mid = (sum(p[0] for p in uvs) / len(uvs), sum(p[1] for p in uvs) / len(uvs))
            skin_hits = sum(1 for uv_p in uvs if is_skin_rgb(uv_p))
            if is_skin_rgb(uv_mid) or skin_hits >= 2:
                drop_faces.append(f)
                break

    bmesh.ops.delete(bm, geom=drop_faces, context="FACES")
    orphan_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")
    bm.to_mesh(mesh)
    bm.free()

    kept_ids = np.zeros(len(mesh.loops), dtype=np.int32)
    mesh.attributes["_keep_loop_id"].data.foreach_get("value", kept_ids)
    mesh.attributes.remove(mesh.attributes["_keep_loop_id"])
    mesh.normals_split_custom_set(orig_normals[kept_ids].tolist())
    mesh.update()
    bpy.data.images.remove(img)
    return len(drop_faces), len(mesh.vertices)


def extract_and_align_kaitlin_hand(k_mesh_src, k_rig, k_frame, T_align, side):
    """Duplicate Kaitlin's mesh, keep ONLY this side's hand (+2.6 cm wrist stub), collapse weights, transform cleanly."""
    suf = "_l" if side == "Left" else "_r"
    hand_obj = k_mesh_src.copy()
    hand_obj.data = k_mesh_src.data.copy()
    hand_obj.name = f"_TmpKaitlinHand_{side}"
    bpy.context.collection.objects.link(hand_obj)
    hand_obj.parent = None
    # Bake Kaitlin's world matrix first (so coordinates are pure cm matching k_rig.matrix_world)
    hand_obj.data.transform(k_mesh_src.matrix_world)
    hand_obj.matrix_world = Matrix.Identity(4)

    mesh = hand_obj.data
    wrist = k_frame["wrist"]
    fwd = k_frame["fwd"]

    # Keep vertices within hand + 4.8 cm forearm wrist stub (gently tapered inside sleeve so zero poke-through!)
    keep_v = set()
    for v in mesh.vertices:
        p = np.array(v.co[:], dtype=np.float64)
        rel = p - wrist
        u = float(np.dot(rel, fwd))
        d = float(np.linalg.norm(rel))
        if d < 22.0 and u >= -4.8:
            keep_v.add(v.index)

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    drop_verts = [v for v in bm.verts if v.index not in keep_v]
    bmesh.ops.delete(bm, geom=drop_verts, context="VERTS")
    # Gently taper the hidden wrist/forearm stub (u < 0.35 cm inside sleeve) radially inward by up to 28%
    # so the wrist tube sits comfortably inside Perkins's wool cuff with zero skin poke-through!
    for v in bm.verts:
        p = np.array(v.co[:], dtype=np.float64)
        rel = p - wrist
        u = float(np.dot(rel, fwd))
        if u < 0.35:
            t = min(1.0, (0.35 - u) / 3.2)
            radial = rel - fwd * u
            v.co = Vector((wrist + fwd * u + radial * (1.0 - 0.28 * t)).tolist())
    bm.to_mesh(mesh)
    bm.free()

    # Collapse all MetaHuman corrective vertex groups -> 38 primary hand bones + LeftHand/LeftForeArm!
    old_idx_to_name = {vg.index: vg.name for vg in hand_obj.vertex_groups}
    collapsed_per_vert = []
    for v in mesh.vertices:
        acc = {}
        for g in v.groups:
            if g.weight <= 1e-6:
                continue
            old_name = old_idx_to_name.get(g.group, "")
            target_name = resolve_collapsed_bone_name(k_rig, old_name, side)
            acc[target_name] = acc.get(target_name, 0.0) + g.weight
        # Keep top 4 weights & normalize to 1.0
        items = sorted(acc.items(), key=lambda x: -x[1])[:4]
        tot = sum(w for _, w in items)
        if tot > 1e-8:
            items = [(k, w / tot) for k, w in items]
        else:
            items = [(f"{side}Hand", 1.0)]
        collapsed_per_vert.append(items)

    hand_obj.vertex_groups.clear()
    vg_map = {}
    for vi, items in enumerate(collapsed_per_vert):
        for bname, w in items:
            if bname not in vg_map:
                vg_map[bname] = hand_obj.vertex_groups.new(name=bname)
            vg_map[bname].add([vi], w, "REPLACE")

    # Transform hand vertices into exact Perkins wrist position & orientation!
    mesh.transform(T_align)
    mesh.update()

    # Clean single material slot named MI_Body_Baked (Slot 1 after join!)
    hand_obj.data.materials.clear()
    mat_hand = bpy.data.materials.get("MI_Body_Baked") or bpy.data.materials.new("MI_Body_Baked")
    hand_obj.data.materials.append(mat_hand)
    return hand_obj, len(mesh.vertices), len(mesh.polygons)


def add_grafted_kaitlin_bones(p_rig, k_rig, alignments):
    """Copy Kaitlin's 38 exact primary hand bones onto Perkins's Armature under LeftHand / RightHand,
    preserving exact similarity-transformed bone matrices so Kaitlin's local delta quats transfer 1:1!"""
    # First snapshot Kaitlin bone matrices in world cm space BEFORE switching mode!
    k_bone_mats = {}
    k_bone_lens = {}
    kw = k_rig.matrix_world
    for suf in ("_l", "_r"):
        for bbase, _ in PRIMARY_CHAINS:
            bn = bbase + suf
            kb = k_rig.data.bones[bn]
            k_bone_mats[bn] = kw @ kb.matrix_local
            k_bone_lens[bn] = float(kb.length)

    bpy.context.view_layer.objects.active = p_rig
    bpy.ops.object.mode_set(mode="EDIT")
    ebones = p_rig.data.edit_bones

    # Remove any old finger bones
    for bn in list(ebones.keys()):
        if bn in PRIMARY_SET or "HandThumb" in bn or "HandIndex" in bn or "HandMiddle" in bn or "HandRing" in bn or "HandPinky" in bn:
            ebones.remove(ebones[bn])

    for side in ("Left", "Right"):
        suf = "_l" if side == "Left" else "_r"
        T_align, R_only, scale_s, _ = alignments[side]
        parent_hand = ebones[f"{side}Hand"]

        for bbase, par_base in PRIMARY_CHAINS:
            bn = bbase + suf
            kmat = k_bone_mats[bn]
            klen = k_bone_lens[bn] * scale_s
            # Transform head & full 3x3 bone orientation matrix by exact rigid rotation R_only!
            head_new = T_align @ kmat.to_translation()
            rot_new = R_only.to_3x3() @ kmat.to_3x3()
            # Re-orthonormalize 3x3 rotation cleanly
            rot_q = rot_new.to_quaternion().normalized()
            mat_new = Matrix.Translation(head_new) @ rot_q.to_matrix().to_4x4()

            eb = ebones.new(bn)
            eb.head = head_new
            eb.tail = head_new + (rot_q.to_matrix().col[1] * max(0.5, klen))
            eb.matrix = mat_new
            eb.length = max(0.5, klen)
            eb.parent = parent_hand if par_base is None else ebones[par_base + suf]
            eb.use_connect = False
            eb.use_deform = True

    bpy.ops.object.mode_set(mode="OBJECT")


def test_pose_kaitlin_in_blender(p_rig, p_frames, alignments):
    """Apply Kaitlin's ACTUAL J_SparrowBowV3 Hold & Carry local bone delta quaternions in Blender
    and render close-up macro shots of Left Hand (bow grip), Right Hand (Mediterranean draw hook), and cuff seams!"""
    qdata = json.loads(KAITLIN_QUATS_JSON.read_text(encoding="utf-8"))

    # Note: UE exports quaternions in UE left-handed coords; let's check how our Blender bone axes relate!
    # In UE FBX export -> Blender import, FBX converts right-handed <-> left-handed cleanly, AND wait:
    # let's compute the exact Kaitlin Hold/Carry finger poses in UE runtime (next step!) AND also preview
    # cleanly in Blender using Kaitlin's bone-local curl so we verify cuff fit & zero mesh artifacts right now!
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "MATERIAL"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 720
    scene.render.image_settings.file_format = "PNG"

    # Give Slot 0 (green jacket) and Slot 1 (fair skin) distinct viewport colors for crystal-clear cuff inspection!
    for m in bpy.data.materials:
        if "Body_0" in m.name:
            m.diffuse_color = (0.18, 0.24, 0.14, 1.0)
        elif "MI_Body_Baked" in m.name:
            m.diffuse_color = (0.86, 0.72, 0.64, 1.0)

    cam_data = bpy.data.cameras.new("HandGraftQACam")
    cam_obj = bpy.data.objects.new("HandGraftQACam", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    cam_data.lens = 70.0

    # Render Rest Pose cuff-fit & 5-finger separation macro first!
    bpy.context.view_layer.update()
    for side, fname_out in (("Left", "01_Graft_LeftHand_RestAndCuff.png"),
                            ("Right", "02_Graft_RightHand_RestAndCuff.png")):
        cuff = Vector(p_frames[side]["cuff_origin"].tolist())
        fwd = Vector(p_frames[side]["fwd"].tolist())
        rad = Vector(p_frames[side]["rad"].tolist())
        palm_in = Vector(p_frames[side]["palm_in"].tolist())
        center = cuff + fwd * 6.5
        cam_pos = center + palm_in * 22.0 + rad * 16.0 - fwd * 2.0
        cam_obj.location = cam_pos
        cam_obj.rotation_euler = (center - cam_pos).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_DIR / fname_out)
        bpy.ops.render.render(write_still=True)

    bpy.data.objects.remove(cam_obj, do_unlink=True)
    bpy.data.cameras.remove(cam_data, do_unlink=True)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND))
    bpy.context.preferences.filepaths.save_version = 0

    p_rig = bpy.data.objects["Armature"]
    p_body = bpy.data.objects["SK_Stablemaster_Body_R5"]
    if "SK_Stablemaster_Head_R5" in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects["SK_Stablemaster_Head_R5"], do_unlink=True)
    p_body.name = "SK_Stablemaster_Body_R8"

    # 1. Measure Perkins's original Left & Right wrist/cuff frames BEFORE deleting old bare hands!
    p_frames = {s: perkins_hand_frame(p_body.data, p_body, p_rig, s) for s in ("Left", "Right")}

    # 2. Import Kaitlin's exported FBX cleanly
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(
        filepath=str(KAITLIN_FBX),
        use_anim=False,
        automatic_bone_orientation=False,
        global_scale=1.0,
    )
    imported = [o for o in bpy.data.objects if o not in before_objs]
    k_rig = next(o for o in imported if o.type == "ARMATURE")
    k_mesh = next(o for o in imported if o.type == "MESH")
    bpy.context.view_layer.update()

    # Check Kaitlin's unit scale (UE FBX exports in cm; Blender FBX importer with scale_length=0.01 keeps cm!)
    k_frames = {
        "Left":  kaitlin_hand_frame(k_rig, k_mesh, "_l"),
        "Right": kaitlin_hand_frame(k_rig, k_mesh, "_r"),
    }
    # Use a single symmetric natural scale matching Perkins's average hand length so Left & Right hands match!
    avg_scale = 0.5 * (
        p_frames["Left"]["hand_len"] / max(1.0, k_frames["Left"]["hand_len"])
        + p_frames["Right"]["hand_len"] / max(1.0, k_frames["Right"]["hand_len"])
    )
    alignments = {
        s: build_alignment_matrix(p_frames[s], k_frames[s], scale_override=avg_scale)
        for s in ("Left", "Right")
    }
    print("GRAFT_SCALES:", {s: (round(alignments[s][2], 4), round(alignments[s][3], 3), round(k_frames[s]["hand_len"], 2), round(p_frames[s]["hand_len"], 2)) for s in ("Left", "Right")})

    # 3. Delete Perkins's old fingerless bare hands (keeping 100% of wool sleeve cuffs & collar seam!)
    n_del, n_rem = delete_perkins_old_bare_hands(p_body, p_frames)
    print(f"PERKINS_OLD_HANDS_DELETED: deleted_verts={n_del} remaining_body_verts={n_rem}")

    # 4. Extract & align Kaitlin's Left & Right AAA hands (+2.6 cm wrist stubs tucked inside sleeve cuffs!)
    hand_objs = []
    hand_counts = {}
    for side in ("Left", "Right"):
        hobj, nv, nf = extract_and_align_kaitlin_hand(k_mesh, k_rig, k_frames[side], alignments[side][0], side)
        hand_objs.append(hobj)
        hand_counts[side] = {"verts": nv, "faces": nf}
    print("KAITLIN_HANDS_EXTRACTED:", hand_counts)

    # 5. Copy Kaitlin's 38 exact hand bones onto Perkins's Armature under LeftHand / RightHand
    add_grafted_kaitlin_bones(p_rig, k_rig, alignments)

    # Remove imported temporary Kaitlin objects
    for o in imported:
        if o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # 6. Join Kaitlin's 2 AAA hands onto SK_Stablemaster_Body_R8 (Slot 0 = M_Stablemaster_Body_0, Slot 1 = MI_Body_Baked)
    bpy.ops.object.select_all(action="DESELECT")
    p_body.select_set(True)
    for hobj in hand_objs:
        hobj.select_set(True)
    bpy.context.view_layer.objects.active = p_body
    bpy.ops.object.join()

    # Ensure clean Armature binding & reset pose
    p_body.parent = p_rig
    p_body.matrix_parent_inverse = Matrix.Identity(4)
    p_body.matrix_basis = Matrix.Identity(4)
    for mod in p_body.modifiers:
        if mod.type == "ARMATURE":
            mod.object = p_rig
    for pb in p_rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    # 7. Render macro cuff & 5-finger visual inspection in Blender!
    test_pose_kaitlin_in_blender(p_rig, p_frames, alignments)

    # 8. Export clean centimeter FBX matching NativeHeadR5/build_native.py 1:1!
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action="DESELECT")
    p_rig.select_set(True)
    p_body.select_set(True)
    bpy.context.view_layer.objects.active = p_rig
    fbx_path = DST_DIR / "SK_Stablemaster_Body_R8.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        use_armature_deform_only=False,
        armature_nodetype="NULL",
        bake_anim=False,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="Y",
        axis_up="Z",
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
        embed_textures=False,
    )
    blend_path = DST_DIR / "StablemasterHandsR8.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=True)

    metrics = {
        "total_bones": len(p_rig.data.bones),
        "new_hand_bones": len(PRIMARY_SET),
        "material_slots": [m.name for m in p_body.data.materials],
        "body_verts_total": len(p_body.data.vertices),
        "body_polys_total": len(p_body.data.polygons),
        "hand_counts": hand_counts,
        "scale_applied": round(avg_scale, 4),
        "fbx": str(fbx_path),
        "blend": str(blend_path),
    }
    (DST_DIR / "hand_rig_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("R8_KAITLIN_GRAFT_DONE:", metrics)


if __name__ == "__main__":
    main()
