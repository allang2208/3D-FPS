"""QJB-201 V3 AAA Upgrade | Shared Precision CAD / BMesh Modeling Helpers (mm in WPN_root space).
Coordinate convention inside all V3 CAD authoring scripts:
  - Units: MILLIMETERS (mm) in WPN_root local frame (CX = +0.80 mm symmetry centerline)
  - -Y = forward toward muzzle, +Y = rearward toward buttstock
  - +X = left side of weapon (port / ejection-opposite), -X = right side of weapon (starboard)
  - +Z = up
  - Conversion to Blender meters on final assembly: p_bl = M_wpn @ (p_mm * 0.001)
"""
import math
from math import cos, sin, pi, tau
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

CX = 0.80  # Exact measured symmetry centerline of QJB-201 in WPN_root mm!

# Material ID constants (synced 1:1 with lmg201_v3_baker.py PALETTE)
MAT_ANODIZED_ALU  = 1   # Anodized forged 7075 aluminum receiver & feed cover
MAT_PARKER_STEEL  = 2   # Dark parkerized steel (barrel, upper heatshield, gas block, hinge, bipod)
MAT_MACHINED_STL  = 3   # Satin machined hardened steel (guide rod, toothed rail, Torx, selector, QD cup, drums)
MAT_BLACK_OXIDE   = 4   # Black-oxide steel (fastener sockets, recessed clips, sight bore)
MAT_CAVITY_DARK   = 5   # Shadowed interior cavity
MAT_NYLON_POLY    = 6   # Glass-filled Nylon-66 tactical polymer (stock, grip, lower HG, mag, drum, collar)
MAT_POLY_VALLEY   = 7   # Deep checkering/groove polymer recess valley (high roughness, dark AO)
MAT_EPDM_RUBBER   = 8   # Vulcanized EPDM matte rubber (buttpad, bipod foot tread)
MAT_BRASS_CASE    = 9   # 5.8x42mm brushed military brass casing
MAT_COPPER_JACKET = 10  # 5.8x42mm copper jacketed bullet
MAT_CORDURA_1000D = 11  # 1000D Ranger-Green Cordura ripstop fabric
MAT_WEBBING_NYLON = 12  # 25mm matte olive heavy nylon webbing strap
MAT_STITCH_THREAD = 13  # Heavy nylon stitched thread
MAT_LASER_ETCH    = 14  # Silver-oxide laser-etched industrial markings
MAT_RED_ENAMEL    = 15  # Fire selector red enamel dot
MAT_NYLON_CHEEK   = 16  # Coarser ultra-matte soft-touch polymer cheek riser & grip accents (two-tone separation!)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = 'MILLIMETERS'


def ensure_col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def dedup_loop(pts, eps=0.04):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def cubic_bezier(p0, p1, p2, p3, n=12, include_end=False):
    pts = []
    count = n + 1 if include_end else n
    for i in range(count):
        t = i / n
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def rounded_loop_2d(pts, radii, segs=8):
    """Smoothly round every corner of a 2D polygon with per-vertex circular arc fillets."""
    pts = dedup_loop(pts, 0.02)
    n = len(pts)
    out = []
    for i in range(n):
        p_prev = Vector(pts[(i - 1) % n])
        p_curr = Vector(pts[i])
        p_next = Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1, l2 = v1.length, v2.length
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((p_curr.x, p_curr.y))
            continue
        u1, u2 = v1 / l1, v2 / l2
        dot = max(-0.9995, min(0.9995, u1.dot(u2)))
        ang = math.acos(dot)
        if abs(ang - pi) < 1e-3 or ang < 1e-3:
            out.append((p_curr.x, p_curr.y))
            continue
        tan_half = math.tan(ang * 0.5)
        d = min(r / tan_half, l1 * 0.46, l2 * 0.46)
        r_eff = d * tan_half
        t1 = p_curr + u1 * d
        t2 = p_curr + u2 * d
        bis = u1 + u2
        if bis.length < 1e-6:
            out.append((p_curr.x, p_curr.y))
            continue
        bis.normalize()
        ctr = p_curr + bis * (r_eff / math.sin(ang * 0.5))
        a1 = math.atan2(t1.y - ctr.y, t1.x - ctr.x)
        a2 = math.atan2(t2.y - ctr.y, t2.x - ctr.x)
        da = a2 - a1
        while da > pi:
            da -= tau
        while da < -pi:
            da += tau
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((ctr.x + r_eff * cos(a), ctr.y + r_eff * sin(a)))
    return dedup_loop(out, 0.03)


def make_obj(name, bm, mat_id=MAT_NYLON_POLY, col=None, meta=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if "mat_id" not in me.attributes:
        attr = me.attributes.new("mat_id", "INT", "FACE")
        attr.data.foreach_set("value", np.full(len(me.polygons), int(mat_id), dtype=np.int32))
    me.update()
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    ob["mat_id"] = int(mat_id)
    if meta:
        for k, v in meta.items():
            ob[k] = v
    return ob


def set_obj_mat_id(ob, mat_id):
    me = ob.data
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    me.attributes["mat_id"].data.foreach_set("value", np.full(len(me.polygons), int(mat_id), dtype=np.int32))
    ob["mat_id"] = int(mat_id)


def apply_bevel(ob, width, segs=4, angle_deg=28.0, clamp=True, profile=0.5):
    if width <= 0:
        return ob
    mod = ob.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segs
    mod.profile = profile
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(angle_deg)
    mod.use_clamp_overlap = clamp
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob


def apply_bool(target, cutter, op='DIFFERENCE', solver='EXACT', remove_cutter=True):
    mod = target.modifiers.new("Bool", 'BOOLEAN')
    mod.operation = op
    mod.solver = solver
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if remove_cutter:
        me = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    return target


def finalize_normals(ob, sharp_deg=38.0, use_weighted=True):
    """Apply clean face-area weighted normals or angle-based sharp edge split normals."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    me.update()
    if use_weighted:
        wn = ob.modifiers.new("WN", 'WEIGHTED_NORMAL')
        wn.mode = 'FACE_AREA'
        wn.keep_sharp = False
        wn.weight = 100
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=wn.name)
    return ob


def make_box(name, x0, x1, y0, y1, z0, z1, mat_id=MAT_NYLON_POLY, col=None, bevel=0.0, segs=3, meta=None):
    bm = bmesh.new()
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]:
        bm.faces.new([verts[i] for i in f])
    ob = make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)
    if bevel > 0:
        apply_bevel(ob, bevel, segs=segs)
    return ob


def make_extruded_yz(name, pts_yz, x0, x1, mat_id=MAT_NYLON_POLY, col=None, bevel=0.0, segs=3, angle_deg=32.0, meta=None):
    pts_yz = dedup_loop(pts_yz, 0.03)
    bm = bmesh.new()
    n = len(pts_yz)
    v_lo = [bm.verts.new((x0, y, z)) for y, z in pts_yz]
    v_hi = [bm.verts.new((x1, y, z)) for y, z in pts_yz]
    bm.faces.new(list(reversed(v_lo)))
    bm.faces.new(v_hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    ob = make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)
    if bevel > 0:
        apply_bevel(ob, bevel, segs=segs, angle_deg=angle_deg)
    return ob


def make_extruded_xz(name, pts_xz, y0, y1, mat_id=MAT_NYLON_POLY, col=None, bevel=0.0, segs=3, angle_deg=32.0, meta=None):
    pts_xz = dedup_loop(pts_xz, 0.03)
    bm = bmesh.new()
    n = len(pts_xz)
    v_lo = [bm.verts.new((x, y0, z)) for x, z in pts_xz]
    v_hi = [bm.verts.new((x, y1, z)) for x, z in pts_xz]
    bm.faces.new(list(reversed(v_lo)))
    bm.faces.new(v_hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    ob = make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)
    if bevel > 0:
        apply_bevel(ob, bevel, segs=segs, angle_deg=angle_deg)
    return ob


def make_cyl(name, p0, p1, r0, r1=None, segs=40, bevel=0.0, bevel_segs=3, mat_id=MAT_MACHINED_STL, col=None, meta=None):
    if r1 is None:
        r1 = r0
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=L, matrix=M)
    ob = make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)
    if bevel > 0:
        apply_bevel(ob, bevel, segs=bevel_segs, angle_deg=35.0)
    return ob


def make_lathe(name, profile_ar, axis='Y', center=(CX, 0.0, 0.0), segs=48, mat_id=MAT_MACHINED_STL, col=None, meta=None):
    """Build watertight revolved solid along 'X', 'Y', or 'Z' from [(coord, radius), ...]."""
    bm = bmesh.new()
    cx, cy, cz = center
    rings = []
    for coord, r in profile_ar:
        if r <= 1e-4:
            if axis == 'X':
                rings.append([bm.verts.new((coord, cy, cz))])
            elif axis == 'Y':
                rings.append([bm.verts.new((cx, coord, cz))])
            else:
                rings.append([bm.verts.new((cx, cy, coord))])
        else:
            ring = []
            for k in range(segs):
                a = k * tau / segs
                c, s = r * cos(a), r * sin(a)
                if axis == 'X':
                    ring.append(bm.verts.new((coord, cy + c, cz + s)))
                elif axis == 'Y':
                    ring.append(bm.verts.new((cx + c, coord, cz + s)))
                else:
                    ring.append(bm.verts.new((cx + c, cy + s, coord)))
            rings.append(ring)
    m = len(rings)
    for i in range(m - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == 1:
            continue
        elif len(r0) == 1:
            for k in range(segs):
                bm.faces.new((r0[0], r1[k], r1[(k + 1) % segs]))
        elif len(r1) == 1:
            for k in range(segs):
                bm.faces.new((r0[k], r0[(k + 1) % segs], r1[0]))
        else:
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    return make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)


def make_torx_bolt_x(name, x_in, x_out, y, z, r_head, depth_recess=1.35, lobes=6, col=None, high=True, mat_id=MAT_MACHINED_STL):
    """Build precision CNC stainless Torx bolt along X with genuine 6-lobe star recess on High-Poly."""
    sgn = 1.0 if x_out > x_in else -1.0
    segs = 36 if high else 20
    # Turned beveled button/countersunk head profile
    prof = [
        (x_in, 0.0),
        (x_in, r_head * 0.72),
        (x_out - sgn * 0.95, r_head * 0.72),
        (x_out - sgn * 0.85, r_head * 1.02),
        (x_out - sgn * 0.25, r_head * 1.02),
        (x_out, r_head * 0.84),
        (x_out, 0.0),
    ]
    ob = make_lathe(name, prof, axis='X', center=(0.0, y, z), segs=segs, mat_id=mat_id, col=col, meta={'cyl': [0, y, z]})
    if high:
        # Carve genuine 6-lobe Torx star socket!
        n_star = lobes * 10
        r_out_s = r_head * 0.56
        r_in_s = r_head * 0.34
        pts = []
        for k in range(n_star):
            a = k * tau / n_star
            r = 0.5 * (r_out_s + r_in_s) + 0.5 * (r_out_s - r_in_s) * cos(lobes * a)
            pts.append((y + r * cos(a), z + r * sin(a)))
        x0 = x_out - sgn * depth_recess
        x1 = x_out + sgn * 0.6
        if x0 > x1:
            x0, x1 = x1, x0
        cutter = make_extruded_yz(name + "_star", pts, x0, x1, col=col)
        apply_bool(ob, cutter, op='DIFFERENCE')
    return ob


def make_loft(name, rings, cap_start=True, cap_end=True, mat_id=MAT_NYLON_POLY, col=None, meta=None):
    """Build watertight multi-station quad-loft from rings = [[(x,y,z), ...], ...]."""
    bm = bmesh.new()
    nr = len(rings)
    ns = len(rings[0])
    v_rings = [[bm.verts.new(Vector(p)) for p in ring] for ring in rings]
    for ri in range(nr - 1):
        rA, rB = v_rings[ri], v_rings[ri + 1]
        for i in range(ns):
            ni = (i + 1) % ns
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
    if cap_start:
        c0 = Vector(np.mean(rings[0], axis=0))
        vc0 = bm.verts.new(c0)
        for i in range(ns):
            bm.faces.new((v_rings[0][(i + 1) % ns], v_rings[0][i], vc0))
    if cap_end:
        c1 = Vector(np.mean(rings[-1], axis=0))
        vc1 = bm.verts.new(c1)
        for i in range(ns):
            bm.faces.new((v_rings[-1][i], v_rings[-1][(i + 1) % ns], vc1))
    return make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)


def make_knurled_cyl(name, p0, p1, r_out, r_in, flutes=26, mat_id=MAT_MACHINED_STL, col=None, meta=None):
    v0, v1 = Vector(p0), Vector(p1)
    dv = v1 - v0
    L = dv.length
    mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    M = Matrix.Translation(mid) @ q.to_matrix().to_4x4()
    bm = bmesh.new()
    n_ring = flutes * 2
    rings = []
    for z, sc in ((-L * 0.5, 0.90), (-L * 0.43, 1.0), (L * 0.43, 1.0), (L * 0.5, 0.90)):
        ring = []
        for i in range(n_ring):
            a = i * tau / n_ring
            r = (r_out if i % 2 == 0 else r_in) * sc
            ring.append(bm.verts.new(M @ Vector((cos(a) * r, sin(a) * r, z))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        rA, rB = rings[ri], rings[ri + 1]
        for i in range(n_ring):
            ni = (i + 1) % n_ring
            bm.faces.new((rA[i], rA[ni], rB[ni], rB[i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    return make_obj(name, bm, mat_id=mat_id, col=col, meta=meta)


def export_collection_to_npz(col, out_npz, out_json):
    """Triangulate & extract every mesh object in a collection into compact (p, f, n, m, i) npz + json meta."""
    import json
    from pathlib import Path

    all_p, all_f, all_n, all_m, all_i = [], [], [], [], []
    meta = []
    v_off = 0
    objs = sorted([o for o in col.objects if o.type == 'MESH' and len(o.data.polygons) > 0], key=lambda o: o.name)
    for oi, ob in enumerate(objs):
        # Evaluate modifiers if any remain
        deps = bpy.context.evaluated_depsgraph_get()
        oe = ob.evaluated_get(deps)
        me_src = oe.to_mesh()

        # Copy to clean triangulated bmesh preserving mat_id attribute
        bm = bmesh.new()
        bm.from_mesh(me_src)
        bmesh.ops.transform(bm, matrix=ob.matrix_world, verts=bm.verts)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method='BEAUTY', ngon_method='BEAUTY')

        me_tri = bpy.data.meshes.new("_exp_tmp")
        bm.to_mesh(me_tri)
        bm.free()
        oe.to_mesh_clear()

        me_tri.polygons.foreach_set("use_smooth", np.ones(len(me_tri.polygons), dtype=bool))
        me_tri.update()

        nv = len(me_tri.vertices)
        nf = len(me_tri.polygons)
        if nf == 0:
            bpy.data.meshes.remove(me_tri)
            continue

        p = np.empty(nv * 3, dtype=np.float32)
        me_tri.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3)

        f = np.empty(nf * 3, dtype=np.int32)
        me_tri.polygons.foreach_get("vertices", f)
        f = f.reshape(-1, 3)

        # Compute crisp smooth/angle-weighted corner normals cleanly
        # If object has custom normals on me_src (e.g. weighted normals), copy; else angle-weighted split at 38 deg!
        v0, v1, v2 = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fa = np.linalg.norm(fn, axis=1, keepdims=True)
        fn_u = fn / np.maximum(fa, 1e-12)

        # Smooth area-weighted vertex normal per angle-thresholded smoothing group (~40 deg crease!)
        cos_thresh = math.cos(math.radians(float(ob.get("smooth_deg", 42.0))))
        # Fast corner normal: accumulate neighbor face normals within angle threshold
        n_corner = np.repeat(fn_u[:, None, :], 3, axis=1).astype(np.float32)
        # Build vertex -> incident faces list
        v_faces = [[] for _ in range(nv)]
        for fi_idx in range(nf):
            v_faces[f[fi_idx, 0]].append(fi_idx)
            v_faces[f[fi_idx, 1]].append(fi_idx)
            v_faces[f[fi_idx, 2]].append(fi_idx)
        for fi_idx in range(nf):
            nf0 = fn_u[fi_idx]
            for ci in range(3):
                vi = f[fi_idx, ci]
                acc = np.zeros(3, dtype=np.float64)
                for fj in v_faces[vi]:
                    if float(np.dot(nf0, fn_u[fj])) >= cos_thresh:
                        acc += fn[fj]  # area-weighted!
                l = np.linalg.norm(acc)
                n_corner[fi_idx, ci] = (acc / l) if l > 1e-12 else nf0

        # Face mat_id
        if "mat_id" in me_tri.attributes:
            m_arr = np.empty(nf, dtype=np.int32)
            me_tri.attributes["mat_id"].data.foreach_get("value", m_arr)
        else:
            m_arr = np.full(nf, int(ob.get("mat_id", MAT_NYLON_POLY)), dtype=np.int32)

        all_p.append(p)
        all_f.append(f + v_off)
        all_n.append(n_corner)
        all_m.append(m_arr.astype(np.uint8))
        all_i.append(np.full(nf, len(meta), dtype=np.int32))
        v_off += nv

        clean_name = ob.name.split(".")[0]
        rec = {
            "name": clean_name,
            "mat_id": int(ob.get("mat_id", MAT_NYLON_POLY)),
            "tris": int(nf),
            "uv_scale": float(ob.get("uv_scale", 1.0)),
            "axis_snap": int(ob.get("axis_snap", 1)),
            "max_aspect": float(ob.get("max_aspect", 0.0)),
            "cage": float(ob.get("cage", 0.65)),
            "depth": float(ob.get("depth", 2.40)),
            "is_decal": int(ob.get("is_decal", 0)),
        }
        if "cyl" in ob:
            rec["cyl"] = [float(x) for x in ob["cyl"]]
        if "grip_local" in ob:
            rec["grip_local"] = int(ob["grip_local"])
        if "extra_high" in ob:
            rec["extra_high"] = list(ob["extra_high"])
        meta.append(rec)

        bpy.data.meshes.remove(me_tri)

    np.savez_compressed(
        out_npz,
        p=np.concatenate(all_p, axis=0),
        f=np.concatenate(all_f, axis=0),
        n=np.concatenate(all_n, axis=0),
        m=np.concatenate(all_m, axis=0),
        i=np.concatenate(all_i, axis=0),
    )
    Path(out_json).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_f = sum(r["tris"] for r in meta)
    print(f"EXPORTED_NPZ {Path(out_npz).name}: objs={len(meta)} verts={v_off:,} tris={total_f:,}", flush=True)
    return total_f
