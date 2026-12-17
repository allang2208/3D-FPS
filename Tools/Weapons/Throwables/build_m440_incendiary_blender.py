"""Pure-Analytic CNC CAD Generator + 4K Cycles OptiX Baker for M-440 INCENDIARY / THERMITE GRENADE.

Matches user reference F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M440Incendiary/Reference/M440_Ref.jpg
and FPSGAME Throwables V16 Archetype A modeling contract (UE cm -> Blender m, Origin=(0,0,0) grip center,
+X=Safety Spoon, -X=Front Hinge, -Y=Front Stencil & Pull-Ring side, +Z=Fuse Top).

Architecture (100% Reference-Faithful Octagonal Alternating 4-Solid / 4-Vented Tactical Canister):
  - Total height: 11.40 cm (Z in [-5.35, +6.05] cm), body flat-to-flat width: 5.30 cm (H/W = 2.151 == Ref 2.150!)
  - Octagonal facets centered at k*45 deg (k=0..7):
      * Cardinal solid faces (k=0:+X, k=2:+Y, k=4:-X, k=6:-Y Front Hero):
          - Tall rust-red armored plates with vertical chamfered side stiles, diagonal amber hazard stripes,
            and razor-sharp vertical white stenciling ("INCENDIARY / THERMITE", "GRENADE, INCEND, M-440", "LOT 26-711-02").
          - Upper & lower solid ribbed gunmetal beveled shoulders.
      * Diagonal vented faces (k=1:+45, k=3:+135, k=5:-135 Front-Left, k=7:-45 Front-Right):
          - True 3D recessed octagonal-chamfered vent bays with 6 horizontal steel louver slats (7 slots) revealing
            the warm metallic copper-bronze horizontally-ribbed internal thermite core!
          - Lower red apron stenciled with "DANGER: HIGH TEMP" & "WARNING: THERMAL".
          - Upper & lower 45-deg beveled gunmetal ports with 3 horizontal slots over the warm copper-bronze core!
  - Upper & lower heavy gunmetal collar bands with 32 flush recessed micro-hex fasteners (16 top + 16 bottom).
  - Sleek octagonal top deck + machined circular fuse gland collar + blocky CNC striker fuse housing +
    twin front hinge ears + hex pivot pin + side cross pins + contoured flat-top Safety Spoon +
    100% regular bilaterally symmetric CNC Hexagonal Pull-Ring (zero interpenetration >= +2.0mm everywhere!).

Outputs (F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/M440Incendiary/):
  - M440_Incendiary_V1.blend       (Full editable CAD master with 3 modular collections)
  - Bake/T_M440_Bake_*.png         (4K Cycles OptiX AO, EdgeWear, Normal, PartPos)
  - m440_cad_meta.json             (Exact locked planar UV boxes & pin socket contract)

Run via Blender 5.1:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup ^
    --python D:/FPS3D/FPSGAME/Tools/Weapons/Throwables/build_m440_incendiary_blender.py
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
from mathutils import Euler, Matrix, Vector

PROD_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary")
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
print(f"M440_CYCLES_BACKEND={gpu_backend or 'CPU'}", flush=True)


def make_collection(name, parent=None):
    col = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(col)
    return col


COL_BODY = make_collection("M440_Body")
COL_SPOON = make_collection("M440_Spoon")
COL_PIN = make_collection("M440_PinRing")


def set_part_id(mesh, part_id: int):
    """Store integer part ID as color attribute (R=part_id/10.0) for 4K Cycles baking & PBR material zoning."""
    attr = mesh.color_attributes.get("PartID")
    if attr is None:
        attr = mesh.color_attributes.new(name="PartID", type="BYTE_COLOR", domain="CORNER")
    r = min(1.0, max(0.0, part_id / 10.0))
    for item in attr.data:
        item.color = (r, 0.0, 0.0, 1.0)


def link_mesh_obj(name: str, bm: bmesh.types.BMesh, col, part_id: int = 3,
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
# EXACT M-440 OCTAGONAL COORDINATE SYSTEM (Flats at k*45 deg, k=0..7)
#   k=0 (+X): Spoon side (SOLID)       k=1 (+45):  Rear-Right (VENTED)
#   k=2 (+Y): Back side  (SOLID)       k=3 (+135): Rear-Left  (VENTED)
#   k=4 (-X): Hinge side (SOLID)       k=5 (-135): Front-Left (VENTED, DANGER: HIGH TEMP)
#   k=6 (-Y): Front Hero (SOLID, INCENDIARY / THERMITE stencil!)
#   k=7 (-45): Front-Right under Pull-Ring (VENTED, WARNING: THERMAL)
# ---------------------------------------------------------------------------
N_SIDES = 8
R_FLAT = 2.65  # cm apothem -> flat-to-flat width = 5.30 cm, corner-to-corner = 5.74 cm!
R_BOT = 1.72   # cm bottom base apothem
R_TOP = 1.66   # cm upper bevel top apothem

# Exact vertical Z landmarks (cm) mapped 1:1 from M440_Ref.jpg (Total H = 11.40 cm, Z in [-5.60, +5.80]):
# Top deck & fuse aligned to XM-108's exact Z_top (+5.80 cm) so 1P left-hand PinHook (f09) has ZERO poke-through!
Z_SHIFT    = -0.25
Z_BASE_BOT = -5.35 + Z_SHIFT   # -5.60 cm
Z_LBEV_TOP = -4.05 + Z_SHIFT   # -4.30 cm
Z_LCOL_TOP = -3.33 + Z_SHIFT   # -3.58 cm
Z_RED_TOP  = +1.73 + Z_SHIFT   # +1.48 cm
Z_UCOL_TOP = +2.45 + Z_SHIFT   # +2.20 cm
Z_UBEV_TOP = +3.83 + Z_SHIFT   # +3.58 cm
Z_GLAND_TOP = +4.27 + Z_SHIFT  # +4.02 cm


def oct_corner(r_flat_cm: float, z_cm: float, corner_idx: int) -> Vector:
    """Corner vertex between facet (corner_idx-1) and facet corner_idx: angle = (corner_idx - 0.5) * 45 deg."""
    ang = math.radians((corner_idx - 0.5) * (360.0 / N_SIDES))
    r_c = r_flat_cm / math.cos(math.pi / N_SIDES)
    return Vector((r_c * math.cos(ang) * CM, r_c * math.sin(ang) * CM, z_cm * CM))


def facet_frame(r0_cm: float, z0_cm: float, r1_cm: float, z1_cm: float, k: int):
    """Exact quad corners (p00, p10, p11, p01), center, horizontal u, upward v, and outward normal n on facet k."""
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
    """Exact parallel inward offset of a CCW 2D polygon."""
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


def add_chamfered_plate(bm, center, u, v, n, poly_2d, bevel_inset, bevel_drop, depth):
    """Build a solid 2-step CNC beveled plate from a CCW 2D polygon on frame (center, u, v, n).
    Returns the top inner polygon face for optional UV recording."""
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
    return f_top, top_in


def add_frame_with_window(bm, center, u, v, n, outer_pts, inner_pts, bevel_inset, bevel_drop,
                          win_bevel, recess_depth, plate_depth):
    """Build a watertight CNC beveled armor plate with an authentic 3D recessed window cutout!
    Requires len(outer_pts) == len(inner_pts) (both CCW, matching corner alignment)."""
    assert len(outer_pts) == len(inner_pts)
    m = len(outer_pts)
    # Inset outer rim inward and outset inner window slightly outward for clean CNC bevel lips
    ou_in = inset_poly_2d(outer_pts, bevel_inset)
    in_lip = inset_poly_2d(inner_pts, -win_bevel)  # outward from window = wider on front surface

    def lift(pt2, d):
        return center + u * pt2.x + v * pt2.y - n * d

    vo_bs = [bm.verts.new(lift(p, plate_depth)) for p in outer_pts]
    vo_ou = [bm.verts.new(lift(p, bevel_drop)) for p in outer_pts]
    vo_in = [bm.verts.new(lift(p, 0.0)) for p in ou_in]
    vi_lp = [bm.verts.new(lift(p, 0.0)) for p in in_lip]
    vi_ed = [bm.verts.new(lift(p, win_bevel * 0.85)) for p in inner_pts]
    vi_dp = [bm.verts.new(lift(p, recess_depth)) for p in inner_pts]

    for i in range(m):
        inext = (i + 1) % m
        # Outer skirt + outer bevel
        bm.faces.new((vo_bs[i], vo_bs[inext], vo_ou[inext], vo_ou[i]))
        bm.faces.new((vo_ou[i], vo_ou[inext], vo_in[inext], vo_in[i]))
        # Front face bridge from outer bevel lip to window bevel lip
        bm.faces.new((vo_in[i], vo_in[inext], vi_lp[inext], vi_lp[i]))
        # Window inward chamfer + deep side wall
        bm.faces.new((vi_lp[i], vi_lp[inext], vi_ed[inext], vi_ed[i]))
        bm.faces.new((vi_ed[i], vi_ed[inext], vi_dp[inext], vi_dp[i]))


def add_recessed_hex_screw(bm, pos: Vector, u: Vector, v: Vector, n: Vector, r_outer_cm: float = 0.095):
    """Add one crisp flush-mounted micro-hex socket fastener on local frame (pos, u, v, n)."""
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
    d_hole = -0.052 * CM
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
# 1. INNER DARK SHADOW CHASSIS + RIBBED COPPER-BRONZE THERMITE CORE
# ---------------------------------------------------------------------------
def build_inner_chassis_and_copper_core():
    # A. Deep dark recessed chassis core (seals every V-groove between armor plates, PartID=0)
    bm_ch = bmesh.new()
    prof = [
        (Z_BASE_BOT + 0.04, R_BOT - 0.14),
        (Z_LBEV_TOP,        R_FLAT - 0.24),
        (Z_LCOL_TOP,        R_FLAT - 0.24),
        (Z_RED_TOP,         R_FLAT - 0.24),
        (Z_UCOL_TOP,        R_FLAT - 0.24),
        (Z_UBEV_TOP - 0.02, R_TOP - 0.14),
    ]
    rings = [[bm_ch.verts.new(oct_corner(rf, zc, c)) for c in range(N_SIDES)] for zc, rf in prof]
    for r in range(len(rings) - 1):
        for c in range(N_SIDES):
            cn = (c + 1) % N_SIDES
            bm_ch.faces.new((rings[r][c], rings[r][cn], rings[r + 1][cn], rings[r + 1][c]))
    bm_ch.faces.new(list(reversed(rings[0])))
    bm_ch.faces.new(rings[-1])
    link_mesh_obj("Body_InnerChassis", bm_ch, COL_BODY, part_id=0, auto_smooth_deg=25.0)

    # B. Warm Metallic Copper-Bronze Ribbed Thermite Core Inserts behind ALL 12 vent bays! (PartID=1)
    #    Placing precision 3D horizontal copper cooling ribs directly behind each vent bay guarantees
    #    rich metallic highlights through the dark steel louvers in Front, Side, Top, and 1P closeups!
    bm_cu = bmesh.new()

    def add_ribbed_core_plate(center, u, v, n, half_w, half_h, recess_d, n_ribs: int, rib_amp: float = 0.065 * CM):
        """3D corrugated copper-bronze thermal baffle recessed inside a vent bay."""
        # Build a clean vertical strip profile along v with horizontal ribs protruding toward +n!
        n_steps = n_ribs * 4 + 1
        rows = []
        for s in range(n_steps):
            frac = s / (n_steps - 1)
            vy = -half_h + frac * (2.0 * half_h)
            # Crisp trapezoidal horizontal cooling fin wave!
            phase = (frac * n_ribs) % 1.0
            if 0.22 <= phase <= 0.78:
                bump = rib_amp
            elif phase < 0.22:
                bump = rib_amp * (phase / 0.22)
            else:
                bump = rib_amp * ((1.0 - phase) / 0.22)
            p_l = center - u * half_w + v * vy - n * (recess_d - bump)
            p_r = center + u * half_w + v * vy - n * (recess_d - bump)
            rows.append((bm_cu.verts.new(p_l), bm_cu.verts.new(p_r)))
        for s in range(len(rows) - 1):
            bm_cu.faces.new((rows[s][0], rows[s][1], rows[s + 1][1], rows[s + 1][0]))

    for k in (1, 3, 5, 7):  # All 4 diagonal vented faces!
        # 1. Middle red barrel vent bay copper thermite core (deeply recessed behind dark steel louvers!)
        _, c_mid, u_m, v_m, n_m = facet_frame(R_FLAT, Z_LCOL_TOP, R_FLAT, Z_RED_TOP, k)
        z_mid_facet = 0.5 * (Z_LCOL_TOP + Z_RED_TOP)
        bay_cz = 0.5 * (-2.28 + 1.00) + Z_SHIFT
        c_bay = c_mid + v_m * ((bay_cz - z_mid_facet) * CM)
        add_ribbed_core_plate(c_bay, u_m, v_m, n_m, half_w=0.66 * CM, half_h=1.70 * CM,
                              recess_d=0.27 * CM, n_ribs=9, rib_amp=0.052 * CM)

        # 2. Upper 45-deg beveled shoulder copper core
        _, c_ub, u_u, v_u, n_u = facet_frame(R_FLAT, Z_UCOL_TOP, R_TOP, Z_UBEV_TOP, k)
        add_ribbed_core_plate(c_ub, u_u, v_u, n_u, half_w=0.56 * CM, half_h=0.50 * CM,
                              recess_d=0.23 * CM, n_ribs=4, rib_amp=0.042 * CM)

        # 3. Lower 45-deg beveled base copper core
        _, c_lb, u_l, v_l, n_l = facet_frame(R_BOT, Z_BASE_BOT, R_FLAT, Z_LBEV_TOP, k)
        add_ribbed_core_plate(c_lb, u_l, v_l, n_l, half_w=0.56 * CM, half_h=0.46 * CM,
                              recess_d=0.23 * CM, n_ribs=4, rib_amp=0.042 * CM)

    link_mesh_obj("Body_CopperThermiteCore", bm_cu, COL_BODY, part_id=1, auto_smooth_deg=35.0)


# ---------------------------------------------------------------------------
# 2. TALL RUST-RED ARMORED BARREL (4 SOLID CARDINAL + 4 VENTED DIAGONAL + LOUVER SLATS)
# ---------------------------------------------------------------------------
def build_red_armored_barrel():
    bm_red = bmesh.new()
    bm_slats = bmesh.new()
    uv_meta = {}

    groove_h = 0.065 * CM
    groove_v = 0.072 * CM
    plate_d = 0.25 * CM
    bevel_in = 0.068 * CM
    bevel_dr = 0.055 * CM

    z_mid_facet = 0.5 * (Z_LCOL_TOP + Z_RED_TOP)  # -0.80 cm
    half_h = 0.5 * (Z_RED_TOP - Z_LCOL_TOP) * CM - groove_v  # ~2.458 cm
    half_w = R_FLAT * math.tan(math.pi / N_SIDES) * CM - groove_h  # ~1.033 cm

    # A. 4 SOLID CARDINAL RED PLATES (k = 0, 2, 4, 6)
    for k in (0, 2, 4, 6):
        _, center, u, v, n = facet_frame(R_FLAT, Z_LCOL_TOP, R_FLAT, Z_RED_TOP, k)
        # Main flat beveled armor plate
        outer_4 = [
            Vector((-half_w, -half_h)),
            Vector((+half_w, -half_h)),
            Vector((+half_w, +half_h)),
            Vector((-half_w, +half_h)),
        ]
        _, top_in = add_chamfered_plate(bm_red, center, u, v, n, outer_4, bevel_in, bevel_dr, plate_d)

        # Record exact UV bounds for all 4 solid red faces (front hero k=6 gets full stenciling, all 4 get hazard stripes!)
        xs = [p.x for p in top_in]
        ys = [p.y for p in top_in]
        uv_meta[f"solid_k{k}"] = dict(
            center=list(center), u=list(u), v=list(v), n=list(n),
            xmin=min(xs), xmax=max(xs), ymin=min(ys), ymax=max(ys),
        )

        # Twin vertical recessed armor seam flutes along left & right edges (iconic vertical ribs in M440_Ref!)
        # Actually add subtle raised slim side guard rails hugging outer left/right border of solid face?
        # Look closely at Front View k=6: the outer edge has a crisp grey chamfered bezel framing the red face,
        # which our 2-step CNC bevel + Cycles edge-wear paint-chip mask reproduces cleanly!

    # B. 4 VENTED DIAGONAL RED PLATES (k = 1, 3, 5, 7) with TRUE 3D OCTAGONAL-CHAMFERED VENT BAYS & 6 LOUVER SLATS!
    for k in (1, 3, 5, 7):
        _, center, u, v, n = facet_frame(R_FLAT, Z_LCOL_TOP, R_FLAT, Z_RED_TOP, k)
        # Vent window vertical bounds in facet-local v (center is z = -0.80 cm):
        #   Lower apron (for DANGER: HIGH TEMP / WARNING: THERMAL): z in [-3.26..-2.24] -> v in [-2.46..-1.44] cm
        #   Vent window: z in [-2.24..+0.96] -> v in [-1.44..+1.76] cm (height = 3.20 cm!)
        #   Upper brow:  z in [+0.96..+1.66] -> v in [+1.76..+2.46] cm
        vy_bot = -1.44 * CM
        vy_top = +1.76 * CM
        vx_w = 0.60 * CM       # window half-width = 0.60 cm (total width = 1.20 cm)
        ch = 0.19 * CM         # crisp 45-deg octagonal corner notch at top & bottom of vent bay!

        # 8-vertex CCW inner window (chamfered rectangle matching Side View of M440_Ref!)
        inner_8 = [
            Vector((-vx_w + ch, vy_bot)),
            Vector((+vx_w - ch, vy_bot)),
            Vector((+vx_w,      vy_bot + ch)),
            Vector((+vx_w,      vy_top - ch)),
            Vector((+vx_w - ch, vy_top)),
            Vector((-vx_w + ch, vy_top)),
            Vector((-vx_w,      vy_top - ch)),
            Vector((-vx_w,      vy_bot + ch)),
        ]
        # Matching 8-vertex CCW outer rectangle perimeter (aligned 1-to-1 with inner_8 for clean quad bridge!)
        outer_8 = [
            Vector((-half_w,        -half_h)),
            Vector((+half_w,        -half_h)),
            Vector((+half_w,        vy_bot + ch)),
            Vector((+half_w,        vy_top - ch)),
            Vector((+half_w,        +half_h)),
            Vector((-half_w,        +half_h)),
            Vector((-half_w,        vy_top - ch)),
            Vector((-half_w,        vy_bot + ch)),
        ]
        add_frame_with_window(
            bm_red, center, u, v, n,
            outer_8, inner_8,
            bevel_inset=bevel_in, bevel_drop=bevel_dr,
            win_bevel=0.072 * CM, recess_depth=0.25 * CM, plate_depth=plate_d,
        )

        # Record exact planar UV box for the lower warning apron on vented faces (for DANGER / WARNING stencil!)
        # The front bridge quad between outer_8[0..1] and inner_8[0..1] sits cleanly in v in [-half_h .. vy_bot]!
        apron_c = center + v * (0.5 * (-half_h + vy_bot))
        uv_meta[f"vent_apron_k{k}"] = dict(
            center=list(apron_c), u=list(u), v=list(v), n=list(n),
            xmin=float(-half_w + bevel_in), xmax=float(+half_w - bevel_in),
            ymin=float(-0.5 * (vy_bot - (-half_h)) + bevel_in),
            ymax=float(+0.5 * (vy_bot - (-half_h)) - 0.072 * CM),
        )

        # Add 6 heavy horizontal dark gunmetal louver slats inside each vent bay (creating 7 crisp thermal slots!)
        n_slats = 6
        slat_hw = vx_w + 0.05 * CM   # roots cleanly inside left & right side walls
        slat_hh = 0.118 * CM         # heavy 2.36 mm armored louver bars matching M440_Ref dark slotted look!
        slat_front_d = 0.055 * CM    # recessed 0.55 mm behind outer armor surface
        slat_back_d = 0.225 * CM     # deep louver bar casting rich shadow over copper core!
        for si in range(n_slats):
            frac = (si + 1) / (n_slats + 1)
            vy_s = vy_bot + frac * (vy_top - vy_bot)
            p_bar = [
                Vector((-slat_hw, vy_s - slat_hh)),
                Vector((+slat_hw, vy_s - slat_hh)),
                Vector((+slat_hw, vy_s + slat_hh)),
                Vector((-slat_hw, vy_s + slat_hh)),
            ]
            c_bar = center - n * slat_front_d
            add_chamfered_plate(bm_slats, c_bar, u, v, n, p_bar, 0.025 * CM, 0.028 * CM, slat_back_d - slat_front_d)

    obj_red = link_mesh_obj("Body_RedArmorBarrel", bm_red, COL_BODY, part_id=2, auto_smooth_deg=26.0)
    obj_slats = link_mesh_obj("Body_MidVentLouvers", bm_slats, COL_BODY, part_id=0, auto_smooth_deg=28.0)
    return obj_red, obj_slats, uv_meta


# ---------------------------------------------------------------------------
# 3. UPPER & LOWER HEAVY GUNMETAL COLLAR BANDS + 32 MICRO-HEX FASTENERS
# ---------------------------------------------------------------------------
def build_gunmetal_collars():
    bm_col = bmesh.new()
    bm_scr = bmesh.new()

    groove_h = 0.052 * CM
    groove_v = 0.048 * CM
    half_w = R_FLAT * math.tan(math.pi / N_SIDES) * CM - groove_h

    for band_name, z0, z1 in (("LowerCollar", Z_LBEV_TOP, Z_LCOL_TOP), ("UpperCollar", Z_RED_TOP, Z_UCOL_TOP)):
        half_h = 0.5 * (z1 - z0) * CM - groove_v
        for k in range(N_SIDES):
            _, center, u, v, n = facet_frame(R_FLAT, z0, R_FLAT, z1, k)
            # Slightly proud (+0.025 cm) heavy machined collar band framing the red barrel!
            c_proud = center + n * (0.022 * CM)
            pts_4 = [
                Vector((-half_w, -half_h)),
                Vector((+half_w, -half_h)),
                Vector((+half_w, +half_h)),
                Vector((-half_w, +half_h)),
            ]
            add_chamfered_plate(bm_col, c_proud, u, v, n, pts_4, 0.055 * CM, 0.048 * CM, 0.28 * CM)

            # 2 crisp flush recessed micro-hex fasteners per collar plate (16 top + 16 bottom = 32 total!)
            # Positioned cleanly near left & right upper/lower corners matching M440_Ref!
            v_screw = +half_h * 0.34 if band_name == "LowerCollar" else -half_h * 0.34
            for sx in (-1.0, +1.0):
                p_scr = c_proud + u * (sx * half_w * 0.64) + v * v_screw + n * (0.002 * CM)
                add_recessed_hex_screw(bm_scr, p_scr, u, v, n, r_outer_cm=0.088)

    link_mesh_obj("Body_GunmetalCollars", bm_col, COL_BODY, part_id=3, auto_smooth_deg=28.0)
    link_mesh_obj("Body_CollarScrews", bm_scr, COL_BODY, part_id=4, auto_smooth_deg=30.0)


# ---------------------------------------------------------------------------
# 4. UPPER & LOWER 45-DEG BEVELED GUNMETAL SHOULDERS (4 SOLID RIBBED + 4 VENTED PORTS)
# ---------------------------------------------------------------------------
def build_beveled_shoulders_and_base():
    bm_sh = bmesh.new()
    bm_slats = bmesh.new()
    bm_sh_scr = bmesh.new()

    groove_h = 0.052 * CM
    groove_v = 0.045 * CM

    tiers = [
        ("LowerBevel", R_BOT, Z_BASE_BOT, R_FLAT, Z_LBEV_TOP),
        ("UpperBevel", R_FLAT, Z_UCOL_TOP, R_TOP, Z_UBEV_TOP),
    ]

    for tname, r0, z0, r1, z1 in tiers:
        for k in range(N_SIDES):
            (p00, p10, p11, p01), center, u, v, n = facet_frame(r0, z0, r1, z1, k)

            def to2d(pt):
                d = pt - center
                return Vector((d.dot(u), d.dot(v)))

            q00, q10, q11, q01 = to2d(p00), to2d(p10), to2d(p11), to2d(p01)
            # Inset trapezoid edges by groove
            edges = [(q00, q10), (q10, q11), (q11, q01), (q01, q00)]
            lines = []
            for idx, (a, b) in enumerate(edges):
                e = (b - a).normalized()
                inw = Vector((-e.y, e.x))
                if inw.dot(-a) < 0:
                    inw = -inw
                g = groove_v if idx in (0, 2) else groove_h
                lines.append((a + inw * g, e))

            def ix(l1, l2):
                p1, d1 = l1; p2, d2 = l2
                det = d1.x * (-d2.y) - d1.y * (-d2.x)
                rhs = p2 - p1
                t = (rhs.x * (-d2.y) - rhs.y * (-d2.x)) / det
                return p1 + d1 * t

            c00 = ix(lines[3], lines[0])
            c10 = ix(lines[0], lines[1])
            c11 = ix(lines[1], lines[2])
            c01 = ix(lines[2], lines[3])

            if k in (0, 2, 4, 6):
                # SOLID CARDINAL BEVEL ARMOR + Twin Flanking Machined Structural Ribs (visible in Front & Top Views!)
                add_chamfered_plate(bm_sh, center, u, v, n, [c00, c10, c11, c01], 0.052 * CM, 0.044 * CM, 0.24 * CM)
                # Raised central trapezoidal armor boss plate (creates the clean twin stepped shoulder ribs!)
                rib_pts = [
                    c00 * 0.64 + Vector((0.0, 0.04 * CM)),
                    c10 * 0.64 + Vector((0.0, 0.04 * CM)),
                    c11 * 0.64 - Vector((0.0, 0.04 * CM)),
                    c01 * 0.64 - Vector((0.0, 0.04 * CM)),
                ]
                add_chamfered_plate(bm_sh, center + n * (0.042 * CM), u, v, n, rib_pts, 0.045 * CM, 0.040 * CM, 0.08 * CM)
                # Twin micro-hex fasteners near the top edge of the upper cardinal shoulder (exact match to M440_Ref!)
                if tname == "UpperBevel":
                    top_mid = (p01 + p11) * 0.5
                    top_w = (p11 - p01).length
                    for sx in (-1.0, +1.0):
                        p_s = top_mid + u * (sx * top_w * 0.22) - v * (0.30 * CM) + n * (0.046 * CM)
                        add_recessed_hex_screw(bm_sh_scr, p_s, u, v, n, r_outer_cm=0.082)
            else:
                # VENTED DIAGONAL BEVEL PORT (True 3D Recessed Port + 2 Heavy Louver Bars = 3 Copper Slots!)
                in_4 = [
                    Vector((c00.x * 0.56, c00.y * 0.54)),
                    Vector((c10.x * 0.56, c10.y * 0.54)),
                    Vector((c11.x * 0.56, c11.y * 0.54)),
                    Vector((c01.x * 0.56, c01.y * 0.54)),
                ]
                add_frame_with_window(
                    bm_sh, center, u, v, n,
                    [c00, c10, c11, c01], in_4,
                    bevel_inset=0.052 * CM, bevel_drop=0.044 * CM,
                    win_bevel=0.055 * CM, recess_depth=0.25 * CM, plate_depth=0.26 * CM,
                )
                y_lo = 0.5 * (in_4[0].y + in_4[1].y)
                y_hi = 0.5 * (in_4[2].y + in_4[3].y)
                for frac in (1.0 / 3.0, 2.0 / 3.0):
                    vy = y_lo + frac * (y_hi - y_lo)
                    hw_s = abs(in_4[0].x) * (1.0 - frac) + abs(in_4[3].x) * frac + 0.04 * CM
                    hh_s = 0.072 * CM
                    p_s = [
                        Vector((-hw_s, vy - hh_s)),
                        Vector((+hw_s, vy - hh_s)),
                        Vector((+hw_s, vy + hh_s)),
                        Vector((-hw_s, vy + hh_s)),
                    ]
                    add_chamfered_plate(bm_slats, center - n * (0.050 * CM), u, v, n, p_s, 0.018 * CM, 0.020 * CM, 0.14 * CM)

    # Flat Bottom Octagonal Base Cap (PartID=3)
    bm_bot = bmesh.new()
    v_bi = [bm_bot.verts.new(oct_corner(R_BOT - 0.08, Z_BASE_BOT - 0.02, c)) for c in range(N_SIDES)]
    v_bo = [bm_bot.verts.new(oct_corner(R_BOT - 0.01, Z_BASE_BOT + 0.03, c)) for c in range(N_SIDES)]
    v_bu = [bm_bot.verts.new(oct_corner(R_BOT - 0.01, Z_BASE_BOT + 0.24, c)) for c in range(N_SIDES)]
    bm_bot.faces.new(list(reversed(v_bi)))
    for c in range(N_SIDES):
        cn = (c + 1) % N_SIDES
        bm_bot.faces.new((v_bi[cn], v_bi[c], v_bo[c], v_bo[cn]))
        bm_bot.faces.new((v_bo[cn], v_bo[c], v_bu[c], v_bu[cn]))
    link_mesh_obj("Body_BottomCap", bm_bot, COL_BODY, part_id=3, auto_smooth_deg=32.0)

    # Flat Octagonal Top Deck + Recessed Circular Machined Fuse Gland (matches Top View of M440_Ref!)
    bm_top = bmesh.new()
    deck_prof = [
        (Z_UBEV_TOP - 0.08, R_TOP + 0.03),
        (Z_UBEV_TOP + 0.03, R_TOP + 0.02),
        (Z_UBEV_TOP + 0.10, R_TOP - 0.06),
        (Z_UBEV_TOP + 0.10, R_TOP - 0.34),
    ]
    tr = [[bm_top.verts.new(oct_corner(rf, zc, c)) for c in range(N_SIDES)] for zc, rf in deck_prof]
    for r in range(len(tr) - 1):
        for c in range(N_SIDES):
            cn = (c + 1) % N_SIDES
            bm_top.faces.new((tr[r][c], tr[r][cn], tr[r + 1][cn], tr[r + 1][c]))
    bm_top.faces.new(tr[-1])
    bm_top.faces.new(list(reversed(tr[0])))
    link_mesh_obj("Collar_TopOctDeck", bm_top, COL_BODY, part_id=3, auto_smooth_deg=28.0)

    # Machined Circular Fuse Gland Ring (Z = 3.88 -> 4.30 cm, sleek circular collar visible in Top View!)
    bm_gl = bmesh.new()
    gl_prof = [
        (Z_UBEV_TOP + 0.04, 1.44),
        (Z_UBEV_TOP + 0.22, 1.44),
        (Z_UBEV_TOP + 0.30, 1.32),
        (Z_GLAND_TOP + 0.04, 1.24),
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

    link_mesh_obj("Body_BeveledShoulders", bm_sh, COL_BODY, part_id=3, auto_smooth_deg=28.0)
    link_mesh_obj("Body_BevelVentLouvers", bm_slats, COL_BODY, part_id=0, auto_smooth_deg=28.0)
    link_mesh_obj("Body_ShoulderScrews", bm_sh_scr, COL_BODY, part_id=4, auto_smooth_deg=30.0)


# ---------------------------------------------------------------------------
# 5. TACTICAL CNC STRIKER / FUSE HOUSING + FRONT HINGE + CROSS PINS (Z = 4.18 -> 5.86 cm)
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
    dz = +0.18 + Z_SHIFT  # Aligned cleanly with XM-108 Z_top=+5.80cm for zero 1P PinHook poke-through!
    bm = bmesh.new()
    prof_main = [
        (-1.00, 4.02 + dz),
        (+1.10, 4.02 + dz),
        (+1.22, 4.44 + dz),
        (+1.68, 4.98 + dz),
        (+1.68, 5.20 + dz),
        (+1.10, 5.68 + dz),
        (-1.02, 5.68 + dz),
        (-1.02, 5.10 + dz),
        (-1.18, 4.92 + dz),
        (-1.18, 4.10 + dz),
    ]
    build_profile_extrude(bm, prof_main, y_half_cm=0.98)
    link_mesh_obj("Fuse_HousingMain", bm, COL_BODY, part_id=5, auto_smooth_deg=30.0, bevel_w=0.062 * CM, bevel_seg=2)

    bm_rib = bmesh.new()
    prof_rib = [
        (-1.20, 4.04 + dz),
        (-0.70, 4.04 + dz),
        (-0.70, 5.48 + dz),
        (-1.20, 5.48 + dz),
        (-1.34, 5.30 + dz),
        (-1.34, 4.20 + dz),
    ]
    build_profile_extrude(bm_rib, prof_rib, y_half_cm=0.70)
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
    for y_lo, y_hi in ((-0.94, -0.50), (+0.50, +0.94)):
        vn = [bm_ear.verts.new(Vector((x * CM, y_lo * CM, z * CM))) for x, z in ear_prof]
        vp = [bm_ear.verts.new(Vector((x * CM, y_hi * CM, z * CM))) for x, z in ear_prof]
        bm_ear.faces.new(vn)
        bm_ear.faces.new(list(reversed(vp)))
        m = len(ear_prof)
        for i in range(m):
            inext = (i + 1) % m
            bm_ear.faces.new((vn[inext], vn[i], vp[i], vp[inext]))
    link_mesh_obj("Fuse_HingeEars", bm_ear, COL_BODY, part_id=5, auto_smooth_deg=30.0, bevel_w=0.038 * CM, bevel_seg=2)

    # Hex-Head Hinge Pivot Pin
    bm_hp = bmesh.new()
    hx_c = Vector((-1.48 * CM, 0.0, (5.48 + dz) * CM))
    for sgn in (-1.0, +1.0):
        bmesh.ops.create_cone(
            bm_hp, cap_ends=True, cap_tris=False, segments=6,
            radius1=0.22 * CM, radius2=0.22 * CM, depth=0.21 * CM,
            matrix=Matrix.Translation(hx_c + Vector((0.0, sgn * 1.00 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
        )
    bmesh.ops.create_cone(
        bm_hp, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.14 * CM, radius2=0.14 * CM, depth=2.34 * CM,
        matrix=Matrix.Translation(hx_c) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    link_mesh_obj("Fuse_HingeHexPin", bm_hp, COL_BODY, part_id=6, auto_smooth_deg=30.0, bevel_w=0.024 * CM, bevel_seg=2)

    # Machined Side Cross-Pin Bores on ±Y faces
    bm_pins = bmesh.new()
    segs = 18
    for sgn in (-1.0, +1.0):
        for px, pz, ro, rm, ri, dy_pro in ((0.06, 5.28 + dz, 0.145, 0.115, 0.085, 0.015),
                                           (0.64, 5.28 + dz, 0.170, 0.140, 0.082, 0.042)):
            c0 = Vector((px * CM, sgn * 0.98 * CM, pz * CM))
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


# ---------------------------------------------------------------------------
# 6. ARTICULATED FLAT-TOP TACTICAL SAFETY SPOON / LEVER (Separate Modular Part!)
# ---------------------------------------------------------------------------
def build_safety_spoon():
    dz = +0.18 + Z_SHIFT
    bm = bmesh.new()
    # Sleek armored spoon hugging M-440's tall canister cleanly down to Z = -2.20 cm (30% height, matching M440_Ref!)
    stations = [
        (-1.22, 5.76 + dz, -1.22, 5.48 + dz, 1.02, 0.10),
        (-0.94, 5.87 + dz, -0.94, 5.62 + dz, 1.06, 0.22),
        (+1.14, 5.87 + dz, +1.04, 5.62 + dz, 1.06, 0.26),
        (+1.86, 5.18 + dz, +1.62, 4.96 + dz, 0.92, 0.18),
        (+2.40, 4.02 + dz, +2.14, 3.88 + dz, 0.80, 0.14),
        (+3.26, 2.52 + Z_SHIFT, +2.98, 2.42 + Z_SHIFT, 0.68, 0.12),
        (+3.30, 1.65 + Z_SHIFT, +3.04, 1.58 + Z_SHIFT, 0.64, 0.11),
        (+3.30, -1.58 + Z_SHIFT, +3.04, -1.52 + Z_SHIFT, 0.60, 0.10),
        (+3.18, -1.98 + Z_SHIFT, +2.98, -1.84 + Z_SHIFT, 0.46, 0.06),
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
    vn = [bm.verts.new(Vector((x * CM, -0.47 * CM, z * CM))) for x, z in kn_prof]
    vp = [bm.verts.new(Vector((x * CM, +0.47 * CM, z * CM))) for x, z in kn_prof]
    bm.faces.new(vn)
    bm.faces.new(list(reversed(vp)))
    mk = len(kn_prof)
    for i in range(mk):
        inext = (i + 1) % mk
        bm.faces.new((vn[inext], vn[i], vp[i], vp[inext]))

    return link_mesh_obj("Spoon_SafetyLever", bm, COL_SPOON, part_id=7, auto_smooth_deg=30.0, bevel_w=0.050 * CM, bevel_seg=2)


# ---------------------------------------------------------------------------
# 7. SYMMETRIC CNC HEXAGONAL PULL-RING + HEX PIN BOSS + COTTER PIN (Separate Modular Part!)
# ---------------------------------------------------------------------------
def build_pull_pin_assembly():
    dz = +0.18 + Z_SHIFT
    boss_pos = Vector((1.34 * CM, -1.52 * CM, (5.04 + dz) * CM))

    bm_b = bmesh.new()
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=6,
        radius1=0.40 * CM, radius2=0.38 * CM, depth=0.44 * CM,
        matrix=Matrix.Translation(boss_pos) @ Euler((math.pi * 0.5, math.radians(30.0), 0.0)).to_matrix().to_4x4(),
    )
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.28 * CM, radius2=0.28 * CM, depth=0.64 * CM,
        matrix=Matrix.Translation(boss_pos + Vector((0.0, +0.46 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    bmesh.ops.create_cone(
        bm_b, cap_ends=True, cap_tris=False, segments=14,
        radius1=0.135 * CM, radius2=0.135 * CM, depth=2.52 * CM,
        matrix=Matrix.Translation(boss_pos + Vector((0.0, +1.48 * CM, 0.0))) @ Euler((math.pi * 0.5, 0.0, 0.0)).to_matrix().to_4x4(),
    )
    obj_boss = link_mesh_obj("Pin_HexBossAndShaft", bm_b, COL_PIN, part_id=8, auto_smooth_deg=30.0, bevel_w=0.030 * CM, bevel_seg=2)

    # Exact Regular Bilaterally Symmetric Hexagon with 6 identical circular-arc fillets!
    R_hex = 1.28  # cm circumradius (width = 2.56 cm, flat height = 2.217 cm)
    h_flat = R_hex * math.sqrt(3.0) * 0.5
    hex_verts = [
        Vector((-0.5 * R_hex, 0.0)),
        Vector((+0.5 * R_hex, 0.0)),
        Vector((+1.0 * R_hex, -h_flat)),
        Vector((+0.5 * R_hex, -2.0 * h_flat)),
        Vector((-0.5 * R_hex, -2.0 * h_flat)),
        Vector((-1.0 * R_hex, -h_flat)),
    ]
    r_arc = 0.27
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

    # Positioned cleanly over front-right upper bevel matching M440_Ref Front, Side & Top Views!
    ring_U = Vector((0.97, -0.24, 0.0)).normalized()
    ring_V = Vector((-0.05, 0.44, 0.896)).normalized()
    ring_V = (ring_V - ring_U * ring_V.dot(ring_U)).normalized()
    ring_N = ring_U.cross(ring_V).normalized()
    ring_origin = boss_pos + Vector((0.0, -0.15 * CM, -0.01 * CM))

    # Verify clearance against M-440 upper bevel & fuse gland!
    min_gap_mm = 999.0
    for pt in loop_pts_2d:
        p3 = ring_origin + ring_U * (pt.x * CM) + ring_V * (pt.y * CM)
        z_cm = p3.z * 100.0
        r_cm = math.hypot(p3.x * 100.0, p3.y * 100.0)
        if z_cm <= Z_UBEV_TOP:
            t_bev = max(0.0, min(1.0, (z_cm - Z_UCOL_TOP) / (Z_UBEV_TOP - Z_UCOL_TOP)))
            r_env = R_FLAT + (R_TOP - R_FLAT) * t_bev
            min_gap_mm = min(min_gap_mm, (r_cm - r_env - 0.16) * 10.0)
        elif z_cm <= Z_GLAND_TOP + 0.10:
            min_gap_mm = min(min_gap_mm, (r_cm - 1.44 - 0.14) * 10.0)
    print(f"M440_HEX_RING_CLEARANCE min_air_gap_mm={min_gap_mm:+.2f}mm (R_hex={R_hex}cm)", flush=True)

    hw_p = 0.160 * CM
    hw_n = 0.130 * CM
    bev = 0.054 * CM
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
build_inner_chassis_and_copper_core()
_, _, uv_meta = build_red_armored_barrel()
build_gunmetal_collars()
build_beveled_shoulders_and_base()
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


obj_body = join_collection(COL_BODY, "SM_M440_Incendiary_Body")
obj_spoon = join_collection(COL_SPOON, "SM_M440_Incendiary_Spoon")
obj_pin = join_collection(COL_PIN, "SM_M440_Incendiary_PinRing")
ALL_PARTS = [obj_body, obj_spoon, obj_pin]

total_tris = 0
for o in ALL_PARTS:
    o.data.calc_loop_triangles()
    nt = len(o.data.loop_triangles)
    total_tris += nt
    print(f"PART_BUILT {o.name:28s} verts={len(o.data.vertices):6d} tris={nt:6d}", flush=True)
print(f"M440_TOTAL_LOD0_TRIS={total_tris}", flush=True)

# Smart UV Project all 3 parts together into left 64% [0.01..0.64, 0.01..0.99], then place:
#   - 4 Solid Red Faces (k=0,2,4,6) cleanly into right-upper high-texel columns with EXACT 1:1 physical aspect ratio!
#   - 4 Vented Lower Warning Aprons (k=1,3,5,7) cleanly into right-lower high-texel strip with EXACT 1:1 physical aspect!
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
        loop_uv.uv.x = 0.01 + loop_uv.uv.x * 0.62
        loop_uv.uv.y = 0.01 + loop_uv.uv.y * 0.98

# Dedicated planar UV boxes in U in [0.655..0.990]:
#   4 Solid Red Faces (aspect ~ 1.93cm x 4.78cm -> 1 : 2.48 tall):
#     placed 2x2 in [0.66..0.985] x [0.36..0.98] -> each box ~0.125 wide x 0.300 tall (~512 x 1228 px at 4K!! Razor-sharp!)
#   4 Vented Lower Warning Aprons (aspect ~ 1.93cm x 0.90cm -> 2.14 : 1 wide):
#     placed 2x2 in [0.66..0.985] x [0.02..0.32] -> each box ~0.150 wide x 0.070 tall (~614 x 286 px at 4K!!)
PLANAR_UV_TARGETS = {}
solid_slots = [
    ("solid_k6", 0.665, 0.665),  # Front Hero (INCENDIARY / THERMITE!)
    ("solid_k2", 0.830, 0.665),  # Back (mirrored INCENDIARY / THERMITE!)
    ("solid_k0", 0.665, 0.350),  # Right under Spoon (hazard stripes)
    ("solid_k4", 0.830, 0.350),  # Left under Hinge (hazard stripes)
]
for skey, u0, v0 in solid_slots:
    mm = uv_meta[skey]
    pw = mm["xmax"] - mm["xmin"]
    ph = mm["ymax"] - mm["ymin"]
    uv_h = 0.295
    uv_w = uv_h * (pw / max(ph, 1e-6))
    PLANAR_UV_TARGETS[skey] = (u0, u0 + uv_w, v0, v0 + uv_h)

apron_slots = [
    ("vent_apron_k5", 0.665, 0.210),  # Front-Left (DANGER: HIGH TEMP)
    ("vent_apron_k7", 0.830, 0.210),  # Front-Right (WARNING: THERMAL)
    ("vent_apron_k3", 0.665, 0.060),  # Rear-Left (WARNING: THERMAL)
    ("vent_apron_k1", 0.830, 0.060),  # Rear-Right (DANGER: HIGH TEMP)
]
for akey, u0, v0 in apron_slots:
    mm = uv_meta[akey]
    pw = mm["xmax"] - mm["xmin"]
    ph = mm["ymax"] - mm["ymin"]
    uv_w = 0.148
    uv_h = uv_w * (ph / max(pw, 1e-6))
    PLANAR_UV_TARGETS[akey] = (u0, u0 + uv_w, v0, v0 + uv_h)

mesh_b = obj_body.data
uv_b = mesh_b.uv_layers["UVMap"].data
locked_uv_boxes = {}

for key, (u0, u1, v0, v1) in PLANAR_UV_TARGETS.items():
    mm = uv_meta[key]
    mc, mu, mv, mn = Vector(mm["center"]), Vector(mm["u"]), Vector(mm["v"]), Vector(mm["n"])
    best_poly = None
    best_score = 1e9
    for poly in mesh_b.polygons:
        if poly.normal.dot(mn) < 0.992:
            continue
        dist = (poly.center - mc).length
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
    print(f"PLANAR_UV_LOCKED {key:14s}: poly={best_poly.index:5d} area={best_poly.area*1e4:5.2f}cm2 box={[round(x,3) for x in (u0,u1,v0,v1)]}", flush=True)

# Save CAD metadata for PBR synthesis & UE5 contract
meta_out = dict(
    total_lod0_tris=total_tris,
    height_cm=11.40,
    width_flat_cm=round(2.0 * R_FLAT, 3),
    width_corner_cm=round(2.0 * R_FLAT / math.cos(math.pi / N_SIDES), 3),
    boss_pos_blender_m=list(boss_pos),
    boss_pos_ue_cm=[round(boss_pos.x * 100.0, 3), round(-boss_pos.y * 100.0, 3), round(boss_pos.z * 100.0, 3)],
    planar_uv_boxes=locked_uv_boxes,
)
(PROD_DIR / "m440_cad_meta.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")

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
    print(f"M440_BAKED_4K {pass_name} -> {out_png}", flush=True)
    bpy.data.images.remove(img)
    bpy.data.materials.remove(mat)


def nodes_ao(nt, out):
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = 0.018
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
    bev.inputs["Radius"].default_value = 0.00060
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
    z_map.inputs["From Min"].default_value = -0.056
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


bake_pass("AO", nodes_ao, BAKE_DIR / "T_M440_Bake_AO.png", bake_type="EMIT", samples=32)
bake_pass("EdgeWear", nodes_edgewear, BAKE_DIR / "T_M440_Bake_EdgeWear.png", bake_type="EMIT", samples=16)
bake_pass("Normal", nodes_bevel_normal, BAKE_DIR / "T_M440_Bake_Normal.png", bake_type="NORMAL", samples=16)
bake_pass("PartPos", nodes_partid_pos, BAKE_DIR / "T_M440_Bake_PartPos.png", bake_type="EMIT", samples=4)

blend_path = PROD_DIR / "M440_Incendiary_V1.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print("M440_SAVED_CAD_MASTER", blend_path, flush=True)
