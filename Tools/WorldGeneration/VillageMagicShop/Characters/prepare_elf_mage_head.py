"""Align and stitch Meshy_ElfMage_Head.glb seamlessly onto Kaitlin's 342-bone neck,
and color-calibrate lower-neck & hand skin textures to match the Meshy Elf's complexion.

Run via system Python:
  python D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageMagicShop/Characters/prepare_elf_mage_head.py

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage/Assembly/head_stitched.npz
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage/Textures/T_EM_{Head_BC,Head_N,Head_R,Head_M,Skin_head_BC,Skin_head_N,Skin_body_BC,Skin_body_N}.png
"""
from __future__ import annotations

import json
import math
import struct
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

PROJECT = Path("D:/FPS3D/FPSGAME")
NUN_IN = PROJECT / "SourceAssets/ChapelNun20261115/ProductionR1/Inputs"
R2_TEX = PROJECT / "SourceAssets/JasonStrong20261117/R2_LongLegs/textures"
PROD_MAGE = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsVillageMagicShop/Characters/Mage")
MESHY_GLB = PROD_MAGE / "MeshyHead/Meshy_ElfMage_Head.glb"
TEX_DIR = PROD_MAGE / "Textures"
ASM_DIR = PROD_MAGE / "Assembly"


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def quat_to_rot(qx: float, qy: float, qz: float, qw: float) -> np.ndarray:
    x2, y2, z2 = qx + qx, qy + qy, qz + qz
    xx, xy, xz = qx * x2, qx * y2, qx * z2
    yy, yz, zz = qy * y2, qy * z2, qz * z2
    wx, wy, wz = qw * x2, qw * y2, qw * z2
    return np.array(
        [
            [1.0 - (yy + zz), xy - wz, xz + wy],
            [xy + wz, 1.0 - (xx + zz), yz - wx],
            [xz - wy, yz + wx, 1.0 - (xx + yy)],
        ],
        dtype=np.float64,
    )


def load_glb(glb_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    raw = glb_path.read_bytes()
    if raw[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB header: {glb_path}")
    chunks = {}
    off = 12
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    def read_accessor(acc_idx: int) -> np.ndarray:
        acc = gltf["accessors"][acc_idx]
        bv = gltf["bufferViews"][acc["bufferView"]]
        comp_map = {5120: "<b", 5121: "<B", 5122: "<h", 5123: "<H", 5125: "<I", 5126: "<f"}
        dt = np.dtype(comp_map[acc["componentType"]])
        ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[acc["type"]]
        stride = bv.get("byteStride") or (dt.itemsize * ncomp)
        base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
        count = acc["count"]
        arr = np.empty((count, ncomp), dtype=dt)
        for c in range(ncomp):
            arr[:, c] = np.ndarray((count,), dtype=dt, buffer=bin_buf, offset=base + c * dt.itemsize, strides=(stride,))
        return arr[:, 0] if ncomp == 1 else arr

    TEX_DIR.mkdir(parents=True, exist_ok=True)
    if gltf.get("materials"):
        mat0 = gltf["materials"][0]
        pbr = mat0.get("pbrMetallicRoughness", {})
        for suffix, ref in [("BC", pbr.get("baseColorTexture")), ("N", mat0.get("normalTexture")), ("MR", pbr.get("metallicRoughnessTexture"))]:
            if not ref:
                continue
            img_info = gltf["images"][gltf["textures"][ref["index"]]["source"]]
            if "bufferView" not in img_info:
                continue
            bv = gltf["bufferViews"][img_info["bufferView"]]
            blob = bin_buf[bv.get("byteOffset", 0) : bv.get("byteOffset", 0) + bv["byteLength"]]
            im = Image.open(BytesIO(blob)).convert("RGB")
            if suffix == "MR":
                # Keep skin/hair non-plastic while preserving natural eye specular highlight
                r_arr = np.asarray(im.getchannel("G"), dtype=np.float32) / 255.0
                r_cal = np.clip(0.18 + r_arr * 0.82, 0.22, 0.92)
                Image.fromarray((r_cal * 255.0).astype(np.uint8), "L").save(TEX_DIR / "T_EM_Head_R.png", "PNG")
                im.getchannel("B").save(TEX_DIR / "T_EM_Head_M.png", "PNG")
            else:
                im.save(TEX_DIR / f"T_EM_Head_{suffix}.png", "PNG")

    node_mats = {}
    for node in gltf.get("nodes", []):
        m = np.eye(4, dtype=np.float64)
        if "matrix" in node:
            m = np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
        else:
            t = np.array(node.get("translation", [0.0, 0.0, 0.0]), dtype=np.float64)
            s = np.array(node.get("scale", [1.0, 1.0, 1.0]), dtype=np.float64)
            qx, qy, qz, qw = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
            m[:3, :3] = quat_to_rot(qx, qy, qz, qw) @ np.diag(s)
            m[:3, 3] = t
        if "mesh" in node:
            node_mats[node["mesh"]] = m

    all_p, all_n, all_u, all_f = [], [], [], []
    vert_off = 0
    for mi, mesh in enumerate(gltf["meshes"]):
        m = node_mats.get(mi, np.eye(4, dtype=np.float64))
        for prim in mesh["primitives"]:
            attrs = prim["attributes"]
            p = read_accessor(attrs["POSITION"]).astype(np.float64)
            p = (np.c_[p, np.ones(len(p))] @ m.T)[:, :3]
            n = unit(read_accessor(attrs["NORMAL"]).astype(np.float64) @ m[:3, :3].T) if "NORMAL" in attrs else np.zeros_like(p)
            u = read_accessor(attrs["TEXCOORD_0"]).astype(np.float64) if "TEXCOORD_0" in attrs else np.zeros((len(p), 2))
            f = read_accessor(prim["indices"]).astype(np.int64).reshape(-1, 3) if "indices" in prim else np.arange(len(p), dtype=np.int64).reshape(-1, 3)
            all_p.append(p)
            all_n.append(n)
            all_u.append(u)
            all_f.append(f + vert_off)
            vert_off += len(p)

    pos_g = np.vstack(all_p)
    norm_g = np.vstack(all_n)
    uv_g = np.vstack(all_u)
    tris_g = np.vstack(all_f)

    # Verified via 00_meshy_raw_diag.png: glTF (+X left, +Y up, +Z front) -> UE (+X left, +Y front, +Z up)
    pos_ue = np.column_stack([pos_g[:, 0], pos_g[:, 2], pos_g[:, 1]]) * 100.0
    norm_ue = unit(np.column_stack([norm_g[:, 0], norm_g[:, 2], norm_g[:, 1]]))
    return pos_ue, norm_ue, uv_g, tris_g


def crop_mesh_fn(p: np.ndarray, n: np.ndarray, uv: np.ndarray, w: list[dict[int, float]], f: np.ndarray, eval_fn):
    """Clip mesh keeping region where eval_fn(p) >= 0 and returning boundary ring vertex IDs."""
    dist = np.asarray(eval_fn(p), dtype=np.float64)
    inside = dist >= 0.0
    keep_tri = inside[f].all(axis=1)
    orig = np.flatnonzero(inside)
    reindex = np.full(len(inside), -1, dtype=np.int64)
    reindex[orig] = np.arange(len(orig))

    op = p[orig].tolist()
    on = n[orig].tolist()
    ou = uv[orig].tolist()
    ow = [dict(w[i]) for i in orig]
    of = reindex[f[keep_tri]].tolist()
    cross: dict[tuple[int, int], int] = {}
    edges: list[int] = []

    def interp_w(wa: dict[int, float], wb: dict[int, float], t: float) -> dict[int, float]:
        merged = {k: (1.0 - t) * v for k, v in wa.items()}
        for k, v in wb.items():
            merged[k] = merged.get(k, 0.0) + t * v
        pairs = sorted(merged.items(), key=lambda it: -it[1])[:8]
        s = sum(v for _, v in pairs)
        return {k: v / s for k, v in pairs if v / s > 1e-5} if s > 0 else dict(wa)

    def on_plane(i: int, j: int) -> int:
        key = (min(int(i), int(j)), max(int(i), int(j)))
        if key not in cross:
            denom = dist[i] - dist[j]
            t = 0.5 if abs(denom) < 1e-9 else float(dist[i] / denom)
            q = p[i] * (1.0 - t) + p[j] * t
            cross[key] = len(op)
            op.append(q.tolist())
            on.append(unit(n[i] * (1.0 - t) + n[j] * t).tolist())
            ou.append((uv[i] * (1.0 - t) + uv[j] * t).tolist())
            ow.append(interp_w(w[i], w[j], t))
        return cross[key]

    partial = inside[f].any(axis=1) & (~keep_tri)
    for tri in f[partial]:
        poly = []
        edge = []
        for a, b in zip(tri, np.roll(tri, -1)):
            if inside[a]:
                poly.append(int(reindex[a]))
            if inside[a] != inside[b]:
                q = on_plane(int(a), int(b))
                poly.append(q)
                edge.append(q)
        if len(edge) == 2:
            edges.extend(edge)
        for k in range(1, len(poly) - 1):
            of.append([poly[0], poly[k], poly[k + 1]])

    return np.asarray(op, np.float64), np.asarray(on, np.float64), np.asarray(ou, np.float64), ow, np.asarray(of, np.int64), edges


def ordered_ring(points: np.ndarray, ids: list[int], center: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unique = {tuple(np.round(points[i], 3)): int(i) for i in ids}
    ix = np.fromiter(unique.values(), dtype=np.int64)
    angles = np.arctan2(points[ix, 1] - center[1], points[ix, 0] - center[0])
    order = np.argsort(angles)
    return angles[order], ix[order]


def match_elf_skin_textures(meshy_bc_path: Path, neck_uvs: np.ndarray, native_neck_uvs: np.ndarray) -> None:
    """Calibrate MetaHuman skin base & normal textures to match the Meshy Elf's luminous fair porcelain skin."""
    def _load(p: Path) -> np.ndarray:
        return np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0

    def _save(arr: np.ndarray, p: Path) -> None:
        Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB").save(p, "PNG")

    def s2lin(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    def lin2s(c):
        return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.clip(c, 0.0, 1.0), 1.0 / 2.4) - 0.055)

    face_tex = _load(meshy_bc_path)
    fh, fw = face_tex.shape[:2]
    rows = np.clip((neck_uvs[:, 1] * fh).astype(int), 0, fh - 1)
    cols = np.clip((neck_uvs[:, 0] * fw).astype(int), 0, fw - 1)
    px = face_tex[rows, cols]
    # Keep strictly warm flesh pixels (R > B + 0.08, excluding any lavender collar or shadowed hair!)
    warm = (px[:, 0] > px[:, 2] + 0.08) & (px[:, 0] > 0.45)
    clean_px = px[warm] if int(warm.sum()) >= 6 else px
    target_srgb = np.percentile(clean_px, 60, axis=0)
    target_lin = s2lin(target_srgb)

    ref_head = _load(R2_TEX / "T_Jason_head.png")
    jh, jw = ref_head.shape[:2]
    nr = np.clip((native_neck_uvs[:, 1] * jh).astype(int), 0, jh - 1)
    nc = np.clip((native_neck_uvs[:, 0] * jw).astype(int), 0, jw - 1)
    ref_lin = s2lin(np.median(ref_head[nr, nc], axis=0))
    ratio = np.clip(target_lin / np.maximum(ref_lin, 0.01), 0.70, 1.85)

    for src_name, dst_name in (("T_Jason_body.png", "T_EM_Skin_body_BC.png"), ("T_Jason_head.png", "T_EM_Skin_head_BC.png")):
        src = _load(R2_TEX / src_name)
        # Preserve fine pore micro-detail while shifting hue/brightness smoothly to fair elf complexion
        tinted = lin2s(np.clip(s2lin(src) * ratio[None, None, :], 0.0, 1.0))
        _save(tinted, TEX_DIR / dst_name)

    for src_name, dst_name in (("T_Body_N.png", "T_EM_Skin_body_N.png"), ("T_Head_LOD2_N.png", "T_EM_Skin_head_N.png")):
        if (R2_TEX / src_name).exists():
            Image.open(R2_TEX / src_name).convert("RGB").save(TEX_DIR / dst_name, "PNG")

    print(f"EM_SKIN_MATCHED target_srgb={np.round(target_srgb, 3).tolist()} ratio={np.round(ratio, 3).tolist()} warm_px={int(warm.sum())}/{len(px)}", flush=True)


def main() -> None:
    ASM_DIR.mkdir(parents=True, exist_ok=True)
    orig_body = json.loads((NUN_IN / "native_body.json").read_text(encoding="utf-8-sig"))
    orig_head = json.loads((NUN_IN / "native_head.json").read_text(encoding="utf-8-sig"))
    bones = orig_body["bones"]
    bone_idx = {b["name"]: b["index"] for b in bones}

    # Map Kaitlin native_head facial/neck bones back to the 342-bone body skeleton
    head_bone_map = {}
    for hb in orig_head["bones"]:
        cur = hb
        while cur["name"] not in bone_idx and cur["parent"] >= 0:
            cur = orig_head["bones"][cur["parent"]]
        head_bone_map[hb["index"]] = bone_idx[cur["name"]]

    def transfer_w(ws):
        d: dict[int, float] = {}
        for bi, wt in ws:
            ti = head_bone_map[int(bi)]
            d[ti] = d.get(ti, 0.0) + float(wt)
        return d

    ref_pos = np.asarray(orig_head["positions"], dtype=np.float64)
    ref_w = [transfer_w(ws) for ws in orig_head["weights"]]
    skin_tri_mask = np.asarray(orig_head["triangle_materials"], dtype=np.int32) == 0
    ntri = np.asarray(orig_head["triangles"], dtype=np.int64)[skin_tri_mask]
    nuv = np.asarray(orig_head["uv"], dtype=np.float64)[skin_tri_mask]

    ref_norm = np.zeros_like(ref_pos)
    q = ref_pos[ntri]
    fn = -np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    for k in range(3):
        np.add.at(ref_norm, ntri[:, k], fn)
    ref_norm = unit(ref_norm)

    corners = np.column_stack((ntri.ravel(), nuv.reshape(-1, 2)))
    uniq, inv = np.unique(corners, axis=0, return_inverse=True)
    ids = uniq[:, 0].astype(np.int64)

    # Extract Kaitlin's slender lower neck cylinder (Z = 134.0 .. 138.8) tucked completely INSIDE the standing collar!
    ref_cut_z = 138.8
    min_neck_z = 134.0
    lp, ln, luv, lw, ltri, l_edge = crop_mesh_fn(
        ref_pos[ids], ref_norm[ids], uniq[:, 1:], [ref_w[int(i)] for i in ids], inv.reshape(-1, 3),
        lambda p: ref_cut_z - p[:, 2],
    )
    center = np.median(lp[np.asarray(l_edge)], axis=0)
    lp, ln, luv, lw, ltri, _ = crop_mesh_fn(lp, ln, luv, lw, ltri, lambda p: p[:, 2] - min_neck_z)
    # Taper bottom collar-hidden skirt slightly inward so lower neck never pokes out of collar front/sides
    stump_t = np.clip((ref_cut_z - lp[:, 2]) / 4.8, 0.0, 1.0)
    lp[:, :2] = center[:2][None, :] + (lp[:, :2] - center[:2][None, :]) * (1.0 - 0.18 * stump_t)[:, None]
    edge_verts = np.flatnonzero(np.abs(lp[:, 2] - ref_cut_z) < 0.08)
    la, lr = ordered_ring(lp, edge_verts.tolist(), center)

    # Load Meshy Elf Mage head & align precisely to Kaitlin's anatomical nose/chin/crown proportions!
    raw_p, raw_n, raw_uv, raw_tri = load_glb(MESHY_GLB)
    ref_crown = float(ref_pos[:, 2].max())  # 168.05 cm
    ref_nose_strip = ref_pos[(np.abs(ref_pos[:, 0]) < 1.5) & (ref_pos[:, 2] > ref_crown - 18.0) & (ref_pos[:, 2] < ref_crown - 8.0)]
    ref_nose_tip = ref_nose_strip[int(np.argmax(ref_nose_strip[:, 1]))]

    raw_crown = float(raw_p[:, 2].max())
    raw_floor = float(raw_p[:, 2].min())
    raw_span = raw_crown - raw_floor
    cx = float(np.median(raw_p[raw_p[:, 2] > raw_floor + 0.55 * raw_span, 0]))
    strip = raw_p[(np.abs(raw_p[:, 0] - cx) < 0.055 * raw_span) & (raw_p[:, 2] > raw_floor + 0.35 * raw_span) & (raw_p[:, 2] < raw_floor + 0.72 * raw_span)]
    raw_tip = strip[int(np.argmax(strip[:, 1]))]

    # Exact elven Archmage scale: braided crown sits ~1.3 cm above skull crown (Z_max = 169.35 cm, chin ~145.0 cm)
    target_crown_z = 169.35
    scale = float((target_crown_z - ref_nose_tip[2]) / max(raw_crown - raw_tip[2], 1e-3))
    mp = (raw_p - raw_tip[None, :]) * scale + ref_nose_tip[None, :]
    mp[:, 0] -= float(np.median(mp[mp[:, 2] > target_crown_z - 14.0, 0]))
    mp[:, 2] += target_crown_z - float(mp[:, 2].max())

    # Sloped bare-skin neck cut right above the white Meshy collar (verified on 00_meshy_raw_diag.png):
    # Back nape cuts at raw_y=-46.5 (Z~143.1, safely above collar flare), front throat slopes down to raw_y=-55.5 (Z~141.4, right behind standing collar!).
    z_cut_back = float(target_crown_z - (raw_crown - (-45.5)) * scale)
    z_cut_front = float(target_crown_z - (raw_crown - (-52.0)) * scale)

    def sloped_neck_cut_z(pts: np.ndarray) -> np.ndarray:
        t_front = smoothstep(-5.5, 4.5, pts[:, 1])
        return z_cut_back * (1.0 - t_front) + z_cut_front * t_front

    print(f"EM_HEAD_ALIGN scale={scale:.5f} mp_z=[{mp[:,2].min():.2f},{mp[:,2].max():.2f}] cut_z=[front={z_cut_front:.2f}, back={z_cut_back:.2f}]", flush=True)

    # Rig weights: rigid `head` above chin/nape (Z >= 145.5), smooth neck bone blend below!
    ref_tree = cKDTree(ref_pos)
    hit_idx = ref_tree.query(mp)[1]
    rigid_head = {bone_idx["head"]: 1.0}
    mw = [dict(ref_w[int(i)]) if z < 145.5 else dict(rigid_head) for i, z in zip(hit_idx, mp[:, 2])]

    xp, xn, xu, xw, xtri, h_edge = crop_mesh_fn(mp, raw_n, raw_uv, mw, raw_tri, lambda p: p[:, 2] - sloped_neck_cut_z(p))
    # Center-align Meshy head cleanly over Kaitlin's neck column center (from Kaitlin Z=141.6 cylindrical neck)
    k_neck_pts = ref_pos[(ref_pos[:, 2] >= 141.0) & (ref_pos[:, 2] <= 142.5) & (np.abs(ref_pos[:, 0]) < 6.0)]
    center = np.median(k_neck_pts, axis=0)
    ha, hr = ordered_ring(xp, h_edge, center)
    if len(hr) == 0:
        raise RuntimeError("Empty Meshy neck cut ring!")
    center_h = np.median(xp[hr], axis=0)
    xp[:, 0] += center[0] - center_h[0]
    xp[:, 1] += center[1] - center_h[1]
    max_hx = float(np.abs(xp[hr, 0]).max())
    print(f"EM_NECK_RING meshy_max_|X|={max_hx:.2f}cm ring_verts={len(hr)}", flush=True)
    assert max_hx <= 6.1, f"Meshy cut ring too wide (hitting collar flare!): {max_hx:.2f}cm"

    # Color-match Kaitlin hands & collar-tucked neck skirt directly to Meshy Elf bare-neck ring!
    match_elf_skin_textures(TEX_DIR / "T_EM_Head_BC.png", xu[hr], luv[lr])

    # Smooth uniform porcelain skin texture for collar-tucked lower neck extension (zero UV-stretch banding!)
    bc_face = np.asarray(Image.open(TEX_DIR / "T_EM_Head_BC.png").convert("RGB"), dtype=np.float32) / 255.0
    fh_b, fw_b = bc_face.shape[:2]
    r_hr = np.clip((xu[hr, 1] * fh_b).astype(int), 0, fh_b - 1)
    c_hr = np.clip((xu[hr, 0] * fw_b).astype(int), 0, fw_b - 1)
    px_hr = bc_face[r_hr, c_hr]
    warm_hr = (px_hr[:, 0] > px_hr[:, 2] + 0.08) & (px_hr[:, 0] > 0.45)
    med_neck_rgb = np.median(px_hr[warm_hr] if warm_hr.sum() >= 6 else px_hr, axis=0)
    rng_s = np.random.default_rng(7711)
    neck_tex = np.clip(med_neck_rgb[None, None, :] + rng_s.normal(0.0, 0.005, (512, 512, 3)), 0.0, 1.0)
    Image.fromarray((neck_tex * 255.0).astype(np.uint8), "RGB").save(TEX_DIR / "T_EM_Skin_head_BC.png", "PNG")

    # Extrude Meshy's OWN slender cylindrical neck ring straight down 6.8 cm (gently steady 0.955x)
    # and close the buried bottom with an opaque cap so ZERO camera ray can ever pierce through the collar!
    n_ring = len(hr)
    ring0 = xp[hr].copy()
    ring0_n = xn[hr].copy()
    ring0_w = [xw[int(i)] for i in hr]
    r_ring_xy = np.linalg.norm(ring0[:, :2] - center[None, :2], axis=1)
    print(
        f"EM_NECK_RING_STATS center=({center[0]:.2f},{center[1]:.2f},{center[2]:.2f}) "
        f"r=[{r_ring_xy.min():.2f},{np.median(r_ring_xy):.2f},{r_ring_xy.max():.2f}] "
        f"z=[{ring0[:,2].min():.2f},{ring0[:,2].max():.2f}]",
        flush=True,
    )
    ext_steps = [
        (0.0, 1.000, 0.00),
        (1.2, 0.992, 0.22),
        (2.6, 0.980, 0.50),
        (4.5, 0.968, 0.78),
        (6.8, 0.955, 1.00),
    ]
    spine5_id = bone_idx["spine_05"]
    neck1_id = bone_idx["neck_01"]
    ext_p, ext_n, ext_u, ext_w = [], [], [], []
    for si, (dz, rad_sc, s_sp) in enumerate(ext_steps):
        for k in range(n_ring):
            pt = ring0[k].copy()
            pt[0] = center[0] + (pt[0] - center[0]) * rad_sc
            pt[1] = center[1] + (pt[1] - center[1]) * rad_sc
            pt[2] -= dz
            ext_p.append(pt)
            ext_n.append(ring0_n[k])
            ext_u.append([k / max(1, n_ring), si / max(1, len(ext_steps) - 1)])
            # Smoothly transition from upper neck ring weights into neck_01/spine_05 inside the collar
            w_base = ring0_w[k]
            merged = {bk: (1.0 - s_sp) * bv for bk, bv in w_base.items()}
            merged[neck1_id] = merged.get(neck1_id, 0.0) + s_sp * 0.45
            merged[spine5_id] = merged.get(spine5_id, 0.0) + s_sp * 0.55
            pairs = sorted(merged.items(), key=lambda it: -it[1])[:8]
            tot = sum(v for _, v in pairs)
            ext_w.append({bk: bv / tot for bk, bv in pairs if bv / tot > 1e-5})

    # Solid bottom cap center vertex inside the buried neck base (prevents any top-down see-through!)
    bot_r0 = (len(ext_steps) - 1) * n_ring
    bot_ring_pts = np.asarray(ext_p[bot_r0:bot_r0 + n_ring], dtype=np.float64)
    cap_idx = len(ext_p)
    ext_p.append(np.array([center[0], center[1], float(bot_ring_pts[:, 2].mean()) - 0.35], dtype=np.float64))
    ext_n.append(np.array([0.0, 0.0, 1.0], dtype=np.float64))
    ext_u.append([0.5, 1.0])
    ext_w.append({neck1_id: 0.45, spine5_id: 0.55})

    ext_p = np.asarray(ext_p, dtype=np.float64)
    ext_n = unit(np.asarray(ext_n, dtype=np.float64))
    ext_u = np.asarray(ext_u, dtype=np.float64)
    ext_tris = []
    for si in range(len(ext_steps) - 1):
        r0 = si * n_ring
        r1 = (si + 1) * n_ring
        for k in range(n_ring):
            k2 = (k + 1) % n_ring
            for tri in ([r0 + k, r0 + k2, r1 + k2], [r0 + k, r1 + k2, r1 + k]):
                a, b, c = ext_p[tri]
                if np.dot(np.cross(b - a, c - a), np.mean(ext_n[tri], axis=0)) > 0:
                    tri = tri[::-1]
                ext_tris.append(tri)
    # Upward-facing cap fan closing bottom of neck tube (visible from top-down interior angles if ever glimpsed)
    for k in range(n_ring):
        k2 = (k + 1) % n_ring
        tri = [cap_idx, bot_r0 + k, bot_r0 + k2]
        a, b, c = ext_p[tri]
        if np.cross(b - a, c - a)[2] > 0:
            tri = tri[::-1]
        ext_tris.append(tri)

    off_e = len(xp)
    fp = np.concatenate([xp, ext_p], axis=0)
    fn = np.concatenate([xn, ext_n], axis=0)
    fu = np.concatenate([xu, ext_u], axis=0)
    ff = np.concatenate([xtri, np.asarray(ext_tris, dtype=np.int64) + off_e], axis=0)
    fw = xw + ext_w
    fm = np.array([0] * len(xtri) + [1] * len(ext_tris), dtype=np.int32)

    n_verts = len(fp)
    j_arr = np.zeros((n_verts, 8), dtype=np.int32)
    w_arr = np.zeros((n_verts, 8), dtype=np.float32)
    for vi, d in enumerate(fw):
        items = sorted(d.items(), key=lambda it: -it[1])[:8]
        for k, (bi, wt) in enumerate(items):
            j_arr[vi, k] = int(bi)
            w_arr[vi, k] = float(wt)

    out_npz = ASM_DIR / "head_stitched.npz"
    np.savez_compressed(out_npz, p=fp, n=fn, uv=fu, tri=ff, mids=fm, j=j_arr, w=w_arr)
    face_front = fp[(np.abs(fp[:, 0]) < 2.0) & (fp[:, 1] > 6.5)]
    chin_z = float(face_front[:, 2].min()) if len(face_front) else 145.0
    crown_z = float(fp[:, 2].max())
    print(f"EM_HEAD_STITCHED_SAVED {out_npz} verts={len(fp)} tris={len(ff)} chin={chin_z:.2f} crown={crown_z:.2f} head_h={crown_z-chin_z:.2f}", flush=True)


if __name__ == "__main__":
    main()
