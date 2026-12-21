"""Build AAA Realistic Soviet PKM Concept R2 (PKM_Concept_R2.blend) — BVH-snapped zero-float rivets, clean cover geometry, conformal stencils & muted Soviet military color calibration."""
import os
import math
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler
from mathutils.bvhtree import BVHTree

LEGACY_BLEND = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Audit\legacy_pkm_rest.blend"
TEX_DIR = r"D:\FPS3D\FPSGAME\Work\PKMUpgrade_20261221\Textures"
OUT_BLEND = r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\PKMUpgrade_20261221\Concept_R2\PKM_Concept_R2.blend"
os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)

BARREL_Z = 7.785
GAS_Z = 4.735


def get_or_create_collection(name):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(col)
    return col


def link_obj(obj, col):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def set_smooth_weighted(obj, angle_deg=34.0):
    me = obj.data
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    bm = bmesh.new()
    bm.from_mesh(me)
    thresh = math.radians(angle_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            e.smooth = (e.calc_face_angle(0.0) < thresh)
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.update()


def make_mesh_obj(name, bm, mat, col, smooth_deg=34.0):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)
    if mat:
        me.materials.append(mat)
    set_smooth_weighted(obj, smooth_deg)
    return obj


def bm_add_beveled_box(bm, center, size, bevel=0.04, segs=2, rot_euler=None):
    m = Matrix.Translation(Vector(center))
    if rot_euler:
        m = m @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
    m = m @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
    ret = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    verts = ret["verts"]
    edges = list({e for v in verts for e in v.link_edges})
    if bevel > 0.0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segs, affect='EDGES', clamp_overlap=True)
    return verts


def bm_add_cyl(bm, p0, p1, r0, r1=None, segs=24, cap=True, bevel_ends=0.0):
    if r1 is None:
        r1 = r0
    v0 = Vector(p0)
    v1 = Vector(p1)
    dv = v1 - v0
    length = dv.length
    if length < 1e-6:
        return []
    mid = 0.5 * (v0 + v1)
    quat = Vector((0, 0, 1)).rotation_difference(dv.normalized())
    m = Matrix.Translation(mid) @ quat.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm, cap_ends=cap, cap_tris=False, segments=segs,
        radius1=r0, radius2=r1, depth=length, matrix=m
    )
    verts = ret["verts"]
    if bevel_ends > 0.0 and cap:
        end_edges = list({e for v in verts for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.8})
        if end_edges:
            bmesh.ops.bevel(bm, geom=end_edges, offset=bevel_ends, segments=2, affect='EDGES', clamp_overlap=True)
    return verts


def bm_add_domed_rivet(bm, pos, normal_dir, radius=0.22, height=0.13, embed_depth=0.22):
    """Authentic Soviet bucked domed rivet deeply seated into steel surface with zero gap."""
    n = Vector(normal_dir).normalized()
    quat = Vector((0, 0, 1)).rotation_difference(n)
    base = Vector(pos)
    # Tight embedded shank collar so even on curved/beveled plates there is 0.0mm light leak
    m_col = Matrix.Translation(base + n * (-embed_depth * 0.5 + 0.012)) @ quat.to_matrix().to_4x4()
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=radius * 1.12, radius2=radius * 1.04, depth=embed_depth + 0.024, matrix=m_col
    )
    # Smooth domed Soviet rivet head seated directly on base
    m_dom = (
        Matrix.Translation(base + n * 0.008)
        @ quat.to_matrix().to_4x4()
        @ Matrix.Diagonal((radius, radius, height, 1.0))
    )
    bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=9, radius=1.0, matrix=m_dom)


def bm_add_axis_pin(bm, pos, normal_dir, radius=0.24, protrude=0.075, embed_depth=0.22):
    """Trigger-group/hinge machined steel cross-pin deeply seated into wall."""
    n = Vector(normal_dir).normalized()
    quat = Vector((0, 0, 1)).rotation_difference(n)
    base = Vector(pos)
    m = Matrix.Translation(base + n * (protrude * 0.5 - embed_depth * 0.5)) @ quat.to_matrix().to_4x4()
    ret = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=radius, radius2=radius * 0.96, depth=protrude + embed_depth, matrix=m
    )
    edges = list({e for v in ret["verts"] for e in v.link_edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > 0.8})
    if edges:
        bmesh.ops.bevel(bm, geom=edges, offset=0.032, segments=2, affect='EDGES', clamp_overlap=True)


def bm_add_coil_spring(bm, p0, p1, coil_r=0.26, wire_r=0.042, turns=6, steps_per_turn=16):
    """True 3D helical torsion spring wrapped concentrically around an actual hinge pin axis."""
    v0 = Vector(p0)
    v1 = Vector(p1)
    axis = (v1 - v0)
    L = axis.length
    if L < 1e-5:
        return
    z_dir = axis.normalized()
    ref = Vector((1, 0, 0)) if abs(z_dir.x) < 0.8 else Vector((0, 0, 1))
    x_dir = z_dir.cross(ref).normalized()
    y_dir = z_dir.cross(x_dir).normalized()

    total_steps = int(turns * steps_per_turn)
    n_ring = 8
    prev_ring = None
    for i in range(total_steps + 1):
        t = i / total_steps
        ang = t * turns * 2.0 * math.pi
        c = v0 + z_dir * (t * L) + (x_dir * math.cos(ang) + y_dir * math.sin(ang)) * coil_r
        tang = (z_dir * (L / (turns * 2.0 * math.pi)) + (-x_dir * math.sin(ang) + y_dir * math.cos(ang)) * coil_r).normalized()
        rad_out = (x_dir * math.cos(ang) + y_dir * math.sin(ang)).normalized()
        binorm = tang.cross(rad_out).normalized()
        ring = []
        for k in range(n_ring):
            phi = (k / n_ring) * 2.0 * math.pi
            pt = c + (rad_out * math.cos(phi) + binorm * math.sin(phi)) * wire_r
            ring.append(bm.verts.new(pt))
        if prev_ring is not None:
            for k in range(n_ring):
                kn = (k + 1) % n_ring
                bm.faces.new((prev_ring[k], prev_ring[kn], ring[kn], ring[k]))
        prev_ring = ring


def build_bvh(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()
    return bvh


def raycast_snap_rivet(bvh, origin, direction, max_dist=3.5, min_align=0.80):
    """Raycast from outside wall inward; return exact (hit_pos, hit_norm) ONLY if solid wall is squarely hit."""
    hit, norm, idx, dist = bvh.ray_cast(Vector(origin), Vector(direction).normalized(), max_dist)
    if hit is None:
        return None
    # Ensure we hit an outward-facing wall opposing the ray
    if norm.dot(-Vector(direction).normalized()) < min_align:
        return None
    return hit, norm.normalized()


# ============================================================================
# CYCLES AgX MUTED REALISTIC SOVIET ORDNANCE PBR SHADERS (CALIBRATED R2)
# ============================================================================

def _clear_mat(mat):
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (900, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (580, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return nt, bsdf, out


def _build_edge_wear_mask(nt, loc_x, loc_y, bevel_radius=0.095, noise_scale=0.65, wear_gain=1.65, edge_thresh=0.14):
    """Tight, realistic mechanical edge wear driven by Cycles Bevel delta + organic breakup noise (no wide glowing outlines!)."""
    geom = nt.nodes.new("ShaderNodeNewGeometry")
    geom.location = (loc_x - 420, loc_y + 120)

    bev = nt.nodes.new("ShaderNodeBevel")
    bev.samples = 4
    bev.inputs["Radius"].default_value = bevel_radius
    bev.location = (loc_x - 420, loc_y - 40)

    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = 'DOT_PRODUCT'
    dot.location = (loc_x - 220, loc_y + 40)
    nt.links.new(geom.outputs["Normal"], dot.inputs[0])
    nt.links.new(bev.outputs["Normal"], dot.inputs[1])

    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = 'SUBTRACT'
    inv.inputs[0].default_value = 1.0
    inv.location = (loc_x - 60, loc_y + 40)
    nt.links.new(dot.outputs["Value"], inv.inputs[1])

    amp = nt.nodes.new("ShaderNodeMath")
    amp.operation = 'MULTIPLY'
    amp.inputs[1].default_value = wear_gain * 4.5
    amp.location = (loc_x + 90, loc_y + 40)
    nt.links.new(inv.outputs["Value"], amp.inputs[0])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    tc.location = (loc_x - 420, loc_y - 240)
    n_chip = nt.nodes.new("ShaderNodeTexNoise")
    n_chip.inputs["Scale"].default_value = noise_scale
    n_chip.inputs["Detail"].default_value = 10.0
    n_chip.inputs["Roughness"].default_value = 0.68
    n_chip.location = (loc_x - 220, loc_y - 240)
    nt.links.new(tc.outputs["Object"], n_chip.inputs["Vector"])

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = 'MULTIPLY'
    mul_n.location = (loc_x + 240, loc_y - 40)
    nt.links.new(amp.outputs["Value"], mul_n.inputs[0])
    nt.links.new(n_chip.outputs["Fac"], mul_n.inputs[1])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (loc_x + 400, loc_y - 40)
    ramp.color_ramp.elements[0].position = edge_thresh
    ramp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp.color_ramp.elements[1].position = min(0.95, edge_thresh + 0.36)
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(mul_n.outputs["Value"], ramp.inputs["Fac"])
    return ramp.outputs["Color"], bev.outputs["Normal"], tc.outputs["Object"]


def build_blued_steel_mat(mat, heat_soot=True, wear_mult=1.0, dark_base=(0.020, 0.021, 0.024)):
    """Authentic dark Soviet charcoal-parkerized/blued steel with tight silver edge glints, fine scratches & cavity oil grime."""
    nt, bsdf, _ = _clear_mat(mat)
    edge_fac, bev_norm, obj_co = _build_edge_wear_mask(
        nt, -520, 260, bevel_radius=0.092, noise_scale=0.65, wear_gain=1.65 * wear_mult, edge_thresh=0.14
    )

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 1.5
    ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ao_ramp.color_ramp.elements[0].position = 0.22
    ao_ramp.color_ramp.elements[0].color = (0.26, 0.26, 0.26, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_ramp.inputs["Fac"])

    n_oil = nt.nodes.new("ShaderNodeTexNoise")
    n_oil.inputs["Scale"].default_value = 0.22
    n_oil.inputs["Detail"].default_value = 8.0
    n_oil.inputs["Roughness"].default_value = 0.62
    nt.links.new(obj_co, n_oil.inputs["Vector"])

    # Fine restrained directional field scratches
    mp_scr1 = nt.nodes.new("ShaderNodeMapping")
    mp_scr1.inputs["Scale"].default_value = (2.8, 0.16, 2.5)
    mp_scr1.inputs["Rotation"].default_value = (0.14, 0.10, 0.22)
    nt.links.new(obj_co, mp_scr1.inputs["Vector"])
    n_scr1 = nt.nodes.new("ShaderNodeTexNoise")
    n_scr1.inputs["Scale"].default_value = 3.0
    n_scr1.inputs["Detail"].default_value = 14.0
    n_scr1.inputs["Roughness"].default_value = 0.72
    n_scr1.inputs["Distortion"].default_value = 0.35
    nt.links.new(mp_scr1.outputs["Vector"], n_scr1.inputs["Vector"])
    r_scr1 = nt.nodes.new("ShaderNodeValToRGB")
    r_scr1.color_ramp.elements[0].position = 0.69
    r_scr1.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    r_scr1.color_ramp.elements[1].position = 0.76
    r_scr1.color_ramp.elements[1].color = (0.68, 0.68, 0.68, 1.0)
    nt.links.new(n_scr1.outputs["Fac"], r_scr1.inputs["Fac"])

    mp_scr2 = nt.nodes.new("ShaderNodeMapping")
    mp_scr2.inputs["Scale"].default_value = (0.28, 3.2, 2.2)
    mp_scr2.inputs["Rotation"].default_value = (-0.32, 0.40, -0.52)
    nt.links.new(obj_co, mp_scr2.inputs["Vector"])
    n_scr2 = nt.nodes.new("ShaderNodeTexNoise")
    n_scr2.inputs["Scale"].default_value = 4.4
    n_scr2.inputs["Detail"].default_value = 12.0
    n_scr2.inputs["Roughness"].default_value = 0.68
    nt.links.new(mp_scr2.outputs["Vector"], n_scr2.inputs["Vector"])
    r_scr2 = nt.nodes.new("ShaderNodeValToRGB")
    r_scr2.color_ramp.elements[0].position = 0.72
    r_scr2.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    r_scr2.color_ramp.elements[1].position = 0.78
    r_scr2.color_ramp.elements[1].color = (0.52, 0.52, 0.52, 1.0)
    nt.links.new(n_scr2.outputs["Fac"], r_scr2.inputs["Fac"])

    scr_sum = nt.nodes.new("ShaderNodeMath")
    scr_sum.operation = 'MAXIMUM'
    nt.links.new(r_scr1.outputs["Color"], scr_sum.inputs[0])
    nt.links.new(r_scr2.outputs["Color"], scr_sum.inputs[1])

    wear_tot = nt.nodes.new("ShaderNodeMath")
    wear_tot.operation = 'MAXIMUM'
    wear_tot.use_clamp = True
    nt.links.new(edge_fac, wear_tot.inputs[0])
    nt.links.new(scr_sum.outputs["Value"], wear_tot.inputs[1])

    # Deep neutral Soviet charcoal-parkerized steel (zero artificial blue cast!)
    col_oil = nt.nodes.new("ShaderNodeMix")
    col_oil.data_type = 'RGBA'
    col_oil.inputs[6].default_value = (*dark_base, 1.0)
    col_oil.inputs[7].default_value = (dark_base[0] * 2.0, dark_base[1] * 2.02, dark_base[2] * 2.06, 1.0)
    nt.links.new(n_oil.outputs["Fac"], col_oil.inputs[0])

    steel_col_out = col_oil.outputs[2]
    soot_mask_out = None
    if heat_soot:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(obj_co, sep.inputs["Vector"])

        mp_heat = nt.nodes.new("ShaderNodeMapRange")
        mp_heat.inputs["From Min"].default_value = 34.0
        mp_heat.inputs["From Max"].default_value = 66.0
        mp_heat.clamp = True
        nt.links.new(sep.outputs["Y"], mp_heat.inputs["Value"])

        ramp_heat = nt.nodes.new("ShaderNodeValToRGB")
        ramp_heat.color_ramp.elements[0].position = 0.0
        ramp_heat.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
        ramp_heat.color_ramp.elements[1].position = 1.0
        ramp_heat.color_ramp.elements[1].color = (0.0, 0.0, 0.0, 1.0)
        em = ramp_heat.color_ramp.elements.new(0.42)
        em.color = (0.35, 0.35, 0.35, 1.0)
        nt.links.new(mp_heat.outputs["Result"], ramp_heat.inputs["Fac"])

        mix_heat = nt.nodes.new("ShaderNodeMix")
        mix_heat.data_type = 'RGBA'
        mix_heat.inputs[7].default_value = (0.068, 0.056, 0.046, 1.0)
        nt.links.new(ramp_heat.outputs["Color"], mix_heat.inputs[0])
        nt.links.new(steel_col_out, mix_heat.inputs[6])
        steel_col_out = mix_heat.outputs[2]

        mp_soot = nt.nodes.new("ShaderNodeMapRange")
        mp_soot.inputs["From Min"].default_value = 79.4
        mp_soot.inputs["From Max"].default_value = 84.5
        mp_soot.clamp = True
        nt.links.new(sep.outputs["Y"], mp_soot.inputs["Value"])
        soot_mask_out = mp_soot.outputs["Result"]

    # Grounded worn bare steel (0.34 silver, not stark white)
    mix_wear = nt.nodes.new("ShaderNodeMix")
    mix_wear.data_type = 'RGBA'
    mix_wear.inputs[7].default_value = (0.34, 0.35, 0.36, 1.0)
    nt.links.new(wear_tot.outputs["Value"], mix_wear.inputs[0])
    nt.links.new(steel_col_out, mix_wear.inputs[6])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs[0].default_value = 0.85
    nt.links.new(mix_wear.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs[7])
    final_col = mix_ao.outputs[2]

    if soot_mask_out is not None:
        mix_soot = nt.nodes.new("ShaderNodeMix")
        mix_soot.data_type = 'RGBA'
        mix_soot.inputs[7].default_value = (0.013, 0.013, 0.012, 1.0)
        nt.links.new(soot_mask_out, mix_soot.inputs[0])
        nt.links.new(final_col, mix_soot.inputs[6])
        final_col = mix_soot.outputs[2]

    nt.links.new(final_col, bsdf.inputs["Base Color"])

    met_map = nt.nodes.new("ShaderNodeMapRange")
    met_map.inputs["To Min"].default_value = 0.84
    met_map.inputs["To Max"].default_value = 0.96
    nt.links.new(wear_tot.outputs["Value"], met_map.inputs["Value"])
    if soot_mask_out is not None:
        mix_smet = nt.nodes.new("ShaderNodeMix")
        mix_smet.data_type = 'FLOAT'
        mix_smet.inputs[3].default_value = 0.18
        nt.links.new(soot_mask_out, mix_smet.inputs[0])
        nt.links.new(met_map.outputs["Result"], mix_smet.inputs[2])
        nt.links.new(mix_smet.outputs[0], bsdf.inputs["Metallic"])
    else:
        nt.links.new(met_map.outputs["Result"], bsdf.inputs["Metallic"])

    rgh_base = nt.nodes.new("ShaderNodeMapRange")
    rgh_base.inputs["To Min"].default_value = 0.36
    rgh_base.inputs["To Max"].default_value = 0.56
    nt.links.new(n_oil.outputs["Fac"], rgh_base.inputs["Value"])

    rgh_mix = nt.nodes.new("ShaderNodeMix")
    rgh_mix.data_type = 'FLOAT'
    rgh_mix.inputs[3].default_value = 0.24
    nt.links.new(wear_tot.outputs["Value"], rgh_mix.inputs[0])
    nt.links.new(rgh_base.outputs["Result"], rgh_mix.inputs[2])

    if soot_mask_out is not None:
        rgh_soot = nt.nodes.new("ShaderNodeMix")
        rgh_soot.data_type = 'FLOAT'
        rgh_soot.inputs[3].default_value = 0.88
        nt.links.new(soot_mask_out, rgh_soot.inputs[0])
        nt.links.new(rgh_mix.outputs[0], rgh_soot.inputs[2])
        nt.links.new(rgh_soot.outputs[0], bsdf.inputs["Roughness"])
    else:
        nt.links.new(rgh_mix.outputs[0], bsdf.inputs["Roughness"])

    n_grain = nt.nodes.new("ShaderNodeTexNoise")
    n_grain.inputs["Scale"].default_value = 20.0
    n_grain.inputs["Detail"].default_value = 8.0
    n_grain.inputs["Roughness"].default_value = 0.7
    nt.links.new(obj_co, n_grain.inputs["Vector"])

    b_mix = nt.nodes.new("ShaderNodeMath")
    b_mix.operation = 'SUBTRACT'
    nt.links.new(n_grain.outputs["Fac"], b_mix.inputs[0])
    b_scr_s = nt.nodes.new("ShaderNodeMath")
    b_scr_s.operation = 'MULTIPLY'
    b_scr_s.inputs[1].default_value = 1.3
    nt.links.new(scr_sum.outputs["Value"], b_scr_s.inputs[0])
    nt.links.new(b_scr_s.outputs["Value"], b_mix.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(b_mix.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bev_norm, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_raw_steel_mat(mat):
    """Oiled dark gunmetal steel for machined pins, springs, feed tray & sight notches."""
    nt, bsdf, _ = _clear_mat(mat)
    edge_fac, bev_norm, obj_co = _build_edge_wear_mask(nt, -480, 220, bevel_radius=0.075, noise_scale=0.8, wear_gain=1.5, edge_thresh=0.14)
    n_brush = nt.nodes.new("ShaderNodeTexNoise")
    n_brush.inputs["Scale"].default_value = 6.5
    n_brush.inputs["Detail"].default_value = 8.0
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (4.0, 0.4, 4.0)
    nt.links.new(obj_co, mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n_brush.inputs["Vector"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs[6].default_value = (0.11, 0.115, 0.122, 1.0)
    mix_c.inputs[7].default_value = (0.34, 0.35, 0.36, 1.0)
    nt.links.new(edge_fac, mix_c.inputs[0])
    nt.links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.94
    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["To Min"].default_value = 0.28
    r_map.inputs["To Max"].default_value = 0.44
    nt.links.new(n_brush.outputs["Fac"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.07
    bump.inputs["Distance"].default_value = 0.015
    nt.links.new(n_brush.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bev_norm, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_laminated_birchwood_mat(mat):
    """Muted, gritty smoked Soviet oiled laminated birchwood (matching 19_AKM_Factory — deep walnut/chestnut shellac, muted scuffs)."""
    nt, bsdf, _ = _clear_mat(mat)
    edge_fac, bev_norm, obj_co = _build_edge_wear_mask(
        nt, -520, 280, bevel_radius=0.14, noise_scale=0.58, wear_gain=1.9, edge_thresh=0.16
    )

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(obj_co, sep.inputs["Vector"])

    n_warp = nt.nodes.new("ShaderNodeTexNoise")
    n_warp.inputs["Scale"].default_value = 0.18
    n_warp.inputs["Detail"].default_value = 6.0
    n_warp.inputs["Roughness"].default_value = 0.55
    nt.links.new(obj_co, n_warp.inputs["Vector"])

    warp_s = nt.nodes.new("ShaderNodeMath")
    warp_s.operation = 'MULTIPLY'
    warp_s.inputs[1].default_value = 0.65
    nt.links.new(n_warp.outputs["Fac"], warp_s.inputs[0])

    x_warped = nt.nodes.new("ShaderNodeMath")
    x_warped.operation = 'ADD'
    nt.links.new(sep.outputs["X"], x_warped.inputs[0])
    nt.links.new(warp_s.outputs["Value"], x_warped.inputs[1])

    ply_wave = nt.nodes.new("ShaderNodeMath")
    ply_wave.operation = 'MULTIPLY'
    ply_wave.inputs[1].default_value = 21.0
    nt.links.new(x_warped.outputs["Value"], ply_wave.inputs[0])

    ply_sin = nt.nodes.new("ShaderNodeMath")
    ply_sin.operation = 'SINE'
    nt.links.new(ply_wave.outputs["Value"], ply_sin.inputs[0])

    # Deep desaturated Soviet smoked walnut-birchwood shellac (no bright caramel/orange!)
    ply_ramp = nt.nodes.new("ShaderNodeValToRGB")
    ply_ramp.color_ramp.elements[0].position = 0.12
    ply_ramp.color_ramp.elements[0].color = (0.042, 0.019, 0.011, 1.0)  # dark oil/glue ply
    e_mid = ply_ramp.color_ramp.elements.new(0.46)
    e_mid.color = (0.098, 0.045, 0.023, 1.0)  # smoked Soviet oiled walnut-chestnut
    ply_ramp.color_ramp.elements[2].position = 0.90
    ply_ramp.color_ramp.elements[2].color = (0.146, 0.072, 0.038, 1.0)  # muted warm birch ply
    nt.links.new(ply_sin.outputs["Value"], ply_ramp.inputs["Fac"])

    mp_gr = nt.nodes.new("ShaderNodeMapping")
    mp_gr.inputs["Scale"].default_value = (1.6, 0.18, 1.4)
    nt.links.new(obj_co, mp_gr.inputs["Vector"])
    n_gr = nt.nodes.new("ShaderNodeTexNoise")
    n_gr.inputs["Scale"].default_value = 4.0
    n_gr.inputs["Detail"].default_value = 12.0
    n_gr.inputs["Roughness"].default_value = 0.68
    n_gr.inputs["Distortion"].default_value = 0.55
    nt.links.new(mp_gr.outputs["Vector"], n_gr.inputs["Vector"])

    mix_grain = nt.nodes.new("ShaderNodeMix")
    mix_grain.data_type = 'RGBA'
    mix_grain.blend_type = 'MULTIPLY'
    mix_grain.inputs[0].default_value = 0.45
    nt.links.new(ply_ramp.outputs["Color"], mix_grain.inputs[6])
    nt.links.new(n_gr.outputs["Fac"], mix_grain.inputs[7])

    # Subtle grain-aligned cheek/handling wear + crisp directional scratches (NO cloudy camo blotches!)
    mp_sc = nt.nodes.new("ShaderNodeMapping")
    mp_sc.inputs["Scale"].default_value = (1.6, 0.28, 1.4)
    nt.links.new(obj_co, mp_sc.inputs["Vector"])
    n_scuff = nt.nodes.new("ShaderNodeTexNoise")
    n_scuff.inputs["Scale"].default_value = 0.55
    n_scuff.inputs["Detail"].default_value = 12.0
    n_scuff.inputs["Roughness"].default_value = 0.76
    nt.links.new(mp_sc.outputs["Vector"], n_scuff.inputs["Vector"])
    r_scuff = nt.nodes.new("ShaderNodeValToRGB")
    r_scuff.color_ramp.elements[0].position = 0.68
    r_scuff.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    r_scuff.color_ramp.elements[1].position = 0.84
    r_scuff.color_ramp.elements[1].color = (0.34, 0.34, 0.34, 1.0)
    nt.links.new(n_scuff.outputs["Fac"], r_scuff.inputs["Fac"])

    mp_ws = nt.nodes.new("ShaderNodeMapping")
    mp_ws.inputs["Scale"].default_value = (2.2, 0.18, 2.6)
    mp_ws.inputs["Rotation"].default_value = (0.18, 0.12, -0.24)
    nt.links.new(obj_co, mp_ws.inputs["Vector"])
    n_ws = nt.nodes.new("ShaderNodeTexNoise")
    n_ws.inputs["Scale"].default_value = 4.2
    n_ws.inputs["Detail"].default_value = 12.0
    nt.links.new(mp_ws.outputs["Vector"], n_ws.inputs["Vector"])
    r_ws = nt.nodes.new("ShaderNodeValToRGB")
    r_ws.color_ramp.elements[0].position = 0.71
    r_ws.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    r_ws.color_ramp.elements[1].position = 0.78
    r_ws.color_ramp.elements[1].color = (0.72, 0.72, 0.72, 1.0)
    nt.links.new(n_ws.outputs["Fac"], r_ws.inputs["Fac"])

    w_max1 = nt.nodes.new("ShaderNodeMath")
    w_max1.operation = 'MAXIMUM'
    nt.links.new(edge_fac, w_max1.inputs[0])
    nt.links.new(r_scuff.outputs["Color"], w_max1.inputs[1])

    w_tot = nt.nodes.new("ShaderNodeMath")
    w_tot.operation = 'MAXIMUM'
    w_tot.use_clamp = True
    nt.links.new(w_max1.outputs["Value"], w_tot.inputs[0])
    nt.links.new(r_ws.outputs["Color"], w_tot.inputs[1])

    # Dusty muted raw wood wear (no bright yellow-orange patchiness)
    mix_worn = nt.nodes.new("ShaderNodeMix")
    mix_worn.data_type = 'RGBA'
    mix_worn.inputs[7].default_value = (0.225, 0.152, 0.098, 1.0)
    nt.links.new(w_tot.outputs["Value"], mix_worn.inputs[0])
    nt.links.new(mix_grain.outputs[2], mix_worn.inputs[6])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 2.2
    ao_r = nt.nodes.new("ShaderNodeValToRGB")
    ao_r.color_ramp.elements[0].position = 0.20
    ao_r.color_ramp.elements[0].color = (0.36, 0.32, 0.28, 1.0)
    ao_r.color_ramp.elements[1].position = 0.85
    ao_r.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_r.inputs["Fac"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs[0].default_value = 0.78
    nt.links.new(mix_worn.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao_r.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Coat Weight"].default_value = 0.14
    bsdf.inputs["Coat Roughness"].default_value = 0.42

    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["To Min"].default_value = 0.44
    r_map.inputs["To Max"].default_value = 0.74
    nt.links.new(w_tot.outputs["Value"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    b_sub = nt.nodes.new("ShaderNodeMath")
    b_sub.operation = 'SUBTRACT'
    nt.links.new(n_gr.outputs["Fac"], b_sub.inputs[0])
    b_sc_m = nt.nodes.new("ShaderNodeMath")
    b_sc_m.operation = 'MULTIPLY'
    b_sc_m.inputs[1].default_value = 1.3
    nt.links.new(r_ws.outputs["Color"], b_sc_m.inputs[0])
    nt.links.new(b_sc_m.outputs["Value"], b_sub.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    bump.inputs["Distance"].default_value = 0.035
    nt.links.new(b_sub.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bev_norm, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_bakelite_grip_mat(mat, use_checkering=True):
    """Dark weathered Soviet plum-mahogany AG-4S Bakelite (muted saturation, seamless normal-gated checkering with zero heel seam!)."""
    nt, bsdf, _ = _clear_mat(mat)
    edge_fac, bev_norm, obj_co = _build_edge_wear_mask(
        nt, -520, 260, bevel_radius=0.10, noise_scale=0.8, wear_gain=1.4, edge_thresh=0.18
    )

    mp_fib = nt.nodes.new("ShaderNodeMapping")
    mp_fib.inputs["Scale"].default_value = (1.4, 0.9, 0.55)
    nt.links.new(obj_co, mp_fib.inputs["Vector"])

    n_fib = nt.nodes.new("ShaderNodeTexNoise")
    n_fib.inputs["Scale"].default_value = 1.45
    n_fib.inputs["Detail"].default_value = 12.0
    n_fib.inputs["Roughness"].default_value = 0.68
    n_fib.inputs["Distortion"].default_value = 2.4
    nt.links.new(mp_fib.outputs["Vector"], n_fib.inputs["Vector"])

    # Muted authentic dark Soviet plum-mahogany Bakelite (NOT neon orange!)
    r_bak = nt.nodes.new("ShaderNodeValToRGB")
    r_bak.color_ramp.elements[0].position = 0.22
    r_bak.color_ramp.elements[0].color = (0.048, 0.017, 0.011, 1.0)  # deep oxidized plum-brown
    em = r_bak.color_ramp.elements.new(0.55)
    em.color = (0.105, 0.036, 0.019, 1.0)  # dark Soviet Bakelite mahogany
    r_bak.color_ramp.elements[2].position = 0.85
    r_bak.color_ramp.elements[2].color = (0.162, 0.064, 0.032, 1.0)  # subdued warm fiber streak
    nt.links.new(n_fib.outputs["Fac"], r_bak.inputs["Fac"])

    mix_ed = nt.nodes.new("ShaderNodeMix")
    mix_ed.data_type = 'RGBA'
    mix_ed.inputs[7].default_value = (0.195, 0.090, 0.050, 1.0)
    nt.links.new(edge_fac, mix_ed.inputs[0])
    nt.links.new(r_bak.outputs["Color"], mix_ed.inputs[6])
    col_out = mix_ed.outputs[2]

    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Coat Weight"].default_value = 0.14
    bsdf.inputs["Coat Roughness"].default_value = 0.36

    if use_checkering:
        chk_path = os.path.join(TEX_DIR, "pkm_bakelite_checkering.png")
        img = bpy.data.images.load(chk_path, check_existing=True)
        img.colorspace_settings.name = 'Non-Color'
        uv_node = nt.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = "GripCheckUV"
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        tex.extension = 'CLIP'
        nt.links.new(uv_node.outputs["UV"], tex.inputs["Vector"])

        # Smooth normal.X gate so checkering ONLY fades onto flat lateral grip flanks (ZERO bottom heel seam!)
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        sep_n = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(geom.outputs["Normal"], sep_n.inputs["Vector"])
        abs_nx = nt.nodes.new("ShaderNodeMath")
        abs_nx.operation = 'ABSOLUTE'
        nt.links.new(sep_n.outputs["X"], abs_nx.inputs[0])
        side_mask = nt.nodes.new("ShaderNodeMapRange")
        side_mask.inputs["From Min"].default_value = 0.58
        side_mask.inputs["From Max"].default_value = 0.78
        side_mask.clamp = True
        nt.links.new(abs_nx.outputs["Value"], side_mask.inputs["Value"])

        # Blend checkering height toward flat 0.85 outside lateral flanks!
        chk_gated = nt.nodes.new("ShaderNodeMix")
        chk_gated.data_type = 'FLOAT'
        chk_gated.inputs[2].default_value = 0.85
        nt.links.new(side_mask.outputs["Result"], chk_gated.inputs[0])
        nt.links.new(tex.outputs["Color"], chk_gated.inputs[3])

        val_r = nt.nodes.new("ShaderNodeMapRange")
        val_r.inputs["To Min"].default_value = 0.45
        val_r.inputs["To Max"].default_value = 1.0
        nt.links.new(chk_gated.outputs[0], val_r.inputs["Value"])

        mix_v = nt.nodes.new("ShaderNodeMix")
        mix_v.data_type = 'RGBA'
        mix_v.blend_type = 'MULTIPLY'
        mix_v.inputs[0].default_value = 0.86
        nt.links.new(col_out, mix_v.inputs[6])
        nt.links.new(val_r.outputs["Result"], mix_v.inputs[7])
        col_out = mix_v.outputs[2]

        rgh_v = nt.nodes.new("ShaderNodeMapRange")
        rgh_v.inputs["To Min"].default_value = 0.66
        rgh_v.inputs["To Max"].default_value = 0.34
        nt.links.new(chk_gated.outputs[0], rgh_v.inputs["Value"])
        nt.links.new(rgh_v.outputs["Result"], bsdf.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.72
        bump.inputs["Distance"].default_value = 0.075
        nt.links.new(chk_gated.outputs[0], bump.inputs["Height"])
        nt.links.new(bev_norm, bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Roughness"].default_value = 0.38
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.10
        bump.inputs["Distance"].default_value = 0.02
        nt.links.new(n_fib.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bev_norm, bump.inputs["Normal"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    nt.links.new(col_out, bsdf.inputs["Base Color"])


def build_olive_ammo_box_mat(mat):
    """Muted, field-dusty Soviet 4BO military olive-drab steel enamel with tight chipped metal corners & field scratches."""
    nt, bsdf, _ = _clear_mat(mat)
    edge_fac, bev_norm, obj_co = _build_edge_wear_mask(
        nt, -520, 280, bevel_radius=0.135, noise_scale=0.58, wear_gain=2.7, edge_thresh=0.10
    )

    n_paint = nt.nodes.new("ShaderNodeTexNoise")
    n_paint.inputs["Scale"].default_value = 0.25
    n_paint.inputs["Detail"].default_value = 8.0
    n_paint.inputs["Roughness"].default_value = 0.65
    nt.links.new(obj_co, n_paint.inputs["Vector"])

    mp_sc = nt.nodes.new("ShaderNodeMapping")
    mp_sc.inputs["Scale"].default_value = (0.35, 1.8, 2.2)
    mp_sc.inputs["Rotation"].default_value = (0.18, -0.25, 0.32)
    nt.links.new(obj_co, mp_sc.inputs["Vector"])

    n_sc = nt.nodes.new("ShaderNodeTexNoise")
    n_sc.inputs["Scale"].default_value = 2.8
    n_sc.inputs["Detail"].default_value = 12.0
    n_sc.inputs["Roughness"].default_value = 0.72
    n_sc.inputs["Distortion"].default_value = 0.35
    nt.links.new(mp_sc.outputs["Vector"], n_sc.inputs["Vector"])

    r_sc = nt.nodes.new("ShaderNodeValToRGB")
    r_sc.color_ramp.elements[0].position = 0.67
    r_sc.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    r_sc.color_ramp.elements[1].position = 0.73
    r_sc.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(n_sc.outputs["Fac"], r_sc.inputs["Fac"])

    chip_tot = nt.nodes.new("ShaderNodeMath")
    chip_tot.operation = 'MAXIMUM'
    chip_tot.use_clamp = True
    nt.links.new(edge_fac, chip_tot.inputs[0])
    nt.links.new(r_sc.outputs["Color"], chip_tot.inputs[1])

    chip_sharp = nt.nodes.new("ShaderNodeValToRGB")
    chip_sharp.color_ramp.elements[0].position = 0.28
    chip_sharp.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    chip_sharp.color_ramp.elements[1].position = 0.44
    chip_sharp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(chip_tot.outputs["Value"], chip_sharp.inputs["Fac"])

    # Muted desaturated military Soviet 4BO khaki-olive (no bright grass green!)
    mix_oli = nt.nodes.new("ShaderNodeMix")
    mix_oli.data_type = 'RGBA'
    mix_oli.inputs[6].default_value = (0.056, 0.066, 0.038, 1.0)
    mix_oli.inputs[7].default_value = (0.090, 0.098, 0.058, 1.0)
    nt.links.new(n_paint.outputs["Fac"], mix_oli.inputs[0])

    mix_steel = nt.nodes.new("ShaderNodeMix")
    mix_steel.data_type = 'RGBA'
    mix_steel.inputs[7].default_value = (0.31, 0.32, 0.33, 1.0)
    nt.links.new(chip_sharp.outputs["Color"], mix_steel.inputs[0])
    nt.links.new(mix_oli.outputs[2], mix_steel.inputs[6])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.samples = 8
    ao.inputs["Distance"].default_value = 1.8
    ao_r = nt.nodes.new("ShaderNodeValToRGB")
    ao_r.color_ramp.elements[0].position = 0.22
    ao_r.color_ramp.elements[0].color = (0.30, 0.25, 0.19, 1.0)
    ao_r.color_ramp.elements[1].position = 0.85
    ao_r.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs["AO"], ao_r.inputs["Fac"])

    mix_ao = nt.nodes.new("ShaderNodeMix")
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs[0].default_value = 0.86
    nt.links.new(mix_steel.outputs[2], mix_ao.inputs[6])
    nt.links.new(ao_r.outputs["Color"], mix_ao.inputs[7])
    nt.links.new(mix_ao.outputs[2], bsdf.inputs["Base Color"])

    m_map = nt.nodes.new("ShaderNodeMapRange")
    m_map.inputs["To Min"].default_value = 0.10
    m_map.inputs["To Max"].default_value = 0.92
    nt.links.new(chip_sharp.outputs["Color"], m_map.inputs["Value"])
    nt.links.new(m_map.outputs["Result"], bsdf.inputs["Metallic"])

    r_map = nt.nodes.new("ShaderNodeMapRange")
    r_map.inputs["To Min"].default_value = 0.56
    r_map.inputs["To Max"].default_value = 0.28
    nt.links.new(chip_sharp.outputs["Color"], r_map.inputs["Value"])
    nt.links.new(r_map.outputs["Result"], bsdf.inputs["Roughness"])

    n_peel = nt.nodes.new("ShaderNodeTexNoise")
    n_peel.inputs["Scale"].default_value = 14.0
    n_peel.inputs["Detail"].default_value = 6.0
    nt.links.new(obj_co, n_peel.inputs["Vector"])

    inv_c = nt.nodes.new("ShaderNodeMath")
    inv_c.operation = 'SUBTRACT'
    inv_c.inputs[0].default_value = 1.0
    nt.links.new(chip_sharp.outputs["Color"], inv_c.inputs[1])

    h_add = nt.nodes.new("ShaderNodeMath")
    h_add.operation = 'ADD'
    p_s = nt.nodes.new("ShaderNodeMath")
    p_s.operation = 'MULTIPLY'
    p_s.inputs[1].default_value = 0.20
    nt.links.new(n_peel.outputs["Fac"], p_s.inputs[0])
    nt.links.new(inv_c.outputs["Value"], h_add.inputs[0])
    nt.links.new(p_s.outputs["Value"], h_add.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.16
    bump.inputs["Distance"].default_value = 0.025
    nt.links.new(h_add.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bev_norm, bump.inputs["Normal"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])


def build_ammo_materials():
    """Realistic desaturated 7.62x54mmR LPS belt materials (olive-steel case, tarnished copper jacket + LPS silver tip)."""
    m_case = bpy.data.materials.get("M_PKM_CaseLacquer")
    if m_case:
        nt, bsdf, _ = _clear_mat(m_case)
        edge_fac, bev_norm, _ = _build_edge_wear_mask(nt, -450, 200, bevel_radius=0.04, noise_scale=2.0, wear_gain=1.4, edge_thresh=0.16)
        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = 'RGBA'
        mix_c.inputs[6].default_value = (0.088, 0.098, 0.060, 1.0)
        mix_c.inputs[7].default_value = (0.34, 0.32, 0.25, 1.0)
        nt.links.new(edge_fac, mix_c.inputs[0])
        nt.links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])
        bsdf.inputs["Metallic"].default_value = 0.78
        bsdf.inputs["Roughness"].default_value = 0.34
        nt.links.new(bev_norm, bsdf.inputs["Normal"])

    m_cop = bpy.data.materials.get("M_PKM_CopperJacket")
    if m_cop:
        nt, bsdf, _ = _clear_mat(m_cop)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Object"], sep.inputs["Vector"])
        tip_m = nt.nodes.new("ShaderNodeMapRange")
        tip_m.inputs["From Min"].default_value = 23.10
        tip_m.inputs["From Max"].default_value = 23.22
        tip_m.clamp = True
        nt.links.new(sep.outputs["Y"], tip_m.inputs["Value"])

        mix_c = nt.nodes.new("ShaderNodeMix")
        mix_c.data_type = 'RGBA'
        mix_c.inputs[6].default_value = (0.48, 0.23, 0.11, 1.0)  # realistic tarnished Russian bimetal copper
        mix_c.inputs[7].default_value = (0.58, 0.60, 0.62, 1.0)  # muted LPS silver tip
        nt.links.new(tip_m.outputs["Result"], mix_c.inputs[0])
        nt.links.new(mix_c.outputs[2], bsdf.inputs["Base Color"])

        mix_met = nt.nodes.new("ShaderNodeMix")
        mix_met.data_type = 'FLOAT'
        mix_met.inputs[2].default_value = 0.94
        mix_met.inputs[3].default_value = 0.65
        nt.links.new(tip_m.outputs["Result"], mix_met.inputs[0])
        nt.links.new(mix_met.outputs[0], bsdf.inputs["Metallic"])

        mix_rgh = nt.nodes.new("ShaderNodeMix")
        mix_rgh.data_type = 'FLOAT'
        mix_rgh.inputs[2].default_value = 0.28
        mix_rgh.inputs[3].default_value = 0.42
        nt.links.new(tip_m.outputs["Result"], mix_rgh.inputs[0])
        nt.links.new(mix_rgh.outputs[0], bsdf.inputs["Roughness"])

    m_lnk = bpy.data.materials.get("M_PKM_BeltLink")
    if m_lnk:
        build_blued_steel_mat(m_lnk, heat_soot=False, wear_mult=1.1, dark_base=(0.022, 0.023, 0.025))


def make_decal_material(name, img_path, tint=(1.0, 1.0, 1.0), metallic=0.1, roughness=0.52, bump_str=0.0, alpha_scale=0.92):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    mix_sh = nt.nodes.new("ShaderNodeMixShader")
    trans = nt.nodes.new("ShaderNodeBsdfTransparent")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")

    img = bpy.data.images.load(img_path, check_existing=True)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.extension = 'CLIP'

    col_m = nt.nodes.new("ShaderNodeMix")
    col_m.data_type = 'RGBA'
    col_m.blend_type = 'MULTIPLY'
    col_m.inputs[0].default_value = 1.0
    col_m.inputs[7].default_value = (*tint, 1.0)
    nt.links.new(tex.outputs["Color"], col_m.inputs[6])
    nt.links.new(col_m.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness

    if bump_str > 0.0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.invert = True
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = 0.022
        nt.links.new(tex.outputs["Alpha"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    a_mul = nt.nodes.new("ShaderNodeMath")
    a_mul.operation = 'MULTIPLY'
    a_mul.inputs[1].default_value = alpha_scale
    nt.links.new(tex.outputs["Alpha"], a_mul.inputs[0])

    nt.links.new(a_mul.outputs["Value"], mix_sh.inputs["Fac"])
    nt.links.new(trans.outputs["BSDF"], mix_sh.inputs[1])
    nt.links.new(bsdf.outputs["BSDF"], mix_sh.inputs[2])
    nt.links.new(mix_sh.outputs["Shader"], out.inputs["Surface"])
    return mat


def make_decal_quad(name, corners_xyz, mat, col, uv_coords=None, subdiv_u=1, subdiv_v=1):
    """Create a UV-mapped decal quad (optionally subdivided for shrinkwrapping over stamped ribs!)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    p0, p1, p2, p3 = [Vector(c) for c in corners_xyz]  # BL, BR, TR, TL
    uvs = uv_coords or [(0, 0), (1, 0), (1, 1), (0, 1)]
    u0, v0 = uvs[0]
    u1, v1 = uvs[2]

    grid = []
    for j in range(subdiv_v + 1):
        tv = j / subdiv_v
        row = []
        for i in range(subdiv_u + 1):
            tu = i / subdiv_u
            bot = p0.lerp(p1, tu)
            top = p3.lerp(p2, tu)
            row.append(bm.verts.new(bot.lerp(top, tv)))
        grid.append(row)

    for j in range(subdiv_v):
        for i in range(subdiv_u):
            f = bm.faces.new((grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]))
            f_uvs = [
                (u0 + (u1 - u0) * (i / subdiv_u), v0 + (v1 - v0) * (j / subdiv_v)),
                (u0 + (u1 - u0) * ((i + 1) / subdiv_u), v0 + (v1 - v0) * (j / subdiv_v)),
                (u0 + (u1 - u0) * ((i + 1) / subdiv_u), v0 + (v1 - v0) * ((j + 1) / subdiv_v)),
                (u0 + (u1 - u0) * (i / subdiv_u), v0 + (v1 - v0) * ((j + 1) / subdiv_v)),
            ]
            for lp, uv in zip(f.loops, f_uvs):
                lp[uv_layer].uv = uv

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_obj(obj, col)
    me.materials.append(mat)
    obj.visible_shadow = False
    return obj


# ============================================================================
# PRECISION LEGACY CLEANUP (REMOVE MISALIGNED LEGACY RIVETS & BROKEN COVER WIRES!)
# ============================================================================

def delete_welded_islands_matching(obj, predicate, weld_dist=0.004):
    """Identify welded topological islands on a mesh and delete all matching islands cleanly."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld_dist)
    bm.verts.ensure_lookup_table()
    visited = set()
    to_del_verts = []
    deleted_islands = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        pts = [x.co for x in comp]
        mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        sz = mx - mn
        ctr = 0.5 * (mn + mx)
        if predicate(len(comp), mn, mx, sz, ctr):
            to_del_verts.extend(comp)
            deleted_islands += 1
    if to_del_verts:
        bmesh.ops.delete(bm, geom=to_del_verts, context='VERTS')
    bm.to_mesh(me)
    bm.free()
    me.update()
    return deleted_islands


def delete_faces_in_region(obj, predicate):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    to_del = [f for f in bm.faces if predicate(f)]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    bm.to_mesh(me)
    bm.free()
    me.update()
    return len(to_del)


def clean_pkm_cover_geometry(cov_obj):
    """Remove detached skinny floating wire pipes + ALL legacy rear-sight islands cleanly; bevel sharp cover creases!"""
    def is_cover_junk(n, mn, mx, sz, ctr):
        # 1. Two skinny detached floating pipe-wires at X=±1.60, Y=-2.61..22.69, Z=10.92..12.77 (circled in user Image 2!)
        if 1.35 <= abs(ctr.x) <= 1.85 and sz.x < 0.45 and sz.y > 18.0 and mn.z > 10.5:
            return True
        # 2. ALL legacy rear sight islands (base, leaf, drum, front rail, cross-bar, retainer pins)
        if ctr.z > 11.8 and -3.0 <= ctr.y <= 16.8 and abs(ctr.x) <= 2.1 and sz.y < 14.0:
            return True
        if 0.8 <= mn.y and mx.y <= 16.8 and mn.z >= 10.9 and abs(ctr.x) <= 1.9 and sz.y < 10.0:
            return True
        # Small rear-sight detent pin at Y=-2.31
        if abs(ctr.x) < 0.3 and -2.6 <= ctr.y <= -2.0 and ctr.z > 10.5 and sz.y < 0.8:
            return True
        return False

    del_cnt = delete_welded_islands_matching(cov_obj, is_cover_junk)
    # Also sweep any leftover faces above Z=12.15 in rear sight region Y in [0.5, 16.0]
    del_f = delete_faces_in_region(
        cov_obj,
        lambda f: all(v.co.z > 12.15 and 0.5 <= v.co.y <= 16.0 and abs(v.co.x) <= 2.0 for v in f.verts)
    )
    print(f"Cleaned PKM_Cover: deleted {del_cnt} detached wire/sight islands + {del_f} stray faces")

    # Smooth cover lines: gentle bevel on sharp hard creases (>32 deg) so top cover stamped shoulders look crisp & realistic!
    mod = cov_obj.modifiers.new("CoverEdgeBevel", 'BEVEL')
    mod.width = 0.045
    mod.segments = 2
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(32.0)
    mod.use_clamp_overlap = True
    bpy.context.view_layer.objects.active = cov_obj
    cov_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    cov_obj.select_set(False)
    set_smooth_weighted(cov_obj, 36.0)


def clean_wpn_root_legacy_rivets(wpn_obj):
    """Remove all 10 legacy flat-disc rivet cylinders on receiver walls so our BVH-snapped domed rivets have ZERO double-overlap!"""
    def is_legacy_rivet(n, mn, mx, sz, ctr):
        # Exact signature found by audit_rivets_hinges.py: 0.65<=sz.y<=0.85, 0.65<=sz.z<=0.85 in receiver Y[-7, 32]
        if -7.0 <= ctr.y <= 31.5 and 3.0 <= ctr.z <= 11.0:
            if 0.62 <= sz.y <= 0.88 and 0.62 <= sz.z <= 0.88 and (sz.x > 4.8 or abs(ctr.x) > 2.2):
                return True
        return False

    del_cnt = delete_welded_islands_matching(wpn_obj, is_legacy_rivet)
    print(f"Removed legacy flat-disc receiver rivets: {del_cnt} islands")


def extract_material_submesh(src_obj, mat_name, new_name, col, subsurf_levels=2):
    me = src_obj.data
    mat_idx = next((i for i, m in enumerate(me.materials) if m and m.name == mat_name), None)
    if mat_idx is None:
        return None
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    keep = [f for f in bm.faces if f.material_index == mat_idx]
    if not keep:
        bm.free()
        return None
    bm_new = bmesh.new()
    vmap = {}
    for f in keep:
        nv = []
        for v in f.verts:
            if v.index not in vmap:
                vmap[v.index] = bm_new.verts.new(v.co)
            nv.append(vmap[v.index])
        try:
            bm_new.faces.new(nv)
        except ValueError:
            pass
    bmesh.ops.remove_doubles(bm_new, verts=bm_new.verts, dist=0.005)
    bmesh.ops.recalc_face_normals(bm_new, faces=bm_new.faces)
    bmesh.ops.delete(bm, geom=keep, context='FACES')
    bm.to_mesh(me)
    bm.free()
    me.update()

    new_me = bpy.data.meshes.new(new_name)
    bm_new.to_mesh(new_me)
    bm_new.free()
    new_obj = bpy.data.objects.new(new_name, new_me)
    link_obj(new_obj, col)
    new_me.materials.append(me.materials[mat_idx])
    new_me.polygons.foreach_set("use_smooth", [True] * len(new_me.polygons))

    if subsurf_levels > 0:
        bm_c = bmesh.new()
        bm_c.from_mesh(new_me)
        crease_layer = bm_c.edges.layers.float.verify()
        for e in bm_c.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(65.0):
                e[crease_layer] = 0.78
            elif len(e.link_faces) == 1:
                e[crease_layer] = 0.90
        bm_c.to_mesh(new_me)
        bm_c.free()

        mod = new_obj.modifiers.new("Subsurf", 'SUBSURF')
        mod.levels = subsurf_levels
        mod.render_levels = subsurf_levels
        mod.uv_smooth = 'PRESERVE_BOUNDARIES'
        bpy.context.view_layer.objects.active = new_obj
        new_obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        new_obj.select_set(False)
    new_obj.data.polygons.foreach_set("use_smooth", [True] * len(new_obj.data.polygons))
    return new_obj


def assign_grip_checkering_uv(grip_obj):
    """Continuous planar projection UV along canted grip axis — zero discontinuity seams (gated cleanly in shader by Normal.X!)."""
    me = grip_obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_layer = bm.loops.layers.uv.new("GripCheckUV")

    y_top, z_top = -0.90, 1.35
    y_bot, z_bot = -3.35, -7.85
    axis_v = Vector((0.0, y_bot - y_top, z_bot - z_top))
    L = axis_v.length
    v_dir = axis_v.normalized()
    u_dir = Vector((0.0, v_dir.z, -v_dir.y)).normalized()

    for f in bm.faces:
        for lp in f.loops:
            p = lp.vert.co
            d = Vector((0.0, p.y - y_top, p.z - z_top))
            v_param = d.dot(v_dir) / L
            u_param = 0.5 + d.dot(u_dir) / 4.15
            lp[uv_layer].uv = (u_param, v_param)
    bm.to_mesh(me)
    bm.free()
    me.update()


# ============================================================================
# REAL-WORLD SOVIET PKM 3D GEOMETRY UPGRADES (ZERO-FLOAT BVH SNAPPED!)
# ============================================================================

def build_slotted_flash_hider(mat_body, col):
    bm = bmesh.new()
    bm_add_cyl(bm, (0, 79.35, BARREL_Z), (0, 80.35, BARREL_Z), 1.16, 1.16, segs=24, bevel_ends=0.04)
    bm_add_cyl(bm, (0, 79.55, BARREL_Z), (0, 80.22, BARREL_Z), 1.24, 1.24, segs=6, bevel_ends=0.04)
    bm_add_cyl(bm, (0, 80.35, BARREL_Z), (0, 81.18, BARREL_Z), 1.06, 1.02, segs=28, bevel_ends=0.03)
    bm_add_cyl(bm, (0, 81.15, BARREL_Z), (0, 81.72, BARREL_Z), 1.14, 1.24, segs=30, bevel_ends=0.03)
    bm_add_cyl(bm, (0, 79.40, BARREL_Z), (0, 81.50, BARREL_Z), 0.72, 0.72, segs=24, cap=True)

    n_slots = 5
    rib_half = math.radians(19.0)
    y_a, y_b = 81.62, 84.45
    r_out_a, r_out_b = 1.23, 1.43
    r_in_a, r_in_b = 0.84, 0.96
    arc_steps = 4
    for s in range(n_slots):
        a_mid = (s + 0.5) * (2.0 * math.pi / n_slots) - math.pi * 0.5
        a0, a1 = a_mid - rib_half, a_mid + rib_half
        ring_a_out, ring_a_in, ring_b_out, ring_b_in = [], [], [], []
        for k in range(arc_steps + 1):
            ang = a0 + (a1 - a0) * (k / arc_steps)
            cx, cz = math.cos(ang), math.sin(ang)
            ring_a_out.append(bm.verts.new((cx * r_out_a, y_a, BARREL_Z + cz * r_out_a)))
            ring_a_in.append(bm.verts.new((cx * r_in_a, y_a, BARREL_Z + cz * r_in_a)))
            ring_b_out.append(bm.verts.new((cx * r_out_b, y_b, BARREL_Z + cz * r_out_b)))
            ring_b_in.append(bm.verts.new((cx * r_in_b, y_b, BARREL_Z + cz * r_in_b)))
        rib_faces = []
        for k in range(arc_steps):
            rib_faces.append(bm.faces.new((ring_a_out[k], ring_a_out[k + 1], ring_b_out[k + 1], ring_b_out[k])))
            rib_faces.append(bm.faces.new((ring_b_in[k], ring_b_in[k + 1], ring_a_in[k + 1], ring_a_in[k])))
        rib_faces.append(bm.faces.new((ring_a_in[0], ring_a_out[0], ring_b_out[0], ring_b_in[0])))
        rib_faces.append(bm.faces.new((ring_a_out[-1], ring_a_in[-1], ring_b_in[-1], ring_b_out[-1])))
        rib_edges = list({e for f in rib_faces for e in f.edges})
        bmesh.ops.bevel(bm, geom=rib_edges, offset=0.025, segments=1, affect='EDGES', clamp_overlap=True)

    segs = 30
    y_c0, y_c1 = 84.36, 85.02
    ro0, ro1, ri0, ri1 = 1.43, 1.46, 0.96, 1.04
    v_o0, v_o1, v_i0, v_i1 = [], [], [], []
    for k in range(segs):
        ang = (k / segs) * 2.0 * math.pi
        cx, cz = math.cos(ang), math.sin(ang)
        v_o0.append(bm.verts.new((cx * ro0, y_c0, BARREL_Z + cz * ro0)))
        v_o1.append(bm.verts.new((cx * ro1, y_c1, BARREL_Z + cz * ro1)))
        v_i0.append(bm.verts.new((cx * ri0, y_c0, BARREL_Z + cz * ri0)))
        v_i1.append(bm.verts.new((cx * ri1, y_c1, BARREL_Z + cz * ri1)))
    for k in range(segs):
        kn = (k + 1) % segs
        bm.faces.new((v_o0[k], v_o0[kn], v_o1[kn], v_o1[k]))
        bm.faces.new((v_i1[k], v_i1[kn], v_i0[kn], v_i0[k]))
        bm.faces.new((v_o1[k], v_o1[kn], v_i1[kn], v_i1[k]))
        bm.faces.new((v_i0[k], v_i0[kn], v_o0[kn], v_o0[k]))

    return make_mesh_obj("PKM_SlottedFlashHider", bm, mat_body, col, smooth_deg=34.0)


def build_front_sight_gas_barrel_details(mat_body, mat_steel, col):
    bm_b = bmesh.new()
    bm_s = bmesh.new()

    bm_add_cyl(bm_b, (0, 29.8, BARREL_Z), (0, 32.8, BARREL_Z), 1.48, 1.44, segs=32, bevel_ends=0.05)
    bm_add_cyl(bm_b, (0, 32.8, BARREL_Z), (0, 35.4, BARREL_Z), 1.34, 1.24, segs=32, bevel_ends=0.04)
    bm_add_cyl(bm_b, (0, 35.4, BARREL_Z), (0, 36.3, BARREL_Z), 1.18, 1.12, segs=32, bevel_ends=0.03)

    n_flutes = 6
    y_f0, y_f1 = 36.8, 57.5
    for k in range(n_flutes):
        ang = (k / n_flutes) * 2.0 * math.pi + math.pi / 6.0
        r_mid = 1.04
        cx, cz = math.cos(ang) * r_mid, math.sin(ang) * r_mid
        bm_add_cyl(bm_b, (cx, y_f0, BARREL_Z + cz), (cx * 0.94, y_f1, BARREL_Z + cz * 0.94), 0.16, 0.13, segs=10, bevel_ends=0.06)

    for py in (59.5, 62.2):
        bm_add_cyl(bm_s, (-1.42, py, 6.95), (1.42, py, 6.95), 0.15, 0.15, segs=12, bevel_ends=0.03)
    bm_add_cyl(bm_b, (0, 58.2, GAS_Z), (0, 62.0, GAS_Z), 1.38, 1.36, segs=24, bevel_ends=0.05)
    bm_add_cyl(bm_b, (0, 61.9, GAS_Z), (0, 63.3, GAS_Z), 1.22, 1.18, segs=18, bevel_ends=0.04)
    bm_add_cyl(bm_s, (0, 63.2, GAS_Z), (0, 64.05, GAS_Z), 0.88, 0.84, segs=18, bevel_ends=0.03)
    for k in range(6):
        ang = k * (math.pi / 3.0)
        bm_add_beveled_box(
            bm_b,
            (math.cos(ang) * 1.05, 62.65, GAS_Z + math.sin(ang) * 1.05),
            (0.28, 0.95, 0.28),
            bevel=0.03, segs=1, rot_euler=(0, ang, 0)
        )
    bm_add_cyl(bm_s, (-1.38, 62.4, GAS_Z), (1.38, 62.4, GAS_Z), 0.15, 0.15, segs=12, bevel_ends=0.02)

    bm_add_beveled_box(bm_b, (-1.45, 60.4, 5.55), (0.55, 0.75, 0.65), bevel=0.06, segs=2)
    for seg_i in range(12):
        a0 = (seg_i / 12.0) * 2.0 * math.pi
        a1 = ((seg_i + 1) / 12.0) * 2.0 * math.pi
        p0 = (-1.95 - 0.12 * math.sin(a0), 60.4 + 0.72 * math.cos(a0), 4.75 + 0.85 * math.sin(a0))
        p1 = (-1.95 - 0.12 * math.sin(a1), 60.4 + 0.72 * math.cos(a1), 4.75 + 0.85 * math.sin(a1))
        bm_add_cyl(bm_b, p0, p1, 0.11, 0.11, segs=8, cap=False)

    bm_add_cyl(bm_b, (0, 52.8, GAS_Z), (0, 53.6, GAS_Z), 1.14, 1.14, segs=24, bevel_ends=0.04)
    for vy in (54.4, 55.6, 56.8):
        for sx in (-1.0, 1.0):
            bm_add_cyl(bm_b, (sx * 0.92, vy, GAS_Z), (sx * 1.08, vy, GAS_Z), 0.24, 0.22, segs=12, bevel_ends=0.02)
            bm_add_cyl(bm_s, (sx * 0.96, vy, GAS_Z), (sx * 1.10, vy, GAS_Z), 0.13, 0.13, segs=10)

    bm_add_cyl(bm_b, (0, 37.8, GAS_Z), (0, 39.2, GAS_Z), 1.18, 1.14, segs=24, bevel_ends=0.04)
    for py in (34.5, 37.2):
        bm_add_cyl(bm_s, (-1.85, py, 5.10), (1.85, py, 5.10), 0.17, 0.17, segs=12, bevel_ends=0.03)

    for py in (76.65, 78.75):
        bm_add_cyl(bm_s, (-1.28, py, 6.72), (1.28, py, 6.72), 0.15, 0.15, segs=12, bevel_ends=0.03)
    bm_add_cyl(bm_s, (-0.98, 77.65, 12.65), (0.98, 77.65, 12.65), 0.36, 0.36, segs=20, bevel_ends=0.04)
    bm_add_cyl(bm_b, (0.0, 77.65, 12.80), (0.0, 77.65, 14.32), 0.13, 0.11, segs=14, bevel_ends=0.02)
    for sx in (-0.82, 0.82):
        bm_add_beveled_box(bm_b, (sx, 77.65, 13.75), (0.24, 1.45, 2.35), bevel=0.05, segs=2)

    return (
        make_mesh_obj("PKM_BarrelGasDetails", bm_b, mat_body, col, smooth_deg=35.0),
        make_mesh_obj("PKM_BarrelGasSteelPins", bm_s, mat_steel, col, smooth_deg=35.0),
    )


def build_folded_bipod(mat_body, mat_steel, col):
    bm = bmesh.new()
    bm_pin = bmesh.new()

    bm_add_cyl(bm, (0, 58.6, GAS_Z), (0, 60.4, GAS_Z), 1.44, 1.44, segs=24, bevel_ends=0.04)
    bm_add_beveled_box(bm, (0.0, 59.4, 3.20), (2.75, 1.55, 1.15), bevel=0.08, segs=2)
    bm_add_cyl(bm_pin, (-1.65, 59.4, 3.15), (1.65, 59.4, 3.15), 0.22, 0.22, segs=16, bevel_ends=0.03)

    for sx in (-1.0, 1.0):
        bm_add_beveled_box(bm, (sx * 1.48, 58.8, 3.10), (0.48, 1.65, 0.95), bevel=0.05, segs=2)
        p_front = Vector((sx * 1.52, 58.4, 3.08))
        p_rear = Vector((sx * 1.44, 38.4, 2.70))
        mid = 0.5 * (p_front + p_rear)
        L = (p_rear - p_front).length
        bm_add_beveled_box(bm, mid, (0.42, L, 0.92), bevel=0.06, segs=2, rot_euler=(0.019, 0.0, sx * 0.004))
        bm_add_beveled_box(bm, mid + Vector((sx * 0.19, 0, 0)), (0.14, L - 2.2, 0.42), bevel=0.03, segs=2, rot_euler=(0.019, 0.0, sx * 0.004))
        for fy in (54.0, 48.0, 42.0):
            # Seat firmly flush into bipod outer channel flange (X = sx * 1.68)
            bm_add_domed_rivet(bm_pin, (sx * 1.69, fy, 2.95 - (58.0 - fy) * 0.015), (sx, 0, 0), radius=0.13, height=0.08, embed_depth=0.18)
        bm_add_beveled_box(bm, (sx * 1.38, 37.2, 2.55), (0.68, 3.10, 1.35), bevel=0.07, segs=2)
        for ty in (36.1, 36.8, 37.5, 38.2):
            bm_add_beveled_box(bm, (sx * 1.42, ty, 1.88), (0.58, 0.36, 0.22), bevel=0.02, segs=1)
        bm_add_domed_rivet(bm_pin, (sx * 1.68, 38.4, 2.65), (sx, 0, 0), radius=0.17, height=0.09, embed_depth=0.18)

    bm_add_beveled_box(bm, (0.0, 36.8, 2.55), (2.45, 0.55, 0.42), bevel=0.05, segs=2)
    bm_add_cyl(bm_pin, (-1.15, 36.8, 2.15), (1.15, 36.8, 2.15), 0.09, 0.09, segs=10)

    return (
        make_mesh_obj("PKM_Bipod", bm, mat_body, col, smooth_deg=35.0),
        make_mesh_obj("PKM_BipodPins", bm_pin, mat_steel, col, smooth_deg=35.0),
    )


def build_receiver_rivets_and_hardware(wpn_obj, mat_body, mat_steel, col):
    """BVHTree surface-snapped Soviet PKM domed rivet matrix (MATHEMATICALLY ZERO FLOATING / ZERO DOUBLE RIVETS!) + concentric coil springs."""
    bm_b = bmesh.new()
    bm_s = bmesh.new()
    bvh = build_bvh(wpn_obj)

    snapped_ok = 0
    snapped_skip = 0

    def place_snapped_rivet(bm_target, side_x, ry, rz, radius=0.22, is_pin=False):
        nonlocal snapped_ok, snapped_skip
        origin = (side_x * 4.2, ry, rz)
        ray_dir = (-side_x, 0.0, 0.0)
        res = raycast_snap_rivet(bvh, origin, ray_dir, max_dist=3.2, min_align=0.88)
        if res is None:
            snapped_skip += 1
            print(f"  SKIPPED_NO_WALL side={side_x:+.0f} Y={ry:.2f} Z={rz:.2f}")
            return
        hit, norm = res
        # Reject if hit fell onto a thin recessed flange or charging handle rail far off the main wall (|X| < 2.25)
        if abs(hit.x) < 2.25:
            snapped_skip += 1
            print(f"  SKIPPED_DEEP_WALL side={side_x:+.0f} Y={ry:.2f} Z={rz:.2f} hitX={hit.x:.2f}")
            return
        if is_pin:
            bm_add_axis_pin(bm_target, hit, norm, radius=radius, protrude=0.08, embed_depth=0.24)
        else:
            bm_add_domed_rivet(bm_target, hit, norm, radius=radius, height=radius * 0.54, embed_depth=0.24)
        snapped_ok += 1

    # --- 1. EXACT SYMMETRICAL SOVIET PKM RIVET MATRIX (ALL ON REAL WALL Z >= 3.30 cm!) ---
    # Port (-X) side rivets (strictly avoiding ejection dust cover Y=[7.9..18.4], Z=[3.4..7.3])
    port_rivets = [
        # Rear stock trunnion 2x2 (exact authentic positions where legacy flat discs lived!)
        (-5.41, 6.59, 0.25), (-3.68, 6.59, 0.25),
        (-5.41, 4.10, 0.25), (-3.68, 4.10, 0.25),
        # Lower double-wall receiver rail rivets seated firmly ON wall at Z=3.32 (well above Z=2.85 floor!)
        (2.40, 3.35, 0.19), (5.80, 3.35, 0.19),
        (20.20, 3.35, 0.19), (22.50, 3.35, 0.19),
        # Front trunnion & feed-block structural rivets (exact legacy positions + clean symmetry)
        (22.50, 7.04, 0.24), (24.31, 7.04, 0.24),
        (26.19, 10.30, 0.23),
        (27.60, 7.10, 0.24), (29.99, 7.15, 0.25),
        (27.60, 4.00, 0.23), (29.99, 3.98, 0.25),
    ]
    for ry, rz, rad in port_rivets:
        place_snapped_rivet(bm_b, -1.0, ry, rz, radius=rad)

    # Starboard (+X) side rivets (strictly avoiding scalloped charging track Y=[-2.3..15.1], Z=[3.5..7.0]!)
    stbd_rivets = [
        # Rear stock trunnion 2x2 (cleanly matched to port side, ZERO ghost double discs!)
        (-5.41, 6.59, 0.25), (-3.68, 6.59, 0.25),
        (-5.41, 4.10, 0.25), (-3.68, 4.10, 0.25),
        # Lower rail rivets seated cleanly ON wall above floor (Z=3.28)
        (-1.40, 3.30, 0.19), (2.40, 3.30, 0.19), (6.40, 3.30, 0.19),
        (10.60, 3.30, 0.19), (14.60, 3.30, 0.19), (18.60, 3.30, 0.19),
        # Upper narrow strip rivets above scalloped guide track (cleanly above track Z=7.0 -> Z=7.22!)
        (3.80, 7.22, 0.17), (9.00, 7.22, 0.17), (13.60, 7.22, 0.17),
        # Front trunnion & feed-block structural rivets (exact authentic positions!)
        (22.50, 7.04, 0.24), (22.50, 3.82, 0.24), (24.31, 3.82, 0.24),
        (26.19, 10.30, 0.23),
        (27.60, 7.10, 0.24), (29.99, 7.15, 0.25),
        (27.60, 4.00, 0.23), (29.99, 3.98, 0.25),
    ]
    for ry, rz, rad in stbd_rivets:
        place_snapped_rivet(bm_b, +1.0, ry, rz, radius=rad)

    # Trigger-group hammer & sear cross-axis pins (seated cleanly on port side wall at Z=3.35)
    for py in (1.20, 4.40):
        place_snapped_rivet(bm_s, -1.0, py, 3.38, radius=0.22, is_pin=True)

    # Trigger guard underside mounting rivets — raycast UPWARD directly onto trigger guard plate at X=±0.42!
    for ry in (2.25, 8.50):
        for sx in (-0.42, 0.42):
            res = raycast_snap_rivet(bvh, (sx, ry, -0.4), (0, 0, 1), max_dist=2.2, min_align=0.85)
            if res is not None:
                hit, norm = res
                bm_add_domed_rivet(bm_b, hit, norm, radius=0.12, height=0.065, embed_depth=0.14)
                snapped_ok += 1

    print(f"BVH_SNAPPED_RIVETS: placed={snapped_ok} skipped={snapped_skip}")

    # --- 2. LEFT-SIDE (-X) SOVIET ROTARY SAFETY SELECTOR LEVER (П / О) ---
    # Snapped cleanly onto X = -2.50 wall (no gap behind boss!)
    res_saf = raycast_snap_rivet(bvh, (-4.0, -0.6, 4.55), (1, 0, 0))
    wx = res_saf[0].x if res_saf else -2.50
    bm_add_cyl(bm_b, (wx + 0.15, -0.6, 4.55), (wx - 0.34, -0.6, 4.55), 0.40, 0.36, segs=20, bevel_ends=0.04)
    bm_add_cyl(bm_s, (wx - 0.28, -0.6, 4.55), (wx - 0.40, -0.6, 4.55), 0.17, 0.17, segs=14, bevel_ends=0.02)
    bm_add_beveled_box(bm_b, (wx - 0.28, 0.72, 4.68), (0.20, 2.48, 0.52), bevel=0.05, segs=2, rot_euler=(0.08, 0, 0))
    bm_add_beveled_box(bm_b, (wx - 0.44, 1.82, 4.82), (0.38, 0.74, 0.64), bevel=0.06, segs=2)
    for sz in (4.60, 4.75, 4.90, 5.05):
        bm_add_beveled_box(bm_s, (wx - 0.62, 1.82, sz), (0.07, 0.62, 0.055), bevel=0.01, segs=1)
    bm_add_domed_rivet(bm_s, (wx, -2.15, 4.75), (-1, 0, 0), radius=0.13, height=0.07, embed_depth=0.18)
    bm_add_domed_rivet(bm_s, (wx, 2.25, 4.95), (-1, 0, 0), radius=0.13, height=0.07, embed_depth=0.18)

    # --- 3. CONCENTRIC COIL TORSION SPRINGS ON EXACT AUDITED HINGE ROD AXES! ---
    # 1) Port ejection-port dust cover hinge rod (exact center audited: X=-2.71, Z=7.11, Y=11.4..14.8!)
    bm_add_coil_spring(bm_s, (-2.71, 11.4, 7.11), (-2.71, 14.8, 7.11), coil_r=0.28, wire_r=0.046, turns=6)
    # 2) Port link-exit chute hinge rod (exact center audited on PKM_Cover: X=-3.01, Z=11.92, Y=19.1..20.3!)
    bm_add_coil_spring(bm_s, (-3.01, 19.10, 11.92), (-3.01, 20.30, 11.92), coil_r=0.24, wire_r=0.038, turns=4)
    # 3) Starboard belt-feed flap hinge rod (exact center audited on PKM_Cover: X=+5.03, Z=11.92, Y=19.35..20.90!)
    bm_add_coil_spring(bm_s, (5.03, 19.35, 11.92), (5.03, 20.90, 11.92), coil_r=0.24, wire_r=0.038, turns=4)

    # --- 4. STARBOARD (+X) QUICK-CHANGE BARREL RELEASE LOCK LEVER ---
    res_br = raycast_snap_rivet(bvh, (4.0, 27.6, 8.2), (-1, 0, 0))
    rx = res_br[0].x if res_br else 2.50
    bm_add_beveled_box(bm_b, (rx + 0.18, 27.6, 8.35), (0.38, 2.85, 0.78), bevel=0.06, segs=2)
    for sy in (26.6, 27.1, 27.6, 28.1, 28.6):
        bm_add_beveled_box(bm_s, (rx + 0.37, sy, 8.35), (0.07, 0.20, 0.64), bevel=0.01, segs=1)

    return (
        make_mesh_obj("PKM_ReceiverHardware", bm_b, mat_body, col, smooth_deg=35.0),
        make_mesh_obj("PKM_ReceiverSteelHardware", bm_s, mat_steel, col, smooth_deg=35.0),
    )


def build_precision_rear_tangent_sight(mat_body, mat_steel, col):
    """Precision Soviet PKM Rear Tangent Sight seated seamlessly into PKM_Cover roof (ZERO gap or floating horns!)."""
    bm_b = bmesh.new()
    bm_s = bmesh.new()

    # 1. Heavy Machined Sight Base deeply embedded into sloped PKM_Cover top deck (Z = 11.15..13.10 -> 0.0mm air gap!)
    bm_add_beveled_box(bm_b, (0.0, 6.8, 12.12), (2.44, 10.8, 1.96), bevel=0.09, segs=2)
    # Tapered front weld ramp seamlessly blending over front cover step (Y = 12.0..14.6)
    bm_add_beveled_box(bm_b, (0.0, 12.9, 12.10), (2.24, 2.90, 1.18), bevel=0.08, segs=2, rot_euler=(-0.15, 0, 0))
    # Dual curved protective front sight ears (Y = 9.8..12.4)
    for sx in (-1.12, 1.12):
        bm_add_beveled_box(bm_b, (sx, 11.0, 13.38), (0.36, 2.55, 1.38), bevel=0.06, segs=2)
        bm_add_beveled_box(bm_b, (sx, 4.6, 13.05), (0.30, 6.20, 0.65), bevel=0.04, segs=2)
    bm_add_cyl(bm_s, (-1.42, 11.2, 13.55), (1.42, 11.2, 13.55), 0.17, 0.17, segs=14, bevel_ends=0.03)

    # 2. Graduated Steel Tangent Sight Leaf + 15 Machined Elevation Teeth
    bm_add_beveled_box(bm_b, (0.0, 6.6, 13.52), (1.76, 9.20, 0.34), bevel=0.04, segs=2, rot_euler=(0.025, 0, 0))
    for i in range(15):
        ty = 2.6 + i * 0.54
        tz = 13.46 + i * 0.013
        for sx in (-0.90, 0.90):
            bm_add_beveled_box(bm_s, (sx, ty, tz), (0.14, 0.24, 0.30), bevel=0.02, segs=1)

    # 3. Dual Side-Pinch Knurled Elevation Slider
    bm_add_beveled_box(bm_b, (0.0, 4.85, 13.62), (2.28, 1.35, 0.68), bevel=0.06, segs=2)
    for sx in (-1.22, 1.22):
        bm_add_beveled_box(bm_s, (sx, 4.85, 13.64), (0.34, 1.05, 0.56), bevel=0.04, segs=2)
        for ky in (4.50, 4.68, 4.86, 5.04, 5.22):
            bm_add_beveled_box(bm_b, (sx + (0.16 if sx > 0 else -0.16), ky, 13.64), (0.08, 0.08, 0.48), bevel=0.01, segs=1)

    # 4. Rear V-Notch Sight Blade & Iconic PKM Knurled Windage Adjustment Drum
    bm_add_beveled_box(bm_b, (-0.56, 2.25, 14.08), (0.72, 0.68, 0.95), bevel=0.05, segs=2)
    bm_add_beveled_box(bm_b, (0.56, 2.25, 14.08), (0.72, 0.68, 0.95), bevel=0.05, segs=2)
    bm_add_beveled_box(bm_b, (0.0, 2.25, 13.78), (0.48, 0.64, 0.36), bevel=0.03, segs=1)
    bm_add_cyl(bm_s, (-1.15, 2.25, 13.95), (1.85, 2.25, 13.95), 0.16, 0.16, segs=14, bevel_ends=0.02)
    bm_add_cyl(bm_b, (1.08, 2.25, 13.95), (1.78, 2.25, 13.95), 0.46, 0.46, segs=24, bevel_ends=0.05)
    for k in range(14):
        ang = (k / 14.0) * 2.0 * math.pi
        bm_add_beveled_box(
            bm_s,
            (1.44, 2.25 + math.cos(ang) * 0.46, 13.95 + math.sin(ang) * 0.46),
            (0.56, 0.06, 0.06), bevel=0.01, segs=1, rot_euler=(ang, 0, 0)
        )
    bm_add_cyl(bm_s, (-1.22, 2.25, 13.95), (-0.98, 2.25, 13.95), 0.32, 0.32, segs=16, bevel_ends=0.03)

    # 5. Front Cover Hinge Pin & Serrated Rear Latch Push-Button
    bm_add_cyl(bm_s, (-2.35, 26.6, 10.65), (2.35, 26.6, 10.65), 0.22, 0.22, segs=16, bevel_ends=0.04)
    for kz in (9.66, 9.84, 10.02, 10.20, 10.38):
        bm_add_beveled_box(bm_s, (0.0, -5.94, kz), (0.86, 0.12, 0.07), bevel=0.01, segs=1)

    o_b = make_mesh_obj("PKM_RearTangentSight", bm_b, mat_body, col, smooth_deg=35.0)
    o_s = make_mesh_obj("PKM_RearTangentSightSteel", bm_s, mat_steel, col, smooth_deg=35.0)

    mat_scale = make_decal_material(
        "M_PKM_SightScale", os.path.join(TEX_DIR, "pkm_rear_sight_scale.png"),
        tint=(0.88, 0.87, 0.83), metallic=0.05, roughness=0.48, bump_str=0.25, alpha_scale=0.95
    )
    corners = [
        (-0.80, 2.55, 13.635),
        (0.80, 2.55, 13.635),
        (0.80, 10.85, 13.842),
        (-0.80, 10.85, 13.842),
    ]
    make_decal_quad("PKM_RearSightScale_Decal", corners, mat_scale, col)
    return o_b, o_s


def build_stock_buttplate_and_hardware(mat_body, mat_steel, col):
    """Front stock steel ferrule + ribbed buttplate + flip-up shoulder rest + sling swivel + LEVEL flush pistol grip steel ferrule."""
    bm_b = bmesh.new()
    bm_s = bmesh.new()

    # 1. Front Blued-Steel Stock Ferrule Collar (Y = -8.25..-6.35)
    bm_add_beveled_box(bm_b, (0.0, -7.25, 5.24), (4.16, 1.95, 4.90), bevel=0.14, segs=3)
    for sx in (-2.08, 2.08):
        for rz in (3.95, 6.50):
            bm_add_domed_rivet(bm_s, (sx, -7.25, rz), (1 if sx > 0 else -1, 0, 0), radius=0.17, height=0.095, embed_depth=0.20)

    # 2. Stamped Ribbed Steel Buttplate Cap
    bm_add_beveled_box(bm_b, (0.0, -35.42, 2.75), (2.92, 1.25, 13.15), bevel=0.18, segs=3)
    for i in range(9):
        rz = -2.4 + i * 1.25
        bm_add_beveled_box(bm_b, (0.0, -36.04, rz), (2.32, 0.16, 0.36), bevel=0.04, segs=2)
    bm_add_cyl(bm_s, (0.0, -35.95, 4.85), (0.0, -36.14, 4.85), 0.72, 0.68, segs=22, bevel_ends=0.04)
    bm_add_beveled_box(bm_b, (0.0, -36.16, 4.85), (0.28, 0.08, 0.85), bevel=0.01, segs=1)
    for sz in (-3.05, 8.25):
        bm_add_cyl(bm_s, (0.0, -35.92, sz), (0.0, -36.12, sz), 0.26, 0.24, segs=16, bevel_ends=0.03)
        bm_add_beveled_box(bm_b, (0.0, -36.14, sz), (0.42, 0.08, 0.08), bevel=0.01, segs=1)

    # 3. Hinged Flip-Up Steel Shoulder Rest Flap (плечевой упор)
    bm_add_cyl(bm_b, (-1.28, -35.35, 9.48), (1.28, -35.35, 9.48), 0.36, 0.36, segs=18, bevel_ends=0.04)
    bm_add_cyl(bm_s, (-1.42, -35.35, 9.48), (1.42, -35.35, 9.48), 0.18, 0.18, segs=14, bevel_ends=0.02)
    bm_add_beveled_box(bm_b, (0.0, -31.95, 9.48), (2.48, 6.75, 0.28), bevel=0.06, segs=2, rot_euler=(-0.035, 0, 0))
    for sx in (-1.18, 1.18):
        bm_add_beveled_box(bm_b, (sx, -31.95, 9.32), (0.22, 6.65, 0.42), bevel=0.04, segs=2, rot_euler=(-0.035, 0, 0))
    bm_add_beveled_box(bm_b, (0.0, -28.55, 9.52), (2.25, 0.55, 0.34), bevel=0.06, segs=2, rot_euler=(0.30, 0, 0))
    bm_add_beveled_box(bm_b, (0.0, -32.10, 9.65), (0.85, 4.80, 0.14), bevel=0.04, segs=2, rot_euler=(-0.035, 0, 0))

    # 4. Left-Side Recessed Steel Rear Sling Swivel Loop (seated cleanly on lower-rear stock toe, single unified plate!)
    bm_add_beveled_box(bm_b, (-1.42, -33.6, -1.75), (0.30, 2.35, 1.25), bevel=0.05, segs=2)
    for sy in (-34.45, -32.75):
        bm_add_cyl(bm_s, (-1.46, sy, -1.75), (-1.62, sy, -1.75), 0.16, 0.15, segs=12, bevel_ends=0.02)
    for seg_i in range(14):
        a0 = (seg_i / 14.0) * 2.0 * math.pi
        a1 = ((seg_i + 1) / 14.0) * 2.0 * math.pi
        p0 = (-1.88 - 0.18 * math.sin(a0), -33.6 + 0.95 * math.cos(a0), -2.30 + 0.72 * math.sin(a0))
        p1 = (-1.88 - 0.18 * math.sin(a1), -33.6 + 0.95 * math.cos(a1), -2.30 + 0.72 * math.sin(a1))
        bm_add_cyl(bm_b, p0, p1, 0.11, 0.11, segs=8, cap=False)

    # 5. LEVEL, FLUSH Pistol Grip Steel Ferrule Collar (seated directly against receiver Z=2.31..2.86, zero crooked tilt!)
    bm_add_beveled_box(bm_b, (0.0, -1.03, 2.52), (3.42, 4.65, 0.64), bevel=0.10, segs=2)
    bm_add_cyl(bm_s, (0.0, -3.28, -8.52), (0.0, -3.28, -8.70), 0.40, 0.36, segs=18, bevel_ends=0.03)

    return (
        make_mesh_obj("PKM_StockButtplateHardware", bm_b, mat_body, col, smooth_deg=35.0),
        make_mesh_obj("PKM_StockSteelScrews", bm_s, mat_steel, col, smooth_deg=35.0),
    )


def build_upgraded_carry_handle_grip(mat_bakelite, mat_body, mat_steel, col):
    ch_obj = bpy.data.objects.get("PKM_CarryHandle")
    if ch_obj:
        me = ch_obj.data
        w_idx = next((i for i, m in enumerate(me.materials) if m and m.name == "M_PKM_WoodStock"), None)
        if w_idx is not None:
            delete_faces_in_region(ch_obj, lambda f: f.material_index == w_idx)

    bm_g = bmesh.new()
    bm_m = bmesh.new()
    bm_s = bmesh.new()
    cx, cz = -6.78, 13.48
    y_start, y_end = 20.55, 30.10
    n_rings, segs = 38, 28
    prev_ring = None
    for i in range(n_rings + 1):
        t = i / n_rings
        y = y_start + t * (y_end - y_start)
        base_r = 1.48 + 0.24 * math.sin(t * math.pi)
        groove = 0.0
        if 0.12 <= t <= 0.88:
            gt = (t - 0.12) / 0.76 * 6.0
            frac = gt - math.floor(gt)
            if 0.34 <= frac <= 0.66:
                groove = -0.18 * math.sin((frac - 0.34) / 0.32 * math.pi)
        rx, rz = base_r * 1.02 + groove, base_r * 0.94 + groove
        ring = [bm_g.verts.new((cx + math.cos((k / segs) * 2.0 * math.pi) * rx, y, cz + math.sin((k / segs) * 2.0 * math.pi) * rz)) for k in range(segs)]
        if prev_ring is not None:
            for k in range(segs):
                kn = (k + 1) % segs
                bm_g.faces.new((prev_ring[k], prev_ring[kn], ring[kn], ring[k]))
        prev_ring = ring

    bm_add_cyl(bm_m, (cx, 20.15, cz), (cx, 20.72, cz), 1.46, 1.54, segs=24, bevel_ends=0.05)
    bm_add_cyl(bm_m, (cx, 29.95, cz), (cx, 30.52, cz), 1.54, 1.46, segs=24, bevel_ends=0.05)
    bm_add_cyl(bm_s, (cx, 19.95, cz), (cx, 20.22, cz), 0.62, 0.58, segs=6, bevel_ends=0.04)

    return (
        make_mesh_obj("PKM_CarryHandleGrip", bm_g, mat_bakelite, col, smooth_deg=45.0),
        make_mesh_obj("PKM_CarryHandleFerrules", bm_m, mat_body, col, smooth_deg=35.0),
        make_mesh_obj("PKM_CarryHandleSteel", bm_s, mat_steel, col, smooth_deg=35.0),
    )


def shrinkwrap_decal_onto_surface(decal_obj, target_objs, axis_dir, offset=0.018):
    """Project subdivided stencil mesh smoothly over stamped steel ribs so ribs NEVER poke through stencil text!"""
    # Build combined BVH of target_objs
    bm_all = bmesh.new()
    for tobj in target_objs:
        bm_t = bmesh.new()
        bm_t.from_mesh(tobj.data)
        bmesh.ops.triangulate(bm_t, faces=bm_t.faces)
        vmap = {}
        for f in bm_t.faces:
            nv = []
            for v in f.verts:
                if v.index not in vmap:
                    vmap[v.index] = bm_all.verts.new(tobj.matrix_world @ v.co)
                nv.append(vmap[v.index])
            try:
                bm_all.faces.new(nv)
            except ValueError:
                pass
        bm_t.free()
    bvh = BVHTree.FromBMesh(bm_all)
    bm_all.free()

    ray_d = Vector(axis_dir).normalized()
    me = decal_obj.data
    for v in me.vertices:
        start = v.co - ray_d * 0.8  # start outside surface
        hit, norm, idx, dist = bvh.ray_cast(start, ray_d, 2.5)
        if hit is not None:
            v.co = hit - ray_d * offset
    me.update()


def build_ammo_box_details_and_stencils(mat_olive, mat_body, mat_steel, col):
    bm_o = bmesh.new()
    bm_s = bmesh.new()
    bm_b = bmesh.new()

    for sy_wall, sgn in ((25.06, 1.0), (15.18, -1.0)):
        for rz in (-3.6, -6.9, -10.2):
            bm_add_beveled_box(bm_o, (0.0, sy_wall + sgn * 0.08, rz), (17.8, 0.24, 0.68), bevel=0.09, segs=2)
        for sx in (-10.45, 10.45):
            bm_add_beveled_box(bm_o, (sx, sy_wall + sgn * 0.06, -7.2), (0.42, 0.22, 11.4), bevel=0.06, segs=2)

    for rz in (-3.8, -10.6):
        bm_add_beveled_box(bm_o, (11.08, 20.12, rz), (0.20, 7.6, 0.52), bevel=0.07, segs=2)
        bm_add_beveled_box(bm_o, (-10.68, 20.12, rz), (0.20, 7.6, 0.52), bevel=0.07, segs=2)

    # Port (-X) clasp latch rivets snapped cleanly onto PKM_Box BVH!
    box_obj = bpy.data.objects["PKM_Box"]
    box_bvh = build_bvh(box_obj)
    for ry in (18.4, 21.8):
        for rz in (-4.4, -8.6):
            res = raycast_snap_rivet(box_bvh, (-13.0, ry, rz), (1, 0, 0), max_dist=3.0, min_align=0.80)
            if res is not None:
                bm_add_domed_rivet(bm_s, res[0], res[1], radius=0.17, height=0.09, embed_depth=0.18)

    bm_add_cyl(bm_s, (-11.68, 18.7, -6.4), (-11.68, 21.5, -6.4), 0.11, 0.11, segs=10, bevel_ends=0.02)
    bm_add_beveled_box(bm_b, (-11.55, 20.12, -9.85), (0.26, 2.20, 0.55), bevel=0.05, segs=2)

    o_o = make_mesh_obj("PKM_BoxStampedRibs", bm_o, mat_olive, col, smooth_deg=35.0)
    o_b = make_mesh_obj("PKM_BoxLatchDark", bm_b, mat_body, col, smooth_deg=35.0)
    o_s = make_mesh_obj("PKM_BoxHardwarePins", bm_s, mat_steel, col, smooth_deg=35.0)

    # Conformal shrinkwrapped stencils (wrap cleanly over every horizontal stiffening rib with ZERO poking!)
    mat_st_wide = make_decal_material(
        "M_PKM_BoxStencilWide", os.path.join(TEX_DIR, "pkm_box_stencil.png"),
        tint=(0.78, 0.76, 0.68), metallic=0.02, roughness=0.74, alpha_scale=0.82
    )
    mat_st_side = make_decal_material(
        "M_PKM_BoxStencilSide", os.path.join(TEX_DIR, "pkm_box_side_stencil.png"),
        tint=(0.78, 0.76, 0.68), metallic=0.02, roughness=0.74, alpha_scale=0.82
    )
    q_front = make_decal_quad(
        "PKM_BoxStencil_Front",
        [(7.6, 25.35, -10.8), (-7.6, 25.35, -10.8), (-7.6, 25.35, -3.2), (7.6, 25.35, -3.2)],
        mat_st_wide, col, subdiv_u=24, subdiv_v=36
    )
    shrinkwrap_decal_onto_surface(q_front, [box_obj, o_o], (0, -1, 0), offset=0.020)

    q_rear = make_decal_quad(
        "PKM_BoxStencil_Rear",
        [(-7.6, 14.90, -10.8), (7.6, 14.90, -10.8), (7.6, 14.90, -3.2), (-7.6, 14.90, -3.2)],
        mat_st_wide, col, subdiv_u=24, subdiv_v=36
    )
    shrinkwrap_decal_onto_surface(q_rear, [box_obj, o_o], (0, 1, 0), offset=0.020)

    q_side = make_decal_quad(
        "PKM_BoxStencil_Starboard",
        [(11.30, 16.4, -10.1), (11.30, 23.8, -10.1), (11.30, 23.8, -4.2), (11.30, 16.4, -4.2)],
        mat_st_side, col, subdiv_u=16, subdiv_v=20
    )
    shrinkwrap_decal_onto_surface(q_side, [box_obj, o_o], (-1, 0, 0), offset=0.020)
    return o_o, o_b, o_s


def add_receiver_markings_decals(wpn_obj, col):
    """Port-side cold-stamped ZiD + ПКМ 1974 № АБ-4812 & П/О decals snapped flush to real X=-2.50 receiver wall!"""
    bvh = build_bvh(wpn_obj)
    res = raycast_snap_rivet(bvh, (-4.0, 0.0, 6.5), (1, 0, 0))
    wx = (res[0].x - 0.016) if res else -2.516

    mat_mark = make_decal_material(
        "M_PKM_ReceiverMarkings", os.path.join(TEX_DIR, "pkm_receiver_markings.png"),
        tint=(0.72, 0.74, 0.76), metallic=0.85, roughness=0.38, bump_str=0.45, alpha_scale=0.86
    )
    make_decal_quad(
        "PKM_ReceiverStamp_Port",
        [
            (wx, 3.1, 5.65),
            (wx, -3.7, 5.65),
            (wx, -3.7, 7.60),
            (wx, 3.1, 7.60),
        ],
        mat_mark, col,
        uv_coords=[(0.05, 0.34), (0.895, 0.34), (0.895, 0.85), (0.05, 0.85)]
    )
    make_decal_quad(
        "PKM_SafetyMark_P",
        [(wx, -1.75, 4.95), (wx, -2.50, 4.95), (wx, -2.50, 5.65), (wx, -1.75, 5.65)],
        mat_mark, col,
        uv_coords=[(0.06, 0.06), (0.14, 0.06), (0.14, 0.27), (0.06, 0.27)]
    )
    make_decal_quad(
        "PKM_SafetyMark_O",
        [(wx, 2.70, 5.00), (wx, 1.95, 5.00), (wx, 1.95, 5.70), (wx, 2.70, 5.70)],
        mat_mark, col,
        uv_coords=[(0.19, 0.06), (0.27, 0.06), (0.27, 0.27), (0.19, 0.27)]
    )


def upgrade_charging_handle_serrations(mat_steel, col):
    bm = bmesh.new()
    for sx in (4.1, 4.5, 4.9, 5.3, 5.7, 6.1):
        bm_add_beveled_box(bm, (sx, 11.26, 5.28), (0.16, 0.14, 0.94), bevel=0.02, segs=1)
    bm_add_cyl(bm, (3.25, 12.6, 4.72), (3.25, 12.6, 5.85), 0.18, 0.18, segs=12, bevel_ends=0.02)
    return make_mesh_obj("PKM_ChargeHandleDetails", bm, mat_steel, col, smooth_deg=35.0)


def main():
    bpy.ops.wm.open_mainfile(filepath=LEGACY_BLEND)
    col_up = get_or_create_collection("PKM_Upgraded_Details")

    wpn = bpy.data.objects["WPN_root"]
    cov = bpy.data.objects["PKM_Cover"]

    # 1. Remove legacy flash hider cone + ALL 10 legacy flat-disc rivets + legacy buttstock side sling stub on WPN_root!
    del_fh = delete_faces_in_region(wpn, lambda f: all(v.co.y > 79.32 for v in f.verts))
    print(f"Replaced legacy flash hider faces: {del_fh}")
    clean_wpn_root_legacy_rivets(wpn)
    # Remove legacy buttstock side metal strap at Y<-31, Z<1.5 (replaced cleanly by our new ribbed buttplate + recessed sling swivel!)
    del_st = delete_faces_in_region(wpn, lambda f: all(v.co.y < -30.5 and v.co.z < 2.0 and abs(v.co.x) > 1.28 for v in f.verts))
    print(f"Removed legacy buttstock side strap faces: {del_st}")

    # 2. Remove detached skinny pipe wires & ALL leftover rear sight islands on PKM_Cover + bevel creases!
    clean_pkm_cover_geometry(cov)

    # 3. Extract & smooth Wood Stock + AG-4S Bakelite Grip (continuous seamless UV!)
    stock_obj = extract_material_submesh(wpn, "M_PKM_WoodStock", "PKM_Stock_LaminatedBirch", col_up, subsurf_levels=2)
    grip_obj = extract_material_submesh(wpn, "M_PKM_WoodGrip", "PKM_Grip_AG4S_Bakelite", col_up, subsurf_levels=2)
    if grip_obj:
        assign_grip_checkering_uv(grip_obj)

    # 4. Calibrated Muted Realistic Soviet Materials
    mat_body = bpy.data.materials["M_PKM_Body"]
    mat_steel = bpy.data.materials["M_PKM_Steel"]
    mat_wood = bpy.data.materials["M_PKM_WoodStock"]
    mat_grip = bpy.data.materials["M_PKM_WoodGrip"]
    mat_olive = bpy.data.materials["M_PKM_OliveBox"]

    build_blued_steel_mat(mat_body, heat_soot=True, wear_mult=1.0)
    build_raw_steel_mat(mat_steel)
    build_laminated_birchwood_mat(mat_wood)
    build_bakelite_grip_mat(mat_grip, use_checkering=True)
    build_olive_ammo_box_mat(mat_olive)
    build_ammo_materials()

    mat_ch_bak = bpy.data.materials.new("M_PKM_CarryHandleBakelite")
    build_bakelite_grip_mat(mat_ch_bak, use_checkering=False)

    for nm in ("WPN_root", "PKM_Box", "PKM_BoxLid", "PKM_CarryHandle", "PKM_Charge", "PKM_Latch", "PKM_Trigger"):
        o = bpy.data.objects.get(nm)
        if o and o.type == 'MESH':
            set_smooth_weighted(o, 35.0)

    # 5. Construct all zero-float BVH-snapped real-world Soviet PKM upgrades!
    build_slotted_flash_hider(mat_body, col_up)
    build_front_sight_gas_barrel_details(mat_body, mat_steel, col_up)
    build_folded_bipod(mat_body, mat_steel, col_up)
    build_receiver_rivets_and_hardware(wpn, mat_body, mat_steel, col_up)
    build_precision_rear_tangent_sight(mat_body, mat_steel, col_up)
    build_stock_buttplate_and_hardware(mat_body, mat_steel, col_up)
    build_upgraded_carry_handle_grip(mat_ch_bak, mat_body, mat_steel, col_up)
    build_ammo_box_details_and_stencils(mat_olive, mat_body, mat_steel, col_up)
    add_receiver_markings_decals(wpn, col_up)
    upgrade_charging_handle_serrations(mat_steel, col_up)

    total_polys = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render)
    total_verts = sum(len(o.data.vertices) for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render)
    print(f"CONCEPT_R2_STATS: meshes={sum(1 for o in bpy.data.objects if o.type=='MESH')} verts={total_verts} polys={total_polys}")

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print(f"SAVED_CONCEPT_R2_BLEND: {OUT_BLEND}")


if __name__ == "__main__":
    main()
