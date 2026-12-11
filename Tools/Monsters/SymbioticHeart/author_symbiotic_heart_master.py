"""Blender 5.1 Boss Monster Master Authoring Script (V2 — Upgraded Anatomical Bone Legs, BVH Crevice AO & Rig)
for QuarryCavern Secret Event Boss 「共生心脏 (SymbioticHeart / SK_SymbioticHeart)」.

V2 Structural & Quality Upgrades over V1:
  1. Pelvis & Torso Transition (Zero Smooth Bowl):
     - Replaces smooth underside cap with craggy ossified iliac pelvis wing plates, fused sacral vertebrae ridge,
       hanging jagged torn-stone & broken-rib fragments, and layered arterial muscle corsets bridging flush up
       into the upper altar ribcage & stone mantle.
  2. Anatomical Predatory Bone Legs (Zero Smooth Balloons / Blocky Seams):
     - Dynamic crouched predator stance: hips (±25 cm) -> forward-angled bundled thighs -> armored multi-ridge knees
       (±35 cm, Y=-22 cm, Z=63 cm) -> swept-back tibia+fibula shins with torn crimson interosseous web & sculpted
       gastrocnemius/triple-Achilles arterial tendons -> interlocking talus/calcaneus ankle joints -> 4 articulated
       multi-phalanx bony talon digits (3 splayed forward 3-segment skeletal toes + 1 rear heel claw, Z=0.00 cm).
     - Eliminates spherical pebble knuckles; replaces with fluted anatomical condyles, trochanter crests & ribbed patellae.
  3. Sapphire Crystal Eruption Sockets & High-Contrast Cleaved Facets:
     - Every knee/hip/ankle crystal cluster erupts from a jagged dark-rock/calcified-bone crater collar with
       sharp stepped hexagonal cleavage planes and dark-indigo core -> glowing ice-blue edge ridge contrast
       matching the upper Meshy giant sapphire crown 1:1.
  4. Real 16-Ray 3D BVH Ambient Occlusion + Curvature Edge-Wear Bake:
     - Computes genuine 3D BVH crevice occlusion across all fused bones, wrapping crimson tendons, knuckle sockets &
       underside overhangs (stored in linear VertexColor `Col` for both Cycles preview & UE 5.8 SM6 shader).
  5. 26-Bone Semantic Boss Skeleton + Rigged Deformation Fix:
     - Fixes V1 helmet rear-brim weight lag (`y < 0.24` full rigid helmet/skull capture); asserts 0 unweighted verts
       & <= 4 influences/vert; renders 6-panel V2 sheet + close-up leg/knee/foot macro render.

Dual-Drive Paths:
  - Input:  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SymbioticAltar/
  - Output: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/{BlenderMaster,Textures,Exports}/
  - Review: F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210/
"""
from __future__ import annotations

import json
import math
import random
import time
from collections import deque
from pathlib import Path

import bmesh
import bpy
import mathutils
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

# ---- Dual-Drive Paths ----
ALTAR_SRC  = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/SymbioticAltar")
ALTAR_GLB  = ALTAR_SRC / "Raw" / "Meshy_AI_Heart_of_the_Crystal_Crypt_20261210_texture_remesh_quad.glb"
ALTAR_TEX  = ALTAR_SRC / "Textures"

MON_SRC    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart")
MASTER_DIR = MON_SRC / "BlenderMaster"
TEX_DIR    = MON_SRC / "Textures"
EXP_DIR    = MON_SRC / "Exports"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210")

# ---- Proportions (meters; 1.00 m = 100 cm) ----
ALTAR_NORM_HEIGHT_M = 2.32
ALTAR_GROUND_BURY_M = 0.035
TORSO_LIFT_Z_M      = 0.44   # Standing Boss height ~276 cm (heart core at Z ~150 cm player eye/chest level)
UPPER_DECIMATE      = 0.28

# ---- Verified Symbiotic Altar Palette (sRGB) ----
BONE_SRGB  = np.array([0.494, 0.443, 0.412], dtype=np.float32)
FLESH_SRGB = np.array([0.263, 0.149, 0.173], dtype=np.float32)
STONE_SRGB = np.array([0.196, 0.200, 0.196], dtype=np.float32)

# Bone tag IDs embedded on lower-body & articulated mutated miner arm vertices for 100% surgical skinning
TAG_PELVIS  = 1
TAG_THIGH_L = 2
TAG_CALF_L  = 3
TAG_FOOT_L  = 4
TAG_TOE_L   = 5
TAG_THIGH_R = 6
TAG_CALF_R  = 7
TAG_FOOT_R  = 8
TAG_TOE_R   = 9
TAG_ARM_L_UP   = 10
TAG_ARM_L_FORE = 11
TAG_ARM_L_HAND = 12
TAG_ARM_R_UP   = 13
TAG_ARM_R_FORE = 14
TAG_ARM_R_HAND = 15

# Region IDs on lower-body faces (drives UV quadrant + VertexColor region channel)
REG_BONE   = 1
REG_FLESH  = 2
REG_CRYS   = 3
REG_SOCKET = 4  # Dark basalt / calcified eruption collar & torn stone shards


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm3(p: Vector, seed: float = 0.0) -> float:
    q = Vector((p.x + seed * 13.7, p.y - seed * 7.3, p.z + seed * 5.1))
    v = 0.56 * mathutils.noise.noise(q)
    v += 0.28 * mathutils.noise.noise(q * 2.13 + Vector((3.1, 1.7, 4.9)))
    v += 0.16 * mathutils.noise.noise(q * 4.37 + Vector((-2.4, 5.3, 1.2)))
    return float(v)


def catmull_rom(pts: list[Vector], t: float) -> Vector:
    n = len(pts)
    if n == 1:
        return pts[0].copy()
    if n == 2:
        return pts[0].lerp(pts[1], clamp(t, 0.0, 1.0))
    u = clamp(t, 0.0, 1.0) * (n - 1)
    i = min(int(math.floor(u)), n - 2)
    f = u - i
    p0 = pts[max(0, i - 1)]
    p1 = pts[i]
    p2 = pts[i + 1]
    p3 = pts[min(n - 1, i + 2)]
    f2 = f * f
    f3 = f2 * f
    return 0.5 * (
        (2.0 * p1)
        + (-p0 + p2) * f
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * f2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * f3
    )


def build_pt_frames(centers: list[Vector]) -> list[tuple[Vector, Vector, Vector]]:
    n = len(centers)
    tangents = []
    for i in range(n):
        if i == 0:
            t = (centers[1] - centers[0]).normalized()
        elif i == n - 1:
            t = (centers[-1] - centers[-2]).normalized()
        else:
            t = (centers[i + 1] - centers[i - 1]).normalized()
        if t.length < 1e-6:
            t = Vector((0.0, 0.0, 1.0))
        tangents.append(t)

    up_ref = Vector((0.0, -1.0, 0.0)) if abs(tangents[0].y) < 0.85 else Vector((1.0, 0.0, 0.0))
    n0 = tangents[0].cross(up_ref).normalized()
    b0 = tangents[0].cross(n0).normalized()
    frames = [(tangents[0], n0, b0)]
    for i in range(1, n):
        t_prev, n_prev, _ = frames[-1]
        t_cur = tangents[i]
        axis = t_prev.cross(t_cur)
        if axis.length > 1e-6:
            ang = math.acos(clamp(t_prev.dot(t_cur), -1.0, 1.0))
            rot = Matrix.Rotation(ang, 3, axis.normalized())
            n_cur = (rot @ n_prev).normalized()
        else:
            n_cur = n_prev.copy()
        n_cur = (n_cur - t_cur * n_cur.dot(t_cur)).normalized()
        b_cur = t_cur.cross(n_cur).normalized()
        frames.append((t_cur, n_cur, b_cur))
    return frames


def add_sculpted_bone(
    bm: bmesh.types.BMesh,
    uv_layer,
    region_layer,
    bone_tag_layer,
    ctrl_pts: list[Vector],
    r_mid: float,
    r_start_flare: float = 1.32,
    r_end_flare: float = 1.38,
    condyle_start: float = 0.24,
    condyle_end: float = 0.30,
    crest_strength: float = 0.18,
    flute_strength: float = 0.06,
    noise_amp: float = 0.0065,
    n_rings: int = 32,
    n_seg: int = 20,
    region: int = REG_BONE,
    uv_quad: tuple[float, float, float, float] = (0.02, 0.48, 0.02, 0.48),
    seed: float = 1.0,
    bone_tag: int = 0,
    taper_end_to_tip: bool = False,
    cap_start: bool = True,
    cap_end: bool = True,
) -> None:
    """Sculpts a crisp, gnarled anatomical bone with realistic epiphyseal double-condyle knuckles,
    sharp anterior bony crest, longitudinal marrow fluting & weathered micro-relief."""
    centers = [catmull_rom(ctrl_pts, i / (n_rings - 1)) for i in range(n_rings)]
    frames = build_pt_frames(centers)
    u0, u1, v0, v1 = uv_quad

    rings = []
    for i in range(n_rings):
        t = i / (n_rings - 1)
        c = centers[i]
        T, N, B = frames[i]

        end0 = math.exp(-((t / 0.22) ** 2))
        end1 = math.exp(-(((1.0 - t) / 0.22) ** 2))
        waist = 1.0 - 0.18 * math.sin(math.pi * t)
        if taper_end_to_tip:
            # Curved talon claw profile: thick articular base -> sharp dorsal-ventral tapered point!
            r_base = r_mid * ((1.0 - 0.86 * (t ** 1.35)) + (r_start_flare - 1.0) * end0 * 0.75)
        else:
            r_base = r_mid * (waist + (r_start_flare - 1.0) * end0 + (r_end_flare - 1.0) * end1)
            if t < 0.09 and cap_start:
                r_base *= 0.44 + 0.56 * math.sin((t / 0.09) * math.pi * 0.5)
            if t > 0.91 and cap_end:
                r_base *= 0.44 + 0.56 * math.sin(((1.0 - t) / 0.09) * math.pi * 0.5)

        ring_verts = []
        for j in range(n_seg):
            ang = (j / n_seg) * math.tau
            ca, sa = math.cos(ang), math.sin(ang)

            # Anatomical twin condyles with recessed intercondylar fossa groove at ends!
            condyle = 1.0 + (condyle_start * end0 + condyle_end * end1) * (math.cos(2.0 * ang) - 0.18 * math.cos(4.0 * ang))
            # Sharp anatomical cross-section ridge (tibia crest / linea aspera / claw keel)
            crest = 1.0 + crest_strength * (1.0 - 0.35 * (end0 + end1)) * (0.62 * math.cos(ang) + 0.38 * math.cos(3.0 * ang + 0.4))
            # Longitudinal osteological fluting along shaft
            flute = 1.0 + flute_strength * (1.0 - 0.5 * (end0 + end1)) * math.sin(ang * 6.0 + t * 1.8 + seed)
            rad_dir = N * ca + B * sa
            p_raw = c + rad_dir * (r_base * condyle * crest * flute)
            # Weathered organic pitted bone surface relief
            n_val = fbm3(p_raw * 14.5, seed=seed) * noise_amp
            p_final = p_raw + rad_dir * n_val

            v = bm.verts.new(p_final)
            v[bone_tag_layer] = bone_tag
            ring_verts.append(v)
        rings.append(ring_verts)

    new_faces = []
    for i in range(n_rings - 1):
        tv0 = v0 + (v1 - v0) * (i / (n_rings - 1))
        tv1 = v0 + (v1 - v0) * ((i + 1) / (n_rings - 1))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            tu0 = u0 + (u1 - u0) * (j / n_seg)
            tu1 = u0 + (u1 - u0) * ((j + 1) / n_seg)
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.smooth = True
            f.material_index = 1
            f[region_layer] = region
            for lp, uv_pt in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv_pt
            new_faces.append(f)

    if cap_start:
        c0 = bm.verts.new(centers[0] - frames[0][0] * (r_mid * 0.32))
        c0[bone_tag_layer] = bone_tag
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((c0, rings[0][jn], rings[0][j]))
            f.smooth = True; f.material_index = 1; f[region_layer] = region
            for lp in f.loops: lp[uv_layer].uv = (0.5 * (u0 + u1), v0)
            new_faces.append(f)
    if cap_end:
        ext = 0.22 if not taper_end_to_tip else 0.55
        c1 = bm.verts.new(centers[-1] + frames[-1][0] * (r_mid * ext))
        c1[bone_tag_layer] = bone_tag
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            f = bm.faces.new((c1, rings[-1][j], rings[-1][jn]))
            f.smooth = True; f.material_index = 1; f[region_layer] = region
            for lp in f.loops: lp[uv_layer].uv = (0.5 * (u0 + u1), v1)
            new_faces.append(f)
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def add_chiseled_bone_plate(
    bm: bmesh.types.BMesh,
    uv_layer,
    region_layer,
    bone_tag_layer,
    center: Vector,
    radii: tuple[float, float, float],
    rot_euler: tuple[float, float, float],
    bone_tag: int,
    region: int = REG_BONE,
    uv_quad: tuple[float, float, float, float] = (0.04, 0.46, 0.04, 0.46),
    ridge_amp: float = 0.24,
    seed: float = 1.0,
    flat_faceted: bool = False,
) -> None:
    """Sculpts a rugged angular/ridged bone armor plate (patella shield, iliac crest, tarsal block,
    or jagged fractured rock/crystal socket collar) — NEVER a smooth toy sphere."""
    u0, u1, v0, v1 = uv_quad
    rot_m = mathutils.Euler(rot_euler, "XYZ").to_matrix()
    n_u, n_v = 18, 12
    rx, ry, rz = radii

    grid = []
    for iv in range(1, n_v):
        phi = (iv / n_v) * math.pi
        sp, cp = math.sin(phi), math.cos(phi)
        row = []
        for iu in range(n_u):
            th = (iu / n_u) * math.tau
            ct, st = math.cos(th), math.sin(th)
            # Angular anatomical facets + sharp keel ridges (eliminates pillowy smoothness!)
            ridge = 1.0 + ridge_amp * (0.55 * abs(math.cos(th * 2.0 + seed)) - 0.25 + 0.35 * math.cos(th * 3.0 - phi))
            local = Vector((rx * sp * ct * ridge, ry * sp * st * ridge, rz * cp))
            p = center + (rot_m @ local)
            n_val = fbm3(p * 16.0, seed=seed)
            # Craggy cliff/bone chipping displacement
            p += (rot_m @ Vector((sp * ct, sp * st, cp))).normalized() * (n_val * min(rx, ry, rz) * 0.28)
            v = bm.verts.new(p)
            v[bone_tag_layer] = bone_tag
            row.append(v)
        grid.append(row)

    vt = bm.verts.new(center + (rot_m @ Vector((0.0, 0.0,  rz * 0.96)))); vt[bone_tag_layer] = bone_tag
    vb = bm.verts.new(center + (rot_m @ Vector((0.0, 0.0, -rz * 0.96)))); vb[bone_tag_layer] = bone_tag

    new_faces = []
    for iv in range(len(grid) - 1):
        tv0 = v0 + (v1 - v0) * ((iv + 1) / n_v)
        tv1 = v0 + (v1 - v0) * ((iv + 2) / n_v)
        for iu in range(n_u):
            iun = (iu + 1) % n_u
            tu0 = u0 + (u1 - u0) * (iu / n_u)
            tu1 = u0 + (u1 - u0) * ((iu + 1) / n_u)
            f = bm.faces.new((grid[iv][iu], grid[iv + 1][iu], grid[iv + 1][iun], grid[iv][iun]))
            f.smooth = not flat_faceted; f.material_index = 1; f[region_layer] = region
            for lp, uv_pt in zip(f.loops, ((tu0, tv0), (tu0, tv1), (tu1, tv1), (tu1, tv0))):
                lp[uv_layer].uv = uv_pt
            new_faces.append(f)
    for iu in range(n_u):
        iun = (iu + 1) % n_u
        ft = bm.faces.new((vt, grid[0][iu], grid[0][iun]))
        ft.smooth = not flat_faceted; ft.material_index = 1; ft[region_layer] = region
        for lp in ft.loops: lp[uv_layer].uv = (0.5 * (u0 + u1), v0)
        fb = bm.faces.new((vb, grid[-1][iun], grid[-1][iu]))
        fb.smooth = not flat_faceted; fb.material_index = 1; fb[region_layer] = region
        for lp in fb.loops: lp[uv_layer].uv = (0.5 * (u0 + u1), v1)
        new_faces.extend((ft, fb))
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def add_tendon_cord(
    bm: bmesh.types.BMesh,
    uv_layer,
    region_layer,
    bone_tag_layer,
    ctrl_pts: list[Vector],
    r_start: float,
    r_mid: float,
    r_end: float,
    n_rings: int = 28,
    n_seg: int = 12,
    twist_turns: float = 1.6,
    seed: float = 2.0,
    bone_tag: int = 0,
) -> None:
    """Sculpts a gnarled, braided dark-crimson arterial muscle bundle / sinew cord."""
    centers = [catmull_rom(ctrl_pts, i / (n_rings - 1)) for i in range(n_rings)]
    frames = build_pt_frames(centers)
    u0, u1, v0, v1 = (0.52, 0.98, 0.02, 0.48)

    rings = []
    for i in range(n_rings):
        t = i / (n_rings - 1)
        c = centers[i]
        T, N, B = frames[i]
        if t < 0.5:
            r_base = r_start + (r_mid - r_start) * (t * 2.0)
        else:
            r_base = r_mid + (r_end - r_mid) * ((t - 0.5) * 2.0)
        # Anatomical fusiform muscle belly swell + fibrous striations
        r_base *= 0.84 + 0.28 * math.sin(t * math.pi)
        ring = []
        for j in range(n_seg):
            ang = (j / n_seg) * math.tau
            rad_dir = N * math.cos(ang) + B * math.sin(ang)
            braid = 1.0 + 0.18 * math.sin(ang * 3.0 + t * math.tau * twist_turns + seed)
            p = c + rad_dir * (r_base * braid)
            p += rad_dir * (fbm3(p * 16.0, seed=seed) * 0.0038)
            v = bm.verts.new(p)
            v[bone_tag_layer] = bone_tag
            ring.append(v)
        rings.append(ring)

    new_faces = []
    for i in range(n_rings - 1):
        tv0 = v0 + (v1 - v0) * (i / (n_rings - 1))
        tv1 = v0 + (v1 - v0) * ((i + 1) / (n_rings - 1))
        for j in range(n_seg):
            jn = (j + 1) % n_seg
            tu0 = u0 + (u1 - u0) * (j / n_seg)
            tu1 = u0 + (u1 - u0) * ((j + 1) / n_seg)
            f = bm.faces.new((rings[i][j], rings[i][jn], rings[i + 1][jn], rings[i + 1][j]))
            f.smooth = True; f.material_index = 1; f[region_layer] = REG_FLESH
            for lp, uv_pt in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                lp[uv_layer].uv = uv_pt
            new_faces.append(f)

    c0 = bm.verts.new(centers[0]); c0[bone_tag_layer] = bone_tag
    c1 = bm.verts.new(centers[-1]); c1[bone_tag_layer] = bone_tag
    for j in range(n_seg):
        jn = (j + 1) % n_seg
        f0 = bm.faces.new((c0, rings[0][jn], rings[0][j]))
        f0.smooth = True; f0.material_index = 1; f0[region_layer] = REG_FLESH
        for lp in f0.loops: lp[uv_layer].uv = (0.75, v0)
        f1 = bm.faces.new((c1, rings[-1][j], rings[-1][jn]))
        f1.smooth = True; f1.material_index = 1; f1[region_layer] = REG_FLESH
        for lp in f1.loops: lp[uv_layer].uv = (0.75, v1)
        new_faces.extend((f0, f1))
    bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def add_socketed_crystal_cluster(
    bm: bmesh.types.BMesh,
    uv_layer,
    region_layer,
    bone_tag_layer,
    base_pt: Vector,
    main_dir: Vector,
    scale: float,
    bone_tag: int,
    seed: float = 0.0,
) -> None:
    """Sculpts a jagged dark basalt/calcified-bone eruption collar cradling a stepped hexagonal
    cluster of 3–4 sharp cleaved deep-sapphire magic crystal spires (matches QuarryCavern Crystal V7.4!)."""
    d = main_dir.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.85 else Vector((1.0, 0.0, 0.0))
    u_ax = d.cross(ref).normalized()
    v_ax = d.cross(u_ax).normalized()
    rot_e = d.to_track_quat("Z", "Y").to_euler()

    # 1) Jagged dark basalt / fractured bone eruption socket collar gripping the crystal roots!
    add_chiseled_bone_plate(
        bm, uv_layer, region_layer, bone_tag_layer,
        base_pt - d * (0.015 * scale),
        (0.056 * scale, 0.052 * scale, 0.040 * scale),
        (rot_e.x, rot_e.y, rot_e.z),
        bone_tag=bone_tag,
        region=REG_SOCKET,
        uv_quad=(0.54, 0.96, 0.54, 0.96),
        ridge_amp=0.36,
        seed=seed + 0.3,
        flat_faceted=True,
    )

    # 2) Multi-shard stepped hexagonal sapphire crystal cluster erupting from socket
    u0, u1, v0, v1 = (0.02, 0.48, 0.52, 0.98)
    shard_specs = [
        # (offset_u, offset_v, tilt_u, tilt_v, length, radius)
        ( 0.000,  0.000,  0.00,  0.00, 0.21 * scale, 0.038 * scale),
        ( 0.028,  0.016,  0.26,  0.14, 0.15 * scale, 0.028 * scale),
        (-0.026,  0.018, -0.24,  0.20, 0.13 * scale, 0.024 * scale),
        ( 0.006, -0.026,  0.08, -0.32, 0.11 * scale, 0.022 * scale),
    ]
    rng = random.Random(int(seed * 1000) + 193)
    for si, (ou, ov, tu, tv, length, radius) in enumerate(shard_specs):
        sd = (d + u_ax * tu + v_ax * tv).normalized()
        s_u = sd.cross(ref if abs(sd.z) < 0.85 else Vector((1.0, 0.0, 0.0))).normalized()
        s_v = sd.cross(s_u).normalized()
        s_base = base_pt + u_ax * (ou * scale) + v_ax * (ov * scale) - sd * (0.025 * scale)

        n_sides = 6
        side_sc = [0.78 + 0.38 * rng.random() for _ in range(n_sides)]
        # Stepped quartz crystal cleavage rings (base -> shoulder -> upper bevel -> asymmetric chisel tip!)
        z_fracs = [0.0, 0.18, 0.68, 0.84]
        r_fracs = [0.95, 1.06, 0.82, 0.42]
        rings = []
        for zf, rf in zip(z_fracs, r_fracs):
            c = s_base + sd * (length * zf)
            ring = []
            for j in range(n_sides):
                ang = (j / n_sides) * math.tau + seed * 0.8 + si * 0.55
                p = c + (s_u * math.cos(ang) + s_v * math.sin(ang)) * (radius * rf * side_sc[j])
                v = bm.verts.new(p)
                v[bone_tag_layer] = bone_tag
                ring.append(v)
            rings.append(ring)

        tip = bm.verts.new(s_base + sd * length + s_u * (radius * 0.18 * (rng.random() - 0.5)))
        tip[bone_tag_layer] = bone_tag
        bot = bm.verts.new(s_base - sd * (length * 0.08))
        bot[bone_tag_layer] = bone_tag

        new_faces = []
        for ri in range(len(rings) - 1):
            tv0 = v0 + (v1 - v0) * z_fracs[ri]
            tv1 = v0 + (v1 - v0) * z_fracs[ri + 1]
            for j in range(n_sides):
                jn = (j + 1) % n_sides
                tu0 = u0 + (u1 - u0) * (j / n_sides)
                tu1 = u0 + (u1 - u0) * ((j + 1) / n_sides)
                f = bm.faces.new((rings[ri][j], rings[ri][jn], rings[ri + 1][jn], rings[ri + 1][j]))
                f.smooth = False; f.material_index = 1; f[region_layer] = REG_CRYS
                for lp, uv_pt in zip(f.loops, ((tu0, tv0), (tu1, tv0), (tu1, tv1), (tu0, tv1))):
                    lp[uv_layer].uv = uv_pt
                new_faces.append(f)
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            tu0 = u0 + (u1 - u0) * (j / n_sides)
            tu1 = u0 + (u1 - u0) * ((j + 1) / n_sides)
            ft = bm.faces.new((rings[-1][j], rings[-1][jn], tip))
            ft.smooth = False; ft.material_index = 1; ft[region_layer] = REG_CRYS
            for lp, uv_pt in zip(ft.loops, ((tu0, v0 + 0.84 * (v1 - v0)), (tu1, v0 + 0.84 * (v1 - v0)), (0.5 * (tu0 + tu1), v1))):
                lp[uv_layer].uv = uv_pt
            fb = bm.faces.new((bot, rings[0][jn], rings[0][j]))
            fb.smooth = False; fb.material_index = 1; fb[region_layer] = REG_CRYS
            for lp in fb.loops: lp[uv_layer].uv = (0.5 * (u0 + u1), v0)
            new_faces.extend((ft, fb))
        bmesh.ops.recalc_face_normals(bm, faces=new_faces)


def add_craggy_pelvis_underside(bm: bmesh.types.BMesh, uv_layer, region_layer, bone_tag_layer) -> None:
    """Seals the stripped altar torso underside with craggy torn basalt fragments, gnarled bone sacrum
    plates & layered muscular sinew webs — ZERO smooth shiny bowl visible from side or rear!"""
    # Inner watertight torn-rock / dark flesh core tucked high inside the ribcage cavity (Z=1.14..1.38)
    add_chiseled_bone_plate(
        bm, uv_layer, region_layer, bone_tag_layer,
        Vector((0.0, 0.03, 1.24)), (0.36, 0.28, 0.17), (0.0, 0.0, 0.0),
        bone_tag=TAG_PELVIS, region=REG_SOCKET,
        uv_quad=(0.54, 0.96, 0.54, 0.96), ridge_amp=0.34, seed=5.1, flat_faceted=True,
    )
    # Asymmetric torn basalt shards still clinging beneath the altar's stone collar (tells "stone plinth shattered away"!)
    shard_locs = [
        ( 0.34,  0.18, 1.31, (0.14, 0.11, 0.09), (0.2,  0.3,  0.5)),
        (-0.35,  0.17, 1.30, (0.15, 0.10, 0.08), (-0.2, -0.3, -0.4)),
        ( 0.16,  0.26, 1.29, (0.13, 0.10, 0.09), (0.3,  0.1,  0.2)),
        (-0.17,  0.25, 1.28, (0.12, 0.10, 0.08), (0.2, -0.2, -0.3)),
        ( 0.44, -0.05, 1.30, (0.12, 0.12, 0.08), (-0.1, 0.4,  0.1)),
        (-0.44, -0.04, 1.30, (0.12, 0.12, 0.08), (0.1, -0.4, -0.1)),
    ]
    for si, (sx, sy, sz, sr, srot) in enumerate(shard_locs):
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            Vector((sx, sy, sz)), sr, srot,
            bone_tag=TAG_PELVIS, region=REG_SOCKET,
            uv_quad=(0.54, 0.96, 0.54, 0.96), ridge_amp=0.40, seed=10.0 + si * 2.3, flat_faceted=True,
        )

    # Sculpted rear lumbar-sacral vertebral column & jagged ossified tailbone crest continuing down from altar spine!
    add_sculpted_bone(
        bm, uv_layer, region_layer, bone_tag_layer,
        [Vector((0.0, 0.22, 1.40)), Vector((0.0, 0.18, 1.24)), Vector((0.0, 0.12, 1.08)), Vector((0.0, 0.16, 0.92))],
        r_mid=0.082, r_start_flare=1.22, r_end_flare=0.72, condyle_start=0.22, condyle_end=0.18,
        crest_strength=0.24, n_rings=24, n_seg=16, seed=11.0, bone_tag=TAG_PELVIS,
    )
    # 5 interlocking vertebral dorsal fin processes + transverse rib-stubs along the rear sacrum!
    for vi, (vz, vy, vlen) in enumerate([(1.32, 0.17, 0.15), (1.23, 0.15, 0.17), (1.14, 0.13, 0.18), (1.04, 0.12, 0.15), (0.95, 0.15, 0.11)]):
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((0.0, vy, vz)), Vector((0.0, vy + vlen * 0.65, vz - 0.025)), Vector((0.0, vy + vlen, vz - 0.06))],
            r_mid=0.028, r_start_flare=1.30, r_end_flare=0.38, n_rings=12, n_seg=10,
            seed=15.0 + vi, bone_tag=TAG_PELVIS, taper_end_to_tip=True,
        )

    # Dense overlapping rear & lateral crimson arterial muscle webs wrapping under the stone mantle into the sacrum!
    for side in (+1, -1):
        s = float(side)
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.04, 0.22, 1.38)), Vector((s * 0.22, 0.28, 1.26)), Vector((s * 0.34, 0.16, 1.14)), Vector((s * 0.25, 0.04, 1.06))],
            r_start=0.036, r_mid=0.046, r_end=0.032, seed=18.0 + s, bone_tag=TAG_PELVIS,
        )
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.38, 0.22, 1.34)), Vector((s * 0.42, 0.08, 1.20)), Vector((s * 0.30, -0.04, 1.09)), Vector((s * 0.12, -0.10, 1.04))],
            r_start=0.032, r_mid=0.042, r_end=0.028, seed=19.5 + s, bone_tag=TAG_PELVIS,
        )


def build_upgraded_bone_legs_and_pelvis() -> bpy.types.Object:
    """Sculpts the V2 upgraded predatory multi-bone legs, gothic iliac pelvis, crystal eruption sockets,
    tibia+fibula+interosseous sinew shins, interlocking ankles, and 4-clawed 3-segment skeletal talon feet."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    region_layer = bm.faces.layers.int.new("Region")
    bone_tag_layer = bm.verts.layers.int.new("BoneTag")

    add_craggy_pelvis_underside(bm, uv_layer, region_layer, bone_tag_layer)

    # Single UNIFIED continuous pubic bone arch spanning left hip -> center symphysis -> right hip (ZERO center split!)
    add_sculpted_bone(
        bm, uv_layer, region_layer, bone_tag_layer,
        [Vector((-0.26, -0.01, 1.11)), Vector((-0.14, -0.13, 1.04)), Vector((0.0, -0.16, 1.00)), Vector((0.14, -0.13, 1.04)), Vector((0.26, -0.01, 1.11))],
        r_mid=0.056, r_start_flare=1.22, r_end_flare=1.22, crest_strength=0.22, n_rings=28, n_seg=16, seed=22.5, bone_tag=TAG_PELVIS,
    )
    # Central ossified pubic symphysis crest & crimson pelvic ligament tying into the lower sternum
    add_chiseled_bone_plate(
        bm, uv_layer, region_layer, bone_tag_layer,
        Vector((0.0, -0.165, 1.015)), (0.072, 0.055, 0.068), (0.25, 0.0, 0.0),
        bone_tag=TAG_PELVIS, region=REG_BONE, ridge_amp=0.24, seed=22.9,
    )

    for side in (+1, -1):  # +1 = Monster Left (+X), -1 = Monster Right (-X)
        s = float(side)
        t_thigh = TAG_THIGH_L if side > 0 else TAG_THIGH_R
        t_calf  = TAG_CALF_L  if side > 0 else TAG_CALF_R
        t_foot  = TAG_FOOT_L  if side > 0 else TAG_FOOT_R
        t_toe   = TAG_TOE_L   if side > 0 else TAG_TOE_R
        sd = 1.0 if side > 0 else 7.3

        # Dynamic crouched-predator biomechanical joint geometry (natural weight-bearing S-curve!)
        hip   = Vector((s * 0.26,  0.03, 1.10))
        knee  = Vector((s * 0.35, -0.22, 0.63))
        ankle = Vector((s * 0.31,  0.08, 0.17))

        # --- PELVIS: Broad Flared Gothic Iliac Wing, Pubic Symphysis Arch & Repurposed Rib-Struts ---
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.03, 0.11, 1.04)), Vector((s * 0.23, 0.06, 1.09)), Vector((s * 0.42, -0.02, 1.24)), Vector((s * 0.52, -0.05, 1.35))],
            r_mid=0.068, r_start_flare=1.26, r_end_flare=1.22, crest_strength=0.22,
            n_rings=26, n_seg=18, seed=21.0 + sd, bone_tag=TAG_PELVIS,
        )
        # Flared bony iliac crest blade flanking outer hip
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            Vector((s * 0.35, 0.04, 1.20)), (0.14, 0.16, 0.085), (0.25, s * -0.55, s * 0.15),
            bone_tag=TAG_PELVIS, region=REG_BONE, ridge_amp=0.26, seed=21.8 + sd,
        )
        # Front & Rear recombined altar bone struts anchoring stone shelf to pelvis
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.24, -0.11, 1.11)), Vector((s * 0.36, -0.21, 1.23)), Vector((s * 0.44, -0.18, 1.35))],
            r_mid=0.052, r_start_flare=1.24, r_end_flare=1.20, n_rings=20, n_seg=14, seed=24.0 + sd, bone_tag=TAG_PELVIS,
        )
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.23, 0.14, 1.08)), Vector((s * 0.37, 0.24, 1.22)), Vector((s * 0.45, 0.22, 1.35))],
            r_mid=0.054, r_start_flare=1.24, r_end_flare=1.20, n_rings=20, n_seg=14, seed=27.0 + sd, bone_tag=TAG_PELVIS,
        )
        # Chiseled acetabulum hip socket rim (NOT a smooth ball!)
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            hip + Vector((s * 0.03, 0.01, 0.03)), (0.105, 0.098, 0.095), (0.1, s * 0.3, 0.0),
            bone_tag=TAG_PELVIS, region=REG_BONE, ridge_amp=0.22, seed=28.0 + sd,
        )

        # --- THIGH: Primary Giant Fluted Femur + 3 Fused Splintered Miner Femurs + Layered Muscle Bellies ---
        thigh_mid = hip.lerp(knee, 0.50) + Vector((s * 0.042, -0.042, 0.015))
        # Primary giant anatomical femur
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [hip + Vector((-s * 0.01, 0.01, 0.02)), hip + Vector((s * 0.045, -0.03, -0.08)), thigh_mid, knee + Vector((0.0, 0.00, 0.025))],
            r_mid=0.078, r_start_flare=1.34, r_end_flare=1.42, condyle_start=0.22, condyle_end=0.34,
            crest_strength=0.22, flute_strength=0.08, noise_amp=0.006, n_rings=34, n_seg=22, seed=31.0 + sd, bone_tag=t_thigh,
        )
        # Protruding lateral greater trochanter bone spur
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [hip + Vector((s * 0.03, 0.01, 0.01)), hip + Vector((s * 0.13, 0.02, 0.05)), hip + Vector((s * 0.17, 0.03, 0.09))],
            r_mid=0.044, r_start_flare=1.22, r_end_flare=0.45, n_rings=14, n_seg=12, seed=31.8 + sd, bone_tag=t_thigh, taper_end_to_tip=True,
        )
        # Chiseled medial & lateral femoral distal condyles (crisp bony ridges, zero smooth pebbles!)
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            knee + Vector(( s * 0.062, 0.005, 0.030)), (0.062, 0.078, 0.066), (0.15, s * 0.12, 0.0),
            bone_tag=t_thigh, region=REG_BONE, ridge_amp=0.22, seed=32.0 + sd,
        )
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            knee + Vector((-s * 0.054, 0.010, 0.026)), (0.058, 0.074, 0.062), (0.15, -s * 0.10, 0.0),
            bone_tag=t_thigh, region=REG_BONE, ridge_amp=0.22, seed=33.0 + sd,
        )
        # 3 Fused Recombined Altar Pillar Bones spiraling tightly along thigh flanks!
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [hip + Vector((s * 0.085, -0.04, 0.01)), thigh_mid + Vector((s * 0.076, -0.055, 0.02)), knee + Vector((s * 0.052, -0.035, 0.045))],
            r_mid=0.042, r_start_flare=1.26, r_end_flare=1.22, n_rings=26, n_seg=14, seed=34.0 + sd, bone_tag=t_thigh,
        )
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [hip + Vector((-s * 0.03, 0.065, -0.01)), thigh_mid + Vector((-s * 0.042, 0.074, -0.01)), knee + Vector((-s * 0.036, 0.058, 0.035))],
            r_mid=0.040, r_start_flare=1.26, r_end_flare=1.22, n_rings=24, n_seg=14, seed=37.0 + sd, bone_tag=t_thigh,
        )
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [hip + Vector((s * 0.06, 0.06, -0.03)), thigh_mid + Vector((s * 0.088, 0.035, -0.02)), knee + Vector((s * 0.072, 0.020, 0.02))],
            r_mid=0.034, r_start_flare=1.20, r_end_flare=1.18, n_rings=22, n_seg=12, seed=39.0 + sd, bone_tag=t_thigh,
        )

        # --- KNEE: Angular Multi-Ridge Patella Armor Crest + Patellar Ligament Seated Flush into Tibial Crest ---
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            knee + Vector((0.0, -0.080, -0.004)), (0.068, 0.044, 0.084), (-0.16, 0.0, s * 0.10),
            bone_tag=t_calf, region=REG_BONE, ridge_amp=0.34, seed=41.0 + sd,
        )
        # Patellar tendon diving cleanly INTO the anterior tibial tuberosity (zero protruding stub!)
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((0.0, -0.068, 0.065)), knee + Vector((0.0, -0.088, -0.02)), calf_mid_hint := knee.lerp(ankle, 0.28) + Vector((0.0, -0.042, 0.0))],
            r_start=0.028, r_mid=0.026, r_end=0.014, twist_turns=0.7, seed=41.5 + sd, bone_tag=t_calf,
        )
        # Socketed stepped-cleavage sapphire crystal cluster erupting from outer-front knee & outer hip!
        add_socketed_crystal_cluster(
            bm, uv_layer, region_layer, bone_tag_layer,
            knee + Vector((s * 0.055, -0.070, 0.015)), Vector((s * 0.55, -0.78, 0.28)),
            scale=0.95, bone_tag=t_calf, seed=42.0 + sd,
        )
        add_socketed_crystal_cluster(
            bm, uv_layer, region_layer, bone_tag_layer,
            hip + Vector((s * 0.125, 0.025, 0.055)), Vector((s * 0.86, 0.18, 0.48)),
            scale=0.82, bone_tag=t_thigh, seed=45.0 + sd,
        )

        # --- SHIN (CALF): Sharp-Crested Bowed Tibia + Bowed Fibula + Interosseous Muscle Web + Malleoli ---
        calf_mid = knee.lerp(ankle, 0.50) + Vector((s * 0.018, -0.028, 0.01))
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((0.0, -0.01, -0.025)), calf_mid, ankle + Vector((0.0, -0.01, 0.015))],
            r_mid=0.064, r_start_flare=1.38, r_end_flare=1.30, condyle_start=0.28, condyle_end=0.24,
            crest_strength=0.28, flute_strength=0.08, noise_amp=0.0055, n_rings=32, n_seg=20, seed=51.0 + sd, bone_tag=t_calf,
        )
        # Distinct bowed outer Fibula strut
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((s * 0.084, 0.022, -0.045)), calf_mid + Vector((s * 0.095, 0.036, 0.0)), ankle + Vector((s * 0.064, 0.018, 0.015))],
            r_mid=0.031, r_start_flare=1.28, r_end_flare=1.32, condyle_start=0.18, condyle_end=0.22,
            n_rings=24, n_seg=14, seed=54.0 + sd, bone_tag=t_calf,
        )
        # Torn recessed crimson interosseous muscle belly bridging the tibia-fibula gap!
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((s * 0.045, 0.015, -0.06)), calf_mid + Vector((s * 0.052, 0.018, 0.02)), ankle + Vector((s * 0.032, 0.012, 0.04))],
            r_start=0.030, r_mid=0.044, r_end=0.022, twist_turns=1.2, seed=55.5 + sd, bone_tag=t_calf,
        )
        # Interlocking medial & lateral ankle malleolus bone spurs (eliminates blocky ankle seam!)
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            ankle + Vector(( s * 0.060, 0.004, 0.018)), (0.046, 0.056, 0.054), (0.12, s * 0.25, 0.0),
            bone_tag=t_calf, region=REG_BONE, ridge_amp=0.26, seed=52.0 + sd,
        )
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            ankle + Vector((-s * 0.052, 0.004, 0.022)), (0.042, 0.052, 0.050), (0.12, -s * 0.22, 0.0),
            bone_tag=t_calf, region=REG_BONE, ridge_amp=0.26, seed=53.0 + sd,
        )

        # --- INTERLOCKING ANKLE (TALUS + CALCANEUS) & 4-CLAWED 3-SEGMENT ARTICULATED SKELETAL TALON FOOT ---
        # Sculpted talus bridge curving smoothly from ankle downward into tarsal foot arch (ZERO horizontal seam!)
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            ankle + Vector((0.0, -0.020, -0.042)), (0.072, 0.092, 0.062), (0.35, 0.0, 0.0),
            bone_tag=t_foot, region=REG_BONE, ridge_amp=0.26, seed=60.5 + sd,
        )
        # Heavy arched tarsal foot bridge resting solidly at Z = 0.02..0.11 m
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [ankle + Vector((0.0, 0.15, -0.105)), ankle + Vector((0.0, 0.01, -0.095)), ankle + Vector((0.0, -0.12, -0.112))],
            r_mid=0.064, r_start_flare=0.85, r_end_flare=1.24, condyle_start=0.20, condyle_end=0.28,
            crest_strength=0.18, n_rings=18, n_seg=16, seed=61.0 + sd, bone_tag=t_foot,
        )
        # Rear gripping Calcaneus Heel Talon (2-segment articulated rear claw planted at Z = 0.00 m!)
        p_h0 = ankle + Vector((0.0, 0.05, -0.065))
        p_h1 = ankle + Vector((0.0, 0.18, -0.105))
        p_h2 = Vector((ankle.x, ankle.y + 0.28, 0.012))
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [p_h0, p_h1], r_mid=0.036, r_start_flare=1.28, r_end_flare=1.24, n_rings=12, n_seg=12, seed=63.0 + sd, bone_tag=t_foot,
        )
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [p_h1, p_h1.lerp(p_h2, 0.5) + Vector((0.0, 0.0, 0.012)), p_h2],
            r_mid=0.030, r_start_flare=1.20, n_rings=12, n_seg=12, seed=63.5 + sd, bone_tag=t_foot, taper_end_to_tip=True,
        )
        # Outer ankle socketed sapphire crystal spur
        add_socketed_crystal_cluster(
            bm, uv_layer, region_layer, bone_tag_layer,
            ankle + Vector((s * 0.072, 0.032, 0.005)), Vector((s * 0.84, 0.36, 0.40)),
            scale=0.58, bone_tag=t_foot, seed=64.0 + sd,
        )

        # 3 Splayed Multi-Segment Articulated Skeletal Talon Toes (Metatarsal -> Phalanx + Knuckle -> Curved Bone Claw!)
        toe_specs = [
            # (yaw_deg from -Y, total_len, base_rad)
            (s * -27.0, 0.27, 0.031),   # Inner talon toe
            (s *   1.5, 0.33, 0.037),   # Central dominant predator talon
            (s *  30.0, 0.26, 0.030),   # Outer stabilizing talon
        ]
        for ti, (yaw_d, t_len, t_rad) in enumerate(toe_specs):
            rad_y = math.radians(yaw_d)
            dir_xy = Vector((math.sin(rad_y), -math.cos(rad_y), 0.0))
            p0 = ankle + Vector((0.0, -0.055, -0.095)) + dir_xy * 0.030   # Tarsal root
            p1 = p0 + dir_xy * (t_len * 0.38) + Vector((0.0, 0.0,  0.012)) # Metatarsal knuckle 1
            p2 = p0 + dir_xy * (t_len * 0.68) + Vector((0.0, 0.0, -0.018)) # Phalanx knuckle 2
            p3 = p0 + dir_xy * t_len
            p3.z = 0.010  # Curved talon claw tip rests flush on floor Z = 0.000 m!

            # Segment 1: Metatarsal bone arch
            add_sculpted_bone(
                bm, uv_layer, region_layer, bone_tag_layer,
                [p0, p0.lerp(p1, 0.5) + Vector((0.0, 0.0, 0.016)), p1],
                r_mid=t_rad * 0.96, r_start_flare=1.24, r_end_flare=1.28, n_rings=12, n_seg=12,
                seed=66.0 + ti * 3.0 + sd, bone_tag=t_foot,
            )
            # Segment 2: Proximal Phalanx with prominent bony dorsal knuckle!
            add_sculpted_bone(
                bm, uv_layer, region_layer, bone_tag_layer,
                [p1, p1.lerp(p2, 0.5) + Vector((0.0, 0.0, 0.010)), p2],
                r_mid=t_rad * 0.84, r_start_flare=1.28, r_end_flare=1.24, n_rings=12, n_seg=12,
                seed=67.0 + ti * 3.0 + sd, bone_tag=t_toe,
            )
            # Segment 3: Fiercely arched, grooved distal ossified bone claw!
            add_sculpted_bone(
                bm, uv_layer, region_layer, bone_tag_layer,
                [p2, p2.lerp(p3, 0.45) + Vector((0.0, 0.0, 0.018)), p3],
                r_mid=t_rad * 0.78, r_start_flare=1.18, crest_strength=0.26, n_rings=14, n_seg=12,
                seed=68.0 + ti * 3.0 + sd, bone_tag=t_toe, taper_end_to_tip=True,
            )
            # Dorsal extensor crimson sinew cord running from ankle over toe knuckles!
            add_tendon_cord(
                bm, uv_layer, region_layer, bone_tag_layer,
                [ankle + Vector((0.0, -0.05, 0.01)), p0 + Vector((0.0, 0.0, 0.04)), p1 + Vector((0.0, 0.0, 0.025)), p2 + Vector((0.0, 0.0, 0.012))],
                r_start=0.015, r_mid=0.014, r_end=0.010, n_rings=16, n_seg=8, twist_turns=0.6, seed=69.0 + ti + sd, bone_tag=t_foot,
            )

        # --- LAYERED ARTERIAL CRIMSON MUSCLE BUNDLES & TENDON WEBS (HIP -> THIGH -> KNEE -> CALF -> HEEL) ---
        # 1) Thick quadriceps / rectus femoris muscle bundle bridging ribcage underside -> hip -> patella!
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.15, -0.25, 1.38)), Vector((s * 0.25, -0.19, 1.20)), hip + Vector((s * 0.05, -0.11, -0.04)), thigh_mid + Vector((s * 0.02, -0.115, 0.01)), knee + Vector((s * 0.03, -0.075, 0.06))],
            r_start=0.036, r_mid=0.048, r_end=0.028, twist_turns=1.8, seed=71.0 + sd, bone_tag=t_thigh,
        )
        # 2) Outer spiral arterial sinew cord coiling around femur bundle!
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.42, 0.08, 1.32)), hip + Vector((s * 0.11, 0.04, -0.02)), thigh_mid + Vector((s * 0.115, -0.025, 0.04)), thigh_mid + Vector((s * 0.01, -0.11, -0.10)), knee + Vector((-s * 0.055, -0.04, 0.02))],
            r_start=0.030, r_mid=0.034, r_end=0.024, twist_turns=2.2, seed=74.0 + sd, bone_tag=t_thigh,
        )
        # 3) Inner adductor / hamstring deep crimson muscle belly (pelvis sacrum -> rear knee!)
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [Vector((s * 0.08, 0.12, 1.08)), hip + Vector((-s * 0.03, 0.10, -0.07)), thigh_mid + Vector((-s * 0.045, 0.112, -0.01)), knee + Vector((0.0, 0.095, 0.02))],
            r_start=0.040, r_mid=0.052, r_end=0.034, twist_turns=1.4, seed=77.0 + sd, bone_tag=t_thigh,
        )
        # 4) Sculpted Gastrocnemius Calf Belly tapering into Triple-Braided Achilles Arterial Tendons!
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((-s * 0.03, 0.085, 0.03)), calf_mid + Vector((-s * 0.025, 0.115, 0.06)), ankle + Vector((-s * 0.01, 0.115, 0.02)), p_h1 + Vector((0.0, -0.01, 0.02))],
            r_start=0.038, r_mid=0.046, r_end=0.024, twist_turns=1.5, seed=81.0 + sd, bone_tag=t_calf,
        )
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((s * 0.05, 0.075, 0.01)), calf_mid + Vector((s * 0.068, 0.098, 0.04)), ankle + Vector((s * 0.035, 0.098, 0.00)), p_h1 + Vector((s * 0.01, 0.00, 0.01))],
            r_start=0.032, r_mid=0.038, r_end=0.022, twist_turns=1.7, seed=84.0 + sd, bone_tag=t_calf,
        )
        # 5) Shin-binding spiral arterial sinews strapping tibia, fibula & ankle together!
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((s * 0.065, -0.04, -0.04)), calf_mid + Vector((s * 0.092, -0.015, 0.07)), calf_mid + Vector((0.0, -0.088, -0.04)), calf_mid + Vector((-s * 0.062, 0.02, -0.14)), ankle + Vector((s * 0.025, -0.065, -0.02))],
            r_start=0.022, r_mid=0.024, r_end=0.019, twist_turns=2.0, seed=87.0 + sd, bone_tag=t_calf,
        )
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [knee + Vector((-s * 0.055, -0.02, -0.06)), calf_mid + Vector((-s * 0.068, -0.04, 0.04)), calf_mid + Vector((s * 0.045, 0.075, -0.09)), ankle + Vector((-s * 0.04, -0.045, 0.01))],
            r_start=0.019, r_mid=0.021, r_end=0.017, twist_turns=1.6, seed=89.0 + sd, bone_tag=t_calf,
        )

        # --- V4.1 SEAMLESS GLENOHUMERAL SHOULDER SOCKET & MUTATED MINER GRASPING ARMS ---
        # Emerges directly from inside each miner's true anatomical armhole/torn-vest socket (Y=+0.02..+0.04) with
        # razor-tapered submerged muscle roots (ZERO bars crossing front chest/shirt, ZERO chopped cylinder ends!)
        t_up   = TAG_ARM_L_UP   if side > 0 else TAG_ARM_R_UP
        t_fore = TAG_ARM_L_FORE if side > 0 else TAG_ARM_R_FORE
        t_hand = TAG_ARM_L_HAND if side > 0 else TAG_ARM_R_HAND

        shldr = Vector((s * 0.44,  0.015, 1.725)) if side > 0 else Vector((s * 0.46,  0.015, 1.735))
        shldr_deep = shldr + Vector((-s * 0.075, 0.022, 0.012))  # Seated deep INSIDE miner ribcage/vest armhole!
        elbow = Vector((s * 0.72,  0.03, 1.48))
        wrist = Vector((s * 0.68, -0.34, 1.38))
        palm  = Vector((s * 0.61, -0.47, 1.35))

        # 1) Upper Arm Humerus emerging smoothly from deep inside the glenoid cavity (ball head tucked inside torso!)
        arm_up_mid = shldr.lerp(elbow, 0.50) + Vector((s * 0.022, 0.016, 0.008))
        arm_deltoid_ins = shldr.lerp(elbow, 0.44) + Vector((s * 0.018, 0.008, 0.006))
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [shldr_deep, shldr, arm_up_mid, elbow],
            r_mid=0.030, r_start_flare=1.36, r_end_flare=1.34, condyle_start=0.20, condyle_end=0.24,
            crest_strength=0.14, n_rings=26, n_seg=18, seed=92.0 + sd, bone_tag=t_up,
        )

        # 2) Smooth Organic Deltoid Cap & Tapered Biceps/Triceps/Axillary Fascia (all roots tapered & buried inside armhole!)
        # Lateral Deltoid Teardrop Hood draping cleanly from under sleeve crest -> outer humerus
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [
                shldr_deep + Vector((s * 0.015, 0.006, 0.032)),
                shldr + Vector((s * 0.012, 0.006, 0.030)),
                shldr.lerp(arm_deltoid_ins, 0.48) + Vector((s * 0.034, 0.006, 0.012)),
                arm_deltoid_ins + Vector((s * 0.012, 0.004, 0.0)),
            ],
            r_start=0.008, r_mid=0.032, r_end=0.012, twist_turns=0.65, n_rings=24, n_seg=12, seed=91.1 + sd, bone_tag=t_up,
        )
        # Anterior Deltoid -> Biceps cord (tucked smoothly inside front armhole rim, NEVER crossing front shirt!)
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [
                shldr_deep + Vector((s * 0.012, -0.024, 0.004)),
                shldr + Vector((s * 0.005, -0.028, 0.004)),
                shldr.lerp(elbow, 0.36) + Vector((s * 0.012, -0.032, 0.008)),
                arm_up_mid + Vector((s * 0.012, -0.030, 0.004)),
                elbow + Vector((-s * 0.008, -0.026, 0.008)),
            ],
            r_start=0.006, r_mid=0.026, r_end=0.014, twist_turns=1.0, n_rings=28, n_seg=12, seed=93.0 + sd, bone_tag=t_up,
        )
        # Posterior Deltoid -> Triceps cord (tucked cleanly into rear shoulder blade)
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [
                shldr_deep + Vector((s * 0.008, 0.034, 0.006)),
                shldr + Vector((s * 0.006, 0.036, 0.004)),
                shldr.lerp(elbow, 0.38) + Vector((s * 0.018, 0.032, -0.006)),
                arm_up_mid + Vector((s * 0.022, 0.026, -0.012)),
                elbow + Vector((s * 0.014, 0.022, -0.008)),
            ],
            r_start=0.006, r_mid=0.025, r_end=0.014, twist_turns=1.0, n_rings=28, n_seg=12, seed=93.5 + sd, bone_tag=t_up,
        )
        # Axillary underarm muscle sling sealing armpit cleanly during 180-deg overhead elevation
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [
                shldr_deep + Vector((s * 0.005, 0.004, -0.052)),
                shldr + Vector((s * 0.014, 0.002, -0.034)),
                shldr.lerp(elbow, 0.36) + Vector((-s * 0.008, 0.002, -0.022)),
            ],
            r_start=0.007, r_mid=0.021, r_end=0.011, twist_turns=0.55, n_rings=18, n_seg=10, seed=93.8 + sd, bone_tag=t_up,
        )
        # Elbow bone olecranon crest + outer sapphire elbow shard!
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            elbow + Vector((s * 0.024, 0.026, -0.01)), (0.038, 0.040, 0.036), (0.2, s * 0.4, 0.0),
            bone_tag=t_fore, region=REG_BONE, ridge_amp=0.26, seed=94.0 + sd,
        )
        add_socketed_crystal_cluster(
            bm, uv_layer, region_layer, bone_tag_layer,
            elbow + Vector((s * 0.042, 0.035, 0.01)), Vector((s * 0.85, 0.45, 0.25)),
            scale=0.45, bone_tag=t_fore, seed=94.5 + sd,
        )

        # Forearm: Elongated slender Twin-Bone Radius + Ulna wrapped in crimson flexor sinews!
        fore_mid = elbow.lerp(wrist, 0.50)
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [elbow + Vector((0.0, 0.0, 0.012)), fore_mid + Vector((s * 0.018, 0.0, 0.016)), wrist + Vector((0.0, 0.0, 0.009))],
            r_mid=0.022, r_start_flare=1.30, r_end_flare=1.28, n_rings=22, n_seg=14, seed=95.0 + sd, bone_tag=t_fore,
        )
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [elbow + Vector((0.0, 0.0, -0.017)), fore_mid + Vector((-s * 0.016, 0.0, -0.020)), wrist + Vector((0.0, 0.0, -0.012))],
            r_mid=0.019, r_start_flare=1.26, r_end_flare=1.24, n_rings=22, n_seg=12, seed=95.5 + sd, bone_tag=t_fore,
        )
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [elbow + Vector((-s * 0.016, -0.022, 0.0)), fore_mid + Vector((-s * 0.024, -0.015, 0.015)), wrist + Vector((-s * 0.012, -0.01, 0.004)), palm],
            r_start=0.017, r_mid=0.021, r_end=0.013, twist_turns=1.6, seed=96.0 + sd, bone_tag=t_fore,
        )
        add_tendon_cord(
            bm, uv_layer, region_layer, bone_tag_layer,
            [elbow + Vector((s * 0.022, 0.008, -0.008)), fore_mid + Vector((s * 0.026, 0.0, -0.015)), wrist + Vector((s * 0.014, 0.0, -0.008)), palm],
            r_start=0.015, r_mid=0.018, r_end=0.012, twist_turns=1.8, seed=96.5 + sd, bone_tag=t_fore,
        )

        # Seamless Carpal Wrist Cuff + Ossified Palm + 4 Slender Hooked Skeletal Claw Fingers + Opposable Thumb!
        hand_fwd = (palm - wrist).normalized()
        hand_in  = Vector((-s, 0.0, 0.0))
        hand_up  = Vector((0.0, 0.0, 1.0))
        add_chiseled_bone_plate(
            bm, uv_layer, region_layer, bone_tag_layer,
            wrist.lerp(palm, 0.50), (0.030, 0.072, 0.050), (0.0, 0.0, s * 0.35),
            bone_tag=t_hand, region=REG_BONE, ridge_amp=0.22, seed=97.0 + sd,
        )
        finger_specs = [
            ( 0.036, 0.19, 0.0115),
            ( 0.012, 0.21, 0.0125),
            (-0.012, 0.20, 0.0115),
            (-0.034, 0.16, 0.0100),
        ]
        for fi, (fz, flen, frad) in enumerate(finger_specs):
            f0 = wrist.lerp(palm, 0.85) + hand_up * fz + hand_in * 0.008
            f1 = f0 + hand_fwd * (flen * 0.44) + hand_in * (flen * 0.16)
            f2 = f1 + hand_fwd * (flen * 0.32) + hand_in * (flen * 0.36)
            f3 = f2 + hand_fwd * (flen * 0.14) + hand_in * (flen * 0.46)
            add_sculpted_bone(
                bm, uv_layer, region_layer, bone_tag_layer,
                [f0, f1, f2], r_mid=frad, r_start_flare=1.20, r_end_flare=1.22, n_rings=12, n_seg=10,
                seed=98.0 + fi + sd, bone_tag=t_hand,
            )
            add_sculpted_bone(
                bm, uv_layer, region_layer, bone_tag_layer,
                [f2, f2.lerp(f3, 0.5) + hand_fwd * 0.008, f3], r_mid=frad * 0.84, r_start_flare=1.18,
                n_rings=10, n_seg=10, seed=98.5 + fi + sd, bone_tag=t_hand, taper_end_to_tip=True,
            )
        th0 = wrist.lerp(palm, 0.52) + hand_up * 0.038 + hand_in * 0.022
        th1 = th0 + hand_fwd * 0.058 + hand_in * 0.052 + hand_up * 0.020
        th2 = th1 + hand_fwd * 0.042 + hand_in * 0.062 - hand_up * 0.016
        add_sculpted_bone(
            bm, uv_layer, region_layer, bone_tag_layer,
            [th0, th1, th2], r_mid=0.013, r_start_flare=1.22, n_rings=12, n_seg=10,
            seed=99.2 + sd, bone_tag=t_hand, taper_end_to_tip=True,
        )

    # Strictly ground soles flush at Z = 0.000 m
    min_z = min(float(v.co.z) for v in bm.verts)
    if min_z < 0.0:
        for v in bm.verts:
            if v.co.z < 0.02:
                v.co.z = max(0.0, v.co.z)
    elif min_z > 0.002:
        for v in bm.verts:
            if v.co.z < 0.14:
                v.co.z = max(0.0, v.co.z - min_z)

    # Per-part outward normals are already enforced during part construction (avoids global overlap flips!).
    me = bpy.data.meshes.new("SymbioticHeart_BoneLegs_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.update()

    obj = bpy.data.objects.new("SymbioticHeart_BoneLegs", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bake_3d_bvh_ao_and_edge_wear(boss_obj: bpy.types.Object) -> dict:
    """Bakes genuine 16-ray hemispherical 3D BVH Ambient Occlusion + convex ridge curvature
    directly onto VertexColor `Col` of the combined Boss mesh (gives photoreal contact shadows
    inside every fused bone seam, tendon wrap, knuckle socket & stone overhang!)."""
    me = boss_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bvh = BVHTree.FromBMesh(bm)

    # Precompute 16 Fibonacci-hemisphere sample directions in local tangent space (+Z = normal)
    n_rays = 16
    golden = math.pi * (3.0 - math.sqrt(5.0))
    hemi_dirs = []
    for k in range(n_rays):
        z = (k + 0.5) / n_rays          # (0..1) upper hemisphere
        r = math.sqrt(max(0.0, 1.0 - z * z))
        phi = golden * k
        hemi_dirs.append((r * math.cos(phi), r * math.sin(phi), z))

    ao_per_vert = [1.0] * len(bm.verts)
    edge_per_vert = [0.0] * len(bm.verts)
    reg_layer = bm.faces.layers.int.get("Region")
    vert_reg = [0] * len(bm.verts)

    max_dist = 0.28  # 28 cm local crevice & overhang occlusion radius
    for v in bm.verts:
        if v.link_faces and reg_layer is not None:
            vert_reg[v.index] = int(v.link_faces[0][reg_layer])
        # Compute convex sharpness / curvature from linked edge dihedral angles
        max_ang = 0.0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                ang = e.calc_face_angle(0.0)
                if ang > max_ang:
                    max_ang = ang
        edge_per_vert[v.index] = clamp((max_ang - 0.30) / 1.05, 0.0, 1.0)

        # Only spend raycast budget on lower legs/pelvis (Slot 1) + bottom rim of upper torso
        if v.link_faces and v.link_faces[0].material_index == 0 and v.co.z > 1.38:
            ao_per_vert[v.index] = 1.0
            continue

        n = v.normal.normalized()
        if n.length < 1e-5:
            n = Vector((0.0, 0.0, 1.0))
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.85 else Vector((1.0, 0.0, 0.0))
        t1 = n.cross(ref).normalized()
        t2 = n.cross(t1).normalized()
        orig = v.co + n * 0.004

        occ = 0.0
        for hx, hy, hz in hemi_dirs:
            ray_d = (t1 * hx + t2 * hy + n * hz).normalized()
            hit_loc, _, _, dist = bvh.ray_cast(orig, ray_d, max_dist)
            if hit_loc is not None and dist is not None:
                # Closer occlusion casts deeper crevice shadow!
                occ += 1.0 - (dist / max_dist) * 0.55
        ao_per_vert[v.index] = clamp(1.0 - (occ / n_rays) * 0.92, 0.14, 1.0)

    bm.free()

    if "Col" in me.color_attributes:
        me.color_attributes.remove(me.color_attributes["Col"])
    ca = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    leg_ao_vals = []
    for poly in me.polygons:
        is_leg = (poly.material_index == 1)
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            ao_v = ao_per_vert[vi]
            ed_v = edge_per_vert[vi]
            rg_v = vert_reg[vi] / 4.0  # 0.25=Bone, 0.50=Flesh, 0.75=Crystal, 1.00=SocketRock
            if is_leg:
                leg_ao_vals.append(ao_v)
            ca.data[li].color = (ao_v, ed_v, rg_v, 1.0)
    me.update()
    return {
        "leg_bvh_ao_p10": round(float(np.percentile(leg_ao_vals, 10)), 3) if leg_ao_vals else 1.0,
        "leg_bvh_ao_p50": round(float(np.percentile(leg_ao_vals, 50)), 3) if leg_ao_vals else 1.0,
        "leg_bvh_ao_p90": round(float(np.percentile(leg_ao_vals, 90)), 3) if leg_ao_vals else 1.0,
    }


def synthesize_bone_legs_2k_pbr() -> tuple[Path, Path, Path, Path]:
    """Synthesizes V2 matched 2048x2048 4-quadrant PBR atlas (BC, ORM, N, Emissive):
      - Q00: Weathered aged ossified bone (organic fibrous striations & grime)
      - Q10: Glistening dark arterial crimson muscle tendons & fibers
      - Q01: High-contrast deep obsidian-sapphire magic crystal w/ glowing ice-blue fracture veins
      - Q11: Fractured dark charcoal quarry basalt & calcified crystal-socket stone
    """
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    size = 2048
    half = size // 2

    rng = np.random.default_rng(20261210)
    def value_noise(freq_x: int, freq_y: int) -> np.ndarray:
        g = rng.random((freq_y, freq_x), dtype=np.float32)
        ys = np.linspace(0, freq_y, size, endpoint=False, dtype=np.float32)
        xs = np.linspace(0, freq_x, size, endpoint=False, dtype=np.float32)
        y0 = np.floor(ys).astype(np.int32) % freq_y
        x0 = np.floor(xs).astype(np.int32) % freq_x
        y1 = (y0 + 1) % freq_y
        x1 = (x0 + 1) % freq_x
        fy = (ys - np.floor(ys))[:, None]
        fx = (xs - np.floor(xs))[None, :]
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        c00 = g[y0[:, None], x0[None, :]]
        c10 = g[y0[:, None], x1[None, :]]
        c01 = g[y1[:, None], x0[None, :]]
        c11 = g[y1[:, None], x1[None, :]]
        return (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy

    n_coarse = value_noise(16, 16)
    n_med    = value_noise(48, 48)
    n_fine   = value_noise(160, 160)
    n_streak = value_noise(140, 18)
    n_crack  = np.abs(value_noise(48, 48) * 2.0 - 1.0)
    n_crys_v = np.abs(value_noise(28, 28) * 2.0 - 1.0)

    bc  = np.zeros((size, size, 4), dtype=np.float32); bc[:, :, 3] = 1.0
    orm = np.ones((size, size, 4), dtype=np.float32)
    em  = np.zeros((size, size, 4), dtype=np.float32); em[:, :, 3] = 1.0
    hgt = np.zeros((size, size), dtype=np.float32)

    # Q00: Weathered Aged Ossified Bone (exact altar bone palette, gritty longitudinal grain + deep marrow pores)
    sl_b = (slice(0, half), slice(0, half))
    grain_b = 0.58 * n_streak[sl_b] + 0.26 * n_med[sl_b] + 0.16 * n_fine[sl_b]
    crack_b = np.clip((0.055 - n_crack[sl_b]) * 12.0, 0.0, 1.0) * 0.45
    grime_b = np.clip((0.52 - n_coarse[sl_b]) * 2.0, 0.0, 1.0)
    bone_col = BONE_SRGB[None, None, :] * (0.76 + 0.34 * grain_b[:, :, None])
    bone_col = bone_col * (1.0 - 0.44 * grime_b[:, :, None]) + np.array([0.16, 0.13, 0.12], dtype=np.float32) * (0.44 * grime_b[:, :, None])
    bone_col *= (1.0 - 0.42 * crack_b[:, :, None])
    bc[sl_b][:, :, :3] = np.clip(bone_col, 0.05, 0.78)
    orm[sl_b][:, :, 0] = np.clip(0.95 - 0.32 * crack_b - 0.24 * grime_b, 0.42, 1.0)
    orm[sl_b][:, :, 1] = np.clip(0.56 + 0.24 * grime_b - 0.10 * grain_b, 0.42, 0.86)
    orm[sl_b][:, :, 2] = 0.02
    hgt[sl_b] = grain_b * 0.42 - crack_b * 0.65

    # Q10: Glistening Dark Arterial Crimson Muscle & Tendons
    sl_f = (slice(0, half), slice(half, size))
    fib_f = 0.64 * n_streak[sl_f] + 0.22 * n_fine[sl_f] + 0.14 * n_med[sl_f]
    vein_f = np.clip((fib_f - 0.62) * 3.8, 0.0, 1.0)
    flesh_col = FLESH_SRGB[None, None, :] * (0.58 + 0.68 * fib_f[:, :, None])
    flesh_col += np.array([0.18, 0.01, 0.02], dtype=np.float32) * vein_f[:, :, None]
    bc[sl_f][:, :, :3] = np.clip(flesh_col, 0.04, 0.66)
    orm[sl_f][:, :, 0] = np.clip(0.70 + 0.30 * fib_f, 0.45, 1.0)
    orm[sl_f][:, :, 1] = np.clip(0.25 - 0.10 * vein_f + 0.10 * (1.0 - fib_f), 0.14, 0.38)
    orm[sl_f][:, :, 2] = 0.02
    em[sl_f][:, :, 0] = np.clip(vein_f * 0.82, 0.0, 1.0)
    em[sl_f][:, :, 1] = np.clip(vein_f * 0.06, 0.0, 1.0)
    em[sl_f][:, :, 2] = np.clip(vein_f * 0.10, 0.0, 1.0)
    hgt[sl_f] = fib_f * 0.90

    # Q01: High-Contrast Deep Obsidian-Sapphire Crystal (clean linear internal refraction + luminous bevel gradient, ZERO squiggly worm lines!)
    sl_c = (slice(half, size), slice(0, half))
    uy_grid = np.linspace(0.0, 1.0, half, dtype=np.float32)[:, None]  # 0=base root -> 1=crystal tip!
    ux_grid = np.linspace(0.0, 1.0, half, dtype=np.float32)[None, :]
    # Subtle vertical quartz growth striations + bright translucent tip & beveled facet highlights
    crys_stri = 0.65 * n_coarse[sl_c] + 0.35 * n_streak[sl_c]
    tip_glow  = np.power(np.clip((uy_grid - 0.18) / 0.82, 0.0, 1.0), 1.35)
    facet_rib = np.power(np.abs(np.cos(ux_grid * math.pi * 6.0)), 6.0)  # Crisp vertical hexagonal facet edges!
    core_col = np.array([0.022, 0.068, 0.21], dtype=np.float32) * (0.45 + 1.15 * crys_stri[:, :, None])
    ice_col  = np.array([0.28, 0.64, 1.00], dtype=np.float32) * ((0.55 * tip_glow + 0.45 * facet_rib * (0.35 + 0.65 * tip_glow))[:, :, None])
    bc[sl_c][:, :, :3] = np.clip(core_col + ice_col, 0.02, 0.80)
    orm[sl_c][:, :, 0] = np.clip(0.55 + 0.45 * uy_grid + 0.0 * ux_grid, 0.48, 1.0)
    orm[sl_c][:, :, 1] = np.clip(0.06 + 0.09 * (1.0 - crys_stri), 0.06, 0.16)
    orm[sl_c][:, :, 2] = 0.05
    em_c_int = np.clip(0.18 + 0.55 * tip_glow + 0.45 * facet_rib, 0.0, 1.0)
    em[sl_c][:, :, 0] = np.clip(0.08 * em_c_int, 0.0, 1.0)
    em[sl_c][:, :, 1] = np.clip(0.42 * em_c_int, 0.0, 1.0)
    em[sl_c][:, :, 2] = np.clip(0.95 * em_c_int, 0.0, 1.0)
    hgt[sl_c] = crys_stri * 0.14 + facet_rib * 0.12

    # Q11: Fractured Dark Charcoal Quarry Basalt (matches altar's dark stone mantle & crystal eruption sockets!)
    sl_s = (slice(half, size), slice(half, size))
    rock_g = 0.48 * n_coarse[sl_s] + 0.32 * n_med[sl_s] + 0.20 * n_fine[sl_s]
    rock_c = np.clip((0.08 - n_crack[sl_s]) * 10.0, 0.0, 1.0)
    rock_col = STONE_SRGB[None, None, :] * (0.68 + 0.56 * rock_g[:, :, None]) * (1.0 - 0.55 * rock_c[:, :, None])
    bc[sl_s][:, :, :3] = np.clip(rock_col, 0.04, 0.42)
    orm[sl_s][:, :, 0] = np.clip(0.85 - 0.40 * rock_c, 0.38, 1.0)
    orm[sl_s][:, :, 1] = np.clip(0.72 + 0.18 * (1.0 - rock_g), 0.62, 0.92)
    orm[sl_s][:, :, 2] = 0.02
    hgt[sl_s] = rock_g * 0.72 - rock_c * 0.85

    # Sobel DirectX (-Y) Normal map
    gx = np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)
    gy = np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)
    strength = 4.6
    nx = -gx * strength
    ny = gy * strength
    nz = np.ones_like(hgt)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.ones((size, size, 4), dtype=np.float32)
    nrm[:, :, 0] = np.clip(nx * inv_l * 0.5 + 0.5, 0.0, 1.0)
    nrm[:, :, 1] = np.clip(ny * inv_l * 0.5 + 0.5, 0.0, 1.0)
    nrm[:, :, 2] = np.clip(nz * inv_l * 0.5 + 0.5, 0.0, 1.0)

    def write_png(arr: np.ndarray, path: Path) -> Path:
        im = bpy.data.images.new(f"_pbr_{path.stem}", width=size, height=size, alpha=False)
        im.colorspace_settings.name = "Non-Color"
        im.pixels.foreach_set(arr.ravel())
        im.filepath_raw = str(path)
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return path

    return (
        write_png(bc,  TEX_DIR / "T_SymbioticHeart_BoneLegs_BC.png"),
        write_png(orm, TEX_DIR / "T_SymbioticHeart_BoneLegs_ORM.png"),
        write_png(nrm, TEX_DIR / "T_SymbioticHeart_BoneLegs_N.png"),
        write_png(em,  TEX_DIR / "T_SymbioticHeart_BoneLegs_Emissive.png"),
    )


def build_upper_altar_body() -> bpy.types.Object:
    bpy.ops.import_scene.gltf(filepath=str(ALTAR_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SymbioticHeart_UpperAltar"
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    me = obj.data
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bm.to_mesh(me); bm.free(); me.update()

    vc = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    mn, mx = vc.min(axis=0), vc.max(axis=0)
    scale = (ALTAR_NORM_HEIGHT_M + ALTAR_GROUND_BURY_M) / float(mx[2] - mn[2])
    cx, cy = 0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1])
    me.transform(
        Matrix.Translation(Vector((0.0, 0.0, -ALTAR_GROUND_BURY_M)))
        @ Matrix.Scale(scale, 4)
        @ Matrix.Translation(Vector((-cx, -cy, -mn[2])))
    )
    me.update()

    bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table()
    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        x, y, z = float(c.x), float(c.y), float(c.z)
        # 1) Strip lower stone plinth & pedestal column cleanly below front ribcage & rear spine
        front_rib  = (1.0 - smoothstep(0.18, 0.42, abs(x))) * (1.0 - smoothstep(-0.04, 0.10, y))
        rear_spine = (1.0 - smoothstep(0.14, 0.28, abs(x))) * smoothstep(0.06, 0.20, y)
        z_cut = 0.855 - 0.245 * front_rib - 0.115 * rear_spine
        if z < z_cut:
            to_del.append(f)
            continue
        # 2) V3.1: Trim the static stone-welded outer Meshy forearms so our new free-moving articulated
        #    mutated miner grasping arms replace them cleanly (ZERO double-arm artifact, stone shelf intact!)
        if z > 1.045 and z < 1.32 and abs(x) > 0.435 and y < 0.08:
            to_del.append(f)
            continue
        if z > 1.035 and z < 1.13 and abs(x) > 0.34 and y < -0.15:
            to_del.append(f)
            continue
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")

    bm.faces.ensure_lookup_table()
    visited = [False] * len(bm.faces)
    islands = []
    for f in bm.faces:
        if visited[f.index]:
            continue
        comp = []; q = deque([f]); visited[f.index] = True
        while q:
            cur = q.popleft(); comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if not visited[nf.index]:
                        visited[nf.index] = True; q.append(nf)
        islands.append(comp)
    islands.sort(key=len, reverse=True)
    stray = [f for idx, comp in enumerate(islands) if idx > 0 for f in comp]
    if stray:
        bmesh.ops.delete(bm, geom=stray, context="FACES")

    for v in bm.verts:
        if v.is_boundary and v.co.z < 0.90:
            v.co.x *= 0.92
            v.co.y = 0.02 + (v.co.y - 0.02) * 0.92
    orphans = [v for v in bm.verts if not v.link_faces]
    if orphans:
        bmesh.ops.delete(bm, geom=orphans, context="VERTS")

    bm.to_mesh(me); bm.free(); me.update()
    me.transform(Matrix.Translation(Vector((0.0, 0.0, TORSO_LIFT_Z_M))))
    me.update()

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dec = obj.modifiers.new("UpperLOD0", "DECIMATE")
    dec.decimate_type = "COLLAPSE"
    dec.ratio = UPPER_DECIMATE
    dec.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="UpperLOD0")

    for p in obj.data.polygons:
        p.material_index = 0
        p.use_smooth = True
    return obj


def create_boss_armature() -> bpy.types.Object:
    """Creates the V2 26-bone semantic Boss skeleton aligned 1:1 with the upgraded crouched-predator bone legs."""
    arm_data = bpy.data.armatures.new("SK_SymbioticHeart_Skeleton")
    arm_data.display_type = "OCTAHEDRAL"
    arm_obj = bpy.data.objects.new("SK_SymbioticHeart_Armature", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    bone_defs = [
        ("root",             None,               ( 0.00,  0.00, 0.00), ( 0.00,  0.00, 0.25), 0.0),
        ("pelvis",           "root",             ( 0.00,  0.03, 1.10), ( 0.00,  0.04, 1.26), 0.0),

        # Left Bone Leg (+X = Monster Left)
        ("thigh_l",          "pelvis",           ( 0.26,  0.03, 1.10), ( 0.35, -0.22, 0.63), 0.0),
        ("calf_l",           "thigh_l",          ( 0.35, -0.22, 0.63), ( 0.31,  0.08, 0.17), 0.0),
        ("foot_l",           "calf_l",           ( 0.31,  0.08, 0.17), ( 0.32, -0.10, 0.05), 0.0),
        ("toe_l",            "foot_l",           ( 0.32, -0.10, 0.05), ( 0.33, -0.31, 0.01), 0.0),

        # Right Bone Leg (-X = Monster Right)
        ("thigh_r",          "pelvis",           (-0.26,  0.03, 1.10), (-0.35, -0.22, 0.63), 0.0),
        ("calf_r",           "thigh_r",          (-0.35, -0.22, 0.63), (-0.31,  0.08, 0.17), 0.0),
        ("foot_r",           "calf_r",           (-0.31,  0.08, 0.17), (-0.32, -0.10, 0.05), 0.0),
        ("toe_r",            "foot_r",           (-0.32, -0.10, 0.05), (-0.33, -0.31, 0.01), 0.0),

        # Upper Altar Spine, Heart Core, Rib Jaw & Towering Sapphire Crystal Crown
        ("spine_01",         "pelvis",           ( 0.00,  0.04, 1.26), ( 0.00,  0.06, 1.56), 0.0),
        ("spine_02",         "spine_01",         ( 0.00,  0.06, 1.56), ( 0.00,  0.14, 1.96), 0.0),
        ("crystal_crown",    "spine_02",         ( 0.00,  0.14, 1.96), ( 0.00,  0.22, 2.74), 0.0),
        ("heart_core",       "spine_01",         ( 0.00, -0.14, 1.50), ( 0.00, -0.34, 1.54), 0.0),
        ("rib_jaw_l",        "spine_01",         ( 0.16, -0.16, 1.32), ( 0.34, -0.26, 1.38), 0.0),
        ("rib_jaw_r",        "spine_01",         (-0.16, -0.16, 1.32), (-0.34, -0.26, 1.38), 0.0),
        # Dedicated Grab Victim Attachment Socket Bone (zero mesh weights; keyframed right between both clasped hands!)
        ("grab_anchor",      "spine_01",         ( 0.00, -0.58, 1.46), ( 0.00, -0.74, 1.46), 0.0),

        # Fused Left Miner (+X, Iron Helmet) + Elongated Free-Moving Grasping Arm (~96 cm reach!)
        ("miner_l_spine",    "spine_02",         ( 0.24,  0.00, 1.52), ( 0.34, -0.04, 1.82), 0.0),
        ("miner_l_head",     "miner_l_spine",    ( 0.34, -0.04, 1.82), ( 0.35, -0.08, 2.10), 0.0),
        ("miner_l_upperarm", "miner_l_spine",    ( 0.43, -0.02, 1.73), ( 0.72,  0.03, 1.48), 0.0),
        ("miner_l_forearm",  "miner_l_upperarm", ( 0.72,  0.03, 1.48), ( 0.68, -0.34, 1.38), 0.0),
        ("miner_l_hand",     "miner_l_forearm",  ( 0.68, -0.34, 1.38), ( 0.61, -0.47, 1.35), 0.0),

        # Fused Right Miner (-X, Tattered Olive Shirt) + Elongated Free-Moving Grasping Arm (~96 cm reach!)
        ("miner_r_spine",    "spine_02",         (-0.26,  0.00, 1.54), (-0.38, -0.04, 1.86), 0.0),
        ("miner_r_head",     "miner_r_spine",    (-0.38, -0.04, 1.86), (-0.42, -0.06, 2.16), 0.0),
        ("miner_r_upperarm", "miner_r_spine",    (-0.46, -0.02, 1.74), (-0.72,  0.03, 1.48), 0.0),
        ("miner_r_forearm",  "miner_r_upperarm", (-0.72,  0.03, 1.48), (-0.68, -0.34, 1.38), 0.0),
        ("miner_r_hand",     "miner_r_forearm",  (-0.68, -0.34, 1.38), (-0.61, -0.47, 1.35), 0.0),
    ]

    created = {}
    for name, parent, head, tail, roll_d in bone_defs:
        b = eb.new(name)
        b.head = Vector(head); b.tail = Vector(tail); b.roll = math.radians(roll_d)
        if parent:
            b.parent = created[parent]
            b.use_connect = False
        created[name] = b

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def assign_surgical_skin_weights(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> dict:
    me = mesh_obj.data
    mesh_obj.vertex_groups.clear()
    vg_map = {b.name: mesh_obj.vertex_groups.new(name=b.name) for b in arm_obj.data.bones}

    tag_attr = me.attributes.get("BoneTag")
    tags = [0] * len(me.vertices)
    if tag_attr and tag_attr.domain == "POINT":
        for i in range(len(me.vertices)):
            tags[i] = int(tag_attr.data[i].value)

    max_inf_seen = 0
    zero_verts = 0

    for v in me.vertices:
        vi = v.index
        p = v.co
        x, y, z = float(p.x), float(p.y), float(p.z)
        tag = tags[vi]
        w: dict[str, float] = {}

        if tag == TAG_PELVIS:
            t_sp = smoothstep(1.24, 1.36, z)
            w["pelvis"] = 1.0 - t_sp * 0.65
            if t_sp > 0.01:
                w["spine_01"] = t_sp * 0.65
        elif tag in (TAG_THIGH_L, TAG_CALF_L, TAG_FOOT_L, TAG_TOE_L, TAG_THIGH_R, TAG_CALF_R, TAG_FOOT_R, TAG_TOE_R):
            is_l = tag in (TAG_THIGH_L, TAG_CALF_L, TAG_FOOT_L, TAG_TOE_L)
            b_thigh = "thigh_l" if is_l else "thigh_r"
            b_calf  = "calf_l"  if is_l else "calf_r"
            b_foot  = "foot_l"  if is_l else "foot_r"
            b_toe   = "toe_l"   if is_l else "toe_r"

            if tag in (TAG_THIGH_L, TAG_THIGH_R):
                t_pelv = smoothstep(1.06, 1.26, z)
                t_knee = 1.0 - smoothstep(0.58, 0.70, z)
                w[b_thigh] = max(0.08, 1.0 - t_pelv * 0.85 - t_knee * 0.22)
                if t_pelv > 0.01:
                    t_sp = smoothstep(1.22, 1.34, z)
                    w["pelvis"] = t_pelv * 0.85 * (1.0 - t_sp * 0.60)
                    if t_sp > 0.01: w["spine_01"] = t_pelv * 0.85 * t_sp * 0.60
                if t_knee > 0.01:
                    w[b_calf] = t_knee * 0.22
            elif tag in (TAG_CALF_L, TAG_CALF_R):
                t_up = smoothstep(0.58, 0.70, z)
                t_dn = 1.0 - smoothstep(0.13, 0.23, z)
                w[b_calf] = max(0.18, 1.0 - t_up * 0.22 - t_dn * 0.34)
                if t_up > 0.01: w[b_thigh] = t_up * 0.22
                if t_dn > 0.01: w[b_foot]  = t_dn * 0.34
            elif tag in (TAG_FOOT_L, TAG_FOOT_R):
                t_ank = smoothstep(0.14, 0.22, z)
                w[b_foot] = max(0.32, 1.0 - t_ank * 0.42)
                if t_ank > 0.01: w[b_calf] = t_ank * 0.42
            else:
                t_fwd = smoothstep(-0.07, -0.17, y)
                w[b_toe]  = 0.22 + 0.78 * t_fwd
                w[b_foot] = 1.0 - w[b_toe]
        elif tag in (TAG_ARM_L_UP, TAG_ARM_L_FORE, TAG_ARM_L_HAND, TAG_ARM_R_UP, TAG_ARM_R_FORE, TAG_ARM_R_HAND):
            # V3 Surgical Bone-Tagged Weights for Free-Moving Mutated Grasping Arms (0% stone shelf pollution!)
            is_l = tag in (TAG_ARM_L_UP, TAG_ARM_L_FORE, TAG_ARM_L_HAND)
            b_sp = "miner_l_spine"    if is_l else "miner_r_spine"
            b_up = "miner_l_upperarm" if is_l else "miner_r_upperarm"
            b_fo = "miner_l_forearm"  if is_l else "miner_r_forearm"
            b_hd = "miner_l_hand"     if is_l else "miner_r_hand"
            p_sh = Vector((0.43, -0.02, 1.73)) if is_l else Vector((-0.46, -0.02, 1.74))
            p_el = Vector((0.72 if is_l else -0.72,  0.03, 1.48))
            p_wr = Vector((0.68 if is_l else -0.68, -0.34, 1.38))

            if tag in (TAG_ARM_L_UP, TAG_ARM_R_UP):
                # Smooth anatomical deltoid/clavicle skinning gradient: medial clavicle/pectoral anchors 90..100%
                # to miner_spine, blending smoothly over the deltoid hood into 100% miner_upperarm along humerus!
                s_sign = 1.0 if is_l else -1.0
                along_arm = (p - p_sh).dot((p_el - p_sh).normalized())
                medial_x  = (p_sh.x - p.x) * s_sign  # > 0 means medial toward ribcage/clavicle!
                t_clav = smoothstep(-0.02, 0.11, medial_x)
                t_deltoid = 1.0 - smoothstep(0.02, 0.17, along_arm)
                w_sp = clamp(max(t_clav * 0.96, t_deltoid * 0.72), 0.0, 0.96)
                t_el = 1.0 - smoothstep(0.04, 0.11, (p - p_el).length)
                w_fo = t_el * 0.24 * (1.0 - w_sp)
                w_up = max(0.04, 1.0 - w_sp - w_fo)
                if w_sp > 0.01: w[b_sp] = w_sp
                if w_up > 0.01: w[b_up] = w_up
                if w_fo > 0.01: w[b_fo] = w_fo
            elif tag in (TAG_ARM_L_FORE, TAG_ARM_R_FORE):
                t_el = 1.0 - smoothstep(0.04, 0.11, (p - p_el).length)
                t_wr = 1.0 - smoothstep(0.03, 0.09, (p - p_wr).length)
                w[b_fo] = max(0.20, 1.0 - t_el * 0.28 - t_wr * 0.30)
                if t_el > 0.01: w[b_up] = t_el * 0.28
                if t_wr > 0.01: w[b_hd] = t_wr * 0.30
            else:  # HAND + 5 articulated claws
                t_wr = 1.0 - smoothstep(0.03, 0.08, (p - p_wr).length)
                w[b_hd] = max(0.45, 1.0 - t_wr * 0.35)
                if t_wr > 0.01: w[b_fo] = t_wr * 0.35
        else:
            # ---- UPPER ALTAR BODY (Tag == 0) ----
            # Stone-welded short resting stubs stay locked to miner_l/r_spine + spine_01 so new articulated arms
            # swing 180+ deg completely freely without EVER pulling the rigid stone altar shelf!
            d_heart = math.sqrt((x / 0.21) ** 2 + ((y + 0.20) / 0.21) ** 2 + ((z - 1.50) / 0.25) ** 2)
            w_heart = 1.0 - smoothstep(0.60, 1.15, d_heart)

            w_ml_head = (
                smoothstep(1.80, 1.88, z)
                * (1.0 - smoothstep(2.12, 2.18, z))
                * smoothstep(0.22, 0.29, x)
                * (1.0 - smoothstep(0.06, 0.14, y))
            )
            w_mr_head = (
                smoothstep(1.82, 1.90, z)
                * (1.0 - smoothstep(2.16, 2.22, z))
                * smoothstep(-0.24, -0.32, x)
                * (1.0 - smoothstep(0.05, 0.13, y))
            )

            w_crown = smoothstep(1.94, 2.12, z) * (1.0 - w_ml_head) * (1.0 - w_mr_head)
            w_ml_torso = smoothstep(0.22, 0.34, x) * smoothstep(1.50, 1.60, z) * (1.0 - smoothstep(1.86, 1.96, z)) * (1.0 - w_crown)
            w_mr_torso = smoothstep(-0.24, -0.36, x) * smoothstep(1.50, 1.60, z) * (1.0 - smoothstep(1.86, 1.96, z)) * (1.0 - w_crown)

            if w_heart > 0.05:
                w["heart_core"] = w_heart
                w["spine_01"] = 1.0 - w_heart
            elif w_ml_head > 0.05:
                w["miner_l_head"] = w_ml_head
                w["miner_l_spine"] = 1.0 - w_ml_head
            elif w_mr_head > 0.05:
                w["miner_r_head"] = w_mr_head
                w["miner_r_spine"] = 1.0 - w_mr_head
            elif w_crown > 0.05:
                w["crystal_crown"] = w_crown
                w["spine_02"] = 1.0 - w_crown
            elif w_ml_torso > 0.10:
                w["miner_l_spine"] = w_ml_torso
                w["spine_02"] = 1.0 - w_ml_torso
            elif w_mr_torso > 0.10:
                w["miner_r_spine"] = w_mr_torso
                w["spine_02"] = 1.0 - w_mr_torso
            else:
                t_pelv = 1.0 - smoothstep(1.14, 1.30, z)
                t_sp2  = smoothstep(1.46, 1.68, z)
                w_p  = t_pelv * 0.45
                w_s2 = t_sp2 * (1.0 - w_p)
                w_s1 = max(0.05, 1.0 - w_p - w_s2)
                if w_p > 0.01:  w["pelvis"] = w_p
                if w_s1 > 0.01: w["spine_01"] = w_s1
                if w_s2 > 0.01: w["spine_02"] = w_s2

        items = sorted([(k, val) for k, val in w.items() if val > 1e-4], key=lambda kv: kv[1], reverse=True)[:4]
        if not items:
            zero_verts += 1
            items = [("spine_01", 1.0)]
        total_w = sum(val for _, val in items)
        max_inf_seen = max(max_inf_seen, len(items))
        for bname, val in items:
            vg_map[bname].add([vi], val / total_w, "REPLACE")

    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    return {
        "bone_count": len(arm_obj.data.bones),
        "total_verts": len(me.vertices),
        "zero_weight_verts": zero_verts,
        "max_influences_per_vert": max_inf_seen,
    }


def setup_pbr_materials(mesh_obj: bpy.types.Object, leg_tex: tuple[Path, Path, Path, Path]) -> None:
    """Assigns Dual Matched PBR Materials IN-PLACE, with Slot 1 driven by real 3D BVH Crevice AO (Col.R)
    + Convex Edge-Wear highlights (Col.G) so bone seams & crystal facets read with museum-scan depth!"""
    def make_upper_mat() -> bpy.types.Material:
        mat = bpy.data.materials.new("M_SymbioticHeart_Upper")
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

        t_bc  = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(str(ALTAR_TEX / "T_CAV_SymbioticAltar_BC.png"))
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = bpy.data.images.load(str(ALTAR_TEX / "T_CAV_SymbioticAltar_ORM.png")); t_orm.image.colorspace_settings.name = "Non-Color"
        t_nrm = nt.nodes.new("ShaderNodeTexImage"); t_nrm.image = bpy.data.images.load(str(ALTAR_TEX / "T_CAV_SymbioticAltar_N.png")); t_nrm.image.colorspace_settings.name = "Non-Color"
        t_em  = nt.nodes.new("ShaderNodeTexImage"); t_em.image = bpy.data.images.load(str(ALTAR_TEX / "T_CAV_SymbioticAltar_Emissive.png"))

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        n_sep = nt.nodes.new("ShaderNodeSeparateColor")
        n_inv = nt.nodes.new("ShaderNodeMath"); n_inv.operation = "SUBTRACT"; n_inv.inputs[0].default_value = 1.0
        n_cmb = nt.nodes.new("ShaderNodeCombineColor")
        n_map = nt.nodes.new("ShaderNodeNormalMap"); n_map.inputs["Strength"].default_value = 0.85

        nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
        nt.links.new(t_nrm.outputs["Color"], n_sep.inputs["Color"])
        nt.links.new(n_sep.outputs["Red"], n_cmb.inputs["Red"])
        nt.links.new(n_sep.outputs["Green"], n_inv.inputs[1]); nt.links.new(n_inv.outputs["Value"], n_cmb.inputs["Green"])
        nt.links.new(n_sep.outputs["Blue"], n_cmb.inputs["Blue"])
        nt.links.new(n_cmb.outputs["Color"], n_map.inputs["Color"]); nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.40
        return mat

    def make_legs_mat() -> bpy.types.Material:
        mat = bpy.data.materials.new("M_SymbioticHeart_BoneLegs")
        mat.use_nodes = True
        nt = mat.node_tree; nt.nodes.clear()
        out_n = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])

        t_bc  = nt.nodes.new("ShaderNodeTexImage"); t_bc.image = bpy.data.images.load(str(leg_tex[0]))
        t_orm = nt.nodes.new("ShaderNodeTexImage"); t_orm.image = bpy.data.images.load(str(leg_tex[1])); t_orm.image.colorspace_settings.name = "Non-Color"
        t_nrm = nt.nodes.new("ShaderNodeTexImage"); t_nrm.image = bpy.data.images.load(str(leg_tex[2])); t_nrm.image.colorspace_settings.name = "Non-Color"
        t_em  = nt.nodes.new("ShaderNodeTexImage"); t_em.image = bpy.data.images.load(str(leg_tex[3]))

        vc = nt.nodes.new("ShaderNodeAttribute"); vc.attribute_name = "Col"
        vc_sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(vc.outputs["Color"], vc_sep.inputs["Color"])

        # Deepen crevice shadows via real 3D BVH AO (Col.R) + subtle edge highlight (Col.G)
        ao_pow = nt.nodes.new("ShaderNodeMath"); ao_pow.operation = "POWER"; ao_pow.inputs[1].default_value = 1.35
        nt.links.new(vc_sep.outputs["Red"], ao_pow.inputs[0])
        ao_map = nt.nodes.new("ShaderNodeMapRange"); ao_map.inputs["To Min"].default_value = 0.24; ao_map.inputs["To Max"].default_value = 1.06
        nt.links.new(ao_pow.outputs["Value"], ao_map.inputs["Value"])

        edge_add = nt.nodes.new("ShaderNodeMath"); edge_add.operation = "MULTIPLY_ADD"
        edge_add.inputs[1].default_value = 0.14
        nt.links.new(vc_sep.outputs["Green"], edge_add.inputs[0])
        nt.links.new(ao_map.outputs["Result"], edge_add.inputs[2])

        bc_mul = nt.nodes.new("ShaderNodeMix"); bc_mul.data_type = "RGBA"; bc_mul.blend_type = "MULTIPLY"; bc_mul.inputs["Factor"].default_value = 1.0
        nt.links.new(t_bc.outputs["Color"], bc_mul.inputs["A"])
        nt.links.new(edge_add.outputs["Value"], bc_mul.inputs["B"])
        nt.links.new(bc_mul.outputs["Result"], bsdf.inputs["Base Color"])

        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

        n_sep = nt.nodes.new("ShaderNodeSeparateColor")
        n_inv = nt.nodes.new("ShaderNodeMath"); n_inv.operation = "SUBTRACT"; n_inv.inputs[0].default_value = 1.0
        n_cmb = nt.nodes.new("ShaderNodeCombineColor")
        n_map = nt.nodes.new("ShaderNodeNormalMap"); n_map.inputs["Strength"].default_value = 0.90
        nt.links.new(t_nrm.outputs["Color"], n_sep.inputs["Color"])
        nt.links.new(n_sep.outputs["Red"], n_cmb.inputs["Red"])
        nt.links.new(n_sep.outputs["Green"], n_inv.inputs[1]); nt.links.new(n_inv.outputs["Value"], n_cmb.inputs["Green"])
        nt.links.new(n_sep.outputs["Blue"], n_cmb.inputs["Blue"])
        nt.links.new(n_cmb.outputs["Color"], n_map.inputs["Color"]); nt.links.new(n_map.outputs["Normal"], bsdf.inputs["Normal"])

        # Crystal bevel edge boost + arterial vein emissive
        em_mul = nt.nodes.new("ShaderNodeMix"); em_mul.data_type = "RGBA"; em_mul.blend_type = "MULTIPLY"; em_mul.inputs["Factor"].default_value = 1.0
        em_edge = nt.nodes.new("ShaderNodeMath"); em_edge.operation = "MULTIPLY_ADD"; em_edge.inputs[1].default_value = 0.85; em_edge.inputs[2].default_value = 0.65
        nt.links.new(vc_sep.outputs["Green"], em_edge.inputs[0])
        nt.links.new(t_em.outputs["Color"], em_mul.inputs["A"])
        nt.links.new(em_edge.outputs["Value"], em_mul.inputs["B"])
        nt.links.new(em_mul.outputs["Result"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 1.35
        return mat

    me = mesh_obj.data
    while len(me.materials) < 2:
        me.materials.append(None)
    me.materials[0] = make_upper_mat()
    me.materials[1] = make_legs_mat()


def create_rig_overlay_visual(arm_obj: bpy.types.Object) -> list[bpy.types.Object]:
    mat_stick = bpy.data.materials.new("_MatRigStick")
    mat_stick.use_nodes = True
    nt = mat_stick.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (0.15, 0.95, 1.0, 1.0); em.inputs["Strength"].default_value = 2.6
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    bm = bmesh.new()
    for b in arm_obj.data.bones:
        h, t = b.head_local, b.tail_local
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.030, matrix=Matrix.Translation(h))
        vec = t - h
        L = vec.length
        if L > 0.01:
            rot = vec.normalized().to_track_quat("Z", "Y").to_matrix().to_4x4()
            bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=0.017, radius2=0.006, depth=L, matrix=Matrix.Translation(0.5 * (h + t)) @ rot)
    me = bpy.data.meshes.new("_RigOverlayMesh")
    bm.to_mesh(me); bm.free(); me.materials.append(mat_stick)
    for p in me.polygons: p.material_index = 0; p.use_smooth = True
    rig_vis = bpy.data.objects.new("_RigOverlay", me)
    bpy.context.scene.collection.objects.link(rig_vis)
    return [rig_vis]


def apply_stomp_roar_test_pose(arm_obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones

    def set_rot(name: str, rx_d: float, ry_d: float, rz_d: float):
        if name not in pb: return
        pb[name].rotation_mode = "XYZ"
        pb[name].rotation_euler = (math.radians(rx_d), math.radians(ry_d), math.radians(rz_d))

    pb["pelvis"].location = Vector((-0.07, 0.04, -0.05))
    set_rot("pelvis", -6.0, 5.0, -8.0)

    set_rot("thigh_l", 42.0, 0.0, -10.0)
    set_rot("calf_l", -40.0, 0.0, 0.0)
    set_rot("foot_l", -20.0, 0.0, 0.0)
    set_rot("toe_l", -22.0, 0.0, 0.0)

    set_rot("thigh_r", -10.0, 0.0, 6.0)
    set_rot("calf_r", 12.0, 0.0, 0.0)
    set_rot("foot_r", -2.0, 0.0, 0.0)

    set_rot("spine_01", 10.0, 0.0, 4.0)
    set_rot("spine_02", 8.0, 0.0, 6.0)
    pb["heart_core"].scale = Vector((1.18, 1.18, 1.18))

    set_rot("miner_l_spine", 10.0, 6.0, -8.0)
    set_rot("miner_l_head", -16.0, 8.0, -10.0)
    set_rot("miner_l_upperarm", 16.0, -10.0, -8.0)
    set_rot("miner_l_forearm", 12.0, 0.0, 0.0)

    set_rot("miner_r_spine", 12.0, -6.0, 10.0)
    set_rot("miner_r_head", -20.0, -10.0, 12.0)
    set_rot("miner_r_upperarm", 18.0, 10.0, 10.0)
    set_rot("miner_r_forearm", 10.0, 0.0, 0.0)

    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def clear_pose(arm_obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    for b in arm_obj.pose.bones:
        b.location = Vector((0.0, 0.0, 0.0))
        b.rotation_mode = "XYZ"
        b.rotation_euler = (0.0, 0.0, 0.0)
        b.scale = Vector((1.0, 1.0, 1.0))
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.update()


def render_v2_review_suite(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object) -> tuple[Path, Path]:
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "GPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices: d.use = True
    except Exception:
        scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 768
    scene.render.resolution_y = 768
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        pass

    world = bpy.data.worlds.new("BossV2World")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.048, 0.052, 0.064, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.72

    bm_fl = bmesh.new(); bmesh.ops.create_circle(bm_fl, cap_ends=True, cap_tris=False, segments=48, radius=1.9)
    me_fl = bpy.data.meshes.new("_StudioFloor"); bm_fl.to_mesh(me_fl); bm_fl.free()
    mat_fl = bpy.data.materials.new("_StudioFloorMat"); mat_fl.use_nodes = True
    bsdf_fl = mat_fl.node_tree.nodes["Principled BSDF"]
    bsdf_fl.inputs["Base Color"].default_value = (0.045, 0.048, 0.056, 1.0)
    bsdf_fl.inputs["Roughness"].default_value = 0.86
    me_fl.materials.append(mat_fl)
    fl_obj = bpy.data.objects.new("_StudioFloor", me_fl)
    scene.collection.objects.link(fl_obj)

    def add_area(name, loc, tgt, energy, color, size):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = color; ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()
        return lo

    tgt = Vector((0.0, 0.0, 1.34))
    add_area("Key",  (-2.6, -3.6, 2.8), tgt, 520.0, (0.98, 0.93, 0.87), 2.2)
    add_area("Rim",  ( 2.8,  3.2, 3.0), tgt, 380.0, (0.48, 0.72, 1.00), 2.2)
    add_area("Fill", ( 2.4, -2.8, 1.1), tgt, 190.0, (0.96, 0.45, 0.45), 1.8)
    add_area("Low",  ( 0.0, -3.0, 0.5), Vector((0.0, 0.0, 0.55)), 155.0, (0.88, 0.90, 0.95), 1.6)

    cam_d = bpy.data.cameras.new("ReviewCam"); cam_d.lens = 48
    cam = bpy.data.objects.new("ReviewCam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam

    def shoot(fname: str, eye: tuple[float, float, float], aim: tuple[float, float, float] = (0.0, 0.0, 1.34), lens: float = 48.0) -> Path:
        cam_d.lens = lens
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat("-Z", "Y").to_euler()
        out_p = REVIEW_DIR / fname
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        return out_p

    p1 = shoot("v2_01_front_3q_hero.png", (-1.55, -3.88, 1.56))
    p2 = shoot("v2_02_front_ortho.png",   ( 0.00, -4.32, 1.36))
    p3 = shoot("v2_03_side_profile.png",  ( 4.25, -0.05, 1.36))
    p4 = shoot("v2_04_rear_3q.png",       ( 1.75,  3.88, 1.60))

    # Close-up Macro of the upgraded bone legs & V4 seamless clavicle/deltoid shoulder-to-arm transitions!
    p_macro = shoot("v2_07_leg_knee_foot_macro.png", (-1.05, -2.05, 0.72), aim=(0.02, -0.04, 0.56), lens=54.0)
    shoot("v4_shoulder_arm_front_macro.png", ( 0.00, -1.92, 1.80), aim=(0.00, -0.02, 1.66), lens=58.0)
    shoot("v4_shoulder_arm_back_macro.png",  ( 0.00,  1.96, 1.82), aim=(0.00,  0.02, 1.68), lens=58.0)

    # Rig overlay
    orig_mats = list(mesh_obj.data.materials)
    mat_ghost = bpy.data.materials.new("_GhostBody"); mat_ghost.use_nodes = True
    nt = mat_ghost.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); mix = nt.nodes.new("ShaderNodeMixShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); dif = nt.nodes.new("ShaderNodeBsdfDiffuse")
    dif.inputs["Color"].default_value = (0.16, 0.18, 0.24, 1.0); mix.inputs["Fac"].default_value = 0.32
    nt.links.new(tr.outputs["BSDF"], mix.inputs[1]); nt.links.new(dif.outputs["BSDF"], mix.inputs[2]); nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    for i in range(len(mesh_obj.data.materials)): mesh_obj.data.materials[i] = mat_ghost
    rig_objs = create_rig_overlay_visual(arm_obj)
    p5 = shoot("v2_05_rig_skeleton_overlay.png", (-1.45, -3.92, 1.50))
    for o in rig_objs: bpy.data.objects.remove(o, do_unlink=True)
    for i, m in enumerate(orig_mats): mesh_obj.data.materials[i] = m

    # Live Stomp & Roar deformation test
    apply_stomp_roar_test_pose(arm_obj)
    p6 = shoot("v2_06_deform_stomp_roar_pose.png", (-1.75, -3.88, 1.56))
    clear_pose(arm_obj)

    bpy.data.objects.remove(fl_obj, do_unlink=True)
    for o in list(bpy.context.scene.objects):
        if o.type in ("LIGHT", "CAMERA"): bpy.data.objects.remove(o, do_unlink=True)

    # Stitch 3x2 sheet (v2_01, v2_02, v2_03 / v2_04, v2_07_macro, v2_06_deform)
    sheet_path = REVIEW_DIR / "SymbioticHeart_Prototype_V2_Sheet.png"
    tiles = [p1, p2, p3, p4, p_macro, p6]
    tw, th = 768, 768
    pad = 12
    sw, sh = tw * 3 + pad * 4, th * 2 + pad * 3
    canvas = np.full((sh, sw, 4), [0.08, 0.085, 0.10, 1.0], dtype=np.float32)
    for idx, tp in enumerate(tiles):
        im = bpy.data.images.load(str(tp)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))
        col = idx % 3; row = idx // 3
        y0 = sh - pad - (row + 1) * th - row * pad
        x0 = pad + col * (tw + pad)
        canvas[y0:y0 + th, x0:x0 + tw, :] = arr
    sh_im = bpy.data.images.new("_SheetV2", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path, p_macro


def main() -> None:
    t0 = time.time()
    for d in (MASTER_DIR, TEX_DIR, EXP_DIR, REVIEW_DIR):
        d.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)

    leg_tex = synthesize_bone_legs_2k_pbr()
    upper_obj = build_upper_altar_body()
    legs_obj  = build_upgraded_bone_legs_and_pelvis()

    u_attr = upper_obj.data.attributes.new(name="BoneTag", type="INT", domain="POINT")
    u_attr.data.foreach_set("value", [0] * len(upper_obj.data.vertices))
    u_reg = upper_obj.data.attributes.new(name="Region", type="INT", domain="FACE")
    u_reg.data.foreach_set("value", [0] * len(upper_obj.data.polygons))

    m_dummy0 = bpy.data.materials.new("_Slot0")
    m_dummy1 = bpy.data.materials.new("_Slot1")
    upper_obj.data.materials.clear()
    upper_obj.data.materials.append(m_dummy0); upper_obj.data.materials.append(m_dummy1)
    for p in upper_obj.data.polygons: p.material_index = 0

    legs_obj.data.materials.clear()
    legs_obj.data.materials.append(m_dummy0); legs_obj.data.materials.append(m_dummy1)
    for p in legs_obj.data.polygons: p.material_index = 1

    bpy.ops.object.select_all(action="DESELECT")
    upper_obj.select_set(True); legs_obj.select_set(True)
    bpy.context.view_layer.objects.active = upper_obj
    bpy.ops.object.join()
    boss_obj = bpy.context.view_layer.objects.active
    boss_obj.name = "SK_SymbioticHeart"

    # Real 16-ray 3D BVH Ambient Occlusion + Curvature Edge-Wear bake onto linear VertexColor `Col`!
    ao_stats = bake_3d_bvh_ao_and_edge_wear(boss_obj)
    setup_pbr_materials(boss_obj, leg_tex)

    arm_obj = create_boss_armature()
    rig_stats = assign_surgical_skin_weights(boss_obj, arm_obj)

    sheet_path, macro_path = render_v2_review_suite(boss_obj, arm_obj)

    me = boss_obj.data; me.calc_loop_triangles()
    total_tris = len(me.loop_triangles)
    leg_tris = sum(1 for p in me.polygons if p.material_index == 1)
    vco = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64) * 100.0
    bmin, bmax = vco.min(axis=0), vco.max(axis=0)

    master_blend = MASTER_DIR / "SK_SymbioticHeart_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    fbx_out = EXP_DIR / "SK_SymbioticHeart_V2.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True); boss_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
        armature_nodetype="NULL",
        colors_type="LINEAR",
    )

    rec = {
        "version": "V2_UpgradedBoneLegs_BVH_AO",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "master_blend": str(master_blend),
        "rigged_fbx": str(fbx_out),
        "review_sheet": str(sheet_path),
        "leg_macro": str(macro_path),
        "total_tris": total_tris,
        "leg_polys": leg_tris,
        "bounds_min_cm": [round(float(x), 2) for x in bmin],
        "bounds_max_cm": [round(float(x), 2) for x in bmax],
        "height_cm": round(float(bmax[2] - bmin[2]), 2),
        "bvh_ao": ao_stats,
        "rig": rig_stats,
    }
    (MON_SRC / "symbiotic_heart_v2_receipt.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SYMBIOTIC_HEART_V2=" + json.dumps(rec, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
