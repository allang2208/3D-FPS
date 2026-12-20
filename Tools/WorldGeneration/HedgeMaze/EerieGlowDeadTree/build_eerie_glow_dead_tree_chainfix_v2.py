"""Blender 5.1 V2 pass for HedgeMaze Gold Event #7 「诡异的幽光枯树 (`eerieGlowDeadTree`)」.

User request (2026-12-19): remove broken / floating chain pieces, re-check the whole model, and give the hanging
iron chains natural light physics (sway when bumped or in storms).

Pipeline (input = EerieGlowDeadTree_Master_V1.blend, already normalized: hollow faces +X, Z=0, 3.00 m):
  1. Face-connected shells + 1.5 cm proximity graph -> anything not linked to the main tree body is "floating".
     - Ground-resting root crumbs (minZ < 3 cm) stay (they lie on the soil, not in the air).
     - The two upper small bells whose thin cords degenerated into floating shards keep only the bell body;
       their shards are deleted and a clean 8-sided hemp cord is rebuilt from the branch underside to the bell crown.
     - Every other floating group (chain-end broken link, cloth tatters, stray scraps) is deleted.
  2. Split swaying parts out of the static Nanite tree, each with its pivot at the hanging point:
       SM_HM_EGT_ChainL / SM_HM_EGT_ChainR      (iron chains under the wrap bands)
       SM_HM_EGT_BellBig                         (rope + brass bell)
       SM_HM_EGT_BellSmallL / SM_HM_EGT_BellSmallR (rebuilt cord + small bell)
     Wrap bands, cloth strips and nails stay static in the tree.
  3. Export tree V2 + part FBX (vertices relative to pivot), manifest with UE-space pivots/lengths, master V2 .blend,
     and close-up renders of the repaired areas.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\EerieGlowDeadTree")
MASTER_V1 = SRC_ROOT / "EerieGlowDeadTree_Master_V1.blend"
MASTER_V2 = SRC_ROOT / "EerieGlowDeadTree_Master_V2.blend"
EXP_DIR = SRC_ROOT / "Export_V2"
PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261218-EerieGlowDeadTree")
REV_DIR = Path(r"F:\FPSGAMEData\ArtReviews\HedgeMaze\20261218-EerieGlowDeadTree\V2_ChainFix")
for d in (EXP_DIR, PROD_DIR, REV_DIR):
    d.mkdir(parents=True, exist_ok=True)

TREE = "SM_HM_EGT_HollowTree"
PROX = 0.015       # hanging chains / bell rope: links are fragmented, 1.5 cm gap still reads as attached
PROX_FINE = 0.004  # everything else (cloth tatters, scraps): anything > 4 mm off the body is floating
BIG_SHELL = 250  # shells with more faces are structural (trunk / branches / vines / bands)


def ue(p):
    return [round(p[0] * 100.0, 2), round(-p[1] * 100.0, 2), round(p[2] * 100.0, 2)]


def shells_of(bm):
    fid = -np.ones(len(bm.faces), dtype=np.int64)
    shells = []
    for f in bm.faces:
        if fid[f.index] >= 0:
            continue
        sid = len(shells)
        stack, faces = [f], []
        fid[f.index] = sid
        while stack:
            cur = stack.pop()
            faces.append(cur.index)
            for e in cur.edges:
                for nf in e.link_faces:
                    if fid[nf.index] < 0:
                        fid[nf.index] = sid
                        stack.append(nf)
        shells.append(faces)
    return shells, fid


def main():
    bpy.ops.wm.open_mainfile(filepath=str(MASTER_V1))
    for ob in list(bpy.data.objects):
        if ob.name != TREE:
            bpy.data.objects.remove(ob, do_unlink=True)
    tree = bpy.data.objects[TREE]
    me = tree.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    co = np.array([v.co[:] for v in bm.verts])
    shells, fid = shells_of(bm)
    sverts = []
    sbb = []
    for faces in shells:
        vids = np.array(sorted({v.index for fi in faces for v in bm.faces[fi].verts}))
        sverts.append(vids)
        p = co[vids]
        sbb.append((p.min(0), p.max(0)))
    order = sorted(range(len(shells)), key=lambda s: -len(shells[s]))
    main_sid = order[0]
    print(f"[SHELLS] {len(shells)} shells, main={len(shells[main_sid])} faces", flush=True)

    # ---- 1. proximity union-find (coarse 1.5 cm for hanging chains, fine 4 mm elsewhere) ---------------
    bvh_cache = {}

    def sbvh(s):
        if s not in bvh_cache:
            vids = sverts[s]
            remap = {int(v): i for i, v in enumerate(vids)}
            polys = [[remap[v.index] for v in bm.faces[fi].verts] for fi in shells[s]]
            bvh_cache[s] = BVHTree.FromPolygons([tuple(co[v]) for v in vids], polys)
        return bvh_cache[s]

    def union_groups(th):
        parent = list(range(len(shells)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for i, a in enumerate(order):
            amin, amax = sbb[a]
            for b in order[i + 1:]:
                bmin, bmax = sbb[b]
                if np.any(amin - th > bmax) or np.any(bmin - th > amax) or find(a) == find(b):
                    continue
                small, big = (a, b) if len(shells[a]) < len(shells[b]) else (b, a)
                t = sbvh(big)
                vids = sverts[small]
                for v in vids[:: max(1, len(vids) // 300)]:
                    if t.find_nearest(co[v], th)[0] is not None:
                        parent[find(a)] = find(b)
                        break
        return [find(s) for s in range(len(shells))]

    g_coarse = union_groups(PROX)
    g_fine = union_groups(PROX_FINE)
    root_c, root_f = g_coarse[main_sid], g_fine[main_sid]
    # Hanging cylinders (chains & big-bell rope): judged with the coarse graph so fragmented links survive
    HANG = [(0.0, -0.783, 0.07), (0.0, 0.839, 0.07), (0.0, 1.196, 0.10)]

    def in_hang_cyl(s):
        c = (sbb[s][0] + sbb[s][1]) * 0.5
        return 0.9 < c[2] < 2.0 and any(math.hypot(c[0] - x, c[1] - y) <= r for x, y, r in HANG)

    attached = [ (g_coarse[s] == root_c) if in_hang_cyl(s) else (g_fine[s] == root_f) for s in range(len(shells)) ]
    groups = {}
    for s in range(len(shells)):
        if not attached[s]:
            groups.setdefault(g_coarse[s], []).append(s)

    del_faces = set()
    small_bells = []  # (bell_body_shells, group_max_z)
    kept_ground = 0
    deleted_groups = []
    for g, mem in groups.items():
        gmin = np.min([sbb[s][0] for s in mem], axis=0)
        gmax = np.max([sbb[s][1] for s in mem], axis=0)
        nf = sum(len(shells[s]) for s in mem)
        if nf > 150 and gmin[2] > 1.8:
            # Bell body = everything 4 mm-connected to the group's biggest shell (keeps the crown loop, drops cord shards)
            biggest = max(mem, key=lambda s: len(shells[s]))
            body = [s for s in mem if g_fine[s] == g_fine[biggest] and sbb[s][1][2] <= gmin[2] + 0.15]
            small_bells.append((body, float(gmax[2])))
            for s in mem:
                if s not in body:
                    del_faces.update(shells[s])
            continue
        if gmin[2] < 0.03:
            kept_ground += 1
            continue
        del_faces.update(f for s in mem for f in shells[s])
        deleted_groups.append({"faces": nf, "min_cm": ue(gmin), "max_cm": ue(gmax)})
    print(f"[FLOAT] deleted_groups={len(deleted_groups)} deleted_faces(before parts)={len(del_faces)} kept_ground_crumbs={kept_ground} small_bells={len(small_bells)}", flush=True)

    # ---- 2. structural BVH (big shells only, minus deletions) for branch-underside raycasts -------------
    big_faces = [f for s in range(len(shells)) if len(shells[s]) > BIG_SHELL for f in shells[s]]
    big_vids = sorted({v.index for fi in big_faces for v in bm.faces[fi].verts})
    remap = {v: i for i, v in enumerate(big_vids)}
    struct_bvh = BVHTree.FromPolygons([tuple(co[v]) for v in big_vids],
                                      [[remap[v.index] for v in bm.faces[fi].verts] for fi in big_faces])

    def branch_underside(x, y, z_from):
        hit = struct_bvh.ray_cast(Vector((x, y, z_from)), Vector((0, 0, 1)), 1.2)
        return None if hit[0] is None else float(hit[0].z)

    root_small = [s for s in range(len(shells)) if attached[s] and len(shells[s]) <= BIG_SHELL]

    def centers(sids):
        return {s: (sbb[s][0] + sbb[s][1]) * 0.5 for s in sids}

    cen = centers(root_small)

    def axis_from_box(xr, yr, zr):
        pts = [c for s, c in cen.items() if xr[0] <= c[0] <= xr[1] and yr[0] <= c[1] <= yr[1] and zr[0] <= c[2] <= zr[1]]
        pts = np.array(pts)
        return float(np.median(pts[:, 0])), float(np.median(pts[:, 1])), len(pts)

    def collect_hanging(ax, ay, radius, z_low, label):
        top = branch_underside(ax, ay, 1.30)
        assert top is not None, f"{label}: no branch above axis"
        sel = [s for s, c in cen.items()
               if math.hypot(c[0] - ax, c[1] - ay) <= radius and z_low <= c[2] < top - 0.012
               and not any(f in del_faces for f in shells[s][:1])]
        faces = {f for s in sel for f in shells[s]}
        print(f"[PART] {label}: axis=({ax:.3f},{ay:.3f}) branch_underside_z={top:.3f} shells={len(sel)} faces={len(faces)}", flush=True)
        return faces, top

    parts = {}
    lx, ly, n1 = axis_from_box((-0.10, 0.10), (-0.90, -0.68), (1.10, 1.75))
    rx, ry, n2 = axis_from_box((-0.10, 0.10), (0.72, 0.92), (1.10, 1.75))
    bx, by, n3 = axis_from_box((-0.12, 0.12), (1.12, 1.30), (1.15, 1.75))
    print(f"[AXES] chainL=({lx:.3f},{ly:.3f}) n={n1} chainR=({rx:.3f},{ry:.3f}) n={n2} bellBig=({bx:.3f},{by:.3f}) n={n3}", flush=True)
    for name, (ax, ay, rad) in {
        "SM_HM_EGT_ChainL": (lx, ly, 0.065),
        "SM_HM_EGT_ChainR": (rx, ry, 0.065),
        "SM_HM_EGT_BellBig": (bx, by, 0.095),
    }.items():
        faces, top = collect_hanging(ax, ay, rad, 0.80, name)
        faces -= del_faces
        parts[name] = {"faces": faces, "axis": (ax, ay), "branch_z": top}

    # Small bells: bell body shells + rebuilt cord (top = nearest branch surface to the old shard top)
    for body, shard_top in small_bells:
        bmin = np.min([sbb[s][0] for s in body], axis=0)
        bmax = np.max([sbb[s][1] for s in body], axis=0)
        cx, cy = float((bmin[0] + bmax[0]) * 0.5), float((bmin[1] + bmax[1]) * 0.5)
        name = "SM_HM_EGT_BellSmallL" if cy < 0 else "SM_HM_EGT_BellSmallR"
        # The degenerated cord shards (even ones split into separate floating groups) mark where the cord met the twig.
        shard_top = max([shard_top] + [float(sbb[s][1][2]) for s in range(len(shells))
                                       if not attached[s] and sbb[s][0][2] > bmax[2] - 0.01
                                       and math.hypot((sbb[s][0][0] + sbb[s][1][0]) * 0.5 - cx, (sbb[s][0][1] + sbb[s][1][1]) * 0.5 - cy) < 0.05])
        probe = Vector((cx, cy, shard_top + 0.015))
        near = struct_bvh.find_nearest(probe, 0.08)
        top_pt = Vector(near[0]) if near[0] is not None else Vector((cx, cy, shard_top))
        parts[name] = {"faces": {f for s in body for f in shells[s]}, "axis": (cx, cy), "branch_z": float(top_pt.z),
                       "cord_top": top_pt, "bell_top": float(bmax[2]), "cord": True}
        print(f"[PART] {name}: bell=({cx:.3f},{cy:.3f}) crown_z={bmax[2]:.3f} cord_top={tuple(round(x, 3) for x in top_pt)} cord_len={(top_pt - Vector((cx, cy, bmax[2]))).length:.3f} m", flush=True)

    # Rope UV samples from the big bell's own rope (loops between the brass crown and its branch loop)
    uv_layer = bm.loops.layers.uv.active
    big_faces_set = parts["SM_HM_EGT_BellBig"]["faces"]
    zs_big = [bm.faces[fi].calc_center_median().z for fi in big_faces_set]
    btop = max(zs_big) if zs_big else 2.0
    rope_uv = []
    for fi in big_faces_set:
        f = bm.faces[fi]
        z = f.calc_center_median().z
        if btop - 0.32 < z < btop - 0.06:
            rope_uv.append((z, tuple(f.loops[0][uv_layer].uv)))
    rope_uv.sort()
    if not rope_uv:
        rope_uv = [(0.0, (0.5, 0.5))]
    rope_uv = [rope_uv[len(rope_uv) // 2]]  # one uniform hemp tone for the thin rebuilt cords (no banding)
    print(f"[ROPE] uv samples={len(rope_uv)}", flush=True)

    # ---- 3. build part objects & strip them (and floaters) from the tree --------------------------------
    manifest_parts = []
    col_layer_name = "Col"
    for name, P in parts.items():
        pb = bm.copy()
        pb.faces.ensure_lookup_table()
        keep = P["faces"]
        bmesh.ops.delete(pb, geom=[f for f in pb.faces if f.index not in keep], context="FACES")
        loose = [v for v in pb.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(pb, geom=loose, context="VERTS")
        ax, ay = P["axis"]
        if P.get("cord"):
            top_pt = P["cord_top"] + Vector((0.0, 0.0, 0.015))   # embed 1.5 cm into the branch
            crown_pt = Vector((ax, ay, P["bell_top"] - 0.006))
            axis_v = (crown_pt - top_pt)
            length = axis_v.length
            dvec = axis_v.normalized()
            uvec = dvec.orthogonal().normalized()
            wvec = dvec.cross(uvec).normalized()
            r, sides = 0.0045, 8
            n_rings = max(3, int(length / 0.03) + 1)
            uvl = pb.loops.layers.uv.active
            ccol = pb.verts.layers.color.get(col_layer_name) or pb.verts.layers.float_color.get(col_layer_name)
            rings = []
            for k in range(n_rings):
                t = k / (n_rings - 1)
                c = top_pt + axis_v * t
                ring = [pb.verts.new(c + (uvec * math.cos(2 * math.pi * j / sides) + wvec * math.sin(2 * math.pi * j / sides)) * r) for j in range(sides)]
                rings.append((t, ring))
            for k in range(n_rings - 1):
                t0, r0 = rings[k]
                t1, r1 = rings[k + 1]
                for j in range(sides):
                    f = pb.faces.new((r0[j], r0[(j + 1) % sides], r1[(j + 1) % sides], r1[j]))
                    f.smooth = True
                    for lp in f.loops:
                        tt = t0 if lp.vert in r0 else t1
                        idx = min(len(rope_uv) - 1, int(tt * (len(rope_uv) - 1)))
                        lp[uvl].uv = rope_uv[idx][1]
            if ccol is not None:
                for _, ring in rings:
                    for v in ring:
                        v[ccol] = (0.0, 0.0, 0.0, 1.0)
            bmesh.ops.recalc_face_normals(pb, faces=pb.faces[:])
            pivot = P["cord_top"] + Vector((0.0, 0.0, 0.003))
        else:
            pivot = Vector((ax, ay, max(v.co.z for v in pb.verts) - 0.005))
        for v in pb.verts:
            v.co -= pivot
        pm = bpy.data.meshes.new(name)
        pb.to_mesh(pm)
        pb.free()
        pm.materials.append(me.materials[0])
        po = bpy.data.objects.new(name, pm)
        bpy.context.scene.collection.objects.link(po)
        po.location = pivot
        zmin = min(v.co.z for v in pm.vertices)
        tris = sum(len(p.vertices) - 2 for p in pm.polygons)
        manifest_parts.append({"name": name, "pivot_cm": ue(pivot), "length_cm": round(-zmin * 100.0, 1), "tris": tris})
        print(f"[PART] {name}: pivot(UE cm)={ue(pivot)} length={-zmin*100:.1f} cm tris={tris}", flush=True)

    strip = set(del_faces)
    for P in parts.values():
        strip |= P["faces"]
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in strip], context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    if loose:
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()
    tree_tris = sum(len(p.vertices) - 2 for p in me.polygons)
    print(f"[TREE] V2 tris={tree_tris}", flush=True)

    # ---- 4. export ---------------------------------------------------------------------------------------
    def export(obj, path):
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        saved = obj.location.copy()
        obj.location = (0, 0, 0)
        bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, global_scale=1.0, apply_unit_scale=True,
                                 apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE",
                                 use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, path_mode="STRIP", colors_type="LINEAR")
        obj.location = saved
        print(f"[FBX] {path.name}", flush=True)

    export(tree, EXP_DIR / f"{TREE}.fbx")
    for mp in manifest_parts:
        export(bpy.data.objects[mp["name"]], EXP_DIR / f"{mp['name']}.fbx")
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_V2))

    v1 = json.loads((PROD_DIR / "ue_export_manifest_v1.json").read_text(encoding="utf-8"))
    man = {
        "event_id": "eerieGlowDeadTree",
        "version": "V2_ChainFix",
        "tree_fbx": str(EXP_DIR / f"{TREE}.fbx"),
        "tree_tris": tree_tris,
        "collision_boxes_cm": v1["collision_boxes_cm"],
        "deleted_floating_groups": deleted_groups,
        "kept_ground_crumb_groups": kept_ground,
        "parts": [dict(mp, fbx=str(EXP_DIR / f"{mp['name']}.fbx")) for mp in manifest_parts],
    }
    (PROD_DIR / "ue_export_manifest_v2.json").write_text(json.dumps(man, indent=2, ensure_ascii=False), encoding="utf-8")

    # ---- 5. close-up review renders ----------------------------------------------------------------------
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x = sc.render.resolution_y = 640
    w = bpy.data.worlds.new("W")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.78, 0.82, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 1.5
    ld = bpy.data.lights.new("S", "SUN")
    ld.energy = 3
    lo = bpy.data.objects.new("S", ld)
    sc.collection.objects.link(lo)
    lo.rotation_euler = (math.radians(45), 0, math.radians(60))
    cd = bpy.data.cameras.new("C")
    cd.lens = 60
    co_ = bpy.data.objects.new("C", cd)
    sc.collection.objects.link(co_)
    sc.camera = co_
    for i, (x, y, z, d) in enumerate([(0, -0.85, 1.55, 1.6), (0, 0.9, 1.6, 1.6), (0, -0.7, 2.5, 1.0), (0, 0.84, 2.5, 1.0), (0, 1.25, 1.7, 1.6)]):
        tgt = Vector((x, y, z))
        co_.location = tgt + Vector((1, 0, 0.15)).normalized() * d
        co_.rotation_euler = (tgt - co_.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(REV_DIR / f"V2_Closeup_{i}.png")
        bpy.ops.render.render(write_still=True)
    print("EGT_V2_CHAINFIX_OK", flush=True)


if __name__ == "__main__":
    main()
