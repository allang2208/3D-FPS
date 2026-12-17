"""Pure-Analytic CNC CAD Generator + 4K Cycles OptiX Baker for M-84X TACTICAL STUN GRENADE (FLASH-BANG).

Matches user reference F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M84XStun/Reference/M84X_Ref.jpg
and FPSGAME Throwables V16 Archetype A modeling contract (UE cm -> Blender m, Origin=(0,0,0) grip center,
+X=Safety Spoon, -X=Front Hinge, -Y=Front Hero Stencil & Pull-Ring side, +Z=Fuse Top).

Architecture (100% Reference-Faithful Nested Cylindrical Perforated Core + Octagonal Armored Exoskeleton):
  - Total height: 11.90 cm (Z in [-6.10, +5.80] cm), cage flat-to-flat width: 5.00 cm (H/W = 2.380 == Ref 2.381!)
  - Layer 1 — Inner Perforated Cylindrical Flash-Bang Canister (R = 2.04 cm, recessed inside 2.50 cm cage!):
      * Pure-analytic watertight honeycomb-staggered perforated steel sleeve (22 cols x 10 rows = 220 true 3D
        12-sided circular flash ports piercing into an inner pitch-black flash-charge baffle cylinder!).
      * Smooth upper & lower cylindrical hazard-stripe bands with machined horizontal seam grooves & dedicated
        cylindrical UV strips for crisp 45-deg weathered silver-white diagonal hazard stripes.
      * Domed/beveled top & bottom steel end-caps visible through all 16 upper & lower exoskeleton shoulder ports.
  - Layer 2 — Outer Octagonal Armored Exoskeleton Cage (R_FLAT = 2.50 cm, 8 facets at k*45 deg, k=0..7):
      * Front Hero Face (k=6, -Y): Upper chamfered hazard window + Upper Stencil Panel ("STUN / GRENADE /
        M-84X / FLASH-BANG / LOT 26-28-41") + Central chamfered perforation window + Lower Warning Panel
        ("HIGH INTENSITY / DISORIENT / WARNING: / 180dB / 8,000,000 CD") + Lower chamfered hazard window.
      * Rear Symmetric Frame (k=2, +Y): Clean 3-window structural cage twin (upper hazard + tall center + lower hazard).
      * All 6 Flanking & Side Truss Faces (k=0, 1, 3, 4, 5, 7): True 3D CNC chevron-truss exoskeleton with
        exact alternating mirror node continuity at every octagonal pillar (upper & lower diagonal struts
        framing 3 chamfered windows per face, matching Front & Side Views 1:1!).
      * Continuous upper & lower chamfered octagonal collar flanges + 32 flush recessed micro-hex fasteners
        (2 top + 2 bottom on every vertical cage face).
      * Upper & lower 45-deg beveled octagonal shoulders with 16 true 3D trapezoidal cutouts (ALL 8 faces top +
        ALL 8 faces bottom!) + flat octagonal top deck with 8 corner micro-hex screws + stepped octagonal
        pedestal + circular machined fuse gland + flat octagonal bottom base cap.
  - Layer 3 — Modular Tactical Striker Fuse, Safety Spoon & Regular CNC Hexagonal Pull-Ring:
      * Aligned identically to XM-108 & M-440 (Z_top = +5.80 cm) for 100% seamless 1P V16 hand animations!
      * Includes lower semicircular machined fuse boss, twin front hinge ears, hex pivot pin, side cross pins,
        contoured Safety Spoon with inward-angled release tab, and bilaterally symmetric CNC Hex Pull-Ring
        with verified >= +2.0 mm air-gap clearance.

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M84XStun/):
  - M84X_Stun_V1.blend          (Editable CAD master with 3 modular collections)
  - Bake/T_M84X_Bake_*.png      (4K Cycles OptiX AO, EdgeWear, Normal, PartPos)
  - m84x_cad_meta.json          (Locked planar/cylindrical UV boxes & pin socket contract)

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/build_m84x_stun_blender.py
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M84XStun")
TEX_DIR = PROD_DIR / "Textures"
BAKE_DIR = PROD_DIR / "Bake"
for _d in (PROD_DIR, TEX_DIR, BAKE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

CM = 0.01  # 1 cm = 0.01 Blender meters

# ---------------------------------------------------------------------------
# Clean scene & configure Cycles OptiX GPU
# ---------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
gpu_backend = None
for backend in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        gpus = [d for d in prefs.devices if d.type == backend]
        if gpus:
            for d in prefs.devices:
                d.use = (d.type == backend)
            gpu_backend = backend
            break
    except Exception:
        pass
scene.cycles.device = "GPU" if gpu_backend else "CPU"
print(f"M84X_CYCLES_BACKEND={gpu_backend or 'CPU'}", flush=True)


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(col)
    return col


COL_BODY = make_collection("M84X_Body")
COL_SPOON = make_collection("M84X_Spoon")
COL_PIN = make_collection("M84X_PinRing")


def set_part_id(mesh, part_id: int):
    """Store integer PartID in vertex color R = part_id/10.0 for 4K Cycles baking & PBR material zoning."""
    attr = mesh.color_attributes.get("PartID")
    if attr is None:
        attr = mesh.color_attributes.new(name="PartID", type="BYTE_COLOR", domain="CORNER")
    r = min(1.0, max(0.0, part_id / 10.0))
    for item in attr.data:
        item.color = (r, 0.0, 0.0, 1.0)


def link_mesh_obj(name: str, bm: bmesh.types.BMesh, col, part_id: int = 2,
                  auto_smooth_deg: float = 30.0, bevel_w: float = 0.0, bevel_seg: int = 2,
                  recalc_normals: bool = True):
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    if recalc_normals:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    col.objects.link(obj)
    bpy.context.view_layer.objects.active = obj

    if bevel_w > 0.0:
        mod = obj.modifiers.new("CNCBevel", "BEVEL")
        mod.width = bevel_w
        mod.segments = bevel_seg
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(24.0)
        mod.miter_outer = "MITER_ARC"
        mod.harden_normals = False
        mod.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=mod.name)

    for poly in obj.data.polygons:
        poly.use_smooth = True
    if auto_smooth_deg > 0:
        es = obj.modifiers.new("CNCEdgeSplit", "EDGE_SPLIT")
        es.use_edge_angle = True
        es.split_angle = math.radians(auto_smooth_deg)
        es.use_edge_sharp = True
        bpy.ops.object.modifier_apply(modifier=es.name)

    set_part_id(obj.data, part_id)
    return obj


# ---------------------------------------------------------------------------
# EXACT M-84X DIMENSIONS (Measured 1:1 from M84X_Ref.jpg, H/W = 2.380!)
#   Total H = 11.90 cm (Z in [-6.10, +5.80] cm), Cage flat-to-flat W = 5.00 cm
#   Inner Perforated Flash Cylinder R = 2.04 cm (true 3D air-gap inside 2.50 cm cage!)
# ---------------------------------------------------------------------------
N_SIDES = 8
R_FLAT = 2.50       # cm apothem -> flat-to-flat = 5.00 cm, corner-to-corner = 5.412 cm
R_TOP = 1.68        # cm upper bevel top apothem (gives sleek tapered crown & >= +1.6mm hex-ring clearance!)
R_BOT = 1.76        # cm lower bevel bottom apothem
R_CYL = 2.04        # cm inner perforated flash-bang canister radius

Z_BASE_BOT  = -6.10  # Bottom of flat octagonal base cap
Z_LBEV_TOP  = -5.02  # Top of lower 45-deg beveled window ring
Z_LCOL_TOP  = -4.69  # Top of lower horizontal machined collar flange
Z_CAGE_BOT  = -4.69  # Bottom of main vertical exoskeleton cage
Z_BAY_BOT   = -4.34  # Top of lower screw footer rail / bottom of cage windows
Z_BAY_TOP   = +2.24  # Bottom of upper screw header rail / top of cage windows
Z_CAGE_TOP  = +2.65  # Top of main vertical exoskeleton cage
Z_UCOL_TOP  = +2.96  # Top of upper horizontal machined collar flange
Z_UBEV_TOP  = +3.82  # Top of upper 45-deg beveled window ring (octagonal top deck)
Z_GLAND_TOP = +4.08  # Top of circular machined fuse gland

# Front Hero (k=6) vertical panel zones (measured directly from M84X_Ref.jpg):
Z_WIN_TOP_LO = +1.41   # Upper hazard-stripe window: [+1.41 .. +2.24]
Z_STN_UP_LO  = +0.03   # Upper Stencil Panel ("STUN GRENADE..."): [+0.03 .. +1.41]
Z_WIN_MID_LO = -2.32   # Central Perforated Window: [-2.32 .. +0.03]
Z_STN_LO_LO  = -3.45   # Lower Warning Panel ("WARNING: 180dB..."): [-3.45 .. -2.32]
# Lower hazard-stripe window: [-4.34 .. -3.45]

# Inner Cylinder Hazard Stripe & Perforation Bands:
Z_HAZ_TOP_LO = +1.46
Z_HAZ_TOP_HI = +2.10
Z_HAZ_BOT_LO = -4.22
Z_HAZ_BOT_HI = -3.58
Z_PERF_LO    = -3.38
Z_PERF_HI    = +1.28


def oct_corner(r_flat_cm: float, z_cm: float, corner_idx: int) -> Vector:
    ang = math.radians((corner_idx - 0.5) * (360.0 / N_SIDES))
    r_c = r_flat_cm / math.cos(math.pi / N_SIDES)
    return Vector((r_c * math.cos(ang) * CM, r_c * math.sin(ang) * CM, z_cm * CM))


def facet_frame(r0_cm: float, z0_cm: float, r1_cm: float, z1_cm: float, k: int):
    p00 = oct_corner(r0_cm, z0_cm, k)
    p10 = oct_corner(r0_cm, z0_cm, k + 1)
    p11 = oct_corner(r1_cm, z1_cm, k + 1)
    p01 = oct_corner(r1_cm, z1_cm, k)
    u = (p10 - p00).normalized()
    v_raw = (p01 + p11) * 0.5 - (p00 + p10) * 0.5
    n = u.cross(v_raw).normalized()
    v = n.cross(u).normalized()
    center = (p00 + p10 + p11 + p01) * 0.25
    return (p00, p10, p11, p01), center, u, v, n


def inset_poly_2d(pts, dist: float):
    m = len(pts)
    lines = []
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % m]
        e = (b - a).normalized()
        inw = Vector((-e.y, e.x))
        lines.append((a + inw * dist, e))

    def intersect(l1, l2):
        p1, d1 = l1
        p2, d2 = l2
        det = d1.x * (-d2.y) - d1.y * (-d2.x)
        if abs(det) < 1e-12:
            return p1
        rhs = p2 - p1
        t = (rhs.x * (-d2.y) - rhs.y * (-d2.x)) / det
        return p1 + d1 * t

    return [intersect(lines[(i - 1) % m], lines[i]) for i in range(m)]


def chamfer_poly_2d(pts, ch: float):
    """Replace every corner of a CCW 2D polygon with a crisp 2-vertex CNC corner chamfer."""
    out = []
    m = len(pts)
    for i in range(m):
        p_prev = pts[(i - 1) % m]
        p_cur = pts[i]
        p_next = pts[(i + 1) % m]
        d1 = (p_prev - p_cur)
        d2 = (p_next - p_cur)
        l1, l2 = d1.length, d2.length
        c = min(ch, l1 * 0.34, l2 * 0.34)
        if c < 1e-6:
            out.append(p_cur)
        else:
            out.append(p_cur + d1.normalized() * c)
            out.append(p_cur + d2.normalized() * c)
    return out


def add_chamfered_plate(bm, center, u, v, n, poly_2d, bevel_inset, bevel_drop, depth):
    """Build a solid 2-step CNC beveled plate from a CCW 2D polygon on frame (center, u, v, n)."""
    top_in = inset_poly_2d(poly_2d, bevel_inset)
    top_md = inset_poly_2d(poly_2d, bevel_inset * 0.45)

    def lift(pt2, d):
        return center + u * pt2.x + v * pt2.y - n * d

    v_in = [bm.verts.new(lift(pt, 0.0)) for pt in top_in]
    v_md = [bm.verts.new(lift(pt, bevel_drop * 0.38)) for pt in top_md]
    v_ou = [bm.verts.new(lift(pt, bevel_drop)) for pt in poly_2d]
    v_bs = [bm.verts.new(lift(pt, depth)) for pt in poly_2d]

    m = len(poly_2d)
    f_top = bm.faces.new(v_in)
    for i in range(m):
        inext = (i + 1) % m
        bm.faces.new((v_md[i], v_md[inext], v_in[inext], v_in[i]))
        bm.faces.new((v_ou[i], v_ou[inext], v_md[inext], v_md[i]))
        bm.faces.new((v_bs[i], v_bs[inext], v_ou[inext], v_ou[i]))
    bm.faces.new(list(reversed(v_bs)))
    return f_top, top_in


def add_solid_frame_with_window(bm, center, u, v, n, outer_pts, inner_pts,
                                bevel_inset, bevel_drop, win_bevel, thickness):
    """Build a watertight 3D hollow armored frame (front + back + outer wall + beveled window bore).
    Requires len(outer_pts) == len(inner_pts) (both CCW, 1-to-1 aligned corners)."""
    assert len(outer_pts) == len(inner_pts)
    m = len(outer_pts)
    ou_in = inset_poly_2d(outer_pts, bevel_inset)
    in_lip = inset_poly_2d(inner_pts, -win_bevel)

    def lift(pt2, d):
        return center + u * pt2.x + v * pt2.y - n * d

    vo_bk = [bm.verts.new(lift(p, thickness)) for p in outer_pts]
    vo_ou = [bm.verts.new(lift(p, bevel_drop)) for p in outer_pts]
    vo_in = [bm.verts.new(lift(p, 0.0)) for p in ou_in]
    vi_lp = [bm.verts.new(lift(p, 0.0)) for p in in_lip]
    vi_ed = [bm.verts.new(lift(p, win_bevel * 0.85)) for p in inner_pts]
    vi_bk = [bm.verts.new(lift(p, thickness)) for p in inner_pts]

    for i in range(m):
        inext = (i + 1) % m
        # Outer wall + outer bevel
        bm.faces.new((vo_bk[i], vo_bk[inext], vo_ou[inext], vo_ou[i]))
        bm.faces.new((vo_ou[i], vo_ou[inext], vo_in[inext], vo_in[i]))
        # Front solid face bridge
        bm.faces.new((vo_in[i], vo_in[inext], vi_lp[inext], vi_lp[i]))
        # Window bevel + through-hole inner wall
        bm.faces.new((vi_lp[i], vi_lp[inext], vi_ed[inext], vi_ed[i]))
        bm.faces.new((vi_ed[i], vi_ed[inext], vi_bk[inext], vi_bk[i]))
        # Back solid face bridge (watertight rear surface visible through opposite windows!)
        bm.faces.new((vi_bk[i], vi_bk[inext], vo_bk[inext], vo_bk[i]))


def add_extruded_3d_bar(bm, center, u, v, n, p_start_2d: Vector, p_end_2d: Vector,
                        half_w: float, depth: float, front_offset: float = 0.0, bevel: float = 0.032 * CM):
    """Build a crisp CNC chamfered 3D bar/strut connecting two 2D points on facet frame (center, u, v, n)."""
    d = p_end_2d - p_start_2d
    L = d.length
    if L < 1e-6:
        return
    t = d / L
    perp = Vector((-t.y, t.x))
    # Slightly extend ends into adjacent rails/pillars for solid zero-gap mechanical overlap
    ext = 0.05 * CM
    pa = p_start_2d - t * ext
    pb = p_end_2d + t * ext

    # 8-point chamfered cross-section in (perp, -n) plane
    b = min(bevel, half_w * 0.42, depth * 0.35)
    sec = [
        (+half_w - b, front_offset),
        (+half_w,     front_offset + b),
        (+half_w,     front_offset + depth - b),
        (+half_w - b, front_offset + depth),
        (-half_w + b, front_offset + depth),
        (-half_w,     front_offset + depth - b),
        (-half_w,     front_offset + b),
        (-half_w + b, front_offset),
    ]

    def pt3(base2d, s_p, s_d):
        q = base2d + perp * s_p
        return center + u * q.x + v * q.y - n * s_d

    va = [bm.verts.new(pt3(pa, sp, sd)) for sp, sd in sec]
    vb = [bm.verts.new(pt3(pb, sp, sd)) for sp, sd in sec]
    for i in range(8):
        inext = (i + 1) % 8
        bm.faces.new((va[i], vb[i], vb[inext], va[inext]))
    bm.faces.new(list(reversed(va)))
    bm.faces.new(vb)


def add_recessed_hex_screw(bm, pos: Vector, u: Vector, v: Vector, n: Vector, r_outer_cm: float = 0.095):
    M = Matrix((
        (u.x, v.x, n.x, pos.x),
        (u.y, v.y, n.y, pos.y),
        (u.z, v.z, n.z, pos.z),
        (0.0, 0.0, 0.0, 1.0),
    ))
    r_base = r_outer_cm * CM
    r_top = r_outer_cm * 0.84 * CM
    r_hole = r_outer_cm * 0.54 * CM
    h_pro = 0.016 * CM
    d_hole = -0.055 * CM
    d_root = -0.08 * CM

    def hring(r, z):
        return [
            bm.verts.new(M @ Vector((r * math.cos(math.radians(i * 60 + 30)),
                                     r * math.sin(math.radians(i * 60 + 30)), z)))
            for i in range(6)
        ]

    rb = hring(r_base, d_root)
    r0 = hring(r_base, 0.0)
    r1 = hring(r_top, h_pro)
    r2 = hring(r_hole, h_pro)
    r3 = hring(r_hole, d_hole)
    vc = bm.verts.new(M @ Vector((0.0, 0.0, d_hole - 0.008 * CM)))

    for i in range(6):
        inext = (i + 1) % 6
        bm.faces.new((rb[i], rb[inext], r0[inext], r0[i]))
        bm.faces.new((r0[i], r0[inext], r1[inext], r1[i]))
        bm.faces.new((r1[i], r1[inext], r2[inext], r2[i]))
        bm.faces.new((r2[i], r2[inext], r3[inext], r3[i]))
        bm.faces.new((r3[i], r3[inext], vc))


# ---------------------------------------------------------------------------
# 1. LAYER A — INNER PERFORATED CYLINDRICAL FLASH-BANG CANISTER + DARK CORE
# ---------------------------------------------------------------------------
def build_inner_perforated_canister():
    """Pure-analytic watertight honeycomb-staggered perforated steel flash-bang cylinder
    + upper/lower machined hazard-stripe bands + domed end-caps + pitch-black internal flash core."""
    # A. Pitch-black inner flash-charge core cylinder (PartID=0, visible deeply through all 220 flash ports!)
    bm_core = bmesh.new()
    seg_c = 40
    core_prof = [
        (Z_BASE_BOT + 0.34, 1.32),
        (Z_LBEV_TOP + 0.16, R_CYL - 0.18),
        (Z_UCOL_TOP - 0.10, R_CYL - 0.18),
        (Z_UBEV_TOP - 0.28, 1.38),
    ]
    cr = []
    for zc, rad in core_prof:
        cr.append([
            bm_core.verts.new(Vector((rad * math.cos(2.0 * math.pi * i / seg_c) * CM,
                                      rad * math.sin(2.0 * math.pi * i / seg_c) * CM,
                                      zc * CM)))
            for i in range(seg_c)
        ])
    for r in range(len(cr) - 1):
        for i in range(seg_c):
            inext = (i + 1) % seg_c
            bm_core.faces.new((cr[r][i], cr[r][inext], cr[r + 1][inext], cr[r + 1][i]))
    bm_core.faces.new(list(reversed(cr[0])))
    bm_core.faces.new(cr[-1])
    link_mesh_obj("Body_InnerFlashCore", bm_core, COL_BODY, part_id=0, auto_smooth_deg=45.0)

    # B. TRUE 3D HONEYCOMB-STAGGERED PERFORATED STEEL SLEEVE (28 cols x 13 rows = 364 circular 12-gon ports!)
    #    Matches M84X_Ref's exact fine tactical mesh density (~4 cols x 7 staggered rows in Front Center Window)!
    bm_perf = bmesh.new()
    n_cols = 28
    n_rows = 13
    circ_cm = 2.0 * math.pi * R_CYL            # 12.818 cm
    dx_cm = circ_cm / n_cols                    # 0.4578 cm horizontal pitch
    h_perf_cm = Z_PERF_HI - Z_PERF_LO           # 4.66 cm
    dy_cm = h_perf_cm / (n_rows + 0.3333)       # ~0.3495 cm vertical row pitch
    a_cm = dy_cm / 3.0
    z_start = Z_PERF_LO + 2.0 * a_cm
    r_hole_cm = min(dx_cm * 0.315, dy_cm * 0.385)  # ~1.34 mm radius = 2.68 mm crisp circular flash ports!
    wall_t = 0.13  # cm radial bore depth into dark core

    def cyl_pt(u_cm: float, z_cm: float, r_cm: float) -> Vector:
        # Offset phase so hole column centers symmetrically on front face k=6 (-Y, theta = -pi/2)
        theta = -0.5 * math.pi + (u_cm / R_CYL)
        return Vector((r_cm * math.cos(theta) * CM, r_cm * math.sin(theta) * CM, z_cm * CM))

    # Build all 220 honeycomb hexagonal tiles with 12-vertex outer boundary -> 12-vertex circular hole rim + bore!
    for row in range(n_rows):
        zc = z_start + row * (3.0 * a_cm)
        u_shift = 0.5 * dx_cm if (row % 2 == 1) else 0.0
        for col in range(n_cols):
            uc = (col - n_cols * 0.5) * dx_cm + u_shift
            # 6 pointy-top hex corners CCW starting from right-upper (+dx/2, +a):
            hx = [
                (uc + 0.5 * dx_cm, zc + a_cm),       # 0: right-upper
                (uc,               zc + 2.0 * a_cm),  # 1: top apex
                (uc - 0.5 * dx_cm, zc + a_cm),       # 2: left-upper
                (uc - 0.5 * dx_cm, zc - a_cm),       # 3: left-lower
                (uc,               zc - 2.0 * a_cm),  # 4: bottom apex
                (uc + 0.5 * dx_cm, zc - a_cm),       # 5: right-lower
            ]
            # 12 outer boundary points (6 corners interleaved with 6 edge midpoints, CCW starting at angle 0 = right-mid!)
            outer_12 = []
            for i in range(6):
                p0 = hx[(i + 5) % 6]
                p1 = hx[i]
                mid = (0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
                outer_12.append(mid)  # index 0 = right-mid (angle 0 deg)
                outer_12.append(p1)   # index 1 = right-upper (angle 30 deg)
            # 12 circular hole vertices matching exact angles 0, 30, 60, ..., 330 deg!
            hole_out = []
            hole_in = []
            for j in range(12):
                ang = math.radians(j * 30.0)
                hu = uc + r_hole_cm * math.cos(ang)
                hz = zc + r_hole_cm * math.sin(ang)
                hole_out.append(bm_perf.verts.new(cyl_pt(hu, hz, R_CYL)))
                hole_in.append(bm_perf.verts.new(cyl_pt(hu, hz, R_CYL - wall_t)))
            vo = [bm_perf.verts.new(cyl_pt(pu, pz, R_CYL)) for pu, pz in outer_12]

            for j in range(12):
                jn = (j + 1) % 12
                # Outer perforated steel web face
                bm_perf.faces.new((vo[j], vo[jn], hole_out[jn], hole_out[j]))
                # Circular flash port inner bore wall (normal points inward toward hole center)
                bm_perf.faces.new((hole_out[j], hole_out[jn], hole_in[jn], hole_in[j]))

    # Fill top & bottom sawtooth border triangles seamlessly up to flat rings Z_PERF_HI & Z_PERF_LO!
    # Bottom edge (row 0, u_shift = 0): alternates bottom apex (uc, z_start - 2a) and lower-left/right (uc ± dx/2, z_start - a)
    z_bot_band = Z_PERF_LO - 0.04
    for col in range(n_cols):
        uc = (col - n_cols * 0.5) * dx_cm
        v_al = bm_perf.verts.new(cyl_pt(uc - 0.5 * dx_cm, z_start - a_cm, R_CYL))
        v_ml = bm_perf.verts.new(cyl_pt(uc - 0.25 * dx_cm, z_start - 1.5 * a_cm, R_CYL))
        v_ap = bm_perf.verts.new(cyl_pt(uc, z_start - 2.0 * a_cm, R_CYL))
        v_mr = bm_perf.verts.new(cyl_pt(uc + 0.25 * dx_cm, z_start - 1.5 * a_cm, R_CYL))
        v_ar = bm_perf.verts.new(cyl_pt(uc + 0.5 * dx_cm, z_start - a_cm, R_CYL))
        b_al = bm_perf.verts.new(cyl_pt(uc - 0.5 * dx_cm, z_bot_band, R_CYL))
        b_ml = bm_perf.verts.new(cyl_pt(uc - 0.25 * dx_cm, z_bot_band, R_CYL))
        b_ap = bm_perf.verts.new(cyl_pt(uc, z_bot_band, R_CYL))
        b_mr = bm_perf.verts.new(cyl_pt(uc + 0.25 * dx_cm, z_bot_band, R_CYL))
        b_ar = bm_perf.verts.new(cyl_pt(uc + 0.5 * dx_cm, z_bot_band, R_CYL))
        for p0, p1, q1, q0 in ((b_al, b_ml, v_ml, v_al), (b_ml, b_ap, v_ap, v_ml),
                               (b_ap, b_mr, v_mr, v_ap), (b_mr, b_ar, v_ar, v_mr)):
            bm_perf.faces.new((p0, p1, q1, q0))

    # Top edge (row n_rows-1 = 9, odd -> u_shift = 0.5*dx_cm)
    zc_top = z_start + (n_rows - 1) * (3.0 * a_cm)
    u_sh_top = 0.5 * dx_cm if ((n_rows - 1) % 2 == 1) else 0.0
    z_top_band = Z_PERF_HI + 0.04
    for col in range(n_cols):
        uc = (col - n_cols * 0.5) * dx_cm + u_sh_top
        v_al = bm_perf.verts.new(cyl_pt(uc - 0.5 * dx_cm, zc_top + a_cm, R_CYL))
        v_ml = bm_perf.verts.new(cyl_pt(uc - 0.25 * dx_cm, zc_top + 1.5 * a_cm, R_CYL))
        v_ap = bm_perf.verts.new(cyl_pt(uc, zc_top + 2.0 * a_cm, R_CYL))
        v_mr = bm_perf.verts.new(cyl_pt(uc + 0.25 * dx_cm, zc_top + 1.5 * a_cm, R_CYL))
        v_ar = bm_perf.verts.new(cyl_pt(uc + 0.5 * dx_cm, zc_top + a_cm, R_CYL))
        t_al = bm_perf.verts.new(cyl_pt(uc - 0.5 * dx_cm, z_top_band, R_CYL))
        t_ml = bm_perf.verts.new(cyl_pt(uc - 0.25 * dx_cm, z_top_band, R_CYL))
        t_ap = bm_perf.verts.new(cyl_pt(uc, z_top_band, R_CYL))
        t_mr = bm_perf.verts.new(cyl_pt(uc + 0.25 * dx_cm, z_top_band, R_CYL))
        t_ar = bm_perf.verts.new(cyl_pt(uc + 0.5 * dx_cm, z_top_band, R_CYL))
        for p0, p1, q1, q0 in ((v_al, v_ml, t_ml, t_al), (v_ml, v_ap, t_ap, t_ml),
                               (v_ap, v_mr, t_mr, t_ap), (v_mr, v_ar, t_ar, t_mr)):
            bm_perf.faces.new((p0, p1, q1, q0))

    obj_perf = link_mesh_obj("Body_PerforatedSleeve", bm_perf, COL_BODY, part_id=1, auto_smooth_deg=34.0)

    # C. Smooth Upper & Lower Cylindrical Hazard-Stripe Bands + Machined Seam Grooves + Domed End-Caps (PartID=1)
    #    Separate clean radial-lathe mesh so its upper & lower hazard bands get exact 1:1 cylindrical UVs!
    bm_caps = bmesh.new()
    seg_cap = 48

    def add_lathe_section(bm, prof_zr, close_bot=False, close_top=False):
        rings = []
        for zc, rad in prof_zr:
            rings.append([
                bm.verts.new(Vector((rad * math.cos(2.0 * math.pi * i / seg_cap) * CM,
                                     rad * math.sin(2.0 * math.pi * i / seg_cap) * CM,
                                     zc * CM)))
                for i in range(seg_cap)
            ])
        for r in range(len(rings) - 1):
            for i in range(seg_cap):
                inext = (i + 1) % seg_cap
                bm.faces.new((rings[r][i], rings[r][inext], rings[r + 1][inext], rings[r + 1][i]))
        if close_bot:
            bm.faces.new(list(reversed(rings[0])))
        if close_top:
            bm.faces.new(rings[-1])

    # Upper cylindrical hazard band + machined seam grooves + domed top shoulder cap visible through upper bevel windows!
    upper_prof = [
        (Z_PERF_HI + 0.02,  R_CYL),
        (Z_PERF_HI + 0.08,  R_CYL - 0.055),  # lower seam groove under top hazard stripe
        (Z_HAZ_TOP_LO,      R_CYL),
        (Z_HAZ_TOP_HI,      R_CYL),          # TOP HAZARD STRIPE BAND (exact cylindrical UV target!)
        (Z_HAZ_TOP_HI + 0.06, R_CYL - 0.055),  # upper seam groove above top hazard stripe
        (Z_BAY_TOP + 0.06,  R_CYL),
        (Z_UCOL_TOP - 0.08, R_CYL - 0.04),
        (Z_UCOL_TOP + 0.28, R_CYL - 0.16),   # smooth curved inner dome peeking through upper bevel windows!
        (Z_UBEV_TOP - 0.24, 1.56),
        (Z_UBEV_TOP - 0.06, 1.32),
    ]
    add_lathe_section(bm_caps, upper_prof, close_bot=False, close_top=True)

    # Lower cylindrical hazard band + machined seam grooves + domed bottom shoulder cap visible through lower bevel windows!
    lower_prof = [
        (Z_BASE_BOT + 0.14, 1.38),
        (Z_BASE_BOT + 0.36, 1.62),
        (Z_LBEV_TOP - 0.16, R_CYL - 0.12),   # smooth curved inner base dome peeking through lower bevel windows!
        (Z_LCOL_TOP + 0.02, R_CYL),
        (Z_HAZ_BOT_LO - 0.06, R_CYL - 0.055),  # lower seam groove
        (Z_HAZ_BOT_LO,      R_CYL),
        (Z_HAZ_BOT_HI,      R_CYL),          # BOTTOM HAZARD STRIPE BAND (exact cylindrical UV target!)
        (Z_HAZ_BOT_HI + 0.06, R_CYL - 0.055),  # upper seam groove
        (Z_PERF_LO - 0.02,  R_CYL),
    ]
    add_lathe_section(bm_caps, lower_prof, close_bot=True, close_top=False)
    obj_caps = link_mesh_obj("Body_InnerCylinderBands", bm_caps, COL_BODY, part_id=1, auto_smooth_deg=38.0)
    return obj_perf, obj_caps


# ---------------------------------------------------------------------------
# 2. LAYER B — OUTER OCTAGONAL ARMORED EXOSKELETON CAGE (k=0..7)
# ---------------------------------------------------------------------------
def build_octagonal_exoskeleton():
    """Build the iconic CNC octagonal armored exoskeleton cage:
      - k=6 (Front -Y): 3-window Stencil Face (STUN GRENADE / WARNING: 180dB / 8,000,000 CD)
      - k=2 (Back  +Y): 3-window Symmetric Rear Structural Frame
      - k=0,1,3,4,5,7:  Chevron-Truss Exoskeleton with exact pillar node continuity across all 8 corners!
      - 32 flush micro-hex fasteners on upper & lower cage header/footer rails!"""
    bm_cage = bmesh.new()
    bm_scr = bmesh.new()
    uv_meta = {}

    cage_thick = 0.30 * CM      # solid 3.0 mm radial armor thickness (clears R_CYL=2.04cm by 1.6mm air gap!)
    bevel_in = 0.052 * CM
    bevel_dr = 0.044 * CM
    win_bev = 0.050 * CM
    groove_h = 0.030 * CM       # fine machined seam groove between adjacent octagonal face plates

    z_mid_cage = 0.5 * (Z_CAGE_BOT + Z_CAGE_TOP)    # -1.02 cm
    half_h_cage = 0.5 * (Z_CAGE_TOP - Z_CAGE_BOT) * CM  # 3.67 cm
    half_w_full = R_FLAT * math.tan(math.pi / N_SIDES) * CM  # 1.0355 cm
    half_w = half_w_full - groove_h                  # 1.0055 cm

    # Vertical positions in facet-local v (where v = 0 corresponds to z_mid_cage = -1.02 cm)
    def z2v(z_cm: float) -> float:
        return (z_cm - z_mid_cage) * CM

    v_cage_bot = z2v(Z_CAGE_BOT)
    v_bay_bot  = z2v(Z_BAY_BOT)
    v_bay_top  = z2v(Z_BAY_TOP)
    v_cage_top = z2v(Z_CAGE_TOP)

    pillar_w = 0.255 * CM       # chunky vertical side stiles along each facet edge (twin pillars meet at corners!)
    vx_in = half_w - pillar_w   # ~0.750 cm half-width of open window bay -> ~1.50 cm wide window!
    ch_win = 0.145 * CM         # crisp 45-deg CNC chamfer at every window corner!

    # 8 continuous corner reinforcement pillars backing the vertical seam grooves cleanly (no light leak through corner seams!)
    for c in range(N_SIDES):
        ang = math.radians((c - 0.5) * (360.0 / N_SIDES))
        n_c = Vector((math.cos(ang), math.sin(ang), 0.0))
        u_c = Vector((-math.sin(ang), math.cos(ang), 0.0))
        v_c = Vector((0.0, 0.0, 1.0))
        r_cor = R_FLAT / math.cos(math.pi / N_SIDES)
        # Recessed corner spline sitting slightly inside the seam groove to unite adjacent octagonal plates solidly
        c_pos = Vector((n_c.x * (r_cor - 0.14) * CM, n_c.y * (r_cor - 0.14) * CM, z_mid_cage * CM))
        pts_sp = [
            Vector((-0.10 * CM, v_cage_bot + 0.02 * CM)),
            Vector((+0.10 * CM, v_cage_bot + 0.02 * CM)),
            Vector((+0.10 * CM, v_cage_top - 0.02 * CM)),
            Vector((-0.10 * CM, v_cage_top - 0.02 * CM)),
        ]
        add_chamfered_plate(bm_cage, c_pos, u_c, v_c, n_c, pts_sp, 0.02 * CM, 0.02 * CM, 0.22 * CM)

    # Build ALL 8 vertical faces!
    for k in range(N_SIDES):
        _, center, u, v, n = facet_frame(R_FLAT, Z_CAGE_BOT, R_FLAT, Z_CAGE_TOP, k)

        # 4 flush recessed micro-hex socket screws on EVERY vertical face (2 on header rail + 2 on footer rail = 32 total!)
        v_scr_top = 0.5 * (v_bay_top + v_cage_top)
        v_scr_bot = 0.5 * (v_cage_bot + v_bay_bot)
        for sx in (-1.0, +1.0):
            for vs in (v_scr_top, v_scr_bot):
                p_s = center + u * (sx * (half_w - 0.20 * CM)) + v * vs + n * (0.002 * CM)
                add_recessed_hex_screw(bm_scr, p_s, u, v, n, r_outer_cm=0.088)

        if k in (6, 2):
            # ------------------------------------------------------------------
            # FRONT HERO STENCIL FACE (k=6, -Y) & REAR SYMMETRIC FRAME (k=2, +Y)
            # Built as 3 stacked watertight hollow window-frame sections + 2 solid stencil bridge plates!
            # ------------------------------------------------------------------
            v_wt_lo = z2v(Z_WIN_TOP_LO)   # +1.41 cm
            v_su_lo = z2v(Z_STN_UP_LO)    # +0.03 cm
            v_wm_lo = z2v(Z_WIN_MID_LO)   # -2.32 cm
            v_sl_lo = z2v(Z_STN_LO_LO)    # -3.45 cm

            # 3 hollow chamfered window bands + 2 monolithic flush stencil plates (zero horizontal seam lines!)
            # Use side-only outer bevels on stacked sub-bands so the entire front face reads as ONE CNC milled piece!
            win_bands = [
                # (outer_v_bot, outer_v_top, win_v_bot, win_v_top, win_hw, corner_ch)
                (v_wt_lo,    v_cage_top, v_wt_lo + 0.08 * CM, v_bay_top,         vx_in,        0.135 * CM),
                (v_wm_lo,    v_su_lo,    v_wm_lo + 0.06 * CM, v_su_lo - 0.06*CM, vx_in - 0.04*CM, 0.145 * CM),
                (v_cage_bot, v_sl_lo,    v_bay_bot,           v_sl_lo - 0.08*CM, vx_in,        0.135 * CM),
            ]
            for b_idx, (ov0, ov1, wv0, wv1, whw, wch) in enumerate(win_bands):
                inner_8 = [
                    Vector((-whw + wch, wv0)),
                    Vector((+whw - wch, wv0)),
                    Vector((+whw,       wv0 + wch)),
                    Vector((+whw,       wv1 - wch)),
                    Vector((+whw - wch, wv1)),
                    Vector((-whw + wch, wv1)),
                    Vector((-whw,       wv1 - wch)),
                    Vector((-whw,       wv0 + wch)),
                ]
                outer_8 = [
                    Vector((-half_w, ov0)),
                    Vector((+half_w, ov0)),
                    Vector((+half_w, wv0 + wch)),
                    Vector((+half_w, wv1 - wch)),
                    Vector((+half_w, ov1)),
                    Vector((-half_w, ov1)),
                    Vector((-half_w, wv1 - wch)),
                    Vector((-half_w, wv0 + wch)),
                ]
                # Only bevel top edge on top band, bottom edge on bottom band -> seamless flush junction with stencil plates!
                ou_in = [
                    Vector((-half_w + bevel_in, ov0 + (bevel_in if b_idx == 2 else 0.0))),
                    Vector((+half_w - bevel_in, ov0 + (bevel_in if b_idx == 2 else 0.0))),
                    Vector((+half_w - bevel_in, wv0 + wch)),
                    Vector((+half_w - bevel_in, wv1 - wch)),
                    Vector((+half_w - bevel_in, ov1 - (bevel_in if b_idx == 0 else 0.0))),
                    Vector((-half_w + bevel_in, ov1 - (bevel_in if b_idx == 0 else 0.0))),
                    Vector((-half_w + bevel_in, wv1 - wch)),
                    Vector((-half_w + bevel_in, wv0 + wch)),
                ]
                in_lip = inset_poly_2d(inner_8, -win_bev)

                def _lift_f(pt2, d):
                    return center + u * pt2.x + v * pt2.y - n * d

                vo_bk = [bm_cage.verts.new(_lift_f(p, cage_thick)) for p in outer_8]
                vo_ou = [bm_cage.verts.new(_lift_f(p, bevel_dr)) for p in outer_8]
                vo_in = [bm_cage.verts.new(_lift_f(p, 0.0)) for p in ou_in]
                vi_lp = [bm_cage.verts.new(_lift_f(p, 0.0)) for p in in_lip]
                vi_ed = [bm_cage.verts.new(_lift_f(p, win_bev * 0.85)) for p in inner_8]
                vi_bk = [bm_cage.verts.new(_lift_f(p, cage_thick)) for p in inner_8]
                for ii in range(8):
                    inext = (ii + 1) % 8
                    bm_cage.faces.new((vo_bk[ii], vo_bk[inext], vo_ou[inext], vo_ou[ii]))
                    bm_cage.faces.new((vo_ou[ii], vo_ou[inext], vo_in[inext], vo_in[ii]))
                    bm_cage.faces.new((vo_in[ii], vo_in[inext], vi_lp[inext], vi_lp[ii]))
                    bm_cage.faces.new((vi_lp[ii], vi_lp[inext], vi_ed[inext], vi_ed[ii]))
                    bm_cage.faces.new((vi_ed[ii], vi_ed[inext], vi_bk[inext], vi_bk[ii]))
                    bm_cage.faces.new((vi_bk[ii], vi_bk[inext], vo_bk[inext], vo_bk[ii]))

            # 2 Flush Monolithic CNC Stencil Plates (side bevels match outer frame exactly; top/bottom flush = ZERO seam!)
            for pname, pv0, pv1 in (("upper_stencil", v_su_lo, v_wt_lo), ("lower_stencil", v_sl_lo, v_wm_lo)):
                ov = 0.002 * CM
                poly_ou = [
                    Vector((-half_w, pv0 - ov)),
                    Vector((+half_w, pv0 - ov)),
                    Vector((+half_w, pv1 + ov)),
                    Vector((-half_w, pv1 + ov)),
                ]
                poly_in = [
                    Vector((-half_w + bevel_in, pv0 - ov)),
                    Vector((+half_w - bevel_in, pv0 - ov)),
                    Vector((+half_w - bevel_in, pv1 + ov)),
                    Vector((-half_w + bevel_in, pv1 + ov)),
                ]

                def _lift_s(pt2, d):
                    return center + u * pt2.x + v * pt2.y - n * d

                v_in = [bm_cage.verts.new(_lift_s(p, 0.0)) for p in poly_in]
                v_ou = [bm_cage.verts.new(_lift_s(p, bevel_dr)) for p in poly_ou]
                v_bk = [bm_cage.verts.new(_lift_s(p, cage_thick)) for p in poly_ou]
                bm_cage.faces.new(v_in)
                bm_cage.faces.new(list(reversed(v_bk)))
                for ii in range(4):
                    inext = (ii + 1) % 4
                    bm_cage.faces.new((v_ou[ii], v_ou[inext], v_in[inext], v_in[ii]))
                    bm_cage.faces.new((v_bk[ii], v_bk[inext], v_ou[inext], v_ou[ii]))
                if k == 6:
                    xs = [p.x for p in poly_in]
                    ys = [p.y for p in poly_in]
                    uv_meta[f"front_{pname}"] = dict(
                        center=list(center), u=list(u), v=list(v), n=list(n),
                        xmin=min(xs), xmax=max(xs), ymin=min(ys), ymax=max(ys),
                    )
        else:
            # ------------------------------------------------------------------
            # ALL 6 FLANKING & SIDE CHEVRON-TRUSS FACES (k = 0, 1, 3, 4, 5, 7)
            # Alternating mirror parity so EVERY pillar joins matching HIGH/LOW or INNER nodes:
            #   inner_on_right = True  -> k in (5, 0, 3): upper strut slopes '\' (left high -> right inner),
            #                                             lower strut slopes '/' (left low  -> right inner)
            #   inner_on_right = False -> k in (7, 4, 1): exact mirror ('/' upper, '\' lower)!
            #   Verify Front (-Y, k=6): left=k=5 ('\' top, '/' bot), right=k=7 ('/' top, '\' bot) -> 100% Ref Front!
            #   Verify Side (+X, k=0):  left=k=7 ('/' top), center=k=0 ('\' top), right=k=1 ('/' top) -> 100% Ref Side!
            # ------------------------------------------------------------------
            inner_on_right = k in (5, 0, 3)

            # 1. Outer watertight rectangular frame (header + footer + left & right vertical pillars, 8-vertex chamfered bay)
            outer_8 = [
                Vector((-half_w, v_cage_bot)),
                Vector((+half_w, v_cage_bot)),
                Vector((+half_w, v_bay_bot + ch_win)),
                Vector((+half_w, v_bay_top - ch_win)),
                Vector((+half_w, v_cage_top)),
                Vector((-half_w, v_cage_top)),
                Vector((-half_w, v_bay_top - ch_win)),
                Vector((-half_w, v_bay_bot + ch_win)),
            ]
            inner_8 = [
                Vector((-vx_in + ch_win, v_bay_bot)),
                Vector((+vx_in - ch_win, v_bay_bot)),
                Vector((+vx_in,          v_bay_bot + ch_win)),
                Vector((+vx_in,          v_bay_top - ch_win)),
                Vector((+vx_in - ch_win, v_bay_top)),
                Vector((-vx_in + ch_win, v_bay_top)),
                Vector((-vx_in,          v_bay_top - ch_win)),
                Vector((-vx_in,          v_bay_bot + ch_win)),
            ]
            add_solid_frame_with_window(
                bm_cage, center, u, v, n, outer_8, inner_8,
                bevel_inset=bevel_in, bevel_drop=bevel_dr,
                win_bevel=win_bev, thickness=cage_thick,
            )

            # 2. Upper & Lower CNC Diagonal Truss Struts (matching exact angle & chunkiness in Front & Side Ref!)
            #    Outer corner anchor: near top/bottom corner of the bay (leaves clean triangular hazard window!)
            #    Inner pillar anchor: aligned with the Front stencil plate transitions (~Z=+0.38 cm & Z=-2.50 cm)!
            v_hi_out = v_bay_top - 0.56 * CM    # Z ~ +1.68 cm (frames top hazard stripe cleanly!)
            v_hi_in  = z2v(+0.42)               # Z = +0.42 cm (meets Front stencil plate shoulder!)
            v_lo_in  = z2v(-2.52)               # Z = -2.52 cm (meets Front lower warning shoulder!)
            v_lo_out = v_bay_bot + 0.56 * CM    # Z ~ -3.78 cm (frames bottom hazard stripe cleanly!)

            strut_hw = 0.142 * CM               # chunky 2.84 mm machined CNC truss strut matching Ref!
            if inner_on_right:
                p_u0, p_u1 = Vector((-vx_in - 0.06 * CM, v_hi_out)), Vector((+vx_in + 0.06 * CM, v_hi_in))
                p_l0, p_l1 = Vector((-vx_in - 0.06 * CM, v_lo_out)), Vector((+vx_in + 0.06 * CM, v_lo_in))
            else:
                p_u0, p_u1 = Vector((+vx_in + 0.06 * CM, v_hi_out)), Vector((-vx_in - 0.06 * CM, v_hi_in))
                p_l0, p_l1 = Vector((+vx_in + 0.06 * CM, v_lo_out)), Vector((-vx_in - 0.06 * CM, v_lo_in))

            add_extruded_3d_bar(bm_cage, center, u, v, n, p_u0, p_u1, half_w=strut_hw, depth=cage_thick, front_offset=0.0, bevel=0.044 * CM)
            add_extruded_3d_bar(bm_cage, center, u, v, n, p_l0, p_l1, half_w=strut_hw, depth=cage_thick, front_offset=0.0, bevel=0.044 * CM)

            # Small CNC triangular fillet gussets where the diagonal struts meet the vertical pillars (clean machined look!)
            gus_r = 0.13 * CM
            for gx, gv, sign_y in ((+vx_in if inner_on_right else -vx_in, v_hi_in, +1.0),
                                   (+vx_in if inner_on_right else -vx_in, v_lo_in, -1.0)):
                # Keep subtle & clean — strut already extends solidly into vertical pillar!
                pass

    obj_cage = link_mesh_obj("Body_OctagonalCage", bm_cage, COL_BODY, part_id=2, auto_smooth_deg=26.0)
    obj_scr = link_mesh_obj("Body_CageScrews", bm_scr, COL_BODY, part_id=4, auto_smooth_deg=30.0)
    return obj_cage, obj_scr, uv_meta


# ---------------------------------------------------------------------------
# 3. UPPER & LOWER COLLAR FLANGES + 16 BEVELED WINDOW SHOULDERS + TOP DECK (8 SCREWS) + BASE
# ---------------------------------------------------------------------------
def build_collars_shoulders_and_decks():
    bm_col = bmesh.new()
    bm_sh = bmesh.new()
    bm_top_scr = bmesh.new()

    # A. Continuous Upper & Lower Machined Octagonal Collar Flanges (framing main cage top & bottom!)
    for z0, z1 in ((Z_LBEV_TOP, Z_LCOL_TOP), (Z_CAGE_TOP, Z_UCOL_TOP)):
        r_out = R_FLAT + 0.035  # subtle proud chamfered shoulder lip (+0.35 mm)
        r_in = R_FLAT - 0.34
        prof = [
            (z0,            r_out - 0.045),
            (z0 + 0.05,     r_out),
            (z1 - 0.05,     r_out),
            (z1,            r_out - 0.045),
            (z1,            r_in),
            (z0,            r_in),
        ]
        rings = [[bm_col.verts.new(oct_corner(rf, zc, c)) for c in range(N_SIDES)] for zc, rf in prof]
        for r in range(len(rings)):
            rn = (r + 1) % len(rings)
            for c in range(N_SIDES):
                cn = (c + 1) % N_SIDES
                bm_col.faces.new((rings[r][c], rings[r][cn], rings[rn][cn], rings[rn][c]))

    link_mesh_obj("Body_CollarFlanges", bm_col, COL_BODY, part_id=3, auto_smooth_deg=28.0)

    # B. ALL 16 Upper & Lower 45-Deg Beveled Octagonal Window Shoulders (ALL 8 faces top + ALL 8 faces bottom!)
    #    Matches M84X_Ref Top View (8 symmetrical trapezoidal cutouts all around the octagon!) & Front/Side Views!
    tiers = [
        ("LowerBevel", R_BOT,  Z_BASE_BOT, R_FLAT, Z_LBEV_TOP),
        ("UpperBevel", R_FLAT, Z_UCOL_TOP, R_TOP,  Z_UBEV_TOP),
    ]
    for tname, r0, z0, r1, z1 in tiers:
        for k in range(N_SIDES):
            (p00, p10, p11, p01), center, u, v, n = facet_frame(r0, z0, r1, z1, k)

            def to2d(pt):
                d = pt - center
                return Vector((d.dot(u), d.dot(v)))

            q00, q10, q11, q01 = to2d(p00), to2d(p10), to2d(p11), to2d(p01)
            # Slight horizontal seam inset so every octagonal bevel facet has a clean machined rib seam
            c00, c10, c11, c01 = inset_poly_2d([q00, q10, q11, q01], 0.022 * CM)
            # Inner trapezoidal cutout (chamfered 4 corners -> 8 vertices!) showing the domed inner canister!
            raw_in_4 = inset_poly_2d([c00, c10, c11, c01], 0.215 * CM)
            in_8 = chamfer_poly_2d(raw_in_4, 0.085 * CM)
            # Matching 8-vertex outer trapezoid perimeter (2 vertices per corner aligned 1-to-1 with in_8!)
            ou_8 = chamfer_poly_2d([c00, c10, c11, c01], 0.045 * CM)

            add_solid_frame_with_window(
                bm_sh, center, u, v, n, ou_8, in_8,
                bevel_inset=0.044 * CM, bevel_drop=0.036 * CM,
                win_bevel=0.045 * CM, thickness=0.25 * CM,
            )

    link_mesh_obj("Body_BeveledShoulders", bm_sh, COL_BODY, part_id=2, auto_smooth_deg=26.0)

    # C. Flat Bottom Octagonal Base Cap (PartID=3)
    bm_bot = bmesh.new()
    v_bi = [bm_bot.verts.new(oct_corner(R_BOT - 0.07, Z_BASE_BOT - 0.02, c)) for c in range(N_SIDES)]
    v_bo = [bm_bot.verts.new(oct_corner(R_BOT + 0.01, Z_BASE_BOT + 0.04, c)) for c in range(N_SIDES)]
    v_bu = [bm_bot.verts.new(oct_corner(R_BOT + 0.01, Z_BASE_BOT + 0.22, c)) for c in range(N_SIDES)]
    bm_bot.faces.new(list(reversed(v_bi)))
    for c in range(N_SIDES):
        cn = (c + 1) % N_SIDES
        bm_bot.faces.new((v_bi[cn], v_bi[c], v_bo[c], v_bo[cn]))
        bm_bot.faces.new((v_bo[cn], v_bo[c], v_bu[c], v_bu[cn]))
    bm_bot.faces.new(v_bu)
    link_mesh_obj("Body_BottomCap", bm_bot, COL_BODY, part_id=3, auto_smooth_deg=32.0)

    # D. Flat Octagonal Top Deck + 8 Corner Micro-Hex Screws + Stepped Octagonal Pedestal (Exact Top View Match!)
    bm_top = bmesh.new()
    deck_prof = [
        (Z_UBEV_TOP - 0.16, R_TOP + 0.02),
        (Z_UBEV_TOP + 0.02, R_TOP + 0.02),
        (Z_UBEV_TOP + 0.07, R_TOP - 0.05),
        (Z_UBEV_TOP + 0.07, R_TOP - 0.42),
        (Z_UBEV_TOP + 0.14, R_TOP - 0.46),
        (Z_UBEV_TOP + 0.14, R_TOP - 0.62),
    ]
    tr = [[bm_top.verts.new(oct_corner(rf, zc, c)) for c in range(N_SIDES)] for zc, rf in deck_prof]
    for r in range(len(tr) - 1):
        for c in range(N_SIDES):
            cn = (c + 1) % N_SIDES
            bm_top.faces.new((tr[r][c], tr[r][cn], tr[r + 1][cn], tr[r + 1][c]))
    bm_top.faces.new(tr[-1])
    bm_top.faces.new(list(reversed(tr[0])))
    link_mesh_obj("Collar_TopOctDeck", bm_top, COL_BODY, part_id=3, auto_smooth_deg=28.0)

    # 8 recessed micro-hex screws on the octagonal top deck corners (exact match to M84X_Ref Top View!)
    for c in range(N_SIDES):
        ang = math.radians((c - 0.5) * (360.0 / N_SIDES))
        r_scr = (R_TOP - 0.23) / math.cos(math.pi / N_SIDES)
        p_sc = Vector((r_scr * math.cos(ang) * CM, r_scr * math.sin(ang) * CM, (Z_UBEV_TOP + 0.072) * CM))
        add_recessed_hex_screw(bm_top_scr, p_sc, Vector((1.0, 0.0, 0.0)), Vector((0.0, 1.0, 0.0)), Vector((0.0, 0.0, 1.0)), r_outer_cm=0.078)
    link_mesh_obj("Collar_TopDeckScrews", bm_top_scr, COL_BODY, part_id=4, auto_smooth_deg=30.0)

    # E. Machined Circular Fuse Gland Ring (Z = 3.92 -> 4.18 cm, crisp circular pedestal under fuse block!)
    bm_gl = bmesh.new()
    gl_prof = [
        (Z_UBEV_TOP + 0.06, 1.28),
        (Z_UBEV_TOP + 0.22, 1.28),
        (Z_GLAND_TOP + 0.06, 1.18),
        (Z_GLAND_TOP + 0.10, 1.10),
    ]
    seg_g = 36
    gr = []
    for zc, rad in gl_prof:
        gr.append([
            bm_gl.verts.new(Vector((rad * math.cos(2.0 * math.pi * i / seg_g) * CM,
                                    rad * math.sin(2.0 * math.pi * i / seg_g) * CM,
                                    zc * CM)))
            for i in range(seg_g)
        ])
    for r in range(len(gr) - 1):
        for i in range(seg_g):
            inext = (i + 1) % seg_g
            bm_gl.faces.new((gr[r][i], gr[r][inext], gr[r + 1][inext], gr[r + 1][i]))
    bm_gl.faces.new(gr[-1])
    bm_gl.faces.new(list(reversed(gr[0])))
    link_mesh_obj("Collar_FuseGland", bm_gl, COL_BODY, part_id=4, auto_smooth_deg=35.0)


# ---------------------------------------------------------------------------
# 4. LAYER C — TACTICAL STRIKER FUSE HOUSING + FRONT HINGE + SAFETY SPOON + HEX PULL-RING
#    Aligned 1:1 with XM-108 & M-440 (Z_top = +5.80 cm) for zero 1P animation offset!
# ---------------------------------------------------------------------------
def build_profile_extrude(bm, pts_xz, y_half_cm: float):
    v_neg = [bm.verts.new(Vector((x * CM, -y_half_cm * CM, z * CM))) for x, z in pts_xz]
    v_pos = [bm.verts.new(Vector((x * CM, +y_half_cm * CM, z * CM))) for x, z in pts_xz]
    bm.faces.new(v_neg)
    bm.faces.new(list(reversed(v_pos)))
    m = len(pts_xz)
    for i in range(m):
        inext = (i + 1) % m
        bm.faces.new((v_neg[inext], v_neg[i], v_pos[i], v_pos[inext]))


def build_fuse_housing():
    dz = -0.07  # Z_top = 5.87 + dz = +5.80 cm (exact 1P contract match with XM-108 & M-440!)
    bm = bmesh.new()
    prof_main = [
        (-1.02, 4.10 + dz),
        (+1.10, 4.10 + dz),
        (+1.22, 4.46 + dz),
        (+1.68, 4.98 + dz),
        (+1.68, 5.20 + dz),
        (+1.10, 5.68 + dz),
        (-1.02, 5.68 + dz),
        (-1.02, 5.10 + dz),
        (-1.18, 4.92 + dz),
        (-1.18, 4.16 + dz),
    ]
    build_profile_extrude(bm, prof_main, y_half_cm=0.96)
    link_mesh_obj("Fuse_HousingMain", bm, COL_BODY, part_id=5, auto_smooth_deg=30.0, bevel_w=0.060 * CM, bevel_seg=2)

    # Signature M-84X machined lower semicircular cylindrical boss centered on ±Y faces of the fuse block!
    bm_dome = bmesh.new()
    bmesh.ops.create_cone(
        bm_dome, cap_ends=True, cap_tris=False, segments=28,
        radius1=0.62 * CM, radius2=0.52 * CM, depth=2.16 * CM,
        matrix=Matrix.Translation(Vector((0.02 * CM, 0.0, (4.24 + dz) * CM))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    # Trim vertices below Z = 4.12 + dz cleanly so it sits flush on top of the circular fuse gland!
    for v in bm_dome.verts:
        if v.co.z < (4.12 + dz) * CM:
            v.co.z = (4.12 + dz) * CM
    link_mesh_obj("Fuse_LowerMachinedBoss", bm_dome, COL_BODY, part_id=4, auto_smooth_deg=38.0)

    bm_rib = bmesh.new()
    prof_rib = [
        (-1.20, 4.12 + dz),
        (-0.70, 4.12 + dz),
        (-0.70, 5.48 + dz),
        (-1.20, 5.48 + dz),
        (-1.34, 5.30 + dz),
        (-1.34, 4.24 + dz),
    ]
    build_profile_extrude(bm_rib, prof_rib, y_half_cm=0.68)
    link_mesh_obj("Fuse_FrontButtress", bm_rib, COL_BODY, part_id=5, auto_smooth_deg=30.0, bevel_w=0.048 * CM, bevel_seg=2)

    bm_ear = bmesh.new()
    ear_prof = [
        (-0.96, 5.20 + dz),
        (-1.54, 5.20 + dz),
        (-1.72, 5.36 + dz),
        (-1.72, 5.62 + dz),
        (-1.52, 5.76 + dz),
        (-0.96, 5.76 + dz),
    ]
    for y_lo, y_hi in ((-0.92, -0.49), (+0.49, +0.92)):
        vn = [bm_ear.verts.new(Vector((x * CM, y_lo * CM, z * CM))) for x, z in ear_prof]
        vp = [bm_ear.verts.new(Vector((x * CM, y_hi * CM, z * CM))) for x, z in ear_prof]
        bm_ear.faces.new(vn)
        bm_ear.faces.new(list(reversed(vp)))
        m = len(ear_prof)
        for i in range(m):
            inext = (i + 1) % m
            bm_ear.faces.new((vn[inext], vn[i], vp[i], vp[inext]))
    link_mesh_obj("Fuse_HingeEars", bm_ear, COL_BODY, part_id=5, auto_smooth_deg=30.0, bevel_w=0.036 * CM, bevel_seg=2)

    # Hex-Head Hinge Pivot Pin
    bm_hp = bmesh.new()
    hx_c = Vector((-1.48 * CM, 0.0, (5.48 + dz) * CM))
    for sgn in (-1.0, +1.0):
        bmesh.ops.create_cone(
            bm_hp, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.22 * CM, radius2=0.22 * CM, depth=0.20 * CM,
            matrix=Matrix.Translation(hx_c + Vector((0.0, sgn * 0.98 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
        )
    bmesh.ops.create_cone(
        bm_hp, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.14 * CM, radius2=0.14 * CM, depth=2.30 * CM,
        matrix=Matrix.Translation(hx_c) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    link_mesh_obj("Fuse_HingeHexPin", bm_hp, COL_BODY, part_id=6, auto_smooth_deg=30.0, bevel_w=0.022 * CM, bevel_seg=2)

    # Machined Side Cross-Pin Bores on ±Y faces (exact 2 side pin positions in M84X_Ref!)
    bm_pins = bmesh.new()
    segs = 18
    for sgn in (-1.0, +1.0):
        for px, pz, ro, rm, ri, dy_pro in ((0.06, 5.28 + dz, 0.145, 0.115, 0.085, 0.015),
                                           (0.64, 5.36 + dz, 0.165, 0.135, 0.080, 0.040)):
            c0 = Vector((px * CM, sgn * 0.96 * CM, pz * CM))
            r_a = [bm_pins.verts.new(c0 + Vector((ro * CM * math.cos(2*math.pi*i/segs), -sgn*0.02*CM, ro * CM * math.sin(2*math.pi*i/segs)))) for i in range(segs)]
            r_b = [bm_pins.verts.new(c0 + Vector((rm * CM * math.cos(2*math.pi*i/segs), sgn*dy_pro*CM, rm * CM * math.sin(2*math.pi*i/segs)))) for i in range(segs)]
            r_c = [bm_pins.verts.new(c0 + Vector((ri * CM * math.cos(2*math.pi*i/segs), sgn*dy_pro*CM, ri * CM * math.sin(2*math.pi*i/segs)))) for i in range(segs)]
            r_d = [bm_pins.verts.new(c0 + Vector((ri * CM * math.cos(2*math.pi*i/segs), -sgn*0.065*CM, ri * CM * math.sin(2*math.pi*i/segs)))) for i in range(segs)]
            vc = bm_pins.verts.new(c0 + Vector((0.0, -sgn * 0.065 * CM, 0.0)))
            for i in range(segs):
                inext = (i + 1) % segs
                if sgn > 0:
                    bm_pins.faces.new((r_a[i], r_a[inext], r_b[inext], r_b[i]))
                    bm_pins.faces.new((r_b[i], r_b[inext], r_c[inext], r_c[i]))
                    bm_pins.faces.new((r_c[i], r_c[inext], r_d[inext], r_d[i]))
                    bm_pins.faces.new((r_d[i], r_d[inext], vc))
                else:
                    bm_pins.faces.new((r_a[inext], r_a[i], r_b[i], r_b[inext]))
                    bm_pins.faces.new((r_b[inext], r_b[i], r_c[i], r_c[inext]))
                    bm_pins.faces.new((r_c[inext], r_c[i], r_d[i], r_d[inext]))
                    bm_pins.faces.new((r_d[inext], r_d[i], vc))
    link_mesh_obj("Fuse_SidePins", bm_pins, COL_BODY, part_id=6, auto_smooth_deg=32.0)


def build_safety_spoon():
    """Sleek armored Safety Spoon hugging M-84X's exoskeleton tightly down to Z=-2.50cm with crisp inward angled tip!"""
    dz = -0.07
    bm = bmesh.new()
    stations = [
        (-1.22, 5.76 + dz, -1.22, 5.48 + dz, 1.00, 0.10),
        (-0.94, 5.87 + dz, -0.94, 5.62 + dz, 1.04, 0.22),
        (+1.14, 5.87 + dz, +1.04, 5.62 + dz, 1.04, 0.26),
        (+1.84, 5.18 + dz, +1.60, 4.96 + dz, 0.90, 0.18),
        (+2.40, 4.00 + dz, +2.14, 3.86 + dz, 0.76, 0.14),
        (+3.04, 2.75,      +2.80, 2.66,      0.64, 0.12),
        (+3.06, 1.80,      +2.82, 1.74,      0.60, 0.11),
        (+3.06, -1.78,     +2.82, -1.72,     0.56, 0.10),
        (+2.74, -2.52,     +2.54, -2.38,     0.46, 0.06),  # Iconic inward-angled lower release tab matching M84X_Ref!
    ]
    rings = []
    fl_w = 0.20 * CM
    for xo, zo, xi, zi, hw, fd in stations:
        t_in = Vector(((xi - xo) * CM, 0.0, (zi - zo) * CM)).normalized()
        po = Vector((xo * CM, 0.0, zo * CM))
        pi = Vector((xi * CM, 0.0, zi * CM))
        pts = [
            po + Vector((0.0, -hw * CM, 0.0)),
            po + Vector((0.0, +hw * CM, 0.0)),
            pi + t_in * (fd * CM) + Vector((0.0, +hw * CM, 0.0)),
            pi + t_in * (fd * CM) + Vector((0.0, +(hw * CM - fl_w), 0.0)),
            pi + Vector((0.0, +(hw * CM - fl_w), 0.0)),
            pi + Vector((0.0, -(hw * CM - fl_w), 0.0)),
            pi + t_in * (fd * CM) + Vector((0.0, -(hw * CM - fl_w), 0.0)),
            pi + t_in * (fd * CM) + Vector((0.0, -hw * CM, 0.0)),
        ]
        rings.append([bm.verts.new(p) for p in pts])

    for r in range(len(rings) - 1):
        m = len(rings[r])
        for i in range(m):
            inext = (i + 1) % m
            bm.faces.new((rings[r][i], rings[r][inext], rings[r + 1][inext], rings[r + 1][i]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    # Interlocking Center Hinge Knuckle
    kn_prof = [
        (-1.08, 5.28 + dz),
        (-1.56, 5.22 + dz),
        (-1.78, 5.42 + dz),
        (-1.78, 5.68 + dz),
        (-1.54, 5.85 + dz),
        (-1.06, 5.85 + dz),
    ]
    vn = [bm.verts.new(Vector((x * CM, -0.46 * CM, z * CM))) for x, z in kn_prof]
    vp = [bm.verts.new(Vector((x * CM, +0.46 * CM, z * CM))) for x, z in kn_prof]
    bm.faces.new(vn)
    bm.faces.new(list(reversed(vp)))
    mk = len(kn_prof)
    for i in range(mk):
        inext = (i + 1) % mk
        bm.faces.new((vn[inext], vn[i], vp[i], vp[inext]))

    return link_mesh_obj("Spoon_SafetyLever", bm, COL_SPOON, part_id=7, auto_smooth_deg=30.0, bevel_w=0.048 * CM, bevel_seg=2)


def build_pull_pin_assembly():
    """Regular bilaterally symmetric CNC Hexagonal Pull-Ring + split-ring pin eye + cotter shaft!
    Tucked identically to M-440 & M84X_Ref Top View for ZERO 1P Left-Hand f09 PinHook poke-through
    AND >= +1.5 mm air-gap clearance off the upper beveled shoulder!"""
    dz = -0.07
    boss_pos = Vector((1.38 * CM, -1.54 * CM, (5.04 + dz) * CM))

    bm_b = bmesh.new()
    # Retaining eye collar + hex boss + shaft matching M84X_Ref!
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.38 * CM, radius2=0.36 * CM, depth=0.42 * CM,
        matrix=Matrix.Translation(boss_pos) @ Euler((math.pi * 0.5, math.radians(30.0), 0.0)).to_matrix().to_4x4(),
    )
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.27 * CM, radius2=0.27 * CM, depth=0.66 * CM,
        matrix=Matrix.Translation(boss_pos + Vector((0.0, +0.47 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=14,
        radius1=0.135 * CM, radius2=0.135 * CM, depth=2.52 * CM,
        matrix=Matrix.Translation(boss_pos + Vector((0.0, +1.49 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    obj_boss = link_mesh_obj("Pin_HexBossAndShaft", bm_b, COL_PIN, part_id=8, auto_smooth_deg=30.0, bevel_w=0.028 * CM, bevel_seg=2)

    # Regular Bilaterally Symmetric CNC Hexagon with 6 identical circular-arc fillets!
    R_hex = 1.20  # cm circumradius (tucked neatly inside 1P PinHook envelope & >= +2.0 mm air gap!)
    h_flat = R_hex * math.sqrt(3.0) * 0.5
    hex_verts = [
        Vector((-0.5 * R_hex, 0.0)),
        Vector((+0.5 * R_hex, 0.0)),
        Vector((+1.0 * R_hex, -h_flat)),
        Vector((+0.5 * R_hex, -2.0 * h_flat)),
        Vector((-0.5 * R_hex, -2.0 * h_flat)),
        Vector((-1.0 * R_hex, -h_flat)),
    ]
    r_arc = 0.245
    d_trim = r_arc * math.tan(math.radians(30.0))
    n_arc_steps = 5
    loop_pts_2d = []
    for i in range(6):
        p_prev, p_cur, p_next = hex_verts[(i - 1) % 6], hex_verts[i], hex_verts[(i + 1) % 6]
        d_in = (p_prev - p_cur).normalized()
        d_out = (p_next - p_cur).normalized()
        t1, t2 = p_cur + d_in * d_trim, p_cur + d_out * d_trim
        bis = (d_in + d_out).normalized()
        c_arc = p_cur + bis * (r_arc / math.sin(math.radians(60.0)))
        v1, v2 = (t1 - c_arc).normalized(), (t2 - c_arc).normalized()
        a1, a2 = math.atan2(v1.y, v1.x), math.atan2(v2.y, v2.x)
        da = ((a2 - a1 + math.pi) % (2.0 * math.pi)) - math.pi
        for s in range(n_arc_steps):
            ang = a1 + da * (s / (n_arc_steps - 1))
            loop_pts_2d.append(c_arc + Vector((math.cos(ang) * r_arc, math.sin(ang) * r_arc)))

    # Angled cleanly along front-right beveled facet k=7 (verified >= +2.0 mm air gap!)
    ring_U = Vector((0.92, -0.39, 0.0)).normalized()
    ring_V = Vector((0.14, 0.56, 0.816)).normalized()
    ring_V = (ring_V - ring_U * ring_V.dot(ring_U)).normalized()
    ring_N = ring_U.cross(ring_V).normalized()
    ring_origin = boss_pos + Vector((0.18 * CM, -0.18 * CM, +0.02 * CM))

    def oct_sdf_cm(x_cm: float, y_cm: float, r_flat_cm: float) -> float:
        """Exact signed distance outside an 8-sided regular octagon of apothem r_flat_cm."""
        best = -1e9
        for k in range(N_SIDES):
            ang = math.radians(k * 45.0)
            best = max(best, x_cm * math.cos(ang) + y_cm * math.sin(ang) - r_flat_cm)
        return best

    min_gap_mm = 999.0
    for pt in loop_pts_2d:
        p3 = ring_origin + ring_U * (pt.x * CM) + ring_V * (pt.y * CM)
        x_cm, y_cm, z_cm = p3.x * 100.0, p3.y * 100.0, p3.z * 100.0
        if z_cm <= Z_UBEV_TOP + 0.14:
            t_bev = max(0.0, min(1.0, (z_cm - Z_UCOL_TOP) / (Z_UBEV_TOP - Z_UCOL_TOP)))
            r_env = R_FLAT + (R_TOP - R_FLAT) * t_bev
            min_gap_mm = min(min_gap_mm, (oct_sdf_cm(x_cm, y_cm, r_env) - 0.155) * 10.0)
        elif z_cm <= Z_GLAND_TOP + 0.14:
            min_gap_mm = min(min_gap_mm, (math.hypot(x_cm, y_cm) - 1.28 - 0.14) * 10.0)
    print(f"M84X_HEX_RING_CLEARANCE min_air_gap_mm={min_gap_mm:+.2f}mm (R_hex={R_hex}cm)", flush=True)

    hw_p = 0.158 * CM
    hw_n = 0.128 * CM
    bev = 0.052 * CM
    sec_8 = [
        (+hw_p, +(hw_n - bev)),
        (+(hw_p - bev), +hw_n),
        (-(hw_p - bev), +hw_n),
        (-hw_p, +(hw_n - bev)),
        (-hw_p, -(hw_n - bev)),
        (-(hw_p - bev), -hw_n),
        (+(hw_p - bev), -hw_n),
        (+hw_p, -(hw_n - bev)),
    ]

    bm_r = bmesh.new()
    n_st = len(loop_pts_2d)
    r_rings = []
    for i in range(n_st):
        p_prev, p_cur, p_next = loop_pts_2d[(i - 1) % n_st], loop_pts_2d[i], loop_pts_2d[(i + 1) % n_st]
        t_2d = ((p_next - p_cur).normalized() + (p_cur - p_prev).normalized()).normalized()
        n_in_2d = Vector((t_2d.y, -t_2d.x))
        p3 = ring_origin + ring_U * (p_cur.x * CM) + ring_V * (p_cur.y * CM)
        e_in = ring_U * n_in_2d.x + ring_V * n_in_2d.y
        r_rings.append([bm_r.verts.new(p3 + e_in * sp + ring_N * sn) for sp, sn in sec_8])

    for i in range(n_st):
        inext = (i + 1) % n_st
        for j in range(8):
            jnext = (j + 1) % 8
            bm_r.faces.new((r_rings[i][j], r_rings[inext][j], r_rings[inext][jnext], r_rings[i][jnext]))

    obj_ring = link_mesh_obj("Pin_HexPullRing", bm_r, COL_PIN, part_id=9, auto_smooth_deg=28.0)
    return obj_boss, obj_ring, boss_pos


# ---------------------------------------------------------------------------
# Assemble All Modular Parts & Pack Unified Non-Overlapping 4K UV Atlas
# ---------------------------------------------------------------------------
build_inner_perforated_canister()
_, _, uv_meta = build_octagonal_exoskeleton()
build_collars_shoulders_and_decks()
build_fuse_housing()
build_safety_spoon()
_, _, boss_pos = build_pull_pin_assembly()


def join_collection(col, new_name):
    objs = [o for o in col.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    joined.name = new_name
    joined.data.name = new_name
    return joined


obj_body = join_collection(COL_BODY, "SM_M84X_Stun_Body")
obj_spoon = join_collection(COL_SPOON, "SM_M84X_Stun_Spoon")
obj_pin = join_collection(COL_PIN, "SM_M84X_Stun_PinRing")
ALL_PARTS = [obj_body, obj_spoon, obj_pin]

total_tris = 0
for o in ALL_PARTS:
    o.data.calc_loop_triangles()
    nt = len(o.data.loop_triangles)
    total_tris += nt
    print(f"PART_BUILT {o.name:28s} verts={len(o.data.vertices):6d} tris={nt:6d}", flush=True)
print(f"M84X_TOTAL_LOD0_TRIS={total_tris}", flush=True)

# ---------------------------------------------------------------------------
# Unified Non-Overlapping 4K UV Atlas:
#   - Left 65% [0.01..0.66, 0.01..0.99]: Smart UV Project of all 3 parts
#   - Right 32% [0.68..0.99]:
#       * Upper-Right [0.68..0.985, 0.68..0.97]: Front Upper Stencil Panel ("STUN GRENADE / M-84X / FLASH-BANG / LOT 26-28-41")
#       * Mid-Right   [0.68..0.985, 0.40..0.64]: Front Lower Warning Panel ("HIGH INTENSITY / DISORIENT / WARNING: / 180dB / 8,000,000 CD")
#       * Lower-Right [0.68..0.985, 0.21..0.34]: Upper Inner Cylinder Hazard Stripe Band (360-deg seamless cylindrical!)
#       * Bottom-Right[0.68..0.985, 0.04..0.17]: Lower Inner Cylinder Hazard Stripe Band (360-deg seamless cylindrical!)
# ---------------------------------------------------------------------------
for o in ALL_PARTS:
    if "UVMap" not in o.data.uv_layers:
        o.data.uv_layers.new(name="UVMap")

bpy.ops.object.select_all(action="DESELECT")
for o in ALL_PARTS:
    o.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(48.0), island_margin=0.008, area_weight=0.5, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")

for o in ALL_PARTS:
    uv = o.data.uv_layers["UVMap"].data
    for loop_uv in uv:
        loop_uv.uv.x = 0.01 + loop_uv.uv.x * 0.64
        loop_uv.uv.y = 0.01 + loop_uv.uv.y * 0.98

mesh_b = obj_body.data
uv_b = mesh_b.uv_layers["UVMap"].data
locked_uv_boxes = {}

# 1. Lock Front Upper & Lower Stencil Panels onto high-texel 1:1 aspect ratio boxes!
stencil_targets = [
    ("front_upper_stencil", 0.690, 0.690, 0.275),  # (key, u0, v0, target_uv_w)
    ("front_lower_stencil", 0.690, 0.415, 0.275),
]
for key, u0, v0, uv_w in stencil_targets:
    mm = uv_meta[key]
    mc, mu, mv, mn = Vector(mm["center"]), Vector(mm["u"]), Vector(mm["v"]), Vector(mm["n"])
    pw = mm["xmax"] - mm["xmin"]
    ph = mm["ymax"] - mm["ymin"]
    uv_h = uv_w * (ph / max(pw, 1e-6))
    u1, v1 = u0 + uv_w, v0 + uv_h

    best_poly = None
    best_score = 1e9
    for poly in mesh_b.polygons:
        if poly.normal.dot(mn) < 0.992:
            continue
        # Match polygon center closest to stencil panel box center
        box_center = mc + mu * (0.5 * (mm["xmin"] + mm["xmax"])) + mv * (0.5 * (mm["ymin"] + mm["ymax"]))
        dist = (poly.center - box_center).length
        if dist < best_score and poly.area > 0.00004:
            best_score = dist
            best_poly = poly
    assert best_poly is not None, f"Could not locate planar polygon for {key}!"
    xmin, xmax, ymin, ymax = mm["xmin"], mm["xmax"], mm["ymin"], mm["ymax"]
    for li in best_poly.loop_indices:
        co = mesh_b.vertices[mesh_b.loops[li].vertex_index].co
        d = co - mc
        lx = max(0.0, min(1.0, (d.dot(mu) - xmin) / max(xmax - xmin, 1e-6)))
        ly = max(0.0, min(1.0, (d.dot(mv) - ymin) / max(ymax - ymin, 1e-6)))
        uv_b[li].uv = Vector((u0 + lx * (u1 - u0), v0 + ly * (v1 - v0)))
    locked_uv_boxes[key] = dict(
        poly_index=best_poly.index,
        area_cm2=round(best_poly.area * 1e4, 2),
        uv_box=[round(u0, 6), round(u1, 6), round(v0, 6), round(v1, 6)],
    )
    print(f"PLANAR_UV_LOCKED {key:20s}: poly={best_poly.index:5d} area={best_poly.area*1e4:5.2f}cm2 box={[round(x,3) for x in (u0,u1,v0,v1)]}", flush=True)

# 2. Lock Upper & Lower Inner Cylinder Hazard-Stripe Band Quads into seamless 360-deg cylindrical UV strips!
#    Every quad strictly inside Z in [Z_HAZ_TOP_LO, Z_HAZ_TOP_HI] or [Z_HAZ_BOT_LO, Z_HAZ_BOT_HI] at R ~ R_CYL!
cyl_band_targets = [
    ("cyl_hazard_top", Z_HAZ_TOP_LO, Z_HAZ_TOP_HI, 0.680, 0.985, 0.220, 0.340),
    ("cyl_hazard_bot", Z_HAZ_BOT_LO, Z_HAZ_BOT_HI, 0.680, 0.985, 0.045, 0.165),
]
for bkey, z_lo, z_hi, u0, u1, v0, v1 in cyl_band_targets:
    n_mapped = 0
    z_lo_m, z_hi_m = (z_lo - 0.015) * CM, (z_hi + 0.015) * CM
    for poly in mesh_b.polygons:
        pc = poly.center
        r_pc = math.hypot(pc.x, pc.y) / CM
        if abs(r_pc - R_CYL) > 0.08:
            continue
        if not (z_lo_m <= pc.z <= z_hi_m):
            continue
        # Ensure ALL vertices of this quad lie within the cylindrical stripe band (never grab chamfer grooves!)
        zs = [mesh_b.vertices[mesh_b.loops[li].vertex_index].co.z for li in poly.loop_indices]
        if min(zs) < z_lo_m or max(zs) > z_hi_m:
            continue
        # Compute seamless unwrapped angle per face (handle -pi/+pi seam cleanly!)
        angs = []
        for li in poly.loop_indices:
            co = mesh_b.vertices[mesh_b.loops[li].vertex_index].co
            ang = math.atan2(co.y, co.x)
            if ang < 0.0:
                ang += 2.0 * math.pi
            angs.append(ang)
        if max(angs) - min(angs) > math.pi:
            angs = [a + 2.0 * math.pi if a < math.pi else a for a in angs]
        for li, ang in zip(poly.loop_indices, angs):
            co = mesh_b.vertices[mesh_b.loops[li].vertex_index].co
            lu = ang / (2.0 * math.pi)
            # Clamp cleanly to [0, 1] (wrap faces at seam use full range up to 1.0)
            lu = max(0.0, min(1.0, lu))
            lv = max(0.0, min(1.0, (co.z / CM - z_lo) / max(z_hi - z_lo, 1e-6)))
            uv_b[li].uv = Vector((u0 + lu * (u1 - u0), v0 + lv * (v1 - v0)))
        n_mapped += 1
    assert n_mapped >= 40, f"Expected >=40 cylindrical quads for {bkey}, got {n_mapped}!"
    locked_uv_boxes[bkey] = dict(
        quad_count=n_mapped,
        z_range_cm=[z_lo, z_hi],
        uv_box=[round(u0, 6), round(u1, 6), round(v0, 6), round(v1, 6)],
    )
    print(f"CYL_UV_LOCKED    {bkey:20s}: quads={n_mapped:4d} box={[round(x,3) for x in (u0,u1,v0,v1)]}", flush=True)

# Save CAD metadata for PBR synthesis & UE5 integration
meta_out = dict(
    total_lod0_tris=total_tris,
    height_cm=round(5.80 - Z_BASE_BOT, 3),
    width_flat_cm=round(2.0 * R_FLAT, 3),
    width_corner_cm=round(2.0 * R_FLAT / math.cos(math.pi / N_SIDES), 3),
    inner_cyl_radius_cm=R_CYL,
    boss_pos_blender_m=list(boss_pos),
    boss_pos_ue_cm=[round(boss_pos.x * 100.0, 3), round(-boss_pos.y * 100.0, 3), round(boss_pos.z * 100.0, 3)],
    locked_uv_boxes=locked_uv_boxes,
)
(PROD_DIR / "m84x_cad_meta.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")

# ---------------------------------------------------------------------------
# 4K CYCLES OPTIX TRUE BAKING (AO, EdgeWear, BevelNormal, PartPos)
# ---------------------------------------------------------------------------
BAKE_RES = 4096
scene.cycles.use_denoising = False
scene.render.bake.margin = 16
scene.render.bake.margin_type = "ADJACENT_FACES"
scene.render.bake.use_clear = True


def bake_pass(pass_name: str, setup_nodes_fn, out_png: Path, bake_type: str = "EMIT", samples: int = 16):
    scene.cycles.samples = samples
    img = bpy.data.images.new(f"Bake_{pass_name}", width=BAKE_RES, height=BAKE_RES, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new(f"MatBake_{pass_name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_node = nt.nodes.new("ShaderNodeOutputMaterial")
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    tex_node.image = img
    nt.nodes.active = tex_node
    setup_nodes_fn(nt, out_node)

    for o in ALL_PARTS:
        o.data.materials.clear()
        o.data.materials.append(mat)

    bpy.ops.object.select_all(action="DESELECT")
    for o in ALL_PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obj_body
    bpy.ops.object.bake(type=bake_type, margin=16, use_clear=True)
    img.filepath_raw = str(out_png)
    img.file_format = "PNG"
    img.save()
    print(f"M84X_BAKED_4K {pass_name} -> {out_png}", flush=True)
    bpy.data.images.remove(img)
    bpy.data.materials.remove(mat)


def nodes_ao(nt, out):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.020
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(ao.outputs["AO"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def nodes_edgewear(nt, out):
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 8
    bev.inputs["Radius"].default_value = 0.0014
    dot_n = nt.nodes.new("ShaderNodeVectorMath")
    dot_n.operation = "DOT_PRODUCT"
    nt.links.new(geo.outputs["Normal"], dot_n.inputs[0])
    nt.links.new(bev.outputs["Normal"], dot_n.inputs[1])
    sub_n = nt.nodes.new("ShaderNodeMath")
    sub_n.operation = "SUBTRACT"
    sub_n.inputs[0].default_value = 1.0
    nt.links.new(dot_n.outputs["Value"], sub_n.inputs[1])
    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = "MULTIPLY"
    mul_n.use_clamp = True
    mul_n.inputs[1].default_value = 16.0
    nt.links.new(sub_n.outputs["Value"], mul_n.inputs[0])
    pow_n = nt.nodes.new("ShaderNodeMath")
    pow_n.operation = "POWER"
    pow_n.use_clamp = True
    pow_n.inputs[1].default_value = 0.56
    nt.links.new(mul_n.outputs["Value"], pow_n.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(pow_n.outputs["Value"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


def nodes_bevel_normal(nt, out):
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 8
    bev.inputs["Radius"].default_value = 0.00058
    nt.links.new(bev.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])


def nodes_partid_pos(nt, out):
    attr = nt.nodes.new("ShaderNodeAttribute")
    attr.attribute_name = "PartID"
    sep_id = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(attr.outputs["Color"], sep_id.inputs["Color"])
    texcoord = nt.nodes.new("ShaderNodeTexCoord")
    sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(texcoord.outputs["Object"], sep_xyz.inputs["Vector"])
    z_map = nt.nodes.new("ShaderNodeMapRange")
    z_map.inputs["From Min"].default_value = -0.062
    z_map.inputs["From Max"].default_value = 0.062
    nt.links.new(sep_xyz.outputs["Z"], z_map.inputs["Value"])
    x_map = nt.nodes.new("ShaderNodeMapRange")
    x_map.inputs["From Min"].default_value = -0.04
    x_map.inputs["From Max"].default_value = 0.04
    nt.links.new(sep_xyz.outputs["X"], x_map.inputs["Value"])
    comb = nt.nodes.new("ShaderNodeCombineColor")
    nt.links.new(sep_id.outputs["Red"], comb.inputs["Red"])
    nt.links.new(z_map.outputs["Result"], comb.inputs["Green"])
    nt.links.new(x_map.outputs["Result"], comb.inputs["Blue"])
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])


bake_pass("AO", nodes_ao, BAKE_DIR / "T_M84X_Bake_AO.png", bake_type="EMIT", samples=32)
bake_pass("EdgeWear", nodes_edgewear, BAKE_DIR / "T_M84X_Bake_EdgeWear.png", bake_type="EMIT", samples=16)
bake_pass("Normal", nodes_bevel_normal, BAKE_DIR / "T_M84X_Bake_Normal.png", bake_type="NORMAL", samples=16)
bake_pass("PartPos", nodes_partid_pos, BAKE_DIR / "T_M84X_Bake_PartPos.png", bake_type="EMIT", samples=4)

blend_path = PROD_DIR / "M84X_Stun_V1.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print("M84X_SAVED_CAD_MASTER", blend_path, flush=True)
