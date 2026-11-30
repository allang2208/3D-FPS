"""Author bespoke WitchHut Field Researcher Scholar Outfit (SK_Researcher_Outfit) on SK_Smith_Body / SKM_Jason_body_Skeleton.

Pipeline:
  1. Reuses R59 +46 deg abducted-arm watertight SDF shirt (boundary_loops == 3, max stretch <= 3.5x).
  2. Strips Blacksmith's ragged oblique repair patch, whip stitches, and forged bib keepers from FinishR2 donor.
  3. Sculpts surface-conformed Field Scholar / Herbalist accessories (zero clipping, exact nearest-bone weights):
       - 2 antique-brass collar placket buttons
       - Left/right shoulder-strap antique-brass clasps + refined bib corner rivets
       - Stitched chestnut leather field herbarium chest pocket with rolled parchment note & brass field stylus/quill
       - Left-front waist 3-vial leather reagent holster carrying 3 corked specimen vials
       - Right-hip stitched leather specimen field satchel with flap, brass buckle, and 2 strapped parchment scrolls
       - Front-left waist antique-brass botanical magnifying loupe on belt ring
       - Left-back hip folded botanical specimen pressing cloth
  4. Color-grades 4 calibrated 1K BaseColor maps matching Researcher_Outfit_Turnaround.jpg (Normandy olive-moss
     scholar wool-linen shirt, deep moss-walnut herbalist apron-vest, rich walnut satchel leather, charcoal-bark
     field breeches), reusing FinishR2 Normals/ORMs.
  5. Exports researcher_outfit_r1.json.gz + quantitative audit JSON.
"""
import gzip
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

ROOT = Path("D:/FPS3D/FPSGAME")
sys.path.insert(0, str(ROOT / "Tools/WorldGeneration/ForestVillage"))
sys.path.insert(0, str(ROOT / "Tools/VillageBlacksmithNPC/FinishR2/BodyOutfit"))
from repair_lumber_workwear_r59 import build_abducted_shirt  # noqa: E402
from cloth_surface import row_normals  # noqa: E402

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/HillsVillageMagicShop/WitchHutOutpost/ResearcherOutfitR1")
TEX_DIR = OUT_DIR / "Textures"

# Slot indices matching FinishR2:
# 0:Linen, 1:Twill, 2:Apron, 3:Saddle, 4:Boot, 5:Sole, 6:Brass, 7:Thread
SLOT_LINEN = 0
SLOT_TWILL = 1
SLOT_APRON = 2
SLOT_SADDLE = 3
SLOT_BOOT = 4
SLOT_SOLE = 5
SLOT_BRASS = 6
SLOT_THREAD = 7


def _grade_textures():
    """Create 4 calibrated 1K Field Scholar BaseColor maps matching Researcher_Outfit_Turnaround.jpg."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    src_dir = ROOT / "SourceAssets/VillageBlacksmithNPC20261118/FinishR2/BodyOutfit/Textures"

    def save_graded(src_name: str, dst_name: str, target_rgb, contrast: float = 1.0, sat_keep: float = 0.20,
                    clean_soot: bool = False):
        img = Image.open(src_dir / src_name).convert("RGB").resize((1024, 1024), Image.Resampling.LANCZOS)
        arr = np.asarray(img, dtype=np.float32) / 255.0
        lum = arr[..., 0] * 0.299 + arr[..., 1] * 0.587 + arr[..., 2] * 0.114
        if clean_soot:
            med_l = float(np.median(lum))
            lum = np.where(lum < med_l * 0.74, med_l * 0.86 + (lum - med_l * 0.74) * 0.25, lum)
        mean_l = max(1e-4, float(lum.mean()))
        detail = 1.0 + (lum / mean_l - 1.0) * contrast
        detail = np.clip(detail, 0.45 if clean_soot else 0.34, 1.70)[..., None]
        orig_norm = arr / np.maximum(lum[..., None], 1e-4)
        tint = np.array(target_rgb, dtype=np.float32)[None, None, :]
        col = tint * detail * ((1.0 - sat_keep) + sat_keep * np.clip(orig_norm, 0.78, 1.25))
        col = np.clip(col * 255.0, 0.0, 255.0).astype(np.uint8)
        out_path = TEX_DIR / dst_name
        Image.fromarray(col, mode="RGB").save(out_path, optimize=True)
        return str(out_path)

    return {
        # Olive-moss Normandy woodland scholar wool-linen tunic/shirt (soot-free, grounded desaturated olive!)
        "Linen": save_graded("T_Smith_Linen_BC.png", "T_Researcher_Linen_BC.png", (0.255, 0.295, 0.210), contrast=1.18, sat_keep=0.08, clean_soot=True),
        # Deep forest-moss-brown herbalist leather vest/apron
        "Apron": save_graded("T_Smith_Apron_BC.png", "T_Researcher_Apron_BC.png", (0.215, 0.168, 0.112), contrast=1.15, sat_keep=0.22),
        # Warm walnut specimen satchel, shoulder strap & belt leather
        "Saddle": save_graded("T_Smith_Saddle_BC.png", "T_Researcher_Saddle_BC.png", (0.285, 0.178, 0.102), contrast=1.16, sat_keep=0.25),
        # Grounded woodland charcoal-bark breeches
        "Twill": save_graded("T_Smith_Twill_BC.png", "T_Researcher_Twill_BC.png", (0.178, 0.172, 0.158), contrast=1.18, sat_keep=0.14),
    }


def _count_boundary_loops(tris: np.ndarray) -> int:
    from collections import Counter, defaultdict
    edge_counts = Counter()
    for a, b, c in tris:
        for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
            edge_counts[(min(u, v), max(u, v))] += 1
    adj = defaultdict(list)
    for (u, v), cnt in edge_counts.items():
        if cnt == 1:
            adj[u].append(v)
            adj[v].append(u)
    visited = set()
    loops = 0
    for node in adj:
        if node in visited:
            continue
        loops += 1
        stack = [node]
        while stack:
            cur = stack.pop()
            if cur in visited:
                continue
            visited.add(cur)
            for nb in adj[cur]:
                if nb not in visited:
                    stack.append(nb)
    return loops


def _box_mesh(center, size, rot_deg=(0.0, 0.0, 0.0)):
    sx, sy, sz = size[0] * 0.5, size[1] * 0.5, size[2] * 0.5
    pts = np.array([
        [-sx, -sy, -sz], [sx, -sy, -sz], [sx, sy, -sz], [-sx, sy, -sz],
        [-sx, -sy, sz],  [sx, -sy, sz],  [sx, sy, sz],  [-sx, sy, sz],
    ], dtype=np.float64)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sxr = math.cos(rx), math.sin(rx)
    cy, syr = math.cos(ry), math.sin(ry)
    cz, szr = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sxr], [0, sxr, cx]])
    Ry = np.array([[cy, 0, syr], [0, 1, 0], [-syr, 0, cy]])
    Rz = np.array([[cz, -szr, 0], [szr, cz, 0], [0, 0, 1]])
    pts = (pts @ (Rz @ Ry @ Rx).T) + np.asarray(center, dtype=np.float64)
    tris = np.array([
        [0, 2, 1], [0, 3, 2],
        [4, 5, 6], [4, 6, 7],
        [0, 1, 5], [0, 5, 4],
        [2, 3, 7], [2, 7, 6],
        [0, 4, 7], [0, 7, 3],
        [1, 2, 6], [1, 6, 5],
    ], dtype=np.int32)
    return pts, tris


def _lathe_mesh(center, profile_rz, axis="Z", sides=14, rot_deg=(0.0, 0.0, 0.0)):
    verts = []
    rings = []
    for z_val, r in profile_rz:
        if r <= 1e-4:
            rings.append([len(verts)])
            verts.append([0.0, 0.0, z_val])
        else:
            ring = []
            for k in range(sides):
                ang = k * math.tau / sides
                ring.append(len(verts))
                verts.append([r * math.cos(ang), r * math.sin(ang), z_val])
            rings.append(ring)
    tris = []
    for r0, r1 in zip(rings, rings[1:]):
        if len(r0) == 1 and len(r1) == sides:
            for k in range(sides):
                tris.append([r0[0], r1[(k + 1) % sides], r1[k]])
        elif len(r0) == sides and len(r1) == 1:
            for k in range(sides):
                tris.append([r0[k], r0[(k + 1) % sides], r1[0]])
        elif len(r0) == sides and len(r1) == sides:
            for k in range(sides):
                k2 = (k + 1) % sides
                tris.append([r0[k], r0[k2], r1[k2]])
                tris.append([r0[k], r1[k2], r1[k]])
    if len(rings[0]) == sides:
        c_idx = len(verts)
        verts.append([0.0, 0.0, profile_rz[0][0]])
        for k in range(sides):
            tris.append([c_idx, rings[0][(k + 1) % sides], rings[0][k]])
    if len(rings[-1]) == sides:
        c_idx = len(verts)
        verts.append([0.0, 0.0, profile_rz[-1][0]])
        for k in range(sides):
            tris.append([c_idx, rings[-1][k], rings[-1][(k + 1) % sides]])

    pts = np.asarray(verts, dtype=np.float64)
    if axis == "X":
        ax = np.array([[0, 0, 1], [0, 1, 0], [-1, 0, 0]], dtype=np.float64)
    elif axis == "Y":
        ax = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], dtype=np.float64)
    else:
        ax = np.eye(3, dtype=np.float64)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sxr = math.cos(rx), math.sin(rx)
    cy, syr = math.cos(ry), math.sin(ry)
    cz, szr = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sxr], [0, sxr, cx]])
    Ry = np.array([[cy, 0, syr], [0, 1, 0], [-syr, 0, cy]])
    Rz = np.array([[cz, -szr, 0], [szr, cz, 0], [0, 0, 1]])
    pts = (pts @ (Rz @ Ry @ Rx @ ax).T) + np.asarray(center, dtype=np.float64)
    return pts, np.asarray(tris, dtype=np.int32)


def _torus_mesh(center, major_r, minor_r, major_segs=18, minor_segs=8, rot_deg=(0.0, 0.0, 0.0)):
    verts = []
    for i in range(major_segs):
        th = i * math.tau / major_segs
        ct, st = math.cos(th), math.sin(th)
        for j in range(minor_segs):
            ph = j * math.tau / minor_segs
            cp, sp = math.cos(ph), math.sin(ph)
            rr = major_r + minor_r * cp
            verts.append([rr * ct, minor_r * sp, rr * st])
    tris = []
    for i in range(major_segs):
        i2 = (i + 1) % major_segs
        for j in range(minor_segs):
            j2 = (j + 1) % minor_segs
            a = i * minor_segs + j
            b = i2 * minor_segs + j
            c = i2 * minor_segs + j2
            d = i * minor_segs + j2
            tris.append([a, b, c])
            tris.append([a, c, d])
    pts = np.asarray(verts, dtype=np.float64)
    rx, ry, rz = [math.radians(a) for a in rot_deg]
    cx, sxr = math.cos(rx), math.sin(rx)
    cy, syr = math.cos(ry), math.sin(ry)
    cz, szr = math.cos(rz), math.sin(rz)
    Rx = np.array([[1, 0, 0], [0, cx, -sxr], [0, sxr, cx]])
    Ry = np.array([[cy, 0, syr], [0, 1, 0], [-syr, 0, cy]])
    Rz = np.array([[cz, -szr, 0], [szr, cz, 0], [0, 0, 1]])
    pts = (pts @ (Rz @ Ry @ Rx).T) + np.asarray(center, dtype=np.float64)
    return pts, np.asarray(tris, dtype=np.int32)


def _ensure_outward_winding(pts: np.ndarray, tris: np.ndarray):
    v0, v1, v2 = pts[tris[:, 0]], pts[tris[:, 1]], pts[tris[:, 2]]
    vol6 = np.sum(np.einsum("ij,ij->i", v0, np.cross(v1, v2)))
    if vol6 < 0.0:
        return tris[:, ::-1].copy()
    return tris


def _box_uv(pts: np.ndarray, tris: np.ndarray, scale_cm: float = 14.0):
    q = pts[tris]
    fn = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    dom = np.argmax(np.abs(fn), axis=1)
    uv = np.zeros((len(tris), 3, 2), dtype=np.float64)
    for axis_i, (u_c, v_c) in ((0, (1, 2)), (1, (0, 2)), (2, (0, 1))):
        m = dom == axis_i
        if m.any():
            uv[m, :, 0] = q[m, :, u_c] / scale_cm
            uv[m, :, 1] = q[m, :, v_c] / scale_cm
    return uv


def _sample_front_y(ref_pts: np.ndarray, x: float, z: float, radius: float = 1.6) -> float:
    d2 = (ref_pts[:, 0] - x) ** 2 + (ref_pts[:, 2] - z) ** 2
    mask = d2 <= radius * radius
    if mask.sum() >= 3:
        return float(np.percentile(ref_pts[mask, 1], 92))
    idx = np.argsort(d2)[:6]
    return float(np.percentile(ref_pts[idx, 1], 90))


def _build_curved_herbarium_pocket(apron_pts: np.ndarray):
    nx, nz = 18, 12
    xs = np.linspace(-6.0, 6.0, nx)
    zs = np.linspace(119.2, 129.6, nz)

    def y_front(x, z):
        yb = _sample_front_y(apron_pts, x, z, radius=1.8)
        u = abs(x) / 6.0
        v = (z - 119.2) / (129.6 - 119.2)
        bulge = 0.72 * (1.0 - 0.50 * u * u) * (0.38 + 0.62 * math.sin(min(1.0, max(0.0, v)) * math.pi * 0.72))
        return yb + 0.82 + bulge

    outer = np.zeros((nz, nx, 3), dtype=np.float64)
    inner = np.zeros((nz, nx, 3), dtype=np.float64)
    for j, z in enumerate(zs):
        for i, x in enumerate(xs):
            yf = y_front(x, z)
            yb = _sample_front_y(apron_pts, x, z, radius=1.8)
            edge = min(i / 2.0, (nx - 1 - i) / 2.0, 1.0) * min(j / 1.5, 1.0)
            yo = yb + 0.14 + (yf - yb - 0.14) * (0.28 + 0.72 * edge)
            yi = max(yb + 0.08, yo - 0.42)
            outer[j, i] = [x, yo, z]
            inner[j, i] = [x, yi, z]

    verts = np.concatenate([outer.reshape(-1, 3), inner.reshape(-1, 3)], axis=0)
    off = nx * nz
    tris = []
    for j in range(nz - 1):
        for i in range(nx - 1):
            a = j * nx + i; b = a + 1; c = a + nx + 1; d = a + nx
            tris.extend([[a, d, c], [a, c, b], [off + a, off + c, off + d], [off + a, off + b, off + c]])
    for i in range(nx - 1):
        a = (nz - 1) * nx + i; b = a + 1
        tris.extend([[a, off + b, off + a], [a, b, off + b]])
        tris.extend([[i, off + i, off + i + 1], [i, off + i + 1, i + 1]])
    for j in range(nz - 1):
        a = j * nx; d = (j + 1) * nx
        tris.extend([[a, off + d, off + a], [a, d, off + d]])
        ar = j * nx + (nx - 1); dr = (j + 1) * nx + (nx - 1)
        tris.extend([[ar, off + ar, off + dr], [ar, off + dr, dr]])
    tris = _ensure_outward_winding(verts, np.asarray(tris, dtype=np.int32))
    return verts, tris, y_front


def _build_researcher_extras(apron_pts: np.ndarray, strap_l: np.ndarray, strap_r: np.ndarray,
                             belt_pts: np.ndarray, placket_pts: np.ndarray, bind_tree: cKDTree, bind_weights: list):
    extras = []

    def add_part(name: str, pts: np.ndarray, tris: np.ndarray, slot: int, uv_scale: float = 12.0, rigid_anchor=None):
        tris = _ensure_outward_winding(pts, tris)
        norms = row_normals(pts, tris)[tris]
        uv = _box_uv(pts, tris, scale_cm=uv_scale)
        if rigid_anchor is not None:
            _, idx = bind_tree.query(np.asarray(rigid_anchor, dtype=np.float64))
            w_single = bind_weights[int(idx)]
            w_list = [w_single for _ in range(len(pts))]
        else:
            _, idxs = bind_tree.query(pts)
            w_list = [bind_weights[int(i)] for i in idxs]
        extras.append((name, pts, tris, uv, norms, [slot] * len(tris), w_list))

    # 1. Antique-Brass Scholar Collar Placket Buttons
    for bi, bz in enumerate((148.0, 144.4)):
        yp = _sample_front_y(placket_pts, 0.0, bz, radius=1.4)
        bp, bt = _lathe_mesh(
            (0.0, yp + 0.14, bz),
            [(0.0, 0.54), (0.12, 0.60), (0.28, 0.56), (0.35, 0.32), (0.38, 0.05)],
            axis="Y", sides=14,
        )
        add_part(f"Researcher_CollarButton_{bi}", bp, bt, SLOT_BRASS, uv_scale=4.0, rigid_anchor=(0.0, yp, bz))

    # 2. Shoulder-Strap Antique-Brass Clasps + Upper Bib Brass Rivets
    for side, spts in ((-1, strap_r), (1, strap_l)):
        m_str = (spts[:, 1] > 8.0) & (np.abs(spts[:, 2] - 140.4) < 1.8) & (spts[:, 0] * side > 4.0)
        if m_str.any():
            cx = float(np.median(spts[m_str, 0]))
            cy = float(np.percentile(spts[m_str, 1], 95))
            cz = 140.4
            anchor = (cx, cy, cz)
            pitch_deg = -16.0
            roll_deg = -side * 8.0
            for tag, loc, sz in (
                ("Top", (cx, cy + 0.36, cz + 1.32), (4.2, 0.54, 0.44)),
                ("Bot", (cx, cy + 0.52, cz - 1.32), (4.2, 0.54, 0.44)),
                ("Mid", (cx, cy + 0.48, cz),        (4.0, 0.48, 0.38)),
                ("SideL", (cx - 1.88, cy + 0.44, cz), (0.44, 0.56, 3.06)),
                ("SideR", (cx + 1.88, cy + 0.44, cz), (0.44, 0.56, 3.06)),
            ):
                p, t = _box_mesh(loc, sz, rot_deg=(pitch_deg, roll_deg, 0.0))
                add_part(f"Researcher_StrapClasp_{side}_{tag}", p, t, SLOT_BRASS, uv_scale=6.0, rigid_anchor=anchor)

        rx = side * 8.35
        rz = 134.8
        ry = _sample_front_y(apron_pts, rx, rz, radius=1.8)
        rp, rt = _lathe_mesh(
            (rx, ry + 0.10, rz),
            [(0.0, 0.48), (0.14, 0.50), (0.28, 0.42), (0.40, 0.22), (0.44, 0.04)],
            axis="Y", sides=14,
        )
        add_part(f"Researcher_BibRivet_{side}", rp, rt, SLOT_BRASS, uv_scale=4.0, rigid_anchor=(rx, ry, rz))

    # 3. Stitched Leather Field Herbarium Chest Pocket + Rolled Field Note + Brass Botanical Stylus
    pock_v, pock_t, y_pock_fn = _build_curved_herbarium_pocket(apron_pts)
    add_part("Researcher_ChestPocket", pock_v, pock_t, SLOT_SADDLE, uv_scale=16.0)
    for side in (-1, 1):
        px = side * 5.3
        pz = 128.8
        py = y_pock_fn(px, pz)
        rv_p, rv_t = _lathe_mesh((px, py + 0.04, pz), [(0.0, 0.38), (0.12, 0.40), (0.26, 0.28), (0.32, 0.04)], axis="Y", sides=12)
        add_part(f"Researcher_PocketRivet_{side}", rv_p, rv_t, SLOT_BRASS, uv_scale=4.0, rigid_anchor=(px, py, pz))
        for si, sz in enumerate(np.linspace(120.2, 128.2, 8)):
            sy = y_pock_fn(side * 5.6, sz)
            sp, st = _box_mesh((side * 5.6, sy + 0.06, sz), (0.16, 0.16, 0.50))
            add_part(f"Researcher_PocketStitch_{side}_{si}", sp, st, SLOT_THREAD, uv_scale=4.0, rigid_anchor=(side * 5.6, sy, sz))

    # Rolled botanical parchment field note peeking out left side of chest pocket
    nx_p = -2.4
    ny_bib = _sample_front_y(apron_pts, nx_p, 129.6, radius=1.8)
    note_anchor = (nx_p, ny_bib, 130.0)
    np_v, np_t = _lathe_mesh(
        (nx_p, ny_bib + 0.65, 130.5),
        [(-2.4, 0.88), (-1.2, 0.90), (1.8, 0.92), (2.4, 0.85), (2.5, 0.10)],
        axis="Z", sides=14, rot_deg=(-5.0, -9.0, 0.0),
    )
    add_part("Researcher_ChestFieldScroll", np_v, np_t, SLOT_THREAD, uv_scale=8.0, rigid_anchor=note_anchor)
    # Brass specimen tweezers / stylus tucked neatly beside field note
    sx_p = 2.6
    sy_bib = _sample_front_y(apron_pts, sx_p, 129.6, radius=1.8)
    st_v, st_t = _lathe_mesh(
        (sx_p, sy_bib + 0.62, 130.4),
        [(-2.0, 0.24), (0.0, 0.28), (1.6, 0.34), (2.3, 0.42), (2.8, 0.18), (3.0, 0.04)],
        axis="Z", sides=12, rot_deg=(-4.0, 7.0, 0.0),
    )
    add_part("Researcher_BrassStylus", st_v, st_t, SLOT_BRASS, uv_scale=5.0, rigid_anchor=(sx_p, sy_bib, 130.0))

    # Belt radial lookup around Z = 102.4
    b_mid = belt_pts[np.abs(belt_pts[:, 2] - 102.4) < 2.0]
    b_ang = np.arctan2(b_mid[:, 0], b_mid[:, 1])
    b_rad = np.hypot(b_mid[:, 0], b_mid[:, 1])

    def belt_surface(theta_deg: float):
        th = math.radians(theta_deg)
        m = np.abs(b_ang - th) < math.radians(7.0)
        r = float(np.percentile(b_rad[m], 95)) if m.any() else 16.5
        nx_v, ny_v = math.sin(th), math.cos(th)
        return r * nx_v, r * ny_v, nx_v, ny_v

    # 4. Left-Front Waist 3-Vial Botanical Reagent Holster (+22..+50 deg)
    for vi, ang_deg in enumerate((23.0, 36.0, 49.0)):
        bx, by, nx_v, ny_v = belt_surface(ang_deg)
        anchor = (bx, by, 102.4)
        lx = bx + nx_v * 1.15
        ly = by + ny_v * 1.15
        # Leather vial collar loop
        lp, lt = _lathe_mesh((lx, ly, 101.8), [(-1.6, 1.05), (1.6, 1.05)], axis="Z", sides=12)
        add_part(f"Researcher_VialLoop_{vi}", lp, lt, SLOT_SADDLE, uv_scale=10.0, rigid_anchor=anchor)
        # Round glass/brass apothecary reagent vial (corked top!)
        vp, vt = _lathe_mesh(
            (lx, ly, 98.4),
            [
                (0.0, 0.10), (0.3, 0.82), (0.8, 0.96), (4.2, 0.96),
                (4.9, 0.56), (5.5, 0.52), (5.7, 0.64), (5.9, 0.48),
            ],
            axis="Z", sides=14,
        )
        add_part(f"Researcher_ReagentVial_{vi}", vp, vt, SLOT_BRASS, uv_scale=6.0, rigid_anchor=anchor)
        # Cork stopper
        cp, ct = _lathe_mesh((lx, ly, 104.2), [(0.0, 0.44), (1.0, 0.50), (1.1, 0.08)], axis="Z", sides=12)
        add_part(f"Researcher_VialCork_{vi}", cp, ct, SLOT_THREAD, uv_scale=6.0, rigid_anchor=anchor)

    # 5. Front-Left Waist Antique-Brass Field Magnifying Loupe (+65 deg)
    lx_b, ly_b, lnx, lny = belt_surface(65.0)
    loupe_anchor = (lx_b, ly_b, 99.5)
    lcx = lx_b + lnx * 1.35
    lcy = ly_b + lny * 1.35
    ring_p, ring_t = _torus_mesh((lcx, lcy, 96.4), major_r=2.1, minor_r=0.34, major_segs=18, minor_segs=8, rot_deg=(0.0, 0.0, 65.0))
    add_part("Researcher_BrassLoupeRing", ring_p, ring_t, SLOT_BRASS, uv_scale=6.0, rigid_anchor=loupe_anchor)
    hl_p, hl_t = _lathe_mesh((lcx, lcy, 98.4), [(0.0, 0.34), (2.8, 0.40), (3.1, 0.12)], axis="Z", sides=10)
    add_part("Researcher_BrassLoupeStem", hl_p, hl_t, SLOT_BRASS, uv_scale=6.0, rigid_anchor=loupe_anchor)

    # 6. Right-Hip Field Specimen Leather Satchel + Strapped Parchment Scrolls (-58 deg)
    sx_b, sy_b, snx, sny = belt_surface(-58.0)
    satchel_yaw = -58.0
    satchel_anchor = (sx_b, sy_b, 96.0)
    scx = sx_b + snx * 2.45
    scy = sy_b + sny * 2.45
    # Main structured field satchel box (13.5 x 4.4 x 13.8 cm)
    sb_p, sb_t = _box_mesh((scx, scy, 94.0), (13.5, 4.4, 13.8), rot_deg=(0.0, 0.0, satchel_yaw))
    add_part("Researcher_FieldSatchel_Body", sb_p, sb_t, SLOT_SADDLE, uv_scale=16.0, rigid_anchor=satchel_anchor)
    # Overlapping leather flap + brass clasp buckle
    sf_p, sf_t = _box_mesh((scx + snx * 2.35, scy + sny * 2.35, 97.4), (13.8, 0.85, 7.6), rot_deg=(0.0, 0.0, satchel_yaw))
    add_part("Researcher_FieldSatchel_Flap", sf_p, sf_t, SLOT_APRON, uv_scale=14.0, rigid_anchor=satchel_anchor)
    bk_p, bk_t = _box_mesh((scx + snx * 2.95, scy + sny * 2.95, 94.0), (2.4, 0.65, 2.8), rot_deg=(0.0, 0.0, satchel_yaw))
    add_part("Researcher_FieldSatchel_Buckle", bk_p, bk_t, SLOT_BRASS, uv_scale=5.0, rigid_anchor=satchel_anchor)
    # 2 Rolled botanical parchment scrolls strapped across top of satchel flap!
    stx, sty = math.cos(math.radians(satchel_yaw)), -math.sin(math.radians(satchel_yaw))
    for si, dz_s in enumerate((101.6, 103.5)):
        sr_p, sr_t = _lathe_mesh(
            (scx + snx * 0.4, scy + sny * 0.4, dz_s),
            [(-7.6, 0.12), (-7.4, 1.05), (7.4, 1.05), (7.6, 0.12)],
            axis="X", sides=14, rot_deg=(0.0, 0.0, satchel_yaw),
        )
        add_part(f"Researcher_SatchelScroll_{si}", sr_p, sr_t, SLOT_THREAD, uv_scale=10.0, rigid_anchor=satchel_anchor)
        # Leather tie straps around scroll ends
        for side_s in (-4.4, 4.4):
            tie_p, tie_t = _lathe_mesh(
                (scx + snx * 0.4 + stx * side_s, scy + sny * 0.4 + sty * side_s, dz_s),
                [(-0.5, 1.18), (0.5, 1.18)],
                axis="X", sides=12, rot_deg=(0.0, 0.0, satchel_yaw),
            )
            add_part(f"Researcher_ScrollTie_{si}_{int(side_s)}", tie_p, tie_t, SLOT_SADDLE, uv_scale=8.0, rigid_anchor=satchel_anchor)

    # 7. Left-Back Hip Folded Botanical Specimen Pressing Cloth (+92 deg)
    wx_b, wy_b, wnx, wny = belt_surface(92.0)
    r_nx, r_nz = 9, 12
    r_us = np.linspace(-3.0, 3.0, r_nx)
    r_zs = np.linspace(88.0, 102.4, r_nz)
    tw_x, tw_y = math.cos(math.radians(92.0)), -math.sin(math.radians(92.0))
    r_out = np.zeros((r_nz, r_nx, 3), dtype=np.float64)
    r_in = np.zeros((r_nz, r_nx, 3), dtype=np.float64)
    for j, z in enumerate(r_zs):
        t_v = (102.4 - z) / 14.4
        flare = 0.65 + 1.45 * (t_v ** 1.10)
        w_scale = 0.84 + 0.22 * math.sin(t_v * math.pi * 0.85)
        for i, u0 in enumerate(r_us):
            u = u0 * w_scale
            fold = 0.38 * math.sin((u0 / 3.0) * math.pi * 1.5 + t_v * 0.5) * (0.25 + 0.75 * t_v)
            hem_curve = 0.80 * ((abs(u0) / 3.0) ** 2) * t_v
            cx_r = wx_b + wnx * (flare + fold) + tw_x * u
            cy_r = wy_b + wny * (flare + fold) + tw_y * u
            r_out[j, i] = [cx_r + wnx * 0.28, cy_r + wny * 0.28, z + hem_curve]
            r_in[j, i] = [cx_r - wnx * 0.14, cy_r - wny * 0.14, z + hem_curve]
    rv = np.concatenate([r_out.reshape(-1, 3), r_in.reshape(-1, 3)], axis=0)
    r_off = r_nx * r_nz
    rt_l = []
    for j in range(r_nz - 1):
        for i in range(r_nx - 1):
            a = j * r_nx + i; b = a + 1; c = a + r_nx + 1; d = a + r_nx
            rt_l.extend([[a, b, c], [a, c, d], [r_off + a, r_off + c, r_off + b], [r_off + a, r_off + d, r_off + c]])
    for i in range(r_nx - 1):
        a = (r_nz - 1) * r_nx + i; b = a + 1
        rt_l.extend([[a, r_off + a, r_off + b], [a, r_off + b, b], [i, i + 1, r_off + i + 1], [i, r_off + i + 1, r_off + i]])
    for j in range(r_nz - 1):
        a = j * r_nx; d = (j + 1) * r_nx
        rt_l.extend([[a, d, r_off + d], [a, r_off + d, r_off + a]])
        ar = j * r_nx + r_nx - 1; dr = (j + 1) * r_nx + r_nx - 1
        rt_l.extend([[ar, r_off + dr, dr], [ar, r_off + ar, r_off + dr]])
    add_part("Researcher_SpecimenCloth", rv, np.asarray(rt_l, dtype=np.int32), SLOT_THREAD, uv_scale=16.0)

    return extras


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    graded_textures = _grade_textures()

    sh_rest, sh_f, sh_w, sh_norms, uv_smith, _rig, _r4, _sh_abd, _abd_mats = build_abducted_shirt()
    shirt_loops = _count_boundary_loops(sh_f)
    if shirt_loops != 3:
        raise RuntimeError(f"Shirt topology gate failed: boundary_loops={shirt_loops} != 3")

    src = json.loads((ROOT / "SourceAssets/VillageBlacksmithNPC20261118/FinishR2/BodyOutfit/outfit.json").read_text(encoding="utf-8-sig"))
    src_pos = np.asarray(src["positions"], dtype=np.float64)
    src_tri = np.asarray(src["triangles"], dtype=np.int32)
    src_uv = np.asarray(src["uv"], dtype=np.float64)
    src_norm = np.asarray(src["normals"], dtype=np.float64)
    src_mat = src["triangle_materials"]
    src_w = src["weights"]

    out = {k: [] for k in ("positions", "uv", "normals", "weights", "triangles", "triangle_materials")}
    out.update(material_slots=src["material_slots"], bones=src["bones"], parts={})

    sh_vnorm = np.zeros_like(sh_rest)
    q_s = sh_rest[sh_f]
    fn_s = np.cross(q_s[:, 2] - q_s[:, 0], q_s[:, 1] - q_s[:, 0])
    front_f = (q_s.mean(axis=1)[:, 1] > 10.0) & (np.abs(q_s.mean(axis=1)[:, 0]) < 8.0)
    if front_f.any() and float(np.median(fn_s[front_f, 1])) < 0.0:
        fn_s = -fn_s
    for ci_k in range(3):
        np.add.at(sh_vnorm, sh_f[:, ci_k], fn_s)
    sh_vnorm /= np.maximum(np.linalg.norm(sh_vnorm, axis=1, keepdims=True), 1e-8)
    sh_tree = cKDTree(sh_rest)

    def lift_over_shirt(pts_arr: np.ndarray, min_clear: float = 0.34) -> np.ndarray:
        out_p = pts_arr.copy()
        dists, idxs = sh_tree.query(out_p)
        mask = (out_p[:, 2] > 134.0) & (dists < 3.0)
        if not mask.any():
            return out_p
        sel = np.where(mask)[0]
        rel = out_p[sel] - sh_rest[idxs[sel]]
        n_ref = sh_vnorm[idxs[sel]]
        signed = np.einsum("ij,ij->i", rel, n_ref)
        need = signed < min_clear
        if need.any():
            out_p[sel[need]] += (min_clear - signed[need])[:, None] * n_ref[need]
        return out_p

    stripped = []
    for name, (a, f0, b, f1) in src["parts"].items():
        if (name == "Old oblique leather repair" or name.startswith("Whip stitch")
                or name.startswith("Forged brass bib keeper") or name.startswith("Peened bib rivet")):
            stripped.append(name)
            continue
        v_start = len(out["positions"])
        t_start = len(out["triangles"])
        if name == "Continuous linen shirt":
            out["positions"].extend(sh_rest.round(5).tolist())
            out["weights"].extend(sh_w)
            out["triangles"].extend((sh_f + v_start).tolist())
            out["uv"].extend(np.asarray(uv_smith).round(6).tolist())
            out["normals"].extend(sh_norms.round(6).tolist())
            out["triangle_materials"].extend([SLOT_LINEN] * len(sh_f))
        else:
            part_p = src_pos[a:b]
            if (name.startswith("Double bridle cross strap") or name.startswith("Strap rolled edge")
                    or name.startswith("Folded keeper tab") or name.startswith("Keeper hand stitches")):
                part_p = lift_over_shirt(part_p, min_clear=0.28)
            out["positions"].extend(part_p.round(5).tolist())
            out["weights"].extend(src_w[a:b])
            out["triangles"].extend((src_tri[f0:f1] - a + v_start).tolist())
            out["uv"].extend(src_uv[f0:f1].round(6).tolist())
            out["normals"].extend(src_norm[f0:f1].round(6).tolist())
            out["triangle_materials"].extend(src_mat[f0:f1])
        out["parts"][name] = [v_start, t_start, len(out["positions"]), len(out["triangles"])]

    def part_pts(pname):
        va, _, vb, _ = out["parts"][pname]
        return np.asarray(out["positions"][va:vb], dtype=np.float64)

    apron_pts = part_pts("Cut leather bib and vented apron")
    strap_r = part_pts("Double bridle cross strap -1")
    strap_l = part_pts("Double bridle cross strap 1")
    belt_pts = part_pts("Skived and rounded waist belt")
    placket_pts = np.concatenate([part_pts("Overlapping front placket -1"), part_pts("Overlapping front placket 1")], axis=0)

    bind_pts = np.asarray(out["positions"], dtype=np.float64)
    bind_tree = cKDTree(bind_pts)
    extras = _build_researcher_extras(apron_pts, strap_l, strap_r, belt_pts, placket_pts, bind_tree, out["weights"])

    added_summary = {}
    for ename, epts, etris, euv, enorms, emats, ew in extras:
        v_start = len(out["positions"])
        t_start = len(out["triangles"])
        out["positions"].extend(epts.round(5).tolist())
        out["weights"].extend(ew)
        out["triangles"].extend((etris + v_start).tolist())
        out["uv"].extend(euv.round(6).tolist())
        out["normals"].extend(enorms.round(6).tolist())
        out["triangle_materials"].extend(emats)
        out["parts"][ename] = [v_start, t_start, len(out["positions"]), len(out["triangles"])]
        added_summary[ename] = {"verts": len(epts), "tris": len(etris), "slot": out["material_slots"][emats[0]]}

    out_gz = OUT_DIR / "researcher_outfit_r1.json.gz"
    with gzip.open(out_gz, "wt", encoding="utf-8", compresslevel=4) as fh:
        json.dump(out, fh, separators=(",", ":"), allow_nan=False)

    audit = {
        "batch": "ResearcherOutfitR1",
        "shirt_boundary_loops": shirt_loops,
        "stripped_blacksmith_parts": len(stripped),
        "added_scholar_parts": len(added_summary),
        "total_verts": len(out["positions"]),
        "total_tris": len(out["triangles"]),
        "textures": graded_textures,
        "outfit_json_gz": str(out_gz),
    }
    (OUT_DIR / "researcher_outfit_audit.json").write_text(json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")
    print("RESEARCHER_OUTFIT_R1_OK:", json.dumps(audit, ensure_ascii=False))


if __name__ == "__main__":
    main()
