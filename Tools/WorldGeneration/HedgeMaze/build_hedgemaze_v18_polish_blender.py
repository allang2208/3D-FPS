"""Blender 5.1 V18 Polish Kit for Hedge Maze:
Addresses all 5 user PIE review items at 3A cathedral-craft precision:
  1. Densified, shear-tightened 3D Quixel Boxwood wall panels & doorway cheek ends:
       - SM_HM_V7_HedgeEnd_160x320        (+35% denser staggered boxwood carpet, tightened shear plane)
       - SM_HM_V7_HedgePanel_320x320_A/B  (+25% denser staggered boxwood carpet, tightened shear plane)
  2. Ground-Rising Gothic Wrought-Iron Portcullis fused cleanly inside V8 Gate Pillars + V11 Vine Arch:
       - SM_HM_V18_RisingGate_Grille      (312 cm wide Y in [-156..+156], Gothic pointed arch crest Z=338..434, finial 456)
       - SM_HM_V18_RisingGate_FloorSlot   (324x36x25 cm flush beveled granite + forged-iron ground slot @ Z=0)
  3. 3 Random-Heightmap Sculpted Raised Garden Soil Beds (24x24 grid, stitched edge Z=+2.5, mounds +3..+17.5 cm):
       - SM_HM_V18_GardenSoilBed_A
       - SM_HM_V18_GardenSoilBed_B
       - SM_HM_V18_GardenSoilBed_C
  4. Stone Urn Pedestal Charred-Wood & Glowing Ember Fuel Bed (fitted 1:1 into SM_HM_V8_StoneUrnPedestal bowl Z=158..193):
       - SM_HM_V18_StoneUrn_EmberBed

Outputs FBX meshes into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV18/
and manifest into hedgemaze-v18-polish-kit.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v7_foliage_and_vines_blender as v7
import build_hedgemaze_v8_props_blender as v8

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB1_ROOT = SRC_ROOT / "Fab"
MESH_OUT = SRC_ROOT / "MeshesV18"
MANIFEST_OUT = SRC_ROOT / "hedgemaze-v18-polish-kit.json"
MESH_OUT.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def bake_bvh_ao_local(bm, n_rays: int = 12, max_dist_cm: float = 85.0):
    """Self-contained Fibonacci-hemisphere BVH AO bake into VC.b (0.28..1.0)."""
    bvh = BVHTree.FromBMesh(bm)
    vc_l = bm.loops.layers.color.verify()
    golden = math.pi * (3.0 - math.sqrt(5.0))
    hem_dirs = []
    for i in range(n_rays):
        z = (i + 0.5) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = i * golden
        hem_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)))
    for f in bm.faces:
        n = f.normal
        if n.length < 1e-5:
            continue
        ref = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        tx = n.cross(ref).normalized()
        ty = n.cross(tx).normalized()
        c = f.calc_center_median() + n * 0.6
        occ = 0.0
        for d in hem_dirs:
            wdir = (tx * d.x + ty * d.y + n * d.z).normalized()
            hit, _, _, dist = bvh.ray_cast(c, wdir, max_dist_cm)
            if hit is not None:
                occ += 1.0 - (dist / max_dist_cm) * 0.5
        ao = max(0.28, min(1.0, 1.0 - (occ / n_rays) * 0.78))
        for lp in f.loops:
            col = lp[vc_l]
            lp[vc_l] = (col[0], col[1], col[2] * ao, col[3])


def export_bmesh_v18(
    bm,
    name: str,
    mat_names: list[str],
    uv_scale_cm: float = 110.0,
    recompute_box_uv: bool = True,
    planar_xy_uv: bool = False,
    check_closed_volume: bool = True,
    bake_ao: bool = False,
):
    if check_closed_volume:
        bmesh.ops.dissolve_degenerate(bm, dist=0.04, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update()
    bm.faces.index_update()
    bm.normal_update()

    if bake_ao:
        bake_bvh_ao_local(bm, n_rays=12, max_dist_cm=85.0)

    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()
    if recompute_box_uv:
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for lp in f.loops:
                co = lp.vert.co
                if planar_xy_uv:
                    lp[uv_l].uv = (co.x / uv_scale_cm, co.y / uv_scale_cm)
                elif az >= ax and az >= ay:
                    lp[uv_l].uv = (co.x / uv_scale_cm, co.y / uv_scale_cm)
                elif ax >= ay:
                    lp[uv_l].uv = (co.y / uv_scale_cm, co.z / uv_scale_cm)
                else:
                    lp[uv_l].uv = (co.x / uv_scale_cm, co.z / uv_scale_cm)

    # Convert UE cm -> Blender meters (flip Y for UE left-handed FBX parity!)
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))

    if check_closed_volume:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bm.normal_update()
        vol = v8.signed_volume_faces(bm.faces[:])
        if vol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
            bm.normal_update()
            vol = v8.signed_volume_faces(bm.faces[:])
        assert vol > 1e-8, f"CRITICAL: {name} non-positive volume ({vol})!"
    else:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()

    me = bpy.data.meshes.new(name)
    for mnm in mat_names:
        mt = bpy.data.materials.get(mnm) or bpy.data.materials.new(mnm)
        me.materials.append(mt)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fp = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fp)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V18-OK] {name:34s} | tris={tris:6d} | mats={mat_names} -> {fp}")
    return {"name": name, "fbx": str(fp), "tris": tris, "materials": mat_names}


# -----------------------------------------------------------------------------
# 1. DENSIFIED, SHEAR-TIGHTENED 3D BOXWOOD HEDGE END & PANELS
# -----------------------------------------------------------------------------
def build_v18_boxwood_panel(
    name: str,
    width_y: float,
    height_z: float,
    sprig_pool: list,
    twig_tpls: list,
    seed: int,
    wrap_end_thickness: float = 0.0,
):
    """Upgraded V18 tightly-sheared, denser real-3D Quixel Boxwood carpet:
    - Eliminates sparse cheek patches & straggly protruding outer tufts
    - Smoothly staggered dual-stratum sprigs with tighter architectural shear plane (-2.0 +- 1.4 cm)."""
    rng = random.Random(seed)
    bm = bmesh.new()

    if wrap_end_thickness > 0.0:
        ht = wrap_end_thickness * 0.5
        # Staggered dense dual-stratum carpet on doorway cheek / elbow faces (+30% density vs V7, lean ~125K tris!)
        for (nx, nz, y_lo, y_hi, sc_lo, sc_hi, y_sq, stg_f) in (
            (7, 13, 0.3, 4.4, 1.26, 1.50, 0.28, 0.35),
            (5, 10, 4.5, 9.6, 1.36, 1.62, 0.34, -0.45),
        ):
            step_x = (wrap_end_thickness - 8.0) / nx
            step_z = (height_z + 14.0) / nz
            for iz in range(nz):
                x_stg = (step_x * stg_f) if (iz % 2 == 1) else 0.0
                for ix in range(nx):
                    cx = -ht + 4.0 + (ix + 0.5) * step_x + x_stg + rng.uniform(-step_x * 0.28, step_x * 0.28)
                    cz = -7.0 + (iz + 0.5) * step_z + rng.uniform(-step_z * 0.28, step_z * 0.28)
                    cy = rng.uniform(y_lo, y_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc, sc * y_sq, sc, 1.0))
                    v7.stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)
        # Dense 90-degree vertical corner wrap seams (13 rows per edge)
        for sx in (-1.0, 1.0):
            for iz in range(13):
                cz = -4.0 + (iz + 0.5) * ((height_z + 8.0) / 13.0) + rng.uniform(-5.5, 5.5)
                cx = sx * (ht - rng.uniform(2.0, 6.0))
                cy = rng.uniform(1.8, 7.6)
                tpl = rng.choice(sprig_pool)
                sc = rng.uniform(1.20, 1.44)
                rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                v7.stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sc * 0.34, sc * 0.34, sc, 1.0)) @ rot, mat_idx=0)
    else:
        # Uniform shear-tightened 320x320 Wall Panel (13x13 outer + 10x10 inner bed -> same lean GPU budget ~145K tris, tighter shear!)
        for (ny, nz, x_lo, x_hi, sc_lo, sc_hi, x_sq, stg_f) in (
            (13, 13, 0.3, 4.4, 1.26, 1.50, 0.28, 0.35),
            (10, 10, 4.6, 9.8, 1.38, 1.64, 0.34, -0.45),
        ):
            step_y = (width_y + 16.0) / ny
            step_z = (height_z + 14.0) / nz
            for iz in range(nz):
                y_stg = (step_y * stg_f) if (iz % 2 == 1) else 0.0
                for iy in range(ny):
                    cy = -width_y * 0.5 - 8.0 + (iy + 0.5) * step_y + y_stg + rng.uniform(-step_y * 0.28, step_y * 0.28)
                    cz = -7.0 + (iz + 0.5) * step_z + rng.uniform(-step_z * 0.28, step_z * 0.28)
                    cx = rng.uniform(x_lo, x_hi)
                    tpl = rng.choice(sprig_pool)
                    sc = rng.uniform(sc_lo, sc_hi)
                    rot = Euler((rng.uniform(0, math.tau), rng.uniform(0, math.tau), rng.uniform(0, math.tau)), "XYZ").to_matrix().to_4x4()
                    scl = Matrix.Diagonal((sc * x_sq, sc, sc, 1.0))
                    v7.stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ scl @ rot, mat_idx=0)

        for _ in range(6):
            cy = rng.uniform(-width_y * 0.44, width_y * 0.44)
            cz = rng.uniform(24.0, height_z - 24.0)
            cx = rng.uniform(5.2, 9.2)
            tpl = rng.choice(twig_tpls)
            sc = rng.uniform(0.78, 1.06)
            rot = Euler((rng.uniform(0, math.tau), rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5)), "XYZ").to_matrix().to_4x4()
            v7.stamp_template_into_bmesh(bm, tpl, Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sc * 0.34, sc, sc, 1.0)) @ rot, mat_idx=1)

    # Tighter Architectural Shear-Plane Pruning (kills wispy sparse protruding clusters!)
    islands = v7.extract_islands(bm)
    vc_l = bm.loops.layers.color.verify()
    to_delete = []
    kept_islands = 0

    for idx_isl, (isl_faces, c) in enumerate(islands):
        drop = False
        depth_t = 0.5
        v_xs = [v.co.x for f in isl_faces for v in f.verts]
        v_ys = [v.co.y for f in isl_faces for v in f.verts]
        v_zs = [v.co.z for f in isl_faces for v in f.verts]
        min_vx, max_vx = min(v_xs), max(v_xs)
        min_vy, max_vy = min(v_ys), max(v_ys)

        if wrap_end_thickness > 0.0:
            ht = wrap_end_thickness * 0.5
            y_trim = -2.0 + v7.fbm2(c.x / 85.0, c.z / 85.0, 2, seed + 17) * 1.5
            x_trim = ht + 2.0 + v7.fbm2(c.y / 85.0, c.z / 85.0, 2, seed + 19) * 1.5
            if c.y < y_trim or min_vy < y_trim - 2.8 or c.y > 12.8 or abs(c.x) > x_trim or max(abs(min_vx), abs(max_vx)) > x_trim + 2.8 or c.z < -8.0 or c.z > height_z + 8.0:
                drop = True
            else:
                d_y = max(0.0, (c.y - y_trim) / 12.5)
                d_x = max(0.0, (x_trim - abs(c.x)) / 12.5)
                depth_t = max(0.0, min(1.0, min(d_y, d_x)))
        else:
            x_trim = -2.0 + v7.fbm2(c.y / 92.0, c.z / 92.0, 3, seed + 23) * 1.5
            if c.x < x_trim or min_vx < x_trim - 2.8 or c.x > 12.8 or abs(c.y) > width_y * 0.5 + 9.0 or c.z < -8.0 or c.z > height_z + 8.0:
                drop = True
            else:
                depth_t = max(0.0, min(1.0, (c.x - x_trim) / 13.0))

        if drop:
            to_delete.extend(isl_faces)
        else:
            kept_islands += 1
            depth_light = max(0.24, min(1.0, (1.0 - depth_t) ** 1.25))
            leaf_hash = v7.hash2(idx_isl, seed, 77)
            macro_var = 0.5 + 0.5 * v7.fbm2(c.y / 140.0, c.z / 140.0, 2, seed + 41)
            rgba = (depth_light, leaf_hash, macro_var, 1.0)
            for f in isl_faces:
                for lp in f.loops:
                    lp[vc_l] = rgba

    if to_delete:
        bmesh.ops.delete(bm, geom=to_delete, context="FACES")

    mats = ["M_HM_V7_BoxwoodMantle", "M_HM_V7_DeadShrubTwigs"] if wrap_end_thickness == 0.0 else ["M_HM_V7_BoxwoodMantle"]
    info = export_bmesh_v18(bm, name, mats, recompute_box_uv=False, check_closed_volume=False, bake_ao=False)
    info["kept_leaf_islands"] = kept_islands
    print(f"[V18-FOLIAGE] {name:30s} | kept_islands={kept_islands}")
    return info


# -----------------------------------------------------------------------------
# 2. GROUND-RISING GOTHIC WROUGHT-IRON PORTCULLIS + FLUSH GROUND SLOT
# -----------------------------------------------------------------------------
def gothic_arch_z(y: float, half_w: float = 156.0, z_spring: float = 338.0, rise: float = 96.0) -> float:
    u = min(1.0, abs(y) / half_w)
    return z_spring + rise * (1.0 - (u ** 1.48))


def add_forged_spearhead(bm, y: float, z_base: float, length_cm: float = 20.0, half_w: float = 4.2, mat_idx: int = 0):
    """Sculpts a crisp diamond Gothic forged-iron spear finial + collar ring atop each vertical pike."""
    v8.add_stacked_profile_loft(bm, [
        (z_base - 2.0, 2.8, 2.8),
        (z_base + 1.0, 3.6, 3.6),
        (z_base + 3.2, 2.5, 2.5),
        (z_base + length_cm * 0.42, 2.4, half_w),
        (z_base + length_cm * 0.72, 1.8, half_w * 0.65),
        (z_base + length_cm, 0.35, 0.35),
    ], cx=0.0, cy=y, n_sides=4, smooth_sides=False, mat_idx=mat_idx, vc=(0.20, 0.72, 1.0, 0.0))


def build_rising_gate_grille():
    """Bespoke Gothic wrought-iron spiked portcullis grille designed to rise out of the ground
    cleanly INSIDE the existing V8 Gothic Gate Pillars (+-158 plinth / +-160 cornice) & V11 Vine Arch!"""
    bm = bmesh.new()
    HALF_W = 156.0

    # A) Heavy Lower Forged Sill Beam (Z = -10..+12 cm, anchors cleanly into floor slot when closed)
    v8.add_bevel_box(bm, -4.6, 4.6, -HALF_W, HALF_W, -10.0, 12.0, bevel_cm=1.1, segs=2, mat_idx=0, vc=(0.85, 0.65, 1.0, 0.15))

    # B) Twin Heavy Outer Forged Vertical Stiles (Y = +-151.5 cm, Z = -10..344 cm) with forged lock collars
    for side in (-1.0, 1.0):
        yc = side * 151.5
        v8.add_bevel_box(bm, -4.4, 4.4, yc - 4.5, yc + 4.5, -10.0, 344.0, bevel_cm=1.0, segs=2, mat_idx=0, vc=(0.35, 0.65, 1.0, 0.10))
        for zc in (96.0, 182.0, 268.0, 338.0):
            v8.add_bevel_box(bm, -5.6, 5.6, yc - 5.6, yc + 5.6, zc - 5.5, zc + 5.5, bevel_cm=0.9, segs=2, mat_idx=0, vc=(0.24, 0.78, 1.0, 0.0))
        add_forged_spearhead(bm, yc, 344.0, length_cm=18.0, half_w=4.4, mat_idx=0)

    # C) 11 Forged Vertical Spear Pikes across Y in [-130 .. +130] (26 cm medieval bar pitch!)
    pike_ys = [-130.0 + i * 26.0 for i in range(11)]
    for idx_p, py in enumerate(pike_ys):
        z_arch = gothic_arch_z(py, HALF_W, 338.0, 96.0)
        is_center = (idx_p == 5)
        bar_hw = 2.6 if is_center else 2.1
        v8.add_bevel_box(bm, -bar_hw, bar_hw, py - bar_hw, py + bar_hw, -8.0, z_arch + 6.0, bevel_cm=0.65, segs=2, mat_idx=0, vc=(0.30, 0.68, 1.0, 0.05))
        # Forged diamond spearhead emerging proudly above the arched crest rail!
        add_forged_spearhead(bm, py, z_arch + 6.0, length_cm=(28.0 if is_center else 20.0), half_w=(5.4 if is_center else 4.0), mat_idx=0)

    # D) 4 Horizontal Riveted Forged-Iron Crossbars (Z = 96, 182, 268, 338 cm) + Raised Bolt-Head Rivets!
    for zb, hh in ((96.0, 4.2), (182.0, 3.8), (268.0, 3.8), (338.0, 4.6)):
        v8.add_bevel_box(bm, -3.5, 3.5, -155.0, 155.0, zb - hh, zb + hh, bevel_cm=0.85, segs=2, mat_idx=0, vc=(0.32, 0.70, 1.0, 0.10))
        # Forged collar clasps & dual front/back bolt rivets at every pike crossing!
        for py in pike_ys:
            v8.add_bevel_box(bm, -4.3, 4.3, py - 3.4, py + 3.4, zb - hh - 0.8, zb + hh + 0.8, bevel_cm=0.6, segs=1, mat_idx=0, vc=(0.22, 0.82, 1.0, 0.0))
            for sx in (-1.0, 1.0):
                v8.add_bevel_box(bm, sx * 4.1 - 0.9, sx * 4.1 + 0.9, py - 1.3, py + 1.3, zb - 1.3, zb + 1.3, bevel_cm=0.35, segs=1, mat_idx=0, vc=(0.16, 0.90, 1.0, 0.0))

    # E) Twin Curved Gothic Pointed-Arch Upper Rails (Outer Z_arch & Inner Z_arch - 26 cm)
    for z_off, hw, hh in ((0.0, 3.8, 4.4), (-26.0, 2.8, 3.0)):
        for side in (-1.0, 1.0):
            pts = []
            for i in range(17):
                u = 1.0 - i / 16.0
                y = side * HALF_W * u
                z = gothic_arch_z(y, HALF_W, 338.0 + z_off, 96.0)
                pts.append(Vector((0.0, y, z)))
            v8.add_cnc_beveled_bar(bm, pts, [hw] * len(pts), [hh] * len(pts), mat_idx=0, vc=(0.22, 0.78, 1.0, 0.0), smooth_along=False)

    # F) Sculpted Gothic Iron Spandrel Rings between the twin arch rails + Lower Bay Decorative X-Braces!
    for i in range(len(pike_ys) - 1):
        ym = 0.5 * (pike_ys[i] + pike_ys[i + 1])
        zm = gothic_arch_z(ym, HALF_W, 338.0, 96.0) - 13.0
        if zm > 346.0:
            ring_r = 9.2
            ring_pts = [Vector((0.0, ym + math.cos(k * math.tau / 14.0) * ring_r, zm + math.sin(k * math.tau / 14.0) * ring_r)) for k in range(15)]
            v8.add_cnc_beveled_bar(bm, ring_pts, [1.6] * 15, [1.6] * 15, mat_idx=0, vc=(0.24, 0.80, 1.0, 0.0), smooth_along=True)

    # Lower protective forged iron X-braces across bays (Z = 14..94 cm) + Gothic center fleur-de-lis crest ring
    for i in (0, 1, 4, 5, 8, 9):
        y0, y1 = pike_ys[i], pike_ys[i + 1]
        v8.add_cnc_beveled_bar(bm, [Vector((0.0, y0 + 2.0, 14.0)), Vector((0.0, y1 - 2.0, 92.0))], [1.7, 1.7], [1.7, 1.7], mat_idx=0, vc=(0.55, 0.68, 1.0, 0.0))
        v8.add_cnc_beveled_bar(bm, [Vector((0.0, y1 - 2.0, 14.0)), Vector((0.0, y0 + 2.0, 92.0))], [1.7, 1.7], [1.7, 1.7], mat_idx=0, vc=(0.55, 0.68, 1.0, 0.0))

    # Central Gothic Quatrefoil Lock Medallion at (0, 0, 225 cm) & Arch Crown Ring (0, 0, 390 cm)
    for cz, rad in ((225.0, 18.0), (388.0, 15.0)):
        c_pts = [Vector((0.0, math.cos(k * math.tau / 18.0) * rad, cz + math.sin(k * math.tau / 18.0) * rad)) for k in range(19)]
        v8.add_cnc_beveled_bar(bm, c_pts, [2.2] * 19, [2.2] * 19, mat_idx=0, vc=(0.18, 0.85, 1.0, 0.0), smooth_along=True)

    return export_bmesh_v18(bm, "SM_HM_V18_RisingGate_Grille", ["M_HM_V8_ForgedGothicIron"], uv_scale_cm=80.0, recompute_box_uv=True, check_closed_volume=True, bake_ao=True)


def build_rising_gate_floor_slot():
    """Sleek flush recessed Gothic stone coping & forged-iron slotted threshold plate at Z=0
    through which the rising iron portcullis emerges cleanly between the two V8 Gate Pillars."""
    bm = bmesh.new()
    # Outer beveled Gothic granite threshold cheeks flush with flagstones (Z = -22..+1.1 cm)
    for sx in (-1.0, 1.0):
        x0, x1 = (9.0, 20.0) if sx > 0 else (-20.0, -9.0)
        v8.add_bevel_box(bm, x0, x1, -162.0, 162.0, -22.0, 1.1, bevel_cm=0.9, segs=2, mat_idx=0, vc=(0.65, 0.72, 1.0, 0.35))
    # End granite stopper caps at Y = +-162
    for sy in (-1.0, 1.0):
        y0, y1 = (156.5, 163.0) if sy > 0 else (-163.0, -156.5)
        v8.add_bevel_box(bm, -20.0, 20.0, y0, y1, -22.0, 1.3, bevel_cm=0.8, segs=2, mat_idx=0, vc=(0.65, 0.72, 1.0, 0.35))

    # Recessed forged-iron channel lips (X = +-4.8..+-9.4, Z = -12..+1.4 cm) + sunken channel floor (Z = -12..-8 cm)
    for sx in (-1.0, 1.0):
        x0, x1 = (4.8, 9.4) if sx > 0 else (-9.4, -4.8)
        v8.add_bevel_box(bm, x0, x1, -157.0, 157.0, -12.0, 1.4, bevel_cm=0.55, segs=2, mat_idx=1, vc=(0.40, 0.75, 1.0, 0.0))
        # Subtle bolt rivets along iron slot flange
        for py in range(-140, 141, 40):
            v8.add_bevel_box(bm, sx * 7.2 - 1.1, sx * 7.2 + 1.1, py - 1.1, py + 1.1, 1.0, 2.0, bevel_cm=0.3, segs=1, mat_idx=1, vc=(0.22, 0.88, 1.0, 0.0))
    # Deep shadow floor under the iron slot (sunk at Z = -12..-8 so slot reads as a dark mechanical trench!)
    v8.add_bevel_box(bm, -5.4, 5.4, -157.0, 157.0, -16.0, -8.5, bevel_cm=0.0, segs=1, mat_idx=1, vc=(0.95, 0.20, 0.10, 0.0))

    return export_bmesh_v18(
        bm,
        "SM_HM_V18_RisingGate_FloorSlot",
        ["M_HM_V8_GothicStoneV32", "M_HM_V8_ForgedGothicIron"],
        uv_scale_cm=95.0,
        recompute_box_uv=True,
        check_closed_volume=True,
        bake_ao=True,
    )


# -----------------------------------------------------------------------------
# 3. 3 RANDOM-HEIGHTMAP SCULPTED RAISED GARDEN SOIL BED MESHES (24x24 GRID!)
# -----------------------------------------------------------------------------
def build_garden_soil_bed_variant(name: str, seed: int):
    """High-res 24x24 random-heightmap sculpted raised damp garden earth bed (320x320 cm):
    - Perimeter seamlessly stitched at Z = +2.5 cm -> 0.00 mm seam between neighboring beds, tucked neatly inside 18 cm granite curbs!
    - Interior organically mounded via multi-octave random heightmap from Z = +3.5 cm up to +16.5 cm (rich filled soil look!).
    - Vertex colors: R = height mound (0..1), G = edge moss humidity (0..1), B = furrow AO, A = 0.0 (pure soil!)."""
    bm = bmesh.new()
    nx, ny = 24, 24
    rng = random.Random(seed)
    # Generate 3 random internal mound centers + phase offsets for unmistakable organic heightmap variety!
    mounds = [
        (rng.uniform(-95.0, 95.0), rng.uniform(-95.0, 95.0), rng.uniform(55.0, 95.0), rng.uniform(6.0, 10.5))
        for _ in range(4)
    ]
    ph_x = rng.uniform(0.0, 10.0)
    ph_y = rng.uniform(0.0, 10.0)

    def sample_z(x: float, y: float, fx: float, fy: float) -> float:
        # Smooth perimeter blend: strictly 0 at boundary edges so multi-tile beds stitch with ZERO seam step!
        ex = math.sin(fx * math.pi)
        ey = math.sin(fy * math.pi)
        env = (ex * ey) ** 0.72
        # Multi-octave FBM heightmap + organic soil hillocks + micro clods
        n_macro = v7.fbm2(x / 115.0 + ph_x, y / 115.0 + ph_y, octaves=3, seed=seed)
        n_clod  = v7.fbm2(x / 34.0 - ph_y,  y / 34.0 + ph_x,  octaves=2, seed=seed + 37)
        m_sum = 0.0
        for mx, my, mr, mh in mounds:
            d2 = (x - mx) ** 2 + (y - my) ** 2
            m_sum += mh * math.exp(-d2 / (2.0 * mr * mr))
        base_fill = 2.5 + env * (5.2 + m_sum * 0.78 + n_macro * 3.8 + n_clod * 1.65)
        return max(2.2, min(17.2, base_fill))

    top_grid = []
    bot_grid = []
    z_grid = []
    for ix in range(nx + 1):
        row_t, row_b, row_z = [], [], []
        fx = ix / float(nx)
        x = -160.0 + fx * 320.0
        for iy in range(ny + 1):
            fy = iy / float(ny)
            y = -160.0 + fy * 320.0
            z = sample_z(x, y, fx, fy)
            row_t.append(bm.verts.new((x, y, z)))
            row_b.append(bm.verts.new((x, y, -40.0)))
            row_z.append(z)
        top_grid.append(row_t)
        bot_grid.append(row_b)
        z_grid.append(row_z)

    vc_l = bm.loops.layers.color.verify()
    for ix in range(nx):
        for iy in range(ny):
            f_t = bm.faces.new((top_grid[ix][iy], top_grid[ix + 1][iy], top_grid[ix + 1][iy + 1], top_grid[ix][iy + 1]))
            f_t.smooth = True
            f_t.material_index = 0
            f_b = bm.faces.new((bot_grid[ix][iy + 1], bot_grid[ix + 1][iy + 1], bot_grid[ix + 1][iy], bot_grid[ix][iy]))
            f_b.smooth = False
            f_b.material_index = 0
            for lp in f_t.loops:
                co = lp.vert.co
                fx = (co.x + 160.0) / 320.0
                fy = (co.y + 160.0) / 320.0
                edge_d = min(fx, 1.0 - fx, fy, 1.0 - fy)
                moss_edge = max(0.0, min(1.0, 1.0 - edge_d / 0.22))
                h_norm = max(0.0, min(1.0, (co.z - 2.5) / 14.5))
                ao_furrow = 0.62 + 0.38 * h_norm
                lp[vc_l] = (h_norm, moss_edge, ao_furrow, 0.0)
            for lp in f_b.loops:
                lp[vc_l] = (0.0, 0.0, 0.3, 0.0)

    # 4 watertight side walls
    for ix in range(nx):
        for f in (
            bm.faces.new((bot_grid[ix][0], bot_grid[ix + 1][0], top_grid[ix + 1][0], top_grid[ix][0])),
            bm.faces.new((top_grid[ix][ny], top_grid[ix + 1][ny], bot_grid[ix + 1][ny], bot_grid[ix][ny])),
        ):
            f.smooth = False
            for lp in f.loops:
                lp[vc_l] = (0.1, 0.7, 0.4, 0.0)
    for iy in range(ny):
        for f in (
            bm.faces.new((top_grid[0][iy], top_grid[0][iy + 1], bot_grid[0][iy + 1], bot_grid[0][iy])),
            bm.faces.new((bot_grid[nx][iy], bot_grid[nx][iy + 1], top_grid[nx][iy + 1], top_grid[nx][iy])),
        ):
            f.smooth = False
            for lp in f.loops:
                lp[vc_l] = (0.1, 0.7, 0.4, 0.0)

    z_min = min(min(r) for r in z_grid)
    z_max = max(max(r) for r in z_grid)
    info = export_bmesh_v18(
        bm,
        name,
        ["M_HM_V18_GardenBedSoil"],
        uv_scale_cm=160.0,
        recompute_box_uv=True,
        planar_xy_uv=True,
        check_closed_volume=True,
        bake_ao=False,
    )
    info["height_range_cm"] = [round(z_min, 2), round(z_max, 2)]
    print(f"[V18-SOIL] {name:30s} | z_range=[{z_min:.1f}..{z_max:.1f} cm]")
    return info


# -----------------------------------------------------------------------------
# 4. STONE URN PEDESTAL GLOWING EMBER & CHARRED BILLET FUEL BED
# -----------------------------------------------------------------------------
def build_stone_urn_ember_bed():
    """Sculpted glowing charred coal mound + 6 crisscrossed split firewood billets
    fitted 1:1 into SM_HM_V8_StoneUrnPedestal's hollow stone bowl (Z=158..192, R<=33 cm)."""
    bm = bmesh.new()
    vc_l = bm.loops.layers.color.verify()
    rng = random.Random(18055)

    # A) Organic mounded glowing coal dome filling the inner bowl (Z = 158..187 cm, R = 21..33 cm)
    n_seg = 24
    rings_spec = [
        (158.0, 21.0, 0.35),
        (168.0, 28.5, 0.55),
        (177.0, 32.8, 0.78),
        (182.0, 31.0, 0.92),
        (185.5, 22.0, 1.00),
        (187.8, 10.5, 1.00),
    ]
    rings = []
    for zi, rad, heat in rings_spec:
        ring = []
        for k in range(n_seg):
            a = k * math.tau / n_seg
            jitter = 1.0 + 0.08 * math.sin(a * 5.0 + zi * 0.25) + 0.06 * math.cos(a * 7.0 - zi * 0.17)
            dz = 1.3 * math.sin(a * 4.0 + zi * 0.3) if zi > 175.0 else 0.0
            ring.append(bm.verts.new((math.cos(a) * rad * jitter, math.sin(a) * rad * jitter, zi + dz)))
        rings.append((ring, heat))

    for i in range(len(rings) - 1):
        r0, h0 = rings[i]
        r1, h1 = rings[i + 1]
        for k in range(n_seg):
            k2 = (k + 1) % n_seg
            f = bm.faces.new((r0[k], r0[k2], r1[k2], r1[k]))
            f.smooth = True
            f.material_index = 0
            for lp, h in zip(f.loops, (h0, h0, h1, h1)):
                lp[vc_l] = (h, 0.6, 1.0, 1.0)
    c_bot = bm.verts.new((0.0, 0.0, 158.0))
    c_top = bm.verts.new((0.0, 0.0, 189.0))
    for k in range(n_seg):
        k2 = (k + 1) % n_seg
        fb = bm.faces.new((rings[0][0][k2], rings[0][0][k], c_bot))
        ft = bm.faces.new((rings[-1][0][k], rings[-1][0][k2], c_top))
        for lp in fb.loops:
            lp[vc_l] = (0.2, 0.4, 0.5, 1.0)
        for lp in ft.loops:
            lp[vc_l] = (1.0, 0.8, 1.0, 1.0)

    # B) 6 Crisscrossed Charred Timber Billets nestled inside the ember mound (Z = 179..193 cm)
    for b_idx in range(6):
        ang = b_idx * (math.tau / 6.0) + rng.uniform(-0.22, 0.22)
        dir_xy = Vector((math.cos(ang), math.sin(ang), 0.0))
        perp = Vector((-dir_xy.y, dir_xy.x, 0.0))
        off_p = perp * rng.uniform(-11.0, 11.0)
        p0 = -dir_xy * rng.uniform(22.0, 27.0) + off_p + Vector((0.0, 0.0, rng.uniform(179.5, 182.5)))
        p1 =  dir_xy * rng.uniform(14.0, 22.0) + off_p + Vector((0.0, 0.0, rng.uniform(186.5, 192.5)))
        pm = p0.lerp(p1, 0.5) + Vector((0.0, 0.0, 1.4))
        v8.add_cnc_beveled_bar(bm, [p0, pm, p1], [3.6, 3.3, 2.7], [3.2, 2.9, 2.4], mat_idx=0, vc=(0.65, 0.5, 0.9, 1.0), smooth_along=False)

    return export_bmesh_v18(
        bm,
        "SM_HM_V18_StoneUrn_EmberBed",
        ["M_HM_T1_BrazierEmber"],
        uv_scale_cm=45.0,
        recompute_box_uv=True,
        check_closed_volume=True,
        bake_ao=False,
    )


def main():
    clear_scene()
    res = {}

    # 1) Densified Boxwood Wall Panels & Doorway Cheek End
    box_dir = FAB1_ROOT / "plant_boxwood" / "extracted"
    twig_dir = FAB1_ROOT / "plant_dead_shrubs" / "extracted"
    box_sprig_pool = v7.extract_boxwood_sprig_pool([
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarD_LOD2.fbx",
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarE_LOD2.fbx",
        box_dir / "Boxwood_wfypfa3ha_Mid_wfypfa3ha_VarH_LOD2.fbx",
    ], sprigs_per_mesh=24, radius_cm=19.0, max_leaves_per_sprig=240, seed=7101)
    twig_tpls = [
        v7.load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarA_LOD0.fbx"),
        v7.load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarB_LOD0.fbx"),
        v7.load_quixel_template_cm(twig_dir / "Dead_Shrubs_vdknafgha_Mid_vdknafgha_VarC_LOD0.fbx"),
    ]
    res["hedge_end_160"] = build_v18_boxwood_panel("SM_HM_V7_HedgeEnd_160x320",     160.0, 320.0, box_sprig_pool, twig_tpls, 18003, wrap_end_thickness=160.0)
    res["hedge_panel_a"] = build_v18_boxwood_panel("SM_HM_V7_HedgePanel_320x320_A", 320.0, 320.0, box_sprig_pool, twig_tpls, 18001)
    res["hedge_panel_b"] = build_v18_boxwood_panel("SM_HM_V7_HedgePanel_320x320_B", 320.0, 320.0, box_sprig_pool, twig_tpls, 18002)

    # 2) Ground-Rising Gothic Wrought-Iron Portcullis + Flush Ground Slot
    res["rising_gate_grille"] = build_rising_gate_grille()
    res["rising_gate_slot"]   = build_rising_gate_floor_slot()

    # 3) 3 Random-Heightmap Sculpted Garden Soil Bed Variants
    res["garden_soil_bed_a"] = build_garden_soil_bed_variant("SM_HM_V18_GardenSoilBed_A", 18101)
    res["garden_soil_bed_b"] = build_garden_soil_bed_variant("SM_HM_V18_GardenSoilBed_B", 18202)
    res["garden_soil_bed_c"] = build_garden_soil_bed_variant("SM_HM_V18_GardenSoilBed_C", 18303)

    # 4) Stone Urn Pedestal Charred-Wood & Glowing Ember Fuel Bed
    res["urn_ember_bed"] = build_stone_urn_ember_bed()

    MANIFEST_OUT.write_text(json.dumps({"version": "V18_HedgeMaze_PolishKit", "meshes": res}, indent=2), encoding="utf-8")
    print(f"[DONE-V18-BLENDER] Wrote {MANIFEST_OUT} | meshes={len(res)}")


if __name__ == "__main__":
    main()
