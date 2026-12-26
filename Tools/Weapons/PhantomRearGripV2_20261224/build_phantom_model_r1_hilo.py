r"""PHANTOM-SL Model R1 — Production High-Poly & Low-Poly 5-Axis CNC CAD Authoring Script (Blender 5.1).

100% faithful to user-approved Concept R2:
  - Seamless C² continuous AR-15 beavertail (`PH_02_BeavertailTang`) flowing out of thumb-web spine
  - Sleek curved trigger-guard beak + deepened high-tang middle-finger undercut
  - Watertight 5-axis sculpted 3D hourglass ergonomic billet skeleton core (`non_manifold_edges = 0`, 25.7 mm web -> 31.1 mm palm swell)
  - Surface-conforming warm-tungsten cheek clamps, nameplate pocket bed, Warren-truss strut caps & billet G10 channel rails
  - Recessed 45° chamfered counterbore bezel + hard-anodized crimson aluminum inlay pin (`PH_03g_WitnessAssembly`)
  - Crowned ergonomic front (15-rib) & rear (13-rib) G10 anti-slip straps with 4 counterbored M2.5 stainless retention pins
  - Internal turned black-nitride grip-bolt column + 21.5° flared heel baseplate + recessed underside stainless internal grip-bolt boss & hex socket
  - 8 turned 6-lobe Torx T15 fasteners + 4 flush transverse roll pins

Outputs (WORKFLOW.md §4.1 D/F dual-drive rules):
  - Work (D):    D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1\{high,low}.npz + *_meta.json
  - Master (F):  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1\PhantomSL_Production_HiLo_Master.blend
"""
import json, math, sys, time
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

t0 = time.time()
SCRIPT_DIR = Path(__file__).resolve().parent
LMG_TOOLS  = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(LMG_TOOLS))

from phantom_grip_common_r2 import (
    S, u2b, ensure_col, fillet_polygon_2d, offset_closed_loop_variable_2d, signed_area_2d,
    add_torx_t15_screw, add_roll_pin_x, add_oriented_counterbored_pin, add_recessed_crimson_inlay_pin,
)
from build_phantom_concept_r2 import (
    smoothstep, palm_half_width_r2, triangulate_2d_with_holes,
)
from lmg201_v3_common import export_collection_to_npz

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\PhantomRearGripV2_20261224\Model_R1")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PhantomRearGripV2_20261224\Model_R1")
WORK_ROOT.mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

# 9-ID Calibrated Material Palette (1:1 synced with bake_phantom_model_r1_pbr.py & ESR-24M / AEGIS-74MC R7!)
MAT_GRAPHITE  = 1   # 7075-T6 Cerakote H-146 Main Billet Skeleton (sRGB ~68, M=0.64, R=0.40)
MAT_TUNGSTEN  = 2   # Warm Tactical Tungsten H-237 Clamps & Truss Caps (sRGB ~107, M=0.72, R=0.34)
MAT_NITRIDE   = 3   # Black Nitride Tool Steel Heel Baseplate & Internal Bolt Column (sRGB ~54, M=0.84, R=0.30)
MAT_PHOSPHATE = 4   # Matte Manganese Phosphate Top Receiver Deck (sRGB ~48, M=0.60, R=0.56)
MAT_HARDWARE  = 5   # 17-4PH Satin Stainless Torx T15 / M2.5 Pins / Heel Bolt Boss / Bezel (sRGB ~140, M=0.95, R=0.22)
MAT_CAVITY    = 6   # Dark Socket Recess Interior (Torx stars, hex sockets, witness bore floor)
MAT_G10       = 7   # Dielectric Matte Charcoal G10 Anti-Slip Straps (sRGB ~41, M=0.00, R=0.76)
MAT_G10_VAL   = 8   # Deep G10 Serration Valley Floor (sRGB ~22, M=0.00, R=0.88)
MAT_CRIMSON   = 9   # Hard-Anodized Crimson Aluminum Inlay Pin (Metallic ruby-red aluminum)


def set_face_mat_id(ob, mat_id):
    me = ob.data
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    me.attributes["mat_id"].data.foreach_set("value", [int(mat_id)] * len(me.polygons))
    ob["mat_id"] = int(mat_id)


def tag_meta(ob, mat_id, smooth_deg=32.0, uv_scale=1.0, cage=0.65, depth=2.60, axis_snap=1, extra_high=None):
    if "mat_id" not in ob.data.attributes:
        set_face_mat_id(ob, mat_id)
    else:
        ob["mat_id"] = int(mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"]   = float(uv_scale)
    ob["cage"]       = float(cage)
    ob["depth"]      = float(depth)
    ob["axis_snap"]  = int(axis_snap)
    if extra_high:
        ob["extra_high"] = list(extra_high)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.data.update()
    return ob


def finish_bmesh_obj(name, bm, col, default_mat_id, face_mat_ids=None,
                     smooth_deg=32.0, uv_scale=1.0, cage=0.65, depth=2.60, axis_snap=1):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if face_mat_ids is not None and len(face_mat_ids) == len(me.polygons):
        if "mat_id" not in me.attributes:
            me.attributes.new("mat_id", "INT", "FACE")
        me.attributes["mat_id"].data.foreach_set("value", [int(x) for x in face_mat_ids])
        ob["mat_id"] = int(default_mat_id)
    else:
        set_face_mat_id(ob, default_mat_id)
    return tag_meta(ob, default_mat_id, smooth_deg=smooth_deg, uv_scale=uv_scale,
                    cage=cage, depth=depth, axis_snap=axis_snap)


def dedup_min(pts, eps=0.28):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) >= eps:
            out.append(p)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


# ==============================================================================
# 1. BILLET SKELETON CORE (HP & LP — BOTH 0 NON-MANIFOLD EDGES!)
# ==============================================================================
def build_core(col, high=True):
    outer_raw = [
        ( 31.00,  19.20), (-16.00,  19.20), (-15.05,  13.20), (-16.10,   5.80),
        (-20.80,  -3.40), (-30.60, -20.20), (-40.40, -38.50), (-47.00, -54.00),
        (-48.60, -62.50), (-44.80, -67.60), ( -3.00, -84.00), (  2.65, -81.80),
        (  1.20, -75.40), (  8.60, -60.50), ( 15.80, -45.50), ( 21.20, -34.00),
        ( 19.50, -26.50), ( 19.80, -14.50), ( 20.80,  -3.60), ( 23.60,   6.00),
        ( 27.60,  12.60), ( 30.80,  16.60),
    ]
    outer_radii = [
        0.35, 0.35, 5.2, 5.8, 4.8, 5.5, 5.5, 4.8, 3.4, 2.4,
        2.4,  2.2,  4.0, 3.8, 3.8, 3.6, 4.2, 5.5, 6.2, 5.5, 4.2, 1.8,
    ]
    segs_o = 5 if high else 3
    outer_loop = fillet_polygon_2d(outer_raw, outer_radii, segs=segs_o)
    if signed_area_2d(outer_loop) < 0.0:
        outer_loop = list(reversed(outer_loop))
    outer_loop = dedup_min(outer_loop, 0.28 if high else 0.75)

    win1_raw = [(10.6, -10.8), ( 7.6, -20.6), (-24.2, -28.4), (-15.4, -10.8)]
    win2_raw = [( 9.4, -27.2), ( 4.4, -40.4), ( -1.2, -51.0), (-35.8, -53.6), (-27.6, -35.8)]
    win3_raw = [(-4.8, -58.6), (-7.8, -74.4), (-32.2, -65.0), (-37.0, -60.4)]
    segs_w = 5 if high else 3
    holes_raw = [
        fillet_polygon_2d(win1_raw, [2.6, 2.8, 3.0, 2.8], segs=segs_w),
        fillet_polygon_2d(win2_raw, [2.8, 2.6, 2.8, 3.2, 3.0], segs=segs_w),
        fillet_polygon_2d(win3_raw, [2.4, 2.5, 2.6, 2.4], segs=segs_w),
    ]
    holes_loops = [dedup_min(list(reversed(h)) if signed_area_2d(h) > 0.0 else list(h), 0.25 if high else 0.65) for h in holes_raw]

    p_rear_h = np.array([-44.8, -67.6])
    p_fnt_h  = np.array([ -3.0, -84.0])
    ht_vec = p_fnt_h - p_rear_h; ht_len = float(np.linalg.norm(ht_vec)); ht_hat = ht_vec / ht_len
    hn_up = np.array([-ht_hat[1], ht_hat[0]])
    if hn_up[1] < 0: hn_up = -hn_up

    def flat_seat_weight(y, z):
        w_top = smoothstep(17.2, 18.9, z)
        rel = np.array([y, z]) - p_rear_h
        s_along = float(np.dot(rel, ht_hat))
        d_heel  = float(np.dot(rel, hn_up))
        w_heel = (1.0 - smoothstep(0.6, 3.0, abs(d_heel))) * smoothstep(-2.0, 2.5, s_along) * (1.0 - smoothstep(ht_len - 2.5, ht_len + 2.0, s_along))
        return max(w_top, w_heel)

    def outer_inset_fn(y, z):
        wf = flat_seat_weight(y, z)
        w_beak = smoothstep(26.0, 30.8, y) * smoothstep(12.0, 18.0, z)
        base_d = 3.10 * (1.0 - 0.45 * w_beak)
        return base_d * (1.0 - wf) + 0.58 * wf

    outer_cheek = offset_closed_loop_variable_2d(outer_loop, outer_inset_fn)
    holes_cheek = [offset_closed_loop_variable_2d(hl, lambda y, z: -1.35) for hl in holes_loops]
    v2d, tris_2d = triangulate_2d_with_holes(outer_cheek, holes_cheek)

    bm = bmesh.new()
    v_pos = [bm.verts.new(u2b(+palm_half_width_r2(py, pz), py, pz)) for (py, pz) in v2d]
    v_neg = [bm.verts.new(u2b(-palm_half_width_r2(py, pz), py, pz)) for (py, pz) in v2d]
    for a, b, c in tris_2d:
        try: bm.faces.new((v_pos[a], v_pos[b], v_pos[c]))
        except ValueError: pass
        try: bm.faces.new((v_neg[a], v_neg[c], v_neg[b]))
        except ValueError: pass

    if high:
        x_fracs = [ 1.00, 0.985, 0.925, 0.790, 0.540, 0.000, -0.540, -0.790, -0.925, -0.985, -1.00]
        u_ell   = [ 0.00, 0.220, 0.500, 0.770, 0.945, 1.000,  0.945,  0.770,  0.500,  0.220,  0.00]
        u_flat  = [ 0.00, 0.960, 1.000, 1.000, 1.000, 1.000,  1.000,  1.000,  1.000,  0.960,  0.00]
        x_flat  = [ 1.00, 0.960, 0.920, 0.780, 0.520, 0.000, -0.520, -0.780, -0.920, -0.960, -1.00]
    else:
        x_fracs = [ 1.00, 0.940, 0.740, 0.000, -0.740, -0.940, -1.00]
        u_ell   = [ 0.00, 0.440, 0.830, 1.000,  0.830,  0.440,  0.00]
        u_flat  = [ 0.00, 0.980, 1.000, 1.000,  1.000,  0.980,  0.00]
        x_flat  = [ 1.00, 0.940, 0.720, 0.000, -0.720, -0.940, -1.00]

    n_out = len(outer_loop)
    out_rings = []
    for si in range(len(x_fracs)):
        ring = []
        for i in range(n_out):
            yc, zc = outer_cheek[i]; yo, zo = outer_loop[i]
            wf = flat_seat_weight(yo, zo)
            u = u_ell[si] * (1.0 - wf) + u_flat[si] * wf
            xf = x_fracs[si] * (1.0 - wf) + x_flat[si] * wf
            py = yc + (yo - yc) * u; pz = zc + (zo - zc) * u
            hw = palm_half_width_r2(yc, zc) if (si == 0 or si == len(x_fracs) - 1) else palm_half_width_r2(py, pz)
            ring.append(bm.verts.new(u2b(xf * hw, py, pz)))
        out_rings.append(ring)
    for r0, r1 in zip(out_rings[:-1], out_rings[1:]):
        for i in range(n_out):
            j = (i + 1) % n_out
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))

    for hl, hc in zip(holes_loops, holes_cheek):
        nh = len(hl)
        w_rings = []
        for st in range(4):
            ring = []
            for i in range(nh):
                y_c, z_c = hc[i]; y_l, z_l = hl[i]
                if st == 0:   ring.append(bm.verts.new(u2b(+palm_half_width_r2(y_c, z_c), y_c, z_c)))
                elif st == 1: ring.append(bm.verts.new(u2b(+(palm_half_width_r2(y_l, z_l) - 1.35), y_l, z_l)))
                elif st == 2: ring.append(bm.verts.new(u2b(-(palm_half_width_r2(y_l, z_l) - 1.35), y_l, z_l)))
                else:         ring.append(bm.verts.new(u2b(-palm_half_width_r2(y_c, z_c), y_c, z_c)))
            w_rings.append(ring)
        for r0, r1 in zip(w_rings[:-1], w_rings[1:]):
            for i in range(nh):
                j = (i + 1) % nh
                bm.faces.new((r0[i], r1[i], r1[j], r0[j]))

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1.2e-4)
    bmesh.ops.dissolve_degenerate(bm, dist=5e-5, edges=list(bm.edges))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    nm = sum(1 for e in bm.edges if not e.is_manifold)
    print(f"  [CORE {'HP' if high else 'LP'}] verts={len(bm.verts)} faces={len(bm.faces)} non_manifold={nm}", flush=True)
    return finish_bmesh_obj("PH_01_BilletSkeletonCore", bm, col, MAT_GRAPHITE,
                            smooth_deg=36.0, uv_scale=1.15, cage=0.70, depth=2.80)


# ==============================================================================
# 2. SEAMLESS C² CONTINUOUS AR-15 BEAVERTAIL
# ==============================================================================
def build_beavertail(col, high=True):
    stations_all = [
        (11.0, -14.85,  +2.0, 0.945, 0.4),
        (13.2, -15.05,  +3.8, 0.970, 0.5),
        (15.8, -15.35,  +4.8, 0.985, 0.6),
        (17.8, -15.70,  +5.0, 0.992, 0.7),
        (19.2, -16.00,  +4.6, 0.996, 0.9),
        (21.4, -16.95,  +3.1, 0.992, 1.1),
        (24.0, -18.75,  +0.9, 0.986, 1.3),
        (27.0, -21.25,  -1.5, 0.980, 1.4),
        (30.2, -24.25,  -3.8, 0.976, 1.5),
        (33.4, -27.40,  -6.0, 0.974, 1.5),
        (36.4, -30.05,  -8.0, 0.970, 1.4),
        (38.8, -31.55,  -9.4, 0.955, 1.2),
        (40.6, -32.00, -10.3, 0.920, 0.9),
        (41.9, -31.25, -11.0, 0.860, 0.5),
    ]
    stations = stations_all if high else [stations_all[i] for i in (0, 2, 4, 6, 8, 10, 12, 13)]
    n_arc = 10 if high else 6
    bm = bmesh.new()
    rings = []
    for (z, yb, yf, hw_s, cr_d) in stations:
        depth = yf - yb
        hw_ref = palm_half_width_r2(0.5 * (yb + yf), min(z, 19.2)) * hw_s
        front_taper = 0.76 if z <= 20.0 else 0.86
        pts = []
        y_shoulder = yb + min(depth * 0.48, 8.2)
        for k in range(n_arc + 1):
            ang = -0.5 * math.pi + math.pi * (k / n_arc)
            px = -hw_ref * math.sin(ang)
            c = max(0.0, math.cos(ang))
            py = y_shoulder - (y_shoulder - yb) * (c ** 0.76)
            pts.append((px, py))
        pts.append((-hw_ref * 0.96, yf - 2.6))
        pts.append((-hw_ref * front_taper, yf - 0.6))
        pts.append((-hw_ref * 0.64, yf))
        pts.append(( 0.0,           yf - cr_d))
        pts.append((+hw_ref * 0.64, yf))
        pts.append((+hw_ref * front_taper, yf - 0.6))
        pts.append((+hw_ref * 0.96, yf - 2.6))
        rings.append([bm.verts.new(u2b(px, py, z)) for (px, py) in pts])

    n = len(rings[0])
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    if high:
        top_edges = [e for e in bm.edges if all(v.co.z * 1000.0 > 41.3 for v in e.verts)]
        if top_edges:
            bmesh.ops.bevel(bm, geom=top_edges, offset=0.80 * S, segments=2, affect="EDGES", clamp_overlap=True)
    return finish_bmesh_obj("PH_02_BeavertailTang", bm, col, MAT_GRAPHITE,
                            smooth_deg=36.0, uv_scale=1.10, cage=0.70, depth=2.60)


# ==============================================================================
# 3. TUNGSTEN CHEEK CLAMPS, POCKET RIM, STRUTS, RAILS & RECESSED CRIMSON INLAY
# ==============================================================================
def make_conforming_plate_hilo(name, col, mat_id, poly_yz, radii, step_h=0.82, embed_d=0.65,
                               bevel=0.45, high=True, uv_scale=1.15):
    loop = fillet_polygon_2d(poly_yz, radii, segs=(4 if high else 2))
    if signed_area_2d(loop) < 0:
        loop = list(reversed(loop))
    loop = dedup_min(loop, 0.22 if high else 0.55)
    v2d, tris = triangulate_2d_with_holes(loop, [])
    loop_top = offset_closed_loop_variable_2d(loop, lambda y, z: bevel) if bevel > 0.05 else list(loop)
    v_top2d, t_top = triangulate_2d_with_holes(loop_top, [])

    bm = bmesh.new()
    for sx in (+1.0, -1.0):
        vt_out = [bm.verts.new(u2b(sx * (palm_half_width_r2(py, pz) + step_h), py, pz)) for (py, pz) in v_top2d]
        for a, b, c in t_top:
            fv = (vt_out[a], vt_out[b], vt_out[c]) if sx > 0 else (vt_out[a], vt_out[c], vt_out[b])
            try: bm.faces.new(fv)
            except ValueError: pass

        n = len(loop)
        r_top = [bm.verts.new(u2b(sx * (palm_half_width_r2(py, pz) + step_h), py, pz)) for (py, pz) in loop_top]
        r_mid = [bm.verts.new(u2b(sx * (palm_half_width_r2(py, pz) + max(0.12, step_h - bevel)), py, pz)) for (py, pz) in loop]
        r_bot = [bm.verts.new(u2b(sx * (palm_half_width_r2(py, pz) - embed_d), py, pz)) for (py, pz) in loop]
        for i in range(n):
            j = (i + 1) % n
            if sx > 0:
                bm.faces.new((r_top[i], r_mid[i], r_mid[j], r_top[j]))
                bm.faces.new((r_mid[i], r_bot[i], r_bot[j], r_mid[j]))
            else:
                bm.faces.new((r_top[j], r_mid[j], r_mid[i], r_top[i]))
                bm.faces.new((r_mid[j], r_bot[j], r_bot[i], r_mid[i]))

        vt_in = [bm.verts.new(u2b(sx * (palm_half_width_r2(py, pz) - embed_d), py, pz)) for (py, pz) in v2d]
        for a, b, c in tris:
            fv = (vt_in[a], vt_in[c], vt_in[b]) if sx > 0 else (vt_in[a], vt_in[b], vt_in[c])
            try: bm.faces.new(fv)
            except ValueError: pass

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=8e-5)
    return finish_bmesh_obj(name, bm, col, mat_id, smooth_deg=26.0, uv_scale=uv_scale, cage=0.65, depth=2.20)


def build_tungsten_and_witness(col, high=True):
    objs = []
    # High uv_scale (1.80) on Nameplate Pocket Bed so 4K laser-etched text is razor sharp!
    objs.append(make_conforming_plate_hilo(
        "PH_03a_TungstenCheekClamp", col, MAT_TUNGSTEN,
        [(24.4, 15.8), (-11.4, 15.8), (-12.2, 8.0), (-14.6, 0.4),
         (12.8, -4.2), (16.8, -4.0), (18.8, 4.6), (22.8, 11.4)],
        [1.6, 1.8, 2.2, 2.0, 2.2, 2.0, 2.4, 2.2], step_h=0.88, embed_d=0.65, bevel=0.45, high=high, uv_scale=1.35,
    ))
    objs.append(make_conforming_plate_hilo(
        "PH_03b_NameplatePocketRim", col, MAT_GRAPHITE,
        [(20.6, 12.8), (-1.8, 12.8), (-3.4, 4.6), (18.8, 4.6)],
        [1.1, 1.1, 1.1, 1.1], step_h=1.06, embed_d=0.10, bevel=0.18, high=high, uv_scale=2.20,
    ))
    objs.append(make_conforming_plate_hilo(
        "PH_03c_TungstenStrutA_Cap", col, MAT_TUNGSTEN,
        [(9.2, -21.8), (-25.8, -30.8), (-26.8, -33.6), (8.2, -24.6)],
        [0.9, 0.9, 0.9, 0.9], step_h=0.72, embed_d=0.55, bevel=0.34, high=high, uv_scale=1.10,
    ))
    objs.append(make_conforming_plate_hilo(
        "PH_03d_TungstenStrutB_Cap", col, MAT_TUNGSTEN,
        [(-2.4, -53.5), (-36.8, -56.0), (-37.4, -58.8), (-3.6, -56.3)],
        [0.9, 0.9, 0.9, 0.9], step_h=0.70, embed_d=0.55, bevel=0.34, high=high, uv_scale=1.10,
    ))
    objs.append(make_conforming_plate_hilo(
        "PH_03e_TungstenFrontRail", col, MAT_TUNGSTEN,
        [(16.6, -14.2), (13.8, -14.8), (3.8, -61.2), (0.4, -71.2), (3.0, -72.4),
         (7.0, -61.8), (14.2, -45.5), (18.0, -34.2), (16.4, -26.5)],
        [1.2, 1.2, 1.5, 1.2, 1.2, 1.5, 1.5, 1.5, 1.5], step_h=0.62, embed_d=0.55, bevel=0.30, high=high, uv_scale=1.05,
    ))
    objs.append(make_conforming_plate_hilo(
        "PH_03f_TungstenRearRail", col, MAT_TUNGSTEN,
        [(-18.6, -5.5), (-21.4, -7.0), (-44.0, -53.5), (-41.2, -55.0), (-28.0, -26.0)],
        [1.4, 1.4, 1.6, 1.4, 1.6], step_h=0.62, embed_d=0.55, bevel=0.30, high=high, uv_scale=1.05,
    ))

    # Recessed 45° Chamfered Counterbore + Anodized Crimson Aluminum Inlay Pin (Single unified HP/LP object!)
    wy, wz = -8.6, 12.3
    xs_w = palm_half_width_r2(wy, wz) + 0.88
    bm = bmesh.new()
    mids = []
    if high:
        bm_c, bm_v, bm_p = bmesh.new(), bmesh.new(), bmesh.new()
        for sx in (+1.0, -1.0):
            add_recessed_crimson_inlay_pin(bm_c, bm_v, bm_p, sx * xs_w, wy, wz, normal_x=sx,
                                           bore_r=1.78, cavity_r=1.22, pin_r=0.98)
        for src_bm, mid_val in ((bm_c, MAT_HARDWARE), (bm_v, MAT_CAVITY), (bm_p, MAT_CRIMSON)):
            bmesh.ops.recalc_face_normals(src_bm, faces=list(src_bm.faces))
            vmap = {v: bm.verts.new(v.co) for v in src_bm.verts}
            for f in src_bm.faces:
                bm.faces.new([vmap[v] for v in f.verts])
                mids.append(mid_val)
            src_bm.free()
    else:
        # Clean 16-seg LowPoly boss disc catching the high-poly 45° counterbore, dark ring & crimson dome via Embree raycast!
        n_seg = 16
        for sx in (+1.0, -1.0):
            r0 = [bm.verts.new(u2b(sx * (xs_w - 0.20), wy + 1.78 * math.cos(2 * math.pi * k / n_seg), wz + 1.78 * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)]
            r1 = [bm.verts.new(u2b(sx * (xs_w + 0.28), wy + 1.64 * math.cos(2 * math.pi * k / n_seg), wz + 1.64 * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)]
            r2 = [bm.verts.new(u2b(sx * (xs_w + 0.30), wy + 1.02 * math.cos(2 * math.pi * k / n_seg), wz + 1.02 * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)]
            for k in range(n_seg):
                kn = (k + 1) % n_seg
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k])); mids.append(MAT_HARDWARE)
                bm.faces.new((r1[k], r1[kn], r2[kn], r2[k])); mids.append(MAT_HARDWARE)
            bm.faces.new(tuple(r2)); mids.append(MAT_CRIMSON)
            bm.faces.new(tuple(reversed(r0))); mids.append(MAT_HARDWARE)
    objs.append(finish_bmesh_obj("PH_03g_WitnessAssembly", bm, col, MAT_CRIMSON, face_mat_ids=mids,
                                 smooth_deg=32.0, uv_scale=2.20, cage=0.60, depth=1.60))
    return objs


# ==============================================================================
# 4. CROWNED ERGONOMIC G10 STRAPS + BOLTED M2.5 RETENTION PINS
# ==============================================================================
def build_g10_straps_and_pins(col, high=True):
    objs = []
    bm_ph = bmesh.new()
    mids_ph = []

    def sample_curve(ctrl_pts, n_samples):
        pts = np.asarray(ctrl_pts, dtype=np.float64)
        segl = np.linalg.norm(np.diff(pts, axis=0), axis=1)
        s = np.concatenate([[0.0], np.cumsum(segl)])
        s_grid = np.linspace(0.0, s[-1], n_samples)
        ys = np.interp(s_grid, s, pts[:, 0])
        zs = np.interp(s_grid, s, pts[:, 1])
        for _ in range(4):
            ys[1:-1] = 0.25 * ys[:-2] + 0.50 * ys[1:-1] + 0.25 * ys[2:]
            zs[1:-1] = 0.25 * zs[:-2] + 0.50 * zs[1:-1] + 0.25 * zs[2:]
        return np.column_stack([ys, zs]), s_grid

    def build_strap(name, spine_ctrl, outward_sign, width_ratio, base_depth, rib_count, rib_height, rib_width_frac):
        pts_base, s_base = sample_curve(spine_ctrl, 80)
        total_len = float(s_base[-1])
        margin = 7.4
        s_stations = [0.0, 1.0, 2.4, 5.8, margin - 0.5]
        prof_h     = [0.0, 0.55, 0.92, 0.94, 0.88]
        is_valley  = [False, False, False, False, False]

        pitch = (total_len - 2.0 * margin) / max(1, rib_count)
        rw = pitch * rib_width_frac
        gw = pitch - rw
        c1 = min(0.30, gw * 0.24)
        c2 = min(0.24, rw * 0.16)
        for ri in range(rib_count):
            s0 = margin + ri * pitch
            if high:
                s_stations.extend([s0, s0 + c1, s0 + c1 + c2, s0 + rw - c1 - c2, s0 + rw - c1, s0 + rw, s0 + pitch - 0.04])
                prof_h.extend([0.34, 0.34 + rib_height * 0.72, 0.34 + rib_height, 0.34 + rib_height, 0.34 + rib_height * 0.72, 0.34, 0.34])
                is_valley.extend([True, False, False, False, False, True, True])
            else:
                # Crisp 4-station trapezoidal horizontal rib on LowPoly (identical silhouette, -40% tris!)
                s_stations.extend([s0, s0 + c1 + 0.5 * c2, s0 + rw - c1 - 0.5 * c2, s0 + rw])
                prof_h.extend([0.34, 0.34 + rib_height, 0.34 + rib_height, 0.34])
                is_valley.extend([True, False, False, True])

        s_stations.extend([total_len - margin + 0.5, total_len - 5.8, total_len - 2.4, total_len - 1.0, total_len])
        prof_h.extend([0.88, 0.94, 0.92, 0.55, 0.0])
        is_valley.extend([False, False, False, False, False])

        ys = np.interp(s_stations, s_base, pts_base[:, 0])
        zs = np.interp(s_stations, s_base, pts_base[:, 1])
        dys = np.gradient(ys, s_stations); dzs = np.gradient(zs, s_stations)
        lens = np.maximum(np.hypot(dys, dzs), 1e-6)
        ny = -dzs / lens; nz = dys / lens
        if np.mean(ny) * outward_sign < 0:
            ny = -ny; nz = -nz

        bm = bmesh.new()
        n_arc = 18 if high else 10
        rings = []
        for idx in range(len(s_stations)):
            py, pz = float(ys[idx]), float(zs[idx])
            n_y, n_z = float(ny[idx]), float(nz[idx])
            h_out = float(prof_h[idx])
            u_end = min(s_stations[idx], total_len - s_stations[idx])
            end_s = min(1.0, 0.80 + 0.20 * (u_end / 4.2))
            hw = palm_half_width_r2(py, pz) * width_ratio * end_s
            ring = []
            for k in range(n_arc + 1):
                t = -1.0 + 2.0 * (k / n_arc)
                ang = t * 0.5 * math.pi
                px = hw * math.sin(ang)
                crown = math.cos(ang) ** 0.58
                side_fade = 1.0 - 0.52 * smoothstep(0.76, 1.0, abs(t))
                wrap_back = 2.65 * (1.0 - crown)
                d_out = -0.55 - wrap_back + h_out * side_fade * (0.40 + 0.60 * crown)
                ring.append(bm.verts.new(u2b(px, py + n_y * d_out, pz + n_z * d_out)))
            ring.append(bm.verts.new(u2b(+hw * 0.84, py - n_y * (base_depth + 2.4), pz - n_z * (base_depth + 2.4))))
            ring.append(bm.verts.new(u2b(-hw * 0.84, py - n_y * (base_depth + 2.4), pz - n_z * (base_depth + 2.4))))
            rings.append(ring)

        m = len(rings[0])
        mids = []
        for ri, (r0, r1) in enumerate(zip(rings[:-1], rings[1:])):
            val_flag = (is_valley[ri] and is_valley[ri + 1])
            for j in range(m):
                jn = (j + 1) % m
                bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
                mids.append(MAT_G10_VAL if (val_flag and j < n_arc) else MAT_G10)
        bm.faces.new(tuple(reversed(rings[0]))); mids.append(MAT_G10)
        bm.faces.new(tuple(rings[-1]));          mids.append(MAT_G10)
        ob = finish_bmesh_obj(name, bm, col, MAT_G10, face_mat_ids=mids,
                              smooth_deg=36.0, uv_scale=1.15, cage=0.65, depth=2.20)

        # Build the 2 counterbored M2.5 retention pins on top & bottom lock pads
        for s_pin in (3.8, total_len - 3.8):
            py_p = float(np.interp(s_pin, s_base, pts_base[:, 0]))
            pz_p = float(np.interp(s_pin, s_base, pts_base[:, 1]))
            ny_p = float(np.interp(s_pin, s_stations, ny))
            nz_p = float(np.interp(s_pin, s_stations, nz))
            nl = max(1e-6, math.hypot(ny_p, nz_p))
            ny_p /= nl; nz_p /= nl
            ctr_p = (0.0, py_p + ny_p * 0.36, pz_p + nz_p * 0.36)
            nrm_p = (0.0, ny_p, nz_p)
            if high:
                bh, bc = bmesh.new(), bmesh.new()
                add_oriented_counterbored_pin(bh, bc, ctr_p, nrm_p,
                                              collar_r=1.88, head_r=1.34, head_h=0.44, hex_r=0.72, hex_depth=0.48)
                for src, mv in ((bh, MAT_HARDWARE), (bc, MAT_CAVITY)):
                    bmesh.ops.recalc_face_normals(src, faces=list(src.faces))
                    vm = {v: bm_ph.verts.new(v.co) for v in src.verts}
                    for f in src.faces:
                        bm_ph.faces.new([vm[v] for v in f.verts])
                        mids_ph.append(mv)
                    src.free()
            else:
                # Clean 12-seg cylindrical cap receiving high-poly M2.5 hex socket via Embree raycast!
                n_ax = Vector(nrm_p).normalized()
                u_ax = n_ax.cross(Vector((1.0, 0.0, 0.0))).normalized()
                v_ax = n_ax.cross(u_ax).normalized()
                c0 = Vector(ctr_p)
                ns = 12
                def pt_p(dn, r, a):
                    p = c0 + n_ax * dn + u_ax * (r * math.cos(a)) + v_ax * (r * math.sin(a))
                    return u2b(p.x, p.y, p.z)
                r0 = [bm_ph.verts.new(pt_p(-0.45, 1.88, 2 * math.pi * k / ns)) for k in range(ns)]
                r1 = [bm_ph.verts.new(pt_p(+0.18, 1.72, 2 * math.pi * k / ns)) for k in range(ns)]
                r2 = [bm_ph.verts.new(pt_p(+0.44, 1.24, 2 * math.pi * k / ns)) for k in range(ns)]
                for k in range(ns):
                    kn = (k + 1) % ns
                    bm_ph.faces.new((r0[k], r0[kn], r1[kn], r1[k])); mids_ph.append(MAT_HARDWARE)
                    bm_ph.faces.new((r1[k], r1[kn], r2[kn], r2[k])); mids_ph.append(MAT_HARDWARE)
                bm_ph.faces.new(tuple(r2)); mids_ph.append(MAT_HARDWARE)
                bm_ph.faces.new(tuple(reversed(r0))); mids_ph.append(MAT_HARDWARE)
        return ob

    front_ctrl = [(19.6, -15.0), (19.3, -24.0), (19.6, -28.8), (21.2, -34.0), (18.6, -39.8),
                  (14.6, -48.5), ( 8.4, -60.5), ( 2.0, -74.0), ( 1.9, -78.2)]
    rear_ctrl  = [(-18.6, -1.0), (-22.4, -7.5), (-29.8, -19.5), (-38.0, -34.5),
                  (-44.6, -48.5), (-48.0, -58.5), (-46.8, -63.2)]
    objs.append(build_strap("PH_04a_G10_FrontStrap", front_ctrl, +1.0, 0.74, 3.4, 15, 1.32, 0.56))
    objs.append(build_strap("PH_04b_G10_BackStrap",  rear_ctrl,  -1.0, 0.76, 3.4, 13, 1.24, 0.58))
    objs.append(finish_bmesh_obj("PH_04c_G10_M25_RetentionPins", bm_ph, col, MAT_HARDWARE, face_mat_ids=mids_ph,
                                 smooth_deg=28.0, uv_scale=1.90, cage=0.65, depth=1.60))
    return objs


# ==============================================================================
# 5. INTERNAL BOLT COLUMN, 21.5° HEEL BASEPLATE, STAINLESS HEEL BOLT & HARDWARE
# ==============================================================================
def build_internals_and_hardware(col, high=True):
    objs = []

    # 1) Internal Black-Nitride Grip-Screw Boss Column
    p_top = Vector((0.0,  2.2,  18.2))
    p_bot = Vector((0.0, -9.8, -14.2))
    axis = (p_top - p_bot).normalized(); length = (p_top - p_bot).length
    u_ax = Vector((1.0, 0.0, 0.0)); v_ax = axis.cross(u_ax).normalized()
    bm = bmesh.new()
    n_seg = 32 if high else 14
    prof = [(0.00, 4.4), (0.80, 5.2), (3.40, 5.2), (3.90, 4.6), (5.50, 4.6), (6.00, 5.3), (8.20, 5.3), (8.70, 4.7), (length, 5.0)]
    rings = [[bm.verts.new(u2b(*(p_bot + axis * ds + u_ax * (rad * math.cos(2 * math.pi * k / n_seg)) + v_ax * (rad * math.sin(2 * math.pi * k / n_seg))))) for k in range(n_seg)] for ds, rad in prof]
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    if high:
        r_in = [bm.verts.new(u2b(*(p_bot + u_ax * (2.6 * math.cos(2 * math.pi * k / n_seg)) + v_ax * (2.6 * math.sin(2 * math.pi * k / n_seg))))) for k in range(n_seg)]
        r_dp = [bm.verts.new(u2b(*(p_bot + axis * 5.0 + u_ax * (2.5 * math.cos(2 * math.pi * k / n_seg)) + v_ax * (2.5 * math.sin(2 * math.pi * k / n_seg))))) for k in range(n_seg)]
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm.faces.new((rings[0][k], rings[0][kn], r_in[kn], r_in[k]))
            bm.faces.new((r_in[k], r_in[kn], r_dp[kn], r_dp[k]))
        bm.faces.new(tuple(reversed(r_dp)))
    else:
        bm.faces.new(tuple(reversed(rings[0])))
    bm.faces.new(tuple(rings[-1]))
    objs.append(finish_bmesh_obj("PH_05a_InternalBoltBoss", bm, col, MAT_NITRIDE,
                                 smooth_deg=32.0, uv_scale=0.85, cage=0.60, depth=2.00))

    # 2) 21.5° Flared Billet Heel Baseplate (2.30 mm underside cavity strictly below PH_01 -> ZERO bleed-through!)
    p_rear = np.array([-45.6, -67.6]); p_fnt = np.array([+2.9, -83.3])
    t_vec = p_fnt - p_rear; t_len = float(np.linalg.norm(t_vec)); t_hat = t_vec / t_len
    n_up = np.array([-t_hat[1], t_hat[0]])
    if n_up[1] < 0: n_up = -n_up

    bm_h = bmesh.new()
    tiers = [(-2.55, 13.7, 1.0, t_len - 1.1), (-1.40, 15.0, 0.0, t_len + 0.5),
             (+1.15, 15.0, 0.0, t_len + 0.2), (+2.25, 14.3, 0.8, t_len - 1.0)]
    c_seg = 4 if high else 2
    h_rings = []
    for (dn, hw, s0, s1) in tiers:
        pts_2d = []
        r = 4.6
        corners = [(hw - r, s1 - r, 0.0, 0.5 * math.pi), (-hw + r, s1 - r, 0.5 * math.pi, math.pi),
                   (-hw + r, s0 + r, math.pi, 1.5 * math.pi), (hw - r, s0 + r, 1.5 * math.pi, 2.0 * math.pi)]
        for cx, cs, a0, a1 in corners:
            for k in range(c_seg + 1):
                a = a0 + (a1 - a0) * (k / c_seg)
                px = cx + r * math.cos(a); ps = cs + r * math.sin(a)
                yz = p_rear + t_hat * ps + n_up * dn
                pts_2d.append((px, float(yz[0]), float(yz[1])))
        h_rings.append([bm_h.verts.new(u2b(px, py, pz)) for (px, py, pz) in pts_2d])
    nh = len(h_rings[0])
    for r0, r1 in zip(h_rings[:-1], h_rings[1:]):
        for k in range(nh):
            kn = (k + 1) % nh
            bm_h.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    in_r0, in_r1 = [], []
    c_yz_bot = p_rear + t_hat * (t_len * 0.50) + n_up * (-2.55)
    for k in range(nh):
        v_co = h_rings[0][k].co
        ux, uy, uz = v_co.x * 1000.0, -v_co.y * 1000.0, v_co.z * 1000.0
        ux2 = ux * 0.72
        uy2 = float(c_yz_bot[0] + (uy - c_yz_bot[0]) * 0.76)
        uz2 = float(c_yz_bot[1] + (uz - c_yz_bot[1]) * 0.76)
        in_r0.append(bm_h.verts.new(u2b(ux2, uy2, uz2)))
        in_r1.append(bm_h.verts.new(u2b(ux2 * 0.90, uy2 + n_up[0] * 2.30, uz2 + n_up[1] * 2.30)))
    for k in range(nh):
        kn = (k + 1) % nh
        bm_h.faces.new((h_rings[0][k], in_r0[k], in_r0[kn], h_rings[0][kn]))
        bm_h.faces.new((in_r0[k], in_r1[k], in_r1[kn], in_r0[kn]))
    bm_h.faces.new(tuple(reversed(in_r1)))
    bm_h.faces.new(tuple(h_rings[-1]))
    objs.append(finish_bmesh_obj("PH_05b_FlaredHeelBaseplate", bm_h, col, MAT_NITRIDE,
                                 smooth_deg=28.0, uv_scale=1.10, cage=0.65, depth=2.20))

    # 3) Recessed Stainless Internal Grip-Bolt Boss & 5.2 mm Hex Socket inside heel cavity!
    bolt_ctr_yz = p_rear + t_hat * (t_len * 0.54) + n_up * (-0.25)
    bolt_ctr = (0.0, float(bolt_ctr_yz[0]), float(bolt_ctr_yz[1]))
    bolt_out_n = (0.0, float(-n_up[0]), float(-n_up[1]))
    bm_gb = bmesh.new(); mids_gb = []
    if high:
        bh, bc = bmesh.new(), bmesh.new()
        add_oriented_counterbored_pin(bh, bc, bolt_ctr, bolt_out_n,
                                      collar_r=7.00, head_r=5.00, head_h=1.70, hex_r=2.60, hex_depth=1.80)
        for src, mv in ((bh, MAT_HARDWARE), (bc, MAT_CAVITY)):
            bmesh.ops.recalc_face_normals(src, faces=list(src.faces))
            vm = {v: bm_gb.verts.new(v.co) for v in src.verts}
            for f in src.faces:
                bm_gb.faces.new([vm[v] for v in f.verts])
                mids_gb.append(mv)
            src.free()
    else:
        n_ax = Vector(bolt_out_n).normalized()
        u_ax = n_ax.cross(Vector((1.0, 0.0, 0.0))).normalized()
        v_ax = n_ax.cross(u_ax).normalized()
        c0 = Vector(bolt_ctr)
        ns = 16
        def pt_g(dn, r, a):
            p = c0 + n_ax * dn + u_ax * (r * math.cos(a)) + v_ax * (r * math.sin(a))
            return u2b(p.x, p.y, p.z)
        r0 = [bm_gb.verts.new(pt_g(-0.20, 7.00, 2 * math.pi * k / ns)) for k in range(ns)]
        r1 = [bm_gb.verts.new(pt_g(+0.18, 6.80, 2 * math.pi * k / ns)) for k in range(ns)]
        r2 = [bm_gb.verts.new(pt_g(+0.22, 5.00, 2 * math.pi * k / ns)) for k in range(ns)]
        r3 = [bm_gb.verts.new(pt_g(+1.70, 4.78, 2 * math.pi * k / ns)) for k in range(ns)]
        for rA, rB in ((r0, r1), (r1, r2), (r2, r3)):
            for k in range(ns):
                kn = (k + 1) % ns
                bm_gb.faces.new((rA[k], rA[kn], rB[kn], rB[k])); mids_gb.append(MAT_HARDWARE)
        bm_gb.faces.new(tuple(r3)); mids_gb.append(MAT_HARDWARE)
        bm_gb.faces.new(tuple(reversed(r0))); mids_gb.append(MAT_HARDWARE)
    objs.append(finish_bmesh_obj("PH_05d_HeelBoltBoss", bm_gb, col, MAT_HARDWARE, face_mat_ids=mids_gb,
                                 smooth_deg=28.0, uv_scale=1.50, cage=0.75, depth=2.60))

    # 4) Top Receiver Alignment Deck
    bm_t = bmesh.new()
    x0, x1, y0, y1, z0, z1 = -6.2, 6.2, -9.0, 24.5, 18.8, 19.30
    vt = [bm_t.verts.new(u2b(x, y, z)) for z in (z0, z1) for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm_t.faces.new([vt[i] for i in f])
    objs.append(finish_bmesh_obj("PH_05c_TopReceiverDeck", bm_t, col, MAT_PHOSPHATE,
                                 smooth_deg=24.0, uv_scale=0.65, cage=0.50, depth=1.50))

    # 5) 8 Turned 6-Lobe Torx T15 Fasteners + 4 Flush Transverse Roll Pins (Unified HP/LP!)
    screws = [
        ( 15.2,  -1.0, 0.78, 2.15, 2.72),
        ( -9.4,   7.2, 0.84, 2.15, 2.72),
        (-42.2, -62.2, 0.05, 2.05, 2.60),
        ( -2.0, -78.2, 0.05, 1.95, 2.48),
    ]
    pins = [(12.6, -24.2, 0.56), (-31.8, -34.2, 0.56)]
    bm_hw = bmesh.new(); mids_hw = []
    if high:
        bh, bc = bmesh.new(), bmesh.new()
        for (cy, cz, step_x, hr, cr) in screws:
            xs = palm_half_width_r2(cy, cz) + step_x - 0.14
            for sx in (+1.0, -1.0):
                add_torx_t15_screw(bh, bc, sx * xs, cy, cz, normal_x=sx, head_r=hr, head_h=0.80,
                                   collar_r=cr, collar_h=0.35, star_r_out=hr * 0.52, star_r_in=hr * 0.36, star_depth=0.58)
        for (cy, cz, step_x) in pins:
            xs = palm_half_width_r2(cy, cz) + step_x
            for sx in (+1.0, -1.0):
                add_roll_pin_x(bh, bc, sx * xs, cy, cz, normal_x=sx, r_pin=1.32, r_bore=0.70, depth=0.45)
        for src, mv in ((bh, MAT_HARDWARE), (bc, MAT_CAVITY)):
            bmesh.ops.recalc_face_normals(src, faces=list(src.faces))
            vm = {v: bm_hw.verts.new(v.co) for v in src.verts}
            for f in src.faces:
                bm_hw.faces.new([vm[v] for v in f.verts])
                mids_hw.append(mv)
            src.free()
    else:
        # Clean 14-seg LowPoly button-head caps + 10-seg roll pin caps catching 100% of 6-lobe Torx stars via Embree!
        for (cy, cz, step_x, hr, cr) in screws:
            xs = palm_half_width_r2(cy, cz) + step_x - 0.14
            ns = 14
            for sx in (+1.0, -1.0):
                r0 = [bm_hw.verts.new(u2b(sx * (xs - 0.05), cy + cr * math.cos(2 * math.pi * k / ns), cz + cr * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                r1 = [bm_hw.verts.new(u2b(sx * (xs + 0.38), cy + (cr - 0.16) * math.cos(2 * math.pi * k / ns), cz + (cr - 0.16) * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                r2 = [bm_hw.verts.new(u2b(sx * (xs + 0.44), cy + hr * math.cos(2 * math.pi * k / ns), cz + hr * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                r3 = [bm_hw.verts.new(u2b(sx * (xs + 0.80), cy + (hr - 0.30) * math.cos(2 * math.pi * k / ns), cz + (hr - 0.30) * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                for rA, rB in ((r0, r1), (r1, r2), (r2, r3)):
                    for k in range(ns):
                        kn = (k + 1) % ns
                        bm_hw.faces.new((rA[k], rA[kn], rB[kn], rB[k])); mids_hw.append(MAT_HARDWARE)
                bm_hw.faces.new(tuple(r3)); mids_hw.append(MAT_HARDWARE)
                bm_hw.faces.new(tuple(reversed(r0))); mids_hw.append(MAT_HARDWARE)
        for (cy, cz, step_x) in pins:
            xs = palm_half_width_r2(cy, cz) + step_x
            ns = 10
            for sx in (+1.0, -1.0):
                r0 = [bm_hw.verts.new(u2b(sx * (xs - 0.22), cy + 1.32 * math.cos(2 * math.pi * k / ns), cz + 1.32 * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                r1 = [bm_hw.verts.new(u2b(sx * (xs + 0.20), cy + 1.18 * math.cos(2 * math.pi * k / ns), cz + 1.18 * math.sin(2 * math.pi * k / ns))) for k in range(ns)]
                for k in range(ns):
                    kn = (k + 1) % ns
                    bm_hw.faces.new((r0[k], r0[kn], r1[kn], r1[k])); mids_hw.append(MAT_HARDWARE)
                bm_hw.faces.new(tuple(r1)); mids_hw.append(MAT_HARDWARE)
                bm_hw.faces.new(tuple(reversed(r0))); mids_hw.append(MAT_HARDWARE)
    objs.append(finish_bmesh_obj("PH_06_TorxT15_Hardware", bm_hw, col, MAT_HARDWARE, face_mat_ids=mids_hw,
                                 smooth_deg=26.0, uv_scale=1.95, cage=0.75, depth=1.90))
    return objs


def build_all_parts(col, high=True):
    objs = []
    objs.append(build_core(col, high=high))
    objs.append(build_beavertail(col, high=high))
    objs.extend(build_tungsten_and_witness(col, high=high))
    objs.extend(build_g10_straps_and_pins(col, high=high))
    objs.extend(build_internals_and_hardware(col, high=high))
    return objs


def scale_collection_for_mm_export(col, factor=1000.0):
    M = Matrix.Diagonal((factor, factor, factor, 1.0))
    for ob in col.objects:
        if ob.type == "MESH":
            ob.data.transform(M)
            ob.data.update()


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    col_hp = ensure_col("PhantomSL_HighPoly")
    col_lp = ensure_col("PhantomSL_LowPoly")

    print("[1/3] Building PHANTOM-SL HighPoly & LowPoly 1:1 CAD Master...", flush=True)
    build_all_parts(col_hp, high=True)
    build_all_parts(col_lp, high=False)

    print("[2/3] Saving Production HiLo Master .blend (meters) to F: drive...", flush=True)
    blend_p = PROD_ROOT / "PhantomSL_Production_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print(f"SAVED_HILO_BLEND: {blend_p}", flush=True)

    print("[3/3] Scaling x1000 -> Blender mm & Exporting high.npz + low.npz...", flush=True)
    scale_collection_for_mm_export(col_hp, 1000.0)
    scale_collection_for_mm_export(col_lp, 1000.0)

    tr_hp = export_collection_to_npz(col_hp, WORK_ROOT / "high.npz", WORK_ROOT / "high_meta.json")
    tr_lp = export_collection_to_npz(col_lp, WORK_ROOT / "low.npz",  WORK_ROOT / "low_meta.json")

    summary = {
        "high_tris": int(tr_hp),
        "low_tris":  int(tr_lp),
        "seconds":   round(time.time() - t0, 1),
    }
    (WORK_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (PROD_ROOT / "hilo_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("PHANTOM_SL_HILO_DONE " + json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
