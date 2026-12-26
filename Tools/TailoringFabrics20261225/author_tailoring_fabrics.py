"""Photoreal Blender 5.1 asset & 2:1 cold-steel icon author for FPSGAME 6 Core Tailoring Fabrics.

Upgrades all 6 tailoring fabric bolts from placeholder SM_WoodCore_Plain + 256px flat drawings
to distinct multi-part realistic 3D bolts with cloth-aligned weave/jacquard PBR textures,
3 authored LODs (Non-Nanite pickup budget), linear-light calibrated Albedo (prop-color-contrast-standard.md),
and 768x384 (2:1) Cycles AgX RGBA studio icons matching grid_w=2, grid_h=1:

  1. tailor_fabric_linen     -> SM_TailorFabric_Linen     (粗亚麻布: raw pine dowel + coarse plain-weave linen + hemp twine bow)
  2. tailor_fabric_canvas    -> SM_TailorFabric_Canvas    (加密帆布: waxed olive 2/2 twill canvas + twin iron-buckled straps)
  3. tailor_fabric_leather   -> SM_TailorFabric_Leather   (熟制柔革: supple cognac garment hide scroll + stitched strap & antique brass buckle)
  4. tailor_fabric_wool      -> SM_TailorFabric_Wool      (精纺呢绒: flat-folded indigo herringbone drapery on beveled walnut board + ribbon & brass pin/seal)
  5. tailor_fabric_runesilk  -> SM_TailorFabric_Runesilk  (符纹秘丝: royal-plum silk bolt on turned ebony-silver scroll rod + jacquard trim & arcane pewter clasp)
  6. tailor_fabric_starweave -> SM_TailorFabric_Starweave (星银织锦: cool-silver metallic-thread brocade on ebony-platinum/gold finials + twin bullion bands & star-crest clasp)

Dual-drive storage contract (WORKFLOW.md 4.1):
  - Script:        D:/FPS3D/FPSGAME/Tools/TailoringFabrics20261225/author_tailoring_fabrics.py
  - Heavy sources: F:/FPSGAMEData/ArtProduction/SourceAssets/Items/TailoringFabrics20261225/
  - Review QA:     F:/FPSGAMEData/ArtReviews/TailoringFabrics20261225/

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup -t 8 --python-exit-code 1 --python D:/FPS3D/FPSGAME/Tools/TailoringFabrics20261225/author_tailoring_fabrics.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Vector

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/TailoringFabrics20261225")
REVIEW_ROOT = Path(r"F:/FPSGAMEData/ArtReviews/TailoringFabrics20261225")
for sub in ("Blends", "Export", "Maps", "Icons"):
    (SRC_ROOT / sub).mkdir(parents=True, exist_ok=True)
REVIEW_ROOT.mkdir(parents=True, exist_ok=True)

TEX_SIZE = 1024
ICON_W = 768
ICON_H = 384


# ---------------------------------------------------------------------------
# Scene & Mesh Utilities
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.adaptive_threshold = 0.012
    sc.render.bake.margin = 16
    sc.render.bake.use_clear = True
    sc.render.bake.target = "IMAGE_TEXTURES"


def smooth_mesh(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()


def set_obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def tag_uv_priority(ob, priority_val: int):
    me = ob.data
    attr = me.attributes.get("uv_priority") or me.attributes.new("uv_priority", "INT", "FACE")
    n = len(me.polygons)
    if n > 0:
        attr.data.foreach_set("value", [int(priority_val)] * n)


def join_objects(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    verts = np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float64)
    cx = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    cy = 0.5 * (verts[:, 1].min() + verts[:, 1].max())
    mz = verts[:, 2].min()
    for v in ob.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= mz
    ob.data.update()

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    smooth_mesh(ob)
    return ob


def unwrap_priority_uv(ob):
    """Priority-weighted UV unwrap: shrink buried inner spiral (0->0.22x), boost hero hardware/clasps (2->1.30x)."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(56.0), island_margin=0.008, area_weight=0.25)
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_lay = bm.loops.layers.uv.verify()
    prio_lay = bm.faces.layers.int.get("uv_priority")
    bm.faces.ensure_lookup_table()
    scale_map = {0: 0.22, 1: 1.00, 2: 1.30}

    def face_prio(f):
        return f[prio_lay] if prio_lay is not None else 1

    edge_to_faces = {}
    for f in bm.faces:
        pr = face_prio(f)
        loops = list(f.loops)
        m = len(loops)
        for k in range(m):
            u0 = loops[k][uv_lay].uv
            u1 = loops[(k + 1) % m][uv_lay].uv
            a = (round(u0.x, 5), round(u0.y, 5))
            b = (round(u1.x, 5), round(u1.y, 5))
            key = (pr, a, b) if a <= b else (pr, b, a)
            edge_to_faces.setdefault(key, []).append(f)

    face_adj = {f.index: set() for f in bm.faces}
    for flist in edge_to_faces.values():
        if len(flist) > 1:
            for f in flist:
                for g in flist:
                    if f.index != g.index:
                        face_adj[f.index].add(g.index)

    visited = set()
    for f in bm.faces:
        if f.index in visited:
            continue
        pr = face_prio(f)
        stack = [f.index]
        comp = []
        visited.add(f.index)
        while stack:
            ci = stack.pop()
            comp.append(bm.faces[ci])
            for ni in face_adj[ci]:
                if ni not in visited:
                    visited.add(ni)
                    stack.append(ni)

        sc_f = scale_map.get(pr, 1.0)
        if abs(sc_f - 1.0) > 1e-4:
            uvs = [lp[uv_lay].uv for cf in comp for lp in cf.loops]
            cx = sum(u.x for u in uvs) / max(1, len(uvs))
            cy = sum(u.y for u in uvs) / max(1, len(uvs))
            ox = -2.0 if pr == 0 else (2.0 if pr == 2 else 0.0)
            for cf in comp:
                for lp in cf.loops:
                    uv = lp[uv_lay].uv
                    uv.x = cx + (uv.x - cx) * sc_f + ox
                    uv.y = cy + (uv.y - cy) * sc_f

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin=0.005, margin_method="ADD")
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_lay = bm.loops.layers.uv.active
    prio_lay = bm.faces.layers.int.get("uv_priority")
    areas = {0: 0.0, 1: 0.0, 2: 0.0}
    for f in bm.faces:
        pr = f[prio_lay] if prio_lay is not None else 1
        pts = [lp[uv_lay].uv for lp in f.loops]
        a = 0.0
        for k in range(1, len(pts) - 1):
            v1 = pts[k] - pts[0]
            v2 = pts[k + 1] - pts[0]
            a += 0.5 * abs(v1.x * v2.y - v1.y * v2.x)
        areas[pr] = areas.get(pr, 0.0) + a
    bm.free()
    tot = max(sum(areas.values()), 1e-9)
    vis_pct = 100.0 * (areas[1] + areas[2]) / tot
    print(f"  [UV] {ob.name}: fill={tot*100:.1f}% visible={vis_pct:.1f}% (buried={areas[0]*100:.1f}% ext={areas[1]*100:.1f}% hero={areas[2]*100:.1f}%)")


# ---------------------------------------------------------------------------
# Procedural Geometry Primitives (Fabric Bolts, Boards, Finials, Straps, Clasps)
# ---------------------------------------------------------------------------

def create_tube_along_points(name, pts, radius, segs=10, closed=False, mat=None, twist_grooves=0, prio=1):
    bm = bmesh.new()
    n = len(pts)
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        if closed:
            t = (Vector(pts[(i + 1) % n]) - Vector(pts[(i - 1) % n])).normalized()
        elif i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts[n - 2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            r = radius * (1.0 + 0.14 * math.sin(twist_grooves * ang + i * 0.65) if twist_grooves > 0 else 1.0)
            ring.append(bm.verts.new(p + (u * math.cos(ang) + v * math.sin(ang)) * r))
        rings.append(ring)

    count = n if closed else n - 1
    for i in range(count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, prio)
    return ob


def create_strap_ribbon(name, pts, width, thickness, mat=None, closed=True, prio=1):
    """Beveled flat harness/belly-band ribbon with strap_u/strap_v/strap_top stitch attributes."""
    bm = bmesh.new()
    n = len(pts)
    rings = []
    hw = width * 0.5
    ht = thickness * 0.5
    b = min(hw, ht) * 0.36
    profile = [
        (-hw, -ht), (hw, -ht),
        (hw, ht - b), (hw - b, ht),
        (-hw + b, ht), (-hw, ht - b),
    ]
    prof_u = [-1.0, 1.0, 1.0, 1.0 - b / max(hw, 1e-5), -1.0 + b / max(hw, 1e-5), -1.0]
    prof_top = [0.0, 0.0, 0.3, 1.0, 1.0, 0.3]

    center = sum((Vector(p) for p in pts), Vector()) / max(1, n)
    arc_len = [0.0]
    for i in range(1, n):
        arc_len.append(arc_len[-1] + (Vector(pts[i]) - Vector(pts[i - 1])).length)
    total_len = arc_len[-1] + ((Vector(pts[0]) - Vector(pts[-1])).length if closed and n > 1 else 0.0)

    for i, p in enumerate(pts):
        p = Vector(p)
        if closed:
            t = (Vector(pts[(i + 1) % n]) - Vector(pts[(i - 1) % n])).normalized()
        elif i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts[n - 2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        out = Vector((0.0, p.y - center.y, p.z - center.z))
        if out.length < 1e-5:
            out = Vector((0.0, 0.0, 1.0))
        out.normalize()
        side = t.cross(out).normalized()
        out = side.cross(t).normalized()
        rings.append([bm.verts.new(p + side * px + out * py) for (px, py) in profile])

    su_lay = bm.loops.layers.float.new("strap_u")
    sv_lay = bm.loops.layers.float.new("strap_v")
    st_lay = bm.loops.layers.float.new("strap_top")
    prio_lay = bm.faces.layers.int.new("uv_priority")

    m = len(profile)
    count = n if closed else n - 1
    for i in range(count):
        i_next = (i + 1) % n
        r0, r1 = rings[i], rings[i_next]
        v0 = arc_len[i]
        v1 = total_len if (closed and i == n - 1) else arc_len[i_next]
        for s in range(m):
            s1 = (s + 1) % m
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f[prio_lay] = prio
            lps = f.loops
            lps[0][su_lay], lps[0][sv_lay], lps[0][st_lay] = prof_u[s], v0, prof_top[s]
            lps[1][su_lay], lps[1][sv_lay], lps[1][st_lay] = prof_u[s1], v0, prof_top[s1]
            lps[2][su_lay], lps[2][sv_lay], lps[2][st_lay] = prof_u[s1], v1, prof_top[s1]
            lps[3][su_lay], lps[3][sv_lay], lps[3][st_lay] = prof_u[s], v1, prof_top[s]
    if not closed:
        for fl in (list(reversed(rings[0])), rings[-1]):
            f = bm.faces.new(fl)
            f[prio_lay] = prio
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


def create_turned_rod(name, profile_xr, segs=22, mat=None, prio=2):
    """Lathe a turned wooden dowel or ornate scroll rod/finial along the X axis from (x, radius) pairs."""
    bm = bmesh.new()
    rings = []
    for x, r in profile_xr:
        r_safe = max(r, 0.0004)
        ring = []
        for s in range(segs):
            a = 2.0 * math.pi * s / segs
            ring.append(bm.verts.new(Vector((x, r_safe * math.cos(a), r_safe * math.sin(a)))))
        rings.append(ring)
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r1[s], r1[s1], r0[s1]))
    # End caps
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, prio)
    return ob


def create_buckle(name, loc, rot_euler, scale_xyz, mat):
    bm = bmesh.new()
    sx, sy, sz = scale_xyz
    bar = sx * 0.21
    bars = [
        ((0, -sy * 0.5, 0), (sx, bar, sz)),
        ((0,  sy * 0.5, 0), (sx, bar, sz)),
        ((-sx * 0.5, 0, 0), (bar, sy + bar, sz)),
        (( sx * 0.5, 0, 0), (bar, sy + bar, sz)),
        ((0, 0, sz * 0.22), (sx * 0.90, bar * 0.65, sz * 0.58)),
    ]
    for pos, dim in bars:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = v.co.x * dim[0] + pos[0]
            v.co.y = v.co.y * dim[1] + pos[1]
            v.co.z = v.co.z * dim[2] + pos[2]
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bar * 0.22, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(rot_euler, "XYZ")
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def create_rivet(name, loc, radius, mat):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=radius)
    for v in bm.verts:
        if v.co.z < 0:
            v.co.z *= 0.35
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def create_medallion(name, loc, rot_euler, radius, thickness, sides, mat, raised_rim=True, star_points=0):
    """Sculpted octagonal/diamond/star clasp or guild seal medallion (hero UV priority)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=sides, radius1=radius, radius2=radius * 0.92, depth=thickness)
    for v in bm.verts:
        r = math.hypot(v.co.x, v.co.y)
        ang = math.atan2(v.co.y, v.co.x)
        if star_points > 0 and r > radius * 0.4:
            mod = 1.0 + 0.18 * math.cos(star_points * ang)
            v.co.x *= mod
            v.co.y *= mod
        if raised_rim and v.co.z > 0 and r > radius * 0.55:
            v.co.z += thickness * 0.25
    bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_face_angle(0.0) > 0.6], offset=thickness * 0.16, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(rot_euler, "XYZ")
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def build_fabric_roll_core(
    name, length, r_inner, r_outer, turns, thickness, mat,
    flap_len=0.055, wave_amp=0.0020, cinch_xs=None, cinch_depth=0.045,
    flap_ripple_amp=0.0028, flap_taper=0.0,
):
    """Multi-layer spiral cloth bolt with cloth-aligned (cloth_u, cloth_v, cloth_side, edge_wear) attributes."""
    bm = bmesh.new()
    t_inner = np.linspace(0.0, 0.55, 20, endpoint=False)
    t_outer = np.linspace(0.55, 0.78, 24, endpoint=False)
    t_flap = np.linspace(0.78, 1.00, 14, endpoint=True)
    t_vals = np.concatenate([t_inner, t_outer, t_flap]).tolist()
    u_steps = len(t_vals)
    x_steps = 17
    cinch_xs = cinch_xs or [0.0]

    # Compute centerlines + arc lengths along unrolled cloth (cloth_v)
    spine_pts = []
    spine_nrm = []
    arc_v = [0.0]
    for idx_t, t in enumerate(t_vals):
        if t <= 0.78:
            s = t / 0.78
            theta = s * turns * 2.0 * math.pi
            rad = r_inner + (r_outer - r_inner) * s
            cy = rad * math.cos(theta)
            cz = rad * math.sin(theta)
            ny, nz = math.cos(theta), math.sin(theta)
        else:
            # Smooth gravity-draped apron emerging cleanly from front-lower tangent of roll (no strap clipping!)
            s = (t - 0.78) / 0.22
            theta0 = turns * 2.0 * math.pi
            y0 = r_outer * math.cos(theta0)
            z0 = r_outer * math.sin(theta0)
            cy = y0 + s * flap_len + 0.005 * math.sin(s * math.pi)
            target_z = -r_outer + thickness * 0.65
            # Natural smooth S-curve drape descending gently from front edge to tabletop level
            ease = 3.0 * s * s - 2.0 * s * s * s
            cz = z0 + (target_z - z0) * ease + 0.003 * math.sin(s * math.pi)
            ny, nz = 0.24 + 0.28 * (1.0 - s), 0.95
            ln = math.hypot(ny, nz)
            ny, nz = ny / ln, nz / ln
        spine_pts.append((cy, cz))
        spine_nrm.append((ny, nz))
        if idx_t > 0:
            dy = cy - spine_pts[idx_t - 1][0]
            dz = cz - spine_pts[idx_t - 1][1]
            arc_v.append(arc_v[-1] + math.hypot(dy, dz))
    total_v = max(arc_v[-1], 1e-5)

    verts_in, verts_out = [], []
    for idx_t, t in enumerate(t_vals):
        cy, cz = spine_pts[idx_t]
        ny, nz = spine_nrm[idx_t]
        row_in, row_out = [], []
        s_flap = max(0.0, (t - 0.78) / 0.22)
        for j in range(x_steps):
            fx = (j / (x_steps - 1)) - 0.5  # -0.5 .. +0.5
            # Slight natural taper or organic drape corner on front flap
            cur_len = length * (1.0 - flap_taper * (s_flap ** 1.4))
            edge_wave = wave_amp * math.sin(t * 21.0 + fx * 7.5) + wave_amp * 0.45 * math.cos(t * 33.0)
            x = fx * cur_len + edge_wave * (2.0 * abs(fx))
            # Soft cinch indentation where ties/straps tighten the cylinder
            cinch = 1.0
            if t <= 0.78:
                for cx in cinch_xs:
                    cinch -= cinch_depth * math.exp(-(((x - cx) / 0.022) ** 2))
            # Organic cloth drape folds on unrolled front apron
            fold = 0.0
            if s_flap > 0.0:
                fold = flap_ripple_amp * (s_flap ** 1.2) * (
                    math.sin(fx * 11.5 + 0.6) * 0.65 + math.cos(fx * 19.0 - 0.3) * 0.35
                )
            py = cy * cinch
            pz = cz * cinch + fold
            p_in = Vector((x, py - ny * (thickness * 0.5), pz - nz * (thickness * 0.5)))
            p_out = Vector((x, py + ny * (thickness * 0.5), pz + nz * (thickness * 0.5)))
            row_in.append(bm.verts.new(p_in))
            row_out.append(bm.verts.new(p_out))
        verts_in.append(row_in)
        verts_out.append(row_out)

    cu_lay = bm.loops.layers.float.new("cloth_u")
    cv_lay = bm.loops.layers.float.new("cloth_v")
    cs_lay = bm.loops.layers.float.new("cloth_side")    # 1.0=outer face, 0.0=inner/suede face
    cf_lay = bm.loops.layers.float.new("cloth_flap")    # 0.0 on roll, 0..1 on front apron
    prio_lay = bm.faces.layers.int.new("uv_priority")
    edge_lay = bm.faces.layers.float.new("edge_wear")

    def stamp_cloth_loops(face, u_coords, v_coords, side_val, flap_coords):
        for lp, uc, vc, fc in zip(face.loops, u_coords, v_coords, flap_coords):
            lp[cu_lay] = uc
            lp[cv_lay] = vc
            lp[cs_lay] = side_val
            lp[cf_lay] = fc

    for i in range(u_steps - 1):
        t0, t1 = t_vals[i], t_vals[i + 1]
        t_mid = 0.5 * (t0 + t1)
        v0, v1 = arc_v[i], arc_v[i + 1]
        f0 = max(0.0, (t0 - 0.78) / 0.22)
        f1 = max(0.0, (t1 - 0.78) / 0.22)
        for j in range(x_steps - 1):
            u0 = (j / (x_steps - 1)) - 0.5
            u1 = ((j + 1) / (x_steps - 1)) - 0.5
            near_end = (j == 0 or j == x_steps - 2)
            fo = bm.faces.new((verts_out[i][j], verts_out[i][j + 1], verts_out[i + 1][j + 1], verts_out[i + 1][j]))
            fo[prio_lay] = 0 if (t_mid < 0.50 and not near_end) else 1
            fo[edge_lay] = 0.0
            stamp_cloth_loops(fo, (u0, u1, u1, u0), (v0, v0, v1, v1), 1.0, (f0, f0, f1, f1))

            fi = bm.faces.new((verts_in[i][j], verts_in[i + 1][j], verts_in[i + 1][j + 1], verts_in[i][j + 1]))
            fi[prio_lay] = 0 if (t_mid < 0.76 and not near_end) else 1
            fi[edge_lay] = 0.0
            stamp_cloth_loops(fi, (u0, u0, u1, u1), (v0, v1, v1, v0), 0.0, (f0, f1, f1, f0))

    # Visible coiled side walls (j=0 and j=x_steps-1)
    for i in range(u_steps - 1):
        v0, v1 = arc_v[i], arc_v[i + 1]
        f0 = max(0.0, (t_vals[i] - 0.78) / 0.22)
        f1 = max(0.0, (t_vals[i + 1] - 0.78) / 0.22)
        fw0 = bm.faces.new((verts_in[i][0], verts_out[i][0], verts_out[i + 1][0], verts_in[i + 1][0]))
        fw0[prio_lay] = 1
        fw0[edge_lay] = 1.0
        stamp_cloth_loops(fw0, (-0.5, -0.5, -0.5, -0.5), (v0, v0, v1, v1), 0.4, (f0, f0, f1, f1))

        fw1 = bm.faces.new((verts_out[i][-1], verts_in[i][-1], verts_in[i + 1][-1], verts_out[i + 1][-1]))
        fw1[prio_lay] = 1
        fw1[edge_lay] = 1.0
        stamp_cloth_loops(fw1, (0.5, 0.5, 0.5, 0.5), (v0, v0, v1, v1), 0.4, (f0, f0, f1, f1))

    # Start & end cut caps
    for j in range(x_steps - 1):
        u0 = (j / (x_steps - 1)) - 0.5
        u1 = ((j + 1) / (x_steps - 1)) - 0.5
        fc0 = bm.faces.new((verts_in[0][j], verts_in[0][j + 1], verts_out[0][j + 1], verts_out[0][j]))
        fc0[prio_lay] = 0
        fc0[edge_lay] = 1.0
        stamp_cloth_loops(fc0, (u0, u1, u1, u0), (0.0, 0.0, 0.0, 0.0), 0.5, (0.0, 0.0, 0.0, 0.0))

        fc1 = bm.faces.new((verts_out[-1][j], verts_out[-1][j + 1], verts_in[-1][j + 1], verts_in[-1][j]))
        fc1[prio_lay] = 1
        fc1[edge_lay] = 1.0
        stamp_cloth_loops(fc1, (u0, u1, u1, u0), (total_v, total_v, total_v, total_v), 0.5, (1.0, 1.0, 1.0, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


def build_flat_folded_drapery_bolt(name, length, board_w, board_h, layers, thickness, mat):
    """Flat-folded tailor's wool drapery bolt wrapped cleanly around a beveled walnut tailor's board!"""
    bm = bmesh.new()
    # Parametric stadium-loop spiral (flat top & bottom, semicircular pillowed front & back folds)
    spine_pts = []
    spine_nrm = []
    t_vals = []
    arc_v = [0.0]

    # Sample `layers` wraps around the flat board (ending at front equator ang=0 so apron emerges cleanly below belly band!)
    pts_per_wrap = 28
    total_wrap_pts = int(round(layers * pts_per_wrap))
    half_flat = board_w * 0.5
    base_r = board_h * 0.5 + thickness * 0.6

    for k in range(total_wrap_pts):
        frac = k / float(total_wrap_pts - 1)
        wrap_pos = frac * layers
        r_cur = base_r + wrap_pos * (thickness * 1.15)
        ang = (wrap_pos % 1.0) * 2.0 * math.pi
        ca, sa = math.cos(ang), math.sin(ang)
        cy = half_flat * math.copysign(abs(ca) ** 0.42, ca) + r_cur * 0.55 * ca
        cz = r_cur * math.copysign(abs(sa) ** 0.72, sa)
        ny = ca * 0.65
        nz = sa * 1.15
        ln = max(math.hypot(ny, nz), 1e-5)
        spine_pts.append((cy, cz))
        spine_nrm.append((ny / ln, nz / ln))
        t_vals.append(frac * 0.80)

    # Smoothly draped front apron tab descending from front equator (+Y, z=0) down to tabletop
    y_start, z_start = spine_pts[-1]
    z_floor = -(base_r + layers * thickness * 1.15) + thickness * 0.65
    flap_steps = 12
    for k in range(1, flap_steps + 1):
        s = k / float(flap_steps)
        cy = y_start + s * 0.048 + 0.004 * math.sin(s * math.pi)
        ease = 3.0 * s * s - 2.0 * s * s * s
        cz = z_start + (z_floor - z_start) * ease
        ny, nz = 0.26, 0.96
        ln = math.hypot(ny, nz)
        spine_pts.append((cy, cz))
        spine_nrm.append((ny / ln, nz / ln))
        t_vals.append(0.80 + 0.20 * s)

    for i in range(1, len(spine_pts)):
        arc_v.append(arc_v[-1] + math.hypot(spine_pts[i][0] - spine_pts[i - 1][0], spine_pts[i][1] - spine_pts[i - 1][1]))
    total_v = max(arc_v[-1], 1e-5)

    u_steps = len(spine_pts)
    x_steps = 17
    verts_in, verts_out = [], []
    for i in range(u_steps):
        cy, cz = spine_pts[i]
        ny, nz = spine_nrm[i]
        t = t_vals[i]
        s_flap = max(0.0, (t - 0.80) / 0.20)
        row_in, row_out = [], []
        for j in range(x_steps):
            fx = (j / (x_steps - 1)) - 0.5
            # Slight soft tailoring pillowing along center + gentle waist cinch under belly ribbon
            cinch = 1.0 - (0.025 * math.exp(-((fx / 0.14) ** 2)) if s_flap == 0.0 else 0.0)
            # Soft oblique tailored corner drape on front flap
            x_cur = fx * length * (1.0 - 0.06 * s_flap)
            fold = 0.0022 * (s_flap ** 1.2) * math.sin(fx * 10.0) if s_flap > 0 else 0.0
            py = cy * cinch
            pz = cz * cinch + fold
            row_in.append(bm.verts.new(Vector((x_cur, py - ny * (thickness * 0.5), pz - nz * (thickness * 0.5)))))
            row_out.append(bm.verts.new(Vector((x_cur, py + ny * (thickness * 0.5), pz + nz * (thickness * 0.5)))))
        verts_in.append(row_in)
        verts_out.append(row_out)

    cu_lay = bm.loops.layers.float.new("cloth_u")
    cv_lay = bm.loops.layers.float.new("cloth_v")
    cs_lay = bm.loops.layers.float.new("cloth_side")
    cf_lay = bm.loops.layers.float.new("cloth_flap")
    prio_lay = bm.faces.layers.int.new("uv_priority")
    edge_lay = bm.faces.layers.float.new("edge_wear")

    def stamp(face, uc, vc, side, fc):
        for lp, u, v, f in zip(face.loops, uc, vc, fc):
            lp[cu_lay], lp[cv_lay], lp[cs_lay], lp[cf_lay] = u, v, side, f

    for i in range(u_steps - 1):
        t_mid = 0.5 * (t_vals[i] + t_vals[i + 1])
        v0, v1 = arc_v[i], arc_v[i + 1]
        f0, f1 = max(0.0, (t_vals[i] - 0.80) / 0.20), max(0.0, (t_vals[i + 1] - 0.80) / 0.20)
        for j in range(x_steps - 1):
            u0 = (j / (x_steps - 1)) - 0.5
            u1 = ((j + 1) / (x_steps - 1)) - 0.5
            near_end = (j == 0 or j == x_steps - 2)
            fo = bm.faces.new((verts_out[i][j], verts_out[i][j + 1], verts_out[i + 1][j + 1], verts_out[i + 1][j]))
            fo[prio_lay] = 0 if (t_mid < 0.52 and not near_end) else 1
            fo[edge_lay] = 0.0
            stamp(fo, (u0, u1, u1, u0), (v0, v0, v1, v1), 1.0, (f0, f0, f1, f1))

            fi = bm.faces.new((verts_in[i][j], verts_in[i + 1][j], verts_in[i + 1][j + 1], verts_in[i][j + 1]))
            fi[prio_lay] = 0 if (t_mid < 0.78 and not near_end) else 1
            fi[edge_lay] = 0.0
            stamp(fi, (u0, u0, u1, u1), (v0, v1, v1, v0), 0.0, (f0, f1, f1, f0))

    for i in range(u_steps - 1):
        v0, v1 = arc_v[i], arc_v[i + 1]
        f0, f1 = max(0.0, (t_vals[i] - 0.80) / 0.20), max(0.0, (t_vals[i + 1] - 0.80) / 0.20)
        fw0 = bm.faces.new((verts_in[i][0], verts_out[i][0], verts_out[i + 1][0], verts_in[i + 1][0]))
        fw0[prio_lay] = 1
        fw0[edge_lay] = 1.0
        stamp(fw0, (-0.5, -0.5, -0.5, -0.5), (v0, v0, v1, v1), 0.5, (f0, f0, f1, f1))

        fw1 = bm.faces.new((verts_out[i][-1], verts_in[i][-1], verts_in[i + 1][-1], verts_out[i + 1][-1]))
        fw1[prio_lay] = 1
        fw1[edge_lay] = 1.0
        stamp(fw1, (0.5, 0.5, 0.5, 0.5), (v0, v0, v1, v1), 0.5, (f0, f0, f1, f1))

    for j in range(x_steps - 1):
        u0 = (j / (x_steps - 1)) - 0.5
        u1 = ((j + 1) / (x_steps - 1)) - 0.5
        fc0 = bm.faces.new((verts_in[0][j], verts_in[0][j + 1], verts_out[0][j + 1], verts_out[0][j]))
        fc0[prio_lay] = 0
        fc0[edge_lay] = 1.0
        stamp(fc0, (u0, u1, u1, u0), (0.0, 0.0, 0.0, 0.0), 0.5, (0.0, 0.0, 0.0, 0.0))

        fc1 = bm.faces.new((verts_out[-1][j], verts_out[-1][j + 1], verts_in[-1][j + 1], verts_in[-1][j]))
        fc1[prio_lay] = 1
        fc1[edge_lay] = 1.0
        stamp(fc1, (u0, u1, u1, u0), (total_v, total_v, total_v, total_v), 0.5, (1.0, 1.0, 1.0, 1.0))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


# ---------------------------------------------------------------------------
# Procedural Photoreal Shaders (True Cloth Weaves, Jacquard, Wood, Leather, Metal)
# ---------------------------------------------------------------------------

def make_wood_material(name, col_lo, col_hi, r_lo=0.45, r_hi=0.66):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.44

    tc = n.new("ShaderNodeTexCoord")
    stretch = n.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (6.0, 58.0, 58.0)
    l.new(tc.outputs["Object"], stretch.inputs[0])

    wave = n.new("ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "X"
    wave.inputs["Scale"].default_value = 3.8
    wave.inputs["Distortion"].default_value = 4.2
    wave.inputs["Detail"].default_value = 5.0
    l.new(stretch.outputs[0], wave.inputs["Vector"])

    ramp = n.new("ShaderNodeValToRGB")
    l.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*col_lo, 1.0)
    ramp.color_ramp.elements[1].color = (*col_hi, 1.0)

    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = r_lo
    rough.inputs["To Max"].default_value = r_hi
    l.new(wave.outputs["Fac"], rough.inputs["Value"])

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    bump.inputs["Distance"].default_value = 0.0008
    l.new(wave.outputs["Fac"], bump.inputs["Height"])

    l.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    l.new(rough.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_metal_material(name, base_col, metallic=0.93, rough_lo=0.20, rough_hi=0.34):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    tc = n.new("ShaderNodeTexCoord")
    ns = n.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 65.0
    ns.inputs["Detail"].default_value = 6.0
    l.new(tc.outputs["Object"], ns.inputs["Vector"])
    bs.inputs["Base Color"].default_value = (*base_col, 1.0)
    bs.inputs["Metallic"].default_value = metallic
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = rough_lo
    rough.inputs["To Max"].default_value = rough_hi
    l.new(ns.outputs["Fac"], rough.inputs["Value"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0005
    l.new(ns.outputs["Fac"], bump.inputs["Height"])
    l.new(rough.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_rope_material(name, col_lo, col_hi):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Roughness"].default_value = 0.88
    tc = n.new("ShaderNodeTexCoord")
    wv = n.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 72.0
    wv.inputs["Distortion"].default_value = 3.2
    wv.inputs["Detail"].default_value = 4.0
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    l.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*col_lo, 1.0)
    ramp.color_ramp.elements[1].color = (*col_hi, 1.0)
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.45
    bump.inputs["Distance"].default_value = 0.0012
    l.new(wv.outputs["Fac"], bump.inputs["Height"])
    l.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_woven_strap_material(name, col_lo, col_hi, stitch_col, r_lo=0.45, r_hi=0.62, is_leather=False):
    """Strap or ceremonial woven ribbon band with recessed twin edge stitching."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.45 if is_leather else 0.32

    tc = n.new("ShaderNodeTexCoord")
    su = n.new("ShaderNodeAttribute"); su.attribute_name = "strap_u"
    sv = n.new("ShaderNodeAttribute"); sv.attribute_name = "strap_v"
    st = n.new("ShaderNodeAttribute"); st.attribute_name = "strap_top"

    grain = n.new("ShaderNodeTexVoronoi") if is_leather else n.new("ShaderNodeTexWave")
    if is_leather:
        grain.inputs["Scale"].default_value = 120.0
    else:
        grain.inputs["Scale"].default_value = 95.0
        grain.inputs["Distortion"].default_value = 1.2
    l.new(tc.outputs["Object"], grain.inputs["Vector"])
    g_sock = grain.outputs["Distance"] if is_leather else grain.outputs["Fac"]

    ramp = n.new("ShaderNodeValToRGB")
    l.new(g_sock, ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*col_lo, 1.0)
    ramp.color_ramp.elements[1].color = (*col_hi, 1.0)

    # Twin stitch line at |strap_u| == 0.72
    abs_u = n.new("ShaderNodeMath"); abs_u.operation = "ABSOLUTE"
    l.new(su.outputs["Fac"], abs_u.inputs[0])
    d_trk = n.new("ShaderNodeMath"); d_trk.operation = "SUBTRACT"; d_trk.inputs[1].default_value = 0.72
    l.new(abs_u.outputs["Value"], d_trk.inputs[0])
    a_trk = n.new("ShaderNodeMath"); a_trk.operation = "ABSOLUTE"
    l.new(d_trk.outputs["Value"], a_trk.inputs[0])

    t_band = n.new("ShaderNodeMapRange"); t_band.interpolation_type = "SMOOTHSTEP"
    t_band.inputs["From Min"].default_value = 0.015; t_band.inputs["From Max"].default_value = 0.068
    t_band.inputs["To Min"].default_value = 1.0; t_band.inputs["To Max"].default_value = 0.0
    l.new(a_trk.outputs["Value"], t_band.inputs["Value"])

    v_f = n.new("ShaderNodeMath"); v_f.operation = "MULTIPLY"; v_f.inputs[1].default_value = 900.0
    l.new(sv.outputs["Fac"], v_f.inputs[0])
    v_c = n.new("ShaderNodeMath"); v_c.operation = "COSINE"
    l.new(v_f.outputs["Value"], v_c.inputs[0])
    dash = n.new("ShaderNodeMapRange"); dash.interpolation_type = "SMOOTHSTEP"
    dash.inputs["From Min"].default_value = 0.05; dash.inputs["From Max"].default_value = 0.40
    dash.inputs["To Min"].default_value = 0.0; dash.inputs["To Max"].default_value = 1.0
    l.new(v_c.outputs["Value"], dash.inputs["Value"])

    sm1 = n.new("ShaderNodeMath"); sm1.operation = "MULTIPLY"
    l.new(t_band.outputs["Result"], sm1.inputs[0]); l.new(dash.outputs["Result"], sm1.inputs[1])
    smask = n.new("ShaderNodeMath"); smask.operation = "MULTIPLY"
    l.new(sm1.outputs["Value"], smask.inputs[0]); l.new(st.outputs["Fac"], smask.inputs[1])

    col_mix = n.new("ShaderNodeMix"); col_mix.data_type = "RGBA"
    l.new(smask.outputs["Value"], col_mix.inputs["Factor"])
    l.new(ramp.outputs["Color"], col_mix.inputs["A"])
    col_mix.inputs["B"].default_value = (*stitch_col, 1.0)

    rmap = n.new("ShaderNodeMapRange")
    rmap.inputs["To Min"].default_value = r_lo; rmap.inputs["To Max"].default_value = r_hi
    l.new(g_sock, rmap.inputs["Value"])

    h_add = n.new("ShaderNodeMath"); h_add.operation = "MULTIPLY_ADD"; h_add.inputs[1].default_value = 0.80
    l.new(smask.outputs["Value"], h_add.inputs[0]); l.new(g_sock, h_add.inputs[2])
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.38; bump.inputs["Distance"].default_value = 0.0012
    l.new(h_add.outputs["Value"], bump.inputs["Height"])

    l.new(col_mix.outputs["Result"], bs.inputs["Base Color"])
    l.new(rmap.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_cloth_shader(
    name,
    weave_kind: str,
    col_dark, col_mid, col_light,
    r_lo, r_hi,
    accent_col=None,
    accent_metallic=0.0,
    accent_rough=0.34,
    bump_strength=0.45,
    spec_val=0.30,
):
    """Cloth-UV driven tactile weave shader supporting:
    'linen'       : coarse 1/1 basket weave + natural slub fibers + selvedge edge stripes
    'canvas'      : dense 2/2 diagonal waxed twill + double-hem border + wax patina
    'soft_leather': supple pebbled garment hide + matte suede underside + skived tooling border
    'wool'        : heavyweight herringbone chevron worsted wool + brushed nap + cream selvedge pinstripe
    'runesilk'    : lustrous fine silk slub + woven silver-violet arcane diamond jacquard trim
    'starweave'   : masterwork metallic-thread star-diamond tapestry brocade + imperial border
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Specular IOR Level"].default_value = spec_val

    cu = n.new("ShaderNodeAttribute"); cu.attribute_name = "cloth_u"
    cv = n.new("ShaderNodeAttribute"); cv.attribute_name = "cloth_v"
    cs = n.new("ShaderNodeAttribute"); cs.attribute_name = "cloth_side"
    cf = n.new("ShaderNodeAttribute"); cf.attribute_name = "cloth_flap"
    ew = n.new("ShaderNodeAttribute"); ew.attribute_name = "edge_wear"
    tc = n.new("ShaderNodeTexCoord")

    # Combine (cloth_u, cloth_v, 0) into a clean 2D cloth-space vector
    cloth_vec = n.new("ShaderNodeCombineXYZ")
    l.new(cu.outputs["Fac"], cloth_vec.inputs["X"])
    l.new(cv.outputs["Fac"], cloth_vec.inputs["Y"])

    # Macro organic tonal variation (prevents flat CGI surfaces)
    macro = n.new("ShaderNodeTexNoise")
    macro.inputs["Scale"].default_value = 9.0
    macro.inputs["Detail"].default_value = 6.0
    macro.inputs["Roughness"].default_value = 0.62
    l.new(cloth_vec.outputs["Vector"], macro.inputs["Vector"])

    # Base color ramp from macro variation
    base_ramp = n.new("ShaderNodeValToRGB")
    l.new(macro.outputs["Fac"], base_ramp.inputs["Fac"])
    base_ramp.color_ramp.elements[0].position = 0.22
    base_ramp.color_ramp.elements[0].color = (*col_dark, 1.0)
    em = base_ramp.color_ramp.elements.new(0.54)
    em.color = (*col_mid, 1.0)
    base_ramp.color_ramp.elements[2].position = 0.84
    base_ramp.color_ramp.elements[2].color = (*col_light, 1.0)

    def math_op(op, a, b=None, c=None):
        nd = n.new("ShaderNodeMath")
        nd.operation = op
        if isinstance(a, (int, float)):
            nd.inputs[0].default_value = float(a)
        else:
            l.new(a, nd.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                nd.inputs[1].default_value = float(b)
            else:
                l.new(b, nd.inputs[1])
        if c is not None:
            if isinstance(c, (int, float)):
                nd.inputs[2].default_value = float(c)
            else:
                l.new(c, nd.inputs[2])
        return nd.outputs["Value"]

    def map_r(src, f0, f1, t0, t1, smooth=True):
        nd = n.new("ShaderNodeMapRange")
        nd.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
        nd.inputs["From Min"].default_value = float(f0)
        nd.inputs["From Max"].default_value = float(f1)
        nd.inputs["To Min"].default_value = float(t0)
        nd.inputs["To Max"].default_value = float(t1)
        l.new(src, nd.inputs["Value"])
        return nd.outputs["Result"]

    pattern_mask = None
    weave_height = None
    weave_shade = None

    if weave_kind == "linen":
        # Fine realistic 1/1 over-under coarse flax basket weave + natural slub threads
        uf = math_op("MULTIPLY", cu.outputs["Fac"], 480.0)
        vf = math_op("MULTIPLY", cv.outputs["Fac"], 1520.0)
        warp = math_op("MULTIPLY_ADD", math_op("SINE", uf), 0.5, 0.5)
        weft = math_op("MULTIPLY_ADD", math_op("SINE", vf), 0.5, 0.5)
        # Checkerboard over-under modulation at half frequency
        ch = math_op("MULTIPLY", math_op("SINE", math_op("MULTIPLY", uf, 0.5)), math_op("SINE", math_op("MULTIPLY", vf, 0.5)))
        ch01 = map_r(ch, -1.0, 1.0, 0.0, 1.0)
        weave_h = math_op("ADD", math_op("MULTIPLY", warp, ch01), math_op("MULTIPLY", weft, math_op("SUBTRACT", 1.0, ch01)))
        # Natural flax slub threads along warp
        slub_vec = n.new("ShaderNodeVectorMath"); slub_vec.operation = "MULTIPLY"; slub_vec.inputs[1].default_value = (120.0, 14.0, 1.0)
        l.new(cloth_vec.outputs["Vector"], slub_vec.inputs[0])
        slub = n.new("ShaderNodeTexNoise"); slub.inputs["Scale"].default_value = 1.6; slub.inputs["Detail"].default_value = 5.0
        l.new(slub_vec.outputs[0], slub.inputs["Vector"])
        weave_height = math_op("ADD", math_op("MULTIPLY", weave_h, 0.72), math_op("MULTIPLY", slub.outputs["Fac"], 0.28))
        weave_shade = map_r(weave_height, 0.15, 0.88, 0.78, 1.12)
        # Authentic woven rust-ochre selvedge stripe near bolt ends (|cloth_u| ~= 0.435)
        au = math_op("ABSOLUTE", cu.outputs["Fac"])
        d_sel = math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.435))
        pattern_mask = map_r(d_sel, 0.008, 0.022, 1.0, 0.0)

    elif weave_kind == "canvas":
        # Heavy 2/2 diagonal military waxed twill weave
        diag = math_op("ADD", math_op("MULTIPLY", cu.outputs["Fac"], 420.0), math_op("MULTIPLY", cv.outputs["Fac"], 1350.0))
        twill = math_op("MULTIPLY_ADD", math_op("SINE", diag), 0.5, 0.5)
        cross = math_op("MULTIPLY_ADD", math_op("SINE", math_op("MULTIPLY", cv.outputs["Fac"], 1350.0)), 0.5, 0.5)
        weave_height = math_op("ADD", math_op("MULTIPLY", twill, 0.70), math_op("MULTIPLY", cross, 0.30))
        weave_shade = map_r(weave_height, 0.15, 0.88, 0.80, 1.10)
        # Crisp stitched dark-olive hem stripe along front apron edge (cloth_flap near 0.88)
        d_hem = math_op("ABSOLUTE", math_op("SUBTRACT", cf.outputs["Fac"], 0.86))
        pattern_mask = map_r(d_hem, 0.02, 0.06, 0.85, 0.0)

    elif weave_kind == "soft_leather":
        # Supple pebbled garment leather grain + finer micro-pores + matte velour suede underside
        grain = n.new("ShaderNodeTexVoronoi"); grain.feature = "F1"; grain.inputs["Scale"].default_value = 115.0
        l.new(tc.outputs["Object"], grain.inputs["Vector"])
        micro = n.new("ShaderNodeTexVoronoi"); micro.feature = "F1"; micro.inputs["Scale"].default_value = 250.0
        l.new(tc.outputs["Object"], micro.inputs["Vector"])
        crease = n.new("ShaderNodeTexNoise"); crease.inputs["Scale"].default_value = 34.0; crease.inputs["Detail"].default_value = 7.0; crease.inputs["Distortion"].default_value = 0.7
        l.new(tc.outputs["Object"], crease.inputs["Vector"])
        g_mix = math_op("ADD", math_op("MULTIPLY", grain.outputs["Distance"], 0.65), math_op("MULTIPLY", micro.outputs["Distance"], 0.35))
        weave_height = math_op("ADD", math_op("MULTIPLY", g_mix, 0.70), math_op("MULTIPLY", crease.outputs["Fac"], 0.30))
        weave_shade = map_r(grain.outputs["Distance"], 0.05, 0.75, 0.82, 1.08)
        # Subtle burnished skived edge tooling stripe near apron front edge
        d_tool = math_op("ABSOLUTE", math_op("SUBTRACT", cf.outputs["Fac"], 0.85))
        pattern_mask = map_r(d_tool, 0.015, 0.055, 0.70, 0.0)

    elif weave_kind == "wool":
        # Authentic herringbone chevron worsted wool twill!
        band_phase = math_op("SINE", math_op("MULTIPLY", cu.outputs["Fac"], 90.0))
        sign_dir = map_r(band_phase, -0.08, 0.08, -1.0, 1.0)
        u_term = math_op("MULTIPLY", math_op("MULTIPLY", cu.outputs["Fac"], 480.0), sign_dir)
        v_term = math_op("MULTIPLY", cv.outputs["Fac"], 1350.0)
        herring = math_op("MULTIPLY_ADD", math_op("SINE", math_op("ADD", u_term, v_term)), 0.5, 0.5)
        nap = n.new("ShaderNodeTexNoise"); nap.inputs["Scale"].default_value = 260.0; nap.inputs["Detail"].default_value = 6.0
        l.new(tc.outputs["Object"], nap.inputs["Vector"])
        weave_height = math_op("ADD", math_op("MULTIPLY", herring, 0.62), math_op("MULTIPLY", nap.outputs["Fac"], 0.38))
        weave_shade = map_r(herring, 0.12, 0.88, 0.82, 1.12)
        # Woven tailor's cream-gold selvedge pinstripe near ends (|cloth_u| == 0.445)
        au = math_op("ABSOLUTE", cu.outputs["Fac"])
        d_pin = math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.445))
        pattern_mask = map_r(d_pin, 0.005, 0.014, 1.0, 0.0)

    elif weave_kind == "runesilk":
        # Lustrous fine silk satin slub + woven silver-violet arcane diamond-lattice jacquard trim!
        s_vec = n.new("ShaderNodeVectorMath"); s_vec.operation = "MULTIPLY"; s_vec.inputs[1].default_value = (180.0, 32.0, 1.0)
        l.new(cloth_vec.outputs["Vector"], s_vec.inputs[0])
        slub = n.new("ShaderNodeTexNoise"); slub.inputs["Scale"].default_value = 2.4; slub.inputs["Detail"].default_value = 6.0
        l.new(s_vec.outputs[0], slub.inputs["Vector"])

        # Geometric arcane diamond lattice repeating cleanly across the silk
        d1 = math_op("ABSOLUTE", math_op("SINE", math_op("ADD", math_op("MULTIPLY", cu.outputs["Fac"], 58.0), math_op("MULTIPLY", cv.outputs["Fac"], 175.0))))
        d2 = math_op("ABSOLUTE", math_op("SINE", math_op("SUBTRACT", math_op("MULTIPLY", cu.outputs["Fac"], 58.0), math_op("MULTIPLY", cv.outputs["Fac"], 175.0))))
        lattice_line = math_op("MAXIMUM", map_r(d1, 0.06, 0.16, 1.0, 0.0), map_r(d2, 0.06, 0.16, 1.0, 0.0))
        # Concentrate ornate jacquard into twin wide woven borders near ends & front apron hem, plus faint all-over damask
        au = math_op("ABSOLUTE", cu.outputs["Fac"])
        end_band = map_r(math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.36)), 0.035, 0.065, 1.0, 0.0)
        flap_band = map_r(math_op("ABSOLUTE", math_op("SUBTRACT", cf.outputs["Fac"], 0.72)), 0.12, 0.22, 1.0, 0.0)
        border_zone = math_op("MAXIMUM", end_band, flap_band)
        border_rails = math_op("MAXIMUM",
                               map_r(math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.30)), 0.005, 0.013, 1.0, 0.0),
                               map_r(math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.42)), 0.005, 0.013, 1.0, 0.0))
        jacquard = math_op("MAXIMUM",
                           math_op("MULTIPLY", lattice_line, map_r(border_zone, 0.0, 1.0, 0.24, 1.0)),
                           border_rails)
        pattern_mask = map_r(jacquard, 0.10, 0.92, 0.0, 1.0)
        weave_height = math_op("ADD", math_op("MULTIPLY", slub.outputs["Fac"], 0.48), math_op("MULTIPLY", pattern_mask, 0.52))
        weave_shade = map_r(slub.outputs["Fac"], 0.20, 0.82, 0.88, 1.10)

    else:  # starweave
        # Masterwork imperial silver-steel brocade with woven 8-point star & diamond metallic threads!
        u_sc = math_op("MULTIPLY", cu.outputs["Fac"], 52.0)
        v_sc = math_op("MULTIPLY", cv.outputs["Fac"], 162.0)
        dia1 = math_op("ABSOLUTE", math_op("SINE", math_op("ADD", u_sc, v_sc)))
        dia2 = math_op("ABSOLUTE", math_op("SINE", math_op("SUBTRACT", u_sc, v_sc)))
        grid_u = math_op("ABSOLUTE", math_op("SINE", u_sc))
        grid_v = math_op("ABSOLUTE", math_op("SINE", v_sc))
        # Star-cross intersections + crisp diamond trellis
        diamond = math_op("MAXIMUM", map_r(dia1, 0.05, 0.15, 0.82, 0.0), map_r(dia2, 0.05, 0.15, 0.82, 0.0))
        star_burst = math_op("MULTIPLY", map_r(grid_u, 0.04, 0.22, 1.0, 0.0), map_r(grid_v, 0.04, 0.22, 1.0, 0.0))
        au = math_op("ABSOLUTE", cu.outputs["Fac"])
        hem_rails = math_op("MAXIMUM",
                            map_r(math_op("ABSOLUTE", math_op("SUBTRACT", au, 0.41)), 0.006, 0.015, 1.0, 0.0),
                            map_r(math_op("ABSOLUTE", math_op("SUBTRACT", cf.outputs["Fac"], 0.84)), 0.022, 0.055, 1.0, 0.0))
        brocade = math_op("MAXIMUM", math_op("MAXIMUM", diamond, star_burst), hem_rails)
        pattern_mask = map_r(brocade, 0.08, 0.88, 0.0, 1.0)
        fine_w = math_op("MULTIPLY_ADD", math_op("SINE", math_op("ADD", math_op("MULTIPLY", cu.outputs["Fac"], 520.0), math_op("MULTIPLY", cv.outputs["Fac"], 1600.0))), 0.5, 0.5)
        weave_height = math_op("ADD", math_op("MULTIPLY", fine_w, 0.42), math_op("MULTIPLY", pattern_mask, 0.58))
        weave_shade = map_r(fine_w, 0.15, 0.85, 0.86, 1.08)

    # Apply micro-weave shading to base albedo
    w_mul = n.new("ShaderNodeMix"); w_mul.data_type = "RGBA"; w_mul.blend_type = "MULTIPLY"; w_mul.inputs["Factor"].default_value = 0.65
    l.new(base_ramp.outputs["Color"], w_mul.inputs["A"])
    l.new(weave_shade, w_mul.inputs["B"])
    col_cur = w_mul.outputs["Result"]

    # Slight underside suede/backing tonal shift on inner faces (cloth_side == 0)
    if weave_kind == "soft_leather":
        suede_mix = n.new("ShaderNodeMix"); suede_mix.data_type = "RGBA"
        l.new(cs.outputs["Fac"], suede_mix.inputs["Factor"])
        suede_mix.inputs["A"].default_value = (col_mid[0] * 0.86, col_mid[1] * 0.82, col_mid[2] * 0.78, 1.0)
        l.new(col_cur, suede_mix.inputs["B"])
        col_cur = suede_mix.outputs["Result"]

    # Overlay woven accent / selvedge / jacquard / starweave metallic thread color
    if accent_col is not None and pattern_mask is not None:
        p_mix = n.new("ShaderNodeMix"); p_mix.data_type = "RGBA"
        l.new(pattern_mask, p_mix.inputs["Factor"])
        l.new(col_cur, p_mix.inputs["A"])
        p_mix.inputs["B"].default_value = (*accent_col, 1.0)
        col_cur = p_mix.outputs["Result"]

    # Slightly darker cut edges along spiral ends for natural layer separation
    e_mul = n.new("ShaderNodeMix"); e_mul.data_type = "RGBA"; e_mul.blend_type = "MULTIPLY"
    l.new(ew.outputs["Fac"], e_mul.inputs["Factor"])
    l.new(col_cur, e_mul.inputs["A"])
    e_mul.inputs["B"].default_value = (0.62, 0.58, 0.54, 1.0)
    col_cur = e_mul.outputs["Result"]

    # Roughness with subtle macro + weave crest contrast
    r_base = map_r(macro.outputs["Fac"], 0.15, 0.85, r_lo, r_hi)
    if weave_kind == "soft_leather":
        r_suede = n.new("ShaderNodeMix"); r_suede.data_type = "FLOAT"
        l.new(cs.outputs["Fac"], r_suede.inputs["Factor"])
        r_suede.inputs["A"].default_value = 0.82
        l.new(r_base, r_suede.inputs["B"])
        r_cur = r_suede.outputs["Result"]
    else:
        r_cur = r_base

    if accent_col is not None and pattern_mask is not None:
        r_pat = n.new("ShaderNodeMix"); r_pat.data_type = "FLOAT"
        l.new(pattern_mask, r_pat.inputs["Factor"])
        l.new(r_cur, r_pat.inputs["A"])
        r_pat.inputs["B"].default_value = float(accent_rough)
        r_cur = r_pat.outputs["Result"]

    # Selective metallic-thread weave (Runesilk subtle silver thread, Starweave bright platinum-silver brocade!)
    if accent_metallic > 0.001 and pattern_mask is not None:
        met_sock = math_op("MULTIPLY", pattern_mask, float(accent_metallic))
        l.new(met_sock, bs.inputs["Metallic"])
    else:
        bs.inputs["Metallic"].default_value = 0.0

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = float(bump_strength)
    bump.inputs["Distance"].default_value = 0.0014
    l.new(weave_height, bump.inputs["Height"])

    l.new(col_cur, bs.inputs["Base Color"])
    l.new(r_cur, bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


# ---------------------------------------------------------------------------
# 6 Distinct Tailoring Fabric Bolt Builders (~26-30 cm real physical scale)
# ---------------------------------------------------------------------------

def build_linen():
    """1. 粗亚麻布: Rustic hand-rolled coarse flax linen bolt on raw pine wooden dowel + tight triple hemp twine & knot."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricLinen", "linen",
        col_dark=(0.21, 0.165, 0.112), col_mid=(0.35, 0.285, 0.198), col_light=(0.46, 0.385, 0.275),
        r_lo=0.78, r_hi=0.92,
        accent_col=(0.20, 0.105, 0.068), accent_metallic=0.0, accent_rough=0.84,
        bump_strength=0.46, spec_val=0.20,
    )
    mat_pine = make_wood_material("Mat_RawPine", (0.18, 0.115, 0.060), (0.38, 0.265, 0.145), 0.58, 0.74)
    mat_hemp = make_rope_material("Mat_HempCord", (0.20, 0.155, 0.090), (0.42, 0.335, 0.200))

    # turns=2.96 exits cleanly at lower-front equator so hemp twine wraps snugly over upper roll with zero overlap!
    core = build_fabric_roll_core(
        "LinenCore", length=0.255, r_inner=0.015, r_outer=0.048, turns=2.96, thickness=0.0038,
        mat=mat_cloth, flap_len=0.064, wave_amp=0.0028, cinch_xs=[0.0], cinch_depth=0.040,
        flap_ripple_amp=0.0030, flap_taper=0.03,
    )
    dowel = create_turned_rod("LinenDowel", [
        (-0.148, 0.011), (-0.143, 0.0138), (-0.132, 0.0138),
        ( 0.132, 0.0138), ( 0.143, 0.0138), ( 0.148, 0.011),
    ], segs=24, mat=mat_pine, prio=2)

    parts = [core, dowel]
    # Tight triple-wrapped twisted hemp cord hugging cinched waist (r_cinched = 0.048*0.96 + 0.0019 = 0.0480 -> cord center 0.0492)
    r_cord = 0.0490
    for k, xo in enumerate((-0.0072, 0.0, 0.0072)):
        pts = [(xo + 0.0012 * math.sin(2.0 * math.pi * s / 36.0),
                r_cord * math.cos(2.0 * math.pi * s / 36.0),
                r_cord * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
        parts.append(create_tube_along_points(f"HempWrap_{k}", pts, 0.0030, segs=8, closed=True, mat=mat_hemp, twist_grooves=3))

    # Visible front-upper hemp knot + twin trailing cord tails resting naturally on upper roll & front drape!
    ang_k = math.radians(40)
    ky, kz = (r_cord + 0.0022) * math.cos(ang_k), (r_cord + 0.0022) * math.sin(ang_k)
    parts.append(create_rivet("HempKnot", (0.0, ky, kz), 0.0068, mat_hemp))
    t1 = [(0.0, ky, kz), (0.014, ky + 0.008, kz - 0.008), (0.025, ky + 0.016, kz - 0.024), (0.032, ky + 0.022, kz - 0.038)]
    t2 = [(0.0, ky, kz), (-0.014, ky + 0.007, kz - 0.009), (-0.024, ky + 0.015, kz - 0.024), (-0.030, ky + 0.020, kz - 0.037)]
    parts.append(create_tube_along_points("HempTail1", t1, 0.0028, segs=7, closed=False, mat=mat_hemp, twist_grooves=3))
    parts.append(create_tube_along_points("HempTail2", t2, 0.0028, segs=7, closed=False, mat=mat_hemp, twist_grooves=3))
    return join_objects(parts, "SM_TailorFabric_Linen")


def build_canvas():
    """2. 加密帆布: Tight waxed olive 2/2 twill canvas bolt + dark hardwood core + snug twin webbing straps & blackened-iron buckles."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricCanvas", "canvas",
        col_dark=(0.088, 0.120, 0.075), col_mid=(0.165, 0.215, 0.135), col_light=(0.245, 0.305, 0.200),
        r_lo=0.56, r_hi=0.78,
        accent_col=(0.065, 0.085, 0.052), accent_metallic=0.0, accent_rough=0.68,
        bump_strength=0.46, spec_val=0.30,
    )
    mat_core = make_wood_material("Mat_OiledAsh", (0.075, 0.050, 0.030), (0.16, 0.11, 0.068), 0.50, 0.66)
    mat_strap = make_woven_strap_material(
        "Mat_CanvasStrap", (0.044, 0.033, 0.020), (0.088, 0.068, 0.044),
        stitch_col=(0.40, 0.36, 0.26), r_lo=0.64, r_hi=0.78, is_leather=False,
    )
    mat_iron = make_metal_material("Mat_BlackIron", (0.16, 0.17, 0.19), metallic=0.89, rough_lo=0.28, rough_hi=0.42)
    mat_brass = make_metal_material("Mat_CanvasRivetBrass", (0.64, 0.46, 0.18), metallic=0.92, rough_lo=0.24, rough_hi=0.36)

    core = build_fabric_roll_core(
        "CanvasCore", length=0.265, r_inner=0.015, r_outer=0.050, turns=2.96, thickness=0.0040,
        mat=mat_cloth, flap_len=0.064, wave_amp=0.0012, cinch_xs=[-0.064, 0.064], cinch_depth=0.032,
        flap_ripple_amp=0.0018, flap_taper=0.0,
    )
    dowel = create_turned_rod("CanvasTube", [
        (-0.144, 0.0125), (-0.140, 0.0145), (0.140, 0.0145), (0.144, 0.0125),
    ], segs=24, mat=mat_core, prio=2)

    parts = [core, dowel]
    # Tight hugging strap radius: r_outer*(1-cinch) + half_cloth + half_strap = 0.050*0.968 + 0.002 + 0.0016 = 0.0512
    r_strap = 0.0510
    for idx, xo in enumerate((-0.064, 0.064)):
        pts = [(xo, r_strap * math.cos(2.0 * math.pi * s / 36.0), r_strap * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
        parts.append(create_strap_ribbon(f"CanvasStrap_{idx}", pts, width=0.021, thickness=0.0040, mat=mat_strap, closed=True))
        ang_b = math.radians(44)
        parts.append(create_buckle(f"CanvasBuckle_{idx}", (xo, (r_strap + 0.0022) * math.cos(ang_b), (r_strap + 0.0022) * math.sin(ang_b)), (-ang_b, 0.0, 0.0), (0.026, 0.022, 0.0062), mat_iron))
        for deg in (16, 72):
            ar = math.radians(deg)
            parts.append(create_rivet(f"CanvasRivet_{idx}_{deg}", (xo, (r_strap + 0.0024) * math.cos(ar), (r_strap + 0.0024) * math.sin(ar)), 0.0036, mat_brass))
    return join_objects(parts, "SM_TailorFabric_Canvas")


def build_soft_leather():
    """3. 熟制柔革: Supple vegetable-tanned cognac garment leather scroll + snug stitched saddle strap & antique brass buckle."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricLeather", "soft_leather",
        col_dark=(0.130, 0.054, 0.022), col_mid=(0.255, 0.112, 0.046), col_light=(0.375, 0.185, 0.082),
        r_lo=0.38, r_hi=0.56,
        accent_col=(0.105, 0.045, 0.018), accent_metallic=0.0, accent_rough=0.46,
        bump_strength=0.38, spec_val=0.46,
    )
    mat_strap = make_woven_strap_material(
        "Mat_LeatherBelt", (0.038, 0.016, 0.008), (0.086, 0.040, 0.019),
        stitch_col=(0.60, 0.48, 0.30), r_lo=0.34, r_hi=0.48, is_leather=True,
    )
    mat_brass = make_metal_material("Mat_AgedBrass", (0.76, 0.56, 0.22), metallic=0.93, rough_lo=0.20, rough_hi=0.32)

    core = build_fabric_roll_core(
        "SoftLeatherCore", length=0.268, r_inner=0.014, r_outer=0.052, turns=2.95, thickness=0.0048,
        mat=mat_cloth, flap_len=0.068, wave_amp=0.0020, cinch_xs=[-0.074, 0.0, 0.074], cinch_depth=0.032,
        flap_ripple_amp=0.0028, flap_taper=0.06,
    )
    parts = [core]
    r_mid = 0.0532
    ang_b = math.radians(44)
    pts_mid = [(0.0, r_mid * math.cos(2.0 * math.pi * s / 36.0), r_mid * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
    parts.append(create_strap_ribbon("LeatherMainBelt", pts_mid, width=0.028, thickness=0.0046, mat=mat_strap, closed=True))
    parts.append(create_buckle("LeatherMainBuckle", (0.0, (r_mid + 0.0024) * math.cos(ang_b), (r_mid + 0.0024) * math.sin(ang_b)), (-ang_b, 0.0, 0.0), (0.034, 0.026, 0.0072), mat_brass))
    for deg in (14, 74, -18):
        ar = math.radians(deg)
        parts.append(create_rivet(f"LeatherMainRivet_{deg}", (0.0, (r_mid + 0.0026) * math.cos(ar), (r_mid + 0.0026) * math.sin(ar)), 0.0038, mat_brass))
    r_side = 0.0528
    for idx, xo in enumerate((-0.074, 0.074)):
        pts_s = [(xo, r_side * math.cos(2.0 * math.pi * s / 32.0), r_side * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
        parts.append(create_strap_ribbon(f"LeatherKeepStrap_{idx}", pts_s, width=0.013, thickness=0.0036, mat=mat_strap, closed=True))
        parts.append(create_rivet(f"LeatherKeepRivet_{idx}", (xo, (r_side + 0.0020) * math.cos(ang_b), (r_side + 0.0020) * math.sin(ang_b)), 0.0040, mat_brass))
    return join_objects(parts, "SM_TailorFabric_Leather")


def build_wool():
    """4. 精纺呢绒: Flat-folded deep midnight-indigo herringbone worsted wool drapery bolt on beveled walnut board + snug ribbon & brass tailor's seal."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricWool", "wool",
        col_dark=(0.028, 0.048, 0.110), col_mid=(0.058, 0.098, 0.215), col_light=(0.105, 0.162, 0.315),
        r_lo=0.80, r_hi=0.94,
        accent_col=(0.50, 0.43, 0.29), accent_metallic=0.0, accent_rough=0.76,
        bump_strength=0.46, spec_val=0.20,
    )
    mat_walnut = make_wood_material("Mat_WalnutBoard", (0.075, 0.038, 0.018), (0.18, 0.105, 0.054), 0.38, 0.54)
    mat_ribbon = make_woven_strap_material(
        "Mat_WoolRibbon", (0.40, 0.34, 0.25), (0.54, 0.48, 0.36),
        stitch_col=(0.07, 0.12, 0.25), r_lo=0.66, r_hi=0.80, is_leather=False,
    )
    mat_brass = make_metal_material("Mat_WoolBrass", (0.78, 0.58, 0.24), metallic=0.93, rough_lo=0.20, rough_hi=0.32)
    mat_wax = bpy.data.materials.new("Mat_TailorSealWax")
    mat_wax.use_nodes = True
    bs_w = next(nd for nd in mat_wax.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    bs_w.inputs["Base Color"].default_value = (0.30, 0.028, 0.028, 1.0)
    bs_w.inputs["Roughness"].default_value = 0.30

    # Exact integer layers=3.0 so front apron emerges cleanly from front equator (+Y, z=0) with ZERO top crease!
    core = build_flat_folded_drapery_bolt(
        "WoolFoldCore", length=0.262, board_w=0.072, board_h=0.012, layers=3.0, thickness=0.0052, mat=mat_cloth,
    )
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 0.292
        v.co.y *= 0.074
        v.co.z *= 0.011
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0024, segments=2, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_board = bpy.data.meshes.new("WalnutTailorBoard")
    bm.to_mesh(m_board)
    bm.free()
    ob_board = bpy.data.objects.new("WalnutTailorBoard", m_board)
    bpy.context.scene.collection.objects.link(ob_board)
    set_obj_mat(ob_board, mat_walnut)
    smooth_mesh(ob_board)
    tag_uv_priority(ob_board, 2)

    # Snug tailor's belly band hugging exact outer folded wool envelope (r_top ~= 0.0086 + 3.0*0.00598 + 0.0026 = 0.0291)
    pts_band = []
    for s in range(40):
        ang = 2.0 * math.pi * s / 40.0
        ca, sa = math.cos(ang), math.sin(ang)
        by = 0.0365 * math.copysign(abs(ca) ** 0.42, ca) + 0.0168 * ca
        bz = 0.0295 * math.copysign(abs(sa) ** 0.72, sa)
        pts_band.append((0.0, by, bz))
    band = create_strap_ribbon("WoolBellyBand", pts_band, width=0.038, thickness=0.0036, mat=mat_ribbon, closed=True)

    # Brass rim + crimson guild wax seal resting squarely on top-front face (negative X rotation faces +Y/+Z!)
    seal_rim = create_medallion("WoolSealBrassRim", (0.0, 0.016, 0.0315), (-math.radians(14), 0.0, 0.0), 0.0145, 0.0040, 20, mat_brass, raised_rim=True)
    seal_wax = create_medallion("WoolSealWaxCore",  (0.0, 0.0165, 0.0332), (-math.radians(14), 0.0, 0.0), 0.0108, 0.0032, 18, mat_wax, raised_rim=False)
    pin_pts = [(-0.028, 0.028, 0.0310), (0.028, 0.005, 0.0335)]
    pin_shaft = create_tube_along_points("TailorPinShaft", pin_pts, 0.0014, segs=8, closed=False, mat=mat_brass, prio=2)
    pin_head = create_rivet("TailorPinHead", (-0.029, 0.029, 0.0310), 0.0042, mat_brass)
    return join_objects([core, ob_board, band, seal_rim, seal_wax, pin_shaft, pin_head], "SM_TailorFabric_Wool")


def build_runesilk():
    """5. 符纹秘丝: Rich royal-plum amethyst silk bolt on turned dark-ebony scroll rod + jacquard trim & outward-facing arcane diamond clasp."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricRunesilk", "runesilk",
        col_dark=(0.072, 0.024, 0.118), col_mid=(0.155, 0.058, 0.235), col_light=(0.245, 0.108, 0.345),
        r_lo=0.34, r_hi=0.52,
        accent_col=(0.62, 0.58, 0.76), accent_metallic=0.48, accent_rough=0.28,
        bump_strength=0.36, spec_val=0.48,
    )
    mat_ebony = make_wood_material("Mat_LacqueredEbony", (0.018, 0.014, 0.024), (0.052, 0.042, 0.068), 0.26, 0.38)
    mat_silver = make_metal_material("Mat_ArcaneSilver", (0.76, 0.79, 0.86), metallic=0.95, rough_lo=0.16, rough_hi=0.28)
    mat_band = make_woven_strap_material(
        "Mat_RunesilkBand", (0.052, 0.018, 0.088), (0.105, 0.040, 0.165),
        stitch_col=(0.74, 0.72, 0.88), r_lo=0.36, r_hi=0.50, is_leather=False,
    )
    mat_gem = bpy.data.materials.new("Mat_ArcaneCabochon")
    mat_gem.use_nodes = True
    bs_g = next(nd for nd in mat_gem.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    bs_g.inputs["Base Color"].default_value = (0.30, 0.12, 0.60, 1.0)
    bs_g.inputs["Roughness"].default_value = 0.08
    bs_g.inputs["Specular IOR Level"].default_value = 0.88

    # turns=2.96 exits cleanly from front-lower equator -> front apron drapes below the belly band with ZERO clasp clipping!
    core = build_fabric_roll_core(
        "RunesilkCore", length=0.252, r_inner=0.014, r_outer=0.049, turns=2.96, thickness=0.0036,
        mat=mat_cloth, flap_len=0.066, wave_amp=0.0010, cinch_xs=[0.0], cinch_depth=0.030,
        flap_ripple_amp=0.0024, flap_taper=0.04,
    )
    rod = create_turned_rod("RunesilkEbonyRod", [
        (-0.162, 0.004), (-0.156, 0.0145), (-0.146, 0.0185), (-0.136, 0.013), (-0.128, 0.0155),
        ( 0.128, 0.0155), ( 0.136, 0.013), ( 0.146, 0.0185), ( 0.156, 0.0145), ( 0.162, 0.004),
    ], segs=28, mat=mat_ebony, prio=2)

    parts = [core, rod]
    for sx in (-1.0, 1.0):
        ring_ob = create_turned_rod(f"RunesilkCollar_{sx:+.0f}", [
            (sx * 0.132, 0.0158), (sx * 0.136, 0.0172), (sx * 0.140, 0.0158),
        ] if sx > 0 else [
            (-0.140, 0.0158), (-0.136, 0.0172), (-0.132, 0.0158),
        ], segs=26, mat=mat_silver, prio=2)
        parts.append(ring_ob)

    # Tight hugging silk belly band + twin silver braided piping cords
    r_band = 0.0502
    pts_band = [(0.0, r_band * math.cos(2.0 * math.pi * s / 36.0), r_band * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
    parts.append(create_strap_ribbon("RunesilkBand", pts_band, width=0.030, thickness=0.0038, mat=mat_band, closed=True))
    for dx in (-0.016, 0.016):
        pts_p = [(dx, (r_band + 0.0008) * math.cos(2.0 * math.pi * s / 32.0), (r_band + 0.0008) * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
        parts.append(create_tube_along_points(f"RunesilkPiping_{dx:+.3f}", pts_p, 0.0018, segs=8, closed=True, mat=mat_silver, twist_grooves=3, prio=2))

    # Outward-facing (-46 deg around X -> local +Z points directly toward front-top viewer!) diamond arcane clasp + amethyst cabochon!
    ang_c = math.radians(46)
    rc = r_band + 0.0030
    cy, cz = rc * math.cos(ang_c), rc * math.sin(ang_c)
    ny, nz = math.cos(ang_c), math.sin(ang_c)
    parts.append(create_medallion("RunesilkClaspOuter", (0.0, cy, cz), (-ang_c, 0.0, math.radians(45)), 0.021, 0.0052, 4, mat_silver, raised_rim=True))
    parts.append(create_medallion("RunesilkClaspInner", (0.0, cy + ny * 0.0022, cz + nz * 0.0022), (-ang_c, 0.0, 0.0), 0.0135, 0.0044, 8, mat_silver, raised_rim=True))
    parts.append(create_rivet("RunesilkGem", (0.0, cy + ny * 0.0038, cz + nz * 0.0038), 0.0072, mat_gem))
    return join_objects(parts, "SM_TailorFabric_Runesilk")


def build_starweave():
    """6. 星银织锦: Imperial cool-silver metallic-thread brocade on ebony-platinum/gold finials + snug bullion bands & outward-facing 8-point star-crest clasp."""
    mat_cloth = make_cloth_shader(
        "Mat_FabricStarweave", "starweave",
        col_dark=(0.15, 0.19, 0.26), col_mid=(0.26, 0.32, 0.41), col_light=(0.39, 0.46, 0.56),
        r_lo=0.58, r_hi=0.76,
        accent_col=(0.82, 0.85, 0.92), accent_metallic=0.66, accent_rough=0.26,
        bump_strength=0.42, spec_val=0.50,
    )
    mat_ebony = make_wood_material("Mat_StarEbony", (0.018, 0.020, 0.028), (0.048, 0.055, 0.075), 0.26, 0.38)
    mat_plat = make_metal_material("Mat_StarPlatinum", (0.84, 0.88, 0.94), metallic=0.96, rough_lo=0.14, rough_hi=0.24)
    mat_gold = make_metal_material("Mat_StarGold", (0.90, 0.74, 0.32), metallic=0.95, rough_lo=0.16, rough_hi=0.26)
    mat_band = make_woven_strap_material(
        "Mat_StarBand", (0.052, 0.070, 0.118), (0.105, 0.135, 0.210),
        stitch_col=(0.88, 0.76, 0.40), r_lo=0.40, r_hi=0.56, is_leather=False,
    )

    core = build_fabric_roll_core(
        "StarweaveCore", length=0.258, r_inner=0.015, r_outer=0.052, turns=2.96, thickness=0.0038,
        mat=mat_cloth, flap_len=0.068, wave_amp=0.0008, cinch_xs=[-0.064, 0.0, 0.064], cinch_depth=0.028,
        flap_ripple_amp=0.0020, flap_taper=0.02,
    )
    rod = create_turned_rod("StarweaveEbonyRod", [
        (-0.146, 0.0145), (-0.132, 0.0155), (0.132, 0.0155), (0.146, 0.0145),
    ], segs=26, mat=mat_ebony, prio=2)

    parts = [core, rod]
    for sx in (-1.0, 1.0):
        p_plat = [
            (sx * 0.134, 0.0165), (sx * 0.140, 0.0205), (sx * 0.150, 0.0180),
            (sx * 0.160, 0.0215), (sx * 0.168, 0.0120), (sx * 0.172, 0.0035),
        ]
        if sx < 0:
            p_plat.reverse()
        parts.append(create_turned_rod(f"StarFinialPlat_{sx:+.0f}", p_plat, segs=28, mat=mat_plat, prio=2))
        p_gold = [(sx * 0.147, 0.0192), (sx * 0.150, 0.0212), (sx * 0.153, 0.0192)]
        if sx < 0:
            p_gold.reverse()
        parts.append(create_turned_rod(f"StarFinialGold_{sx:+.0f}", p_gold, segs=28, mat=mat_gold, prio=2))

    # Tight hugging ceremonial bands + twin gold bullion cords + outward-facing platinum clasps
    r_band = 0.0532
    ang_c = math.radians(46)
    ny, nz = math.cos(ang_c), math.sin(ang_c)
    for idx, xo in enumerate((-0.064, 0.064)):
        pts = [(xo, r_band * math.cos(2.0 * math.pi * s / 36.0), r_band * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
        parts.append(create_strap_ribbon(f"StarBand_{idx}", pts, width=0.022, thickness=0.0042, mat=mat_band, closed=True))
        for dx in (-0.012, 0.012):
            pts_p = [(xo + dx, (r_band + 0.0008) * math.cos(2.0 * math.pi * s / 32.0), (r_band + 0.0008) * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
            parts.append(create_tube_along_points(f"StarBullion_{idx}_{dx:+.3f}", pts_p, 0.0016, segs=7, closed=True, mat=mat_gold, twist_grooves=3, prio=2))
        parts.append(create_buckle(f"StarClaspSide_{idx}", (xo, (r_band + 0.0024) * ny, (r_band + 0.0024) * nz), (-ang_c, 0.0, 0.0), (0.026, 0.021, 0.0068), mat_plat))

    # Central sculpted octagonal platinum + 8-point gold star-crest clasp facing cleanly outward!
    pts_c = [(0.0, (r_band + 0.0004) * math.cos(2.0 * math.pi * s / 36.0), (r_band + 0.0004) * math.sin(2.0 * math.pi * s / 36.0)) for s in range(36)]
    parts.append(create_strap_ribbon("StarCenterBand", pts_c, width=0.018, thickness=0.0040, mat=mat_band, closed=True))
    rc = r_band + 0.0032
    cy, cz = rc * ny, rc * nz
    parts.append(create_medallion("StarCrestBase", (0.0, cy, cz), (-ang_c, 0.0, 0.0), 0.023, 0.0056, 8, mat_plat, raised_rim=True))
    parts.append(create_medallion("StarCrestGold", (0.0, cy + ny * 0.0024, cz + nz * 0.0024), (-ang_c, 0.0, 0.0), 0.017, 0.0048, 16, mat_gold, raised_rim=False, star_points=8))
    parts.append(create_rivet("StarCrestCore", (0.0, cy + ny * 0.0042, cz + nz * 0.0042), 0.0054, mat_plat))
    return join_objects(parts, "SM_TailorFabric_Starweave")


# ---------------------------------------------------------------------------
# Linear-Light PBR Albedo Calibration (prop-color-contrast-standard.md)
# ---------------------------------------------------------------------------

def calibrate_fpsgame_pbr_albedo(bc_srgb: np.ndarray, orm_lin: np.ndarray, lin_sat=0.84, luma_scale=0.86, v_cap=0.82, v_floor=0.055):
    """Apply prop-color-contrast-standard.md physical linear-light calibration to non-metallic pixels,
    preserving physical F0 reflectance on metals (metallic >= 0.5)."""
    rgb = np.clip(bc_srgb[:, :, :3].astype(np.float32), 0.0, 1.0)
    met = np.clip(orm_lin[:, :, 2].astype(np.float32), 0.0, 1.0)

    # Convert sRGB -> linear light (approx 2.2 per standard)
    lin = np.power(rgb, 2.2)
    L = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
    L3 = L[:, :, None]

    # Gentle linear desaturation & realistic albedo compression (zero pink/grey sRGB HSV artifacts)
    lin_desat = np.clip(L3 + (lin - L3) * float(lin_sat), 0.0, 1.0)
    lin_cal = np.clip(lin_desat * float(luma_scale), 0.0, 1.0)
    srgb_cal = np.power(lin_cal, 1.0 / 2.2)

    # Soft shoulder compression on high V and warm dark-floor guard
    vmax = np.max(srgb_cal, axis=2, keepdims=True)
    # Soft rolloff above 0.76 -> asymptotic cap at v_cap
    over = np.maximum(vmax - 0.74, 0.0)
    soft_v = np.where(vmax > 0.74, 0.74 + (v_cap - 0.74) * (1.0 - np.exp(-over / max(v_cap - 0.74, 0.05))), vmax)
    scale_hi = np.where(vmax > 1e-5, soft_v / np.maximum(vmax, 1e-5), 1.0)
    srgb_cal = np.clip(srgb_cal * scale_hi, v_floor, v_cap)

    # Blend: dielectric pixels (met < 0.35) get full calibration; metallic pixels keep physical F0 albedo
    w_dielectric = np.clip((0.65 - met) / 0.35, 0.0, 1.0)[:, :, None]
    out_rgb = rgb * (1.0 - w_dielectric) + srgb_cal * w_dielectric

    out = bc_srgb.copy()
    out[:, :, :3] = np.clip(out_rgb, 0.0, 1.0)
    out[:, :, 3] = 1.0

    # Compute automated quantitative gates over dielectric cloth/wood/leather pixels
    d_mask = met < 0.35
    if np.any(d_mask):
        d_srgb = out[d_mask, :3]
        d_lin = np.power(d_srgb, 2.2)
        d_luma = 0.2126 * d_lin[:, 0] + 0.7152 * d_lin[:, 1] + 0.0722 * d_lin[:, 2]
        d_v = np.max(d_srgb, axis=1)
        stats = {
            "LinLuma_P50": round(float(np.percentile(d_luma, 50)), 4),
            "LinLuma_P95": round(float(np.percentile(d_luma, 95)), 4),
            "P98_V":       round(float(np.percentile(d_v, 98)), 4),
            "DeltaR_P95_P05": round(float(np.percentile(orm_lin[:, :, 1], 95) - np.percentile(orm_lin[:, :, 1], 5)), 3),
        }
    else:
        stats = {"LinLuma_P50": 0.0, "LinLuma_P95": 0.0, "P98_V": 0.0, "DeltaR_P95_P05": 0.0}
    return out, stats


# ---------------------------------------------------------------------------
# Cycles 1K PBR Baking (BaseColor + ORM + NormalGL)
# ---------------------------------------------------------------------------

def bake_pbr_maps(ob, key, cal_cfg):
    sc = bpy.context.scene
    sc.cycles.samples = 28
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    def bake_channel(chan_name, mode, colspace="Non-Color"):
        img = bpy.data.images.new(f"T_{key}_{chan_name}", width=TEX_SIZE, height=TEX_SIZE, alpha=False)
        img.colorspace_settings.name = colspace
        temp_nodes = []
        for mat in ob.data.materials:
            nt = mat.node_tree
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.image = img
            nt.nodes.active = tex_node
            temp_nodes.append((nt, tex_node))

        if mode == "BASECOLOR":
            sc.render.bake.use_pass_direct = False
            sc.render.bake.use_pass_indirect = False
            sc.render.bake.use_pass_color = True
            saved_met = []
            for mat in ob.data.materials:
                bs = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
                if bs:
                    m_in = bs.inputs["Metallic"]
                    old_links = [(lk.from_socket, lk.to_socket) for lk in m_in.links]
                    saved_met.append((mat.node_tree, bs, m_in.default_value, old_links))
                    for lk in list(m_in.links):
                        mat.node_tree.links.remove(lk)
                    m_in.default_value = 0.0
            bpy.ops.object.bake(type="DIFFUSE")
            for nt, bs, mv, old_links in saved_met:
                bs.inputs["Metallic"].default_value = mv
                for fs, ts in old_links:
                    nt.links.new(fs, ts)
        elif mode == "ROUGHNESS":
            bpy.ops.object.bake(type="ROUGHNESS")
        elif mode == "AO":
            bpy.ops.object.bake(type="AO")
        elif mode == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
        elif mode == "METALLIC":
            saved_surf = []
            for mat in ob.data.materials:
                nt = mat.node_tree
                out_nd = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
                bs = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
                if out_nd and bs:
                    old_links = [(lk.from_socket, lk.to_socket) for lk in out_nd.inputs["Surface"].links]
                    saved_surf.append((nt, out_nd, old_links))
                    em = nt.nodes.new("ShaderNodeEmission")
                    m_in = bs.inputs["Metallic"]
                    if m_in.links:
                        nt.links.new(m_in.links[0].from_socket, em.inputs["Color"])
                    else:
                        mv = m_in.default_value
                        em.inputs["Color"].default_value = (mv, mv, mv, 1.0)
                    nt.links.new(em.outputs["Emission"], out_nd.inputs["Surface"])
                    temp_nodes.append((nt, em))
            bpy.ops.object.bake(type="EMIT")
            for nt, out_nd, old_links in saved_surf:
                for lk in list(out_nd.inputs["Surface"].links):
                    nt.links.remove(lk)
                for fs, ts in old_links:
                    nt.links.new(fs, ts)

        arr = np.array(img.pixels[:], dtype=np.float32).reshape(TEX_SIZE, TEX_SIZE, 4)
        for nt, nd in temp_nodes:
            if nd.name in nt.nodes:
                nt.nodes.remove(nd)
        bpy.data.images.remove(img)
        return arr

    bc_raw = bake_channel("BaseColor", "BASECOLOR", colspace="sRGB")
    ao = bake_channel("AO", "AO", colspace="Non-Color")
    rg = bake_channel("Roughness", "ROUGHNESS", colspace="Non-Color")
    mt = bake_channel("Metallic", "METALLIC", colspace="Non-Color")
    nm = bake_channel("NormalGL", "NORMAL", colspace="Non-Color")

    orm = np.zeros_like(ao)
    orm[:, :, 0] = np.clip(ao[:, :, 0], 0.0, 1.0)
    orm[:, :, 1] = np.clip(rg[:, :, 0], 0.04, 1.0)
    orm[:, :, 2] = np.clip(mt[:, :, 0], 0.0, 1.0)
    orm[:, :, 3] = 1.0

    # Linear-light albedo calibration (prop-color-contrast-standard.md)
    bc_cal, cal_stats = calibrate_fpsgame_pbr_albedo(
        bc_raw, orm,
        lin_sat=cal_cfg["lin_sat"],
        luma_scale=cal_cfg["luma_scale"],
        v_cap=cal_cfg.get("v_cap", 0.82),
    )

    def save_rgba(arr, filepath, is_srgb=False):
        img = bpy.data.images.new(filepath.stem, width=TEX_SIZE, height=TEX_SIZE, alpha=False)
        img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        img.pixels.foreach_set(arr.ravel().tolist())
        img.filepath_raw = str(filepath)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    p_bc = SRC_ROOT / "Maps" / f"T_{key}_BaseColor.png"
    p_orm = SRC_ROOT / "Maps" / f"T_{key}_ORM.png"
    p_nm = SRC_ROOT / "Maps" / f"T_{key}_NormalGL.png"
    save_rgba(bc_cal, p_bc, is_srgb=True)
    save_rgba(orm, p_orm, is_srgb=False)
    save_rgba(nm, p_nm, is_srgb=False)

    # Replace multi-slot procedural materials with single unified baked PBR material (1 draw call!)
    m = bpy.data.materials.new(f"M_{key}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Specular IOR Level"].default_value = cal_cfg.get("spec", 0.38)

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(p_bc), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(p_orm), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"

    t_nm = nt.nodes.new("ShaderNodeTexImage")
    t_nm.image = bpy.data.images.load(str(p_nm), check_existing=True)
    t_nm.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    # Gentle AO cavity depth for clean Cycles studio icons (never muddy black)
    ao_mul = nt.nodes.new("ShaderNodeMix")
    ao_mul.data_type = "RGBA"
    ao_mul.blend_type = "MULTIPLY"
    ao_mul.inputs["Factor"].default_value = 0.45
    nt.links.new(t_bc.outputs["Color"], ao_mul.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mul.inputs["B"])

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nm.outputs["Color"], nrm.inputs["Color"])

    nt.links.new(ao_mul.outputs["Result"], bs.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
    nt.links.new(nrm.outputs["Normal"], bs.inputs["Normal"])

    set_obj_mat(ob, m)
    return p_bc, p_orm, p_nm, cal_stats


# ---------------------------------------------------------------------------
# Export 3 Authored LODs (LOD0 / LOD1 / LOD2) & Render 768x384 AgX Icons
# ---------------------------------------------------------------------------

def export_lods(ob, sm_name):
    ratios = ((0, 1.0), (1, 0.36), (2, 0.14))
    tris = {}
    for lod_idx, ratio in ratios:
        dup = ob.copy()
        dup.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        if ratio < 0.99:
            dec = dup.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
        tris[f"LOD{lod_idx}"] = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        suffix = "" if lod_idx == 0 else f"_LOD{lod_idx}"
        fbx_path = SRC_ROOT / "Export" / f"{sm_name}{suffix}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"MESH"},
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
        )
        bpy.data.objects.remove(dup, do_unlink=True)
    return tris


def measure_icon_stats(png_path):
    img = bpy.data.images.load(str(png_path), check_existing=False)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    mask = arr[:, :, 3] > 0.12
    if not np.any(mask):
        return 0.05, 0.0, 0.0
    rgb = arr[mask, :3]
    luma = float(np.mean(0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]))
    ys, xs = np.where(mask)
    return luma, float(xs.max() - xs.min() + 1) / float(w), float(ys.max() - ys.min() + 1) / float(h)


def render_agx_studio_icon(ob, item_id, cam_offset, roll_deg=0.0, exposure=0.12, fill_target=0.88):
    """Render 768x384 (2:1) transparent RGBA icon strictly under AgX - Base Contrast (prop-color-contrast-standard.md)."""
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = (o != ob)
    ob.hide_render = False
    bpy.context.view_layer.update()

    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64)
    center = Vector((coords.min(0) + coords.max(0)) * 0.5)
    span = float(np.max(coords.max(0) - coords.min(0)))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cam = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = center + Vector(cam_offset).normalized() * (span * 3.4)
    q = (center - cam.location).to_track_quat("-Z", "Y")
    cam.rotation_euler = q.to_euler()
    if abs(roll_deg) > 1e-3:
        cam.rotation_euler.rotate_axis("Z", math.radians(roll_deg))
    bpy.context.view_layer.update()

    inv = cam.matrix_world.inverted()
    proj = np.array([tuple(inv @ Vector(p)) for p in coords], dtype=np.float64)
    lo, hi = proj.min(0), proj.max(0)
    aspect = float(ICON_W) / float(ICON_H)
    span_x = hi[0] - lo[0]
    span_y = hi[1] - lo[1]
    cd.ortho_scale = float(max(span_x, span_y * aspect) / fill_target)
    cam.location += cam.rotation_euler.to_matrix() @ Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, 0.0))
    bpy.context.view_layer.update()

    # Standard 3-point warm/neutral studio softbox rig (prop-color-contrast-standard.md §4)
    basis = cam.rotation_euler.to_matrix()
    for lname, off, power, lsize, rgb in (
        ("Key",  (-0.78,  0.72,  1.45), 48.0, 1.35, (1.00, 0.95, 0.88)),
        ("Fill", ( 0.92,  0.16,  1.28), 26.0, 1.75, (0.84, 0.90, 0.98)),
        ("RimR", ( 0.85,  0.65, -0.82), 38.0, 1.05, (1.00, 0.89, 0.74)),
        ("RimL", (-0.82,  0.55, -0.82), 28.0, 1.10, (0.94, 0.96, 1.00)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo_l = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo_l)
        lo_l.location = center + basis @ (Vector(off) * span)
        lo_l.rotation_euler = (center - lo_l.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("AgXStudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.42, 0.44, 0.48, 1.0)
        bg.inputs[1].default_value = 0.36
    sc.world = world

    sc.render.resolution_x = ICON_W
    sc.render.resolution_y = ICON_H
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.view_settings.exposure = float(exposure)
    sc.view_settings.gamma = 1.0
    sc.cycles.samples = 96

    out_png = SRC_ROOT / "Icons" / f"{item_id}.png"
    sc.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    luma, fx, fy = measure_icon_stats(out_png)
    return out_png, luma, fx, fy


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

SPECS = [
    # (item_id, key, sm_name, label_cn, builder, cam_offset, exposure, cal_cfg)
    ("tailor_fabric_linen",     "TailorFabric_Linen",     "SM_TailorFabric_Linen",     "粗亚麻布", build_linen,        (0.36, 0.90, 0.56), 0.06, {"lin_sat": 0.84, "luma_scale": 0.82, "spec": 0.22}),
    ("tailor_fabric_canvas",    "TailorFabric_Canvas",    "SM_TailorFabric_Canvas",    "加密帆布", build_canvas,       (0.36, 0.90, 0.56), 0.12, {"lin_sat": 0.84, "luma_scale": 0.88, "spec": 0.30}),
    ("tailor_fabric_leather",   "TailorFabric_Leather",   "SM_TailorFabric_Leather",   "熟制柔革", build_soft_leather, (0.36, 0.90, 0.56), 0.08, {"lin_sat": 0.86, "luma_scale": 0.88, "spec": 0.44}),
    ("tailor_fabric_wool",      "TailorFabric_Wool",      "SM_TailorFabric_Wool",      "精纺呢绒", build_wool,         (0.34, 0.82, 0.66), 0.16, {"lin_sat": 0.85, "luma_scale": 0.90, "spec": 0.22}),
    ("tailor_fabric_runesilk",  "TailorFabric_Runesilk",  "SM_TailorFabric_Runesilk",  "符纹秘丝", build_runesilk,     (0.35, 0.90, 0.56), 0.12, {"lin_sat": 0.86, "luma_scale": 0.88, "spec": 0.44}),
    ("tailor_fabric_starweave", "TailorFabric_Starweave", "SM_TailorFabric_Starweave", "星银织锦", build_starweave,    (0.35, 0.90, 0.56), 0.06, {"lin_sat": 0.84, "luma_scale": 0.82, "spec": 0.48}),
]


def main():
    only_arg = None
    for i, arg in enumerate(sys.argv):
        if arg == "--only" and i + 1 < len(sys.argv):
            only_arg = sys.argv[i + 1].strip()

    manifest_fp = SRC_ROOT / "authoring_manifest.json"
    existing = {}
    if only_arg and manifest_fp.is_file():
        for r in json.loads(manifest_fp.read_text(encoding="utf-8")).get("items", []):
            existing[r["item_id"]] = r

    manifest = []
    for item_id, key, sm_name, label_cn, builder, cam_off, exp, cal_cfg in SPECS:
        if only_arg and item_id != only_arg:
            if item_id in existing:
                manifest.append(existing[item_id])
            continue
        reset_scene()
        ob = builder()
        unwrap_priority_uv(ob)
        p_bc, p_orm, p_nm, cal_stats = bake_pbr_maps(ob, key, cal_cfg)
        lods = export_lods(ob, sm_name)
        out_png, icon_luma, fx, fy = render_agx_studio_icon(ob, item_id, cam_off, exposure=exp)

        blend_path = SRC_ROOT / "Blends" / f"{sm_name}.blend"
        bpy.context.preferences.filepaths.save_version = 0
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

        dims_cm = [round(float(v) * 100.0, 2) for v in ob.dimensions]
        row = {
            "item_id": item_id,
            "key": key,
            "mesh_name": sm_name,
            "label_cn": label_cn,
            "dimensions_cm": dims_cm,
            "lods": lods,
            "pbr_stats": cal_stats,
            "icon_px": [ICON_W, ICON_H],
            "icon_fill": [round(fx, 3), round(fy, 3)],
            "icon_luma": round(icon_luma, 4),
            "maps": [str(p_bc), str(p_orm), str(p_nm)],
            "blend": str(blend_path),
            "icon": str(out_png),
        }
        manifest.append(row)
        print(
            f"AUTHORED {item_id:24s} dims_cm={dims_cm} lods={lods} "
            f"pbr={cal_stats} icon_fill=({fx:.2f},{fy:.2f}) luma={icon_luma:.3f}",
            flush=True,
        )

    manifest_fp.write_text(json.dumps({"items": manifest}, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TAILORING_FABRICS_BLENDER_AUTHOR_OK", len(manifest), flush=True)


if __name__ == "__main__":
    main()
