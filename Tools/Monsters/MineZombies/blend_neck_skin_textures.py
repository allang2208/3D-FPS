"""Blender 5.1 pure-NumPy helper (zero PIL dependency):
1. Smoothly harmonizes the lower bare-neck skin band on Body BaseColor textures
   against the Head upper-neck skin right across the watertight neck weld.
2. Strictly verifies 0 skull vertices poke outside SM_MinerHelmet inner dome shell!
"""
from __future__ import annotations

import math
import shutil
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector

SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\MineZombies")
TEX_DIR = SRC / "BlenderMaster" / "Textures"
MASTER_BLEND = SRC / "BlenderMaster" / "MinerZombie_Master_V2.blend"
PROPS_BLEND = SRC / "Props" / "MineProps_Master.blend"

NECK_P0 = Vector((0.0, 0.0, 154.0))
NECK_N = Vector((0.0, -0.34, math.sqrt(1.0 - 0.34 * 0.34))).normalized()


def box_blur_2d(arr: np.ndarray, r: int) -> np.ndarray:
    if r <= 0:
        return arr
    k = 2 * r + 1
    p = np.pad(arr, ((0, 0), (r, r)), mode="edge")
    cs = np.cumsum(np.pad(p, ((0, 0), (1, 0)), mode="constant"), axis=1)
    tmp = (cs[:, k:] - cs[:, :-k]) / float(k)
    p2 = np.pad(tmp, ((r, r), (0, 0)), mode="edge")
    cs2 = np.cumsum(np.pad(p2, ((1, 0), (0, 0)), mode="constant"), axis=0)
    return (cs2[k:, :] - cs2[:-k, :]) / float(k)


def max_dilate_2d(arr: np.ndarray, r: int) -> np.ndarray:
    out = arr.copy()
    for _ in range(r):
        up = np.pad(out[1:, :], ((0, 1), (0, 0)), mode="edge")
        dn = np.pad(out[:-1, :], ((1, 0), (0, 0)), mode="edge")
        lt = np.pad(out[:, 1:], ((0, 0), (0, 1)), mode="edge")
        rt = np.pad(out[:, :-1], ((0, 0), (1, 0)), mode="edge")
        out = np.maximum(out, np.maximum(np.maximum(up, dn), np.maximum(lt, rt)))
    return out


def rasterize_tri_max(mask: np.ndarray, p0: tuple[float, float], p1: tuple[float, float], p2: tuple[float, float], val: float) -> None:
    h, w = mask.shape
    x0, y0 = p0
    x1, y1 = p1
    x2, y2 = p2
    xmin = max(0, int(math.floor(min(x0, x1, x2))))
    xmax = min(w - 1, int(math.ceil(max(x0, x1, x2))))
    ymin = max(0, int(math.floor(min(y0, y1, y2))))
    ymax = min(h - 1, int(math.ceil(max(y0, y1, y2))))
    if xmax < xmin or ymax < ymin:
        return
    den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
    if abs(den) < 1e-8:
        return
    xs = np.arange(xmin, xmax + 1, dtype=np.float32)[None, :]
    ys = np.arange(ymin, ymax + 1, dtype=np.float32)[:, None]
    w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) / den
    w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) / den
    w2 = 1.0 - w0 - w1
    inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
    sub = mask[ymin : ymax + 1, xmin : xmax + 1]
    sub[inside] = np.maximum(sub[inside], val)


def load_rgba_np(path: Path) -> tuple[np.ndarray, int, int]:
    img = bpy.data.images.load(str(path), check_existing=False)
    w, h = img.size[0], img.size[1]
    arr = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    return arr.reshape((h, w, 4)), w, h  # Note: Blender images have row 0 at v=0 (bottom)!


def save_rgb_np(path: Path, rgba: np.ndarray) -> None:
    h, w, _ = rgba.shape
    img = bpy.data.images.new(name=path.stem + "_out", width=w, height=h, alpha=False)
    img.colorspace_settings.name = "sRGB"
    img.pixels.foreach_set(rgba.ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def harmonize_neck_textures() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    body = bpy.data.objects["SK_MinerZombie_Base"]
    rig = bpy.data.objects["Armature"]
    b_head = rig.data.bones["Head"]
    head_cx = float(b_head.head_local.x)
    head_cy = float(b_head.head_local.y)

    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active

    head_uv_samples = []
    body_neck_tris = []
    for f in bm.faces:
        c = f.calc_center_median()
        h_along = (c - NECK_P0).dot(NECK_N)
        rad = math.hypot(c.x - head_cx, c.y - (head_cy + 1.2))
        if f.material_index == 1 and 0.1 <= h_along <= 3.0:
            for lp in f.loops:
                head_uv_samples.append((float(lp[uv_lay].uv.x), float(lp[uv_lay].uv.y)))
        elif f.material_index == 0 and -7.5 <= h_along <= 0.35 and rad < 7.6 and c.z > 144.5:
            w = max(0.0, min(1.0, (h_along + 7.5) / 6.5))
            w = w * w * (3.0 - 2.0 * w)
            loops = list(f.loops)
            for k in range(1, len(loops) - 1):
                tri = [
                    (float(loops[0][uv_lay].uv.x), float(loops[0][uv_lay].uv.y)),
                    (float(loops[k][uv_lay].uv.x), float(loops[k][uv_lay].uv.y)),
                    (float(loops[k + 1][uv_lay].uv.x), float(loops[k + 1][uv_lay].uv.y)),
                ]
                body_neck_tris.append((tri, w))
    bm.free()
    print(f"NECK_HARMONIZE: head_uv_samples={len(head_uv_samples)}, body_neck_tris={len(body_neck_tris)}", flush=True)

    for prefix in ("T_MinerZombie", "T_LanternMiner"):
        body_path = TEX_DIR / f"{prefix}_Body_BC.png"
        head_path = TEX_DIR / f"{prefix}_Head_BC.png"
        backup_path = TEX_DIR / f"{prefix}_Body_BC_preneckblend.png"
        if not backup_path.exists():
            shutil.copy2(body_path, backup_path)
        b_rgba, bw, bh = load_rgba_np(backup_path)
        h_rgba, hw, hh = load_rgba_np(head_path)
        b_rgb = b_rgba[:, :, :3]
        h_rgb = h_rgba[:, :, :3]

        # Blender image y=0 is v=0!
        h_cols = []
        for u, v in head_uv_samples:
            px = min(hw - 1, max(0, int(round(u * (hw - 1)))))
            py = min(hh - 1, max(0, int(round(v * (hh - 1)))))
            h_cols.append(h_rgb[py, px])
        h_cols = np.array(h_cols, dtype=np.float32)
        h_mean = h_cols.mean(axis=0)
        h_std = np.maximum(h_cols.std(axis=0), 0.025)

        mask = np.zeros((bh, bw), dtype=np.float32)
        for tri, w in body_neck_tris:
            pts = [(u * (bw - 1), v * (bh - 1)) for u, v in tri]
            rasterize_tri_max(mask, pts[0], pts[1], pts[2], w)
        mask = max_dilate_2d(mask, 5)
        mask = box_blur_2d(box_blur_2d(mask, 6), 4)

        sel = mask > 0.35
        if sel.sum() > 50:
            b_sel = b_rgb[sel]
            b_mean = b_sel.mean(axis=0)
            b_std = np.maximum(b_sel.std(axis=0), 0.025)
            matched = (b_rgb - b_mean) * (h_std / b_std * 0.85 + 0.15) + h_mean
            matched = np.clip(matched, 0.0, 1.0)
            alpha = (mask * 0.92)[..., None]
            out_rgba = b_rgba.copy()
            out_rgba[:, :, :3] = np.clip(b_rgb * (1.0 - alpha) + matched * alpha, 0.0, 1.0)
            out_rgba[:, :, 3] = 1.0
            save_rgb_np(body_path, out_rgba)
            print(f"  HARMONIZED {prefix}_Body_BC: b_mean={np.round(b_mean*255,1)} -> h_mean={np.round(h_mean*255,1)} (pixels={int(sel.sum())})", flush=True)


def verify_skull_inside_helmet() -> None:
    """Strictly verify 0 skull vertices poke outside SM_MinerHelmet inner dome shell!"""
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    body = bpy.data.objects["SK_MinerZombie_Base"]
    rig = bpy.data.objects["Armature"]
    b_head = rig.data.bones["Head"]
    pts = np.array([v.co[:] for v in body.data.vertices], dtype=np.float64)
    upper = pts[pts[:, 2] > 165.0]
    skull_top = float(upper[:, 2].max())
    hx, hy = float(b_head.head_local.x), float(b_head.head_local.y)

    # Exact same helmet transform as MinerZombie.cpp!
    helmet_w = (
        Matrix.Translation((hx, hy + 0.35, skull_top - 10.0))
        @ Matrix.Rotation(math.radians(-90.0), 4, "Z")
        @ Matrix.Rotation(math.radians(-6.0), 4, "Y")
    )
    helmet_inv = helmet_w.inverted()

    pokes = 0
    min_clearance = 999.0
    max_z_local = -999.0
    worst = None
    zs = [0.1, 3.0, 6.5, 9.6, 11.8, 12.4]
    rs = [9.8, 9.4, 8.8, 7.0, 3.8, 0.4]
    for p in upper:
        lp = helmet_inv @ Vector((float(p[0]), float(p[1]), float(p[2])))
        if lp.z < 0.4:
            continue
        max_z_local = max(max_z_local, lp.z)
        r_inner = 0.0 if lp.z >= 12.4 else float(np.interp(lp.z, zs, rs))
        rx_in = r_inner * 1.14
        ry_in = r_inner * 1.04
        ell = math.hypot(lp.x / max(0.1, rx_in), lp.y / max(0.1, ry_in))
        clear_cm = (1.0 - ell) * min(rx_in, ry_in)
        if clear_cm < min_clearance:
            min_clearance = clear_cm
            worst = (round(lp.x, 2), round(lp.y, 2), round(lp.z, 2))
        if ell > 1.0:
            pokes += 1
    print(f"HELMET_FIT_VERIFY: skull_top_local_z={max_z_local:.2f}cm (inner_crown=12.40cm), min_radial_clearance={min_clearance:.2f}cm (worst_local={worst}), poke_verts={pokes}", flush=True)
    if pokes > 0:
        raise RuntimeError(f"SKULL POKE-THROUGH DETECTED: {pokes} verts outside inner helmet shell! min_clearance={min_clearance:.2f}cm worst={worst}")


if __name__ == "__main__":
    harmonize_neck_textures()
    verify_skull_inside_helmet()
