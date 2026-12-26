r"""Shared CAD & ESR-24M / AEGIS-74MC Calibrated Cycles Material Utilities for PHANTOM-SL Rear Grip (Concept R2).

Coordinate Convention (100% synced with M4A1 Hero Grip & all 12 FPSGAME firearms):
  UE mm:      +X = Left (Port),  +Y = Forward (Muzzle/Trigger),  +Z = Up (Receiver)
  Blender m:  x_b = x_ue * 0.001,  y_b = -y_ue * 0.001,  z_b = z_ue * 0.001
"""
import math
from pathlib import Path
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

S = 0.001  # mm -> m


def u2b(x, y, z):
    return Vector((x * S, -y * S, z * S))


def ensure_col(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def finish_mesh(me, ob, col, mat, smooth_deg=28.0, weighted=True):
    if mat is not None:
        if len(me.materials) == 0:
            me.materials.append(mat)
        else:
            me.materials[0] = mat
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    bm = bmesh.new()
    bm.from_mesh(me)
    rad = math.radians(smooth_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < rad)
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()
    if weighted:
        m_wn = ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
        m_wn.weight = 80
        m_wn.keep_sharp = True
    col.objects.link(ob)
    return ob


def make_pbr_mat_r2(name, base_rgb, metallic, roughness, rough_spread=0.065,
                    grain_scale=1150.0, grain_amp=0.012, mottle_scale=24.0,
                    aniso=0.0, coat=0.0, specular=0.50, ao_dist=0.011, ao_floor=0.54):
    """Multi-scale realistic military Cerakote / Nitride / Stainless / Dielectric G10 shader.
    Calibrated 1:1 against ESR-24M & AEGIS-74MC R7 baked 4K PBR (zero crushed black AO, zero cartoon white outlines!).
    """
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    # Broad handling mottle + medium variation + fine bead-blast grain
    n_broad = nt.nodes.new("ShaderNodeTexNoise")
    n_broad.inputs["Scale"].default_value = mottle_scale
    n_broad.inputs["Detail"].default_value = 6.0
    n_broad.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_broad.inputs["Vector"])

    n_fine = nt.nodes.new("ShaderNodeTexNoise")
    n_fine.inputs["Scale"].default_value = grain_scale
    n_fine.inputs["Detail"].default_value = 9.0
    n_fine.inputs["Roughness"].default_value = 0.68
    nt.links.new(tc.outputs["Object"], n_fine.inputs["Vector"])

    # Subtle directional CNC brush
    map_br = nt.nodes.new("ShaderNodeMapping")
    map_br.inputs["Scale"].default_value = (12.0, 2.5, 12.0)
    nt.links.new(tc.outputs["Object"], map_br.inputs["Vector"])
    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 160.0
    n_brush.inputs["Detail"].default_value = 6.0
    nt.links.new(map_br.outputs["Vector"], n_brush.inputs["Vector"])

    # Subtle base-color micro-variation (+10% high-spot sheen breakup)
    c_hi = tuple(min(1.0, v * 1.12) for v in base_rgb)
    mix_var = nt.nodes.new("ShaderNodeMix")
    mix_var.data_type = "RGBA"
    mix_var.inputs["A"].default_value = (*base_rgb, 1.0)
    mix_var.inputs["B"].default_value = (*c_hi, 1.0)
    mr_v = nt.nodes.new("ShaderNodeMapRange")
    mr_v.inputs["From Min"].default_value = 0.34
    mr_v.inputs["From Max"].default_value = 0.70
    mr_v.inputs["To Min"].default_value = 0.0
    mr_v.inputs["To Max"].default_value = 0.38
    nt.links.new(n_broad.outputs["Fac"], mr_v.inputs["Value"])
    nt.links.new(mr_v.outputs["Result"], mix_var.inputs["Factor"])

    # Crevice-only AO trapping (preserves true calibrated Cerakote luminance on exposed faces!)
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 16
    ao.inputs["Distance"].default_value = ao_dist
    ao.inputs["Color"].default_value = (*base_rgb, 1.0)

    pow_ao = nt.nodes.new("ShaderNodeMath")
    pow_ao.operation = "POWER"
    pow_ao.inputs[1].default_value = 1.55
    nt.links.new(ao.outputs["AO"], pow_ao.inputs[0])

    ramp_ao = nt.nodes.new("ShaderNodeMapRange")
    ramp_ao.inputs["From Min"].default_value = 0.0
    ramp_ao.inputs["From Max"].default_value = 1.0
    ramp_ao.inputs["To Min"].default_value = ao_floor
    ramp_ao.inputs["To Max"].default_value = 1.00
    nt.links.new(pow_ao.outputs["Value"], ramp_ao.inputs["Value"])

    mul_col = nt.nodes.new("ShaderNodeMix")
    mul_col.data_type = "RGBA"
    mul_col.blend_type = "MULTIPLY"
    mul_col.inputs["Factor"].default_value = 1.0
    nt.links.new(mix_var.outputs["Result"], mul_col.inputs["A"])
    nt.links.new(ramp_ao.outputs["Result"], mul_col.inputs["B"])
    nt.links.new(mul_col.outputs["Result"], bsdf.inputs["Base Color"])

    # Multi-scale roughness modulation
    mix_r = nt.nodes.new("ShaderNodeMix")
    mix_r.data_type = "FLOAT"
    mix_r.inputs["Factor"].default_value = 0.45
    nt.links.new(n_broad.outputs["Fac"], mix_r.inputs["A"])
    nt.links.new(n_fine.outputs["Fac"], mix_r.inputs["B"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.28
    mr_r.inputs["From Max"].default_value = 0.72
    mr_r.inputs["To Min"].default_value = max(0.08, roughness - rough_spread)
    mr_r.inputs["To Max"].default_value = min(0.94, roughness + rough_spread)
    nt.links.new(mix_r.outputs["Result"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Metallic"].default_value = metallic
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = specular
    if "Anisotropic" in bsdf.inputs:
        bsdf.inputs["Anisotropic"].default_value = aniso
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        bsdf.inputs["Coat Roughness"].default_value = 0.24

    if grain_amp > 1e-5:
        mix_b = nt.nodes.new("ShaderNodeMix")
        mix_b.data_type = "FLOAT"
        mix_b.inputs["Factor"].default_value = 0.28 if metallic > 0.2 else 0.08
        nt.links.new(n_fine.outputs["Fac"], mix_b.inputs["A"])
        nt.links.new(n_brush.outputs["Fac"], mix_b.inputs["B"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = min(0.28, grain_amp * 10.0)
        bump.inputs["Distance"].default_value = 0.00028
        nt.links.new(mix_b.outputs["Result"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def build_concept_materials_r2():
    """ESR-24M & AEGIS-74MC R7 Calibrated 3-Tier Firearm Palette (UE 5.8 D3D12 ACES Filmic targets):
      - Graphite H-146 Main Billet:   lin (0.056, 0.058, 0.062) -> sRGB ~68,  M=0.64, R=0.40
      - Warm Tungsten H-237 Clamps:   lin (0.148, 0.151, 0.155) -> sRGB ~107, M=0.72, R=0.34
      - Dielectric Matte Charcoal G10:lin (0.022, 0.023, 0.025) -> sRGB ~41,  M=0.00, R=0.76
      - Black Nitride Steel Heel/Col: lin (0.036, 0.038, 0.042) -> sRGB ~54,  M=0.84, R=0.30
      - 17-4PH Satin Stainless HW:    lin (0.265, 0.273, 0.284) -> sRGB ~140, M=0.95, R=0.22
      - Anodized Crimson Inlay Pin:   lin (0.340, 0.018, 0.016) -> Metallic hard-anodized ruby-red aluminum
    """
    return {
        "graphite":  make_pbr_mat_r2("M_PhantomR2_Graphite_H146", (0.056, 0.058, 0.062), metallic=0.64, roughness=0.40, rough_spread=0.065, grain_scale=1150.0, grain_amp=0.010, aniso=0.20, ao_floor=0.52),
        "tungsten":  make_pbr_mat_r2("M_PhantomR2_Tungsten_H237", (0.148, 0.151, 0.155), metallic=0.72, roughness=0.34, rough_spread=0.055, grain_scale=1200.0, grain_amp=0.008, aniso=0.28, coat=0.04, ao_floor=0.56),
        "nitride":   make_pbr_mat_r2("M_PhantomR2_NitrideSteel",  (0.036, 0.038, 0.042), metallic=0.84, roughness=0.30, rough_spread=0.055, grain_scale=1400.0, grain_amp=0.006, aniso=0.34, ao_floor=0.48),
        "phosphate": make_pbr_mat_r2("M_PhantomR2_Phosphate",     (0.028, 0.030, 0.032), metallic=0.60, roughness=0.56, rough_spread=0.060, grain_scale=1000.0, grain_amp=0.011, ao_floor=0.46),
        "hardware":  make_pbr_mat_r2("M_PhantomR2_Hardware_174PH",(0.265, 0.273, 0.284), metallic=0.95, roughness=0.22, rough_spread=0.040, grain_scale=1800.0, grain_amp=0.004, aniso=0.46, ao_floor=0.58),
        "cavity":    make_pbr_mat_r2("M_PhantomR2_CavityDark",    (0.006, 0.0065,0.007), metallic=0.25, roughness=0.84, rough_spread=0.040, grain_scale=700.0,  grain_amp=0.004, ao_floor=0.35),
        "g10":       make_pbr_mat_r2("M_PhantomR2_G10_Charcoal",  (0.022, 0.023, 0.025), metallic=0.00, roughness=0.76, rough_spread=0.055, grain_scale=2400.0, grain_amp=0.022, specular=0.28, ao_floor=0.48),
        "g10_val":   make_pbr_mat_r2("M_PhantomR2_G10_Valley",    (0.008, 0.0085,0.009), metallic=0.00, roughness=0.88, rough_spread=0.040, grain_scale=2000.0, grain_amp=0.014, specular=0.16, ao_floor=0.40),
        "witness":   make_pbr_mat_r2("M_PhantomR2_AnodizedRed",   (0.340, 0.018, 0.016), metallic=0.78, roughness=0.26, rough_spread=0.035, grain_scale=1200.0, grain_amp=0.003, coat=0.12, ao_floor=0.60),
    }


def generate_nameplate_decal_r2(out_path):
    """Generate razor-sharp 2048x560 laser-etched nameplate synced to exact measured 21.5° rake angle!"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        return out_path
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGBA", (2048, 560), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)

    def load_f(sz, bold=True):
        cands = (
            "C:/Windows/Fonts/bahnschrift.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "C:/Windows/Fonts/consolab.ttf",
        )
        for p in cands:
            if Path(p).exists():
                return ImageFont.truetype(p, sz)
        return ImageFont.load_default()

    # Left vertical ordnance index bar
    dr.rectangle([48, 56, 76, 488], fill=(228, 232, 238, 245))
    # Main title
    dr.text((132, 46), "PHANTOM-SL", fill=(238, 242, 248, 252), font=load_f(184, True))
    # Precision horizontal rule
    dr.line([(132, 268), (1950, 268)], fill=(195, 202, 210, 210), width=7)
    # Unified 21.5 deg rake engraving!
    dr.text((132, 300), "7075-T6 BILLET  ·  21.5° SKELETON", fill=(226, 230, 236, 238), font=load_f(82, False))
    dr.text((132, 408), "SN P24-07R2  ·  T15  ·  25 IN-LBS", fill=(208, 214, 222, 218), font=load_f(68, False))

    im.save(str(out_path))
    return out_path


def fillet_polygon_2d(pts, radii, segs=6):
    n = len(pts)
    if isinstance(radii, (int, float)):
        radii = [float(radii)] * n
    out = []
    for i in range(n):
        p_prev = np.array(pts[(i - 1) % n], dtype=np.float64)
        p_curr = np.array(pts[i], dtype=np.float64)
        p_next = np.array(pts[(i + 1) % n], dtype=np.float64)
        r = float(radii[i])
        v1 = p_prev - p_curr
        v2 = p_next - p_curr
        l1 = np.linalg.norm(v1)
        l2 = np.linalg.norm(v2)
        if r <= 1e-4 or l1 < 1e-4 or l2 < 1e-4:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        u1 = v1 / l1
        u2 = v2 / l2
        dot = float(np.clip(np.dot(u1, u2), -0.9999, 0.9999))
        half_ang = 0.5 * math.acos(dot)
        if half_ang < 1e-3 or abs(half_ang - 0.5 * math.pi) < 1e-3:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        tan_d = r / math.tan(half_ang)
        max_d = 0.44 * min(l1, l2)
        if tan_d > max_d:
            tan_d = max_d
            r = tan_d * math.tan(half_ang)
        t1 = p_curr + u1 * tan_d
        t2 = p_curr + u2 * tan_d
        bis = u1 + u2
        bn = np.linalg.norm(bis)
        if bn < 1e-6:
            out.append((float(p_curr[0]), float(p_curr[1])))
            continue
        bis /= bn
        center = p_curr + bis * (r / math.sin(half_ang))
        a1 = math.atan2(t1[1] - center[1], t1[0] - center[0])
        a2 = math.atan2(t2[1] - center[1], t2[0] - center[0])
        da = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
        for k in range(segs + 1):
            a = a1 + da * (k / segs)
            out.append((float(center[0] + r * math.cos(a)), float(center[1] + r * math.sin(a))))
    # Deduplicate near-identical consecutive points
    clean = []
    for p in out:
        if not clean or math.hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 0.03:
            clean.append(p)
    if len(clean) > 2 and math.hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) <= 0.03:
        clean.pop()
    return clean


def signed_area_2d(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        y0, z0 = pts[i]
        y1, z1 = pts[(i + 1) % n]
        a += y0 * z1 - y1 * z0
    return 0.5 * a


def offset_closed_loop_variable_2d(pts, dist_fn):
    """Offset a closed 2D loop inward by `dist_fn(y, z)` (positive = inward for CCW loop).
    Guarantees 1-to-1 vertex correspondence with zero self-intersection on convex/smooth fillets!"""
    flip = signed_area_2d(pts) < 0.0
    p = list(reversed(pts)) if flip else list(pts)
    n = len(p)
    res = []
    for i in range(n):
        p0 = np.array(p[(i - 1) % n], dtype=np.float64)
        p1 = np.array(p[i], dtype=np.float64)
        p2 = np.array(p[(i + 1) % n], dtype=np.float64)
        d_in = float(dist_fn(float(p1[0]), float(p1[1])))
        e1 = p1 - p0; l1 = np.linalg.norm(e1)
        e2 = p2 - p1; l2 = np.linalg.norm(e2)
        if l1 < 1e-6 or l2 < 1e-6:
            res.append((float(p1[0]), float(p1[1])))
            continue
        n1 = np.array([-e1[1] / l1, e1[0] / l1])
        n2 = np.array([-e2[1] / l2, e2[0] / l2])
        bis = n1 + n2
        bn = np.linalg.norm(bis)
        if bn < 1e-6:
            q = p1 + n1 * d_in
        else:
            bis /= bn
            denom = max(0.55, float(np.dot(bis, n1)))
            q = p1 + bis * (d_in / denom)
        res.append((float(q[0]), float(q[1])))
    return list(reversed(res)) if flip else res


def add_torx_t15_screw(bm_head, bm_cav, cx, cy, cz, normal_x=+1.0,
                       head_r=2.30, head_h=0.82, collar_r=2.85, collar_h=0.36,
                       star_r_out=1.20, star_r_in=0.84, star_depth=0.58):
    sx = 1.0 if normal_x >= 0.0 else -1.0
    n_seg = 36

    def pt_x(dx, dy, dz):
        return u2b(cx + sx * dx, cy + dy, cz + dz)

    prof = [
        (0.00, collar_r),
        (collar_h, collar_r),
        (collar_h + 0.14, collar_r - 0.18),
        (collar_h + 0.16, head_r),
        (head_h * 0.68, head_r),
        (head_h, head_r - 0.34),
        (head_h, star_r_out + 0.12),
    ]
    rings = []
    for dx, rad in prof:
        ring = []
        for k in range(n_seg):
            ang = 2.0 * math.pi * k / n_seg
            ring.append(bm_head.verts.new(pt_x(dx, rad * math.cos(ang), rad * math.sin(ang))))
        rings.append(ring)
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm_head.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm_head.faces.new(tuple(reversed(rings[0])))

    s_top = []
    s_bot = []
    s_top_h = []
    for k in range(n_seg):
        ang = 2.0 * math.pi * k / n_seg
        t = 0.5 + 0.5 * math.cos(6.0 * ang)
        r_star = star_r_in + (star_r_out - star_r_in) * (t ** 1.35)
        s_top.append(bm_cav.verts.new(pt_x(head_h + 0.02, r_star * math.cos(ang), r_star * math.sin(ang))))
        s_bot.append(bm_cav.verts.new(pt_x(head_h - star_depth, r_star * 0.90 * math.cos(ang), r_star * 0.90 * math.sin(ang))))
        s_top_h.append(bm_head.verts.new(pt_x(head_h, r_star * math.cos(ang), r_star * math.sin(ang))))

    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm_head.faces.new((rings[-1][k], rings[-1][kn], s_top_h[kn], s_top_h[k]))
        bm_cav.faces.new((s_top[k], s_top[kn], s_bot[kn], s_bot[k]))
    bm_cav.faces.new(tuple(reversed(s_bot)))


def add_roll_pin_x(bm_hw, bm_cav, cx, cy, cz, normal_x=+1.0, r_pin=1.35, r_bore=0.72, depth=0.45):
    sx = 1.0 if normal_x >= 0.0 else -1.0
    n_seg = 24

    def pt_x(dx, dy, dz):
        return u2b(cx + sx * dx, cy + dy, cz + dz)

    r_out0 = [bm_hw.verts.new(pt_x(-0.22, r_pin * math.cos(2.0 * math.pi * k / n_seg), r_pin * math.sin(2.0 * math.pi * k / n_seg))) for k in range(n_seg)]
    r_out1 = [bm_hw.verts.new(pt_x(0.20, (r_pin - 0.14) * math.cos(2.0 * math.pi * k / n_seg), (r_pin - 0.14) * math.sin(2.0 * math.pi * k / n_seg))) for k in range(n_seg)]
    r_in1  = [bm_hw.verts.new(pt_x(0.20, r_bore * math.cos(2.0 * math.pi * k / n_seg), r_bore * math.sin(2.0 * math.pi * k / n_seg))) for k in range(n_seg)]
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm_hw.faces.new((r_out0[k], r_out0[kn], r_out1[kn], r_out1[k]))
        bm_hw.faces.new((r_out1[k], r_out1[kn], r_in1[kn], r_in1[k]))
    c_top = [bm_cav.verts.new(pt_x(0.20, r_bore * math.cos(2.0 * math.pi * k / n_seg), r_bore * math.sin(2.0 * math.pi * k / n_seg))) for k in range(n_seg)]
    c_bot = [bm_cav.verts.new(pt_x(0.20 - depth, r_bore * 0.9 * math.cos(2.0 * math.pi * k / n_seg), r_bore * 0.9 * math.sin(2.0 * math.pi * k / n_seg))) for k in range(n_seg)]
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm_cav.faces.new((c_top[k], c_top[kn], c_bot[kn], c_bot[k]))
    bm_cav.faces.new(tuple(reversed(c_bot)))


def add_oriented_counterbored_pin(bm_hw, bm_cav, center_ue, normal_ue,
                                  collar_r=1.85, head_r=1.35, head_h=0.42,
                                  hex_r=0.72, hex_depth=0.45):
    """Build a counterbored M2.5 stainless hex-socket retention bolt oriented along ANY 3D surface normal (for G10 straps!)."""
    n_ax = Vector(normal_ue).normalized()
    ref = Vector((1.0, 0.0, 0.0)) if abs(n_ax.x) < 0.85 else Vector((0.0, 0.0, 1.0))
    u_ax = n_ax.cross(ref).normalized()
    v_ax = n_ax.cross(u_ax).normalized()
    c0 = Vector(center_ue)

    def pt(dn, r, ang):
        p = c0 + n_ax * dn + u_ax * (r * math.cos(ang)) + v_ax * (r * math.sin(ang))
        return u2b(p.x, p.y, p.z)

    n_seg = 24
    # Counterbored brushed stainless washer flange + domed M2.5 screw head
    prof = [
        (-0.80, collar_r),
        ( 0.05, collar_r),
        ( 0.16, collar_r - 0.18),
        ( 0.16, head_r),
        ( head_h * 0.65, head_r),
        ( head_h, head_r - 0.22),
        ( head_h, hex_r + 0.08),
    ]
    rings = [[bm_hw.verts.new(pt(dn, rad, 2.0 * math.pi * k / n_seg)) for k in range(n_seg)] for dn, rad in prof]
    for r0, r1 in zip(rings[:-1], rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm_hw.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm_hw.faces.new(tuple(reversed(rings[0])))

    # Crisp 6-sided dark hex socket bore
    h_top_hw = []
    h_top_cv = []
    h_bot_cv = []
    for k in range(n_seg):
        ang = 2.0 * math.pi * k / n_seg
        # Exact hexagon radius profile
        sec = (ang % (math.pi / 3.0)) - (math.pi / 6.0)
        r_hex = hex_r * (math.cos(math.pi / 6.0) / max(0.5, math.cos(sec)))
        h_top_hw.append(bm_hw.verts.new(pt(head_h, r_hex, ang)))
        h_top_cv.append(bm_cav.verts.new(pt(head_h + 0.02, r_hex, ang)))
        h_bot_cv.append(bm_cav.verts.new(pt(head_h - hex_depth, r_hex * 0.92, ang)))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm_hw.faces.new((rings[-1][k], rings[-1][kn], h_top_hw[kn], h_top_hw[k]))
        bm_cav.faces.new((h_top_cv[k], h_top_cv[kn], h_bot_cv[kn], h_bot_cv[k]))
    bm_cav.faces.new(tuple(reversed(h_bot_cv)))


def add_recessed_crimson_inlay_pin(bm_collar, bm_cav, bm_pin, cx, cy, cz, normal_x=+1.0,
                                   bore_r=1.82, cavity_r=1.28, pin_r=1.04):
    """Upgrade #6: Recessed 45° chamfered counterbore collar + dark annular ring + domed hard-anodized crimson aluminum inlay pin!"""
    sx = 1.0 if normal_x >= 0.0 else -1.0
    n_seg = 28

    def pt_x(dx, dy, dz):
        return u2b(cx + sx * dx, cy + dy, cz + dz)

    # 1) Satin chamfered bezel ring seated around the recess
    c_prof = [
        (-0.25, bore_r),
        ( 0.18, bore_r),
        ( 0.28, bore_r - 0.16),
        ( 0.28, cavity_r + 0.22),
        ( 0.02, cavity_r),
        (-0.55, cavity_r),
    ]
    c_rings = [[bm_collar.verts.new(pt_x(dx, rad * math.cos(2 * math.pi * k / n_seg), rad * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)] for dx, rad in c_prof]
    for r0, r1 in zip(c_rings[:-1], c_rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm_collar.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm_collar.faces.new(tuple(reversed(c_rings[0])))

    # 2) Dark recessed annular shadow floor
    cv_top = [bm_cav.verts.new(pt_x(-0.08, (cavity_r - 0.02) * math.cos(2 * math.pi * k / n_seg), (cavity_r - 0.02) * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)]
    cv_bot = [bm_cav.verts.new(pt_x(-0.52, (cavity_r - 0.04) * math.cos(2 * math.pi * k / n_seg), (cavity_r - 0.04) * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)]
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        bm_cav.faces.new((cv_top[k], cv_top[kn], cv_bot[kn], cv_bot[k]))
    bm_cav.faces.new(tuple(reversed(cv_bot)))

    # 3) Hard-anodized crimson domed aluminum inlay pin pressed cleanly into center!
    p_prof = [
        (-0.48, pin_r),
        ( 0.12, pin_r),
        ( 0.26, pin_r * 0.84),
        ( 0.34, pin_r * 0.45),
    ]
    p_rings = [[bm_pin.verts.new(pt_x(dx, rad * math.cos(2 * math.pi * k / n_seg), rad * math.sin(2 * math.pi * k / n_seg))) for k in range(n_seg)] for dx, rad in p_prof]
    for r0, r1 in zip(p_rings[:-1], p_rings[1:]):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            bm_pin.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
    bm_pin.faces.new(tuple(p_rings[-1]))
    bm_pin.faces.new(tuple(reversed(p_rings[0])))


def make_laser_decal_plane(name, col, png_path, x_ue_fn, y0, y1, z0, z1, side=+1.0):
    """Curved-surface-conforming laser-etched nameplate plane following `x_ue_fn(y, z)` (zero floating edges!)."""
    if not Path(png_path).exists():
        return None
    im = bpy.data.images.load(str(png_path), check_existing=True)
    m = bpy.data.materials.new("M_" + name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.64, 0.66, 0.69, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.28
    bsdf.inputs["Roughness"].default_value = 0.38
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = im
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Subdivided 8x4 grid so decal hugs the subtle 3D cheek curve at +0.06mm offset!
    ny, nz = 8, 4
    verts = []
    faces = []
    uvs = []
    for iz in range(nz + 1):
        vz = iz / nz
        z = z0 + (z1 - z0) * vz
        for iy in range(ny + 1):
            vy = iy / ny
            # Port (+X): left-to-right on screen is y1 -> y0; Stbd (-X): left-to-right is y0 -> y1
            y = (y1 + (y0 - y1) * vy) if side >= 0.0 else (y0 + (y1 - y0) * vy)
            x = side * (x_ue_fn(y, z) + 0.07)
            verts.append(u2b(x, y, z))
            uvs.append((vy, vz))
    for iz in range(nz):
        for iy in range(ny):
            a = iz * (ny + 1) + iy
            b = a + 1
            c = a + (ny + 1) + 1
            d = a + (ny + 1)
            faces.append((a, b, c, d))

    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv.data[li].uv = uvs[vi]
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    return ob
