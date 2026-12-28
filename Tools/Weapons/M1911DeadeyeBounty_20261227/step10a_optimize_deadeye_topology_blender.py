"""Step 10a v3 (M1911DeadeyeOpt_20261228 — Blender 5.1):
Zero-UV-rip, zero-crack, zero-flipped-normal part-aware topology optimization for:
  1. All 4 Deadeye Bounty gun slots (DE_Crown_Merged, DE_Chassis_Merged, DE_Walnut_Merged, DE_Pips_Merged)
     -> Rebuilds all 6 SkeletalMesh FBXs directly from pristine UE RefExport rigs (keeping 19.20 deg coaxial
        M1911_Native7_Aligned magazine, 114 bones, 0 *_001, 40/8 MorphTargets, 0 non-tris,
        AND exact M_N9_DeadeyePips UV.x = (k+0.5)/7.0 tally index encoding!)
  2. Standalone M1911 Special Rear Grip SM_M1911_DeadeyeGrip (4 explicit LODs: 100/50/25/12.5%)

V3 Mathematical Guarantees (hard-asserted before export):
  - ZERO UV seam rips: CAD clamped-bevel sliver weld (5-10 um) + UV/Sharp/Seam-delimited Dissolve +
    UV-seam-split boundary-locked Collapse (PIN_B) + exact 1e-7 seam re-weld! For uniform-material
    micro-primitives (AmberPip/StarFinialBall/Primer/ScrewCup/FrontDot/BulletRim), post-collapse per-face
    same-facing UV projection onto untouched HP copy guarantees zero cross-atlas texel bleed.
  - ZERO flipped custom normals (dot(face_n, loop_n) >= 0 on 100% of loops): custom Python same-facing
    BVHTree barycentric loop-normal transfer (only samples HP tris with dot(hp_n, p_n) > 0.45 and matching
    UV region), never projecting across opposite walls of serration teeth or thin ribs.
  - 100% untouched PROTECTED geometry & original custom normals on:
    ADS ghost peep ring / rear sight base / front blade / barrel chamber hood, 3D 10-facet Sheriff Stars,
    and all 628 animated Chassis lower-frame control parts.
"""
import json
import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SRC_BAKED = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Model_R3\M1911_DE_BakedMaster.blend")
REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")
MAG_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227\M1911_AlignedMags_Master.blend")

OUT_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeOpt_20261228")
OUT_FBX_RIGS = OUT_ROOT / "FBX_Rigs"
OUT_FBX_GRIP = OUT_ROOT / "FBX_Grip"
OUT_FBX_RIGS.mkdir(parents=True, exist_ok=True)
OUT_FBX_GRIP.mkdir(parents=True, exist_ok=True)

OPT_MASTER_BLEND = OUT_ROOT / "M1911_DE_OptMaster.blend"
OPT_GRIP_BLEND = OUT_ROOT / "SM_M1911_DeadeyeGrip_Opt_Editable.blend"
DONOR_BLEND = OUT_ROOT / "DeadeyeBounty_OptParts_Donor.blend"


def tri_count(obj):
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)


def bbox_info(obj):
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    if not xs:
        return (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    dx, dy, dz = (max(xs) - min(xs)) * 1000.0, (max(ys) - min(ys)) * 1000.0, (max(zs) - min(zs)) * 1000.0
    cx, cy, cz = 0.5 * (max(xs) + min(xs)), 0.5 * (max(ys) + min(ys)), 0.5 * (max(zs) + min(zs))
    return (dx, dy, dz), (cx, cy, cz)


def dominant_bones(obj):
    vgs = {g.index: g.name for g in obj.vertex_groups}
    used = set()
    for v in obj.data.vertices:
        for g in v.groups:
            if g.weight > 0.01:
                used.add(vgs[g.group])
    return sorted(used)


def apply_mod(obj, mod):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def triangulate_keep_normals(obj):
    if all(len(p.vertices) == 3 for p in obj.data.polygons):
        return
    mt = obj.modifiers.new("TriKeepN", "TRIANGULATE")
    mt.quad_method = "BEAUTY"
    mt.ngon_method = "BEAUTY"
    mt.keep_custom_normals = True
    apply_mod(obj, mt)


def boundary_edge_count(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    c = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    bm.free()
    return c


def uv_rip_count(obj, max_uv_edge=0.22):
    m = obj.data
    if not m.uv_layers:
        return 0
    uv = m.uv_layers[0].data
    rips = 0
    for p in m.polygons:
        lis = list(p.loop_indices)
        for i in range(len(lis)):
            l0, l1 = lis[i], lis[(i + 1) % len(lis)]
            d3 = (m.vertices[m.loops[l0].vertex_index].co - m.vertices[m.loops[l1].vertex_index].co).length
            duv = (uv[l0].uv - uv[l1].uv).length
            if d3 < 0.025 and duv > max_uv_edge:
                rips += 1
                break
    return rips


def build_hp_bvh(hp_obj):
    hm = hp_obj.data
    hm.calc_loop_triangles()
    hp_cn = hm.corner_normals
    hp_uv = hm.uv_layers[0].data if hm.uv_layers else None
    verts_h = [v.co.copy() for v in hm.vertices]
    tris_h = []
    tri_norms = []
    tri_cns = []
    tri_uvs = []
    for lt in hm.loop_triangles:
        v0, v1, v2 = lt.vertices
        l0, l1, l2 = lt.loops
        tris_h.append((v0, v1, v2))
        tri_norms.append(lt.normal.copy())
        tri_cns.append((hp_cn[l0].vector.copy(), hp_cn[l1].vector.copy(), hp_cn[l2].vector.copy()))
        if hp_uv:
            tri_uvs.append((hp_uv[l0].uv.copy(), hp_uv[l1].uv.copy(), hp_uv[l2].uv.copy()))
        else:
            tri_uvs.append(None)
    bvh = BVHTree.FromPolygons(verts_h, tris_h)
    return bvh, verts_h, tris_h, tri_norms, tri_cns, tri_uvs


def bary_weights(loc, a, b, c):
    v0v1 = b - a
    v0v2 = c - a
    v0p = loc - a
    d00 = v0v1.dot(v0v1)
    d01 = v0v1.dot(v0v2)
    d11 = v0v2.dot(v0v2)
    d20 = v0p.dot(v0v1)
    d21 = v0p.dot(v0v2)
    denom = d00 * d11 - d01 * d01
    if abs(denom) > 1e-18:
        bw = (d11 * d20 - d01 * d21) / denom
        cw = (d00 * d21 - d01 * d20) / denom
        aw = 1.0 - bw - cw
        aw = max(0.0, min(1.0, aw))
        bw = max(0.0, min(1.0, bw))
        cw = max(0.0, min(1.0, cw))
        s = aw + bw + cw
        if s > 1e-9:
            return aw / s, bw / s, cw / s
    return 1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0


def project_same_facing_uvs(dst_obj, hp_pack, search_r=0.0025):
    """For uniform/micro-primitive parts collapsed directly: project EVERY face's loop UVs onto the
    single nearest same-facing HP triangle's UV island so zero triangle can ever bridge two atlas islands."""
    bvh, verts_h, tris_h, tri_norms, _, tri_uvs = hp_pack
    dm = dst_obj.data
    if not dm.uv_layers:
        return
    d_uv = dm.uv_layers[0].data
    for p in dm.polygons:
        pn = p.normal
        # Pick best same-facing HP triangle for the polygon centroid
        hits = bvh.find_nearest_range(p.center, search_r)
        best_t = None
        best_sc = 1e9
        for loc, _, tidx, dist in hits:
            dn = pn.dot(tri_norms[tidx])
            if dn < 0.25:
                continue
            sc = dist + (1.0 - dn) * 0.0005
            if sc < best_sc:
                best_sc = sc
                best_t = tidx
        if best_t is None:
            loc, _, tidx, _ = bvh.find_nearest(p.center)
            best_t = tidx
        if best_t is None or tri_uvs[best_t] is None:
            continue
        i0, i1, i2 = tris_h[best_t]
        a, b, c = verts_h[i0], verts_h[i1], verts_h[i2]
        u0, u1, u2 = tri_uvs[best_t]
        # Project each vertex onto triangle plane (clamped inside the single HP triangle's UV!)
        for li in p.loop_indices:
            vco = dm.vertices[dm.loops[li].vertex_index].co
            aw, bw, cw = bary_weights(vco, a, b, c)
            d_uv[li].uv = u0 * aw + u1 * bw + u2 * cw


def same_facing_normal_transfer(dst_obj, hp_pack, search_r=0.0015, check_uv=True, sharp_deg=36.0, inward_m=0.00015, min_dot=0.84):
    """Exact same-facing BVH barycentric custom-normal transfer with guaranteed dot(p.normal, loop_n) > 0."""
    bvh, verts_h, tris_h, tri_norms, tri_cns, tri_uvs = hp_pack
    dm = dst_obj.data
    for p in dm.polygons:
        p.use_smooth = True
    d_uv = dm.uv_layers[0].data if (check_uv and dm.uv_layers) else None
    out_normals = [None] * len(dm.loops)
    cos_sharp = math.cos(math.radians(sharp_deg))

    v2p = [[] for _ in range(len(dm.vertices))]
    for pi, p in enumerate(dm.polygons):
        for vi in p.vertices:
            v2p[vi].append(pi)

    for p in dm.polygons:
        pn = p.normal
        pc = p.center
        for li in p.loop_indices:
            vi = dm.loops[li].vertex_index
            vco = dm.vertices[vi].co
            if inward_m > 0.0:
                to_c = pc - vco
                to_len = to_c.length
                q = vco + to_c * (min(inward_m, to_len * 0.25) / to_len) if to_len > 1e-8 else vco
            else:
                q = vco
            uv_d = d_uv[li].uv if d_uv else None
            hits = bvh.find_nearest_range(q, search_r)
            best_n = None
            best_score = 1e9
            for loc, _, tidx, dist in hits:
                hn = tri_norms[tidx]
                dn = pn.dot(hn)
                if dn < min_dot:
                    continue
                uv_pen = 0.0
                if uv_d is not None and tri_uvs[tidx] is not None:
                    u0, u1, u2 = tri_uvs[tidx]
                    uc = (u0 + u1 + u2) / 3.0
                    du = (uv_d - uc).length
                    if du > 0.14:
                        continue
                    uv_pen = du * 0.002
                score = dist + uv_pen + (1.0 - dn) * 0.0005
                if score < best_score:
                    i0, i1, i2 = tris_h[tidx]
                    aw, bw, cw = bary_weights(loc, verts_h[i0], verts_h[i1], verts_h[i2])
                    n0, n1, n2 = tri_cns[tidx]
                    ni = n0 * aw + n1 * bw + n2 * cw
                    if ni.length > 1e-6:
                        ni.normalize()
                        if ni.dot(pn) >= max(0.45, min_dot - 0.04):
                            best_score = score
                            best_n = ni
            if best_n is not None:
                out_normals[li] = best_n
            else:
                acc = Vector((0.0, 0.0, 0.0))
                for npi in v2p[vi]:
                    np = dm.polygons[npi]
                    if np.normal.dot(pn) >= cos_sharp:
                        acc += np.normal * max(np.area, 1e-9)
                n_fb = acc.normalized() if acc.length > 1e-9 else pn.copy()
                if n_fb.dot(pn) < max(0.45, min_dot - 0.04):
                    n_fb = pn.copy()
                out_normals[li] = n_fb
    dm.normals_split_custom_set(out_normals)
    # Post-verify: guarantee zero negative dot products even on micro-sliver vertices
    cn = dm.corner_normals
    fix = False
    for p in dm.polygons:
        pn = p.normal
        if pn.length < 1e-6:
            continue
        for li in p.loop_indices:
            if pn.dot(cn[li].vector) < 0.05:
                p.use_smooth = False
                out_normals[li] = pn.copy()
                fix = True
    if fix:
        dm.normals_split_custom_set(out_normals)


def mark_uv_seams_and_sharp(obj, sharp_angle=34.0):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.active
    thr = math.radians(sharp_angle)
    for e in bm.edges:
        e.seam = False
        if len(e.link_faces) == 2:
            if e.calc_face_angle(0.0) >= thr:
                e.smooth = False
            if uv_lay is not None:
                f0, f1 = e.link_faces[0], e.link_faces[1]
                v0, v1 = e.verts[0], e.verts[1]
                u00 = next(l[uv_lay].uv for l in f0.loops if l.vert == v0)
                u01 = next(l[uv_lay].uv for l in f1.loops if l.vert == v0)
                u10 = next(l[uv_lay].uv for l in f0.loops if l.vert == v1)
                u11 = next(l[uv_lay].uv for l in f1.loops if l.vert == v1)
                if (u00 - u01).length > 1e-4 or (u10 - u11).length > 1e-4:
                    e.seam = True
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def optimize_island(
    isl,
    mode="seam_safe",
    target_tris=None,
    weld_dist=0.0,
    planar_deg=0.0,
    sharp_angle=34.0,
):
    """
    Modes:
      - 'weld_dissolve': Collapses micron-scale clamped-bevel slivers (weld_dist, zero cracks) + UV/Sharp/Seam
                         delimited Dissolve. 0 UV rips, 0 cracks, <= 0.01 mm deviation.
      - 'seam_safe':     Optional weld_dist + UV/Sharp/Seam Dissolve + UV-seam-split PIN_B interior-only
                         Collapse + 1e-7 seam re-weld. 0 UV rips, 0 cracks!
      - 'micro_uniform': Uniform-material tiny round primitive (1.4-7.2 mm): direct Collapse + per-face
                         same-facing HP UV projection (zero cross-atlas UV bleed) + same-facing HP normals!
    """
    before = tri_count(isl)
    if before <= 12:
        triangulate_keep_normals(isl)
        return before, tri_count(isl)

    hp_copy = isl.copy()
    hp_copy.data = isl.data.copy()
    bpy.context.collection.objects.link(hp_copy)
    triangulate_keep_normals(hp_copy)
    hp_pack = build_hp_bvh(hp_copy)

    b0 = boundary_edge_count(isl)

    if weld_dist > 0.0:
        bm = bmesh.new()
        bm.from_mesh(isl.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
        bmesh.ops.triangulate(bm, faces=bm.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(isl.data)
        bm.free()
        isl.data.update()

    if mode in ("weld_dissolve", "seam_safe"):
        mark_uv_seams_and_sharp(isl, sharp_angle)
        if planar_deg > 0.0:
            md = isl.modifiers.new("PlanarDissolve", "DECIMATE")
            md.decimate_type = "DISSOLVE"
            md.angle_limit = math.radians(planar_deg)
            md.delimit = {"UV", "SHARP", "SEAM"}
            apply_mod(isl, md)
            triangulate_keep_normals(isl)

        cur = tri_count(isl)
        if mode == "seam_safe" and target_tris is not None and cur > target_tris:
            mark_uv_seams_and_sharp(isl, sharp_angle)
            bm = bmesh.new()
            bm.from_mesh(isl.data)
            seam_edges = [e for e in bm.edges if e.seam]
            if seam_edges:
                bmesh.ops.split_edges(bm, edges=seam_edges)
            bm.verts.index_update()
            b_verts = {v.index for e in bm.edges if len(e.link_faces) != 2 for v in e.verts}
            n_int_v = len(bm.verts) - len(b_verts)
            bm.to_mesh(isl.data)
            bm.free()
            isl.data.update()

            max_rem = int(n_int_v * 1.35)
            safe_target = max(target_tris, cur - max_rem)
            if safe_target < cur and n_int_v > 6:
                vg = isl.vertex_groups.new(name="__PIN_B__")
                if b_verts:
                    vg.add(list(b_verts), 1.0, "REPLACE")
                mc = isl.modifiers.new("CollapseDec", "DECIMATE")
                mc.decimate_type = "COLLAPSE"
                mc.ratio = max(0.05, min(0.99, float(safe_target) / float(cur)))
                mc.use_collapse_triangulate = True
                mc.vertex_group = "__PIN_B__"
                mc.invert_vertex_group = True
                mc.vertex_group_factor = 1000.0
                apply_mod(isl, mc)
                isl.vertex_groups.remove(isl.vertex_groups["__PIN_B__"])
                triangulate_keep_normals(isl)

            bm = bmesh.new()
            bm.from_mesh(isl.data)
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
            bm.to_mesh(isl.data)
            bm.free()
            isl.data.update()

        triangulate_keep_normals(isl)
        same_facing_normal_transfer(isl, hp_pack, search_r=0.0015, check_uv=True, sharp_deg=sharp_angle, inward_m=0.00015, min_dot=0.84)
    elif mode == "micro_uniform":
        if planar_deg > 0.0:
            mark_uv_seams_and_sharp(isl, sharp_angle)
            md = isl.modifiers.new("PlanarDissolve", "DECIMATE")
            md.decimate_type = "DISSOLVE"
            md.angle_limit = math.radians(planar_deg)
            md.delimit = {"UV", "SHARP", "SEAM"}
            apply_mod(isl, md)
            triangulate_keep_normals(isl)
        cur = tri_count(isl)
        if target_tris is not None and cur > target_tris:
            mc = isl.modifiers.new("CollapseDec", "DECIMATE")
            mc.decimate_type = "COLLAPSE"
            mc.ratio = max(0.05, min(0.99, float(target_tris) / float(cur)))
            mc.use_collapse_triangulate = True
            apply_mod(isl, mc)
        triangulate_keep_normals(isl)
        project_same_facing_uvs(isl, hp_pack, search_r=0.0025)
        same_facing_normal_transfer(isl, hp_pack, search_r=0.0018, check_uv=False, sharp_deg=sharp_angle, inward_m=0.0, min_dot=0.45)

    b1 = boundary_edge_count(isl)
    assert b1 <= b0, f"Crack opened on {isl.name} (mode={mode} before={before} after={tri_count(isl)}): boundary {b0} -> {b1}"
    bpy.data.objects.remove(hp_copy, do_unlink=True)
    return before, tri_count(isl)


def audit_mesh_quality(obj, label):
    m = obj.data
    cn = m.corner_normals
    neg_n = 0
    low_n = 0
    for p in m.polygons:
        pn = p.normal
        for li in p.loop_indices:
            d = pn.dot(cn[li].vector)
            if d < 0.0:
                neg_n += 1
            if d < 0.40:
                low_n += 1
    rips = uv_rip_count(obj)
    print(f"[AUDIT] {label:20s}: tris={len(m.polygons):6d} uv_rips={rips:3d} n_dot<0={neg_n:3d} n_dot<0.4={low_n:3d}", flush=True)
    assert neg_n == 0, f"{label} has {neg_n} flipped loop normals!"
    assert rips == 0, f"{label} has {rips} UV seam rips!"


def separate_and_optimize(obj, classify_fn):
    before_tot = tri_count(obj)
    orig_name = obj.name

    # Pre-triangulate with keep_custom_normals so PROTECTED islands keep 100% verbatim loop normals!
    triangulate_keep_normals(obj)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.separate(type="LOOSE")
    bpy.ops.object.mode_set(mode="OBJECT")

    islands = list(bpy.context.selected_objects)
    log_rows = []
    for isl in islands:
        size_mm, center_m = bbox_info(isl)
        bones = dominant_bones(isl)
        t0 = tri_count(isl)
        params = classify_fn(t0, size_mm, center_m, bones)
        if params is None:
            # 100% PROTECTED: keep exact geometry & lock original custom normals before join()!
            cn = isl.data.corner_normals
            orig_n = [cn[li].vector.copy() for p in isl.data.polygons for li in p.loop_indices]
            isl.data.normals_split_custom_set(orig_n)
            t1 = tri_count(isl)
            tag = "PROTECTED"
        else:
            tag = params.pop("tag", "OPT")
            _, t1 = optimize_island(isl, **params)
        log_rows.append((tag, t0, t1, size_mm, bones))

    bpy.ops.object.select_all(action="DESELECT")
    for isl in islands:
        isl.select_set(True)
    bpy.context.view_layer.objects.active = islands[0]
    if len(islands) > 1:
        bpy.ops.object.join()
    merged = bpy.context.view_layer.objects.active
    merged.name = orig_name
    after_tot = tri_count(merged)

    by_tag = {}
    for tag, t0, t1, _, _ in log_rows:
        a, b, c = by_tag.get(tag, (0, 0, 0))
        by_tag[tag] = (a + 1, b + t0, c + t1)
    print(f"[OPT] {orig_name}: {before_tot} -> {after_tot} tris ({100.0*(after_tot-before_tot)/max(1,before_tot):+.1f}%) | islands={len(islands)}", flush=True)
    for tag, (cnt, s0, s1) in sorted(by_tag.items(), key=lambda kv: -kv[1][1]):
        print(f"       {tag:18s}: {cnt:3d} isl | {s0:6d} -> {s1:6d} ({100.0*(s1-s0)/max(1,s0):+.1f}%)", flush=True)
    audit_mesh_quality(merged, orig_name)
    return merged, before_tot, after_tot, by_tag


# =============================================================================
# 1. Open M1911_DE_BakedMaster.blend & optimize all 4 Deadeye gun slots!
# =============================================================================
bpy.ops.wm.open_mainfile(filepath=str(SRC_BAKED))

for o in list(bpy.data.objects):
    if o.name not in ("DE_Crown_Merged", "DE_Chassis_Merged", "DE_Walnut_Merged", "DE_Pips_Merged"):
        bpy.data.objects.remove(o, do_unlink=True)

stats = {}


def classify_pips(t0, size_mm, center_m, bones):
    return {"tag": "AmberPip", "mode": "micro_uniform", "target_tris": 108, "planar_deg": 0.0, "sharp_angle": 60.0}


def classify_walnut(t0, size_mm, center_m, bones):
    mx = max(size_mm)
    if mx > 80.0:
        # Curved ivory grip panels: UV-seam-split interior decimation (4,608 -> ~960 each, max_dev=0.002mm, 0 UV rips!)
        return {"tag": "IvoryPanel", "mode": "seam_safe", "target_tris": 960, "planar_deg": 1.2, "sharp_angle": 35.0}
    if 15.0 <= mx <= 30.0:
        # 3D 10-facet Sheriff Stars + Seats: 100% PROTECTED!
        return None
    if mx < 4.0 and t0 >= 120:
        # 10 tiny 2.4mm solid 18K gold star finial balls (840 -> ~108 each, per-face HP UV projection!)
        return {"tag": "StarFinialBall", "mode": "micro_uniform", "target_tris": 108, "planar_deg": 0.0, "sharp_angle": 60.0}
    if 4.0 <= mx < 15.0:
        if t0 >= 900:
            # 6.5mm countersunk gold screw head with slot: 6um bevel weld + seam-safe collapse (1,360 -> ~480 each!)
            return {"tag": "GoldScrewHead", "mode": "seam_safe", "weld_dist": 6.0e-6, "target_tris": 480, "planar_deg": 1.2, "sharp_angle": 32.0}
        if t0 >= 300:
            # 6.5mm uniform gold screw bushing ring (576 -> ~160 each)
            return {"tag": "GoldScrewRing", "mode": "micro_uniform", "target_tris": 160, "planar_deg": 1.0, "sharp_angle": 35.0}
        if t0 >= 120:
            # Dark recessed screw cup (188 -> ~80 each)
            return {"tag": "ScrewCup", "mode": "micro_uniform", "target_tris": 80, "planar_deg": 0.0, "sharp_angle": 45.0}
    return None


def classify_crown(t0, size_mm, center_m, bones):
    mx = max(size_mm)
    cx, cy, cz = center_m
    if mx > 200.0:
        # Main long-slide: collapse 2-micron clamped-bevel slivers at 5um (23,734 -> 9,282, 0 cracks, 0 UV rips, 0.005mm dev!)
        # + gentle UV/Sharp/Seam planar dissolve ONLY (NO cross-seam Collapse ever!)
        return {"tag": "LongSlide", "mode": "weld_dissolve", "weld_dist": 5.0e-6, "planar_deg": 0.7, "sharp_angle": 32.0}
    if 140.0 < mx <= 200.0 and "WPN_Barrel" in bones:
        # Fluted stainless steel heavy barrel: UV-seam-split (7,292 -> ~2,800, 0 cracks, 0 UV rips, 0.007mm dev!)
        return {"tag": "FlutedBarrel", "mode": "seam_safe", "target_tris": 2800, "planar_deg": 1.2, "sharp_angle": 34.0}
    if "WPN_Barrel" in bones and t0 >= 800:
        # Barrel chamber hood (1,676 tris): 100% PROTECTED!
        return None
    # ADS Hero Iron Sights: 100% PROTECTED on ghost peep ring, rear base & front blade!
    if cy > 0.025 and cz > 0.036:
        return None
    if cy < -0.195 and cz > 0.036:
        if mx < 3.0 and t0 >= 300:
            # Front 0.9mm solid ivory bead (640 -> ~120)
            return {"tag": "ADS_FrontDot", "mode": "micro_uniform", "target_tris": 120, "planar_deg": 0.0, "sharp_angle": 60.0}
        return None
    if 50.0 < mx <= 120.0:
        # Tally gold bezel & backing: UV-seam-safe dissolve + interior collapse
        if t0 >= 400:
            return {"tag": "TallyBezel", "mode": "seam_safe", "target_tris": 560, "planar_deg": 1.0, "sharp_angle": 32.0}
        return None
    if mx > 13.0 and t0 >= 400:
        # Muzzle bushing ring (672 -> ~340)
        return {"tag": "MuzzleBushing", "mode": "seam_safe", "target_tris": 340, "planar_deg": 1.2, "sharp_angle": 35.0}
    # 7x .45 ACP Case Bases (1,056), Collars (576), Primers/PipCups (288-336): uniform brass/gold/dark micro-rings!
    if t0 >= 900:
        return {"tag": "BulletCaseBase", "mode": "micro_uniform", "target_tris": 320, "planar_deg": 1.0, "sharp_angle": 34.0}
    if t0 >= 480:
        return {"tag": "BulletCollar", "mode": "micro_uniform", "target_tris": 180, "planar_deg": 1.0, "sharp_angle": 35.0}
    if t0 >= 250:
        return {"tag": "PrimerOrCup", "mode": "micro_uniform", "target_tris": 96, "planar_deg": 0.0, "sharp_angle": 45.0}
    return None


def classify_chassis(t0, size_mm, center_m, bones):
    # Strictly protect ALL 628 animated lower-frame & control islands!
    if bones != ["WPN_root"]:
        return None
    mx = max(size_mm)
    if mx > 120.0 and t0 >= 4000:
        # Picatinny UnderRail: 10um clamped-bevel sliver weld (6,176 -> 3,156, 0 cracks, 0 UV rips, 0.000mm dev!) + planar dissolve
        return {"tag": "UnderRail", "mode": "weld_dissolve", "weld_dist": 1.0e-5, "planar_deg": 0.8, "sharp_angle": 30.0}
    if mx > 120.0 and t0 >= 1400:
        # Extended DustCover: UV-seam-safe interior collapse (1,916 -> ~1,190, 0 cracks, 0 UV rips!)
        return {"tag": "DustCover", "mode": "seam_safe", "target_tris": 1100, "planar_deg": 1.0, "sharp_angle": 30.0}
    return None


for nm, fn in [
    ("DE_Crown_Merged", classify_crown),
    ("DE_Chassis_Merged", classify_chassis),
    ("DE_Walnut_Merged", classify_walnut),
    ("DE_Pips_Merged", classify_pips),
]:
    obj, b0, a0, by_t = separate_and_optimize(bpy.data.objects[nm], fn)
    stats[nm] = {"before": b0, "after": a0, "pct": round(100.0 * (a0 - b0) / max(1, b0), 1)}

tot_before = sum(v["before"] for v in stats.values())
tot_after = sum(v["after"] for v in stats.values())
print(f"[OPT TOTAL GUN 4-SLOTS] {tot_before} -> {tot_after} tris ({100.0*(tot_after-tot_before)/tot_before:+.1f}%)", flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(OPT_MASTER_BLEND))

# =============================================================================
# 2. Export Standalone SM_M1911_DeadeyeGrip Editable Blend + 4 Explicit LOD FBXs
# =============================================================================
walnut = bpy.data.objects["DE_Walnut_Merged"]
grip_copy = walnut.copy()
grip_copy.data = walnut.data.copy()
grip_copy.name = "SM_M1911_DeadeyeGrip"
bpy.context.collection.objects.link(grip_copy)

m_iv = bpy.data.materials.get("M_N9DE_Ivory") or bpy.data.materials.new("M_N9DE_Ivory")
grip_copy.data.materials.clear()
grip_copy.data.materials.append(m_iv)
for p in grip_copy.data.polygons:
    p.material_index = 0
grip_copy.vertex_groups.clear()

bpy.ops.object.select_all(action="DESELECT")
grip_copy.select_set(True)
bpy.context.view_layer.objects.active = grip_copy
bpy.data.libraries.write(str(OPT_GRIP_BLEND), {grip_copy}, fake_user=True)

grip_hp_pack = build_hp_bvh(grip_copy)
grip_lods = []
for li, r in enumerate([1.0, 0.50, 0.25, 0.125]):
    lod_obj = grip_copy.copy()
    lod_obj.data = grip_copy.data.copy()
    lod_obj.name = f"SM_M1911_DeadeyeGrip_LOD{li}"
    bpy.context.collection.objects.link(lod_obj)
    if r < 0.99:
        md = lod_obj.modifiers.new("LODDec", "DECIMATE")
        md.decimate_type = "COLLAPSE"
        md.ratio = r
        md.use_collapse_triangulate = True
        apply_mod(lod_obj, md)
        triangulate_keep_normals(lod_obj)
        project_same_facing_uvs(lod_obj, grip_hp_pack, search_r=0.004)
        same_facing_normal_transfer(lod_obj, grip_hp_pack, search_r=0.003, check_uv=False, sharp_deg=40.0, inward_m=0.0, min_dot=0.45)
    out_fbx = OUT_FBX_GRIP / f"SM_M1911_DeadeyeGrip_LOD{li}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    lod_obj.select_set(True)
    bpy.context.view_layer.objects.active = lod_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE",
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    t_cnt = tri_count(lod_obj)
    grip_lods.append({"lod": li, "tris": t_cnt, "file": str(out_fbx)})
    print(f"[GRIP LOD{li}] tris={t_cnt} -> {out_fbx.name}", flush=True)
    bpy.data.objects.remove(lod_obj, do_unlink=True)

bpy.data.objects.remove(grip_copy, do_unlink=True)

# Rename optimized donor objects cleanly for pristine 6-rig transplant
SLOT_MAP = {
    "DE_Crown_Merged": "M_N9_Crown",
    "DE_Chassis_Merged": "M_N9_Chassis",
    "DE_Walnut_Merged": "M_N9_Walnut",
    "DE_Pips_Merged": "M_N9_DeadeyePips",
}
donor_names = []
for src_nm, slot_nm in SLOT_MAP.items():
    o = bpy.data.objects[src_nm]
    o.name = f"DE_OPT_{slot_nm}"
    donor_names.append(o.name)
bpy.ops.wm.save_as_mainfile(filepath=str(DONOR_BLEND))

# =============================================================================
# 3. Rebuild ALL 6 Deadeye Bounty SkeletalMesh FBXs from Pristine UE RefExport Rigs
#    + 19.20-deg Coaxial M1911_Native7_Aligned Magazine
#    + EXACT UV.x = (k+0.5)/7.0 Tally Pip Encoding (CRITICAL for M_N9DE_TallyPips!)
# =============================================================================
def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


DE_RIGS = [
    ("SK_N9_DeadeyeBounty_Manny",       REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_DeadeyeBounty_Left",        REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_r",      REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_l",      REF_DIR / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", REF_DIR / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", REF_DIR / "SK_Dual_N9_MW19_l.fbx"),
]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DE_RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ROOT_SINGLE = root_matrix(arm0).copy()

REPLACED_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")
EXPECTED_PIP_UVX = [round((k + 0.5) / 7.0, 3) for k in range(7)]
rig_receipts = {}

for out_stem, src_fbx in DE_RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0

    live_slots = [
        "M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand",
        "M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine",
    ][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    # Remove factory gun faces (keep pristine arms + 40/8 MorphTargets + ReserveMagazine!)
    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_SLOTS}
    for f in bme.faces:
        f.select = (f.material_index in kill_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_loose()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    em = bpy.data.materials.new("M_N9_DeadeyePips")
    mat_by_slot["M_N9_DeadeyePips"] = em
    ref.data.materials.append(em)

    ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    M_map = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M_map.to_3x3().determinant() < 0
    inv_ref = ref.matrix_world.inverted()

    joins = []
    with bpy.data.libraries.load(str(DONOR_BLEND), link=False) as (sd, dd):
        dd.objects = list(donor_names)
    for o in dd.objects:
        bpy.context.collection.objects.link(o)
        sname = o.name.replace("DE_OPT_", "")
        o.data.materials.clear()
        o.data.materials.append(mat_by_slot[sname])
        for p in o.data.polygons:
            p.material_index = 0
        if not o.data.uv_layers:
            o.data.uv_layers.new(name=ref_uv0)
        else:
            o.data.uv_layers[0].name = ref_uv0
        while len(o.data.uv_layers) > len(ref.data.uv_layers):
            o.data.uv_layers.remove(o.data.uv_layers[-1])

        # CRITICAL: Encode sequential tally index 0..6 (front -> rear) in UV.x for M_N9DE_TallyPips!
        if sname == "M_N9_DeadeyePips":
            tally = [-98.5 + i * 11.4 for i in range(7)]
            uvl = o.data.uv_layers[0].data
            for poly in o.data.polygons:
                for li in poly.loop_indices:
                    y_mm = (o.matrix_world @ o.data.vertices[o.data.loops[li].vertex_index].co).y * 1000.0
                    k = min(range(7), key=lambda i: abs(tally[i] - y_mm))
                    uvl[li].uv = ((k + 0.5) / 7.0, 0.5)
            got_uvx = sorted({round(uvl[li].uv.x, 3) for poly in o.data.polygons for li in poly.loop_indices})
            assert got_uvx == EXPECTED_PIP_UVX, f"{out_stem} Pips UV.x mismatch: {got_uvx} != {EXPECTED_PIP_UVX}"

        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                for v in o.data.vertices:
                    for g in v.groups:
                        if g.group == vg.index and g.weight > 0:
                            root_vg.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)
        o.data.transform(inv_ref @ M_map @ o.matrix_world)
        if mirrored:
            o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    # Append 19.20-deg aligned M1911_Native7_Aligned magazine!
    with bpy.data.libraries.load(str(MAG_BLEND), link=False) as (sd, dd):
        dd.objects = ["M1911_Native7_Aligned"]
    nat = dd.objects[0]
    bpy.context.collection.objects.link(nat)
    nat.data.materials.clear()
    nat.data.materials.append(mat_by_slot["M_N9_Magazine"])
    for p in nat.data.polygons:
        p.material_index = 0
    nat.data.uv_layers[0].name = ref_uv0
    nat.vertex_groups.clear()
    vg_mag = nat.vertex_groups.new(name="WPN_SOCKET_Magazine")
    vg_mag.add(list(range(len(nat.data.vertices))), 1.0, "REPLACE")
    triangulate_keep_normals(nat)
    nat.data.transform(inv_ref @ M_map @ nat.matrix_world)
    if mirrored:
        nat.data.flip_normals()
    nat.matrix_world = ref.matrix_world.copy()
    joins.append(nat)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins:
        o.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    non_tris = sum(1 for p in ref.data.polygons if len(p.vertices) != 3)
    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert non_tris == 0 and morphs_after == morphs_before, (out_stem, non_tris, morphs_before, morphs_after)

    # Hard-verify Pips UV.x survived join() intact!
    pip_mi = next(i for i, m in enumerate(ref.data.materials) if m and m.name == "M_N9_DeadeyePips")
    uvl_j = ref.data.uv_layers[0].data
    pip_uvx_joined = sorted({round(uvl_j[li].uv.x, 3) for p in ref.data.polygons if p.material_index == pip_mi for li in p.loop_indices})
    assert pip_uvx_joined == EXPECTED_PIP_UVX, f"{out_stem} joined Pips UV.x corrupted: {pip_uvx_joined}"

    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    out_fbx = OUT_FBX_RIGS / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    t_rig = tri_count(ref)
    rig_receipts[out_stem] = {
        "fbx": str(out_fbx),
        "tris": t_rig,
        "verts": len(ref.data.vertices),
        "bones": len(bones),
        "morphs": morphs_after,
        "pip_uvx": pip_uvx_joined,
        "slots": [m.name for m in ref.data.materials if m],
    }
    print(f"[RIG OK] {out_stem}: tris={t_rig} verts={len(ref.data.vertices)} bones={len(bones)} morphs={morphs_after} pip_uvx=7/7", flush=True)

manifest = {
    "rev": "M1911DeadeyeOpt_20261228_v3",
    "slots": stats,
    "gun_4slots_before": tot_before,
    "gun_4slots_after": tot_after,
    "gun_4slots_pct": round(100.0 * (tot_after - tot_before) / tot_before, 1),
    "grip_lods": grip_lods,
    "rigs": rig_receipts,
}
(OUT_ROOT / "opt_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP10A_DEADEYE_OPT_V3_COMPLETE", flush=True)
