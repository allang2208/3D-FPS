r"""Shared Blender 5.1 Precision Hard-Surface CAD Helpers, Weighted-Normal NPZ Exporter,
and BVHTree Host-Pistol Mating & Clearance Validator for PistolExclusiveMuzzles_20261226.

Coordinate Convention (100% locked to UE 5.8 C++ Mount Transforms):
  - All authoring is in MILLIMETERS (mm) in Blender space:
      pos_bl_mm = (x_ue_mm, -y_ue_mm, z_ue_mm)
      +X_bl = Forward toward muzzle exit (+X_ue)
      +Y_bl = Left / Port side (-Y_ue)
      +Z_bl = Up (+Z_ue)
  - On UE .bin export:
      co_ue_cm = pos_bl_mm * [0.1, -0.1, 0.1]
      n_ue     = n_bl      * [1.0, -1.0, 1.0]
"""
import json, math, sys
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

ROOT = Path(r"D:\FPS3D\FPSGAME")
WORK_ROOT = ROOT / r"Work\PistolExclusiveMuzzles_20261226"
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PistolExclusiveMuzzles_20261226")
TRUTH_DIR = PROD_ROOT / "RefTruth"
REV_ROOT  = Path(r"F:\FPSGAMEData\ArtReviews\Weapons\PistolExclusiveMuzzles_20261226")
for d in (WORK_ROOT, PROD_ROOT, REV_ROOT):
    d.mkdir(parents=True, exist_ok=True)

# Unified 16-ID Calibrated Firearms Metal & Finish Palette (synced 1:1 with step2_bake_4k_pbr.py)
MAT_DLC_CHARCOAL    = 1   # Pit Viper matte charcoal-black DLC anodized billet (M=0.84, R=0.38)
MAT_DLC_MACHINED    = 2   # Pit Viper CNC machined chamfer / dark titanium highlight (M=0.90, R=0.28)
MAT_BRONZE_TIN      = 3   # Pit Viper satin copper-bronze TiN muzzle crown insert (M=0.93, R=0.24)
MAT_CARBON_RECESS   = 4   # Dark fouled/carbon-blued expansion port & bore cavity (M=0.52, R=0.72)
MAT_STAINLESS_SATIN = 5   # DW715 brushed satin stainless steel matching chrome shroud (M=0.96, R=0.23)
MAT_STAINLESS_POL   = 6   # DW715 mirror-chamfered stainless bevel / trim ring (M=0.98, R=0.14)
MAT_BLUED_PVD       = 7   # DW715 dark blued/PVD steel inner baffles & recessed crown (M=0.88, R=0.32)
MAT_TUNGSTEN_WEIGHT = 8   # DW715 dark-blued heavy tungsten/steel counterweight belly (M=0.82, R=0.40)
MAT_PARKER_DARK     = 9   # RSH-12 Russian matte charcoal parkerized steel body (M=0.86, R=0.44)
MAT_TITANIUM_BEAD   = 10  # RSH-12 bead-blasted dark titanium-gray QD collar & clamp band (M=0.92, R=0.33)
MAT_HEAT_BLUED      = 11  # RSH-12 heat-blued heavy internal blast baffle steel (M=0.88, R=0.34)
MAT_HARDWARE_DARK   = 12  # Black-oxide hardened steel hex / Torx fasteners (M=0.88, R=0.30)
MAT_CAVITY_DEEP     = 13  # Deep screw socket / interior baffle shadow cavity (M=0.25, R=0.86)
MAT_LASER_BED       = 14  # Dedicated flat cheek bed for crisp 4K world-space laser markings (inherits base)


def u2b(x_ue_mm, y_ue_mm, z_ue_mm):
    return Vector((float(x_ue_mm), float(-y_ue_mm), float(z_ue_mm)))


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = "MILLIMETERS"


def ensure_col(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    return c


def load_truth_bin_bl_mm(bin_path: Path):
    """Load Step 0 .bin mesh and convert UE-mm -> Blender-mm (negating Y and flipping winding!)."""
    with bin_path.open("rb") as fp:
        head = json.loads(fp.readline().decode("utf-8"))
        nv, nt = int(head["vertices"]), int(head["triangles"])
        P_ue = np.fromfile(fp, dtype=np.float32, count=nv * 3).reshape(nv, 3)
        F = np.fromfile(fp, dtype=np.int32, count=nt * 3).reshape(nt, 3)
        M = np.fromfile(fp, dtype=np.int32, count=nt)
    P_bl = P_ue.copy()
    P_bl[:, 1] *= -1.0
    F_bl = F[:, [0, 2, 1]].copy()
    return head, P_bl, F_bl, M


def import_truth_ref_to_col(bin_path: Path, name: str, col, exclude_slot_substr=()):
    head, P_bl, F_bl, M = load_truth_bin_bl_mm(bin_path)
    slots = head.get("slot_names", [])
    excl = {i for i, sn in enumerate(slots) if any(sub.lower() in sn.lower() for sub in exclude_slot_substr)}
    if excl:
        keep = np.array([int(m) not in excl for m in M], dtype=bool)
        F_use = F_bl[keep]
    else:
        F_use = F_bl
    me = bpy.data.meshes.new(name)
    me.from_pydata(P_bl.tolist(), [], F_use.tolist())
    me.update()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.hide_render = True
    return ob, P_bl, F_use, M, slots


def ensure_outward_bm(bm):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Verify positive signed volume for closed shells
    vol = 0.0
    for f in bm.faces:
        if len(f.verts) >= 3:
            v0 = f.verts[0].co
            for i in range(1, len(f.verts) - 1):
                vol += v0.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6.0
    if vol < -1e-4:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])


def rounded_rect_yz(cy, cz, hy, hz, r, segs_corner=4):
    """2D counter-clockwise rounded/chamfered rectangle in (Y_bl, Z_bl) plane."""
    r = min(float(r), hy * 0.92, hz * 0.92)
    pts = []
    corners = [
        (cy + hy - r, cz + hz - r, 0.0,           0.5 * math.pi),
        (cy - hy + r, cz + hz - r, 0.5 * math.pi, math.pi),
        (cy - hy + r, cz - hz + r, math.pi,       1.5 * math.pi),
        (cy + hy - r, cz - hz + r, 1.5 * math.pi, 2.0 * math.pi),
    ]
    for ky, kz, a0, a1 in corners:
        for s in range(segs_corner + 1):
            a = a0 + (a1 - a0) * (s / max(1, segs_corner))
            pts.append((ky + r * math.cos(a), kz + r * math.sin(a)))
    return _dedup_2d(pts)


def chamfered_rect_yz(cy, cz, hy, hz, c_top, c_bot=None):
    """8-vertex crisp CNC chamfered octagon in (Y_bl, Z_bl) plane (CCW)."""
    if c_bot is None:
        c_bot = c_top
    ct = min(float(c_top), hy * 0.9, hz * 0.9)
    cb = min(float(c_bot), hy * 0.9, hz * 0.9)
    pts = [
        (cy + hy,      cz + hz - ct),
        (cy + hy - ct, cz + hz),
        (cy - hy + ct, cz + hz),
        (cy - hy,      cz + hz - ct),
        (cy - hy,      cz - hz + cb),
        (cy - hy + cb, cz - hz),
        (cy + hy - cb, cz - hz),
        (cy + hy,      cz - hz + cb),
    ]
    return _dedup_2d(pts)


def _dedup_2d(pts, eps=0.02):
    out = []
    for y, z in pts:
        if not out or math.hypot(y - out[-1][0], z - out[-1][1]) > eps:
            out.append((float(y), float(z)))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def make_extruded_profile_x(name, pts_yz, x0, x1, col, mat_id, cap_start=True, cap_end=True):
    """Extrude a 2D (Y_bl, Z_bl) polygon cleanly along X from x0 to x1."""
    bm = bmesh.new()
    r0 = [bm.verts.new((float(x0), float(y), float(z))) for y, z in pts_yz]
    r1 = [bm.verts.new((float(x1), float(y), float(z))) for y, z in pts_yz]
    n = len(r0)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if cap_start:
        bm.faces.new(tuple(reversed(r0)))
    if cap_end:
        bm.faces.new(tuple(r1))
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_loft_x(name, x_rings_yz, col, mat_id, cap_start=True, cap_end=True):
    """Loft a list of (x_mm, [(y,z), ...]) with equal vertex counts along X."""
    bm = bmesh.new()
    rings = []
    for x_mm, pts in x_rings_yz:
        rings.append([bm.verts.new((float(x_mm), float(y), float(z))) for y, z in pts])
    n = len(rings[0])
    for ri in range(len(rings) - 1):
        a, b = rings[ri], rings[ri + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_start:
        bm.faces.new(tuple(reversed(rings[0])))
    if cap_end:
        bm.faces.new(tuple(rings[-1]))
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_lathe_x(name, rx_profile, cy, cz, segs, col, mat_id, cap_start=True, cap_end=True):
    """Revolve [(x_mm, r_mm), ...] around axis parallel to X at (cy, cz)."""
    bm = bmesh.new()
    rings = []
    for x_mm, r_mm in rx_profile:
        ring = []
        for s in range(segs):
            a = math.tau * (s / float(segs))
            ring.append(bm.verts.new((float(x_mm), float(cy + r_mm * math.cos(a)), float(cz + r_mm * math.sin(a)))))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        a, b = rings[ri], rings[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((a[s], a[sn], b[sn], b[s]))
    if cap_start:
        bm.faces.new(tuple(reversed(rings[0])))
    if cap_end:
        bm.faces.new(tuple(rings[-1]))
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_tube_x(name, outer_xr, inner_xr, cy, cz, segs, col, mat_id):
    """Watertight hollow annular lathe along X (outer profile forward, inner profile backward)."""
    bm = bmesh.new()
    prof = list(outer_xr) + list(reversed(inner_xr))
    rings = []
    for x_mm, r_mm in prof:
        ring = []
        for s in range(segs):
            a = math.tau * (s / float(segs))
            ring.append(bm.verts.new((float(x_mm), float(cy + r_mm * math.cos(a)), float(cz + r_mm * math.sin(a)))))
        rings.append(ring)
    nr = len(rings)
    for ri in range(nr):
        a, b = rings[ri], rings[(ri + 1) % nr]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((a[s], a[sn], b[sn], b[s]))
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_box(name, x0, x1, y0, y1, z0, z1, col, mat_id, bevel_w=0.0, bevel_segs=2):
    bm = bmesh.new()
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (2, 3, 7, 6),
        (0, 4, 7, 3), (1, 2, 6, 5),
    ]
    for f in faces:
        bm.faces.new([verts[i] for i in f])
    ensure_outward_bm(bm)
    ob = bm_to_obj(name, bm, col, mat_id)
    if bevel_w > 0.0:
        apply_bevel(ob, bevel_w, segs=bevel_segs, angle_deg=25.0)
    return ob


def make_cylinder_dir(name, p0, p1, radius, segs, col, mat_id):
    p0 = Vector(p0); p1 = Vector(p1)
    d = p1 - p0
    L = d.length
    assert L > 1e-5
    axis = d / L
    ref = Vector((0, 0, 1)) if abs(axis.z) < 0.9 else Vector((1, 0, 0))
    u_v = axis.cross(ref).normalized()
    v_v = axis.cross(u_v).normalized()
    bm = bmesh.new()
    r0, r1 = [], []
    for s in range(segs):
        a = math.tau * (s / float(segs))
        off = (u_v * math.cos(a) + v_v * math.sin(a)) * radius
        r0.append(bm.verts.new(p0 + off))
        r1.append(bm.verts.new(p1 + off))
    for s in range(segs):
        sn = (s + 1) % segs
        bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(tuple(reversed(r0)))
    bm.faces.new(tuple(r1))
    ensure_outward_bm(bm)
    return bm_to_obj(name, bm, col, mat_id)


def make_hex_or_torx_bolt(name, center, outward_dir, head_r, head_h, socket_r, socket_d,
                          col, mat_head, mat_cavity, high=True, torx=False):
    """Build a genuine countersunk military hex or Torx socket cap screw with dark inner drive recess!"""
    c = Vector(center)
    n = Vector(outward_dir).normalized()
    ref = Vector((0, 0, 1)) if abs(n.z) < 0.9 else Vector((1, 0, 0))
    u_v = n.cross(ref).normalized()
    v_v = n.cross(u_v).normalized()

    segs = 24 if high else 12
    bm = bmesh.new()
    face_mats = []

    # Outer cylindrical chamfered head from -head_h*0.45 (embedded base) to +head_h*0.55
    z_levels = [
        (-head_h * 0.50, head_r * 0.96),
        ( head_h * 0.30, head_r),
        ( head_h * 0.55, head_r * 0.84),
    ]
    rings = []
    for dz, rr in z_levels:
        ring = []
        for s in range(segs):
            a = math.tau * (s / float(segs))
            ring.append(bm.verts.new(c + n * dz + (u_v * math.cos(a) + v_v * math.sin(a)) * rr))
        rings.append(ring)
    for ri in range(len(rings) - 1):
        a, b = rings[ri], rings[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((a[s], a[sn], b[sn], b[s]))
            face_mats.append((f, mat_head))
    # Rear cap
    f_rear = bm.faces.new(tuple(reversed(rings[0])))
    face_mats.append((f_rear, mat_head))

    # Inner hex or 6-lobe Torx drive socket
    n_drv = 24 if (torx and high) else (12 if torx else 6)
    ring_top_in = []
    ring_bot_in = []
    for s in range(n_drv):
        a = math.tau * (s / float(n_drv))
        rr = socket_r * (1.0 + (0.16 * math.cos(6.0 * a) if torx else 0.0))
        off = (u_v * math.cos(a) + v_v * math.sin(a)) * rr
        ring_top_in.append(bm.verts.new(c + n * (head_h * 0.55) + off))
        ring_bot_in.append(bm.verts.new(c + n * (head_h * 0.55 - socket_d) + off))

    # Annular face between top outer ring and drive rim (triangulate cleanly via closest angular pairing!)
    # Match outer ring (segs) to inner ring (n_drv) using radial stepping when segs is multiple of n_drv or simple fan bridge
    # Ensure exact divisibility by forcing segs = 24 (high) or 12 (low) for both hex (6) and torx (12/24)!
    if segs % n_drv != 0:
        # rebuild outer top ring? Better: always pick segs=24 (high) or 12 (low)!
        pass
    step = segs // n_drv
    top_out = rings[-1]
    for di in range(n_drv):
        dn = (di + 1) % n_drv
        o0 = di * step
        for k in range(step):
            oa = top_out[(o0 + k) % segs]
            ob = top_out[(o0 + k + 1) % segs]
            ia = ring_top_in[di]
            ib = ring_top_in[dn] if k == step - 1 else ring_top_in[di]
            if ia == ib:
                f = bm.faces.new((oa, ob, ia))
            else:
                f = bm.faces.new((oa, ob, ib, ia))
            face_mats.append((f, mat_head))
    # Socket walls & floor
    for di in range(n_drv):
        dn = (di + 1) % n_drv
        f = bm.faces.new((ring_top_in[di], ring_top_in[dn], ring_bot_in[dn], ring_bot_in[di]))
        face_mats.append((f, mat_cavity))
    f_bot = bm.faces.new(tuple(ring_bot_in))
    face_mats.append((f_bot, mat_cavity))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Tag per-face mat_id via bmesh int layer!
    mat_layer = bm.faces.layers.int.new("mat_id")
    for f, mid in face_mats:
        if f.is_valid:
            f[mat_layer] = int(mid)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob["mat_id"] = int(mat_head)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return ob


def bm_to_obj(name, bm, col, mat_id, smooth_deg=36.0, uv_scale=1.0, cage=0.55, depth=2.20):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
        me.attributes["mat_id"].data.foreach_set("value", [int(mat_id)] * len(me.polygons))
    ob["mat_id"] = int(mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"] = float(uv_scale)
    ob["cage"] = float(cage)
    ob["depth"] = float(depth)
    ob["axis_snap"] = 1
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    return ob


def set_meta(ob, mat_id=None, smooth_deg=None, uv_scale=None, cage=None, depth=None, axis_snap=None):
    if mat_id is not None:
        ob["mat_id"] = int(mat_id)
        if "mat_id" not in ob.data.attributes:
            ob.data.attributes.new("mat_id", "INT", "FACE")
        ob.data.attributes["mat_id"].data.foreach_set("value", [int(mat_id)] * len(ob.data.polygons))
    if smooth_deg is not None: ob["smooth_deg"] = float(smooth_deg)
    if uv_scale   is not None: ob["uv_scale"]   = float(uv_scale)
    if cage       is not None: ob["cage"]       = float(cage)
    if depth      is not None: ob["depth"]      = float(depth)
    if axis_snap  is not None: ob["axis_snap"]  = int(axis_snap)


def _apply_all_modifiers(ob):
    deps = bpy.context.evaluated_depsgraph_get()
    ob_eval = ob.evaluated_get(deps)
    me_new = bpy.data.meshes.new_from_object(ob_eval, preserve_all_data_layers=True, depsgraph=deps)
    old_me = ob.data
    ob.modifiers.clear()
    ob.data = me_new
    if old_me.users == 0:
        bpy.data.meshes.remove(old_me)
    return ob


def apply_boolean_cut(target_ob, cutter_ob, operation="DIFFERENCE", remove_cutter=True, cutter_mat_id=None):
    """Apply Blender 5.1 EXACT Boolean while preserving target's face mat_ids and tagging newly cut faces!"""
    if cutter_mat_id is not None:
        set_meta(cutter_ob, mat_id=cutter_mat_id)
    mod = target_ob.modifiers.new("Bool", "BOOLEAN")
    mod.operation = operation
    mod.solver = "EXACT"
    mod.object = cutter_ob
    mod.use_self = False
    mod.use_hole_tolerant = True
    bpy.context.view_layer.update()
    _apply_all_modifiers(target_ob)
    if remove_cutter:
        me_c = cutter_ob.data
        bpy.data.objects.remove(cutter_ob, do_unlink=True)
        if me_c and me_c.users == 0:
            bpy.data.meshes.remove(me_c)
    # Clean tiny degenerate faces & ensure outward normals
    bm = bmesh.new()
    bm.from_mesh(target_ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(target_ob.data)
    bm.free()
    target_ob.data.polygons.foreach_set("use_smooth", [True] * len(target_ob.data.polygons))
    target_ob.data.update()
    return target_ob


def apply_bevel(ob, width, segs=3, angle_deg=26.0, clamp=True, profile=0.5):
    if width <= 0.0:
        return ob
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = float(width)
    mod.segments = int(segs)
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(float(angle_deg))
    mod.use_clamp_overlap = bool(clamp)
    mod.profile = float(profile)
    mod.harden_normals = False
    bpy.context.view_layer.update()
    _apply_all_modifiers(ob)
    ob.data.polygons.foreach_set("use_smooth", [True] * len(ob.data.polygons))
    ob.data.update()
    return ob


def tag_faces_by_fn(ob, fn_face_mat_id):
    """Re-tag per-face mat_id using fn(face_center_bl_mm, face_normal_bl, cur_mat_id) -> int."""
    me = ob.data
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    cur = np.empty(len(me.polygons), dtype=np.int32)
    me.attributes["mat_id"].data.foreach_get("value", cur)
    out = []
    for p, m in zip(me.polygons, cur):
        out.append(int(fn_face_mat_id(p.center, p.normal, int(m))))
    me.attributes["mat_id"].data.foreach_set("value", out)
    me.update()


def finalize_weighted_tri_mesh(ob, smooth_deg=34.0):
    """Apply clean Weighted Normal + Triangulate preserving flat CNC surfaces with ZERO pillowing!"""
    # Mark sharp edges above smooth_deg so WeightedNormal keeps crisp CNC boundaries
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.003)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    thr = math.radians(float(smooth_deg))
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thr)
        else:
            e.smooth = False
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Apply WEIGHTED_NORMAL + TRIANGULATE(keep_custom_normals=True)
    wn = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    wn.mode = "FACE_AREA"
    wn.weight = 75
    wn.keep_sharp = True
    tri = ob.modifiers.new("Triangulate", "TRIANGULATE")
    tri.quad_method = "BEAUTY"
    tri.ngon_method = "BEAUTY"
    tri.keep_custom_normals = True
    bpy.context.view_layer.update()
    _apply_all_modifiers(ob)
    return ob


def export_collection_to_npz_weighted(col, out_npz: Path, out_json: Path, apply_weighted=True):
    """Export all mesh objects in `col` to `low.npz`/`high.npz` + `*_meta.json`
    using Blender 5.1's true evaluated WEIGHTED_NORMAL corner normals!"""
    all_p, all_f, all_n, all_m, all_i = [], [], [], [], []
    meta = []
    v_off = 0
    objs = sorted([o for o in col.objects if o.type == "MESH"], key=lambda o: o.name)

    for ob in objs:
        # Clone mesh so master .blend stays clean/editable if needed, or finalize copy
        tmp_me = ob.data.copy()
        tmp_ob = bpy.data.objects.new("_tmp_exp", tmp_me)
        bpy.context.scene.collection.objects.link(tmp_ob)
        tmp_ob.matrix_world = ob.matrix_world.copy()
        # Bake world transform into mesh
        if tmp_ob.matrix_world != Matrix.Identity(4):
            tmp_me.transform(tmp_ob.matrix_world)
            tmp_ob.matrix_world = Matrix.Identity(4)

        smooth_deg = float(ob.get("smooth_deg", 34.0))
        if apply_weighted:
            finalize_weighted_tri_mesh(tmp_ob, smooth_deg=smooth_deg)
        else:
            tri = tmp_ob.modifiers.new("Tri", "TRIANGULATE")
            tri.keep_custom_normals = True
            bpy.context.view_layer.update()
            _apply_all_modifiers(tmp_ob)

        me = tmp_ob.data
        me.update()
        nv = len(me.vertices)
        nf = len(me.polygons)
        if nf == 0:
            bpy.data.objects.remove(tmp_ob, do_unlink=True)
            bpy.data.meshes.remove(me)
            continue

        p = np.empty(nv * 3, dtype=np.float32)
        me.vertices.foreach_get("co", p)
        p = p.reshape(-1, 3)

        f = np.empty(nf * 3, dtype=np.int32)
        me.polygons.foreach_get("vertices", f)
        f = f.reshape(-1, 3)

        # Read Blender 5.1 exact evaluated corner normals!
        cn = np.empty(nf * 3 * 3, dtype=np.float32)
        me.corner_normals.foreach_get("vector", cn)
        n_corner = cn.reshape(nf, 3, 3)
        # Guard against zero-length normals
        lens = np.linalg.norm(n_corner, axis=2, keepdims=True)
        bad = (lens[:, :, 0] < 1e-6)
        if np.any(bad):
            v0, v1, v2 = p[f[:, 0]], p[f[:, 1]], p[f[:, 2]]
            fn = np.cross(v1 - v0, v2 - v0)
            fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
            for ci in range(3):
                n_corner[bad[:, ci], ci] = fn[bad[:, ci]]
        else:
            n_corner = n_corner / lens

        if "mat_id" in me.attributes:
            m_arr = np.empty(nf, dtype=np.int32)
            me.attributes["mat_id"].data.foreach_get("value", m_arr)
        else:
            m_arr = np.full(nf, int(ob.get("mat_id", 1)), dtype=np.int32)

        all_p.append(p)
        all_f.append(f + v_off)
        all_n.append(n_corner.astype(np.float32))
        all_m.append(m_arr.astype(np.uint8))
        all_i.append(np.full(nf, len(meta), dtype=np.int32))
        v_off += nv

        clean_name = ob.name.split(".")[0]
        rec = {
            "name": clean_name,
            "mat_id": int(ob.get("mat_id", 1)),
            "tris": int(nf),
            "uv_scale": float(ob.get("uv_scale", 1.0)),
            "axis_snap": int(ob.get("axis_snap", 1)),
            "max_aspect": float(ob.get("max_aspect", 0.0)),
            "cage": float(ob.get("cage", 0.55)),
            "depth": float(ob.get("depth", 2.20)),
            "is_decal": 0,
        }
        if "part_group" in ob:
            rec["part_group"] = str(ob["part_group"])
        meta.append(rec)

        bpy.data.objects.remove(tmp_ob, do_unlink=True)
        bpy.data.meshes.remove(me)

    np.savez_compressed(
        out_npz,
        p=np.concatenate(all_p, axis=0),
        f=np.concatenate(all_f, axis=0),
        n=np.concatenate(all_n, axis=0),
        m=np.concatenate(all_m, axis=0),
        i=np.concatenate(all_i, axis=0),
    )
    out_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    total_f = sum(r["tris"] for r in meta)
    print(f"EXPORTED_NPZ {out_npz.name}: objs={len(meta)} verts={v_off:,} tris={total_f:,}", flush=True)
    return total_f


def validate_fit_against_host(low_npz: Path, host_bin: Path, label: str,
                              exclude_host_slots=(), sight_slot_substr=None,
                              expected_x_max_mm=None, name_prefix=None):
    """Quantitative BVHTree & Bounding-Box fit gate against the REAL exported UE 5.8 host pistol!"""
    L = np.load(low_npz)
    P = L["p"]
    F = L["f"]
    if name_prefix is not None:
        meta = json.loads(low_npz.with_name(low_npz.stem + "_meta.json").read_text(encoding="utf-8"))
        keep_i = {idx for idx, r in enumerate(meta) if r["name"].startswith(name_prefix)}
        mask = np.isin(L["i"], list(keep_i))
        F = F[mask]
        P_used = P[np.unique(F.ravel())]
    else:
        P_used = P

    mn = P_used.min(axis=0); mx = P_used.max(axis=0)
    # Convert back to UE-mm for clear reporting
    mn_ue = [round(float(mn[0]), 3), round(float(-mx[1]), 3), round(float(mn[2]), 3)]
    mx_ue = [round(float(mx[0]), 3), round(float(-mn[1]), 3), round(float(mx[2]), 3)]

    head, Ph, Fh, Mh = load_truth_bin_bl_mm(host_bin)
    slots = head["slot_names"]
    excl = {i for i, s in enumerate(slots) if any(k.lower() in s.lower() for k in exclude_host_slots)}
    keep_h = np.array([int(m) not in excl for m in Mh], dtype=bool)
    Fh_vis = Fh[keep_h]

    # Build BVH on muzzle and check sight clearance if requested
    bvh_m = BVHTree.FromPolygons(P.tolist(), F.tolist())
    sight_overlap_tris = 0
    sight_min_dist_mm = None
    if sight_slot_substr:
        sids = {i for i, s in enumerate(slots) if sight_slot_substr.lower() in s.lower()}
        Fs = Fh[np.isin(Mh, list(sids))]
        if len(Fs) > 0:
            # Restrict to front sight (X > -35 mm)
            fc = Ph[Fs].mean(axis=1)
            Fs_front = Fs[fc[:, 0] > -35.0]
            if len(Fs_front) > 0:
                bvh_s = BVHTree.FromPolygons(Ph.tolist(), Fs_front.tolist())
                sight_overlap_tris = len(bvh_m.overlap(bvh_s))
                pts_s = Ph[np.unique(Fs_front.ravel())]
                dists = [bvh_m.find_nearest(Vector(pt))[3] for pt in pts_s]
                sight_min_dist_mm = round(float(min(dists)), 3)

    # Check closest distance from muzzle rear vertices to visible host pistol!
    bvh_h = BVHTree.FromPolygons(Ph.tolist(), Fh_vis.tolist())
    rear_pts = P_used[P_used[:, 0] <= mn[0] + 1.5]
    rear_dists = [bvh_h.find_nearest(Vector(pt))[3] for pt in rear_pts[::max(1, len(rear_pts)//200)]]
    rear_min_gap_mm = round(float(min(rear_dists)), 3) if rear_dists else -1.0

    tip_err_mm = round(abs(float(mx[0]) - float(expected_x_max_mm)), 4) if expected_x_max_mm is not None else 0.0
    rep = {
        "label": label,
        "tris": int(len(F)),
        "ue_mm_min": mn_ue,
        "ue_mm_max": mx_ue,
        "tip_err_mm": tip_err_mm,
        "rear_min_dist_to_host_mm": rear_min_gap_mm,
        "front_sight_overlap_tris": int(sight_overlap_tris),
        "front_sight_min_clearance_mm": sight_min_dist_mm,
    }
    print(f"FIT_GATE [{label}] {json.dumps(rep)}", flush=True)
    assert sight_overlap_tris == 0, f"FRONT SIGHT CLIPPING on {label}: {sight_overlap_tris} tris!"
    assert tip_err_mm <= 0.10, f"MUZZLE TIP DRIFT on {label}: {tip_err_mm} mm!"
    return rep
