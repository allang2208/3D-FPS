r"""FPSGAME | 12-Gauge Shotgun Exclusive Muzzles Upgrade (`ShotgunMuzzles_20261226`)
Step 1 — Blender 5.1 Production HighPoly & Watertight LowPoly CAD Authoring for ALL 5 Meshes:
  1. `CK12F`   (`SM_CK12F_Choke`)       : 118.0 x 31.9 x 29.6 mm, X in [-2.0, +116.0], Z_min = -13.60 mm
  2. `BC12V`   (`SM_BC12V_Birdcage`)    :  78.0 x 35.1 x 31.4 mm, X in [-2.0,  +76.0], Z_min = -13.60 mm
  3. `SV12X`   (`SM_SV12X_Suppressor`)  : 242.6 x 48.6 x 71.7 mm, X in [-2.0, +240.6], Z in [-52.3, +19.35] mm
  4. `SV12XLP` (`SM_SV12XLP_Suppressor`): 242.4 x 66.4 x 27.2 mm, X in [-2.0, +240.4], Z in [-13.60, +13.60] mm
  5. `DB12W`   (`SM_DB12W_Duckbill`)    : 110.6 x 70.0 x 27.2 mm, X in [-2.0, +108.6], Z in [-13.60, +13.65] mm

Coordinate convention (Model R2 Blender mm space, 1:1 aligned with UE-cm export `[+0.1, -0.1, +0.1]`):
  +X : Forward downrange (X = 0.0 barrel rim seat, X = -2.0 mm rear barrel overlap = UE -0.2 cm)
  ±Y : Starboard (-Y_bl -> +Y_ue) / Port (+Y_bl -> -Y_ue), strictly symmetric around Y = 0
  +Z : Up (12 o'clock); Super90 ExtendedTube top sits at Z = -13.98 mm -> Z_min = -13.60 mm gives +0.38 mm clearance!

Outputs (WORKFLOW.md §4.1):
  - Work (D):    D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2\{TAG}\{high,low}.npz + *_meta.json
  - Master (F):  F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2\ShotgunMuzzles_HiLo_Master.blend
"""
import json, math, sys, time
from math import cos, pi, radians, sin, tau
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector

sys.dont_write_bytecode = True
LMG_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\LMG201Upgrade_V3_20261221")
if str(LMG_TOOLS) not in sys.path:
    sys.path.insert(0, str(LMG_TOOLS))

from lmg201_v3_common import export_collection_to_npz

WORK_ROOT = Path(r"D:\FPS3D\FPSGAME\Work\ShotgunMuzzles_20261226\Model_R2")
PROD_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ShotgunMuzzles_20261226\Model_R2")
WORK_ROOT.mkdir(parents=True, exist_ok=True)
PROD_ROOT.mkdir(parents=True, exist_ok=True)

X, Y, Z = 0, 1, 2

# ==============================================================================
# 11-ID Special-Tier 12G Shotgun Military Material Palette (synced 1:1 with Step 2 Baker!)
# ==============================================================================
MAT_NITRIDE_STEEL = 1   # 4140 black-nitride hardened barrel steel
MAT_DLC_ARMOR     = 2   # Deep matte DLC armor housing / rear collar / hex nut / bumper lip
MAT_GUNMETAL      = 3   # Machined charcoal-gunmetal knurl rings & breacher crown
MAT_TI_SATIN      = 4   # Ti-6Al-4V satin bead-blasted titanium ribs / endcaps / cheek armor
MAT_TI_BRUSHED    = 5   # Bright brushed Ti-6Al-4V top spine / stiffening bridges
MAT_STAINLESS     = 6   # 17-4PH satin stainless crush washer & clamping tie-rods
MAT_TIN_GOLD      = 7   # Champagne TiN-PVD calibration bands, timing collars & hex bolts
MAT_HEAT_TI       = 8   # Burnt heat-anodized titanium crown / diffuser / choke taper / duckbill wedges
MAT_CARBON_BORE   = 9   # Deep matte carbon-fouled 12G inner bore & recessed bolt socket floor
MAT_CRIMSON_TDC   = 10  # Anodized crimson 12-o'clock TDC witness index pip

# Preview viewport materials (for clean visual inspection inside ShotgunMuzzles_HiLo_Master.blend)
MAT_SPECS = {
    MAT_NITRIDE_STEEL: ("SG_01_4140_NitridedSteel", (0.068, 0.075, 0.084), 1.0, 0.35),
    MAT_DLC_ARMOR:     ("SG_02_DLC_ArmorBlack",     (0.032, 0.037, 0.045), 1.0, 0.32),
    MAT_GUNMETAL:      ("SG_03_GunmetalChamfer",    (0.155, 0.168, 0.184), 1.0, 0.27),
    MAT_TI_SATIN:      ("SG_04_Ti6Al4V_Satin",      (0.325, 0.342, 0.364), 1.0, 0.30),
    MAT_TI_BRUSHED:    ("SG_05_Ti6Al4V_Brushed",    (0.470, 0.488, 0.512), 1.0, 0.23),
    MAT_STAINLESS:     ("SG_06_StainlessHardware",  (0.600, 0.618, 0.640), 1.0, 0.19),
    MAT_TIN_GOLD:      ("SG_07_TiN_ChampagneGold",  (0.610, 0.455, 0.185), 1.0, 0.19),
    MAT_HEAT_TI:       ("SG_08_HeatTi_Burnt",       (0.380, 0.285, 0.165), 1.0, 0.24),
    MAT_CARBON_BORE:   ("SG_09_CarbonBore",         (0.008, 0.008, 0.010), 0.65, 0.78),
    MAT_CRIMSON_TDC:   ("SG_10_CrimsonTDC",         (0.580, 0.042, 0.038), 0.25, 0.28),
}

BL_MATS = {}


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001
    sc.unit_settings.length_unit = "MILLIMETERS"
    BL_MATS.clear()
    for mid, (mname, rgb, met, rgh) in MAT_SPECS.items():
        m = bpy.data.materials.new(mname)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
        bsdf.inputs["Metallic"].default_value = met
        bsdf.inputs["Roughness"].default_value = rgh
        BL_MATS[mid] = m


# ==============================================================================
# Core Solid CAD Helpers (Watertight BMesh + EXACT Boolean + Controlled HiLo Detail)
# ==============================================================================
active_col = None


def make_col(name, parent=None):
    global active_col
    c = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(c)
    active_col = c
    return c


def xyz(axis, d, u, v):
    return (d, u, v) if axis == X else (u, d, v) if axis == Y else (u, v, d)


def circle_pts(cx, cy, r, n=48, phase=0.0):
    return [(cx + r * cos(i * tau / n + phase), cy + r * sin(i * tau / n + phase)) for i in range(n)]


def chamfer_rect(cx, cy, w, h, ch):
    hw, hh = w * 0.5, h * 0.5
    c = min(ch, hw * 0.48, hh * 0.48)
    return [
        (cx - hw + c, cy - hh), (cx + hw - c, cy - hh),
        (cx + hw, cy - hh + c), (cx + hw, cy + hh - c),
        (cx + hw - c, cy + hh), (cx - hw + c, cy + hh),
        (cx - hw, cy + hh - c), (cx - hw, cy - hh + c),
    ]


def asym_oct_pts(ry, z_bot, z_top, ch_top, ch_bot=None):
    if ch_bot is None:
        ch_bot = ch_top
    return [
        (-ry + ch_bot, z_bot), ( ry - ch_bot, z_bot),
        ( ry, z_bot + ch_bot), ( ry, z_top - ch_top),
        ( ry - ch_top, z_top), (-ry + ch_top, z_top),
        (-ry, z_top - ch_top), (-ry, z_bot + ch_bot),
    ]


def ensure_outward_shells(bm):
    """Guarantee every disconnected closed shell in BMesh has positive signed volume (outward normals)."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    visited = set()
    for seed_f in bm.faces:
        if seed_f in visited:
            continue
        stack = [seed_f]
        comp = []
        visited.add(seed_f)
        while stack:
            cf = stack.pop()
            comp.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        # Signed volume of connected component
        vol = 0.0
        for cf in comp:
            vs = [v.co for v in cf.verts]
            v0 = vs[0]
            for k in range(1, len(vs) - 1):
                vol += v0.dot(vs[k].cross(vs[k + 1])) / 6.0
        if vol < -1e-6:
            bmesh.ops.reverse_faces(bm, faces=comp)


def mk_mesh(name, verts, faces, mat_id):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    ensure_outward_shells(bm)
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new(name, me)
    active_col.objects.link(ob)
    ob.data.materials.append(BL_MATS[mat_id])
    ob["mat_id"] = int(mat_id)
    return ob


def finish(ob, mat_id, bevel=0.0, segs=2, smooth_deg=36.0, uv_scale=1.0, cage=0.65, depth=2.20, axis_snap=1, face_mat_fn=None):
    if bevel > 0.0 and segs > 0:
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel
        mod.segments = segs
        mod.limit_method = "ANGLE"
        mod.angle_limit = radians(26.0)
        mod.harden_normals = False
        mod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)

    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    ensure_outward_shells(bm)
    bm.to_mesh(me)
    bm.free()

    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if "mat_id" not in me.attributes:
        me.attributes.new("mat_id", "INT", "FACE")
    if face_mat_fn is not None:
        mvals = [int(face_mat_fn(p)) for p in me.polygons]
    else:
        mvals = [int(mat_id)] * len(me.polygons)
    me.attributes["mat_id"].data.foreach_set("value", mvals)

    ob["mat_id"]     = int(mat_id)
    ob["smooth_deg"] = float(smooth_deg)
    ob["uv_scale"]   = float(uv_scale)
    ob["cage"]       = float(cage)
    ob["depth"]      = float(depth)
    ob["axis_snap"]  = int(axis_snap)
    me.update()
    return ob


def bool_op(dst, cutter, op="DIFFERENCE"):
    mod = dst.modifiers.new("Bool", "BOOLEAN")
    mod.operation = op
    mod.solver = "EXACT"
    mod.object = cutter
    bpy.context.view_layer.objects.active = dst
    bpy.ops.object.modifier_apply(modifier=mod.name)
    me_c = cutter.data
    bpy.data.objects.remove(cutter, do_unlink=True)
    if me_c and me_c.users == 0:
        bpy.data.meshes.remove(me_c)
    return dst


def sweep_raw(name, axis, sections, mat_id, cap=True):
    """Build closed lofted solid along `axis` with sections sorted in ascending axis order."""
    sections = sorted(sections, key=lambda s: s[0])
    verts, faces = [], []
    n = len(sections[0][1])
    for d, pts in sections:
        assert len(pts) == n
        for u, v in pts:
            verts.append(xyz(axis, d, u, v))
    for k in range(len(sections) - 1):
        a, b = k * n, (k + 1) * n
        for i in range(n):
            j = (i + 1) % n
            faces.append((a + i, a + j, b + j, b + i))
    if cap:
        faces.append(tuple(range(n - 1, -1, -1)))
        base = (len(sections) - 1) * n
        faces.append(tuple(range(base, base + n)))
    return mk_mesh(name, verts, faces, mat_id)


def extr_raw(name, axis, pts, d0, d1, mat_id):
    return sweep_raw(name, axis, [(min(d0, d1), pts), (max(d0, d1), pts)], mat_id)


def slab_raw(name, axis, cu, cv, w, h, ch, d0, d1, mat_id):
    return extr_raw(name, axis, chamfer_rect(cu, cv, w, h, ch), d0, d1, mat_id)


def cyl_raw(name, axis, cu, cv, r, d0, d1, mat_id, n=48, phase=0.0):
    return extr_raw(name, axis, circle_pts(cu, cv, r, n, phase), d0, d1, mat_id)


def ring_tube_raw(name, axis, cu, cv, r_out, r_in, d0, d1, mat_id, n=48, phase=0.0):
    """Pure quad-topology analytical hollow cylinder (zero Boolean bridge edges -> 100% manifold after Bevel!)."""
    a0, a1 = min(d0, d1), max(d0, d1)
    po = circle_pts(cu, cv, r_out, n, phase)
    pi_ = circle_pts(cu, cv, r_in, n, phase)
    verts = (
        [xyz(axis, a0, u, v) for u, v in po] +
        [xyz(axis, a1, u, v) for u, v in po] +
        [xyz(axis, a0, u, v) for u, v in pi_] +
        [xyz(axis, a1, u, v) for u, v in pi_]
    )
    o0, o1, i0, i1 = 0, n, 2 * n, 3 * n
    faces = []
    for k in range(n):
        kn = (k + 1) % n
        faces.append((o0 + k, o0 + kn, o1 + kn, o1 + k))  # outer wall
        faces.append((i0 + k, i1 + k, i1 + kn, i0 + kn))  # inner bore wall
        faces.append((o0 + k, i0 + k, i0 + kn, o0 + kn))  # start annular cap
        faces.append((o1 + k, o1 + kn, i1 + kn, i1 + k))  # end annular cap
    return mk_mesh(name, verts, faces, mat_id)


def add_knurl_ring(name, x0, x1, r_out, r_in, teeth, mat_id, high=True, z_min_clip=None):
    """HighPoly: true 3D serrated teeth (pure quad-cap ring); LowPoly: smooth analytical cylinder."""
    if high:
        n = teeth * 2
        po = [((r_out if i % 2 == 0 else r_out - 0.55) * cos(i * tau / n),
               (r_out if i % 2 == 0 else r_out - 0.55) * sin(i * tau / n)) for i in range(n)]
        pi_ = circle_pts(0.0, 0.0, r_in, n)
        a0, a1 = min(x0, x1), max(x0, x1)
        verts = (
            [xyz(X, a0, u, v) for u, v in po] +
            [xyz(X, a1, u, v) for u, v in po] +
            [xyz(X, a0, u, v) for u, v in pi_] +
            [xyz(X, a1, u, v) for u, v in pi_]
        )
        o0, o1, i0, i1 = 0, n, 2 * n, 3 * n
        faces = []
        for k in range(n):
            kn = (k + 1) % n
            faces.append((o0 + k, o0 + kn, o1 + kn, o1 + k))
            faces.append((i0 + k, i1 + k, i1 + kn, i0 + kn))
            faces.append((o0 + k, i0 + k, i0 + kn, o0 + kn))
            faces.append((o1 + k, o1 + kn, i1 + kn, i1 + k))
        ob = mk_mesh(name, verts, faces, mat_id)
    else:
        ob = ring_tube_raw(name, X, 0.0, 0.0, r_out - 0.08, r_in, x0, x1, mat_id, n=32)
    if z_min_clip is not None and r_out > abs(z_min_clip) + 0.02:
        bool_op(ob, slab_raw(f"__{name}_zfl", Z, 0.5 * (x0 + x1), 0.0, abs(x1 - x0) + 4.0, 44.0, 0.2, -25.0, z_min_clip, mat_id), "DIFFERENCE")
    return finish(ob, mat_id, bevel=(0.04 if high else 0.05), segs=(2 if high else 1),
                  smooth_deg=34.0, uv_scale=1.05, cage=0.85, depth=2.60)


def add_hex_bolt(name, axis, loc, r_head, depth, mat_id, high=True, inward_sign=+1):
    """HighPoly: true 3D CNC socket-head cap screw with dark recessed hex socket floor (MAT_CARBON_BORE).
    LowPoly: clean 12-gon socket-head cap (hex socket & dark cavity bake razor-sharp into 4K NormalDX + BaseColor + AO!).
    `loc` is the base plane of the bolt head; bolt extrudes from 0 -> depth along +axis (or -axis if depth < 0).
    """
    n_c = 24 if high else 12
    d0, d1 = (0.0, depth) if depth >= 0.0 else (depth, 0.0)
    ob = cyl_raw(name, axis, 0.0, 0.0, r_head, d0, d1, mat_id, n=n_c)
    if high:
        if depth >= 0.0:
            s0, s1 = depth * 0.32, depth + 0.6
        else:
            s0, s1 = depth - 0.6, depth * 0.32
        sock = extr_raw(f"__{name}_hx", axis, circle_pts(0.0, 0.0, r_head * 0.54, 6), s0, s1, mat_id)
        bool_op(ob, sock, "DIFFERENCE")

    # Apply world location directly into vertices (clean identity matrix_world!)
    loc_v = Vector(loc)
    for v in ob.data.vertices:
        v.co += loc_v
    ob.data.update()

    # On HighPoly, tag interior socket walls & floor as MAT_CARBON_BORE so baked BaseColor/AO/ORM show crisp dark hex socket!
    face_fn = None
    if high:
        def _bolt_face_mat(poly):
            c = poly.center - loc_v
            if axis == X:
                rad = math.hypot(c.y, c.z)
                ax_d = c.x
            elif axis == Y:
                rad = math.hypot(c.x, c.z)
                ax_d = c.y
            else:
                rad = math.hypot(c.x, c.y)
                ax_d = c.z
            in_sock = (rad < r_head * 0.58) and (
                (depth >= 0.0 and ax_d > depth * 0.25 and ax_d < depth * 0.96)
                or (depth < 0.0 and ax_d < depth * 0.25 and ax_d > depth * 0.96)
            )
            return MAT_CARBON_BORE if in_sock else mat_id
        face_fn = _bolt_face_mat

    return finish(ob, mat_id, bevel=(0.08 if high else 0.06), segs=(2 if high else 1),
                  smooth_deg=34.0, uv_scale=0.95, cage=0.75, depth=2.60, face_mat_fn=face_fn)


def add_12g_rear_interface(prefix, x_back=-2.0, x_collar_end=10.0, r_collar=13.1, r_bore=9.3, high=True):
    """Shared 12-Gauge barrel collar interface (Ø26.2 mm OD, twin wrench flats, stainless crush washer; Z_min >= -13.6 mm)."""
    nc = 48 if high else 28
    col_ob = sweep_raw(f"{prefix}_RearCollar", X, [
        (x_back + 0.8,       circle_pts(0.0, 0.0, r_collar - 0.4, nc)),
        (x_back + 1.2,       circle_pts(0.0, 0.0, r_collar, nc)),
        (x_collar_end - 2.0, circle_pts(0.0, 0.0, r_collar + 0.20, nc)),
        (x_collar_end,       circle_pts(0.0, 0.0, r_collar + 0.45, nc)),
    ], MAT_DLC_ARMOR)
    for sgn in (-1, 1):
        wf = slab_raw(f"__{prefix}_wf_{sgn}", Y, 0.5 * (x_back + x_collar_end), 0.0,
                      abs(x_collar_end - x_back) * 0.52, 24.0, 0.5,
                      sgn * (r_collar - 1.1), sgn * (r_collar + 3.5), MAT_DLC_ARMOR)
        bool_op(col_ob, wf, "DIFFERENCE")
    bool_op(col_ob, cyl_raw(f"__{prefix}_cb", X, 0.0, 0.0, r_bore, x_back - 2.0, x_collar_end + 2.0, MAT_DLC_ARMOR, nc), "DIFFERENCE")
    finish(col_ob, MAT_DLC_ARMOR, bevel=(0.10 if high else 0.08), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=0.95)

    cw = ring_tube_raw(f"{prefix}_CrushWasher", X, 0.0, 0.0, r_collar - 0.2, r_bore + 0.4, x_back, x_back + 0.85, MAT_STAINLESS, nc)
    finish(cw, MAT_STAINLESS, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=36.0, uv_scale=0.70)


# ==============================================================================
# 01 | MODEL CK-12F — 收束器 (`shotgun_choke` -> SM_CK12F_Choke)
#   Envelope: X in [-2.0, +116.0] mm (L=118.0 mm), W=31.9 mm, Z in [-13.60, +15.95] mm
# ==============================================================================
def build_ck12f(col, high=True):
    global active_col
    active_col = col
    nc  = 64 if high else 32
    nb  = 48 if high else 24
    np_ = 20 if high else 10

    add_12g_rear_interface("CK12F", x_back=-2.0, x_collar_end=10.0, high=high)

    # 36-tooth hand-index knurl band (X = +10.0 .. +16.2 mm, Z_min = -13.60 mm)
    add_knurl_ring("CK12F_KnurlRing", 10.0, 16.2, 14.3, 9.4, 36, MAT_GUNMETAL, high=high, z_min_clip=-13.60)

    # Champagne-TiN calibrated constriction ring (X = +16.2 .. +24.2 mm, Z_min = -13.60 mm)
    tin_ring = sweep_raw("CK12F_TiNCalibBand", X, [
        (16.2, circle_pts(0.0, 0.0, 14.3, nc)),
        (17.2, circle_pts(0.0, 0.0, 15.1, nc)),
        (23.2, circle_pts(0.0, 0.0, 15.1, nc)),
        (24.2, circle_pts(0.0, 0.0, 14.3, nc)),
    ], MAT_TIN_GOLD)
    bool_op(tin_ring, cyl_raw("__ck_trh", X, 0.0, 0.0, 9.4, 14.0, 26.0, MAT_TIN_GOLD, nb), "DIFFERENCE")
    bool_op(tin_ring, slab_raw("__ck_trc", Z, 20.0, 0.0, 20.0, 40.0, 0.2, -20.0, -13.60, MAT_TIN_GOLD), "DIFFERENCE")
    finish(tin_ring, MAT_TIN_GOLD, bevel=(0.08 if high else 0.06), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=1.05)

    # Main 8-sided chamfered nitrided choke housing (X = +24.0 .. +98.0 mm, Z_min = -13.60 mm)
    ck_sec_a = asym_oct_pts(15.6, -13.60, 15.6, 4.4, 3.6)
    ck_sec_b = asym_oct_pts(14.8, -13.40, 14.8, 4.0, 3.4)
    ck_body = sweep_raw("CK12F_MainBody", X, [
        (24.0, ck_sec_b),
        (26.5, ck_sec_a),
        (95.0, ck_sec_a),
        (98.0, ck_sec_b),
    ], MAT_NITRIDE_STEEL)
    # Cut central 12G choke bore (18.6 mm) FIRST so ports pierce cleanly from hollow bore outward (0 non-manifold!)
    bool_op(ck_body, cyl_raw("__ck_bh", X, 0.0, 0.0, 9.3, 22.0, 100.0, MAT_NITRIDE_STEEL, nb), "DIFFERENCE")
    # Twin side lightening channels (X = +73.5 .. +91.5 mm)
    for sgn in (-1, 1):
        fl = slab_raw(f"__ck_fl_{sgn}", Y, 82.5, 0.0, 18.0, 6.4, 1.4, sgn * 14.3, sgn * 17.5, MAT_NITRIDE_STEEL)
        bool_op(ck_body, fl, "DIFFERENCE")
    if high:
        finish(ck_body, MAT_NITRIDE_STEEL, bevel=0.14, segs=3, smooth_deg=34.0, uv_scale=1.20)

    # 3 rings x 6 symmetric angled wad-stripper gas-bleed ports (18 through-ports canted 22 deg rearward, solid 6 o'clock!)
    from mathutils import Matrix as _M
    for px in (41.0, 54.0, 67.0):
        for ang_deg in (-15, 22, 58, 122, 158, 195):
            a = radians(ang_deg)
            if high:
                p_cut = sweep_raw(f"__ck_p_{px}_{ang_deg}", Z, [
                    ( 7.2, circle_pts(0.0, 0.0, 2.05, np_)),
                    (15.2, circle_pts(0.0, 0.0, 2.05, np_)),
                    (16.2, circle_pts(0.0, 0.0, 2.45, np_)),
                    (22.0, circle_pts(0.0, 0.0, 2.45, np_)),
                ], MAT_NITRIDE_STEEL)
            else:
                p_cut = cyl_raw(f"__ck_p_{px}_{ang_deg}", Z, 0.0, 0.0, 2.05, 7.2, 22.0, MAT_NITRIDE_STEEL, n=np_)
            # Tilt 22 deg rearward (-X) in radial plane, then revolve around barrel axis X to meridian angle `a`!
            p_cut.matrix_world = _M.Translation((px, 0.0, 0.0)) @ _M.Rotation(a - pi * 0.5, 4, "X") @ _M.Rotation(radians(-22.0), 4, "Y")
            bool_op(ck_body, p_cut, "DIFFERENCE")

    finish(ck_body, MAT_NITRIDE_STEEL, bevel=(0.0 if high else 0.08), segs=(0 if high else 1), smooth_deg=34.0, uv_scale=1.20)

    # Satin Ti-6Al-4V precision outer strengthening ribs (X = +33.2, +73.2 mm)
    for idx, rx in enumerate((33.2, 73.2)):
        rib = sweep_raw(f"CK12F_TiRib_{idx}", X, [
            (rx - 1.5, asym_oct_pts(15.95, -13.60, 15.95, 4.5, 3.6)),
            (rx + 1.5, asym_oct_pts(15.95, -13.60, 15.95, 4.5, 3.6)),
        ], MAT_TI_SATIN)
        inner_rib = sweep_raw(f"__ck_rh_{idx}", X, [
            (rx - 3.0, asym_oct_pts(14.50, -12.40, 14.50, 4.0, 3.2)),
            (rx + 3.0, asym_oct_pts(14.50, -12.40, 14.50, 4.0, 3.2)),
        ], MAT_TI_SATIN)
        bool_op(rib, inner_rib, "DIFFERENCE")
        finish(rib, MAT_TI_SATIN, bevel=(0.08 if high else 0.06), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.00)

    # Front precision choke sleeve & 4-slot wrench crown (X = +98.0 .. +116.0 mm; bottom milled flat at Z=-13.60!)
    ck_front = sweep_raw("CK12F_FrontConstrictionSleeve", X, [
        ( 98.0, circle_pts(0.0, 0.0, 13.6, nc)),
        (100.0, circle_pts(0.0, 0.0, 14.4, nc)),
        (114.2, circle_pts(0.0, 0.0, 14.4, nc)),
        (116.0, circle_pts(0.0, 0.0, 13.5, nc)),
    ], MAT_TI_SATIN)
    for ang_d in (0, 90, 180, 270):
        nc_w = slab_raw(f"__ck_wn_{ang_d}", X, 0.0, 0.0, 4.2, 34.0, 0.5, 111.5, 117.5, MAT_TI_SATIN)
        nc_w.rotation_euler = (radians(ang_d), 0.0, 0.0)
        bool_op(ck_front, nc_w, "DIFFERENCE")
    if high:
        # Crisp forward grip flutes carved into HighPoly (skip bottom flat clearance zone -> zero grazing cuts!)
        for i in range(16):
            a = i * tau / 16.0
            if sin(a) < -0.70:
                continue
            gc = cyl_raw(f"__ck_fg_{i}", X, 14.8 * cos(a), 14.8 * sin(a), 0.72, 102.0, 109.0, MAT_TI_SATIN, n=14)
            bool_op(ck_front, gc, "DIFFERENCE")
    bool_op(ck_front, cyl_raw("__ck_fb", X, 0.0, 0.0, 9.8, 96.0, 118.0, MAT_TI_SATIN, nb), "DIFFERENCE")
    bool_op(ck_front, slab_raw("__ck_fflat", Z, 107.0, 0.0, 24.0, 40.0, 0.2, -20.0, -13.60, MAT_TI_SATIN), "DIFFERENCE")
    finish(ck_front, MAT_TI_SATIN, bevel=(0.10 if high else 0.07), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=1.10, cage=0.85, depth=2.50)

    # Internal stepped burnt-titanium constriction funnel (Ø19.0 -> Ø17.5 mm FULL CHOKE!)
    ck_liner = sweep_raw("CK12F_ConstrictionLiner", X, [
        ( 96.0, circle_pts(0.0, 0.0,  9.6, nb)),
        (100.0, circle_pts(0.0, 0.0, 10.1, nb)),
        (115.6, circle_pts(0.0, 0.0, 10.1, nb)),
    ], MAT_HEAT_TI)
    ck_taper_cut = sweep_raw("__ck_tc", X, [
        ( 94.0, circle_pts(0.0, 0.0, 9.45, nb)),
        (103.0, circle_pts(0.0, 0.0, 8.75, nb)),
        (117.0, circle_pts(0.0, 0.0, 8.75, nb)),
    ], MAT_HEAT_TI)
    bool_op(ck_liner, ck_taper_cut, "DIFFERENCE")
    finish(ck_liner, MAT_HEAT_TI, bevel=(0.06 if high else 0.0), segs=(2 if high else 0), smooth_deg=38.0, uv_scale=0.90)

    ib = ring_tube_raw("CK12F_InnerBore", X, 0.0, 0.0, 9.32, 8.95, 10.0, 96.0, MAT_CARBON_BORE, n=(36 if high else 20))
    finish(ib, MAT_CARBON_BORE, bevel=0.0, segs=0, smooth_deg=42.0, uv_scale=0.40)

    tdc = slab_raw("CK12F_CrimsonTDC", Z, 20.2, 0.0, 2.2, 4.2, 0.4, 14.9, 15.45, MAT_CRIMSON_TDC)
    finish(tdc, MAT_CRIMSON_TDC, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.90)


# ==============================================================================
# 02 | MODEL BC-12V — 鸟笼消焰器 (`shotgun_birdcage_flash_hider` -> SM_BC12V_Birdcage)
#   Envelope: X in [-2.0, +76.0] mm (L=78.0 mm), W=35.1 mm, Z in [-13.60, +17.85] mm
# ==============================================================================
def build_bc12v(col, high=True):
    global active_col
    active_col = col
    nc  = 64 if high else 32
    nb  = 48 if high else 24
    np_ = 18 if high else 10

    add_12g_rear_interface("BC12V", x_back=-2.0, x_collar_end=10.5, high=high)

    # Hexagonal heavy locking collar (X = +9.8 .. +14.5 mm, Z_min = -13.60 mm)
    bc_hex = extr_raw("BC12V_HexNut", X, circle_pts(0.0, 0.0, 15.2, 6, pi / 6.0), 9.8, 14.5, MAT_DLC_ARMOR)
    bool_op(bc_hex, cyl_raw("__bc_hh", X, 0.0, 0.0, 9.4, 8.0, 16.0, MAT_DLC_ARMOR, nb), "DIFFERENCE")
    bool_op(bc_hex, slab_raw("__bc_hflat", Z, 12.0, 0.0, 10.0, 40.0, 0.2, -20.0, -13.60, MAT_DLC_ARMOR), "DIFFERENCE")
    finish(bc_hex, MAT_DLC_ARMOR, bevel=(0.14 if high else 0.08), segs=(2 if high else 1), smooth_deg=32.0, uv_scale=1.00)

    # Champagne-TiN shim ring (X = +14.5 .. +17.5 mm)
    bc_tin = ring_tube_raw("BC12V_TiNLockRing", X, 0.0, 0.0, 15.5, 9.5, 14.5, 17.5, MAT_TIN_GOLD, n=nc)
    bool_op(bc_tin, slab_raw("__bc_tf", Z, 16.0, 0.0, 8.0, 40.0, 0.2, -20.0, -13.60, MAT_TIN_GOLD), "DIFFERENCE")
    finish(bc_tin, MAT_TIN_GOLD, bevel=(0.06 if high else 0.04), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=1.00)

    # 32-tooth index knurl collar (X = +17.5 .. +22.5 mm)
    add_knurl_ring("BC12V_KnurlCollar", 17.5, 22.5, 16.0, 9.5, 32, MAT_GUNMETAL, high=high, z_min_clip=-13.60)

    # Main Heavy-Duty Tactical Birdcage Drum (X = +22.5 .. +65.5 mm, closed 6 o'clock anti-dust keel at Z=-13.60!)
    bc_sec_mid = asym_oct_pts(17.2, -13.60, 17.2, 5.2, 3.8)
    bc_sec_end = asym_oct_pts(16.2, -13.40, 16.2, 4.6, 3.4)
    bc_cage = sweep_raw("BC12V_CageBody", X, [
        (22.5, bc_sec_end),
        (25.0, bc_sec_mid),
        (63.0, bc_sec_mid),
        (65.5, bc_sec_end),
    ], MAT_NITRIDE_STEEL)

    # 5 deep elongated radial birdcage flash slots across upper 240 deg
    for idx, ang_deg in enumerate((-12, 32, 90, 148, 192)):
        slot_pts = chamfer_rect(44.0, 0.0, 31.0, 6.4, 2.2)
        sc = extr_raw(f"__bc_sl_{idx}", Z, slot_pts, 7.5, 22.0, MAT_NITRIDE_STEEL)
        sc.rotation_euler = (radians(ang_deg - 90.0), 0.0, 0.0)
        bool_op(bc_cage, sc, "DIFFERENCE")

    # 3 precision upper-rear recoil-comp micro-vents (X = +27.5 mm)
    for vy in (-5.2, 0.0, 5.2):
        mv = cyl_raw(f"__bc_mv_{vy}", Z, 27.5, vy, 1.45, 7.0, 20.0, MAT_NITRIDE_STEEL, n=np_)
        bool_op(bc_cage, mv, "DIFFERENCE")

    bool_op(bc_cage, cyl_raw("__bc_bh", X, 0.0, 0.0, 11.4, 21.0, 67.0, MAT_NITRIDE_STEEL, nb), "DIFFERENCE")
    finish(bc_cage, MAT_NITRIDE_STEEL, bevel=(0.14 if high else 0.08), segs=(3 if high else 1), smooth_deg=34.0, uv_scale=1.20)

    # Internal Heat-Anodized Burnt-Titanium Flash-Dispersal Diffuser Core (visible through all 5 birdcage slots!)
    # 3 through-cylinders per ring = 6 radially symmetric ports x 3 rings = 18 staggered swirl ports (zero duplicate cuts!)
    bc_diff = ring_tube_raw("BC12V_BurntTiDiffuser", X, 0.0, 0.0, 11.5, 9.6, 27.0, 61.0, MAT_HEAT_TI, n=nb)
    for rx in (34.0, 44.0, 54.0):
        for j in range(3):
            ang = radians(j * 60.0 + (30.0 if rx == 44.0 else 0.0))
            dh = cyl_raw(f"__bc_dh_{rx}_{j}", Z, rx, 0.0, 2.6, -15.0, 15.0, MAT_HEAT_TI, n=np_)
            dh.rotation_euler = (ang, 0.0, 0.0)
            bool_op(bc_diff, dh, "DIFFERENCE")
    finish(bc_diff, MAT_HEAT_TI, bevel=(0.06 if high else 0.0), segs=(2 if high else 0), smooth_deg=38.0, uv_scale=1.00)

    # Twin Satin Titanium front/rear armor collar bands framing the slots (X = +25.5, +62.5 mm)
    for idx, rx in enumerate((25.5, 62.5)):
        band = sweep_raw(f"BC12V_ArmorBand_{idx}", X, [
            (rx - 1.4, asym_oct_pts(17.55, -13.60, 17.55, 5.3, 3.8)),
            (rx + 1.4, asym_oct_pts(17.55, -13.60, 17.55, 5.3, 3.8)),
        ], MAT_TI_SATIN)
        inner_band = sweep_raw(f"__bc_abh_{idx}", X, [
            (rx - 3.0, asym_oct_pts(15.80, -12.30, 15.80, 4.6, 3.4)),
            (rx + 3.0, asym_oct_pts(15.80, -12.30, 15.80, 4.6, 3.4)),
        ], MAT_TI_SATIN)
        bool_op(band, inner_band, "DIFFERENCE")
        finish(band, MAT_TI_SATIN, bevel=(0.08 if high else 0.06), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.00)

    # Front 6-Prong CNC Breacher Stand-Off Crown (X = +65.0 .. +76.0 mm, Z_min = -13.60 mm)
    bc_crown = sweep_raw("BC12V_BreacherCrown", X, [
        (65.0, circle_pts(0.0, 0.0, 16.0, nb)),
        (73.5, circle_pts(0.0, 0.0, 16.0, nb)),
        (76.0, circle_pts(0.0, 0.0, 15.2, nb)),
    ], MAT_GUNMETAL)
    for j in range(6):
        ang = radians(j * 60.0 + 30.0)
        nt = slab_raw(f"__bc_bt_{j}", X, 0.0, 0.0, 5.8, 38.0, 0.8, 70.2, 77.5, MAT_GUNMETAL)
        nt.rotation_euler = (ang, 0.0, 0.0)
        bool_op(bc_crown, nt, "DIFFERENCE")
    bool_op(bc_crown, cyl_raw("__bc_cb", X, 0.0, 0.0, 10.6, 64.0, 78.0, MAT_GUNMETAL, nb), "DIFFERENCE")
    bool_op(bc_crown, slab_raw("__bc_cf", Z, 70.5, 0.0, 14.0, 40.0, 0.2, -20.0, -13.60, MAT_GUNMETAL), "DIFFERENCE")
    finish(bc_crown, MAT_GUNMETAL, bevel=(0.10 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.10)

    # Burnt-titanium crown throat + dark rear bore + crimson TDC pip
    ct = ring_tube_raw("BC12V_CrownThroat", X, 0.0, 0.0, 10.7, 9.65, 64.5, 72.0, MAT_HEAT_TI, n=nb)
    finish(ct, MAT_HEAT_TI, bevel=(0.05 if high else 0.0), segs=(2 if high else 0), smooth_deg=38.0, uv_scale=0.85)

    rb = ring_tube_raw("BC12V_RearBore", X, 0.0, 0.0, 9.6, 9.1, 10.0, 28.0, MAT_CARBON_BORE, n=(36 if high else 20))
    finish(rb, MAT_CARBON_BORE, bevel=0.0, segs=0, smooth_deg=42.0, uv_scale=0.40)

    tdc = slab_raw("BC12V_CrimsonTDC", Z, 25.5, 0.0, 2.0, 4.4, 0.3, 17.25, 17.85, MAT_CRIMSON_TDC)
    finish(tdc, MAT_CRIMSON_TDC, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.90)


# ==============================================================================
# 03 | MODEL SV-12X — 散弹枪消音器 (`shotgun_suppressor` -> SM_SV12X_Suppressor)
#   Envelope: X in [-2.0, +240.6] mm (L=242.6 mm), W=48.6 mm, Z in [-52.3, +19.35] mm
# ==============================================================================
def build_sv12x(col, high=True):
    global active_col
    active_col = col
    nb  = 48 if high else 24
    ns  = 36 if high else 20
    ntr = 24 if high else 14

    add_12g_rear_interface("SV12X", x_back=-2.0, x_collar_end=10.0, high=high)

    # Champagne-TiN 36-tooth HUB knurl collar (X = +10.0 .. +16.5 mm)
    add_knurl_ring("SV12X_TiN_HUB_Ring", 10.0, 16.5, 15.8, 9.6, 36, MAT_TIN_GOLD, high=high)

    # Satin-Ti rear endcap (X = +16.5 .. +26.0 mm)
    sv_rear = sweep_raw("SV12X_RearEndcap", X, [
        (16.5, asym_oct_pts(21.5, -48.5, 16.5, 5.4, 5.4)),
        (19.5, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
        (26.0, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
    ], MAT_TI_SATIN)
    bool_op(sv_rear, cyl_raw("__sv_rh", X, 0.0, 0.0, 9.5, 14.0, 28.0, MAT_TI_SATIN, nb), "DIFFERENCE")
    finish(sv_rear, MAT_TI_SATIN, bevel=(0.16 if high else 0.08), segs=(3 if high else 1), smooth_deg=34.0, uv_scale=1.05)

    # 4 Modular Interlocking DLC Armor Segments (X = +26 .. +226 mm)
    seg_bounds = [(26.0, 74.0), (76.0, 124.0), (126.0, 174.0), (176.0, 226.0)]
    for idx, (x0, x1) in enumerate(seg_bounds):
        seg = sweep_raw(f"SV12X_DLC_Seg_{idx}", X, [
            (x0,       asym_oct_pts(23.3, -51.3, 17.3, 5.8, 5.8)),
            (x0 + 1.8, asym_oct_pts(23.8, -51.8, 17.8, 6.0, 6.0)),
            (x1 - 1.8, asym_oct_pts(23.8, -51.8, 17.8, 6.0, 6.0)),
            (x1,       asym_oct_pts(23.3, -51.3, 17.3, 5.8, 5.8)),
        ], MAT_DLC_ARMOR)
        for sgn in (-1, 1):
            for fz in (-14.0, -24.5, -35.0):
                fl = slab_raw(f"__sv_fl_{idx}_{sgn}_{fz}", Y, 0.5 * (x0 + x1), fz,
                              (x1 - x0) - 9.0, 4.4, 1.1, sgn * 21.8, sgn * 25.5, MAT_DLC_ARMOR)
                bool_op(seg, fl, "DIFFERENCE")
            trc = cyl_raw(f"__sv_trc_{idx}_{sgn}", X, sgn * 23.0, -43.5, 2.9, x0 - 1.0, x1 + 1.0, MAT_DLC_ARMOR, n=(20 if high else 12))
            bool_op(seg, trc, "DIFFERENCE")
        bool_op(seg, cyl_raw(f"__sv_sb_{idx}", X, 0.0, 0.0, 9.8, x0 - 2.0, x1 + 2.0, MAT_DLC_ARMOR, n=ns), "DIFFERENCE")
        finish(seg, MAT_DLC_ARMOR, bevel=(0.14 if high else 0.08), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.18)

    # 3 Satin Ti-6Al-4V Exoskeleton Bulkhead Ribs (X = +75, +125, +175 mm)
    for idx, bx in enumerate((75.0, 125.0, 175.0)):
        rib = sweep_raw(f"SV12X_TiBulkhead_{idx}", X, [
            (bx - 2.6, asym_oct_pts(24.3, -52.3, 18.3, 6.2, 6.2)),
            (bx + 2.6, asym_oct_pts(24.3, -52.3, 18.3, 6.2, 6.2)),
        ], MAT_TI_SATIN)
        bool_op(rib, cyl_raw(f"__sv_brb_{idx}", X, 0.0, 0.0, 10.0, bx - 4.0, bx + 4.0, MAT_TI_SATIN, n=ns), "DIFFERENCE")
        finish(rib, MAT_TI_SATIN, bevel=(0.12 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=0.95)

    # Upper Brushed-Ti Tactical Spine Bridge + Anti-Glare Sight Groove (X = +26 .. +226 mm)
    sv_spine = sweep_raw("SV12X_TopTiSpine", X, [
        ( 26.0, [(-15.5, 16.5), (15.5, 16.5), (12.8, 19.2), (-12.8, 19.2)]),
        (226.0, [(-15.5, 16.5), (15.5, 16.5), (12.8, 19.2), (-12.8, 19.2)]),
    ], MAT_TI_BRUSHED)
    bool_op(sv_spine, slab_raw("__sv_sg", Z, 126.0, 0.0, 194.0, 6.4, 0.8, 18.1, 20.5, MAT_TI_BRUSHED), "DIFFERENCE")
    finish(sv_spine, MAT_TI_BRUSHED, bevel=(0.10 if high else 0.06), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.05)

    # Twin External Stainless Clamping Tie-Rods + Rear TiN Hex Nuts
    for sgn in (-1, 1):
        rod = cyl_raw(f"SV12X_TieRod_{sgn}", X, sgn * 22.8, -43.5, 2.25, 19.5, 234.0, MAT_STAINLESS, n=ntr)
        finish(rod, MAT_STAINLESS, bevel=(0.05 if high else 0.0), segs=(2 if high else 0), smooth_deg=38.0, uv_scale=0.80)
        add_hex_bolt(f"SV12X_RearRodNut_{sgn}", X, (18.5, sgn * 22.8, -43.5), 3.1, -2.2, MAT_TIN_GOLD, high=high)

    # Front Modular Satin-Ti Muzzle Endcap (X = +226 .. +240 mm) + 6 Flow-Through Relief Slots
    sv_front = sweep_raw("SV12X_FrontEndcap", X, [
        (226.0, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
        (237.2, asym_oct_pts(24.0, -52.0, 18.0, 6.2, 6.2)),
        (240.0, asym_oct_pts(22.2, -50.2, 16.6, 5.6, 5.6)),
    ], MAT_TI_SATIN)
    bool_op(sv_front, cyl_raw("__sv_fb", X, 0.0, 0.0, 11.8, 224.0, 242.0, MAT_TI_SATIN, nb), "DIFFERENCE")
    for fy in (-9.0, 9.0):
        for fz in (-19.0, -28.0, -37.0):
            fv = slab_raw(f"__sv_fv_{fy}_{fz}", X, fy, fz, 8.2, 3.8, 1.0, 232.0, 242.0, MAT_TI_SATIN)
            bool_op(sv_front, fv, "DIFFERENCE")
    finish(sv_front, MAT_TI_SATIN, bevel=(0.14 if high else 0.08), segs=(3 if high else 1), smooth_deg=34.0, uv_scale=1.10)

    # Burnt-Titanium Coaxial Front Muzzle Exit Crown (with 6 radial heat-vent scallops on HighPoly -> baked!)
    sv_exit = ring_tube_raw("SV12X_BurntTiMuzzleCap", X, 0.0, 0.0, 11.75, 9.75, 228.0, 240.4, MAT_HEAT_TI, n=nb)
    if high:
        for j in range(6):
            a = j * tau / 6.0
            sc = cyl_raw(f"__sv_es_{j}", X, 11.2 * cos(a), 11.2 * sin(a), 1.35, 236.0, 241.5, MAT_HEAT_TI, n=14)
            bool_op(sv_exit, sc, "DIFFERENCE")
    finish(sv_exit, MAT_HEAT_TI, bevel=(0.06 if high else 0.04), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=0.95, cage=0.90, depth=2.60)

    bt = ring_tube_raw("SV12X_BoreTube", X, 0.0, 0.0, 9.7, 9.2, 10.0, 230.0, MAT_CARBON_BORE, n=(36 if high else 20))
    finish(bt, MAT_CARBON_BORE, bevel=0.0, segs=0, smooth_deg=42.0, uv_scale=0.35)

    # 4 Champagne-TiN Socket-Head Cap Bolts on Front Face (extrude forward +2.2 mm from X=+238.4 -> tip at +240.6!)
    for idx, (by, bz) in enumerate([(-14.5, 9.0), (14.5, 9.0), (-15.0, -43.5), (15.0, -43.5)]):
        add_hex_bolt(f"SV12X_FrontBolt_{idx}", X, (238.4, by, bz), 2.85, +2.2, MAT_TIN_GOLD, high=high)

    tdc = slab_raw("SV12X_CrimsonTDC", Z, 20.5, 0.0, 2.4, 5.2, 0.3, 18.8, 19.35, MAT_CRIMSON_TDC)
    finish(tdc, MAT_CRIMSON_TDC, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.90)


# ==============================================================================
# 03B | MODEL SV-12X-LP — 散弹枪消音器·长管平置适配版 (SM_SV12XLP_Suppressor)
#   Envelope: X in [-2.0, +240.4] mm (L=242.4 mm), W=66.4 mm, Z in [-13.60, +13.60] mm
# ==============================================================================
def build_sv12xlp(col, high=True):
    global active_col
    active_col = col
    nb  = 48 if high else 24
    ns  = 36 if high else 20
    ntr = 20 if high else 12

    add_12g_rear_interface("SV12XLP", x_back=-2.0, x_collar_end=10.0, high=high)
    add_knurl_ring("SV12XLP_TiN_HUB", 10.0, 16.5, 13.5, 9.6, 36, MAT_TIN_GOLD, high=high, z_min_clip=-13.60)

    svlp_r = sweep_raw("SV12XLP_RearCap", X, [
        (16.5, asym_oct_pts(18.0, -13.20, 13.20, 4.0, 4.0)),
        (19.5, asym_oct_pts(33.0, -13.60, 13.60, 4.8, 4.8)),
        (26.0, asym_oct_pts(33.0, -13.60, 13.60, 4.8, 4.8)),
    ], MAT_TI_SATIN)
    bool_op(svlp_r, cyl_raw("__svlp_rh", X, 0.0, 0.0, 9.5, 14.0, 28.0, MAT_TI_SATIN, nb), "DIFFERENCE")
    finish(svlp_r, MAT_TI_SATIN, bevel=(0.14 if high else 0.08), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.05)

    seg_bounds = [(26.0, 74.0), (76.0, 124.0), (126.0, 174.0), (176.0, 226.0)]
    for idx, (x0, x1) in enumerate(seg_bounds):
        seg = sweep_raw(f"SV12XLP_Seg_{idx}", X, [
            (x0,       asym_oct_pts(32.3, -13.10, 13.10, 4.6, 4.6)),
            (x0 + 1.8, asym_oct_pts(32.8, -13.60, 13.60, 4.8, 4.8)),
            (x1 - 1.8, asym_oct_pts(32.8, -13.60, 13.60, 4.8, 4.8)),
            (x1,       asym_oct_pts(32.3, -13.10, 13.10, 4.6, 4.6)),
        ], MAT_DLC_ARMOR)
        for sgn in (-1, 1):
            fl = slab_raw(f"__svlp_fl_{idx}_{sgn}", Z, 0.5 * (x0 + x1), sgn * 17.5,
                          (x1 - x0) - 9.0, 9.0, 1.4, 12.2, 15.0, MAT_DLC_ARMOR)
            bool_op(seg, fl, "DIFFERENCE")
        bool_op(seg, cyl_raw(f"__svlp_bh_{idx}", X, 0.0, 0.0, 9.8, x0 - 2.0, x1 + 2.0, MAT_DLC_ARMOR, n=ns), "DIFFERENCE")
        finish(seg, MAT_DLC_ARMOR, bevel=(0.12 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.18)

    for idx, bx in enumerate((75.0, 125.0, 175.0)):
        rib = sweep_raw(f"SV12XLP_Rib_{idx}", X, [
            (bx - 2.5, asym_oct_pts(33.2, -13.60, 13.60, 4.8, 4.8)),
            (bx + 2.5, asym_oct_pts(33.2, -13.60, 13.60, 4.8, 4.8)),
        ], MAT_TI_SATIN)
        bool_op(rib, cyl_raw(f"__svlp_rb_{idx}", X, 0.0, 0.0, 10.0, bx - 4.0, bx + 4.0, MAT_TI_SATIN, n=ns), "DIFFERENCE")
        finish(rib, MAT_TI_SATIN, bevel=(0.10 if high else 0.06), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=0.95)

    svlp_f = sweep_raw("SV12XLP_FrontCap", X, [
        (226.0, asym_oct_pts(33.0, -13.60, 13.60, 4.8, 4.8)),
        (237.0, asym_oct_pts(33.0, -13.60, 13.60, 4.8, 4.8)),
        (240.0, asym_oct_pts(31.2, -12.60, 12.60, 4.4, 4.4)),
    ], MAT_TI_SATIN)
    bool_op(svlp_f, cyl_raw("__svlp_fb", X, 0.0, 0.0, 11.4, 224.0, 242.0, MAT_TI_SATIN, nb), "DIFFERENCE")
    for fy in (-20.0, 20.0):
        for fz in (-3.6, 3.6):
            bool_op(svlp_f, slab_raw(f"__svlp_fv_{fy}_{fz}", X, fy, fz, 8.0, 3.2, 0.8, 232.0, 242.0, MAT_TI_SATIN), "DIFFERENCE")
    finish(svlp_f, MAT_TI_SATIN, bevel=(0.12 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.10)

    ex = ring_tube_raw("SV12XLP_Exit", X, 0.0, 0.0, 11.35, 9.75, 228.0, 240.3, MAT_HEAT_TI, n=nb)
    finish(ex, MAT_HEAT_TI, bevel=(0.06 if high else 0.04), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=0.95)

    bt = ring_tube_raw("SV12XLP_BoreTube", X, 0.0, 0.0, 9.7, 9.2, 10.0, 230.0, MAT_CARBON_BORE, n=(36 if high else 20))
    finish(bt, MAT_CARBON_BORE, bevel=0.0, segs=0, smooth_deg=42.0, uv_scale=0.35)

    for sgn in (-1, 1):
        rod = cyl_raw(f"SV12XLP_Rod_{sgn}", X, sgn * 32.0, 0.0, 2.0, 19.5, 234.0, MAT_STAINLESS, n=ntr)
        finish(rod, MAT_STAINLESS, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=38.0, uv_scale=0.80)
        add_hex_bolt(f"SV12XLP_FBolt_{sgn}", X, (238.4, sgn * 25.5, 0.0), 2.6, +2.0, MAT_TIN_GOLD, high=high)

    tdc = slab_raw("SV12XLP_CrimsonTDC", Z, 22.0, 0.0, 2.2, 4.8, 0.3, 13.15, 13.60, MAT_CRIMSON_TDC)
    finish(tdc, MAT_CRIMSON_TDC, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.90)


# ==============================================================================
# 04 | MODEL DB-12W — 鸭舌收束器 (`shotgun_duckbill` -> SM_DB12W_Duckbill)
#   Envelope: X in [-2.0, +108.6] mm (L=110.6 mm), W=70.0 mm, Z in [-13.60, +13.65] mm
# ==============================================================================
def build_db12w(col, high=True):
    global active_col
    active_col = col
    nb = 48 if high else 24

    add_12g_rear_interface("DB12W", x_back=-2.0, x_collar_end=10.0, high=high)
    add_knurl_ring("DB12W_KnurlRing", 10.0, 15.5, 13.6, 9.4, 32, MAT_GUNMETAL, high=high, z_min_clip=-13.60)

    tr = ring_tube_raw("DB12W_TiNTimingRing", X, 0.0, 0.0, 13.6, 9.4, 15.5, 19.0, MAT_TIN_GOLD, n=nb)
    finish(tr, MAT_TIN_GOLD, bevel=(0.06 if high else 0.04), segs=(2 if high else 1), smooth_deg=36.0, uv_scale=1.00)

    # Rear hexagonal transition shoulder (X = +19.0 .. +38.0 mm)
    db_neck = sweep_raw("DB12W_TransitionNeck", X, [
        (19.0, asym_oct_pts(13.6, -13.50, 13.50, 4.0, 4.0)),
        (28.0, asym_oct_pts(15.2, -13.50, 13.50, 4.2, 4.2)),
        (38.0, asym_oct_pts(18.8, -13.50, 13.50, 4.4, 4.4)),
    ], MAT_DLC_ARMOR)
    bool_op(db_neck, cyl_raw("__db_nh", X, 0.0, 0.0, 9.5, 17.0, 40.0, MAT_DLC_ARMOR, nb), "DIFFERENCE")
    finish(db_neck, MAT_DLC_ARMOR, bevel=(0.14 if high else 0.08), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.05)

    # Flared 5-Axis CNC Duckbill Expansion Body (X = +38.0 .. +108.0 mm)
    db_body = sweep_raw("DB12W_FlaredShell", X, [
        ( 38.0, asym_oct_pts(18.8, -13.50, 13.50, 4.4, 4.4)),
        ( 50.0, asym_oct_pts(24.5, -13.30, 13.30, 4.2, 4.2)),
        ( 72.0, asym_oct_pts(31.2, -12.80, 12.80, 4.0, 4.0)),
        (102.0, asym_oct_pts(34.0, -12.00, 12.00, 3.8, 3.8)),
        (108.0, asym_oct_pts(34.0, -11.80, 11.80, 3.6, 3.6)),
    ], MAT_NITRIDE_STEEL)
    db_cav = sweep_raw("__db_cav", X, [
        ( 36.0, asym_oct_pts( 9.6, -9.4, 9.4, 3.2, 3.2)),
        ( 46.0, asym_oct_pts(14.5, -8.8, 8.8, 2.8, 2.8)),
        ( 68.0, asym_oct_pts(24.0, -7.6, 7.6, 2.2, 2.2)),
        ( 98.0, asym_oct_pts(28.0, -6.8, 6.8, 1.8, 1.8)),
        (110.0, asym_oct_pts(28.8, -6.8, 6.8, 1.8, 1.8)),
    ], MAT_NITRIDE_STEEL)
    bool_op(db_body, db_cav, "DIFFERENCE")

    for sz in (-1, 1):
        for fy in (-14.5, 14.5):
            gr = slab_raw(f"__db_gr_{sz}_{fy}", Z, 78.0, fy, 46.0, 4.8, 1.2, sz * 10.6, sz * 15.0, MAT_NITRIDE_STEEL)
            bool_op(db_body, gr, "DIFFERENCE")
    for sy in (-1, 1):
        for wx in (64.0, 78.0, 92.0):
            win = slab_raw(f"__db_win_{sy}_{wx}", Y, wx, 0.0, 8.2, 7.4, 1.8, sy * 22.0, sy * 37.0, MAT_NITRIDE_STEEL)
            bool_op(db_body, win, "DIFFERENCE")
    finish(db_body, MAT_NITRIDE_STEEL, bevel=(0.14 if high else 0.08), segs=(3 if high else 1), smooth_deg=34.0, uv_scale=1.20)

    # Internal Burnt-Titanium Horizontal Shot-Dispersion Splitter Wedges & Mouth Liners
    for sy in (-1, 1):
        wg = extr_raw(f"DB12W_SplitterWedge_{sy}", Z, [
            ( 76.0, sy * 8.2), ( 76.0, sy * 5.8), (103.5, sy * 8.4), (105.0, sy * 10.2),
        ], -6.75, 6.75, MAT_HEAT_TI)
        finish(wg, MAT_HEAT_TI, bevel=(0.08 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.95)
    for sz in (-1, 1):
        ml = slab_raw(f"DB12W_MouthLiner_{sz}", Z, 96.0, 0.0, 22.0, 56.0, 1.2, sz * 6.7, sz * 7.4, MAT_HEAT_TI)
        finish(ml, MAT_HEAT_TI, bevel=(0.05 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.85)

    # Front Hardened DLC Beveled Impact Bumper Frame (X = +101.5 .. +108.6 mm)
    db_bump = sweep_raw("DB12W_FrontBumperLip", X, [
        (101.5, asym_oct_pts(34.5, -12.40, 12.40, 3.9, 3.9)),
        (108.6, asym_oct_pts(34.5, -12.10, 12.10, 3.8, 3.8)),
    ], MAT_DLC_ARMOR)
    bool_op(db_bump, sweep_raw("__db_bc", X, [
        (100.0, asym_oct_pts(29.0, -7.0, 7.0, 1.8, 1.8)),
        (110.0, asym_oct_pts(29.0, -7.0, 7.0, 1.8, 1.8)),
    ], MAT_DLC_ARMOR), "DIFFERENCE")
    finish(db_bump, MAT_DLC_ARMOR, bevel=(0.12 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.10)

    # Satin Ti-6Al-4V Cheek Armor Clamps (X = +60 .. +98 mm) matching 6 lateral vents
    for sy in (-1, 1):
        cheek = sweep_raw(f"DB12W_TiCheekPlate_{sy}", X, [
            (60.0, [(sy * 26.8, -10.8), (sy * 30.2, -8.8), (sy * 30.2, 8.8), (sy * 26.8, 10.8)]),
            (98.0, [(sy * 32.0, -10.5), (sy * 35.0, -8.5), (sy * 35.0, 8.5), (sy * 32.0, 10.5)]),
        ], MAT_TI_SATIN)
        for wx in (64.0, 78.0, 92.0):
            wc = slab_raw(f"__db_cwin_{sy}_{wx}", Y, wx, 0.0, 8.6, 7.8, 1.8, sy * 20.0, sy * 38.0, MAT_TI_SATIN)
            bool_op(cheek, wc, "DIFFERENCE")
        finish(cheek, MAT_TI_SATIN, bevel=(0.12 if high else 0.07), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.10)

    # Top & Bottom Brushed-Ti Central Stiffening Bridges + 8 Champagne-TiN Hex Bolts
    for sz in (-1, 1):
        br = sweep_raw(f"DB12W_TopBridge_{sz}", Z, [
            (sz * 11.70, [(42.0, -7.6), (101.5, -9.8), (101.5, 9.8), (42.0, 7.6)]),
            (sz * 13.45, [(43.2, -6.6), (100.2, -8.6), (100.2, 8.6), (43.2, 6.6)]),
        ], MAT_TI_BRUSHED)
        finish(br, MAT_TI_BRUSHED, bevel=(0.10 if high else 0.06), segs=(2 if high else 1), smooth_deg=34.0, uv_scale=1.18)

    for idx, (bx, by) in enumerate([(94.0, -21.5), (94.0, 21.5), (60.0, -18.5), (60.0, 18.5)]):
        add_hex_bolt(f"DB12W_TopBolt_{idx}", Z, (bx, by,  11.4), 2.55, +2.0, MAT_TIN_GOLD, high=high)
        add_hex_bolt(f"DB12W_BotBolt_{idx}", Z, (bx, by, -11.4), 2.55, -2.0, MAT_TIN_GOLD, high=high)

    tdc = slab_raw("DB12W_CrimsonTDC", Z, 29.0, 0.0, 2.4, 4.6, 0.3, 13.20, 13.65, MAT_CRIMSON_TDC)
    finish(tdc, MAT_CRIMSON_TDC, bevel=(0.04 if high else 0.0), segs=(2 if high else 0), smooth_deg=32.0, uv_scale=0.90)


# ==============================================================================
# Topology & Clearance Audit Gate
# ==============================================================================
def audit_collection(col, tag, tube_fit_check=False):
    non_manif = 0
    inv_shells = 0
    mn = np.array([1e9, 1e9, 1e9], dtype=np.float64)
    mx = np.array([-1e9, -1e9, -1e9], dtype=np.float64)
    total_tris = 0
    bad_objs = []
    for ob in col.objects:
        if ob.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        ob_nm = 0
        for e in bm.edges:
            if not e.is_manifold:
                ob_nm += 1
        non_manif += ob_nm
        if ob_nm:
            bad_objs.append((ob.name, ob_nm))
        # Check signed volume per connected shell
        visited = set()
        for f in bm.faces:
            if f in visited:
                continue
            st = [f]; comp = []; visited.add(f)
            while st:
                cf = st.pop(); comp.append(cf)
                for e in cf.edges:
                    for nf in e.link_faces:
                        if nf not in visited:
                            visited.add(nf); st.append(nf)
            vol = sum(cf.verts[0].co.dot(cf.verts[k].co.cross(cf.verts[k + 1].co)) / 6.0
                      for cf in comp for k in range(1, len(cf.verts) - 1))
            if vol < -1e-5:
                inv_shells += 1
        bm.free()
        pts = np.array([ob.matrix_world @ v.co for v in ob.data.vertices], dtype=np.float64)
        if len(pts):
            mn = np.minimum(mn, pts.min(axis=0))
            mx = np.maximum(mx, pts.max(axis=0))
        total_tris += sum(max(0, len(p.vertices) - 2) for p in ob.data.polygons)

    rep = {
        "tag": tag,
        "objs": len(col.objects),
        "tris": int(total_tris),
        "non_manifold_edges": int(non_manif),
        "inverted_shells": int(inv_shells),
        "min_mm": [round(float(x), 2) for x in mn],
        "max_mm": [round(float(x), 2) for x in mx],
        "size_mm": [round(float(mx[i] - mn[i]), 2) for i in range(3)],
    }
    print(f"  AUDIT [{tag:12s}] objs={rep['objs']:2d} tris={rep['tris']:6,d} non_manif={non_manif} inv={inv_shells} "
          f"bbox={rep['min_mm']}..{rep['max_mm']}" + (f" BAD={bad_objs}" if bad_objs else ""), flush=True)
    if "--diag" not in sys.argv:
        assert non_manif == 0, f"NON-MANIFOLD FAIL on {tag}: {non_manif} edges!"
        assert inv_shells == 0, f"INVERTED SHELL FAIL on {tag}: {inv_shells} shells!"
        assert abs(mn[0] - (-2.0)) <= 0.10, f"REAR OVERLAP FAIL on {tag}: X_min={mn[0]} != -2.0 mm!"
        if tube_fit_check:
            assert mn[2] >= -13.65, f"SUPER90 EXTENDED TUBE CLEARANCE FAIL on {tag}: Z_min={mn[2]} < -13.65 mm!"
    return rep


def main():
    t0 = time.time()
    reset_scene()

    models = [
        ("CK12F",   build_ck12f,   True,  11.60),
        ("BC12V",   build_bc12v,   True,   7.60),
        ("SV12X",   build_sv12x,   False, 24.00),
        ("SV12XLP", build_sv12xlp, True,  24.00),
        ("DB12W",   build_db12w,   True,  10.86),
    ]

    summary = {}
    for tag, fn, tube_check, muzzle_tip_cm in models:
        tm = time.time()
        print(f"\n=== BUILDING HiLo [{tag}] ===", flush=True)
        root_col = make_col(f"M_{tag}")
        c_hi = make_col(f"{tag}_High", parent=root_col)
        fn(c_hi, high=True)
        c_lo = make_col(f"{tag}_Low", parent=root_col)
        fn(c_lo, high=False)

        rep_hi = audit_collection(c_hi, f"{tag}_High", tube_fit_check=tube_check)
        rep_lo = audit_collection(c_lo, f"{tag}_Low",  tube_fit_check=tube_check)

        # Verify 1:1 part name parity between High and Low collections!
        hi_names = sorted(o.name.split(".")[0] for o in c_hi.objects)
        lo_names = sorted(o.name.split(".")[0] for o in c_lo.objects)
        assert hi_names == lo_names, f"High/Low part parity mismatch on {tag}: {set(hi_names) ^ set(lo_names)}"

        wdir = WORK_ROOT / tag
        wdir.mkdir(parents=True, exist_ok=True)
        export_collection_to_npz(c_hi, wdir / "high.npz", wdir / "high_meta.json")
        export_collection_to_npz(c_lo, wdir / "low.npz",  wdir / "low_meta.json")

        summary[tag] = {
            "high": rep_hi,
            "low": rep_lo,
            "part_count": len(hi_names),
            "muzzle_socket_cm": [muzzle_tip_cm, 0.0, 0.0],
            "aim_guide_socket_cm": [round(muzzle_tip_cm + 1.0, 2), 0.0, 0.0],
            "seconds": round(time.time() - tm, 1),
        }

    # Save editable HiLo Master .blend on F: (organized by collection, High hidden by default for easy Low preview)
    master_blend = PROD_ROOT / "ShotgunMuzzles_HiLo_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))
    (WORK_ROOT / "hilo_build_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (PROD_ROOT / "hilo_build_manifest.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nSHOTGUN_MUZZLES_HILO_ALL_PASS ({time.time() - t0:.1f}s) -> {master_blend}", flush=True)


if __name__ == "__main__":
    main()
