"""Blender 5.1 AAA procedural builder for FPSGAME MountainObservatory-R1 (100% V3 faithful).

Builds 12 watertight, zero-Z-fighting, 3-LOD UE5 FBX assets with resident approved material slots
and KBoxElem simple collision manifests, plus normalizes the 3 Meshy 3-view hero sculpts
(M01_Sundial, M02_Finial, M03_CelestialGlobe) to exact metric cm scale & pivots:
  S01  SM_Obs_MainBase           (2-story Gothic stone drum + 3F open X-braced balcony + cast-iron ring-gear track)
  S02  SM_Obs_SpiralTurret       (East cylindrical stone turret + walkable 54-step spiral stone stair + slate spire)
  S03  SM_Obs_SideBellTower      (West lowered 12.6m octagonal stone tower + oak stairs + X-braced belfry + slate spire)
  S04  SM_Obs_Skybridge          (2F +5.6m stone-arch & X-braced timber covered gallery bridge)
  S05  SM_Obs_RotatingGlassDome  (Coaxial 360-deg rotating ribbed leaded-glass ogive dome + 1.56m meridian slit)
  S06  SM_Obs_TerracePlaza       (R=16.2m circular mossy stone retaining terrace + parapet + steps + 3D brass compass rose)
  P01a SM_Obs_TelescopeYaw       (360-deg coaxial cast-iron equatorial fork yoke + spoked brass setting circles + handwheel)
  P01b SM_Obs_TelescopeTube      (L=4.2m monumental stepped brass refracting barrel + finder scope + optical objective lens)
  P02  SM_Obs_ArmillarySphere    (175x175x235cm carved oak pedestal + 6 crisp openwork concentric brass celestial rings)
  P03  SM_Obs_CourtyardTelescope (180x105x165cm oak tripod + stepped brass field telescope for North courtyard overlook)
  P06a SM_Obs_ScrollRack         (110x45x85cm weathered oak star-chart scroll stand with rolled parchment scrolls)
  P06b SM_Obs_StoneBench         (160x52x48cm weathered medieval carved stone courtyard bench)
  M01  SM_Obs_Sundial            (Normalized Meshy relief brass sundial, 125cm tall, rear-center pivot, +X face)
  M02  SM_Obs_Finial             (Normalized Meshy forged fleur-de-lis finial, 125cm tall, bottom-center pivot)
  M03  SM_Obs_CelestialGlobe     (Normalized Meshy antique parchment celestial globe, 70cm tall, bottom-center pivot)

Outputs to: F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Models/
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

PROPS_LIB = Path("D:/FPS3D/FPSGAME/Tools/WorldGeneration/VillageStable/PropsR43")
sys.path.insert(0, str(PROPS_LIB))
import props_geom as pg

pg.UV_SCALES_M.update({
    "StoneWall": 1.80,
    "StoneFooting": 1.60,
    "Flagstone": 1.60,
    "Slate": 1.35,
    "Oak": 1.25,
    "DarkWood": 1.10,
    "CastIron": 0.65,
    "Brass": 0.50,
    "ArmillaryBrass": 0.42,
    "ArmillaryWood": 0.65,
    "DomeGlass": 1.20,
    "WindowGlass": 0.90,
    "WindowCasementGlass": 0.90,
    "OpticLens": 0.40,
    "Limewash": 1.60,
    "Parchment": 0.45,
    "LeatherDark": 0.44,
})
pg.PREVIEW_COLORS.update({
    "StoneWall": (0.42, 0.41, 0.37),
    "StoneFooting": (0.35, 0.35, 0.31),
    "Flagstone": (0.39, 0.38, 0.35),
    "Slate": (0.19, 0.21, 0.24),
    "Oak": (0.28, 0.20, 0.12),
    "DarkWood": (0.16, 0.11, 0.07),
    "CastIron": (0.11, 0.12, 0.13),
    "Brass": (0.58, 0.43, 0.16),
    "ArmillaryBrass": (0.48, 0.36, 0.16),
    "ArmillaryWood": (0.14, 0.09, 0.05),
    "DomeGlass": (0.36, 0.52, 0.56),
    "WindowGlass": (0.20, 0.24, 0.28),
    "WindowCasementGlass": (0.34, 0.50, 0.56),
    "OpticLens": (0.18, 0.38, 0.48),
    "Limewash": (0.72, 0.68, 0.61),
    "Parchment": (0.74, 0.64, 0.45),
    "LeatherDark": (0.18, 0.10, 0.05),
})

MODEL_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Models")
FBX_DIR = MODEL_ROOT / "FBX"
MESHY_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Meshy")
REVIEW_DIR = Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/R1")


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_col(b: pg.AssetBuilder, center_cm, size_cm, yaw_deg=0.0):
    b.colliders.append({
        "type": "box",
        "center_cm": [round(float(v), 2) for v in center_cm],
        "extent_cm": [round(float(v) * 0.5, 2) for v in size_cm],
        "rot_deg": [0.0, 0.0, round(float(yaw_deg), 2)],
    })


def _uv_box_rand(b: pg.AssetBuilder, obj, long_axis=2, allow_rot90=True):
    """Per-element randomized UV crop (offset + discrete rotation + subtle scale jitter)
    eliminating mechanical repetition across adjacent stone courses, steps, piers & planks."""
    b._uv_box(obj, long_axis=long_axis)
    data = obj.data
    uv_layer = data.uv_layers.get("UV0")
    if not uv_layer:
        return
    mats = list(data.materials)
    du = b.rng.uniform(0.0, 1.0)
    dv = b.rng.uniform(0.0, 1.0)
    sc = b.rng.uniform(0.90, 1.12)
    rot_k = b.rng.choice((0, 1, 2, 3)) if allow_rot90 else b.rng.choice((0, 2))
    c, s = ((1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0))[rot_k]
    for poly in data.polygons:
        mname = mats[poly.material_index].name if poly.material_index < len(mats) else ""
        # Keep directional oak wood grain aligned along plank/beam axis (only 0/180 flip, never 90 deg cross-grain!)
        if mname in ("Oak", "DarkWood", "Endgrain", "ArmillaryWood"):
            cc, ss = (1.0, 0.0) if (rot_k % 2 == 0) else (-1.0, 0.0)
        else:
            cc, ss = c, s
        for li in poly.loop_indices:
            u0, v0 = uv_layer.data[li].uv
            u1 = (u0 * cc - v0 * ss) * sc + du
            v1 = (u0 * ss + v0 * cc) * sc + dv
            uv_layer.data[li].uv = (u1, v1)


def _dist_seg_2d(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-6:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def finish_weathered(b: pg.AssetBuilder, out_dir: Path, lod_ratios=(1.0, 0.55, 0.25), profile: str = "generic") -> dict:
    """Wrap pg.bake_weathering_vcol to enrich vertex color 'Col' with realistic architectural
    aging, rain-drip streaks, ground moss/mud tracking, and foot-traffic wear paths!"""
    orig_bake = pg.bake_weathering_vcol

    def enhanced_bake(obj, ground_mud_height_cm=46.0, is_wall_mounted=False):
        orig_bake(obj, ground_mud_height_cm=ground_mud_height_cm, is_wall_mounted=is_wall_mounted)
        mesh = obj.data
        col_attr = mesh.color_attributes.get("Col")
        if col_attr is None:
            return
        verts = mesh.vertices
        loops = mesh.loops
        # Pre-compute per-vertex extra weathering offsets (coords in UE cm: x=co.x*100, y=-co.y*100, z=co.z*100)
        extra = {}
        for vv in verts:
            ux = vv.co.x * 100.0
            uy = -vv.co.y * 100.0
            uz = vv.co.z * 100.0
            nz = vv.normal.z
            r_add, g_add, b_add = 0.0, 0.0, 0.0
            # Multi-scale organic deterministic hash noise in world metres
            h_lo = pg._hash3(ux * 0.0032 + 1.3, uy * 0.0032 - 2.1, uz * 0.0032 + 0.7)
            h_mid = pg._hash3(ux * 0.011 - 4.2, uy * 0.011 + 3.5, uz * 0.008)
            h_streak = pg._hash3(ux * 0.022 + 0.5, uy * 0.022 - 0.9, uz * 0.0028)

            if profile == "plaza":
                rad = math.hypot(ux, uy)
                ang = math.degrees(math.atan2(uy, ux))
                # 1. Foot-traffic worn stone paths (B): NE stairs -> Compass -> Main Portal & Bell Tower!
                d_ne = _dist_seg_2d(ux, uy, 1900.0 * 0.707, 1900.0 * 0.707, 620.0, -40.0)
                d_n = _dist_seg_2d(ux, uy, 1900.0, 0.0, 620.0, -40.0)
                d_main = _dist_seg_2d(ux, uy, 620.0, -40.0, 260.0, 340.0)
                d_bell = _dist_seg_2d(ux, uy, 620.0, -40.0, 120.0, -860.0)
                d_path = min(d_ne, d_n, d_main, d_bell)
                if nz > 0.65:
                    path_w = max(0.0, 1.0 - d_path / 245.0) ** 1.35
                    b_add += path_w * (0.62 + 0.22 * h_mid)
                # 2. Mud-road tracking near NE stairs apron & damp moss around parapet rim (G)
                if abs(ang - 45.0) < 16.0 and rad > 1250.0:
                    mud_track = max(0.0, min(1.0, (rad - 1250.0) / 520.0))
                    g_add += mud_track * (0.58 + 0.30 * h_mid)
                if rad > 1280.0 and nz > 0.4:
                    rim_moss = max(0.0, min(1.0, (rad - 1280.0) / 340.0))
                    # Keep center of stair treads worn clean while edges gather moss!
                    edge_keep = 1.0 - max(0.0, 1.0 - min(d_ne, d_n) / 170.0) * 0.75
                    g_add += rim_moss * edge_keep * (0.42 + 0.36 * h_lo)
                # 3. Macro weathering blotches & rain grime on retaining wall / parapet faces (R)
                r_add += (h_lo - 0.35) * 0.38 + (0.28 * h_streak if abs(nz) < 0.4 else 0.0)

            elif profile in ("main_base", "bell_tower", "turret"):
                # Vertical rain-drip grime streaks under eaves/cornices/window sills (R)
                if abs(nz) < 0.45:
                    r_add += 0.32 * (h_streak ** 1.4) + 0.18 * h_lo
                    # Damp stone-base moss/splash up to 170 cm above ground
                    if uz < 175.0:
                        g_add += max(0.0, 1.0 - uz / 175.0) * (0.48 + 0.35 * h_mid)
                else:
                    # Interior & balcony floor wear (B) vs dusty wall-perimeter grime (R/G)
                    rad = math.hypot(ux, uy)
                    b_add += max(0.0, 1.0 - rad / 420.0) * 0.42 * (0.7 + 0.3 * h_mid)
                    r_add += max(0.0, (rad - 340.0) / 220.0) * 0.34 * (0.65 + 0.35 * h_lo)

            elif profile == "skybridge":
                # Center oak walkway worn bright (B), rain-stained outer parapet edges (R+G)
                b_add += max(0.0, 1.0 - abs(ux) / 85.0) * 0.48
                r_add += min(1.0, abs(ux) / 100.0) * 0.35 * (0.6 + 0.4 * h_mid)
                g_add += min(1.0, abs(ux) / 105.0) * 0.28 * h_lo

            elif profile == "square_door":
                # Hand-rubbed oil wear around iron pull ring (Z=95..145, Y=-75..-5) + bottom kick scuff!
                d_hdl = math.hypot((uy + 42.0) / 48.0, (uz - 118.0) / 42.0)
                b_add += max(0.0, 1.0 - d_hdl) * 0.58 + (0.42 if uz < 38.0 else 0.0)
                g_add += max(0.0, 1.0 - uz / 42.0) * 0.55 * (0.6 + 0.4 * h_mid)
                r_add += (0.28 * h_streak) + (0.25 if uz > 240.0 else 0.0)

            extra[vv.index] = (r_add, g_add, b_add)

        for i, lp in enumerate(loops):
            c = col_attr.data[i].color
            ra, ga, ba = extra[lp.vertex_index]
            col_attr.data[i].color = (
                min(1.0, max(0.0, c[0] + ra)),
                min(1.0, max(0.0, c[1] + ga)),
                min(1.0, max(0.0, c[2] + ba)),
                1.0,
            )

    pg.bake_weathering_vcol = enhanced_bake
    try:
        return b.finish(out_dir, lod_ratios=lod_ratios)
    finally:
        pg.bake_weathering_vcol = orig_bake


def add_ring_wall_seg(b: pg.AssetBuilder, label, r_in, r_out, a0, a1, z0, z1, mat="StoneWall", inner_mat=None):
    """Watertight annular wedge prism from angle a0..a1 (rad), radius r_in..r_out, z0..z1 (cm)."""
    c0, s0 = math.cos(a0), math.sin(a0)
    c1, s1 = math.cos(a1), math.sin(a1)
    verts = [
        (r_in * c0, r_in * s0, z0),   # 0 in a0 bot
        (r_out * c0, r_out * s0, z0), # 1 out a0 bot
        (r_out * c1, r_out * s1, z0), # 2 out a1 bot
        (r_in * c1, r_in * s1, z0),   # 3 in a1 bot
        (r_in * c0, r_in * s0, z1),   # 4 in a0 top
        (r_out * c0, r_out * s0, z1), # 5 out a0 top
        (r_out * c1, r_out * s1, z1), # 6 out a1 top
        (r_in * c1, r_in * s1, z1),   # 7 in a1 top
    ]
    faces = [
        (0, 3, 2, 1),  # bottom
        (4, 5, 6, 7),  # top
        (1, 2, 6, 5),  # outer
        (3, 0, 4, 7),  # inner
        (0, 1, 5, 4),  # side a0
        (2, 3, 7, 6),  # side a1
    ]
    im = inner_mat or mat
    fmats = [mat, mat, mat, im, mat, mat]
    obj = b._new_mesh_obj(label, verts, faces, mat, face_mats=fmats)
    b._bake_smooth(obj, 36.0)
    _uv_box_rand(b, obj, long_axis=2)
    return obj


def add_cylinder_ring(b: pg.AssetBuilder, label, r_in, r_out, z0, z1, sides=24, mat="StoneWall", inner_mat=None, cx=0.0, cy=0.0, phase=0.0):
    """Single watertight hollow cylinder / polygonal ring with zero internal seam overlap."""
    verts = []
    for k in range(sides):
        a = phase + k * math.tau / sides
        ca, sa = math.cos(a), math.sin(a)
        verts.append((cx + r_in * ca, cy + r_in * sa, z0))   # 4k+0
        verts.append((cx + r_out * ca, cy + r_out * sa, z0)) # 4k+1
        verts.append((cx + r_out * ca, cy + r_out * sa, z1)) # 4k+2
        verts.append((cx + r_in * ca, cy + r_in * sa, z1))   # 4k+3
    faces = []
    fmats = []
    im = inner_mat or mat
    for k in range(sides):
        kn = (k + 1) % sides
        i0, o0, O0, I0 = 4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3
        i1, o1, O1, I1 = 4 * kn, 4 * kn + 1, 4 * kn + 2, 4 * kn + 3
        faces.extend([
            (i0, i1, o1, o0),  # bottom
            (I0, O0, O1, I1),  # top
            (o0, o1, O1, O0),  # outer
            (i1, i0, I0, I1),  # inner
        ])
        fmats.extend([mat, mat, mat, im])
    obj = b._new_mesh_obj(label, verts, faces, mat, face_mats=fmats)
    b._bake_smooth(obj, 38.0)
    b._uv_box(obj, long_axis=2)
    return obj


def add_solid_prism(b: pg.AssetBuilder, label, r_bot, r_top, z0, z1, sides=12, mat="StoneWall", top_mat=None, cx=0.0, cy=0.0, phase=0.0, radial_rings=1):
    """Watertight regular N-gon frustum / slab / conical roof, with optional concentric top tessellation
    rings for smooth vertex-color foot-traffic wear & mossy edge weathering!"""
    verts = []
    for k in range(sides):
        a = phase + k * math.tau / sides
        verts.append((cx + r_bot * math.cos(a), cy + r_bot * math.sin(a), z0))
    if r_top > 0.5:
        for k in range(sides):
            a = phase + k * math.tau / sides
            verts.append((cx + r_top * math.cos(a), cy + r_top * math.sin(a), z1))
        faces = [tuple(reversed(range(sides)))]
        fmats = [mat]
        tm = top_mat or mat
        if radial_rings <= 1:
            faces.append(tuple(range(sides, 2 * sides)))
            fmats.append(tm)
        else:
            # Build concentric rings on top face ending at a center vertex (100% watertight!)
            ring_starts = [sides]  # outer top ring is already vertices [sides .. 2*sides-1]
            for ri in range(1, radial_rings):
                frac = 1.0 - ri / float(radial_rings)
                r_cur = r_top * frac
                ring_starts.append(len(verts))
                for k in range(sides):
                    a = phase + k * math.tau / sides
                    verts.append((cx + r_cur * math.cos(a), cy + r_cur * math.sin(a), z1))
            center_idx = len(verts)
            verts.append((cx, cy, z1))
            for ri in range(len(ring_starts) - 1):
                o0 = ring_starts[ri]
                i0 = ring_starts[ri + 1]
                for k in range(sides):
                    kn = (k + 1) % sides
                    faces.append((o0 + k, o0 + kn, i0 + kn, i0 + k))
                    fmats.append(tm)
            last_r = ring_starts[-1]
            for k in range(sides):
                kn = (k + 1) % sides
                faces.append((last_r + k, last_r + kn, center_idx))
                fmats.append(tm)
        for k in range(sides):
            kn = (k + 1) % sides
            faces.append((k, kn, sides + kn, sides + k))
            fmats.append(mat)
    else:
        apex = len(verts)
        verts.append((cx, cy, z1))
        faces = [tuple(reversed(range(sides)))]
        fmats = [mat]
        for k in range(sides):
            kn = (k + 1) % sides
            faces.append((k, kn, apex))
            fmats.append(mat)
    obj = b._new_mesh_obj(label, verts, faces, mat, face_mats=fmats)
    b._bake_smooth(obj, 38.0)
    _uv_box_rand(b, obj, long_axis=2)
    return obj


def add_wall_bay_with_opening(b: pg.AssetBuilder, label, r_in, r_out, a_mid, half_da, z0, z1,
                              open_half_w_cm=0.0, open_z0=0.0, open_z1=0.0,
                              mat="StoneWall", inner_mat="Limewash", add_glass=False, double_lancet=False,
                              square_doorway=False, square_window=False, col_pad_in=3.0):
    """Build one polygonal wall bay around angle a_mid with apothem-sealed zero-gap colliders
    and an optional pass-through portal, fixed lancet window, or parallel-cheek rectangular casement window."""
    ca, sa = math.cos(a_mid), math.sin(a_mid)
    # Local frame on chord: radial outward = (ca, sa), tangent = (-sa, ca)
    r_mid = 0.5 * (r_in + r_out)
    thick = r_out - r_in
    yaw_deg = math.degrees(a_mid)

    # Exact flat-face polygon apothems (inradii) -> eliminates 17-19 cm inner camera-clip wall lag & corner V-gaps!
    r_in_flat = r_in * math.cos(half_da)
    r_out_flat = r_out * math.cos(half_da)
    r_col_in = r_in_flat - col_pad_in
    r_col_out = r_out_flat + 2.0
    r_col_mid = 0.5 * (r_col_in + r_col_out)
    col_thick = r_col_out - r_col_in
    half_w_full = r_col_out * math.tan(half_da) + 2.5

    def place_local(sub_lbl, dr, dt, z_lo, z_hi, t_rad, w_tan, m=mat, bevel=0.35, r_ref=None):
        if z_hi <= z_lo + 0.5 or w_tan <= 0.5:
            return
        rr = r_mid if r_ref is None else r_ref
        zc = 0.5 * (z_lo + z_hi)
        cx = (rr + dr) * ca - dt * sa
        cy = (rr + dr) * sa + dt * ca
        obj = b.block(sub_lbl, (cx, cy, zc), (t_rad, w_tan, z_hi - z_lo), mat=m, rot_deg=(0, 0, yaw_deg), bevel_cm=bevel, segments=1)
        _uv_box_rand(b, obj, long_axis=2)

    def add_flat_chord_prism(sub_lbl, t_in0, t_in1, t_out0, t_out1, z_lo, z_hi):
        """Watertight flat-faced masonry prism from r_in_flat..r_out_flat with exact 12-gon miter outer edges
        and true parallel rectangular window reveal cheeks (zero radial wedge gaps!)."""
        if z_hi <= z_lo + 0.5:
            return
        def wp(r_v, t_v, z_v):
            return (r_v * ca - t_v * sa, r_v * sa + t_v * ca, z_v)
        verts = [
            wp(r_in_flat,  t_in0,  z_lo),  # 0 in lo bot
            wp(r_out_flat, t_out0, z_lo),  # 1 out lo bot
            wp(r_out_flat, t_out1, z_lo),  # 2 out hi bot
            wp(r_in_flat,  t_in1,  z_lo),  # 3 in hi bot
            wp(r_in_flat,  t_in0,  z_hi),  # 4 in lo top
            wp(r_out_flat, t_out0, z_hi),  # 5 out lo top
            wp(r_out_flat, t_out1, z_hi),  # 6 out hi top
            wp(r_in_flat,  t_in1,  z_hi),  # 7 in hi top
        ]
        faces = [
            (0, 3, 2, 1),  # bottom
            (4, 5, 6, 7),  # top
            (1, 2, 6, 5),  # outer
            (3, 0, 4, 7),  # inner
            (0, 1, 5, 4),  # side lo
            (2, 3, 7, 6),  # side hi
        ]
        im = inner_mat or mat
        fmats = [mat, mat, mat, im, mat, mat]
        obj = b._new_mesh_obj(sub_lbl, verts, faces, mat, face_mats=fmats)
        b._bake_smooth(obj, 36.0)
        _uv_box_rand(b, obj, long_axis=2)

    if open_half_w_cm <= 1.0:
        # Solid wall bay with subtle interior plaster face & sealed apothem collider
        add_ring_wall_seg(b, label, r_in, r_out, a_mid - half_da, a_mid + half_da, z0, z1, mat=mat, inner_mat=inner_mat)
        add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (z0 + z1)), (col_thick, 2.0 * half_w_full, z1 - z0), yaw_deg=yaw_deg)
        return

    if square_window:
        # Precision-cut rectangular window embrasure (100% parallel cheeks + flat walls + exact miter corners!)
        t_in_edge = r_in * math.sin(half_da)
        t_out_edge = r_out * math.sin(half_da)
        hw = open_half_w_cm
        add_flat_chord_prism(f"{label}_L", -t_in_edge, -hw, -t_out_edge, -hw, z0, z1)
        add_flat_chord_prism(f"{label}_R", +hw, +t_in_edge, +hw, +t_out_edge, z0, z1)
        if open_z0 > z0 + 2.0:
            add_flat_chord_prism(f"{label}_Sill", -hw, +hw, -hw, +hw, z0, open_z0)
        if z1 > open_z1 + 2.0:
            add_flat_chord_prism(f"{label}_Hdr", -hw, +hw, -hw, +hw, open_z1, z1)

        # Crisp exterior dressed-stone surround strictly OUTSIDE |t| >= hw+1.5 so outward casement hinges swing 100% clear!
        ext_j_w = 18.0
        ext_t_off = hw + 1.5 + ext_j_w * 0.5
        place_local(f"{label}_ExtJambL", 0.0, -ext_t_off, open_z0 - 12.0, open_z1 + 2.0, 9.5, ext_j_w, m="StoneFooting", bevel=0.6, r_ref=r_out_flat)
        place_local(f"{label}_ExtJambR", 0.0, +ext_t_off, open_z0 - 12.0, open_z1 + 2.0, 9.5, ext_j_w, m="StoneFooting", bevel=0.6, r_ref=r_out_flat)
        span_ext = 2.0 * (hw + 1.5 + ext_j_w + 2.0)
        place_local(f"{label}_ExtSill",    2.0, 0.0, open_z0 - 14.0, open_z0 - 1.5, 13.0, span_ext + 8.0, m="StoneFooting", bevel=0.7, r_ref=r_out_flat)
        place_local(f"{label}_ExtLintel",  1.5, 0.0, open_z1 + 1.0,  open_z1 + 22.0, 12.0, span_ext + 4.0, m="StoneFooting", bevel=0.7, r_ref=r_out_flat)
        place_local(f"{label}_ExtHood",    4.0, 0.0, open_z1 + 21.5, open_z1 + 30.0, 14.0, span_ext + 14.0, m="StoneFooting", bevel=0.6, r_ref=r_out_flat)

        # Open-cavity apothem colliders (piers + sill + header -> 100% open window hole owned by AColdSteelWindow!)
        pw = max(16.0, half_w_full - hw)
        for sgn in (-1.0, 1.0):
            dt = sgn * (hw + pw * 0.5)
            add_col(b, (r_col_mid * ca - dt * sa, r_col_mid * sa + dt * ca, 0.5 * (z0 + z1)), (col_thick, pw, z1 - z0), yaw_deg=yaw_deg)
        if open_z0 > z0 + 2.0:
            add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (z0 + open_z0)), (col_thick, 2.0 * hw + 4.0, open_z0 - z0), yaw_deg=yaw_deg)
        if z1 > open_z1 + 2.0:
            add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (open_z1 + z1)), (col_thick, 2.0 * hw + 4.0, z1 - open_z1), yaw_deg=yaw_deg)
        return

    # True opening: left pier, right pier, optional sill below, lintel header above!
    a_lo, a_hi = a_mid - half_da, a_mid + half_da
    da_open = math.atan2(open_half_w_cm, r_in)
    da_open = min(da_open, half_da * 0.78)
    # Left & right masonry piers
    add_ring_wall_seg(b, f"{label}_L", r_in, r_out, a_lo, a_mid - da_open, z0, z1, mat=mat, inner_mat=inner_mat)
    add_ring_wall_seg(b, f"{label}_R", r_in, r_out, a_mid + da_open, a_hi, z0, z1, mat=mat, inner_mat=inner_mat)
    # Sill below opening
    if open_z0 > z0 + 2.0:
        add_ring_wall_seg(b, f"{label}_Sill", r_in, r_out, a_mid - da_open, a_mid + da_open, z0, open_z0, mat=mat, inner_mat=inner_mat)
    # Header above opening
    if z1 > open_z1 + 2.0:
        add_ring_wall_seg(b, f"{label}_Hdr", r_in, r_out, a_mid - da_open, a_mid + da_open, open_z1, z1, mat=mat, inner_mat=inner_mat)

    # Dressed stone surround trim (staggered proud -> zero coplanar Z-fighting!)
    jamb_w = 20.0 if square_doorway else 18.0
    place_local(f"{label}_JambL", 2.0, -(open_half_w_cm + jamb_w * 0.52), open_z0 + 1.0, open_z1 + (4.0 if square_doorway else 10.0), thick + 10.0, jamb_w, m="StoneFooting")
    place_local(f"{label}_JambR", 2.0, +(open_half_w_cm + jamb_w * 0.52), open_z0 + 1.0, open_z1 + (4.0 if square_doorway else 10.0), thick + 10.0, jamb_w, m="StoneFooting")
    if open_z0 > z0 + 15.0:
        place_local(f"{label}_SillCap", 4.0, 0.0, open_z0 - 14.0, open_z0 + 1.5, thick + 16.0, 2.0 * open_half_w_cm + 44.0, m="StoneFooting")

    if square_doorway:
        # Crisp rectangular flat stone entablature lintel + stepped cornice + keystone + dark-oak square door casing!
        span_tot = 2.0 * (open_half_w_cm + jamb_w + 10.0)
        place_local(f"{label}_SqLintel",   4.0, 0.0, open_z1 - 1.0,  open_z1 + 30.0, thick + 14.0, span_tot,       m="StoneFooting", bevel=0.8)
        place_local(f"{label}_SqCornice",  7.5, 0.0, open_z1 + 29.0, open_z1 + 41.0, thick + 20.0, span_tot + 18.0, m="StoneFooting", bevel=0.7)
        place_local(f"{label}_SqKeystone", 9.0, 0.0, open_z1 - 4.0,  open_z1 + 35.0, thick + 22.0, 34.0,            m="StoneFooting", bevel=0.6)
        # Inner weathered oak rectangular door casing (flush with 100% square door leaf!)
        cas_w = 8.0
        place_local(f"{label}_OakCasingL", -1.0, -(open_half_w_cm - cas_w * 0.45), open_z0 + 0.5, open_z1 - 0.5, 22.0, cas_w, m="DarkWood", bevel=0.3)
        place_local(f"{label}_OakCasingR", -1.0, +(open_half_w_cm - cas_w * 0.45), open_z0 + 0.5, open_z1 - 0.5, 22.0, cas_w, m="DarkWood", bevel=0.3)
        place_local(f"{label}_OakCasingT", -1.0, 0.0, open_z1 - cas_w, open_z1 + 0.5, 22.0, 2.0 * open_half_w_cm, m="DarkWood", bevel=0.3)
    else:
        # Pointed Gothic arch lintel hood on lancet windows & interior arches
        arch_h = min(52.0, (z1 - open_z1) * 0.72)
        if arch_h > 14.0:
            span_h = open_half_w_cm + jamb_w * 0.75
            for sgn in (-1.0, 1.0):
                p0 = Vector(((r_out + 7.5) * ca - (sgn * span_h) * sa, (r_out + 7.5) * sa + (sgn * span_h) * ca, open_z1 - 4.0))
                p1 = Vector(((r_out + 7.5) * ca, (r_out + 7.5) * sa, open_z1 + arch_h))
                b.beam(f"{label}_Arch{int(sgn)}", p0, p1, 16.0, 18.0, mat="StoneFooting", wear=0.02, endgrain=False)

    # Optional leaded Gothic window mullions + crystal translucent glass pane
    if add_glass:
        place_local(f"{label}_Glass", 0.0, 0.0, open_z0 + 4.0, open_z1 - 4.0, 4.0, 2.0 * open_half_w_cm - 4.0, m="WindowCasementGlass", bevel=0.0)
        if double_lancet:
            place_local(f"{label}_MulC", 2.0, 0.0, open_z0 + 2.0, open_z1 + 2.0, 24.0, 14.0, m="StoneFooting")
            for sub_t in (-open_half_w_cm * 0.5, +open_half_w_cm * 0.5):
                place_local(f"{label}_LeadV", 0.0, sub_t, open_z0 + 4.0, open_z1 - 4.0, 8.0, 3.6, m="CastIron", bevel=0.0)
        else:
            place_local(f"{label}_LeadV", 0.0, 0.0, open_z0 + 4.0, open_z1 - 4.0, 8.0, 3.6, m="CastIron", bevel=0.0)
        for hz in (0.33, 0.66):
            z_m = open_z0 + hz * (open_z1 - open_z0)
            place_local(f"{label}_LeadH", 0.0, 0.0, z_m - 1.8, z_m + 1.8, 8.0, 2.0 * open_half_w_cm - 4.0, m="CastIron", bevel=0.0)
        # Fixed lancet bay gets full apothem-sealed solid collider (zero corner gaps, zero camera clip!)
        add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (z0 + z1)), (col_thick, 2.0 * half_w_full, z1 - z0), yaw_deg=yaw_deg)
    else:
        # True walk-through doorway: sealed apothem colliders on left pier, right pier, optional sill, and lintel above!
        clear_hw = (open_half_w_cm - 6.0) if square_doorway else (open_half_w_cm + 1.0)
        pw = max(18.0, half_w_full - clear_hw)
        for sgn in (-1.0, 1.0):
            dt = sgn * (clear_hw + pw * 0.5)
            add_col(b, (r_col_mid * ca - dt * sa, r_col_mid * sa + dt * ca, 0.5 * (z0 + z1)), (col_thick, pw, z1 - z0), yaw_deg=yaw_deg)
        if open_z0 > z0 + 2.0:
            add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (z0 + open_z0)), (col_thick, 2.0 * clear_hw + 4.0, open_z0 - z0), yaw_deg=yaw_deg)
        if z1 > open_z1 + 4.0:
            add_col(b, (r_col_mid * ca, r_col_mid * sa, 0.5 * (open_z1 + z1)), (col_thick, 2.0 * clear_hw + 4.0, z1 - open_z1), yaw_deg=yaw_deg)


def add_x_railing_panel(b: pg.AssetBuilder, label, p0_cm, p1_cm, z_base, height=110.0, mat="Oak"):
    """Authentic medieval X-braced weathered oak balustrade panel matching References 1 & 2."""
    v0 = Vector((p0_cm[0], p0_cm[1], z_base))
    v1 = Vector((p1_cm[0], p1_cm[1], z_base))
    d = v1 - v0
    span = d.length
    if span < 12.0:
        return
    u = d.normalized()
    # Bottom rail & top chamfered handrail
    b.beam(f"{label}_Bot", v0 + Vector((0, 0, 12.0)), v1 + Vector((0, 0, 12.0)), 14.0, 12.0, mat=mat, wear=0.05)
    b.beam(f"{label}_Top", v0 + Vector((0, 0, height - 6.0)), v1 + Vector((0, 0, height - 6.0)), 18.0, 12.0, mat=mat, wear=0.04)
    # Corner posts
    b.beam(f"{label}_Post0", v0, v0 + Vector((0, 0, height + 2.0)), 16.0, 16.0, mat=mat, wear=0.04)
    # Divide span into 1 or 2 crisp X-braced bays
    n_bays = 2 if span > 180.0 else 1
    for i in range(n_bays):
        a0 = v0 + u * (span * i / n_bays)
        a1 = v0 + u * (span * (i + 1) / n_bays)
        if i > 0:
            b.beam(f"{label}_Mid{i}", a0 + Vector((0, 0, 10.0)), a0 + Vector((0, 0, height - 8.0)), 13.0, 13.0, mat=mat, wear=0.04)
        z_lo, z_hi = 16.0, height - 12.0
        b.beam(f"{label}_X1_{i}", a0 + Vector((0, 0, z_lo)) + u * 8.0, a1 + Vector((0, 0, z_hi)) - u * 8.0, 10.0, 9.0, mat=mat, wear=0.04)
        b.beam(f"{label}_X2_{i}", a0 + Vector((0, 0, z_hi)) + u * 8.0, a1 + Vector((0, 0, z_lo)) - u * 8.0, 10.0, 9.0, mat=mat, wear=0.04)
    # Box collider along railing (+14 cm post-overlap at corners -> zero corner gap!) for reliable Pawn blocking
    mid = 0.5 * (v0 + v1) + Vector((0, 0, height * 0.5))
    yaw_deg = math.degrees(math.atan2(d.y, d.x))
    add_col(b, (mid.x, mid.y, mid.z), (span + 14.0, 22.0, height), yaw_deg=yaw_deg)


def add_octagonal_floor_colliders(b: pg.AssetBuilder, r_max: float, z0: float, z1: float):
    """8 rotated overlapping rectangular boxes (regular 16-gon) inscribed strictly inside circle r_max:
    flat edges reach 0.9808 * r_max (1587 cm on R=1618 plaza -> ZERO edge floor pits!) while corners
    stay <= 1.000 * r_max (ZERO protrusion over exterior stairs!)."""
    zc = 0.5 * (z0 + z1)
    hz = z1 - z0
    w_long = r_max * 2.0 * math.cos(math.pi / 16.0)
    w_short = r_max * 2.0 * math.sin(math.pi / 16.0)
    for k in range(8):
        add_col(b, (0.0, 0.0, zc), (w_long, w_short, hz), yaw_deg=k * 22.5)


# =============================================================================
# S01: SM_Obs_MainBase (2-story Gothic stone drum + 3F open balcony + ring gear track)
# =============================================================================
def build_s01_main_base() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_MainBase", seed=101, ground_mud_cm=130.0)
    n_sides = 12
    da = math.tau / n_sides
    half_da = da * 0.5

    # Sub-plaza stone foundation skirt ONLY below Z = 0 -> zero overlap with 1F floor!
    add_solid_prism(b, "PlinthSubBase", 632.0, 622.0, -85.0, 0.0, sides=n_sides, mat="StoneFooting", top_mat="Flagstone", phase=half_da)
    # 1F Walkable Flagstone Floor Pad (tessellated 4 rings inside R = 516 cm, Z = 0..85 cm) + North & East threshold pads!
    add_solid_prism(b, "Floor1F", 516.0, 516.0, 0.0, 85.0, sides=n_sides, mat="Flagstone", top_mat="Flagstone", phase=half_da, radial_rings=4)
    add_octagonal_floor_colliders(b, 518.0, 0.0, 85.0)
    # Threshold flagstones strictly inside North (Bay 0) and East (Bay 3) doorway frames
    b.block("Thresh1F_N", (546.0, 0.0, 42.5), (72.0, 210.0, 85.0), mat="Flagstone", bevel_cm=0.4, segments=1)
    add_col(b, (546.0, 0.0, 42.5), (72.0, 210.0, 85.0))
    b.block("Thresh1F_E", (0.0, 546.0, 42.5), (176.0, 72.0, 85.0), mat="Flagstone", bevel_cm=0.4, segments=1)
    add_col(b, (0.0, 546.0, 42.5), (176.0, 72.0, 85.0))

    # Exterior-only stepped stone plinth skirt around wall perimeter (r_in=581..r_out=622, Z=0..120; SKIP Bay 0 North door & Bay 3 East turret!)
    for k in range(n_sides):
        if k in (0, 3):
            continue
        a_lo, a_hi = k * da - half_da, k * da + half_da
        add_ring_wall_seg(b, f"PlinthSkirt_{k}", 580.5, 620.0, a_lo, a_hi, 0.0, 84.0, mat="StoneFooting")
        add_ring_wall_seg(b, f"PlinthCap_{k}",   580.5, 604.0, a_lo, a_hi, 84.0, 118.0, mat="StoneFooting")

    # 1F North Front Entry Steps (5 wide weathered stone steps + cheek walls, +X face: X = 582..772 cm -> zero wall overlap!)
    for si in range(5):
        z_top = (si + 1) * 17.0
        x_lo = 582.0 + (4 - si) * 38.0
        x_hi = x_lo + 40.0
        w_st = 320.0 + (4 - si) * 16.0
        b.block(f"EntryStep_{si}", (0.5 * (x_lo + x_hi), 0.0, z_top * 0.5), (x_hi - x_lo, w_st, z_top), mat="Flagstone", bevel_cm=0.8, segments=1)
        add_col(b, (0.5 * (x_lo + x_hi), 0.0, z_top * 0.5), (x_hi - x_lo, w_st, z_top))
    for sgn in (-1.0, 1.0):
        b.block(f"CheekWall_{int(sgn)}", (678.0, sgn * 184.0, 56.0), (195.0, 38.0, 112.0), mat="StoneFooting", bevel_cm=1.0, segments=1)
        add_col(b, (678.0, sgn * 184.0, 56.0), (195.0, 38.0, 112.0))

    # 1F 12-sided stone drum (Z = 85..470 cm, R_in=512, R_out=580)
    # Bay 0 (+X, 0 deg): North Entry Portal (184x270 cm, Z=85..355)
    # Bay 3 (+Y, 90 deg): East Spiral Turret Archway (160x260 cm, Z=85..345)
    for k in range(n_sides):
        a_mid = k * da
        if k == 0:
            add_wall_bay_with_opening(b, f"W1F_{k}", 512.0, 580.0, a_mid, half_da, 85.0, 470.0,
                                      open_half_w_cm=92.0, open_z0=85.0, open_z1=355.0, add_glass=False, square_doorway=True)
        elif k == 3:
            add_wall_bay_with_opening(b, f"W1F_{k}", 512.0, 580.0, a_mid, half_da, 85.0, 470.0,
                                      open_half_w_cm=80.0, open_z0=85.0, open_z1=345.0, add_glass=False)
        elif k in (11, 2, 4):
            add_wall_bay_with_opening(b, f"W1F_{k}", 512.0, 580.0, a_mid, half_da, 85.0, 470.0, open_half_w_cm=0.0)
        else:
            add_wall_bay_with_opening(b, f"W1F_{k}", 512.0, 580.0, a_mid, half_da, 85.0, 470.0,
                                      open_half_w_cm=38.0, open_z0=185.0, open_z1=345.0, add_glass=True, double_lancet=False)

    # Interior 1F radial oak ceiling beams (strictly below Floor2F Z=472!)
    for k in range(6):
        a = k * math.pi / 6.0
        p0 = Vector((-506.0 * math.cos(a), -506.0 * math.sin(a), 452.0))
        p1 = Vector((506.0 * math.cos(a), 506.0 * math.sin(a), 452.0))
        b.beam(f"Joist1F_{k}", p0, p1, 24.0, 26.0, mat="Oak", wear=0.04)

    # Exterior-only stone stringcourse separating 1F & 2F (r_in=581..r_out=602; SKIP Bay 3 East turret & Bay 9 West skybridge!)
    for k in range(n_sides):
        if k in (3, 9):
            continue
        add_ring_wall_seg(b, f"Belt1F2F_{k}", 581.0, 602.0, k * da - half_da, k * da + half_da, 466.0, 494.0, mat="StoneFooting")

    # 2F Walkable Oak Floor (tessellated 4 rings inside R = 514 cm, Z = 472..495 cm -> smooth usage wear!)
    add_solid_prism(b, "Floor2F", 514.0, 514.0, 472.0, 495.0, sides=n_sides, mat="Oak", top_mat="Oak", phase=half_da, radial_rings=4)
    add_octagonal_floor_colliders(b, 514.0, 472.0, 495.0)
    # Threshold plate inside East 2F Spiral Turret doorway
    b.block("Thresh2F_E", (0.0, 546.0, 483.5), (170.0, 68.0, 23.0), mat="Oak", bevel_cm=0.3, segments=1)
    add_col(b, (0.0, 546.0, 483.5), (170.0, 68.0, 23.0))

    # 2F West interior oak steps from 2F Floor (+495) up to 2F Skybridge Deck (+560), strictly INSIDE R_in=512 (Y = -360..-504)!
    for si in range(4):
        zt = 495.0 + (si + 1) * 16.25
        y_hi = -364.0 - si * 34.0
        y_lo = y_hi - 34.0
        b.block(f"BridgeStep_{si}", (0.0, 0.5 * (y_lo + y_hi), 495.0 + (zt - 495.0) * 0.5), (176.0, 34.0, zt - 495.0), mat="Oak", bevel_cm=0.4, segments=1)
        add_col(b, (0.0, 0.5 * (y_lo + y_hi), 495.0 + (zt - 495.0) * 0.5), (176.0, 34.0, zt - 495.0))

    # 2F 12-sided stone drum (Z = 470..920 cm, R_in=512, R_out=576)
    # Bay 3 (+Y, 90 deg): Spiral Turret 2F Landing Portal (160x260 cm, Z=495..755)
    # Bay 9 (-Y, 270 deg): 2F Skybridge Portal (168x255 cm, sill Z=544 so BridgeDeck Z=548..560.6 clears 0 overlap!)
    for k in range(n_sides):
        a_mid = k * da
        if k == 3:
            add_wall_bay_with_opening(b, f"W2F_{k}", 512.0, 576.0, a_mid, half_da, 470.0, 920.0,
                                      open_half_w_cm=80.0, open_z0=495.0, open_z1=755.0, add_glass=False)
        elif k == 9:
            add_wall_bay_with_opening(b, f"W2F_{k}", 512.0, 576.0, a_mid, half_da, 470.0, 920.0,
                                      open_half_w_cm=84.0, open_z0=544.0, open_z1=810.0, add_glass=False)
        elif k in (2, 4):
            add_wall_bay_with_opening(b, f"W2F_{k}", 512.0, 576.0, a_mid, half_da, 470.0, 920.0, open_half_w_cm=0.0)
        else:
            # Precision parallel-cheek rectangular 2F Study window embrasures for interactive AColdSteelWindow casements!
            add_wall_bay_with_opening(b, f"W2F_{k}", 512.0, 576.0, a_mid, half_da, 470.0, 920.0,
                                      open_half_w_cm=66.0, open_z0=590.0, open_z1=795.0,
                                      add_glass=False, double_lancet=False, square_window=True)

    # 3F Widened Overhanging Circular Timber Observation Balcony + Continuous 3F Floor (R = 712 cm, Z = 920..955 cm!)
    # Stops cleanly at Y_main = +712 cm (1 cm clear of SpiralTurret inner stairwell at Y_main = +713 -> ZERO overlap!)
    add_solid_prism(b, "Deck3F", 708.0, 712.0, 920.0, 955.0, sides=24, mat="Oak", top_mat="Oak", radial_rings=5)
    add_octagonal_floor_colliders(b, 706.0, 920.0, 955.0)
    # 12 Carved Stepped Oak Corbel Brackets supporting widened 3F overhang (SKIP Bay 3 East turret!)
    for k in range(n_sides):
        a = k * da + half_da
        ca, sa = math.cos(a), math.sin(a)
        yaw = math.degrees(a)
        for tier, (z0_c, z1_c, r_proj) in enumerate(((805, 845, 616), (845, 885, 656), (885, 922, 700))):
            rc = 0.5 * (574.0 + r_proj)
            b.block(f"Corbel3F_{k}_{tier}", (rc * ca, rc * sa, 0.5 * (z0_c + z1_c)), (r_proj - 570.0, 26.0, z1_c - z0_c),
                    mat="Oak", rot_deg=(0, 0, yaw), bevel_cm=0.5, segments=1)
        b.beam(f"CorbelBrace_{k}", (576.0 * ca, 576.0 * sa, 815.0), (686.0 * ca, 686.0 * sa, 922.0), 18.0, 18.0, mat="Oak", wear=0.04)

    # 3F Outer X-Braced Oak Balustrade Railing (Z = 955..1068 cm, R = 696 cm; open at Bay 3 East for Spiral Turret exit!)
    for k in range(n_sides):
        if k == 3:
            continue
        a0 = k * da - half_da
        a1 = k * da + half_da
        p0 = (696.0 * math.cos(a0), 696.0 * math.sin(a0))
        p1 = (696.0 * math.cos(a1), 696.0 * math.sin(a1))
        add_x_railing_panel(b, f"Rail3F_{k}", p0, p1, 955.0, height=112.0, mat="Oak")
    # Return X-braced oak guardrails sealing the flanking 78 cm cliff gaps between Bay 3 balcony ends & SpiralTurret jambs!
    p_b3_r = (696.0 * math.cos(math.radians(75.0)), 696.0 * math.sin(math.radians(75.0)))
    p_b3_l = (696.0 * math.cos(math.radians(105.0)), 696.0 * math.sin(math.radians(105.0)))
    add_x_railing_panel(b, "Rail3F_TurretRetR", p_b3_r, (112.0, 717.0), 955.0, height=112.0, mat="Oak")
    add_x_railing_panel(b, "Rail3F_TurretRetL", (-112.0, 717.0), p_b3_l, 955.0, height=112.0, mat="Oak")

    # 3F Inner Circular Masonry Collar Drum (Z = 955..1195 cm, R_in=520, R_out=552) with 2 tall wide walk-through archways (NE & SW)
    n_col = 24
    da_c = math.tau / n_col
    half_dac = da_c * 0.5
    r_c_in = 520.0 * math.cos(half_dac) - 3.0
    r_c_out = 552.0 * math.cos(half_dac) + 2.0
    r_c_mid = 0.5 * (r_c_in + r_c_out)
    c_thick = r_c_out - r_c_in
    c_w = 2.0 * r_c_out * math.tan(half_dac) + 6.0
    for k in range(n_col):
        a_lo, a_hi = k * da_c, (k + 1) * da_c
        a_mid = 0.5 * (a_lo + a_hi)
        if k in (2, 3, 14, 15):
            # Arch header at Z = 1173..1195 -> leaves 218 cm full clear height & 280 cm clear width!
            add_ring_wall_seg(b, f"CollarHdr_{k}", 520.0, 552.0, a_lo, a_hi, 1173.0, 1195.0, mat="StoneFooting", inner_mat="Limewash")
            add_col(b, (r_c_mid * math.cos(a_mid), r_c_mid * math.sin(a_mid), 1184.0), (c_thick, c_w, 22.0), yaw_deg=math.degrees(a_mid))
        else:
            add_ring_wall_seg(b, f"CollarWall_{k}", 520.0, 552.0, a_lo, a_hi, 955.0, 1195.0, mat="StoneFooting", inner_mat="Limewash")
            add_col(b, (r_c_mid * math.cos(a_mid), r_c_mid * math.sin(a_mid), 1075.0), (c_thick, c_w, 240.0), yaw_deg=math.degrees(a_mid))

    # TRUE-CIRCULAR FIXED CAST-IRON ROLLER TRACK & EXPOSED 96-TOOTH COGGED RING GEAR (Z = 1195..1260 cm, Ø 11.4 m!)
    add_cylinder_ring(b, "TrackLowerPlate", 522.0, 594.0, 1195.0, 1217.0, sides=48, mat="CastIron")
    add_cylinder_ring(b, "TrackWeb",        538.0, 578.0, 1217.0, 1247.0, sides=48, mat="CastIron")
    add_cylinder_ring(b, "TrackUpperRail",  532.0, 586.0, 1247.0, 1261.0, sides=48, mat="CastIron")
    # Solid 12-segment ring collider sealing the cast-iron dome roller track (Z=1195..1261)
    for tk in range(12):
        ta = tk * math.tau / 12.0
        add_col(b, (554.0 * math.cos(ta), 554.0 * math.sin(ta), 1228.0), (74.0, 326.0, 66.0), yaw_deg=math.degrees(ta))
    n_teeth = 96
    for ti in range(n_teeth):
        a = ti * math.tau / n_teeth
        ca, sa = math.cos(a), math.sin(a)
        b.block(f"GearTooth_{ti}", (588.0 * ca, 588.0 * sa, 1232.0), (16.0, 15.0, 22.0),
                mat="CastIron", rot_deg=(0, 0, math.degrees(a)), bevel_cm=0.3, segments=1)
    for ri in range(12):
        a = ri * math.tau / 12.0 + math.pi / 12.0
        ca, sa = math.cos(a), math.sin(a)
        yaw = math.degrees(a)
        b.block(f"RollerBogie_{ri}", (584.0 * ca, 584.0 * sa, 1241.0), (24.0, 44.0, 34.0), mat="CastIron", rot_deg=(0, 0, yaw), bevel_cm=0.5, segments=1)
        b.lathe(f"RollerAxle_{ri}", (596.0 * ca, 596.0 * sa, 1241.0), [(-4, 7), (5, 7), (7, 4)], mat="Brass", axis="X", rot_deg=(0, 0, yaw), sides=10)

    # Central Octagonal Stone-and-Oak Telescope Pier inside 3F Dome Chamber (Z = 955..1313 cm)
    add_solid_prism(b, "PierStep1", 220.0, 220.0, 955.0, 982.0, sides=8, mat="StoneFooting", top_mat="Oak", phase=math.pi / 8.0)
    add_solid_prism(b, "PierStep2", 175.0, 175.0, 982.0, 1012.0, sides=8, mat="StoneFooting", top_mat="Oak", phase=math.pi / 8.0)
    add_solid_prism(b, "PierBody",  136.0, 114.0, 1012.0, 1281.0, sides=8, mat="DarkWood", top_mat="CastIron", phase=math.pi / 8.0)
    add_solid_prism(b, "PierCap",   128.0, 122.0, 1281.0, 1313.0, sides=8, mat="CastIron", top_mat="Brass", phase=math.pi / 8.0)
    add_col(b, (0, 0, 1134.0), (235.0, 235.0, 358.0))

    # Operator Brass Control Pedestal & Hand-Crank Wheel Stand on North-East side of pier (X=+185, Y=+80, Z=955..1095 cm)
    b.block("CtrlPedBase", (185.0, 80.0, 965.0), (54.0, 54.0, 20.0), mat="CastIron", bevel_cm=0.8, segments=1)
    b.lathe("CtrlColumn", (185.0, 80.0, 975.0), [(0, 14), (45, 11), (82, 13), (95, 18)], mat="CastIron", axis="Z", sides=12)
    b.block("CtrlGearBox", (185.0, 80.0, 1080.0), (36.0, 34.0, 24.0), mat="Brass", rot_deg=(0, -25, 22), bevel_cm=0.5, segments=1)
    w_pts = [(185.0 + 18.0 + 22.0 * math.cos(t), 80.0 + 22.0 * math.sin(t), 1094.0 + 9.0 * math.cos(t)) for t in np.linspace(0, math.tau, 24, endpoint=False)]
    sec_r = [(2.6 * math.cos(a), 2.6 * math.sin(a)) for a in np.linspace(0, math.tau, 8, endpoint=False)]
    b.sweep_section("CtrlWheelRim", w_pts, sec_r, mat="Brass", cyclic=True)
    add_col(b, (185.0, 80.0, 1025.0), (54.0, 54.0, 140.0))

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.25), profile="main_base")


# =============================================================================
# S05: SM_Obs_RotatingGlassDome (360-deg coaxial rotating ribbed leaded-glass dome!)
# Pivot strictly at (0, 0, 0) -> placed at (MX, MY, Z=+1235 cm)
# =============================================================================
def build_s05_rotating_glass_dome() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_RotatingGlassDome", seed=105, ground_mud_cm=0.0)

    # Hemispherical-ogive dome curve matching V3 hero concept 1:1 (R_base = 572 cm, H_apex = 745 cm!)
    def dome_rz(t: float):
        ang = t * math.pi * 0.5
        r = 572.0 * (math.cos(ang) ** 0.78)
        z = 745.0 * (math.sin(ang) ** 0.90)
        return max(34.0, r), z

    # Bottom rotating cast-iron flange collar & inner gear guide (Z = 0..36 cm)
    add_cylinder_ring(b, "DomeRotCollar", 542.0, 584.0, 0.0, 36.0, sides=48, mat="CastIron")
    # Top cast-iron crown ring for Meshy M02_Finial (Z = 735..768 cm, R = 52 cm)
    add_solid_prism(b, "DomeCrownRing", 58.0, 44.0, 730.0, 768.0, sides=16, mat="CastIron", top_mat="Brass")

    # Meridian observation slit on +X face: open angle range [-slit_da .. +slit_da] (~160 cm wide at equator -> +/-16 deg!)
    slit_half_ang = math.radians(16.0)
    n_ribs = 16
    rib_sec = [(-5.5, -7.5), (5.5, -7.5), (6.5, 7.5), (-6.5, 7.5)]
    mull_sec = [(-2.4, -3.2), (2.4, -3.2), (2.4, 3.2), (-2.4, 3.2)]

    # 1. Curved forged-iron meridian ribs (skip ribs strictly inside the open +X meridian slit!)
    slit_t_top = 0.90  # slit runs from t=0 (Z=0) up to t=0.90 (Z=695 cm), allowing +10..+75 deg giant telescope pitch!
    rib_angles = []
    # Explicit slit-edge heavy iron structural frame rails at +/- slit_half_ang
    for sgn in (-1.0, 1.0):
        a = sgn * slit_half_ang
        pts = []
        for i in range(25):
            r, z = dome_rz(i / 24.0)
            pts.append((r * math.cos(a), r * math.sin(a), z))
        b.sweep_section(f"SlitFrameRail_{int(sgn)}", pts, [(-8.0, -10.0), (8.0, -10.0), (8.0, 10.0), (-8.0, 10.0)], mat="CastIron")
        rib_angles.append(a)

    # Remaining radial ribs around the 328-deg glazed dome shell
    n_glazed_bays = 14
    a_start = slit_half_ang
    a_span = math.tau - 2.0 * slit_half_ang
    bay_angles = [a_start + i * a_span / n_glazed_bays for i in range(n_glazed_bays + 1)]

    for bi, a in enumerate(bay_angles[1:-1], 1):
        pts = []
        for i in range(25):
            r, z = dome_rz(i / 24.0)
            pts.append((r * math.cos(a), r * math.sin(a), z))
        b.sweep_section(f"MeridianRib_{bi}", pts, rib_sec, mat="CastIron")

    # 2. Horizontal forged-iron purlin rings (stopping cleanly at slit frame rails!)
    ring_ts = [0.18, 0.36, 0.54, 0.72, 0.86]
    for ri, t_val in enumerate(ring_ts):
        r, z = dome_rz(t_val)
        if t_val >= slit_t_top:
            # Full closed ring above slit header
            pts = [(r * math.cos(k * math.tau / 40.0), r * math.sin(k * math.tau / 40.0), z) for k in range(40)]
            b.sweep_section(f"PurlinRing_{ri}", pts, [(-5.0, -6.5), (5.0, -6.5), (5.0, 6.5), (-5.0, 6.5)], mat="CastIron", cyclic=True)
        else:
            pts = [(r * math.cos(a_start + (k / 36.0) * a_span), r * math.sin(a_start + (k / 36.0) * a_span), z) for k in range(37)]
            b.sweep_section(f"PurlinArc_{ri}", pts, [(-4.5, -6.0), (4.5, -6.0), (4.5, 6.0), (-4.5, 6.0)], mat="CastIron", cyclic=False)

    # Slit top header arch beam at t = slit_t_top
    r_sh, z_sh = dome_rz(slit_t_top)
    sh_pts = [(r_sh * math.cos(-slit_half_ang + (k / 8.0) * 2.0 * slit_half_ang),
               r_sh * math.sin(-slit_half_ang + (k / 8.0) * 2.0 * slit_half_ang), z_sh) for k in range(9)]
    b.sweep_section("SlitHeader", sh_pts, [(-7.5, -9.5), (7.5, -9.5), (7.5, 9.5), (-7.5, 9.5)], mat="CastIron")

    # Fine vertical intermediate leaded-glass muntin bars inside each glazed bay (2 per bay for authentic cathedral leaded-glass rhythm!)
    for bi in range(n_glazed_bays):
        for sub_f in (0.333, 0.667):
            a_m = bay_angles[bi] + sub_f * (bay_angles[bi + 1] - bay_angles[bi])
            pts = [(dome_rz(i / 18.0)[0] * math.cos(a_m), dome_rz(i / 18.0)[0] * math.sin(a_m), dome_rz(i / 18.0)[1]) for i in range(19)]
            b.sweep_section(f"Muntin_{bi}_{int(sub_f*10)}", pts, mull_sec, mat="CastIron")

    # 3. Watertight Curved Leaded-Glass Shell (dedicated DomeGlass slot -> thick 3.2 cm solid curved glass sheet!)
    t_steps = 16
    ts_g = [i / t_steps for i in range(t_steps + 1)]
    # Build solid watertight double-sided shell over the glazed arc [a_start .. a_start + a_span]
    n_ang = n_glazed_bays * 2
    angs_g = [a_start + (k / n_ang) * a_span for k in range(n_ang + 1)]
    thick_g = 3.2
    verts = []
    # Outer surface vertices: (t_steps+1) x (n_ang+1), then Inner surface vertices
    for surf in (0, 1):
        dr = +thick_g * 0.5 if surf == 0 else -thick_g * 0.5
        for ti, tv in enumerate(ts_g):
            r, z = dome_rz(tv)
            r_s = max(24.0, r + dr)
            for a in angs_g:
                verts.append((r_s * math.cos(a), r_s * math.sin(a), z))
    stride_t = n_ang + 1
    off_in = (t_steps + 1) * stride_t
    faces = []
    for ti in range(t_steps):
        for ai in range(n_ang):
            # Outer quad
            v00 = ti * stride_t + ai
            v01 = v00 + 1
            v10 = (ti + 1) * stride_t + ai
            v11 = v10 + 1
            faces.append((v00, v01, v11, v10))
            # Inner quad (reversed winding)
            i00, i01, i10, i11 = off_in + v00, off_in + v01, off_in + v10, off_in + v11
            faces.append((i00, i10, i11, i01))
    # Cap all 4 perimeter boundary edges so the curved glass shell is 100% watertight (0 open edges!)
    for ai in range(n_ang):
        # Bottom edge (ti = 0)
        v0, v1 = ai, ai + 1
        faces.append((v0, off_in + v0, off_in + v1, v1))
        # Top crown edge (ti = t_steps)
        t0 = t_steps * stride_t + ai
        t1 = t0 + 1
        faces.append((t0, t1, off_in + t1, off_in + t0))
    for ti in range(t_steps):
        # Slit left edge (ai = 0)
        l0, l1 = ti * stride_t, (ti + 1) * stride_t
        faces.append((l0, l1, off_in + l1, off_in + l0))
        # Slit right edge (ai = n_ang)
        r0, r1 = ti * stride_t + n_ang, (ti + 1) * stride_t + n_ang
        faces.append((r0, off_in + r0, off_in + r1, r1))

    glass_obj = b._new_mesh_obj("DomeGlassShell", verts, faces, "DomeGlass")
    b._bake_smooth(glass_obj, 55.0)
    b._uv_box(glass_obj, long_axis=2)

    # Also glaze the small triangular cap ABOVE the slit header (t = slit_t_top .. 1.0)
    ts_cap = [slit_t_top + (i / 4.0) * (1.0 - slit_t_top) for i in range(5)]
    angs_cap = [-slit_half_ang + (k / 4.0) * (2.0 * slit_half_ang) for k in range(5)]
    cv = []
    for surf in (0, 1):
        dr = +1.6 if surf == 0 else -1.6
        for tv in ts_cap:
            r, z = dome_rz(tv)
            r_s = max(24.0, r + dr)
            for a in angs_cap:
                cv.append((r_s * math.cos(a), r_s * math.sin(a), z))
    st_c = 5
    oi_c = 5 * 5
    cf = []
    for ti in range(4):
        for ai in range(4):
            v00 = ti * st_c + ai
            cf.append((v00, v00 + 1, v00 + st_c + 1, v00 + st_c))
            i00 = oi_c + v00
            cf.append((i00, i00 + st_c, i00 + st_c + 1, i00 + 1))
    for ai in range(4):
        cf.append((ai, oi_c + ai, oi_c + ai + 1, ai + 1))
        t0 = 4 * st_c + ai
        cf.append((t0, t0 + 1, oi_c + t0 + 1, oi_c + t0))
    for ti in range(4):
        l0, l1 = ti * st_c, (ti + 1) * st_c
        cf.append((l0, l1, oi_c + l1, oi_c + l0))
        r0, r1 = ti * st_c + 4, (ti + 1) * st_c + 4
        cf.append((r0, oi_c + r0, oi_c + r1, r1))
    cap_obj = b._new_mesh_obj("DomeSlitCapGlass", cv, cf, "DomeGlass")
    b._bake_smooth(cap_obj, 55.0)
    b._uv_box(cap_obj, long_axis=2)

    # Twin split open iron-and-glass sliding shutter panels parked symmetrically outside slit rails (+/- 18..28 deg)
    for sgn in (-1.0, 1.0):
        a_sh = sgn * math.radians(22.0)
        pts_sh = [((dome_rz(i / 14.0)[0] + 13.0) * math.cos(a_sh), (dome_rz(i / 14.0)[0] + 13.0) * math.sin(a_sh), dome_rz(i / 14.0)[1]) for i in range(13)]
        b.sweep_section(f"OpenShutter_{int(sgn)}", pts_sh, [(-4.0, -34.0), (4.0, -34.0), (4.0, 34.0), (-4.0, 34.0)], mat="CastIron")

    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# P01a: SM_Obs_TelescopeYaw (360-deg equatorial fork yoke + spoked brass setting circles)
# Pivot at trunnion center (0, 0, 0) -> placed at (MX, MY, Z=+1400 cm)
# =============================================================================
def build_p01a_telescope_yaw() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_TelescopeYaw", seed=108, ground_mud_cm=0.0)

    # Rotating cast-iron azimuth turntable sitting flush on central pier top (local Z = -114..-84 cm)
    add_solid_prism(b, "AzTurntable", 122.0, 110.0, -116.0, -84.0, sides=24, mat="CastIron", top_mat="Brass")
    add_cylinder_ring(b, "AzBrassRing", 96.0, 116.0, -86.0, -75.0, sides=32, mat="Brass")
    # Heavy flared fork yoke base beam spanning Y = -66..+66 cm
    b.block("YokeCrossBeam", (0.0, 0.0, -64.0), (58.0, 146.0, 30.0), mat="CastIron", bevel_cm=1.2, segments=2)

    # Twin curved cast-iron fork arms rising up to trunnion bearings at (0, +/-62, 0)
    for sgn in (-1.0, 1.0):
        arm_pts = [
            (0.0, sgn * 60.0, -64.0),
            (0.0, sgn * 70.0, -40.0),
            (0.0, sgn * 70.0, -14.0),
            (0.0, sgn * 62.0, 8.0),
        ]
        b.sweep_section(f"ForkArm_{int(sgn)}", arm_pts, [(-18.0, -11.0), (18.0, -11.0), (18.0, 11.0), (-18.0, 11.0)], mat="CastIron")
        # Brass trunnion bearing cap at (0, +/-62, 0)
        b.lathe(f"TrunnionBearing_{int(sgn)}", (0.0, sgn * 62.0, 0.0),
                [(-14, 20), (-12, 23), (12, 23), (14, 19)], mat="Brass", axis="Y", sides=16)

    # Twin large spoked antique brass setting circles / altitude drive gears (Ø 124 cm) flanking yoke!
    ring_sec = [(-3.6, -5.5), (3.6, -5.5), (3.6, 5.5), (-3.6, 5.5)]
    for sgn in (-1.0, 1.0):
        yc = sgn * 52.0
        g_pts = [(62.0 * math.cos(t), yc, 62.0 * math.sin(t)) for t in np.linspace(0, math.tau, 32, endpoint=False)]
        b.sweep_section(f"SettingCircle_{int(sgn)}", g_pts, ring_sec, mat="Brass", cyclic=True)
        for sp in range(6):
            a = sp * math.pi / 3.0
            b.beam(f"WheelSpoke_{int(sgn)}_{sp}", (0.0, yc, 0.0), (60.0 * math.cos(a), yc, 60.0 * math.sin(a)), 6.0, 6.0, mat="Brass", wear=0.02, endgrain=False)

    # Rear brass worm-gear drive housing + counterweight rod + brass elevation handwheel
    b.block("WormDriveBox", (-44.0, 0.0, -52.0), (42.0, 46.0, 32.0), mat="Brass", bevel_cm=0.6, segments=1)
    b.beam("CounterRod", (0.0, 0.0, -54.0), (-102.0, 0.0, -82.0), 9.0, 9.0, mat="CastIron", wear=0.01, endgrain=False)
    b.lathe("CounterWeight1", (-84.0, 0.0, -76.0), [(-14, 23), (14, 23)], mat="Brass", axis="X", sides=18)
    b.lathe("CounterWeight2", (-104.0, 0.0, -83.0), [(-10, 19), (10, 19)], mat="CastIron", axis="X", sides=18)

    add_col(b, (0, 0, -55.0), (165.0, 150.0, 130.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# P01b: SM_Obs_TelescopeTube (Monumental L=7.45m stepped brass refracting barrel boldly protruding out dome slit!)
# Pivot strictly at trunnion (0, 0, 0); +X optical axis aims straight out +X dome slit!
# =============================================================================
def build_p01b_telescope_tube() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_TelescopeTube", seed=109, ground_mud_cm=0.0)

    # Enlarged monumental stepped oxidized-brass optical tube: X = -155 cm (eyepiece) -> +590 cm (dew shield), total L = 745 cm!
    profile = [
        (-155.0, 8.0),   # Eyepiece cup
        (-146.0, 10.5),
        (-130.0, 10.5),  # Brass drawtube
        (-125.0, 16.5),
        (-92.0, 19.0),   # Tapered rear housing
        (-88.0, 25.0),   # Rear brass ring flange
        (-80.0, 23.5),
        (25.0, 29.0),    # Main cradle midsection
        (32.0, 32.5),    # Step collar
        (42.0, 30.5),
        (235.0, 34.5),   # Mid brass tube
        (242.0, 38.0),   # Mid flange ring
        (252.0, 36.0),
        (465.0, 39.0),   # Front objective cell
        (472.0, 43.5),   # Heavy objective lens cell ring
        (492.0, 42.5),
        (582.0, 44.2),   # Bold flared brass dew shield protruding cleanly out the dome slit!
        (590.0, 46.5),
        (590.0, 40.5),   # Inner lip return
        (510.0, 39.0),   # Recessed dew shield bore
        (510.0, 0.0),    # Solid backing cap behind optical lens
    ]
    b.lathe("MainBrassBarrel", (0.0, 0.0, 0.0), profile, mat="Brass", axis="X", sides=32)

    # Gleaming convex optical glass objective lens seated inside dew shield at X = +512 cm!
    lens_prof = [(512.0, 0.0), (512.0, 38.8), (522.0, 38.2), (531.0, 26.0), (535.0, 0.0)]
    b.lathe("ObjectiveLens", (0.0, 0.0, 0.0), lens_prof, mat="OpticLens", axis="X", sides=28)

    # Forged-iron mounting saddle collar & trunnion pins around X = 0
    b.lathe("CradleCollar", (0.0, 0.0, 0.0), [(-36, 30.5), (-30, 34.5), (30, 34.5), (36, 30.5)], mat="CastIron", axis="X", sides=28)
    b.lathe("TrunnionAxis", (0.0, 0.0, 0.0), [(-66, 10.5), (66, 10.5)], mat="CastIron", axis="Y", sides=14)

    # Forged-iron & brass structural clamping bands along barrel
    for bx, br in ((-36.0, 27.2), (130.0, 32.8), (355.0, 37.8), (535.0, 43.6)):
        b.lathe(f"BrassBand_{int(bx)}", (0.0, 0.0, 0.0), [(bx - 5.5, br), (bx, br + 2.6), (bx + 5.5, br)], mat="CastIron", axis="X", sides=28)

    # Brass rack-and-pinion focusing knobs at eyepiece (X = -118 cm)
    b.lathe("FocusShaft", (-118.0, 0.0, -16.0), [(-28, 3.0), (28, 3.0)], mat="Brass", axis="Y", sides=10)
    for sgn in (-1.0, 1.0):
        b.lathe(f"FocusKnob_{int(sgn)}", (-118.0, sgn * 28.0, -16.0), [(-3.5, 9.0), (3.5, 9.0)], mat="Brass", axis="Y", sides=14)

    # Parallel Upper Antique Brass Finder Scope (L = 330 cm, mounted at Z = +55 cm above main barrel!)
    f_prof = [
        (-55.0, 4.5), (-44.0, 6.2), (75.0, 8.2), (80.0, 9.8), (86.0, 9.0),
        (230.0, 11.2), (236.0, 13.0), (275.0, 13.4), (278.0, 14.5), (278.0, 11.0), (248.0, 10.4), (248.0, 0.0)
    ]
    b.lathe("FinderScope", (0.0, 0.0, 55.0), f_prof, mat="Brass", axis="X", sides=20)
    b.lathe("FinderLens", (0.0, 0.0, 55.0), [(250.0, 0.0), (250.0, 10.2), (256.0, 0.0)], mat="OpticLens", axis="X", sides=16)
    for bx in (-10.0, 185.0):
        b.beam(f"FinderBracket_{int(bx)}", (bx, 0.0, 30.0), (bx, 0.0, 52.0), 9.0, 13.0, mat="CastIron", wear=0.01, endgrain=False)

    add_col(b, (215.0, 0.0, 12.0), (745.0, 92.0, 110.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.25))


# =============================================================================
# S02: SM_Obs_SpiralTurret (Wide 142cm walkable 56-step spiral stair + 1F/2F stone connector vestibule + slate spire!)
# Pivot at (0, 0, 0) -> placed at (-320, +1215, 0) (Y_main = +875 cm -> stairwell -Y edge at +713 cm, 0 overlap with Deck3F=712!)
# =============================================================================
def build_s02_spiral_turret() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_SpiralTurret", seed=102, ground_mud_cm=120.0)

    r_in, r_out = 162.0, 196.0
    # Solid footing plinth strictly below 1F floor (Z = -85..85 cm)
    add_solid_prism(b, "TurretPlinth", 214.0, 200.0, -85.0, 85.0, sides=16, mat="StoneFooting", top_mat="Flagstone")
    add_octagonal_floor_colliders(b, 198.0, -40.0, 85.0)

    # Cylindrical masonry shaft Z = 85..1195 cm (16 segments; -Y West k=11,12,13 completely clear at 1F/2F/3F!)
    n_seg = 16
    da = math.tau / n_seg
    half_da_t = da * 0.5
    # Exact flat-face apothem wall colliders (r_in_flat=158.89 -> r_col_in=156.4, corner-overlapping width=83.3 cm!)
    r_t_in = r_in * math.cos(half_da_t) - 2.5
    r_t_out = r_out * math.cos(half_da_t) + 2.0
    r_t_mid = 0.5 * (r_t_in + r_t_out)
    t_thick = r_t_out - r_t_in
    t_col_w = 2.0 * r_t_out * math.tan(half_da_t) + 6.0
    for k in range(n_seg):
        a_lo, a_hi = k * da - half_da_t, k * da + half_da_t
        a_mid = k * da
        gaps = []
        if k in (11, 12, 13):  # Generous -Y portals into Main Observatory: 1F(85..345), 2F(495..755), 3F(955..1195)!
            gaps.append((85.0, 345.0))
            gaps.append((495.0, 755.0))
            gaps.append((955.0, 1195.0))
        elif k in (0, 4, 8):   # Clean open medieval stone embrasure windows (no misaligned flat glass panes!)
            gaps.append((215.0, 315.0))
            gaps.append((565.0, 665.0))
            gaps.append((830.0, 925.0))
        z_cur = 85.0
        for g0, g1 in sorted(gaps):
            if g0 > z_cur + 2.0:
                add_ring_wall_seg(b, f"TurWall_{k}_{int(z_cur)}", r_in, r_out, a_lo, a_hi, z_cur, g0, mat="StoneWall", inner_mat="Limewash")
                add_col(b, (r_t_mid * math.cos(a_mid), r_t_mid * math.sin(a_mid), 0.5 * (z_cur + g0)), (t_thick, t_col_w, g0 - z_cur), yaw_deg=math.degrees(a_mid))
            if k in (0, 4, 8):
                # Open-air stone window embrasure: chamfered dressed-stone sill & lintel trim, ZERO flat glass blocking view!
                # Flanking walls (k-1, k+1) leave ~55 cm clear horizontal slit (< 68 cm player capsule diameter -> cannot fall out!).
                add_ring_wall_seg(b, f"TurOpenSill_{k}_{int(g0)}", r_in - 1.5, r_out + 3.0, a_lo, a_hi, g0 - 5.0, g0 + 2.0, mat="StoneFooting")
                add_ring_wall_seg(b, f"TurOpenHdr_{k}_{int(g1)}",  r_in - 1.5, r_out + 3.0, a_lo, a_hi, g1 - 2.0, g1 + 5.0, mat="StoneFooting")
            z_cur = max(z_cur, g1)
        if 1195.0 > z_cur + 2.0:
            add_ring_wall_seg(b, f"TurWall_{k}_{int(z_cur)}", r_in, r_out, a_lo, a_hi, z_cur, 1195.0, mat="StoneWall", inner_mat="Limewash")
            add_col(b, (r_t_mid * math.cos(a_mid), r_t_mid * math.sin(a_mid), 0.5 * (z_cur + 1195.0)), (t_thick, t_col_w, 1195.0 - z_cur), yaw_deg=math.degrees(a_mid))

    # Decorative stone belt courses strictly on EXTERIOR non-doorway arcs (SKIP k=10..14 -> ZERO horizontal bar across doorways!)
    for bz in (365.0, 775.0, 1170.0):
        for k in range(n_seg):
            if k in (10, 11, 12, 13, 14):
                continue
            add_ring_wall_seg(b, f"TurBelt_{int(bz)}_{k}", 196.5, 212.0, k * da - half_da_t, k * da + half_da_t, bz, bz + 22.0, mat="StoneFooting")

    # 1F & 2F Enclosed Gothic Stone Vestibule Neck joining Turret (-Y = -162) cleanly to MainBase wall (-Y = -345 -> Y_main=530)!
    # Extended cleanly into turret curve (vest_y1=-132 at |X|>=82) -> ZERO vertical corner collision cracks!
    # Clear interior passage width = 164 cm (X = -82..+82), height = 260 cm!
    vest_y0, vest_y1 = -345.0, -132.0
    vest_yc = 0.5 * (vest_y0 + vest_y1)
    vest_len = vest_y1 - vest_y0
    fl_y0, fl_y1 = -322.0, -158.0
    fl_yc, fl_len = 0.5 * (fl_y0 + fl_y1), fl_y1 - fl_y0
    # 1F vestibule base, floor (Z=85.4), side walls (X=+/-98, Z=85..922), 2F floor (Z=472..495.4), ceiling (Z=878..922)
    b.block("VestBase", (0.0, fl_yc, 42.7), (232.0, fl_len, 85.4), mat="StoneFooting", bevel_cm=0.5, segments=1)
    add_col(b, (0.0, fl_yc, 42.7), (232.0, fl_len, 85.4))
    b.block("VestFloor2F", (0.0, fl_yc, 483.7), (228.0, fl_len, 23.4), mat="Flagstone", bevel_cm=0.4, segments=1)
    add_col(b, (0.0, fl_yc, 483.7), (228.0, fl_len, 23.4))
    b.block("VestRoof2F", (0.0, vest_yc, 900.0), (232.0, vest_len, 44.0), mat="StoneWall", bevel_cm=0.5, segments=1)
    add_col(b, (0.0, vest_yc, 900.0), (232.0, vest_len, 44.0))
    for sgn in (-1.0, 1.0):
        b.block(f"VestWall_{int(sgn)}", (sgn * 98.0, vest_yc, 502.0), (32.0, vest_len, 836.0), mat="StoneWall", bevel_cm=0.4, segments=1)
        add_col(b, (sgn * 98.0, vest_yc, 502.0), (32.0, vest_len, 836.0))
    # 3F Flat Threshold Plate bridging Turret 3F landing (-Y=-162) cleanly onto MainBase 3F balcony (Y_main=+712 -> Y_tur=-163)!
    b.block("VestFloor3F", (0.0, -166.0, 945.4), (176.0, 38.0, 20.8), mat="Flagstone", bevel_cm=0.4, segments=1)
    add_col(b, (0.0, -166.0, 945.4), (176.0, 38.0, 20.8))

    # 3F Square Stone Portal Frame & Carved Dark Oak Door Casing (for lockable MountainObservatory_LabDoor3F!)
    # Clear doorway opening: X in [-69.5..+69.5] (139.0 cm wide), Z in [956.0..1182.0] (226.0 cm tall) at Y_tur = -170.0 cm!
    # Solid flanking stone jamb piers & top lintel seal 100% of k=11..13 opening so players cannot bypass the locked 3F door!
    for sgn in (-1.0, 1.0):
        b.block(f"Portal3F_StoneJamb_{int(sgn)}", (sgn * 93.0, -158.0, 1075.0), (46.0, 50.0, 240.0), mat="StoneWall", bevel_cm=0.5, segments=1)
        add_col(b, (sgn * 93.0, -158.0, 1075.0), (46.0, 50.0, 240.0))
        b.block(f"Portal3F_OakJamb_{int(sgn)}", (sgn * 72.5, -170.0, 1070.0), (6.0, 28.0, 229.0), mat="DarkWood", bevel_cm=0.4, segments=1)
        add_col(b, (sgn * 72.5, -170.0, 1070.0), (6.0, 28.0, 229.0))
    b.block("Portal3F_StoneLintel", (0.0, -158.0, 1191.0), (220.0, 50.0, 16.0), mat="StoneFooting", bevel_cm=0.5, segments=1)
    add_col(b, (0.0, -158.0, 1191.0), (220.0, 50.0, 16.0))
    b.block("Portal3F_OakHeader", (0.0, -170.0, 1185.5), (151.0, 28.0, 7.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    add_col(b, (0.0, -170.0, 1185.5), (151.0, 28.0, 7.0))
    b.block("Portal3F_OakSill", (0.0, -170.0, 956.4), (148.0, 26.0, 1.4), mat="DarkWood", bevel_cm=0.2, segments=1)

    # Central dressed-stone newel column rising cleanly to Z=1068 cm with carved cap anchoring the 3F stone balustrade!
    add_solid_prism(b, "NewelColumn", 20.0, 20.0, 85.0, 1054.0, sides=12, mat="StoneFooting")
    add_solid_prism(b, "NewelCap",    24.5, 22.0, 1054.0, 1068.0, sides=12, mat="StoneFooting", top_mat="StoneFooting")
    add_col(b, (0, 0, 576.5), (34.0, 34.0, 983.0))

    # 3F Door Landing Dressed-Stone Balustrade sealing the 301.5-deg (+X) stairwell drop-off edge between NewelColumn & Portal3F_StoneJamb_+1!
    # Positioned strictly on the drop-off side (301.5 deg) -> keeps full R=34 capsule clearance (+4.1 cm margin at (0,-92))
    # while embedding solidly into both NewelColumn (R=20) & Portal3F_StoneJamb_+1 (X=70..116, Y=-183..-133)!
    rail_deg = 301.5
    rail_rad = math.radians(rail_deg)
    rc_a, rs_a = math.cos(rail_rad), math.sin(rail_rad)
    r_b0, r_b1 = 14.0, 166.0
    r_bm = 0.5 * (r_b0 + r_b1)
    b_span = r_b1 - r_b0
    # 1) Molded stone plinth curb along 301.5-deg landing edge (Z = 955.2..972 cm)
    o_pl = b.block("Rail3F_StonePlinth", (r_bm * rc_a, r_bm * rs_a, 963.6), (b_span, 17.0, 16.8), mat="StoneFooting", rot_deg=(0, 0, rail_deg), bevel_cm=0.6, segments=1)
    _uv_box_rand(b, o_pl, long_axis=0)
    # 2) Solid medieval dwarf-wall stone parapet base (Z = 972..1016 cm)
    o_dw = b.block("Rail3F_StoneWallBase", (r_bm * rc_a, r_bm * rs_a, 994.0), (b_span - 4.0, 13.0, 44.0), mat="StoneWall", rot_deg=(0, 0, rail_deg), bevel_cm=0.5, segments=1)
    _uv_box_rand(b, o_dw, long_axis=0)
    # 3) Five carved chamfered stone baluster piers (end pilasters + 3 intermediate balusters) framing crisp Gothic apertures!
    for pi, r_p in enumerate((23.0, 56.0, 90.0, 124.0, 157.0)):
        px, py = r_p * rc_a, r_p * rs_a
        o_bp = b.block(f"Rail3F_StoneBaluster_{pi}", (px, py, 1031.0), (12.0, 12.0, 31.0), mat="StoneFooting", rot_deg=(0, 0, rail_deg), bevel_cm=0.5, segments=1)
        _uv_box_rand(b, o_bp, long_axis=2)
        b.block(f"Rail3F_StoneBalBase_{pi}", (px, py, 1018.0), (15.0, 15.0, 4.5), mat="StoneFooting", rot_deg=(0, 0, rail_deg), bevel_cm=0.35, segments=1)
        b.block(f"Rail3F_StoneBalCap_{pi}",  (px, py, 1044.5), (15.0, 15.0, 4.5), mat="StoneFooting", rot_deg=(0, 0, rail_deg), bevel_cm=0.35, segments=1)
    # 4) Heavy chamfered dressed-stone coping handrail cap connecting NewelColumn cleanly into Portal3F_StoneJamb_+1!
    o_cp = b.block("Rail3F_StoneCoping", (r_bm * rc_a, r_bm * rs_a, 1054.0), (b_span + 8.0, 20.0, 15.0), mat="StoneFooting", rot_deg=(0, 0, rail_deg), bevel_cm=0.9, segments=1)
    _uv_box_rand(b, o_cp, long_axis=0)
    # 5) Solid BlockAll guardrail collider sealing 100% of the 301.5-deg drop-off edge (r=0..172, Z=955..1063)!
    add_col(b, (86.0 * rc_a, 86.0 * rs_a, 1009.0), (174.0, 19.0, 108.0), yaw_deg=rail_deg)

    # REAL WALKABLE 50-STEP SPIRAL STONE STAIRCASE WITH DEDICATED 50-DEG FLAT DOORWAY LANDINGS (245..295 deg at -Y!):
    for l_tag, lz0, lz1, a_hi_deg in (("2F", 483.0, 495.0, 296.0), ("3F", 943.0, 955.0, 304.0)):
        add_ring_wall_seg(b, f"SpLand_{l_tag}", 20.0, 163.0, math.radians(244.0), math.radians(a_hi_deg), lz0, lz1, mat="Flagstone")
        # Full-sector 3-box overlapping fan covering 100% of 244..296+ deg landing width (fixes old 84 cm narrow edge fall-through!)
        for sl_ang in (253.0, 270.0, 289.0):
            sl_r = math.radians(sl_ang)
            add_col(b, (92.0 * math.cos(sl_r), 92.0 * math.sin(sl_r), 0.5 * (lz0 + lz1)), (148.0, 58.0, lz1 - lz0), yaw_deg=sl_ang)

    flights = [
        ("A", 24, 85.0,  495.0, math.radians(295.0), math.radians(310.0)),
        ("B", 26, 495.0, 955.0, math.radians(295.0), math.radians(310.0)),
    ]
    for fl_tag, n_st, z_lo, z_hi, a0_fl, a_span in flights:
        dz = (z_hi - z_lo) / n_st
        da_st = a_span / n_st
        for si in range(n_st):
            za = z_lo + si * dz
            zb = za + dz
            a0 = a0_fl + si * da_st
            a1 = a0 + da_st * 1.15
            add_ring_wall_seg(b, f"SpStep_{fl_tag}_{si}", 19.0, 163.0, a0, a1, za - 4.0, zb, mat="Flagstone")
            am = 0.5 * (a0 + a1)
            # Clean thin top-tread collider strictly at [zb-10..zb] -> zero headroom loss, smooth 17cm stepping!
            add_col(b, (92.0 * math.cos(am), 92.0 * math.sin(am), zb - 5.0), (144.0, 20.0, 10.0), yaw_deg=math.degrees(am))

    # Steep Conical Dark Weathered Slate Roof (Z = 1190..1310 cm -> + 68 cm 0.55x finial = 1378 cm < 1425 cm telescope pivot!)
    add_solid_prism(b, "TurretSlateRoof", 224.0, 0.0, 1190.0, 1310.0, sides=16, mat="Slate")
    add_octagonal_floor_colliders(b, 206.0, 1192.0, 1236.0)

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.25), profile="turret")


# =============================================================================
# S03: SM_Obs_SideBellTower (West lowered 12.6m octagonal stone tower + wide doorway + walkable dog-leg stairs + slate spire!)
# Pivot at (0, 0, 0) -> placed at (-320, -860, 0)
# =============================================================================
def build_s03_side_bell_tower() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_SideBellTower", seed=103, ground_mud_cm=120.0)
    n_sides = 8
    da = math.tau / n_sides
    half_da = da * 0.5

    r_in, r_out = 248.0, 296.0

    # Sub-plaza stone foundation ONLY below Z=0 -> zero interior burial!
    add_solid_prism(b, "TowerPlinthSub", 340.0, 330.0, -85.0, 0.0, sides=n_sides, mat="StoneFooting", top_mat="Flagstone", phase=half_da)
    # 1F Walkable Interior Flagstone Floor (tessellated 3 rings inside R=250 cm!) + North doorway threshold
    add_solid_prism(b, "TowerFloor1F", 250.0, 250.0, 0.0, 65.0, sides=n_sides, mat="Flagstone", top_mat="Flagstone", phase=half_da, radial_rings=3)
    add_octagonal_floor_colliders(b, 250.0, 0.0, 65.0)
    b.block("TowThreshN", (272.0, 0.0, 32.5), (56.0, 178.0, 65.0), mat="Flagstone", bevel_cm=0.4, segments=1)
    add_col(b, (272.0, 0.0, 32.5), (56.0, 178.0, 65.0))

    # Exterior-only stepped granite plinth skirt (r_in=296.5..r_out=330, Z=0..102; SKIP Bay 0 North doorway!)
    for k in range(n_sides):
        if k == 0:
            continue
        a_lo, a_hi = k * da - half_da, k * da + half_da
        add_ring_wall_seg(b, f"TowPlinthSkirt_{k}", 296.5, 330.0, a_lo, a_hi, 0.0, 65.0, mat="StoneFooting")
        add_ring_wall_seg(b, f"TowPlinthCap_{k}",   296.5, 314.0, a_lo, a_hi, 65.0, 102.0, mat="StoneFooting")

    # 4 Wide North-facing weathered stone entry steps (Z = 0..65 cm, X = 298..446 -> zero wall overlap!)
    for si in range(4):
        zt = (si + 1) * 16.25
        x_lo = 298.0 + (3 - si) * 36.0
        b.block(f"TowStep_{si}", (x_lo + 18.0, 0.0, zt * 0.5), (36.0, 234.0, zt), mat="Flagstone", bevel_cm=0.6, segments=1)
        add_col(b, (x_lo + 18.0, 0.0, zt * 0.5), (36.0, 234.0, zt))
    for sgn in (-1.0, 1.0):
        b.block(f"TowCheek_{int(sgn)}", (370.0, sgn * 130.0, 42.0), (148.0, 30.0, 84.0), mat="StoneFooting", bevel_cm=0.8, segments=1)
        add_col(b, (370.0, sgn * 130.0, 42.0), (148.0, 30.0, 84.0))

    # Lowered Octagonal Stone Shaft (Z = 65..542 cm — strictly UNDERNEATH Z=542..560 oak Belfry deck -> ZERO stone Z-fighting!)
    # Bay 0 (+X North): GENEROUS Gothic Entry Portal (156 cm wide x 245 cm tall, Z = 65..310 cm!)
    for k in range(n_sides):
        a_mid = k * da
        if k == 0:
            add_wall_bay_with_opening(b, f"TowW_{k}", r_in, r_out, a_mid, half_da, 65.0, 542.0,
                                      open_half_w_cm=78.0, open_z0=65.0, open_z1=310.0, add_glass=False,
                                      square_doorway=True, col_pad_in=2.0)
        elif k in (1, 3, 5, 7):
            add_wall_bay_with_opening(b, f"TowW_{k}", r_in, r_out, a_mid, half_da, 65.0, 542.0,
                                      open_half_w_cm=28.0, open_z0=340.0, open_z1=475.0, add_glass=True,
                                      double_lancet=False, col_pad_in=2.0)
        else:
            add_wall_bay_with_opening(b, f"TowW_{k}", r_in, r_out, a_mid, half_da, 65.0, 542.0,
                                      open_half_w_cm=0.0, col_pad_in=2.0)

    # 100% WALKABLE 3-FLIGHT PERIMETER OAK STAIRCASE (39.5 deg slope << 44.7 deg UE limit, 16.5 cm rise x 20 cm run!)
    # Leaves dramatic open central vertical bell-rope shaft & clears inward-opening North door (+124..+272) with +19 cm margin!
    # Flight 1 (West side, Y = -126, width 92 cm -> Y in [-172..-80], X = +105 -> -95, 10 steps, Z = 65 -> 230 cm)
    for si in range(10):
        zt = 65.0 + (si + 1) * 16.5
        xs = 95.0 - si * 20.0
        b.block(f"TowStair1_{si}", (xs, -126.0, zt - 8.25), (21.0, 92.0, 16.5), mat="Oak", bevel_cm=0.3, segments=1)
        add_col(b, (xs, -126.0, zt - 5.0), (20.0, 92.0, 10.0))
    # Landing 1 (SW corner, X in [-180..-95], Y in [-142..-68], Z = 216..230 cm; |X|+|Y| <= 322 < 324 octagon limit!)
    b.block("TowLand1", (-137.5, -105.0, 223.0), (85.0, 74.0, 14.0), mat="Oak", bevel_cm=0.3, segments=1)
    add_col(b, (-137.5, -105.0, 223.0), (85.0, 74.0, 14.0))
    # Flight 2 (South side, X = -142, width 88 cm -> X in [-186..-98], Y = -68 -> +92, 8 steps, Z = 230 -> 362 cm)
    for si in range(8):
        zt = 230.0 + (si + 1) * 16.5
        ys = -58.0 + si * 20.0
        b.block(f"TowStair2_{si}", (-142.0, ys, zt - 8.25), (88.0, 21.0, 16.5), mat="Oak", bevel_cm=0.3, segments=1)
        add_col(b, (-142.0, ys, zt - 5.0), (88.0, 20.0, 10.0))
    # Landing 2 (SE corner, X in [-180..-95], Y in [+80..+144], Z = 348..362 cm)
    b.block("TowLand2", (-137.5, 112.0, 355.0), (85.0, 64.0, 14.0), mat="Oak", bevel_cm=0.3, segments=1)
    add_col(b, (-137.5, 112.0, 355.0), (85.0, 64.0, 14.0))
    # Flight 3 (East side, Y = +126, width 92 cm -> Y in [+80..+172], X = -95 -> +146, 12 steps, Z = 362 -> 559.5 cm)
    for si in range(12):
        zt = 362.0 + (si + 1) * 16.5
        if si == 11:
            zt = 559.5  # 0.5 cm clean non-coplanar lip meeting BelfrySlab_N at X=+146!
        xs = -85.0 + si * 20.0
        b.block(f"TowStair3_{si}", (xs, 126.0, zt - 8.25), (21.0, 92.0, 16.5), mat="Oak", bevel_cm=0.3, segments=1)
        add_col(b, (xs, 126.0, zt - 5.0), (20.0, 92.0, 10.0))

    # Overhanging Octagonal Belfry Deck (Z = 542..560 cm) built as 4 STRICTLY DISJOINT OCTAGON-CLIPPED OAK SLABS!
    # ZERO double-layer overlap, ZERO stone wall bleed (TowW stops at Z=542), ZERO Z-fighting anywhere on 2F floor!
    oct_inrad = 326.0 * math.cos(half_da)  # 301.18 cm flat inradius of outer octagonal belfry eaves
    oct_planes = [
        (1.0, 0.0, oct_inrad), (-1.0, 0.0, oct_inrad),
        (0.0, 1.0, oct_inrad), (0.0, -1.0, oct_inrad),
        (0.70710678, 0.70710678, oct_inrad), (-0.70710678, 0.70710678, oct_inrad),
        (0.70710678, -0.70710678, oct_inrad), (-0.70710678, -0.70710678, oct_inrad),
    ]

    def add_oct_clipped_slab(lbl: str, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float):
        poly = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for nx, ny, d in oct_planes:
            if not poly:
                break
            nxt = []
            for i in range(len(poly)):
                p0, p1 = poly[i], poly[(i + 1) % len(poly)]
                v0 = nx * p0[0] + ny * p0[1] - d
                v1 = nx * p1[0] + ny * p1[1] - d
                if v0 <= 1e-4:
                    nxt.append(p0)
                if (v0 <= 1e-4) != (v1 <= 1e-4):
                    t = v0 / (v0 - v1)
                    nxt.append((p0[0] + t * (p1[0] - p0[0]), p0[1] + t * (p1[1] - p0[1])))
            poly = nxt
        if len(poly) < 3:
            return
        n_v = len(poly)
        verts = [(px, py, z0) for px, py in poly] + [(px, py, z1) for px, py in poly]
        faces = [tuple(reversed(range(n_v))), tuple(range(n_v, 2 * n_v))]
        for i in range(n_v):
            j = (i + 1) % n_v
            faces.append((i, j, n_v + j, n_v + i))
        obj = b._new_mesh_obj(lbl, verts, faces, "Oak")
        b._bake_smooth(obj, 30.0)
        b._uv_box(obj, long_axis=0)

    # 4 strictly pairwise-disjoint floor slabs (covering 100% of R=326 octagon except the L-shaped stairwell hatch!):
    #   N      : X in [+146..+330], Y in [-330..+330]  (North arrival deck at top of Flight 3)
    #   W      : X in [-330..+146], Y in [-330..-22]   (West deck above Flight 1)
    #   Center : X in [-92..+146],  Y in [-22..+70]    (Central bell platform)
    #   E      : X in [-330..+146], Y in [+184..+330]  (East Skybridge gallery)
    #   S_Rim  : X in [-330..-196], Y in [-22..+184]   (South outer gallery outside Flight 2!)
    add_oct_clipped_slab("BelfrySlab_N",      146.0,  330.0, -330.0,  330.0, 542.0, 560.0)
    add_oct_clipped_slab("BelfrySlab_W",     -330.0,  146.0, -330.0,  -22.0, 542.0, 560.0)
    add_oct_clipped_slab("BelfrySlab_Center", -92.0,  146.0,  -22.0,   70.0, 542.0, 560.0)
    add_oct_clipped_slab("BelfrySlab_E",     -330.0,  146.0,  184.0,  330.0, 542.0, 560.0)
    add_oct_clipped_slab("BelfrySlab_SRim",  -330.0, -196.0,  -22.0,  184.0, 542.0, 560.0)
    # Matching clean walkable floor colliders (strictly outside L-shaped stairwell cutout!):
    for k in range(n_sides):
        am = k * da
        add_col(b, (274.0 * math.cos(am), 274.0 * math.sin(am), 551.0), (76.0, 228.0, 18.0), yaw_deg=math.degrees(am))
    for dctr, dsz in (
        ((206.0,    0.0, 551.0), (120.0, 280.0, 18.0)),
        ((  0.0, -137.0, 551.0), (292.0, 230.0, 18.0)),
        (( 27.0,   24.0, 551.0), (238.0,  92.0, 18.0)),
        ((  0.0,  224.0, 551.0), (292.0,  80.0, 18.0)),
        ((-235.0,  81.0, 551.0), ( 78.0, 206.0, 18.0)),
    ):
        add_col(b, dctr, dsz)
    # Proud carved oak stairwell hatch curb trim (+2 cm above floor -> crisp dark carpentry frame around cutout!)
    b.block("HatchCurb_Y", (27.0,   70.0, 552.0), (242.0, 12.0, 20.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    b.block("HatchCurb_X", (-92.0,  24.0, 552.0), ( 12.0, 96.0, 20.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    b.block("HatchCurb_E", (-25.0, 184.0, 552.0), (344.0, 12.0, 20.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    b.block("HatchCurb_S", (-196.0, 81.0, 552.0), ( 12.0, 210.0, 20.0), mat="DarkWood", bevel_cm=0.4, segments=1)
    # Protective oak hatch railings guarding the L-shaped stairwell cutout (never obstructing Flight 3 arrival at X=+146!)
    add_x_railing_panel(b, "HatchRailC_Y", (-92.0, 70.0), (144.0, 70.0), 560.0, height=96.0, mat="Oak")
    add_x_railing_panel(b, "HatchRailC_X", (-92.0, -22.0), (-92.0, 70.0), 560.0, height=96.0, mat="Oak")

    # 8 Heavy Carved Oak Corbel Brackets under Belfry Overhang (Z = 458..542 cm)
    for k in range(n_sides):
        a = k * da + half_da
        ca, sa = math.cos(a), math.sin(a)
        yaw = math.degrees(a)
        b.block(f"TowCorb_{k}", (300.0 * ca, 300.0 * sa, 512.0), (68.0, 24.0, 60.0), mat="Oak", rot_deg=(0, 0, yaw), bevel_cm=0.5, segments=1)
        b.beam(f"TowBrace_{k}", (280.0 * ca, 280.0 * sa, 456.0), (318.0 * ca, 318.0 * sa, 542.0), 18.0, 18.0, mat="Oak", wear=0.04)

    # 8-Sided X-Braced Belfry Balustrades (open at Bay 2 = +Y East to receive 2F Skybridge!) + Arched Belfry Posts
    for k in range(n_sides):
        a0 = k * da - half_da
        a1 = k * da + half_da
        p0 = (312.0 * math.cos(a0), 312.0 * math.sin(a0))
        p1 = (312.0 * math.cos(a1), 312.0 * math.sin(a1))
        b.beam(f"BelfryPost_{k}", (p0[0], p0[1], 560.0), (p0[0], p0[1], 836.0), 22.0, 22.0, mat="Oak", wear=0.04)
        add_col(b, (p0[0], p0[1], 698.0), (24.0, 24.0, 276.0), yaw_deg=math.degrees(a0))
        b.beam(f"BelfryEave_{k}", (p0[0], p0[1], 824.0), (p1[0], p1[1], 824.0), 22.0, 24.0, mat="Oak", wear=0.04)
        mid_xy = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
        b.beam(f"BelfryKneeA_{k}", (p0[0], p0[1], 750.0), (mid_xy[0], mid_xy[1], 822.0), 14.0, 14.0, mat="Oak", wear=0.03)
        b.beam(f"BelfryKneeB_{k}", (p1[0], p1[1], 750.0), (mid_xy[0], mid_xy[1], 822.0), 14.0, 14.0, mat="Oak", wear=0.03)
        if k != 2:  # Bay 2 (+Y East) stays open for 2F Skybridge walkway!
            add_x_railing_panel(b, f"BelfryRail_{k}", p0, p1, 560.0, height=106.0, mat="Oak")

    # Heavy Central Bell Hanging Cross-Beams at Z = 810 cm (for SM_ChapelBell!)
    b.beam("BellBeamX", (-296.0, 0.0, 808.0), (296.0, 0.0, 808.0), 26.0, 28.0, mat="Oak", wear=0.04)
    b.beam("BellBeamY", (0.0, -296.0, 808.0), (0.0, 296.0, 808.0), 24.0, 24.0, mat="Oak", wear=0.04)

    # Steep 8-Sided Conical Dark Weathered Slate Spire (Z = 828..1160 cm -> + 100 cm Meshy Finial = 1260 cm < 1425 cm telescope pivot!)
    add_solid_prism(b, "BellTowerSpire", 358.0, 0.0, 828.0, 1160.0, sides=n_sides, mat="Slate", phase=half_da)
    add_octagonal_floor_colliders(b, 336.0, 824.0, 860.0)

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.25), profile="bell_tower")


# =============================================================================
# S04: SM_Obs_Skybridge (2F +5.6m stone-arch & X-braced timber covered gallery bridge!)
# Pivot at deck center (0, 0, 0) -> placed at (-320, -400, +560 cm)
# =============================================================================
def build_s04_skybridge() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_Skybridge", seed=104, ground_mud_cm=0.0)

    half_span = 225.0  # spans Y = -625..-175 cleanly between SideBellTower & MainBase!
    half_w = 110.0     # 220 cm wide along X (200 cm clear walking width!)

    # Segmental Stone Arch Voussoirs underneath bridge deck (local Z = -195..-14 cm -> zero deck Z-fighting!)
    n_arch = 16
    for i in range(n_arch):
        u0 = -1.0 + 2.0 * (i / n_arch)
        u1 = -1.0 + 2.0 * ((i + 1) / n_arch)
        y0, y1 = u0 * 195.0, u1 * 195.0
        z_bot0 = -52.0 - 140.0 * (u0 * u0)
        z_bot1 = -52.0 - 140.0 * (u1 * u1)
        verts = [
            (-half_w, y0, z_bot0), (half_w, y0, z_bot0), (half_w, y1, z_bot1), (-half_w, y1, z_bot1),
            (-half_w, y0, -14.0),  (half_w, y0, -14.0),  (half_w, y1, -14.0),  (-half_w, y1, -14.0),
        ]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (0, 4, 7, 3), (1, 2, 6, 5)]
        obj = b._new_mesh_obj(f"ArchSpandrel_{i}", verts, faces, "StoneWall")
        b._bake_smooth(obj, 36.0)
        b._uv_box(obj, long_axis=1)
        for sgn in (-1.0, 1.0):
            p0 = Vector((sgn * (half_w + 4.0), y0, z_bot0 + 10.0))
            p1 = Vector((sgn * (half_w + 4.0), y1, z_bot1 + 10.0))
            b.beam(f"Voussoir_{i}_{int(sgn)}", p0, p1, 14.0, 26.0, mat="StoneFooting", wear=0.02, endgrain=False)

    # Walkable oak timber bridge deck (top at local Z = +0.8 cm -> +0.8 cm clean non-flickering lip above BelfryDeck/W2F_9!)
    b.block("BridgeDeck", (0.0, 0.0, -6.6), (228.0, half_span * 2.0, 14.8), mat="Oak", bevel_cm=0.5, segments=1)
    add_col(b, (0.0, 0.0, -6.6), (228.0, half_span * 2.0, 14.8))

    # Forged-iron lantern hanging bracket at stone arch crown (0, 0, -52 cm)
    b.lathe("ArchLanternHook", (0.0, 0.0, -52.0), [(0, 6), (-14, 3)], mat="CastIron", axis="Z", sides=8)

    # Matching X-braced weathered oak railings & colonnade posts sealed flush into both tower facades (Y in [-174..+188])!
    for sgn in (-1.0, 1.0):
        x_r = sgn * (half_w - 6.0)
        add_x_railing_panel(b, f"BridgeRail_{int(sgn)}", (x_r, -174.0), (x_r, 188.0), 1.0, height=108.0, mat="Oak")
        for yp in (-168.0, -52.0, 54.0, 174.0):
            b.beam(f"BrPost_{int(sgn)}_{int(yp)}", (x_r, yp, 1.0), (x_r, yp, 224.0), 16.0, 16.0, mat="Oak", wear=0.04)
        b.beam(f"BrEave_{int(sgn)}", (x_r, -174.0, 224.0), (x_r, 178.0, 224.0), 18.0, 20.0, mat="Oak", wear=0.04)

    # Small pitched dark weathered slate rooflet trimmed cleanly clear of MainBase Corbel3F & BellTower Spire!
    pts_r = [
        (-half_w - 18.0, -168.0, 222.0), (half_w + 18.0, -168.0, 222.0), (0.0, -168.0, 290.0),
        (-half_w - 18.0,  170.0, 222.0), (half_w + 18.0,  170.0, 222.0), (0.0,  170.0, 290.0),
    ]
    faces_r = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    roof_o = b._new_mesh_obj("BridgeSlateRoof", pts_r, faces_r, "Slate")
    b._bake_smooth(roof_o, 36.0)
    _uv_box_rand(b, roof_o, long_axis=1)
    add_col(b, (0.0, 1.0, 250.0), (half_w * 2.0 + 32.0, 340.0, 56.0))

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.25), profile="skybridge")


# =============================================================================
# S06: SM_Obs_TerracePlaza (R=16.2m circular stone retaining terrace + parapet + steps + 3D brass compass rose!)
# Pivot at (0, 0, 0) -> placed at (-17200, +38600, +6528 cm)
# =============================================================================
def build_s06_terrace_plaza() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_TerracePlaza", seed=106, ground_mud_cm=180.0)

    # Deep buried circular two-tier rough granite retaining wall (Z = -420..0 cm -> 0.00 cm floating around entire mountain rim!)
    # Phase-matched to 32-segment Parapet (phase = pi/32) with R_top=1628 cm -> 0.00 mm parapet overhang around all 360 deg!
    p32 = math.pi / 32.0
    add_solid_prism(b, "RetainingLower", 1696.0, 1652.0, -420.0, -140.0, sides=32, mat="StoneFooting", top_mat="StoneFooting", phase=p32)
    add_solid_prism(b, "RetainingUpper", 1652.0, 1628.0, -140.0, 0.0, sides=32, mat="StoneWall", top_mat="Flagstone", phase=p32, radial_rings=7)
    # 16-gon circular-inscribed plaza deck collider (flat edge reaches R=1587 cm, corner <= 1618 cm -> ZERO outer overhang!)
    add_octagonal_floor_colliders(b, 1618.0, -55.0, 0.0)

    # Perimeter low stone parapet wall (R = 1565..1618 cm, Z = 0..92 cm) with TWO wide open stone stairways:
    #   1) North hero stairs (+X, 0 deg, clear 428 cm between GatePiers at +/-248 cm -> +/-8.2 deg open!)
    #   2) NE mud-road approach stairs (+45 deg = +X,+Y, clear 428 cm between GatePiers -> 36.8..53.2 deg open!)
    n_p = 32
    da_p = math.tau / n_p
    gate_half_rad = math.radians(8.2)
    for k in range(n_p):
        a_lo, a_hi = k * da_p - da_p * 0.5, k * da_p + da_p * 0.5
        # Leave k=0 (North 0 deg) and k=4 (NE 45 deg) open; clip adjacent segments flush to GatePiers (+/-8.2 deg)!
        if k in (0, 4):
            continue
        if k == 1:
            a_lo = max(a_lo, gate_half_rad)
        elif k == 31:
            a_hi = min(a_hi, math.tau - gate_half_rad)
        elif k == 3:
            a_hi = min(a_hi, math.radians(45.0) - gate_half_rad)
        elif k == 5:
            a_lo = max(a_lo, math.radians(45.0) + gate_half_rad)
        if a_hi <= a_lo + 0.01:
            continue
        a_mid = 0.5 * (a_lo + a_hi)
        deg = math.degrees(a_mid) % 360.0
        arc_w = 1592.0 * (a_hi - a_lo)
        add_ring_wall_seg(b, f"Parapet_{k}", 1565.0, 1618.0, a_lo, a_hi, 0.0, 84.0, mat="StoneWall")
        add_ring_wall_seg(b, f"ParapetCap_{k}", 1558.0, 1626.0, a_lo, a_hi, 84.0, 96.0, mat="StoneFooting")
        cx, cy = 1591.0 * math.cos(a_mid), 1591.0 * math.sin(a_mid)
        pad_w = 2.0 if k in (1, 3, 5, 31) else 10.0
        add_col(b, (cx, cy, 48.0), (70.0, 1626.0 * (a_hi - a_lo) + pad_w, 96.0), yaw_deg=deg)

    # Grand Entry Stairs at North (0 deg) AND NE Mud-Road Arrival (+45 deg):
    # Explicit landing apron collider (R=1398..1622 cm @ Z=0) bridges 16-gon deck flush to Step 0 -> ZERO floor hole, ZERO air wall!
    for label_st, ang_deg in (("North", 0.0), ("NE", 45.0)):
        rad = math.radians(ang_deg)
        ca, sa = math.cos(rad), math.sin(rad)
        # Flush plaza landing apron collider strictly inside gate width (444 cm) bridging R=1398..1622 cm @ Z=-55..0!
        add_col(b, (1510.0 * ca, 1510.0 * sa, -27.5), (225.0, 444.0, 55.0), yaw_deg=ang_deg)
        # Ground-anchored monumental stone gate piers (R=1580 cm flush with parapet & retaining wall,
        # plunging solidly down to Z=-260 cm into hillside terrain + stepped base plinth + beveled cap -> ZERO floating!)
        for sgn in (-1.0, 1.0):
            px = 1580.0 * ca - (sgn * 248.0) * sa
            py = 1580.0 * sa + (sgn * 248.0) * ca
            # Deep solid masonry shaft from Z=-260 to +110 cm (H=370 cm -> center Z=-75 cm)
            pier_o = b.block(f"GatePier_{label_st}_{int(sgn)}", (px, py, -75.0), (88.0, 68.0, 370.0), mat="StoneWall", rot_deg=(0, 0, ang_deg), bevel_cm=1.0, segments=1)
            _uv_box_rand(b, pier_o, long_axis=2)
            # Wider battered footing plinth around pier base (Z=-260..-14 cm -> center Z=-137, H=246 cm)
            foot_o = b.block(f"GatePierFoot_{label_st}_{int(sgn)}", (px, py, -137.0), (100.0, 78.0, 246.0), mat="StoneFooting", rot_deg=(0, 0, ang_deg), bevel_cm=1.2, segments=1)
            _uv_box_rand(b, foot_o, long_axis=2)
            # Beveled dressed-stone cap slab at Z=110..120 cm (lantern sits cleanly at Z=120 cm!)
            cap_o = b.block(f"GatePierCap_{label_st}_{int(sgn)}", (px, py, 115.0), (96.0, 76.0, 10.0), mat="StoneFooting", rot_deg=(0, 0, ang_deg), bevel_cm=0.9, segments=1)
            _uv_box_rand(b, cap_o, long_axis=2)
            # Tight collider keeping inner clear face at +/-214 cm (428 cm clear entry width!)
            add_col(b, (px, py, -70.0), (88.0, 68.0, 380.0), yaw_deg=ang_deg)
        # NE (45 deg): 8 steps down to Z=-87 cm meeting flat NE mud-road shoulder;
        # North (0 deg): 14 steps down to Z=-181 cm meeting steeper North cliffside terrain seamlessly!
        n_steps, r_step_d, z_step_d = (14, 36.0, 13.0) if label_st == "North" else (8, 36.0, 11.0)
        for si in range(n_steps):
            r_st = 1630.0 + si * r_step_d
            z_top = -10.0 - si * z_step_d
            h_st = 72.0
            sx = r_st * ca
            sy = r_st * sa
            w_var = 424.0 + b.rng.uniform(-1.5, 1.5)
            st_o = b.block(f"PlazaStep_{label_st}_{si}", (sx, sy, z_top - h_st * 0.5), (50.0, w_var, h_st), mat="Flagstone", rot_deg=(0, 0, ang_deg), bevel_cm=0.8, segments=1)
            _uv_box_rand(b, st_o, long_axis=1)
            add_col(b, (sx, sy, z_top - h_st * 0.5), (48.0, 424.0, h_st), yaw_deg=ang_deg)

    # 3D Engraved Stone & Oxidized-Brass Compass Rose Paving Inlay on North Forecourt (X=+620, Y=-40, Ø 600 cm!)
    cx_r, cy_r = 620.0, -40.0
    add_cylinder_ring(b, "CompassOuterStone", 268.0, 304.0, -2.0, 2.2, sides=32, mat="StoneFooting", cx=cx_r, cy=cy_r)
    add_cylinder_ring(b, "CompassBrassRing1", 256.0, 268.0, -2.0, 2.6, sides=32, mat="Brass", cx=cx_r, cy=cy_r)
    add_cylinder_ring(b, "CompassBrassRing2", 86.0, 96.0, -2.0, 2.6, sides=24, mat="Brass", cx=cx_r, cy=cy_r)
    # 8-point oxidized-brass compass star rays!
    for i in range(8):
        a = i * math.pi / 4.0
        ray_len = 252.0 if (i % 2 == 0) else 192.0
        ray_w = 24.0 if (i % 2 == 0) else 16.0
        ca, sa = math.cos(a), math.sin(a)
        verts = [
            (cx_r, cy_r, -1.0),
            (cx_r + 36.0 * ca - ray_w * sa, cy_r + 36.0 * sa + ray_w * ca, -1.0),
            (cx_r + ray_len * ca, cy_r + ray_len * sa, -1.0),
            (cx_r + 36.0 * ca + ray_w * sa, cy_r + 36.0 * sa - ray_w * ca, -1.0),
            (cx_r, cy_r, 3.0),
            (cx_r + 36.0 * ca - ray_w * sa, cy_r + 36.0 * sa + ray_w * ca, 2.6),
            (cx_r + ray_len * ca, cy_r + ray_len * sa, 2.4),
            (cx_r + 36.0 * ca + ray_w * sa, cy_r + 36.0 * sa - ray_w * ca, 2.6),
        ]
        faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        obj = b._new_mesh_obj(f"CompassRay_{i}", verts, faces, "Brass")
        b._bake_smooth(obj, 36.0)
        b._uv_box(obj, long_axis=0)
    add_solid_prism(b, "CompassHub", 38.0, 34.0, -1.0, 3.8, sides=16, mat="Brass", cx=cx_r, cy=cy_r)

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.25), profile="plaza")


# =============================================================================
# P08: SM_Obs_SquareDoor (Bespoke rectangular heavy medieval aged-oak & forged-iron observatory door!)
# Native dimensions: X=10 cm thick, Y=180 cm wide (-90..+90), Z=268 cm tall (0..268) -> 100% flush fit in square doorways!
# =============================================================================
def build_p08_square_door() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_SquareDoor", seed=118, ground_mud_cm=44.0)

    w_tot = 180.0
    h_tot = 268.0
    t_core = 8.4

    # 1. Seven vertical weathered oak planks with varied widths, crisp V-grooves & per-plank randomized UV crops!
    plank_widths = [24.0, 27.0, 25.0, 28.0, 25.0, 27.0, 24.0]  # sums to 180.0 cm!
    y_cur = -w_tot * 0.5
    for pi, pw in enumerate(plank_widths):
        yc = y_cur + pw * 0.5
        t_p = t_core + b.rng.uniform(-0.35, 0.35)
        pk = b.block(f"DoorPlank_{pi}", (0.0, yc, h_tot * 0.5), (t_p, pw - 0.55, h_tot - 0.4), mat="Oak", bevel_cm=0.45, segments=1)
        _uv_box_rand(b, pk, long_axis=2, allow_rot90=False)
        y_cur += pw

    # 2. Heavy mitered rectangular perimeter framing (stiles + top/mid/bottom rails on both faces -> unmistakable square silhouette!)
    frame_t = t_core + 2.4
    for sgn in (-1.0, 1.0):
        st = b.block(f"DoorStile_{int(sgn)}", (0.0, sgn * (w_tot * 0.5 - 7.5), h_tot * 0.5), (frame_t, 15.0, h_tot), mat="DarkWood", bevel_cm=0.5, segments=1)
        _uv_box_rand(b, st, long_axis=2, allow_rot90=False)
    for r_lbl, rz, rh in (("Top", h_tot - 11.0, 22.0), ("Mid", 128.0, 18.0), ("Bot", 13.0, 26.0)):
        rl = b.block(f"DoorRail_{r_lbl}", (0.0, 0.0, rz), (frame_t, w_tot - 28.0, rh), mat="DarkWood", bevel_cm=0.5, segments=1)
        _uv_box_rand(b, rl, long_axis=1, allow_rot90=False)

    # Interior-face (+X -> points inward when AColdSteelDoor yaw=180!) medieval diagonal Z-braces!
    b.beam("DoorZBrace_Lo", (5.2, -72.0, 26.0), (5.2, 72.0, 118.0), 3.6, 13.0, mat="DarkWood", wear=0.04)
    b.beam("DoorZBrace_Hi", (5.2, 72.0, 138.0), (5.2, -72.0, 245.0), 3.6, 13.0, mat="DarkWood", wear=0.04)

    # 3. Three forged black-iron full-width strap hinges + domed rivets on BOTH faces (+X exterior & -X interior)!
    for hi, hz in enumerate((42.0, 136.0, 232.0)):
        for face_sgn in (-1.0, 1.0):
            fx = face_sgn * (frame_t * 0.5 + 0.9)
            # Strap bar extending from hinge side (+Y) across 72% of door width
            b.block(f"Strap_{hi}_{int(face_sgn)}", (fx, 24.0, hz), (1.8, 128.0, 7.6), mat="CastIron", bevel_cm=0.3, segments=1)
            # Spear-tip finial at left end of strap (Y = -42)
            b.block(f"StrapTip_{hi}_{int(face_sgn)}", (fx, -44.0, hz), (1.8, 12.0, 10.5), mat="CastIron", rot_deg=(45.0, 0.0, 0.0), bevel_cm=0.25, segments=1)
            # 5 Forged domed iron rivets per strap
            for ry in (-32.0, -8.0, 18.0, 44.0, 72.0):
                b.block(f"Rivet_{hi}_{int(face_sgn)}_{int(ry)}", (fx + face_sgn * 0.9, ry, hz), (1.5, 2.8, 2.8), mat="CastIron", bevel_cm=0.5, segments=1)
        # Vertical iron hinge knuckle barrel at +Y edge
        b.lathe(f"HingeKnuckle_{hi}", (0.0, w_tot * 0.5 - 1.5, hz - 7.0), [(0.0, 2.6), (14.0, 2.6)], mat="CastIron", axis="Z", sides=10)

    # 4. Scuffed hammered-iron kickplate at door bottom (Z = 1..20 cm) + forged iron pull-ring & escutcheon handle!
    for face_sgn in (-1.0, 1.0):
        fx = face_sgn * (frame_t * 0.5 + 0.65)
        b.block(f"KickPlate_{int(face_sgn)}", (fx, 0.0, 10.5), (1.3, w_tot - 8.0, 19.0), mat="CastIron", bevel_cm=0.2, segments=1)
        # Handle escutcheon backplate at latch side (Y = -56 cm, Z = 118 cm)
        b.block(f"HandlePlate_{int(face_sgn)}", (fx + face_sgn * 0.4, -56.0, 118.0), (1.8, 15.0, 32.0), mat="CastIron", bevel_cm=0.4, segments=1)
        b.block(f"HandleBoss_{int(face_sgn)}",  (fx + face_sgn * 2.2, -56.0, 122.0), (4.2, 5.2, 5.2), mat="Brass", bevel_cm=0.6, segments=1)
        # Hanging heavy brass-and-iron pull ring
        r_ring = 7.4
        ring_pts = [(fx + face_sgn * 4.4, -56.0 + r_ring * math.cos(t), 114.5 + r_ring * math.sin(t)) for t in np.linspace(0, math.tau, 18, endpoint=False)]
        sec = [(1.35 * math.cos(a), 1.35 * math.sin(a)) for a in np.linspace(0, math.tau, 8, endpoint=False)]
        b.sweep_section(f"PullRing_{int(face_sgn)}", ring_pts, sec, mat="Brass", cyclic=True)

    # Exact flush rectangular KBoxElem collider matching AColdSteelDoor bounding box
    add_col(b, (0.0, 0.0, h_tot * 0.5), (frame_t, w_tot, h_tot))

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.55, 0.28), profile="square_door")


# =============================================================================
# P02: SM_Obs_ArmillarySphere (Museum-grade 64-seg Baroque walnut & engraved antique brass armillary sphere!)
# =============================================================================
def build_p02_armillary_sphere() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_ArmillarySphere", seed=110, ground_mud_cm=0.0)

    # 1. Ornate 32-Sided Baroque Turned Dark-Walnut Pedestal with Stepped Plinth, Fluted Baluster & Brass Collars (Z = 0..92 cm)
    ped_prof = [
        (0.0,  58.0), (4.0, 58.0), (7.0, 54.0), (12.0, 52.0), (15.0, 46.0),
        (19.0, 42.0), (22.0, 34.0), (28.0, 30.0), (38.0, 22.0), (48.0, 26.0),
        (56.0, 29.0), (64.0, 24.0), (72.0, 19.0), (78.0, 24.0), (83.0, 34.0),
        (87.0, 42.0), (91.0, 44.0), (92.0, 38.0), (92.0, 0.0),
    ]
    b.lathe("ArmTurnedPedestal", (0.0, 0.0, 0.0), ped_prof, mat="ArmillaryWood", axis="Z", sides=32)
    # Turned antique-brass moulding rings & base compass rose medallion
    for idx_r, (rz, rr, rh) in enumerate(((12.5, 53.2, 2.6), (22.0, 35.4, 2.2), (56.0, 30.2, 2.4), (78.0, 25.4, 2.2), (89.5, 45.0, 3.0))):
        b.lathe(f"PedBrassRing_{idx_r}", (0.0, 0.0, rz), [(-rh * 0.5, rr - 1.5), (0.0, rr), (rh * 0.5, rr - 1.5)], mat="ArmillaryBrass", axis="Z", sides=32)
    # 12 Vertical carved walnut flutes around baluster midsection
    for fk in range(12):
        fa = fk * math.tau / 12.0
        b.beam(f"PedFlute_{fk}", (24.5 * math.cos(fa), 24.5 * math.sin(fa), 28.0),
               (23.0 * math.cos(fa), 23.0 * math.sin(fa), 72.0), 4.2, 4.2, mat="ArmillaryWood", wear=0.01, endgrain=False)
    # 4 Sculpted S-Scroll Cast-Bronze Claw Legs & Upper Cradle Volutes
    zc = 166.0  # sphere center Z
    r_main = 74.0
    foot_sec = [(-2.6, -3.4), (2.6, -3.4), (3.2, 0.0), (2.6, 3.4), (-2.6, 3.4), (-3.2, 0.0)]
    for k in range(4):
        a = k * math.pi * 0.5 + math.pi * 0.25
        ca, sa = math.cos(a), math.sin(a)
        # Lower claw-foot scroll
        f_pts = [(56.0 * ca, 56.0 * sa, 2.0), (63.0 * ca, 63.0 * sa, 7.0), (54.0 * ca, 54.0 * sa, 16.0),
                 (42.0 * ca, 42.0 * sa, 24.0), (30.0 * ca, 30.0 * sa, 34.0)]
        b.sweep_section(f"ClawLeg_{k}", f_pts, foot_sec, mat="ArmillaryBrass")
        b.lathe(f"ClawPad_{k}", (60.0 * ca, 60.0 * sa, 0.0), [(0, 6.2), (3.5, 5.4), (5.5, 3.2)], mat="ArmillaryBrass", axis="Z", sides=14)
        # Upper graceful S-curved cradle bracket supporting the Horizon Ring
        c_pts = [
            (26.0 * ca, 26.0 * sa, 90.0),
            (46.0 * ca, 46.0 * sa, 98.0),
            (62.0 * ca, 62.0 * sa, 114.0),
            (72.0 * ca, 72.0 * sa, 134.0),
            ((r_main + 6.5) * ca, (r_main + 6.5) * sa, zc - 2.0),
        ]
        b.sweep_section(f"ArmCradle_{k}", c_pts, [(-2.2, -3.2), (2.2, -3.2), (2.8, 0.0), (2.2, 3.2), (-2.2, 3.2), (-2.8, 0.0)], mat="ArmillaryBrass")
        # Decorative brass finial stud on cradle scroll
        b.lathe(f"CradleBoss_{k}", (65.0 * ca, 65.0 * sa, 118.0), [(-3.0, 0.0), (0.0, 3.8), (3.0, 0.0)], mat="ArmillaryBrass", axis="Z", sides=12)

    # 2. 64-Segment Buttery-Smooth Chamfered Concentric Brass Celestial Rings!
    def add_brass_ring(lbl, radius, rot_euler_deg, band_w=2.4, band_t=4.2, segs=64, z_shift=0.0):
        rot_m = Euler([math.radians(v) for v in rot_euler_deg], "XYZ").to_matrix()
        pts = []
        for k in range(segs):
            t = k * math.tau / segs
            p = rot_m @ Vector((radius * math.cos(t), radius * math.sin(t), z_shift)) + Vector((0.0, 0.0, zc))
            pts.append((p.x, p.y, p.z))
        # Octagonal chamfered machined-brass ring cross section (catches crisp specular highlights!)
        hw, ht = band_w * 0.5, band_t * 0.5
        cw, ct = hw * 0.65, ht * 0.65
        sec = [(-cw, -ht), (cw, -ht), (hw, -ct), (hw, ct), (cw, ht), (-cw, ht), (-hw, ct), (-hw, -ct)]
        b.sweep_section(lbl, pts, sec, mat="ArmillaryBrass", cyclic=True)

    # Outer Horizon Ring (wide graduated brass ring + 8 cardinal pointer bosses + 24 degree studs!)
    add_brass_ring("RingHorizonMain", r_main + 6.5, (0, 0, 0), band_w=7.5, band_t=3.6, segs=64)
    add_brass_ring("RingHorizonLip",  r_main + 9.2, (0, 0, 0), band_w=2.0, band_t=5.2, segs=64)
    for dk in range(24):
        da_h = dk * math.tau / 24.0
        r_b = r_main + 6.5
        s_sz = 3.2 if (dk % 6 == 0) else 1.8
        b.block(f"HorTick_{dk}", (r_b * math.cos(da_h), r_b * math.sin(da_h), zc + 2.1),
                (5.8 if dk % 6 == 0 else 3.2, s_sz, 1.2), mat="ArmillaryBrass", rot_deg=(0, 0, math.degrees(da_h)), bevel_cm=0.15, segments=1)

    # Graduated Meridian, Equinoctial & Solstitial Colures, Equator, Tropics & Polar Circles
    add_brass_ring("RingMeridianOuter", r_main + 1.0, (90, 0, 0),    band_w=2.6, band_t=5.6, segs=64)
    add_brass_ring("RingColureA",       r_main - 3.0, (90, 0, 45),   band_w=2.0, band_t=3.6, segs=64)
    add_brass_ring("RingColureB",       r_main - 3.0, (90, 0, 135),  band_w=2.0, band_t=3.6, segs=64)
    add_brass_ring("RingEquator",       r_main - 6.5, (23.5, 0, 0),  band_w=2.4, band_t=4.4, segs=64)
    # Tropics of Cancer & Capricorn + Arctic / Antarctic Polar Circles (tilted 23.5 deg!)
    r_eq = r_main - 7.5
    for tag_lat, lat_deg in (("TropicN", 23.5), ("TropicS", -23.5), ("PolarN", 66.5), ("PolarS", -66.5)):
        rl = r_eq * math.cos(math.radians(lat_deg))
        zl = r_eq * math.sin(math.radians(lat_deg))
        add_brass_ring(f"Ring_{tag_lat}", rl, (23.5, 0, 0), band_w=1.8, band_t=2.8, segs=56, z_shift=zl)

    # 3. Wide Sculpted Ecliptic Zodiac Band (14.5 cm wide, 64 segs + upper/lower beaded rims + 12 embossed Zodiac plaques!)
    ecl_rot = Euler((math.radians(-23.5), math.radians(16.0), 0.0), "XYZ").to_matrix()
    r_ecl = r_main - 9.5
    add_brass_ring("RingZodiacBand",  r_ecl,       (-23.5, 16.0, 0), band_w=2.2, band_t=14.5, segs=64)
    add_brass_ring("RingZodiacRimU",  r_ecl + 0.9, (-23.5, 16.0, 0), band_w=2.4, band_t=2.0,  segs=64, z_shift=+7.2)
    add_brass_ring("RingZodiacRimL",  r_ecl + 0.9, (-23.5, 16.0, 0), band_w=2.4, band_t=2.0,  segs=64, z_shift=-7.2)
    # 12 Raised Zodiac Medallion Dividers & Bosses around Ecliptic Band!
    for zk in range(12):
        za = zk * math.tau / 12.0
        p_div = ecl_rot @ Vector(((r_ecl + 1.3) * math.cos(za), (r_ecl + 1.3) * math.sin(za), 0.0)) + Vector((0, 0, zc))
        p_top = ecl_rot @ Vector(((r_ecl + 1.3) * math.cos(za), (r_ecl + 1.3) * math.sin(za), +6.5)) + Vector((0, 0, zc))
        p_bot = ecl_rot @ Vector(((r_ecl + 1.3) * math.cos(za), (r_ecl + 1.3) * math.sin(za), -6.5)) + Vector((0, 0, zc))
        b.beam(f"ZodiacDiv_{zk}", p_bot, p_top, 1.4, 1.8, mat="ArmillaryBrass", wear=0.0, endgrain=False)
        zm = za + math.tau / 24.0
        p_med = ecl_rot @ Vector(((r_ecl + 1.5) * math.cos(zm), (r_ecl + 1.5) * math.sin(zm), 0.0)) + Vector((0, 0, zc))
        b.lathe(f"ZodiacBoss_{zk}", (p_med.x, p_med.y, p_med.z), [(-1.8, 0.0), (0.0, 2.8), (1.8, 0.0)], mat="ArmillaryBrass", axis="Z", sides=10)

    # 4. Central Banded Terrestrial Globe + Celestial Polar Arrow (with Conical Spearhead & Feathered Fletching!)
    rot_p = Euler((math.radians(23.5), 0.0, 0.0), "XYZ").to_matrix()
    p_bot = Vector((0, 0, zc)) + rot_p @ Vector((0, 0, -(r_main + 10.0)))
    p_top = Vector((0, 0, zc)) + rot_p @ Vector((0, 0, +(r_main + 22.0)))
    b.beam("PolarShaft", p_bot, p_top, 2.4, 2.4, mat="ArmillaryBrass", wear=0.0, endgrain=False)
    # Conical spearhead finial at polar north tip + turned fletching tail at polar south
    tip_p = Vector((0, 0, zc)) + rot_p @ Vector((0, 0, r_main + 22.0))
    spear = b.lathe("PolarSpearTip", (0, 0, 0), [(-8.0, 1.2), (-2.0, 5.2), (14.0, 0.0)], mat="ArmillaryBrass", axis="Z", sides=16)
    spear.data.transform(Matrix.Translation(pg.cm(tip_p)) @ rot_p.to_4x4())
    tail_p = Vector((0, 0, zc)) + rot_p @ Vector((0, 0, -(r_main + 10.0)))
    tail = b.lathe("PolarTail", (0, 0, 0), [(-12.0, 4.8), (-6.0, 2.2), (2.0, 3.6), (4.0, 1.4)], mat="ArmillaryBrass", axis="Z", sides=16)
    tail.data.transform(Matrix.Translation(pg.cm(tail_p)) @ rot_p.to_4x4())
    # Smooth 32-segment Central Globe with Bronze Equator & Meridian Bands
    sun_prof = [(-14.5 * math.cos(i * math.pi / 16.0), 14.5 * math.sin(i * math.pi / 16.0)) for i in range(17)]
    b.lathe("CentralGlobe", (0.0, 0.0, zc), sun_prof, mat="ArmillaryWood", axis="Z", sides=32)
    add_brass_ring("GlobeEqBand",  15.0, (23.5, 0, 0), band_w=1.2, band_t=2.2, segs=32)
    add_brass_ring("GlobeMerBand", 15.0, (90, 0, 0),   band_w=1.2, band_t=2.2, segs=32)

    add_col(b, (0, 0, 122.0), (160.0, 160.0, 244.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# P07: SM_Obs_CurvedBookcase (3-facet curved Gothic astronomer's bookcase matching MainBase R_in=512 cm!)
# Pivot at (0, 0, 0) = center of MainBase drum -> place at (MX, MY, FL1/FL2) with yaw = solid bay angle (-30, 60, 120)!
# Strictly non-coplanar base/plinth/shelves/dividers (ZERO bottom Z-fighting!); populated in UE5 with HISM instances
# of Village Magic Shop SM_MagicBook_01..16 (M_MagicBooks10 randomized aged pigments, trims & auto-contrast)!
# =============================================================================
def build_p07_curved_bookcase() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_CurvedBookcase", seed=114, ground_mud_cm=0.0)

    # Exact curvature matching MainBase 12-sided stone interior (R_in = 512 cm -> flat face at 512*cos(15 deg) = 494.6 cm!)
    # Hugs strictly inside R_in_flat = 493 cm across 3 faceted bays spanning +/-12.3 deg (total arc width ~214 cm, height 276 cm!)
    r_back = 490.0
    r_front = 446.0
    span_deg = 24.6
    n_bays = 3
    da_b = math.radians(span_deg) / n_bays
    a_start = -math.radians(span_deg * 0.5)
    h_tot = 276.0

    # STRICTLY DISJOINT NON-COPLANAR JOINERY (eliminates 100% of base floor/plinth/shelf/divider Z-fighting!):
    #   ArcPlinth  : Z =   0.35 ..  12.95 (0.35 cm off floor Z=0 -> zero floor Z-fight, visually seated flush!)
    #   ArcShelf_0 : Z =  13.05 ..  16.20 (0.10 cm clean shadow reveal above plinth -> zero top-face Z-fight!)
    #   ArcBack    : Z =  16.30 .. 259.80 (strictly between bottom shelf & top cornice -> zero overlap!)
    #   ArcDivider : Z =  16.30 .. 259.80, radial [r_front+0.2 .. r_back-3.7] -> zero overlap with back or shelves!
    #   ArcCornice1: Z = 260.00 .. 267.90
    #   ArcCornice2: Z = 268.00 .. 276.00
    add_ring_wall_seg(b, "ArcPlinth",   r_front - 3.0, r_back + 0.5, a_start - 0.008, a_start + math.radians(span_deg) + 0.008,   0.35,  12.95, mat="DarkWood")
    add_ring_wall_seg(b, "ArcBack",     r_back - 3.5,  r_back,       a_start,         a_start + math.radians(span_deg),          16.30, 259.80, mat="DarkWood")
    add_ring_wall_seg(b, "ArcCornice1", r_front - 5.0, r_back + 0.5, a_start - 0.010, a_start + math.radians(span_deg) + 0.010, 260.00, 267.90, mat="Oak")
    add_ring_wall_seg(b, "ArcCornice2", r_front - 9.0, r_back + 0.5, a_start - 0.014, a_start + math.radians(span_deg) + 0.014, 268.00, 276.00, mat="DarkWood")

    # 5 Curved Oak Shelves (top Z = 16.2, 66.0, 116.0, 166.0, 216.0 cm) — strictly disjoint from ArcBack & ArcPlinth!
    shelf_zs = (16.2, 66.0, 116.0, 166.0, 216.0)
    for si, sz in enumerate(shelf_zs):
        z_bot = 13.05 if si == 0 else (sz - 3.2)
        add_ring_wall_seg(b, f"ArcShelf_{si}", r_front, r_back - 3.7, a_start, a_start + math.radians(span_deg), z_bot, sz, mat="Oak")

    # 4 Radial Carved Gothic Vertical Dividers + Front Fluted Pilasters + Brass Capitals (strictly above ArcShelf_0!)
    div_r0, div_r1 = r_front + 0.2, r_back - 3.8
    div_rm = 0.5 * (div_r0 + div_r1)
    div_rd = div_r1 - div_r0
    for di in range(n_bays + 1):
        ad = a_start + di * da_b
        ca, sa = math.cos(ad), math.sin(ad)
        b.block(f"ArcDivider_{di}", (div_rm * ca, div_rm * sa, 138.05), (div_rd, 7.2, 243.5),
                mat="DarkWood", rot_deg=(0, 0, math.degrees(ad)), bevel_cm=0.4, segments=1)
        b.block(f"ArcPilaster_{di}", ((r_front - 2.4) * ca, (r_front - 2.4) * sa, 134.6), (4.6, 9.2, 236.6),
                mat="Oak", rot_deg=(0, 0, math.degrees(ad)), bevel_cm=0.4, segments=1)
        b.block(f"ArcCapBrass_{di}", ((r_front - 3.0) * ca, (r_front - 3.0) * sa, 256.3), (6.0, 10.8, 6.2),
                mat="Brass", rot_deg=(0, 0, math.degrees(ad)), bevel_cm=0.3, segments=1)

    # 3 Overlapping Curved-Chord Colliders hugging each bay strictly inside R=442..492 cm -> ZERO gaps between bays!
    for bi in range(n_bays):
        am = a_start + (bi + 0.5) * da_b
        r_m = 0.5 * (r_front + r_back)
        add_col(b, (r_m * math.cos(am), r_m * math.sin(am), h_tot * 0.5), (r_back - r_front + 8.0, 82.0, h_tot), yaw_deg=math.degrees(am))

    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.28))


# =============================================================================
# P09a/b/c: Bespoke 2F Astronomer's Study Interactive Openable Double-Casement Glass Window Kit
# Matches W2F_k parallel-cheek rectangular opening (132 x 205 cm, wall depth X=-61.85..0.0) with 0.00 mm gaps!
# AColdSteelWindow AuthoredLeftHinge=(+2.5, -60.0, 0.0), AuthoredRightHinge=(+2.5, +60.0, 0.0), FixedSwing=+1 (outward!)
# =============================================================================
def build_p09a_window2f_frame() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_Window2F_Frame", seed=119, ground_mud_cm=0.0, is_wall_mounted=True)

    # Full-depth DarkWood reveal linings hugging X=-62.5..+1.5, Y=+/-66.2, Z=-97.5..+102.7 (clear sash hole: 119 x 194 cm!)
    for sgn in (-1.0, 1.0):
        o_j = b.block(f"FrameJamb_{int(sgn)}", (-30.5, sgn * 62.85, -0.5), (64.0, 6.7, 194.0), mat="DarkWood", bevel_cm=0.35, segments=1)
        _uv_box_rand(b, o_j, long_axis=2, allow_rot90=False)
        # Exterior weather-stop bead inside jamb edge
        o_st = b.block(f"FrameStop_{int(sgn)}", (-6.5, sgn * 58.9, -0.5), (3.2, 1.6, 193.0), mat="DarkWood", bevel_cm=0.2, segments=1)
        _uv_box_rand(b, o_st, long_axis=2, allow_rot90=False)
    o_hd = b.block("FrameHead", (-30.5, 0.0, 99.6), (64.0, 132.4, 6.2), mat="DarkWood", bevel_cm=0.35, segments=1)
    _uv_box_rand(b, o_hd, long_axis=1, allow_rot90=False)
    o_hs = b.block("FrameHeadStop", (-6.5, 0.0, 95.8), (3.2, 118.0, 1.6), mat="DarkWood", bevel_cm=0.2, segments=1)
    _uv_box_rand(b, o_hs, long_axis=1, allow_rot90=False)

    # Continuous deep weathered oak interior scholar's sill bench + outer drip sill (X=-69.5..+5.0, Z=-103.5..-97.5)
    o_sl = b.block("FrameSillBench", (-32.25, 0.0, -100.5), (74.5, 149.0, 6.0), mat="Oak", bevel_cm=0.5, segments=1)
    _uv_box_rand(b, o_sl, long_axis=1, allow_rot90=False)
    o_ap = b.block("FrameSillApron", (-63.8, 0.0, -107.2), (4.6, 140.0, 7.4), mat="DarkWood", bevel_cm=0.4, segments=1)
    _uv_box_rand(b, o_ap, long_axis=1, allow_rot90=False)

    # Interior molded DarkWood wall architrave casings hugging inner plaster face (X=-65.2..-61.4 -> ZERO stone-frame crack!)
    for sgn in (-1.0, 1.0):
        o_ac = b.block(f"InnerArchitrave_{int(sgn)}", (-63.3, sgn * 69.0, 6.5), (3.8, 13.0, 208.0), mat="DarkWood", bevel_cm=0.45, segments=1)
        _uv_box_rand(b, o_ac, long_axis=2, allow_rot90=False)
    o_at = b.block("InnerArchitraveTop", (-63.5, 0.0, 108.0), (4.2, 153.0, 11.0), mat="DarkWood", bevel_cm=0.45, segments=1)
    _uv_box_rand(b, o_at, long_axis=1, allow_rot90=False)
    o_cr = b.block("InnerCrownCap", (-64.2, 0.0, 115.6), (5.6, 159.0, 4.4), mat="Oak", bevel_cm=0.4, segments=1)
    _uv_box_rand(b, o_cr, long_axis=1, allow_rot90=False)

    # 4 Forged-iron exterior pintle hinges anchored cleanly at X=+2.5, Y=+/-60.0, Z=+/-60.0
    for sgn in (-1.0, 1.0):
        hy = sgn * 60.0
        for hz in (-60.0, 60.0):
            b.block(f"PintlePlate_{int(sgn)}_{int(hz)}", (1.6, sgn * 62.8, hz), (1.4, 5.6, 15.0), mat="CastIron", bevel_cm=0.2, segments=1)
            b.block(f"PintleArm_{int(sgn)}_{int(hz)}", (2.0, hy, hz - 4.8), (2.6, 2.8, 2.2), mat="CastIron", bevel_cm=0.2, segments=1)
            b.lathe(f"PintlePin_{int(sgn)}_{int(hz)}", (2.5, hy, hz - 5.2), [(0.0, 0.85), (10.8, 0.85)], mat="CastIron", axis="Z", sides=10)

    # Indoor brass-and-iron sill latch pull ring at (X=-56.0, Y=0.0, Z=-97.5..-84.5):
    # Always reachable with [E] from inside the 2F Study even when both glass leaves are swung 95 deg outward!
    b.block("IndoorLatchFoot", (-56.0, 0.0, -96.6), (8.4, 11.0, 1.8), mat="CastIron", bevel_cm=0.25, segments=1)
    b.block("IndoorLatchPost", (-56.0, 0.0, -92.4), (2.4, 3.4, 7.2), mat="CastIron", bevel_cm=0.2, segments=1)
    r_pts = [(-56.0, 3.6 * math.cos(t), -87.4 + 3.6 * math.sin(t)) for t in np.linspace(0, math.tau, 16, endpoint=False)]
    r_sec = [(0.85 * math.cos(a), 0.85 * math.sin(a)) for a in np.linspace(0, math.tau, 8, endpoint=False)]
    b.sweep_section("IndoorLatchRing", r_pts, r_sec, mat="Brass", cyclic=True)

    # Clean perimeter colliders leaving 119 x 194 cm central aperture 100% OPEN + generous [E] box on indoor sill latch!
    add_col(b, (-32.25, 0.0, -100.5), (74.5, 149.0, 6.4))
    add_col(b, (-30.5,  0.0,   99.6), (64.5, 132.4, 6.4))
    add_col(b, (-30.5, -62.85, -0.5), (64.5,   6.8, 194.0))
    add_col(b, (-30.5,  62.85, -0.5), (64.5,   6.8, 194.0))
    add_col(b, (-56.0,  0.0,  -91.0), (14.0,  20.0,  14.0))

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.60, 0.30), profile="generic")


def _build_p09_window2f_leaf(name: str, side: int, seed: int) -> dict:
    """Build one outward-swinging Observatory 2F glass casement leaf (side=+1 Left, side=-1 Right).
    Origin (0,0,0) IS the exact hinge pin axis at Actor (+2.5, -/+60.0, 0.0)!"""
    clear_scene()
    b = pg.AssetBuilder(name, seed=seed, ground_mud_cm=0.0, is_wall_mounted=True)

    y_in = 0.6      # hinge stile edge clearance from pintle pin
    y_out = 59.6    # meeting stile edge (0.4 cm short of window center -> 0.8 cm clean center seam!)
    z_bot = -97.0
    z_top = 96.0
    x_in = -6.5     # indoor face of sash
    x_out = -1.5    # outdoor face of sash (1.5 cm behind X=0 hinge axis -> 0.0 mm frame clip up to 98 deg open!)
    x_mid = 0.5 * (x_in + x_out)
    t_sash = x_out - x_in  # 5.0 cm stout mortise-and-tenon oak sash!

    def sblock(lbl, cx, ya, yb, za, zb, sx, mat="DarkWood", bevel=0.3, long_axis=2):
        y0, y1 = sorted((side * ya, side * yb))
        obj = b.block(lbl, (cx, 0.5 * (y0 + y1), 0.5 * (za + zb)), (sx, y1 - y0, zb - za), mat=mat, bevel_cm=bevel, segments=1)
        _uv_box_rand(b, obj, long_axis=long_axis, allow_rot90=False)
        return obj

    # 1) Perimeter DarkWood stiles & rails
    stile_w = 5.6
    top_h = 6.2
    bot_h = 8.0
    sblock("StileHinge", x_mid, y_in, y_in + stile_w, z_bot, z_top, t_sash, mat="DarkWood", bevel=0.35, long_axis=2)
    sblock("StileMeet",  x_mid, y_out - stile_w, y_out, z_bot, z_top, t_sash, mat="DarkWood", bevel=0.35, long_axis=2)
    sblock("RailTop",    x_mid, y_in + stile_w - 0.1, y_out - stile_w + 0.1, z_top - top_h, z_top, t_sash, mat="DarkWood", bevel=0.3, long_axis=1)
    sblock("RailBot",    x_mid, y_in + stile_w - 0.1, y_out - stile_w + 0.1, z_bot, z_bot + bot_h, t_sash, mat="DarkWood", bevel=0.3, long_axis=1)
    # Exterior rain-shedding drip weatherboard along sash bottom
    sblock("RainDrip",   x_out + 0.8, y_in + 0.4, y_out - 0.4, z_bot + 0.5, z_bot + 4.2, 2.0, mat="Oak", bevel=0.25, long_axis=1)
    # Center oak astragal weather-strip on Left leaf (side=+1) overlapping closed meeting seam cleanly (0 light leak!)
    if side > 0:
        sblock("CenterAstragal", x_out + 0.55, y_out - 1.2, y_out + 1.2, z_bot + 0.3, z_top - 0.3, 1.3, mat="DarkWood", bevel=0.2, long_axis=2)

    # 2) Crisp 2x4 Astronomical-Study Muntin Lattice (1 mid oak transom + 1 vertical & 2 horizontal forged-iron muntins!)
    yi0, yi1 = y_in + stile_w, y_out - stile_w          # 6.2 .. 54.0 (clear glass width = 47.8 cm)
    zi0, zi1 = z_bot + bot_h, z_top - top_h             # -89.0 .. +89.8 (clear glass height = 178.8 cm)
    y_m = 0.5 * (yi0 + yi1)                             # 30.1
    z_m = 0.5 * (zi0 + zi1)                             # +0.4
    z_q1 = 0.5 * (zi0 + z_m)                            # -44.3
    z_q3 = 0.5 * (z_m + zi1)                            # +45.1

    # Central horizontal oak transom bar + forged-iron leaded muntins
    sblock("MidTransom", x_mid, yi0 - 0.1, yi1 + 0.1, z_m - 1.6, z_m + 1.6, t_sash - 0.8, mat="DarkWood", bevel=0.22, long_axis=1)
    sblock("MuntinVert", x_mid, y_m - 0.9, y_m + 0.9, zi0 - 0.1, zi1 + 0.1, 2.4, mat="CastIron", bevel=0.15, long_axis=2)
    for z_hb in (z_q1, z_q3):
        sblock(f"MuntinH_{int(z_hb)}", x_mid, yi0 - 0.1, yi1 + 0.1, z_hb - 0.9, z_hb + 0.9, 2.4, mat="CastIron", bevel=0.15, long_axis=1)

    # 3) 8 Watertight Crystal-Clear Translucent Glass Panes (WindowCasementGlass, 0.8 cm thick, 0 coplanar overlap!)
    y_cells = ((yi0 + 0.1, y_m - 0.95), (y_m + 0.95, yi1 - 0.1))
    z_cells = ((zi0 + 0.1, z_q1 - 0.95), (z_q1 + 0.95, z_m - 1.65), (z_m + 1.65, z_q3 - 0.95), (z_q3 + 0.95, zi1 - 0.1))
    for ci, (ya, yb) in enumerate(y_cells):
        for ri, (za, zb) in enumerate(z_cells):
            y0, y1 = sorted((side * ya, side * yb))
            b.block(f"GlassPane_{ci}_{ri}", (x_mid, 0.5 * (y0 + y1), 0.5 * (za + zb)),
                    (0.8, y1 - y0, zb - za), mat="WindowCasementGlass", bevel_cm=0.0, segments=1)

    # 4) Forged-iron hinge knuckles & tapered exterior strap hinges wrapping exact (0, 0, +/-60) pintle axis!
    for hz in (-60.0, 60.0):
        b.lathe(f"HingeKnuckle_{int(hz)}", (0.0, 0.0, hz - 3.8), [(0.0, 1.35), (7.6, 1.35)], mat="CastIron", axis="Z", sides=10)
        sblock(f"HingeStrapNeck_{int(hz)}", -0.8, 0.0, 4.5, hz - 2.0, hz + 2.0, 2.0, mat="CastIron", bevel=0.2, long_axis=1)
        sblock(f"HingeStrapExt_{int(hz)}", x_out + 0.5, 1.2, 22.0, hz - 1.8, hz + 1.8, 1.0, mat="CastIron", bevel=0.15, long_axis=1)
        for ry in (5.0, 12.5, 19.0):
            b.block(f"HingeRivet_{int(hz)}_{int(ry)}", (x_out + 1.1, side * ry, hz), (0.8, 1.4, 1.4), mat="CastIron", bevel_cm=0.25, segments=1)

    # 5) Indoor antique-brass cremone casement latch handle on meeting stile (X=-7.2..-10.8, Z=-16..+10)
    sblock("LatchPlate", x_in - 0.5, y_out - 4.4, y_out - 1.2, -16.0, 10.0, 1.0, mat="Brass", bevel=0.2, long_axis=2)
    if side > 0:
        # Left leaf: protruding curved brass turn-handle lever!
        b.block("LatchBoss",  (x_in - 2.2, side * (y_out - 2.8), -3.0), (3.0, 2.4, 2.4), mat="Brass", bevel_cm=0.35, segments=1)
        b.block("LatchLever", (x_in - 3.6, side * (y_out - 2.8), -9.5), (1.8, 2.0, 14.0), mat="Brass", bevel_cm=0.35, segments=1)
    else:
        # Right leaf: matching brass keeper staple & thumb pull!
        b.block("LatchKeeper", (x_in - 2.0, side * (y_out - 2.8), -3.0), (2.6, 2.2, 6.4), mat="Brass", bevel_cm=0.3, segments=1)

    # Clean single leaf KBoxElem collider extending across center astragal overlap (zero Y=0 trace seam leak when closed!)
    col_y_hi = 60.4 if side > 0 else 60.1
    col_y_lo = 0.5
    add_col(b, (x_mid, side * 0.5 * (col_y_lo + col_y_hi), -0.5), (5.4, col_y_hi - col_y_lo, 193.0))

    return finish_weathered(b, FBX_DIR, lod_ratios=(1.0, 0.65, 0.32), profile="generic")


def build_p09b_window2f_leaf_l() -> dict:
    return _build_p09_window2f_leaf("SM_Obs_Window2F_LeafL", side=+1, seed=120)


def build_p09c_window2f_leaf_r() -> dict:
    return _build_p09_window2f_leaf("SM_Obs_Window2F_LeafR", side=-1, seed=121)


# =============================================================================
# P03: SM_Obs_CourtyardTelescope (180x105x165 cm stout oak tripod + brass field telescope!)
# =============================================================================
def build_p03_courtyard_telescope() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_CourtyardTelescope", seed=111, ground_mud_cm=0.0)

    # Stout 3-leg splayed weathered oak tripod (Z = 0..136 cm)
    head_z = 134.0
    for k in range(3):
        a = k * math.tau / 3.0 + math.radians(30.0)
        ca, sa = math.cos(a), math.sin(a)
        b.beam(f"TripodLeg_{k}", (54.0 * ca, 54.0 * sa, 0.0), (10.0 * ca, 10.0 * sa, head_z), 7.5, 7.5, mat="Oak", wear=0.03)
        b.lathe(f"TripodShoe_{k}", (54.0 * ca, 54.0 * sa, 0.0), [(0, 4.2), (12, 4.8)], mat="Brass", axis="Z", sides=10)
        b.beam(f"TripodStrut_{k}", (0.0, 0.0, 62.0), (31.0 * ca, 31.0 * sa, 62.0), 3.6, 3.6, mat="Brass", wear=0.01, endgrain=False)
    add_solid_prism(b, "TripodHead", 15.0, 13.0, head_z - 6.0, head_z + 10.0, sides=12, mat="Brass")
    b.block("AltYoke", (0.0, 0.0, head_z + 18.0), (14.0, 22.0, 18.0), mat="Brass", bevel_cm=0.4, segments=1)

    # Stepped brass field refracting barrel (L = 175 cm, tilted +22 deg toward +X North village overlook!)
    ang = math.radians(22.0)
    ca, sa = math.cos(ang), math.sin(ang)
    piv = Vector((0.0, 0.0, head_z + 24.0))
    # Build barrel segments along tilted vector via sweep / rotated lathe (build horizontal then rotate!)
    prof_c = [(-68, 3.2), (-62, 4.8), (-35, 6.2), (25, 8.2), (28, 9.5), (32, 8.8), (88, 10.2), (91, 11.4), (106, 11.8), (106, 9.6), (92, 9.2), (92, 0.0)]
    tube_obj = b.lathe("FieldBrassBarrel", (0, 0, 0), prof_c, mat="Brass", axis="X", sides=20)
    lens_obj = b.lathe("FieldOpticLens", (0, 0, 0), [(93, 0), (93, 9.0), (97, 0)], mat="OpticLens", axis="X", sides=16)
    find_obj = b.lathe("FieldFinder", (0, 0, 14.0), [(-24, 1.8), (48, 3.6), (50, 4.2), (50, 0)], mat="Brass", axis="X", sides=12)
    # Rotate around Blender Y by -ang (in UE +X up-pitch = rotate around Y negative!) and move to piv
    rot_bl = Euler((0.0, -ang, 0.0), "XYZ").to_matrix().to_4x4()
    tr_bl = Matrix.Translation(pg.cm(piv)) @ rot_bl
    for ob in (tube_obj, lens_obj, find_obj):
        ob.data.transform(tr_bl)

    add_col(b, (10.0, 0.0, 88.0), (145.0, 110.0, 176.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.25))


# =============================================================================
# P06a: SM_Obs_ScrollRack (110x45x85 cm oak star-chart scroll stand with rolled scrolls!)
# =============================================================================
def build_p06a_scroll_rack() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_ScrollRack", seed=112, ground_mud_cm=0.0)

    for sgn in (-1.0, 1.0):
        b.block(f"Leg_{int(sgn)}", (0.0, sgn * 48.0, 42.0), (42.0, 9.0, 84.0), mat="Oak", bevel_cm=0.5, segments=1)
        b.block(f"Foot_{int(sgn)}", (0.0, sgn * 48.0, 5.0), (50.0, 13.0, 10.0), mat="DarkWood", bevel_cm=0.5, segments=1)
    b.block("LowShelf", (0.0, 0.0, 28.0), (36.0, 94.0, 5.0), mat="Oak", bevel_cm=0.3, segments=1)
    b.block("TopTray", (0.0, 0.0, 72.0), (42.0, 102.0, 5.0), mat="Oak", bevel_cm=0.3, segments=1)
    # 8 Rolled aged-parchment star-chart scrolls with leather tie bands!
    for idx, (sx, sy, sz, yaw) in enumerate([
        (-8, -12, 78.5, 4), (6, -4, 78.5, -6), (-2, 14, 78.5, 8), (9, 26, 78.5, -3),
        (-4, 4, 85.0, 12), (-6, -24, 34.5, -5), (5, 10, 34.5, 6), (0, 26, 34.5, -8),
    ]):
        ob_s = b.lathe(f"Scroll_{idx}", (0, 0, 0), [(-26, 3.8), (26, 3.8)], mat="Parchment", axis="Y", sides=12)
        ob_t = b.lathe(f"ScrollTie_{idx}", (0, 0, 0), [(-2.5, 4.1), (2.5, 4.1)], mat="LeatherDark", axis="Y", sides=12)
        tm = Matrix.Translation(pg.cm((sx, sy, sz))) @ Euler((0, 0, math.radians(yaw)), "XYZ").to_matrix().to_4x4()
        ob_s.data.transform(tm)
        ob_t.data.transform(tm)

    add_col(b, (0, 0, 44.0), (50.0, 112.0, 88.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.25))


# =============================================================================
# P06b: SM_Obs_StoneBench (160x52x48 cm weathered medieval stone courtyard bench!)
# =============================================================================
def build_p06b_stone_bench() -> dict:
    clear_scene()
    b = pg.AssetBuilder("SM_Obs_StoneBench", seed=113, ground_mud_cm=48.0)

    b.block("SeatSlab", (0.0, 0.0, 44.0), (54.0, 162.0, 10.0), mat="Flagstone", bevel_cm=1.0, segments=2)
    for sgn in (-1.0, 1.0):
        b.block(f"LegBase_{int(sgn)}", (0.0, sgn * 56.0, 6.0), (46.0, 22.0, 12.0), mat="StoneFooting", bevel_cm=0.8, segments=1)
        b.block(f"LegBody_{int(sgn)}", (0.0, sgn * 56.0, 25.0), (38.0, 16.0, 28.0), mat="StoneFooting", bevel_cm=0.8, segments=1)
    add_col(b, (0, 0, 24.5), (54.0, 162.0, 49.0))
    return b.finish(FBX_DIR, lod_ratios=(1.0, 0.55, 0.25))


# =============================================================================
# Normalize 3 Meshy GLB Hero Sculpts -> UE5 metric cm FBXs with exact pivots!
# =============================================================================
def normalize_meshy_assets() -> list[dict]:
    specs = [
        # (meshy_id, out_name, target_height_cm, pivot_mode, extra_yaw_deg)
        ("M01_Sundial",        "SM_Obs_Sundial",        125.0, "back_center", 90.0),
        ("M02_Finial",         "SM_Obs_Finial",         125.0, "bottom_center", 0.0),
        ("M03_CelestialGlobe", "SM_Obs_CelestialGlobe",  70.0, "bottom_center", 0.0),
    ]
    out_meta = []
    for mid, out_name, target_h_cm, piv_mode, extra_yaw in specs:
        glb = MESHY_ROOT / mid / "downloads" / "model.glb"
        if not glb.is_file():
            raise FileNotFoundError(f"Missing Meshy GLB: {glb}")
        clear_scene()
        bpy.ops.import_scene.gltf(filepath=str(glb))
        meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        assert meshes, f"No mesh imported from {glb}"
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        if len(meshes) > 1:
            bpy.ops.object.join()
        obj = meshes[0]
        obj.name = out_name
        obj.data.name = out_name
        # Apply parent/world transform cleanly
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        # Rotate extra_yaw around Z if needed (Meshy faces -Y in Blender = +Y in UE; rotate +90 so front faces +X!)
        if abs(extra_yaw) > 1e-3:
            obj.data.transform(Euler((0, 0, math.radians(extra_yaw)), "XYZ").to_matrix().to_4x4())

        # Compute exact bounding box in Blender meters
        xs = [v.co.x for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        zs = [v.co.z for v in obj.data.vertices]
        cur_h_m = max(1e-5, max(zs) - min(zs))
        scale_f = (target_h_cm / 100.0) / cur_h_m
        obj.data.transform(Matrix.Scale(scale_f, 4))

        xs = [v.co.x for v in obj.data.vertices]
        ys = [v.co.y for v in obj.data.vertices]
        zs = [v.co.z for v in obj.data.vertices]
        cx = 0.5 * (min(xs) + max(xs))
        cy = 0.5 * (min(ys) + max(ys))
        cz = 0.5 * (min(zs) + max(zs))
        if piv_mode == "bottom_center":
            shift = Vector((-cx, -cy, -min(zs)))
        else:  # back_center: mount flat backplate at X = 0 facing +X outward!
            shift = Vector((-min(xs), -cy, -cz))
        obj.data.transform(Matrix.Translation(shift))

        xs = [v.co.x * 100.0 for v in obj.data.vertices]
        ys = [-v.co.y * 100.0 for v in obj.data.vertices]
        zs = [v.co.z * 100.0 for v in obj.data.vertices]
        size_cm = [round(max(xs) - min(xs), 2), round(max(ys) - min(ys), 2), round(max(zs) - min(zs), 2)]

        fbx_out = FBX_DIR / f"{out_name}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out),
            use_selection=True,
            object_types={"MESH"},
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            add_leaf_bones=False,
        )
        obj.data.calc_loop_triangles()
        out_meta.append({
            "name": out_name,
            "meshy_id": mid,
            "file": str(fbx_out),
            "triangles": len(obj.data.loop_triangles),
            "size_cm": size_cm,
            "pivot_mode": piv_mode,
            "textures_dir": str(MESHY_ROOT / mid / "downloads/Textures"),
        })
        print(f"[MESHY-NORM] {out_name}: {len(obj.data.loop_triangles)} tris, size={size_cm} cm -> {fbx_out.name}", flush=True)
    return out_meta


# =============================================================================
# Assemble Editable Master .blend & Render 2-View Blender QA Preview!
# =============================================================================
def save_assembled_blend_and_preview(arch_meta: list[dict], meshy_meta: list[dict]):
    clear_scene()
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    placements = [
        ("SM_Obs_TerracePlaza",        (0.0,      0.0,     0.0),    0.0, 1.0),
        ("SM_Obs_MainBase",            (-320.0,   340.0,   0.0),    0.0, 1.0),
        ("SM_Obs_RotatingGlassDome",   (-320.0,   340.0, 1260.0),  30.0, 1.0),
        ("SM_Obs_TelescopeYaw",        (-320.0,   340.0, 1425.0),  30.0, 1.0),
        ("SM_Obs_TelescopeTube",       (-320.0,   340.0, 1425.0),  30.0, 1.0),
        ("SM_Obs_SpiralTurret",        (-320.0,  1215.0,   0.0),    0.0, 1.0),
        ("SM_Obs_SideBellTower",       (-320.0,  -860.0,   0.0),    0.0, 1.0),
        ("SM_Obs_Skybridge",           (-320.0,  -400.0,  560.0),   0.0, 1.0),
        ("SM_Obs_ArmillarySphere",     (-560.0,   180.0,  955.0),   0.0, 1.0),
        ("SM_Obs_CourtyardTelescope",  (1280.0,  -540.0,    0.0),  12.0, 1.0),
        ("SM_Obs_StoneBench",          (1320.0,   540.0,    0.0),  22.0, 1.0),
        ("SM_Obs_Sundial",             (188.0,     46.0,  280.0), -30.0, 1.0),
        ("SM_Obs_Finial",              (-320.0,   340.0, 2023.0),   0.0, 1.0),
        ("SM_Obs_Finial",              (-320.0,  -860.0, 1155.0),   0.0, 0.85),
        ("SM_Obs_Finial",              (-320.0,  1215.0, 1305.0),   0.0, 0.55),
        ("SM_Obs_CelestialGlobe",      (-348.0,   362.0,  156.0),   0.0, 1.0),
    ]
    for name, loc_cm, yaw_deg, sc in placements:
        fbx = FBX_DIR / f"{name}.fbx"
        if not fbx.is_file():
            continue
        before = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(fbx))
        new_objs = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
        for ob in new_objs:
            ob.location = pg.cm(loc_cm)
            pitch_rad = math.radians(-30.0) if name == "SM_Obs_TelescopeTube" else 0.0
            ob.rotation_euler = Euler((0.0, pitch_rad, math.radians(-yaw_deg)), "XYZ")
            ob.scale = (sc, sc, sc)

    blend_path = MODEL_ROOT / "MountainObservatory_R1.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[BLEND-MASTER] Saved editable master -> {blend_path}", flush=True)


def main():
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    FBX_DIR.mkdir(parents=True, exist_ok=True)

    builders = [
        build_s01_main_base,
        build_s02_spiral_turret,
        build_s03_side_bell_tower,
        build_s04_skybridge,
        build_s05_rotating_glass_dome,
        build_s06_terrace_plaza,
        build_p01a_telescope_yaw,
        build_p01b_telescope_tube,
        build_p02_armillary_sphere,
        build_p03_courtyard_telescope,
        build_p06a_scroll_rack,
        build_p06b_stone_bench,
        build_p07_curved_bookcase,
        build_p08_square_door,
        build_p09a_window2f_frame,
        build_p09b_window2f_leaf_l,
        build_p09c_window2f_leaf_r,
    ]
    arch_meta = []
    for fn in builders:
        rep = fn()
        arch_meta.append(rep)
        print(f"[BLENDER-OK] {rep['name']}: LOD0={rep['lods'][0]['triangles']} tris, "
              f"size={rep['size_cm']} cm, open_edges={rep['open_edges']}, colliders={len(rep['colliders'])}, mats={rep['materials']}", flush=True)

    meshy_meta = normalize_meshy_assets()
    save_assembled_blend_and_preview(arch_meta, meshy_meta)

    manifest = {
        "version": "R1-V3",
        "blend_master": str(MODEL_ROOT / "MountainObservatory_R1.blend"),
        "fbx_dir": str(FBX_DIR),
        "blender_assets": arch_meta,
        "meshy_assets": meshy_meta,
    }
    (MODEL_ROOT / "arch_manifest_r1.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[OBS-ARCH-DONE] Wrote {len(arch_meta)} Blender + {len(meshy_meta)} Meshy assets -> {MODEL_ROOT / 'arch_manifest_r1.json'}", flush=True)


if __name__ == "__main__":
    main()
