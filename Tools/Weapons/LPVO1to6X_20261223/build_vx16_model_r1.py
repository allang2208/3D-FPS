"""VX-16 1-6x24 LPVO — AAA Production Model R1 Builder, Dual-4K Matte PBR OptiX Baker & 5-Variant 3-LOD FBX Exporter.

Matte Finish Calibration (User Approved R2 + Matte Spec):
  - Tube & Turrets (Atlas 1: VX16_Tube 4K TC_BC7): Matte Bead-Blasted Silver-Gray 6061-T6 Anodized Aluminum
    (linear BaseColor ~0.175-0.195, Metallic ~0.38, Roughness ~0.58-0.64 -> authentic non-glare matte silver-gray!)
    + darker matte slate collars + matte charcoal EPDM diopter sleeve + crisp laser legends on turret caps/saddle!
  - Cantilever 1913-QD Mount + ZoomRing + M16/ASH12 Saddles (Atlas 2: VX16_Mount 4K TC_BC7):
    Matte Dark Gunmetal 7075-T6 (linear BaseColor ~0.042-0.052, Metallic ~0.40, Roughness ~0.56-0.63)
    + stainless Torx T15 cap screws & titanium recoil lugs + crimson micro accents + rotating 1..6 zoom markings!
  - Optical Slots:
    * VX16_ObjGlass: Opaque emerald-sapphire multi-coated AR front lens (prevents hipfire tube see-through!)
    * LPVO_Glass:    Exact Ø 39.4 mm (R=19.70 mm) flat rear ocular PiP lens disk at X=-121.2 mm (matched natively by
                     ScopeOpticalPresentation::ResolveFittedGlass + upgraded Radius=1.97f!)

Exports 5 Active Non-Nanite 3-LOD StaticMeshes (15 FBXs) to F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LPVO1to6X_20261223\Model_R1\FBX\:
  - SM_VX16_Picatinny_LOD{0,1,2}.fbx  (13 long guns: M4A1, SVCh, QBZ-191, A762, SVD, PKM, LMG201, AKM, M870, Saiga-12K, Super90, M249, M24)
  - SM_VX16_ZoomRing_LOD{0,1,2}.fbx   (Shared rotating zoom ring & skeletonized throw lever at origin (0,0,0) -> attaches to ZoomRing socket!)
  - SM_VX16_HK416_LOD{0,1,2}.fbx      (Exact 0.0000 mm Kabsch bind-pose transform + transformed SightRear/Front/Up/ZoomRing sockets!)
  - SM_VX16_M16A2_LOD{0,1,2}.fbx      (Integrated contoured M16 carry-handle inverted-U saddle in matte gunmetal PBR!)
  - SM_VX16_ASH12_LOD{0,1,2}.fbx      (Integrated ASH-12 rail shoe shifted +13 mm to center beneath 62 mm clamp, paired with OpticAlongCM=9.7f!)
"""
import bpy, bmesh, math, json, time, os
from math import sin, cos, pi, tau, radians
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np

t0 = time.time()
OUT_ROOT    = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LPVO1to6X_20261223\Model_R1')
FBX_DIR     = OUT_ROOT / 'FBX'
TEX_DIR     = OUT_ROOT / 'Textures'
RAW_DIR     = Path(r'D:\FPS3D\FPSGAME\Work\LPVO1to6X_20261223\Model_R1\RawBakes')
HK_XFORM_P  = Path(r'D:\FPS3D\FPSGAME\Work\LPVO1to6X_20261223\hk416_lpvo_xform.json')
M16_BLEND   = Path(r'D:\FPS3D\FPSGAME\SourceAssets\M16OpticSeat20261015\Exports\lpvo_1_6x_Editable.blend')
ASH_BLEND   = Path(r'D:\FPS3D\FPSGAME\SourceAssets\ASH12OpticSeat20261015\Working\lpvo_1_6x.blend')

for d in (OUT_ROOT, FBX_DIR, TEX_DIR, RAW_DIR):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

col_tube  = bpy.data.collections.new('VX16_TubeParts')
col_mount = bpy.data.collections.new('VX16_MountParts')
col_ring  = bpy.data.collections.new('VX16_ZoomRingParts')
col_glass = bpy.data.collections.new('VX16_GlassParts')
for c in (col_tube, col_mount, col_ring, col_glass):
    scene.collection.children.link(c)

MM = 0.001
OPT_Z = 40.0
ZOOM_X = -71.0
TURRET_X = 2.0

# ==============================================================================
# 1. MATTE SILVER-GRAY x MATTE DARK GUNMETAL SOURCE MATERIALS (UE 5.8 ACES CALIBRATED!)
# ==============================================================================
def make_src_mat(name, base_col, metallic=0.40, rough=0.60,
                 bump_scale=0.0, bump_str=0.0, aniso_x=1.0, edge_wear=0.0,
                 wear_col=(0.30, 0.32, 0.35), dark_crevice=0.46):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough

    # Crisp crevice AO darkening for machined CNC depth
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 24
    ao.inputs['Distance'].default_value = 0.011
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.color_ramp.elements[0].position = 0.14
    ao_ramp.color_ramp.elements[0].color = (dark_crevice, dark_crevice, dark_crevice, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs['AO'], ao_ramp.inputs['Fac'])

    mix_col = nt.nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs['Factor'].default_value = 0.65
    mix_col.inputs['A'].default_value = (*base_col, 1.0)
    nt.links.new(ao_ramp.outputs['Color'], mix_col.inputs['B'])
    col_out = mix_col.outputs['Result']

    # Subtle matte CNC edge burnish (crisp form readability without glossy look!)
    if edge_wear > 0.0:
        geom = nt.nodes.new('ShaderNodeNewGeometry')
        pramp = nt.nodes.new('ShaderNodeValToRGB')
        pramp.color_ramp.elements[0].position = 0.542
        pramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        pramp.color_ramp.elements[1].position = 0.596
        pramp.color_ramp.elements[1].color = (edge_wear, edge_wear, edge_wear, 1)
        nt.links.new(geom.outputs['Pointiness'], pramp.inputs['Fac'])
        ew_mix = nt.nodes.new('ShaderNodeMix')
        ew_mix.data_type = 'RGBA'
        nt.links.new(pramp.outputs['Color'], ew_mix.inputs['Factor'])
        nt.links.new(col_out, ew_mix.inputs['A'])
        ew_mix.inputs['B'].default_value = (*wear_col, 1.0)
        col_out = ew_mix.outputs['Result']

    # Ultra-fine matte micro bead-blast surface grain (high frequency -> crisp matte anodized texture!)
    if bump_scale > 0.0 and bump_str > 0.0:
        tex_c = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (aniso_x, 1.0, 1.0)
        noi = nt.nodes.new('ShaderNodeTexNoise')
        noi.inputs['Scale'].default_value = bump_scale
        noi.inputs['Detail'].default_value = 12.0
        noi.inputs['Roughness'].default_value = 0.62
        bmp = nt.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = bump_str
        bmp.inputs['Distance'].default_value = 0.00018
        nt.links.new(tex_c.outputs['Object'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], noi.inputs['Vector'])
        nt.links.new(noi.outputs['Fac'], bmp.inputs['Height'])
        nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = 0.25
        mr.inputs['From Max'].default_value = 0.75
        mr.inputs['To Min'].default_value = max(0.12, rough - 0.05)
        mr.inputs['To Max'].default_value = min(0.95, rough + 0.05)
        nt.links.new(noi.outputs['Fac'], mr.inputs['Value'])
        nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])

    nt.links.new(col_out, bsdf.inputs['Base Color'])
    return m

# MATTE Bead-Blasted Silver-Gray Cerakote / Hard-Anodized Aluminum Scope Tube & Turrets (ZERO glossy glare!)
M_SILVER       = make_src_mat('SRC_MatteSilver',    (0.180, 0.195, 0.214), 0.38, 0.60, bump_scale=1200.0, bump_str=0.055, edge_wear=0.22, wear_col=(0.34, 0.36, 0.39))
M_SILVER_DARK  = make_src_mat('SRC_MatteSlate',     (0.095, 0.105, 0.118), 0.34, 0.64, bump_scale=1300.0, bump_str=0.060, edge_wear=0.20, wear_col=(0.22, 0.24, 0.27))
M_SILVER_CAP   = make_src_mat('SRC_MatteTurret',    (0.155, 0.168, 0.186), 0.40, 0.58, bump_scale=1150.0, bump_str=0.050, edge_wear=0.24, wear_col=(0.31, 0.33, 0.36))
M_STEEL_TRIM   = make_src_mat('SRC_MatteTrimBand',  (0.058, 0.064, 0.072), 0.46, 0.52, bump_scale=1200.0, bump_str=0.030)
# MATTE Dark Gunmetal 7075-T6 Skeletal Cantilever Mount & Split Rings
M_GUNMETAL     = make_src_mat('SRC_MatteGunmetal',  (0.044, 0.049, 0.058), 0.42, 0.58, bump_scale=1180.0, bump_str=0.055, edge_wear=0.26, wear_col=(0.17, 0.19, 0.22))
M_GUNMETAL_DK  = make_src_mat('SRC_MatteGunDark',   (0.030, 0.034, 0.041), 0.38, 0.62, bump_scale=1280.0, bump_str=0.055, edge_wear=0.22, wear_col=(0.14, 0.16, 0.18))
M_RING_CAP     = make_src_mat('SRC_MatteRingCap',   (0.048, 0.054, 0.064), 0.44, 0.56, bump_scale=1150.0, bump_str=0.050, edge_wear=0.26, wear_col=(0.18, 0.20, 0.23))
# Precision Fasteners, Recoil Lugs, EPDM Rubber, Optical Baffle & Crimson Micro-Accents
M_TITANIUM     = make_src_mat('SRC_MatteTitanium',  (0.240, 0.260, 0.285), 0.78, 0.40, bump_scale=980.0,  bump_str=0.030, aniso_x=4.0)
M_STEEL        = make_src_mat('SRC_SatinSteel',     (0.360, 0.382, 0.408), 0.86, 0.34, bump_scale=1100.0, bump_str=0.020)
M_EPDM         = make_src_mat('SRC_MatteEPDM',      (0.022, 0.024, 0.028), 0.00, 0.82, bump_scale=1500.0, bump_str=0.085)
M_BAFFLE       = make_src_mat('SRC_OpticalBaffle',  (0.008, 0.009, 0.011), 0.00, 0.92)
M_CRIMSON      = make_src_mat('SRC_MatteCrimson',   (0.420, 0.022, 0.026), 0.36, 0.50, bump_scale=1100.0, bump_str=0.025, edge_wear=0.16, wear_col=(0.60, 0.10, 0.10))
M_INK_WHITE    = make_src_mat('SRC_LaserWhite',     (0.760, 0.785, 0.805), 0.00, 0.62)

# Placeholder materials for separate optical slots (replaced cleanly on UE 5.8 import!)
M_OBJ_GLASS    = bpy.data.materials.new('VX16_ObjGlass')
M_LPVO_GLASS   = bpy.data.materials.new('LPVO_Glass')

# ==============================================================================
# 2. PRECISION HARD-SURFACE BUILDERS WITH TRUE WEIGHTED NORMALS (weight=100!)
# ==============================================================================
def finalize_part(name, bm, mat, coll, bevel_mm=0.0, bevel_segs=2, sharp_deg=34.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if bevel_mm > 0.0:
        bv = ob.modifiers.new('Bevel', 'BEVEL')
        bv.width = bevel_mm * MM
        bv.segments = bevel_segs
        bv.limit_method = 'ANGLE'
        bv.angle_limit = radians(30.0)
        bv.use_clamp_overlap = True
        bpy.ops.object.modifier_apply(modifier=bv.name)
    # Apply true Face-Area-Weighted Normals so flat faces stay razor-flat and cylinders stay buttery-smooth!
    ob.data.set_sharp_from_angle(angle=radians(sharp_deg))
    wn = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    wn.weight = 100
    bpy.ops.object.modifier_apply(modifier=wn.name)
    return ob

def add_revolve_x(name, profile_xr, mat, segs=72, z_off=OPT_Z, y_off=0.0, coll=col_tube,
                  closed_caps=(False, False), sharp_deg=36.0):
    bm = bmesh.new()
    rings = []
    for x_mm, r_mm in profile_xr:
        rings.append([bm.verts.new((x_mm * MM, (y_off + r_mm * cos(i * tau / segs)) * MM,
                                    (z_off + r_mm * sin(i * tau / segs)) * MM)) for i in range(segs)])
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
    if closed_caps[0]:
        bm.faces.new(list(reversed(rings[0])))
    if closed_caps[1]:
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=0.0, sharp_deg=sharp_deg)

def add_hollow_tube_x(name, out_prof, in_prof, mat, segs=72, z_off=OPT_Z, y_off=0.0, coll=col_tube, sharp_deg=36.0):
    bm = bmesh.new()
    def build_rings(prof):
        return [[bm.verts.new((x_mm * MM, (y_off + r_mm * cos(i * tau / segs)) * MM,
                               (z_off + r_mm * sin(i * tau / segs)) * MM)) for i in range(segs)]
                for x_mm, r_mm in prof]
    ro, ri = build_rings(out_prof), build_rings(in_prof)
    for k in range(len(ro) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((ro[k][i], ro[k + 1][i], ro[k + 1][j], ro[k][j]))
    for k in range(len(ri) - 1):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((ri[k][j], ri[k + 1][j], ri[k + 1][i], ri[k][i]))
    for i in range(segs):
        j = (i + 1) % segs
        bm.faces.new((ro[0][j], ri[0][j], ri[0][i], ro[0][i]))
        bm.faces.new((ro[-1][i], ri[-1][i], ri[-1][j], ro[-1][j]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=0.0, sharp_deg=sharp_deg)

def add_cyl(name, center_mm, r_mm, length_mm, mat, segs=40, axis='Z', bevel_mm=0.22, coll=col_tube, sharp_deg=34.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=r_mm * MM, radius2=r_mm * MM, depth=length_mm * MM)
    if axis == 'X':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, 'Y'))
    elif axis == 'Y':
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, 'X'))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center_mm) * MM)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=2, sharp_deg=sharp_deg)

def add_box(name, x0, x1, y0, y1, z0, z1, mat, bevel_mm=0.45, segs=2, coll=col_mount):
    bm = bmesh.new()
    sx, sy, sz = abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM
    cx, cy, cz = 0.5 * (x0 + x1) * MM, 0.5 * (y0 + y1) * MM, 0.5 * (z0 + z1) * MM
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=(sx, sy, sz))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(cx, cy, cz))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, sharp_deg=34.0)

def add_extrude_xz(name, poly_xz_mm, y0_mm, y1_mm, mat, bevel_mm=0.45, segs=2, coll=col_mount):
    bm = bmesh.new()
    v0 = [bm.verts.new((x * MM, y0_mm * MM, z * MM)) for x, z in poly_xz_mm]
    v1 = [bm.verts.new((x * MM, y1_mm * MM, z * MM)) for x, z in poly_xz_mm]
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    n = len(poly_xz_mm)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, sharp_deg=34.0)

def add_extrude_yz(name, poly_yz_mm, x0_mm, x1_mm, mat, bevel_mm=0.35, segs=2, coll=col_mount):
    bm = bmesh.new()
    v0 = [bm.verts.new((x0_mm * MM, y * MM, z * MM)) for y, z in poly_yz_mm]
    v1 = [bm.verts.new((x1_mm * MM, y * MM, z * MM)) for y, z in poly_yz_mm]
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    n = len(poly_yz_mm)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, sharp_deg=34.0)

def add_knurl_ring(name, center_mm, r_base, r_tip, width_mm, teeth, mat, axis='X',
                   duty=0.45, coll=col_tube, bevel_mm=0.10):
    bm = bmesh.new()
    hw = 0.5 * width_mm * MM
    dtheta = tau / teeth
    for k in range(teeth):
        a0 = k * dtheta
        a_b0 = a0 - 0.5 * dtheta * (duty + 0.14)
        a_t0 = a0 - 0.5 * dtheta * duty
        a_t1 = a0 + 0.5 * dtheta * duty
        a_b1 = a0 + 0.5 * dtheta * (duty + 0.14)
        pts = [
            (r_base * cos(a_b0), r_base * sin(a_b0)),
            (r_tip  * cos(a_t0), r_tip  * sin(a_t0)),
            (r_tip  * cos(a_t1), r_tip  * sin(a_t1)),
            (r_base * cos(a_b1), r_base * sin(a_b1)),
        ]
        def pt3(u, v, d):
            if axis == 'X': return (d, u * MM, v * MM)
            if axis == 'Y': return (u * MM, d, v * MM)
            return (u * MM, v * MM, d)
        v_neg = [bm.verts.new(pt3(u, v, -hw)) for u, v in pts]
        v_pos = [bm.verts.new(pt3(u, v,  hw)) for u, v in pts]
        bm.faces.new(list(reversed(v_neg)))
        bm.faces.new(v_pos)
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((v_neg[i], v_neg[j], v_pos[j], v_pos[i]))
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center_mm) * MM)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return finalize_part(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=1, sharp_deg=34.0)

def add_torx_bolt(name, pos_mm, axis='Z', sign=1.0, r_head=2.15, h_head=1.55, mat=M_STEEL, coll=col_mount):
    c = Vector(pos_mm)
    d = Vector((sign, 0, 0) if axis == 'X' else ((0, sign, 0) if axis == 'Y' else (0, 0, sign)))
    add_cyl(name + '_Head', tuple(c + d * (h_head * 0.45)), r_head, h_head, mat, segs=20, axis=axis, bevel_mm=0.20, coll=coll)
    add_cyl(name + '_Sock', tuple(c + d * (h_head * 0.96)), r_head * 0.52, 0.32, M_BAFFLE, segs=6, axis=axis, bevel_mm=0.0, coll=coll)

def apply_bool_cut(target_obj, tool_obj, reweight=True):
    bpy.ops.object.select_all(action='DESELECT')
    target_obj.select_set(True)
    bpy.context.view_layer.objects.active = target_obj
    m = target_obj.modifiers.new('Cut', 'BOOLEAN')
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    m.object = tool_obj
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.data.objects.remove(tool_obj, do_unlink=True)
    if reweight:
        target_obj.data.set_sharp_from_angle(angle=radians(34.0))
        wn = target_obj.modifiers.new('WN2', 'WEIGHTED_NORMAL')
        wn.keep_sharp = True
        wn.weight = 100
        bpy.ops.object.modifier_apply(modifier=wn.name)

# ==============================================================================
# 3. BUILD VX-16 SCOPE TUBE, TURRETS & OPTICAL ELEMENTS (col_tube + col_glass)
# ==============================================================================
# 3A) 72-Segment 1.85 mm Ultra-Thin Circular Ocular Bezel (Ø 39.4 mm Clear Aperture!)
add_hollow_tube_x(
    'VX_OcularRim_AntiGlare',
    out_prof=[(-124.2, 20.65), (-123.6, 21.48), (-122.2, 21.55), (-118.8, 21.55)],
    in_prof =[(-124.2, 19.70), (-123.3, 19.70), (-121.6, 19.70), (-118.8, 19.35)],
    mat=M_GUNMETAL_DK, segs=72, coll=col_tube
)
# Fast-focus rubberized EPDM diopter sleeve + 36 grip ribs
add_revolve_x('VX_DiopterSleeve', [(-119.0, 21.15), (-118.4, 21.62), (-109.2, 21.62), (-108.5, 21.10)], M_EPDM, segs=72, coll=col_tube)
add_knurl_ring('VX_DiopterRibs', (-113.8, 0.0, OPT_Z), 21.45, 22.12, 8.0, 36, M_EPDM, axis='X', duty=0.45, coll=col_tube, bevel_mm=0.10)
add_revolve_x('VX_DiopterCollar', [(-108.6, 20.80), (-107.8, 21.70), (-105.0, 21.70), (-104.2, 21.15)], M_SILVER_DARK, segs=72, coll=col_tube)
add_revolve_x('VX_OcularBell', [(-104.5, 21.15), (-102.5, 21.35), (-85.5, 21.35), (-82.2, 20.95), (-80.2, 20.65), (-79.4, 18.55)], M_SILVER, segs=72, coll=col_tube)
add_box('VX_ZoomIndexBase', -84.2, -79.8, -1.8, 1.8, OPT_Z + 20.6, OPT_Z + 22.1, M_GUNMETAL_DK, bevel_mm=0.22, coll=col_tube)
add_box('VX_ZoomIndexTick', -83.4, -79.6, -0.65, 0.65, OPT_Z + 21.5, OPT_Z + 22.35, M_CRIMSON, bevel_mm=0.10, coll=col_tube)

# Dark matte internal optical baffle behind rear ocular glass (zero hipfire see-through!)
add_revolve_x('VX_OcularInnerBaffle', [(-121.3, 19.65), (-116.0, 18.80), (-90.0, 14.40), (-79.0, 14.00)], M_BAFFLE, segs=56, closed_caps=(False, True), coll=col_tube)

# Main 30 mm Straight Matte Silver-Gray Tactical Tube + Straight Ø 34 mm Objective Bell
add_revolve_x(
    'VX_MainTube_Silver',
    [
        (-79.5, 18.45), (-62.4, 18.45),
        (-62.0, 19.75), (-58.8, 19.75),
        (-58.2, 19.25), (-51.5, 15.65), (-49.0, 15.00),
        (-49.0, 15.00), (+70.5, 15.00),
        (+72.0, 15.35), (+80.5, 16.95), (+82.5, 17.05),
        (+115.5, 17.05), (+116.2, 17.35), (+124.2, 17.35), (+125.5, 16.75),
    ],
    M_SILVER, segs=72, closed_caps=(True, False), coll=col_tube
)
add_revolve_x('VX_ObjGroove1', [(+84.0, 16.82), (+84.4, 17.24), (+85.8, 17.24), (+86.2, 16.82)], M_SILVER_DARK, segs=64, coll=col_tube)
add_revolve_x('VX_ObjGroove2', [(+114.2, 16.82), (+114.6, 17.30), (+115.6, 17.30), (+116.0, 16.82)], M_GUNMETAL_DK, segs=64, coll=col_tube)
add_knurl_ring('VX_ObjKnurl', (+120.2, 0.0, OPT_Z), 17.15, 17.65, 5.8, 40, M_SILVER_DARK, axis='X', duty=0.48, coll=col_tube, bevel_mm=0.08)

# Hollow Front Objective Sunshade + 5 Anti-Glare Baffle Ribs
add_hollow_tube_x('VX_ObjRecessWall', out_prof=[(+116.0, 16.95), (+125.5, 16.75)], in_prof=[(+116.0, 13.80), (+125.5, 14.95)], mat=M_BAFFLE, segs=64, coll=col_tube)
for ti in range(5):
    tx = 117.6 + ti * 1.45
    r_th = 13.95 + ti * 0.22
    add_revolve_x(f'VX_ObjBaffleRib_{ti}', [(tx - 0.30, r_th), (tx, r_th - 0.45), (tx + 0.30, r_th)], M_BAFFLE, segs=48, coll=col_tube)

# Sculpted Octagonal Turret Saddle Block (Center X = +2.0 mm)
saddle_yz = [
    (-16.5, OPT_Z - 11.5), (-11.5, OPT_Z - 16.5),
    (+11.5, OPT_Z - 16.5), (+16.5, OPT_Z - 11.5),
    (+16.5, OPT_Z + 11.5), (+11.5, OPT_Z + 16.5),
    (-11.5, OPT_Z + 16.5), (-16.5, OPT_Z + 11.5),
]
add_extrude_yz('VX_TurretSaddle', saddle_yz, TURRET_X - 16.0, TURRET_X + 16.0, M_SILVER, bevel_mm=1.55, segs=2, coll=col_tube)
add_box('VX_SaddleTopPad', TURRET_X - 13.5, TURRET_X + 13.5, -13.5, 13.5, OPT_Z + 15.2, OPT_Z + 17.6, M_SILVER_DARK, bevel_mm=0.70, coll=col_tube)

# Top Elevation Capped Tactical Turret (flat top crown for razor-sharp 4K UP / 0.2 MRAD legend!)
add_cyl('VX_ElevBaseCollar', (TURRET_X, 0.0, OPT_Z + 18.2), 12.6, 3.0, M_GUNMETAL_DK, segs=44, axis='Z', bevel_mm=0.28, coll=col_tube)
add_cyl('VX_ElevTrimBand',   (TURRET_X, 0.0, OPT_Z + 20.1), 11.9, 1.0, M_STEEL_TRIM,  segs=44, axis='Z', bevel_mm=0.08, coll=col_tube)
add_cyl('VX_ElevCapBody',    (TURRET_X, 0.0, OPT_Z + 25.0), 12.2, 9.2, M_SILVER_CAP,  segs=44, axis='Z', bevel_mm=0.70, coll=col_tube)
add_cyl('VX_ElevCapCrown',   (TURRET_X, 0.0, OPT_Z + 29.7), 10.6, 1.2, M_SILVER_DARK, segs=44, axis='Z', bevel_mm=0.35, coll=col_tube)
add_knurl_ring('VX_ElevKnurl', (TURRET_X, 0.0, OPT_Z + 25.2), 12.0, 12.82, 6.2, 24, M_SILVER_CAP, axis='Z', duty=0.44, coll=col_tube, bevel_mm=0.10)
add_box('VX_ElevTick', TURRET_X - 12.8, TURRET_X - 11.8, -0.5, 0.5, OPT_Z + 17.5, OPT_Z + 19.6, M_INK_WHITE, bevel_mm=0.0, coll=col_tube)

# Starboard (-Y_bl -> UE +Y RIGHT!) Windage Capped Tactical Turret (authentic real-world right-side windage!)
add_cyl('VX_WindBaseCollar', (TURRET_X, -17.8, OPT_Z), 11.8, 2.8, M_GUNMETAL_DK, segs=44, axis='Y', bevel_mm=0.25, coll=col_tube)
add_cyl('VX_WindTrimBand',   (TURRET_X, -19.6, OPT_Z), 11.1, 0.9, M_STEEL_TRIM,  segs=44, axis='Y', bevel_mm=0.08, coll=col_tube)
add_cyl('VX_WindCapBody',    (TURRET_X, -24.3, OPT_Z), 11.4, 8.8, M_SILVER_CAP,  segs=44, axis='Y', bevel_mm=0.65, coll=col_tube)
add_cyl('VX_WindCapCrown',   (TURRET_X, -28.8, OPT_Z),  9.8, 1.1, M_SILVER_DARK, segs=44, axis='Y', bevel_mm=0.35, coll=col_tube)
add_knurl_ring('VX_WindKnurl', (TURRET_X, -24.4, OPT_Z), 11.2, 12.02, 5.8, 24, M_SILVER_CAP, axis='Y', duty=0.44, coll=col_tube, bevel_mm=0.10)

# Port (+Y_bl -> UE -Y LEFT, visible in 1P!) 11-Level Illumination Rheostat Dial + Flush CR2032 Coin-Slot Battery Cap!
add_cyl('VX_IllumBase',     (TURRET_X, +17.6, OPT_Z), 13.0, 3.0, M_SILVER_DARK,  segs=44, axis='Y', bevel_mm=0.32, coll=col_tube)
add_cyl('VX_IllumCrimson',  (TURRET_X, +19.5, OPT_Z), 12.6, 1.1, M_CRIMSON,      segs=44, axis='Y', bevel_mm=0.10, coll=col_tube)
add_cyl('VX_IllumDialBody', (TURRET_X, +23.4, OPT_Z), 12.4, 7.0, M_GUNMETAL,     segs=44, axis='Y', bevel_mm=0.50, coll=col_tube)
add_knurl_ring('VX_IllumLugs', (TURRET_X, +23.4, OPT_Z), 12.1, 13.42, 5.6, 11, M_GUNMETAL, axis='Y', duty=0.40, coll=col_tube, bevel_mm=0.18)
cap_obj = add_cyl('VX_BatteryCap', (TURRET_X, +28.0, OPT_Z), 10.6, 2.8, M_SILVER_CAP, segs=44, axis='Y', bevel_mm=0.42, coll=col_tube)
slot_tool = add_box('VX_CoinSlotTool', TURRET_X - 7.8, TURRET_X + 7.8, +27.7, +30.5, OPT_Z - 1.15, OPT_Z + 1.15, M_BAFFLE, bevel_mm=0.0, coll=col_tube)
apply_bool_cut(cap_obj, slot_tool)
add_box('VX_IllumIdx', TURRET_X - 0.65, TURRET_X + 0.65, +16.8, +19.2, OPT_Z + 12.4, OPT_Z + 13.6, M_INK_WHITE, bevel_mm=0.0, coll=col_tube)

# Separate Optical Glass Meshes (col_glass — NEVER merged into Tube/Mount bake!)
# 1) Front Objective Multi-Coated Emerald-Sapphire AR Convex Lens (slot: VX16_ObjGlass)
bm_ol = bmesh.new()
bmesh.ops.create_uvsphere(bm_ol, u_segments=44, v_segments=16, radius=14.15 * MM)
bmesh.ops.scale(bm_ol, verts=bm_ol.verts, vec=(0.18, 1.0, 1.0))
bmesh.ops.translate(bm_ol, verts=bm_ol.verts, vec=(118.2 * MM, 0.0, OPT_Z * MM))
bmesh.ops.recalc_face_normals(bm_ol, faces=list(bm_ol.faces))
ob_obj_glass = finalize_part('VX_ObjGlass_Mesh', bm_ol, M_OBJ_GLASS, col_glass, bevel_mm=0.0, sharp_deg=60.0)
# Simple planar UV0 for front objective glass
uv_o = ob_obj_glass.data.uv_layers.new(name='UV0')
for poly in ob_obj_glass.data.polygons:
    for li in poly.loop_indices:
        co = ob_obj_glass.data.vertices[ob_obj_glass.data.loops[li].vertex_index].co
        uv_o.data[li].uv = (0.5 + co.y / (28.3 * MM), 0.5 + (co.z - OPT_Z * MM) / (28.3 * MM))

# 2) Rear Ocular PiP Optical Glass Solid Watertight Disk at EXACT X = [-121.45, -120.95] mm, R = 19.72 mm (slot: LPVO_Glass!)
#    Watertight 0.5 mm thick disk guarantees BOTH -X (eye-facing) and +X faces exist -> ZERO backface culling in UE 5.8!
bm_oc = bmesh.new()
R_OC = 19.72 * MM
X_OC_REAR  = -121.45 * MM
X_OC_FRONT = -120.95 * MM
SEGS_OC = 72
bmesh.ops.create_cone(bm_oc, cap_ends=True, cap_tris=False, segments=SEGS_OC,
                      radius1=R_OC, radius2=R_OC, depth=(X_OC_FRONT - X_OC_REAR))
bmesh.ops.rotate(bm_oc, verts=bm_oc.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(pi / 2, 3, 'Y'))
bmesh.ops.translate(bm_oc, verts=bm_oc.verts, vec=(0.5 * (X_OC_REAR + X_OC_FRONT), 0.0, OPT_Z * MM))
bmesh.ops.recalc_face_normals(bm_oc, faces=list(bm_oc.faces))
ob_ocu_glass = finalize_part('VX_OcularGlass_Mesh', bm_oc, M_LPVO_GLASS, col_glass, bevel_mm=0.0, sharp_deg=60.0)
uv_c = ob_ocu_glass.data.uv_layers.new(name='UV0')
for poly in ob_ocu_glass.data.polygons:
    for li in poly.loop_indices:
        co = ob_ocu_glass.data.vertices[ob_ocu_glass.data.loops[li].vertex_index].co
        uv_c.data[li].uv = (0.5 + co.y / (2.0 * R_OC), 0.5 + (co.z - OPT_Z * MM) / (2.0 * R_OC))

# ==============================================================================
# 4. BUILD SKELETAL CANTILEVER 1913-QD MOUNT (col_mount) & ROTATING ZOOM RING (col_ring)
# ==============================================================================
R_RING_REAR_X  = -32.5
R_RING_FRONT_X = +36.5
RING_W = 19.0

bridge_xz = [
    (-31.0,  6.2), (+31.0,  6.2),
    (+31.0, 11.5), (+46.0, 26.5),
    (+46.0, 34.0), (+27.0, 34.0),
    (+27.0, 25.0), (+17.5, 16.5),
    (-17.5, 16.5), (-23.0, 24.5),
    (-23.0, 34.0), (-42.0, 34.0),
    (-42.0, 26.5), (-31.0, 12.0),
]
bridge_obj = add_extrude_xz('VX_CantileverBridge', bridge_xz, -10.8, +10.8, M_GUNMETAL, bevel_mm=0.90, segs=2, coll=col_mount)
bore_cut = add_cyl('VX_BridgeBoreCut', (2.0, 0.0, OPT_Z), 15.02, 110.0, M_BAFFLE, segs=64, axis='X', bevel_mm=0.0, coll=col_mount)
apply_bool_cut(bridge_obj, bore_cut)

pkt_ctr = add_box('VX_PktCenter', -14.5, +14.5, -14.0, +14.0, 9.2, 14.0, M_BAFFLE, bevel_mm=1.5, segs=3, coll=col_mount)
apply_bool_cut(bridge_obj, pkt_ctr)
pkt_fwd = add_extrude_xz('VX_PktFwd', [(+20.5, 10.0), (+28.5, 10.0), (+36.5, 22.8), (+28.5, 22.8)], -14.0, +14.0, M_BAFFLE, bevel_mm=1.0, segs=2, coll=col_mount)
apply_bool_cut(bridge_obj, pkt_fwd)
pkt_rear = add_extrude_xz('VX_PktRear', [(-27.5, 10.0), (-20.0, 10.0), (-25.5, 22.2), (-33.0, 22.2)], -14.0, +14.0, M_BAFFLE, bevel_mm=1.0, segs=2, coll=col_mount)
apply_bool_cut(bridge_obj, pkt_rear)

for rname, rx in [('Rear', R_RING_REAR_X), ('Front', R_RING_FRONT_X)]:
    lo_ring = add_hollow_tube_x(
        f'VX_RingLo_{rname}',
        out_prof=[(rx - RING_W * 0.5, 18.8), (rx + RING_W * 0.5, 18.8)],
        in_prof =[(rx - RING_W * 0.5, 15.02), (rx + RING_W * 0.5, 15.02)],
        mat=M_GUNMETAL, segs=56, coll=col_mount
    )
    cut_hi = add_box(f'VX_CutHi_{rname}', rx - 12.0, rx + 12.0, -24.0, +24.0, OPT_Z - 0.55, OPT_Z + 25.0, M_BAFFLE, bevel_mm=0.0, coll=col_mount)
    apply_bool_cut(lo_ring, cut_hi)
    for sy in (-1.0, 1.0):
        add_box(f'VX_LugLo_{rname}_{sy}', rx - RING_W * 0.48, rx + RING_W * 0.48,
                sy * 15.8, sy * 22.6, OPT_Z - 6.6, OPT_Z - 0.55, M_GUNMETAL, bevel_mm=0.55, segs=2, coll=col_mount)

    hi_ring = add_hollow_tube_x(
        f'VX_RingHi_{rname}',
        out_prof=[(rx - RING_W * 0.5, 18.95), (rx + RING_W * 0.5, 18.95)],
        in_prof =[(rx - RING_W * 0.5, 15.02), (rx + RING_W * 0.5, 15.02)],
        mat=M_RING_CAP, segs=56, coll=col_mount
    )
    cut_lo = add_box(f'VX_CutLo_{rname}', rx - 12.0, rx + 12.0, -24.0, +24.0, OPT_Z - 25.0, OPT_Z + 0.55, M_BAFFLE, bevel_mm=0.0, coll=col_mount)
    apply_bool_cut(hi_ring, cut_lo)
    add_box(f'VX_CapCrown_{rname}', rx - 5.8, rx + 5.8, -8.5, +8.5, OPT_Z + 17.5, OPT_Z + 19.65, M_RING_CAP, bevel_mm=0.65, segs=2, coll=col_mount)
    for sy in (-1.0, 1.0):
        add_box(f'VX_LugHi_{rname}_{sy}', rx - RING_W * 0.48, rx + RING_W * 0.48,
                sy * 15.8, sy * 22.6, OPT_Z + 0.55, OPT_Z + 6.4, M_RING_CAP, bevel_mm=0.55, segs=2, coll=col_mount)
        for sx in (-4.8, +4.8):
            add_torx_bolt(f'VX_RingBolt_{rname}_{sy}_{sx}', (rx + sx, sy * 19.4, OPT_Z + 6.35),
                          axis='Z', sign=1.0, r_head=2.15, h_head=1.55, mat=M_STEEL, coll=col_mount)

# Centered 62 mm MIL-STD-1913 Direct-Lock Clamp (Z = 0.000 mm Flush Sole + 45° Dovetail Jaws + Twin Recoil Lugs + Dual QD Levers!)
clamp_yz = [
    (-13.8, +7.0), (+13.8, +7.0),
    (+14.4, +1.0), (+14.4, -2.6),
    (+11.8, -4.4), (+9.6,  -3.4),
    (+10.9, -1.6), (+10.9,  0.0),
    (-10.9,  0.0), (-10.9, -1.6),
    (-9.6,  -3.4), (-11.8, -4.4),
    (-14.4, -2.6), (-14.4, +1.0),
]
add_extrude_yz('VX_Clamp1913_Body', clamp_yz, -31.0, +31.0, M_GUNMETAL_DK, bevel_mm=0.50, segs=2, coll=col_mount)
for lx in (-15.0, +15.0):
    add_box(f'VX_RecoilLug_{lx}', lx - 2.3, lx + 2.3, -10.5, +10.5, -2.9, +0.4, M_TITANIUM, bevel_mm=0.18, segs=1, coll=col_mount)
for qi, qx in enumerate((-17.5, +17.5)):
    # Port (+Y_bl -> UE -Y LEFT!) Dual QD Cam Throw Levers + Crimson Safety Locks
    add_cyl(f'VX_QDPivot_{qi}', (qx + 6.5, +15.6, +2.0), 3.3, 6.2, M_TITANIUM, segs=24, axis='Z', bevel_mm=0.30, coll=col_mount)
    add_box(f'VX_QDArm_{qi}', qx - 10.0, qx + 7.2, +14.8, +18.2, -0.8, +4.8, M_RING_CAP, bevel_mm=0.80, segs=2, coll=col_mount)
    add_box(f'VX_QDPaddle_{qi}', qx - 12.2, qx - 6.8, +15.6, +19.2, -1.2, +5.2, M_GUNMETAL, bevel_mm=0.65, segs=2, coll=col_mount)
    add_box(f'VX_QDSafety_{qi}', qx - 2.2,  qx + 2.4, +17.4, +18.8, +0.6, +3.4, M_CRIMSON,  bevel_mm=0.28, segs=1, coll=col_mount)
    # Starboard (-Y_bl -> UE +Y RIGHT!) Steel Tension Hex Nuts
    add_cyl(f'VX_QDNut_{qi}', (qx + 6.5, -14.9, +2.0), 3.7, 2.6, M_TITANIUM, segs=8, axis='Y', bevel_mm=0.25, coll=col_mount)
    add_cyl(f'VX_QDBoltEnd_{qi}', (qx + 6.5, -16.3, +2.0), 2.1, 1.2, M_STEEL, segs=14, axis='Y', bevel_mm=0.15, coll=col_mount)

# Rotating Zoom Ring & Skeletonized Throw Lever (Built in scope world position during AO bake, then shifted to (0,0,0) for export!)
add_revolve_x(
    'VX_ZoomRing_Base',
    [
        (ZOOM_X - 8.2, 18.60), (ZOOM_X - 7.6, 20.55), (ZOOM_X - 5.2, 20.55),
        (ZOOM_X - 4.7, 20.10), (ZOOM_X + 4.7, 20.10),
        (ZOOM_X + 5.2, 20.55), (ZOOM_X + 7.6, 20.55), (ZOOM_X + 8.2, 18.60),
    ],
    M_SILVER_DARK, segs=64, coll=col_ring
)
add_revolve_x(
    'VX_ZoomRing_CenterBand',
    [(ZOOM_X - 4.8, 20.05), (ZOOM_X - 4.4, 20.45), (ZOOM_X + 4.4, 20.45), (ZOOM_X + 4.8, 20.05)],
    M_GUNMETAL_DK, segs=64, coll=col_ring
)
add_knurl_ring('VX_ZoomRing_Knurl', (ZOOM_X, 0.0, OPT_Z), 20.30, 21.25, 8.0, 28, M_GUNMETAL, axis='X', duty=0.44, bevel_mm=0.10, coll=col_ring)
lever_xz = [
    (ZOOM_X - 4.6, OPT_Z + 19.8),
    (ZOOM_X + 4.6, OPT_Z + 19.8),
    (ZOOM_X + 4.2, OPT_Z + 25.5),
    (ZOOM_X + 2.6, OPT_Z + 32.8),
    (ZOOM_X - 0.8, OPT_Z + 34.4),
    (ZOOM_X - 3.6, OPT_Z + 33.0),
    (ZOOM_X - 4.6, OPT_Z + 26.2),
]
lever_obj = add_extrude_xz('VX_ThrowLever_Blade', lever_xz, -2.6, +2.6, M_GUNMETAL, bevel_mm=0.55, segs=2, coll=col_ring)
lever_slot = add_box('VX_LeverCut', ZOOM_X - 2.0, ZOOM_X + 1.8, -4.0, +4.0, OPT_Z + 23.8, OPT_Z + 29.8, M_BAFFLE, bevel_mm=0.40, segs=2, coll=col_ring)
apply_bool_cut(lever_obj, lever_slot)
add_cyl('VX_ThrowLever_Tip', (ZOOM_X - 0.5, 0.0, OPT_Z + 33.4), 2.55, 6.4, M_SILVER_CAP, segs=20, axis='Y', bevel_mm=0.40, coll=col_ring)
add_torx_bolt('VX_ThrowLever_Bolt', (ZOOM_X, +2.55, OPT_Z + 21.8), axis='Y', sign=1.0, r_head=1.45, h_head=0.9, mat=M_STEEL, coll=col_ring)

# Helper Matte Gunmetal Swatch Plane (hidden outside scope, baked into Mount Atlas Zone_Adapter so M16/ASH12 saddles get clean 4K matte gunmetal PBR!)
ob_swatch = add_box('VX_AdapterSwatch', -200.0, -170.0, -15.0, 15.0, -40.0, -38.0, M_GUNMETAL_DK, bevel_mm=0.0, coll=col_mount)

# ==============================================================================
# 5. JOIN BY ATLAS & CLEAN HIGH-TEXEL UV0 UNWRAP (WITH PLANAR LASER-LEGEND ZONES!)
# ==============================================================================
def join_collection(coll, merged_name):
    objs = [o for o in coll.objects if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        # Unify UV layer name to UV0 before joining!
        if not o.data.uv_layers:
            o.data.uv_layers.new(name='UV0')
        else:
            for lyr in list(o.data.uv_layers)[1:]:
                o.data.uv_layers.remove(lyr)
            o.data.uv_layers[0].name = 'UV0'
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = merged_name
    return ob

ob_tube  = join_collection(col_tube,  'VX16_Tube_Merged')
ob_ring  = join_collection(col_ring,  'VX16_ZoomRing_Merged')
# Join mount parts EXCLUDING swatch first, then keep swatch separate for UV placement
swatch_co_save = ob_swatch
col_mount.objects.unlink(ob_swatch)
ob_mount = join_collection(col_mount, 'VX16_Mount_Merged')
col_mount.objects.link(ob_swatch)

# Clean Smart-UV + Dedicated Planar Laser-Legend UV Zones!
PLANAR_ZONES = {}

def smart_uv_into_region(ob, u0, u1, v0, v1, island_margin=0.008):
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name='UV0')
    else:
        for lyr in list(ob.data.uv_layers)[1:]:
            ob.data.uv_layers.remove(lyr)
        ob.data.uv_layers[0].name = 'UV0'
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(62.0), island_margin=island_margin, area_weight=1.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = ob.data.uv_layers['UV0']
    for d in uv.data:
        d.uv.x = u0 + d.uv.x * (u1 - u0)
        d.uv.y = v0 + d.uv.y * (v1 - v0)

def assign_planar_zone(ob, zname, face_pred, proj_fn, u0, u1, v0, v1, bounds_meta):
    uv = ob.data.uv_layers['UV0']
    cnt = 0
    for poly in ob.data.polygons:
        c = poly.center
        n = poly.normal
        if face_pred(c, n):
            for li in poly.loop_indices:
                p = ob.data.vertices[ob.data.loops[li].vertex_index].co
                s, t = proj_fn(p)
                s = max(0.0, min(1.0, s))
                t = max(0.0, min(1.0, t))
                uv.data[li].uv = (u0 + s * (u1 - u0), v0 + t * (v1 - v0))
            cnt += 1
    meta = dict(bounds_meta)
    meta.update({'u0': u0, 'u1': u1, 'v0': v0, 'v1': v1, 'faces': cnt})
    PLANAR_ZONES[zname] = meta
    print(f'UV_ZONE {zname:16s}: faces={cnt:5d} uv=[{u0:.3f},{u1:.3f}]x[{v0:.3f},{v1:.3f}]', flush=True)

# ATLAS 1 (VX16_Tube): Smart-pack main geometry into [0.01, 0.99] x [0.01, 0.72],
# then carve top 28% strip [0.74, 0.99] for ultra-crisp 4K laser-etched caps & turret faces!
smart_uv_into_region(ob_tube, 0.01, 0.99, 0.01, 0.72, island_margin=0.006)
# 1A) Elevation Cap Top Crown (+Z planar disk, center X=2, Y=0, R=10.6 mm)
assign_planar_zone(
    ob_tube, 'ElevCapTop',
    lambda c, n: n.z > 0.92 and c.z > (OPT_Z + 29.8) * MM and abs(c.x - TURRET_X * MM) < 11.0 * MM and abs(c.y) < 11.0 * MM,
    lambda p: ((p.x / MM - (TURRET_X - 10.6)) / 21.2, (p.y / MM + 10.6) / 21.2),
    0.02, 0.25, 0.75, 0.98, {'r_mm': 10.6, 'cx_mm': TURRET_X}
)
# 1B) Windage Cap Face (-Y_bl -> UE +Y RIGHT planar disk, center X=2, Z=40, R=9.8 mm)
assign_planar_zone(
    ob_tube, 'WindCapFace',
    lambda c, n: n.y < -0.92 and c.y < -28.9 * MM and abs(c.x - TURRET_X * MM) < 10.2 * MM and abs(c.z - OPT_Z * MM) < 10.2 * MM,
    lambda p: ((p.x / MM - (TURRET_X - 9.8)) / 19.6, (p.z / MM - (OPT_Z - 9.8)) / 19.6),
    0.27, 0.50, 0.75, 0.98, {'r_mm': 9.8, 'cx_mm': TURRET_X}
)
# 1C) Port CR2032 Battery Cap Face (+Y_bl -> UE -Y LEFT planar disk, center X=2, Z=40, R=10.6 mm)
assign_planar_zone(
    ob_tube, 'BatteryCapFace',
    lambda c, n: n.y > 0.92 and c.y > 29.0 * MM and abs(c.x - TURRET_X * MM) < 10.8 * MM and abs(c.z - OPT_Z * MM) < 10.8 * MM,
    lambda p: ((p.x / MM - (TURRET_X - 10.6)) / 21.2, (p.z / MM - (OPT_Z - 10.6)) / 21.2),
    0.52, 0.75, 0.75, 0.98, {'r_mm': 10.6, 'cx_mm': TURRET_X}
)
# 1D) Ocular Bell Top Branding Strip (cylindrical top arc X=[-102, -85] mm -> crisp 'VX-16 1-6x24' & 'SFP 30mm'!)
assign_planar_zone(
    ob_tube, 'OcularTopBrand',
    lambda c, n: (-102.5 * MM <= c.x <= -84.5 * MM) and c.z > (OPT_Z + 12.0) * MM and n.z > 0.55 and abs(c.y) < 16.0 * MM,
    lambda p: ((p.x / MM - (-102.5)) / 18.0, (p.y / MM + 16.0) / 32.0),
    0.77, 0.98, 0.75, 0.98, {'x0': -102.5, 'x1': -84.5, 'y0': -16.0, 'y1': 16.0}
)

# ATLAS 2 (VX16_Mount + VX16_ZoomRing + AdapterSwatch):
# - Mount main geometry: [0.01, 0.99] x [0.01, 0.62]
# - ZoomRing geometry:   [0.01, 0.64] x [0.64, 0.86]
# - Dedicated ZoomRing 1..6 cylindrical collar band: [0.02, 0.64] x [0.88, 0.98]
# - Dedicated Cantilever Bridge Starboard/Port spec face: [0.66, 0.98] x [0.64, 0.80]
# - Dedicated Adapter Swatch (for M16 & ASH12 saddles): [0.66, 0.98] x [0.82, 0.98]
smart_uv_into_region(ob_mount, 0.01, 0.99, 0.01, 0.62, island_margin=0.006)
smart_uv_into_region(ob_ring,  0.01, 0.64, 0.64, 0.86, island_margin=0.008)
smart_uv_into_region(ob_swatch, 0.67, 0.97, 0.83, 0.97, island_margin=0.01)
PLANAR_ZONES['AdapterSwatch'] = {'u0': 0.67, 'u1': 0.97, 'v0': 0.83, 'v1': 0.97}

# 2A) ZoomRing Rear Cylindrical Collar Strip (X in [-78.8, -75.4] mm, R > 20.1 mm -> crisp '1 2 3 4 5 6' laser numerals!)
# Angle = atan2(z - OPT_Z, y), mapped continuously around [0, 360 deg]!
def zoom_ring_proj(p):
    ang = math.atan2(p.z - OPT_Z * MM, p.y)
    if ang < 0.0:
        ang += tau
    u = ang / tau
    v = (p.x / MM - (ZOOM_X - 8.0)) / 3.0
    return u, v

uv_r = ob_ring.data.uv_layers['UV0']
zr_cnt = 0
for poly in ob_ring.data.polygons:
    c = poly.center
    r_c = math.hypot(c.y, c.z - OPT_Z * MM) / MM
    if (ZOOM_X - 7.8) <= (c.x / MM) <= (ZOOM_X - 5.0) and r_c > 20.25 and abs(poly.normal.x) < 0.45:
        # Handle seam wrap cleanly per face
        us = []
        vs = []
        for li in poly.loop_indices:
            p = ob_ring.data.vertices[ob_ring.data.loops[li].vertex_index].co
            uu, vv = zoom_ring_proj(p)
            us.append(uu); vs.append(max(0.0, min(1.0, vv)))
        if max(us) - min(us) > 0.5:
            us = [u + 1.0 if u < 0.5 else u for u in us]
        for li, uu, vv in zip(poly.loop_indices, us, vs):
            uu = max(0.0, min(1.0, uu))
            uv_r.data[li].uv = (0.02 + uu * 0.62, 0.88 + vv * 0.10)
        zr_cnt += 1
PLANAR_ZONES['ZoomRingScale'] = {'u0': 0.02, 'u1': 0.64, 'v0': 0.88, 'v1': 0.98, 'faces': zr_cnt}
print(f'UV_ZONE ZoomRingScale   : faces={zr_cnt:5d} uv=[0.020,0.640]x[0.880,0.980]', flush=True)

# 2B) Starboard 1913 Clamp Face (-Y_bl -> UE +Y RIGHT planar face, X in [-29, +29] mm -> 'VX-16 · 1913-QD · 18 IN-LBS')
assign_planar_zone(
    ob_mount, 'ClampStbd',
    lambda c, n: n.y < -0.90 and c.y < -13.8 * MM and (-29.5 * MM <= c.x <= 29.5 * MM) and (-2.4 * MM <= c.z <= 6.8 * MM),
    lambda p: ((p.x / MM + 29.5) / 59.0, (p.z / MM + 2.4) / 9.2),
    0.66, 0.98, 0.64, 0.80, {'x0': -29.5, 'x1': 29.5, 'z0': -2.4, 'z1': 6.8}
)

# ==============================================================================
# 6. OPTIX GPU CYCLES DUAL-4K PBR BAKING (Tube Atlas + Mount/ZoomRing Atlas!)
# ==============================================================================
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
for d in prefs.get_devices_for_type('OPTIX'):
    d.use = (d.type == 'OPTIX')
scene.cycles.device = 'GPU'
scene.cycles.use_denoising = False
scene.render.bake.margin = 16
scene.render.bake.use_clear = True
scene.render.bake.use_selected_to_active = False

# Hide glass during matte metal baking so glass never casts false AO shadows on inner bezel
ob_obj_glass.hide_render = True
ob_ocu_glass.hide_render = True

def bake_atlas_set(prefix, targets, channels):
    for chan_name, bake_type, res, samples, colorspace, normal_swizzle, override_emit in channels:
        t_b = time.time()
        img = bpy.data.images.new(f'Bake_{prefix}_{chan_name}', width=res, height=res, alpha=False)
        img.colorspace_settings.name = colorspace
        mats = set()
        for ob in targets:
            for slot in ob.material_slots:
                if slot.material and slot.material.use_nodes:
                    mats.add(slot.material)
        tex_nodes, saved_links = [], []
        for mat in mats:
            nt = mat.node_tree
            tn = nt.nodes.new('ShaderNodeTexImage')
            tn.image = img
            for n in nt.nodes:
                n.select = False
            tn.select = True
            nt.nodes.active = tn
            tex_nodes.append((nt, tn))
            if override_emit is not None:
                bsdf = nt.nodes['Principled BSDF']
                out_n = nt.nodes['Material Output']
                em_n = nt.nodes.new('ShaderNodeEmission')
                inp = bsdf.inputs[override_emit]
                if inp.is_linked:
                    nt.links.new(inp.links[0].from_socket, em_n.inputs['Color'])
                else:
                    v = inp.default_value
                    em_n.inputs['Color'].default_value = (v, v, v, 1.0) if isinstance(v, (float, int)) else v
                old_surf = out_n.inputs['Surface'].links[0].from_socket
                nt.links.new(em_n.outputs['Emission'], out_n.inputs['Surface'])
                saved_links.append((nt, out_n, old_surf, em_n))

        scene.cycles.samples = samples
        bpy.ops.object.select_all(action='DESELECT')
        for ob in targets:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = targets[0]

        if bake_type == 'NORMAL' and normal_swizzle:
            scene.render.bake.normal_space = 'TANGENT'
            scene.render.bake.normal_r, scene.render.bake.normal_g, scene.render.bake.normal_b = normal_swizzle
        if bake_type == 'AO':
            w = bpy.data.worlds.new('AO_W') if not scene.world else scene.world
            scene.world = w
            w.use_nodes = True
            bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None)
            if bg:
                bg.inputs[0].default_value = (1, 1, 1, 1)
                bg.inputs[1].default_value = 1.0

        bpy.ops.object.bake(type=bake_type)
        out_path = RAW_DIR / f'VX16_{prefix}_{chan_name}.png'
        img.filepath_raw = str(out_path)
        img.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.color_depth = '8'
        img.save()

        for nt, out_n, old_surf, em_n in saved_links:
            nt.links.new(old_surf, out_n.inputs['Surface'])
            nt.nodes.remove(em_n)
        for nt, tn in tex_nodes:
            nt.nodes.remove(tn)
        bpy.data.images.remove(img)
        print(f'BAKED {prefix:6s} {chan_name:10s} ({res}x{res}, {samples}spp) in {time.time()-t_b:.1f}s', flush=True)

if os.environ.get('VX16_SKIP_BAKE', '0') != '1':
    bake_atlas_set('Tube', [ob_tube], [
        ('BaseColor', 'EMIT',      4096, 16, 'sRGB',      None,                     'Base Color'),
        ('Roughness', 'ROUGHNESS', 2048,  8, 'Non-Color', None,                     None),
        ('Metallic',  'EMIT',      2048,  4, 'Non-Color', None,                     'Metallic'),
        ('AO',        'AO',        2048, 48, 'Non-Color', None,                     None),
        ('NormalDX',  'NORMAL',    4096, 16, 'Non-Color', ('POS_X','NEG_Y','POS_Z'), None),
    ])
    bake_atlas_set('Mount', [ob_mount, ob_ring, ob_swatch], [
        ('BaseColor', 'EMIT',      4096, 16, 'sRGB',      None,                     'Base Color'),
        ('Roughness', 'ROUGHNESS', 2048,  8, 'Non-Color', None,                     None),
        ('Metallic',  'EMIT',      2048,  4, 'Non-Color', None,                     'Metallic'),
        ('AO',        'AO',        2048, 48, 'Non-Color', None,                     None),
        ('NormalDX',  'NORMAL',    4096, 16, 'Non-Color', ('POS_X','NEG_Y','POS_Z'), None),
    ])
else:
    print('SKIPPED_BAKE (VX16_SKIP_BAKE=1)', flush=True)

# ==============================================================================
# 7. CONSOLIDATE FINAL 4-SLOT BODY (VX16_Tube, VX16_Mount, VX16_ObjGlass, LPVO_Glass)
#    + 1-SLOT ZOOM RING + EXTRACT M16/ASH12 SADDLES + EXPORT 5 VARIANTS x 3 LODs!
# ==============================================================================
ob_obj_glass.hide_render = False
ob_ocu_glass.hide_render = False
bpy.data.objects.remove(ob_swatch, do_unlink=True)

M_TUBE_FINAL  = bpy.data.materials.new('VX16_Tube')
M_MOUNT_FINAL = bpy.data.materials.new('VX16_Mount')

def assign_single_mat(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.material_index = 0

assign_single_mat(ob_tube,  M_TUBE_FINAL)
assign_single_mat(ob_mount, M_MOUNT_FINAL)
assign_single_mat(ob_ring,  M_MOUNT_FINAL)

# Shift ZoomRing vertices cleanly back to local pivot (0, 0, 0) so it attaches to ZoomRing socket / (-7.1, 0, 4.0) cm!
pivot_v = Vector((ZOOM_X * MM, 0.0, OPT_Z * MM))
for v in ob_ring.data.vertices:
    v.co -= pivot_v
ob_ring.data.update()

# Save clean editable master production .blend on F drive!
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_ROOT / 'VX16_Model_R1_Master.blend'))

def extract_blend_saddle(blend_path, mat_substr, x_shift_mm=0.0):
    """Append weapon-specific interface saddle (M16_InterfaceMetal or ASH_OpticShoe) with crisp weighted normals & AdapterSwatch UV0!"""
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        data_to.objects = list(data_from.objects)
    src = next(o for o in data_to.objects if o is not None and o.type == 'MESH')
    scene.collection.objects.link(src)
    mi = next(i for i, m in enumerate(src.data.materials) if m and mat_substr in m.name)
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bmesh.ops.transform(bm, matrix=src.matrix_world, verts=list(bm.verts))
    del_faces = [f for f in bm.faces if f.material_index != mi]
    bmesh.ops.delete(bm, geom=del_faces, context='FACES')
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    if abs(x_shift_mm) > 1e-6:
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=(x_shift_mm * MM, 0.0, 0.0))
    # Map UVs cleanly inside AdapterSwatch matte dark-gunmetal zone (zero UV bleeding!)
    for lyr in list(bm.loops.layers.uv.values()):
        bm.loops.layers.uv.remove(lyr)
    uv_l = bm.loops.layers.uv.new('UV0')
    zsw = PLANAR_ZONES['AdapterSwatch']
    u0, u1, v0, v1 = zsw['u0'] + 0.015, zsw['u1'] - 0.015, zsw['v0'] + 0.015, zsw['v1'] - 0.015
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype='d')
    pmin, pmax = pts.min(0), pts.max(0)
    span = np.maximum(pmax - pmin, 1e-4)
    for f in bm.faces:
        nx, ny, nz = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            if nz >= nx and nz >= ny:
                a, b = (lp.vert.co.x - pmin[0]) / span[0], (lp.vert.co.y - pmin[1]) / span[1]
            elif ny >= nx:
                a, b = (lp.vert.co.x - pmin[0]) / span[0], (lp.vert.co.z - pmin[2]) / span[2]
            else:
                a, b = (lp.vert.co.y - pmin[1]) / span[1], (lp.vert.co.z - pmin[2]) / span[2]
            lp[uv_l].uv = (u0 + a * (u1 - u0), v0 + b * (v1 - v0))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    ob_ad = finalize_part(f'Adapter_{mat_substr}', bm, M_MOUNT_FINAL, scene.collection, bevel_mm=0.0, sharp_deg=34.0)
    for o in data_to.objects:
        if o is not None and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)
    return ob_ad

def clone_obj(src, name):
    me = src.data.copy()
    me.name = name + '_Me'
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob

def decimate_obj(ob, ratio):
    if ratio >= 0.999:
        return ob
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new('Dec', 'DECIMATE')
    mod.ratio = ratio
    mod.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob

def export_fbx_single(ob, out_path):
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new('Tri', 'TRIANGULATE')
    mod.quad_method = 'BEAUTY'
    mod.ngon_method = 'BEAUTY'
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=False,
        apply_scale_options='FBX_SCALE_NONE',
        object_types={'MESH'},
        use_mesh_modifiers=True,
        mesh_smooth_type='FACE',
        use_tspace=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode='AUTO',
    )

# Exact UE sockets in centimetres (Common Picatinny Frame: +X forward, +Y right, +Z up)
# NominalLength = 12.10 - (-12.15) = 24.25 cm (exact match to ScopeOpticalPresentation.cpp!)
# ZoomRing = (-7.10, 0.0, 4.00) cm (exact match to M4GunsmithVisual.cpp FVector(-7.1f, 0, 4.f)!)
COMMON_SOCKETS_M = {
    'SightRear':  Vector((-0.1215, 0.0, 0.0400)),
    'SightFront': Vector((+0.1210, 0.0, 0.0400)),
    'SightUp':    Vector((-0.1215, 0.0, 0.0500)),
    'ZoomRing':   Vector((-0.0710, 0.0, 0.0400)),
}

hk_data = json.loads(HK_XFORM_P.read_text(encoding='utf-8'))
M_HK416 = Matrix(hk_data['hk416_from_common_4x4'])

def compute_sockets_ue(M4=None):
    """Convert Blender metres (+Y right/back) -> UE cm (note: Blender FBX -> UE flips Y sign on import!).
    Wait: Verify standard Blender->UE FBX axis mapping used by EOTH / TX-800R!
    In UE FBX import, Blender (x, y, z) maps to UE (x*100, -y*100, z*100)!
    Let's verify rotation matrix R_ue = S * R_bl * S where S = diag(1, -1, 1)!
    """
    S = Matrix.Diagonal((1.0, -1.0, 1.0, 1.0))
    out = {}
    if M4 is None:
        for k, v in COMMON_SOCKETS_M.items():
            out[k] = {'loc': [round(v.x * 100.0, 5), round(-v.y * 100.0, 5), round(v.z * 100.0, 5)], 'rot': [0.0, 0.0, 0.0]}
        return out
    # Transform sockets in Blender space, then convert point & rotation cleanly to UE space!
    R_ue = (S @ M4.to_3x3().to_4x4() @ S).to_3x3()
    # Extract UE FRotator (Pitch, Yaw, Roll in degrees) from R_ue basis vectors (X_fwd, Y_right, Z_up)
    # In UE: X = forward, Y = right, Z = up. Rotation Euler XYZ (Roll around X, Pitch around Y, Yaw around Z)
    # Wait: let's store exact UE basis vectors (forward, right, up) so UE importer uses MakeFromXZ / Matrix -> Rotator directly with 0 ambiguity!
    fwd_ue = Vector((R_ue[0][0], R_ue[1][0], R_ue[2][0])).normalized()
    rgt_ue = Vector((R_ue[0][1], R_ue[1][1], R_ue[2][1])).normalized()
    up_ue  = Vector((R_ue[0][2], R_ue[1][2], R_ue[2][2])).normalized()
    for k, v in COMMON_SOCKETS_M.items():
        p_bl = M4 @ v
        out[k] = {
            'loc': [round(p_bl.x * 100.0, 5), round(-p_bl.y * 100.0, 5), round(p_bl.z * 100.0, 5)],
            'fwd_ue': [round(fwd_ue.x, 7), round(fwd_ue.y, 7), round(fwd_ue.z, 7)],
            'up_ue':  [round(up_ue.x,  7), round(up_ue.y,  7), round(up_ue.z,  7)],
        }
    return out

def build_and_export_variant(key, M4=None, adapter_obj=None, is_ring=False):
    files_info = []
    for lod_idx, ratio in [(0, 1.0), (1, 0.44), (2, 0.20)]:
        if is_ring:
            op = clone_obj(ob_ring, f'SM_VX16_{key}_LOD{lod_idx}')
            decimate_obj(op, ratio)
            final_ob = op
        else:
            tu = clone_obj(ob_tube,      f'TmpTu_{key}_{lod_idx}')
            mo = clone_obj(ob_mount,     f'TmpMo_{key}_{lod_idx}')
            og = clone_obj(ob_obj_glass, f'TmpOg_{key}_{lod_idx}')
            oc = clone_obj(ob_ocu_glass, f'TmpOc_{key}_{lod_idx}')
            if adapter_obj is not None:
                ad = clone_obj(adapter_obj, f'TmpAd_{key}_{lod_idx}')
                bpy.ops.object.select_all(action='DESELECT')
                mo.select_set(True); ad.select_set(True)
                bpy.context.view_layer.objects.active = mo
                bpy.ops.object.join()
            decimate_obj(tu, ratio)
            decimate_obj(mo, ratio)
            # Keep ocular glass crisp 72-seg circular at LOD0/LOD1 (never low-poly octagonal bezel!), 48-seg fine at LOD2
            bpy.ops.object.select_all(action='DESELECT')
            for p_ob in (tu, mo, og, oc):
                p_ob.select_set(True)
            bpy.context.view_layer.objects.active = tu
            bpy.ops.object.join()
            final_ob = bpy.context.active_object
            final_ob.name = f'SM_VX16_{key}_LOD{lod_idx}'
            if M4 is not None:
                final_ob.data.transform(M4)
                final_ob.data.update()

        fbx_path = FBX_DIR / f'SM_VX16_{key}_LOD{lod_idx}.fbx'
        export_fbx_single(final_ob, fbx_path)
        tri_count = sum(len(p.vertices) - 2 for p in final_ob.data.polygons)
        files_info.append({'lod': lod_idx, 'file': f'FBX/{fbx_path.name}', 'tris': tri_count})
        bpy.data.objects.remove(final_ob, do_unlink=True)

    socks = {} if is_ring else compute_sockets_ue(M4)
    print(f'EXPORTED VX16 {key:10s}: LOD0={files_info[0]["tris"]:5d}t  LOD1={files_info[1]["tris"]:5d}t  LOD2={files_info[2]["tris"]:5d}t', flush=True)
    return {'is_ring': is_ring, 'files': files_info, 'sockets_ue': socks}

manifest = {'planar_zones': PLANAR_ZONES, 'variants': {}}
manifest['variants']['Picatinny'] = build_and_export_variant('Picatinny')
manifest['variants']['ZoomRing']  = build_and_export_variant('ZoomRing', is_ring=True)
manifest['variants']['HK416']     = build_and_export_variant('HK416', M4=M_HK416)

# M16A2 Carry-Handle Inverted-U Saddle (X=[-60,+63.5] mm -> centered clamp [-31,+31] mm fits dead center!)
ad_m16 = extract_blend_saddle(M16_BLEND, 'M16_InterfaceMetal', x_shift_mm=0.0)
manifest['variants']['M16A2'] = build_and_export_variant('M16A2', adapter_obj=ad_m16)
bpy.data.objects.remove(ad_m16, do_unlink=True)

# ASH-12 Rail Shoe (shifted +13.0 mm from [-45,+19] -> [-32,+32] mm to hug centered 62 mm clamp; C++ OpticAlongCM=9.7f keeps world fit 0.00 mm!)
ad_ash = extract_blend_saddle(ASH_BLEND, 'ASH_OpticShoe', x_shift_mm=+13.0)
manifest['variants']['ASH12'] = build_and_export_variant('ASH12', adapter_obj=ad_ash)
bpy.data.objects.remove(ad_ash, do_unlink=True)

(OUT_ROOT / 'VX16_R1_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(f'VX16_MODEL_R1_BUILD_DONE in {time.time()-t0:.1f}s -> {OUT_ROOT}', flush=True)
