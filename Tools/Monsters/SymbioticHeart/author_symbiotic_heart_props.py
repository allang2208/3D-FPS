"""Blender 5.1 Bespoke Combat Prop Authoring Script for QuarryCavern Boss 「共生心脏 (SymbioticHeart)」.

Authors & exports native centimeter (scale_length=0.01) Non-Nanite StaticMeshes with explicit LODs,
real 16-ray 3D BVH Crevice AO + Convex Curvature vertex colors (`Col`), shared 2K PBR texture set,
and Cycles studio QA sheet:

  1. SM_SymbioticHeart_CrystalMeteor (3 LODs: ~6.5k / ~3.0k / ~1.2k tris, ~115x115x155 cm):
     - Hero falling Magic Crystal Meteor summoned in 3 waves during Boss Attack #2 (`魔晶落石攻击`).
     - Sculpted jagged dark-basalt meteorite core with fractured impact channels,
       12 cleaved hexagonal sapphire crystal prisms erupting from dark calcified eruption collars
       (3 upper crown spires, 5 oblique radial barbs, 4 downward impact fangs),
       and 6 pulsing crimson arterial symbiotic veins threading through the basalt clefts.
  2. SM_SymbioticHeart_BasaltChunk_01..03 (2 LODs each: ~1.1k / ~460 tris, 38..62 cm):
     - Three distinct angular quarry basalt & sapphire-veined stone chunks for:
       (a) Symbiotic Altar awakening lower-pedestal stone shedding (`石座剥落碎岩表现`),
       (b) Crystal Meteor ground impact shatter debris, and
       (c) Symbiotic Heart Boss death collapse stone-collar/crown shatter.
     - Reuses `T_SymbioticHeart_CrystalMeteor_*` 2K textures -> +0 MB extra VRAM!

Dual-Drive Outputs:
  - Sources/FBX/Textures: F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart/{BlenderMaster,Textures,Exports/Props}/
  - QA Sheet:             F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210/SymbioticHeart_Props_MeteorAndBasaltChunks_Sheet.png
"""
from __future__ import annotations

import json
import math
import random
import time
from pathlib import Path

import bmesh
import bpy
import mathutils
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
import numpy as np

MON_SRC    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Monsters/SymbioticHeart")
MASTER_DIR = MON_SRC / "BlenderMaster"
TEX_DIR    = MON_SRC / "Textures"
PROP_DIR   = MON_SRC / "Exports" / "Props"
REVIEW_DIR = Path(r"F:/FPSGAMEData/ArtReviews/SymbioticHeart_20261210")

# Region tags stored on faces -> maps UVs to dedicated 2K texture quadrants!
REG_BASALT = 1  # Bottom-Left  (0..0.5, 0..0.5): Dark fractured quarry basalt host rock
REG_CRYS   = 2  # Top-Left     (0..0.5, 0.5..1): Cleaved deep-indigo -> glowing ice-sapphire crystal
REG_VEIN   = 3  # Bottom-Right (0.5..1, 0..0.5): Pulsing crimson arterial symbiotic flesh-vein
REG_COLLAR = 4  # Top-Right    (0.5..1, 0.5..1): Calcified dark-slate crystal eruption crater collar


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else (hi if v > hi else v)


def smoothstep(e0: float, e1: float, x: float) -> float:
    t = clamp((x - e0) / max(1e-6, e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def fbm3(p: Vector, seed: float = 0.0) -> float:
    q = Vector((p.x + seed * 17.3, p.y - seed * 9.1, p.z + seed * 6.7))
    v = 0.55 * mathutils.noise.noise(q)
    v += 0.29 * mathutils.noise.noise(q * 2.17 + Vector((4.2, -1.9, 3.3)))
    v += 0.16 * mathutils.noise.noise(q * 4.41 + Vector((-2.7, 5.1, -1.4)))
    return float(v)


def clear_scene_cm() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01
    scene.unit_settings.length_unit = "CENTIMETERS"


def make_ortho_basis(axis_z: Vector) -> tuple[Vector, Vector, Vector]:
    z = axis_z.normalized()
    ref = Vector((0.0, 0.0, 1.0)) if abs(z.z) < 0.92 else Vector((1.0, 0.0, 0.0))
    x = ref.cross(z).normalized()
    y = z.cross(x).normalized()
    return x, y, z


def add_faceted_basalt_boulder(
    bm: bmesh.types.BMesh,
    reg_layer,
    center: Vector,
    radii: Vector,
    subdiv: int,
    seed: float,
    chisel_planes: list[tuple[Vector, float]],
    crag_amp: float = 0.24,
) -> None:
    """Sculpts an angular fractured basalt rock core with real planar cleavage cuts & sharp rock ridges."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    verts = ret["verts"]
    faces = list({f for v in verts for f in v.link_faces})

    for v in verts:
        d = v.co.normalized()
        # Stepped Voronoi-like angular rock ridge displacement
        n1 = fbm3(d * 2.25, seed=seed)
        n2 = abs(fbm3(d * 4.80, seed=seed + 11.4))
        ridge = 1.0 - 2.0 * n2  # Sharp rock edges!
        r = 1.0 + crag_amp * n1 + 0.11 * ridge
        p = Vector((d.x * radii.x * r, d.y * radii.y * r, d.z * radii.z * r))

        # Apply crisp geological cleavage fracture planes so it reads as cleaved quarry basalt, NOT a potato!
        for plane_n, plane_d in chisel_planes:
            pn = plane_n.normalized()
            proj = p.dot(pn)
            if proj > plane_d:
                # Flatten hard against cleavage plane with tiny rock step micro-relief
                p -= pn * (proj - plane_d) * 0.86
                p += pn * (fbm3(p * 0.06, seed=seed + 29.0) * 2.2)

        v.co = center + p

    for f in faces:
        f[reg_layer] = REG_BASALT
        f.smooth = False  # Hard fractured rock facets!


def add_cleaved_crystal_prism(
    bm: bmesh.types.BMesh,
    reg_layer,
    base_pos: Vector,
    direction: Vector,
    length_cm: float,
    base_radius_cm: float,
    sides: int = 6,
    seed: float = 0.0,
    with_collar: bool = True,
) -> None:
    """Sculpts a crisp stepped hexagonal sapphire crystal prism + jagged calcified eruption collar."""
    bx, by, bz = make_ortho_basis(direction)
    rng = random.Random(int(seed * 9973) + 17)

    # Asymmetric facet radii for authentic natural quartz/sapphire cleavage
    facet_r = [base_radius_cm * rng.uniform(0.84, 1.18) for _ in range(sides)]
    rot_off = rng.uniform(0.0, math.tau)

    # 1) Optional low jagged dark-rock eruption rim gripping the crystal root (never buries crystal!)
    if with_collar:
        col_h = min(10.0, length_cm * 0.22)
        col_rings = []
        for iz, (zc, rmul) in enumerate([(-4.0, 1.44), (col_h * 0.45, 1.30), (col_h, 1.08)]):
            ring = []
            for k in range(sides * 2):
                ang = rot_off + (k / float(sides * 2)) * math.tau
                jag = 1.0 + (0.18 if (k % 2 == 0) else -0.08) + 0.08 * rng.uniform(-1.0, 1.0)
                rr = base_radius_cm * rmul * jag
                z_jit = zc + (rng.uniform(-2.0, 3.0) if iz == 2 else rng.uniform(-1.0, 1.0))
                pt = base_pos + bx * (math.cos(ang) * rr) + by * (math.sin(ang) * rr) + bz * z_jit
                ring.append(bm.verts.new(pt))
            col_rings.append(ring)
        for ir in range(len(col_rings) - 1):
            r0, r1 = col_rings[ir], col_rings[ir + 1]
            n = len(r0)
            for k in range(n):
                f = bm.faces.new((r0[k], r0[(k + 1) % n], r1[(k + 1) % n], r1[k]))
                f[reg_layer] = REG_COLLAR
                f.smooth = False
        top_c = bm.verts.new(base_pos + bz * (col_h * 0.65))
        n = len(col_rings[-1])
        for k in range(n):
            f = bm.faces.new((col_rings[-1][k], col_rings[-1][(k + 1) % n], top_c))
            f[reg_layer] = REG_COLLAR
            f.smooth = False

    # 2) Multi-step hexagonal crystal shaft + razor-beveled pyramidal termination
    # Station z fractions & taper profiles (includes subtle stepped crystal shoulder!)
    stations = [
        (-0.08, 1.06, 0.0),
        ( 0.42, 0.98, 0.0),
        ( 0.46, 0.88, 0.03),  # Crisp mineral growth step!
        ( 0.78, 0.76, 0.02),
    ]
    rings = []
    for zf, rsc, twist in stations:
        ring = []
        for k in range(sides):
            ang = rot_off + twist + (k / float(sides)) * math.tau
            rr = facet_r[k] * rsc
            pt = base_pos + bx * (math.cos(ang) * rr) + by * (math.sin(ang) * rr) + bz * (zf * length_cm)
            ring.append(bm.verts.new(pt))
        rings.append(ring)

    # Asymmetric chisel tip (slightly off-axis like real cleaved sapphire!)
    tip_off = bx * (base_radius_cm * rng.uniform(-0.18, 0.18)) + by * (base_radius_cm * rng.uniform(-0.18, 0.18))
    v_tip = bm.verts.new(base_pos + bz * length_cm + tip_off)
    v_bot = bm.verts.new(base_pos - bz * (0.10 * length_cm))

    for ir in range(len(rings) - 1):
        r0, r1 = rings[ir], rings[ir + 1]
        for k in range(sides):
            f = bm.faces.new((r0[k], r0[(k + 1) % sides], r1[(k + 1) % sides], r1[k]))
            f[reg_layer] = REG_CRYS
            f.smooth = False

    # Sharp pyramid termination & base cap
    for k in range(sides):
        f_top = bm.faces.new((rings[-1][k], rings[-1][(k + 1) % sides], v_tip))
        f_top[reg_layer] = REG_CRYS
        f_top.smooth = False
        f_bot = bm.faces.new((rings[0][(k + 1) % sides], rings[0][k], v_bot))
        f_bot[reg_layer] = REG_CRYS
        f_bot.smooth = False


def add_arterial_vein_tube(
    bm: bmesh.types.BMesh,
    reg_layer,
    pts: list[Vector],
    r_start: float,
    r_end: float,
    segs: int = 7,
) -> None:
    """Sculpts a raised organic crimson arterial tendon hugging the basalt rock clefts."""
    rings = []
    n_pts = len(pts)
    for i, p in enumerate(pts):
        t = i / float(max(1, n_pts - 1))
        tang = (pts[min(n_pts - 1, i + 1)] - pts[max(0, i - 1)]).normalized()
        bx, by, _ = make_ortho_basis(tang)
        # Organic swelling along artery + tapered roots
        bulb = 1.0 + 0.25 * math.sin(t * math.pi * 3.0)
        rad = (r_start * (1.0 - t) + r_end * t) * (0.65 + 0.35 * math.sin(t * math.pi)) * bulb
        ring = []
        for k in range(segs):
            ang = (k / float(segs)) * math.tau
            ell = 1.0 + 0.16 * math.cos(ang * 2.0)
            ring.append(bm.verts.new(p + bx * (math.cos(ang) * rad * ell) + by * (math.sin(ang) * rad / ell)))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(segs):
            f = bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
            f[reg_layer] = REG_VEIN
            f.smooth = True

    c0 = bm.verts.new(pts[0])
    c1 = bm.verts.new(pts[-1])
    for k in range(segs):
        f0 = bm.faces.new((rings[0][(k + 1) % segs], rings[0][k], c0))
        f0[reg_layer] = REG_VEIN; f0.smooth = True
        f1 = bm.faces.new((rings[-1][k], rings[-1][(k + 1) % segs], c1))
        f1[reg_layer] = REG_VEIN; f1.smooth = True


def assign_quadrant_box_uvs_and_bvh_ao(me: bpy.types.Mesh, bm: bmesh.types.BMesh, reg_layer) -> None:
    """Computes clean triplanar box-projected UVs packed into 4 texture quadrants + genuine 16-ray 3D BVH
    crevice AO (VertexColor.R) and convex crystal/rock edge curvature (VertexColor.G)!"""
    uv_layer = bm.loops.layers.uv.verify()

    quad_offsets = {
        REG_BASALT: (0.02, 0.02),
        REG_CRYS:   (0.02, 0.52),
        REG_VEIN:   (0.52, 0.02),
        REG_COLLAR: (0.52, 0.52),
    }
    uv_span = 0.46
    uv_scale = 0.0085  # ~118 cm tile

    for f in bm.faces:
        reg = int(f[reg_layer]) if f[reg_layer] in quad_offsets else REG_BASALT
        u0, v0 = quad_offsets[reg]
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                pu, pv = co.x, co.y
            elif ax >= ay:
                pu, pv = co.y, co.z
            else:
                pu, pv = co.x, co.z
            lu = u0 + ((pu * uv_scale) % 1.0) * uv_span
            lv = v0 + ((pv * uv_scale) % 1.0) * uv_span
            loop[uv_layer].uv = (lu, lv)

    # Real 16-ray 3D BVH Ambient Occlusion + Convex Edge Highlight
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)

    # Golden-spiral hemisphere sample directions
    hemi_dirs = []
    n_rays = 16
    golden = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n_rays):
        z = 0.12 + 0.86 * (i + 0.5) / float(n_rays)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = golden * i
        hemi_dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, z)).normalized())

    col_layer = bm.loops.layers.color.new("Col")
    ray_dist = 42.0
    eps = 0.35

    v_ao = {}
    v_edge = {}
    for v in bm.verts:
        nrm = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        bx, by, bz = make_ortho_basis(nrm)
        hits = 0
        for hd in hemi_dirs:
            wdir = (bx * hd.x + by * hd.y + bz * hd.z).normalized()
            loc, _, _, dist = bvh.ray_cast(v.co + nrm * eps, wdir, ray_dist)
            if loc is not None and dist is not None and dist < ray_dist:
                hits += 1
        ao = clamp(1.0 - (hits / float(n_rays)) * 0.82, 0.16, 1.0)

        # Convex curvature estimate from dihedral angle with linked edges
        conv = 0.0
        n_e = 0
        for e in v.link_edges:
            if len(e.link_faces) == 2:
                f0, f1 = e.link_faces[0], e.link_faces[1]
                ang = f0.normal.angle(f1.normal, 0.0)
                ov = e.other_vert(v)
                d_to = (ov.co - v.co).normalized()
                # Positive dot against inward normal => convex ridge!
                sgn = 1.0 if d_to.dot(nrm) < 0.0 else -0.5
                conv += clamp(ang / 1.4, 0.0, 1.0) * sgn
                n_e += 1
        edge_w = clamp(0.15 + (conv / max(1, n_e)) * 0.95, 0.0, 1.0)
        v_ao[v.index] = ao
        v_edge[v.index] = edge_w

    for f in bm.faces:
        reg = int(f[reg_layer])
        reg_f = (reg - 1) / 3.0
        for loop in f.loops:
            vi = loop.vert.index
            loop[col_layer] = (v_ao.get(vi, 0.8), v_edge.get(vi, 0.3), reg_f, 1.0)

    bm.to_mesh(me)
    me.update()


def build_crystal_meteor_object() -> bpy.types.Object:
    """Authors hero SM_SymbioticHeart_CrystalMeteor (~125x115x175 cm, asymmetrical jagged crystal-cleaved
    falling quarry meteorite with clustered sapphire crystal geodes & surface-hugging crimson veins!)."""
    bm = bmesh.new()
    reg_layer = bm.faces.layers.int.new("reg")

    # 1) Dramatic chiseled wedge-anvil basalt meteorite (heavy angular silhouette, ZERO round sea-mine ball!)
    chisel_planes = [
        (Vector(( 0.85,  0.30, -0.44)), 34.0),
        (Vector((-0.82,  0.36, -0.44)), 33.0),
        (Vector(( 0.12, -0.90, -0.42)), 32.0),
        (Vector((-0.20,  0.88,  0.42)), 38.0),
        (Vector(( 0.68, -0.52,  0.52)), 40.0),
        (Vector((-0.66, -0.54,  0.52)), 39.0),
        (Vector(( 0.04,  0.10, -0.99)), 48.0),
        (Vector((-0.18, -0.22,  0.96)), 52.0),
    ]
    add_faceted_basalt_boulder(
        bm, reg_layer,
        center=Vector((0.0, 0.0, 0.0)),
        radii=Vector((46.0, 42.0, 60.0)),
        subdiv=4,
        seed=4.2,
        chisel_planes=chisel_planes,
        crag_amp=0.30,
    )
    # Asymmetric cleaved basalt shelf & fractured tail ridge
    add_faceted_basalt_boulder(
        bm, reg_layer,
        center=Vector((20.0, -14.0, 16.0)),
        radii=Vector((30.0, 24.0, 34.0)),
        subdiv=3,
        seed=17.8,
        chisel_planes=[(Vector((0.92, -0.35, 0.18)), 20.0), (Vector((0.18, -0.94, -0.28)), 18.0)],
        crag_amp=0.28,
    )
    add_faceted_basalt_boulder(
        bm, reg_layer,
        center=Vector((-18.0, 16.0, -14.0)),
        radii=Vector((26.0, 24.0, 28.0)),
        subdiv=3,
        seed=29.5,
        chisel_planes=[(Vector((-0.85, 0.45, -0.25)), 18.0), (Vector((0.0, 0.85, -0.52)), 18.0)],
        crag_amp=0.26,
    )

    # Snapshot basalt rock BVH so surface veins hug the EXACT outer rock face (+2.0 cm proud!)
    bm.normal_update()
    rock_bvh = BVHTree.FromBMesh(bm)

    def project_onto_rock_surface(dir_vec: Vector, lift_cm: float = 1.8) -> Vector:
        d = dir_vec.normalized()
        origin = d * 120.0
        loc, nrm, _, _ = rock_bvh.ray_cast(origin, -d, 130.0)
        if loc is not None:
            return loc + d * lift_cm
        return d * 42.0

    # 2) Organic Multi-Scale Sapphire Crystal Geode Clusters (4 asymmetric clustered erupts, NOT uniform spikes!)
    def add_crystal_cluster(anchor_dir: Vector, main_len: float, main_rad: float, seed_base: float, sub_count: int = 3):
        d0 = anchor_dir.normalized()
        base = project_onto_rock_surface(d0, lift_cm=-10.0)
        add_cleaved_crystal_prism(bm, reg_layer, base, d0, main_len, main_rad, sides=6, seed=seed_base, with_collar=True)
        bx, by, _ = make_ortho_basis(d0)
        rng = random.Random(int(seed_base * 1337))
        for k in range(sub_count):
            ang = (k / float(sub_count)) * math.tau + rng.uniform(-0.35, 0.35)
            tilt = rng.uniform(0.24, 0.46)
            sub_dir = (d0 + (bx * math.cos(ang) + by * math.sin(ang)) * tilt).normalized()
            sub_off = (bx * math.cos(ang) + by * math.sin(ang)) * (main_rad * rng.uniform(0.75, 1.25))
            sub_len = main_len * rng.uniform(0.46, 0.72)
            sub_rad = main_rad * rng.uniform(0.48, 0.70)
            add_cleaved_crystal_prism(bm, reg_layer, base + sub_off, sub_dir, sub_len, sub_rad, sides=6, seed=seed_base + 1.7 * (k + 1), with_collar=False)

    # Cluster 1: Massive Dorsal Crown Obelisk Geode (towering vertical-diagonal plume!)
    add_crystal_cluster(Vector(( 0.14, -0.10,  0.98)), main_len=82.0, main_rad=18.0, seed_base=1.1, sub_count=4)
    # Cluster 2: Wicked Piercing Nose Spearhead Cluster (leading edge slamming into player!)
    add_crystal_cluster(Vector((-0.06, -0.12, -0.99)), main_len=66.0, main_rad=16.5, seed_base=3.4, sub_count=3)
    # Cluster 3: Fierce Starboard Shoulder Cleave Cluster
    add_crystal_cluster(Vector(( 0.84, -0.44,  0.30)), main_len=58.0, main_rad=13.5, seed_base=6.2, sub_count=3)
    # Cluster 4: Fierce Port-Rear Counterbalance Cluster
    add_crystal_cluster(Vector((-0.82,  0.48,  0.32)), main_len=54.0, main_rad=12.8, seed_base=8.9, sub_count=3)
    # Cluster 5: Front-Lower Jagged Crystal Rib Burst
    add_crystal_cluster(Vector((-0.38, -0.84, -0.38)), main_len=46.0, main_rad=11.0, seed_base=11.3, sub_count=2)

    # 3) Organic sinuous dark-crimson arterial tendrils half-embedded in the basalt clefts (zero straight pipe look!)
    vein_dir_arcs = [
        [Vector((0.14, -0.10, 0.96)), Vector((0.52, -0.36, 0.62)), Vector((0.82, -0.44, 0.28)), Vector((0.58, -0.52, -0.45)), Vector((-0.05, -0.12, -0.96))],
        [Vector((0.02,  0.14, 0.96)), Vector((-0.44, -0.34, 0.68)), Vector((-0.72, -0.52, 0.14)), Vector((-0.38, -0.82, -0.36)), Vector((-0.08, -0.14, -0.96))],
        [Vector((-0.14, 0.12, 0.96)), Vector((-0.56, 0.42, 0.60)), Vector((-0.82, 0.48, 0.30)), Vector((-0.54, 0.60, -0.46)), Vector((-0.04, 0.12, -0.96))],
        [Vector((0.80, -0.40, 0.28)), Vector((0.32, -0.82, 0.24)), Vector((-0.26, -0.88, -0.18)), Vector((-0.38, -0.82, -0.38))],
        [Vector((0.22,  0.22, 0.92)), Vector((0.55,  0.64, 0.42)), Vector((0.46,  0.74, -0.20)), Vector((0.08,  0.42, -0.82))],
    ]
    for vi, arc in enumerate(vein_dir_arcs):
        pts_surf = []
        n_seg = 18
        for step in range(n_seg + 1):
            u = step / float(n_seg)
            # Smooth piecewise cubic-like Catmull interpolation + organic 3D noise meander
            f_idx = u * (len(arc) - 1)
            i0 = min(len(arc) - 2, int(math.floor(f_idx)))
            frac = f_idx - i0
            d_base = arc[i0].lerp(arc[i0 + 1], frac).normalized()
            wig = Vector((
                fbm3(d_base * 3.8, seed=vi * 7.1 + 1.0),
                fbm3(d_base * 3.8, seed=vi * 7.1 + 3.3),
                fbm3(d_base * 3.8, seed=vi * 7.1 + 5.7),
            )) * (0.24 * math.sin(u * math.pi))
            d_wig = (d_base + wig).normalized()
            pts_surf.append(project_onto_rock_surface(d_wig, lift_cm=-0.4))
        add_arterial_vein_tube(bm, reg_layer, pts_surf, r_start=2.9, r_end=1.4, segs=7)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()

    me = bpy.data.meshes.new("SM_SymbioticHeart_CrystalMeteor")
    assign_quadrant_box_uvs_and_bvh_ao(me, bm, reg_layer)
    bm.free()

    obj = bpy.data.objects.new("SM_SymbioticHeart_CrystalMeteor", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_basalt_chunk_object(index: int) -> bpy.types.Object:
    """Authors 3 distinct sculpted Quarry Basalt & Embedded Sapphire/Vein Stone Chunks (38..62 cm)."""
    bm = bmesh.new()
    reg_layer = bm.faces.layers.int.new("reg")

    configs = {
        1: (
            Vector((29.0, 22.0, 19.0)),
            [(Vector((0.8, 0.3, 0.5)), 18.0), (Vector((-0.7, -0.5, 0.4)), 17.0), (Vector((0.1, 0.9, -0.4)), 15.0), (Vector((0.0, 0.0, -1.0)), 14.0)],
            [
                (Vector((9.0, 3.0, 8.0)), Vector((0.42, 0.22, 0.88)), 28.0, 6.4, 21.1),
                (Vector((14.0, 7.0, 6.0)), Vector((0.68, 0.42, 0.60)), 19.0, 4.4, 21.9),
                (Vector((-11.0, -5.0, 6.0)), Vector((-0.62, -0.34, 0.71)), 22.0, 5.0, 22.3),
            ],
            [Vector((-0.7, 0.5, 0.35)), Vector((-0.1, 0.72, 0.55)), Vector((0.45, 0.35, 0.55)), Vector((0.75, -0.25, 0.15))],
            31.4,
        ),
        2: (
            Vector((24.0, 27.0, 15.0)),
            [(Vector((0.7, -0.6, 0.35)), 16.0), (Vector((-0.8, 0.4, 0.45)), 16.0), (Vector((0.2, 0.1, 0.95)), 12.0), (Vector((-0.1, -0.9, -0.3)), 16.0)],
            [
                (Vector((-8.0, 9.0, 5.0)), Vector((-0.44, 0.56, 0.70)), 25.0, 5.8, 33.7),
                (Vector((10.0, -7.0, 4.0)), Vector((0.66, -0.50, 0.56)), 21.0, 4.8, 34.9),
            ],
            [Vector((-0.65, -0.55, 0.28)), Vector((0.0, -0.2, 0.85)), Vector((0.62, 0.45, 0.35))],
            47.2,
        ),
        3: (
            Vector((32.0, 17.0, 14.0)),
            [(Vector((0.3, 0.85, 0.42)), 13.0), (Vector((-0.4, -0.82, 0.40)), 13.0), (Vector((0.92, -0.2, -0.3)), 22.0), (Vector((-0.88, 0.25, -0.4)), 21.0)],
            [
                (Vector((5.0, -2.0, 6.0)), Vector((0.22, -0.18, 0.96)), 25.0, 5.6, 51.5),
                (Vector((-8.0, 2.0, 5.0)), Vector((-0.38, 0.24, 0.89)), 18.0, 4.2, 52.8),
            ],
            [Vector((-0.82, 0.25, 0.18)), Vector((-0.15, 0.58, 0.65)), Vector((0.55, 0.32, 0.58)), Vector((0.85, -0.15, 0.08))],
            63.8,
        ),
    }
    radii, planes, crystals, vein_dirs, seed = configs[index]
    add_faceted_basalt_boulder(bm, reg_layer, Vector((0, 0, 0)), radii, subdiv=3, seed=seed, chisel_planes=planes, crag_amp=0.30)
    bm.normal_update()
    rbvh = BVHTree.FromBMesh(bm)
    def surf(dv: Vector) -> Vector:
        d = dv.normalized()
        loc, _, _, _ = rbvh.ray_cast(d * 60.0, -d, 70.0)
        return (loc + d * 1.1) if loc is not None else d * 16.0
    for pos, d, ln, rad, sd in crystals:
        add_cleaved_crystal_prism(bm, reg_layer, pos, d, ln, rad, sides=6, seed=sd, with_collar=True)
    vpts = []
    for i in range(len(vein_dirs) - 1):
        for s in range(3):
            vpts.append(surf(vein_dirs[i].lerp(vein_dirs[i + 1], s / 3.0)))
    vpts.append(surf(vein_dirs[-1]))
    add_arterial_vein_tube(bm, reg_layer, vpts, r_start=2.3, r_end=1.7, segs=6)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.index_update()

    name = f"SM_SymbioticHeart_BasaltChunk_0{index}"
    me = bpy.data.meshes.new(name)
    assign_quadrant_box_uvs_and_bvh_ao(me, bm, reg_layer)
    bm.free()

    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def generate_2k_meteor_textures() -> dict[str, Path]:
    """Synthesizes calibrated 2048x2048 PBR texture atlas (BC, ORM, N, Emissive) for CrystalMeteor & BasaltChunks:
       BL (0..0.5, 0..0.5) : Fractured dark Quarry Cavern basalt with subtle quartz mica flecks
       TL (0..0.5, 0.5..1) : Cleaved dark-indigo -> radiant ice-sapphire crystal internal facets
       BR (0.5..1, 0..0.5) : Wet crimson arterial symbiotic muscle & glowing capillary striations
       TR (0.5..1, 0.5..1) : Calcified dark-slate basalt eruption crater collar
    """
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    N = 2048
    half = N // 2

    # Fast vectorized procedural multi-octave value noise (NumPy, deterministic!)
    rng = np.random.default_rng(20261210)
    def tile_noise(grid: int, out_sz: int) -> np.ndarray:
        base = rng.random((grid, grid), dtype=np.float32)
        ys = np.linspace(0, grid, out_sz, endpoint=False, dtype=np.float32)
        xs = np.linspace(0, grid, out_sz, endpoint=False, dtype=np.float32)
        y0 = np.floor(ys).astype(np.int32) % grid
        x0 = np.floor(xs).astype(np.int32) % grid
        y1 = (y0 + 1) % grid
        x1 = (x0 + 1) % grid
        fy = ys - np.floor(ys)
        fx = xs - np.floor(xs)
        fy = fy * fy * (3.0 - 2.0 * fy)
        fx = fx * fx * (3.0 - 2.0 * fx)
        c00 = base[y0[:, None], x0[None, :]]
        c10 = base[y0[:, None], x1[None, :]]
        c01 = base[y1[:, None], x0[None, :]]
        c11 = base[y1[:, None], x1[None, :]]
        return (c00 * (1 - fx) + c10 * fx) * (1 - fy[:, None]) + (c01 * (1 - fx) + c11 * fx) * fy[:, None]

    def fbm_q(sz: int) -> np.ndarray:
        return (
            0.50 * tile_noise(16, sz)
            + 0.27 * tile_noise(36, sz)
            + 0.15 * tile_noise(84, sz)
            + 0.08 * tile_noise(180, sz)
        )

    n_rock = fbm_q(half)
    n_crk  = np.abs(fbm_q(half) - 0.5) * 2.0
    n_crys = fbm_q(half)
    n_vein = fbm_q(half)
    n_col  = fbm_q(half)

    # Coordinate grids inside quadrant [0..1]
    yy, xx = np.mgrid[0:half, 0:half].astype(np.float32) / float(half)

    bc = np.zeros((N, N, 3), dtype=np.float32)
    orm = np.zeros((N, N, 3), dtype=np.float32)   # R=AO, G=Roughness, B=Metallic
    hgt = np.zeros((N, N), dtype=np.float32)
    em  = np.zeros((N, N, 3), dtype=np.float32)

    # Quadrant BL (y: 0..half, x: 0..half) -> Fractured dark quarry basalt (matching SymbioticAltar palette!)
    crack_mask = np.clip((0.14 - n_crk) / 0.14, 0.0, 1.0)
    strata = 0.5 + 0.5 * np.sin((yy * 18.0 + n_rock * 4.5) * math.pi)
    rock_lum = 0.14 + 0.14 * n_rock + 0.04 * strata - 0.09 * crack_mask
    bc[0:half, 0:half, 0] = np.clip(rock_lum * 0.94, 0.04, 0.36)
    bc[0:half, 0:half, 1] = np.clip(rock_lum * 0.98, 0.04, 0.38)
    bc[0:half, 0:half, 2] = np.clip(rock_lum * 1.08, 0.05, 0.42)
    # Subtle glowing blue sapphire fissure veins deep inside basalt cracks!
    fissure_glow = np.power(crack_mask, 2.2) * np.clip((n_rock - 0.44) * 3.2, 0.0, 1.0)
    em[0:half, 0:half, 0] = fissure_glow * 0.08
    em[0:half, 0:half, 1] = fissure_glow * 0.36
    em[0:half, 0:half, 2] = fissure_glow * 0.85
    orm[0:half, 0:half, 0] = np.clip(0.88 - 0.45 * crack_mask, 0.35, 1.0)  # AO
    orm[0:half, 0:half, 1] = np.clip(0.76 + 0.16 * (1.0 - n_rock), 0.55, 0.95)  # Roughness
    orm[0:half, 0:half, 2] = 0.04  # Metallic
    hgt[0:half, 0:half]    = np.clip(n_rock * 0.72 + strata * 0.18 - crack_mask * 0.55, 0.0, 1.0)

    # Quadrant TL (y: half..N, x: 0..half) -> Rich Deep-Indigo / Electric Ice-Sapphire Crystal (matching Boss crown!)
    striation = 0.5 + 0.5 * np.sin((xx * 26.0 + n_crys * 2.2) * math.pi)
    internal_fracture = np.clip((0.16 - np.abs(n_crys - 0.48)) / 0.16, 0.0, 1.0)
    bc[half:N, 0:half, 0] = np.clip(0.02 + 0.06 * n_crys + 0.22 * internal_fracture, 0.01, 0.42)
    bc[half:N, 0:half, 1] = np.clip(0.10 + 0.26 * n_crys + 0.34 * internal_fracture, 0.06, 0.78)
    bc[half:N, 0:half, 2] = np.clip(0.42 + 0.44 * n_crys + 0.14 * striation, 0.28, 1.00)
    crys_em = 0.28 + 0.44 * n_crys + 0.65 * internal_fracture
    em[half:N, 0:half, 0] = np.clip(crys_em * 0.08, 0.0, 1.0)
    em[half:N, 0:half, 1] = np.clip(crys_em * 0.42, 0.0, 1.0)
    em[half:N, 0:half, 2] = np.clip(crys_em * 1.00, 0.0, 1.0)
    orm[half:N, 0:half, 0] = 0.94
    orm[half:N, 0:half, 1] = np.clip(0.08 + 0.14 * (1.0 - striation) + 0.10 * internal_fracture, 0.05, 0.34)
    orm[half:N, 0:half, 2] = 0.12
    hgt[half:N, 0:half]    = np.clip(0.5 + 0.25 * striation + 0.22 * n_crys - 0.20 * internal_fracture, 0.0, 1.0)

    # Quadrant BR (y: 0..half, x: half..N) -> Deep Coagulated Arterial Burgundy-Crimson Symbiotic Tendons
    fibers = 0.5 + 0.5 * np.sin((yy * 46.0 + n_vein * 6.0) * math.pi)
    pulse_core = np.power(np.clip((n_vein - 0.42) * 2.4, 0.0, 1.0), 1.6)
    bc[0:half, half:N, 0] = np.clip(0.14 + 0.18 * n_vein + 0.06 * fibers, 0.07, 0.36)
    bc[0:half, half:N, 1] = np.clip(0.015 + 0.025 * n_vein, 0.01, 0.05)
    bc[0:half, half:N, 2] = np.clip(0.025 + 0.035 * n_vein, 0.01, 0.07)
    em[0:half, half:N, 0] = np.clip(0.24 + 0.62 * pulse_core, 0.0, 0.95)
    em[0:half, half:N, 1] = np.clip(0.01 + 0.04 * pulse_core, 0.0, 0.10)
    em[0:half, half:N, 2] = np.clip(0.02 + 0.05 * pulse_core, 0.0, 0.12)
    orm[0:half, half:N, 0] = 0.78
    orm[0:half, half:N, 1] = np.clip(0.18 + 0.18 * (1.0 - fibers), 0.14, 0.42)
    orm[0:half, half:N, 2] = 0.02
    hgt[0:half, half:N]    = np.clip(0.42 + 0.38 * fibers + 0.20 * n_vein, 0.0, 1.0)

    # Quadrant TR (y: half..N, x: half..N) -> Calcified Dark-Slate Eruption Crater Collar
    col_lum = 0.11 + 0.13 * n_col
    bc[half:N, half:N, 0] = np.clip(col_lum * 1.06, 0.05, 0.32)
    bc[half:N, half:N, 1] = np.clip(col_lum * 1.00, 0.05, 0.30)
    bc[half:N, half:N, 2] = np.clip(col_lum * 0.98, 0.05, 0.30)
    orm[half:N, half:N, 0] = np.clip(0.74 + 0.20 * n_col, 0.45, 1.0)
    orm[half:N, half:N, 1] = np.clip(0.80 + 0.12 * (1.0 - n_col), 0.65, 0.95)
    orm[half:N, half:N, 2] = 0.04
    hgt[half:N, half:N]    = np.clip(n_col, 0.0, 1.0)

    # Compute tangent-space Normal map from height field (DirectX/UE green-down convention!)
    gx = np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)
    gy = np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)
    strength = 4.2
    nx = -gx * strength
    ny =  gy * strength
    nz = np.ones_like(hgt, dtype=np.float32)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack([nx * inv_l * 0.5 + 0.5, ny * inv_l * 0.5 + 0.5, nz * inv_l * 0.5 + 0.5], axis=-1)

    def save_img(arr_rgb: np.ndarray, path: Path, is_srgb: bool) -> Path:
        rgba = np.ones((N, N, 4), dtype=np.float32)
        rgba[:, :, :3] = np.clip(arr_rgb, 0.0, 1.0)
        img = bpy.data.images.new(path.stem, width=N, height=N, alpha=False)
        img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        img.pixels.foreach_set(rgba.ravel())
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)
        return path

    return {
        "BC":       save_img(bc,  TEX_DIR / "T_SymbioticHeart_CrystalMeteor_BC.png",       True),
        "ORM":      save_img(orm, TEX_DIR / "T_SymbioticHeart_CrystalMeteor_ORM.png",      False),
        "N":        save_img(nrm, TEX_DIR / "T_SymbioticHeart_CrystalMeteor_N.png",        False),
        "Emissive": save_img(em,  TEX_DIR / "T_SymbioticHeart_CrystalMeteor_Emissive.png", True),
    }


def make_preview_material(tex_paths: dict[str, Path]) -> bpy.types.Material:
    mat = bpy.data.materials.new("M_SymbioticHeart_CrystalMeteor")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    def load_tex(path: Path, is_noncolor: bool):
        n = nt.nodes.new("ShaderNodeTexImage")
        img = bpy.data.images.load(str(path))
        if is_noncolor:
            img.colorspace_settings.name = "Non-Color"
        n.image = img
        return n

    t_bc  = load_tex(tex_paths["BC"], False)
    t_orm = load_tex(tex_paths["ORM"], True)
    t_n   = load_tex(tex_paths["N"], True)
    t_em  = load_tex(tex_paths["Emissive"], False)

    vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
    sep_vc = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(vc.outputs["Color"], sep_vc.inputs["Color"])

    # Multiply BaseColor by real 3D BVH AO!
    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = "RGBA"; mix_ao.blend_type = "MULTIPLY"; mix_ao.inputs["Factor"].default_value = 0.85
    nt.links.new(t_bc.outputs["Color"], mix_ao.inputs["A"])
    nt.links.new(sep_vc.outputs["Red"], mix_ao.inputs["B"])
    nt.links.new(mix_ao.outputs["Result"], bsdf.inputs["Base Color"])

    sep_orm = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep_orm.inputs["Color"])
    nt.links.new(sep_orm.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep_orm.outputs["Blue"],  bsdf.inputs["Metallic"])

    nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.inputs["Strength"].default_value = 0.85
    nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(t_em.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 2.6
    return mat


def export_static_lods(obj: bpy.types.Object, base_name: str, ratios: list[float]) -> list[dict]:
    PROP_DIR.mkdir(parents=True, exist_ok=True)
    receipts = []
    for lod_idx, ratio in enumerate(ratios):
        dup = obj.copy()
        dup.data = obj.data.copy()
        dup.name = base_name if lod_idx == 0 else f"{base_name}_LOD{lod_idx}"
        bpy.context.scene.collection.objects.link(dup)

        if ratio < 0.999:
            mod = dup.modifiers.new("Dec", "DECIMATE")
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT")
            dup.select_set(True)
            bpy.context.view_layer.objects.active = dup
            bpy.ops.object.modifier_apply(modifier=mod.name)

        # Triangulate cleanly for deterministic UE LOD triangle count
        bm = bmesh.new(); bm.from_mesh(dup.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        tris = len(bm.faces)
        bm.to_mesh(dup.data); bm.free()

        out_fbx = PROP_DIR / f"{base_name}_LOD{lod_idx}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            use_mesh_modifiers=True,
            mesh_smooth_type="FACE",
            use_tspace=True,
            colors_type="LINEAR",
        )
        receipts.append({"lod": lod_idx, "tris": tris, "fbx": str(out_fbx)})
        bpy.data.objects.remove(dup, do_unlink=True)
    return receipts


def render_props_qa_sheet(meteor: bpy.types.Object, chunks: list[bpy.types.Object]) -> Path:
    """Renders a crisp 2x4 (8-panel) Cycles studio QA sheet:
       Row 1: SM_SymbioticHeart_CrystalMeteor from 4 hero angles (Front-3Q, Side, Back-3Q, Bottom Impact Fangs)
       Row 2: SM_SymbioticHeart_BasaltChunk_01..03 individually + assembled Pedestal Cluster Trio!"""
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
    scene.cycles.samples = 36
    scene.cycles.use_denoising = True
    tw, th = 480, 480
    scene.render.resolution_x = tw
    scene.render.resolution_y = th
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("PropQAWorld")
    scene.world = world; world.use_nodes = True
    wnt = world.node_tree; wnt.nodes.clear()
    wout = wnt.nodes.new("ShaderNodeOutputWorld")
    wbg = wnt.nodes.new("ShaderNodeBackground")
    wbg.inputs[0].default_value = (0.04, 0.045, 0.06, 1.0)
    wbg.inputs[1].default_value = 0.65
    wnt.links.new(wbg.outputs["Background"], wout.inputs["Surface"])

    def add_light(name, loc, tgt, energy, col, sz):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.color = col; ld.size = sz
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - lo.location).to_track_quat("-Z", "Y").to_euler()

    add_light("Key",  (-210, -240, 190), (0, 0, 0), 3200000.0, (0.98, 0.94, 0.88), 160.0)
    add_light("Rim",  ( 220,  220, 160), (0, 0, 0), 2600000.0, (0.45, 0.72, 1.00), 140.0)
    add_light("Fill", ( 180, -180, -90), (0, 0, 0), 1400000.0, (0.95, 0.44, 0.46), 120.0)

    cam_d = bpy.data.cameras.new("PropCam"); cam_d.lens = 50; cam_d.clip_end = 4000.0
    cam = bpy.data.objects.new("PropCam", cam_d)
    scene.collection.objects.link(cam); scene.camera = cam

    all_objs = [meteor] + chunks
    pad = 10
    rows, cols = 2, 4
    sw = tw * cols + pad * (cols + 1)
    sh = th * rows + pad * (rows + 1)
    canvas = np.full((sh, sw, 4), [0.07, 0.075, 0.09, 1.0], dtype=np.float32)

    panels = [
        # Row 0: CrystalMeteor 4 angles (full unobstructed framing!)
        (0, 0, [meteor], (-255, -275,  80), (0, 0,  8), [(0, 0, 0)]),
        (0, 1, [meteor], ( 325,  -45,  55), (0, 0,  8), [(0, 0, 0)]),
        (0, 2, [meteor], ( 240,  265,  95), (0, 0,  8), [(0, 0, 0)]),
        (0, 3, [meteor], (-110, -240, -210), (0, 0, -4), [(0, 0, 0)]),
        # Row 1: BasaltChunks 1, 2, 3 + Trio cluster
        (1, 0, [chunks[0]], (-92, -98, 52), (0, 0, 4), [(0, 0, 0)]),
        (1, 1, [chunks[1]], (-88, -96, 52), (0, 0, 4), [(0, 0, 0)]),
        (1, 2, [chunks[2]], (-94, -98, 50), (0, 0, 4), [(0, 0, 0)]),
        (1, 3, chunks, (-125, -145, 76), (0, 0, 6), [(-36, 10, 0), (34, 6, 0), (0, -32, 0)]),
    ]

    tmp = REVIEW_DIR / "_tmp_prop_tile.png"
    for r, c, vis_objs, eye, aim, locs in panels:
        for o in all_objs:
            o.hide_render = True
        for o, lp in zip(vis_objs, locs):
            o.hide_render = False
            o.location = Vector(lp)
        cam.location = Vector(eye)
        cam.rotation_euler = (Vector(aim) - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = str(tmp)
        bpy.ops.render.render(write_still=True)

        im = bpy.data.images.load(str(tmp)); im.colorspace_settings.name = "Non-Color"
        arr = np.empty(tw * th * 4, dtype=np.float32); im.pixels.foreach_get(arr)
        bpy.data.images.remove(im)
        arr = arr.reshape((th, tw, 4))
        y0 = sh - pad - (r + 1) * th - r * pad
        x0 = pad + c * (tw + pad)
        canvas[y0:y0 + th, x0:x0 + tw, :] = arr

    for o in all_objs:
        o.hide_render = False
        o.location = Vector((0, 0, 0))
    tmp.unlink(missing_ok=True)
    sheet_path = REVIEW_DIR / "SymbioticHeart_Props_MeteorAndBasaltChunks_Sheet.png"
    sh_im = bpy.data.images.new("_PropSheet", width=sw, height=sh, alpha=False)
    sh_im.colorspace_settings.name = "Non-Color"
    sh_im.pixels.foreach_set(canvas.ravel())
    sh_im.filepath_raw = str(sheet_path); sh_im.file_format = "PNG"; sh_im.save()
    bpy.data.images.remove(sh_im)
    return sheet_path


def main() -> None:
    t0 = time.time()
    clear_scene_cm()
    tex_paths = generate_2k_meteor_textures()
    mat = make_preview_material(tex_paths)

    meteor = build_crystal_meteor_object()
    meteor.data.materials.append(mat)
    chunks = []
    for idx in (1, 2, 3):
        ch = build_basalt_chunk_object(idx)
        ch.data.materials.append(mat)
        chunks.append(ch)

    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "textures": {k: str(v) for k, v in tex_paths.items()},
        "meteor_lods": export_static_lods(meteor, "SM_SymbioticHeart_CrystalMeteor", [1.0, 0.48, 0.22]),
        "chunks_lods": {
            f"SM_SymbioticHeart_BasaltChunk_0{i+1}": export_static_lods(ch, f"SM_SymbioticHeart_BasaltChunk_0{i+1}", [1.0, 0.45])
            for i, ch in enumerate(chunks)
        },
    }

    sheet = render_props_qa_sheet(meteor, chunks)
    receipt["qa_sheet"] = str(sheet)
    receipt["elapsed_sec"] = round(time.time() - t0, 2)

    MASTER_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_DIR / "SM_SymbioticHeart_Props_Master.blend"))
    (MON_SRC / "symbiotic_heart_props_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("SYMBIOTIC_PROPS_DONE=" + json.dumps(receipt, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
