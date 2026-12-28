"""Step 2C — Build ALL 7 Bespoke Conformal 3D CAD Pistol Grip Surfaces (HighPoly + LowPoly) in Blender 5.1!

Builds & validates:
  1. m1911        -> SM_M1911_GripSurface (parallel CNC walnut-inset + 2 real screw steel bushings + medallion bridge + frontstrap)
  2. g18          -> SM_G18_GripSurface (Agency Arms/TTI parallel CNC laser border inside FDE frame + mag-release relief + front/back straps)
  3. pv2011       -> SM_PitViper2011_GripSurface (2011 double-bevel parallel wrap panels: L/R + front/back straps)
  4. pv2011_vip   -> SM_PitViper2011_VipViperGrip (1-slot VIP Hero: 3D sculpted parallel Viper Scales + 3D bronze PVD pinstripe + 3D bronze Viper Crest)
  5. rsh12_factory-> SM_RSH12_GripSurface (smooth contoured thick rubber bevel inside steel spine, grip-rake parallel)
  6. rsh12_heavy  -> SM_RSH12_HeavyGrip_Surface (parallel thick bevel + 3D steel bolt bushing collar)
  7. rsh12_qd     -> SM_RSH12_QuickDrawGrip_Surface (parallel thick bevel + 3D steel bolt bushing collar)

Saves editable .blend masters + UE-ready HighPoly/LowPoly .bin + BVHTree clearance report + Blender CAD Fit Preview PNGs!
"""
import json, math, os, sys, struct
from pathlib import Path
import numpy as np
import bpy, bmesh
from mathutils import Vector, Matrix

SCRIPT_DIR = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\PistolGripSurfaces_20261226")
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from cad_grip_core import (
    REF_DIR, MODEL_DIR, GripFrame, build_host_bvh, load_ref_bin_bl_mm,
    HostSideSampler, fillet_polygon, resample_closed_polyline, smooth_closed_polyline,
    inward_offset_polyline, ensure_ccw, build_conformal_side_panel, build_conformal_strap_panel,
    viper_scales_sculpt_mm, viper_crest_medallion_sculpt_mm,
    export_bmesh_to_ue_bin, verify_bvh_clearance, make_blender_object,
)

PREV_DIR = Path(r"D:\FPS3D\FPSGAME\Work\PistolGripSurfaces_20261226\CadPreview")
PREV_DIR.mkdir(parents=True, exist_ok=True)
MODEL_DIR.mkdir(parents=True, exist_ok=True)

frames_json = json.loads((REF_DIR / "grip_3d_frames.json").read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Pure-numpy smooth outer contour extractor (from old_surface / host wall mask)
# ---------------------------------------------------------------------------
def extract_smooth_side_contour_from_bin(surf_bin: str, fr: GripFrame, s_thresh_ratio: float = 0.55,
                                         inset_mm: float = 0.35, smooth_r_mm: float = 2.0,
                                         clip_u_max: float = None, clip_v_min: float = None):
    """Extract a clean, smooth closed CCW 2D contour (v_mm, u_mm) from the +s side of a reference mesh."""
    verts, tris = load_ref_bin_bl_mm(surf_bin)
    svu = fr.to_local_batch(verts)
    smax = float(np.percentile(np.abs(svu[:, 0]), 98))
    # Rasterize +s side triangles onto a 0.35 mm grid in (v, u)
    step = 0.35
    side_t = (svu[tris[:, 0], 0] > smax * s_thresh_ratio) & (svu[tris[:, 1], 0] > smax * s_thresh_ratio) & (svu[tris[:, 2], 0] > smax * s_thresh_ratio)
    t_sub = tris[side_t]
    pts_v = svu[np.unique(t_sub), 1]
    pts_u = svu[np.unique(t_sub), 2]
    v0, v1 = float(pts_v.min()) - 4.0, float(pts_v.max()) + 4.0
    u0, u1 = float(pts_u.min()) - 4.0, float(pts_u.max()) + 4.0
    nv = int(math.ceil((v1 - v0) / step)) + 1
    nu = int(math.ceil((u1 - u0) / step)) + 1
    mask = np.zeros((nu, nv), dtype=bool)

    # Rasterize every +s triangle bounding box into mask
    for a, b, c in t_sub:
        va, ua = svu[a, 1], svu[a, 2]
        vb, ub = svu[b, 1], svu[b, 2]
        vc, uc = svu[c, 1], svu[c, 2]
        iv0 = max(0, int((min(va, vb, vc) - v0) / step))
        iv1 = min(nv - 1, int((max(va, vb, vc) - v0) / step) + 1)
        iu0 = max(0, int((min(ua, ub, uc) - u0) / step))
        iu1 = min(nu - 1, int((max(ua, ub, uc) - u0) / step) + 1)
        if iv1 < iv0 or iu1 < iu0:
            continue
        gv = v0 + np.arange(iv0, iv1 + 1) * step
        gu = u0 + np.arange(iu0, iu1 + 1) * step
        gvv, guu = np.meshgrid(gv, gu)
        denom = (ub - uc) * (va - vc) + (vc - vb) * (ua - uc)
        if abs(denom) < 1e-9:
            continue
        w1 = ((ub - uc) * (gvv - vc) + (vc - vb) * (guu - uc)) / denom
        w2 = ((uc - ua) * (gvv - vc) + (va - vc) * (guu - uc)) / denom
        w3 = 1.0 - w1 - w2
        hit = (w1 >= -0.02) & (w2 >= -0.02) & (w3 >= -0.02)
        mask[iu0:iu1 + 1, iv0:iv1 + 1] |= hit

    # Fill interior holes (like screw holes on RSH-12 Heavy/QD!) via 4-connected flood-fill from image border!
    outside = np.zeros_like(mask)
    stack = []
    for iu in range(nu):
        for iv in (0, nv - 1):
            if not mask[iu, iv] and not outside[iu, iv]:
                outside[iu, iv] = True; stack.append((iu, iv))
    for iv in range(nv):
        for iu in (0, nu - 1):
            if not mask[iu, iv] and not outside[iu, iv]:
                outside[iu, iv] = True; stack.append((iu, iv))
    while stack:
        ci, cj = stack.pop()
        for di, dj in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            ni, nj = ci + di, cj + dj
            if 0 <= ni < nu and 0 <= nj < nv and not mask[ni, nj] and not outside[ni, nj]:
                outside[ni, nj] = True
                stack.append((ni, nj))
    solid = ~outside

    # Optional clean clip (e.g., trim jagged top-front trigger beak cleanly!)
    if clip_u_max is not None:
        gu_all = u0 + np.arange(nu) * step
        solid[gu_all > clip_u_max, :] = False
    if clip_v_min is not None:
        gv_all = v0 + np.arange(nv) * step
        solid[:, gv_all < clip_v_min] = False

    # Separable Gaussian blur of binary mask -> smooth iso-contour at 0.50 (erases sharp jaggies naturally!)
    rad = max(2, int(round(smooth_r_mm / step)))
    kern = np.exp(-0.5 * (np.arange(-rad, rad + 1) * step / max(smooth_r_mm * 0.55, 0.2)) ** 2)
    kern /= kern.sum()
    fld = solid.astype(np.float64)
    # Apply 2 passes of smooth to create clean filleted CAD corners
    for _ in range(2):
        tmp = np.pad(fld, ((0, 0), (rad, rad)), mode="constant")
        out_v = np.zeros_like(fld)
        for k, w in enumerate(kern):
            out_v += w * tmp[:, k:k + nv]
        tmp2 = np.pad(out_v, ((rad, rad), (0, 0)), mode="constant")
        out_u = np.zeros_like(fld)
        for k, w in enumerate(kern):
            out_u += w * tmp2[k:k + nu, :]
        fld = out_u

    # Marching-squares iso-contour at threshold 0.52 (slightly conservative inward)
    thr = 0.52
    segs = []
    # Vectorized edge crossings on grid cells
    f00 = fld[:-1, :-1]
    f10 = fld[:-1, 1:]
    f11 = fld[1:, 1:]
    f01 = fld[1:, :-1]
    c_idx = (f00 > thr).astype(np.int32) | ((f10 > thr).astype(np.int32) << 1) | ((f11 > thr).astype(np.int32) << 2) | ((f01 > thr).astype(np.int32) << 3)
    # Lookup table of edge pairs (0=bottom, 1=right, 2=top, 3=left)
    MS_TABLE = {
        1: [(3, 0)], 2: [(0, 1)], 3: [(3, 1)], 4: [(1, 2)],
        5: [(3, 2), (0, 1)], 6: [(0, 2)], 7: [(3, 2)], 8: [(2, 3)],
        9: [(2, 0)], 10: [(0, 3), (1, 2)], 11: [(2, 1)], 12: [(1, 3)],
        13: [(1, 0)], 14: [(0, 3)],
    }
    nz_u, nz_v = np.where((c_idx > 0) & (c_idx < 15))
    edge_map = {}

    def edge_pt(iu, iv, e):
        if e == 0:
            t = (thr - fld[iu, iv]) / (fld[iu, iv + 1] - fld[iu, iv] + 1e-12)
            return (v0 + (iv + t) * step, u0 + iu * step), (iu, iv, 0)
        elif e == 1:
            t = (thr - fld[iu, iv + 1]) / (fld[iu + 1, iv + 1] - fld[iu, iv + 1] + 1e-12)
            return (v0 + (iv + 1) * step, u0 + (iu + t) * step), (iu, iv + 1, 1)
        elif e == 2:
            t = (thr - fld[iu + 1, iv]) / (fld[iu + 1, iv + 1] - fld[iu + 1, iv] + 1e-12)
            return (v0 + (iv + t) * step, u0 + (iu + 1) * step), (iu + 1, iv, 0)
        else:
            t = (thr - fld[iu, iv]) / (fld[iu + 1, iv] - fld[iu, iv] + 1e-12)
            return (v0 + iv * step, u0 + (iu + t) * step), (iu, iv, 1)

    adj = {}
    pts_dict = {}
    for iu, iv in zip(nz_u, nz_v):
        code = int(c_idx[iu, iv])
        for ea, eb in MS_TABLE[code]:
            pa, ka = edge_pt(int(iu), int(iv), ea)
            pb, kb = edge_pt(int(iu), int(iv), eb)
            pts_dict[ka] = pa
            pts_dict[kb] = pb
            adj.setdefault(ka, []).append(kb)
            adj.setdefault(kb, []).append(ka)

    # Trace longest closed loop
    visited = set()
    best_loop = []
    for start in adj:
        if start in visited:
            continue
        loop = [start]
        visited.add(start)
        cur = start
        while True:
            nxt = [n for n in adj[cur] if n not in visited]
            if not nxt:
                break
            cur = nxt[0]
            visited.add(cur)
            loop.append(cur)
        if len(loop) > len(best_loop):
            best_loop = loop

    poly = np.asarray([pts_dict[k] for k in best_loop], dtype=np.float64)
    poly = ensure_ccw(poly)
    poly = resample_closed_polyline(poly, step_mm=1.2)
    poly = smooth_closed_polyline(poly, iters=5, lam=0.32)
    if inset_mm > 0:
        poly = inward_offset_polyline(poly, inset_mm)
        poly = resample_closed_polyline(poly, step_mm=1.2)
    return poly


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def add_host_reference_to_scene(host_bin: str, fr: GripFrame, name: str, crop_box_mm, color=(0.25, 0.28, 0.33, 1.0), met=0.6, rgh=0.4):
    """Add cropped real host pistol mesh into scene for editable .blend inspection & clay preview."""
    _, verts, tris = build_host_bvh(host_bin, fr, crop_box_mm=crop_box_mm)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(int(x) for x in t) for t in tris])
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    mat = bpy.data.materials.new(f"Mat_{name}")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rgh
    me.materials.append(mat)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    return obj


def render_cad_preview_png(objs_visible, fr: GripFrame, out_png: Path, side_sign: float = 1.0, elev_deg: float = 10.0, azim_deg: float = 18.0, dist_mm: float = 210.0):
    """Fast crisp Blender Workbench/EEVEE studio preview of the newly built CAD panel on its real host pistol."""
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.studio_light = "studio.sl"
    scene.display.shading.color_type = "MATERIAL"
    scene.display.shading.show_cavity = True
    scene.display.shading.cavity_type = "BOTH"
    scene.display.shading.cavity_ridge_factor = 1.15
    scene.display.shading.cavity_valley_factor = 1.35
    scene.display.shading.show_specular_highlight = True
    scene.render.resolution_x = 900
    scene.render.resolution_y = 700
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("PrevWorld")
    scene.world.color = (0.08, 0.10, 0.13)

    # Camera looking at fr.origin from side_sign * e_side rotated by azim/elev
    az = math.radians(azim_deg)
    el = math.radians(elev_deg)
    c_dir = (
        fr.e_side * (side_sign * math.cos(el) * math.cos(az))
        + fr.e_fwd * (math.cos(el) * math.sin(az))
        + fr.e_up * math.sin(el)
    )
    c_pos = fr.origin + c_dir * dist_mm
    cam_data = bpy.data.cameras.new("PrevCam")
    cam_data.lens = 75.0
    cam_data.clip_start = 1.0
    cam_data.clip_end = 5000.0
    cam = bpy.data.objects.new("PrevCam", cam_data)
    scene.collection.objects.link(cam)
    cam.location = Vector(tuple(c_pos))
    # Point camera at fr.origin with camera-up aligned to fr.e_up (so grip appears upright in preview!)
    fwd_cam = (Vector(tuple(fr.origin)) - cam.location).normalized()
    up_ref = Vector(tuple(fr.e_up)).normalized()
    right_cam = fwd_cam.cross(up_ref).normalized()
    true_up = right_cam.cross(fwd_cam).normalized()
    rot_m = Matrix((
        (right_cam.x, true_up.x, -fwd_cam.x, 0.0),
        (right_cam.y, true_up.y, -fwd_cam.y, 0.0),
        (right_cam.z, true_up.z, -fwd_cam.z, 0.0),
        (0.0, 0.0, 0.0, 1.0),
    ))
    cam.matrix_world = Matrix.Translation(cam.location) @ rot_m
    scene.camera = cam

    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.hide_render = (obj not in objs_visible)
            obj.hide_viewport = (obj not in objs_visible)

    scene.render.filepath = str(out_png)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    bpy.data.cameras.remove(cam_data)


# ===========================================================================
# BUILDER 1: M1911 (Walnut-Inset Parallel CNC Frame + 2 Real Screw Bushings + Frontstrap)
# ===========================================================================
def build_m1911():
    print("\n=== [1/7] Building M1911 Custom Grip Surface ===")
    reset_scene()
    fr = GripFrame(frames_json["m1911"])
    bvh, _, _ = build_host_bvh("host_m1911.bin", fr, crop_box_mm=(25.0, -32.0, 28.0, -60.0, 60.0))

    # Crisp parallel rounded-stadium inlay strictly inside honey-walnut border (v in [-18.4, +2.8], u in [-48.2, +48.2])
    # Leaves a uniform ~3.2 mm warm walnut rim all around!
    outer_poly = fillet_polygon([
        (-18.2, -48.0),
        ( +2.6, -48.0),
        ( +2.6, +48.0),
        (-18.2, +48.0),
    ], radii=4.4, arc_segs=8)

    # Real M1911 grip screw cutouts with 3D countersunk gunmetal-steel bushings!
    holes = [
        {"vc": -9.34, "uc": +41.89, "r_in": 3.55, "r_out": 5.15, "r_gutter": 5.80, "h_bevel": 0.78, "mat_collar": 4},
        {"vc": -8.35, "uc": -42.55, "r_in": 3.55, "r_out": 5.15, "r_gutter": 5.80, "h_bevel": 0.78, "mat_collar": 4},
    ]

    border_prof = [
        (0.00, -0.14, -99.0, 2),   # Seated skirt tucked inside walnut
        (0.55, +0.72, +0.16, 2),   # 45-deg CNC outer bevel crest
        (1.95, +0.72, +0.16, 3),   # Parallel satin-gunmetal CNC frame rail
        (2.45, +0.44, +0.14, 3),   # Recessed shadow gutter
        (2.95, +0.58, +0.18, 1),   # Glass-smooth stipple bed (0.58mm smoothly clears center medallion with ZERO lump!)
    ]

    # Uniform UV0 scale: 96 mm height -> 0.90 of 4K (38.4 px/mm!)
    uv_scale = 0.90 / 98.0  # UV units per mm
    uv_origin = (-7.8, 0.0)

    out_dir = MODEL_DIR / "m1911"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {}
    objs = {}
    for is_high, tag in [(True, "HighPoly"), (False, "LowPoly")]:
        bm = bmesh.new()
        mat_l = bm.faces.layers.int.new("mat_id")
        uv_l = bm.loops.layers.uv.new("UVMap")

        for sgn, uv_off in [(-1.0, (0.20, 0.50)), (+1.0, (0.56, 0.50))]:
            sampler = HostSideSampler(bvh, fr, sgn, (-20.0, 5.0), (-50.0, 50.0),
                                      grid_step_mm=0.60, smooth_sigma_mm=2.8, bridge_zones=None)
            build_conformal_side_panel(
                bm, mat_l, uv_l, outer_poly, sampler, fr,
                uv_origin_vu=uv_origin, uv_scale_inv=uv_scale, uv_offset=uv_off,
                border_profile=border_prof, bed_relief_mm=0.58,
                bed_grid_mm=1.65, poly_step_mm=1.35, holes=holes, is_high=is_high,
            )

        # Clean matching CNC-bordered frontstrap anti-slip strip (fwd_sign = +1.0)
        build_conformal_strap_panel(
            bm, mat_l, uv_l, bvh, fr, fwd_sign=+1.0,
            s_half_mm=6.6, u_lo_mm=-25.5, u_hi_mm=+25.5,
            uv_origin_su=(0.0, 0.0), uv_scale_inv=uv_scale, uv_offset=(0.86, 0.50),
            corner_r_mm=1.8, bevel_w_mm=1.35, gutter_w_mm=0.45, bed_relief_mm=0.34,
            is_high=is_high,
        )

        if not is_high:
            res["clearance"] = verify_bvh_clearance(bm, mat_l, bvh, fr)
        nv, nt = export_bmesh_to_ue_bin(bm, uv_l, mat_l, out_dir / f"M1911_GripSurface_{tag}.bin")
        res[tag] = {"verts": nv, "tris": nt}
        objs[tag] = make_blender_object(f"M1911_GripSurface_{tag}", bm, uv_l, mat_l)
        bm.free()

    host_obj = add_host_reference_to_scene("host_m1911.bin", fr, "Host_M1911", (25.0, -35.0, 35.0, -60.0, 62.0),
                                           color=(0.48, 0.30, 0.14, 1.0), met=0.1, rgh=0.45)
    render_cad_preview_png([host_obj, objs["LowPoly"]], fr, PREV_DIR / "Prev01_M1911.png", side_sign=+1.0, azim_deg=14.0, dist_mm=265.0)
    objs["HighPoly"].hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "M1911_GripSurface_HiLo.blend"))
    print("  M1911:", res)
    return res


# ===========================================================================
# BUILDER 2: G18 (Agency Arms / TTI CNC Laser Border Inside FDE Frame + Front/Back Straps)
# ===========================================================================
def build_g18():
    print("\n=== [2/7] Building G18 Custom Laser-Bordered Grip Surface ===")
    reset_scene()
    fr = GripFrame(frames_json["g18"])
    # Rotate G18 in-plane grip axis +4.2 deg toward true Glock 22-deg centerline so front & back edges are strictly symmetric!
    rot_rad = math.radians(-4.2)
    eu_new = fr.e_up * math.cos(rot_rad) + fr.e_fwd * math.sin(rot_rad)
    ef_new = -fr.e_up * math.sin(rot_rad) + fr.e_fwd * math.cos(rot_rad)
    fr.e_up = eu_new / np.linalg.norm(eu_new)
    fr.e_fwd = ef_new / np.linalg.norm(ef_new)

    bvh, _, _ = build_host_bvh("host_g18.bin", fr, crop_box_mm=(24.0, -40.0, 42.0, -56.0, 56.0))

    # Probe exact flat FDE side wall of host_g18 (+v = front/finger-grooves, -v = rear/backstrap!)
    s_probe = HostSideSampler(bvh, fr, +1.0, (-30.0, 32.0), (-46.0, 42.0), grid_step_mm=0.70, smooth_sigma_mm=1.2)
    wall_mask = s_probe.s_raw >= 12.6
    rear_pts, front_pts = [], []
    for iu, u in enumerate(s_probe.us):
        if u < -35.5 or u > 29.0:
            continue
        vs_ok = s_probe.vs[wall_mask[iu]]
        if len(vs_ok) >= 8:
            # Inset 3.0 mm from BOTH frontstrap & backstrap so crisp uniform smooth FDE border frames the recessed panel!
            v_rear  = float(vs_ok.min()) + 3.0
            v_front = float(vs_ok.max()) - 3.0
            if v_front - v_rear > 16.0:
                rear_pts.append((v_rear, float(u)))
                front_pts.append((v_front, float(u)))
    rp = np.asarray(rear_pts)
    fp = np.asarray(front_pts)
    mr, br = np.polyfit(rp[:, 1], rp[:, 0], 1)  # rear edge (-v)
    mf, bf = np.polyfit(fp[:, 1], fp[:, 0], 1)  # front edge (+v, finger-groove side!)

    u_bot = -35.0
    u_top_r = +25.5   # Rear upper under beavertail
    u_top_f = +28.5   # Front upper right below trigger-guard undercut!
    v_br = mr * u_bot + br
    v_bf = mf * u_bot + bf
    v_tr = mr * u_top_r + br
    v_tf = mf * u_top_f + bf
    print(f"  G18 Agency Arms CNC trapezoid (true 22deg): rear=[{v_br:.1f},{v_tr:.1f}] front=[{v_bf:.1f},{v_tf:.1f}] u=[{u_bot},{u_top_f}]")

    # Right side (+s): clean full-height parallel Agency Arms trapezoid (no mag release button on right!)
    poly_right = fillet_polygon([
        (v_br, u_bot),
        (v_bf, u_bot),
        (v_tf, u_top_f),
        (v_tr, u_top_r),
    ], radii=[3.2, 3.2, 3.4, 3.4], arc_segs=7)

    # Left side (-s): identical parallel trapezoid + crisp stepped relief notch at UPPER-FRONT (+v, finger-groove side!) for Glock mag release!
    u_notch_bot = u_top_f - 11.5
    v_nf = mf * u_notch_bot + bf
    poly_left = fillet_polygon([
        (v_br, u_bot),
        (v_bf, u_bot),
        (v_nf, u_notch_bot),
        (v_tf - 7.8, u_notch_bot),
        (v_tf - 7.8, u_top_f - 1.2),
        (v_tr, u_top_r),
    ], radii=[3.4, 3.4, 3.2, 3.2, 3.2, 3.6], arc_segs=7)

    border_prof = [
        (0.00, -0.14, -99.0, 2),   # Seated skirt tucked cleanly into FDE frame
        (0.50, +0.62, +0.12, 2),   # Crisp laser-cut outer bevel crest
        (1.65, +0.62, +0.12, 3),   # Parallel CNC frame rail
        (2.15, +0.34, +0.08, 3),   # Deep laser shadow channel
        (2.65, +0.48, +0.12, 1),   # Silky flat recessed stipple bed
    ]

    # Zero-overlap metric UV0 layout (width ~39mm * 0.0086 = 0.335 UV, height ~63.5mm * 0.0086 = 0.546 UV -> 35.2 px/mm!)
    uv_scale = 0.0086
    uv_origin = (0.5 * (v_br + v_bf), 0.5 * (u_bot + u_top_f))

    out_dir = MODEL_DIR / "g18"
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {}
    objs = {}
    for is_high, tag in [(True, "HighPoly"), (False, "LowPoly")]:
        bm = bmesh.new()
        mat_l = bm.faces.layers.int.new("mat_id")
        uv_l = bm.loops.layers.uv.new("UVMap")

        for sgn, poly_use, uv_off in [
            (-1.0, poly_left,  (0.21, 0.50)),
            (+1.0, poly_right, (0.60, 0.50)),
        ]:
            sampler = HostSideSampler(bvh, fr, sgn, (-28.0, 30.0), (-42.0, 36.0),
                                      grid_step_mm=0.65, smooth_sigma_mm=2.2)
            build_conformal_side_panel(
                bm, mat_l, uv_l, poly_use, sampler, fr,
                uv_origin_vu=uv_origin, uv_scale_inv=uv_scale, uv_offset=uv_off,
                border_profile=border_prof, bed_relief_mm=0.48,
                bed_grid_mm=1.65, poly_step_mm=1.35, is_high=is_high,
            )

        # Clean Agency Arms bordered backstrap strip (-e_fwd = rear backstrap on G18, wraps ALL OEM waffle blocks cleanly & glove-tight!)
        build_conformal_strap_panel(
            bm, mat_l, uv_l, bvh, fr, fwd_sign=-1.0,
            s_half_mm=8.4, u_lo_mm=-32.0, u_hi_mm=+13.5,
            uv_origin_su=(0.0, -9.25), uv_scale_inv=uv_scale, uv_offset=(0.895, 0.50),
            corner_r_mm=1.8, bevel_w_mm=1.15, gutter_w_mm=0.35, bed_relief_mm=0.26,
            is_high=is_high,
        )

        if not is_high:
            res["clearance"] = verify_bvh_clearance(bm, mat_l, bvh, fr)
        nv, nt = export_bmesh_to_ue_bin(bm, uv_l, mat_l, out_dir / f"G18_GripSurface_{tag}.bin")
        res[tag] = {"verts": nv, "tris": nt}
        objs[tag] = make_blender_object(f"G18_GripSurface_{tag}", bm, uv_l, mat_l)
        bm.free()

    host_obj = add_host_reference_to_scene("host_g18.bin", fr, "Host_G18", (24.0, -40.0, 42.0, -56.0, 56.0),
                                           color=(0.56, 0.48, 0.34, 1.0), met=0.05, rgh=0.52)
    render_cad_preview_png([host_obj, objs["LowPoly"]], fr, PREV_DIR / "Prev02_G18.png", side_sign=-1.0, azim_deg=-14.0, dist_mm=225.0)
    objs["HighPoly"].hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "G18_GripSurface_HiLo.blend"))
    print("  G18:", res)
    return res


# ===========================================================================
# BUILDER 3 & 4: PIT VIPER 2011 (Standard 3-Pattern Surface + Hero VIP Viper Scales!)
# ===========================================================================
def build_pv2011_pair():
    print("\n=== [3/7 & 4/7] Building Pit Viper 2011 Standard + Hero VIP Viper Scales ===")
    reset_scene()
    fr = GripFrame(frames_json["pv2011"])
    bvh, _, _ = build_host_bvh("host_pv2011.bin", fr, crop_box_mm=(24.0, -35.0, 35.0, -44.0, 46.0))

    # Extract smooth razor-clean 2011 recessed window perimeter directly from old_pv2011_surf (verified flush with 2011 grip module!)
    raw_poly = extract_smooth_side_contour_from_bin("old_pv2011_surf.bin", fr, s_thresh_ratio=0.58, inset_mm=0.45, smooth_r_mm=1.8)
    # Also construct clean analytical 4-corner 2011 trapezoid fitted directly to raw_poly so edges are laser-straight CNC!
    # Check raw_poly corners:
    # Bottom-left (min v, min u), Bottom-right (max v, min u), Top-right (max v, max u), Top-left (min v, upper-left)
    vmin_p, umin_p = raw_poly.min(axis=0)
    vmax_p, umax_p = raw_poly.max(axis=0)
    # Fit straight lines to the 4 sides of raw_poly!
    # Left (rear, v < -12), Right (front, v > +12), Bottom (u < -26), Top (u > +16 & v in [-16,+16])
    left_m = (raw_poly[:, 0] < vmin_p + 5.0) & (raw_poly[:, 1] > umin_p + 6.0) & (raw_poly[:, 1] < 16.0)
    right_m = (raw_poly[:, 0] > vmax_p - 5.0) & (raw_poly[:, 1] > umin_p + 6.0) & (raw_poly[:, 1] < 24.0)
    bot_m = (raw_poly[:, 1] < umin_p + 4.5) & (raw_poly[:, 0] > vmin_p + 5.0) & (raw_poly[:, 0] < vmax_p - 5.0)
    top_m = (raw_poly[:, 1] > 17.0) & (raw_poly[:, 0] > vmin_p + 4.0) & (raw_poly[:, 0] < vmax_p - 4.0)

    ml, bl = np.polyfit(raw_poly[left_m, 1], raw_poly[left_m, 0], 1)   # v = ml*u + bl
    mr, br = np.polyfit(raw_poly[right_m, 1], raw_poly[right_m, 0], 1) # v = mr*u + br
    mb, bb = np.polyfit(raw_poly[bot_m, 0], raw_poly[bot_m, 1], 1)     # u = mb*v + bb
    mt, bt = np.polyfit(raw_poly[top_m, 0], raw_poly[top_m, 1], 1)     # u = mt*v + bt

    def intersect_vu(m_vu, b_vu, m_uv, b_uv):
        # v = m_vu * u + b_vu; u = m_uv * v + b_uv => v*(1 - m_vu*m_uv) = m_vu*b_uv + b_vu
        v = (m_vu * b_uv + b_vu) / (1.0 - m_vu * m_uv)
        u = m_uv * v + b_uv
        return (float(v), float(u))

    c_bl = intersect_vu(ml, bl, mb, bb)
    c_br = intersect_vu(mr, br, mb, bb)
    c_tr = intersect_vu(mr, br, mt, bt)
    c_tl = intersect_vu(ml, bl, mt, bt)
    # Inset front edge 1.6mm & rear edge 0.8mm so CNC bevel sits 100% cleanly on flat cheek (zero edge ripples!)
    c_bl = (c_bl[0] + 0.8, c_bl[1] + 0.6)
    c_br = (c_br[0] - 1.6, c_br[1] + 0.6)
    c_tr = (c_tr[0] - 1.6, c_tr[1] - 0.8)
    c_tl = (c_tl[0] + 0.8, c_tl[1] - 0.4)
    print(f"  PV2011 laser-straight CNC trapezoid corners: BL={c_bl} BR={c_br} TR={c_tr} TL={c_tl}")

    outer_poly = fillet_polygon([c_bl, c_br, c_tr, c_tl], radii=[3.8, 3.8, 4.0, 4.0], arc_segs=8)

    # Standard 3-pattern border profile (crisp double-bevel obsidian frame, +0.58mm bed clearance -> zero upper-ridge sliver!)
    std_border = [
        (0.00, -0.14, -99.0, 2),
        (0.50, +0.68, +0.20, 2),
        (1.65, +0.68, +0.20, 3),
        (2.15, +0.38, +0.16, 3),
        (2.60, +0.58, +0.24, 1),
    ]

    # Hero VIP Viper Scales border profile: outer dark DLC chamfer + 3D recessed copper-bronze PVD pinstripe groove + inner shadow gutter!
    # Total inward offset 3.35 + 0.38 = 3.73 mm < 3.8 mm corner fillet -> 100% pinch-free CNC miters at all 4 corners!
    vip_border = [
        (0.00, -0.14, -99.0, 2),   # Seated skirt tucked cleanly into 2011 module
        (0.38, +0.62, +0.18, 2),   # Outer DLC bevel crest
        (1.08, +0.62, +0.18, 5),   # Outer lip of copper-bronze PVD pinstripe channel
        (1.32, +0.44, +0.14, 5),   # Recessed copper-bronze PVD metallic pinstripe bottom-outer
        (1.98, +0.44, +0.14, 5),   # Recessed copper-bronze PVD metallic pinstripe bottom-inner (0.90mm crisp bronze line!)
        (2.22, +0.58, +0.18, 2),   # Inner obsidian lip
        (2.62, +0.58, +0.18, 3),   # Inner edge before shadow gutter
        (2.98, +0.30, +0.12, 3),   # Dark AO shadow gutter separating frame from 3D scales
        (3.35, +0.46, +0.18, 1),   # Outer boundary of 3D Viper Scales bed
    ]

    # Exact Pit Viper 2011 Crest Medallion position (lower-rear corner matching original VIP badge!)
    vip_medallions = [{
        "vc": c_bl[0] + 8.5,
        "uc": c_bl[1] + 9.8,
        "r_rim": 4.4,
        "r_moat_in": 4.95,
        "r_moat_out": 5.55,
        "h_rim": 0.78,
        "mat_id": 6,
        "crest_fn": viper_crest_medallion_sculpt_mm,
    }]

    # Zero-overlap metric UV0 layout (42.7mm * 0.0078 = 0.333 UV wide -> Left [0.04..0.37], Right [0.43..0.76], Straps [0.83..0.96] -> 31.9 px/mm!)
    uv_scale = 0.0078
    uv_origin = (0.0, 0.0)

    out_dir = MODEL_DIR / "pv2011"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    preview_objs = {}

    for variant, b_prof, meds, sc_fn, stem in [
        ("pv2011",     std_border, None,           None,                   "PV2011_GripSurface"),
        ("pv2011_vip", vip_border, vip_medallions, viper_scales_sculpt_mm, "PV2011_VipViperGrip"),
    ]:
        res = {}
        for is_high, tag in [(True, "HighPoly"), (False, "LowPoly")]:
            bm = bmesh.new()
            mat_l = bm.faces.layers.int.new("mat_id")
            uv_l = bm.loops.layers.uv.new("UVMap")

            for sgn, uv_off in [(-1.0, (0.21, 0.50)), (+1.0, (0.60, 0.50))]:
                sampler = HostSideSampler(bvh, fr, sgn, (-24.0, 24.0), (-36.0, 38.0),
                                          grid_step_mm=0.60, smooth_sigma_mm=2.2)
                build_conformal_side_panel(
                    bm, mat_l, uv_l, outer_poly, sampler, fr,
                    uv_origin_vu=uv_origin, uv_scale_inv=uv_scale, uv_offset=uv_off,
                    border_profile=b_prof, bed_relief_mm=0.48 if variant == "pv2011_vip" else 0.58,
                    bed_grid_mm=1.20 if variant == "pv2011_vip" else 1.35,
                    poly_step_mm=1.25, medallions=meds, sculpt_fn=sc_fn, is_high=is_high,
                )

            # Frontstrap (+e_fwd) & Backstrap (-e_fwd) matching bordered wrap strips (zero V overlap, strictly below beavertail!)
            build_conformal_strap_panel(
                bm, mat_l, uv_l, bvh, fr, fwd_sign=+1.0,
                s_half_mm=7.4, u_lo_mm=c_br[1] + 2.0, u_hi_mm=c_tr[1] - 4.5,
                uv_origin_su=(0.0, 0.0), uv_scale_inv=uv_scale, uv_offset=(0.895, 0.74),
                corner_r_mm=1.8, bevel_w_mm=1.25, gutter_w_mm=0.40, bed_relief_mm=0.34,
                is_high=is_high, sculpt_fn=sc_fn,
            )
            build_conformal_strap_panel(
                bm, mat_l, uv_l, bvh, fr, fwd_sign=-1.0,
                s_half_mm=7.4, u_lo_mm=c_bl[1] + 2.0, u_hi_mm=c_tl[1] - 5.5,
                uv_origin_su=(0.0, 0.0), uv_scale_inv=uv_scale, uv_offset=(0.895, 0.25),
                corner_r_mm=1.8, bevel_w_mm=1.25, gutter_w_mm=0.40, bed_relief_mm=0.34,
                is_high=is_high, sculpt_fn=sc_fn,
            )

            if not is_high:
                res["clearance"] = verify_bvh_clearance(bm, mat_l, bvh, fr)
            nv, nt = export_bmesh_to_ue_bin(bm, uv_l, mat_l, out_dir / f"{stem}_{tag}.bin")
            res[tag] = {"verts": nv, "tris": nt}
            o = make_blender_object(f"{stem}_{tag}", bm, uv_l, mat_l)
            preview_objs[f"{variant}_{tag}"] = o
            bm.free()
        results[variant] = res
        print(f"  {variant}:", res)

    host_obj = add_host_reference_to_scene("host_pv2011.bin", fr, "Host_PV2011", (24.0, -35.0, 35.0, -44.0, 46.0),
                                           color=(0.14, 0.16, 0.19, 1.0), met=0.75, rgh=0.36)
    render_cad_preview_png([host_obj, preview_objs["pv2011_LowPoly"]], fr, PREV_DIR / "Prev03_PV2011_Std.png", side_sign=+1.0, azim_deg=18.0, dist_mm=185.0)
    render_cad_preview_png([host_obj, preview_objs["pv2011_vip_HighPoly"]], fr, PREV_DIR / "Prev04_PV2011_VIP.png", side_sign=+1.0, azim_deg=18.0, dist_mm=185.0)
    for k, o in preview_objs.items():
        if "HighPoly" in k:
            o.hide_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "PitViper2011_GripSurfaces_HiLo.blend"))
    return results


# ===========================================================================
# BUILDER 5, 6, 7: RSH-12 (Factory + HeavyGrip + QuickDrawGrip Unified 4K Atlas!)
# ===========================================================================
def build_rsh12_trio():
    print("\n=== [5/7, 6/7, 7/7] Building RSH-12 Factory + HeavyGrip + QuickDrawGrip Trio ===")
    reset_scene()
    out_dir = MODEL_DIR / "rsh12"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}

    # Unified RSH-12 4K UV0 Atlas layout (ZERO overlap across all 3 grip bodies -> shared 4K material per pattern!):
    #   Factory L/R:    U in [0.02, 0.49], V in [0.04, 0.96]  (scale ~ 0.0082 UV/mm -> 33.5 px/mm!)
    #   HeavyGrip L/R:  U in [0.51, 0.98], V in [0.52, 0.98]  (scale ~ 0.0048 UV/mm -> 19.7 px/mm!)
    #   QuickDraw L/R:  U in [0.51, 0.98], V in [0.02, 0.48]  (scale ~ 0.0048 UV/mm -> 19.7 px/mm!)
    SPECS = [
        {
            "key": "rsh12_factory",
            "stem": "RSH12_Factory_GripSurface",
            "host_bin": "host_rsh12.bin",
            "surf_bin": "old_rsh12_surf.bin",
            "inset_mm": 0.85,
            "smooth_r_mm": 2.4,
            "clip_u_max": 35.0,   # Trims jagged upper trigger-guard needle into clean smooth radius!
            "clip_v_min": -21.0,  # Removes thin horizontal trigger-beak spike cleanly!
            "holes": None,
            "uv_scale": 0.0062,
            "uv_offs": [(-1.0, (0.13, 0.50)), (+1.0, (0.37, 0.50))],
            "prev_png": "Prev05_RSH12_Factory.png",
        },
        {
            "key": "rsh12_heavy",
            "stem": "RSH12_HeavyGrip_Surface",
            "host_bin": "host_rsh12_heavy.bin",
            "surf_bin": "old_rsh12_heavy_surf.bin",
            "inset_mm": 0.55,
            "smooth_r_mm": 2.6,
            "clip_u_max": None,
            "clip_v_min": None,
            "holes": [{"vc": +4.00, "uc": -24.00, "r_in": 2.95, "r_out": 4.90, "r_gutter": 5.55, "h_bevel": 0.72, "mat_collar": 4}],
            "uv_scale": 0.0048,
            "uv_offs": [(-1.0, (0.63, 0.75)), (+1.0, (0.86, 0.75))],
            "prev_png": "Prev06_RSH12_Heavy.png",
        },
        {
            "key": "rsh12_qd",
            "stem": "RSH12_QuickDrawGrip_Surface",
            "host_bin": "host_rsh12_qd.bin",
            "surf_bin": "old_rsh12_qd_surf.bin",
            "inset_mm": 0.55,
            "smooth_r_mm": 2.6,
            "clip_u_max": None,
            "clip_v_min": None,
            "holes": [{"vc": +4.50, "uc": -24.00, "r_in": 2.90, "r_out": 4.85, "r_gutter": 5.50, "h_bevel": 0.72, "mat_collar": 4}],
            "uv_scale": 0.0048,
            "uv_offs": [(-1.0, (0.63, 0.25)), (+1.0, (0.86, 0.25))],
            "prev_png": "Prev07_RSH12_QuickDraw.png",
        },
    ]

    rsh_border = [
        (0.00, -0.14, -99.0, 2),   # Seated elastomer skirt tucked cleanly inside steel/rubber recess
        (0.52, +0.66, +0.18, 2),   # Thick heavy industrial chamfered outer border crest
        (1.85, +0.66, +0.18, 3),   # Parallel chamfered industrial elastomer border rail
        (2.32, +0.32, +0.12, 3),   # Deep AO shadow gutter
        (2.78, +0.50, +0.18, 1),   # Parallel stipple bed (zero corner pinch!)
    ]

    for sp in SPECS:
        key = sp["key"]
        fr = GripFrame(frames_json[key])
        bvh, _, _ = build_host_bvh(sp["host_bin"], fr, crop_box_mm=(25.0, -40.0, 40.0, -62.0, 56.0))
        poly = extract_smooth_side_contour_from_bin(
            sp["surf_bin"], fr, s_thresh_ratio=0.55,
            inset_mm=sp["inset_mm"], smooth_r_mm=sp["smooth_r_mm"],
            clip_u_max=sp["clip_u_max"], clip_v_min=sp["clip_v_min"],
        )
        vmin_p, umin_p = poly.min(axis=0)
        vmax_p, umax_p = poly.max(axis=0)
        uv_origin = (0.5 * (vmin_p + vmax_p), 0.5 * (umin_p + umax_p))

        res = {}
        lo_obj = None
        for is_high, tag in [(True, "HighPoly"), (False, "LowPoly")]:
            bm = bmesh.new()
            mat_l = bm.faces.layers.int.new("mat_id")
            uv_l = bm.loops.layers.uv.new("UVMap")
            for sgn, uv_off in sp["uv_offs"]:
                sampler = HostSideSampler(bvh, fr, sgn, (vmin_p - 2.0, vmax_p + 2.0), (umin_p - 2.0, umax_p + 2.0),
                                          grid_step_mm=0.65, smooth_sigma_mm=1.5)
                build_conformal_side_panel(
                    bm, mat_l, uv_l, poly, sampler, fr,
                    uv_origin_vu=uv_origin, uv_scale_inv=sp["uv_scale"], uv_offset=uv_off,
                    border_profile=rsh_border, bed_relief_mm=0.50,
                    bed_grid_mm=1.80, poly_step_mm=1.40, holes=sp["holes"], is_high=is_high,
                )
            if not is_high:
                res["clearance"] = verify_bvh_clearance(bm, mat_l, bvh, fr)
            nv, nt = export_bmesh_to_ue_bin(bm, uv_l, mat_l, out_dir / f"{sp['stem']}_{tag}.bin")
            res[tag] = {"verts": nv, "tris": nt}
            o = make_blender_object(f"{sp['stem']}_{tag}", bm, uv_l, mat_l)
            if is_high:
                o.hide_viewport = True
            else:
                lo_obj = o
            bm.free()

        host_obj = add_host_reference_to_scene(sp["host_bin"], fr, f"Host_{key}", (25.0, -40.0, 40.0, -62.0, 56.0),
                                               color=(0.24, 0.26, 0.29, 1.0), met=0.78, rgh=0.38)
        render_cad_preview_png([host_obj, lo_obj], fr, PREV_DIR / sp["prev_png"], side_sign=+1.0, azim_deg=16.0, dist_mm=225.0)
        results[key] = res
        print(f"  {key}:", res)

    bpy.ops.wm.save_as_mainfile(filepath=str(out_dir / "RSH12_GripSurfaces_HiLo.blend"))
    return results


if __name__ == "__main__":
    all_metrics = {}
    all_metrics["m1911"] = build_m1911()
    all_metrics["g18"] = build_g18()
    all_metrics.update(build_pv2011_pair())
    all_metrics.update(build_rsh12_trio())
    (MODEL_DIR / "cad_build_metrics.json").write_text(json.dumps(all_metrics, indent=2), encoding="utf-8")
    print("\nALL_7_CAD_BUILT_OK ->", MODEL_DIR / "cad_build_metrics.json")
