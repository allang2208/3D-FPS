"""Blender 5.1: natural soil mound under HedgeMaze Gold Event #8 「幽灵蔷薇 (`ghostRose`)」.

User request (2026-12-19): cover the ground under the ghost rose with a layer of soil that buries the roots, using the
approved hedge-maze nursery soil material (M_HM_A24_Nursery, V18 wet mud / loam / humus, world-space UVs), authored from
a height map, with natural, random, irregular edges.

Pipeline (inputs = GhostRose_Master_V1.blend, rose already normalized: 2.40 m, Z=0, blooms face +X):
  1. Rasterize the rose's root claws + legacy earth disc (verts below 30 cm) into a 2 cm root-top height grid.
  2. Irregular footprint R(theta): ellipse sized to root reach per angle (+10..18 cm) x multi-octave angular noise lobes.
  3. Height map = max(gentle base dome, dilated+blurred root tops + 2 cm cover, capped 24 cm) x edge taper
     + FBM soil grain, scattered clods and two shallow drag furrows; the outer lip sinks 6 mm below the floor.
  4. Polar mesh (center fan + 64 rings x 160 segments) whose outer ring follows R(theta) exactly, sampled from the height map.
     Vertex color follows the nursery shader contract: R = mound height (0 furrow .. 1 top), G = edge moss, B = furrow AO.
  5. Export height map (16-bit PNG + .npy), LOD0/1/2 FBX (decimate 50/25 %), manifest, master .blend and a Cycles preview.
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\GhostRose")
MASTER = SRC_ROOT / "GhostRose_Master_V1.blend"
OUT_DIR = SRC_ROOT / "SoilMound_V1"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-GhostRose")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261218-GhostRose\SoilMound_V1")
for d in (OUT_DIR, PROD_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TREE = "SM_HM_GRS_GhostRoseTree"
MOUND = "SM_HM_GRS_SoilMound"
CELL = 0.02
EXT = 1.20                 # height map covers +-1.2 m
N = int(round(2 * EXT / CELL)) + 1
MAX_H = 0.13               # 2026-12-19 user: soil was too high (26 cm) -> lowered; trunk base & upper root knees may now peek out
SEED = 1219


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur(a, sigma_cells):
    r = int(3 * sigma_cells)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma_cells) ** 2)
    k /= k.sum()
    p = np.pad(a, r, mode="edge")
    p = np.apply_along_axis(lambda m: np.convolve(m, k, mode="valid"), 0, p)
    return np.apply_along_axis(lambda m: np.convolve(m, k, mode="valid"), 1, p)


def max_filter(a, r):
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy > r * r:
                continue
            out = np.maximum(out, np.roll(np.roll(a, dy, 0), dx, 1))
    return out


def value_noise(rng, shape, cells):
    g = rng.random((cells + 3, cells + 3))
    ys = np.linspace(0, cells, shape[0])
    xs = np.linspace(0, cells, shape[1])
    yi, xi = np.floor(ys).astype(int), np.floor(xs).astype(int)
    fy, fx = ys - yi, xs - xi
    fy = fy * fy * (3 - 2 * fy)
    fx = fx * fx * (3 - 2 * fx)
    a = g[yi][:, xi]
    b = g[yi][:, xi + 1]
    c = g[yi + 1][:, xi]
    d = g[yi + 1][:, xi + 1]
    top = a + (b - a) * fx[None, :]
    bot = c + (d - c) * fx[None, :]
    return top + (bot - top) * fy[:, None]


def main():
    rng = np.random.default_rng(SEED)
    prng = random.Random(SEED)
    bpy.ops.wm.open_mainfile(filepath=str(MASTER))
    for ob in list(bpy.data.objects):
        if ob.name != TREE:
            bpy.data.objects.remove(ob, do_unlink=True)
    tree = bpy.data.objects[TREE]
    co = np.array([v.co[:] for v in tree.data.vertices])

    # ---- 1. root-top grid -----------------------------------------------------------------------------
    roots = co[co[:, 2] < 0.30]
    gx = np.clip(np.round((roots[:, 0] + EXT) / CELL).astype(int), 0, N - 1)
    gy = np.clip(np.round((roots[:, 1] + EXT) / CELL).astype(int), 0, N - 1)
    root_top = np.zeros((N, N))
    np.maximum.at(root_top, (gy, gx), roots[:, 2])
    cover = blur(max_filter(root_top, 3), 2.2)
    cover = np.where(cover > 0.004, np.minimum(cover * 0.62 + 0.012, MAX_H), 0.0)

    # ---- 2. irregular footprint R(theta) --------------------------------------------------------------
    ang = np.linspace(-math.pi, math.pi, 361)
    low = roots[roots[:, 2] < 0.12]
    th = np.arctan2(low[:, 1], low[:, 0])
    rr = np.hypot(low[:, 0], low[:, 1])
    reach = np.zeros_like(ang)
    for i, a in enumerate(ang):
        dth = np.abs((th - a + math.pi) % (2 * math.pi) - math.pi)
        sel = rr[dth < math.radians(6)]
        reach[i] = np.percentile(sel, 97) if sel.size else 0.3
    a_ell, b_ell = 0.66, 0.84
    ell = (a_ell * b_ell) / np.sqrt((b_ell * np.cos(ang)) ** 2 + (a_ell * np.sin(ang)) ** 2)
    ph = rng.random(6) * 2 * math.pi
    lobes = (1.0 + 0.085 * np.sin(3 * ang + ph[0]) + 0.060 * np.sin(5 * ang + ph[1]) + 0.040 * np.sin(8 * ang + ph[2])
             + 0.026 * np.sin(13 * ang + ph[3]) + 0.016 * np.sin(21 * ang + ph[4]) + 0.010 * np.sin(34 * ang + ph[5]))
    R = np.maximum(ell * lobes, reach + 0.10 + 0.08 * (0.5 + 0.5 * np.sin(4 * ang + ph[2])))
    # a few soft spill tongues where the soil slumped outwards
    for _ in range(3):
        c = prng.uniform(-math.pi, math.pi)
        w = prng.uniform(0.18, 0.32)
        R += prng.uniform(0.06, 0.13) * np.exp(-((((ang - c + math.pi) % (2 * math.pi)) - math.pi) / w) ** 2)
    R = np.convolve(np.concatenate([R[-6:], R, R[:6]]), np.ones(5) / 5, mode="same")[6:-6]
    R[-1] = R[0]

    def R_at(theta):
        return np.interp(theta, ang, R)

    # ---- 3. height map ---------------------------------------------------------------------------------
    ys, xs = np.mgrid[0:N, 0:N]
    X = xs * CELL - EXT
    Y = ys * CELL - EXT
    TH = np.arctan2(Y, X)
    RN = np.hypot(X, Y) / R_at(TH)
    inside = RN < 1.0
    base = 0.042 * np.clip(1.0 - RN ** 2, 0, 1) ** 1.6
    taper = smoothstep(1.0, 0.80, RN)
    h = np.maximum(base, cover * taper)
    fbm = (value_noise(rng, (N, N), 9) - 0.5) * 0.011 + (value_noise(rng, (N, N), 23) - 0.5) * 0.006 + (value_noise(rng, (N, N), 57) - 0.5) * 0.003
    h += fbm * np.clip(1.0 - RN ** 4, 0, 1)
    for _ in range(26):  # soil clods
        r0 = prng.uniform(0.15, 0.92)
        t0 = prng.uniform(-math.pi, math.pi)
        cx, cy = r0 * R_at(t0) * math.cos(t0), r0 * R_at(t0) * math.sin(t0)
        rad = prng.uniform(0.025, 0.06)
        h += prng.uniform(0.005, 0.014) * np.exp(-((X - cx) ** 2 + (Y - cy) ** 2) / (rad * rad))
    for _ in range(2):  # shallow drag furrows / footprint scuffs
        t0 = prng.uniform(-math.pi, math.pi)
        dirv = np.array([math.cos(t0 + 1.2), math.sin(t0 + 1.2)])
        c = np.array([0.55 * R_at(t0) * math.cos(t0), 0.55 * R_at(t0) * math.sin(t0)])
        along = (X - c[0]) * dirv[0] + (Y - c[1]) * dirv[1]
        across = -(X - c[0]) * dirv[1] + (Y - c[1]) * dirv[0]
        h -= 0.008 * np.exp(-(across / 0.035) ** 2) * smoothstep(0.22, 0.0, np.abs(along))
    h = np.where(inside, h, -0.006)
    h = np.where(RN > 0.965, np.minimum(h, -0.006 + (1.0 - RN) * 0.25), h)
    h = np.clip(h, -0.006, MAX_H + 0.02)

    np.save(OUT_DIR / "GhostRose_SoilMound_Height_V1.npy", h)
    img = bpy.data.images.new("GhostRose_SoilMound_Height_V1", width=N, height=N, alpha=False, float_buffer=True)
    hn = np.clip((h + 0.006) / (MAX_H + 0.026), 0, 1).astype(np.float32)
    px = np.zeros((N, N, 4), dtype=np.float32)
    px[..., 0] = px[..., 1] = px[..., 2] = hn
    px[..., 3] = 1
    img.pixels.foreach_set(px.reshape(-1))
    img.filepath_raw = str(OUT_DIR / "GhostRose_SoilMound_Height_V1.png")
    img.file_format = "PNG"
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "BW"
    img.save_render(str(OUT_DIR / "GhostRose_SoilMound_Height_V1.png"), scene=sc)

    def H(x, y):
        fx = (x + EXT) / CELL
        fy = (y + EXT) / CELL
        x0 = int(np.clip(math.floor(fx), 0, N - 2))
        y0 = int(np.clip(math.floor(fy), 0, N - 2))
        tx, ty = fx - x0, fy - y0
        a, b, c, d = h[y0, x0], h[y0, x0 + 1], h[y0 + 1, x0], h[y0 + 1, x0 + 1]
        return float((a * (1 - tx) + b * tx) * (1 - ty) + (c * (1 - tx) + d * tx) * ty)

    # ---- 4. polar mesh ---------------------------------------------------------------------------------
    RINGS, SEG = 64, 160
    bm = bmesh.new()
    col = bm.loops.layers.color.new("Soil")
    uvl = bm.loops.layers.uv.new("BedUV")
    center = bm.verts.new((0.0, 0.0, H(0.0, 0.0)))
    rings = []
    vmeta = {center: (0.0, H(0.0, 0.0))}
    for k in range(1, RINGS + 1):
        t = (k / RINGS) ** 0.85
        ring = []
        for j in range(SEG):
            a = -math.pi + 2 * math.pi * j / SEG
            r = t * float(R_at(a))
            x, y = r * math.cos(a), r * math.sin(a)
            z = H(x, y) if k < RINGS else -0.006
            v = bm.verts.new((x, y, z))
            vmeta[v] = (t, z)
            ring.append(v)
        rings.append(ring)
    for j in range(SEG):
        bm.faces.new((center, rings[0][j], rings[0][(j + 1) % SEG]))
    for k in range(RINGS - 1):
        for j in range(SEG):
            jn = (j + 1) % SEG
            bm.faces.new((rings[k][j], rings[k + 1][j], rings[k + 1][jn], rings[k][jn]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for f in bm.faces:
        f.smooth = True
        if f.normal.z < 0:
            f.normal_flip()

    def lap_cm(x, y):
        s = 0.10
        return (H(x + s, y) + H(x - s, y) + H(x, y + s) + H(x, y - s) - 4 * H(x, y)) * 100.0

    for f in bm.faces:
        for lp in f.loops:
            v = lp.vert
            t, z = vmeta[v]
            mound = float(np.clip(z / 0.10, 0.03, 1.0))
            edge = float(smoothstep(0.72, 1.0, t))
            ao = float(np.clip(0.87 - 0.135 * lap_cm(v.co.x, v.co.y), 0.41, 1.0))
            lp[col] = (mound, edge, ao, 1.0)
            lp[uvl].uv = ((v.co.x + EXT) / (2 * EXT), (v.co.y + EXT) / (2 * EXT))
    me = bpy.data.meshes.new(MOUND)
    bm.to_mesh(me)
    bm.free()
    mat = bpy.data.materials.new("M_HM_A24_Nursery")
    mat.use_nodes = True
    pr = mat.node_tree.nodes["Principled BSDF"]
    pr.inputs["Base Color"].default_value = (0.11, 0.075, 0.05, 1)
    pr.inputs["Roughness"].default_value = 0.85
    me.materials.append(mat)
    mound = bpy.data.objects.new(MOUND, me)
    bpy.context.scene.collection.objects.link(mound)

    # Root-burial audit: share of root/disc vertices below 12 cm that sit under the (lowered) soil surface
    low_roots = co[(co[:, 2] < 0.12)]
    buried = sum(1 for p in low_roots if p[2] <= H(p[0], p[1]) + 1e-4)
    rnorm = np.hypot(low_roots[:, 0], low_roots[:, 1])
    print(f"[SOIL] grid={N}x{N} cell={CELL*100:.0f}cm  R(theta)=[{R.min():.2f},{R.max():.2f}] m  hmax={h.max()*100:.1f} cm  "
          f"roots<12cm buried={buried}/{len(low_roots)} ({100.0*buried/max(1,len(low_roots)):.1f}%)  root_reach_max={rnorm.max():.2f} m", flush=True)

    # ---- 5. export LOD0/1/2 -----------------------------------------------------------------------------
    def export(obj, path):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP", colors_type="LINEAR")  # bytes = shader contract values
    export(mound, OUT_DIR / f"{MOUND}.fbx")
    tris = [len(me.polygons)]
    for lod, ratio in ((1, 0.5), (2, 0.25)):
        ob = mound.copy()
        ob.data = me.copy()
        ob.name = f"{MOUND}_LOD{lod}"
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("Dec", "DECIMATE")
        m.ratio = ratio
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier="Dec")
        export(ob, OUT_DIR / f"{MOUND}_LOD{lod}.fbx")
        tris.append(len(ob.data.polygons))
        ob.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(SRC_ROOT / "GhostRose_SoilMound_Master_V1.blend"))

    vs = np.array([v.co[:] for v in me.vertices])
    man = {
        "event_id": "ghostRose",
        "mesh": MOUND,
        "fbx": str(OUT_DIR / f"{MOUND}.fbx"),
        "lod_fbx": [str(OUT_DIR / f"{MOUND}_LOD{i}.fbx") for i in (1, 2)],
        "height_map_png": str(OUT_DIR / "GhostRose_SoilMound_Height_V1.png"),
        "height_map_npy": str(OUT_DIR / "GhostRose_SoilMound_Height_V1.npy"),
        "height_map_cell_cm": CELL * 100,
        "height_map_extent_cm": EXT * 100,
        "material": "/Game/Dungeons/HedgeMaze/PlanA24/Materials/M_HM_A24_Nursery",
        "lod_tris": tris,
        "bounds_cm": {"min": (vs.min(0) * [100, -100, 100]).round(1).tolist(), "max": (vs.max(0) * [100, -100, 100]).round(1).tolist()},
        "max_height_cm": round(float(h.max()) * 100, 1),
        "roots_below_12cm_buried_pct": round(100.0 * buried / max(1, len(low_roots)), 1),
    }
    (PROD_DIR / "soil_mound_manifest_v1.json").write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- preview ----------------------------------------------------------------------------------------
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 40
    sc.cycles.use_denoising = True
    sc.render.resolution_x = sc.render.resolution_y = 960
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.color_depth = "8"
    sc.view_settings.view_transform = "AgX"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for dv in prefs.devices:
            dv.use = True
        sc.cycles.device = "GPU"
    except Exception:
        pass
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.5, 0.56, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.9
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, 0))
    fl = bpy.context.active_object
    fm = bpy.data.materials.new("Flag")
    fm.use_nodes = True
    fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.22, 0.22, 0.21, 1)
    fl.data.materials.append(fm)
    ld = bpy.data.lights.new("Sun", "SUN")
    ld.energy = 3.5
    lo = bpy.data.objects.new("Sun", ld)
    sc.collection.objects.link(lo)
    lo.rotation_euler = (math.radians(50), 0, math.radians(35))
    cd = bpy.data.cameras.new("C")
    co_ = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(co_)
    sc.camera = co_
    for i, (loc, tgt, lens) in enumerate([((3.2, -1.6, 1.6), (0, 0, 0.5), 40), ((1.5, -0.6, 0.7), (0, 0, 0.08), 35), ((0.01, 0, 3.6), (0, 0, 0), 35)]):
        cd.lens = lens
        co_.location = Vector(loc)
        co_.rotation_euler = (Vector(tgt) - co_.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(REV_DIR / f"Soil_{i}.png")
        bpy.ops.render.render(write_still=True)
    print(f"[MANIFEST] {json.dumps({k: man[k] for k in ('lod_tris', 'bounds_cm', 'max_height_cm', 'roots_below_12cm_buried_pct')})}", flush=True)
    print("GHOST_ROSE_SOIL_OK", flush=True)


if __name__ == "__main__":
    main()
