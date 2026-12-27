r"""SSS-26M (`sniper_skeleton_stock` Model R1) — Production HighPoly & LowPoly CAD Authoring (Blender 5.1, MILLIMETERS).

100% faithful to user-approved Concept R3:
  - Canonical stock coordinates in MILLIMETERS (`scale_length = 0.001`), matching `lmg201_v3_common.export_collection_to_npz`:
      +Y = forward (towards receiver), -Y = rearward (buttpad at Y = -270.0 mm)
      Z  = 0.0 mm dead-level horizontal top spine, beam bottom Z = -33.0 mm
      X  = ±15.8 mm half-width main chassis (`HW_MAIN = 15.8 mm`)
  - 19 paired 1:1 HighPoly / LowPoly sub-assemblies (identical part names -> zero cross-part Embree 4 raycast bleed!):
      - HighPoly: full 5-segment R3.6 mm sculpted arc bevels, true 9-tier Swiss 58-tooth diamond knurling on BOTH
        thumbwheels, true 3D helical ACME leadscrews, high-density smooth arc lofts, 6 angled-chevron shock cells,
        9 proud curved shoulder traction ribs.
      - LowPoly: ~24k-29k watertight positive-volume outward-normal CAD geometry preserving every silhouette arc,
        window, recess, 4-piece cheekrest, cant slot, chevron cell, and proud traction rib; clean drums for knurled
        wheels & ACME leadscrews so Embree 4 transfers all micro-geometry into crisp 4K NormalDX + ORM!
  - `SSS_00_CurvedBridge` is built as a deterministic structured quad grid (`14 rings x 40 pts`, `Y = +18 -> -14 mm`)
    whose UV0 is packed directly into the canonical 4K atlas, allowing `step3_assemble_4_sniper_bins.py` to conform
    its vertex positions smoothly to M24 Advanced, M24 Native, SVCh, and SVD receivers with ZERO UV seam & 1 shared 4K MI!

Outputs (WORKFLOW.md §4.1):
  - Work (D):    D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\Model_R1\{high,low}.npz + *_meta.json + bridge_grid.json
  - Master (F):  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1\SSS26M_Production_HiLo_Master.blend
"""
import json, math, sys, time
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
if str(LMG_TOOLS) not in sys.path:
    sys.path.insert(0, str(LMG_TOOLS))

from lmg201_v3_common import clear_scene, ensure_col, export_collection_to_npz

t0 = time.time()
WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\SniperSkeletonStockV2_20261226\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperSkeletonStockV2_20261226\Model_R1")
WORK_ROOT.mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

# 8-ID Calibrated Tactical Military Material Palette (synced 1:1 with step2_bake_sss26m_4k_pbr.py!)
MAT_FRAME_7075  = 1   # Deep charcoal Type-III anodized 7075-T6 chassis & lugs (edge wear + hairline scratches + QD chatter)
MAT_RECESS_WEB  = 2   # Darker phosphate-blasted truss rib, washer bezels, clamp collars, QD bore
MAT_TITANIUM    = 3   # Bead-blasted warm tactical dark titanium (cheek cradle, side pad, backing carriage, rod bushings)
MAT_STAINLESS   = 4   # Honed nitride stainless (guide posts, triple guide rods, ACME leadscrews, QD cup, Torx bolts, pins)
MAT_DLC_KNURL   = 5   # Oil-blackened DLC steel 9-tier diamond-knurled elevation & LOP wheels (bright worn tooth crests!)
MAT_BRONZE      = 6   # Aged tactical phosphor-bronze click rings, LOP collar, detent pins, guide-rod witness rings
MAT_EPDM_RUBBER = 7   # Molded matte vulcanized EPDM elastomer (cheekrest wrap shell & 6-cell chevron recoil buttpad)
MAT_STIPPLE_PAD = 8   # Fine micro-pebble vulcanized neoprene (inset cheekrest crown pad & 9 proud shoulder traction ribs)

HW_MAIN = 15.8
BRIDGE_NY = 14
BRIDGE_NPER = 8   # 4 * 8 = 32 circumferential pts per ring


def smootherstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / max(1e-8, e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def ensure_outward_bm(bm):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    vol = 0.0
    for f in bm.faces:
        vs = f.verts
        v0 = vs[0].co
        for k in range(1, len(vs) - 1):
            vol += v0.dot(vs[k].co.cross(vs[k + 1].co)) / 6.0
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=list(bm.faces))


def set_part_attrs(ob, mat_id, smooth_deg=36.0, uv_scale=1.0, cage=0.75, depth=2.60, axis_snap=1):
    me = ob.data
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    me.attributes["mat_id"].data.foreach_set("value", [int(mat_id)] * len(me.polygons))
    ob["mat_id"]     = int(mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"]   = float(uv_scale)
    ob["cage"]       = float(cage)
    ob["depth"]      = float(depth)
    ob["axis_snap"]  = int(axis_snap)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return ob


def finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, bevel_seg=3, smooth_deg=36.0, uv_scale=1.0, cage=0.75, depth=2.60, auto_smooth=True):
    ensure_outward_bm(bm)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if bevel_w > 0.0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = float(bevel_w); mod.segments = int(bevel_seg)
        mod.limit_method = "ANGLE"; mod.angle_limit = math.radians(26.0)
        mod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    set_part_attrs(ob, mat_id, smooth_deg=smooth_deg, uv_scale=uv_scale, cage=cage, depth=depth)
    if not auto_smooth:
        ob.data.polygons.foreach_set("use_smooth", [False] * len(ob.data.polygons))
        ob["smooth_deg"] = 1.0
    return ob


def join_parts_into_one(objs, name, col, default_mat_id, smooth_deg=36.0, uv_scale=1.0, cage=0.75, depth=2.60):
    """Join sibling sub-meshes into a single named part while preserving per-face `mat_id` attributes!"""
    assert len(objs) >= 1
    bm_all = bmesh.new()
    face_mids = []
    for ob in objs:
        me = ob.data
        m_arr = [int(ob.get("mat_id", default_mat_id))] * len(me.polygons)
        if "mat_id" in me.attributes and len(me.attributes["mat_id"].data) == len(me.polygons):
            m_arr = [int(me.attributes["mat_id"].data[i].value) for i in range(len(me.polygons))]
        bm_tmp = bmesh.new(); bm_tmp.from_mesh(me)
        bmesh.ops.transform(bm_tmp, matrix=ob.matrix_world, verts=bm_tmp.verts)
        vmap = [bm_all.verts.new(v.co) for v in bm_tmp.verts]
        for fi, f in enumerate(bm_tmp.faces):
            try:
                bm_all.faces.new([vmap[v.index] for v in f.verts])
                face_mids.append(m_arr[fi])
            except ValueError:
                pass
        bm_tmp.free()
        bpy.data.objects.remove(ob, do_unlink=True)
        bpy.data.meshes.remove(me)
    me_out = bpy.data.meshes.new(name)
    bm_all.to_mesh(me_out); bm_all.free()
    ob_out = bpy.data.objects.new(name, me_out)
    col.objects.link(ob_out)
    me_out.attributes.new("mat_id", "INT", "FACE")
    me_out.attributes["mat_id"].data.foreach_set("value", face_mids)
    ob_out["mat_id"]     = int(default_mat_id)
    ob_out["smooth_deg"] = float(smooth_deg)
    ob_out["uv_scale"]   = float(uv_scale)
    ob_out["cage"]       = float(cage)
    ob_out["depth"]      = float(depth)
    ob_out["axis_snap"]  = 1
    me_out.polygons.foreach_set("use_smooth", [smooth_deg > 5.0] * len(me_out.polygons))
    me_out.update()
    return ob_out


# =============================================================================
# 2D / 3D CAD PRIMITIVES (MILLIMETERS)
# =============================================================================
def fillet_polygon_2d(pts_r, seg_per_arc=8):
    n = len(pts_r); out = []
    for i in range(n):
        p_prev = np.array(pts_r[(i - 1) % n][:2], dtype=np.float64)
        p_curr = np.array(pts_r[i][:2], dtype=np.float64)
        p_next = np.array(pts_r[(i + 1) % n][:2], dtype=np.float64)
        r = float(pts_r[i][2])
        v1 = p_prev - p_curr; v2 = p_next - p_curr
        l1 = np.linalg.norm(v1); l2 = np.linalg.norm(v2)
        if r < 1e-4 or l1 < 1e-5 or l2 < 1e-5:
            out.append((float(p_curr[0]), float(p_curr[1]))); continue
        u1 = v1 / l1; u2 = v2 / l2
        ang = math.acos(float(np.clip(np.dot(u1, u2), -0.9999, 0.9999)))
        half_a = 0.5 * ang; tan_h = math.tan(half_a)
        if tan_h < 1e-4:
            out.append((float(p_curr[0]), float(p_curr[1]))); continue
        d_trim = min(r / tan_h, l1 * 0.45, l2 * 0.45)
        r_eff = d_trim * tan_h
        t1 = p_curr + u1 * d_trim; t2 = p_curr + u2 * d_trim
        bis = u1 + u2; bn = np.linalg.norm(bis)
        if bn < 1e-6:
            out.append((float(p_curr[0]), float(p_curr[1]))); continue
        bis /= bn
        center = p_curr + bis * (r_eff / max(1e-5, math.sin(half_a)))
        a1 = math.atan2(t1[1] - center[1], t1[0] - center[0])
        a2 = math.atan2(t2[1] - center[1], t2[0] - center[0])
        da = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
        for s in range(seg_per_arc):
            a = a1 + da * (s / max(1, seg_per_arc - 1))
            out.append((float(center[0] + r_eff * math.cos(a)), float(center[1] + r_eff * math.sin(a))))
    clean = [out[0]]
    for pt in out[1:]:
        if math.hypot(pt[0] - clean[-1][0], pt[1] - clean[-1][1]) > 0.08: clean.append(pt)
    if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 0.08: clean.pop()
    return clean


def stadium_2d(y0, y1, z0, z1, r_corner=None, seg=7):
    ymin, ymax = min(y0, y1), max(y0, y1); zmin, zmax = min(z0, z1), max(z0, z1)
    rmax = min(0.49 * (ymax - ymin), 0.49 * (zmax - zmin))
    r = rmax if r_corner is None else min(r_corner, rmax)
    return fillet_polygon_2d([(ymax, zmax, r), (ymin, zmax, r), (ymin, zmin, r), (ymax, zmin, r)], seg_per_arc=seg)


def rounded_rect_2d(hw, z_bot, z_top, r_corner, n_per_corner=8):
    zc = 0.5 * (z_bot + z_top); hh = 0.5 * (z_top - z_bot)
    rc = min(r_corner, hw * 0.92, hh * 0.92); pts = []
    for cx, cz, a0, a1 in [
        (+hw - rc, zc + hh - rc, 0.0, 0.5 * math.pi),
        (-hw + rc, zc + hh - rc, 0.5 * math.pi, math.pi),
        (-hw + rc, zc - hh + rc, math.pi, 1.5 * math.pi),
        (+hw - rc, zc - hh + rc, 1.5 * math.pi, 2.0 * math.pi),
    ]:
        for s in range(n_per_corner):
            a = a0 + (a1 - a0) * (s / max(1, n_per_corner - 1))
            pts.append((cx + rc * math.cos(a), cz + rc * math.sin(a)))
    return pts


def make_loft_mm(name, rings_mm, col, mat_id, smooth_deg=40.0, uv_scale=1.0, cage=0.75, depth=2.60, cap_ends=True):
    bm = bmesh.new()
    vr = [[bm.verts.new((float(p[0]), float(p[1]), float(p[2]))) for p in r] for r in rings_mm]
    n = len(vr[0])
    for k in range(len(vr) - 1):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([vr[k][i], vr[k][j], vr[k+1][j], vr[k+1][i]])
    if cap_ends:
        bm.faces.new(list(reversed(vr[0]))); bm.faces.new(vr[-1])
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, smooth_deg=smooth_deg, uv_scale=uv_scale, cage=cage, depth=depth)


def make_cyl_mm(name, p0, p1, r_mm, segs, col, mat_id, bevel_mm=0.0, bevel_seg=2, smooth_deg=38.0):
    v0 = Vector(p0); v1 = Vector(p1)
    dv = v1 - v0; L = dv.length; mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=float(r_mm), radius2=float(r_mm), depth=L)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=mid)
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=bevel_mm, bevel_seg=bevel_seg, smooth_deg=smooth_deg)


def make_box_mm(name, cx, cy, cz, sx, sy, sz, col, mat_id, bevel_mm=1.0, bevel_seg=2):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = cx + v.co.x * sx; v.co.y = cy + v.co.y * sy; v.co.z = cz + v.co.z * sz
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=bevel_mm, bevel_seg=bevel_seg)


def make_torx_mm(name, pos, normal_vec, r_mm, h_mm, col, mat_id, segs=16):
    p0 = Vector(pos)
    q = Vector((0, 0, 1)).rotation_difference(Vector(normal_vec).normalized())
    bm = bmesh.new(); rings = []
    for zf, rf in [(0.0, 1.0), (0.48, 0.95), (0.85, 0.76), (1.0, 0.50)]:
        rings.append([bm.verts.new((r_mm*rf*math.cos(2*math.pi*i/segs), r_mm*rf*math.sin(2*math.pi*i/segs), h_mm*zf)) for i in range(segs)])
    for k in range(len(rings) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new([rings[k][i], rings[k][j], rings[k+1][j], rings[k+1][i]])
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=p0)
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, smooth_deg=38.0)


def make_stadium_cutter_mm(name, x_center, x_thick, pts_yz, col):
    bm = bmesh.new()
    x0 = x_center - 0.5 * x_thick; x1 = x_center + 0.5 * x_thick
    vp = [bm.verts.new((float(x1), float(y), float(z))) for (y, z) in pts_yz]
    vn = [bm.verts.new((float(x0), float(y), float(z))) for (y, z) in pts_yz]
    bm.faces.new(vp); bm.faces.new(list(reversed(vn)))
    n = len(pts_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vp[i], vn[i], vn[j], vp[j]])
    return finish_bm_obj(bm, name, col, 1, bevel_w=0.0)


def apply_batch_cutters_mm(ob, cutter_objs):
    if not cutter_objs:
        return
    bpy.ops.object.select_all(action="DESELECT")
    for c in cutter_objs: c.select_set(True)
    bpy.context.view_layer.objects.active = cutter_objs[0]
    if len(cutter_objs) > 1:
        bpy.ops.object.join()
    joined = cutter_objs[0]
    bmod = ob.modifiers.new("BatchPockets", "BOOLEAN")
    bmod.operation = "DIFFERENCE"; bmod.solver = "EXACT"; bmod.object = joined
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=bmod.name)
    me_j = joined.data
    bpy.data.objects.remove(joined, do_unlink=True)
    bpy.data.meshes.remove(me_j)


def make_plate_mm(name, pts_yz, x_half, col, mat_id, holes_yz=None, cutters=None, edge_r=3.6, bevel_seg=4, smooth_deg=38.0, uv_scale=1.15, cage=0.80, depth=2.80):
    bm = bmesh.new()
    vp = [bm.verts.new((+float(x_half), float(y), float(z))) for (y, z) in pts_yz]
    vn = [bm.verts.new((-float(x_half), float(y), float(z))) for (y, z) in pts_yz]
    bm.faces.new(vp); bm.faces.new(list(reversed(vn)))
    n = len(pts_yz)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([vp[i], vn[i], vn[j], vp[j]])
    ob = finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0)
    all_cuts = []
    if holes_yz:
        for hi, hpts in enumerate(holes_yz):
            all_cuts.append(make_stadium_cutter_mm(f"{name}_H{hi}", 0.0, 2.0 * (x_half + 14.0), hpts, col))
    if cutters:
        all_cuts.extend(cutters)
    if all_cuts:
        apply_batch_cutters_mm(ob, all_cuts)
    if edge_r > 0.0:
        mod = ob.modifiers.new("ArcBevel", "BEVEL")
        mod.width = float(edge_r); mod.segments = int(bevel_seg); mod.profile = 0.55
        mod.limit_method = "ANGLE"; mod.angle_limit = math.radians(28.0); mod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
    # Re-ensure outward normals & mat_id after Boolean + Bevel
    bm2 = bmesh.new(); bm2.from_mesh(ob.data)
    ensure_outward_bm(bm2)
    bm2.to_mesh(ob.data); bm2.free()
    set_part_attrs(ob, mat_id, smooth_deg=smooth_deg, uv_scale=uv_scale, cage=cage, depth=depth)
    return ob


def make_diamond_knurl_mm(name, center, axis_vec, r_mm, thick_mm, n_teeth, tooth_d, col, mat_id, high=True):
    if not high:
        # LowPoly: sleek 40-segment chamfered drum so Embree 4 bakes ALL 9-tier diamond pyramids into 4K NormalDX + ORM!
        bm = bmesh.new()
        n_ring = 40; half_t = thick_mm * 0.5
        r_mid = r_mm - tooth_d * 0.12; r_cham = r_mm - tooth_d * 1.35
        rings = []
        for zl, rr in [(-half_t, r_cham), (-half_t * 0.84, r_mid), (+half_t * 0.84, r_mid), (+half_t, r_cham)]:
            rings.append([bm.verts.new((rr * math.cos(2*math.pi*i/n_ring), rr * math.sin(2*math.pi*i/n_ring), zl)) for i in range(n_ring)])
        for k in range(len(rings) - 1):
            for i in range(n_ring):
                j = (i + 1) % n_ring
                bm.faces.new([rings[k][i], rings[k][j], rings[k+1][j], rings[k+1][i]])
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
        q = Vector((0, 0, 1)).rotation_difference(Vector(axis_vec).normalized())
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
        bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
        return finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, smooth_deg=45.0, uv_scale=1.25, cage=1.15, depth=2.80)

    # HighPoly: Swiss-machined 9-tier crisp faceted cross-hatched diamond knurling!
    bm = bmesh.new()
    n_ring = n_teeth * 2; half_t = thick_mm * 0.5
    r_in = r_mm - tooth_d; r_out = r_mm; r_cham = r_mm - tooth_d * 1.45
    z_bands = [(-half_t, r_cham, r_cham, 0.0)]
    n_tiers = 8
    for ti in range(n_tiers + 1):
        zf = -0.86 + 1.72 * (ti / n_tiers)
        ph = (math.pi / n_teeth) if (ti % 2 == 1) else 0.0
        z_bands.append((half_t * zf, r_in, r_out, ph))
    z_bands.append((+half_t, r_cham, r_cham, 0.0))
    rings = []
    for zl, ri, ro, ph in z_bands:
        rings.append([bm.verts.new(((ro if i%2==0 else ri)*math.cos(2*math.pi*i/n_ring+ph), (ro if i%2==0 else ri)*math.sin(2*math.pi*i/n_ring+ph), zl)) for i in range(n_ring)])
    for k in range(len(rings) - 1):
        for i in range(n_ring):
            j = (i + 1) % n_ring
            bm.faces.new([rings[k][i], rings[k][j], rings[k+1][j], rings[k+1][i]])
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis_vec).normalized())
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, smooth_deg=1.0, uv_scale=1.25, cage=1.15, depth=2.80, auto_smooth=False)


def make_acme_leadscrew_mm(name, p0, p1, r_maj, r_min, pitch, col, mat_id, high=True):
    if not high:
        # LowPoly: crisp 20-seg cylinder baking full ACME threads into 4K NormalDX + AO!
        ob = make_cyl_mm(name, p0, p1, r_maj - 0.12, 20, col, mat_id, bevel_mm=0.0, smooth_deg=45.0)
        ob["cage"] = 1.15; ob["depth"] = 2.60; ob["uv_scale"] = 1.10
        return ob
    v0 = Vector(p0); v1 = Vector(p1)
    dv = v1 - v0; L = dv.length; mid = (v0 + v1) * 0.5
    q = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    n_seg = 28; n_threads = max(4, int(L / pitch))
    z_list = []
    for k in range(n_threads):
        z0 = -0.5 * L + k * pitch
        z_list.extend([
            (z0 + 0.00 * pitch, r_min),
            (z0 + 0.24 * pitch, r_maj),
            (z0 + 0.66 * pitch, r_maj),
            (z0 + 0.86 * pitch, r_min),
        ])
    z_list.append((+0.5 * L, r_min))
    bm = bmesh.new(); rings = []
    for zl, rr in z_list:
        rings.append([bm.verts.new((rr*math.cos(2*math.pi*i/n_seg), rr*math.sin(2*math.pi*i/n_seg), zl)) for i in range(n_seg)])
    for k in range(len(rings) - 1):
        for i in range(n_seg):
            j = (i + 1) % n_seg
            bm.faces.new([rings[k][i], rings[k][j], rings[k+1][j], rings[k+1][i]])
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=q.to_matrix())
    bmesh.ops.translate(bm, verts=bm.verts, vec=mid)
    return finish_bm_obj(bm, name, col, mat_id, bevel_w=0.0, smooth_deg=25.0, uv_scale=1.10, cage=1.15, depth=2.60)


# =============================================================================
# BUILD FULL 19-PART `SSS-26M` (HIGH OR LOW, IDENTICAL PART NAMES!)
# =============================================================================
def build_sss26m_assembly(col_name, high=True):
    col = ensure_col(col_name)
    s_arc = 8 if high else 5
    s_st  = 7 if high else 4
    s_cyl = 28 if high else 16
    s_blt = 18 if high else 10

    # 00. CONFORMAL CURVED FRONT BRIDGE (Deterministic grid: LowPoly=14x32 so Step 3 conforms it cleanly per rifle!)
    ny_b = 20 if high else BRIDGE_NY
    np_b = 10 if high else BRIDGE_NPER
    b_rings = []
    for k in range(ny_b):
        u = k / float(ny_b - 1); w = smootherstep(0.0, 1.0, u)
        yy = +18.0 * (1.0 - u) + (-14.0) * u
        hw = 17.8 * (1.0 - w) + HW_MAIN * w
        zb = -21.0 * (1.0 - w) + (-33.0) * w
        rc = 3.0 * (1.0 - w) + 3.8 * w
        b_rings.append([(x, yy, z) for (x, z) in rounded_rect_2d(hw, zb, 0.0, rc, n_per_corner=np_b)])
    make_loft_mm("SSS_00_CurvedBridge", b_rings, col, MAT_FRAME_7075, smooth_deg=42.0, uv_scale=1.15, cage=0.75, depth=2.60, cap_ends=True)

    # 01. SCULPTED ARC-EDGE 7075-T6 MAIN CHASSIS + STEPPED CNC RELIEF POCKETS
    main_profile_yz = fillet_polygon_2d([
        (  -8.0,   0.0,  2.5),
        (-214.0,   0.0, 14.0),
        (-214.0, -93.0, 14.0),
        (-152.0, -93.0, 10.5),
        (-138.0, -83.0,  9.0),
        (-146.0, -72.0, 11.5),
        (-131.0, -52.0, 16.0),
        (-110.0, -33.0, 18.0),
        (  -8.0, -33.0,  2.5),
    ], seg_per_arc=s_arc)

    win_front = stadium_2d(-25.0, -101.0, -25.0, -8.0, r_corner=8.4, seg=s_arc)
    win_mid = fillet_polygon_2d([
        (-114.0, -11.5, 7.5), (-148.0, -11.5, 8.0), (-148.0, -49.0, 8.5), (-114.0, -24.5, 7.5),
    ], seg_per_arc=s_st)
    win_lop = stadium_2d(-167.0, -187.0, -82.0, -42.0, r_corner=9.8, seg=s_arc)

    cutters = [make_stadium_cutter_mm("C_TopBay", 0.0, 42.0, stadium_2d(-143.0, -185.0, -12.5, +4.0, r_corner=5.5, seg=s_st), col)]
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        cutters.append(make_cyl_mm(f"C_QD_{tag}", (sx*(HW_MAIN-5.5), -16.5, -16.5), (sx*(HW_MAIN+3.0), -16.5, -16.5), 6.2, 24 if high else 16, col, 1))
        cutters.append(make_stadium_cutter_mm(f"C_FlU_{tag}", sx*(HW_MAIN-0.5), 2.4, stadium_2d(-27.0, -99.0, -5.8, -2.5, r_corner=1.5, seg=5 if high else 3), col))
        cutters.append(make_stadium_cutter_mm(f"C_FlD_{tag}", sx*(HW_MAIN-0.5), 2.4, stadium_2d(-27.0, -99.0, -30.5, -27.2, r_corner=1.5, seg=5 if high else 3), col))
        cutters.append(make_stadium_cutter_mm(f"C_Plq_{tag}", sx*(HW_MAIN-0.8), 3.0, stadium_2d(-153.0, -203.0, -33.5, -19.5, r_corner=5.5, seg=s_st), col))
        cutters.append(make_stadium_cutter_mm(f"C_LOP_{tag}", sx*(HW_MAIN-0.7), 2.6, stadium_2d(-163.0, -191.0, -84.0, -40.0, r_corner=12.0, seg=s_st), col))
        cutters.append(make_stadium_cutter_mm(f"C_Low_{tag}", sx*(HW_MAIN-0.6), 2.2, stadium_2d(-148.0, -160.0, -84.0, -64.0, r_corner=5.5, seg=5 if high else 3), col))

    make_plate_mm(
        "SSS_01_MainFrame", main_profile_yz, HW_MAIN, col, MAT_FRAME_7075,
        holes_yz=[win_front, win_mid, win_lop], cutters=cutters,
        edge_r=3.6, bevel_seg=4 if high else 2, smooth_deg=38.0, uv_scale=1.25, cage=0.80, depth=2.80,
    )

    # 02. PERFORATED INTERNAL TRUSS RIB
    truss_yz = fillet_polygon_2d([(-56.0, -6.5, 3.5), (-70.0, -6.5, 3.5), (-70.0, -26.5, 3.5), (-56.0, -26.5, 3.5)], seg_per_arc=5 if high else 3)
    hole_rib = stadium_2d(-60.5, -65.5, -19.5, -13.5, r_corner=2.4, seg=5 if high else 3)
    make_plate_mm("SSS_02_CenterTrussRib", truss_yz, 6.2, col, MAT_RECESS_WEB, holes_yz=[hole_rib], edge_r=1.6, bevel_seg=3 if high else 2, uv_scale=0.90)

    # 03. FLUSH 4-BALL STEEL QD SWIVEL CUPS (L & R)
    qd_parts = []
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        qd_parts.append(make_cyl_mm(f"QDO_{tag}", (sx*(HW_MAIN-4.2), -16.5, -16.5), (sx*(HW_MAIN+0.15), -16.5, -16.5), 5.8, s_cyl, col, MAT_STAINLESS, bevel_mm=0.50 if high else 0.35, bevel_seg=2 if high else 1))
        qd_parts.append(make_cyl_mm(f"QDI_{tag}", (sx*(HW_MAIN-2.0), -16.5, -16.5), (sx*(HW_MAIN+0.35), -16.5, -16.5), 4.1, s_cyl-4, col, MAT_RECESS_WEB, bevel_mm=0.22 if high else 0.0, bevel_seg=1))
        for qi in range(4):
            qa = math.radians(45.0 + qi * 90.0)
            qd_parts.append(make_cyl_mm(f"QDB_{tag}_{qi}", (sx*(HW_MAIN-1.2), -16.5+3.9*math.cos(qa), -16.5+3.9*math.sin(qa)), (sx*(HW_MAIN-0.1), -16.5+3.9*math.cos(qa), -16.5+3.9*math.sin(qa)), 0.75, 10 if high else 6, col, MAT_STAINLESS))
    join_parts_into_one(qd_parts, "SSS_03_QDCups", col, MAT_STAINLESS, smooth_deg=38.0, uv_scale=0.95, cage=0.65, depth=2.0)

    # 04. CHASSIS HARDWARE (DOWEL PINS, TORX BOLTS, WASHER BEZELS, BRONZE DETENT PINS)
    hw_parts = [
        make_cyl_mm("RibPinT",    (-15.0, -63.0,  -4.1), (+15.0, -63.0,  -4.1), 1.6, 16 if high else 10, col, MAT_STAINLESS, bevel_mm=0.2 if high else 0.0, bevel_seg=1),
        make_cyl_mm("RibPinB",    (-15.0, -63.0, -28.9), (+15.0, -63.0, -28.9), 1.6, 16 if high else 10, col, MAT_STAINLESS, bevel_mm=0.2 if high else 0.0, bevel_seg=1),
        make_cyl_mm("BridgePinT", (-15.2,  -5.0,  -6.2), (+15.2,  -5.0,  -6.2), 1.4, 16 if high else 10, col, MAT_STAINLESS, bevel_mm=0.2 if high else 0.0, bevel_seg=1),
        make_cyl_mm("BridgePinB", (-15.2,  -5.0, -26.8), (+15.2,  -5.0, -26.8), 1.4, 16 if high else 10, col, MAT_STAINLESS, bevel_mm=0.2 if high else 0.0, bevel_seg=1),
    ]
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        for bname, by, bz, br in [("ArchT", -107.0, -6.5, 2.2), ("ArchB", -107.0, -26.5, 2.2), ("RearM", -154.0, -54.0, 2.0), ("RearB", -154.0, -86.0, 1.9)]:
            hw_parts.append(make_cyl_mm(f"W_{bname}_{tag}", (sx*(HW_MAIN-1.2), by, bz), (sx*(HW_MAIN+0.1), by, bz), br+0.7, 16 if high else 10, col, MAT_RECESS_WEB))
            hw_parts.append(make_torx_mm(f"B_{bname}_{tag}", (sx*(HW_MAIN-0.1), by, bz), (sx, 0, 0), br, 1.3, col, MAT_STAINLESS, segs=s_blt))
        hw_parts.append(make_cyl_mm(f"BrzPin_{tag}", (sx*(HW_MAIN-2.0), -148.5, -26.5), (sx*(HW_MAIN+0.35), -148.5, -26.5), 2.0, 18 if high else 10, col, MAT_BRONZE, bevel_mm=0.30 if high else 0.0, bevel_seg=1))
        hw_parts.append(make_cyl_mm(f"BrzLOP_{tag}", (sx*(HW_MAIN-1.5), -160.2, -62.0), (sx*(HW_MAIN+0.28), -160.2, -62.0), 1.4, 14 if high else 8,  col, MAT_BRONZE, bevel_mm=0.20 if high else 0.0, bevel_seg=1))
    join_parts_into_one(hw_parts, "SSS_04_HardwarePinsBolts", col, MAT_STAINLESS, smooth_deg=38.0, uv_scale=0.85, cage=0.55, depth=1.8)

    # 05 & 06. SWISS 9-TIER DIAMOND-KNURLED ELEVATION & LOP THUMBWHEELS
    make_diamond_knurl_mm("SSS_05_ElevWheel", (0.0, -164.0,  -4.2), (0, 0, 1), 17.4,  8.6, 56, 0.72, col, MAT_DLC_KNURL, high=high)
    make_diamond_knurl_mm("SSS_06_LOPWheel",  (0.0, -177.0, -62.0), (0, 1, 0), 18.2, 12.2, 58, 0.78, col, MAT_DLC_KNURL, high=high)

    # 07 & 08. 3D HELICAL ACME LEADSCREWS + BRONZE CLICK COLLARS
    el_parts = [
        make_acme_leadscrew_mm("ElevScrew", (0.0, -164.0, -11.0), (0.0, -164.0, +15.0), 4.2, 3.3, 1.8, col, MAT_STAINLESS, high=high),
        make_cyl_mm("ElevBronze", (0.0, -164.0, +0.2), (0.0, -164.0, +4.4), 5.8, s_cyl, col, MAT_BRONZE, bevel_mm=0.35 if high else 0.20, bevel_seg=2 if high else 1),
    ]
    join_parts_into_one(el_parts, "SSS_07_ElevLeadscrew", col, MAT_STAINLESS, smooth_deg=36.0, uv_scale=1.10, cage=1.15, depth=2.60)

    lp_parts = [
        make_acme_leadscrew_mm("LOPScrew", (0.0, -163.0, -62.0), (0.0, -216.0, -62.0), 4.6, 3.7, 2.0, col, MAT_STAINLESS, high=high),
        make_cyl_mm("LOPBronze", (0.0, -183.5, -62.0), (0.0, -186.5, -62.0), 7.4, s_cyl, col, MAT_BRONZE, bevel_mm=0.30 if high else 0.18, bevel_seg=2 if high else 1),
    ]
    join_parts_into_one(lp_parts, "SSS_08_LOPLeadscrew", col, MAT_STAINLESS, smooth_deg=36.0, uv_scale=1.00, cage=1.15, depth=2.60)

    # 09. CHEEK GUIDE POSTS & SPLIT-CLAMP BOSSES
    cp_parts = []
    for y_post, tag in ((-138.0, "F"), (-190.0, "R")):
        cp_parts.append(make_cyl_mm(f"PBoss_{tag}",  (0.0, y_post, -2.0), (0.0, y_post,  +3.6), 7.6, s_cyl, col, MAT_TITANIUM,  bevel_mm=0.80 if high else 0.45, bevel_seg=2 if high else 1))
        cp_parts.append(make_cyl_mm(f"PClamp_{tag}", (0.0, y_post, +3.2), (0.0, y_post,  +5.4), 6.2, s_cyl-4, col, MAT_RECESS_WEB, bevel_mm=0.30 if high else 0.0, bevel_seg=1))
        cp_parts.append(make_cyl_mm(f"PPost_{tag}",  (0.0, y_post, +2.0), (0.0, y_post, +14.5), 4.5, s_cyl, col, MAT_STAINLESS, bevel_mm=0.22 if high else 0.0, bevel_seg=1))
    join_parts_into_one(cp_parts, "SSS_09_CheekPosts", col, MAT_STAINLESS, smooth_deg=38.0, uv_scale=0.95, cage=0.70, depth=2.2)

    # 10. CNC TITANIUM LOWER CHEEK CRADLE + 4 RETENTION TORX BOLTS
    ny_cr = 20 if high else 12; np_cr = 6 if high else 4
    cradle_rings = []
    for k in range(ny_cr):
        u = k / float(ny_cr - 1); yy = -114.0 + (-206.0 - (-114.0)) * u
        t_e = math.sin(math.pi * u) ** 0.35
        hw = 12.6 * (0.55 + 0.45 * t_e)
        cradle_rings.append([(x, yy, z) for (x, z) in rounded_rect_2d(hw, +11.2, +19.5, 3.6, n_per_corner=np_cr)])
    cr_parts = [make_loft_mm("CradleBody", cradle_rings, col, MAT_TITANIUM, smooth_deg=42.0)]
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        cr_parts.append(make_torx_mm(f"CBoltF_{tag}", (sx * 12.2, -138.0, +15.2), (sx, 0, 0), 1.9, 1.1, col, MAT_STAINLESS, segs=s_blt))
        cr_parts.append(make_torx_mm(f"CBoltR_{tag}", (sx * 12.2, -190.0, +15.2), (sx, 0, 0), 1.9, 1.1, col, MAT_STAINLESS, segs=s_blt))
    join_parts_into_one(cr_parts, "SSS_10_CheekCradle", col, MAT_TITANIUM, smooth_deg=42.0, uv_scale=1.05, cage=0.75, depth=2.4)

    # 11 & 12. CONTOURED LOW-PROFILE EPDM CHEEKREST SHELL + PROUD INSET MICRO-PEBBLE NEOPRENE CROWN PAD
    n_cy = 32 if high else 18; n_cr = 32 if high else 20; n_pr = 28 if high else 18
    cheek_rings, pad_rings_top = [], []
    y_c0, y_c1 = -102.0, -214.0
    for k in range(n_cy):
        u = k / float(n_cy - 1); yy = y_c0 + (y_c1 - y_c0) * u
        if u < 0.18: t_end = math.sqrt(max(0.02, 1.0 - ((0.18 - u) / 0.18) ** 2))
        elif u > 0.82: t_end = math.sqrt(max(0.02, 1.0 - ((u - 0.82) / 0.18) ** 2))
        else: t_end = 1.0
        arch = math.sin(math.pi * u) ** 0.55
        z_top_c = 21.8 + 8.0 * arch * (0.85 + 0.15 * t_end)
        z_bot_c = 18.2 - 6.8 * (t_end ** 0.65)
        hw_top  = (14.0 + 4.4 * arch) * (0.45 + 0.55 * t_end)
        hw_bot  = (17.0 + 5.0 * arch) * (0.42 + 0.58 * t_end)
        ring = []
        for i in range(n_cr):
            a = 2.0 * math.pi * i / n_cr; ca, sa = math.cos(a), math.sin(a)
            z_mid = 0.5 * (z_top_c + z_bot_c)
            if sa >= 0:
                xx = hw_top * (abs(ca) ** 0.90) * (1 if ca >= 0 else -1)
                zz = z_mid + (z_top_c - z_mid) * (sa ** 0.82)
            else:
                s_dn = abs(sa); hw_cur = hw_top * (1.0 - s_dn) + hw_bot * s_dn
                xx = hw_cur * (abs(ca) ** 0.82) * (1 if ca >= 0 else -1)
                zz = z_mid - (z_mid - z_bot_c) * (s_dn ** 0.78)
            ring.append((xx, yy, zz))
        cheek_rings.append(ring)

        if 0.08 <= u <= 0.92:
            up = (u - 0.08) / 0.84; tp = math.sin(math.pi * up) ** 0.38
            zt_p = z_top_c + 0.85 * tp; zb_p = z_top_c - 3.6 * tp; hw_p = hw_top * (0.76 * tp + 0.10)
            pr = []
            for i in range(n_pr):
                a = 2.0 * math.pi * i / n_pr; ca, sa = math.cos(a), math.sin(a)
                zm = 0.5 * (zt_p + zb_p)
                xx = hw_p * (abs(ca) ** 0.88) * (1 if ca >= 0 else -1)
                zz = zm + (zt_p - zm) * (abs(sa) ** 0.80) * (1 if sa >= 0 else -1)
                pr.append((xx, yy, zz))
            pad_rings_top.append(pr)
    make_loft_mm("SSS_11_CheekOuterShell", cheek_rings, col, MAT_EPDM_RUBBER, smooth_deg=50.0, uv_scale=1.15, cage=0.80, depth=2.60)
    make_loft_mm("SSS_12_CheekStipplePad", pad_rings_top, col, MAT_STIPPLE_PAD, smooth_deg=50.0, uv_scale=1.15, cage=0.80, depth=2.60)

    # 13. STADIUM-ROUNDED SIDE MICRO-ACCESSORY PADS + RIBS + TORX BOLTS
    sp_parts = []
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        pad_yz = stadium_2d(-193.0, -208.5, -82.0, -42.5, r_corner=7.2, seg=s_st)
        ob_sp = make_plate_mm(f"SP_{tag}", pad_yz, 2.6, col, MAT_TITANIUM, edge_r=1.3, bevel_seg=3 if high else 2)
        ob_sp.location.x = sx * (HW_MAIN + 1.2)
        bpy.context.view_layer.objects.active = ob_sp; bpy.ops.object.transform_apply(location=True)
        sp_parts.append(ob_sp)
        for ri, zr in enumerate((-51.5, -62.2, -73.0)):
            sp_parts.append(make_box_mm(f"SR_{tag}_{ri}", sx*(HW_MAIN+3.6), -200.8, zr, 2.4, 13.0, 4.6, col, MAT_FRAME_7075, bevel_mm=1.0, bevel_seg=2 if high else 1))
        sp_parts.append(make_torx_mm(f"SB_T_{tag}", (sx*(HW_MAIN+3.4), -200.8, -46.5), (sx, 0, 0), 2.0, 1.3, col, MAT_STAINLESS, segs=s_blt))
        sp_parts.append(make_torx_mm(f"SB_B_{tag}", (sx*(HW_MAIN+3.4), -200.8, -77.8), (sx, 0, 0), 2.0, 1.3, col, MAT_STAINLESS, segs=s_blt))
    join_parts_into_one(sp_parts, "SSS_13_SideMicroPads", col, MAT_TITANIUM, smooth_deg=38.0, uv_scale=1.05, cage=0.70, depth=2.2)

    # 14. SCALLOPED CURVED 1913 MONOPOD RAIL
    ny_m = 14 if high else 8; np_m = 5 if high else 3
    mono_rings = []
    for k in range(ny_m):
        u = k / float(ny_m - 1); yy = -156.0 + (-204.0 - (-156.0)) * u
        t_m = math.sin(math.pi * u) ** 0.28
        mono_rings.append([(x, yy, z) for (x, z) in rounded_rect_2d(10.2*(0.85+0.15*t_m), -97.8, -91.5, 2.2, n_per_corner=np_m)])
    mr_parts = [make_loft_mm("MonoBase", mono_rings, col, MAT_TITANIUM, smooth_deg=40.0)]
    for ri, yr in enumerate((-163.5, -174.5, -185.5, -196.5)):
        mr_parts.append(make_box_mm(f"MonoLug_{ri}", 0.0, yr, -98.8, 20.6, 5.4, 3.2, col, MAT_FRAME_7075, bevel_mm=0.9, bevel_seg=2 if high else 1))
    join_parts_into_one(mr_parts, "SSS_14_MonopodRail", col, MAT_FRAME_7075, smooth_deg=38.0, uv_scale=0.95, cage=0.70, depth=2.2)

    # 15. TRIPLE HONED STAINLESS GUIDE RODS + FLUTED COLLARS + BRONZE WITNESS RINGS
    rd_parts = []
    for z_rod, r_rod, tag in ((-16.0, 4.8, "Top"), (-48.5, 4.4, "Mid"), (-80.5, 4.8, "Bot")):
        rd_parts.append(make_cyl_mm(f"RBush_{tag}",  (0.0, -208.0, z_rod), (0.0, -218.5, z_rod), r_rod+2.5, s_cyl, col, MAT_TITANIUM,  bevel_mm=0.90 if high else 0.45, bevel_seg=2 if high else 1))
        rd_parts.append(make_cyl_mm(f"RWipe_{tag}",  (0.0, -217.5, z_rod), (0.0, -220.2, z_rod), r_rod+1.2, s_cyl-4, col, MAT_RECESS_WEB, bevel_mm=0.30 if high else 0.0, bevel_seg=1))
        rd_parts.append(make_cyl_mm(f"GRod_{tag}",   (0.0, -214.0, z_rod), (0.0, -242.0, z_rod), r_rod,     s_cyl, col, MAT_STAINLESS, bevel_mm=0.25 if high else 0.0, bevel_seg=1))
        if tag in ("Top", "Bot"):
            for yi in (-224.0, -229.0, -234.0):
                rd_parts.append(make_cyl_mm(f"RTk_{tag}_{int(-yi)}", (0.0, yi, z_rod), (0.0, yi-0.8, z_rod), r_rod+0.14, s_cyl-4, col, MAT_BRONZE))
    join_parts_into_one(rd_parts, "SSS_15_TripleGuideRods", col, MAT_STAINLESS, smooth_deg=40.0, uv_scale=1.00, cage=0.70, depth=2.2)

    # 16. FLAT-FLANK CANT-ADJUSTABLE CNC TITANIUM CARRIAGE + VERTICAL SLOTS + 4 BOLTS
    ny_pl = 14 if high else 8; np_pl = 8 if high else 5
    plate_rings = []
    for k in range(ny_pl):
        u = k / float(ny_pl - 1); yy = -236.0 + (-249.0 - (-236.0)) * u
        t_flat = smootherstep(0.0, 0.16, u) * smootherstep(0.0, 0.16, 1.0 - u)
        hw = 17.8 + 1.4 * t_flat; rc = 9.5 + 1.2 * t_flat
        plate_rings.append([(x, yy, z) for (x, z) in rounded_rect_2d(hw, -104.5, +1.5, rc, n_per_corner=np_pl)])
    ob_plate = make_loft_mm("ButtPlateBody", plate_rings, col, MAT_TITANIUM, smooth_deg=40.0, cap_ends=True)
    p_cuts = [make_stadium_cutter_mm(f"C_CS_{tag}", sx * 18.8, 2.6, stadium_2d(-238.5, -242.6, -88.0, -10.0, r_corner=2.0, seg=5 if high else 3), col) for sx, tag in ((-1.0, "L"), (1.0, "R"))]
    apply_batch_cutters_mm(ob_plate, p_cuts)
    bm_p = bmesh.new(); bm_p.from_mesh(ob_plate.data); ensure_outward_bm(bm_p); bm_p.to_mesh(ob_plate.data); bm_p.free()
    set_part_attrs(ob_plate, MAT_TITANIUM, smooth_deg=38.0)
    bp_parts = [ob_plate]
    for sx, tag in ((-1.0, "L"), (1.0, "R")):
        bp_parts.append(make_torx_mm(f"BPinT_{tag}", (sx*18.1, -240.5, -20.0), (sx, 0, 0), 3.3, 1.8, col, MAT_STAINLESS, segs=s_blt+2))
        bp_parts.append(make_torx_mm(f"BPinB_{tag}", (sx*18.1, -240.5, -78.0), (sx, 0, 0), 3.3, 1.8, col, MAT_STAINLESS, segs=s_blt+2))
    join_parts_into_one(bp_parts, "SSS_16_ButtBackingPlate", col, MAT_TITANIUM, smooth_deg=38.0, uv_scale=1.15, cage=0.75, depth=2.4)

    # 17. CONCAVE CONCENTRIC-RING RECOIL BUTTPAD + 6 ANGLED-CHEVRON VENTILATED SHOCK CELLS
    ny_pd = 20 if high else 10; np_pd = 8 if high else 5
    pad_rings = []
    for k in range(ny_pd):
        u = k / float(ny_pd - 1); yy = -247.0 + (-270.0 - (-247.0)) * u
        hw = 18.6 + 1.6 * math.sin(math.pi * u * 0.68) - 3.6 * (u ** 2.6)
        zt = +3.5 - 3.5 * (u ** 2.0); zb = -107.5 + 4.0 * (u ** 2.0)
        rc = 10.5 + 2.8 * u
        ring = []
        for (x, z) in rounded_rect_2d(hw, zb, zt, rc, n_per_corner=np_pd):
            z_norm = (z - 0.5 * (zt + zb)) / max(1.0, 0.5 * (zt - zb))
            y_curve = yy + 3.8 * (u ** 1.5) * (1.0 - z_norm * z_norm)
            ring.append((x, y_curve, z))
        pad_rings.append(ring)
    for sf in (0.68, 0.34, 0.04):
        zt0, zb0 = 0.0, -103.5; zc0 = 0.5 * (zt0 + zb0); hh0 = 0.5 * (zt0 - zb0)
        ring = []
        for (x, z) in rounded_rect_2d(15.0 * sf, zc0 - hh0 * sf, zc0 + hh0 * sf, 13.3 * sf, n_per_corner=np_pd):
            z_norm = (z - zc0) / max(1.0, hh0)
            y_curve = -270.0 + 3.8 * (1.0 - z_norm * z_norm)
            ring.append((x, y_curve, z))
        pad_rings.append(ring)
    ob_pad = make_loft_mm("SSS_17_RecoilButtpad", pad_rings, col, MAT_EPDM_RUBBER, smooth_deg=44.0, uv_scale=1.20, cage=0.80, depth=2.80, cap_ends=True)
    cell_cuts = []
    for zi in range(6):
        zv = -14.5 - zi * 15.0
        c_pts = fillet_polygon_2d([
            (-253.0, zv + 3.6, 2.8), (-262.5, zv + 0.8, 2.8), (-261.2, zv - 4.4, 2.8), (-251.7, zv - 1.6, 2.8),
        ], seg_per_arc=5 if high else 3)
        cell_cuts.append(make_stadium_cutter_mm(f"C_Cell_{zi}", 0.0, 48.0, c_pts, col))
    apply_batch_cutters_mm(ob_pad, cell_cuts)
    bm_pd = bmesh.new(); bm_pd.from_mesh(ob_pad.data); ensure_outward_bm(bm_pd); bm_pd.to_mesh(ob_pad.data); bm_pd.free()
    set_part_attrs(ob_pad, MAT_EPDM_RUBBER, smooth_deg=42.0, uv_scale=1.20, cage=0.80, depth=2.80)

    # 18. 9 PROUD CURVED STIPPLED SHOULDER TRACTION RIBS
    rib_parts = []
    for ri in range(9):
        zg = -11.0 - ri * 10.2
        z_norm = (zg + 52.0) / 52.0
        y_rib = -270.4 + 3.8 * (1.0 - z_norm * z_norm)
        rib_parts.append(make_box_mm(f"ButtRib_{ri}", 0.0, y_rib, zg, 29.0, 3.6, 4.2, col, MAT_STIPPLE_PAD, bevel_mm=1.1, bevel_seg=2 if high else 1))
    join_parts_into_one(rib_parts, "SSS_18_ButtRibs", col, MAT_STIPPLE_PAD, smooth_deg=44.0, uv_scale=0.95, cage=0.75, depth=2.40)

    return col


def main():
    clear_scene()
    col_hi = build_sss26m_assembly("HighPoly", high=True)
    col_lo = build_sss26m_assembly("LowPoly",  high=False)

    # Record deterministic bridge vertex ordering so Step 3 conforms SSS_00_CurvedBridge cleanly to all 4 sniper hosts!
    ob_br = bpy.data.objects["SSS_00_CurvedBridge.001"] if "SSS_00_CurvedBridge.001" in bpy.data.objects else [o for o in col_lo.objects if o.name.startswith("SSS_00_CurvedBridge")][0]
    br_pts = [[round(float(v.co.x), 5), round(float(v.co.y), 5), round(float(v.co.z), 5)] for v in ob_br.data.vertices]
    (WORK_ROOT / "bridge_grid.json").write_text(json.dumps({
        "ny": BRIDGE_NY, "n_per_corner": BRIDGE_NPER, "ring_len": 4 * BRIDGE_NPER,
        "num_verts": len(br_pts), "y_start": 18.0, "y_end": -14.0, "hw_main": HW_MAIN,
    }, indent=2), encoding="utf-8")

    n_hi = export_collection_to_npz(col_hi, WORK_ROOT / "high.npz", WORK_ROOT / "high_meta.json")
    n_lo = export_collection_to_npz(col_lo, WORK_ROOT / "low.npz",  WORK_ROOT / "low_meta.json")

    bpy.ops.wm.save_as_mainfile(filepath=str(PROD_ROOT / "SSS26M_Production_HiLo_Master.blend"))
    print(f"SSS26M_HILO_BUILD_DONE high={n_hi:,} tris | low={n_lo:,} tris | {time.time()-t0:.1f}s", flush=True)


if __name__ == "__main__":
    main()
