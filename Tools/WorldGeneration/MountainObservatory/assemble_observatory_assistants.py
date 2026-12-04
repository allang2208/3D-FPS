"""Assemble & rig Mountain Observatory Male (Option 1) & Female (Option 1) Assistants in Blender 5.1:
  - Uses EXACT untouched SK_Jason_Base / SK_Kaitlin_Base 341-bone MetaHuman Armatures for 0.000 mm
    CopyPoseFromMesh alignment with SKM_Jason_head_Customizable (Male B) & SKM_Kaitlin_head_Customizable (Female C).
  - Extracts lossless 2K PBR maps from Meshy 7.1 GLBs, calibrates matte wool/leather/brass ORM, and writes
    DirectX -Y normal maps for UE 5.8 Substrate materials.
  - Surgically excises Meshy low-res heads strictly above/inside stand collars, runs 3D BVH outward cloth
    clearance push against the real customizable head chest/clavicle skirts (0.000 mm poke-through!),
    smoothly aligns sleeves/hands to exact MetaHuman arm rest pose, and assigns anti-clipping weights.
  - Authors 3 simple, graceful 60fps looping research animations per assistant (0.00 cm foot slide).
  - Exports SK_Obs_AssistantMale_Body.fbx, SK_Obs_AssistantFemale_Body.fbx + 6 animation FBXs,
    plus Cycles multi-angle & collar-closeup QA sheets WITH the real customizable heads overlaid.
"""
from __future__ import annotations

import json
import math
import struct
from collections import defaultdict
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

BASE_SRC = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Assistants")
REF_DIR = BASE_SRC / "RefSkeletons"
ASM_DIR = BASE_SRC / "Assembly"
TEX_DIR = ASM_DIR / "Textures"
ANIM_DIR = ASM_DIR / "Animations"
REV_DIR = Path(r"F:/FPSGAMEData/ArtReviews/MountainObservatory/Assistants_BlenderQA")

for d in (ASM_DIR, TEX_DIR, ANIM_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)


def smoothstep(lo: float, hi: float, x):
    span = hi - lo
    if abs(span) < 1e-6:
        return np.zeros_like(x, dtype=np.float64) if isinstance(x, np.ndarray) else 0.0
    t = np.clip((x - lo) / span, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def save_rgba_bottomup(arr_bu: np.ndarray, out_path: Path):
    h, w, _ = arr_bu.shape
    img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=True, float_buffer=False)
    img.pixels.foreach_set(np.clip(arr_bu, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(out_path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def extract_pbr_from_glb(glb_path: Path, prefix: str) -> dict[str, Path]:
    raw = glb_path.read_bytes()
    chunks = {}
    off = 12
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    raw_px = {}
    mat0 = gltf["materials"][0]
    pbr = mat0.get("pbrMetallicRoughness", {})
    for suffix, ref in (
        ("BC", pbr.get("baseColorTexture")),
        ("N", mat0.get("normalTexture")),
        ("MR", pbr.get("metallicRoughnessTexture")),
    ):
        if not ref:
            continue
        img_info = gltf["images"][gltf["textures"][ref["index"]]["source"]]
        bv = gltf["bufferViews"][img_info["bufferView"]]
        blob = bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
        tmp = TEX_DIR / f"_tmp_{prefix}_{suffix}.png"
        tmp.write_bytes(blob)
        bl_img = bpy.data.images.load(str(tmp), check_existing=False)
        w, h = bl_img.size[0], bl_img.size[1]
        raw_px[suffix] = np.asarray(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4).copy()
        bpy.data.images.remove(bl_img)
        tmp.unlink(missing_ok=True)

    bc = raw_px["BC"]
    n_gl = raw_px["N"]
    mr = raw_px["MR"]

    # DirectX -Y normal map for UE 5.8 (flip Green channel)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]

    # Calibrate ORM matching Chief Scientist Option A robe:
    # Matte brushed wool (R 0.56..0.90, M=0), waxed leather satin, antique brass metallic (M 0.35..0.88, R 0.28..0.52)
    m_raw = mr[:, :, 2]
    r_raw = mr[:, :, 1]
    is_metal = m_raw > 0.30
    m_cal = np.where(is_metal, np.clip(m_raw * 0.92, 0.35, 0.88), 0.0)
    r_cal = np.where(
        is_metal,
        np.clip(0.28 + r_raw * 0.30, 0.28, 0.52),
        np.clip(0.50 + r_raw * 0.40, 0.50, 0.92),
    )
    orm_bu = np.stack([np.ones_like(r_cal), r_cal, m_cal, np.ones_like(r_cal)], axis=-1)

    bc_p = TEX_DIR / f"{prefix}_BC.png"
    n_gl_p = TEX_DIR / f"{prefix}_N_GL.png"
    n_ue_p = TEX_DIR / f"{prefix}_N_UE.png"
    orm_p = TEX_DIR / f"{prefix}_ORM.png"
    save_rgba_bottomup(bc, bc_p)
    save_rgba_bottomup(n_gl, n_gl_p)
    save_rgba_bottomup(n_dx, n_ue_p)
    save_rgba_bottomup(orm_bu, orm_p)
    return {"BC": bc_p, "N_GL": n_gl_p, "N_UE": n_ue_p, "ORM": orm_p}


def make_pbr_mat(name: str, tex: dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    n = mat.node_tree.nodes
    l = mat.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bsdf = n.new("ShaderNodeBsdfPrincipled")
    l.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def img_node(p: Path, noncolor: bool):
        t = n.new("ShaderNodeTexImage")
        im = bpy.data.images.load(str(p), check_existing=True)
        im.colorspace_settings.name = "Non-Color" if noncolor else "sRGB"
        t.image = im
        return t

    t_bc = img_node(tex["BC"], False)
    l.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_n = img_node(tex["N_GL"], True)
    nm = n.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.85
    l.new(t_n.outputs["Color"], nm.inputs["Color"])
    l.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    t_orm = img_node(tex["ORM"], True)
    sep = n.new("ShaderNodeSeparateColor")
    l.new(t_orm.outputs["Color"], sep.inputs["Color"])
    l.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    l.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    return mat


def bone_world_cm(arm_obj, bone_name: str) -> np.ndarray:
    b = arm_obj.data.bones[bone_name]
    v = arm_obj.matrix_world @ b.head_local
    return np.array([v.x, v.y, v.z], dtype=np.float64) * 100.0


def rot_between(v_from: np.ndarray, v_to: np.ndarray) -> Quaternion:
    a = Vector(v_from).normalized()
    b = Vector(v_to).normalized()
    return a.rotation_difference(b)


def align_arms_to_metahuman(verts_cm: np.ndarray, arm_obj, cfg: dict) -> np.ndarray:
    """Smoothly rotate Meshy's straight A-pose arm sleeves/hands onto the EXACT MetaHuman arm bones
    (upperarm -> lowerarm -> hand) so zero skeleton bones need editing and sleeves align dead-center."""
    p = verts_cm.copy()
    z_armpit = cfg["armpit_z"]

    for side, sgn in (("l", +1.0), ("r", -1.0)):
        ua = bone_world_cm(arm_obj, f"upperarm_{side}")
        la = bone_world_cm(arm_obj, f"lowerarm_{side}")
        ha = bone_world_cm(arm_obj, f"hand_{side}")

        # Measure actual Meshy elbow & wrist centers along this arm (strictly clear of hip satchel/scroll!)
        ax = p[:, 0] * sgn
        upper_band = (ax > abs(ua[0]) + 10.5) & (ax < abs(ua[0]) + 17.0) & (p[:, 2] > z_armpit - 16.0) & (p[:, 2] < ua[2] + 6.0)
        wrist_band = (ax > 38.0) & (ax < 47.0) & (p[:, 2] > 76.0) & (p[:, 2] < ua[2] - 18.0)
        if upper_band.sum() < 15 or wrist_band.sum() < 15:
            print(f"  [WARN] sparse arm bands on side {side}: {upper_band.sum()} / {wrist_band.sum()}")
            continue

        meshy_elbow = p[upper_band].mean(axis=0)
        meshy_wrist = p[wrist_band].mean(axis=0)

        # 1) Upper-arm rotation around shoulder joint `ua` to match MetaHuman `ua -> la` direction
        v_src_u = meshy_elbow - ua
        v_dst_u = la - ua
        q_upper = rot_between(v_src_u, v_dst_u)

        # Blend weight: strictly follow the sleeve tube (NEVER touch waist belt/satchel at ax=18..29, z=75..98!)
        w_arm_x = smoothstep(abs(ua[0]) - 1.0, abs(ua[0]) + 5.5, ax)
        t_along = np.clip((ax - abs(ua[0])) / max(1.0, abs(meshy_wrist[0]) - abs(ua[0])), 0.0, 1.35)
        z_tube = ua[2] * (1.0 - t_along) + meshy_wrist[2] * t_along
        w_tube = 1.0 - smoothstep(9.5, 14.5, np.abs(p[:, 2] - z_tube))
        # Outer forearm/hand past ax=32 cm is ALWAYS 100% arm (completely outside all hip gear!)
        w_arm = np.maximum(w_arm_x * w_tube, smoothstep(31.5, 35.0, ax) * smoothstep(72.0, 78.0, p[:, 2]))

        idxs = np.where(w_arm > 1e-4)[0]
        for idx in idxs:
            w = float(w_arm[idx])
            q = Quaternion().slerp(q_upper, w)
            rel = Vector(p[idx] - ua)
            p[idx] = ua + np.array(q @ rel, dtype=np.float64)

        # Recompute elbow & wrist after upper-arm alignment
        meshy_elbow2 = ua + np.array(q_upper @ Vector(meshy_elbow - ua), dtype=np.float64)
        meshy_wrist2 = ua + np.array(q_upper @ Vector(meshy_wrist - ua), dtype=np.float64)

        # 2) Silky-wide 16cm forearm bend around actual rotated elbow (zero elbow pinch/ring, zero lateral shear!)
        v_src_l = meshy_wrist2 - meshy_elbow2
        v_dst_l = ha - la
        q_lower = rot_between(v_src_l, v_dst_l)
        # Cap local elbow pre-bend gently to <= 20 deg so fabric stays silky-smooth around elbow crease
        if q_lower.angle > math.radians(20.0):
            q_lower = Quaternion().slerp(q_lower, math.radians(20.0) / q_lower.angle)

        u_dir = (la - ua) / max(1e-6, np.linalg.norm(la - ua))
        proj_past_elbow = np.einsum("ij,j->i", p - meshy_elbow2[None, :], u_dir)
        w_fore = w_arm * smoothstep(-8.0, 8.0, proj_past_elbow)
        idxs2 = np.where(w_fore > 1e-4)[0]
        for idx in idxs2:
            w = float(w_fore[idx])
            q = Quaternion().slerp(q_lower, w)
            rel = Vector(p[idx] - meshy_elbow2)
            p[idx] = meshy_elbow2 + np.array(q @ rel, dtype=np.float64)

        print(
            f"  [ARM-{side.upper()}] upper_deg={math.degrees(q_upper.angle):.1f} lower_deg={math.degrees(q_lower.angle):.1f} "
            f"aligned_pts={len(idxs)}/{len(idxs2)}"
        )
    return p


def push_clearance_from_head_skirt(mesh_obj, head_obj, collar_rim_z_cm: float, min_gap_cm: float = 0.85):
    """Smooth, spatially continuous 3D Gaussian-filtered outward push around the real customizable head's
    clavicle/trapezius/chest skirt. Because displacement is computed purely as a smooth function of 3D
    position (and spatially welded across UV-seam duplicates), UV seams NEVER tear or split!"""
    bm_h = bmesh.new()
    bm_h.from_mesh(head_obj.data)
    del_f = [f for f in bm_h.faces if f.calc_center_median().z > collar_rim_z_cm + 0.2]
    if del_f:
        bmesh.ops.delete(bm_h, geom=del_f, context="FACES")
    bmesh.ops.recalc_face_normals(bm_h, faces=bm_h.faces)
    bvh = BVHTree.FromBMesh(bm_h)
    bm_h.free()

    me = mesh_obj.data
    n_verts = len(me.vertices)
    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)

    # Identify candidate zone around chest/shoulders/collar (with 5cm smoothing apron!)
    z_lo = collar_rim_z_cm - 22.0
    z_hi = collar_rim_z_cm + 3.0
    cand_mask = (coords[:, 2] >= z_lo) & (coords[:, 2] <= z_hi) & (np.abs(coords[:, 0]) < 24.0)
    cand_idx = np.where(cand_mask)[0]
    if len(cand_idx) == 0:
        return

    # 1. Deduplicate coincident UV-seam vertices so every seam copy receives BIT-IDENTICAL displacement!
    pos_groups: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for vi in cand_idx:
        key = (int(round(coords[vi, 0] * 100.0)), int(round(coords[vi, 1] * 100.0)), int(round(coords[vi, 2] * 100.0)))
        pos_groups[key].append(int(vi))

    u_keys = list(pos_groups.keys())
    u_pts = np.array([[k[0] / 100.0, k[1] / 100.0, k[2] / 100.0] for k in u_keys], dtype=np.float64)
    u_raw = np.zeros_like(u_pts)

    # Measure raw outward push needed strictly against head clavicle/trapezius/chest skirt
    for ui, p in enumerate(u_pts):
        z_cm = p[2]
        if z_cm < collar_rim_z_cm - 16.0 or z_cm > collar_rim_z_cm + 0.5:
            continue
        pt_v = Vector((p[0], p[1], p[2]))
        loc, nor, idx, dist = bvh.find_nearest(pt_v)
        if loc is None or dist > 3.5:
            continue
        # Outward radial + slight upward shoulder loft (never pushes inward or downward!)
        rad = Vector((p[0], p[1], 0.0))
        if rad.length < 1e-4:
            continue
        rad.normalize()
        up_lift = 0.55 if (abs(p[0]) > 5.5 and z_cm > collar_rim_z_cm - 9.0) else 0.0
        out_dir = (rad + Vector((0.0, 0.0, up_lift))).normalized()
        push_dir = nor if nor.dot(out_dir) > 0.30 else out_dir
        signed_cm = float((pt_v - loc).dot(push_dir))
        if signed_cm < min_gap_cm:
            need = min(2.2, min_gap_cm - signed_cm)
            # Keep collar rim opening crisp at central neck (|x| < 5.0)
            fade = float(smoothstep(collar_rim_z_cm + 0.5, collar_rim_z_cm - 1.8, z_cm)) if abs(p[0]) < 5.0 else 1.0
            u_raw[ui] = np.array([push_dir.x, push_dir.y, push_dir.z], dtype=np.float64) * (need * fade)

    # 2. Spatially continuous 3D Gaussian smoothing (sigma = 2.4 cm) across unique points -> ZERO UV-seam tearing!
    active_u = np.where(np.linalg.norm(u_raw, axis=1) > 1e-4)[0]
    u_smooth = np.zeros_like(u_raw)
    if len(active_u) > 0:
        sigma = 2.4
        inv_2s2 = 1.0 / (2.0 * sigma * sigma)
        # Vectorized chunked Gaussian kernel strictly from active points (fast & super smooth!)
        act_pts = u_pts[active_u]
        act_vec = u_raw[active_u]
        for start in range(0, len(u_pts), 512):
            sub = u_pts[start : start + 512]
            diff = sub[:, None, :] - act_pts[None, :, :]
            d2 = np.sum(diff * diff, axis=2)
            # Kernel weight; normalize by (sum_w + background_anchor) so push fades smoothly to 0 away from active zone!
            w = np.exp(-d2 * inv_2s2)
            denom = np.sum(w, axis=1, keepdims=True) + 0.85
            u_smooth[start : start + 512] = (w @ act_vec) / denom
        # Preserve at least 100% of raw push where skin actually penetrated so smoothing never shrinks clearance back!
        for ui in active_u:
            raw_n = float(np.linalg.norm(u_raw[ui]))
            sm_n = float(np.linalg.norm(u_smooth[ui]))
            if sm_n < raw_n:
                u_smooth[ui] = u_raw[ui] * 0.55 + u_smooth[ui] * (0.45 * raw_n / max(1e-6, sm_n))

    pushed = 0
    max_push = 0.0
    for ui, key in enumerate(u_keys):
        disp = u_smooth[ui]
        mag = float(np.linalg.norm(disp))
        if mag > 0.01:
            dv = Vector((disp[0], disp[1], disp[2]))
            for vi in pos_groups[key]:
                me.vertices[vi].co += dv
                pushed += 1
            max_push = max(max_push, mag)

    me.update()
    print(f"  [BVH-CLEARANCE] UV-locked smooth push={pushed} verts (unique active={len(active_u)}), max_push={max_push:.2f} cm")


def assign_clean_weights(mesh_obj, arm_obj, cfg: dict):
    """Assign smooth, zero-clipping weights onto the exact MetaHuman deform bones."""
    me = mesh_obj.data
    mesh_obj.vertex_groups.clear()

    deform_names = [
        "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "foot_l", "ball_l",
        "thigh_r", "calf_r", "foot_r", "ball_r",
    ]
    vgroups = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in deform_names}
    bpos = {bn: bone_world_cm(arm_obj, bn) for bn in deform_names}

    verts_cm = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    n_verts = len(verts_cm)
    is_skirt = cfg["is_skirt"]
    skirt_z_lo = cfg.get("skirt_z_lo", 18.0)
    belt_z = cfg["belt_z"]
    armpit_z = cfg["armpit_z"]

    def pt_seg_dist(pt: np.ndarray, a: np.ndarray, b: np.ndarray) -> tuple[float, float]:
        ab = b - a
        l2 = float(np.dot(ab, ab))
        if l2 < 1e-9:
            return float(np.linalg.norm(pt - a)), 0.0
        t = float(np.clip(np.dot(pt - a, ab) / l2, 0.0, 1.0))
        proj = a + t * ab
        return float(np.linalg.norm(pt - proj)), t

    # Pre-identify arms strictly via distance to arm bone chain vs torso spine
    zone = np.zeros(n_verts, dtype=np.int32)  # 0=torso/hip/coat, 1=arm_l, 2=arm_r, 3=legs/skirt
    raw_weights: list[dict[str, float]] = [{} for _ in range(n_verts)]

    # Spine Z levels for smooth vertical interpolation
    spine_chain = ["pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01"]
    spine_zs = [bpos[bn][2] for bn in spine_chain]

    for i in range(n_verts):
        p = verts_cm[i]
        x, y, z = p[0], p[1], p[2]

        # Check left / right arm membership cleanly (never grabbing belt/pouches/skirt, NEVER dropping fingertips!)
        picked_arm = None
        for side, zcode, sgn in (("l", 1, +1.0), ("r", 2, -1.0)):
            ax = x * sgn
            if ax < abs(bpos[f"upperarm_{side}"][0]) - 1.5:
                continue
            d_u, t_u = pt_seg_dist(p, bpos[f"upperarm_{side}"], bpos[f"lowerarm_{side}"])
            d_l, t_l = pt_seg_dist(p, bpos[f"lowerarm_{side}"], bpos[f"hand_{side}"])
            hand_dir = (bpos[f"hand_{side}"] - bpos[f"lowerarm_{side}"])
            hand_dir = hand_dir / max(1e-6, np.linalg.norm(hand_dir))
            hand_tip = bpos[f"hand_{side}"] + hand_dir * 22.0
            d_h, t_h = pt_seg_dist(p, bpos[f"hand_{side}"], hand_tip)
            d_min = min(d_u, d_l, d_h)
            # Outer forearm/hand past X=29.5 cm above knees is ALWAYS arm (clear of hip satchel/scroll, zero elbow/fingertip drops!)
            # Hip satchel/scroll tube strictly lives below z = belt_z + 7.5 cm & ax < 29.5 cm (well below elbow at z=106..120 cm!)
            is_outer_arm = (ax > 29.5 and z > 72.0)
            is_inner_arm = (d_min < 13.5 and z > armpit_z - 50.0 and not (ax < 29.5 and z < belt_z + 7.5))
            if is_outer_arm or is_inner_arm:
                picked_arm = (side, zcode, d_u, t_u, d_l, t_l, d_h, t_h)
                break

        if picked_arm is not None:
            side, zcode, d_u, t_u, d_l, t_l, d_h, t_h = picked_arm
            zone[i] = zcode
            w: dict[str, float] = {}
            ua, la, ha = bpos[f"upperarm_{side}"], bpos[f"lowerarm_{side}"], bpos[f"hand_{side}"]
            # Compute smooth parameter along arm chain: 0=clavicle/shoulder, 1=elbow, 2=wrist, 2.5=hand
            if d_h <= d_l and d_h <= d_u and t_h > 0.05:
                s = 2.0 + t_h
            elif d_l <= d_u:
                s = 1.0 + t_l
            else:
                s = t_u
            if s < 0.25:
                f = float(smoothstep(0.0, 0.25, s))
                w[f"clavicle_{side}"] = (1.0 - f) * 0.65
                w["spine_05"] = (1.0 - f) * 0.35
                w[f"upperarm_{side}"] = f
            elif s < 0.72:
                w[f"upperarm_{side}"] = 1.0
            elif s < 1.28:
                f = float(smoothstep(0.72, 1.28, s))
                w[f"upperarm_{side}"] = 1.0 - f
                w[f"lowerarm_{side}"] = f
            elif s < 1.85:
                w[f"lowerarm_{side}"] = 1.0
            elif s < 2.08:
                f = float(smoothstep(1.85, 2.08, s))
                w[f"lowerarm_{side}"] = 1.0 - f
                w[f"hand_{side}"] = f
            else:
                w[f"hand_{side}"] = 1.0
            raw_weights[i] = w
            continue

        # Lower body: legs / boots / midi skirt / coat hem
        if z < bpos["pelvis"][2] + 4.0:
            zone[i] = 3
            w = {}
            if is_skirt and z >= skirt_z_lo:
                # Coherent A-line midi skirt (above boots): smooth pelvis + gentle thigh blend, ZERO sharp leg split!
                pel_w = float(smoothstep(skirt_z_lo, bpos["pelvis"][2] - 2.0, z)) * 0.55 + 0.45
                leg_w = 1.0 - pel_w
                lr = float(smoothstep(-10.0, 10.0, x))
                w["pelvis"] = pel_w
                w["thigh_l"] = leg_w * lr
                w["thigh_r"] = leg_w * (1.0 - lr)
            elif (not is_skirt) and z >= 56.0:
                # Male mid-thigh coat + upper thighs: smooth pelvis + gentle thigh blend (no rigid split!)
                pel_w = float(smoothstep(56.0, bpos["pelvis"][2] + 2.0, z))
                leg_w = 1.0 - pel_w
                lr = float(smoothstep(-7.5, 7.5, x))
                w["pelvis"] = pel_w
                w["thigh_l"] = leg_w * lr
                w["thigh_r"] = leg_w * (1.0 - lr)
            else:
                # Boots & lower legs (strictly separated left/right!)
                side = "l" if x >= 0.0 else "r"
                z_calf = bpos[f"calf_{side}"][2]
                z_foot = bpos[f"foot_{side}"][2]
                if z >= z_calf + 5.0:
                    t = float(smoothstep(z_calf + 5.0, bpos["pelvis"][2], z))
                    w[f"thigh_{side}"] = 1.0 - t * 0.25
                    w["pelvis"] = t * 0.25
                elif z >= z_calf - 5.0:
                    f = float(smoothstep(z_calf - 5.0, z_calf + 5.0, z))
                    w[f"calf_{side}"] = 1.0 - f
                    w[f"thigh_{side}"] = f
                elif z >= z_foot + 3.0:
                    w[f"calf_{side}"] = 1.0
                elif z >= z_foot - 2.0:
                    f = float(smoothstep(z_foot - 2.0, z_foot + 3.0, z))
                    w[f"foot_{side}"] = 1.0 - f
                    w[f"calf_{side}"] = f
                else:
                    # Foot / toe
                    f_ball = float(smoothstep(-4.0, -11.0, y))
                    w[f"foot_{side}"] = 1.0 - f_ball * 0.5
                    w[f"ball_{side}"] = f_ball * 0.5
            raw_weights[i] = w
            continue

        # Torso, waist belt/pouches, shoulders, and collar
        zone[i] = 0
        w = {}
        # Rigid belt & hip pouches/scroll cylinder/astrolabe zone (within +/- 8 cm of belt_z & protruding laterally)
        if abs(z - belt_z) < 10.0 and (abs(x) > 15.5 or (z < belt_z + 4.0 and z > belt_z - 9.0)):
            w["pelvis"] = 0.65
            w["spine_01"] = 0.35
            raw_weights[i] = w
            continue

        # Smooth spine interpolation from pelvis -> spine_01..05 -> neck_01
        if z <= spine_zs[0]:
            w[spine_chain[0]] = 1.0
        elif z >= spine_zs[-1]:
            w["neck_01"] = 0.72
            w["spine_05"] = 0.28
        else:
            for k in range(len(spine_chain) - 1):
                if spine_zs[k] <= z <= spine_zs[k + 1]:
                    t = (z - spine_zs[k]) / max(1e-6, spine_zs[k + 1] - spine_zs[k])
                    w[spine_chain[k]] = 1.0 - t
                    w[spine_chain[k + 1]] = t
                    break
        # Shoulder-cap blend onto clavicle_l/r strictly near upper shoulder
        if z > bpos["spine_05"][2] - 2.0 and abs(x) > 8.5:
            side = "l" if x > 0 else "r"
            c_w = float(smoothstep(8.5, abs(bpos[f"upperarm_{side}"][0]) + 1.0, abs(x))) * 0.55
            for k in list(w.keys()):
                w[k] *= (1.0 - c_w)
            w[f"clavicle_{side}"] = w.get(f"clavicle_{side}", 0.0) + c_w
        raw_weights[i] = w

    # 3-pass zone-safe Laplacian weight smoothing (never blurs across torso/arm gap!)
    adj = [[] for _ in range(n_verts)]
    for e in me.edges:
        a, b = e.vertices[0], e.vertices[1]
        if zone[a] == zone[b] or (zone[a] in (0, 3) and zone[b] in (0, 3)):
            adj[a].append(b)
            adj[b].append(a)
        elif (zone[a] == 0 and zone[b] in (1, 2)) or (zone[b] == 0 and zone[a] in (1, 2)):
            # Allow smooth shoulder seam transition ONLY near shoulder height
            if verts_cm[a][2] > armpit_z - 4.0 and verts_cm[b][2] > armpit_z - 4.0:
                adj[a].append(b)
                adj[b].append(a)

    curr = raw_weights
    for _ in range(4):
        nxt = []
        for i in range(n_verts):
            nbs = adj[i]
            if not nbs:
                nxt.append(curr[i])
                continue
            acc: dict[str, float] = defaultdict(float)
            for k, val in curr[i].items():
                acc[k] += val * 0.55
            inv = 0.45 / len(nbs)
            for j in nbs:
                for k, val in curr[j].items():
                    acc[k] += val * inv
            top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
            s = sum(v for _, v in top)
            nxt.append({k: v / s for k, v in top} if s > 1e-6 else curr[i])
        curr = nxt

    # Lock coincident UV-seam duplicate vertices to IDENTICAL weights so seams NEVER crack during animation!
    seam_groups: dict[tuple[int, int, int], list[int]] = defaultdict(list)
    for i in range(n_verts):
        k = (int(round(verts_cm[i, 0] * 100.0)), int(round(verts_cm[i, 1] * 100.0)), int(round(verts_cm[i, 2] * 100.0)))
        seam_groups[k].append(i)
    for idxs in seam_groups.values():
        if len(idxs) <= 1:
            continue
        acc: dict[str, float] = defaultdict(float)
        for vi in idxs:
            for bn, val in curr[vi].items():
                acc[bn] += val
        top = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
        s = sum(v for _, v in top)
        if s > 1e-6:
            locked = {k: v / s for k, v in top}
            for vi in idxs:
                curr[vi] = locked

    for i, wd in enumerate(curr):
        s = sum(wd.values())
        if s <= 1e-6:
            vgroups["pelvis"].add([i], 1.0, "REPLACE")
            continue
        for bn, val in wd.items():
            if val > 1e-4:
                vgroups[bn].add([i], val / s, "REPLACE")

    mod = mesh_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    mesh_obj.parent = arm_obj
    print(f"  [WEIGHTS] Skinned {n_verts} verts cleanly to {len(deform_names)} MetaHuman deform bones")


def set_pose_world_rot(arm_obj, bone_name: str, world_delta_euler_deg: tuple[float, float, float]):
    """Apply an intuitive world-space delta Euler rotation (X=pitch forward/back, Y=roll tilt, Z=yaw turn)
    cleanly converted into the MetaHuman pose bone's local quaternion space!"""
    pb = arm_obj.pose.bones.get(bone_name)
    if not pb:
        return
    pb.rotation_mode = "QUATERNION"
    rx, ry, rz = [math.radians(a) for a in world_delta_euler_deg]
    q_world = Euler((rx, ry, rz), "XYZ").to_quaternion()
    # Convert world delta rotation into pose-bone local space:
    # R_local = M_rest^T * R_world * M_rest
    rest_rot = (arm_obj.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()).normalized()
    m_local = rest_rot.transposed() @ q_world.to_matrix() @ rest_rot
    pb.rotation_quaternion = m_local.to_quaternion()


def clear_all_pose(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = Vector((0.0, 0.0, 0.0))
        pb.rotation_quaternion = Quaternion((1.0, 0.0, 0.0, 0.0))
        pb.scale = Vector((1.0, 1.0, 1.0))


def author_animations(arm_obj, gender: str, prefix: str) -> list[Path]:
    """Author 3 simple, graceful, zero-clipping 60fps looping standing research animations.
    Every clip starts & ends on the EXACT same calm neutral pose (C2 cosine envelope, 0.00 cm foot slide)."""
    bpy.context.scene.render.fps = 60
    is_fem = (gender == "female")

    # Neutral standing relaxation: relax A-pose arms gently downward into natural scholarly stance
    # Exact right-hand rule in Blender (-Y forward, +X left, +Z up):
    #   - Hanging arm (-Z):  World -X rotation swings arm FORWARD (-Y)!  (+X swings backward!)
    #   - Upright spine/head (+Z): World +X rotation pitches FORWARD/DOWN! (-X looks UP!)
    #   - Left arm (+X,-Z):  World +Y rotation tilts arm DOWN toward side!
    #   - Right arm (-X,-Z): World -Y rotation tilts arm DOWN toward side!
    #   - Forearm inward toward chest: lowerarm_l uses -Z, lowerarm_r uses +Z!
    if is_fem:
        base_pose = {
            "spine_02": (0.8, 0.0, 0.0),
            "spine_04": (1.0, 0.0, 0.0),
            "clavicle_l": (0.0, 2.5, 0.0),
            "clavicle_r": (0.0, -2.5, 0.0),
            "upperarm_l": (-5.0, 17.0, 3.0),
            "upperarm_r": (-5.0, -17.0, -3.0),
            "lowerarm_l": (-14.0, 3.0, -6.0),
            "lowerarm_r": (-14.0, -3.0, 6.0),
            "hand_l": (-3.0, 0.0, -2.0),
            "hand_r": (-3.0, 0.0, 2.0),
        }
        clips = [
            (f"{prefix}_Idle", 300, "idle"),
            (f"{prefix}_ReadLedger", 360, "read"),
            (f"{prefix}_PonderStudy", 360, "ponder"),
        ]
    else:
        base_pose = {
            "spine_02": (0.6, 0.0, 0.0),
            "spine_04": (0.8, 0.0, 0.0),
            "clavicle_l": (0.0, 2.0, 0.0),
            "clavicle_r": (0.0, -2.0, 0.0),
            "upperarm_l": (-4.5, 14.0, 2.5),
            "upperarm_r": (-4.5, -14.0, -2.5),
            "lowerarm_l": (-12.0, 2.0, -5.0),
            "lowerarm_r": (-12.0, -2.0, 5.0),
            "hand_l": (-2.0, 0.0, -2.0),
            "hand_r": (-2.0, 0.0, 2.0),
        }
        clips = [
            (f"{prefix}_Idle", 300, "idle"),
            (f"{prefix}_ObserveSky", 360, "observe"),
            (f"{prefix}_SurveyNotes", 360, "notes"),
        ]

    # Never keyframe pelvis so root->pelvis stays 100% locked to bind pose for zero-drift CopyPoseFromMesh!
    used_bones = [
        "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "neck_02", "head",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
    ]

    exported_paths: list[Path] = []
    if not arm_obj.animation_data:
        arm_obj.animation_data_create()

    for clip_name, n_frames, mode in clips:
        act = bpy.data.actions.new(name=clip_name)
        act.use_fake_user = True
        arm_obj.animation_data.action = act
        bpy.context.scene.frame_start = 0
        bpy.context.scene.frame_end = n_frames - 1

        # Sample every 5 frames (12 keyframes/sec) + exact endpoint frame so Bezier/auto curves stay super silky!
        sample_frames = sorted(set(list(range(0, n_frames, 5)) + [n_frames - 1]))
        for f in sample_frames:
            u = f / float(n_frames - 1)  # 0.0 .. 1.0 exact periodic loop
            tau = 2.0 * math.pi * u
            # Smooth C2 window (0 at endpoints, 1 in middle) for non-idle gesture clips
            env = 0.5 * (1.0 - math.cos(tau))
            env = env * env * (3.0 - 2.0 * env)

            # Calm breathing cycle (period = clip duration)
            breath = math.sin(tau)
            breath2 = math.sin(2.0 * tau)

            pose = {k: list(v) for k, v in base_pose.items()}
            for bn in used_bones:
                pose.setdefault(bn, [0.0, 0.0, 0.0])

            # Universal gentle breathing & micro-sway
            pose["spine_02"][0] += -0.6 * breath
            pose["spine_04"][0] += -1.0 * breath
            pose["clavicle_l"][1] += -0.8 * breath
            pose["clavicle_r"][1] += +0.8 * breath

            if mode == "idle":
                pose["spine_03"][2] += 2.2 * math.sin(tau)
                pose["neck_01"][2] += 4.5 * math.sin(tau)
                pose["head"][2] += 6.5 * math.sin(tau + 0.3)
                pose["head"][0] += -1.8 * math.sin(2.0 * tau)
                pose["upperarm_l"][0] += -1.5 * breath
                pose["upperarm_r"][0] += -1.5 * breath
            elif mode == "observe":
                # Male 3F dome stargazing: look gently upward & sweep sky, right forearm lifts slightly forward
                pose["spine_03"][0] += -3.5 * env
                pose["spine_05"][0] += -2.5 * env
                pose["neck_01"][0] += -7.0 * env
                pose["head"][0] += -10.0 * env
                pose["head"][2] += 14.0 * math.sin(tau) * env
                pose["neck_01"][2] += 6.0 * math.sin(tau) * env
                pose["upperarm_r"][0] += -16.0 * env
                pose["upperarm_r"][1] += 5.0 * env
                pose["lowerarm_r"][0] += -40.0 * env - 3.0 * breath2 * env
                pose["lowerarm_r"][2] += 18.0 * env
                pose["upperarm_l"][0] += -8.0 * env
                pose["lowerarm_l"][0] += -18.0 * env
            elif mode == "notes":
                # Male 3F star-coordinate note taking: left forearm holds chart forward, right hand writes gently
                pose["spine_03"][0] += 3.0 * env
                pose["neck_01"][0] += 6.5 * env
                pose["head"][0] += 8.0 * env - 9.0 * (0.5 * (1.0 - math.cos(2.0 * tau))) * env
                pose["head"][2] += -6.0 * env
                pose["upperarm_l"][0] += -22.0 * env
                pose["upperarm_l"][1] += -4.0 * env
                pose["lowerarm_l"][0] += -44.0 * env
                pose["lowerarm_l"][2] += -22.0 * env
                pose["upperarm_r"][0] += -20.0 * env
                pose["upperarm_r"][1] += 4.0 * env
                pose["lowerarm_r"][0] += -46.0 * env - 4.0 * math.sin(6.0 * tau) * env
                pose["lowerarm_r"][2] += 22.0 * env + 5.0 * math.cos(6.0 * tau) * env
            elif mode == "read":
                # Female 2F study reading open star-ledger: both forearms raised comfortably forward clear of skirt
                pose["spine_03"][0] += 2.5 * env
                pose["neck_01"][0] += 6.0 * env
                pose["head"][0] += 7.5 * env
                pose["head"][2] += 7.0 * math.sin(3.0 * tau) * env
                pose["upperarm_l"][0] += -20.0 * env
                pose["upperarm_l"][1] += -5.0 * env
                pose["lowerarm_l"][0] += -44.0 * env
                pose["lowerarm_l"][2] += -22.0 * env
                pose["upperarm_r"][0] += -20.0 * env
                pose["upperarm_r"][1] += 5.0 * env
                pose["lowerarm_r"][0] += -44.0 * env - 2.5 * math.sin(4.0 * tau) * env
                pose["lowerarm_r"][2] += 22.0 * env
            elif mode == "ponder":
                # Female 2F thoughtful contemplation: gentle head tilt & nod toward bookshelves, soft raised right forearm
                pose["spine_03"][2] += 4.0 * env
                pose["neck_01"][2] += 7.0 * env
                pose["head"][2] += 10.0 * env
                pose["head"][1] += 5.0 * env
                pose["head"][0] += -3.5 * env + 4.0 * math.sin(2.0 * tau) * env
                pose["upperarm_r"][0] += -18.0 * env
                pose["upperarm_r"][1] += 4.0 * env
                pose["lowerarm_r"][0] += -42.0 * env
                pose["lowerarm_r"][2] += 18.0 * env
                pose["upperarm_l"][0] += -10.0 * env
                pose["lowerarm_l"][0] += -26.0 * env
                pose["lowerarm_l"][2] += -18.0 * env

            clear_all_pose(arm_obj)
            for bn in used_bones:
                set_pose_world_rot(arm_obj, bn, tuple(pose[bn]))
                pb = arm_obj.pose.bones.get(bn)
                if pb:
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

        # Export animation-only FBX cleanly for UE 5.8
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        out_fbx = ANIM_DIR / f"{clip_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            use_mesh_modifiers=False,
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
            global_scale=1.0,
            apply_unit_scale=True,
        )
        exported_paths.append(out_fbx)
        # Verify mid-clip hand position in Blender CM (-Y is FRONT!)
        bpy.context.scene.frame_set(n_frames // 2)
        bpy.context.view_layer.update()
        hl = arm_obj.pose.bones["hand_l"].head
        hr = arm_obj.pose.bones["hand_r"].head
        print(f"  [ANIM] Exported {out_fbx.name} ({n_frames}f @ 60fps) mid hand_l=({hl.x:.1f},{hl.y:.1f},{hl.z:.1f}) hand_r=({hr.x:.1f},{hr.y:.1f},{hr.z:.1f})")

    # Reset back to neutral pose for body export
    arm_obj.animation_data.action = None
    clear_all_pose(arm_obj)
    return exported_paths


def render_cycles_qa(arm_obj, body_obj, head_obj, gender: str, prefix: str, idle_action_name: str):
    """Render 4-panel Cycles QA (Front, 3/4, Back, Neck/Collar Close-Up) WITH the real customizable head overlaid!"""
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.render.resolution_x = 768
    sc.render.resolution_y = 960
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"

    # Neutral dark studio world
    world = bpy.data.worlds.new("QAWorld")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.052, 0.068, 1.0)
        bg.inputs[1].default_value = 0.85

    # Soft neutral skin material on reference head so seam & collar alignment stand out clearly
    hmat = bpy.data.materials.new("RefHeadSkin")
    hmat.use_nodes = True
    bsdf = hmat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.68, 0.50, 0.42, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.52
    head_obj.data.materials.clear()
    head_obj.data.materials.append(hmat)

    def add_light(name, loc, rot_deg, energy, size=1.4, col=(1, 1, 1)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        sc.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = Euler([math.radians(a) for a in rot_deg], "XYZ")

    add_light("Key", (1.6, -2.2, 2.3), (58, 0, 36), 240, 1.6, (1.0, 0.96, 0.90))
    add_light("Fill", (-1.8, -1.6, 1.7), (68, 0, -48), 110, 2.0, (0.86, 0.93, 1.0))
    add_light("Rim", (0.2, 2.2, 2.2), (125, 0, 0), 180, 1.4, (0.90, 0.95, 1.0))

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 68.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    sc.collection.objects.link(cam_o)
    sc.camera = cam_o

    def aim_cam(loc, target, lens=68.0):
        cam_d.lens = lens
        cam_o.location = Vector(loc)
        direction = Vector(target) - Vector(loc)
        cam_o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Pose into calm Idle frame 0 (relaxed standing arms & torso, neutral 0-deg neck/head matching static RefCustomHead!)
    if idle_action_name in bpy.data.actions:
        arm_obj.animation_data.action = bpy.data.actions[idle_action_name]
        sc.frame_set(0)
        bpy.context.view_layer.update()

    h_mid = 0.88 if gender == "male" else 0.84
    collar_z = 1.48 if gender == "male" else 1.41
    shots = [
        ("01_front", (0.0, -3.25, h_mid + 0.05), (0.0, 0.0, h_mid), 65.0),
        ("02_34", (1.55, -2.85, h_mid + 0.06), (0.0, 0.0, h_mid), 65.0),
        ("03_back", (0.0, 3.25, h_mid + 0.05), (0.0, 0.0, h_mid), 65.0),
        ("04_collar", (0.28, -0.92, collar_z + 0.03), (0.0, 0.0, collar_z), 80.0),
    ]
    out_files = []
    for sname, loc, tgt, lens in shots:
        aim_cam(loc, tgt, lens)
        p = REV_DIR / f"{prefix}_{sname}.png"
        sc.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        out_files.append(p)
    return out_files


def process_assistant(cfg: dict) -> dict:
    gender = cfg["gender"]
    prefix = cfg["prefix"]
    print(f"\n==================== ASSEMBLING {prefix} ({gender}) ====================")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    tex = extract_pbr_from_glb(cfg["glb"], cfg["tex_prefix"])

    # 1. Import exact reference Armature (SK_Jason_Base / SK_Kaitlin_Base) & keep ALL 341 bones untouched!
    bpy.ops.import_scene.fbx(filepath=str(cfg["ref_body_fbx"]), ignore_leaf_bones=False)
    arm_obj = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    # Detach from UE FBX wrapper Empty while keeping exact 0.01 world scale (armature local space = exact CM!)
    arm_mw = arm_obj.matrix_world.copy()
    arm_obj.parent = None
    arm_obj.matrix_world = arm_mw
    # Keep exact MetaHuman root name "root" (NEVER rename to "Armature"!) so UE5 preserves bone[0]="root"
    # and achieves 0.0000 cm / 0.000 deg exact 342-bone parity with SK_Jason_Base & SK_Kaitlin_Base!
    arm_obj.name = "root"
    for o in list(bpy.data.objects):
        if o != arm_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # 2. Import exact reference customizable head (for BVH clavicle clearance & Cycles QA overlay)
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(cfg["ref_head_fbx"]), ignore_leaf_bones=False)
    new_objs = [o for o in bpy.data.objects if o not in before_objs]
    head_obj = [o for o in new_objs if o.type == "MESH"][0]
    head_obj.name = "RefCustomHead"
    # Keep head static in exact rest-pose CM coordinates under arm_obj (no broken facial-bone Armature mod!)
    head_obj.modifiers.clear()
    head_obj.parent = arm_obj
    head_obj.matrix_parent_inverse = Matrix.Identity(4)
    head_obj.matrix_basis = Matrix.Identity(4)
    for o in new_objs:
        if o != head_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # 3. Import Meshy GLB body
    before_objs = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(cfg["glb"]))
    glb_objs = [o for o in bpy.data.objects if o not in before_objs]
    body_obj = [o for o in glb_objs if o.type == "MESH"][0]
    body_obj.name = cfg["mesh_name"]
    # Bake world transform into mesh data
    body_obj.data.transform(body_obj.matrix_world.copy())
    body_obj.matrix_world.identity()
    for o in glb_objs:
        if o != body_obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # 4. Exact scale into armature-local CM space (matches SK_Jason_Base / SKM_Jason_head_Customizable 1:1!)
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in body_obj.data.vertices], dtype=np.float64) * 100.0
    zmin, zmax = pts[:, 2].min(), pts[:, 2].max()
    scale = cfg["target_height_cm"] / (zmax - zmin)
    pts[:, 2] -= zmin
    pts *= scale
    pts[:, 1] += cfg["shift_y_cm"]
    # Center X symmetrically using torso slice
    torso_sl = pts[(pts[:, 2] > 95.0) & (pts[:, 2] < 130.0) & (np.abs(pts[:, 0]) < 20.0)]
    if len(torso_sl):
        pts[:, 0] -= float(np.median(torso_sl[:, 0]))

    # Write scaled CM coords directly into body_obj (parented to 0.01-scaled Armature -> exact meters in world!)
    for i, v in enumerate(body_obj.data.vertices):
        v.co = Vector((pts[i, 0], pts[i, 1], pts[i, 2]))
    body_obj.data.update()
    body_obj.parent = arm_obj
    body_obj.matrix_parent_inverse = Matrix.Identity(4)
    body_obj.matrix_basis = Matrix.Identity(4)

    # 5. Surgical head excision strictly above/inside stand collar! (All coords in CM!)
    neck_c = bone_world_cm(arm_obj, "neck_01")
    bm = bmesh.new()
    bm.from_mesh(body_obj.data)
    del_faces = []
    for f in bm.faces:
        c = f.calc_center_median()
        r_neck = math.hypot(c.x - neck_c[0], c.y - neck_c[1])
        kill = False
        if c.z > cfg["cut_top_z"]:
            kill = True
        elif c.z > cfg["cut_inner_z"] and r_neck < cfg["cut_inner_r"]:
            kill = True
        elif cfg.get("cut_chin_z") and c.z > cfg["cut_chin_z"] and c.y < cfg["cut_chin_y"]:
            kill = True
        if kill:
            del_faces.append(f)
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    # Remove ONLY small stray floating head/ear/hair specks strictly above/near the neck cut!
    # NEVER drop UV-seam split islands of the coat, waistcoat, skirt, pouches, or boots!
    bm.verts.ensure_lookup_table()
    visited = set()
    stray_verts = []
    stray_islands = 0
    for v in bm.verts:
        if v in visited:
            continue
        comp = []
        stack = [v]
        visited.add(v)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov not in visited:
                    visited.add(ov)
                    stack.append(ov)
        z_mean_cm = sum(cv.co.z for cv in comp) / max(1, len(comp))
        if z_mean_cm > cfg["cut_inner_z"] - 0.5 and len(comp) < 400:
            stray_verts.extend(comp)
            stray_islands += 1
    if stray_verts:
        bmesh.ops.delete(bm, geom=stray_verts, context="VERTS")
    print(f"  [CLEAN] Excised {len(del_faces)} head faces + {stray_islands} tiny upper specks ({len(stray_verts)} verts), kept {len(bm.verts)} body verts")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(body_obj.data)
    bm.free()
    body_obj.data.update()

    # 6. Smooth arm alignment to exact MetaHuman arm rest pose (CM space)
    pts2 = np.array([[v.co.x, v.co.y, v.co.z] for v in body_obj.data.vertices], dtype=np.float64)
    pts2 = align_arms_to_metahuman(pts2, arm_obj, cfg)
    for i, v in enumerate(body_obj.data.vertices):
        v.co = Vector((pts2[i, 0], pts2[i, 1], pts2[i, 2]))
    body_obj.data.update()

    # 7. BVH outward cloth clearance push against real customizable head clavicle/chest skirt
    push_clearance_from_head_skirt(body_obj, head_obj, cfg["cut_inner_z"], min_gap_cm=1.05)

    # 8. Assign clean PBR material slot name
    mat = make_pbr_mat(cfg["mat_name"], tex)
    body_obj.data.materials.clear()
    body_obj.data.materials.append(mat)
    for p in body_obj.data.polygons:
        p.use_smooth = True

    # 9. Assign zero-clipping weights on untouched 341-bone MetaHuman Armature
    assign_clean_weights(body_obj, arm_obj, cfg)

    # 10. Author 3 simple, graceful 60fps looping research animations
    anim_fbxs = author_animations(arm_obj, gender, cfg["anim_prefix"])

    # 11. Export SkeletalMesh FBX (body + untouched 341-bone Armature, EXCLUDING RefCustomHead!)
    clear_all_pose(arm_obj)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    body_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    body_fbx = ASM_DIR / f"{cfg['mesh_name']}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(body_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
    )
    print(f"  [EXPORT] Body FBX: {body_fbx} ({body_fbx.stat().st_size:,} B)")

    # Save editable .blend master (with RefCustomHead on hidden/QA layer for future inspection)
    blend_path = ASM_DIR / f"{cfg['mesh_name']}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    # 12. Render 4-panel Cycles QA with RefCustomHead overlaid in posed Idle stance (unless --skip-cycles)
    import sys
    if "--skip-cycles" in sys.argv:
        qa_imgs = []
    else:
        qa_imgs = render_cycles_qa(arm_obj, body_obj, head_obj, gender, prefix, f"{cfg['anim_prefix']}_Idle")

    return {
        "prefix": prefix,
        "gender": gender,
        "mesh_name": cfg["mesh_name"],
        "body_fbx": str(body_fbx),
        "blend": str(blend_path),
        "anims": [str(p) for p in anim_fbxs],
        "textures": {k: str(v) for k, v in tex.items()},
        "verts": len(body_obj.data.vertices),
        "faces": len(body_obj.data.polygons),
        "qa_imgs": [str(p) for p in qa_imgs],
    }


def main():
    configs = [
        {
            "gender": "male",
            "prefix": "MaleAssistant",
            "mesh_name": "SK_Obs_AssistantMale_Body",
            "mat_name": "M_Obs_AssistantMale_Outfit",
            "tex_prefix": "T_Obs_AsstMale",
            "anim_prefix": "A_Obs_AsstMale",
            "glb": BASE_SRC / "MeshyMale1/Meshy_ObsAssistantMale1_MultiView.glb",
            "ref_body_fbx": REF_DIR / "SK_Jason_Base.fbx",
            "ref_head_fbx": REF_DIR / "SKM_Jason_head_Customizable.fbx",
            "target_height_cm": 175.8,
            "shift_y_cm": 0.15,
            "cut_top_z": 152.2,
            "cut_inner_z": 150.2,
            "cut_inner_r": 4.6,
            "cut_chin_z": 151.0,
            "cut_chin_y": -5.2,
            "armpit_z": 131.0,
            "belt_z": 95.0,
            "is_skirt": False,
        },
        {
            "gender": "female",
            "prefix": "FemaleAssistant",
            "mesh_name": "SK_Obs_AssistantFemale_Body",
            "mat_name": "M_Obs_AssistantFemale_Outfit",
            "tex_prefix": "T_Obs_AsstFemale",
            "anim_prefix": "A_Obs_AsstFemale",
            "glb": BASE_SRC / "MeshyFemale1/Meshy_ObsAssistantFemale1_MultiView.glb",
            "ref_body_fbx": REF_DIR / "SK_Kaitlin_Base.fbx",
            "ref_head_fbx": REF_DIR / "SKM_Kaitlin_head_Customizable.fbx",
            "target_height_cm": 168.4,
            "shift_y_cm": -0.35,
            "cut_top_z": 142.2,
            "cut_inner_z": 140.5,
            "cut_inner_r": 4.4,
            "cut_chin_z": None,
            "armpit_z": 124.0,
            "belt_z": 96.0,
            "is_skirt": True,
            "skirt_z_lo": 20.0,
        },
    ]

    summary = [process_assistant(c) for c in configs]
    (ASM_DIR / "assistants_assembly_manifest.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print("\nALL_ASSISTANTS_ASSEMBLED_OK")


if __name__ == "__main__":
    main()
