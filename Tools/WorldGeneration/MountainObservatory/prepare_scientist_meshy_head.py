"""Clean Meshy 7.1 Multi-View Mountain Observatory Scientist head GLB (Candidate A),
strip broken floating wire shards, repair all hair-dome pinhole slits watertight,
surgically inpaint the faint projected glasses-rim line on cheek/nose/temple skin,
slice cleanly strictly above the dark/beige Meshy stand collar on pure bare neck skin,
and fit bespoke vintage antique-brass round spectacles directly to the Meshy face landmarks.

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python \
    "D:/FPS3D/FPSGAME/Tools/WorldGeneration/MountainObservatory/prepare_scientist_meshy_head.py"

Outputs:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Scientist/MeshyHead/Cleaned/
    head_clean_ue.npz              (cleaned head mesh in UE cm coords, face looks +Y, bare neck cut ring)
    glasses_ue.npz                 (bespoke antique brass frame + clear optical lenses in identical UE cm space)
    head_clean_report.json
    Textures/T_Obs_Sci_Head_{BC,N,ORM}.png
  F:/FPSGAMEData/ArtReviews/MountainObservatory/Scientist_MeshyClean/
    01_front..06_back.png + clean_turnaround_sheet.png
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

MESHY_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\MountainObservatory\Scientist\MeshyHead"
)
MESHY_GLB = MESHY_DIR / "Meshy_Scientist_Head_MultiView.glb"
CLEAN_DIR = MESHY_DIR / "Cleaned"
TEX_DIR = CLEAN_DIR / "Textures"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MountainObservatory\Scientist_MeshyClean")


def unit(v: np.ndarray) -> np.ndarray:
    arr = np.asarray(v, dtype=np.float64)
    return arr / np.maximum(np.linalg.norm(arr, axis=-1, keepdims=True), 1e-9)


def smoothstep(lo: float, hi: float, x):
    t = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def save_rgba_bottomup(px_rgba: np.ndarray, dst: Path) -> None:
    """Save bottom-up float32 RGBA array [H, W, 4] as lossless 8-bit PNG via Blender."""
    h, w = px_rgba.shape[:2]
    img = bpy.data.images.new(dst.stem, width=w, height=h, alpha=False)
    img.pixels.foreach_set(np.clip(px_rgba, 0.0, 1.0).astype(np.float32).ravel())
    img.filepath_raw = str(dst)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def extract_raw_glb_textures(glb_path: Path) -> dict[str, np.ndarray]:
    """Extract lossless bottom-up float32 RGBA arrays directly from GLB binary buffer."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    raw = glb_path.read_bytes()
    if raw[:4] != b"glTF":
        raise RuntimeError(f"Invalid GLB: {glb_path}")
    chunks = {}
    off = 12
    while off + 8 <= len(raw):
        clen, ctype = struct.unpack_from("<II", raw, off)
        chunks[ctype] = raw[off + 8 : off + 8 + clen]
        off += 8 + clen
    gltf = json.loads(chunks[0x4E4F534A].decode("utf-8"))
    bin_buf = chunks[0x004E4942]

    out: dict[str, np.ndarray] = {}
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
        tmp = TEX_DIR / f"_tmp_{suffix}.png"
        tmp.write_bytes(blob)
        bl_img = bpy.data.images.load(str(tmp), check_existing=False)
        w, h = bl_img.size[0], bl_img.size[1]
        px = np.asarray(bl_img.pixels[:], dtype=np.float32).reshape(h, w, 4).copy()
        bpy.data.images.remove(bl_img)
        tmp.unlink(missing_ok=True)
        out[suffix] = px
    return out


def inpaint_projected_glasses_shadow(
    bm: bmesh.types.BMesh,
    uv_layer,
    bc_bu: np.ndarray,
    n_bu: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, int]:
    """Surgically remove ONLY Meshy's faint projected dark glasses-rim line on cheeks,
    nose bridge, and temple skin via rasterized 3D-masked harmonic diffusion.
    Strictly protects eyes, eyelids, lashes, eyebrows, nostrils, hairline, and sideburns!
    """
    h, w = bc_bu.shape[:2]
    zone_mask = np.zeros((h, w), dtype=bool)

    def in_rim_paint_zone(p: Vector) -> bool:
        # 1. Lower cheek & outer orbital skin rim arc (strictly below lower eyelid Z=0.098!)
        if -0.055 <= p.z <= 0.098 and 0.040 <= abs(p.x) <= 0.41 and p.y < -0.32:
            return True
        # 2. Nose bridge & inner-nose-side rim line strictly between inner eye canthi (|X| <= 0.108)
        if abs(p.x) <= 0.108 and 0.030 <= p.z <= 0.195 and p.y < -0.44:
            return True
        # 3. Outer eye-corner rim arc & cheek highlight (outside eye fissure |X| >= 0.285, below brow Z <= 0.205)
        if 0.285 <= abs(p.x) <= 0.425 and 0.045 <= p.z <= 0.205 and p.y < -0.28:
            return True
        # 4. Temple arm paint line between outer eye corner and front of ear (|X| >= 0.34, Y in [-0.38, -0.01])
        if abs(p.x) >= 0.34 and -0.38 <= p.y <= -0.01 and 0.085 <= p.z <= 0.192:
            return True
        return False

    # Rasterize bounding UV boxes of triangles inside the surgical cheek/bridge/temple rim zone
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        if len(f.loops) < 3:
            continue
        c = sum((lp.vert.co for lp in f.loops), Vector((0.0, 0.0, 0.0))) / len(f.loops)
        if not in_rim_paint_zone(c):
            continue
        us = [float(lp[uv_layer].uv.x) for lp in f.loops]
        vs = [float(lp[uv_layer].uv.y) for lp in f.loops]
        x0 = max(0, int(math.floor(min(us) * w)) - 1)
        x1 = min(w - 1, int(math.ceil(max(us) * w)) + 1)
        y0 = max(0, int(math.floor(min(vs) * h)) - 1)
        y1 = min(h - 1, int(math.ceil(max(vs) * h)) + 1)
        if (x1 - x0) < 64 and (y1 - y0) < 64:
            zone_mask[y0 : y1 + 1, x0 : x1 + 1] = True

    rgb = bc_bu[:, :, :3].astype(np.float32)
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    warm = rgb[:, :, 0] - rgb[:, :, 2]

    # Clean warm cheek/temple skin reference: luma > 0.44 and warm > 0.13
    clean_skin = (luma > 0.45) & (warm > 0.135) & (rgb[:, :, 0] > 0.52)

    # Box-filter count of nearby clean skin (radius 14 px) so we NEVER touch dark sideburns/hairline!
    # A thin painted glasses line (~4-9 px wide) on open skin is surrounded by >45% clean skin in a 29x29 window,
    # whereas sideburn/eyebrow hair has much lower clean-skin fraction on its interior!
    def box_mean(arr_f: np.ndarray, rad: int) -> np.ndarray:
        pad = np.pad(arr_f, rad, mode="edge")
        cs = np.cumsum(np.cumsum(pad, axis=0), axis=1)
        d = 2 * rad
        s = cs[d:, d:] - cs[:-d, d:] - cs[d:, :-d] + cs[:-d, :-d]
        return s / float(d * d)

    skin_frac = box_mean(clean_skin.astype(np.float32), 14)
    local_skin_luma = box_mean(np.where(clean_skin, luma, 0.0).astype(np.float32), 14) / np.maximum(skin_frac, 1e-4)

    # Flag strictly dark/desaturated glasses-line pixels sitting INSIDE open warm skin!
    rim_px = (
        zone_mask
        & (skin_frac > 0.45)
        & ((luma < local_skin_luma - 0.048) | (warm < 0.132))
        & (luma < 0.60)
    )

    # Dilate rim_px by 3 pixels to cleanly swallow antialiased dark halo & normal-ridge fringes!
    for _ in range(3):
        d = rim_px.copy()
        d[1:, :] |= rim_px[:-1, :]
        d[:-1, :] |= rim_px[1:, :]
        d[:, 1:] |= rim_px[:, :-1]
        d[:, :-1] |= rim_px[:, 1:]
        rim_px = d & zone_mask & (skin_frac > 0.40)

    n_painted = int(rim_px.sum())
    bc_out = bc_bu.copy()
    n_out = n_bu.copy()
    if n_painted > 0:
        # Initialize masked pixels with local clean skin mean, then run 55 Jacobi harmonic diffusion passes!
        work_bc = bc_out[:, :, :3].copy()
        work_n = n_out[:, :, :3].copy()
        for c_i in range(3):
            init_ch = box_mean(np.where(~rim_px, work_bc[:, :, c_i], 0.0), 10) / np.maximum(
                box_mean((~rim_px).astype(np.float32), 10), 1e-4
            )
            work_bc[:, :, c_i] = np.where(rim_px, init_ch, work_bc[:, :, c_i])
            init_n = box_mean(np.where(~rim_px, work_n[:, :, c_i], 0.0), 8) / np.maximum(
                box_mean((~rim_px).astype(np.float32), 8), 1e-4
            )
            work_n[:, :, c_i] = np.where(rim_px, init_n, work_n[:, :, c_i])

        ys, xs = np.nonzero(rim_px)
        ys_u = np.clip(ys - 1, 0, h - 1)
        ys_d = np.clip(ys + 1, 0, h - 1)
        xs_l = np.clip(xs - 1, 0, w - 1)
        xs_r = np.clip(xs + 1, 0, w - 1)
        for _ in range(55):
            avg_bc = 0.25 * (
                work_bc[ys_u, xs] + work_bc[ys_d, xs] + work_bc[ys, xs_l] + work_bc[ys, xs_r]
            )
            work_bc[ys, xs] = avg_bc
            avg_n = 0.25 * (
                work_n[ys_u, xs] + work_n[ys_d, xs] + work_n[ys, xs_l] + work_n[ys, xs_r]
            )
            work_n[ys, xs] = avg_n
        bc_out[:, :, :3] = work_bc
        n_out[:, :, :3] = work_n

    print(f"GLASSES_SHADOW_INPAINT pixels={n_painted} zone_px={int(zone_mask.sum())}", flush=True)
    return bc_out, n_out, n_painted


def build_bespoke_spectacles(
    pupil_l: np.ndarray,
    pupil_r: np.ndarray,
    nose_bridge: np.ndarray,
    ear_l_top: np.ndarray,
    ear_r_top: np.ndarray,
) -> tuple[dict, dict]:
    """Build bespoke vintage antique-brass round-panto spectacles (Candidate A design)
    directly in Meshy Blender coordinates (-Y front, +X subject left, +Z up) so they fit
    THIS Meshy face with 0.1 mm accuracy!

    Returns two mesh dicts (frame_mesh, lens_mesh), each containing:
      p_bl (N, 3), n_bl (N, 3), uv (N, 2), tris (M, 3)
    """
    # Symmetrize eye centers smoothly around facial midline X_mid
    x_mid = 0.5 * (pupil_l[0] + pupil_r[0])
    half_ipd = 0.5 * abs(pupil_l[0] - pupil_r[0])
    # Slightly generous optical center spacing matching Candidate A vintage round frames
    eye_dx = max(half_ipd, 0.205)
    eye_z = 0.5 * (pupil_l[2] + pupil_r[2]) - 0.008  # lens center sits ~1.2 mm below pupil for classic scholar look
    # Frame plane sits cleanly in front of eyelashes & cheekbones (nose bridge apex is Y ≈ -0.565, eyes -0.520)
    frame_y = min(float(nose_bridge[1]) - 0.038, -0.598)

    # Classic Candidate A vintage panto-round lens radius (delicate scholarly brass wire!)
    rx = 0.152  # ~47.5 mm vintage round-panto width at adult scale
    ry = 0.135  # ~42.5 mm height
    rim_tube_r = 0.0066  # ~1.04 mm delicate crisp antique brass wire rim (matches Candidate A!)
    temple_r = 0.0056    # ~0.88 mm refined brass temple arm

    f_pts: list[np.ndarray] = []
    f_nrm: list[np.ndarray] = []
    f_uv: list[np.ndarray] = []
    f_tri: list[list[int]] = []

    def add_tube(centerline: np.ndarray, radii: np.ndarray, segs: int = 12, closed: bool = False, cap_ends: bool = True):
        """Sweep a smooth parallel-transport circular tube along a 3D centerline."""
        n_pts = len(centerline)
        tans = np.zeros_like(centerline)
        if closed:
            for i in range(n_pts):
                tans[i] = unit(centerline[(i + 1) % n_pts] - centerline[(i - 1) % n_pts])
        else:
            tans[0] = unit(centerline[1] - centerline[0])
            tans[-1] = unit(centerline[-1] - centerline[-2])
            for i in range(1, n_pts - 1):
                tans[i] = unit(centerline[i + 1] - centerline[i - 1])

        ref = np.array([0.0, 1.0, 0.0]) if abs(tans[0][1]) < 0.85 else np.array([0.0, 0.0, 1.0])
        n0 = unit(np.cross(tans[0], ref))
        b0 = unit(np.cross(tans[0], n0))
        normals = [n0]
        binorms = [b0]
        for i in range(1, n_pts):
            # Parallel transport to avoid twist seams
            t_prev, t_cur = tans[i - 1], tans[i]
            axis = np.cross(t_prev, t_cur)
            sin_a = float(np.linalg.norm(axis))
            cos_a = float(np.clip(np.dot(t_prev, t_cur), -1.0, 1.0))
            if sin_a > 1e-7:
                ax = axis / sin_a
                ang = math.atan2(sin_a, cos_a)
                # Rodrigues rotation of previous normal
                def rot(v):
                    return v * math.cos(ang) + np.cross(ax, v) * math.sin(ang) + ax * np.dot(ax, v) * (1.0 - math.cos(ang))
                ni = unit(rot(normals[-1]))
            else:
                ni = normals[-1].copy()
            ni = unit(ni - t_cur * float(np.dot(ni, t_cur)))
            bi = unit(np.cross(t_cur, ni))
            normals.append(ni)
            binorms.append(bi)

        # If closed, distribute any residual holonomy twist evenly around loop!
        twist_fix = 0.0
        if closed:
            # Angle between transported last normal and first normal around tans[0]
            n_end = unit(normals[-1] - tans[0] * float(np.dot(normals[-1], tans[0])))
            sin_t = float(np.dot(np.cross(n_end, normals[0]), tans[0]))
            cos_t = float(np.clip(np.dot(n_end, normals[0]), -1.0, 1.0))
            twist_fix = math.atan2(sin_t, cos_t)

        base = len(f_pts)
        for i in range(n_pts):
            ang_off = (i / float(n_pts)) * twist_fix if closed else 0.0
            r = float(radii[i])
            u_along = i / float(max(1, n_pts - 1))
            for j in range(segs):
                th = (j / float(segs)) * math.tau + ang_off
                dir_v = math.cos(th) * normals[i] + math.sin(th) * binorms[i]
                f_pts.append(centerline[i] + dir_v * r)
                f_nrm.append(dir_v)
                f_uv.append(np.array([u_along, j / float(segs)], dtype=np.float64))

        ring_count = n_pts if closed else n_pts - 1
        for i in range(ring_count):
            i_next = (i + 1) % n_pts
            for j in range(segs):
                jn = (j + 1) % segs
                a0 = base + i * segs + j
                a1 = base + i * segs + jn
                b0 = base + i_next * segs + j
                b1 = base + i_next * segs + jn
                f_tri.append([a0, b0, b1])
                f_tri.append([a0, b1, a1])

        if (not closed) and cap_ends:
            # Start cap
            c0 = len(f_pts)
            f_pts.append(centerline[0].copy())
            f_nrm.append(-tans[0])
            f_uv.append(np.array([0.0, 0.5]))
            for j in range(segs):
                jn = (j + 1) % segs
                f_tri.append([c0, base + jn, base + j])
            # End cap
            c1 = len(f_pts)
            f_pts.append(centerline[-1].copy())
            f_nrm.append(tans[-1])
            f_uv.append(np.array([1.0, 0.5]))
            e_base = base + (n_pts - 1) * segs
            for j in range(segs):
                jn = (j + 1) % segs
                f_tri.append([c1, e_base + j, e_base + jn])

    # Lens arrays (subtle thin concave optical glass disc seated cleanly inside each brass rim)
    l_pts: list[np.ndarray] = []
    l_nrm: list[np.ndarray] = []
    l_uv: list[np.ndarray] = []
    l_tri: list[list[int]] = []

    def panto_point(side: float, theta: float) -> np.ndarray:
        """Panto-round contour (subtle gentle wrap curving back toward temples + slight flat upper brow)."""
        ca = math.cos(theta)
        sa = math.sin(theta)
        # Subtle vintage panto shape: gently fuller lower oval, slightly refined brow top
        px = x_mid + side * (eye_dx + rx * ca)
        py_wrap = frame_y + 0.042 * ((px - x_mid) ** 2 / ((eye_dx + rx) ** 2))  # gentle 4-deg facial wrap
        panto_z = ry * sa * (0.94 if sa > 0 else 1.03)
        pz = eye_z + panto_z
        return np.array([px, py_wrap, pz], dtype=np.float64)

    # 1. Left (+1) & Right (-1) Round-Panto Brass Rims + Thin Optical Glass Lenses
    n_rim = 48
    for side in (-1.0, 1.0):
        ring_pts = np.array([panto_point(side, (k / float(n_rim)) * math.tau) for k in range(n_rim)], dtype=np.float64)
        add_tube(ring_pts, np.full(n_rim, rim_tube_r, dtype=np.float64), segs=12, closed=True)

        # Build double-sided ultra-thin meniscus glass disc slightly recessed inside the brass rim
        cx = x_mid + side * eye_dx
        cy_c = frame_y + 0.042 * ((cx - x_mid) ** 2 / ((eye_dx + rx) ** 2)) - 0.008  # gentle outward meniscus curve
        cz = eye_z
        lb = len(l_pts)
        # Front surface (facing -Y)
        l_pts.append(np.array([cx, cy_c, cz]))
        l_nrm.append(np.array([0.0, -1.0, 0.0]))
        l_uv.append(np.array([0.5, 0.5]))
        for k in range(n_rim):
            p = ring_pts[k]
            q = np.array([cx + (p[0] - cx) * 0.96, p[1] - 0.001, cz + (p[2] - cz) * 0.96])
            l_pts.append(q)
            l_nrm.append(unit(np.array([0.12 * (q[0] - cx), -1.0, 0.12 * (q[2] - cz)])))
            l_uv.append(np.array([0.5 + 0.48 * math.cos(k * math.tau / n_rim), 0.5 + 0.48 * math.sin(k * math.tau / n_rim)]))
        for k in range(n_rim):
            kn = (k + 1) % n_rim
            if side > 0:
                l_tri.append([lb, lb + 1 + k, lb + 1 + kn])
            else:
                l_tri.append([lb, lb + 1 + kn, lb + 1 + k])

    # 2. Classic Arched Vintage Saddle Nose Bridge (connecting inner rim points at theta = pi)
    p_inner_r = panto_point(-1.0, math.pi)
    p_inner_l = panto_point(+1.0, math.pi)
    # Slightly raised bridge attachment (+18 deg above horizontal centerline) matching Candidate A!
    p_br_r = panto_point(-1.0, math.pi - math.radians(14.0))
    p_br_l = panto_point(+1.0, math.pi - math.radians(14.0))
    n_br = 15
    br_pts = []
    for k in range(n_br):
        t = k / float(n_br - 1)
        arch = math.sin(t * math.pi)
        pt = p_br_r * (1.0 - t) + p_br_l * t
        pt[2] += 0.034 * arch   # graceful classical rounded arch over nose bridge!
        pt[1] -= 0.010 * arch   # cleanly clears nose bridge skin!
        br_pts.append(pt)
    add_tube(np.asarray(br_pts), np.full(n_br, rim_tube_r * 0.98), segs=10, closed=False)

    # 3. Delicate Nose Pad Arms + Pear-Shaped Brass Nose Pads resting lightly against nose bridge sides
    for side in (-1.0, 1.0):
        attach = panto_point(side, math.pi + math.radians(18.0))
        pad_c = np.array([x_mid + side * 0.048, float(nose_bridge[1]) + 0.012, eye_z - 0.008], dtype=np.float64)
        arm = np.array([
            attach,
            0.5 * (attach + pad_c) + np.array([-side * 0.006, 0.014, -0.012]),
            pad_c,
        ])
        add_tube(arm, np.array([0.0048, 0.0045, 0.0048]), segs=8, closed=False)
        # Small vertical oval nose pad
        pad_cl = np.array([
            pad_c + np.array([0.0, 0.0, -0.018]),
            pad_c,
            pad_c + np.array([0.0, 0.0, +0.018]),
        ])
        add_tube(pad_cl, np.array([0.006, 0.010, 0.006]), segs=8, closed=False)

    # 4. End-Piece Hinges + Swept Antique-Brass Temple Arms curving cleanly OVER the ear helices (zero hair clip!)
    for side, ear_top in ((-1.0, ear_r_top), (+1.0, ear_l_top)):
        # Outer rim hinge attachment (+8 deg above horizontal)
        lug_start = panto_point(side, math.radians(8.0))
        # Sleek vintage end-piece lug hugging face silhouette (NO wide wings!)
        lug_outer_x = abs(lug_start[0]) + 0.018
        lug_end = np.array([x_mid + side * lug_outer_x, lug_start[1] + 0.016, lug_start[2]], dtype=np.float64)
        add_tube(
            np.array([lug_start, 0.5 * (lug_start + lug_end), lug_end]),
            np.array([rim_tube_r * 1.12, rim_tube_r * 1.22, rim_tube_r * 1.04]),
            segs=10,
            closed=False,
        )

        # Temple arm sweeps cleanly OUTSIDE temple skin & hair -> rests cleanly ON TOP of ear-skull crease!
        # Subject's right temple (-X, side=-1) has fuller 70/30 swept hair mass -> +0.022 extra lateral clearance!
        side_hair_pad = 0.024 if side < 0 else 0.004
        ex_temple = max(lug_outer_x + 0.048, abs(float(ear_top[0])) - 0.010) + side_hair_pad
        ex_ear = abs(float(ear_top[0])) - 0.012 + (0.012 if side < 0 else 0.0)
        ey = float(ear_top[1])
        ez = float(ear_top[2]) + 0.008  # rests right on top of the ear helix root!
        ctrl = np.array([
            lug_end,
            np.array([x_mid + side * (lug_outer_x + 0.036 + 0.5 * side_hair_pad), lug_end[1] + 0.14, lug_end[2] + 0.006]),
            np.array([x_mid + side * (ex_temple + 0.018), -0.24, 0.5 * (lug_end[2] + ez) + 0.010]),
            np.array([x_mid + side * (ex_temple + 0.014), -0.04, ez + 0.012]),
            np.array([x_mid + side * (ex_ear + 0.024), ey - 0.01, ez + 0.010]),
            np.array([x_mid + side * (ex_ear + 0.014), ey + 0.06, ez - 0.018]),
            np.array([x_mid + side * (ex_ear + 0.004), ey + 0.09, ez - 0.075]),
        ], dtype=np.float64)

        # Evaluate smooth Catmull-Rom / cubic polyline through control points
        dense = []
        n_seg = 6
        for i in range(len(ctrl) - 1):
            p0 = ctrl[max(0, i - 1)]
            p1 = ctrl[i]
            p2 = ctrl[i + 1]
            p3 = ctrl[min(len(ctrl) - 1, i + 2)]
            for s in range(n_seg):
                t = s / float(n_seg)
                t2, t3 = t * t, t * t * t
                q = 0.5 * (
                    2.0 * p1
                    + (-p0 + p2) * t
                    + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                    + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
                )
                dense.append(q)
        dense.append(ctrl[-1])
        dense_arr = np.asarray(dense, dtype=np.float64)
        # Gently thicken ear-tip sleeve on final 25% of temple arm
        ts = np.linspace(0.0, 1.0, len(dense_arr))
        rad_arr = temple_r * (1.0 + 0.35 * smoothstep(0.72, 0.92, ts))
        add_tube(dense_arr, rad_arr, segs=10, closed=False)

    frame_mesh = {
        "p_bl": np.asarray(f_pts, dtype=np.float64),
        "n_bl": unit(np.asarray(f_nrm, dtype=np.float64)),
        "uv": np.asarray(f_uv, dtype=np.float64),
        "tris": np.asarray(f_tri, dtype=np.int64),
    }
    lens_mesh = {
        "p_bl": np.asarray(l_pts, dtype=np.float64),
        "n_bl": unit(np.asarray(l_nrm, dtype=np.float64)),
        "uv": np.asarray(l_uv, dtype=np.float64),
        "tris": np.asarray(l_tri, dtype=np.int64),
    }
    return frame_mesh, lens_mesh


def crop_mesh_fn(p: np.ndarray, n: np.ndarray, uv: np.ndarray, f: np.ndarray, eval_fn):
    """Exact edge-plane mesh crop returning surviving mesh + cut boundary edge vertex indices."""
    dist = np.asarray(eval_fn(p), dtype=np.float64)
    inside = dist >= 0.0
    keep_tri = inside[f].all(axis=1)
    orig = np.flatnonzero(inside)
    reindex = np.full(len(inside), -1, dtype=np.int64)
    reindex[orig] = np.arange(len(orig))

    op = p[orig].tolist()
    on = n[orig].tolist()
    ou = uv[orig].tolist()
    of = reindex[f[keep_tri]].tolist()
    cross: dict[tuple[int, int], int] = {}
    edges: list[int] = []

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

    return (
        np.asarray(op, dtype=np.float64),
        unit(np.asarray(on, dtype=np.float64)),
        np.asarray(ou, dtype=np.float64),
        np.asarray(of, dtype=np.int64),
        edges,
    )


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    raw_tex = extract_raw_glb_textures(MESHY_GLB)
    bc_bu = raw_tex["BC"]
    n_bu = raw_tex["N"]
    mr_bu = raw_tex["MR"]

    # Import GLB
    bpy.ops.import_scene.gltf(filepath=str(MESHY_GLB))
    ob = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    ob.data.transform(ob.matrix_world.copy())
    ob.matrix_world.identity()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is None:
        raise RuntimeError("Meshy GLB has no active UV layer!")

    # 1. Weld UV seam splits (preserves loop UVs automatically!)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2.5e-4)
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()

    # 2. Keep strictly the largest connected island (drops all 100 broken floating wire shards & hair specks!)
    vis: set[int] = set()
    islands: list[list] = []
    for v in bm.verts:
        if v.index in vis:
            continue
        comp = []
        st = [v]
        while st:
            cur = st.pop()
            if cur.index in vis:
                continue
            vis.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis:
                    st.append(nb)
        islands.append(comp)
    islands.sort(key=len, reverse=True)
    if len(islands) > 1:
        bmesh.ops.delete(bm, geom=[v for c in islands[1:] for v in c], context="VERTS")
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 3. Clean wire/pinched non-manifold faces
    for _ in range(3):
        bm.edges.ensure_lookup_table()
        we = [e for e in bm.edges if len(e.link_faces) == 0]
        if we:
            bmesh.ops.delete(bm, geom=we, context="EDGES")
        bm.edges.ensure_lookup_table()
        pinched = list({f for e in bm.edges if len(e.link_faces) > 2 for f in e.link_faces})
        if pinched:
            bmesh.ops.delete(bm, geom=pinched, context="FACES")
        bm.verts.ensure_lookup_table()
        lv = [v for v in bm.verts if len(v.link_faces) == 0]
        if lv:
            bmesh.ops.delete(bm, geom=lv, context="VERTS")

    # Drop any tiny islands split off by non-manifold clean
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    vis_c: set[int] = set()
    comps_c = []
    for v in bm.verts:
        if v.index in vis_c:
            continue
        comp = []
        st = [v]
        while st:
            cur = st.pop()
            if cur.index in vis_c:
                continue
            vis_c.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in vis_c:
                    st.append(nb)
        comps_c.append(comp)
    comps_c.sort(key=len, reverse=True)
    if len(comps_c) > 1:
        bmesh.ops.delete(bm, geom=[v for c in comps_c[1:] for v in c], context="VERTS")

    # 4. Surgically inpaint faint projected glasses-rim shadow on cheeks/nose-bridge/temples
    bc_clean, n_clean, inpainted_px = inpaint_projected_glasses_shadow(bm, uv_layer, bc_bu, n_bu)

    # Calibrate natural ORM: R=1.0 AO, G=calibrated matte skin/hair roughness, B=0.0 non-metallic
    r_ch = np.clip(0.26 + mr_bu[:, :, 1] * 0.74, 0.28, 0.90)
    orm_bu = np.stack([np.ones_like(r_ch), r_ch, np.zeros_like(r_ch), np.ones_like(r_ch)], axis=-1)

    bc_path = TEX_DIR / "T_Obs_Sci_Head_BC.png"
    n_path = TEX_DIR / "T_Obs_Sci_Head_N.png"
    orm_path = TEX_DIR / "T_Obs_Sci_Head_ORM.png"
    save_rgba_bottomup(bc_clean, bc_path)
    save_rgba_bottomup(n_clean, n_path)
    save_rgba_bottomup(orm_bu, orm_path)

    # Helper to sample cleaned BC luma/warm at any Blender UV (v=0 bottom!)
    bc_h, bc_w = bc_clean.shape[:2]

    def uv_rgb(uv_xy: tuple[float, float]) -> np.ndarray:
        cx = max(0, min(bc_w - 1, int(uv_xy[0] * bc_w)))
        cy = max(0, min(bc_h - 1, int(uv_xy[1] * bc_h)))
        return bc_clean[cy, cx, :3]

    def uv_luma(uv_xy: tuple[float, float]) -> float:
        rgb = uv_rgb(uv_xy)
        return float(0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2])

    # 5. Heal ONLY rear/side hair-dome pinhole slits watertight (NEVER pull front forehead hairline or bangs!)
    skull_c = Vector((0.0, 0.08, 0.25))

    def is_hair_dome_vert(v) -> bool:
        p = v.co
        # STRICTLY behind the forehead hairline (p.y > -0.10) so front bangs & forehead hairline stay 100% pristine!
        if p.y <= -0.10 or p.z < -0.12:
            return False
        # Exclude ear helix
        if abs(p.x) > 0.37 and -0.18 <= p.z <= 0.25 and -0.10 <= p.y <= 0.32:
            return False
        if v.link_loops:
            lu = uv_luma((float(v.link_loops[0][uv_layer].uv.x), float(v.link_loops[0][uv_layer].uv.y)))
            return lu < 0.26
        return False

    # Pull ONLY genuine deep inward hair-dome crevice pockets (> 0.022m deep!) smoothly onto outer hair dome
    bm.verts.ensure_lookup_table()
    dome_verts = [v for v in bm.verts if is_hair_dome_vert(v)]
    pulled_pockets = 0
    if dome_verts:
        d_dirs = np.array([(v.co - skull_c).normalized()[:] for v in dome_verts], dtype=np.float64)
        d_rads = np.array([(v.co - skull_c).length for v in dome_verts], dtype=np.float64)
        dots = d_dirs @ d_dirs.T
        for i, v in enumerate(dome_verts):
            nb_r = d_rads[dots[i] > 0.992]
            if len(nb_r) >= 8:
                outer_r = float(np.percentile(nb_r, 80))
                if d_rads[i] < outer_r - 0.022:
                    v.co = skull_c + (v.co - skull_c).normalized() * (outer_r - 0.004)
                    pulled_pockets += 1

    # Fan-cap EVERY open pinhole loop (skip large open bottom rim if any > 250 edges)
    bm.edges.ensure_lookup_table()
    b_edges = [e for e in bm.edges if e.is_boundary]
    vis_be = set()
    filled_face_set = set()
    filled_verts = set()
    for e0 in b_edges:
        if e0 in vis_be or not e0.is_valid:
            continue
        comp_e = []
        st = [e0]
        while st:
            ce = st.pop()
            if ce in vis_be:
                continue
            vis_be.add(ce)
            comp_e.append(ce)
            for v in ce.verts:
                for ne in v.link_edges:
                    if ne.is_boundary and ne not in vis_be:
                        st.append(ne)
        comp_v = list({v for ce in comp_e for v in ce.verts})
        if len(comp_v) < 3 or len(comp_e) > 250:
            continue
        c_pos = sum((v.co for v in comp_v), Vector((0.0, 0.0, 0.0))) / len(comp_v)
        on_hair_dome = sum(1 for v in comp_v if is_hair_dome_vert(v)) >= max(1, len(comp_v) // 2)
        # For UV selection, ALSO treat front bangs pinholes (dark hair luma < 0.30, Z > 0.12) as hair so
        # no tan skin UV flecks ever appear inside swept bangs!
        dark_count = sum(
            1
            for v in comp_v
            if v.co.z > 0.12
            and v.link_loops
            and uv_luma((float(v.link_loops[0][uv_layer].uv.x), float(v.link_loops[0][uv_layer].uv.y))) < 0.30
        )
        on_hair_uv = on_hair_dome or (dark_count >= max(1, len(comp_v) // 2))
        if on_hair_dome:
            out_r = float(np.percentile([(v.co - skull_c).length for v in comp_v], 75))
            c_pos = skull_c + (c_pos - skull_c).normalized() * out_r
        cv = bm.verts.new(c_pos)
        filled_verts.add(cv)
        cand_uvs = [
            (float(olp[uv_layer].uv.x), float(olp[uv_layer].uv.y))
            for v in comp_v
            for olp in v.link_loops
            if olp.face not in filled_face_set
        ]
        if on_hair_uv and cand_uvs:
            # Pick rich mid-dark espresso hair texel strictly from dark hair UVs (never tan forehead skin!)
            dark_uvs = [u for u in cand_uvs if uv_luma(u) < 0.26]
            pool = dark_uvs if dark_uvs else cand_uvs
            pool.sort(key=uv_luma)
            c_uv = pool[min(len(pool) - 1, max(0, int(len(pool) * 0.45)))]
        else:
            c_uv = cand_uvs[0] if cand_uvs else (0.5, 0.5)

        for ce in comp_e:
            if not ce.is_valid or len(ce.link_faces) != 1:
                continue
            f_adj = ce.link_faces[0]
            lp_adj = next((lp for lp in f_adj.loops if lp.edge == ce), None)
            if lp_adj is None:
                continue
            va = lp_adj.link_loop_next.vert
            vb = lp_adj.vert
            try:
                nf = bm.faces.new((va, vb, cv))
                filled_face_set.add(nf)
                filled_verts.add(va)
                filled_verts.add(vb)
                for lp in nf.loops:
                    if lp.vert == cv or on_hair_uv:
                        lp[uv_layer].uv = c_uv
                    else:
                        picked = next(
                            (
                                (float(o[uv_layer].uv.x), float(o[uv_layer].uv.y))
                                for o in lp.vert.link_loops
                                if o.face not in filled_face_set
                            ),
                            c_uv,
                        )
                        lp[uv_layer].uv = picked
            except ValueError:
                pass

    # Gentle smoothing strictly on newly healed hair pinhole vertices!
    heal_hair = [v for v in filled_verts if v.is_valid and is_hair_dome_vert(v)]
    if heal_hair:
        for _ in range(3):
            bmesh.ops.smooth_vert(bm, verts=heal_hair, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 6. Measure exact facial landmarks for bespoke glasses & color-guided bare-neck cut!
    v_pos = np.array([v.co[:] for v in bm.verts], dtype=np.float64)
    v_rgb = np.zeros((len(bm.verts), 3), dtype=np.float32)
    for idx, v in enumerate(bm.verts):
        if v.link_loops:
            lp_uv = v.link_loops[0][uv_layer].uv
            v_rgb[idx] = uv_rgb((float(lp_uv.x), float(lp_uv.y)))
    v_luma = 0.299 * v_rgb[:, 0] + 0.587 * v_rgb[:, 1] + 0.114 * v_rgb[:, 2]
    v_warm = v_rgb[:, 0] - v_rgb[:, 2]

    # Pupils (dark iris on eye front)
    def find_pupil(xlo: float, xhi: float, fallback: list[float]) -> np.ndarray:
        m = (
            (v_pos[:, 0] >= xlo)
            & (v_pos[:, 0] <= xhi)
            & (v_pos[:, 2] >= 0.08)
            & (v_pos[:, 2] <= 0.19)
            & (v_pos[:, 1] < -0.45)
            & (v_luma < 0.20)
        )
        if int(m.sum()) >= 3:
            return np.median(v_pos[m], axis=0)
        return np.array(fallback, dtype=np.float64)

    pupil_l = find_pupil(0.14, 0.28, [0.210, -0.518, 0.138])
    pupil_r = find_pupil(-0.28, -0.14, [-0.190, -0.518, 0.136])
    # Nose bridge apex between pupils
    nb_m = (np.abs(v_pos[:, 0]) < 0.035) & (v_pos[:, 2] >= 0.10) & (v_pos[:, 2] <= 0.16) & (v_pos[:, 1] < -0.45)
    nose_bridge = v_pos[nb_m][int(np.argmin(v_pos[nb_m, 1]))] if nb_m.any() else np.array([0.0, -0.568, 0.135])
    # Ear top helix landmarks (highest point of outer ear where temple arms rest)
    def find_ear_top(sgn: float, fallback: list[float]) -> np.ndarray:
        m = (v_pos[:, 0] * sgn > 0.43) & (v_pos[:, 1] >= -0.04) & (v_pos[:, 1] <= 0.24) & (v_pos[:, 2] >= 0.08) & (v_pos[:, 2] <= 0.24)
        if m.any():
            ep = v_pos[m]
            return np.array([float(np.percentile(ep[:, 0] * sgn, 75)) * sgn, float(np.percentile(ep[:, 1], 35)), float(np.percentile(ep[:, 2], 82))])
        return np.array(fallback, dtype=np.float64)

    ear_l_top = find_ear_top(+1.0, [0.475, 0.05, 0.185])
    ear_r_top = find_ear_top(-1.0, [-0.475, 0.05, 0.185])

    print(
        f"LANDMARKS pupil_l={np.round(pupil_l,3)} pupil_r={np.round(pupil_r,3)} "
        f"nose_bridge={np.round(nose_bridge,3)} ear_l={np.round(ear_l_top,3)} ear_r={np.round(ear_r_top,3)}",
        flush=True,
    )

    # 7. Compute exact color-guided bare-neck cut curve z_cut(theta) strictly ABOVE dark & beige Meshy collar!
    neck_c_xy = np.array([0.0, 0.06], dtype=np.float64)
    n_bins = 36
    bin_angles = np.linspace(-math.pi, math.pi, n_bins, endpoint=False)
    v_ang = np.arctan2(v_pos[:, 1] - neck_c_xy[1], v_pos[:, 0] - neck_c_xy[0])
    # Collar pixels strictly below Z = -0.37: dark charcoal (luma < 0.30, warm < 0.08) OR beige inner lapel (warm < 0.155)
    is_collar_v = (v_pos[:, 2] < -0.375) & (((v_luma < 0.30) & (v_warm < 0.085)) | ((v_pos[:, 2] < -0.46) & (v_warm < 0.165)))
    raw_cut = np.full(n_bins, -0.52, dtype=np.float64)
    for b_i, ang0 in enumerate(bin_angles):
        da = np.abs(np.arctan2(np.sin(v_ang - ang0), np.cos(v_ang - ang0)))
        bm_ang = is_collar_v & (da < math.radians(14.0))
        if bm_ang.any():
            max_col_z = float(np.percentile(v_pos[bm_ang, 2], 98))
            raw_cut[b_i] = max_col_z + 0.032
        else:
            # Pure bare front throat (no collar in this angular sector!) -> cleanly below chin (-0.578)
            raw_cut[b_i] = -0.640
    # Smooth periodic low-pass filter (keeps cut ring organically smooth, zero jagged steps!)
    # First take periodic local max with radius 1 so no collar peak ever peeks through, then smooth!
    pad_c = np.concatenate([raw_cut[-2:], raw_cut, raw_cut[:2]])
    env_cut = np.maximum.reduce([pad_c[1:-3], pad_c[2:-2], pad_c[3:-1]])
    for _ in range(3):
        p2 = np.concatenate([env_cut[-1:], env_cut, env_cut[:1]])
        env_cut = 0.25 * p2[:-2] + 0.50 * p2[1:-1] + 0.25 * p2[2:]
    # Clamp strictly below nape hairline (-0.382 at back) and below chin (-0.592 at front -pi/2)
    for b_i, ang0 in enumerate(bin_angles):
        front_w = float(smoothstep(0.2, 0.85, -math.sin(ang0)))
        hi_cap = -0.385 * (1.0 - front_w) + (-0.595) * front_w
        env_cut[b_i] = min(env_cut[b_i], hi_cap)
    print(
        f"NECK_CUT_CURVE minZ={env_cut.min():.3f} (front) maxZ={env_cut.max():.3f} (back/sides)",
        flush=True,
    )

    def eval_bare_neck_cut(pts_bl: np.ndarray) -> np.ndarray:
        angs = np.arctan2(pts_bl[:, 1] - neck_c_xy[1], pts_bl[:, 0] - neck_c_xy[0])
        # Periodic linear interpolation on bin_angles [-pi, pi)
        idx_f = ((angs + math.pi) / math.tau) * n_bins
        i0 = np.floor(idx_f).astype(np.int64) % n_bins
        i1 = (i0 + 1) % n_bins
        frac = idx_f - np.floor(idx_f)
        z_thr = env_cut[i0] * (1.0 - frac) + env_cut[i1] * frac
        return pts_bl[:, 2] - z_thr

    # Write cleaned BMesh back to Blender mesh & extract per-loop unique vertices
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    me = ob.data
    me.calc_loop_triangles()
    uv_data = me.uv_layers.active.data
    corner_keys: dict[tuple, int] = {}
    h_p_bl, h_n_bl, h_uv_bl, h_tris_bl = [], [], [], []
    for lt in me.loop_triangles:
        tri = []
        for li in lt.loops:
            vi = me.loops[li].vertex_index
            uv = uv_data[li].uv
            u_v, v_v = float(uv.x), float(uv.y)  # bottom-up UV for now
            key = (vi, round(u_v, 5), round(v_v, 5))
            idx = corner_keys.get(key)
            if idx is None:
                v_co = me.vertices[vi].co
                v_no = me.vertices[vi].normal
                idx = len(h_p_bl)
                corner_keys[key] = idx
                h_p_bl.append([float(v_co.x), float(v_co.y), float(v_co.z)])
                h_n_bl.append([float(v_no.x), float(v_no.y), float(v_no.z)])
                h_uv_bl.append([u_v, v_v])
            tri.append(idx)
        h_tris_bl.append(tri)

    h_p_bl = np.asarray(h_p_bl, dtype=np.float64)
    h_n_bl = unit(np.asarray(h_n_bl, dtype=np.float64))
    h_uv_bl = np.asarray(h_uv_bl, dtype=np.float64)
    h_tris_bl = np.asarray(h_tris_bl, dtype=np.int64)

    # Slice off Meshy's dark & beige stand collar cleanly along eval_bare_neck_cut!
    cp_bl, cn_bl, cuv_bl, ctri_bl, cut_edge_ids = crop_mesh_fn(
        h_p_bl, h_n_bl, h_uv_bl, h_tris_bl, eval_bare_neck_cut
    )
    # Also prune any tiny disconnected dark stand-collar rim arc sticking out at back nape!
    # IMPORTANT: cluster connectivity in 3D welded position space (NOT UV-split vertex indices)!
    pos_keys = [tuple(np.round(pt, 4)) for pt in cp_bl]
    pos_to_id: dict[tuple, int] = {}
    v_to_pid = np.empty(len(cp_bl), dtype=np.int64)
    for vi, pk in enumerate(pos_keys):
        pid = pos_to_id.get(pk)
        if pid is None:
            pid = len(pos_to_id)
            pos_to_id[pk] = pid
        v_to_pid[vi] = pid
    n_pos = len(pos_to_id)
    adj_p: list[list[int]] = [[] for _ in range(n_pos)]
    for t in ctri_bl:
        a, b, c_i = int(v_to_pid[t[0]]), int(v_to_pid[t[1]]), int(v_to_pid[t[2]])
        adj_p[a].extend((b, c_i))
        adj_p[b].extend((a, c_i))
        adj_p[c_i].extend((a, b))
    seen_p = np.zeros(n_pos, dtype=bool)
    comps_post = []
    for pi in range(n_pos):
        if seen_p[pi]:
            continue
        comp = []
        st = [pi]
        seen_p[pi] = True
        while st:
            cur = st.pop()
            comp.append(cur)
            for nb in adj_p[cur]:
                if not seen_p[nb]:
                    seen_p[nb] = True
                    st.append(nb)
        comps_post.append(comp)
    comps_post.sort(key=len, reverse=True)
    if len(comps_post) > 1:
        keep_p = np.zeros(n_pos, dtype=bool)
        keep_p[comps_post[0]] = True
        keep_v = keep_p[v_to_pid]
        keep_t = keep_v[ctri_bl].all(axis=1)
        new_id = np.full(len(cp_bl), -1, dtype=np.int64)
        kept_idx = np.flatnonzero(keep_v)
        new_id[kept_idx] = np.arange(len(kept_idx))
        cp_bl = cp_bl[kept_idx]
        cn_bl = cn_bl[kept_idx]
        cuv_bl = cuv_bl[kept_idx]
        ctri_bl = new_id[ctri_bl[keep_t]]
        cut_edge_ids = [int(new_id[i]) for i in cut_edge_ids if new_id[i] >= 0]
        print(f"PRUNED_COLLAR_REMNANTS dropped_3d_islands={len(comps_post)-1}", flush=True)
    print(f"CROPPED_HEAD verts={len(cp_bl)} tris={len(ctri_bl)} cut_ring_ids={len(cut_edge_ids)}", flush=True)

    # 8. Build bespoke vintage antique-brass round-panto spectacles fitted to THIS head!
    frame_mesh, lens_mesh = build_bespoke_spectacles(pupil_l, pupil_r, nose_bridge, ear_l_top, ear_r_top)

    # 9. Render 6-view Blender Cycles verification of CLEANED HEAD + BESPOKE SPECTACLES + CLEAN BARE NECK CUT!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    def add_mesh_obj(name: str, pts: np.ndarray, tris: np.ndarray, uvs: np.ndarray, mat):
        m = bpy.data.meshes.new(name)
        m.from_pydata(pts.tolist(), [], tris.tolist())
        m.polygons.foreach_set("use_smooth", [True] * len(tris))
        m.materials.append(mat)
        uv_flat = uvs[tris].astype(np.float32)
        m.uv_layers.new(name="UVMap").data.foreach_set("uv", uv_flat.ravel())
        m.update()
        o = bpy.data.objects.new(name, m)
        scene.collection.objects.link(o)
        return o

    # Head material
    mat_head = bpy.data.materials.new("Obs_Sci_Head")
    mat_head.use_nodes = True
    nt = mat_head.node_tree
    nt.nodes.clear()
    sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(sh.outputs[0], out.inputs["Surface"])
    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_path))
    nt.links.new(t_bc.outputs["Color"], sh.inputs["Base Color"])
    t_n = nt.nodes.new("ShaderNodeTexImage")
    t_n.image = bpy.data.images.load(str(n_path))
    t_n.image.colorspace_settings.name = "Non-Color"
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.75
    nt.links.new(t_n.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], sh.inputs["Normal"])
    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_path))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs[1], sh.inputs["Roughness"])
    sh.inputs["Metallic"].default_value = 0.0

    # Antique Brass Spectacles Frame material
    mat_brass = bpy.data.materials.new("Obs_Sci_Glasses")
    mat_brass.use_nodes = True
    bs = mat_brass.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (0.58, 0.44, 0.24, 1.0)
    bs.inputs["Metallic"].default_value = 0.90
    bs.inputs["Roughness"].default_value = 0.28

    # Ultra-subtle clear optical lens material
    mat_lens = bpy.data.materials.new("Obs_Sci_Lens")
    mat_lens.use_nodes = True
    ls = mat_lens.node_tree.nodes["Principled BSDF"]
    ls.inputs["Base Color"].default_value = (0.95, 0.98, 1.0, 1.0)
    ls.inputs["Roughness"].default_value = 0.03
    ls.inputs["Alpha"].default_value = 0.04
    ls.inputs["IOR"].default_value = 1.48

    add_mesh_obj("CleanedHead", cp_bl, ctri_bl, cuv_bl, mat_head)
    add_mesh_obj("GlassesFrame", frame_mesh["p_bl"], frame_mesh["tris"], frame_mesh["uv"], mat_brass)
    add_mesh_obj("GlassesLens", lens_mesh["p_bl"], lens_mesh["tris"], lens_mesh["uv"], mat_lens)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 28
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 512
    scene.render.resolution_y = 512
    scene.view_settings.view_transform = "AgX"
    scene.world = bpy.data.worlds.new("W")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.44, 0.44, 0.46, 1.0)

    c = Vector((0.0, 0.0, 0.14))
    span = 1.65
    for lname, loc, energy, col in (
        ("Key", c + Vector((span * 1.3, -span * 2.1, span * 1.1)), 52.0 * span * span, (1.0, 0.96, 0.91)),
        ("Fill", c + Vector((-span * 1.6, -span * 1.6, span * 0.4)), 24.0 * span * span, (0.88, 0.93, 1.0)),
        ("Rim", c + Vector((0.0, span * 2.2, span * 1.0)), 30.0 * span * span, (1.0, 0.98, 0.95)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = energy
        ld.size = span * 1.4
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (c - loc).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 78.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    dist = span * 2.45
    for vname, ang in (
        ("01_front", -90),
        ("02_34_right", -54),
        ("03_34_left", -126),
        ("04_right", 0),
        ("05_left", 180),
        ("06_back", 90),
    ):
        rad = math.radians(ang)
        eye = c + Vector((math.cos(rad) * dist, math.sin(rad) * dist, span * 0.03))
        cam_o.location = eye
        cam_o.rotation_euler = (c - eye).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(REVIEW_DIR / f"{vname}.png")
        bpy.ops.render.render(write_still=True)

    # 10. Export cleaned head + bespoke glasses in UE coordinates (still unit-scale Meshy m -> UE cm *100;
    #     final adult scale & collar loft happen in assemble_scientist_bard_meshy.py!):
    #     UE +X = Blender +X (subject left), UE +Y = -Blender Y (front), UE +Z = Blender +Z (up),
    #     flip triangle winding because Y is negated, and flip UV v -> 1 - v (top-down UE convention!).
    def to_ue(p_bl, n_bl, uv_bl, tris_bl):
        p_ue = np.column_stack([p_bl[:, 0] * 100.0, -p_bl[:, 1] * 100.0, p_bl[:, 2] * 100.0])
        n_ue = unit(np.column_stack([n_bl[:, 0], -n_bl[:, 1], n_bl[:, 2]]))
        uv_ue = np.column_stack([uv_bl[:, 0], 1.0 - uv_bl[:, 1]])
        tris_ue = tris_bl[:, [0, 2, 1]].copy()
        return p_ue, n_ue, uv_ue, tris_ue

    hp_ue, hn_ue, huv_ue, htri_ue = to_ue(cp_bl, cn_bl, cuv_bl, ctri_bl)
    fp_ue, fn_ue, fuv_ue, ftri_ue = to_ue(frame_mesh["p_bl"], frame_mesh["n_bl"], frame_mesh["uv"], frame_mesh["tris"])
    lp_ue, ln_ue, luv_ue, ltri_ue = to_ue(lens_mesh["p_bl"], lens_mesh["n_bl"], lens_mesh["uv"], lens_mesh["tris"])

    np.savez_compressed(
        CLEAN_DIR / "head_clean_ue.npz",
        p=hp_ue,
        n=hn_ue,
        uv=huv_ue,
        tris=htri_ue,
        cut_edge_ids=np.asarray(cut_edge_ids, dtype=np.int64),
    )
    np.savez_compressed(
        CLEAN_DIR / "glasses_ue.npz",
        frame_p=fp_ue,
        frame_n=fn_ue,
        frame_uv=fuv_ue,
        frame_tris=ftri_ue,
        lens_p=lp_ue,
        lens_n=ln_ue,
        lens_uv=luv_ue,
        lens_tris=ltri_ue,
    )

    report = {
        "dropped_floating_islands": len(islands) - 1,
        "pulled_hair_pockets": pulled_pockets,
        "filled_pinhole_faces": len(filled_face_set),
        "inpainted_rim_pixels": inpainted_px,
        "head_verts": int(len(hp_ue)),
        "head_tris": int(len(htri_ue)),
        "glasses_frame_tris": int(len(ftri_ue)),
        "glasses_lens_tris": int(len(ltri_ue)),
        "head_z_range_ue_unscaled": [round(float(hp_ue[:, 2].min()), 2), round(float(hp_ue[:, 2].max()), 2)],
        "textures": {"BC": str(bc_path), "N": str(n_path), "ORM": str(orm_path)},
    }
    (CLEAN_DIR / "head_clean_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("SCIENTIST_MESHY_HEAD_CLEAN_DONE", json.dumps(report), flush=True)


if __name__ == "__main__":
    main()
