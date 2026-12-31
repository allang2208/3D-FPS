"""BriarHoodShotgun R1 Blender 5.1 master builder.

Fuses BriarHood's 71-bone humanoid body (minus shears) with the pure 725 Over-Under
shotgun (minus Manny bare arms, keeping 19 mechanical gun + 4 shell bones) into
SK_BriarHoodShotgun, retargets 60 Hz 725 weapon/hand/finger tracks with anatomical
palm/phalanx basis mapping + 2-Bone IK + BriarHood's 6 sleeve corrective bones,
exports SK_BriarHoodShotgun.fbx + 13 A_BriarHoodShotgun_*.fbx clips, and renders a
textured multi-angle visual QA board.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

# ---------------------------------------------------------------------------
# Paths (D: tools/code, F: editable art sources & receipts)
# ---------------------------------------------------------------------------
BRIAR_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHood\R6\Master\BriarHood_R6.blend")
BRIAR_NPZ = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHood\R6\Master\BriarHood.npz")
BRIAR_TEX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHood\Game_R5\Textures\T_BriarHood_BC.png")

AP725_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AutumnPheasant_20261227\Game_R1")
AP725_BLEND = AP725_ROOT / "Source" / "SK_725_Manny.blend"
AP725_SKEL = AP725_ROOT / "Source" / "skeleton.json"
AP725_TRACKS = AP725_ROOT / "Tracks"
AP725_TEX = AP725_ROOT / "Source"

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\BriarHoodShotgun\R1")
OUT_MASTER = OUT_ROOT / "Master"
OUT_EXPORT = OUT_ROOT / "Export"
OUT_RECEIPT = Path(r"F:\FPSGAMEData\ArtProduction\BriarHoodShotgun\20261229-R1")

SHEARS_BONES = {
    "shears", "lever_l", "lever_r", "socket_l", "socket_r",
    "ring_chain", "tether", "blade_chain",
}
GUN_BONES = [
    "WPN_root",
    "tag_sling",
    "j_barrel",
    "tag_barrel_attach",
    "tag_guard_attach",
    "WPN_SOCKET_Muzzle",
    "MuzzleLower",
    "j_ejectorbottom",
    "j_ejectortop",
    "WPN_SOCKET_Eject",
    "tag_stock_attach",
    "j_safety",
    "j_breakaction",
    "WPN_Trigger",
    "j_trigger",
    "AP_Round0",
    "AP_Round1",
    "AP_Round2",
    "AP_Round3",
]

GUN_SCALE = 1.06
FLIP_Y = np.diag([1.0, -1.0, 1.0, 1.0])
ROT_Z180 = np.diag([-1.0, -1.0, 1.0, 1.0])
# BriarHood.npz character space -> Blender cm space (exact matrix from author_blender.py)
C_NPZ = np.array([
    [1.0, 0.0, 0.0, 0.0],
    [0.0, 0.0, -1.0, 0.0],
    [0.0, 1.0, 0.0, 100.0],
    [0.0, 0.0, 0.0, 1.0],
], dtype=np.float64)
CI_NPZ = np.linalg.inv(C_NPZ)

FINGER_PREFIXES = ("thumb", "index", "middle", "ring", "pinky")


def unit(v: np.ndarray) -> np.ndarray:
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-8 else np.array([1.0, 0.0, 0.0], dtype=np.float64)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0))) if abs(e1 - e0) > 1e-9 else (1.0 if x >= e1 else 0.0)
    return t * t * (3.0 - 2.0 * t)


def rot_x(deg: float) -> np.ndarray:
    return np.array(Matrix.Rotation(math.radians(deg), 3, "X"), dtype=np.float64)


def rot_y(deg: float) -> np.ndarray:
    return np.array(Matrix.Rotation(math.radians(deg), 3, "Y"), dtype=np.float64)


def rot_z(deg: float) -> np.ndarray:
    return np.array(Matrix.Rotation(math.radians(deg), 3, "Z"), dtype=np.float64)


def rot_from_xyzw(q_xyzw) -> np.ndarray:
    q = Quaternion((float(q_xyzw[3]), float(q_xyzw[0]), float(q_xyzw[1]), float(q_xyzw[2]))).normalized()
    return np.array(q.to_matrix(), dtype=np.float64)


def rot_from_rotvec(rv: np.ndarray) -> np.ndarray:
    ang = float(np.linalg.norm(rv))
    if ang < 1e-9:
        return np.eye(3, dtype=np.float64)
    axis = Vector((rv / ang).tolist())
    return np.array(Matrix.Rotation(ang, 3, axis), dtype=np.float64)


def rotvec_from_mat(R: np.ndarray) -> np.ndarray:
    q = Matrix(R.tolist()).to_quaternion().normalized()
    axis, ang = q.to_axis_angle()
    if ang > math.pi:
        ang = 2.0 * math.pi - ang
        axis = -axis
    return np.array([axis.x * ang, axis.y * ang, axis.z * ang], dtype=np.float64)


def shortest_rot(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    va = unit(a)
    vb = unit(b)
    d = float(np.clip(np.dot(va, vb), -1.0, 1.0))
    if d > 0.999999:
        return np.eye(3)
    if d < -0.999999:
        ortho = np.array([1.0, 0.0, 0.0]) if abs(va[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        axis = unit(np.cross(va, ortho))
        return rot_from_rotvec(axis * math.pi)
    axis = unit(np.cross(va, vb))
    return rot_from_rotvec(axis * math.acos(d))


def slerp_rot(r0: np.ndarray, r1: np.ndarray, alpha: float) -> np.ndarray:
    if alpha <= 0.0:
        return r0.copy()
    if alpha >= 1.0:
        return r1.copy()
    q0 = Matrix(r0.tolist()).to_quaternion().normalized()
    q1 = Matrix(r1.tolist()).to_quaternion().normalized()
    if q0.dot(q1) < 0.0:
        q1.negate()
    return np.array(q0.slerp(q1, float(alpha)).to_matrix(), dtype=np.float64)


def solve_two_bone_ik(p_shoulder: np.ndarray, p_wrist: np.ndarray, l1: float, l2: float, pole_dir: np.ndarray):
    """Exact 2-Bone IK with soft reach clamp at 99.2% to prevent straight-arm snapping."""
    vec = p_wrist - p_shoulder
    dist = float(np.linalg.norm(vec))
    max_reach = (l1 + l2) * 0.992
    min_reach = abs(l1 - l2) + 2.0
    clamped = False
    if dist > max_reach:
        vec = vec * (max_reach / max(dist, 1e-6))
        dist = max_reach
        p_wrist_eff = p_shoulder + vec
        clamped = True
    elif dist < min_reach:
        vec = unit(vec) * min_reach
        dist = min_reach
        p_wrist_eff = p_shoulder + vec
    else:
        p_wrist_eff = p_wrist
    ax = unit(vec)
    t = (l1 * l1 - l2 * l2 + dist * dist) / (2.0 * max(dist, 1e-6))
    h_sq = max(1e-4, l1 * l1 - t * t)
    perp = pole_dir - ax * float(np.dot(ax, pole_dir))
    if np.linalg.norm(perp) < 1e-5:
        perp = np.cross(ax, np.array([0.0, 0.0, 1.0]))
        if np.linalg.norm(perp) < 1e-5:
            perp = np.cross(ax, np.array([1.0, 0.0, 0.0]))
    elbow = p_shoulder + ax * t + unit(perp) * math.sqrt(h_sq)
    return elbow, p_wrist_eff, dist / (l1 + l2), clamped


def extract_briar_source():
    """Extract clean SK_BriarHood mesh, 71 humanoid bones, and rest bone transforms."""
    bpy.ops.wm.open_mainfile(filepath=str(BRIAR_BLEND))
    rig = bpy.data.objects["Armature"]
    body = bpy.data.objects["SK_BriarHood"]
    arm = rig.data

    bones = {}
    bone_order = []
    for b in arm.bones:
        if b.name in SHEARS_BONES:
            continue
        bone_order.append(b.name)
        m = np.array(b.matrix_local, dtype=np.float64)
        bones[b.name] = {
            "parent": b.parent.name if (b.parent and b.parent.name not in SHEARS_BONES) else None,
            "head": np.array(b.head_local[:], dtype=np.float64),
            "tail": np.array(b.tail_local[:], dtype=np.float64),
            "matrix": m,
            "roll": float(b.head_local.y),  # unused; we reconstruct exact matrix
        }

    me = body.data
    verts = np.array([v.co[:] for v in me.vertices], dtype=np.float32)
    polys = [tuple(p.vertices) for p in me.polygons]
    uv_layer = me.uv_layers.active.data
    uvs = np.array([uv_layer[li].uv[:] for p in me.polygons for li in p.loop_indices], dtype=np.float32)
    norms = np.array([me.corner_normals[li].vector[:] for p in me.polygons for li in p.loop_indices], dtype=np.float32)

    vg_names = [g.name for g in body.vertex_groups]
    weights = []
    for v in me.vertices:
        ws = [(vg_names[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-6 and vg_names[g.group] not in SHEARS_BONES]
        if not ws:
            ws = [("pelvis", 1.0)]
        tot = sum(w for _, w in ws)
        weights.append([(n, w / tot) for n, w in ws])

    return {
        "bone_order": bone_order,
        "bones": bones,
        "verts": verts,
        "polys": polys,
        "uvs": uvs,
        "norms": norms,
        "weights": weights,
    }


def extract_725_source():
    """Extract pure 725 gun + 4 shell geometry (no Manny bare arms) & Manny rest hand geometry."""
    bpy.ops.wm.open_mainfile(filepath=str(AP725_BLEND))
    rig = bpy.data.objects["SK_M4_Infima"]
    mesh_obj = bpy.data.objects["SK_725_Manny"]
    arm = rig.data
    me = mesh_obj.data

    # Capture all Manny + gun rest matrices in Blender cm (+X right, +Y fwd, +Z up)
    manny_bones = {}
    for b in arm.bones:
        m = np.array(b.matrix_local, dtype=np.float64)
        m_cm = m.copy()
        m_cm[:3, 3] *= 100.0
        manny_bones[b.name] = {
            "parent": b.parent.name if b.parent else None,
            "head_cm": np.array(b.head_local[:], dtype=np.float64) * 100.0,
            "tail_cm": np.array(b.tail_local[:], dtype=np.float64) * 100.0,
            "matrix_cm": m_cm,
            "length_cm": float(b.length) * 100.0,
        }

    # Filter out bare arm polygons
    mat_names = [m.name if m else "" for m in me.materials]
    bare_indices = {i for i, mn in enumerate(mat_names) if mn.startswith("Bare")}
    kept_mat_names = [mn for i, mn in enumerate(mat_names) if i not in bare_indices]
    old_to_new_mat = {old_i: kept_mat_names.index(mn) for old_i, mn in enumerate(mat_names) if old_i not in bare_indices}

    used_v = {}
    new_verts = []
    new_polys = []
    new_mat_ids = []
    new_uvs = []
    new_norms = []
    vg_names = [g.name for g in mesh_obj.vertex_groups]
    new_weights = []

    uv_data = me.uv_layers[0].data
    for p in me.polygons:
        if p.material_index in bare_indices:
            continue
        poly_v = []
        for vi, li in zip(p.vertices, p.loop_indices):
            if vi not in used_v:
                used_v[vi] = len(new_verts)
                v = me.vertices[vi]
                new_verts.append(np.array(v.co[:], dtype=np.float64) * 100.0)
                ws = [(vg_names[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-6 and vg_names[g.group] in GUN_BONES]
                if not ws:
                    ws = [("WPN_root", 1.0)]
                tot = sum(w for _, w in ws)
                new_weights.append([(n, w / tot) for n, w in ws])
            poly_v.append(used_v[vi])
            new_uvs.append(uv_data[li].uv[:])
            new_norms.append(me.corner_normals[li].vector[:])
        new_polys.append(tuple(poly_v))
        new_mat_ids.append(old_to_new_mat[p.material_index])

    return {
        "manny_bones": manny_bones,
        "verts_cm": np.array(new_verts, dtype=np.float64),
        "polys": new_polys,
        "mat_names": kept_mat_names,
        "mat_ids": np.array(new_mat_ids, dtype=np.int32),
        "uvs": np.array(new_uvs, dtype=np.float32),
        "norms": np.array(new_norms, dtype=np.float64),
        "weights": new_weights,
    }


def make_palm_basis(pos_map: dict[str, np.ndarray], side: str) -> np.ndarray:
    """Anatomical right-handed orthonormal palm frame [forward, across, normal]."""
    w = pos_map["hand" + side]
    mid = pos_map["middle_01" + side]
    idx = pos_map["index_01" + side]
    pnk = pos_map["pinky_01" + side]
    fwd = unit(mid - w)
    # Across: pinky -> index for both hands gives a mirrored-consistent palm orientation
    acr_raw = unit(idx - pnk)
    if side == "_r":
        nrm = unit(np.cross(fwd, acr_raw))
        acr = unit(np.cross(nrm, fwd))
    else:
        nrm = unit(np.cross(acr_raw, fwd))
        acr = unit(np.cross(fwd, nrm))
    return np.column_stack((fwd, acr, nrm))


def make_phalanx_basis(head: np.ndarray, tail: np.ndarray, palm_basis: np.ndarray, is_thumb: bool) -> np.ndarray:
    """Anatomical finger segment frame [along_bone, curl_axis, bend_normal]."""
    along = unit(tail - head)
    ref = palm_basis[:, 2] if is_thumb else palm_basis[:, 1]
    curl = ref - along * float(np.dot(ref, along))
    if np.linalg.norm(curl) < 1e-4:
        ref = palm_basis[:, 0]
        curl = ref - along * float(np.dot(ref, along))
    curl = unit(curl)
    nrm = unit(np.cross(along, curl))
    curl = unit(np.cross(nrm, along))
    return np.column_stack((along, curl, nrm))


class Track725Loader:
    """Evaluates Game_R1/Tracks/*.npz into exact 725 Blender cm global matrices."""

    def __init__(self, manny_bones: dict):
        skel = json.loads(AP725_SKEL.read_text(encoding="utf-8"))
        self.names = skel["all_bones"]
        self.idx = {n: i for i, n in enumerate(self.names)}
        ref = skel["bones"]
        self.parents = [self.idx[ref[b]["parent"]] if ref[b]["parent"] in self.idx else -1 for b in self.names]
        self.manny_bones = manny_bones

        # Rest UE globals for delta extraction
        base_ue = np.zeros((len(self.names), 4, 4), dtype=np.float64)
        for i, bn in enumerate(self.names):
            b = ref[bn]
            a = np.eye(4)
            a[:3, :3] = rot_from_xyzw(b["g_rot"]) @ np.diag(b["g_scl"])
            a[:3, 3] = b["g_pos"]
            base_ue[i] = a
        self.inv_base_ue = np.linalg.inv(base_ue)

        # Build Manny rest palm & finger phalanx bases in 725 Blender cm space
        m_heads = {bn: manny_bones[bn]["head_cm"] for bn in manny_bones}
        self.palm_rest = {}
        self.palm_center_local = {}
        self.finger_basis_rest = {}
        self.finger_rot_rest = {}
        for side in ("_l", "_r"):
            pb = make_palm_basis(m_heads, side)
            self.palm_rest[side] = pb
            # Palm grip center in Manny hand rest space: slightly closer to knuckles (60%)
            mid_vec = (m_heads["middle_01" + side] - m_heads["hand" + side]) * 0.55
            self.palm_center_local[side] = mid_vec
            for pref in FINGER_PREFIXES:
                for seg in ("01", "02", "03"):
                    fn = f"{pref}_{seg}{side}"
                    nxt = f"{pref}_{int(seg)+1:02d}{side}" if seg != "03" else None
                    head = m_heads[fn]
                    if nxt and nxt in m_heads:
                        tail = m_heads[nxt]
                    else:
                        prev = f"{pref}_{int(seg)-1:02d}{side}"
                        tail = head + unit(head - m_heads[prev]) * 2.2
                    self.finger_basis_rest[fn] = make_phalanx_basis(head, tail, pb, pref == "thumb")
                    self.finger_rot_rest[fn] = manny_bones[fn]["matrix_cm"][:3, :3].copy()

    def load(self, clip_name: str):
        """Return (G_bl_cm[F, N, 4, 4], D_bl_cm[F, N, 4, 4], local_scl[F, N, 3]).

        D_bl_cm[f, j] maps Manny rest pose (Blender cm) to animated pose (Blender cm):
          G_bl_cm[f, j] = D_bl_cm[f, j] @ manny_rest_cm[j]
        """
        d = np.load(AP725_TRACKS / f"{clip_name}.npz")
        pos = d["pos"].astype(np.float64)
        rot = d["rot"].astype(np.float64)
        scl = d["scl"].astype(np.float64)
        F, N = pos.shape[:2]
        G_ue = np.zeros((F, N, 4, 4), dtype=np.float64)
        # Vectorized xyzw -> 3x3 rotation matrices for all (F, N)
        qx, qy, qz, qw = rot[..., 0], rot[..., 1], rot[..., 2], rot[..., 3]
        qn = np.maximum(np.sqrt(qx*qx + qy*qy + qz*qz + qw*qw), 1e-12)
        qx, qy, qz, qw = qx / qn, qy / qn, qz / qn, qw / qn
        R_all = np.empty((F, N, 3, 3), dtype=np.float64)
        R_all[..., 0, 0] = 1.0 - 2.0 * (qy*qy + qz*qz)
        R_all[..., 0, 1] = 2.0 * (qx*qy - qz*qw)
        R_all[..., 0, 2] = 2.0 * (qx*qz + qy*qw)
        R_all[..., 1, 0] = 2.0 * (qx*qy + qz*qw)
        R_all[..., 1, 1] = 1.0 - 2.0 * (qx*qx + qz*qz)
        R_all[..., 1, 2] = 2.0 * (qy*qz - qx*qw)
        R_all[..., 2, 0] = 2.0 * (qx*qz - qy*qw)
        R_all[..., 2, 1] = 2.0 * (qy*qz + qx*qw)
        R_all[..., 2, 2] = 1.0 - 2.0 * (qx*qx + qy*qy)
        for j in range(N):
            L = np.zeros((F, 4, 4), dtype=np.float64)
            L[:, 3, 3] = 1.0
            L[:, :3, :3] = R_all[:, j] * scl[:, j, None, :]
            L[:, :3, 3] = pos[:, j]
            p = self.parents[j]
            G_ue[:, j] = L if p < 0 else G_ue[:, p] @ L
        # D_ue = G_ue @ inv(base_ue) is a pure rigid + optional shell-hide scale delta in UE cm!
        D_ue = G_ue @ self.inv_base_ue[None, :, :, :]
        D_bl = FLIP_Y[None, None] @ D_ue @ FLIP_Y[None, None]
        return D_bl, scl


def resample_periodic_mats(mats: np.ndarray, target_frames: int) -> np.ndarray:
    """Resample BriarHood.npz (F, 79, 3, 4) cyclically to target_frames with SLERP."""
    F = mats.shape[0]
    if F == target_frames:
        return mats.copy()
    # Treat last frame == first frame if cyclic
    span = max(1, F - 1)
    out = np.zeros((target_frames, mats.shape[1], 3, 4), dtype=np.float64)
    for fi in range(target_frames):
        u = (fi / max(1, target_frames - 1)) * span
        i0 = int(math.floor(u)) % span
        i1 = (i0 + 1) % F
        frac = u - math.floor(u)
        for j in range(mats.shape[1]):
            r0 = mats[i0, j, :3, :3]
            r1 = mats[i1, j, :3, :3]
            out[fi, j, :3, :3] = slerp_rot(r0, r1, frac)
            out[fi, j, :3, 3] = (1.0 - frac) * mats[i0, j, :3, 3] + frac * mats[i1, j, :3, 3]
    return out


def resample_725_track(D_bl: np.ndarray, scl: np.ndarray, target_frames: int, periodic: bool = True):
    """Resample 725 D_bl (F, N, 4, 4) & scl (F, N, 3) to target_frames."""
    F = D_bl.shape[0]
    if F == target_frames:
        return D_bl.copy(), scl.copy()
    span = max(1, F - 1)
    out_D = np.zeros((target_frames, D_bl.shape[1], 4, 4), dtype=np.float64)
    out_D[:, :, 3, 3] = 1.0
    out_s = np.zeros((target_frames, scl.shape[1], 3), dtype=np.float64)
    for fi in range(target_frames):
        u = (fi / max(1, target_frames - 1)) * span
        i0 = min(F - 1, int(math.floor(u)))
        i1 = (i0 + 1) % F if periodic else min(F - 1, i0 + 1)
        frac = u - math.floor(u)
        out_s[fi] = (1.0 - frac) * scl[i0] + frac * scl[i1]
        for j in range(D_bl.shape[1]):
            # Decompose scale cleanly (AP_Round hidden shells have scale ~0.0001)
            s0 = np.linalg.norm(D_bl[i0, j, :3, :3], axis=0)
            s1 = np.linalg.norm(D_bl[i1, j, :3, :3], axis=0)
            if s0[0] < 0.05 or s1[0] < 0.05:
                pick = i0 if frac < 0.5 else i1
                out_D[fi, j] = D_bl[pick, j]
            else:
                r0 = D_bl[i0, j, :3, :3] / s0[None, :]
                r1 = D_bl[i1, j, :3, :3] / s1[None, :]
                sm = (1.0 - frac) * s0 + frac * s1
                out_D[fi, j, :3, :3] = slerp_rot(r0, r1, frac) * sm[None, :]
                out_D[fi, j, :3, 3] = (1.0 - frac) * D_bl[i0, j, :3, 3] + frac * D_bl[i1, j, :3, 3]
    return out_D, out_s


def build_all():
    OUT_MASTER.mkdir(parents=True, exist_ok=True)
    OUT_EXPORT.mkdir(parents=True, exist_ok=True)
    OUT_RECEIPT.mkdir(parents=True, exist_ok=True)

    print("[1/5] Extracting BriarHood body & 725 shotgun geometry...", flush=True)
    bh = extract_briar_source()
    ap = extract_725_source()
    npz = dict(np.load(BRIAR_NPZ))
    npz_keys = list(map(str, npz["keys"]))
    npz_idx = {k: i for i, k in enumerate(npz_keys)}

    loader725 = Track725Loader(ap["manny_bones"])

    # Compute rest transform of 725 gun into BriarHood cm rest space:
    # Rotate 180 deg around Z (+Y fwd -> -Y fwd, +X right -> -X right), scale by GUN_SCALE,
    # and place WPN_root cleanly at (-10, -42, 134) cm in front of BriarHood's right chest.
    wpn_rest_m = ap["manny_bones"]["WPN_root"]["matrix_cm"]
    wpn_rest_pos_m = wpn_rest_m[:3, 3]
    wpn_rest_target_bh = np.array([-10.0, -42.0, 134.0], dtype=np.float64)

    def map_725_rest_pt(pt_cm: np.ndarray) -> np.ndarray:
        d = (pt_cm - wpn_rest_pos_m) * GUN_SCALE
        return np.array([-d[0], -d[1], d[2]], dtype=np.float64) + wpn_rest_target_bh

    def map_725_rest_mat(m_cm: np.ndarray) -> np.ndarray:
        out = np.eye(4, dtype=np.float64)
        out[:3, :3] = ROT_Z180[:3, :3] @ m_cm[:3, :3]
        out[:3, 3] = map_725_rest_pt(m_cm[:3, 3])
        return out

    # Combine 71 BriarHood bones + 19 725 gun bones = 90 bones
    all_bone_order = list(bh["bone_order"]) + list(GUN_BONES)
    bone_rest = {}
    bone_parent = {}
    for bn in bh["bone_order"]:
        bone_rest[bn] = bh["bones"][bn]["matrix"].copy()
        bone_parent[bn] = bh["bones"][bn]["parent"]
    for gn in GUN_BONES:
        mb = ap["manny_bones"][gn]
        bone_rest[gn] = map_725_rest_mat(mb["matrix_cm"])
        bone_parent[gn] = "root" if gn == "WPN_root" else mb["parent"]

    # Precompute BriarHood anatomical palm & finger rest bases (in Blender cm space)
    bh_heads = {bn: bone_rest[bn][:3, 3].copy() for bn in bh["bone_order"]}
    bh_tails = {bn: bh["bones"][bn]["tail"].copy() for bn in bh["bone_order"]}
    bh_palm_rest = {}
    bh_palm_center_local = {}
    bh_finger_basis_rest = {}
    bh_finger_rot_rest = {}
    bh_arm_len = {}
    for side in ("_l", "_r"):
        pb = make_palm_basis(bh_heads, side)
        bh_palm_rest[side] = pb
        bh_palm_center_local[side] = (bh_heads["middle_01" + side] - bh_heads["hand" + side]) * 0.55
        l1 = float(np.linalg.norm(bh_heads["lowerarm" + side] - bh_heads["upperarm" + side]))
        l2 = float(np.linalg.norm(bh_heads["hand" + side] - bh_heads["lowerarm" + side]))
        bh_arm_len[side] = (l1, l2)
        for pref in FINGER_PREFIXES:
            for seg in ("01", "02", "03"):
                fn = f"{pref}_{seg}{side}"
                bh_finger_basis_rest[fn] = make_phalanx_basis(bh_heads[fn], bh_tails[fn], pb, pref == "thumb")
                bh_finger_rot_rest[fn] = bone_rest[fn][:3, :3].copy()

    # Precompute reference Manny shoulder midpoint in idle frame 0
    D_idle725, scl_idle725 = loader725.load("idle")
    i_ul = loader725.idx["upperarm_l"]
    i_ur = loader725.idx["upperarm_r"]
    i_hr = loader725.idx["hand_r"]
    i_hl = loader725.idx["hand_l"]
    i_wpn = loader725.idx["WPN_root"]

    def m_pos(D_frame, bname):
        j = loader725.idx[bname]
        m = D_frame[j] @ ap["manny_bones"][bname]["matrix_cm"]
        return m[:3, 3]

    idle_sh_mid_725 = 0.5 * (m_pos(D_idle725[0], "upperarm_l") + m_pos(D_idle725[0], "upperarm_r"))
    # Also compute WPN_root rigid offset relative to hand_r in idle frame 0 (for Hit/Stun/Knockdown/GetUp/Death!)
    wpn_in_idle0 = D_idle725[0, i_wpn] @ ap["manny_bones"]["WPN_root"]["matrix_cm"]
    hr_in_idle0 = D_idle725[0, i_hr] @ ap["manny_bones"]["hand_r"]["matrix_cm"]
    # Express WPN_root in BriarHood's right hand frame using anatomical palm basis!
    R_hr_m0 = hr_in_idle0[:3, :3]
    # Manny hand delta rot from rest:
    dR_hr_m0 = D_idle725[0, i_hr, :3, :3]
    F_palm_m0 = dR_hr_m0 @ loader725.palm_rest["_r"]
    # In 725 space, compute WPN_root relative to palm center & palm basis
    p_grip_m0 = hr_in_idle0[:3, 3] + dR_hr_m0 @ loader725.palm_center_local["_r"]
    wpn_pos_in_palm_r = F_palm_m0.T @ (wpn_in_idle0[:3, 3] - p_grip_m0) * GUN_SCALE
    wpn_rot_in_palm_r = F_palm_m0.T @ wpn_in_idle0[:3, :3]

    # Precompute idle f=0 exact gun-local hand & finger transforms (used by 3P-native MeleeBash so hands/fingers stay 100% locked to 725 grips!)
    inv_wpn_idle0 = np.linalg.inv(wpn_in_idle0)
    gun_local_hands = {}
    gun_local_fingers = {}
    for side in ("_r", "_l"):
        h_name = "hand" + side
        jh7 = loader725.idx[h_name]
        M_hm0 = D_idle725[0, jh7] @ ap["manny_bones"][h_name]["matrix_cm"]
        dR_hm0 = D_idle725[0, jh7, :3, :3]
        dR_hm0 = dR_hm0 / np.maximum(np.linalg.norm(dR_hm0, axis=0)[None, :], 1e-8)
        F_palm0 = dR_hm0 @ loader725.palm_rest[side]
        p_grip0 = M_hm0[:3, 3] + dR_hm0 @ loader725.palm_center_local[side]
        # Express palm basis & grip point in WPN_root local frame (scaled by GUN_SCALE)
        gun_local_hands[side] = {
            "F_in_wpn": inv_wpn_idle0[:3, :3] @ F_palm0,
            "p_in_wpn": (inv_wpn_idle0[:3, :3] @ (p_grip0 - wpn_in_idle0[:3, 3])) * GUN_SCALE,
        }
        for pref in FINGER_PREFIXES:
            for seg in ("01", "02", "03"):
                fn = f"{pref}_{seg}{side}"
                jf7 = loader725.idx[fn]
                dR_fm0 = D_idle725[0, jf7, :3, :3]
                dR_fm0 = dR_fm0 / np.maximum(np.linalg.norm(dR_fm0, axis=0)[None, :], 1e-8)
                gun_local_fingers[fn] = inv_wpn_idle0[:3, :3] @ (dR_fm0 @ loader725.finger_basis_rest[fn])

    # Precompute BriardHood leg rest lengths & foot sole offsets for procedural lateral crab-step (StrafeLeft / StrafeRight)
    bh_leg_len = {}
    for side in ("_l", "_r"):
        lt = float(np.linalg.norm(bh_heads["calf" + side] - bh_heads["thigh" + side]))
        lc = float(np.linalg.norm(bh_heads["foot" + side] - bh_heads["calf" + side]))
        bh_leg_len[side] = (lt, lc)
    # Measure exact standing ankle Z in Idle frame 0 so crab-step feet stay planted flush on Z=0
    idle0_G = None

    # -----------------------------------------------------------------------
    # Helper: convert BriarHood.npz frame into Blender cm world delta mats
    # -----------------------------------------------------------------------
    def eval_bh_frame(npz_frame: np.ndarray) -> dict[str, np.ndarray]:
        """Return world matrix G_bl[bone] (4x4) for all 71 BriarHood bones."""
        out = {}
        for bn in bh["bone_order"]:
            j = npz_idx[bn]
            m34 = npz_frame[j]
            m4 = np.eye(4, dtype=np.float64)
            m4[:3, :] = m34
            delta_bl = C_NPZ @ m4 @ CI_NPZ
            out[bn] = delta_bl @ bone_rest[bn]
        return out

    idle0_G = eval_bh_frame(npz["Idle"][0])
    ankle_ground_z = {
        "_l": float(idle0_G["foot_l"][2, 3]),
        "_r": float(idle0_G["foot_r"][2, 3]),
    }

    # -----------------------------------------------------------------------
    # Helper: solve both arms + 30 fingers + 6 sleeve bones directly from WPN_root pose!
    # -----------------------------------------------------------------------
    def solve_arms_from_gun(G: dict[str, np.ndarray], sh_l: np.ndarray, sh_r: np.ndarray,
                            pole_r: np.ndarray, pole_l: np.ndarray,
                            left_grip_extra_local: np.ndarray | None = None):
        G_wpn = G["WPN_root"]
        R_wpn = G_wpn[:3, :3]
        p_wpn = G_wpn[:3, 3]
        # Note: in map_725_rest_mat, WPN_root rotation has ROT_Z180 applied on left of Manny WPN_root rotation,
        # so R_wpn @ (inv_wpn_idle0[:3,:3] @ v) maps a vector v in 725 gun-local coords directly into current BH world!
        max_l = 0.0
        max_r = 0.0
        clamped = 0
        for side, pole in (("_r", pole_r), ("_l", pole_l)):
            sh_pos = sh_r if side == "_r" else sh_l
            h_name = "hand" + side
            hl = gun_local_hands[side]
            F_palm_bh = R_wpn @ hl["F_in_wpn"]
            p_loc = hl["p_in_wpn"].copy()
            if side == "_l" and left_grip_extra_local is not None:
                p_loc = p_loc + left_grip_extra_local
            p_grip_bh = p_wpn + R_wpn @ p_loc - F_palm_bh[:, 2] * 0.35
            dR_hand_bh = F_palm_bh @ bh_palm_rest[side].T
            wrist_target = p_grip_bh - dR_hand_bh @ bh_palm_center_local[side]

            l1, l2 = bh_arm_len[side]
            elbow, wrist_eff, ext, was_clamped = solve_two_bone_ik(sh_pos, wrist_target, l1, l2, pole)
            if side == "_l":
                max_l = max(max_l, ext)
            else:
                max_r = max(max_r, ext)
            if was_clamped:
                clamped += 1

            ua_rest = bh_heads["lowerarm" + side] - bh_heads["upperarm" + side]
            fa_rest = bh_heads["hand" + side] - bh_heads["lowerarm" + side]
            dR_ua = shortest_rot(ua_rest, elbow - sh_pos)
            dR_fa = shortest_rot(fa_rest, wrist_eff - elbow)

            rel_w = rotvec_from_mat(dR_hand_bh @ dR_fa.T)
            fa_axis = unit(wrist_eff - elbow)
            twist_rot = rot_from_rotvec(fa_axis * float(np.dot(fa_axis, rel_w)) * 0.77)
            dR_tw = twist_rot @ dR_fa

            def make_delta_mat(bname, dR, pos):
                M = np.eye(4, dtype=np.float64)
                M[:3, :3] = dR @ bone_rest[bname][:3, :3]
                M[:3, 3] = pos
                return M

            G["upperarm" + side] = make_delta_mat("upperarm" + side, dR_ua, sh_pos)
            G["lowerarm" + side] = make_delta_mat("lowerarm" + side, dR_fa, elbow)
            tw_pos = elbow + dR_fa @ (bh_heads["lowerarm_twist" + side] - bh_heads["lowerarm" + side])
            G["lowerarm_twist" + side] = make_delta_mat("lowerarm_twist" + side, dR_tw, tw_pos)
            G[h_name] = make_delta_mat(h_name, dR_hand_bh, wrist_eff)

            # 6 Sleeve corrective bones
            u_dir = unit(ua_rest)
            l_dir = unit(fa_rest)
            dR_mid = slerp_rot(dR_ua, dR_fa, 0.50)
            diff_v = dR_ua @ u_dir - dR_fa @ l_dir
            bend_ang = math.acos(float(np.clip(np.dot(dR_ua @ u_dir, dR_fa @ l_dir), -1.0, 1.0)))
            lift = unit(diff_v) * smoothstep(0.37, 1.75, bend_ang) * 1.9 if np.linalg.norm(diff_v) > 1e-6 else np.zeros(3)
            dR_roll1 = slerp_rot(dR_fa, dR_tw, 0.53)
            dR_roll2 = slerp_rot(dR_fa, dR_tw, 1.15)
            for hlab, dR_h, extra_lift in (
                ("elbow_fold", dR_mid, lift),
                ("sleeve_roll", dR_roll1, np.zeros(3)),
                ("cuff_roll", dR_roll2, np.zeros(3)),
            ):
                hn = hlab + side
                rel_e = bh_heads[hn] - bh_heads["lowerarm" + side]
                G[hn] = make_delta_mat(hn, dR_h, elbow + dR_h @ rel_e + extra_lift)

            # 15 finger joints per hand locked to idle grip
            for pref in FINGER_PREFIXES:
                par_name = h_name
                par_dR = dR_hand_bh
                for seg in ("01", "02", "03"):
                    fn = f"{pref}_{seg}{side}"
                    F_f_bh = R_wpn @ gun_local_fingers[fn]
                    dR_f_bh = F_f_bh @ bh_finger_basis_rest[fn].T
                    rel_head = bh_heads[fn] - bh_heads[par_name]
                    f_pos = G[par_name][:3, 3] + par_dR @ rel_head
                    G[fn] = make_delta_mat(fn, dR_f_bh, f_pos)
                    par_name = fn
                    par_dR = dR_f_bh
        return max_l, max_r, clamped

    # -----------------------------------------------------------------------
    # Helper: 3P-Native Zero-Clipping Two-Handed Cross-Bar Shotgun Shove-Smash (MeleeBash)
    # -----------------------------------------------------------------------
    def build_melee_bash_3p():
        """74 frames @ 60 Hz (1.233s), impact at frame 24 (0.400s).

        100% 3P-authored cross-body shotgun ram/shove: keeps the 725 horizontal across the
        front of the body well outside the torso/apron (ZERO arm or barrel clipping!),
        winds up right (f=0..16), explodes straight forward-left with both arms (f=16..26),
        holds heavy shove follow-through (f=26..36), and smoothly recovers to Idle[0] (f=36..73).
        """
        F = 74
        frames_out = []
        inv_wpn_rest = np.linalg.inv(bone_rest["WPN_root"])

        # Reference WPN_root pose at Idle[0] (so frame 0 & frame 73 blend seamlessly with Idle!)
        idle_ref_G = clips["Idle"][0]
        wpn_idle_pos = idle_ref_G["WPN_root"][:3, 3].copy()
        wpn_idle_rot = idle_ref_G["WPN_root"][:3, :3].copy()
        sh_idle_mid = 0.5 * (idle_ref_G["upperarm_l"][:3, 3] + idle_ref_G["upperarm_r"][:3, 3])
        wpn_idle_rel = wpn_idle_pos - sh_idle_mid

        # Key pose definitions (relative to live shoulder midpoint sh_mid_bh, plus spine yaw/pitch/pelvis shift):
        # Remember BriarHood Blender space: -Y = forward, +Z = up, -X = right, +X = left.
        # Turning right = negative Z rot; pitching forward = negative X rot!
        def key_params(fi: int):
            if fi <= 16:
                # Phase 1: Windup — step/twist right (+32 deg right), pull shotgun cleanly out to front-right!
                a = smoothstep(0.0, 1.0, fi / 16.0)
                yaw_r = 18.0 + 16.0 * a          # 18 -> 34 deg right torso windup
                pitch = 0.0 + 5.0 * a            # slight upright brace
                pelv_y = 0.0 + 4.0 * a           # draw weight back +4 cm
                pelv_x = 0.0 - 4.0 * a           # shift weight slightly right
                # Gun: stays WELL IN FRONT of chest and shifts right (-X) + turns cleanly across front-left
                gun_dx = -11.5 * a               # shifts right outside right ribs
                gun_dy = -1.5 * a                # stays cleanly forward (zero stock-into-chest touch!)
                gun_dz = 2.5 * a                 # chest level
                gun_yaw = 28.0 * a               # +28 deg Z rotates -Y barrel toward +X (across front-left!)
                gun_pitch = 9.0 * a              # slight muzzle-up guard angle
                gun_roll = -12.0 * a             # cant receiver slightly outward
            elif fi <= 26:
                # Phase 2: Explosive Cross-Bar Shove-Smash (impact @ f=24!)
                a = smoothstep(0.0, 1.0, (fi - 16.0) / 10.0)
                yaw_r = 34.0 - 54.0 * a          # whip 34 deg right -> -20 deg left!
                pitch = 5.0 - 16.0 * a           # drive torso forward -11 deg into shove!
                pelv_y = 4.0 - 16.0 * a          # drive hips -12 cm forward into target!
                pelv_x = -4.0 + 7.0 * a          # shift weight left-forward
                # Gun surges straight FORWARD (both elbows stay ~140 deg strong bent -> ZERO IK clamp!)
                gun_dx = -11.5 + 15.5 * a        # sweeps right -> front-left (+4 cm)
                gun_dy = -1.5 - 11.5 * a         # surges -13 cm forward relative to forward-driving shoulders!
                gun_dz = 2.5 + 3.0 * a           # drives straight into player's chest height
                gun_yaw = 28.0 + 30.0 * a        # +58 deg cross-bar horizontal ram!
                gun_pitch = 9.0 - 12.0 * a       # snaps level (-3 deg) on impact
                gun_roll = -12.0 + 5.0 * a       # stout broadside receiver forward
            elif fi <= 38:
                # Phase 3: Heavy impact follow-through hold with slight recoil settle
                a = smoothstep(0.0, 1.0, (fi - 26.0) / 12.0)
                yaw_r = -20.0 + 4.0 * a
                pitch = -11.0 + 3.0 * a
                pelv_y = -12.0 + 4.0 * a
                pelv_x = 3.0 - 1.0 * a
                gun_dx = 4.0 - 1.0 * a
                gun_dy = -13.0 + 3.0 * a
                gun_dz = 5.5 - 1.5 * a
                gun_yaw = 58.0 - 6.0 * a
                gun_pitch = -3.0 + 1.5 * a
                gun_roll = -7.0 + 2.0 * a
            else:
                # Phase 4: Smooth recovery to Idle[0]
                a = smoothstep(0.0, 1.0, (fi - 38.0) / float(F - 1 - 38))
                yaw_r = -16.0 * (1.0 - a) + 18.0 * a
                pitch = -8.0 * (1.0 - a)
                pelv_y = -8.0 * (1.0 - a)
                pelv_x = 2.0 * (1.0 - a)
                gun_dx = 3.0 * (1.0 - a)
                gun_dy = -10.0 * (1.0 - a)
                gun_dz = 4.0 * (1.0 - a)
                gun_yaw = 52.0 * (1.0 - a)
                gun_pitch = -1.5 * (1.0 - a)
                gun_roll = -5.0 * (1.0 - a)
            return yaw_r, pitch, pelv_x, pelv_y, gun_dx, gun_dy, gun_dz, gun_yaw, gun_pitch, gun_roll

        max_ext_l = 0.0
        max_ext_r = 0.0
        clamped_cnt = 0
        min_arm_clear = 999.0
        min_gun_clear = 999.0

        # Anchor foot stances cleanly on ground (slight combat brace)
        base_idle = eval_bh_frame(npz["Idle"][0])

        for fi in range(F):
            yaw_r, pitch, pelv_x, pelv_y, gdx, gdy, gdz, gyaw, gpitch, groll = key_params(fi)
            G = {bn: m.copy() for bn, m in base_idle.items()}

            # Shift pelvis smoothly & keep feet planted with 2-Bone leg IK!
            pelv_shift = np.array([pelv_x, pelv_y, -abs(pelv_y) * 0.15], dtype=np.float64)
            G["pelvis"][:3, 3] += pelv_shift
            # Apply subtle pelvis yaw into the shove
            p_piv = G["pelvis"][:3, 3].copy()
            dR_pelv = rot_z(-(yaw_r - 18.0) * 0.30)
            T_p = np.eye(4); T_p[:3, :3] = dR_pelv; T_p[:3, 3] = p_piv - dR_pelv @ p_piv
            G["pelvis"] = T_p @ G["pelvis"]
            for sub in ("belt_satchel", "apron_l", "hem_l", "coat_l", "apron_r", "hem_r", "coat_r"):
                par = bone_parent[sub]
                rel = np.linalg.inv(base_idle[par]) @ base_idle[sub]
                G[sub] = G[par] @ rel

            # Keep both feet firmly planted on Z=0 via 2-Bone leg IK
            for side, sign in (("_l", 1.0), ("_r", -1.0)):
                hip_pos = (G["pelvis"] @ (np.linalg.inv(base_idle["pelvis"]) @ base_idle["thigh" + side]))[:3, 3]
                foot_pos = base_idle["foot" + side][:3, 3].copy()
                # Subtle forward step on left foot during bash!
                if side == "_l":
                    step_a = smoothstep(8.0, 22.0, float(fi)) * (1.0 - smoothstep(42.0, 68.0, float(fi)))
                    foot_pos[1] -= 10.0 * step_a
                    foot_pos[2] += 5.0 * math.sin(math.pi * smoothstep(8.0, 22.0, float(fi))) if 8 <= fi <= 22 else 0.0
                lt, lc = bh_leg_len[side]
                knee, foot_eff, _, _ = solve_two_bone_ik(hip_pos, foot_pos, lt, lc, np.array([sign * 0.25, -1.0, 0.0]))
                th_rest = bh_heads["calf" + side] - bh_heads["thigh" + side]
                ca_rest = bh_heads["foot" + side] - bh_heads["calf" + side]
                dR_th = shortest_rot(th_rest, knee - hip_pos)
                dR_ca = shortest_rot(ca_rest, foot_eff - knee)
                G["thigh" + side] = np.eye(4); G["thigh" + side][:3, :3] = dR_th @ bone_rest["thigh" + side][:3, :3]; G["thigh" + side][:3, 3] = hip_pos
                G["calf" + side] = np.eye(4); G["calf" + side][:3, :3] = dR_ca @ bone_rest["calf" + side][:3, :3]; G["calf" + side][:3, 3] = knee
                G["foot" + side][:3, 3] = foot_eff
                rel_ball = np.linalg.inv(base_idle["foot" + side]) @ base_idle["ball" + side]
                G["ball" + side] = G["foot" + side] @ rel_ball

            # Propagate spine chain cleanly with bladed yaw + forward shove pitch
            spine_rem_yaw = yaw_r - (yaw_r - 18.0) * 0.30
            for sname, frac in (("spine_01", 0.25), ("spine_02", 0.35), ("spine_03", 0.40)):
                par = bone_parent[sname]
                rel = np.linalg.inv(base_idle[par]) @ base_idle[sname]
                G[sname] = G[par] @ rel
                sp = G[sname][:3, 3].copy()
                dR_s = rot_z(-spine_rem_yaw * frac) @ rot_x(pitch * frac)
                T_s = np.eye(4); T_s[:3, :3] = dR_s; T_s[:3, 3] = sp - dR_s @ sp
                G[sname] = T_s @ G[sname]

            for child in ("neck_01", "head", "cowl", "clavicle_l", "bough_l", "clavicle_r", "bough_r"):
                par = bone_parent[child]
                rel = np.linalg.inv(base_idle[par]) @ base_idle[child]
                G[child] = G[par] @ rel

            # Counter-rotate head straight forward at the victim!
            for hname, cf in (("neck_01", 0.45), ("head", 0.55)):
                hp = G[hname][:3, 3].copy()
                dR_c = rot_z(yaw_r * cf) @ rot_x(-pitch * 0.7 * cf)
                T_c = np.eye(4); T_c[:3, :3] = dR_c; T_c[:3, 3] = hp - dR_c @ hp
                G[hname] = T_c @ G[hname]
                if hname == "neck_01":
                    G["head"] = G["neck_01"] @ (np.linalg.inv(base_idle["neck_01"]) @ base_idle["head"])
                if hname == "head":
                    G["cowl"] = G["head"] @ (np.linalg.inv(base_idle["head"]) @ base_idle["cowl"])

            # Splay boughs cleanly back so they never touch gun or shoulders
            for side, sign in (("_r", -1.0), ("_l", 1.0)):
                bn = "bough" + side
                bp = G[bn][:3, 3].copy()
                dR_b = rot_z(sign * -14.0) @ rot_y(sign * 12.0)
                T_b = np.eye(4); T_b[:3, :3] = dR_b; T_b[:3, 3] = bp - dR_b @ bp
                G[bn] = T_b @ G[bn]

            sh_l = (G["clavicle_l"] @ (np.linalg.inv(bone_rest["clavicle_l"]) @ bone_rest["upperarm_l"]))[:3, 3]
            sh_r = (G["clavicle_r"] @ (np.linalg.inv(bone_rest["clavicle_r"]) @ bone_rest["upperarm_r"]))[:3, 3]
            sh_mid = 0.5 * (sh_l + sh_r)

            # Place 725 gun strictly IN FRONT of chest!
            R_gun_delta = rot_z(gyaw) @ rot_x(gpitch) @ rot_y(groll)
            G_wpn = np.eye(4, dtype=np.float64)
            G_wpn[:3, :3] = R_gun_delta @ wpn_idle_rot
            G_wpn[:3, 3] = sh_mid + wpn_idle_rel + np.array([gdx, gdy, gdz], dtype=np.float64)
            G["WPN_root"] = G_wpn
            for gn in GUN_BONES[1:]:
                if gn in ("AP_Round2", "AP_Round3"):
                    M_hide = np.eye(4, dtype=np.float64)
                    M_hide[:3, :3] = G_wpn[:3, :3] * 0.0005
                    M_hide[:3, 3] = G_wpn[:3, 3]
                    G[gn] = M_hide
                else:
                    G[gn] = G_wpn @ (inv_wpn_rest @ bone_rest[gn])

            # Wide outward elbow poles guarantee arms flare OUTSIDE chest/apron on every single frame!
            pole_r = np.array([-0.96, 0.28, -0.52], dtype=np.float64)
            pole_l = np.array([0.96, 0.25, -0.58], dtype=np.float64)
            el, er, cl = solve_arms_from_gun(G, sh_l, sh_r, pole_r, pole_l)
            max_ext_l = max(max_ext_l, el)
            max_ext_r = max(max_ext_r, er)
            clamped_cnt += cl

            # Quantitative torso clearance check (chest core cylinder centered on spine_02..spine_03, radius ~18 cm)
            chest_c = 0.5 * (G["spine_02"][:3, 3] + G["spine_03"][:3, 3])
            chest_c[1] -= 4.0  # slight anterior offset of chest front
            for pt in (G["lowerarm_l"][:3, 3], G["lowerarm_r"][:3, 3], G["hand_l"][:3, 3], G["hand_r"][:3, 3],
                       0.5 * (G["lowerarm_l"][:3, 3] + G["hand_l"][:3, 3]), 0.5 * (G["lowerarm_r"][:3, 3] + G["hand_r"][:3, 3])):
                d_xy = float(np.linalg.norm(pt[:2] - chest_c[:2]))
                min_arm_clear = min(min_arm_clear, d_xy - 18.0)
            muz = G["WPN_SOCKET_Muzzle"][:3, 3]
            wpn_p = G["WPN_root"][:3, 3]
            gun_dir = unit(muz - wpn_p)
            for s_cm in (-28.0, -14.0, 0.0, 20.0, 45.0, 70.0):
                gp = wpn_p + gun_dir * s_cm
                d_xy = float(np.linalg.norm(gp[:2] - chest_c[:2]))
                min_gun_clear = min(min_gun_clear, d_xy - 18.0)

            frames_out.append(G)

        print(
            f"  3P MeleeBash ({F:3d}f): max_ext L={max_ext_l:.3f} R={max_ext_r:.3f} clamped={clamped_cnt} "
            f"min_arm_clear={min_arm_clear:+.1f}cm min_gun_clear={min_gun_clear:+.1f}cm",
            flush=True,
        )
        return frames_out, {
            "frames": F,
            "impact_frame": 24,
            "max_ext_l": round(max_ext_l, 4),
            "max_ext_r": round(max_ext_r, 4),
            "clamped": clamped_cnt,
            "min_arm_clear_cm": round(min_arm_clear, 2),
            "min_gun_clear_cm": round(min_gun_clear, 2),
        }

    # -----------------------------------------------------------------------
    # Helper: Lateral Crab-Step Loops (StrafeLeft / StrafeRight) & Backpedal Loop
    # -----------------------------------------------------------------------
    def build_strafe_clip(clip_id: str, direction_sign: float):
        """60 frames @ 60 Hz (1.00s) seamless lateral crab-step loop.
        direction_sign = +1.0 -> StrafeLeft (+X), -1.0 -> StrafeRight (-X).
        Upper body keeps 725 leveled forward at combat ready!
        """
        F = 60
        D_aim, scl_aim = loader725.load("idle")
        D_aim_r, scl_aim_r = resample_725_track(D_aim, scl_aim, F, periodic=True)
        base_idle = eval_bh_frame(npz["Idle"][0])
        sh_anchor_0 = 0.5 * (m_pos(D_aim_r[0], "upperarm_l") + m_pos(D_aim_r[0], "upperarm_r"))

        frames_out = []
        max_l = 0.0
        max_r = 0.0
        clamped_cnt = 0
        stride_x = 38.0  # lateral stride amplitude (matches ~190-220 cm/s crab-walk!)

        for fi in range(F):
            t = fi / float(F)
            u = 2.0 * math.pi * t
            G = {bn: m.copy() for bn, m in base_idle.items()}

            # Pelvis: crouched wide combat stance (-4 cm Z), subtle rhythmic lateral sway & vertical bob
            bob_z = -4.5 + 2.4 * abs(math.sin(u))
            sway_x = direction_sign * 3.5 * math.sin(u)
            G["pelvis"][:3, 3] = base_idle["pelvis"][:3, 3] + np.array([sway_x, 0.0, bob_z], dtype=np.float64)
            # Slight hip roll into direction of travel
            p_piv = G["pelvis"][:3, 3].copy()
            dR_pelv = rot_y(direction_sign * -3.5 * math.sin(u))
            T_p = np.eye(4); T_p[:3, :3] = dR_pelv; T_p[:3, 3] = p_piv - dR_pelv @ p_piv
            G["pelvis"] = T_p @ G["pelvis"]

            # Solve both legs for clean non-crossing lateral crab-step!
            # Leading leg steps out first (phase 0), trailing leg pulls in (phase 0.5).
            for side, sign in (("_l", 1.0), ("_r", -1.0)):
                is_lead = (sign * direction_sign) > 0.0
                ph = (t if is_lead else (t + 0.5)) % 1.0
                # Stance: ph in [0, 0.52] -> foot sweeps from +half_stride to -half_stride relative to hips (grounded!)
                # Swing:  ph in [0.52, 1.0] -> foot lifts +12 cm and steps from -half_stride to +half_stride!
                if ph <= 0.52:
                    s = ph / 0.52
                    x_off = direction_sign * (0.5 - s) * stride_x
                    z_lift = 0.0
                else:
                    s = (ph - 0.52) / 0.48
                    x_off = direction_sign * (-0.5 + smoothstep(0.0, 1.0, s)) * stride_x
                    z_lift = 12.5 * math.sin(math.pi * s)

                # Base wide foot stance (never lets feet cross X=0!)
                base_x = sign * 24.0
                foot_x = base_x + x_off
                if sign > 0:
                    foot_x = max(10.0, foot_x)
                else:
                    foot_x = min(-10.0, foot_x)
                foot_y = -6.0 if side == "_l" else 5.0  # staggered bladed stance!
                foot_z = ankle_ground_z[side] + z_lift

                hip_pos = (G["pelvis"] @ (np.linalg.inv(base_idle["pelvis"]) @ base_idle["thigh" + side]))[:3, 3]
                foot_target = np.array([foot_x, foot_y, foot_z], dtype=np.float64)
                lt, lc = bh_leg_len[side]
                knee, foot_eff, _, _ = solve_two_bone_ik(hip_pos, foot_target, lt, lc, np.array([sign * 0.38, -1.0, 0.0]))
                th_rest = bh_heads["calf" + side] - bh_heads["thigh" + side]
                ca_rest = bh_heads["foot" + side] - bh_heads["calf" + side]
                dR_th = shortest_rot(th_rest, knee - hip_pos)
                dR_ca = shortest_rot(ca_rest, foot_eff - knee)
                G["thigh" + side] = np.eye(4); G["thigh" + side][:3, :3] = dR_th @ bone_rest["thigh" + side][:3, :3]; G["thigh" + side][:3, 3] = hip_pos
                G["calf" + side] = np.eye(4); G["calf" + side][:3, :3] = dR_ca @ bone_rest["calf" + side][:3, :3]; G["calf" + side][:3, 3] = knee
                # Keep foot flat during stance, slight ankle flex in swing
                dR_ft = rot_z(-sign * 10.0) @ rot_y(direction_sign * -8.0 * (z_lift / 12.5))
                G["foot" + side] = np.eye(4); G["foot" + side][:3, :3] = dR_ft @ base_idle["foot" + side][:3, :3]; G["foot" + side][:3, 3] = foot_eff
                G["ball" + side] = G["foot" + side] @ (np.linalg.inv(base_idle["foot" + side]) @ base_idle["ball" + side])

                # Apron/coat cloth follows leg sway naturally
                for cloth in ("apron", "hem", "coat"):
                    cn = cloth + side
                    par = bone_parent[cn]
                    G[cn] = G[par] @ (np.linalg.inv(base_idle[par]) @ base_idle[cn])
                    cp = G[cn][:3, 3].copy()
                    dR_cl = rot_y(direction_sign * -6.0 * math.sin(u))
                    T_cl = np.eye(4); T_cl[:3, :3] = dR_cl; T_cl[:3, 3] = cp - dR_cl @ cp
                    G[cn] = T_cl @ G[cn]

            G["belt_satchel"] = G["pelvis"] @ (np.linalg.inv(base_idle["pelvis"]) @ base_idle["belt_satchel"])

            # Upper torso: bladed hunter combat stance aimed dead straight ahead (-Y)
            yaw_total = 19.0
            for sname, frac in (("spine_01", 0.25), ("spine_02", 0.35), ("spine_03", 0.40)):
                par = bone_parent[sname]
                G[sname] = G[par] @ (np.linalg.inv(base_idle[par]) @ base_idle[sname])
                sp = G[sname][:3, 3].copy()
                dR_s = rot_z(-yaw_total * frac) @ rot_x(-3.0 * frac)
                T_s = np.eye(4); T_s[:3, :3] = dR_s; T_s[:3, 3] = sp - dR_s @ sp
                G[sname] = T_s @ G[sname]

            for child in ("neck_01", "head", "cowl", "clavicle_l", "bough_l", "clavicle_r", "bough_r"):
                par = bone_parent[child]
                G[child] = G[par] @ (np.linalg.inv(base_idle[par]) @ base_idle[child])
            for hname, cf in (("neck_01", 0.45), ("head", 0.55)):
                hp = G[hname][:3, 3].copy()
                dR_c = rot_z(yaw_total * cf) @ rot_x(2.0 * cf)
                T_c = np.eye(4); T_c[:3, :3] = dR_c; T_c[:3, 3] = hp - dR_c @ hp
                G[hname] = T_c @ G[hname]
                if hname == "neck_01":
                    G["head"] = G["neck_01"] @ (np.linalg.inv(base_idle["neck_01"]) @ base_idle["head"])
                if hname == "head":
                    G["cowl"] = G["head"] @ (np.linalg.inv(base_idle["head"]) @ base_idle["cowl"])
            for side, sign in (("_r", -1.0), ("_l", 1.0)):
                bn = "bough" + side
                bp = G[bn][:3, 3].copy()
                dR_b = rot_z(sign * -10.0) @ rot_y(sign * 10.0)
                T_b = np.eye(4); T_b[:3, :3] = dR_b; T_b[:3, 3] = bp - dR_b @ bp
                G[bn] = T_b @ G[bn]

            sh_l = (G["clavicle_l"] @ (np.linalg.inv(bone_rest["clavicle_l"]) @ bone_rest["upperarm_l"]))[:3, 3]
            sh_r = (G["clavicle_r"] @ (np.linalg.inv(bone_rest["clavicle_r"]) @ bone_rest["upperarm_r"]))[:3, 3]
            sh_mid = 0.5 * (sh_l + sh_r)

            # Place 725 gun cleanly leveled forward (high-ready hunter stance while strafing!)
            off = np.array([-6.5, 8.5, -12.0 + 1.2 * math.sin(2.0 * u)], dtype=np.float64)
            for gn in GUN_BONES:
                j7 = loader725.idx[gn]
                M7 = D_aim_r[fi, j7] @ ap["manny_bones"][gn]["matrix_cm"]
                s_col = np.linalg.norm(M7[:3, :3], axis=0)
                if gn.startswith("AP_Round") and (scl_aim_r[fi, j7, 0] < 0.05 or s_col[0] < 0.05):
                    M_hide = np.eye(4); M_hide[:3, :3] = G["WPN_root"][:3, :3] * 0.0005; M_hide[:3, 3] = G["WPN_root"][:3, 3]
                    G[gn] = M_hide
                else:
                    R_pure = M7[:3, :3] / np.maximum(s_col[None, :], 1e-8)
                    M_bh = np.eye(4)
                    M_bh[:3, :3] = ROT_Z180[:3, :3] @ R_pure
                    d_pt = (M7[:3, 3] - sh_anchor_0) * GUN_SCALE
                    M_bh[:3, 3] = np.array([-d_pt[0], -d_pt[1], d_pt[2]], dtype=np.float64) + sh_mid + off
                    G[gn] = M_bh

            el, er, cl = solve_arms_from_gun(G, sh_l, sh_r, np.array([-0.85, 0.35, -0.78]), np.array([0.78, 0.35, -0.88]))
            max_l = max(max_l, el); max_r = max(max_r, er); clamped_cnt += cl
            frames_out.append(G)

        print(f"  Strafe {clip_id:12s} ({F:3d}f): max_ext L={max_l:.3f} R={max_r:.3f} clamped={clamped_cnt}", flush=True)
        return frames_out, {"frames": F, "max_ext_l": round(max_l, 4), "max_ext_r": round(max_r, 4), "clamped": clamped_cnt}

    def build_backpedal_clip():
        """64 frames @ 60 Hz (1.07s) seamless tactical backpedal (time-reversed Walk lower body + leveled 725)."""
        F = 64
        walk_rev = npz["Walk"][::-1].copy()
        walk_seq = resample_periodic_mats(walk_rev, F)
        D_idle_r, scl_idle_r = resample_725_track(D_idle725, scl_idle725, F, periodic=True)
        sh_anchor_0 = 0.5 * (m_pos(D_idle_r[0], "upperarm_l") + m_pos(D_idle_r[0], "upperarm_r"))

        frames_out = []
        max_l = 0.0; max_r = 0.0; clamped_cnt = 0
        for fi in range(F):
            G = eval_bh_frame(walk_seq[fi])
            orig_G = eval_bh_frame(walk_seq[fi])
            yaw_total = 19.0
            for sname, frac in (("spine_01", 0.25), ("spine_02", 0.35), ("spine_03", 0.40)):
                if sname != "spine_01":
                    par = bone_parent[sname]
                    G[sname] = G[par] @ (np.linalg.inv(orig_G[par]) @ G[sname])
                sp = G[sname][:3, 3].copy()
                dR_s = rot_z(-yaw_total * frac) @ rot_x(-4.0 * frac)
                T_s = np.eye(4); T_s[:3, :3] = dR_s; T_s[:3, 3] = sp - dR_s @ sp
                G[sname] = T_s @ G[sname]
            for child in ("neck_01", "head", "cowl", "clavicle_l", "bough_l", "clavicle_r", "bough_r"):
                par = bone_parent[child]
                G[child] = G[par] @ (np.linalg.inv(orig_G[par]) @ orig_G[child])
            for hname, cf in (("neck_01", 0.45), ("head", 0.55)):
                hp = G[hname][:3, 3].copy()
                dR_c = rot_z(yaw_total * cf) @ rot_x(3.0 * cf)
                T_c = np.eye(4); T_c[:3, :3] = dR_c; T_c[:3, 3] = hp - dR_c @ hp
                G[hname] = T_c @ G[hname]
                if hname == "neck_01":
                    G["head"] = G["neck_01"] @ (np.linalg.inv(orig_G["neck_01"]) @ orig_G["head"])
                if hname == "head":
                    G["cowl"] = G["head"] @ (np.linalg.inv(orig_G["head"]) @ orig_G["cowl"])
            for side, sign in (("_r", -1.0), ("_l", 1.0)):
                bn = "bough" + side
                bp = G[bn][:3, 3].copy()
                dR_b = rot_z(sign * -10.0) @ rot_y(sign * 10.0)
                T_b = np.eye(4); T_b[:3, :3] = dR_b; T_b[:3, 3] = bp - dR_b @ bp
                G[bn] = T_b @ G[bn]

            sh_l = (G["clavicle_l"] @ (np.linalg.inv(bone_rest["clavicle_l"]) @ bone_rest["upperarm_l"]))[:3, 3]
            sh_r = (G["clavicle_r"] @ (np.linalg.inv(bone_rest["clavicle_r"]) @ bone_rest["upperarm_r"]))[:3, 3]
            sh_mid = 0.5 * (sh_l + sh_r)
            off = np.array([-6.5, 9.0, -12.0], dtype=np.float64)
            for gn in GUN_BONES:
                j7 = loader725.idx[gn]
                M7 = D_idle_r[fi, j7] @ ap["manny_bones"][gn]["matrix_cm"]
                s_col = np.linalg.norm(M7[:3, :3], axis=0)
                if gn.startswith("AP_Round") and (scl_idle_r[fi, j7, 0] < 0.05 or s_col[0] < 0.05):
                    M_hide = np.eye(4); M_hide[:3, :3] = G["WPN_root"][:3, :3] * 0.0005; M_hide[:3, 3] = G["WPN_root"][:3, 3]
                    G[gn] = M_hide
                else:
                    R_pure = M7[:3, :3] / np.maximum(s_col[None, :], 1e-8)
                    M_bh = np.eye(4)
                    M_bh[:3, :3] = ROT_Z180[:3, :3] @ R_pure
                    d_pt = (M7[:3, 3] - sh_anchor_0) * GUN_SCALE
                    M_bh[:3, 3] = np.array([-d_pt[0], -d_pt[1], d_pt[2]], dtype=np.float64) + sh_mid + off
                    G[gn] = M_bh

            el, er, cl = solve_arms_from_gun(G, sh_l, sh_r, np.array([-0.85, 0.35, -0.78]), np.array([0.78, 0.35, -0.88]))
            max_l = max(max_l, el); max_r = max(max_r, er); clamped_cnt += cl
            frames_out.append(G)

        print(f"  Backpedal    ({F:3d}f): max_ext L={max_l:.3f} R={max_r:.3f} clamped={clamped_cnt}", flush=True)
        return frames_out, {"frames": F, "max_ext_l": round(max_l, 4), "max_ext_r": round(max_r, 4), "clamped": clamped_cnt}

    # -----------------------------------------------------------------------
    # Helper: fuse 725 gun + upper body onto BriarHood lower body
    # -----------------------------------------------------------------------
    def fuse_clip(
        clip_id: str,
        bh_base_clip: str,
        track725_name: str,
        target_frames: int | None = None,
        periodic: bool = True,
        chest_yaw_deg: float = 16.0,
        chest_pitch_deg: float = 0.0,
        gun_offset_bh: tuple[float, float, float] = (0.0, 12.0, -14.0),
        use_live_sh_anchor: bool = True,
        recoil_spine_curve: np.ndarray | None = None,
        melee_windup_frames: int = 0,
        settle_to_idle_frames: int = 0,
        override_lunge_y: np.ndarray | None = None,
    ):
        D725_raw, scl725_raw = loader725.load(track725_name)
        F725 = D725_raw.shape[0]
        if target_frames is None:
            target_frames = F725

        # Optional prepend windup for melee or append settle for FireDouble
        if melee_windup_frames > 0:
            # Blend from idle[0] -> melee[0] -> melee[10] windup -> melee[10..] full swing!
            # Actually melee_hit_01 f=0..10 is the pullback, f=11..15 is the bash!
            # Stretching f=0..10 smoothly across (melee_windup_frames + 10) gives readable boss telegraph!
            F_pre = melee_windup_frames
            D_pre = np.zeros((F_pre, D725_raw.shape[1], 4, 4), dtype=np.float64)
            D_pre[:, :, 3, 3] = 1.0
            s_pre = np.zeros((F_pre, scl725_raw.shape[1], 3), dtype=np.float64)
            for k in range(F_pre):
                a = smoothstep(0.0, 1.0, k / float(F_pre))
                s_pre[k] = (1.0 - a) * scl_idle725[0] + a * scl725_raw[10]
                for j in range(D725_raw.shape[1]):
                    s0 = np.linalg.norm(D_idle725[0, j, :3, :3], axis=0)
                    s1 = np.linalg.norm(D725_raw[10, j, :3, :3], axis=0)
                    if s0[0] < 0.05 or s1[0] < 0.05:
                        D_pre[k, j] = D_idle725[0, j] if a < 0.5 else D725_raw[10, j]
                    else:
                        r0 = D_idle725[0, j, :3, :3] / s0[None, :]
                        r1 = D725_raw[10, j, :3, :3] / s1[None, :]
                        D_pre[k, j, :3, :3] = slerp_rot(r0, r1, a) * ((1.0 - a) * s0 + a * s1)[None, :]
                        D_pre[k, j, :3, 3] = (1.0 - a) * D_idle725[0, j, :3, 3] + a * D725_raw[10, j, :3, 3]
            D725 = np.concatenate([D_pre, D725_raw[10:]], axis=0)
            scl725 = np.concatenate([s_pre, scl725_raw[10:]], axis=0)
            target_frames = D725.shape[0]
        elif settle_to_idle_frames > 0:
            F_set = settle_to_idle_frames
            D_set = np.zeros((F_set, D725_raw.shape[1], 4, 4), dtype=np.float64)
            D_set[:, :, 3, 3] = 1.0
            s_set = np.zeros((F_set, scl725_raw.shape[1], 3), dtype=np.float64)
            for k in range(F_set):
                a = smoothstep(0.0, 1.0, (k + 1) / float(F_set))
                s_set[k] = (1.0 - a) * scl725_raw[-1] + a * scl_idle725[0]
                for j in range(D725_raw.shape[1]):
                    s0 = np.linalg.norm(D725_raw[-1, j, :3, :3], axis=0)
                    s1 = np.linalg.norm(D_idle725[0, j, :3, :3], axis=0)
                    if s0[0] < 0.05 or s1[0] < 0.05:
                        D_set[k, j] = D725_raw[-1, j] if a < 0.5 else D_idle725[0, j]
                    else:
                        r0 = D725_raw[-1, j, :3, :3] / s0[None, :]
                        r1 = D_idle725[0, j, :3, :3] / s1[None, :]
                        D_set[k, j, :3, :3] = slerp_rot(r0, r1, a) * ((1.0 - a) * s0 + a * s1)[None, :]
                        D_set[k, j, :3, 3] = (1.0 - a) * D725_raw[-1, j, :3, 3] + a * D_idle725[0, j, :3, 3]
            D725 = np.concatenate([D725_raw, D_set], axis=0)
            scl725 = np.concatenate([scl725_raw, s_set], axis=0)
            target_frames = D725.shape[0]
        else:
            D725, scl725 = resample_725_track(D725_raw, scl725_raw, target_frames, periodic=periodic)

        bh_seq = resample_periodic_mats(npz[bh_base_clip], target_frames)

        # Determine 725 anchor shoulder center for this clip (frame 0 shoulder midpoint)
        sh_anchor_0 = 0.5 * (m_pos(D725[0], "upperarm_l") + m_pos(D725[0], "upperarm_r"))
        if track725_name == "melee_hit_01":
            # Keep fixed idle anchor so the melee forward surge is preserved in full!
            sh_anchor_0 = idle_sh_mid_725

        frames_out = []
        max_ext_l = 0.0
        max_ext_r = 0.0
        clamped_count = 0

        for fi in range(target_frames):
            G = eval_bh_frame(bh_seq[fi])
            # 1. Apply bladed hunter torso yaw & optional recoil pitch around spine_01..03 while keeping head facing forward
            rec_pitch = float(recoil_spine_curve[fi]) if recoil_spine_curve is not None else 0.0
            yaw_total = chest_yaw_deg
            if track725_name == "melee_hit_01":
                # Dynamic torso twist: wind up right (+28 deg), whip left (-26 deg) at bash impact!
                if fi < melee_windup_frames:
                    a = smoothstep(0.0, 1.0, fi / max(1, melee_windup_frames))
                    yaw_total = 16.0 + 18.0 * a
                elif fi < melee_windup_frames + 8:
                    a = smoothstep(0.0, 1.0, (fi - melee_windup_frames) / 8.0)
                    yaw_total = 34.0 - 56.0 * a
                elif fi < melee_windup_frames + 35:
                    yaw_total = -22.0
                else:
                    a = smoothstep(0.0, 1.0, (fi - (melee_windup_frames + 35)) / max(1, target_frames - (melee_windup_frames + 35)))
                    yaw_total = -22.0 * (1.0 - a) + 16.0 * a

            # Apply incremental spine rotation cleanly along spine_01 -> spine_02 -> spine_03 -> neck_01 -> head
            # In BriarHood Blender space: -Y is forward, +Z is up, -X is right.
            # Positive Z rotation turns nose right? Wait: right-hand rule around +Z: (-Y) rotated by +theta around +Z -> (+X*sin, -Y*cos) = LEFT!
            # So turning chest RIGHT (right shoulder back, left shoulder forward) is NEGATIVE Z rotation!
            # Recoil backward (chest leans back away from -Y toward +Y) is POSITIVE X rotation!
            spine_pivots = [
                ("spine_01", 0.25),
                ("spine_02", 0.35),
                ("spine_03", 0.40),
            ]
            cum_rot = np.eye(3)
            for sname, frac in spine_pivots:
                p_orig = G[sname][:3, 3].copy()
                # Recompute current position if parent rotated
                if sname != "spine_01":
                    par = bone_parent[sname]
                    # Keep bone head attached to parent's updated transform
                    rel_h = np.linalg.inv(eval_bh_frame(bh_seq[fi])[par]) @ G[sname]
                    G[sname] = G[par] @ rel_h
                    p_orig = G[sname][:3, 3].copy()
                dR = rot_z(-yaw_total * frac) @ rot_x((chest_pitch_deg + rec_pitch) * frac)
                cum_rot = dR @ cum_rot
                # Rotate around p_orig
                T_piv = np.eye(4)
                T_piv[:3, :3] = dR
                T_piv[:3, 3] = p_orig - dR @ p_orig
                # Apply to sname and its rest of upper chain before re-solving arms
                G[sname] = T_piv @ G[sname]

            # Propagate updated spine_03 to neck_01, head, cowl, clavicles, boughs
            orig_G = eval_bh_frame(bh_seq[fi])
            for child in ("neck_01", "head", "cowl", "clavicle_l", "bough_l", "clavicle_r", "bough_r"):
                par = bone_parent[child]
                rel = np.linalg.inv(orig_G[par]) @ orig_G[child]
                G[child] = G[par] @ rel

            # Counter-rotate neck & head back toward dead-forward (-Y) so BriarHood stares straight down the barrels!
            for hname, counter_frac in (("neck_01", 0.45), ("head", 0.55)):
                hp = G[hname][:3, 3].copy()
                dR_c = rot_z(yaw_total * counter_frac) @ rot_x(-(chest_pitch_deg + rec_pitch * 0.6) * counter_frac)
                T_c = np.eye(4)
                T_c[:3, :3] = dR_c
                T_c[:3, 3] = hp - dR_c @ hp
                G[hname] = T_c @ G[hname]
                if hname == "neck_01":
                    rel_hd = np.linalg.inv(orig_G["neck_01"]) @ orig_G["head"]
                    G["head"] = G["neck_01"] @ rel_hd
                if hname == "head":
                    rel_cw = np.linalg.inv(orig_G["head"]) @ orig_G["cowl"]
                    G["cowl"] = G["head"] @ rel_cw

            # Splay shoulder twigs (bough_l / bough_r) gently back & outward so stock & sleeves have clean clearance!
            for side, sign in (("_r", -1.0), ("_l", 1.0)):
                bn = "bough" + side
                bp = G[bn][:3, 3].copy()
                dR_b = rot_z(sign * -10.0) @ rot_y(sign * 10.0)
                T_b = np.eye(4); T_b[:3, :3] = dR_b; T_b[:3, 3] = bp - dR_b @ bp
                G[bn] = T_b @ G[bn]

            # Subtle clavicle adjustment to hug gun stock & advance support shoulder
            for side, yaw_c, pitch_c in (("_l", -8.0, 0.0), ("_r", 4.0, 2.0)):
                cn = "clavicle" + side
                cp = G[cn][:3, 3].copy()
                dR_cl = rot_z(yaw_c) @ rot_x(pitch_c)
                T_cl = np.eye(4); T_cl[:3, :3] = dR_cl; T_cl[:3, 3] = cp - dR_cl @ cp
                G[cn] = T_cl @ G[cn]

            # Compute BriarHood live shoulder midpoint
            sh_l = (G["clavicle_l"] @ (np.linalg.inv(bone_rest["clavicle_l"]) @ bone_rest["upperarm_l"]))[:3, 3]
            sh_r = (G["clavicle_r"] @ (np.linalg.inv(bone_rest["clavicle_r"]) @ bone_rest["upperarm_r"]))[:3, 3]
            sh_mid_bh = 0.5 * (sh_l + sh_r)

            # 2. Compute mapping from 725 Blender cm -> BriarHood Blender cm for this frame
            if use_live_sh_anchor and track725_name in ("aim_idle", "fire_ads"):
                sh_anchor = 0.5 * (m_pos(D725[fi], "upperarm_l") + m_pos(D725[fi], "upperarm_r"))
            else:
                sh_anchor = sh_anchor_0

            lunge_y = float(override_lunge_y[fi]) if override_lunge_y is not None else 0.0
            off = np.array(gun_offset_bh, dtype=np.float64) + np.array([0.0, lunge_y, 0.0])

            def map_pt_725_to_bh(pt_725: np.ndarray) -> np.ndarray:
                d = (pt_725 - sh_anchor) * GUN_SCALE
                return np.array([-d[0], -d[1], d[2]], dtype=np.float64) + sh_mid_bh + off

            # 3. Place all 19 gun bones directly from 725 animated pose!
            for gn in GUN_BONES:
                j7 = loader725.idx[gn]
                M7 = D725[fi, j7] @ ap["manny_bones"][gn]["matrix_cm"]
                s_col = np.linalg.norm(M7[:3, :3], axis=0)
                if gn.startswith("AP_Round") and (scl725[fi, j7, 0] < 0.05 or s_col[0] < 0.05):
                    # Park hidden shells microscopically INSIDE WPN_root receiver (never dangling below waist in 3P!)
                    G_wpn = G["WPN_root"]
                    M_hide = np.eye(4, dtype=np.float64)
                    M_hide[:3, :3] = G_wpn[:3, :3] * 0.0005
                    M_hide[:3, 3] = G_wpn[:3, 3]
                    G[gn] = M_hide
                else:
                    R_pure = M7[:3, :3] / np.maximum(s_col[None, :], 1e-8)
                    M_bh = np.eye(4, dtype=np.float64)
                    M_bh[:3, :3] = ROT_Z180[:3, :3] @ R_pure
                    M_bh[:3, 3] = map_pt_725_to_bh(M7[:3, 3])
                    G[gn] = M_bh

            # 4. Solve BOTH arms (2-Bone IK) + wrists + ALL 30 FINGERS + 6 SLEEVE CORRECTIVE BONES!
            for side, sign, pole in (
                ("_r", -1.0, np.array([-0.82, 0.38, -0.78])),
                ("_l", 1.0, np.array([0.74, 0.38, -0.92])),
            ):
                sh_pos = sh_r if side == "_r" else sh_l
                h_name = "hand" + side
                jh7 = loader725.idx[h_name]
                M_hm = D725[fi, jh7] @ ap["manny_bones"][h_name]["matrix_cm"]
                dR_hm = D725[fi, jh7, :3, :3]
                # Normalize dR_hm in case of numeric drift
                dR_hm = dR_hm / np.maximum(np.linalg.norm(dR_hm, axis=0)[None, :], 1e-8)

                # Animated Manny palm basis & palm grip center in BriarHood world space
                F_palm_m_bh = ROT_Z180[:3, :3] @ (dR_hm @ loader725.palm_rest[side])
                p_grip_m7 = M_hm[:3, 3] + dR_hm @ loader725.palm_center_local[side]
                p_grip_bh = map_pt_725_to_bh(p_grip_m7)
                # Slight glove thickness relief (0.5 cm outward along palm normal so leather doesn't sink into steel/walnut)
                p_grip_bh = p_grip_bh - F_palm_m_bh[:, 2] * 0.35

                # BriarHood hand rotation delta from rest:
                dR_hand_bh = F_palm_m_bh @ bh_palm_rest[side].T
                wrist_target = p_grip_bh - dR_hand_bh @ bh_palm_center_local[side]

                l1, l2 = bh_arm_len[side]
                elbow, wrist_eff, ext, was_clamped = solve_two_bone_ik(sh_pos, wrist_target, l1, l2, pole)
                if side == "_l":
                    max_ext_l = max(max_ext_l, ext)
                else:
                    max_ext_r = max(max_ext_r, ext)
                if was_clamped:
                    clamped_count += 1

                # Compute upperarm & lowerarm rotations from rest segment vectors
                ua_rest = bh_heads["lowerarm" + side] - bh_heads["upperarm" + side]
                fa_rest = bh_heads["hand" + side] - bh_heads["lowerarm" + side]
                dR_ua = shortest_rot(ua_rest, elbow - sh_pos)
                dR_fa = shortest_rot(fa_rest, wrist_eff - elbow)

                # Forearm twist (77% axial wrist roll)
                rel_w = rotvec_from_mat(dR_hand_bh @ dR_fa.T)
                fa_axis = unit(wrist_eff - elbow)
                twist_rot = rot_from_rotvec(fa_axis * float(np.dot(fa_axis, rel_w)) * 0.77)
                dR_tw = twist_rot @ dR_fa

                def make_delta_mat(bname, dR, pos):
                    M = np.eye(4, dtype=np.float64)
                    M[:3, :3] = dR @ bone_rest[bname][:3, :3]
                    M[:3, 3] = pos
                    return M

                G["upperarm" + side] = make_delta_mat("upperarm" + side, dR_ua, sh_pos)
                G["lowerarm" + side] = make_delta_mat("lowerarm" + side, dR_fa, elbow)
                tw_pos = elbow + dR_fa @ (bh_heads["lowerarm_twist" + side] - bh_heads["lowerarm" + side])
                G["lowerarm_twist" + side] = make_delta_mat("lowerarm_twist" + side, dR_tw, tw_pos)
                G[h_name] = make_delta_mat(h_name, dR_hand_bh, wrist_eff)

                # 6 Sleeve corrective bones (exact sleeve_r5.py math in Blender cm space!)
                u_dir = unit(ua_rest)
                l_dir = unit(fa_rest)
                dR_mid = slerp_rot(dR_ua, dR_fa, 0.50)
                diff_v = dR_ua @ u_dir - dR_fa @ l_dir
                bend_ang = math.acos(float(np.clip(np.dot(dR_ua @ u_dir, dR_fa @ l_dir), -1.0, 1.0)))
                lift = unit(diff_v) * smoothstep(0.37, 1.75, bend_ang) * 1.9 if np.linalg.norm(diff_v) > 1e-6 else np.zeros(3)
                dR_roll1 = slerp_rot(dR_fa, dR_tw, 0.53)
                dR_roll2 = slerp_rot(dR_fa, dR_tw, 1.15)
                for hlab, dR_h, extra_lift in (
                    ("elbow_fold", dR_mid, lift),
                    ("sleeve_roll", dR_roll1, np.zeros(3)),
                    ("cuff_roll", dR_roll2, np.zeros(3)),
                ):
                    hn = hlab + side
                    rel_e = bh_heads[hn] - bh_heads["lowerarm" + side]
                    G[hn] = make_delta_mat(hn, dR_h, elbow + dR_h @ rel_e + extra_lift)

                # Retarget ALL 15 finger joints on this hand via anatomical phalanx basis!
                for pref in FINGER_PREFIXES:
                    par_name = h_name
                    par_dR = dR_hand_bh
                    for seg in ("01", "02", "03"):
                        fn = f"{pref}_{seg}{side}"
                        jfn7 = loader725.idx[fn]
                        dR_fm = D725[fi, jfn7, :3, :3]
                        dR_fm = dR_fm / np.maximum(np.linalg.norm(dR_fm, axis=0)[None, :], 1e-8)
                        # Manny's finger orientation expressed in Manny's rest phalanx basis -> mapped to BriarHood's!
                        F_fm_bh = ROT_Z180[:3, :3] @ (dR_fm @ loader725.finger_basis_rest[fn])
                        dR_f_bh = F_fm_bh @ bh_finger_basis_rest[fn].T
                        # Anchor knuckle head onto parent bone's live transform
                        rel_head = bh_heads[fn] - bh_heads[par_name]
                        f_pos = G[par_name][:3, 3] + par_dR @ rel_head
                        G[fn] = make_delta_mat(fn, dR_f_bh, f_pos)
                        par_name = fn
                        par_dR = dR_f_bh

            frames_out.append(G)

        print(
            f"  Fused {clip_id:12s} ({target_frames:3d}f): max_ext L={max_ext_l:.3f} R={max_ext_r:.3f} clamped={clamped_count}",
            flush=True,
        )
        return frames_out, {"frames": target_frames, "max_ext_l": round(max_ext_l, 4), "max_ext_r": round(max_ext_r, 4), "clamped": clamped_count}

    # -----------------------------------------------------------------------
    # Helper: reaction clips (Hit, Stun, Knockdown, GetUp, Death) from BriarHood.npz
    # -----------------------------------------------------------------------
    def build_reaction_clip(clip_id: str, drop_frame: int | None = None):
        seq = npz[clip_id]
        F = seq.shape[0]
        frames_out = []
        drop_wpn_world = None
        drop_vel = np.array([-35.0, -20.0, 15.0], dtype=np.float64)  # gentle toss to right-front on death
        for fi in range(F):
            G = eval_bh_frame(seq[fi])
            # Derive current hand_r anatomical palm frame
            R_hr = G["hand_r"][:3, :3] @ bone_rest["hand_r"][:3, :3].T
            F_palm_r = R_hr @ bh_palm_rest["_r"]
            p_grip_r = G["hand_r"][:3, 3] + R_hr @ bh_palm_center_local["_r"]

            if drop_frame is not None and fi >= drop_frame:
                # Physics-like ballistic settle of the dropped shotgun onto the floor (Z >= 7 cm)
                if drop_wpn_world is None:
                    drop_wpn_world = frames_out[-1]["WPN_root"].copy()
                dt = (fi - drop_frame) / 60.0
                pos = drop_wpn_world[:3, 3] + drop_vel * min(dt, 0.35) + np.array([0.0, 0.0, -490.0 * min(dt, 0.35) ** 2])
                if pos[2] < 7.5:
                    pos[2] = 7.5
                    # Flatten gun horizontally onto floor
                    a_flat = smoothstep(0.0, 0.28, dt)
                    # Lying flat on side along floor
                    R_flat = rot_z(-35.0) @ rot_y(88.0) @ bone_rest["WPN_root"][:3, :3]
                    R_cur = slerp_rot(drop_wpn_world[:3, :3], R_flat, a_flat)
                else:
                    R_cur = rot_x(min(dt * 140.0, 60.0)) @ drop_wpn_world[:3, :3]
                G_wpn = np.eye(4, dtype=np.float64)
                G_wpn[:3, :3] = R_cur
                G_wpn[:3, 3] = pos
            else:
                G_wpn = np.eye(4, dtype=np.float64)
                G_wpn[:3, :3] = F_palm_r @ wpn_rot_in_palm_r
                G_wpn[:3, 3] = p_grip_r + F_palm_r @ wpn_pos_in_palm_r
                # Clamp height above floor during Knockdown / GetUp so barrel doesn't clip below ground
                if G_wpn[2, 3] < 12.0:
                    G_wpn[2, 3] = 12.0

            G["WPN_root"] = G_wpn
            # Attach all 18 child gun bones rigidly in closed-breech idle state!
            inv_wpn_rest = np.linalg.inv(bone_rest["WPN_root"])
            for gn in GUN_BONES[1:]:
                if gn in ("AP_Round2", "AP_Round3"):
                    M_hide = np.eye(4, dtype=np.float64)
                    M_hide[:3, :3] = G_wpn[:3, :3] * 0.0005
                    M_hide[:3, 3] = G_wpn[:3, 3]
                    G[gn] = M_hide
                else:
                    rel = inv_wpn_rest @ bone_rest[gn]
                    G[gn] = G_wpn @ rel
            frames_out.append(G)
        print(f"  Reaction {clip_id:12s} ({F:3d}f) drop_frame={drop_frame}", flush=True)
        return frames_out, {"frames": F, "drop_frame": drop_frame}

    # -----------------------------------------------------------------------
    # Generate all 13 animation clips!
    # -----------------------------------------------------------------------
    print("[2/5] Solving all 13 fused animations @ 60 Hz...", flush=True)
    # Spine recoil curves (degrees backward pitch)
    rec_single = np.zeros(81, dtype=np.float64)
    for f in range(81):
        rec_single[f] = 7.5 * math.exp(-((f - 6.0) / 4.5) ** 2) if f <= 26 else 0.0

    rec_double = np.zeros(65, dtype=np.float64)
    for f in range(65):
        rec_double[f] = 14.5 * math.exp(-((f - 6.0) / 5.8) ** 2) if f <= 36 else 0.0

    # Melee lunge offset curve (Y in BriarHood cm; -Y is forward)
    melee_windup = 14
    melee_total = melee_windup + (79 - 10)  # 83 frames = 1.383s, impact at frame 18-19!
    # Wait: in melee_hit_01 raw, peak forward velocity was at raw f=12..15.
    # With raw[10:] starting at fi=14, raw f=14 is fi = 14 + (14-10) = 18!
    # Let's stretch slightly so impact lands clearly around frame 20 (0.333s) with readable windup!
    lunge_melee = np.zeros(melee_total, dtype=np.float64)
    for f in range(melee_total):
        if f < melee_windup:
            lunge_melee[f] = 6.0 * smoothstep(0.0, 1.0, f / float(melee_windup))
        elif f < melee_windup + 7:
            a = smoothstep(0.0, 1.0, (f - melee_windup) / 7.0)
            lunge_melee[f] = 6.0 * (1.0 - a) - 10.0 * a
        else:
            a = smoothstep(0.0, 1.0, (f - (melee_windup + 7)) / float(melee_total - (melee_windup + 7)))
            lunge_melee[f] = -10.0 * (1.0 - a)

    clips = {}
    stats = {}

    clips["Idle"], stats["Idle"] = fuse_clip(
        "Idle", "Idle", "idle", target_frames=181, periodic=True,
        chest_yaw_deg=18.0, chest_pitch_deg=0.0,
        gun_offset_bh=(-5.5, 9.5, -14.5), use_live_sh_anchor=False,
    )
    clips["Walk"], stats["Walk"] = fuse_clip(
        "Walk", "Walk", "walk_loop", target_frames=85, periodic=True,
        chest_yaw_deg=17.0, chest_pitch_deg=1.0,
        gun_offset_bh=(-5.5, 9.5, -14.5), use_live_sh_anchor=False,
    )
    clips["Run"], stats["Run"] = fuse_clip(
        "Run", "Run", "sprint_loop", target_frames=49, periodic=True,
        chest_yaw_deg=10.0, chest_pitch_deg=4.0,
        gun_offset_bh=(-4.0, 14.0, -14.0), use_live_sh_anchor=False,
    )
    clips["AimIdle"], stats["AimIdle"] = fuse_clip(
        "AimIdle", "Idle", "aim_idle", target_frames=84, periodic=True,
        chest_yaw_deg=24.0, chest_pitch_deg=-2.0,
        gun_offset_bh=(-9.5, 5.5, -7.0), use_live_sh_anchor=True,
    )
    clips["FireSingle"], stats["FireSingle"] = fuse_clip(
        "FireSingle", "Idle", "fire_ads", target_frames=81, periodic=False,
        chest_yaw_deg=24.0, chest_pitch_deg=-2.0,
        gun_offset_bh=(-9.5, 5.5, -7.0), use_live_sh_anchor=True,
        recoil_spine_curve=rec_single,
    )
    clips["FireDouble"], stats["FireDouble"] = fuse_clip(
        "FireDouble", "Idle", "double", target_frames=None, periodic=False,
        chest_yaw_deg=24.0, chest_pitch_deg=-1.5,
        gun_offset_bh=(-8.5, 5.5, -8.5), use_live_sh_anchor=False,
        recoil_spine_curve=rec_double, settle_to_idle_frames=24,
    )
    clips["ReloadEmpty"], stats["ReloadEmpty"] = fuse_clip(
        "ReloadEmpty", "Idle", "reload_empty", target_frames=217, periodic=False,
        chest_yaw_deg=16.0, chest_pitch_deg=5.0,
        gun_offset_bh=(-4.5, 6.0, -17.5), use_live_sh_anchor=False,
    )
    clips["MeleeBash"], stats["MeleeBash"] = build_melee_bash_3p()
    clips["StrafeLeft"], stats["StrafeLeft"] = build_strafe_clip("StrafeLeft", +1.0)
    clips["StrafeRight"], stats["StrafeRight"] = build_strafe_clip("StrafeRight", -1.0)
    clips["Backpedal"], stats["Backpedal"] = build_backpedal_clip()
    clips["Hit"], stats["Hit"] = build_reaction_clip("Hit", drop_frame=None)
    clips["Stun"], stats["Stun"] = build_reaction_clip("Stun", drop_frame=None)
    clips["Knockdown"], stats["Knockdown"] = build_reaction_clip("Knockdown", drop_frame=None)
    clips["GetUp"], stats["GetUp"] = build_reaction_clip("GetUp", drop_frame=None)
    clips["Death"], stats["Death"] = build_reaction_clip("Death", drop_frame=24)

    # -----------------------------------------------------------------------
    # Build clean Blender 5.1 master scene (cm units, 60 Hz)
    # -----------------------------------------------------------------------
    print("[3/5] Assembling SK_BriarHoodShotgun master Blender scene...", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.render.fps = 60
    scene.render.fps_base = 1.0
    scene.name = "BriarHoodShotgun • R1"
    bpy.context.preferences.filepaths.save_version = 0

    arm_data = bpy.data.armatures.new("SKEL_BriarHoodShotgun")
    rig = bpy.data.objects.new("Armature", arm_data)
    scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    arm_data.display_type = "STICK"

    bpy.ops.object.mode_set(mode="EDIT")
    ebones = {}
    for bn in all_bone_order:
        eb = arm_data.edit_bones.new(bn)
        if bn in bh["bones"]:
            eb.head = Vector(bh["bones"][bn]["head"].tolist())
            eb.tail = Vector(bh["bones"][bn]["tail"].tolist())
            eb.matrix = Matrix(bone_rest[bn].tolist())
            eb.length = float(np.linalg.norm(bh["bones"][bn]["tail"] - bh["bones"][bn]["head"]))
        else:
            eb.head = Vector((0.0, 0.0, 0.0))
            eb.tail = Vector((0.0, 4.0, 0.0))
            eb.matrix = Matrix(bone_rest[bn].tolist())
            eb.length = 4.0
        eb.use_connect = False
        ebones[bn] = eb
    for bn in all_bone_order:
        par = bone_parent[bn]
        if par:
            ebones[bn].parent = ebones[par]
    bpy.ops.object.mode_set(mode="OBJECT")

    # Build unified SK_BriarHoodShotgun mesh (Body slot 0 + 7 AP725 slots 1..7)
    gun_verts_bh = np.array([map_725_rest_pt(p) for p in ap["verts_cm"]], dtype=np.float32)
    gun_norms_bh = (ap["norms"] @ ROT_Z180[:3, :3].T).astype(np.float32)

    body_v_count = len(bh["verts"])
    all_verts = np.vstack([bh["verts"], gun_verts_bh])
    all_polys = list(bh["polys"]) + [tuple(vi + body_v_count for vi in p) for p in ap["polys"]]
    all_mat_ids = np.concatenate([
        np.zeros(len(bh["polys"]), dtype=np.int32),
        ap["mat_ids"] + 1,
    ])
    all_uvs = np.vstack([bh["uvs"], ap["uvs"]])
    all_norms = np.vstack([bh["norms"], gun_norms_bh])
    all_weights = bh["weights"] + ap["weights"]

    mesh_data = bpy.data.meshes.new("SK_BriarHoodShotgun")
    mesh_data.from_pydata(all_verts.tolist(), [], all_polys)
    mesh_data.update()
    mesh_data.polygons.foreach_set("material_index", all_mat_ids.tolist())
    mesh_data.polygons.foreach_set("use_smooth", [True] * len(all_polys))
    uv_layer = mesh_data.uv_layers.new(name="UVMap")
    uv_layer.data.foreach_set("uv", all_uvs.astype(np.float32).ravel())
    mesh_data.normals_split_custom_set([tuple(n) for n in all_norms.tolist()])

    # Create preview materials with real packed textures for QA rendering
    mat_slot_names = ["M_BriarHood"] + ap["mat_names"]
    tex_map = {
        "M_BriarHood": BRIAR_TEX,
        "AP725_Walnut": AP725_TEX / "T_725_Walnut_BaseColor.png",
        "AP725_Bluing": AP725_TEX / "T_725_Bluing_BaseColor.png",
        "AP725_Chase": AP725_TEX / "T_725_Chase_BaseColor.png",
    }
    shell_colors = {
        "AP725_Hull": (0.45, 0.03, 0.02, 1.0),
        "AP725_Brass": (0.76, 0.45, 0.09, 1.0),
        "AP725_Primer": (0.12, 0.06, 0.04, 1.0),
        "AP725_Steel": (0.45, 0.42, 0.36, 1.0),
    }
    for mname in mat_slot_names:
        mat = bpy.data.materials.new(mname)
        mat.use_nodes = True
        nt = mat.node_tree
        bsdf = nt.nodes.get("Principled BSDF")
        if mname in tex_map and tex_map[mname].exists():
            img = bpy.data.images.load(str(tex_map[mname]), check_existing=True)
            img.pack()
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.image = img
            nt.links.new(tex_node.outputs["Color"], bsdf.inputs["Base Color"])
            if mname in ("AP725_Bluing", "AP725_Chase"):
                bsdf.inputs["Metallic"].default_value = 0.85
                bsdf.inputs["Roughness"].default_value = 0.32
            elif mname == "AP725_Walnut":
                bsdf.inputs["Roughness"].default_value = 0.38
            else:
                bsdf.inputs["Roughness"].default_value = 0.78
        elif mname in shell_colors:
            bsdf.inputs["Base Color"].default_value = shell_colors[mname]
            bsdf.inputs["Metallic"].default_value = 0.85 if mname in ("AP725_Brass", "AP725_Steel") else 0.05
            bsdf.inputs["Roughness"].default_value = 0.30
        mesh_data.materials.append(mat)

    mesh_obj = bpy.data.objects.new("SK_BriarHoodShotgun", mesh_data)
    scene.collection.objects.link(mesh_obj)
    vg_map = {bn: mesh_obj.vertex_groups.new(name=bn) for bn in all_bone_order}
    for vi, ws in enumerate(all_weights):
        for bn, w in ws:
            vg_map[bn].add([vi], w, "REPLACE")
    mod = mesh_obj.modifiers.new("Skin", "ARMATURE")
    mod.object = rig
    mod.use_deform_preserve_volume = False
    mesh_obj.parent = rig

    # Export SkeletalMesh FBX (no animation)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig
    sk_fbx = OUT_EXPORT / "SK_BriarHoodShotgun.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(sk_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        add_leaf_bones=False,
        apply_scale_options="FBX_SCALE_UNITS",
        bake_anim=False,
        mesh_smooth_type="FACE",
        path_mode="STRIP",
    )
    print(f"  Exported {sk_fbx.name} ({len(all_verts)} verts, {len(all_polys)} polys, {len(all_bone_order)} bones)", flush=True)

    # -----------------------------------------------------------------------
    # Bake & export all 13 LINEAR 60 Hz actions
    # -----------------------------------------------------------------------
    print("[4/5] Keyframing & exporting 13 60Hz FBX animations...", flush=True)
    mesh_obj.select_set(False)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

    rest_mats = {bn: arm_data.bones[bn].matrix_local.copy() for bn in all_bone_order}
    basis_mats = {}
    for bn in all_bone_order:
        par = bone_parent[bn]
        rel = rest_mats[par].inverted() @ rest_mats[bn] if par else rest_mats[bn]
        basis_mats[bn] = rel.inverted()

    rig.animation_data_create()
    actions = {}

    for clip_id, frame_list in clips.items():
        act_name = f"A_BriarHoodShotgun_{clip_id}"
        action = bpy.data.actions.new(act_name)
        action.use_fake_user = True
        actions[clip_id] = action
        rig.animation_data.action = action

        prev_q = {bn: None for bn in all_bone_order}
        for fi, G_frame in enumerate(frame_list):
            pose_m = {}
            for bn in all_bone_order:
                pb = rig.pose.bones[bn]
                pb.rotation_mode = "QUATERNION"
                g = Matrix(G_frame[bn].tolist())
                pose_m[bn] = g
                par = bone_parent[bn]
                local = basis_mats[bn] @ (pose_m[par].inverted() @ g if par else g)
                loc, rot_q, scl = local.decompose()
                if prev_q[bn] is not None and rot_q.dot(prev_q[bn]) < 0.0:
                    rot_q.negate()
                prev_q[bn] = rot_q.copy()
                if loc.length < 1e-4:
                    loc = Vector((0.0, 0.0, 0.0))
                pb.location = loc
                pb.rotation_quaternion = rot_q
                pb.scale = scl
                pb.keyframe_insert(data_path="location", frame=fi + 1, group=bn)
                pb.keyframe_insert(data_path="rotation_quaternion", frame=fi + 1, group=bn)
                if bn.startswith("AP_Round"):
                    pb.keyframe_insert(data_path="scale", frame=fi + 1, group=bn)

        # Enforce LINEAR interpolation (Blender 5.1 layered actions API)
        for layer in action.layers:
            for strip in layer.strips:
                for bag in strip.channelbags:
                    for fc in bag.fcurves:
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"

        scene.frame_start = 1
        scene.frame_end = len(frame_list)
        scene.frame_set(1)
        fbx_out = OUT_EXPORT / f"{act_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            object_types={"ARMATURE"},
            add_leaf_bones=False,
            apply_scale_options="FBX_SCALE_UNITS",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
        )
        print(f"  Exported {fbx_out.name} ({len(frame_list)} frames = {len(frame_list)/60.0:.2f}s)", flush=True)

    # Save master .blend
    rig.animation_data.action = actions["AimIdle"]
    scene.frame_start = 1
    scene.frame_end = len(clips["AimIdle"])
    scene.frame_set(1)
    master_blend = OUT_MASTER / "BriarHoodShotgun_R1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend), compress=True)
    print(f"  Saved master {master_blend}", flush=True)

    # -----------------------------------------------------------------------
    # Render 6-panel textured Visual QA Board (EEVEE Next / Cycles CPU)
    # -----------------------------------------------------------------------
    print("[5/5] Rendering 6-panel visual QA contact sheet...", flush=True)
    # Lighting + floor
    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.14, 0.16, 0.19, 1.0)
        bg.inputs["Strength"].default_value = 1.1

    def add_light(name, ltype, loc, rot_deg, energy, size=120.0):
        ld = bpy.data.lights.new(name, type=ltype)
        ld.energy = energy
        if ltype == "AREA":
            ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = tuple(math.radians(a) for a in rot_deg)
        return lo

    add_light("Key", "AREA", (-180.0, -240.0, 260.0), (55.0, 0.0, -35.0), 42000.0, 140.0)
    add_light("Fill", "AREA", (220.0, -180.0, 160.0), (68.0, 0.0, 48.0), 18000.0, 180.0)
    add_light("Rim", "AREA", (40.0, 220.0, 240.0), (125.0, 0.0, 10.0), 22000.0, 150.0)

    bpy.ops.mesh.primitive_plane_add(size=800.0, location=(0.0, 0.0, 0.0))
    floor = bpy.context.active_object
    fmat = bpy.data.materials.new("QAFloor")
    fmat.use_nodes = True
    fmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.10, 0.11, 1.0)
    fmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    floor.data.materials.append(fmat)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 48.0
    cam_d.clip_end = 5000.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim_cam(loc, target):
        cam.location = Vector(loc)
        d = Vector(target) - Vector(loc)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.image_settings.file_format = "PNG"

    shots = [
        ("01_Bash_Windup10", "MeleeBash", 10, (-150, -190, 145), (0, -28, 124)),
        ("02_Bash_Windup16", "MeleeBash", 16, (-150, -190, 145), (0, -28, 124)),
        ("03_Bash_Drive21",  "MeleeBash", 21, (-150, -190, 145), (0, -28, 124)),
        ("04_Bash_Hit24_34", "MeleeBash", 24, (-150, -190, 145), (0, -28, 124)),
        ("05_Bash_Hit24_Side", "MeleeBash", 24, (205, -45, 142), (0, -35, 126)),
        ("06_Bash_Hit24_Top", "MeleeBash", 24, (0, -110, 315), (0, -30, 124)),
        ("07_StrafeLeft_f15", "StrafeLeft", 15, (-145, -215, 130), (0, -15, 98)),
        ("08_StrafeRight_f15", "StrafeRight", 15, (145, -215, 130), (0, -15, 98)),
    ]
    panel_paths = []
    for tag, cname, fr, cloc, ctgt in shots:
        rig.animation_data.action = actions[cname]
        scene.frame_set(fr)
        bpy.context.view_layer.update()
        aim_cam(cloc, ctgt)
        p = OUT_RECEIPT / f"qa_{tag}.png"
        scene.render.filepath = str(p)
        bpy.ops.render.render(write_still=True)
        panel_paths.append(p)

    # Save individual panel list for stitching outside Blender
    board_path = OUT_RECEIPT / "qa_board_r1.png"
    (OUT_RECEIPT / "qa_panels.json").write_text(
        json.dumps([{"tag": tag, "clip": cname, "frame": fr, "path": str(p)} for (tag, cname, fr, _, _), p in zip(shots, panel_paths)], indent=2),
        encoding="utf-8",
    )

    # Save authoring receipt JSON
    receipt = {
        "version": "R1",
        "gun_scale": GUN_SCALE,
        "verts": int(len(all_verts)),
        "polys": int(len(all_polys)),
        "bones": int(len(all_bone_order)),
        "materials": mat_slot_names,
        "clips": stats,
        "qa_board": str(board_path),
        "master_blend": str(master_blend),
        "export_dir": str(OUT_EXPORT),
    }
    (OUT_RECEIPT / "authoring.json").write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"DONE! QA board: {board_path}", flush=True)


if __name__ == "__main__":
    build_all()
