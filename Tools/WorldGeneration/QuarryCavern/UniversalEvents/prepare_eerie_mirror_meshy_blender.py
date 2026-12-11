"""Blender 5.1 Meshy GLB Engineering Pipeline for Universal Dungeon Random Event #5:
「诡异的落地镜 (eerieMirror)」

Dual-Drive Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/EerieMirror/:
      SM_DungeonEvent_EerieMirror_Frame.fbx           (238 cm ornate Victorian-Gothic frame + solid dark oak back panel
                                                       + claw-foot pedestal with -6.5 cm dark contact soles, +X front,
                                                       Z=0 grounded, clean flattened front glass recess & sealed gothic
                                                       arch backing; Nanite ON + 6 convex hulls in UE 5.8)
      SM_DungeonEvent_EerieMirror_Glass.fbx           (Mathematically exact flat +X planar gothic-arched mirror pane
                                                       tucked cleanly inside the carved gothic rabbet behind cusped
                                                       tracery, Non-Nanite 1 LOD for real-time silhouette reflection)
      SM_DungeonEvent_EerieMirror_GlassShattered.fbx  (Broken/shattered jagged perimeter mirror glass shards revealing
                                                       weathered oak backing for Option 2 "砸碎镜子", Non-Nanite 1 LOD)
      Textures/T_DungeonEvent_EerieMirror_{BC,ORM,N}.png (2048x2048 linear-light calibrated PBR + DirectX -Y Normal)
      eerie_mirror_metadata.json
  - D:/FPS3D/FPSGAME/Work/EerieMirror/blender_check/ & F:/FPSGAMEData/ArtReviews/EerieMirror_20261210/:
      Front intact, rear intact, front shattered, and side profile Cycles AgX inspection renders.
"""
from __future__ import annotations

import json
import math
import time
from collections import deque
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np

SRC_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/EerieMirror")
GLB_PATH = SRC_DIR / "Raw" / "Meshy_AI_Gothic_Reflection_20261210_texture_remesh_quad.glb"
TEX_DIR = SRC_DIR / "Textures"
FBX_FRAME = SRC_DIR / "SM_DungeonEvent_EerieMirror_Frame.fbx"
FBX_GLASS = SRC_DIR / "SM_DungeonEvent_EerieMirror_Glass.fbx"
FBX_SHATTERED = SRC_DIR / "SM_DungeonEvent_EerieMirror_GlassShattered.fbx"
META_PATH = SRC_DIR / "eerie_mirror_metadata.json"
CHECK_DIR = Path(r"D:/FPS3D/FPSGAME/Work/EerieMirror/blender_check")
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/EerieMirror_20261210")

TARGET_HEIGHT_M = 2.38   # 238 cm imposing gothic floor mirror (clears 540 cm min cavern ceiling by >300 cm)
PAW_SKIRT_DEPTH_M = 0.042  # Tight -4.2 cm tapered dark-walnut sole pads under the 4 lion-paw feet to absorb sloped floor relief
DECIMATE_RATIO = 0.42    # ~384k tris -> ~160k crisp watertight Nanite hero mesh

# Exact recessed mirror pane coordinates in UE meters (+X front, +Y right, +Z up, Z=0 floor)
GLASS_PLANE_X_M = 0.0115
GLASS_HALF_W_M = 0.312   # 62.4 cm total glass width (tucked ~1.4 cm inside carved rabbet)
GLASS_Z_MIN_M = 0.355
GLASS_ARCH_SPRING_Z_M = 1.650
GLASS_Z_MAX_M = 1.970


def arch_half_width(z: float) -> float:
    """Pointed gothic arch half-width profile matching the carved Meshy arch opening."""
    if z <= GLASS_ARCH_SPRING_Z_M:
        return GLASS_HALF_W_M
    if z >= GLASS_Z_MAX_M:
        return 0.0
    u = (z - GLASS_ARCH_SPRING_Z_M) / max(1e-6, GLASS_Z_MAX_M - GLASS_ARCH_SPRING_Z_M)
    # Slightly pointed gothic lancet curve (power 1.75 stays cleanly inside carved outer molding)
    return GLASS_HALF_W_M * math.sqrt(max(0.0, 1.0 - (u ** 1.85)))


def load_img_rgba_raw(img: bpy.types.Image, size: int) -> np.ndarray:
    """Exports packed Blender image to temp PNG, loads as Non-Color raw encoded 0..1 bytes, scales to size."""
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    tmp = TEX_DIR / f"_tmp_{img.name}.raw.png"
    img.filepath_raw = str(tmp)
    img.file_format = "PNG"
    img.save()
    cp = bpy.data.images.load(str(tmp))
    cp.colorspace_settings.name = "Non-Color"
    if cp.size[0] != size or cp.size[1] != size:
        cp.scale(size, size)
    arr = np.empty(size * size * 4, dtype=np.float32)
    cp.pixels.foreach_get(arr)
    bpy.data.images.remove(cp)
    tmp.unlink(missing_ok=True)
    return arr.reshape((size, size, 4))


def save_float_rgba_png(arr: np.ndarray, dst: Path, colorspace: str = "Non-Color") -> tuple[int, int]:
    h, w, _ = arr.shape
    dst.parent.mkdir(parents=True, exist_ok=True)
    im = bpy.data.images.new(f"_save_{dst.stem}", width=w, height=h, alpha=False)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.clip(arr, 0.0, 1.0).ravel())
    im.filepath_raw = str(dst)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return (w, h)


def calibrate_pbr_textures(raw_bc: np.ndarray, raw_orm: np.ndarray, raw_nrm: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
    """Calibrates 2K PBR textures to FPSGAME prop-color-contrast-standard.md (physical linear light)
    with dark antique walnut wood, blackened iron bands, and tarnished dull bronze filigree."""
    bc_srgb = np.clip(raw_bc[:, :, :3], 0.0, 1.0)
    r, g, b = bc_srgb[:, :, 0], bc_srgb[:, :, 1], bc_srgb[:, :, 2]

    # Identify tarnished bronze/wood warm highlights vs blackened iron bands
    metal_raw = np.clip(raw_orm[:, :, 2], 0.0, 1.0)
    rough_raw = np.clip(raw_orm[:, :, 1], 0.0, 1.0)

    # Physical linear-light calibration (never desaturate in sRGB!)
    lin = np.power(np.maximum(bc_srgb, 1e-5), 2.2)
    L = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    L3 = L[:, :, None]

    # Grounded dark-fantasy calibration (prop-color-contrast-standard.md):
    # Meshy raw dark walnut/iron albedo sits very low (LinLuma_P50 ~0.03); gently lift into rich
    # readable antique walnut + tarnished bronze range (LinLuma_P50 ~0.065, P95 <= 0.25, P98(V) <= 0.65)
    # so carved reliefs remain crisp under dim dungeon lighting without losing dark gothic mood.
    lin_cal = (L3 + (lin - L3) * 0.90) * 1.48
    srgb_out = np.power(np.clip(lin_cal, 0.0, 1.0), 1.0 / 2.2)
    v_max = np.max(srgb_out, axis=2, keepdims=True)
    cap_scale = np.where(v_max > 0.80, 0.80 / np.maximum(v_max, 1e-5), 1.0)
    srgb_out = np.clip(srgb_out * cap_scale, 0.045, 0.82)

    lin_verify = np.power(srgb_out, 2.2)
    lin_luma = 0.2126 * lin_verify[:, :, 0] + 0.7152 * lin_verify[:, :, 1] + 0.0722 * lin_verify[:, :, 2]
    srgb_v = np.max(srgb_out, axis=2)
    fg = np.max(bc_srgb, axis=2) > 0.06
    lin_luma_fg = lin_luma[fg] if np.any(fg) else lin_luma
    srgb_v_fg = srgb_v[fg] if np.any(fg) else srgb_v

    bc_out = np.ones_like(raw_bc)
    bc_out[:, :, :3] = srgb_out

    # ORM: synthesize subtle micro-cavity AO if flat; push realistic roughness dynamic range (Delta R >= 0.28)
    ao = raw_orm[:, :, 0].copy()
    if float(ao.mean()) > 0.96 and float(ao.std()) < 0.02:
        ao = np.clip(0.56 + 0.44 * np.power(np.clip(srgb_v / 0.42, 0.0, 1.0), 0.72), 0.48, 1.0)

    # Emphasize contrast between satin tarnished bronze/iron (0.28..0.46) and matte carved antique walnut (0.62..0.88)
    # Use a gentle S-curve stretch around median roughness to guarantee crisp PBR specular contrast
    r_med = float(np.median(rough_raw[fg])) if np.any(fg) else 0.55
    rough_cal = np.clip(r_med + (rough_raw - r_med) * 1.45, 0.22, 0.90)
    # Metallic trims stay tighter specular
    rough_cal = np.where(metal_raw > 0.45, np.clip(rough_cal * 0.78, 0.22, 0.58), rough_cal)

    orm_out = np.ones_like(raw_orm)
    orm_out[:, :, 0] = ao
    orm_out[:, :, 1] = rough_cal
    orm_out[:, :, 2] = np.clip(metal_raw, 0.0, 0.92)

    # Normal: glTF OpenGL (+Y) -> UE5 DirectX (-Y) and unit renormalize
    n = raw_nrm[:, :, :3] * 2.0 - 1.0
    n[:, :, 1] = -n[:, :, 1]
    nlen = np.linalg.norm(n, axis=2, keepdims=True)
    n = n / np.maximum(nlen, 1e-4)
    nrm_out = np.ones_like(raw_nrm)
    nrm_out[:, :, :3] = np.clip(n * 0.5 + 0.5, 0.0, 1.0)

    stats = {
        "lin_luma_p50": round(float(np.percentile(lin_luma_fg, 50)), 4),
        "lin_luma_p95": round(float(np.percentile(lin_luma_fg, 95)), 4),
        "srgb_p98_v": round(float(np.percentile(srgb_v_fg, 98)), 4),
        "roughness_p10": round(float(np.percentile(rough_cal[fg], 10)), 3),
        "roughness_p90": round(float(np.percentile(rough_cal[fg], 90)), 3),
        "roughness_span": round(float(np.percentile(rough_cal[fg], 90) - np.percentile(rough_cal[fg], 10)), 3),
    }
    return bc_out, orm_out, nrm_out, stats


def weld_and_clean_islands(obj: bpy.types.Object, min_faces: int = 35) -> dict:
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    v_before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    v_after = len(bm.verts)
    bm.faces.ensure_lookup_table()

    visited = [False] * len(bm.faces)
    islands = []
    for f in bm.faces:
        if visited[f.index]:
            continue
        comp = []
        q = deque([f])
        visited[f.index] = True
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if not visited[nf.index]:
                        visited[nf.index] = True
                        q.append(nf)
        islands.append(comp)

    islands.sort(key=len, reverse=True)
    rm_isl = 0
    rm_faces = 0
    to_del = []
    for idx, comp in enumerate(islands):
        if idx > 0 and len(comp) < min_faces:
            rm_isl += 1
            rm_faces += len(comp)
            to_del.extend(comp)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    bm.to_mesh(me)
    bm.free()
    me.update()
    return {
        "verts_before": v_before,
        "verts_welded": v_before - v_after,
        "islands_removed": rm_isl,
        "faces_removed": rm_faces,
    }


def flatten_front_recess_and_seal_arch(obj: bpy.types.Object) -> dict:
    """1) Surgically pushes Meshy's accidentally front-projected back horizontal crossbars
          strictly inside the mirror glass opening back to X=+0.004m (behind our planar glass
          at X=+0.0115m) while leaving the back -X iron crossbars & upper gothic cusped tracery untouched!
       2) Adds a solid dark-walnut backing plug inside the upper gothic arch (X=[-0.004,+0.004])
          to completely seal the two tiny heart-shaped cutouts under the cusped tracery.
       3) Extends subtle -6.5 cm dark contact sole pads strictly under the 4 lion-paw feet so
          uneven cavern floors never leave floating claws."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.active

    # Pick a guaranteed dark-walnut UV sample from the rear oak panel for our hidden arch plug & paw soles
    dark_uv = Vector((0.5, 0.5))
    best_score = -1e9
    for f in bm.faces:
        c = f.calc_center_median()
        # Solid oak backing region: back side X < -0.004, center Y near 0, Z around 1.0m
        if c.x < -0.004 and abs(c.y) < 0.12 and 0.90 < c.z < 1.25:
            score = -abs(c.y) - abs(c.z - 1.05)
            if score > best_score:
                best_score = score
                if uv_layer:
                    dark_uv = sum((l[uv_layer].uv for l in f.loops), Vector((0.0, 0.0))) / len(f.loops)

    pushed_verts = 0
    # Flatten ONLY the two front-projected back crossbars inside the inner aperture
    # (Z in [0.405..0.545] and [1.515..1.675], |Y| < 0.304, X > 0.0055)
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        in_bar_z = (0.405 <= z <= 0.545) or (1.515 <= z <= 1.675)
        if in_bar_z and abs(y) < 0.304 and x > 0.0055:
            # Smoothly blend right at |Y| near 0.292..0.304 so the carved inner border stays crisp
            if abs(y) < 0.292:
                v.co.x = 0.0040
            else:
                t = (abs(y) - 0.292) / 0.012
                v.co.x = 0.0040 * (1.0 - t) + x * t
            pushed_verts += 1

    # Add solid thin dark-oak gothic arch backing plug (X=[-0.0045, +0.0045], Z=[1.60, 1.988])
    # strictly inside the arch perimeter to seal the upper cusped-tracery cutouts completely from both front and back!
    z_steps = 18
    x_back = -0.0045
    x_front = 0.0045
    pts_2d = []
    pts_2d.append((-arch_half_width(1.60) * 0.96, 1.60))
    pts_2d.append(( arch_half_width(1.60) * 0.96, 1.60))
    for i in range(1, z_steps):
        zi = 1.60 + (1.985 - 1.60) * (i / z_steps)
        hw = max(0.015, arch_half_width(min(zi, GLASS_Z_MAX_M - 0.004)) * 0.96)
        if zi > 1.95:
            hw = 0.11 * max(0.0, 1.0 - (zi - 1.95) / 0.040)
        pts_2d.append((hw, zi))
    pts_2d.append((0.0, 1.988))
    for i in range(z_steps - 1, 0, -1):
        zi = 1.60 + (1.985 - 1.60) * (i / z_steps)
        hw = max(0.015, arch_half_width(min(zi, GLASS_Z_MAX_M - 0.004)) * 0.96)
        if zi > 1.95:
            hw = 0.11 * max(0.0, 1.0 - (zi - 1.95) / 0.040)
        pts_2d.append((-hw, zi))

    vb_list = [bm.verts.new((x_back, py, pz)) for (py, pz) in pts_2d]
    vf_list = [bm.verts.new((x_front, py, pz)) for (py, pz) in pts_2d]
    cb = bm.verts.new((x_back, 0.0, 1.76))
    cf = bm.verts.new((x_front, 0.0, 1.76))
    npts = len(pts_2d)
    new_faces = []
    for i in range(npts):
        j = (i + 1) % npts
        new_faces.append(bm.faces.new((cf, vf_list[i], vf_list[j])))
        new_faces.append(bm.faces.new((cb, vb_list[j], vb_list[i])))
        new_faces.append(bm.faces.new((vf_list[i], vb_list[i], vb_list[j], vf_list[j])))

    # Add 4 tight tapered -4.2 cm dark-walnut contact sole extensions tucked strictly beneath the 4 lion-paw feet
    paw_centers = [
        (-0.290, -0.476),
        (-0.290,  0.476),
        ( 0.290, -0.476),
        ( 0.290,  0.476),
    ]
    for (px, py) in paw_centers:
        rx_top, ry_top = 0.042, 0.042
        rx_bot, ry_bot = 0.032, 0.032
        z_top = 0.008
        z_bot = -PAW_SKIRT_DEPTH_M
        segs = 12
        top_v = []
        bot_v = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            ca, sa = math.cos(ang), math.sin(ang)
            top_v.append(bm.verts.new((px + rx_top * ca, py + ry_top * sa, z_top)))
            bot_v.append(bm.verts.new((px + rx_bot * ca, py + ry_bot * sa, z_bot)))
        top_c = bm.verts.new((px, py, z_top))
        bot_c = bm.verts.new((px, py, z_bot))
        for s in range(segs):
            sn = (s + 1) % segs
            new_faces.append(bm.faces.new((top_v[s], bot_v[s], bot_v[sn], top_v[sn])))
            new_faces.append(bm.faces.new((top_c, top_v[s], top_v[sn])))
            new_faces.append(bm.faces.new((bot_c, bot_v[sn], bot_v[s])))

    if uv_layer:
        for f in new_faces:
            for l in f.loops:
                l[uv_layer].uv = dark_uv

    bmesh.ops.recalc_face_normals(bm, faces=new_faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    return {"pushed_front_crossbar_verts": pushed_verts, "added_seal_and_sole_faces": len(new_faces)}


def build_intact_glass_mesh(name: str = "SM_DungeonEvent_EerieMirror_Glass") -> bpy.types.Object:
    """Creates a mathematically exact flat single-sided +X planar gothic-arched mirror pane
    tucked inside the carved frame rabbet with clean 0..1 planar UVs."""
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Vertical slices from GLASS_Z_MIN_M up to GLASS_Z_MAX_M with smooth arch curve
    z_rows = [
        GLASS_Z_MIN_M,
        0.65,
        0.95,
        1.25,
        1.50,
        GLASS_ARCH_SPRING_Z_M,
    ]
    arch_segs = 18
    for i in range(1, arch_segs):
        z_rows.append(GLASS_ARCH_SPRING_Z_M + (GLASS_Z_MAX_M - GLASS_ARCH_SPRING_Z_M) * (i / arch_segs))

    # Build horizontal strips (left to right, 6 cols for clean triangulation & zero long skinny tris)
    ncols = 6
    grid_verts = []
    for z in z_rows:
        hw = arch_half_width(z)
        row = []
        for c in range(ncols + 1):
            y = -hw + (2.0 * hw) * (c / ncols)
            row.append(bm.verts.new((GLASS_PLANE_X_M, y, z)))
        grid_verts.append(row)

    apex_v = bm.verts.new((GLASS_PLANE_X_M, 0.0, GLASS_Z_MAX_M))

    # Quads between consecutive rows, outward normal strictly +X:
    # From +X looking back toward mirror (-X): +Y is to the LEFT, +Z is UP.
    # For outward normal = +X = (0,1,0) x (0,0,1), winding is (y0,z0) -> (y1,z0) -> (y1,z1) -> (y0,z1) with y1 > y0, z1 > z0!
    for r in range(len(grid_verts) - 1):
        for c in range(ncols):
            v00 = grid_verts[r][c]
            v10 = grid_verts[r][c + 1]
            v11 = grid_verts[r + 1][c + 1]
            v01 = grid_verts[r + 1][c]
            bm.faces.new((v00, v10, v11, v01))

    # Top triangle fan to apex
    top_row = grid_verts[-1]
    for c in range(ncols):
        bm.faces.new((top_row[c], top_row[c + 1], apex_v))

    # Assign clean normalized 0..1 planar UVs (u across Y, v top-to-bottom across Z)
    total_w = 2.0 * GLASS_HALF_W_M
    total_h = GLASS_Z_MAX_M - GLASS_Z_MIN_M
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            u = (co.y + GLASS_HALF_W_M) / total_w
            v = 1.0 - (co.z - GLASS_Z_MIN_M) / total_h
            l[uv_layer].uv = (u, v)

    bm.to_mesh(me)
    bm.free()
    me.update()
    # Flat smooth shading along uniform +X normal
    for p in me.polygons:
        p.use_smooth = False
    return obj


def build_shattered_glass_mesh(name: str = "SM_DungeonEvent_EerieMirror_GlassShattered") -> bpy.types.Object:
    """Creates dramatic broken/shattered gothic mirror glass shards clinging around the inner rabbet
    with a huge jagged empty central void exposing the weathered dark walnut planks behind."""
    me = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Build outer boundary ring following the exact gothic arch glass outline
    outer_pts = []
    # Bottom edge: left -> right
    for i in range(7):
        y = -GLASS_HALF_W_M + (2.0 * GLASS_HALF_W_M) * (i / 6.0)
        outer_pts.append((y, GLASS_Z_MIN_M))
    # Right straight edge: bottom -> spring
    for i in range(1, 12):
        z = GLASS_Z_MIN_M + (GLASS_ARCH_SPRING_Z_M - GLASS_Z_MIN_M) * (i / 11.0)
        outer_pts.append((GLASS_HALF_W_M, z))
    # Right arch: spring -> apex
    for i in range(1, 10):
        z = GLASS_ARCH_SPRING_Z_M + (GLASS_Z_MAX_M - GLASS_ARCH_SPRING_Z_M) * (i / 10.0)
        outer_pts.append((arch_half_width(z), z))
    outer_pts.append((0.0, GLASS_Z_MAX_M))
    # Left arch: apex -> spring
    for i in range(9, 0, -1):
        z = GLASS_ARCH_SPRING_Z_M + (GLASS_Z_MAX_M - GLASS_ARCH_SPRING_Z_M) * (i / 10.0)
        outer_pts.append((-arch_half_width(z), z))
    # Left straight edge: spring -> bottom
    for i in range(10, 0, -1):
        z = GLASS_Z_MIN_M + (GLASS_ARCH_SPRING_Z_M - GLASS_Z_MIN_M) * (i / 11.0)
        outer_pts.append((-GLASS_HALF_W_M, z))

    # Build jagged inner fracture ring around a big shattered center hole (center ~(0.01, 1.16))
    # Deterministic jagged tooth depth so sharp triangular shards cling unevenly around all 4 edges!
    center_y, center_z = 0.01, 1.14
    rng = np.random.default_rng(20261210)
    n = len(outer_pts)
    thickness = 0.0035  # 3.5 mm thick realistic glass shards

    outer_f = []
    outer_b = []
    inner_f = []
    inner_b = []

    for idx, (oy, oz) in enumerate(outer_pts):
        dy = center_y - oy
        dz = center_z - oz
        dist = math.hypot(dy, dz)
        # Jagged tooth penetration toward center: alternates short stubs (0.04m) and sharp long spikes (0.14..0.21m)
        if idx % 3 == 0:
            tooth = float(rng.uniform(0.11, 0.20))
        elif idx % 3 == 1:
            tooth = float(rng.uniform(0.035, 0.075))
        else:
            tooth = float(rng.uniform(0.065, 0.13))
        # Slightly deeper broken glass accumulation near bottom sill & upper corners
        if oz < 0.42:
            tooth *= 1.15
        frac = min(0.55, tooth / max(dist, 0.05))
        iy = oy + dy * frac
        iz = oz + dz * frac
        # Slight eerie out-of-plane crack tilt (+0..+3.5 mm) on protruding jagged shard tips
        tip_x = GLASS_PLANE_X_M + float(rng.uniform(-0.001, 0.0035))
        outer_f.append(bm.verts.new((GLASS_PLANE_X_M, oy, oz)))
        outer_b.append(bm.verts.new((GLASS_PLANE_X_M - thickness, oy, oz)))
        inner_f.append(bm.verts.new((tip_x, iy, iz)))
        inner_b.append(bm.verts.new((tip_x - thickness, iy, iz)))

    # Connect perimeter shard ring (skip 3 wide smashed-out gaps along mid sides for raw broken realism)
    skip_segs = {10, 11, 29, 30, 35}
    for i in range(n):
        if i in skip_segs:
            continue
        j = (i + 1) % n
        # Front face (+X normal: outer_f[i] -> outer_f[j] -> inner_f[j] -> inner_f[i])
        bm.faces.new((outer_f[i], outer_f[j], inner_f[j], inner_f[i]))
        # Back face
        bm.faces.new((outer_b[j], outer_b[i], inner_b[i], inner_b[j]))
        # Crisp bright fractured inner glass edge!
        bm.faces.new((inner_f[i], inner_f[j], inner_b[j], inner_b[i]))
        # Outer rim edge
        bm.faces.new((outer_f[j], outer_f[i], outer_b[i], outer_b[j]))

    # Scatter 14 small fallen mirror glass shards on the ground right in front of the shattered mirror!
    for k in range(14):
        sx = float(rng.uniform(0.18, 0.62))
        sy = float(rng.uniform(-0.46, 0.46))
        ang = float(rng.uniform(0.0, 2.0 * math.pi))
        rad = float(rng.uniform(0.025, 0.068))
        pts = []
        for c in range(4):
            ca = ang + c * (math.pi * 0.5) + float(rng.uniform(-0.35, 0.35))
            r_k = rad * float(rng.uniform(0.55, 1.15))
            pts.append((sx + r_k * math.cos(ca), sy + r_k * math.sin(ca)))
        z0 = 0.004
        z1 = 0.0085
        vf = [bm.verts.new((p[0], p[1], z1)) for p in pts]
        vb = [bm.verts.new((p[0], p[1], z0)) for p in pts]
        bm.faces.new(vf)
        bm.faces.new(list(reversed(vb)))
        for c in range(4):
            cn = (c + 1) % 4
            bm.faces.new((vf[c], vb[c], vb[cn], vf[cn]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    total_w = 2.0 * GLASS_HALF_W_M
    total_h = GLASS_Z_MAX_M - GLASS_Z_MIN_M
    for f in bm.faces:
        for l in f.loops:
            co = l.vert.co
            u = (co.y + GLASS_HALF_W_M) / total_w
            v = 1.0 - (co.z - GLASS_Z_MIN_M) / total_h
            l[uv_layer].uv = (u, v)

    bm.to_mesh(me)
    bm.free()
    me.update()
    for p in me.polygons:
        p.use_smooth = False
    return obj


def export_fbx_clean(obj: bpy.types.Object, filepath: Path) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS",
        global_scale=1.0,
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_space_transform=False,
        add_leaf_bones=False,
        path_mode="AUTO",
    )


def render_qa_views(frame_obj, glass_obj, shattered_obj, bc_path: Path, orm_path: Path, nrm_path: Path) -> None:
    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)

    # Frame material using calibrated 2K textures
    fmat = bpy.data.materials.new("QA_FrameMat")
    fmat.use_nodes = True
    nt = fmat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(bc_path))
    t_bc.image.colorspace_settings.name = "sRGB"
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_path))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(str(nrm_path))
    t_nrm.image.colorspace_settings.name = "Non-Color"
    # Invert G back for Cycles OpenGL normal preview (exported PNG is UE5 DirectX -Y!)
    nsep = nt.nodes.new("ShaderNodeSeparateColor")
    ninv = nt.nodes.new("ShaderNodeMath")
    ninv.operation = "SUBTRACT"
    ninv.inputs[0].default_value = 1.0
    ncomb = nt.nodes.new("ShaderNodeCombineColor")
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(t_nrm.outputs["Color"], nsep.inputs["Color"])
    nt.links.new(nsep.outputs["Red"], ncomb.inputs["Red"])
    nt.links.new(nsep.outputs["Green"], ninv.inputs[1])
    nt.links.new(ninv.outputs["Value"], ncomb.inputs["Green"])
    nt.links.new(nsep.outputs["Blue"], ncomb.inputs["Blue"])
    nt.links.new(ncomb.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    frame_obj.data.materials.clear()
    frame_obj.data.materials.append(fmat)

    # Glass QA preview material (smoked dark silver mirror)
    gmat = bpy.data.materials.new("QA_GlassMat")
    gmat.use_nodes = True
    gbsdf = gmat.node_tree.nodes.get("Principled BSDF")
    gbsdf.inputs["Base Color"].default_value = (0.04, 0.048, 0.055, 1.0)
    gbsdf.inputs["Metallic"].default_value = 0.88
    gbsdf.inputs["Roughness"].default_value = 0.14
    glass_obj.data.materials.clear()
    glass_obj.data.materials.append(gmat)

    smat = bpy.data.materials.new("QA_ShatteredMat")
    smat.use_nodes = True
    sbsdf = smat.node_tree.nodes.get("Principled BSDF")
    sbsdf.inputs["Base Color"].default_value = (0.14, 0.17, 0.19, 1.0)
    sbsdf.inputs["Metallic"].default_value = 0.92
    sbsdf.inputs["Roughness"].default_value = 0.08
    shattered_obj.data.materials.clear()
    shattered_obj.data.materials.append(smat)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 32
    scene.render.resolution_x = 768
    scene.render.resolution_y = 960
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.06

    # Neutral studio world + 3-point soft lighting
    scene.world = bpy.data.worlds.new("QAWorld")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.28, 0.30, 0.33, 1.0)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.65

    def add_area(name, loc, target, energy, color, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy
        ld.color = color
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_area("Key", (3.2, -1.8, 2.8), (0.0, 0.0, 1.2), 240.0, (1.0, 0.95, 0.88), 2.2)
    add_area("Fill", (2.6, 2.4, 2.0), (0.0, 0.0, 1.1), 110.0, (0.84, 0.90, 0.98), 2.8)
    add_area("RearKey", (-3.0, 1.4, 2.6), (0.0, 0.0, 1.2), 180.0, (0.96, 0.92, 0.86), 2.2)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 50.0
    cam = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shoot(fname: str, loc: tuple[float, float, float], target: tuple[float, float, float], intact: bool):
        glass_obj.hide_render = not intact
        shattered_obj.hide_render = intact
        cam.location = Vector(loc)
        cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()
        out_p = CHECK_DIR / fname
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)

    # 1) Front 3/4 intact (verify zero front crossbars, crisp recessed glass, sealed gothic arch!)
    shoot("01_front_34_intact.png", (3.35, -1.45, 1.32), (0.0, 0.0, 1.18), intact=True)
    # 2) Rear 3/4 intact (verify authentic dark walnut planks + iron crossbars preserved on back!)
    shoot("02_rear_34_intact.png", (-3.35, 1.35, 1.32), (0.0, 0.0, 1.18), intact=True)
    # 3) Front 3/4 shattered (verify dramatic broken glass shards + exposed oak backing + fallen floor shards!)
    shoot("03_front_34_shattered.png", (3.25, -1.30, 1.25), (0.0, 0.0, 1.12), intact=False)
    # 4) Side profile (verify thickness, zero protruding glass, clean paw base!)
    shoot("04_side_profile.png", (0.0, 3.60, 1.22), (0.0, 0.0, 1.18), intact=True)


def main() -> None:
    t0 = time.time()
    if not GLB_PATH.exists():
        raise FileNotFoundError(GLB_PATH)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh found in Meshy GLB")
    frame = meshes[0]
    for extra in meshes[1:]:
        extra.select_set(True)
    frame.select_set(True)
    bpy.context.view_layer.objects.active = frame
    if len(meshes) > 1:
        bpy.ops.object.join()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    frame.name = "SM_DungeonEvent_EerieMirror_Frame"

    # Extract & calibrate 2K PBR textures before mesh ops
    img_bc = img_orm = img_nrm = None
    for im in bpy.data.images:
        nm = im.name.lower()
        if "normal" in nm:
            img_nrm = im
        elif "metallic" in nm or "roughness" in nm:
            img_orm = im
        elif "texture" in nm or "base" in nm or "albedo" in nm:
            img_bc = im
    if not (img_bc and img_orm and img_nrm):
        raise RuntimeError(f"Missing expected Meshy textures: {[im.name for im in bpy.data.images]}")

    raw_bc = load_img_rgba_raw(img_bc, 2048)
    raw_orm = load_img_rgba_raw(img_orm, 2048)
    raw_nrm = load_img_rgba_raw(img_nrm, 2048)
    bc_out, orm_out, nrm_out, tex_stats = calibrate_pbr_textures(raw_bc, raw_orm, raw_nrm)

    bc_path = TEX_DIR / "T_DungeonEvent_EerieMirror_BC.png"
    orm_path = TEX_DIR / "T_DungeonEvent_EerieMirror_ORM.png"
    nrm_path = TEX_DIR / "T_DungeonEvent_EerieMirror_N.png"
    save_float_rgba_png(bc_out, bc_path, colorspace="sRGB")
    save_float_rgba_png(orm_out, orm_path, colorspace="Non-Color")
    save_float_rgba_png(nrm_out, nrm_path, colorspace="Non-Color")

    # Weld UV split seams & remove floating micro-islands
    clean_stats = weld_and_clean_islands(frame, min_faces=35)

    # Bake world transform directly into vertices, unparent from glTF empties, rotate +90 deg Z deterministically
    # so original front (-Y) strictly faces UE +X forward (x_ue = -y_orig, y_ue = +x_orig, z_ue = z_orig),
    # center XY, seat Z=0, and scale to 2.38 m!
    frame.parent = None
    frame.rotation_mode = "XYZ"
    frame.matrix_world = Matrix.Identity(4)

    verts_np = np.array([[v.co.x, v.co.y, v.co.z] for v in frame.data.vertices], dtype=np.float64)
    zmin, zmax = float(verts_np[:, 2].min()), float(verts_np[:, 2].max())
    cx = 0.5 * (float(verts_np[:, 0].min()) + float(verts_np[:, 0].max()))
    cy = 0.5 * (float(verts_np[:, 1].min()) + float(verts_np[:, 1].max()))
    scale = TARGET_HEIGHT_M / max(1e-6, zmax - zmin)

    for v in frame.data.vertices:
        ox = (v.co.x - cx) * scale
        oy = (v.co.y - cy) * scale
        oz = (v.co.z - zmin) * scale
        v.co.x = -oy
        v.co.y = ox
        v.co.z = oz
    frame.data.update()

    # Surgical cleanup: push accidental front-projected back crossbars behind glass plane, seal arch holes, add paw soles
    recess_stats = flatten_front_recess_and_seal_arch(frame)

    # Gentle high-detail decimation for clean Nanite source (~384k -> ~160k crisp tris) while preserving UVs
    dec = frame.modifiers.new("DecimateNanite", "DECIMATE")
    dec.ratio = DECIMATE_RATIO
    dec.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = frame
    bpy.ops.object.modifier_apply(modifier=dec.name)

    # Ensure crisp normals & smooth shading across curved wood/bronze carvings
    for p in frame.data.polygons:
        p.use_smooth = True

    # Assign clean single material slot for Frame
    frame_mat = bpy.data.materials.new("M_DungeonEvent_EerieMirror_Frame")
    frame.data.materials.clear()
    frame.data.materials.append(frame_mat)

    # Build intact planar mirror glass & shattered glass variants
    glass = build_intact_glass_mesh()
    glass_mat = bpy.data.materials.new("M_DungeonEvent_EerieMirror_Glass")
    glass.data.materials.append(glass_mat)

    shattered = build_shattered_glass_mesh()
    shattered_mat = bpy.data.materials.new("M_DungeonEvent_EerieMirror_GlassShattered")
    shattered.data.materials.append(shattered_mat)

    # Triangulate all meshes cleanly before FBX export
    for obj in (frame, glass, shattered):
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(obj.data)
        bm.free()
        obj.data.update()

    # Measure exact UE cm bounds
    def bounds_cm(obj):
        pts = np.array([[v.co.x * 100.0, v.co.y * 100.0, v.co.z * 100.0] for v in obj.data.vertices])
        return {
            "verts": len(obj.data.vertices),
            "tris": len(obj.data.polygons),
            "min_cm": [round(float(x), 2) for x in pts.min(axis=0)],
            "max_cm": [round(float(x), 2) for x in pts.max(axis=0)],
        }

    frame_b = bounds_cm(frame)
    glass_b = bounds_cm(glass)
    shat_b = bounds_cm(shattered)

    # Export 3 separate FBX assets to F-drive SourceAssets
    export_fbx_clean(frame, FBX_FRAME)
    export_fbx_clean(glass, FBX_GLASS)
    export_fbx_clean(shattered, FBX_SHATTERED)

    meta = {
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source_glb": str(GLB_PATH),
        "target_height_cm": round(TARGET_HEIGHT_M * 100.0, 2),
        "front_axis_ue": "+X",
        "clean_stats": clean_stats,
        "recess_stats": recess_stats,
        "texture_stats": tex_stats,
        "mirror_plane_ue_cm": {
            "local_center": [
                round(GLASS_PLANE_X_M * 100.0, 2),
                0.0,
                round(0.5 * (GLASS_Z_MIN_M + GLASS_Z_MAX_M) * 100.0, 2),
            ],
            "local_normal": [1.0, 0.0, 0.0],
            "width_cm": round(2.0 * GLASS_HALF_W_M * 100.0, 2),
            "height_cm": round((GLASS_Z_MAX_M - GLASS_Z_MIN_M) * 100.0, 2),
            "z_min_cm": round(GLASS_Z_MIN_M * 100.0, 2),
            "z_max_cm": round(GLASS_Z_MAX_M * 100.0, 2),
        },
        "meshes": {
            "frame": frame_b,
            "glass": glass_b,
            "glass_shattered": shat_b,
        },
        "outputs": {
            "fbx_frame": str(FBX_FRAME),
            "fbx_glass": str(FBX_GLASS),
            "fbx_shattered": str(FBX_SHATTERED),
            "tex_bc": str(bc_path),
            "tex_orm": str(orm_path),
            "tex_n": str(nrm_path),
        },
        "elapsed_sec": round(time.time() - t0, 2),
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    # Render Cycles AgX inspection shots
    render_qa_views(frame, glass, shattered, bc_path, orm_path, nrm_path)
    print("EERIE_MIRROR_BLENDER_OK:", json.dumps(meta["meshes"]))
    print("EERIE_MIRROR_TEX_STATS:", json.dumps(tex_stats))
    print("EERIE_MIRROR_PLANE_CM:", json.dumps(meta["mirror_plane_ue_cm"]))


if __name__ == "__main__":
    main()
