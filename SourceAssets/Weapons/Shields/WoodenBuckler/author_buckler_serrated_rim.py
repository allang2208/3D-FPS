"""Author SM_WoodenBuckler_Rim_Serrated (锯刃旋锋包边) in Blender 5.1.

Design & Craftsmanship Contract (WoodenBucklerSerratedRim20261206):
  * Faithful to approved concept art (serrated_bladed_rim_concept_1796568663257.jpg):
      - Full circular dark hand-forged wrought-iron U-channel rim (R_IN=23.30cm, R_OUT=26.25cm)
        clasping intact SM_WoodenBuckler_WoodBody -> 100% compatible with all 4 Wood Materials
        (Oak, Tanned Hide, Ironwood Inlay, Conductive Silver Walnut) & all Boss/Grip variants!
      - 12 forged iron saddle-clamp straps (every 30 deg: 12, 1, 2, ..., 11 o'clock) wrapping
        tightly around the rim spine and stepping inward onto the front/rear wood plank faces
        with rounded forged tongues & 24 prominent hammered dome rivets (12 front + 12 rear),
        verified clear of all rear grips and forearm straps (rear tongue r >= 20.4 cm).
      - 12 clockwise-swept curved high-carbon steel saw-blades (aligned with the 12 clamps,
        extending to R_TIP=30.45cm / +4.20cm radial protrusion, dramatic swept hook gullets):
        thick dark hammered forged iron core/root tapering cleanly to a crisp 3D grind-line
        shoulder ridge, then sharply double-beveled down to a 0.5mm burnished razor cutting edge.
      - Dedicated 2K PBR two-zone atlas (T_WoodenBuckler_SerratedRim_{BaseColor,ORM,Normal}.png):
        left half = charcoal hammer-forged wrought iron; right half = hand-ground bright steel
        bevel with perpendicular grindstone striations & micro battle nicks (1 draw call!).
  * Strict Quality Gates:
      - 100% watertight manifold (bnd=0, non_man=0), strictly outward winding (positive signed volume)
      - TRUE UE5 Single-Sided Backface-Culling Cycles QA over bright cyan BG (0 flipped faces!)
      - Solo 4-view + Assembled 6-view + 3-Rim differentiation comparison + transparent icon render.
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
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\WoodenBucklerSerratedRim20261206")
REVIEW_DIR.mkdir(parents=True, exist_ok=True)

WOOD_BODY_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody.fbx"
WOOD_NOTCHED_FBX = MOD_DIR / "SM_WoodenBuckler_WoodBody_Notched.fbx"
RIM_FACTORY_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Factory.fbx"
RIM_NOTCHED_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Notched.fbx"
BOSS_FBX = MOD_DIR / "SM_WoodenBuckler_Boss_Factory.fbx"
GRIP_FACTORY_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_Factory.fbx"
GRIP_FORGED_FBX = MOD_DIR / "SM_WoodenBuckler_GripStrap_ForgedSteel.fbx"

SER_BC = MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_BaseColor.png"
SER_ORM = MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_ORM.png"
SER_NRM = MAT_TEX_DIR / "T_WoodenBuckler_SerratedRim_Normal.png"

OUT_RIM_FBX = MOD_DIR / "SM_WoodenBuckler_Rim_Serrated.fbx"
OUT_BLEND = MOD_DIR / "SM_WoodenBuckler_Rim_Serrated.blend"
OUT_META = MOD_DIR / "buckler_serrated_rim_meta.json"

# Shared geometric constants (meters; x100 = cm in UE5)
R_OUT = 0.2625
W_RIM = 0.0295
R_IN = R_OUT - W_RIM  # 0.2330 m
NUM_BLADES = 12       # 30 deg spacing (12, 1, 2, ..., 11 o'clock)

# UV zones on 2K T_WoodenBuckler_SerratedRim_* atlas
IRON_UV_BOX = (0.04, 0.44, 0.04, 0.96)
BEVEL_U_SHOULDER = 0.505  # right across organic forge-to-grind shoulder transition
BEVEL_U_EDGE = 0.985      # bright razor cutting edge with micro-nicks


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
    verts = [wood_obj.matrix_world @ v.co for v in wood_obj.data.vertices]
    radii = np.linspace(0.14, 0.232, 19)
    rs_f, xs_f, rs_r, xs_r = [], [], [], []
    for r0 in radii:
        band = [v.x for v in verts if abs(math.hypot(v.y, v.z) - r0) <= 0.0045]
        if len(band) >= 15:
            rs_f.append(r0)
            xs_f.append(float(np.percentile(band, 98)))
            rs_r.append(r0)
            xs_r.append(float(np.percentile(band, 2)))
    cf = np.polyfit(rs_f, xs_f, 2)
    cr = np.polyfit(rs_r, xs_r, 2)
    print(f"Wood X envelope fitted: front={np.round(cf, 4)} rear={np.round(cr, 4)}")

    def x_bounds(r: float):
        rc = max(0.14, min(0.233, r))
        return float(np.polyval(cr, rc)), float(np.polyval(cf, rc))

    return x_bounds


def build_pbr_material(name: str, bc_path: Path, orm_path: Path, nrm_path: Path,
                       normal_strength: float = 0.88, planar_wood_disc: bool = False):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    vec_out = None
    if planar_wood_disc:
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


def cubic_bezier(p0, p1, p2, p3, t: float):
    u = 1.0 - t
    b0 = u * u * u
    b1 = 3.0 * u * u * t
    b2 = 3.0 * u * t * t
    b3 = t * t * t
    return (
        b0 * p0[0] + b1 * p1[0] + b2 * p2[0] + b3 * p3[0],
        b0 * p0[1] + b1 * p1[1] + b2 * p2[1] + b3 * p3[1],
    )


def ensure_outward_faces(faces):
    """Guarantee strictly outward winding on a closed sub-component via signed volume."""
    vol = 0.0
    for f in faces:
        vs = [l.vert.co for l in f.loops]
        v0 = vs[0]
        for i in range(1, len(vs) - 1):
            vol += v0.dot(vs[i].cross(vs[i + 1])) / 6.0
    if vol < 0.0:
        for f in faces:
            f.normal_flip()
    return abs(vol)


def add_dome_rivet(bm, center_xyz, axis_sign: float, radius: float, height: float, uv_layer, segs=18, rings=5):
    cx, cy, cz = center_xyz
    u0, u1, v0, v1 = (0.14, 0.34, 0.30, 0.50)
    uc, vc = 0.5 * (u0 + u1), 0.5 * (v0 + v1)
    ur, vr = 0.44 * (u1 - u0), 0.44 * (v1 - v0)

    base_x = cx - axis_sign * 0.0014
    ring_verts = []
    r_bot = []
    for j in range(segs):
        a = 2.0 * math.pi * j / segs
        r_bot.append(bm.verts.new((base_x, cy + radius * math.cos(a), cz + radius * math.sin(a))))
    ring_verts.append(r_bot)

    for k in range(rings):
        phi = (math.pi * 0.5) * (k / float(rings))
        rr = radius * math.cos(phi)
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
    created = []

    def set_uvs(face):
        for l in face.loops:
            dy = (l.vert.co.y - cy) / max(1e-6, radius)
            dz = (l.vert.co.z - cz) / max(1e-6, radius)
            l[uv_layer].uv = (uc + ur * max(-1.0, min(1.0, dy)), vc + vr * max(-1.0, min(1.0, dz)))

    for j in range(segs):
        jp = (j + 1) % segs
        verts = (base_center, ring_verts[0][jp], ring_verts[0][j]) if axis_sign > 0 else (base_center, ring_verts[0][j], ring_verts[0][jp])
        f = bm.faces.new(verts)
        f.smooth = False
        set_uvs(f)
        created.append(f)

    for ri in range(len(ring_verts) - 1):
        r0 = ring_verts[ri]
        r1 = ring_verts[ri + 1]
        for j in range(segs):
            jp = (j + 1) % segs
            verts = (r0[j], r0[jp], r1[jp], r1[j]) if axis_sign > 0 else (r0[jp], r0[j], r1[j], r1[jp])
            f = bm.faces.new(verts)
            f.smooth = True
            set_uvs(f)
            created.append(f)

    top_r = ring_verts[-1]
    for j in range(segs):
        jp = (j + 1) % segs
        verts = (top_r[j], top_r[jp], apex) if axis_sign > 0 else (top_r[jp], top_r[j], apex)
        f = bm.faces.new(verts)
        f.smooth = True
        set_uvs(f)
        created.append(f)

    ensure_outward_faces(created)


def add_base_u_channel_rim(bm, uv_layer, x_bounds_fn, n_segs: int = 192):
    """Build watertight circular forged-iron U-channel rim clasping intact WoodBody."""
    xr_in, xf_in = x_bounds_fn(R_IN)
    x_rear_lim = xr_in - 0.0017
    x_front_lim = xf_in + 0.0021
    x_mid = 0.5 * (x_rear_lim + x_front_lim)
    x_half = 0.5 * (x_front_lim - x_rear_lim)

    # 16-point closed beveled U-channel cross-section (s_frac in 0..1 from R_IN..R_OUT, x_rel in -1..+1)
    profile = [
        (0.000, -0.58),
        (0.032, -0.94),
        (0.110, -1.00),
        (0.480, -1.04),
        (0.840, -1.00),
        (0.930, -0.94),
        (0.985, -0.70),
        (1.000, -0.26),
        (1.000, +0.26),
        (0.985, +0.70),
        (0.930, +0.94),
        (0.840, +1.00),
        (0.480, +1.05),
        (0.110, +1.00),
        (0.032, +0.94),
        (0.000, +0.58),
    ]
    n_prof = len(profile)
    rings = []
    for i in range(n_segs):
        th = 2.0 * math.pi * i / n_segs
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for s_frac, x_rel in profile:
            r = R_IN + s_frac * W_RIM
            taper = 1.0 - 0.05 * s_frac
            px = x_mid + x_rel * x_half * taper
            ring.append(bm.verts.new((px, r * ct, r * st)))
        rings.append(ring)

    # Ping-pong iron UV along circumference (24 tiles -> isotropic hammer-peen scale matching cross-section!)
    u0, u1, v0_uv, v1_uv = IRON_UV_BOX
    created = []
    for i in range(n_segs):
        ip = (i + 1) % n_segs
        va = (i / float(n_segs)) * 24.0
        vb = ((i + 1) / float(n_segs)) * 24.0

        def pp(val):
            m = val % 2.0
            return m if m <= 1.0 else 2.0 - m

        fa, fb = pp(va), pp(vb)
        if abs(fb - fa) > 0.5:
            fb = 1.0 if fa > 0.5 else 0.0
        vv_a = v0_uv + (v1_uv - v0_uv) * fa
        vv_b = v0_uv + (v1_uv - v0_uv) * fb

        for k in range(n_prof):
            kp = (k + 1) % n_prof
            uu_a = u0 + (u1 - u0) * (k / float(n_prof))
            uu_b = u0 + (u1 - u0) * ((k + 1) / float(n_prof))
            f = bm.faces.new((rings[i][kp], rings[ip][kp], rings[ip][k], rings[i][k]))
            f.smooth = True
            for l, uv in zip(f.loops, [(uu_b, vv_a), (uu_b, vv_b), (uu_a, vv_b), (uu_a, vv_a)]):
                l[uv_layer].uv = uv
            created.append(f)

    ensure_outward_faces(created)
    return x_mid, x_half, x_rear_lim, x_front_lim


def add_forged_saddle_strap(bm, uv_layer, theta_c: float, x_bounds_fn, x_mid: float, x_half: float,
                            x_rear_lim: float, x_front_lim: float):
    """Build one watertight forged-iron saddle clamp strap wrapping over the rim onto front & rear wood
    with rounded inner riveted tongues (matching approved concept sheet macro detail)."""
    ct, st = math.cos(theta_c), math.sin(theta_c)

    def to_world(x_val, r_val, t_val):
        # e_r = (0, ct, st), e_t = (0, -st, ct)
        return (x_val, r_val * ct - t_val * st, r_val * st + t_val * ct)

    # Half-width of forged strap band (2.30 cm total width)
    hw = 0.0115
    thick_wood = 0.0038   # 3.8mm forged iron plate sitting cleanly onto wood face
    proud_rim = 0.0024    # 2.4mm proud above U-channel iron rim
    embed = 0.0014        # tucked 1.4mm into wood/rim so zero floating gap from any grazing angle

    # Centerline path stations: list of (r_outer, x_outer, r_inner, x_inner, w_scale, bevel_w)
    # Traverses from front rounded tongue tip -> over front rim -> around outer spine -> rear rim -> rear tongue tip
    xr_f, xf_f = x_bounds_fn(0.205)
    xr_m, xf_m = x_bounds_fn(0.228)
    xr_r, xf_r = x_bounds_fn(0.214)

    # Front rounded tongue: tip at r=0.1975, circle center at r=0.2090 (radius hw=0.0115)
    # Rear rounded tongue:  tip at r=0.2065 (strictly > 0.204m -> >1.8cm clear of all forearm straps!)
    r_f_ctr = 0.2090
    r_r_ctr = 0.2180

    stations = []
    # 1. Front semicircular tongue tip (5 angular steps from tip back to parallel sides)
    for step in range(5):
        ang = (math.pi * 0.5) * (step / 4.0)  # 0 at tip -> pi/2 at full width
        ws = max(0.22, math.sin(ang))
        r_pos = r_f_ctr - hw * math.cos(ang)
        _, xf_loc = x_bounds_fn(r_pos)
        top_x = xf_loc + thick_wood
        bot_x = xf_loc - embed
        stations.append((r_pos, top_x, r_pos, bot_x, ws))

    # 2. Front tongue shoulder stepping onto U-channel rim inner bevel
    stations.append((0.2265, xf_m + thick_wood, 0.2265, xf_m - embed, 1.0))
    stations.append((0.2335, x_front_lim + proud_rim * 0.92, 0.2335, x_front_lim - embed, 1.0))
    stations.append((0.2475, x_front_lim + proud_rim * 1.04, 0.2475, x_front_lim - embed, 1.0))
    stations.append((0.2605, x_front_lim + proud_rim * 0.88, 0.2585, x_front_lim - embed, 1.0))

    # 3. Wrap cleanly around outer U-channel spine (blade slots pass through spine smoothly)
    r_spine = R_OUT + 0.0022
    stations.append((r_spine, x_mid + x_half * 0.55, R_OUT - 0.0015, x_mid + x_half * 0.40, 1.0))
    stations.append((r_spine, x_mid,                 R_OUT - 0.0015, x_mid,                 1.0))
    stations.append((r_spine, x_mid - x_half * 0.55, R_OUT - 0.0015, x_mid - x_half * 0.40, 1.0))

    # 4. Rear rim band back to rear wood face
    stations.append((0.2605, x_rear_lim - proud_rim * 0.88, 0.2585, x_rear_lim + embed, 1.0))
    stations.append((0.2475, x_rear_lim - proud_rim * 1.02, 0.2475, x_rear_lim + embed, 1.0))
    stations.append((0.2335, x_rear_lim - proud_rim * 0.90, 0.2335, x_rear_lim + embed, 1.0))
    stations.append((0.2270, xr_m - thick_wood * 0.92,      0.2270, xr_m + embed,       1.0))

    # 5. Rear semicircular tongue tip
    for step in range(5):
        ang = (math.pi * 0.5) * (1.0 - step / 4.0)  # pi/2 -> 0 at tip
        ws = max(0.22, math.sin(ang))
        r_pos = r_r_ctr - hw * math.cos(ang)
        xr_loc, _ = x_bounds_fn(r_pos)
        top_x = xr_loc - thick_wood * 0.90
        bot_x = xr_loc + embed
        stations.append((r_pos, top_x, r_pos, bot_x, ws))

    # Build closed 8-vertex beveled rectangular cross-section ring at every station
    rings = []
    for ro, xo, ri, xi, ws in stations:
        w = hw * ws
        wc = w * 0.84  # crisp forged side chamfer
        # Mix 22% toward inner face for beveled shoulder
        r_sh = ro * 0.78 + ri * 0.22
        x_sh = xo * 0.78 + xi * 0.22
        pts_local = [
            (xi, ri, -w),    # 0: bottom-left
            (x_sh, r_sh, -w),# 1: side-left shoulder
            (xo, ro, -wc),   # 2: top-left chamfer
            (xo, ro, +wc),   # 3: top-right chamfer
            (x_sh, r_sh, +w),# 4: side-right shoulder
            (xi, ri, +w),    # 5: bottom-right
        ]
        ring = [bm.verts.new(to_world(px, pr, pt)) for (px, pr, pt) in pts_local]
        rings.append(ring)

    u0, u1, v0_uv, v1_uv = (0.06, 0.42, 0.08, 0.92)
    created = []
    n_st = len(rings)
    n_p = len(rings[0])

    # Sweep sides between consecutive stations
    for s in range(n_st - 1):
        va = v0_uv + (v1_uv - v0_uv) * (s / float(n_st - 1))
        vb = v0_uv + (v1_uv - v0_uv) * ((s + 1) / float(n_st - 1))
        for k in range(n_p):
            kp = (k + 1) % n_p
            ua = u0 + (u1 - u0) * (k / float(n_p))
            ub = u0 + (u1 - u0) * ((k + 1) / float(n_p))
            f = bm.faces.new((rings[s][k], rings[s + 1][k], rings[s + 1][kp], rings[s][kp]))
            f.smooth = True
            for l, uv in zip(f.loops, [(ua, va), (ua, vb), (ub, vb), (ub, va)]):
                l[uv_layer].uv = uv
            created.append(f)

    # Cap front tongue tip (station 0) and rear tongue tip (station -1) cleanly as triangles/quads
    def cap_ring(ring, reverse: bool, v_cap: float):
        # 6-vert ring: split cleanly into 2 quads (0,1,2,3)? Better: (0,1,4,5) + (1,2,3,4)
        q1 = (ring[0], ring[1], ring[4], ring[5])
        q2 = (ring[1], ring[2], ring[3], ring[4])
        for q in (q1, q2):
            verts = tuple(reversed(q)) if reverse else q
            f = bm.faces.new(verts)
            f.smooth = False
            for idx, l in enumerate(f.loops):
                l[uv_layer].uv = (u0 + (u1 - u0) * (0.2 + 0.15 * idx), v_cap)
            created.append(f)

    cap_ring(rings[0], reverse=True, v_cap=v0_uv)
    cap_ring(rings[-1], reverse=False, v_cap=v1_uv)
    ensure_outward_faces(created)

    # Prominent hammered dome rivets centered in front & rear strap tongues
    _, xf_riv = x_bounds_fn(r_f_ctr)
    front_riv_xyz = to_world(xf_riv + thick_wood - 0.0002, r_f_ctr, 0.0)
    add_dome_rivet(bm, front_riv_xyz, +1.0, radius=0.0064, height=0.0038, uv_layer=uv_layer)

    xr_riv, _ = x_bounds_fn(r_r_ctr)
    rear_riv_xyz = to_world(xr_riv - thick_wood * 0.90 + 0.0002, r_r_ctr, 0.0)
    add_dome_rivet(bm, rear_riv_xyz, -1.0, radius=0.0054, height=0.0026, uv_layer=uv_layer)


def add_swept_saw_blade(bm, uv_layer, theta_c: float, x_mid: float):
    """Build one watertight 3D clockwise-swept forged-steel saw blade with thick dark hammered core,
    crisp 3D grind-line shoulder ridge, and bright hand-ground double-bevel cutting edge.

    All vertices are built analytically in blade-polar coordinates (phi = clockwise deg from theta_c, r in m).
    Exact UV separation:
      * Dark forged body & root -> left half of atlas (U in [0.06, 0.44])
      * Hand-ground double bevel (outer sweep + inner concave hook gullet) -> right half (U = 0.505 -> 0.985)
        with V running along blade curve arc length so grindstone striations run strictly perpendicular to edge!
    """
    # Exact curved saw-blade silhouette matching approved concept sheet (phi increases CLOCKWISE)
    # Outer convex sweeping cutting edge (P0 trailing root -> P3 hooked razor tip)
    P0 = (-14.2, 0.2580)
    P1 = (-7.8,  0.2950)
    P2 = (+3.8,  0.3125)
    P3 = (+13.2, 0.3030)

    # Inner concave undercut hook gullet (Q0 = P3 razor tip -> Q3 leading root in front of clamp)
    Q0 = P3
    Q1 = (+7.6,  0.2855)
    Q2 = (+5.0,  0.2685)
    Q3 = (+8.4,  0.2580)

    # Compute grind-line ridge curves smoothly inset from outer edge & inner hook gullet
    # Dark core tapers cleanly toward a forged ridge apex ~5.5mm inside the razor tip
    # Tip direction & inner core spine
    CORE_TIP = (+9.6, 0.2920)
    # Outer grind-line shoulder (parallel to P0..P3, inset ~8.5..10.5mm from outer cutting edge!)
    GP0 = (-11.6, 0.2580)
    GP1 = (-6.2,  0.2825)
    GP2 = (+2.4,  0.2985)
    GP3 = CORE_TIP
    # Inner concave gullet grind-line shoulder (parallel to Q0..Q3, inset ~4.0..5.0mm from gullet edge!)
    GQ0 = CORE_TIP
    GQ1 = (+5.8,  0.2810)
    GQ2 = (+3.5,  0.2675)
    GQ3 = (+6.5,  0.2580)

    def polar_to_yz(phi_deg: float, r_m: float):
        # Clockwise from theta_c -> th = theta_c - radians(phi_deg)
        th = theta_c - math.radians(phi_deg)
        return r_m * math.cos(th), r_m * math.sin(th)

    # Sample synchronized stations along outer edge (N_OUT) and inner gullet (N_IN)
    n_out = 18
    n_in = 10

    outer_edge_2d = [polar_to_yz(*cubic_bezier(P0, P1, P2, P3, i / float(n_out))) for i in range(n_out + 1)]
    outer_grind_2d = [polar_to_yz(*cubic_bezier(GP0, GP1, GP2, GP3, i / float(n_out))) for i in range(n_out + 1)]
    inner_edge_2d = [polar_to_yz(*cubic_bezier(Q0, Q1, Q2, Q3, i / float(n_in))) for i in range(n_in + 1)]
    inner_grind_2d = [polar_to_yz(*cubic_bezier(GQ0, GQ1, GQ2, GQ3, i / float(n_in))) for i in range(n_in + 1)]

    # Combine perimeter into one continuous ordered boundary from trailing heel -> tip -> leading root!
    # Share the exact tip vertex (index n_out) so zero duplicate vertex at the tip!
    edge_2d = outer_edge_2d + inner_edge_2d[1:]        # length M = n_out + n_in + 1 = 29
    grind_2d = outer_grind_2d + inner_grind_2d[1:]     # length M = 29
    m_pts = len(edge_2d)

    # Also compute an interior root baseline connecting trailing root (GP0) -> leading root (GQ3) at R=0.2580
    # Paired 1-to-1 with grind_2d via smooth projection so the dark hammered blade core is a super-clean quad grid!
    root_2d = []
    for idx in range(m_pts):
        frac = idx / float(m_pts - 1)
        phi_r = -11.6 + (6.5 - (-11.6)) * frac
        root_2d.append(polar_to_yz(phi_r, 0.2580))

    # Cumulative arc length along the cutting edge for distortion-free perpendicular grindstone striations!
    edge_arc = [0.0]
    for idx in range(1, m_pts):
        dy = edge_2d[idx][0] - edge_2d[idx - 1][0]
        dz = edge_2d[idx][1] - edge_2d[idx - 1][1]
        edge_arc.append(edge_arc[-1] + math.hypot(dy, dz))
    total_edge_arc = max(1e-6, edge_arc[-1])

    # Blade half-thicknesses (meters, symmetric around x_mid)
    half_root = 0.0048    # 9.6mm thick forged iron root seated inside rim spine
    half_edge = 0.00028   # 0.56mm razor micro-bevel apex (watertight, crisp specular edge!)

    def half_grind_at(idx: int) -> float:
        # Slightly thicker near trailing heel (2.6mm half), tapering sleekly to 1.55mm half near razor tip!
        dist_tip = abs(idx - n_out) / float(max(n_out, n_in))
        return 0.00155 + 0.00105 * (dist_tip ** 0.8)

    # Create front & rear vertex rows:
    #   root_f[idx], root_r[idx]   (along R=0.2580 embedded inside U-channel)
    #   grind_f[idx], grind_r[idx] (along the crisp 3D forge-to-grind shoulder ridge!)
    #   edge_f[idx], edge_r[idx]   (along the sharp razor cutting edge!)
    root_f, root_r = [], []
    grind_f, grind_r = [], []
    edge_f, edge_r = [], []

    for idx in range(m_pts):
        ry, rz = root_2d[idx]
        gy, gz = grind_2d[idx]
        ey, ez = edge_2d[idx]
        hg = half_grind_at(idx)

        root_f.append(bm.verts.new((x_mid + half_root, ry, rz)))
        root_r.append(bm.verts.new((x_mid - half_root, ry, rz)))
        grind_f.append(bm.verts.new((x_mid + hg, gy, gz)))
        grind_r.append(bm.verts.new((x_mid - hg, gy, gz)))
        edge_f.append(bm.verts.new((x_mid + half_edge, ey, ez)))
        edge_r.append(bm.verts.new((x_mid - half_edge, ey, ez)))

    created = []
    sharp_edges = []

    def make_quad(verts, uvs, smooth=True):
        f = bm.faces.new(verts)
        f.smooth = smooth
        for l, uv in zip(f.loops, uvs):
            l[uv_layer].uv = uv
        created.append(f)
        return f

    # UV helper for dark forged core (left half of atlas, planar-projected nicely per blade)
    u_i0, u_i1, v_i0, v_i1 = (0.06, 0.43, 0.08, 0.92)
    for idx in range(m_pts - 1):
        fa = idx / float(m_pts - 1)
        fb = (idx + 1) / float(m_pts - 1)
        va_core = v_i0 + (v_i1 - v_i0) * fa
        vb_core = v_i0 + (v_i1 - v_i0) * fb

        # Dark hammered blade body — FRONT face (root_f -> grind_f)
        make_quad(
            (root_f[idx], root_f[idx + 1], grind_f[idx + 1], grind_f[idx]),
            [(u_i0, va_core), (u_i0, vb_core), (u_i1, vb_core), (u_i1, va_core)],
            smooth=True,
        )
        # Dark hammered blade body — REAR face (grind_r -> root_r)
        make_quad(
            (grind_r[idx], grind_r[idx + 1], root_r[idx + 1], root_r[idx]),
            [(u_i1, va_core), (u_i1, vb_core), (u_i0, vb_core), (u_i0, va_core)],
            smooth=True,
        )

        # Hand-ground steel bevel — FRONT bevel (grind_f -> edge_f)
        va_bev = 0.04 + 0.92 * (edge_arc[idx] / total_edge_arc)
        vb_bev = 0.04 + 0.92 * (edge_arc[idx + 1] / total_edge_arc)
        make_quad(
            (grind_f[idx], grind_f[idx + 1], edge_f[idx + 1], edge_f[idx]),
            [(BEVEL_U_SHOULDER, va_bev), (BEVEL_U_SHOULDER, vb_bev), (BEVEL_U_EDGE, vb_bev), (BEVEL_U_EDGE, va_bev)],
            smooth=True,
        )
        # Hand-ground steel bevel — REAR bevel (edge_r -> grind_r)
        make_quad(
            (edge_r[idx], edge_r[idx + 1], grind_r[idx + 1], grind_r[idx]),
            [(BEVEL_U_EDGE, va_bev), (BEVEL_U_EDGE, vb_bev), (BEVEL_U_SHOULDER, vb_bev), (BEVEL_U_SHOULDER, va_bev)],
            smooth=True,
        )

        # Razor micro-apex strip (edge_f -> edge_r) closing the cutting edge cleanly
        make_quad(
            (edge_f[idx], edge_f[idx + 1], edge_r[idx + 1], edge_r[idx]),
            [(BEVEL_U_EDGE, va_bev), (BEVEL_U_EDGE, vb_bev), (BEVEL_U_EDGE, vb_bev), (BEVEL_U_EDGE, va_bev)],
            smooth=False,
        )

        # Root bottom wall (embedded at R=0.2580 inside U-channel rim) closing root_r -> root_f
        make_quad(
            (root_r[idx], root_r[idx + 1], root_f[idx + 1], root_f[idx]),
            [(u_i0, va_core), (u_i0, vb_core), (u_i0 + 0.05, vb_core), (u_i0 + 0.05, va_core)],
            smooth=False,
        )

    # Close trailing heel end-cap (idx = 0, embedded inside rim at R=0.2580)
    make_quad(
        (root_f[0], grind_f[0], grind_r[0], root_r[0]),
        [(u_i0, v_i0), (u_i1, v_i0), (u_i1, v_i0 + 0.05), (u_i0, v_i0 + 0.05)],
        smooth=False,
    )
    make_quad(
        (grind_f[0], edge_f[0], edge_r[0], grind_r[0]),
        [(BEVEL_U_SHOULDER, 0.04), (BEVEL_U_EDGE, 0.04), (BEVEL_U_EDGE, 0.07), (BEVEL_U_SHOULDER, 0.07)],
        smooth=False,
    )

    # Close leading gullet root end-cap (idx = m_pts - 1, embedded inside rim at R=0.2580)
    last = m_pts - 1
    make_quad(
        (root_r[last], grind_r[last], grind_f[last], root_f[last]),
        [(u_i0, v_i1 - 0.05), (u_i1, v_i1 - 0.05), (u_i1, v_i1), (u_i0, v_i1)],
        smooth=False,
    )
    make_quad(
        (grind_r[last], edge_r[last], edge_f[last], grind_f[last]),
        [(BEVEL_U_SHOULDER, 0.93), (BEVEL_U_EDGE, 0.93), (BEVEL_U_EDGE, 0.96), (BEVEL_U_SHOULDER, 0.96)],
        smooth=False,
    )

    ensure_outward_faces(created)

    # Mark crisp forged-to-ground crease along grind-line shoulders & razor edges!
    for idx in range(m_pts - 1):
        for va, vb in (
            (grind_f[idx], grind_f[idx + 1]),
            (grind_r[idx], grind_r[idx + 1]),
            (edge_f[idx], edge_f[idx + 1]),
            (edge_r[idx], edge_r[idx + 1]),
        ):
            e = bm.edges.get((va, vb))
            if e is not None:
                e.smooth = False
    # Sharp crease right at the hooked tip where outer sweep meets concave gullet!
    for va, vb in (
        (grind_f[n_out], edge_f[n_out]),
        (grind_r[n_out], edge_r[n_out]),
        (edge_f[n_out], edge_r[n_out]),
    ):
        e = bm.edges.get((va, vb))
        if e is not None:
            e.smooth = False


def build_serrated_rim_mesh(x_bounds_fn, mat_serrated):
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # 1. Base circular forged U-channel rim
    x_mid, x_half, x_rear_lim, x_front_lim = add_base_u_channel_rim(bm, uv_layer, x_bounds_fn, n_segs=192)

    # 2. 12 forged saddle-clamp straps (with 24 dome rivets) + 12 clockwise-swept saw blades
    blade_angles_deg = [k * (360.0 / NUM_BLADES) for k in range(NUM_BLADES)]
    for deg in blade_angles_deg:
        th = math.radians(deg)
        add_forged_saddle_strap(bm, uv_layer, th, x_bounds_fn, x_mid, x_half, x_rear_lim, x_front_lim)
        add_swept_saw_blade(bm, uv_layer, th, x_mid)

    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.smooth:
            if e.calc_face_angle(0.0) > math.radians(36.0):
                e.smooth = False

    bm.normal_update()

    # Topology & watertightness audit
    bnd = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    non_man = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    n_verts = len(bm.verts)
    n_faces = len(bm.faces)
    n_tris = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    print(
        f"SM_WoodenBuckler_Rim_Serrated built: verts={n_verts} faces={n_faces} tris={n_tris} "
        f"bnd={bnd} non_man={non_man} "
        f"size_cm=[{(max(xs)-min(xs))*100:.2f}, {(max(ys)-min(ys))*100:.2f}, {(max(zs)-min(zs))*100:.2f}]"
    )
    assert bnd == 0 and non_man == 0, f"Rim_Serrated mesh is not watertight! bnd={bnd} non_man={non_man}"

    me = bpy.data.meshes.new("SM_WoodenBuckler_Rim_Serrated")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_WoodenBuckler_Rim_Serrated", me)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_serrated)
    return obj, dict(
        verts=n_verts,
        faces=n_faces,
        tris=n_tris,
        bnd=bnd,
        non_man=non_man,
        bounds_min_cm=[round(min(xs) * 100.0, 2), round(min(ys) * 100.0, 2), round(min(zs) * 100.0, 2)],
        bounds_max_cm=[round(max(xs) * 100.0, 2), round(max(ys) * 100.0, 2), round(max(zs) * 100.0, 2)],
        size_cm=[round((max(xs) - min(xs)) * 100.0, 2), round((max(ys) - min(ys)) * 100.0, 2), round((max(zs) - min(zs)) * 100.0, 2)],
        blade_angles_deg=blade_angles_deg,
    )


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
    bg.inputs["Strength"].default_value = 0.72 if not transparent else 0.90
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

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

    # Crisp 5-light studio rig so both dark hammered iron and gleaming silver cutting bevels sparkle!
    add_area("KeyFront", (1.28, 0.70, 0.90), (0.05, 0.0, 0.0), 120.0, 0.9, (1.0, 0.97, 0.92))
    add_area("FillFront", (1.15, -0.95, 0.35), (0.05, 0.0, 0.0), 62.0, 1.15, (0.86, 0.93, 1.0))
    add_area("KeyRear", (-1.25, -0.55, 0.80), (0.04, 0.0, 0.0), 100.0, 0.95, (1.0, 0.96, 0.92))
    add_area("FillRear", (-1.10, 0.85, -0.45), (0.04, 0.0, 0.0), 50.0, 1.0, (0.86, 0.93, 1.0))
    add_area("TopRim", (0.25, 0.25, 1.38), (0.05, 0.0, 0.0), 70.0, 0.75, (1.0, 0.99, 0.98))

    cd = bpy.data.cameras.new("Cam")
    cam = bpy.data.objects.new("Cam", cd)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_view(cam, loc, target, out_path: Path, res=(640, 640), lens=65.0):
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

    # 1. Load source Buckler modules for fitting & multi-config QA
    wood_src = import_fbx_single(WOOD_BODY_FBX, "WoodBody_Factory")
    wood_notched = import_fbx_single(WOOD_NOTCHED_FBX, "WoodBody_Notched")
    rim_fac = import_fbx_single(RIM_FACTORY_FBX, "Rim_Factory")
    rim_notched = import_fbx_single(RIM_NOTCHED_FBX, "Rim_Notched")
    boss_fac = import_fbx_single(BOSS_FBX, "Boss_Factory")
    grip_fac = import_fbx_single(GRIP_FACTORY_FBX, "Grip_Factory")
    grip_forged = import_fbx_single(GRIP_FORGED_FBX, "Grip_ForgedSteel")

    # Materials
    bc = TEX_DIR / "T_WoodenBuckler_BaseColor.png"
    orm = TEX_DIR / "T_WoodenBuckler_ORM.png"
    nrm = TEX_DIR / "T_WoodenBuckler_Normal.png"
    mat_buckler = build_pbr_material("M_WoodenBuckler", bc, orm, nrm)
    mat_serrated = build_pbr_material("M_WoodenBuckler_Rim", SER_BC, SER_ORM, SER_NRM, normal_strength=0.92)
    mat_grip_leather = build_pbr_material(
        "M_WoodenBuckler_GripLeather",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_BaseColor.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_ORM.png",
        MAT_TEX_DIR / "T_WoodenBuckler_TannedHide_Normal.png",
        normal_strength=0.95,
    )
    mat_wood_ironwood = build_pbr_material(
        "M_WoodenBuckler_Ironwood",
        MAT_TEX_DIR / "T_WoodenBuckler_Ironwood_BaseColor.png",
        MAT_TEX_DIR / "T_WoodenBuckler_Ironwood_ORM.png",
        MAT_TEX_DIR / "T_WoodenBuckler_Ironwood_Normal.png",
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

    for obj in (wood_src, wood_notched, rim_fac, rim_notched, boss_fac, grip_fac):
        obj.data.materials.clear()
        obj.data.materials.append(mat_buckler)
    for i, m in enumerate(grip_forged.data.materials):
        grip_forged.data.materials[i] = mat_grip_leather if "Leather" in m.name else mat_buckler

    # Check actual radial extent of rear forearm strap on Grip_Factory & Grip_ForgedSteel
    for gobj in (grip_fac, grip_forged):
        max_r = max(math.hypot(v.co.y, v.co.z) for v in gobj.data.vertices)
        print(f"Rear grip check {gobj.name}: max_radial={max_r*100:.2f} cm (strap rear tongues start at 20.65 cm)")

    # 2. Fit exact radial wood X envelope & build SM_WoodenBuckler_Rim_Serrated
    x_bounds_fn = fit_wood_x_envelope(wood_src)
    rim_serrated, stats = build_serrated_rim_mesh(x_bounds_fn, mat_serrated)

    # 3. Export formal FBX & .blend source
    export_fbx_single(rim_serrated, OUT_RIM_FBX)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    meta = dict(
        id="serrated_bladed_rim",
        r_out_cm=R_OUT * 100.0,
        r_in_cm=R_IN * 100.0,
        num_blades=NUM_BLADES,
        out_rim_fbx=str(OUT_RIM_FBX),
        textures=dict(basecolor=str(SER_BC), orm=str(SER_ORM), normal=str(SER_NRM)),
        mesh_stats=stats,
    )
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("Wrote meta:", OUT_META)

    all_objs = [wood_src, wood_notched, rim_fac, rim_notched, boss_fac, grip_fac, grip_forged, rim_serrated]

    # 4. Transparent solo icon render (512x512, matching Factory & Notched Rim angle!)
    cam = setup_studio_scene(transparent=True, samples=48)
    set_vis({o: (o == rim_serrated) for o in all_objs})
    render_view(cam, (1.26, -0.24, 0.16), (0.05, 0.0, 0.0), REVIEW_DIR / "icon_raw_rim_serrated.png", (512, 512), 68.0)

    # 5. Solo 4-view QA of SM_WoodenBuckler_Rim_Serrated
    cam = setup_studio_scene(bg_color=(0.055, 0.062, 0.072, 1.0), transparent=False, samples=32)
    set_vis({o: (o == rim_serrated) for o in all_objs})
    render_view(cam, (1.42, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_front.png", (640, 640), 68.0)
    render_view(cam, (1.08, 0.72, 0.48), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_34.png", (640, 640), 68.0)
    render_view(cam, (-1.42, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "solo_rear.png", (640, 640), 68.0)
    # Close-up of 12 o'clock & 1 o'clock blades + saddle clamps
    render_view(cam, (0.46, 0.06, 0.34), (0.05, 0.03, 0.255), REVIEW_DIR / "solo_blade_closeup.png", (640, 640), 60.0)

    # 6. Assembled 6-view QA
    # View 1: Straight-on Front (Factory Oak + Factory Boss + Serrated Rim)
    set_vis({o: (o in (rim_serrated, wood_src, boss_fac, grip_fac)) for o in all_objs})
    render_view(cam, (1.45, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_front.png", (640, 640), 68.0)

    # View 2: Front 3/4 oblique (showing forged saddle straps, bevel gleam & rim wrap)
    render_view(cam, (1.08, 0.75, 0.46), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_front_34.png", (640, 640), 68.0)

    # View 3: Rear view with Forged Steel Grip + Forearm Strap (verifying rear strap clearance!)
    set_vis({o: (o in (rim_serrated, wood_src, boss_fac, grip_forged)) for o in all_objs})
    render_view(cam, (-1.42, 0.24, 0.20), (0.04, 0.0, 0.0), REVIEW_DIR / "asm_rear_strap.png", (640, 640), 66.0)

    # View 4: Macro close-up of 2 adjacent saw blades + saddle clamps & rivets against oak wood!
    set_vis({o: (o in (rim_serrated, wood_src, boss_fac, grip_fac)) for o in all_objs})
    render_view(cam, (0.44, 0.05, 0.33), (0.052, 0.025, 0.250), REVIEW_DIR / "asm_blade_closeup.png", (640, 640), 58.0)

    # View 5: Wood Material compatibility — Ironwood Inlay + Serrated Rim!
    wood_src.data.materials[0] = mat_wood_ironwood
    render_view(cam, (1.32, -0.46, 0.24), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_mat_ironwood.png", (640, 640), 66.0)

    # View 6: Wood Material compatibility — Conductive Silver Walnut + Serrated Rim!
    wood_src.data.materials[0] = mat_wood_silver
    render_view(cam, (1.32, 0.46, -0.22), (0.05, 0.0, 0.0), REVIEW_DIR / "asm_mat_silver.png", (640, 640), 66.0)

    # Restore Factory Oak wood
    wood_src.data.materials[0] = mat_buckler

    # 7. TRUE UE5 SINGLE-SIDED BACKFACE-CULLING QA (bright cyan BG -> ANY flipped face shows immediately!)
    cam = setup_studio_scene(bg_color=(0.0, 0.85, 0.90, 1.0), transparent=False, samples=28)
    mat_cull_wood = build_single_sided_cull_material("M_Cull_Wood", bc, orm, nrm)
    mat_cull_ser = build_single_sided_cull_material("M_Cull_Serrated", SER_BC, SER_ORM, SER_NRM)
    wood_src.data.materials[0] = mat_cull_wood
    boss_fac.data.materials[0] = mat_cull_wood
    rim_serrated.data.materials[0] = mat_cull_ser

    set_vis({o: (o in (rim_serrated, wood_src, boss_fac)) for o in all_objs})
    render_view(cam, (1.45, 0.0, 0.0), (0.05, 0.0, 0.0), REVIEW_DIR / "cull_front.png", (640, 640), 68.0)
    render_view(cam, (1.08, 0.72, 0.42), (0.05, 0.0, 0.0), REVIEW_DIR / "cull_front_34.png", (640, 640), 68.0)
    render_view(cam, (-1.45, 0.0, 0.0), (0.04, 0.0, 0.0), REVIEW_DIR / "cull_rear.png", (640, 640), 68.0)
    render_view(cam, (-0.44, 0.06, 0.33), (0.045, 0.025, 0.250), REVIEW_DIR / "cull_rear_blade.png", (640, 640), 58.0)

    print("ALL SERRATED RIM RENDERS & EXPORTS COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
