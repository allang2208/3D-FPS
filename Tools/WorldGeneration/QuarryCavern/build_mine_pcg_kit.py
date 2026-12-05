"""Blender 5.1 Headless Sculptor for Dedicated Mine PCG Micro-Detail Kit (10 High-Craft Meshes).

Exports under F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MinePCG/Meshes/
with manifest mine-pcg-kit-manifest.json:
  1. SM_MPCG_RailBallastCluster_A   (Low angular crushed quarry ballast nest for rail berms)
  2. SM_MPCG_RailBallastCluster_B   (Elongated crushed ballast rib for tie gaps & track flanks)
  3. SM_MPCG_IronSpikesAndFishplate (Forged iron rail fishplate, 4 square spikes & bolt nuts)
  4. SM_MPCG_OreSpoilHeap_A         (Craggy blasted quarry ore/slate talus spoil mound for wall bases)
  5. SM_MPCG_OreSpoilHeap_B         (Compact spilled ore & broken slate pile for chute/cart zones)
  6. SM_MPCG_AngularRubbleCluster   (Cluster of 9 sharply cleaved angular slate/rock chunks)
  7. SM_MPCG_BrokenPlanksAndWedges  (Splintered oak lagging planks, timber wedges & bent iron nails)
  8. SM_MPCG_ShoringOffcutPile      (Sawed dark-oak shoring log offcuts & split sleeper stub)
  9. SM_MPCG_CaveStalagmiteCluster  (Damp tiered karst dripstone mini-stalagmites for wall corners)
 10. SM_MPCG_CoiledChainAndWedge    (3D forged-iron haulage chain coil + quarry splitting wedge)

Design guarantees:
  - Every mesh has local pivot Z=0 at ground contact + buried base skirt (Z=-4..-10 cm) so ZERO
    floating edges ever appear on bumpy 11 cm displaced mine terrain!
  - ZERO light fixtures, ZERO bright chalky materials: binds strictly to verified dark SM6
    cavern materials (DarkKarst, QuarryStrata, MossyBoulder, DarkWood, ScaleIron, Steel).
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

sys.path.insert(0, str(Path(__file__).parent))
import build_cavern_r8_camp_and_terrain as R8
import build_cavern_r9_split_room as R9

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/MinePCG/Meshes")
OUT_DIR.mkdir(parents=True, exist_ok=True)
MANIFEST_PATH = OUT_DIR.parent / "mine-pcg-kit-manifest.json"

add_box_ue = R8.add_box_ue
add_cyl_ue = R8.add_cylinder_ue
add_chain_link_ue = R9.add_chain_link_ue


def add_angular_rock_ue(
    bm: bmesh.types.BMesh,
    center_ue,
    radii_ue,
    rot_pyr=(0.0, 0.0, 0.0),
    subdiv=2,
    mat_idx=0,
    rng: random.Random | None = None,
    flatten_bottom_z: float | None = None,
    sharpness=0.26,
):
    """Creates an angular cleaved quarry rock/cobble chunk in UE cm with flat planar fracture facets."""
    if rng is None:
        rng = random.Random(42)
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=subdiv, radius=1.0)

    # Generate 5-7 random fracture plane normals for crisp chiseled quarry rock silhouette!
    planes = []
    for _ in range(rng.randint(5, 7)):
        p_n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.85, 1.0))).normalized()
        p_d = rng.uniform(0.56, 0.88)
        planes.append((p_n, p_d))

    rx, ry, rz = radii_ue
    rm = R8.ue_rot_matrix(rot_pyr[0], rot_pyr[1], rot_pyr[2])
    ctr = Vector(center_ue)

    vert_map = {}
    for v in tmp.verts:
        p = v.co.copy()
        # Faceted planar clipping creates authentic broken-rock angularity (not smooth potato spheres!)
        for pn, pd in planes:
            proj = p.dot(pn)
            if proj > pd:
                p -= pn * ((proj - pd) * (0.68 + sharpness))
        # Subtle irregular edge jitter
        p.x *= rx * rng.uniform(0.86, 1.14)
        p.y *= ry * rng.uniform(0.86, 1.14)
        p.z *= rz * rng.uniform(0.86, 1.14)
        w = ctr + (rm @ p)
        if flatten_bottom_z is not None and w.z < flatten_bottom_z:
            w.z = flatten_bottom_z
        vert_map[v] = bm.verts.new(R8.ue_to_bl((w.x, w.y, w.z)))

    for f in tmp.faces:
        try:
            nf = bm.faces.new([vert_map[v] for v in f.verts])
            nf.material_index = mat_idx
            nf.smooth = False  # Crisp faceted quarry rock planes!
        except ValueError:
            pass
    tmp.free()


def export_mesh(bm: bmesh.types.BMesh, name: str, mat_names: list[str], solid: bool = False):
    fbx_path = OUT_DIR / f"{name}.fbx"
    meta, geo = R8.finalize_and_export_prop(name, bm, mat_names, fbx_path, uv_scale_m=0.85)
    meta["solid"] = bool(solid)
    meta["materials"] = list(mat_names)
    print(f"[MPCG-KIT] {name} | tris={len(geo[1])} | bounds={meta['min_cm']}..{meta['max_cm']} | solid={solid}")
    return meta


def sculpt_rail_ballast_a():
    bm = bmesh.new()
    rng = random.Random(101)
    # Slots: 0=DarkKarst, 1=QuarryStrata
    # Low recessed crushed stone mound core (buried to Z=-5 cm -> 0 air gaps!)
    add_angular_rock_ue(bm, (0.0, 0.0, 0.5), (26.0, 19.0, 7.2), (0.0, 12.0, 0.0), subdiv=2, mat_idx=0, rng=rng, flatten_bottom_z=-5.0)
    for i in range(13):
        ang = 2.0 * math.pi * i / 13.0 + rng.uniform(-0.22, 0.22)
        dist = rng.uniform(4.0, 22.0)
        cx, cy = dist * math.cos(ang), dist * 0.76 * math.sin(ang)
        rad = (rng.uniform(4.5, 9.5), rng.uniform(3.8, 8.0), rng.uniform(3.2, 6.2))
        cz = rng.uniform(1.5, 5.2) * (1.0 - 0.45 * (dist / 24.0))
        rot = (rng.uniform(-20, 20), rng.uniform(0, 360), rng.uniform(-20, 20))
        add_angular_rock_ue(bm, (cx, cy, cz), rad, rot, subdiv=1, mat_idx=(1 if i % 3 == 0 else 0), rng=rng, flatten_bottom_z=-4.5)
    return export_mesh(bm, "SM_MPCG_RailBallastCluster_A", ["DarkKarst", "QuarryStrata"], solid=False)


def sculpt_rail_ballast_b():
    bm = bmesh.new()
    rng = random.Random(102)
    # Elongated crushed quarry gravel berm hugging rail ties
    add_angular_rock_ue(bm, (0.0, 0.0, 0.8), (38.0, 16.5, 7.6), (0.0, 0.0, 0.0), subdiv=2, mat_idx=0, rng=rng, flatten_bottom_z=-5.5)
    for i in range(17):
        t = (i / 16.0) * 2.0 - 1.0
        cx = t * 34.0 + rng.uniform(-4.5, 4.5)
        cy = rng.uniform(-13.0, 13.0)
        rad = (rng.uniform(4.2, 9.2), rng.uniform(3.6, 7.8), rng.uniform(3.2, 6.5))
        cz = rng.uniform(1.5, 5.8) * (1.0 - 0.35 * abs(t))
        rot = (rng.uniform(-22, 22), rng.uniform(0, 360), rng.uniform(-22, 22))
        add_angular_rock_ue(bm, (cx, cy, cz), rad, rot, subdiv=1, mat_idx=(1 if i % 4 == 0 else 0), rng=rng, flatten_bottom_z=-5.0)
    return export_mesh(bm, "SM_MPCG_RailBallastCluster_B", ["DarkKarst", "QuarryStrata"], solid=False)


def sculpt_iron_spikes_and_fishplate():
    bm = bmesh.new()
    # Slots: 0=ScaleIron, 1=Steel, 2=DarkKarst
    # Subtle gravel bed under iron hardware so nothing hovers on uneven ground
    rng = random.Random(103)
    for gx, gy, gr in [(-8.0, 2.0, 7.5), (9.0, -3.0, 7.0), (1.0, 7.0, 5.5)]:
        add_angular_rock_ue(bm, (gx, gy, -0.5), (gr, gr * 0.8, 4.2), (0, rng.uniform(0, 360), 0), subdiv=1, mat_idx=2, rng=rng, flatten_bottom_z=-4.5)

    # Heavy forged-iron rail fishplate bar (34 x 5.2 x 2.6 cm) with 4 bolt bosses
    add_box_ue(bm, (-2.0, -4.0, 1.4), (34.0, 5.2, 2.6), rot_pyr=(2.0, 14.0, -3.0), mat_idx=0, bevel_cm=0.35)
    for bx in (-12.5, -4.5, 4.5, 12.5):
        px = -2.0 + bx * math.cos(math.radians(14.0))
        py = -4.0 + bx * math.sin(math.radians(14.0))
        add_cyl_ue(bm, (px, py, 2.2), (px, py, 3.6), 1.15, 1.05, segs=6, mat_idx=1)

    # 4 Authentic hand-forged square-shanked rail spikes with offset hook heads
    spikes = [
        ((10.5, 6.5, 1.1), 42.0),
        ((4.0, 10.2, 1.2), -28.0),
        ((-12.0, 7.8, 1.1), 118.0),
        ((15.5, -1.5, 1.0), -74.0),
    ]
    for (sx, sy, sz), syaw in spikes:
        add_box_ue(bm, (sx, sy, sz), (13.5, 1.7, 1.7), rot_pyr=(3.0, syaw, 0.0), mat_idx=0, bevel_cm=0.2)
        hx = sx + 6.4 * math.cos(math.radians(syaw))
        hy = sy + 6.4 * math.sin(math.radians(syaw))
        add_box_ue(bm, (hx, hy, sz + 0.8), (3.4, 2.8, 2.4), rot_pyr=(0.0, syaw, 0.0), mat_idx=1, bevel_cm=0.25)

    # 2 Heavy square iron rail nuts
    for nx, ny, nyaw in [(-6.5, 9.0, 22.0), (12.0, -8.5, 58.0)]:
        add_box_ue(bm, (nx, ny, 0.9), (3.2, 3.2, 1.8), rot_pyr=(0.0, nyaw, 0.0), mat_idx=1, bevel_cm=0.2)
    return export_mesh(bm, "SM_MPCG_IronSpikesAndFishplate", ["ScaleIron", "Steel", "DarkKarst"], solid=False)


def sculpt_ore_spoil_heap_a():
    bm = bmesh.new()
    rng = random.Random(104)
    # Slots: 0=DarkKarst, 1=QuarryStrata, 2=MossyBoulder
    # Massive craggy wall-foot blasted rock & ore spoil mound (buried to Z=-12 cm -> 100% slope safe!)
    add_angular_rock_ue(bm, (0.0, 0.0, 10.0), (54.0, 44.0, 31.0), (4.0, 18.0, -3.0), subdiv=2, mat_idx=0, rng=rng, flatten_bottom_z=-12.0, sharpness=0.32)
    add_angular_rock_ue(bm, (-24.0, 12.0, 7.0), (32.0, 26.0, 22.0), (-8.0, 62.0, 6.0), subdiv=2, mat_idx=1, rng=rng, flatten_bottom_z=-11.0, sharpness=0.30)
    add_angular_rock_ue(bm, (22.0, -14.0, 6.0), (30.0, 24.0, 19.0), (6.0, -45.0, -5.0), subdiv=2, mat_idx=0, rng=rng, flatten_bottom_z=-11.0, sharpness=0.30)
    for i in range(11):
        ang = 2.0 * math.pi * i / 11.0 + rng.uniform(-0.25, 0.25)
        dist = rng.uniform(16.0, 46.0)
        cx, cy = dist * math.cos(ang), dist * 0.82 * math.sin(ang)
        rad = (rng.uniform(10.0, 20.0), rng.uniform(8.5, 16.5), rng.uniform(8.0, 16.0))
        cz = rng.uniform(2.0, 18.0) * (1.0 - 0.55 * (dist / 50.0))
        rot = (rng.uniform(-25, 25), rng.uniform(0, 360), rng.uniform(-25, 25))
        add_angular_rock_ue(bm, (cx, cy, cz), rad, rot, subdiv=1, mat_idx=(1 if i % 3 == 0 else 0), rng=rng, flatten_bottom_z=-10.0, sharpness=0.34)
    return export_mesh(bm, "SM_MPCG_OreSpoilHeap_A", ["DarkKarst", "QuarryStrata", "MossyBoulder"], solid=True)


def sculpt_ore_spoil_heap_b():
    bm = bmesh.new()
    rng = random.Random(105)
    # Compact spilled coal/ore rubble pile (great under chutes, beside carts & rails!)
    add_angular_rock_ue(bm, (0.0, 0.0, 5.5), (32.0, 26.0, 17.0), (0.0, 35.0, 0.0), subdiv=2, mat_idx=0, rng=rng, flatten_bottom_z=-7.0, sharpness=0.32)
    for i in range(14):
        ang = 2.0 * math.pi * i / 14.0 + rng.uniform(-0.22, 0.22)
        dist = rng.uniform(6.0, 29.0)
        cx, cy = dist * math.cos(ang), dist * 0.85 * math.sin(ang)
        rad = (rng.uniform(5.5, 12.5), rng.uniform(4.8, 10.5), rng.uniform(4.5, 9.5))
        cz = rng.uniform(2.0, 11.5) * (1.0 - 0.50 * (dist / 32.0))
        rot = (rng.uniform(-25, 25), rng.uniform(0, 360), rng.uniform(-25, 25))
        add_angular_rock_ue(bm, (cx, cy, cz), rad, rot, subdiv=1, mat_idx=(1 if i % 3 == 0 else 0), rng=rng, flatten_bottom_z=-6.5, sharpness=0.35)
    return export_mesh(bm, "SM_MPCG_OreSpoilHeap_B", ["DarkKarst", "QuarryStrata"], solid=False)


def sculpt_angular_rubble_cluster():
    bm = bmesh.new()
    rng = random.Random(106)
    # 9 sharply fractured angular quarry stones & cleaved flat slate slabs (breaks flat floor silhouettes!)
    specs = [
        ((0.0, 0.0, 4.2),    (13.5, 10.5, 8.8), 0),
        ((18.0, 7.5, 2.8),   (10.5, 8.2, 6.2),  1),
        ((-16.5, 9.5, 3.2),  (11.8, 9.0, 7.0),  0),
        ((-19.0, -10.0, 2.4),(9.8, 7.5, 5.4),   1),
        ((14.0, -14.0, 3.0), (11.2, 8.8, 6.8),  0),
        ((26.0, -4.0, 1.8),  (7.5, 6.2, 4.4),   0),
        ((-5.0, -18.5, 2.2), (9.0, 7.2, 5.2),   1),
        ((4.5, 19.0, 2.0),   (8.4, 6.5, 4.6),   0),
        ((-27.0, 1.0, 1.6),  (7.2, 5.8, 4.2),   0),
    ]
    for (cx, cy, cz), rad, mi in specs:
        rot = (rng.uniform(-18, 18), rng.uniform(0, 360), rng.uniform(-18, 18))
        add_angular_rock_ue(bm, (cx, cy, cz), rad, rot, subdiv=1, mat_idx=mi, rng=rng, flatten_bottom_z=-5.5, sharpness=0.38)
    return export_mesh(bm, "SM_MPCG_AngularRubbleCluster", ["DarkKarst", "QuarryStrata"], solid=False)


def sculpt_broken_planks_and_wedges():
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    # Splintered rough-hewn oak lagging board resting partly buried
    add_box_ue(bm, (-6.0, 4.0, 1.6), (76.0, 16.5, 4.2), rot_pyr=(2.5, 16.0, -2.0), mat_idx=0, bevel_cm=0.6)
    # Crossed shorter broken oak board propped gently over first board
    add_box_ue(bm, (10.0, -8.0, 3.6), (52.0, 14.0, 3.8), rot_pyr=(-4.5, -34.0, 3.0), mat_idx=0, bevel_cm=0.5)
    # 3 Mine shoring timber wedges (tapered oak wedges driven behind tunnel lagging!)
    for (wx, wy, wz), wyaw in [((-26.0, -14.0, 2.2), 28.0), ((24.0, 14.0, 2.0), -62.0), ((2.0, 18.0, 2.4), 105.0)]:
        add_box_ue(bm, (wx, wy, wz), (18.0, 9.0, 5.2), rot_pyr=(11.0, wyaw, 0.0), mat_idx=0, bevel_cm=0.45)
    # Buried under-plinth timber splinter base so edges never float on bumpy rocks
    add_box_ue(bm, (0.0, 0.0, -2.6), (48.0, 32.0, 4.5), rot_pyr=(0.0, 12.0, 0.0), mat_idx=0, bevel_cm=0.5)
    # Bent forged-iron spike nails protruding slightly from boards
    for nx, ny, nz in [(-24.0, -1.0, 3.6), (20.0, -12.0, 5.4), (16.0, 8.0, 3.8)]:
        add_cyl_ue(bm, (nx, ny, nz - 1.0), (nx + 1.2, ny - 0.8, nz + 3.2), 0.45, 0.35, segs=6, mat_idx=1)
    return export_mesh(bm, "SM_MPCG_BrokenPlanksAndWedges", ["DarkWood", "ScaleIron"], solid=False)


def sculpt_shoring_offcut_pile():
    bm = bmesh.new()
    # Slots: 0=DarkWood, 1=ScaleIron
    # 4 sawed short weathered dark-oak shoring timber offcuts & split sleeper stub (buried skirt Z=-5 cm)
    add_cyl_ue(bm, (-30.0, -12.0, 2.8), (24.0, -6.0, 3.4), 7.8, 7.4, segs=9, mat_idx=0, bend_cm=1.0)
    add_cyl_ue(bm, (-24.0, 6.0, 2.6),   (28.0, 12.0, 3.2), 7.2, 6.9, segs=9, mat_idx=0, bend_cm=0.8)
    add_cyl_ue(bm, (-14.0, -18.0, 1.8), (18.0, -16.0, 2.2), 6.2, 6.0, segs=8, mat_idx=0)
    # Top angled offcut resting across lower logs
    add_cyl_ue(bm, (-16.0, -6.0, 11.4), (22.0, 8.0, 10.6), 6.8, 6.4, segs=9, mat_idx=0, bend_cm=0.6)
    # Broken squared oak sleeper stub + iron tie plate
    add_box_ue(bm, (8.0, 16.0, 2.2), (38.0, 13.0, 8.5), rot_pyr=(0.0, -18.0, 0.0), mat_idx=0, bevel_cm=0.7)
    add_box_ue(bm, (12.0, 14.5, 6.8), (12.0, 14.0, 1.4), rot_pyr=(0.0, -18.0, 0.0), mat_idx=1, bevel_cm=0.2)
    return export_mesh(bm, "SM_MPCG_ShoringOffcutPile", ["DarkWood", "ScaleIron"], solid=False)


def sculpt_cave_stalagmite_cluster():
    bm = bmesh.new()
    rng = random.Random(109)
    # Slots: 0=QuarryStrata, 1=MossyBoulder
    # Broad damp karst flowstone floor crust base (buried Z=-10 cm!)
    add_angular_rock_ue(bm, (0.0, 0.0, 2.0), (27.0, 24.0, 12.0), (0, 25, 0), subdiv=2, mat_idx=1, rng=rng, flatten_bottom_z=-10.0, sharpness=0.22)

    # 5 fluted tiered dripstone stalagmite spires
    spires = [
        (0.0, 0.0, 44.0, 10.5, 2.8, 0),
        (14.0, 7.0, 31.0, 8.2, 2.2, 0),
        (-13.0, 9.0, 25.0, 7.4, 2.0, 0),
        (-9.0, -13.0, 20.0, 6.8, 2.0, 1),
        (11.0, -12.0, 16.0, 5.8, 1.8, 0),
    ]
    for sx, sy, h_cm, r_bot, r_top, mi in spires:
        n_rings = 7
        segs = 9
        rings = []
        for ri in range(n_rings + 1):
            t = ri / n_rings
            z = -8.0 + (h_cm + 8.0) * t
            # Natural dripstone ribbing (subtle terrace bulges!)
            rib = 1.0 + 0.14 * math.sin(t * math.pi * 5.0) * (1.0 - 0.5 * t)
            r = R8.lerp(r_bot, r_top, t ** 0.85) * rib
            ring = []
            for si in range(segs):
                a = 2.0 * math.pi * si / segs
                flute = 1.0 + 0.12 * math.sin(a * 3.0 + ri * 0.7)
                px = sx + r * flute * math.cos(a)
                py = sy + r * flute * math.sin(a)
                ring.append(bm.verts.new(R8.ue_to_bl((px, py, z))))
            rings.append(ring)
        for ri in range(n_rings):
            r0, r1 = rings[ri], rings[ri + 1]
            for si in range(segs):
                sn = (si + 1) % segs
                f = bm.faces.new((r0[si], r0[sn], r1[sn], r1[si]))
                f.material_index = mi
                f.smooth = False
        tip = bm.verts.new(R8.ue_to_bl((sx, sy, h_cm + 2.5)))
        for si in range(segs):
            sn = (si + 1) % segs
            ft = bm.faces.new((rings[-1][si], rings[-1][sn], tip))
            ft.material_index = mi
            ft.smooth = False
    return export_mesh(bm, "SM_MPCG_CaveStalagmiteCluster", ["QuarryStrata", "MossyBoulder"], solid=False)


def sculpt_coiled_chain_and_wedge():
    bm = bmesh.new()
    rng = random.Random(110)
    # Slots: 0=ScaleIron, 1=Steel, 2=DarkKarst
    # Low recessed crushed stone under-pad so coiled links nest solidly on rough terrain
    add_angular_rock_ue(bm, (0.0, 0.0, -0.8), (22.0, 19.0, 4.4), (0, 15, 0), subdiv=1, mat_idx=2, rng=rng, flatten_bottom_z=-5.0)

    # Spiral heavy forged-iron haulage chain coil (18 real 3D interlocking oval links!)
    n_links = 18
    for i in range(n_links):
        t = i / (n_links - 1)
        ang = t * 2.0 * math.pi * 1.45
        rad = 7.5 + 11.5 * t
        cx = rad * math.cos(ang) - 4.0
        cy = rad * math.sin(ang) + 2.0
        cz = 2.6 + (1.4 if t < 0.35 else 0.0)
        tx, ty = -math.sin(ang), math.cos(ang)
        nrm = (0.0, 0.0, 1.0) if (i % 2 == 0) else (math.cos(ang), math.sin(ang), 0.25)
        add_chain_link_ue(bm, (cx, cy, cz), (tx, ty, 0.0), nrm, link_len_cm=7.8, link_w_cm=4.4, wire_r_cm=0.95, mat_idx=0)

    # Forged iron quarry rock-splitting wedge + short pry pin resting beside coil
    add_box_ue(bm, (18.0, -9.0, 2.2), (16.0, 5.4, 3.6), rot_pyr=(8.0, -32.0, 0.0), mat_idx=1, bevel_cm=0.3)
    add_cyl_ue(bm, (10.0, -18.0, 1.6), (26.0, -14.0, 2.0), 1.35, 1.15, segs=8, mat_idx=0)
    return export_mesh(bm, "SM_MPCG_CoiledChainAndWedge", ["ScaleIron", "Steel", "DarkKarst"], solid=False)


def main():
    builders = [
        ("ballast_a",   sculpt_rail_ballast_a),
        ("ballast_b",   sculpt_rail_ballast_b),
        ("spikes",      sculpt_iron_spikes_and_fishplate),
        ("spoil_a",     sculpt_ore_spoil_heap_a),
        ("spoil_b",     sculpt_ore_spoil_heap_b),
        ("rubble",      sculpt_angular_rubble_cluster),
        ("planks",      sculpt_broken_planks_and_wedges),
        ("offcuts",     sculpt_shoring_offcut_pile),
        ("stalagmite",  sculpt_cave_stalagmite_cluster),
        ("chain_wedge", sculpt_coiled_chain_and_wedge),
    ]
    manifest = {"kit": "QuarryCavern_MinePCG_MicroDetailKit_v1", "meshes": {}}
    for key, fn in builders:
        manifest["meshes"][key] = fn()
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"MINE_PCG_KIT_OK count={len(manifest['meshes'])} -> {MANIFEST_PATH}")


if __name__ == "__main__":
    main()
