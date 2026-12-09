"""Blender 5.1 Builder for Playtest 4-Fixes Items 2 & 4:
  Item 2) R12 Boss Arena Complete Curved Perimeter Moat Water (SM_CAV_R12_MoatWater.fbx):
          - Replaces two crude tiny flat SM_ClearwaterPlane rectangles that left bare brown dry triangles
            along the curved retaining curb!
          - Built directly against live SM_CAV_R12_BossArenaTerrain.fbx BVH in exact R12 native coordinates:
            continuously wraps BOTH curved West & East perimeter seepage moats from 20 cm INSIDE the solid
            retaining curb all the way into the outer cliff rock wall (0 dry gaps, 0 dry-floor leaks!),
            with smooth tangential arc-length UVs for M_CAV_FlowingCanalWater!
  Item 4) Natural Irregular Fractured Cave-Rock Rubble Scatter Clusters (SM_CAV_NaturalRubbleScatter_A/B/C.fbx):
          - Replaces bright white cuboid SM_QRY_StoneChipsScatterA across ALL tunnels & rooms!
          - 3 distinct clusters of 12-15 asymmetric plane-sliced, FBM-displaced slate/karst shards & cobbles
            (ZERO cubes/boxes!), grounded embedded bottoms (-4..+13 cm), linear VertexColor per-stone luminance
            variation for natural grey cave integration!
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

R12_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/R12_MineBossArena")
TR_SRC  = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/TransitionRooms/Meshes")
PROD_OUT = Path("F:/FPSGAMEData/ArtProduction/QuarryCavern/Playtest4Fixes_20261208")

BOSS_CTR_X = 5550.0
BOSS_CTR_Y = -16350.0
RX_C = 1980.0
RY_C = 1880.0
MOAT_WATER_Z = -444.0  # 12 cm fuller than -456 -> lushly fills against curb base while strictly >= 24 cm below arena Z=-420!


def load_fbx_bvh_ue(fbx_path: Path) -> BVHTree:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    verts_ue, polys_ue = [], []
    base = 0
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        me = obj.data
        mw = obj.matrix_world
        for v in me.vertices:
            p = mw @ v.co
            verts_ue.append(Vector((p.x * 100.0, -p.y * 100.0, p.z * 100.0)))
        for poly in me.polygons:
            if len(poly.vertices) >= 3:
                vs = [base + i for i in poly.vertices]
                for k in range(1, len(vs) - 1):
                    polys_ue.append((vs[0], vs[k], vs[k + 1]))
        base += len(me.vertices)
    if not polys_ue:
        raise RuntimeError(f"Empty BVH from {fbx_path}")
    return BVHTree.FromPolygons(verts_ue, polys_ue)


def ray_terr_z(bvh: BVHTree, x: float, y: float) -> float | None:
    hit, _, _, _ = bvh.ray_cast(Vector((x, y, 400.0)), Vector((0.0, 0.0, -1.0)), 1600.0)
    return float(hit.z) if hit is not None else None


# =============================================================================
# ITEM 2: R12 BOSS ARENA COMPLETE CURVED PERIMETER MOAT WATER (ZERO DRY GAPS!)
# =============================================================================

def build_r12_curved_moat_water():
    terr_fbx = R12_SRC / "SM_CAV_R12_BossArenaTerrain.fbx"
    if not terr_fbx.exists():
        raise RuntimeError(f"Missing {terr_fbx}")
    terr_bvh = load_fbx_bvh_ue(terr_fbx)

    # Sample high-resolution polar grid wrapping 360 deg around Boss Arena moat ring!
    # r_norm in [0.992 .. 1.62]: starts 16cm INSIDE the solid stone retaining curb (r=1.00, half-thick=36cm -> inner edge 0.982)
    # so ZERO bare gap can ever appear along the curved curb, and extends out past outer cliff rock (r~1.56)!
    n_ang = 128
    n_rad = 22
    r_lo, r_hi = 0.992, 1.600

    grid_xy = [[None] * (n_rad + 1) for _ in range(n_ang + 1)]
    grid_tz = [[0.0]  * (n_rad + 1) for _ in range(n_ang + 1)]
    grid_ok = [[False] * (n_rad + 1) for _ in range(n_ang + 1)]

    def is_moat_allowed(x: float, y: float, rn: float) -> bool:
        # Never enter inner dry Boss Arena (r < 0.990 is inside retaining curb!)
        if rn < 0.990:
            return False
        # Never enter North approach throat center or South Boss Dais / SE Reward Vault center
        if y > -14380.0 and abs(x - BOSS_CTR_X) < 520.0:
            return False
        if y < -18120.0 and (abs(x - BOSS_CTR_X) < 760.0 or (6050.0 <= x <= 6960.0)):
            return False
        return True

    for ia in range(n_ang + 1):
        ang = math.tau * ia / float(n_ang)
        ca, sa = math.cos(ang), math.sin(ang)
        for ir in range(n_rad + 1):
            tr = ir / float(n_rad)
            rn = r_lo + (r_hi - r_lo) * tr
            px = BOSS_CTR_X + RX_C * rn * ca
            py = BOSS_CTR_Y + RY_C * rn * sa
            grid_xy[ia][ir] = (px, py, rn)
            tz = ray_terr_z(terr_bvh, px, py)
            grid_tz[ia][ir] = tz if tz is not None else -380.0
            # Vertex is part of wet moat zone if terrain lies below water + 18 cm (tucks cleanly into rising banks & cliff wall!)
            grid_ok[ia][ir] = is_moat_allowed(px, py, rn) and (grid_tz[ia][ir] < MOAT_WATER_Z + 18.0)

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.verify()
    vmap = {}

    def get_v(ia: int, ir: int):
        ia_m = ia % n_ang
        key = (ia_m, ir)
        if key not in vmap:
            px, py, _ = grid_xy[ia_m][ir]
            vmap[key] = bm.verts.new((px * 0.01, -py * 0.01, MOAT_WATER_Z * 0.01))
        return vmap[key]

    faces_added = 0
    for ia in range(n_ang):
        for ir in range(n_rad):
            # Include quad if ANY corner is inside wet moat zone and ALL corners are outside the dry arena interior (rn >= 0.990)
            # (Allowing edge quads to tuck smoothly underground into the rising north/south banks eliminates jagged cutoff gaps!)
            corners_xy = (grid_xy[ia][ir], grid_xy[ia + 1][ir], grid_xy[ia + 1][ir + 1], grid_xy[ia][ir + 1])
            if not any(is_moat_allowed(p[0], p[1], p[2]) for p in corners_xy):
                continue
            if any(p[2] < 0.990 for p in corners_xy):
                continue
            wet_cnt = sum(1 for (a_i, r_i) in ((ia, ir), (ia + 1, ir), (ia + 1, ir + 1), (ia, ir + 1)) if grid_ok[a_i][r_i])
            if wet_cnt == 0:
                continue
            # Also skip outer cells where ALL 4 corners are already buried > +36 cm above water
            tzs = (grid_tz[ia][ir], grid_tz[ia + 1][ir], grid_tz[ia + 1][ir + 1], grid_tz[ia][ir + 1])
            if min(tzs) > MOAT_WATER_Z + 22.0:
                continue

            v00 = get_v(ia, ir)
            v10 = get_v(ia + 1, ir)
            v11 = get_v(ia + 1, ir + 1)
            v01 = get_v(ia, ir + 1)
            # Counter-clockwise in Blender (+Z normal pointing strictly UP!)
            try:
                f = bm.faces.new((v00, v01, v11, v10))
            except ValueError:
                continue
            f.material_index = 0
            f.smooth = True
            # Continuous tangential arc-length UVs (U = flow along curved moat, V = radial across moat!)
            u0 = (ia / float(n_ang)) * 34.0
            u1 = ((ia + 1) / float(n_ang)) * 34.0
            v_r0 = (ir / float(n_rad)) * 3.2
            v_r1 = ((ir + 1) / float(n_rad)) * 3.2
            for lp, uv_pt in zip(f.loops, ((u0, v_r0), (u0, v_r1), (u1, v_r1), (u1, v_r0))):
                lp[uv_lay].uv = uv_pt
            faces_added += 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    if sum(f.normal.z for f in bm.faces) < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()

    # Audit: verify 100% coverage of deep moat bed (terr_z < MOAT_WATER_Z - 4.0) & 0 dry-arena leaks!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("SM_CAV_R12_MoatWater")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(bpy.data.materials.new("MI_CAV_R12_BossMoatWater"))
    me.update()

    w_verts = [Vector((v.co.x * 100.0, -v.co.y * 100.0, v.co.z * 100.0)) for v in me.vertices]
    me.calc_loop_triangles()
    w_tris = [(t.vertices[0], t.vertices[1], t.vertices[2]) for t in me.loop_triangles]
    w_bvh = BVHTree.FromPolygons(w_verts, w_tris)

    deep_total = 0
    deep_covered = 0
    dry_leaks = 0
    for ia in range(n_ang):
        ang = math.tau * (ia + 0.5) / float(n_ang)
        ca, sa = math.cos(ang), math.sin(ang)
        # Check dry arena floor interior (r=0.92) -> MUST have 0 water!
        px_in = BOSS_CTR_X + RX_C * 0.92 * ca
        py_in = BOSS_CTR_Y + RY_C * 0.92 * sa
        if w_bvh.ray_cast(Vector((px_in, py_in, 200.0)), Vector((0, 0, -1)), 1200.0)[0] is not None:
            dry_leaks += 1
        # Check curved moat trough (r=1.06..1.38)
        for rn in (1.06, 1.14, 1.22, 1.30, 1.38):
            px = BOSS_CTR_X + RX_C * rn * ca
            py = BOSS_CTR_Y + RY_C * rn * sa
            if not is_moat_allowed(px, py, rn):
                continue
            tz = ray_terr_z(terr_bvh, px, py)
            if tz is not None and tz < MOAT_WATER_Z - 4.0:
                deep_total += 1
                if w_bvh.ray_cast(Vector((px, py, 200.0)), Vector((0, 0, -1)), 1200.0)[0] is not None:
                    deep_covered += 1

    obj = bpy.data.objects.new("SM_CAV_R12_MoatWater", me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    fbx_out = R12_SRC / "SM_CAV_R12_MoatWater.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out), use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
        use_tspace=True, bake_anim=False, add_leaf_bones=False,
    )
    print(f"[R12-MOAT-OK] {fbx_out.name} | faces={faces_added} tris={len(w_tris)} | moat_coverage={deep_covered}/{deep_total} | dry_leaks={dry_leaks}", flush=True)
    if dry_leaks > 0 or (deep_total > 0 and deep_covered < deep_total):
        raise RuntimeError(f"R12 Moat audit failed: coverage={deep_covered}/{deep_total}, dry_leaks={dry_leaks}")
    return {"fbx": str(fbx_out), "tris": len(w_tris), "moat_coverage": f"{deep_covered}/{deep_total}", "dry_leaks": dry_leaks, "water_z": MOAT_WATER_Z}


# =============================================================================
# ITEM 4: 3 ORGANIC FRACTURED CAVE-ROCK RUBBLE CLUSTERS (ZERO CUBIC BRICKS!)
# =============================================================================

def _fbm3(p: Vector, seed: float) -> float:
    # Deterministic smooth 3-octave trig FBM for craggy fractured rock micro-relief
    x, y, z = p.x + seed * 13.7, p.y - seed * 7.3, p.z + seed * 5.1
    n1 = math.sin(x * 3.1 + math.cos(y * 2.7 + z * 2.3))
    n2 = math.sin(y * 6.7 - math.cos(z * 5.9 + x * 4.8)) * 0.50
    n3 = math.sin(z * 12.4 + math.cos(x * 11.1 - y * 10.7)) * 0.25
    return (n1 + n2 + n3) / 1.75


def add_fractured_cave_stone(bm: bmesh.types.BMesh, center_cm, radii_cm, yaw_deg: float, tilt_deg, rng: random.Random, tone_vc: float):
    """Sculpts one completely irregular, jagged, angular fractured cave-shale/karst rock (ZERO cubic 90-deg faces!)."""
    tmp = bmesh.new()
    bmesh.ops.create_icosphere(tmp, subdivisions=2, radius=1.0)
    # Random non-uniform geological elongation (slate shards, angular cobbles, jagged splinters)
    rx, ry, rz = radii_cm[0] * 0.01, radii_cm[1] * 0.01, radii_cm[2] * 0.01
    # Generate 6-8 oblique geological cleavage planes slicing crisp natural rock facets
    planes = []
    for _ in range(rng.randint(6, 8)):
        th = rng.uniform(0.0, math.tau)
        ph = rng.uniform(0.18, math.pi - 0.35)
        n = Vector((math.sin(ph) * math.cos(th), math.sin(ph) * math.sin(th), math.cos(ph))).normalized()
        d = rng.uniform(0.56, 0.84)
        planes.append((n, d))

    seed = rng.uniform(0.0, 100.0)
    for v in tmp.verts:
        p = v.co.copy()
        # Project inside oblique fracture cleavage planes -> sharp natural rock facets & irregular silhouettes!
        for n, d in planes:
            proj = p.dot(n)
            if proj > d:
                p -= n * ((proj - d) * 0.92)
        # Add craggy 3-octave FBM geological surface fracture noise
        disp = 1.0 + 0.19 * _fbm3(p * 1.4, seed)
        p *= disp
        # Scale to irregular stone radii & flatten underside cleanly so stone sits embedded in dirt!
        p = Vector((p.x * rx, p.y * ry, p.z * rz))
        if p.z < -rz * 0.28:
            p.z = -rz * 0.28 + (p.z + rz * 0.28) * 0.25
        v.co = p

    # Orient and place in UE->Blender coordinates (embed bottom cleanly -2.5..-4.5 cm below Z=0!)
    rot = Matrix.Rotation(math.radians(yaw_deg), 4, "Z") @ Matrix.Rotation(math.radians(tilt_deg[0]), 4, "X") @ Matrix.Rotation(math.radians(tilt_deg[1]), 4, "Y")
    cx, cy, cz = center_cm
    mat = Matrix.Translation((cx * 0.01, -cy * 0.01, cz * 0.01)) @ rot
    bmesh.ops.transform(tmp, matrix=mat, verts=tmp.verts)
    bmesh.ops.recalc_face_normals(tmp, faces=tmp.faces)
    tmp.normal_update()

    uv_lay = bm.loops.layers.uv.verify()
    col_lay = bm.loops.layers.color.verify()
    vmap = {}
    for v in tmp.verts:
        vmap[v.index] = bm.verts.new(v.co)
    for f in tmp.faces:
        nf = bm.faces.new([vmap[v.index] for v in f.verts])
        nf.material_index = 0
        nf.smooth = False  # Crisp fractured rock cleavage facets catching subtle cave speculars!
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in nf.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                lp[uv_lay].uv = (co.x * 1.4, co.y * 1.4)
            elif ax >= ay:
                lp[uv_lay].uv = (co.y * 1.4, co.z * 1.4)
            else:
                lp[uv_lay].uv = (co.x * 1.4, co.z * 1.4)
            # Linear VC: R=per-stone luminance variation, G=bottom-ground dirt AO, B=edge highlight wear, A=1.0
            dirt_ao = max(0.55, min(1.0, 0.70 + co.z * 3.5))
            lp[col_lay] = (tone_vc, dirt_ao, 0.5, 1.0)
    tmp.free()


def build_natural_rubble_clusters():
    TR_SRC.mkdir(parents=True, exist_ok=True)
    specs = [
        ("SM_CAV_NaturalRubbleScatter_A", 9101, 13),
        ("SM_CAV_NaturalRubbleScatter_B", 9202, 15),
        ("SM_CAV_NaturalRubbleScatter_C", 9303, 12),
    ]
    results = []
    for name, seed_i, n_stones in specs:
        rng = random.Random(seed_i)
        bm = bmesh.new()
        placed = []
        # Tiered natural geological size distribution:
        # 2 medium angular rocks (16-24 cm) + 4-5 broken cobbles (8-15 cm) + 6-8 scree shards/gravel (3.5-8.5 cm)
        for idx in range(n_stones):
            if idx < 2:
                rx = rng.uniform(13.0, 22.0)
                ry = rx * rng.uniform(0.52, 0.90)
                rz = rx * rng.uniform(0.32, 0.62)
                r_dist = rng.uniform(4.0, 28.0)
            elif idx < 6:
                rx = rng.uniform(7.5, 14.0)
                ry = rx * rng.uniform(0.45, 0.88)
                rz = rx * rng.uniform(0.22, 0.56)
                r_dist = rng.uniform(16.0, 48.0)
            else:
                rx = rng.uniform(3.2, 8.2)
                ry = rx * rng.uniform(0.42, 0.86)
                rz = rx * rng.uniform(0.18, 0.48)
                r_dist = rng.uniform(12.0, 58.0)

            # Pick non-overlapping organic scatter position
            best_xy = (0.0, 0.0)
            for _ in range(18):
                ang = rng.uniform(0.0, math.tau)
                px = math.cos(ang) * r_dist * rng.uniform(0.85, 1.18)
                py = math.sin(ang) * r_dist * rng.uniform(0.82, 1.15)
                if all(math.hypot(px - ox, py - oy) > (rx + orad) * 0.72 for (ox, oy, orad) in placed):
                    best_xy = (px, py)
                    break
            else:
                best_xy = (math.cos(idx * 2.399) * r_dist, math.sin(idx * 2.399) * r_dist)
            placed.append((best_xy[0], best_xy[1], rx))
            # Embed bottom cleanly (-2.0..-3.5 cm) so stones sit naturally half-buried in mine grit!
            cz = rz * 0.34 - 1.6
            tone_vc = rng.uniform(0.56, 0.98)
            add_fractured_cave_stone(
                bm, (best_xy[0], best_xy[1], cz), (rx, ry, rz),
                rng.uniform(0.0, 360.0), (rng.uniform(-14.0, 14.0), rng.uniform(-14.0, 14.0)),
                rng, tone_vc,
            )

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(bpy.data.materials.new("M_CAV_NaturalTunnelRubble"))
        me.update()
        obj = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        fbx_out = TR_SRC / f"{name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_out), use_selection=True, object_types={"MESH"},
            axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
            use_tspace=True, bake_anim=False, add_leaf_bones=False, colors_type="LINEAR",
        )
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        print(f"[RUBBLE-OK] {fbx_out.name} | stones={n_stones} tris={tris:,}", flush=True)
        results.append({"name": name, "fbx": str(fbx_out), "stones": n_stones, "tris": tris})
    return results


def main():
    PROD_OUT.mkdir(parents=True, exist_ok=True)
    r12_meta = build_r12_curved_moat_water()
    rub_metas = build_natural_rubble_clusters()
    rec = {"r12_moat_water": r12_meta, "natural_rubble": rub_metas}
    (PROD_OUT / "blender_r12_moat_rubble_receipt.json").write_text(json.dumps(rec, indent=2), encoding="utf-8")
    print("BLENDER_R12_MOAT_AND_RUBBLE_OK", flush=True)


if __name__ == "__main__":
    main()
