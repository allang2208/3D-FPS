"""VKT-68S Tactical Telescopic Buttstock — Model R2 Smooth Ergonomic Curves & Plush Fillet Refinement.
Addresses user review: "边缘可以圆滑一些，弧线不要做直角切边。"
Key upgrades over Model R1:
  1) Lofted G2-smooth ergonomic Cheek Riser (continuous domed top arch + S-curve nose sweep — ZERO 45-deg flat slice!)
  2) Smooth cubic-Bezier flowing contours on Main Chassis front wrap, rear crown S-sweep, side relief channel,
     Lower Bridge front transition, Trigger Shroud teardrop guard, and Cantilevered L-Foot ergonomic S-curve!
  3) Generous rounded edge fillets (width 1.6-2.6 mm, segments=5-6, circular profile=0.5) on all polymer/rubber surfaces,
     plus R=4.5-6.5 mm high-segment rounded corners (segs=8-10) on truss windows, pockets, and buttpad heel/crown!
  4) Exact same canonical M4 envelope (23.52 x 3.75 x 11.70 cm) & 0-floater BVH audit!
"""
import math
from math import cos, sin, pi, tau
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\TelescopicStockUpgrade_20261221\Model_R2")
OUT_DIR.mkdir(parents=True, exist_ok=True)
STENCIL_DIR = Path(r"D:\FPS3D\FPSGAME\Work\TelescopicStockUpgrade_20261221\Model_R1\Stencils")
MASTER_BLEND = OUT_DIR / "VKT68S_Master_R2.blend"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = 'METRIC'
    sc.unit_settings.scale_length = 1.0


def new_obj(name, bm, mat=None, col=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()
    ob = bpy.data.objects.new(name, me)
    (col or bpy.context.scene.collection).objects.link(ob)
    if mat is not None:
        ob.data.materials.append(mat)
    return ob


def apply_bevel(ob, width, segs=5, angle_deg=26.0, clamp=True, profile=0.5):
    mod = ob.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segs
    mod.profile = profile
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(angle_deg)
    mod.harden_normals = False
    mod.use_clamp_overlap = clamp
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)


def apply_bool(target, cutter, op='DIFFERENCE', solver='EXACT'):
    mod = target.modifiers.new("Bool", 'BOOLEAN')
    mod.operation = op
    mod.solver = solver
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


def add_weighted_normals(ob):
    wn = ob.modifiers.new("WN", 'WEIGHTED_NORMAL')
    wn.mode = 'FACE_AREA'
    wn.keep_sharp = False
    wn.weight = 100
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=wn.name)


def cubic_bezier(p0, p1, p2, p3, n=12, include_end=False):
    pts = []
    denom = n if include_end else n
    count = n + 1 if include_end else n
    for i in range(count):
        t = i / denom
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def dedup_loop(pts, eps=0.05):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append(p)
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def rounded_loop_2d(pts, radii, segs=8):
    pts = dedup_loop(pts, 0.02)
    n = len(pts)
    out = []
    for i in range(n):
        p_prev = Vector(pts[(i - 1) % n])
        p_curr = Vector(pts[i])
        p_next = Vector(pts[(i + 1) % n])
        r = radii[i] if isinstance(radii, (list, tuple)) else radii
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1, l2 = v1.length, v2.length
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((p_curr.x, p_curr.y))
            continue
        u1, u2 = v1 / l1, v2 / l2
        dot = max(-0.999, min(0.999, u1.dot(u2)))
        ang = math.acos(dot)
        if abs(ang - pi) < 1e-3 or ang < 1e-3:
            out.append((p_curr.x, p_curr.y))
            continue
        tan_half = math.tan(ang * 0.5)
        d = min(r / tan_half, l1 * 0.46, l2 * 0.46)
        r_eff = d * tan_half
        t1 = p_curr + u1 * d
        t2 = p_curr + u2 * d
        bis = (u1 + u2)
        if bis.length < 1e-6:
            out.append((p_curr.x, p_curr.y))
            continue
        bis.normalize()
        ctr = p_curr + bis * (r_eff / math.sin(ang * 0.5))
        a1 = math.atan2(t1.y - ctr.y, t1.x - ctr.x)
        a2 = math.atan2(t2.y - ctr.y, t2.x - ctr.x)
        da = a2 - a1
        while da > pi:
            da -= tau
        while da < -pi:
            da += tau
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((ctr.x + r_eff * cos(a), ctr.y + r_eff * sin(a)))
    return dedup_loop(out, 0.04)


def make_box(name, x0, x1, y0, y1, z0, z1, mat=None, col=None):
    bm = bmesh.new()
    verts = [
        bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
        bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
        bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
        bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1)),
    ]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]:
        bm.faces.new([verts[i] for i in f])
    return new_obj(name, bm, mat, col)


def make_extruded_xz_poly(name, pts_xz, y0, y1, mat=None, col=None):
    pts_xz = dedup_loop(pts_xz, 0.04)
    bm = bmesh.new()
    n = len(pts_xz)
    v_lo = [bm.verts.new((x, y0, z)) for x, z in pts_xz]
    v_hi = [bm.verts.new((x, y1, z)) for x, z in pts_xz]
    bm.faces.new(list(reversed(v_lo)))
    bm.faces.new(v_hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    return new_obj(name, bm, mat, col)


def make_extruded_yz_poly(name, pts_yz, x0, x1, mat=None, col=None):
    pts_yz = dedup_loop(pts_yz, 0.04)
    bm = bmesh.new()
    n = len(pts_yz)
    v_lo = [bm.verts.new((x0, y, z)) for y, z in pts_yz]
    v_hi = [bm.verts.new((x1, y, z)) for y, z in pts_yz]
    bm.faces.new(list(reversed(v_lo)))
    bm.faces.new(v_hi)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v_lo[i], v_lo[j], v_hi[j], v_hi[i]))
    return new_obj(name, bm, mat, col)


def make_lathe_x(name, profile_xr, segs=64, y0=0.0, z0=0.0, mat=None, col=None):
    bm = bmesh.new()
    m = len(profile_xr)
    rings = []
    for x, r in profile_xr:
        if r <= 1e-5:
            rings.append([bm.verts.new((x, y0, z0))])
        else:
            rings.append([bm.verts.new((x, y0 + r * cos(k * tau / segs), z0 + r * sin(k * tau / segs))) for k in range(segs)])
    for i in range(m):
        j = (i + 1) % m
        r0, r1 = rings[i], rings[j]
        if len(r0) == 1 and len(r1) == 1:
            continue
        elif len(r0) == 1:
            c = r0[0]
            for k in range(segs):
                bm.faces.new((c, r1[k], r1[(k + 1) % segs]))
        elif len(r1) == 1:
            c = r1[0]
            for k in range(segs):
                bm.faces.new((r0[(k + 1) % segs], r0[k], c))
        else:
            for k in range(segs):
                kn = (k + 1) % segs
                bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    return new_obj(name, bm, mat, col)


def make_cyl_y(name, cx, cz, r, y0, y1, segs=48, mat=None, col=None):
    bm = bmesh.new()
    v0 = [bm.verts.new((cx + r * cos(k * tau / segs), y0, cz + r * sin(k * tau / segs))) for k in range(segs)]
    v1 = [bm.verts.new((cx + r * cos(k * tau / segs), y1, cz + r * sin(k * tau / segs))) for k in range(segs)]
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((v0[k], v0[kn], v1[kn], v1[k]))
    return new_obj(name, bm, mat, col)


def make_cyl_x(name, cy, cz, r, x0, x1, segs=48, mat=None, col=None):
    bm = bmesh.new()
    v0 = [bm.verts.new((x0, cy + r * cos(k * tau / segs), cz + r * sin(k * tau / segs))) for k in range(segs)]
    v1 = [bm.verts.new((x1, cy + r * cos(k * tau / segs), cz + r * sin(k * tau / segs))) for k in range(segs)]
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((v0[k], v0[kn], v1[kn], v1[k]))
    return new_obj(name, bm, mat, col)


def make_ring_y(name, cx, cz, r_in, r_out, y0, y1, segs=64, bev=0.55, mat=None, col=None):
    """Smooth rounded chamfered cylindrical ring along Y axis (arc-rounded outer rim!)."""
    bm = bmesh.new()
    b = min(bev, (r_out - r_in) * 0.40, abs(y1 - y0) * 0.40)
    ya, yb = min(y0, y1), max(y0, y1)
    # 2D cross-section with rounded outer edges
    raw = [(r_in, ya), (r_out, ya), (r_out, yb), (r_in, yb)]
    prof = rounded_loop_2d(raw, [0.15, b, b, b * 0.65], segs=4)
    rings = []
    for r, y in prof:
        rings.append([bm.verts.new((cx + r * cos(k * tau / segs), y, cz + r * sin(k * tau / segs))) for k in range(segs)])
    m = len(rings)
    for i in range(m):
        j = (i + 1) % m
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][kn], rings[j][kn], rings[j][k]))
    return new_obj(name, bm, mat, col)


def make_knurled_drum_y(name, cx, cz, r_base, knurl_amp, teeth, y0, y1, mat=None, col=None):
    bm = bmesh.new()
    segs = teeth * 4
    ya, yb = min(y0, y1), max(y0, y1)
    b = 0.65
    ys_r = [
        (ya, r_base - 0.65, 0.0),
        (ya + b * 0.5, r_base - 0.20, 0.6),
        (ya + b, r_base, 1.0),
        (yb - b, r_base, 1.0),
        (yb - b * 0.5, r_base - 0.20, 0.6),
        (yb, r_base - 0.65, 0.0),
    ]
    rings = []
    for y, rb, ka in ys_r:
        ring = []
        for k in range(segs):
            ang = k * tau / segs
            phase = k % 4
            dr = knurl_amp * (1.0 if phase in (1, 2) else -0.5) * ka
            r = rb + dr
            ring.append(bm.verts.new((cx + r * cos(ang), y, cz + r * sin(ang))))
        rings.append(ring)
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    for i in range(len(rings) - 1):
        for k in range(segs):
            kn = (k + 1) % segs
            bm.faces.new((rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]))
    return new_obj(name, bm, mat, col)


def make_torx_bolt_y(name, cx, cz, r_head, y_flush, side_sign, mat=None, col=None):
    y_in = y_flush - side_sign * 3.0
    y_out = y_flush + side_sign * 0.55
    ob = make_cyl_y(name, cx, cz, r_head, min(y_in, y_out), max(y_in, y_out), segs=28, mat=mat, col=col)
    apply_bevel(ob, min(0.42, r_head * 0.18), segs=3, angle_deg=35.0)
    y_s0 = y_out - side_sign * 1.15
    y_s1 = y_out + side_sign * 0.80
    cutter = make_cyl_y(name + "_sock", cx, cz, r_head * 0.52, min(y_s0, y_s1), max(y_s0, y_s1), segs=6)
    apply_bool(ob, cutter, 'DIFFERENCE', 'EXACT')
    return ob


def make_hex_bolt_x(name, cy, cz, r_head, x_flush, mat=None, col=None):
    ob = make_cyl_x(name, cy, cz, r_head, x_flush - 4.0, x_flush + 0.5, segs=28, mat=mat, col=col)
    apply_bevel(ob, 0.40, segs=3, angle_deg=35.0)
    cutter = make_cyl_x(name + "_sock", cy, cz, r_head * 0.54, x_flush - 1.1, x_flush + 1.2, segs=6)
    apply_bool(ob, cutter, 'DIFFERENCE', 'EXACT')
    return ob


def make_smooth_lofted_cheek_riser(name, mat=None, col=None):
    """Build a truly organic, G2-smooth ergonomic arched Cheek Riser (X = 117.0 .. 196.2 mm) via longitudinal lofting!
    ZERO flat 45-degree diagonal slices: smooth superellipse domed crown + graceful S-curve front ramp tapering
    flush into the buffer tube + smooth rounded rear lip!"""
    bm = bmesh.new()
    # Longitudinal stations along X (dense near curved front ramp & rounded rear edge!)
    xs = [
        117.2, 118.2, 119.6, 121.5, 123.8, 126.5, 129.6, 133.0, 136.8, 141.0,
        150.0, 165.0, 180.0, 190.5, 192.6, 194.2, 195.3, 196.0, 196.3,
    ]
    n_arch = 28  # smooth curved dome top across Y from -w to +w

    def smoothstep(edge0, edge1, x):
        t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
        return t * t * (3.0 - 2.0 * t)

    rings = []
    for x in xs:
        # Smooth S-curve elevation rise from front (117.2 -> 136.8) and gentle rounded rear shoulder drop (191.5 -> 196.3)
        t_front = smoothstep(117.2, 136.8, x)
        t_rear = smoothstep(196.3, 191.8, x)
        env = min(t_front, t_rear)

        # Crown height smoothly climbs from buffer-tube top (13.1 mm) up to ergonomic cheek crest (20.7 mm)
        z_top = 13.0 + 7.7 * env
        # Side skirt stays smoothly flush at Z=11.3mm along entire length (zero dark notch at front tip!)
        z_bot_side = 11.3
        # Inner core sits cleanly inside buffer tube/chassis (0 gap!)
        z_inner = 10.4
        # Lateral half-width softly tapers from 13.2 mm at front tip to full 16.3 mm along cheek body, easing at rear
        hw = 13.2 + 3.1 * smoothstep(117.2, 132.0, x) - 0.8 * (1.0 - t_rear)
        # Side vertical straight band height (holds crisp 0 +5 +10 +15 scale on Z=[12.0..17.2]!)
        z_shoulder = z_bot_side + max(0.35, (z_top - z_bot_side) * 0.56)

        pts = []
        # Left outer lower corner -> up left side -> continuous domed superellipse arch over top -> down right side -> inner base
        pts.append((-hw, z_bot_side))
        # Left side vertical flat up to shoulder
        pts.append((-hw, z_shoulder))
        # Smooth superellipse arch from angle pi (left shoulder) -> pi/2 (top crown) -> 0 (right shoulder)
        rx = hw
        rz = max(0.35, z_top - z_shoulder)
        for k in range(1, n_arch):
            ang = pi * (1.0 - k / n_arch)
            ca, sa = cos(ang), sin(ang)
            # Superellipse p=2.45 gives plump ergonomic molded-polymer cheek contour!
            py = -(abs(ca) ** (2.0 / 2.45)) * rx * (1.0 if ca < 0 else -1.0)
            pz = z_shoulder + (abs(sa) ** (2.0 / 2.45)) * rz
            pts.append((py, pz))
        pts.append((hw, z_shoulder))
        pts.append((hw, z_bot_side))
        # Underside return seated solidly inside chassis/tube
        pts.append((hw - 2.2, z_inner))
        pts.append((-(hw - 2.2), z_inner))

        rings.append([bm.verts.new((x, py, pz)) for py, pz in pts])

    # Cap front & rear ends and bridge all longitudinal rings
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    nr = len(rings[0])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(nr):
            kn = (k + 1) % nr
            bm.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    return new_obj(name, bm, mat, col)


# ==============================================================================
# PHYSICALLY CALIBRATED CYCLES PBR MATERIALS (4K BAKE READY!)
# ==============================================================================
def build_materials():
    mats = {}

    def load_img(fname):
        im = bpy.data.images.load(str(STENCIL_DIR / fname), check_existing=True)
        im.colorspace_settings.name = 'Non-Color'
        return im

    img_chassis_L = load_img("stencil_chassis_L.png")
    img_chassis_R = load_img("stencil_chassis_R.png")
    img_rail_L = load_img("stencil_rail_L.png")
    img_rail_R = load_img("stencil_rail_R.png")
    img_cheek_L = load_img("stencil_cheek_L.png")
    img_cheek_R = load_img("stencil_cheek_R.png")

    def base_mat(name):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        return m, nt, bsdf

    def add_stencil_overlay(nt, bsdf, base_col_sock, base_rgh_sock, img_L, img_R, x0, x1, z0, z1, y_abs_min, text_rgb=(0.56, 0.58, 0.60)):
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep_p = nt.nodes.new("ShaderNodeSeparateXYZ")
        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep_p.inputs["Vector"])
        nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])

        sub_x = nt.nodes.new("ShaderNodeMath"); sub_x.operation = 'SUBTRACT'; sub_x.inputs[1].default_value = x0
        nt.links.new(sep_p.outputs["X"], sub_x.inputs[0])
        div_x = nt.nodes.new("ShaderNodeMath"); div_x.operation = 'DIVIDE'; div_x.inputs[1].default_value = (x1 - x0)
        nt.links.new(sub_x.outputs["Value"], div_x.inputs[0])

        sub_z = nt.nodes.new("ShaderNodeMath"); sub_z.operation = 'SUBTRACT'; sub_z.inputs[1].default_value = z0
        nt.links.new(sep_p.outputs["Z"], sub_z.inputs[0])
        div_z = nt.nodes.new("ShaderNodeMath"); div_z.operation = 'DIVIDE'; div_z.inputs[1].default_value = (z1 - z0)
        nt.links.new(sub_z.outputs["Value"], div_z.inputs[0])

        comb = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(div_x.outputs["Value"], comb.inputs["X"])
        nt.links.new(div_z.outputs["Value"], comb.inputs["Y"])

        texL = nt.nodes.new("ShaderNodeTexImage"); texL.image = img_L; texL.extension = 'CLIP'
        texR = nt.nodes.new("ShaderNodeTexImage"); texR.image = img_R; texR.extension = 'CLIP'
        nt.links.new(comb.outputs["Vector"], texL.inputs["Vector"])
        nt.links.new(comb.outputs["Vector"], texR.inputs["Vector"])

        is_pos_y = nt.nodes.new("ShaderNodeMath"); is_pos_y.operation = 'GREATER_THAN'; is_pos_y.inputs[1].default_value = 0.0
        nt.links.new(sep_p.outputs["Y"], is_pos_y.inputs[0])
        t_pick = nt.nodes.new("ShaderNodeMix"); t_pick.data_type = 'FLOAT'
        nt.links.new(is_pos_y.outputs["Value"], t_pick.inputs["Factor"])
        nt.links.new(texL.outputs["Color"], t_pick.inputs["A"])
        nt.links.new(texR.outputs["Color"], t_pick.inputs["B"])

        abs_y = nt.nodes.new("ShaderNodeMath"); abs_y.operation = 'ABSOLUTE'
        nt.links.new(sep_p.outputs["Y"], abs_y.inputs[0])
        gt_y = nt.nodes.new("ShaderNodeMath"); gt_y.operation = 'GREATER_THAN'; gt_y.inputs[1].default_value = y_abs_min
        nt.links.new(abs_y.outputs["Value"], gt_y.inputs[0])

        abs_ny = nt.nodes.new("ShaderNodeMath"); abs_ny.operation = 'ABSOLUTE'
        nt.links.new(sep_n.outputs["Y"], abs_ny.inputs[0])
        gt_ny = nt.nodes.new("ShaderNodeMath"); gt_ny.operation = 'GREATER_THAN'; gt_ny.inputs[1].default_value = 0.55
        nt.links.new(abs_ny.outputs["Value"], gt_ny.inputs[0])

        gate = nt.nodes.new("ShaderNodeMath"); gate.operation = 'MULTIPLY'
        nt.links.new(gt_y.outputs["Value"], gate.inputs[0])
        nt.links.new(gt_ny.outputs["Value"], gate.inputs[1])

        mask = nt.nodes.new("ShaderNodeMath"); mask.operation = 'MULTIPLY'
        nt.links.new(t_pick.outputs["Result"], mask.inputs[0])
        nt.links.new(gate.outputs["Value"], mask.inputs[1])

        mask_s = nt.nodes.new("ShaderNodeMath"); mask_s.operation = 'MULTIPLY'; mask_s.inputs[1].default_value = 0.78
        nt.links.new(mask.outputs["Value"], mask_s.inputs[0])

        mix_c = nt.nodes.new("ShaderNodeMix"); mix_c.data_type = 'RGBA'
        mix_c.inputs["B"].default_value = (*text_rgb, 1.0)
        nt.links.new(mask_s.outputs["Value"], mix_c.inputs["Factor"])
        nt.links.new(base_col_sock, mix_c.inputs["A"])

        mix_r = nt.nodes.new("ShaderNodeMix"); mix_r.data_type = 'FLOAT'
        mix_r.inputs["B"].default_value = 0.42
        nt.links.new(mask_s.outputs["Value"], mix_r.inputs["Factor"])
        nt.links.new(base_rgh_sock, mix_r.inputs["A"])
        return mix_c.outputs["Result"], mix_r.outputs["Result"]

    def make_anodized_metal(name, base_rgb, edge_rgb, rgh_base, stencil_cfg=None):
        m, nt, bsdf = base_mat(name)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n1 = nt.nodes.new("ShaderNodeTexNoise")
        n1.inputs["Scale"].default_value = 900.0; n1.inputs["Detail"].default_value = 8.0; n1.inputs["Roughness"].default_value = 0.62
        nt.links.new(tc.outputs["Object"], n1.inputs["Vector"])
        n2 = nt.nodes.new("ShaderNodeTexNoise")
        n2.inputs["Scale"].default_value = 28.0; n2.inputs["Detail"].default_value = 4.0
        nt.links.new(tc.outputs["Object"], n2.inputs["Vector"])

        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bev = nt.nodes.new("ShaderNodeBevel"); bev.samples = 4; bev.inputs["Radius"].default_value = 0.0018
        dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = 'DOT_PRODUCT'
        nt.links.new(geom.outputs["Normal"], dot.inputs[0]); nt.links.new(bev.outputs["Normal"], dot.inputs[1])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        nt.links.new(dot.outputs["Value"], inv.inputs[1])
        mul_w = nt.nodes.new("ShaderNodeMath"); mul_w.operation = 'MULTIPLY'
        nt.links.new(inv.outputs["Value"], mul_w.inputs[0]); nt.links.new(n2.outputs["Fac"], mul_w.inputs[1])
        ramp_w = nt.nodes.new("ShaderNodeValToRGB")
        ramp_w.color_ramp.elements[0].position = 0.004; ramp_w.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp_w.color_ramp.elements[1].position = 0.045; ramp_w.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1)
        nt.links.new(mul_w.outputs["Value"], ramp_w.inputs["Fac"])

        col_mix = nt.nodes.new("ShaderNodeMix"); col_mix.data_type = 'RGBA'
        col_mix.inputs["A"].default_value = (*base_rgb, 1.0); col_mix.inputs["B"].default_value = (*edge_rgb, 1.0)
        nt.links.new(ramp_w.outputs["Color"], col_mix.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = max(0.18, rgh_base - 0.06)
        r_map.inputs["To Max"].default_value = min(0.75, rgh_base + 0.07)
        nt.links.new(n1.outputs["Fac"], r_map.inputs["Value"])
        r_edge = nt.nodes.new("ShaderNodeMix"); r_edge.data_type = 'FLOAT'; r_edge.inputs["B"].default_value = 0.24
        nt.links.new(ramp_w.outputs["Color"], r_edge.inputs["Factor"]); nt.links.new(r_map.outputs["Result"], r_edge.inputs["A"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.055; bump.inputs["Distance"].default_value = 0.00025
        nt.links.new(n1.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        c_out, r_out = col_mix.outputs["Result"], r_edge.outputs["Result"]
        if stencil_cfg is not None:
            c_out, r_out = add_stencil_overlay(nt, bsdf, c_out, r_out, *stencil_cfg)
        nt.links.new(c_out, bsdf.inputs["Base Color"]); nt.links.new(r_out, bsdf.inputs["Roughness"])
        bsdf.inputs["Metallic"].default_value = 0.88
        return m

    def make_polymer(name, base_rgb, grain_scale, bump_str, rgh_min, rgh_max, stencil_cfg=None):
        m, nt, bsdf = base_mat(name)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        n_fine = nt.nodes.new("ShaderNodeTexNoise")
        n_fine.inputs["Scale"].default_value = grain_scale; n_fine.inputs["Detail"].default_value = 10.0; n_fine.inputs["Roughness"].default_value = 0.68
        nt.links.new(tc.outputs["Object"], n_fine.inputs["Vector"])
        n_hand = nt.nodes.new("ShaderNodeTexNoise")
        n_hand.inputs["Scale"].default_value = 22.0; n_hand.inputs["Detail"].default_value = 4.0
        nt.links.new(tc.outputs["Object"], n_hand.inputs["Vector"])

        geom = nt.nodes.new("ShaderNodeNewGeometry")
        bev = nt.nodes.new("ShaderNodeBevel"); bev.samples = 4; bev.inputs["Radius"].default_value = 0.0024
        dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = 'DOT_PRODUCT'
        nt.links.new(geom.outputs["Normal"], dot.inputs[0]); nt.links.new(bev.outputs["Normal"], dot.inputs[1])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1.0
        nt.links.new(dot.outputs["Value"], inv.inputs[1])
        ramp_e = nt.nodes.new("ShaderNodeValToRGB")
        ramp_e.color_ramp.elements[0].position = 0.006; ramp_e.color_ramp.elements[0].color = (0, 0, 0, 1)
        ramp_e.color_ramp.elements[1].position = 0.055; ramp_e.color_ramp.elements[1].color = (0.45, 0.45, 0.45, 1)
        nt.links.new(inv.outputs["Value"], ramp_e.inputs["Fac"])

        c_var = nt.nodes.new("ShaderNodeMix"); c_var.data_type = 'RGBA'
        c_var.inputs["A"].default_value = (*base_rgb, 1.0)
        c_var.inputs["B"].default_value = (base_rgb[0] * 1.45, base_rgb[1] * 1.45, base_rgb[2] * 1.45, 1.0)
        nt.links.new(ramp_e.outputs["Color"], c_var.inputs["Factor"])

        r_map = nt.nodes.new("ShaderNodeMapRange")
        r_map.inputs["To Min"].default_value = rgh_min; r_map.inputs["To Max"].default_value = rgh_max
        nt.links.new(n_hand.outputs["Fac"], r_map.inputs["Value"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str; bump.inputs["Distance"].default_value = 0.00035
        nt.links.new(n_fine.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

        c_out, r_out = c_var.outputs["Result"], r_map.outputs["Result"]
        if stencil_cfg is not None:
            c_out, r_out = add_stencil_overlay(nt, bsdf, c_out, r_out, *stencil_cfg)
        nt.links.new(c_out, bsdf.inputs["Base Color"]); nt.links.new(r_out, bsdf.inputs["Roughness"])
        bsdf.inputs["Metallic"].default_value = 0.03
        bsdf.inputs["Specular IOR Level"].default_value = 0.46
        return m

    mats["Metal_Gunmetal"] = make_anodized_metal("M_VKT_Metal_Gunmetal", (0.025, 0.028, 0.033), (0.14, 0.15, 0.16), 0.34)
    mats["Metal_Rail6Pos"] = make_anodized_metal(
        "M_VKT_Metal_Rail6Pos", (0.020, 0.023, 0.027), (0.12, 0.13, 0.14), 0.36,
        stencil_cfg=(img_rail_L, img_rail_R, 0.035, 0.085, -0.0172, -0.0104, 0.0108, (0.56, 0.58, 0.60)),
    )
    mats["Metal_DarkHub"] = make_anodized_metal("M_VKT_Metal_DarkHub", (0.015, 0.017, 0.021), (0.11, 0.12, 0.13), 0.31)
    mats["Metal_BronzePVD"] = make_anodized_metal("M_VKT_Metal_BronzePVD", (0.155, 0.098, 0.052), (0.30, 0.20, 0.11), 0.28)
    mats["Metal_Steel"] = make_anodized_metal("M_VKT_Metal_Steel", (0.18, 0.19, 0.205), (0.38, 0.40, 0.42), 0.25)

    mats["Polymer_Chassis"] = make_polymer(
        "M_VKT_Polymer_Chassis", (0.011, 0.0125, 0.015), 1450.0, 0.12, 0.48, 0.62,
        stencil_cfg=(img_chassis_L, img_chassis_R, 0.122, 0.224, 0.0046, 0.0106, 0.0144, (0.58, 0.60, 0.62)),
    )
    mats["Polymer_Truss"] = make_polymer("M_VKT_Polymer_Truss", (0.009, 0.0105, 0.0125), 1550.0, 0.13, 0.50, 0.64)
    mats["Polymer_CheekStipple"] = make_polymer(
        "M_VKT_Polymer_CheekStipple", (0.013, 0.0145, 0.017), 2600.0, 0.45, 0.62, 0.76,
        stencil_cfg=(img_cheek_L, img_cheek_R, 0.140, 0.192, 0.0120, 0.0170, 0.0140, (0.60, 0.62, 0.64)),
    )
    mats["Rubber_Buttpad"] = make_polymer("M_VKT_Rubber_Buttpad", (0.007, 0.008, 0.0095), 1950.0, 0.22, 0.74, 0.88)
    return mats


# ==============================================================================
# BUILD SMOOTH-ARC, PLUSH-FILLETED VKT-68S MODEL R2
# ==============================================================================
def build_geometry(mats):
    col = bpy.data.collections.new("VKT68S_Master_R2")
    bpy.context.scene.collection.children.link(col)
    parts = []

    # 1. FRONT COLLAR + CASTLE NUT + ENDPLATE (smoother arc-rounded transitions along profile!)
    raw_collar = [
        (7.0, 10.6), (7.6, 10.2), (16.2, 10.2), (16.2, 0.0), (33.5, 0.0),
        (33.5, 14.5), (32.8, 14.9), (28.0, 14.9), (27.4, 14.2),
        (26.8, 14.8), (18.6, 14.8), (18.0, 14.0),
        (17.4, 14.4), (15.8, 14.4), (15.2, 13.8), (11.2, 13.8),
        (10.4, 14.7), (7.7, 14.7), (7.0, 14.0),
    ]
    collar_prof = rounded_loop_2d(
        raw_collar,
        [0.4, 0.4, 0.3, 0.0, 0.0, 0.5, 0.7, 0.7, 0.5, 0.7, 0.7, 0.5, 0.5, 0.5, 0.5, 0.5, 0.7, 0.8, 0.6],
        segs=4
    )
    collar = make_lathe_x("01_FrontCollar_CastleNut", collar_prof, segs=64, mat=mats["Metal_Gunmetal"], col=col)
    for k in range(6):
        ang = k * (tau / 6.0) + math.radians(15.0)
        nc = make_box(f"_cn_{k}", 18.2, 22.8, -1.7, 1.7, 12.9, 16.5)
        apply_bevel(nc, 0.45, segs=3, angle_deg=35.0)
        nc.rotation_euler = (ang, 0.0, 0.0)
        bpy.context.view_layer.update()
        apply_bool(collar, nc, 'DIFFERENCE', 'EXACT')
    add_weighted_normals(collar)
    parts.append(collar)

    # 2. FRONT ENDPLATE LOWER PIERCED SLING LOOP (smooth continuous teardrop arc!)
    lug_pts = (
        [(-8.6, -10.5), (8.6, -10.5)]
        + cubic_bezier((8.6, -13.0), (8.6, -24.0), (7.4, -33.2), (0.0, -33.2), n=12)
        + cubic_bezier((0.0, -33.2), (-7.4, -33.2), (-8.6, -24.0), (-8.6, -13.0), n=12)
    )
    sling_lug = make_extruded_yz_poly("02_FrontSlingEyelet", lug_pts, 27.8, 33.2, mat=mats["Metal_DarkHub"], col=col)
    hole = make_cyl_x("_shole", 0.0, -24.0, 5.1, 26.0, 35.0, segs=40)
    apply_bool(sling_lug, hole, 'DIFFERENCE', 'EXACT')
    apply_bevel(sling_lug, 1.15, segs=5, angle_deg=26.0)
    add_weighted_normals(sling_lug)
    parts.append(sling_lug)

    # 3. EXPOSED CNC BUFFER TUBE (64-seg smooth cylinder + rounded pill vents)
    tube = make_cyl_x("03_BufferTube_CNC", 0.0, 0.0, 13.4, 31.0, 228.5, segs=64, mat=mats["Metal_Gunmetal"], col=col)
    for side in (-1, 1):
        flute = make_box(f"_tf_{side}", 39.5, 96.0, side * 7.8 - 1.6, side * 7.8 + 1.6, 10.6, 15.0)
        apply_bevel(flute, 0.9, segs=4, angle_deg=35.0)
        apply_bool(tube, flute, 'DIFFERENCE', 'EXACT')
    for idx in range(6):
        sx = 43.5 + idx * 8.5
        slot = make_box(f"_tv_{idx}", sx - 2.3, sx + 2.3, -3.2, 3.2, 12.1, 15.5)
        apply_bevel(slot, 0.9, segs=4, angle_deg=35.0)
        apply_bool(tube, slot, 'DIFFERENCE', 'EXACT')
    apply_bevel(tube, 0.45, segs=3, angle_deg=30.0)
    add_weighted_normals(tube)
    parts.append(tube)

    # 4. EXPOSED LOWER 6-POSITION CNC INDEXING RAIL (rounded bottom chamfers)
    rail_prof_yz = rounded_loop_2d(
        [(-11.6, -8.5), (11.6, -8.5), (11.6, -17.4), (9.0, -17.4), (9.0, -21.8), (-9.0, -21.8), (-9.0, -17.4), (-11.6, -17.4)],
        [0.4, 0.4, 1.0, 0.7, 1.3, 1.3, 0.7, 1.0], segs=5
    )
    rail = make_extruded_yz_poly("04_IndexRail_6Pos", rail_prof_yz, 33.2, 110.0, mat=mats["Metal_Rail6Pos"], col=col)
    for idx in range(6):
        dx = 40.0 + idx * 8.0
        notch = make_box(f"_rn_{idx}", dx - 1.5, dx + 1.5, -10.5, 10.5, -23.0, -19.2)
        apply_bevel(notch, 0.35, segs=2, angle_deg=35.0)
        apply_bool(rail, notch, 'DIFFERENCE', 'EXACT')
    apply_bevel(rail, 0.55, segs=3, angle_deg=30.0)
    add_weighted_normals(rail)
    parts.append(rail)

    # ------------------------------------------------------------------
    # 5. SLIDING MAIN POLYMER CHASSIS BEAM — SMOOTH FLOWING ARCS & PLUSH FILLETS!
    # Replaces EVERY hard angled chamfer with flowing Bezier S-curves and generous R=4.5..7mm arcs!
    # ------------------------------------------------------------------
    chassis_xz = (
        # Front curved wrap nose: smooth rounded bottom -> front face -> smooth arc up onto tube shoulder
        cubic_bezier((91.5, -22.8), (85.0, -22.8), (85.0, -19.5), (85.0, -14.0), n=10)
        + cubic_bezier((85.0,  2.5), (85.0,   9.6), (88.0,   9.6), (94.0,   9.6), n=10)
        + cubic_bezier((112.0, 9.6), (118.0,  9.6), (119.5, 11.8), (125.0, 11.8), n=8)
        # Smooth graceful S-curve sweep up to rear crown (NO straight 45-deg cut!)
        + cubic_bezier((193.5, 11.8), (199.0, 11.8), (199.5, 19.6), (206.0, 19.6), n=12)
        # Rear crown top edge softly curving into buttpad backing plate
        + [(227.2, 19.6)]
        + cubic_bezier((227.2, 19.6), (229.6, 19.6), (229.6, 18.8), (229.6, 17.2), n=6)
        + [(229.6, -20.2)]
        # Smooth underside S-curve transition from rear bridge zone to front locking hub
        + cubic_bezier((138.0, -20.2), (131.0, -20.2), (129.0, -22.8), (122.0, -22.8), n=10)
    )
    chassis = make_extruded_xz_poly("05_MainPolymerChassis", chassis_xz, -15.5, 15.5, mat=mats["Polymer_Chassis"], col=col)

    # Smooth Bezier-stepped horizontal side relief channel + pill-rounded front recess pocket!
    for side in (-1, 1):
        ch_pts = (
            cubic_bezier((126.0, -4.0), (126.0, -8.5), (128.5, -8.5), (132.5, -8.5), n=8)
            # Smooth S-curve dip from Z=-8.5 down to Z=-11.0 (NO sharp angled kink!)
            + cubic_bezier((181.0, -8.5), (189.0, -8.5), (191.0, -11.0), (199.0, -11.0), n=10)
            + cubic_bezier((217.5, -11.0), (222.5, -11.0), (222.5, -9.0), (222.5, -5.5), n=8)
            + cubic_bezier((222.5, -1.8), (222.5, 2.0), (219.5, 2.0), (215.5, 2.0), n=8)
            + cubic_bezier((132.5, 2.0), (126.0, 2.0), (126.0, 0.0), (126.0, -4.0), n=8)
        )
        y_in, y_out = side * 13.3, side * 17.5
        c_cut = make_extruded_xz_poly(f"_ch_cut_{side}", ch_pts, min(y_in, y_out), max(y_in, y_out))
        apply_bool(chassis, c_cut, 'DIFFERENCE', 'EXACT')

        # Plush pill-rounded front wrap pocket (R=3.0mm, segs=8!)
        fp_pts = rounded_loop_2d([(89.0, -4.5), (97.5, -4.5), (97.5, 5.0), (89.0, 5.0)], [2.8]*4, segs=8)
        f_cut = make_extruded_xz_poly(f"_fp_cut_{side}", fp_pts, min(side * 14.1, side * 17.5), max(side * 14.1, side * 17.5))
        apply_bool(chassis, f_cut, 'DIFFERENCE', 'EXACT')

        p_cut = make_cyl_y(f"_cp_{side}", 219.5, 15.4, 3.0, min(side * 13.8, side * 17.5), max(side * 13.8, side * 17.5), segs=28)
        apply_bool(chassis, p_cut, 'DIFFERENCE', 'EXACT')

    # Plush ergonomic rounded edge bevels (2.0mm, 5 segments, smooth circular arc!)
    apply_bevel(chassis, 2.0, segs=5, angle_deg=24.0)
    add_weighted_normals(chassis)
    parts.append(chassis)

    # ------------------------------------------------------------------
    # 6. LOFTED G2-SMOOTH ORGANIC CHEEK RISER SADDLE (ZERO 45-DEG CUTS!)
    # ------------------------------------------------------------------
    cheek = make_smooth_lofted_cheek_riser("06_CheekRiser_Saddle", mat=mats["Polymer_CheekStipple"], col=col)
    add_weighted_normals(cheek)
    parts.append(cheek)

    # ------------------------------------------------------------------
    # 7-10. LOCKING HUB + PLUSH MOLDED POLYMER BOSS + 48-TOOTH KNURLED DRUM + DUAL BRONZE RINGS
    # ------------------------------------------------------------------
    hx, hz = 109.5, -10.5
    hub_shroud = make_cyl_y("07_LockHub_PolymerShroud", hx, hz, 16.2, -16.9, 16.9, segs=64, mat=mats["Polymer_Truss"], col=col)
    apply_bevel(hub_shroud, 2.5, segs=6, angle_deg=26.0)
    add_weighted_normals(hub_shroud)
    parts.append(hub_shroud)

    for side, tag in ((-1, "L"), (1, "R")):
        drum = make_knurled_drum_y(f"08_LockHub_KnurledDrum_{tag}", hx, hz, 13.6, 0.40, 48, side * 15.2, side * 18.2, mat=mats["Metal_DarkHub"], col=col)
        add_weighted_normals(drum)
        parts.append(drum)

        br_out = make_ring_y(f"09_LockHub_BronzeRingOut_{tag}", hx, hz, 11.2, 13.2, side * 16.8, side * 18.75, segs=64, bev=0.65, mat=mats["Metal_BronzePVD"], col=col)
        add_weighted_normals(br_out)
        parts.append(br_out)

        br_in = make_ring_y(f"09_LockHub_BronzeRingIn_{tag}", hx, hz, 8.6, 9.5, side * 17.0, side * 18.25, segs=48, bev=0.30, mat=mats["Metal_BronzePVD"], col=col)
        add_weighted_normals(br_in)
        parts.append(br_in)

        cap = make_cyl_y(f"10_LockHub_CenterCap_{tag}", hx, hz, 11.4, min(side * 15.6, side * 17.85), max(side * 15.6, side * 17.85), segs=48, mat=mats["Metal_DarkHub"], col=col)
        apply_bevel(cap, 0.60, segs=4, angle_deg=30.0)
        add_weighted_normals(cap)
        parts.append(cap)

    # ------------------------------------------------------------------
    # 11-13. SMOOTH TEARDROP RELEASE TRIGGER SHROUD + PADDLE + ROUNDED BRONZE FRICTION TAB
    # ------------------------------------------------------------------
    shroud_xz = (
        [(93.5, -19.5), (115.0, -19.5)]
        + cubic_bezier((115.0, -21.0), (114.5, -28.0), (109.5, -37.2), (101.5, -37.2), n=12)
        + cubic_bezier((101.5, -37.2), (94.0, -37.2), (93.0, -31.5), (93.0, -25.0), n=10)
    )
    rel_shroud = make_extruded_xz_poly("11_ReleaseShroud_Polymer", shroud_xz, -11.2, 11.2, mat=mats["Polymer_Truss"], col=col)
    cav = make_box("_rcav", 90.0, 99.5, -7.2, 7.2, -35.0, -21.5)
    apply_bevel(cav, 1.4, segs=4, angle_deg=35.0)
    apply_bool(rel_shroud, cav, 'DIFFERENCE', 'EXACT')
    for side in (-1, 1):
        cs = make_cyl_y(f"_rcs_{side}", 102.5, -31.0, 3.2, min(side * 9.8, side * 13.0), max(side * 9.8, side * 13.0), segs=28)
        apply_bool(rel_shroud, cs, 'DIFFERENCE', 'EXACT')
    apply_bevel(rel_shroud, 1.65, segs=5, angle_deg=24.0)
    add_weighted_normals(rel_shroud)
    parts.append(rel_shroud)

    pad_xz = rounded_loop_2d(
        [(90.2, -23.0), (100.5, -23.0), (100.5, -33.2), (92.5, -34.2), (89.5, -30.0)],
        [2.0, 1.2, 1.8, 2.8, 2.5], segs=6
    )
    rel_paddle = make_extruded_xz_poly("12_ReleasePaddle_Metal", pad_xz, -6.5, 6.5, mat=mats["Metal_DarkHub"], col=col)
    for k in range(4):
        gz = -25.2 - k * 2.2
        gc = make_box(f"_rg_{k}", 88.0, 91.2, -7.5, 7.5, gz - 0.42, gz + 0.42)
        apply_bool(rel_paddle, gc, 'DIFFERENCE', 'EXACT')
    apply_bevel(rel_paddle, 0.55, segs=3, angle_deg=30.0)
    add_weighted_normals(rel_paddle)
    parts.append(rel_paddle)

    tab_xz = rounded_loop_2d(
        [(85.8, -22.2), (96.0, -21.0), (96.0, -25.2), (87.2, -25.8)],
        [1.8, 1.0, 1.0, 1.8], segs=6
    )
    fric_tab = make_extruded_xz_poly("13_FrictionLockTab_Bronze", tab_xz, -7.6, 7.6, mat=mats["Metal_BronzePVD"], col=col)
    apply_bevel(fric_tab, 0.85, segs=4, angle_deg=28.0)
    add_weighted_normals(fric_tab)
    parts.append(fric_tab)

    # ------------------------------------------------------------------
    # 14-15. SMOOTH BEZIER LOWER BRIDGE + FLOWING S-CURVE CANTILEVERED L-FOOT TRUSS!
    # ZERO polygonal kinks or hard straight cuts!
    # ------------------------------------------------------------------
    # Lower bottom to Z=-34.0mm so QD bore bottom (-32.0mm) has 2.0mm solid wall clearance for clean 1.65mm 5-seg bevel!
    bridge_xz = (
        [(135.5, -19.0), (229.6, -19.0), (229.6, -34.0), (147.0, -34.0)]
        + cubic_bezier((147.0, -34.0), (139.0, -34.0), (135.5, -27.5), (135.5, -19.0), n=12)
    )
    bridge = make_extruded_xz_poly("14_LowerBridge_Polymer", bridge_xz, -14.8, 14.8, mat=mats["Polymer_Truss"], col=col)
    for side in (-1, 1):
        for bx in (152.5, 219.5):
            bc = make_cyl_y(f"_bcs_{side}_{bx}", bx, -26.0, 3.6, min(side * 13.0, side * 16.5), max(side * 13.0, side * 16.5), segs=28)
            apply_bool(bridge, bc, 'DIFFERENCE', 'EXACT')
        qdc = make_cyl_y(f"_qdc_{side}", 194.5, -26.0, 6.2, min(side * 11.5, side * 16.5), max(side * 11.5, side * 16.5), segs=40)
        apply_bool(bridge, qdc, 'DIFFERENCE', 'EXACT')
    apply_bevel(bridge, 1.55, segs=5, angle_deg=24.0)
    add_weighted_normals(bridge)
    parts.append(bridge)

    # Flowing S-curve Cantilevered L-Foot profile — top extends solidly into bridge (Z=-26.5mm, zero hairline undercut!)
    lfoot_xz = (
        [(170.5, -26.5), (229.6, -26.5), (229.6, -96.4), (197.0, -96.4)]
        # Smooth rounded lower heel toe curving smoothly up into lower front grip slope
        + cubic_bezier((197.0, -96.4), (190.0, -96.4), (187.5, -91.0), (184.0, -83.5), n=10)
        # Smooth convex finger swell around (177.5, -67)
        + cubic_bezier((184.0, -83.5), (180.0, -75.0), (177.0, -69.0), (179.0, -62.0), n=10)
        # Graceful concave palm curve flowing smoothly up into the horizontal lower bridge!
        + cubic_bezier((179.0, -62.0), (182.0, -53.0), (185.5, -49.0), (182.0, -42.0), n=10)
        + cubic_bezier((182.0, -42.0), (178.5, -35.0), (173.5, -31.5), (170.5, -26.5), n=8)
    )
    lfoot = make_extruded_xz_poly("15_LFoot_TrussFrame", lfoot_xz, -13.8, 13.8, mat=mats["Polymer_Truss"], col=col)

    # Lush rounded triangular truss recess (R=4.8mm, segs=8!) & pierced inner window (R=3.6mm, segs=8!)
    tri_recess = rounded_loop_2d(
        [(188.0, -37.2), (210.2, -37.2), (210.2, -77.5), (195.2, -72.8)],
        [4.5, 4.5, 4.8, 5.2], segs=8
    )
    for side in (-1, 1):
        tr_cut = make_extruded_xz_poly(f"_tr_rec_{side}", tri_recess, min(side * 8.2, side * 16.0), max(side * 8.2, side * 16.0))
        apply_bool(lfoot, tr_cut, 'DIFFERENCE', 'EXACT')

    tri_thru = rounded_loop_2d(
        [(192.4, -41.4), (206.4, -41.4), (206.4, -71.0), (197.4, -67.8)],
        [3.4, 3.4, 3.6, 3.8], segs=8
    )
    t_thru_cut = make_extruded_xz_poly("_tr_thru", tri_thru, -16.0, 16.0)
    apply_bool(lfoot, t_thru_cut, 'DIFFERENCE', 'EXACT')

    # Smooth stadium pill vertical 1.25" sling slot (full semicircular ends, segs=10!)
    slot_pts = rounded_loop_2d(
        [(214.6, -37.5), (220.6, -37.5), (220.6, -79.5), (214.6, -79.5)],
        [2.95, 2.95, 2.95, 2.95], segs=10
    )
    s_cut = make_extruded_xz_poly("_sling_slot", slot_pts, -16.0, 16.0)
    apply_bool(lfoot, s_cut, 'DIFFERENCE', 'EXACT')

    eyeh = make_cyl_y("_eyeh", 211.5, -88.5, 3.6, -16.0, 16.0, segs=32)
    apply_bool(lfoot, eyeh, 'DIFFERENCE', 'EXACT')

    # 8 smoothly beveled horizontal bag-rider grip serrations cleanly nested on the curved front grip slope
    for k in range(8):
        sz = -67.2 - k * 2.95
        t_s = max(0.0, min(1.0, (sz - (-66.0)) / (-90.0 - (-66.0))))
        sx_front = 177.5 + t_s * 9.5
        serr = make_box(f"_serr_{k}", sx_front - 3.5, sx_front + 2.2, -15.5, 15.5, sz - 0.62, sz + 0.62)
        apply_bevel(serr, 0.28, segs=2, angle_deg=35.0)
        apply_bool(lfoot, serr, 'DIFFERENCE', 'EXACT')

    # Plush ergonomic rounded edge bevel across entire L-foot truss (1.75mm, 5 segments!)
    apply_bevel(lfoot, 1.75, segs=5, angle_deg=24.0)
    add_weighted_normals(lfoot)
    parts.append(lfoot)

    lanyard_ring = make_ring_y("15b_LanyardBushing_Steel", 211.5, -88.5, 3.2, 4.6, -14.1, 14.1, segs=36, bev=0.50, mat=mats["Metal_Steel"], col=col)
    add_weighted_normals(lanyard_ring)
    parts.append(lanyard_ring)

    # 16-17. AMBIDEXTROUS FLUSH QD SLING CUP + ROUNDED BRONZE PVD COLLAR
    for side, tag in ((-1, "L"), (1, "R")):
        qd_br = make_ring_y(f"17_QDSlingCollar_Bronze_{tag}", 194.5, -26.0, 4.7, 6.3, side * 11.4, side * 15.20, segs=44, bev=0.50, mat=mats["Metal_BronzePVD"], col=col)
        add_weighted_normals(qd_br)
        parts.append(qd_br)

        qd_cup = make_ring_y(f"16_QDSlingCup_Steel_{tag}", 194.5, -26.0, 4.0, 4.85, side * 9.0, side * 15.05, segs=40, bev=0.30, mat=mats["Metal_Steel"], col=col)
        add_weighted_normals(qd_cup)
        parts.append(qd_cup)

    qd_core = make_cyl_y("16b_QDSlingCore_Steel", 194.5, -26.0, 4.5, -9.8, 9.8, segs=32, mat=mats["Metal_DarkHub"], col=col)
    add_weighted_normals(qd_core)
    parts.append(qd_core)

    # 18. PRECISION RECESSED TORX T15 FASTENERS
    for bname, bx, bz, br, by_abs in [
        ("ReleasePivot", 102.5, -31.0, 2.75, 10.6),
        ("BridgeFront",  152.5, -26.0, 3.05, 13.8),
        ("BridgeRear",   219.5, -26.0, 3.05, 13.8),
        ("CrownRear",    219.5,  15.4, 2.55, 14.6),
    ]:
        for side, tag in ((-1, "L"), (1, "R")):
            bt = make_torx_bolt_y(f"18_Torx_{bname}_{tag}", bx, bz, br, side * by_abs, side, mat=mats["Metal_Steel"], col=col)
            add_weighted_normals(bt)
            parts.append(bt)

    # ------------------------------------------------------------------
    # 19-20. CNC BACKING PLATE + PLUSH ROUNDED CONTOURED CHEVRON RUBBER RECOIL BUTTPAD
    # ------------------------------------------------------------------
    # Backing plate tucked neatly 1.2mm inside rubber buttpad top/heel curve (zero peeking metal sliver at heel!)
    plate_yz = rounded_loop_2d(
        [(-15.0, 18.4), (15.0, 18.4), (15.0, -22.0), (14.2, -32.0), (13.4, -94.4), (-13.4, -94.4), (-14.2, -32.0), (-15.0, -22.0)],
        [6.2, 6.2, 3.0, 3.0, 6.4, 6.4, 3.0, 3.0], segs=8
    )
    bplate = make_extruded_yz_poly("19_Buttpad_BackingPlate", plate_yz, 228.4, 231.5, mat=mats["Metal_DarkHub"], col=col)
    apply_bevel(bplate, 0.75, segs=3, angle_deg=30.0)
    add_weighted_normals(bplate)
    parts.append(bplate)

    # Plush generously rounded ergonomic rubber recoil pad (R=8mm top/bottom curves, 2.5mm 5-seg shoulder rim!)
    pad_yz = rounded_loop_2d(
        [(-16.6, 19.6), (16.6, 19.6), (16.6, -24.0), (15.4, -96.0), (-15.4, -96.0), (-16.6, -24.0)],
        [7.8, 7.8, 4.5, 8.2, 8.2, 4.5], segs=10
    )
    buttpad = make_extruded_yz_poly("20_Buttpad_RubberChevron", pad_yz, 231.2, 242.2, mat=mats["Rubber_Buttpad"], col=col)

    conc_cut = make_cyl_y("_pconc", 247.8, -38.0, 9.0, -20.0, 20.0, segs=56)
    conc_cut.scale = (0.85, 1.0, 4.8)
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = conc_cut
    bpy.ops.object.transform_apply(scale=True)
    apply_bool(buttpad, conc_cut, 'DIFFERENCE', 'EXACT')

    for k in range(14):
        cz = 11.0 - k * 7.5
        for side in (-1, 1):
            y_lo, y_hi = (0.0, 14.0) if side > 0 else (-14.0, 0.0)
            g = make_box(f"_chev_{k}_{side}", 238.8, 244.5, y_lo, y_hi, -0.92, 0.92)
            g.rotation_euler = (math.radians(-26.0 * side), 0.0, 0.0)
            g.location = (0.0, 0.0, cz)
            bpy.context.view_layer.update()
            apply_bool(buttpad, g, 'DIFFERENCE', 'EXACT')

    for bz in (3.5, -82.0):
        bcut = make_cyl_x(f"_bp_b_{bz}", 0.0, bz, 4.2, 237.2, 245.0, segs=28)
        apply_bool(buttpad, bcut, 'DIFFERENCE', 'EXACT')

    # Plush rounded rubber outer perimeter rim!
    apply_bevel(buttpad, 2.35, segs=5, angle_deg=30.0)
    add_weighted_normals(buttpad)
    parts.append(buttpad)

    for bz, btag in ((3.5, "Top"), (-82.0, "Bot")):
        rb = make_hex_bolt_x(f"18_ButtpadHex_{btag}", 0.0, bz, 3.1, 238.4, mat=mats["Metal_Steel"], col=col)
        add_weighted_normals(rb)
        parts.append(rb)

    return col, parts


def audit_zero_floaters_mm(parts):
    islands = []
    for o in parts:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.transform(o.matrix_world)
        vis = set(); idx = 0
        for v in bm.verts:
            if v.index in vis:
                continue
            stack = [v]; comp = []; vis.add(v.index)
            while stack:
                cur = stack.pop(); comp.append(cur)
                for e in cur.link_edges:
                    ov = e.other_vert(cur)
                    if ov.index not in vis:
                        vis.add(ov.index); stack.append(ov)
            fset = set()
            for c in comp:
                for f in c.link_faces:
                    fset.add(f)
            vco = [c.co.copy() for c in comp]
            vmap = {c.index: i for i, c in enumerate(comp)}
            polys = [[vmap[lv.index] for lv in f.verts] for f in fset]
            bmin = (min(c.x for c in vco), min(c.y for c in vco), min(c.z for c in vco))
            bmax = (max(c.x for c in vco), max(c.y for c in vco), max(c.z for c in vco))
            islands.append((o.name, idx, vco, bmin, bmax, BVHTree.FromPolygons(vco, polys)))
            idx += 1
        bm.free()

    floaters = []
    for i, (nm, idx, vco, bmin, bmax, bvh) in enumerate(islands):
        best = 9999.0
        for j, (nm2, idx2, vco2, bmin2, bmax2, bvh2) in enumerate(islands):
            if i == j:
                continue
            dx = max(0.0, bmin[0] - bmax2[0], bmin2[0] - bmax[0])
            dy = max(0.0, bmin[1] - bmax2[1], bmin2[1] - bmax[1])
            dz = max(0.0, bmin[2] - bmax2[2], bmin2[2] - bmax[2])
            if dx * dx + dy * dy + dz * dz >= best * best:
                continue
            if bvh.overlap(bvh2):
                best = 0.0
                break
            for c in vco:
                _, _, _, d = bvh2.find_nearest(c)
                if d is not None and d < best:
                    best = d
        if best > 0.25:
            floaters.append((best, nm, idx, len(vco)))
    print(f"VKT68S_R2_BVH_AUDIT: parts={len(parts)} islands={len(islands)} floaters(>0.25mm)={len(floaters)}")
    for d, nm, idx, nv in floaters:
        print(f"  FLOATER d={d:.3f}mm {nm} isl#{idx} verts={nv}")
    assert len(floaters) == 0, f"Detected {len(floaters)} floating islands!"


def scale_parts_mm_to_meters(parts):
    M = Matrix.Scale(0.001, 4)
    total_v = total_f = 0
    xs, ys, zs = [], [], []
    for o in parts:
        o.data.transform(M)
        o.data.update()
        total_v += len(o.data.vertices); total_f += len(o.data.polygons)
        for v in o.data.vertices:
            xs.append(v.co.x); ys.append(v.co.y); zs.append(v.co.z)
    print(
        f"VKT68S_R2_METERS: parts={len(parts)} verts={total_v} polys={total_f} | "
        f"X=[{min(xs):.4f},{max(xs):.4f}]m ({(max(xs)-min(xs))*100:.2f}cm) "
        f"Y=[{min(ys):.4f},{max(ys):.4f}]m ({(max(ys)-min(ys))*100:.2f}cm) "
        f"Z=[{min(zs):.4f},{max(zs):.4f}]m ({(max(zs)-min(zs))*100:.2f}cm)"
    )


def main():
    clear_scene()
    mats = build_materials()
    col, parts = build_geometry(mats)
    audit_zero_floaters_mm(parts)
    scale_parts_mm_to_meters(parts)
    bpy.ops.wm.save_as_mainfile(filepath=str(MASTER_BLEND))
    print("SAVED_MASTER_R2:", MASTER_BLEND)


if __name__ == "__main__":
    main()
