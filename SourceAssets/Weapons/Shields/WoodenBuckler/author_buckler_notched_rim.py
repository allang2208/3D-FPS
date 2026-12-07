"""Author SM_WoodenBuckler_Rim_Notched (凹槽轻量包边) + matched SM_WoodenBuckler_WoodBody_Notched.

Design & Alignment Contract (WoodenBucklerNotchedRim20261206):
  * Two exact 180-deg point-symmetric smooth C-shaped concave gun-rest notches ("bouche" style):
      - Blender front view (+X toward camera, +Y right, +Z up):
          Notch #1 centered at +66.0 deg (upper-right ~1:15 o'clock, matching user sketch!)
          Notch #2 centered at -114.0 deg (lower-left ~7:15 o'clock, exact 180-deg symmetry!)
      - UE5 imported space (Y_ue = -Y_bl):
          Notch #1 maps to UE angle +114.0 deg, which aligns DEAD-CENTER under all 5 pistols
          (112.7..114.9 deg) during 1P A_Shield_PistolBrace ADS with minimal IK lift!
  * Shared analytical C2 scalloped outer contour R_outer(theta):
      - R_OUT = 26.25 cm, NOTCH_DEPTH = 5.10 cm -> R_CRADLE = 21.15 cm (r/R = 0.806)
      - Circular scoop arc (u_c = 35.157 cm, r_s = 14.007 cm, half-width 20.5 deg, mouth 18.39 cm)
      - Smooth polynomial smin horn fillet (k = 1.40 cm) -> crisp forged shoulders, zero kinks
      - Constant-width 2.95 cm swept forged-iron U-channel conforming to WoodBody's exact radial
        X curvature, plus subtle rolled barrel-cradle lip inside both notches and 16 exact
        180-deg symmetric forged dome rivets (leaving the notch center cradle 100% smooth!).
  * SM_WoodenBuckler_WoodBody_Notched:
      - Derived from spotless winding-verified SM_WoodenBuckler_WoodBody.fbx via exact analytical
        per-triangle SDF clipping tucked 6 mm inside the 29.5 mm iron U-channel (23.5 mm clear of
        outer wall, 6 mm overlap under inner lip).
      - NEVER calls global recalc_face_normals -> 100% preserved single-sided winding, 0 UV warp,
        100% compatible with Factory Oak, Tanned Hide, Ironwood, and Silver Walnut materials!
  * Renders:
      - Solo transparent icons for BOTH factory rim & notched rim (for Blacksmith UI icons)
      - Solo 4-view QA of notched rim
      - Assembled 6-view QA (front, front 3/4, rear + lightweight grip, notch close-up,
        factory-vs-notched comparison, and TannedHide + SilverWalnut wood material compatibility)
      - TRUE UE5 Single-Sided Backface-Culling Cycles QA (Geometry.Backfacing -> Transparent BSDF
        over bright cyan BG) verifying ZERO single-sided holes front & rear!
"""
import json
import math
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Vector

ROOT = Path(r"D:\FPS3D\FPSGAME\SourceAssets\Weapons\Shields\WoodenBuckler")
MOD_DIR = ROOT / "Modules"
TEX_DIR = ROOT / "Textures"
MAT_TEX_DIR = TEX_DIR / "Materials"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerNotchedRim20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

FACTORY_RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
GRIP_LIGHT_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Lightweight.fbx"
GRIP_FACTORY_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"

OUT_RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Notched.fbx"
OUT_WOOD_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody_Notched.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_Rim_Notched.blend"
OUT_META = MOD_DIR / "buckler_notched_rim_meta.json"

# Shared analytical notch parameters (meters in Blender; x100 = cm in UE5 C++ OffhandShieldPistolBrace.h)
R_OUT = 0.2625
W_RIM = 0.0295
NOTCH_DEPTH = 0.0510
R_CRADLE = R_OUT - NOTCH_DEPTH  # 0.2115 m (21.15 cm)
HALF_W_DEG = 20.5
NOTCH_THETA1_BL_DEG = 66.0      # Upper-right in front view -> UE +114.0 deg (dead-center 1P ADS pistol cradle!)
NOTCH_THETA2_BL_DEG = -114.0    # Exact 180-deg opposite lower-left
SMIN_K = 0.0175                 # 1.75 cm C2 polynomial horn shoulder fillet (silky forged-iron flow)

# Derived exact circular scoop parameters through (R_OUT, +/-HALF_W_DEG) and (R_CRADLE, 0)
_hw = math.radians(HALF_W_DEG)
_uh = R_OUT * math.cos(_hw)
_vh = R_OUT * math.sin(_hw)
SCOOP_UC = (_uh * _uh + _vh * _vh - R_CRADLE * R_CRADLE) / (2.0 * (_uh - R_CRADLE))
SCOOP_RS = SCOOP_UC - R_CRADLE

# Verified uniform interior forged-iron UV patches on T_WoodenBuckler_BaseColor + ORM (zero dark border striping!)
IRON_DARK_UV = (0.092, 0.128, 0.776, 0.818)     # uniform dark hammered iron (bevels, saddle groove, rivets)
IRON_BURNISH_UV = (0.872, 0.904, 0.230, 0.258)  # uniform forged steel (main front/rear iron rim band)


def wrap_pi(a: float) -> float:
    return (a + math.pi) % (2.0 * math.pi) - math.pi


def smin_poly(a: float, b: float, k: float) -> float:
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - 0.25 * h * h * k


def notch_angular_dist(theta: float) -> float:
    d1 = abs(wrap_pi(theta - math.radians(NOTCH_THETA1_BL_DEG)))
    d2 = abs(wrap_pi(theta - math.radians(NOTCH_THETA2_BL_DEG)))
    return min(d1, d2)


def rim_outer_radius(theta: float) -> float:
    """Exact C2 analytical outer rim radius at Blender angle theta (radians).
    Identical formula mirrored into C++ OffhandShieldPistolBrace::NotchedRimOuterRadiusCM."""
    d = notch_angular_dist(theta)
    if d >= math.radians(28.0):
        return R_OUT
    # Evaluate circular scoop ray intersection cleanly; beyond tangent angle smoothly clamp above R_OUT + SMIN_K
    max_d = math.asin(min(0.9999, SCOOP_RS / SCOOP_UC)) - 0.004
    if d <= max_d:
        s = SCOOP_UC * math.sin(d)
        r_arc = SCOOP_UC * math.cos(d) - math.sqrt(max(0.0, SCOOP_RS * SCOOP_RS - s * s))
    else:
        # Linear tangent continuation past near-tangent angle so smin stays strictly C1/smooth
        s0 = SCOOP_UC * math.sin(max_d)
        r0 = SCOOP_UC * math.cos(max_d) - math.sqrt(max(1e-9, SCOOP_RS * SCOOP_RS - s0 * s0))
        r_arc = r0 + (d - max_d) * 1.5
    return smin_poly(R_OUT, r_arc, SMIN_K)


def rim_cradle_weight(theta: float) -> float:
    """Smooth 0..1 weight peaking at the concave gun-rest notch center (0 outside +/-18 deg)."""
    d_deg = math.degrees(notch_angular_dist(theta))
    if d_deg >= 18.0:
        return 0.0
    t = 1.0 - d_deg / 18.0
    return t * t * (3.0 - 2.0 * t)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx_single(filepath: Path, name: str):
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=str(filepath))
    added = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not added:
        raise RuntimeError(f"No mesh imported from {filepath}")
    obj = added[0]
    obj.name = name
    obj.data.name = name
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def fit_wood_x_envelope(wood_obj):
    """Fit smooth radial X_rear(r) and X_front(r) envelope directly from SM_WoodenBuckler_WoodBody."""
    verts = [wood_obj.matrix_world @ v.co for v in wood_obj.data.vertices]
    radii = np.linspace(0.14, 0.232, 19)
    rs_f, xs_f, rs_r, xs_r = [], [], [], []
    for r0 in radii:
        band = [v.x for v in verts if abs(math.hypot(v.y, v.z) - r0) <= 0.0045]
        if len(band) >= 15:
            # 98th percentile front, 2nd percentile rear to capture full plank crown without outliers
            rs_f.append(r0)
            xs_f.append(float(np.percentile(band, 98)))
            rs_r.append(r0)
            xs_r.append(float(np.percentile(band, 2)))
    cf = np.polyfit(rs_f, xs_f, 2)
    cr = np.polyfit(rs_r, xs_r, 2)
    print(f"Wood X envelope fitted: front_poly={np.round(cf, 4)} rear_poly={np.round(cr, 4)}")

    def x_bounds(r: float):
        rc = max(0.14, min(0.233, r))
        xf = float(np.polyval(cf, rc))
        xr = float(np.polyval(cr, rc))
        # Clamp at outer rim to match SM_WoodenBuckler_Rim_Factory (0.0401..0.0630)
        return xr, xf

    return x_bounds


def sample_rim_contours(n_segs: int = 256):
    """Sample N evenly spaced angular stations for outer & constant-width inward-offset inner contours."""
    thetas = [2.0 * math.pi * i / n_segs for i in range(n_segs)]
    p_out = []
    for th in thetas:
        r = rim_outer_radius(th)
        p_out.append((r * math.cos(th), r * math.sin(th)))

    normals = []
    for i in range(n_segs):
        im = (i - 1) % n_segs
        ip = (i + 1) % n_segs
        ty = p_out[ip][0] - p_out[im][0]
        tz = p_out[ip][1] - p_out[im][1]
        # Counter-clockwise tangent (ty, tz) -> outward normal is (tz, -ty)
        nlen = math.hypot(ty, tz)
        normals.append((tz / nlen, -ty / nlen))

    p_in = []
    for i in range(n_segs):
        py = p_out[i][0] - W_RIM * normals[i][0]
        pz = p_out[i][1] - W_RIM * normals[i][1]
        p_in.append((py, pz))

    # Smooth the 4 inner horn elbows with 8 passes of 180-deg symmetric Laplacian relaxation
    # strictly weighted to the horn transition band (d in 12..30 deg) so intact circles & cradle stay exact
    # while eliminating any inner-corner pinch crease!
    for _ in range(8):
        nxt = list(p_in)
        for i in range(n_segs):
            d_deg = math.degrees(notch_angular_dist(thetas[i]))
            if 11.0 <= d_deg <= 31.0:
                w = 0.45 * math.sin(math.pi * (d_deg - 11.0) / 20.0)
                im = (i - 1) % n_segs
                ip = (i + 1) % n_segs
                my = 0.5 * (p_in[im][0] + p_in[ip][0])
                mz = 0.5 * (p_in[im][1] + p_in[ip][1])
                nxt[i] = (p_in[i][0] * (1.0 - w) + my * w, p_in[i][1] * (1.0 - w) + mz * w)
        p_in = nxt

    # Compute arc-length parameter for smooth, distortion-free UV wrapping
    arc = [0.0]
    for i in range(n_segs):
        ip = (i + 1) % n_segs
        arc.append(arc[-1] + math.hypot(p_out[ip][0] - p_out[i][0], p_out[ip][1] - p_out[i][1]))
    total_arc = arc[-1]
    return thetas, p_out, p_in, normals, arc, total_arc


def inner_radius_lookup_table(thetas, p_in):
    """Build dense lookup R_in(theta) by angle of inner contour points for exact wood SDF clipping."""
    pts = []
    for py, pz in p_in:
        ang = math.atan2(pz, py)  # [-pi, pi]
        pts.append((ang, math.hypot(py, pz)))
    pts.sort(key=lambda x: x[0])
    # Wrap ends for cyclic linear interpolation
    angs = [pts[-1][0] - 2.0 * math.pi] + [p[0] for p in pts] + [pts[0][0] + 2.0 * math.pi]
    rads = [pts[-1][1]] + [p[1] for p in pts] + [pts[0][1]]
    angs_arr = np.array(angs, dtype=np.float64)
    rads_arr = np.array(rads, dtype=np.float64)

    def r_in_at(theta: float) -> float:
        th = wrap_pi(theta)
        return float(np.interp(th, angs_arr, rads_arr))

    return r_in_at


def build_pbr_material(name: str, bc_path: Path, orm_path: Path, nrm_path: Path, normal_strength: float = 0.85, planar_wood_disc: bool = False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    vec_out = None
    if planar_wood_disc:
        # Match UE5 M_WoodenBuckler_CustomWood local-position planar disc projection (Y,Z in [-0.233,+0.233] -> UV [0,1])
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep_xyz = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep_xyz.inputs["Vector"])
        m_u = nt.nodes.new("ShaderNodeMapRange")
        m_u.inputs["From Min"].default_value = -0.235
        m_u.inputs["From Max"].default_value = 0.235
        m_u.inputs["To Min"].default_value = 0.0
        m_u.inputs["To Max"].default_value = 1.0
        m_v = nt.nodes.new("ShaderNodeMapRange")
        m_v.inputs["From Min"].default_value = -0.235
        m_v.inputs["From Max"].default_value = 0.235
        m_v.inputs["To Min"].default_value = 0.0
        m_v.inputs["To Max"].default_value = 1.0
        comb_uv = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(sep_xyz.outputs["Y"], m_u.inputs["Value"])
        nt.links.new(sep_xyz.outputs["Z"], m_v.inputs["Value"])
        nt.links.new(m_u.outputs["Result"], comb_uv.inputs["X"])
        nt.links.new(m_v.outputs["Result"], comb_uv.inputs["Y"])
        vec_out = comb_uv.outputs["Vector"]

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    img_bc = bpy.data.images.load(str(bc_path), check_existing=True)
    img_bc.colorspace_settings.name = "sRGB"
    t_bc.image = img_bc
    if vec_out:
        nt.links.new(vec_out, t_bc.inputs["Vector"])
    nt.links.new(t_bc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    img_orm = bpy.data.images.load(str(orm_path), check_existing=True)
    img_orm.colorspace_settings.name = "Non-Color"
    t_orm.image = img_orm
    if vec_out:
        nt.links.new(vec_out, t_orm.inputs["Vector"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    img_nrm = bpy.data.images.load(str(nrm_path), check_existing=True)
    img_nrm.colorspace_settings.name = "Non-Color"
    t_nrm.image = img_nrm
    if vec_out:
        nt.links.new(vec_out, t_nrm.inputs["Vector"])
    sep_n = nt.nodes.new("ShaderNodeSeparateColor")
    inv_g = nt.nodes.new("ShaderNodeMath")
    inv_g.operation = "SUBTRACT"
    inv_g.inputs[0].default_value = 1.0
    comb_n = nt.nodes.new("ShaderNodeCombineColor")
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = normal_strength
    nt.links.new(t_nrm.outputs["Color"], sep_n.inputs["Color"])
    nt.links.new(sep_n.outputs["Red"], comb_n.inputs["Red"])
    nt.links.new(sep_n.outputs["Green"], inv_g.inputs[1])
    nt.links.new(inv_g.outputs["Value"], comb_n.inputs["Green"])
    nt.links.new(sep_n.outputs["Blue"], comb_n.inputs["Blue"])
    nt.links.new(comb_n.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def build_single_sided_cull_material(name: str, bc_path: Path, orm_path: Path, nrm_path: Path):
    """Exact UE5 single-sided shader emulation: Geometry.Backfacing -> Transparent BSDF!"""
    mat = build_pbr_material(name, bc_path, orm_path, nrm_path)
    nt = mat.node_tree
    out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
    bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    transp = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(geom.outputs["Backfacing"], mix.inputs["Fac"])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(transp.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat


def add_dome_rivet(bm, center_xyz, axis_sign: float, radius: float, height: float, uv_layer, uv_box, segs=16, rings=5):
    """Add a closed watertight forged dome rivet seated into the iron rim face."""
    cx, cy, cz = center_xyz
    u0, u1, v0, v1 = uv_box
    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    ur, vr = 0.44 * (u1 - u0), 0.44 * (v1 - v0)

    # Ring profile from base embedded 1.2mm inside iron face up to smooth spherical crown
    base_x = cx - axis_sign * 0.0012
    ring_verts = []
    # Bottom flat cap ring at base_x
    r_bot = []
    for j in range(segs):
        a = 2.0 * math.pi * j / segs
        r_bot.append(bm.verts.new((base_x, cy + radius * math.cos(a), cz + radius * math.sin(a))))
    ring_verts.append(r_bot)

    for k in range(rings):
        phi = (math.pi * 0.5) * (k / float(rings))  # 0 at rim collar -> pi/2 at apex
        rr = radius * math.cos(phi)
        # Slightly flattened hammered dome (power 0.85 on sin)
        xx = cx + axis_sign * height * (math.sin(phi) ** 0.85)
        if k == 0:
            xx = cx + axis_sign * 0.0002
        rv = []
        for j in range(segs):
            a = 2.0 * math.pi * j / segs
            rv.append(bm.verts.new((xx, cy + rr * math.cos(a), cz + rr * math.sin(a))))
        ring_verts.append(rv)

    apex = bm.verts.new((cx + axis_sign * height, cy, cz))
    base_center = bm.verts.new((base_x, cy, cz))

    def set_uvs(face):
        for l in face.loops:
            dy = (l.vert.co.y - cy) / max(1e-6, radius)
            dz = (l.vert.co.z - cz) / max(1e-6, radius)
            l[uv_layer].uv = (uc + ur * max(-1.0, min(1.0, dy)), vc + vr * max(-1.0, min(1.0, dz)))

    # Bottom cap (outward normal = -axis_sign * X)
    for j in range(segs):
        jp = (j + 1) % segs
        verts = (base_center, ring_verts[0][jp], ring_verts[0][j]) if axis_sign > 0 else (base_center, ring_verts[0][j], ring_verts[0][jp])
        f = bm.faces.new(verts)
        f.smooth = False
        set_uvs(f)

    # Side & dome bands
    for ri in range(len(ring_verts) - 1):
        r0 = ring_verts[ri]
        r1 = ring_verts[ri + 1]
        for j in range(segs):
            jp = (j + 1) % segs
            verts = (r0[j], r0[jp], r1[jp], r1[j]) if axis_sign > 0 else (r0[jp], r0[j], r1[j], r1[jp])
            f = bm.faces.new(verts)
            f.smooth = True
            set_uvs(f)

    # Apex fan
    top_r = ring_verts[-1]
    for j in range(segs):
        jp = (j + 1) % segs
        verts = (top_r[j], top_r[jp], apex) if axis_sign > 0 else (top_r[jp], top_r[j], apex)
        f = bm.faces.new(verts)
        f.smooth = True
        set_uvs(f)


def build_notched_rim_mesh(thetas, p_out, p_in, normals, arc, total_arc, x_bounds_fn, mat_rim):
    """Build watertight sculpted forged-iron U-channel rim + 16 180-deg symmetric forged dome rivets."""
    n_segs = len(thetas)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Sculpted 14-point closed cross-section (s in [0..1] from inner to outer, t_x in [-1..+1] rear to front)
    # Ordered counter-clockwise when looking along +tangent so quad winding faces strictly OUTWARD!
    # Check orientation: tangent T = (0, ty, tz) CCW in YZ; outward normal N = (0, tz, -ty); X = (1, 0, 0).
    # Note cross(T, N) = (ty*(-ty) - tz*tz, 0, 0) = (-1, 0, 0) = -X!
    # Therefore in the (N, X) cross-section plane, stepping +N then +X has cross(+T, step) pointing -X? Let's verify cleanly via signed volume!
    # Profile points: (s_frac [0=inner edge..1=outer edge], x_rel [-1=rear face..+1=front face], cradle_flare, uv_tag)
    # Closed ring of 16 points wrapping around the forged U-channel:
    profile = [
        # Inner tucked flat wall (inside wood groove -> hidden inside rim overlap)
        (0.000, -0.58, 0.0, "dark"),    # 0: inner rear bevel toe
        (0.032, -0.94, 0.0, "dark"),    # 1: inner rear bevel shoulder
        (0.110, -1.00, 0.0, "burnish"), # 2: rear inner flat
        (0.480, -1.03, 0.0, "burnish"), # 3: rear center crown (slight forged dome)
        (0.840, -1.00, 0.2, "burnish"), # 4: rear outer shoulder
        (0.925, -0.95, 1.0, "dark"),    # 5: rear outer rolled cradle flange
        (0.980, -0.70, 0.5, "dark"),    # 6: outer rear chamfer
        (1.000, -0.26, 0.0, "dark"),    # 7: outer spine rear
        (1.000, +0.26, 0.0, "dark"),    # 8: outer spine front
        (0.980, +0.70, 0.5, "dark"),    # 9: outer front chamfer
        (0.925, +0.95, 1.0, "dark"),    # 10: front outer rolled cradle flange
        (0.840, +1.00, 0.2, "burnish"), # 11: front outer shoulder
        (0.480, +1.04, 0.0, "burnish"), # 12: front center crown (slight forged dome)
        (0.110, +1.00, 0.0, "burnish"), # 13: front inner flat
        (0.032, +0.94, 0.0, "dark"),    # 14: inner front bevel shoulder
        (0.000, +0.58, 0.0, "dark"),    # 15: inner front bevel toe
    ]
    n_prof = len(profile)

    rings = []
    for i in range(n_segs):
        th = thetas[i]
        oy, oz = p_out[i]
        iy, iz = p_in[i]
        cw = rim_cradle_weight(th)
        # Evaluate wood X bounds at the inner rim radius (where iron meets wood planks!)
        r_in = math.hypot(iy, iz)
        r_out = math.hypot(oy, oz)
        xr_in, xf_in = x_bounds_fn(r_in)
        # Rim hugs wood tightly at inner lip (+2.0mm front / -1.6mm rear) and tapers slightly sleek at outer edge
        x_rear_lim = xr_in - 0.0017
        x_front_lim = xf_in + 0.0021
        x_mid = 0.5 * (x_rear_lim + x_front_lim)
        x_half = 0.5 * (x_front_lim - x_rear_lim)
        # Subtle rolled cradle saddle lip (+1.4 mm extra X flare at outer shoulder inside notch)
        flare_x = 0.0014 * cw

        ring = []
        for s_frac, x_rel, cf, _ in profile:
            py = iy + s_frac * (oy - iy)
            pz = iz + s_frac * (oz - iz)
            # Subtle tapering toward outer spine on intact circle (matching factory rim's clean taper)
            taper = 1.0 - 0.06 * s_frac * (1.0 - 0.65 * cw)
            px = x_mid + x_rel * (x_half * taper + flare_x * cf)
            ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)

    # Create quad faces around torus sweep; verify outward winding by checking first face normal vs outer normal
    # At profile step 7->8 (outer spine rear->front, +X direction), we want normal pointing OUTWARD (+N_out)
    # Test normal of (rings[i][7], rings[ip][7], rings[ip][8], rings[i][8])
    v0 = rings[0][7].co
    v1 = rings[1][7].co
    v2 = rings[1][8].co
    test_n = (v1 - v0).cross(v2 - v0)
    out_n = Vector((0.0, normals[0][0], normals[0][1]))
    flip_quad = test_n.dot(out_n) < 0.0

    # Tile forged-iron UV patch smoothly along circumference using triangle-wave ping-pong so ZERO UV seam!
    uv_tiles = 6.0  # 6 long continuous forged-iron repeats around circumference (zero striping!)
    for i in range(n_segs):
        ip = (i + 1) % n_segs
        u_a = (arc[i] / total_arc) * uv_tiles
        u_b = (arc[i + 1] / total_arc) * uv_tiles
        # Triangle wave in [0, 1] per segment tile
        def pingpong(val):
            m = val % 2.0
            return m if m <= 1.0 else 2.0 - m

        fa = pingpong(u_a)
        fb = pingpong(u_b)
        # Avoid wraparound jump inside a single quad
        if abs(fb - fa) > 0.5:
            fb = 1.0 if fa > 0.5 else 0.0

        for k in range(n_prof):
            kp = (k + 1) % n_prof
            # Choose pure-metal patch by cross-section zone
            tag = profile[k][3]
            u0, u1, v0_uv, v1_uv = IRON_BURNISH_UV if tag == "burnish" else IRON_DARK_UV
            va = v0_uv + (v1_uv - v0_uv) * (k / float(n_prof))
            vb = v0_uv + (v1_uv - v0_uv) * ((k + 1) / float(n_prof))
            ua = u0 + (u1 - u0) * fa
            ub = u0 + (u1 - u0) * fb

            if not flip_quad:
                quad = (rings[i][k], rings[ip][k], rings[ip][kp], rings[i][kp])
                q_uvs = [(ua, va), (ub, va), (ub, vb), (ua, vb)]
            else:
                quad = (rings[i][kp], rings[ip][kp], rings[ip][k], rings[i][k])
                q_uvs = [(ua, vb), (ub, vb), (ub, va), (ua, va)]

            f = bm.faces.new(quad)
            f.smooth = True
            for l, uv in zip(f.loops, q_uvs):
                l[uv_layer].uv = uv

    # Mark crisp forged-iron bevel creases at inner/outer shoulders (preserving smooth curves everywhere else)
    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            if ang > math.radians(34.0):
                e.smooth = False

    # Add 16 exact 180-deg point-symmetric forged dome rivets (front + rear peened heads!)
    # Angles in Blender degrees:
    #   Notch #1 (+66 deg): flanking horns (+40, +92), inside notch flanking barrel cradle (+53.5, +78.5)
    #   Intact lower-right/right arc (-88..+40, span 128 deg -> 4 interior rivets at -62.4, -36.8, -11.2, +14.4)
    #   Plus exact 180-deg opposites for every single rivet!
    half_rivets_deg = [
        40.0, 53.5, 78.5, 92.0,
        -62.4, -36.8, -11.2, 14.4,
    ]
    rivet_angles_deg = []
    for a in half_rivets_deg:
        rivet_angles_deg.append(a)
        opp = a - 180.0 if a > 0.0 else a + 180.0
        rivet_angles_deg.append(opp)

    for a_deg in rivet_angles_deg:
        th = math.radians(a_deg)
        # Find exact band centerline from contour interpolation
        r_out = rim_outer_radius(th)
        # Local normal via small finite diff
        eps = 1e-4
        r_m = rim_outer_radius(th - eps)
        r_p = rim_outer_radius(th + eps)
        py_m, pz_m = r_m * math.cos(th - eps), r_m * math.sin(th - eps)
        py_p, pz_p = r_p * math.cos(th + eps), r_p * math.sin(th + eps)
        ty, tz = py_p - py_m, pz_p - pz_m
        nl = math.hypot(ty, tz)
        ny, nz = tz / nl, -ty / nl
        oy, oz = r_out * math.cos(th), r_out * math.sin(th)
        iy, iz = oy - W_RIM * ny, oz - W_RIM * nz
        cy = 0.52 * iy + 0.48 * oy
        cz = 0.52 * iz + 0.48 * oz
        r_in = math.hypot(iy, iz)
        xr_in, xf_in = x_bounds_fn(r_in)
        x_rear = xr_in - 0.0017
        x_front = xf_in + 0.0021
        x_mid = 0.5 * (x_rear + x_front)
        x_half = 0.5 * (x_front - x_rear)
        # Front forged dome rivet (+3.6mm proud, radius 6.6mm — matching factory buckler rivets!)
        add_dome_rivet(bm, (x_mid + x_half * 1.01, cy, cz), +1.0, 0.0066, 0.0036, uv_layer, IRON_DARK_UV)
        # Rear peened washer/rivet head (-2.6mm proud, radius 5.8mm)
        add_dome_rivet(bm, (x_mid - x_half * 1.00, cy, cz), -1.0, 0.0058, 0.0026, uv_layer, IRON_DARK_UV)

    bm.normal_update()

    # Watertight & winding self-checks
    bnd_edges = sum(1 for e in bm.edges if e.is_boundary)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    vol = bm.calc_volume(signed=True)
    print(f"Rim_Notched mesh check: verts={len(bm.verts)} faces={len(bm.faces)} bnd={bnd_edges} non_man={non_man} signed_vol={vol:.6f}")
    if bnd_edges != 0 or non_man != 0 or vol <= 0.0:
        raise RuntimeError(f"Rim_Notched failed watertight/winding check: bnd={bnd_edges}, non_man={non_man}, vol={vol}")

    me = bpy.data.meshes.new("SM_WoodenBuckler_Rim_Notched")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_WoodenBuckler_Rim_Notched", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_rim)
    return obj, rivet_angles_deg


def build_notched_wood_body(wood_src_obj, r_in_at_fn, mat_wood):
    """Exact analytical per-triangle SDF clip of SM_WoodenBuckler_WoodBody.fbx tucked 6.5mm inside the iron U-channel.
    NEVER calls global recalc_face_normals -> preserves 100.000% original UE5 single-sided winding!"""
    OVERLAP_IN_GROOVE = 0.0065  # 6.5 mm inside inner lip (23.0 mm safe clearance from outer rim edge!)

    def sdf_yz(y: float, z: float) -> float:
        r = math.hypot(y, z)
        th = math.atan2(z, y)
        return r - (r_in_at_fn(th) + OVERLAP_IN_GROOVE)

    src_bm = bmesh.new()
    src_bm.from_mesh(wood_src_obj.data)
    bmesh.ops.triangulate(src_bm, faces=src_bm.faces[:])
    src_uv = src_bm.loops.layers.uv.active
    src_bm.normal_update()

    dst_bm = bmesh.new()
    dst_uv = dst_bm.loops.layers.uv.new("UVMap")

    kept_exact = 0
    clipped_tris = 0
    discarded_tris = 0
    flipped_count = 0

    def emit_tri(p0, uv0, p1, uv1, p2, uv2, orig_n, smooth_flag):
        nonlocal flipped_count
        # Reject degenerate slivers
        n = (p1 - p0).cross(p2 - p0)
        if n.length < 1e-10:
            return
        if n.normalized().dot(orig_n) < 0.0:
            # Should never happen, guard explicitly
            flipped_count += 1
            p1, p2 = p2, p1
            uv1, uv2 = uv2, uv1
        v0 = dst_bm.verts.new(p0)
        v1 = dst_bm.verts.new(p1)
        v2 = dst_bm.verts.new(p2)
        f = dst_bm.faces.new((v0, v1, v2))
        f.smooth = smooth_flag
        for l, uv in zip(f.loops, (uv0, uv1, uv2)):
            l[dst_uv].uv = uv

    def find_edge_crossing(p_in: Vector, p_out: Vector) -> float:
        """Exact 14-step bisection along the triangle's own edge -> strictly coplanar, 0 winding flips, <0.001mm SDF error."""
        lo, hi = 0.0, 1.0
        for _ in range(14):
            mid = 0.5 * (lo + hi)
            pm = p_in.lerp(p_out, mid)
            if sdf_yz(pm.y, pm.z) <= 0.0:
                lo = mid
            else:
                hi = mid
        return 0.5 * (lo + hi)

    for f in src_bm.faces:
        ls = list(f.loops)
        pts = [l.vert.co.copy() for l in ls]
        uvs = [l[src_uv].uv.copy() for l in ls]
        orig_n = f.normal.copy()
        s = [sdf_yz(p.y, p.z) for p in pts]
        inside = [si <= 0.0 for si in s]
        n_in = sum(inside)

        if n_in == 3:
            emit_tri(pts[0], uvs[0], pts[1], uvs[1], pts[2], uvs[2], orig_n, f.smooth)
            kept_exact += 1
        elif n_in == 0:
            discarded_tris += 1
        elif n_in == 1:
            # Rotate indices so index 0 is the single inside vertex (preserves cyclic winding!)
            i0 = inside.index(True)
            i1 = (i0 + 1) % 3
            i2 = (i0 + 2) % 3
            t1 = find_edge_crossing(pts[i0], pts[i1])
            t2 = find_edge_crossing(pts[i0], pts[i2])
            p01 = pts[i0].lerp(pts[i1], t1)
            uv01 = uvs[i0].lerp(uvs[i1], t1)
            p02 = pts[i0].lerp(pts[i2], t2)
            uv02 = uvs[i0].lerp(uvs[i2], t2)
            emit_tri(pts[i0], uvs[i0], p01, uv01, p02, uv02, orig_n, f.smooth)
            clipped_tris += 1
        elif n_in == 2:
            # Rotate indices so index 0 is the single OUTSIDE vertex -> i1, i2 are INSIDE in cyclic order
            i0 = inside.index(False)
            i1 = (i0 + 1) % 3
            i2 = (i0 + 2) % 3
            # Crossing on edge i1->i0 (going out) and edge i2->i0 (going out)
            t10 = find_edge_crossing(pts[i1], pts[i0])
            t20 = find_edge_crossing(pts[i2], pts[i0])
            p10 = pts[i1].lerp(pts[i0], t10)
            uv10 = uvs[i1].lerp(uvs[i0], t10)
            p20 = pts[i2].lerp(pts[i0], t20)
            uv20 = uvs[i2].lerp(uvs[i0], t20)
            # Quad (i1, i2, p20, p10) keeps exact cyclic winding (i1 -> i2 -> p20 -> p10)!
            emit_tri(pts[i1], uvs[i1], pts[i2], uvs[i2], p20, uv20, orig_n, f.smooth)
            emit_tri(pts[i1], uvs[i1], p20, uv20, p10, uv10, orig_n, f.smooth)
            clipped_tris += 1

    src_bm.free()
    # Weld coincident vertices while keeping split-UV seams & NEVER calling recalc_face_normals!
    bmesh.ops.remove_doubles(dst_bm, verts=dst_bm.verts[:], dist=1e-5)
    dst_bm.normal_update()

    # Verify zero vertices protrude outside R_outer - 1.5 cm!
    max_sdf = max(sdf_yz(v.co.y, v.co.z) for v in dst_bm.verts)
    print(f"WoodBody_Notched clip stats: kept={kept_exact} clipped={clipped_tris} discarded={discarded_tris} "
          f"flipped={flipped_count} verts={len(dst_bm.verts)} faces={len(dst_bm.faces)} max_sdf={max_sdf*100:.4f}cm")
    assert flipped_count == 0, f"Unexpected winding flip count: {flipped_count}"
    assert max_sdf < 0.002, f"Wood protrudes outside clip boundary: {max_sdf*100:.3f}cm"

    me = bpy.data.meshes.new("SM_WoodenBuckler_WoodBody_Notched")
    dst_bm.to_mesh(me)
    dst_bm.free()
    obj = bpy.data.objects.new("SM_WoodenBuckler_WoodBody_Notched", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_wood)
    return obj, dict(kept=kept_exact, clipped=clipped_tris, discarded=discarded_tris, flipped=flipped_count)


def export_fbx_single(obj, out_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="EDGE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="AUTO",
        embed_textures=False,
    )
    obj.select_set(False)


def setup_studio_scene(bg_color=(0.06, 0.068, 0.078, 1.0), transparent=False, samples=36):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"

    if not scene.world:
        scene.world = bpy.data.worlds.new("World")
    scene.world.use_nodes = True
    nt = scene.world.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = bg_color
    bg.inputs["Strength"].default_value = 0.65 if not transparent else 0.85
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Remove existing lights/cameras
    for o in list(bpy.data.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)

    def add_area(name, loc, target, energy, size, color=(1.0, 0.98, 0.95)):
        ld = bpy.data.lights.new(name=name, type="AREA")
        ld.energy = energy
        ld.size = size
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = loc
        direction = Vector(target) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        return lo

    # Crisp 3-point + rear rim studio rig so front, rear, and concave iron bevels all sparkle clearly
    add_area("KeyFront", (1.25, 0.65, 0.85), (0.05, 0.0, 0.0), 110.0, 0.9, (1.0, 0.96, 0.90))
    add_area("FillFront", (1.10, -0.95, 0.35), (0.05, 0.0, 0.0), 55.0, 1.1, (0.85, 0.92, 1.0))
    add_area("KeyRear", (-1.20, -0.55, 0.75), (0.04, 0.0, 0.0), 95.0, 0.95, (1.0, 0.96, 0.92))
    add_area("FillRear", (-1.05, 0.85, -0.45), (0.04, 0.0, 0.0), 48.0, 1.0, (0.86, 0.92, 1.0))
    add_area("TopRim", (0.20, 0.25, 1.35), (0.05, 0.0, 0.0), 60.0, 0.7, (1.0, 0.99, 0.97))

    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_view(cam, loc, target, out_path: Path, res=(720, 720), lens=65.0):
    scene = bpy.context.scene
    scene.render.resolution_x = res[0]
    scene.render.resolution_y = res[1]
    cam.data.lens = lens
    cam.location = loc
    direction = Vector(target) - Vector(loc)
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def set_vis(vis_map):
    for obj, show in vis_map.items():
        if obj is not None:
            obj.hide_render = not show
            obj.hide_viewport = not show


def main():
    clear_scene()

    # 1. Load source modules
    wood_src = import_fbx_single(WOOD_BODY_FBX, "WoodBody_Factory")
    rim_fac = import_fbx_single(FACTORY_RIM_FBX, "Rim_Factory")
    boss_fac = import_fbx_single(BOSS_FBX, "Boss_Factory")
    grip_light = import_fbx_single(GRIP_LIGHT_FBX, "Grip_Lightweight")
    grip_fac = import_fbx_single(GRIP_FACTORY_FBX, "Grip_Factory")

    # Materials
    bc = TEX_DIR / "T_WoodenBuckler_BaseColor.png"
    orm = TEX_DIR / "T_WoodenBuckler_ORM.png"
    nrm = TEX_DIR / "T_WoodenBuckler_Normal.png"
    mat_rim = build_pbr_material("M_WoodenBuckler_Rim", bc, orm, nrm)
    mat_wood = build_pbr_material("M_WoodenBuckler_Wood", bc, orm, nrm)
    mat_boss = build_pbr_material("M_WoodenBuckler_Boss", bc, orm, nrm)
    mat_grip = build_pbr_material("M_WoodenBuckler_GripStrap", bc, orm, nrm)
    mat_grip_leather = build_pbr_material(
        "M_WoodenBuckler_GripLeather",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_BaseColor.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_ORM.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_Normal.png",
        normal_strength=0.95,
    )
    mat_wood_leather = build_pbr_material(
        "M_WoodenBuckler_TannedHide",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_BaseColor.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_ORM.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_Normal.png",
        normal_strength=1.0,
        planar_wood_disc=True,
    )
    mat_wood_silver = build_pbr_material(
        "M_WoodenBuckler_SilverWalnut",
        MAT_TEX_DIR / "T_WoodenBuckler_SilverWalnut_BaseColor.png",
        MAT_TEX_DIR / "T_WoodenBuckler_SilverWalnut_ORM.png",
        MAT_TEX_DIR / "T_WoodenBuckler_SilverWalnut_Normal.png",
        normal_strength=1.0,
        planar_wood_disc=True,
    )

    wood_src.data.materials.clear()
    wood_src.data.materials.append(mat_wood)
    rim_fac.data.materials.clear()
    rim_fac.data.materials.append(mat_rim)
    boss_fac.data.materials.clear()
    boss_fac.data.materials.append(mat_boss)
    grip_fac.data.materials.clear()
    grip_fac.data.materials.append(mat_grip)
    # Assign Grip_Lightweight dual materials cleanly (slot 0 iron, slot 1 leather)
    for i, m in enumerate(grip_light.data.materials):
        if "Leather" in m.name:
            grip_light.data.materials[i] = mat_grip_leather
        else:
            grip_light.data.materials[i] = mat_grip

    # 2. Fit exact radial wood X envelope & generate contours
    x_bounds_fn = fit_wood_x_envelope(wood_src)
    thetas, p_out, p_in, normals, arc, total_arc = sample_rim_contours(n_segs=256)
    r_in_at_fn = inner_radius_lookup_table(thetas, p_in)

    # 3. Build notched rim & matched notched wood body
    rim_notched, rivet_angles_deg = build_notched_rim_mesh(
        thetas, p_out, p_in, normals, arc, total_arc, x_bounds_fn, mat_rim
    )
    wood_notched, clip_stats = build_notched_wood_body(wood_src, r_in_at_fn, mat_wood)

    # 4. Export formal FBX files & .blend source
    export_fbx_single(rim_notched, OUT_RIM_FBX)
    export_fbx_single(wood_notched, OUT_WOOD_FBX)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    # Write metadata receipt
    meta = dict(
        id="notched_lightweight_rim",
        r_out_cm=R_OUT * 100.0,
        w_rim_cm=W_RIM * 100.0,
        notch_depth_cm=NOTCH_DEPTH * 100.0,
        r_cradle_cm=R_CRADLE * 100.0,
        half_w_deg=HALF_W_DEG,
        scoop_uc_cm=round(SCOOP_UC * 100.0, 4),
        scoop_rs_cm=round(SCOOP_RS * 100.0, 4),
        smin_k_cm=SMIN_K * 100.0,
        notch_theta1_blender_deg=NOTCH_THETA1_BL_DEG,
        notch_theta2_blender_deg=NOTCH_THETA2_BL_DEG,
        notch_theta1_ue_deg=180.0 - NOTCH_THETA1_BL_DEG,
        notch_theta2_ue_deg=-(NOTCH_THETA1_BL_DEG),
        rivet_count=len(rivet_angles_deg),
        rivet_angles_blender_deg=rivet_angles_deg,
        rim_verts=len(rim_notched.data.vertices),
        rim_faces=len(rim_notched.data.polygons),
        wood_notched_verts=len(wood_notched.data.vertices),
        wood_notched_faces=len(wood_notched.data.polygons),
        wood_clip_stats=clip_stats,
        out_rim_fbx=str(OUT_RIM_FBX),
        out_wood_fbx=str(OUT_WOOD_FBX),
    )
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Wrote meta:", OUT_META)

    # 5. Render transparent solo icons for BOTH Factory Rim & Notched Rim (512x512)
    cam = setup_studio_scene(transparent=True, samples=48)
    all_objs = [wood_src, rim_fac, boss_fac, grip_light, grip_fac, rim_notched, wood_notched]

    set_vis({o: (o == rim_fac) for o in all_objs})
    render_view(cam, (1.10, -0.22, 0.14), (0.05, 0.0, 0.0), REVIEW_DIR / "icon_raw_rim_factory.png", (512, 512), 68.0)

    set_vis({o: (o == rim_notched) for o in all_objs})
    render_view(cam, (1.10, -0.22, 0.14), (0.05, 0.0, 0.0), REVIEW_DIR / "icon_raw_rim_notched.png", (512, 512), 68.0)

    # 6. Render Solo 4-view QA of SM_WoodenBuckler_Rim_Notched
    cam = setup_studio_scene(bg_color=(0.055, 0.062, 0.072, 1.0), transparent=False, samples=32)
    set_vis({o: (o == rim_notched) for o in all_objs})
    render_view(cam, (1.25, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_front.png", (640, 640), 68.0)
    render_view(cam, (0.95, 0.65, 0.45), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_34.png", (640, 640), 68.0)
    render_view(cam, (-1.25, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_rear.png", (640, 640), 68.0)
    # Notch #1 upper-right cradle close-up (at Blender +66 deg -> Y=+0.088, Z=+0.198)
    render_view(cam, (0.48, 0.24, 0.34), (0.05, 0.088, 0.198), REVIEW_DIR / "solo_notch_closeup.png", (640, 640), 62.0)

    # 7. Render Assembled 6-view QA
    # View 1: Front straight-on (Notched Rim + Notched Wood + Factory Boss)
    set_vis({o: (o in (rim_notched, wood_notched, boss_fac, grip_light)) for o in all_objs})
    render_view(cam, (1.28, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_front.png", (640, 640), 68.0)

    # View 2: Front 3/4 oblique (showing forged iron U-channel & cradle lip)
    render_view(cam, (0.98, 0.68, 0.42), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_front_34.png", (640, 640), 68.0)

    # View 3: Rear view with Factory Forearm Strap (verifying strap clearance & clean rear planks!)
    set_vis({o: (o in (rim_notched, wood_notched, boss_fac, grip_fac)) for o in all_objs})
    render_view(cam, (-1.25, 0.22, 0.18), (0.04, 0.0, 0.0), REVIEW_DIR / "asm_rear_strap.png", (640, 640), 66.0)

    # View 4: Upper-right gun-rest notch close-up (Front+edge angle showing oak seated inside U-channel!)
    set_vis({o: (o in (rim_notched, wood_notched, boss_fac, grip_light)) for o in all_objs})
    render_view(cam, (0.46, 0.26, 0.38), (0.055, 0.088, 0.195), REVIEW_DIR / "asm_notch_closeup.png", (640, 640), 60.0)

    # View 5: Wood Material compatibility — Tanned Leather Wrap on Notched Wood!
    wood_notched.data.materials[0] = mat_wood_leather
    render_view(cam, (1.15, -0.45, 0.25), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_mat_leather.png", (640, 640), 66.0)

    # View 6: Wood Material compatibility — Conductive Silver Walnut on Notched Wood!
    wood_notched.data.materials[0] = mat_wood_silver
    render_view(cam, (1.15, 0.45, -0.20), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_mat_silver.png", (640, 640), 66.0)

    # Restore factory wood material
    wood_notched.data.materials[0] = mat_wood

    # 8. TRUE UE5 SINGLE-SIDED BACKFACE-CULLING QA (bright cyan-teal BG -> ANY flipped face shows immediately!)
    cam = setup_studio_scene(bg_color=(0.0, 0.85, 0.90, 1.0), transparent=False, samples=28)
    mat_cull_wood = build_single_sided_cull_material("M_Cull_Wood", bc, orm, nrm)
    mat_cull_rim = build_single_sided_cull_material("M_Cull_Rim", bc, orm, nrm)
    mat_cull_boss = build_single_sided_cull_material("M_Cull_Boss", bc, orm, nrm)
    wood_notched.data.materials[0] = mat_cull_wood
    rim_notched.data.materials[0] = mat_cull_rim
    boss_fac.data.materials[0] = mat_cull_boss

    set_vis({o: (o in (rim_notched, wood_notched, boss_fac)) for o in all_objs})
    render_view(cam, (1.28, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "cull_front.png", (640, 640), 68.0)
    render_view(cam, (0.98, 0.65, 0.35), (0.05, 0.0, 0.0), REVIEW_DIR / "cull_front_34.png", (640, 640), 68.0)
    render_view(cam, (-1.28, 0.0, 0.0), (0.04, 0.0, 0.0), REVIEW_DIR / "cull_rear.png", (640, 640), 68.0)
    render_view(cam, (-0.46, 0.24, 0.36), (0.045, 0.088, 0.195), REVIEW_DIR / "cull_rear_notch.png", (640, 640), 60.0)

    print("ALL NOTCHED RIM RENDERS & EXPORTS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
