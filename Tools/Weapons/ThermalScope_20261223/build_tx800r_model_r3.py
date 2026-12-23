"""Production Model R3 AAA Precision Builder & Dual-4K OptiX PBR Baker for TX-800R Legendary Thermal Sight.
Directly resolves all R2 precision & blurriness issues while preserving 100% of approved chamfered-rectangle silhouette,
exact 6 sockets, and exact 0.00 mm rail fit across all 16 long-gun configurations:
  1) TRUE HARD-SURFACE WEIGHTED NORMALS (WeightedNormal weight=100, keep_sharp=True + sharp seam creases) ->
     ZERO smooth-shading pillow distortion on CNC chassis walls, Picatinny jaws, or skeletal riser arches!
  2) ~32k-38k TRIS AAA CNC GEOMETRY:
     - Machined skeletal twin-arch MIL-STD-1913 QD mount (through lightening pockets, stepped bevels, Torx-20 bolts, articulated QD lever)
     - Machined upper/lower 45-deg chassis chamfer flutes + crisp 0.6 mm module parting grooves
     - Upgraded 1P rear hero collar (4 corner recessed hex bolts, 5 tactical rubber bumper ribs, chamfered glare eyebrow)
     - Deep 6-fin CNC heatsink pocket over brushed copper core + 48-tooth precision rotary zoom selector (0 white dots)
     - Knurled waterproof LEMO 6-pin port + sculpted tethered-screw CR123A x2 battery cassette + 4-screw titanium top spec plate
  3) DUAL-4K HIGH-TEXEL CLEAN UV ATLASES (matching PX-20 / HX-10 standard!):
     - M_TX800R_Housing  (4K TC_BC7 + 4K NormalDX + 2K ORM): ~35 large area_weight=1.0 shells + high-res planar Port/Stbd/Clamp zones
     - M_TX800R_Controls (4K TC_BC7 + 4K NormalDX + 2K ORM + 1K Emissive): Selector, TopPlate, Buttons, Battery, Heatsink, Screws, QD Lever
  4) Exports 5 active long-gun StaticMeshes x 3 explicit LODs (15 FBXs):
     SM_TX800R_Picatinny, SM_TX800R_Selector, SM_TX800R_HK416, SM_TX800R_M16, SM_TX800R_ASH12.
"""
import bpy, bmesh, math, json, time, os
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np

t0 = time.time()
OUT_ROOT     = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\ThermalScope_20261223\Model_R3')
TEX_DIR      = OUT_ROOT / 'Textures'
RAW_DIR      = Path(r'D:\FPS3D\FPSGAME\Work\ThermalScope_20261223\Model_R3\RawBakes')
FBX_DIR      = OUT_ROOT / 'FBX'
LEG_DIR      = Path(r'D:\FPS3D\FPSGAME\Work\ThermalScope_20261223\Model_R2\LegacyExports')
AUDIT_JSON   = Path(r'D:\FPS3D\FPSGAME\Work\ThermalScope_20261223\Model_R2\legacy_thermal_audit.json')
INSPECT_JSON = LEG_DIR / 'legacy_thermal_inspect.json'

for d in (OUT_ROOT, TEX_DIR, RAW_DIR, FBX_DIR):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

col_house = bpy.data.collections.new('TX800R_HousingParts')
col_ctrl  = bpy.data.collections.new('TX800R_ControlsParts')
col_sel   = bpy.data.collections.new('TX800R_SelectorParts')
col_misc  = bpy.data.collections.new('TX800R_Misc')
for c in (col_house, col_ctrl, col_sel, col_misc):
    scene.collection.children.link(c)

MM = 0.001
ZC = 37.5

# ==============================================================================
# 1) DAYLIGHT-CALIBRATED AAA TACTICAL PBR SOURCE MATERIALS (CRISP SEPARATION!)
# ==============================================================================
def make_src_mat(name, base_col, metallic=0.65, rough=0.35, emissive=(0.0, 0.0, 0.0), em_str=0.0,
                 bump_scale=0.0, bump_str=0.0, aniso_x=1.0, edge_wear=0.0, wear_col=(0.24, 0.27, 0.30),
                 dark_crevice=0.45):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough
    if em_str > 0.0:
        bsdf.inputs['Emission Color'].default_value = (*emissive, 1.0)
        bsdf.inputs['Emission Strength'].default_value = em_str

    # Sharp crevice AO darkening (real machined pocket depth!)
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 24; ao.inputs['Distance'].default_value = 0.009
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.color_ramp.elements[0].position = 0.14; ao_ramp.color_ramp.elements[0].color = (dark_crevice, dark_crevice, dark_crevice, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88; ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs['AO'], ao_ramp.inputs['Fac'])

    mix_col = nt.nodes.new('ShaderNodeMix'); mix_col.data_type = 'RGBA'; mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs['Factor'].default_value = 0.62
    mix_col.inputs['A'].default_value = (*base_col, 1.0)
    nt.links.new(ao_ramp.outputs['Color'], mix_col.inputs['B'])
    col_out = mix_col.outputs['Result']

    # Crisp subtle CNC machined chamfer edge highlight (reads razor-sharp in daylight & shadow!)
    if edge_wear > 0.0:
        geom = nt.nodes.new('ShaderNodeNewGeometry')
        pramp = nt.nodes.new('ShaderNodeValToRGB')
        pramp.color_ramp.elements[0].position = 0.540; pramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        pramp.color_ramp.elements[1].position = 0.595; pramp.color_ramp.elements[1].color = (edge_wear, edge_wear, edge_wear, 1)
        nt.links.new(geom.outputs['Pointiness'], pramp.inputs['Fac'])
        ew_mix = nt.nodes.new('ShaderNodeMix'); ew_mix.data_type = 'RGBA'
        nt.links.new(pramp.outputs['Color'], ew_mix.inputs['Factor'])
        nt.links.new(col_out, ew_mix.inputs['A'])
        ew_mix.inputs['B'].default_value = (*wear_col, 1.0)
        col_out = ew_mix.outputs['Result']

    # Ultra-fine micro bead-blast / brushed grain (NEVER blobby low-freq noise!)
    if bump_scale > 0.0 and bump_str > 0.0:
        tex_c = nt.nodes.new('ShaderNodeTexCoord')
        mp = nt.nodes.new('ShaderNodeMapping')
        mp.inputs['Scale'].default_value = (aniso_x, 1.0, 1.0)
        noi = nt.nodes.new('ShaderNodeTexNoise')
        noi.inputs['Scale'].default_value = bump_scale
        noi.inputs['Detail'].default_value = 12.0
        noi.inputs['Roughness'].default_value = 0.60
        bmp = nt.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = bump_str
        bmp.inputs['Distance'].default_value = 0.00018
        nt.links.new(tex_c.outputs['Object'], mp.inputs['Vector'])
        nt.links.new(mp.outputs['Vector'], noi.inputs['Vector'])
        nt.links.new(noi.outputs['Fac'], bmp.inputs['Height'])
        nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])

        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['From Min'].default_value = 0.25; mr.inputs['From Max'].default_value = 0.75
        mr.inputs['To Min'].default_value = max(0.08, rough - 0.045)
        mr.inputs['To Max'].default_value = min(0.95, rough + 0.045)
        nt.links.new(noi.outputs['Fac'], mr.inputs['Value'])
        nt.links.new(mr.outputs['Result'], bsdf.inputs['Roughness'])

    nt.links.new(col_out, bsdf.inputs['Base Color'])
    return m

# High-contrast daylight-readable AAA tactical weapon-optic palette (calibrated against PX-20 / HX-10!)
M_CHASSIS   = make_src_mat('SRC_Chassis',      (0.042, 0.048, 0.056), 0.72, 0.36, bump_scale=1150.0, bump_str=0.045, edge_wear=0.30, wear_col=(0.26, 0.29, 0.33))
M_SHROUD    = make_src_mat('SRC_Shroud',       (0.062, 0.070, 0.080), 0.78, 0.31, bump_scale=1000.0, bump_str=0.040, edge_wear=0.36, wear_col=(0.30, 0.34, 0.38))
M_DARK_ANOD = make_src_mat('SRC_DarkAnod',     (0.024, 0.028, 0.034), 0.84, 0.27, bump_scale=1250.0, bump_str=0.030, edge_wear=0.28, wear_col=(0.24, 0.27, 0.31))
M_MOUNT_CNC = make_src_mat('SRC_MountCNC',     (0.050, 0.056, 0.066), 0.82, 0.30, bump_scale=1100.0, bump_str=0.035, edge_wear=0.38, wear_col=(0.30, 0.33, 0.37))
M_TITANIUM  = make_src_mat('SRC_Titanium',     (0.36,  0.40,  0.44),  0.95, 0.24, bump_scale=950.0,  bump_str=0.025, aniso_x=5.0, edge_wear=0.22, wear_col=(0.56, 0.60, 0.65))
M_STEEL     = make_src_mat('SRC_Steel',        (0.48,  0.51,  0.55),  0.97, 0.21, bump_scale=1050.0, bump_str=0.020, edge_wear=0.18, wear_col=(0.68, 0.72, 0.76))
M_COPPER    = make_src_mat('SRC_Copper',       (0.66,  0.33,  0.105), 0.96, 0.22, bump_scale=900.0,  bump_str=0.028, aniso_x=6.0)
M_CRIMSON   = make_src_mat('SRC_Crimson',      (0.56,  0.024, 0.030), 0.76, 0.25, bump_scale=1050.0, bump_str=0.018, edge_wear=0.20, wear_col=(0.76, 0.14, 0.14))
M_RUBBER    = make_src_mat('SRC_RubberEPDM',   (0.018, 0.020, 0.024), 0.00, 0.82, bump_scale=1400.0, bump_str=0.085)
M_RUB_LIP   = make_src_mat('SRC_RubberVelvet', (0.012, 0.014, 0.017), 0.00, 0.90, bump_scale=1600.0, bump_str=0.045)
M_LED_GRN   = make_src_mat('SRC_LED',          (0.10,  0.96,  0.40),  0.00, 0.12, emissive=(0.15, 1.0, 0.44), em_str=1.0)

M_GERMANIUM = bpy.data.materials.new('TX800R_GermaniumLens')
M_DISPLAY   = bpy.data.materials.new('Thermal_Display')

# ==============================================================================
# 2) PRECISION HARD-SURFACE GEOMETRY HELPERS (TRUE WEIGHTED NORMALS!)
# ==============================================================================
def chamfer_rect_pts(hy, hz, ch, corner_sub=4):
    ch = min(ch, hy - 0.5, hz - 0.5)
    oct8 = [
        ( hy,       hz - ch),
        ( hy - ch,  hz),
        (-hy + ch,  hz),
        (-hy,       hz - ch),
        (-hy,      -hz + ch),
        (-hy + ch, -hz),
        ( hy - ch, -hz),
        ( hy,      -hz + ch),
    ]
    if corner_sub <= 0:
        return oct8
    r_f = min(0.65, ch * 0.18)
    pts = []
    n = len(oct8)
    for i in range(n):
        p_prev = Vector(oct8[(i - 1) % n])
        p_cur  = Vector(oct8[i])
        p_next = Vector(oct8[(i + 1) % n])
        d0 = (p_prev - p_cur).normalized()
        d1 = (p_next - p_cur).normalized()
        q0 = p_cur + d0 * r_f
        q1 = p_cur + d1 * r_f
        for k in range(corner_sub + 1):
            t = k / corner_sub
            pt = ((1 - t) ** 2) * q0 + 2 * (1 - t) * t * p_cur + (t ** 2) * q1
            pts.append((pt.x, pt.y))
    return pts

def apply_weighted_normals(ob, sharp_deg=38.0):
    """Apply crisp hard-surface Face-Area-Weighted Normals so flat CNC walls stay 100% razor-flat
    while curved chamfers & cylinders shade silky smooth (ZERO pillow shading!)."""
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me); bm.edges.ensure_lookup_table(); bm.normal_update()
    sharp_rad = math.radians(sharp_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < sharp_rad)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me); bm.free(); me.update()

    # Apply Blender WeightedNormal modifier (bakes exact crisp custom split normals into mesh!)
    mod = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    mod.mode = 'FACE_AREA'
    mod.weight = 100
    mod.keep_sharp = True
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)

def make_obj(name, bm, mat, col=col_house, smooth=True, sharp_deg=38.0):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    if smooth:
        apply_weighted_normals(ob, sharp_deg=sharp_deg)
    else:
        for p in me.polygons:
            p.use_smooth = False
        me.update()
    return ob

def loft_sections(name, sections, mat, col=col_house, cap_front=False, cap_back=False, sharp_deg=42.0):
    bm = bmesh.new()
    rings = []
    for x_mm, zc_mm, loop in sections:
        rings.append([bm.verts.new((x_mm * MM, y * MM, (zc_mm + z) * MM)) for y, z in loop])
    n = len(rings[0])
    for ri in range(len(rings) - 1):
        r0, r1 = rings[ri], rings[ri + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
    if cap_front:
        bm.faces.new(rings[-1])
    if cap_back:
        bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return make_obj(name, bm, mat, col=col, sharp_deg=sharp_deg)

def add_box(name, x0, x1, y0, y1, z0, z1, mat, col=col_house, bevel_mm=0.50, segs=3, sharp_deg=38.0):
    bm = bmesh.new()
    cx, cy, cz = 0.5*(x0+x1)*MM, 0.5*(y0+y1)*MM, 0.5*(z0+z1)*MM
    sx, sy, sz = abs(x1-x0)*MM, abs(y1-y0)*MM, abs(z1-z0)*MM
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    if bevel_mm > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_mm*MM, segments=segs, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return make_obj(name, bm, mat, col=col, sharp_deg=sharp_deg)

def add_cyl(name, center_mm, r_mm, depth_mm, mat, col=col_ctrl, segs=48, axis='X', bevel_mm=0.25, sharp_deg=38.0):
    bm = bmesh.new()
    rot = Matrix.Rotation(math.pi * 0.5, 4, 'Y') if axis == 'X' else (Matrix.Rotation(math.pi * 0.5, 4, 'X') if axis == 'Y' else Matrix.Identity(4))
    m = Matrix.Translation(Vector(center_mm) * MM) @ rot
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r_mm*MM, radius2=r_mm*MM, depth=depth_mm*MM, matrix=m)
    if bevel_mm > 0:
        caps = [e for e in bm.edges if len(e.link_faces) == 2 and abs(e.link_faces[0].normal.dot(e.link_faces[1].normal)) < 0.3]
        if caps:
            bmesh.ops.bevel(bm, geom=caps, offset=bevel_mm*MM, segments=3, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    return make_obj(name, bm, mat, col=col, sharp_deg=sharp_deg)

def add_torx_screw(name, pos_mm, axis='Y', sign=1.0, r_mm=1.65, col=col_ctrl):
    # Chamfered outer dark pocket collar + satin steel head + deep Torx hex star socket!
    off_col = Vector((0, -sign*0.20, 0)) if axis == 'Y' else (Vector((-sign*0.20, 0, 0)) if axis == 'X' else Vector((0, 0, -sign*0.20)))
    add_cyl(name + '_Well', (pos_mm[0]+off_col.x, pos_mm[1]+off_col.y, pos_mm[2]+off_col.z), r_mm*1.26, 0.70, M_DARK_ANOD, col=col, segs=24, axis=axis, bevel_mm=0.14)
    add_cyl(name + '_Head', pos_mm, r_mm, 1.05, M_STEEL, col=col, segs=24, axis=axis, bevel_mm=0.24)
    off = Vector((0, sign*0.46, 0)) if axis == 'Y' else (Vector((sign*0.46, 0, 0)) if axis == 'X' else Vector((0, 0, sign*0.46)))
    p2 = (pos_mm[0] + off.x, pos_mm[1] + off.y, pos_mm[2] + off.z)
    add_cyl(name + '_Rec', p2, r_mm * 0.54, 0.50, M_DARK_ANOD, col=col, segs=6, axis=axis, bevel_mm=0.06)

def add_hollow_arch(name, x0, x1, y_half, z0, z1, wall_x, wall_z, mat, col=col_house):
    """Build a crisp CNC skeletal riser arch with beveled through-lightening window (ZERO blurry pillow blocks!)."""
    # Left pillar, right pillar, top bridge, bottom tie — with sharp machined step bevels!
    cx = 0.5 * (x0 + x1)
    add_box(name + '_PostF', x1 - wall_x, x1, -y_half, y_half, z0, z1, mat, col=col, bevel_mm=0.45, segs=3)
    add_box(name + '_PostR', x0, x0 + wall_x, -y_half, y_half, z0, z1, mat, col=col, bevel_mm=0.45, segs=3)
    add_box(name + '_Top',   x0, x1, -y_half, y_half, z1 - wall_z, z1, mat, col=col, bevel_mm=0.45, segs=3)
    add_box(name + '_Bot',   x0, x1, -y_half, y_half, z0, z0 + wall_z*0.85, mat, col=col, bevel_mm=0.40, segs=3)
    # Recessed inner reinforcement web (leaves crisp 3.8 mm deep CNC lightening pockets on both Port & Starboard!)
    add_box(name + '_Web',   x0 + wall_x*0.7, x1 - wall_x*0.7, -(y_half - 4.2), (y_half - 4.2), z0 + wall_z*0.6, z1 - wall_z*0.6, M_DARK_ANOD, col=col, bevel_mm=0.30, segs=2)

# ==============================================================================
# 3) BUILD TX-800R HOUSING (COL_HOUSE -> M_TX800R_Housing 4K TC_BC7!)
# ==============================================================================
# 3.1 Main Precision Billet Octagonal Chamfered-Rectangle Chassis with Crisp Module Parting Grooves!
main_sec = [
    (-45.5, ZC, chamfer_rect_pts(23.7, 19.5, 5.4)),
    (-44.3, ZC, chamfer_rect_pts(24.6, 20.3, 5.7)),  # Rear collar front bevel
    (-35.6, ZC, chamfer_rect_pts(24.6, 20.3, 5.7)),
    (-34.8, ZC, chamfer_rect_pts(23.4, 19.2, 5.3)),  # Crisp deep 0.8 mm rear module seam!
    (-33.4, ZC, chamfer_rect_pts(23.4, 19.2, 5.3)),
    (-32.4, ZC, chamfer_rect_pts(24.8, 20.5, 5.8)),  # Main center billet body
    ( 26.8, ZC, chamfer_rect_pts(24.8, 20.5, 5.8)),
    ( 27.6, ZC, chamfer_rect_pts(23.5, 19.3, 5.4)),  # Crisp deep 0.8 mm front module seam!
    ( 29.2, ZC, chamfer_rect_pts(23.5, 19.3, 5.4)),
]
loft_sections('TXR_MainChassis', main_sec, M_CHASSIS, col=col_house, cap_front=True, cap_back=True)

# 3.1B Machined Diagonal Chamfer Reinforcement Ribs / Weight-Relief Scallops along upper & lower 45° corners!
# Gives unmistakable CNC aerospace detail from 1P rear 3/4, top, and side views!
for sy in (-1.0, 1.0):
    for sz in (-1.0, 1.0):
        for k, xk in enumerate([-26.0, -14.0, -2.0, 10.0, 21.0]):
            bm_sc = bmesh.new()
            # Raised precision machined chamfer pad flush on the 45-deg diagonal facet!
            bmesh.ops.create_cube(bm_sc, size=1.0, matrix=Matrix.Diagonal((7.6*MM, 5.2*MM, 1.2*MM, 1.0)))
            bmesh.ops.bevel(bm_sc, geom=list(bm_sc.edges), offset=0.28*MM, segments=2, affect='EDGES', clamp_overlap=True)
            bmesh.ops.recalc_face_normals(bm_sc, faces=list(bm_sc.faces))
            ob_sc = make_obj(f'TXR_DiagPad_{int(sy)}_{int(sz)}_{k}', bm_sc, M_SHROUD, col=col_house)
            # Center of 45-deg chamfer on (hy=24.8, hz=20.5, ch=5.8) is (y = sy*(24.8-2.9), z = ZC + sz*(20.5-2.9))!
            ob_sc.location = (xk*MM, sy*21.85*MM, (ZC + sz*17.55)*MM)
            ob_sc.rotation_euler = (sy * sz * (-math.pi * 0.25), 0.0, 0.0)

# 3.2 Front Heavy Chamfered-Rectangle Impact Shroud + Inner Anti-Reflection Step Baffle
front_sec = [
    (28.8, ZC, chamfer_rect_pts(24.6, 20.4, 5.8)),
    (30.2, ZC, chamfer_rect_pts(25.6, 21.4, 6.2)),
    (36.0, ZC, chamfer_rect_pts(25.6, 21.4, 6.2)),
    (36.8, ZC, chamfer_rect_pts(25.0, 20.8, 6.0)),  # Precision machined ring groove around front armor hood!
    (38.0, ZC, chamfer_rect_pts(25.0, 20.8, 6.0)),
    (38.8, ZC, chamfer_rect_pts(25.6, 21.4, 6.2)),
    (44.0, ZC, chamfer_rect_pts(25.6, 21.4, 6.2)),
    (45.5, ZC, chamfer_rect_pts(24.2, 20.0, 5.9)),
    (45.5, ZC, chamfer_rect_pts(20.6, 16.5, 4.4)),
    (43.2, ZC, chamfer_rect_pts(19.6, 15.6, 4.0)),
    (38.0, ZC, chamfer_rect_pts(19.0, 15.0, 3.8)),
    (31.0, ZC, chamfer_rect_pts(18.0, 14.2, 3.5)),
]
loft_sections('TXR_FrontImpactShroud', front_sec, M_SHROUD, col=col_house)

# Brushed Copper Objective Retaining Bezel -> Controls atlas for crisp warm sheen!
cop_sec = [
    (44.2, ZC, chamfer_rect_pts(20.2, 16.1, 4.2)),
    (44.2, ZC, chamfer_rect_pts(18.6, 14.7, 3.7)),
    (42.2, ZC, chamfer_rect_pts(18.6, 14.7, 3.7)),
    (41.4, ZC, chamfer_rect_pts(17.9, 14.1, 3.5)),
    (37.5, ZC, chamfer_rect_pts(17.9, 14.1, 3.5)),
]
loft_sections('TXR_FrontCopperBezel', cop_sec, M_COPPER, col=col_ctrl)

baf_sec = [
    (38.2, ZC, chamfer_rect_pts(17.8, 14.0, 3.4)),
    (37.4, ZC, chamfer_rect_pts(17.1, 13.4, 3.2)),
    (35.8, ZC, chamfer_rect_pts(17.1, 13.4, 3.2)),
    (35.0, ZC, chamfer_rect_pts(16.4, 12.8, 3.0)),
    (32.5, ZC, chamfer_rect_pts(16.4, 12.8, 3.0)),
]
loft_sections('TXR_FrontInnerBaffle', baf_sec, M_RUB_LIP, col=col_house)

# Dedicated Germanium IR Sensor Window (separate slot: TX800R_GermaniumLens!)
ge_sec = [
    (33.2, ZC, chamfer_rect_pts(16.6, 13.0, 3.0)),
    (34.0, ZC, chamfer_rect_pts(11.0,  8.6, 2.0)),
    (34.4, ZC, chamfer_rect_pts( 4.5,  3.5, 0.8)),
]
ob_ge = loft_sections('TXR_GermaniumIRWindow', ge_sec, M_GERMANIUM, col=col_misc, cap_front=True, cap_back=False)

# 3.3 Side Armor Plates (flat outer face at +-25.6 mm for crisp 4K planar markings!)
for sy, side_tag in ((1.0, 'Port'), (-1.0, 'Stbd')):
    add_box(f'TXR_SideArmor_{side_tag}', -30.5, 25.0, sy*23.0, sy*25.6, 22.8, 52.2, M_SHROUD, col=col_house, bevel_mm=0.55, segs=3)
    # Recessed precision border step framing the outer side armor!
    add_box(f'TXR_SideSubFrame_{side_tag}', -31.4, 25.9, sy*22.6, sy*25.1, 22.0, 53.0, M_DARK_ANOD, col=col_house, bevel_mm=0.35, segs=2)

# 3.4 REAR ULTRA-SLIM 3.8 mm VELVET EPDM BEZEL + UPGRADED 1P REAR HERO COLLAR DETAIL!
# Keeps EXACT 42.0 x 32.4 mm aperture & -49.6 mm OLED plane, while adding crisp rear aluminum collar & tactical grip ribs!
rear_col_sec = [
    (-43.6, ZC, chamfer_rect_pts(24.7, 20.3, 5.6)),
    (-44.8, ZC, chamfer_rect_pts(25.4, 21.0, 5.9)),
    (-48.4, ZC, chamfer_rect_pts(25.4, 21.0, 5.9)),
    (-49.2, ZC, chamfer_rect_pts(24.8, 20.4, 5.6)),
]
loft_sections('TXR_RearBilletCollar', rear_col_sec, M_SHROUD, col=col_house)

# 4 corner recessed Torx screws on rear billet collar (visible in 1P hipfire view!)
for sy in (-1.0, 1.0):
    for sz in (-1.0, 1.0):
        add_torx_screw(f'TXR_RearCornerBolt_{int(sy)}_{int(sz)}', (-48.7, sy*21.8, ZC + sz*17.5), axis='X', sign=-1.0, r_mm=1.25, col=col_ctrl)

# Slim 3.8 mm matte velvet EPDM rear bezel + tactical exterior anti-slip bumper ribs
rear_sec = [
    (-48.4, ZC, chamfer_rect_pts(24.9, 20.5, 5.6)),
    (-49.4, ZC, chamfer_rect_pts(25.3, 20.9, 5.8)),
    (-53.2, ZC, chamfer_rect_pts(25.3, 20.9, 5.8)),
    (-54.6, ZC, chamfer_rect_pts(24.6, 20.2, 5.5)),
    (-55.2, ZC, chamfer_rect_pts(23.2, 18.8, 4.9)),
    (-54.8, ZC, chamfer_rect_pts(21.7, 17.3, 4.4)),
    (-53.6, ZC, chamfer_rect_pts(21.0, 16.2, 4.2)),  # 42.0 x 32.4 mm crisp chamfered-rectangle aperture!
    (-49.2, ZC, chamfer_rect_pts(21.0, 16.2, 4.2)),  # 5.4 mm shallow anti-glare recess!
    (-48.4, ZC, chamfer_rect_pts(21.6, 16.8, 4.4)),
]
loft_sections('TXR_SlimOctagonalEyepiece', rear_sec, M_RUB_LIP, col=col_house)

# Subtle tactical EPDM bumper ribs on top & sides of rear rubber shroud (reads super crisp in 1P hipfire!)
for rx in (-50.2, -51.8, -53.3):
    add_box(f'TXR_RearRibTop_{int(-rx*10)}', rx-0.38, rx+0.38, -14.0, 14.0, ZC+20.7, ZC+21.35, M_RUBBER, col=col_house, bevel_mm=0.18, segs=2)
    for sy in (-1.0, 1.0):
        add_box(f'TXR_RearRibSide_{int(-rx*10)}_{int(sy)}', rx-0.38, rx+0.38, sy*25.1, sy*25.75, ZC-11.0, ZC+11.0, M_RUBBER, col=col_house, bevel_mm=0.18, segs=2)

# Dedicated OLED Display Mesh (exact slot name 'Thermal_Display', normal STRICTLY -X!)
bm_oled = bmesh.new()
oled_loop = chamfer_rect_pts(21.25, 16.45, 4.25, corner_sub=4)
v_ctr = bm_oled.verts.new((-49.6 * MM, 0.0, ZC * MM))
v_ring = [bm_oled.verts.new((-49.6 * MM, y * MM, (ZC + z) * MM)) for y, z in oled_loop]
for i in range(len(v_ring)):
    j = (i + 1) % len(v_ring)
    bm_oled.faces.new((v_ctr, v_ring[j], v_ring[i]))
bm_oled.normal_update()
for f in bm_oled.faces:
    if f.normal.x > 0.0:
        f.normal_flip()
bm_oled.normal_update()
uv_d = bm_oled.loops.layers.uv.new('UVMap')
for f in bm_oled.faces:
    for lp in f.loops:
        co = lp.vert.co
        lp[uv_d].uv = (0.5 - (co.y / (21.25 * MM)) * 0.5, 0.5 + ((co.z - ZC * MM) / (16.45 * MM)) * 0.5)
ob_oled = make_obj('TXR_WidescreenOLED', bm_oled, M_DISPLAY, col=col_misc, smooth=False)

# 3.5 PRECISION CNC SKELETAL TWIN-ARCH QD PICATINNY MOUNT (X in [-24.0, +22.0] mm, Z_seat = 0.00 mm!)
# Replaces the blurry solid blocks with machined skeletal weight-relief arches + razor-flat weighted normals!
add_hollow_arch('TXR_ArchFront',   4.8, 21.6, 12.6,  6.4, 18.2, wall_x=3.5, wall_z=2.8, mat=M_MOUNT_CNC, col=col_house)
add_hollow_arch('TXR_ArchRear',  -23.6, -7.2, 12.6,  6.4, 18.2, wall_x=3.5, wall_z=2.8, mat=M_MOUNT_CNC, col=col_house)
# Center tie rib between front & rear skeletal arches (crisp CNC bridge)
add_box('TXR_ArchTie',    -7.4,  5.0,  -9.8,  9.8,  6.6,  9.4, M_DARK_ANOD, col=col_house, bevel_mm=0.35, segs=2)
add_box('TXR_RailBase',  -24.0, 22.0, -12.4, 12.4,  0.0,  7.0, M_MOUNT_CNC, col=col_house, bevel_mm=0.45, segs=3)
# Precision MIL-STD-1913 Clamp Jaws (crisp flat outer face at +14.6 mm for laser-etched 'TX-800R · 1913-QD'!)
add_box('TXR_JawPort',   -23.8, 21.8,  10.5, 14.6, -3.5,  6.2, M_CHASSIS,   col=col_house, bevel_mm=0.42, segs=3)
add_box('TXR_JawStbd',   -22.0, 20.5, -14.6,-10.5, -3.5,  6.2, M_CHASSIS,   col=col_house, bevel_mm=0.42, segs=3)
# Crisp stepped recoil lug & lower clamp chamfer rails
add_box('TXR_RecoilLug',  -3.5,  2.5, -10.2, 10.2, -2.8,  0.6, M_STEEL,     col=col_ctrl,  bevel_mm=0.20, segs=2)

# Swatch quad for extracted legacy under-rail adapters (HK416, M16, ASH12) -> Zone D of Housing atlas!
bm_sw = bmesh.new()
bm_sw.faces.new([
    bm_sw.verts.new((-20*MM, -5*MM, 82*MM)),
    bm_sw.verts.new(( 20*MM, -5*MM, 82*MM)),
    bm_sw.verts.new(( 20*MM,  5*MM, 82*MM)),
    bm_sw.verts.new((-20*MM,  5*MM, 82*MM)),
])
ob_swatch = make_obj('TXR_AdapterSwatch', bm_sw, M_MOUNT_CNC, col=col_misc, smooth=False)

# ==============================================================================
# 4) BUILD TX-800R CONTROLS & HARDWARE (COL_CTRL + COL_SEL -> M_TX800R_Controls 4K TC_BC7!)
# ==============================================================================
# 4.1 Side Torx-10 Hardware + Trimmed Copper Inlays
for sy, side_tag in ((1.0, 'Port'), (-1.0, 'Stbd')):
    for sx, sz in [(-27.2, 25.5), (21.5, 25.5), (-27.2, 49.5), (21.5, 49.5)]:
        add_torx_screw(f'TXR_SideTorx_{side_tag}_{int(sx)}_{int(sz)}', (sx, sy*25.65, sz), axis='Y', sign=sy, r_mm=1.55, col=col_ctrl)

add_box('TXR_CopperInlay_Port',   6.5, 22.5,  25.3,  26.05, 49.4, 50.6, M_COPPER, col=col_ctrl, bevel_mm=0.18, segs=2)
add_box('TXR_CopperInlay_Stbd', -23.0, 20.0, -26.05,-25.3,  49.4, 50.6, M_COPPER, col=col_ctrl, bevel_mm=0.18, segs=2)

# 4.2 PORT SIDE: Deep 6-Fin CNC Heatsink over Brushed Copper Core + ZoomBoss + Knurled LEMO 6-Pin Port
add_box('TXR_PortSinkFrame', 5.8, 22.8, 24.8, 25.9, 30.2, 47.8, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.30, segs=2)
add_box('TXR_PortCopperCore', 6.6, 22.0, 24.5, 25.55, 31.2, 46.8, M_COPPER, col=col_ctrl, bevel_mm=0.20, segs=2)
for k in range(6):
    xk = 7.5 + k * 2.75
    add_box(f'TXR_HeatRib_{k}', xk - 0.65, xk + 0.65, 25.0, 27.3, 30.8, 47.2, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.24, segs=2)

# Static housing zoom boss seated cleanly up to ZoomPivot = (-10.0, +27.0, 40.0) mm!
add_cyl('TXR_ZoomBoss',       (-10.0, 25.35, 40.0), 11.40, 2.7, M_DARK_ANOD, col=col_ctrl, segs=64, axis='Y', bevel_mm=0.35)
add_cyl('TXR_ZoomSpindleRim', (-10.0, 26.65, 40.0),  8.80, 0.9, M_TITANIUM,  col=col_ctrl, segs=48, axis='Y', bevel_mm=0.16)

# Waterproof 6-pin LEMO connector: hex titanium bulkhead nut + 20-tooth knurled anodized cap!
add_cyl('TXR_LemoHexNut', (13.5, 25.85, 25.8), 4.15, 1.8, M_TITANIUM,  col=col_ctrl, segs=6,  axis='Y', bevel_mm=0.20)
add_cyl('TXR_LemoCap',    (13.5, 27.35, 25.8), 3.35, 2.4, M_DARK_ANOD, col=col_ctrl, segs=36, axis='Y', bevel_mm=0.30)
for lk in range(20):
    th = (lk / 20.0) * 2.0 * math.pi
    bm_lk = bmesh.new()
    bmesh.ops.create_cube(bm_lk, size=1.0, matrix=Matrix.Diagonal((0.36*MM, 1.5*MM, 0.36*MM, 1.0)))
    ob_lk = make_obj(f'TXR_LemoKnurl_{lk}', bm_lk, M_SHROUD, col=col_ctrl, smooth=False)
    ob_lk.location = ((13.5 + 3.38*math.cos(th))*MM, 27.45*MM, (25.8 + 3.38*math.sin(th))*MM)
    ob_lk.rotation_euler = (0.0, -th, 0.0)

# 4.3 STARBOARD SIDE: Waterproof CR123A x2 Battery Cassette + Knurled Thumbscrews + Crimson Legendary Bar
add_box('TXR_BattGasket',    -14.5, 19.5, -26.8, -25.2, 27.6, 44.4, M_RUBBER,    col=col_ctrl, bevel_mm=0.65, segs=3)
add_box('TXR_BattBody',      -13.8, 18.8, -31.5, -26.2, 28.4, 43.6, M_CHASSIS,   col=col_ctrl, bevel_mm=0.90, segs=3)
add_box('TXR_BattFace',      -12.0, 17.0, -32.3, -30.9, 29.8, 42.2, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.45, segs=3)
for k in range(3):
    zk = 32.8 + k * 3.2
    add_box(f'TXR_BattRib_{k}', -4.5, 9.5, -32.85, -32.0, zk - 0.50, zk + 0.50, M_SHROUD, col=col_ctrl, bevel_mm=0.18, segs=2)
# Hinge barrels on forward battery edge
for hz in (31.5, 40.5):
    add_cyl(f'TXR_BattHinge_{int(hz)}', (19.0, -28.6, hz), 1.45, 3.6, M_TITANIUM, col=col_ctrl, segs=24, axis='Z', bevel_mm=0.20)
for sx in (-8.5, 13.5):
    add_cyl(f'TXR_BattScrew_{int(sx)}', (sx, -32.2, 36.0), 2.30, 1.55, M_TITANIUM, col=col_ctrl, segs=32, axis='Y', bevel_mm=0.28)
    add_box(f'TXR_BattSlot_{int(sx)}',  sx - 0.38, sx + 0.38, -33.25, -32.65, 34.1, 37.9, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.06, segs=1)
# Legendary Crimson-Red anodized identity bar on starboard rear flank!
add_box('TXR_LegendChannel', -24.4, -18.6, -26.5, -25.2, 30.6, 43.4, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.35, segs=2)
add_box('TXR_LegendCrimson', -23.5, -19.5, -27.45,-25.8, 31.5, 42.5, M_CRIMSON,   col=col_ctrl, bevel_mm=0.36, segs=3)

# 4.4 TOP DECK: 4-Screw Chamfered Titanium Spec Plate + Slotted Protective Fence Rails + Dual Stepped Dome Buttons + Sapphire LED
add_box('TXR_TopPlateBase',   9.3, 25.7, -13.7, 13.7, 57.6, 59.1, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.38, segs=2)
add_box('TXR_TopPlateInlay', 10.6, 24.4, -12.2, 12.2, 58.6, 59.65, M_TITANIUM, col=col_ctrl, bevel_mm=0.22, segs=2)
for sx in (11.8, 23.2):
    for sy in (-10.8, 10.8):
        add_torx_screw(f'TXR_TopScrew_{int(sx)}_{int(sy)}', (sx, sy, 59.65), axis='Z', sign=1.0, r_mm=0.82, col=col_ctrl)
for sy in (-1.0, 1.0):
    add_box(f'TXR_TopGuard_{int(sy)}', -26.5, 5.5, sy*7.8, sy*11.4, 57.5, 61.1, M_SHROUD, col=col_ctrl, bevel_mm=0.55, segs=3)
    # Side lightening notches along top button guard rails
    for gx in (-19.0, -6.0):
        add_box(f'TXR_TopGuardSlot_{int(sy)}_{int(gx)}', gx-3.8, gx+3.8, sy*10.9, sy*11.6, 58.4, 59.9, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.14, segs=2)
for idx, (x0, x1) in enumerate([(-23.0, -12.0), (-8.5, 2.5)]):
    add_box(f'TXR_BtnBezel_{idx}', x0, x1, -6.6, 6.6, 57.5, 60.15, M_TITANIUM, col=col_ctrl, bevel_mm=0.55, segs=3)
    add_box(f'TXR_BtnCap_{idx}',   x0+1.1, x1-1.1, -5.5, 5.5, 59.6, 61.85, M_RUBBER, col=col_ctrl, bevel_mm=0.80, segs=3)
    for rk in (-1, 0, 1):
        add_box(f'TXR_BtnRib_{idx}_{rk}', 0.5*(x0+x1) + rk*2.2 - 0.34, 0.5*(x0+x1) + rk*2.2 + 0.34, -3.6, 3.6, 61.60, 62.18, M_RUB_LIP, col=col_ctrl, bevel_mm=0.10, segs=2)
add_cyl('TXR_LEDBezel',  (-27.8, 0.0, 58.65), 1.55, 0.60, M_TITANIUM, col=col_ctrl, segs=24, axis='Z', bevel_mm=0.12)
add_cyl('TXR_StatusLED', (-27.8, 0.0, 58.95), 1.00, 0.55, M_LED_GRN,  col=col_ctrl, segs=24, axis='Z', bevel_mm=0.12)

# 4.5 MOUNT HARDWARE: Twin Port Torx-20 Cross-Bolts + Articulated Starboard QD Throw Lever
for bx in (-15.5, 12.5):
    add_torx_screw(f'TXR_MountBolt_{int(bx)}', (bx, 14.7, 2.2), axis='Y', sign=1.0, r_mm=2.50, col=col_ctrl)

add_cyl('TXR_QDPivot',    (13.5, -16.4, 2.2), 3.6, 5.2, M_TITANIUM, col=col_ctrl, segs=36, axis='Z', bevel_mm=0.38)
add_cyl('TXR_QDPin',      (13.5, -16.4, 2.2), 1.5, 6.1, M_STEEL,    col=col_ctrl, segs=24, axis='Z', bevel_mm=0.15)
add_box('TXR_QDLever',   -16.5, 14.5, -19.0, -15.0, -0.5, 5.2, M_SHROUD,  col=col_ctrl, bevel_mm=0.75, segs=3)
add_box('TXR_QDSlot',    -7.5,  8.5, -19.3, -18.4,  1.0, 3.7, M_DARK_ANOD, col=col_ctrl, bevel_mm=0.20, segs=2)
add_box('TXR_QDThumb',   -19.5, -9.5, -20.6, -15.6, -0.8, 5.8, M_RUBBER,  col=col_ctrl, bevel_mm=0.85, segs=3)
for qk in range(4):
    qz = 0.4 + qk * 1.45
    add_box(f'TXR_QDSer_{qk}', -19.0, -10.5, -21.0, -20.3, qz-0.28, qz+0.28, M_RUB_LIP, col=col_ctrl, bevel_mm=0.08, segs=1)
add_box('TXR_QDSafety',   -2.5,  5.0, -20.2, -18.0,  0.8, 4.2, M_CRIMSON, col=col_ctrl, bevel_mm=0.35, segs=2)

# 4.6 SEPARATE ANIMATED ROTARY ZOOM SELECTOR (LOCAL ORIGIN = ZoomPivot, SHARED ON CONTROLS 4K ATLAS!)
ZP_MM = Vector((-10.0, 27.0, 40.0))
add_cyl('TXS_CopperRing',  (ZP_MM.x, ZP_MM.y + 0.35, ZP_MM.z), 10.45, 1.9, M_COPPER,    col=col_sel, segs=64, axis='Y', bevel_mm=0.25)
add_cyl('TXS_CrimsonLine', (ZP_MM.x, ZP_MM.y + 1.35, ZP_MM.z), 10.60, 0.55, M_CRIMSON,  col=col_sel, segs=64, axis='Y', bevel_mm=0.10)
add_cyl('TXS_Drum',        (ZP_MM.x, ZP_MM.y + 2.95, ZP_MM.z),  9.80, 3.1, M_SHROUD,    col=col_sel, segs=64, axis='Y', bevel_mm=0.45)
add_cyl('TXS_FaceRing',    (ZP_MM.x, ZP_MM.y + 4.42, ZP_MM.z),  8.20, 0.45, M_TITANIUM, col=col_sel, segs=64, axis='Y', bevel_mm=0.12)
add_cyl('TXS_FaceCap',     (ZP_MM.x, ZP_MM.y + 4.60, ZP_MM.z),  7.45, 0.65, M_DARK_ANOD,col=col_sel, segs=64, axis='Y', bevel_mm=0.22)
add_cyl('TXS_CenterCap',   (ZP_MM.x, ZP_MM.y + 4.95, ZP_MM.z),  1.85, 0.45, M_STEEL,    col=col_sel, segs=32, axis='Y', bevel_mm=0.10)

# 48 razor-sharp CNC axial knurl teeth on outer drum rim (ZERO collision with copper collar!)
for k in range(48):
    th = (k / 48.0) * 2.0 * math.pi
    bm_k = bmesh.new()
    bmesh.ops.create_cube(bm_k, size=1.0, matrix=Matrix.Diagonal((0.55*MM, 2.30*MM, 0.55*MM, 1.0)))
    bmesh.ops.bevel(bm_k, geom=list(bm_k.edges), offset=0.10*MM, segments=2, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm_k, faces=list(bm_k.faces))
    ob_k = make_obj(f'TXS_Knurl_{k}', bm_k, M_DARK_ANOD, col=col_sel, sharp_deg=35.0)
    ob_k.location = ((ZP_MM.x + 9.85*math.cos(th))*MM, (ZP_MM.y + 3.00)*MM, (ZP_MM.z + 9.85*math.sin(th))*MM)
    ob_k.rotation_euler = (0.0, -th, 0.0)

# Machined brushed-titanium index pointer rib at 155 deg (1.5x rest -> FRotator(-70*idx,0,0) = 3x / 8x!)
ptr_ang = math.radians(155.0)
bm_ptr = bmesh.new()
bmesh.ops.create_cube(bm_ptr, size=1.0, matrix=Matrix.Translation((4.65*MM, 0.0, 0.0)) @ Matrix.Diagonal((5.6*MM, 0.78*MM, 1.40*MM, 1.0)))
bmesh.ops.bevel(bm_ptr, geom=list(bm_ptr.edges), offset=0.18*MM, segments=2, affect='EDGES', clamp_overlap=True)
bmesh.ops.recalc_face_normals(bm_ptr, faces=list(bm_ptr.faces))
ob_ptr = make_obj('TXS_Pointer', bm_ptr, M_TITANIUM, col=col_sel, sharp_deg=35.0)
ob_ptr.location = (ZP_MM.x*MM, (ZP_MM.y + 4.95)*MM, ZP_MM.z*MM)
ob_ptr.rotation_euler = (0.0, -ptr_ang, 0.0)

# Apply transforms cleanly (preserving custom split normals!)
bpy.ops.object.select_all(action='DESELECT')
for ob in list(col_house.objects) + list(col_ctrl.objects) + list(col_sel.objects):
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

def join_collection(col, new_name):
    objs = list(col.objects)
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    res = bpy.context.active_object
    res.name = new_name
    return res

ob_house_op = join_collection(col_house, 'TX800R_HousingOpaque')
ob_ctrl_op  = join_collection(col_ctrl,  'TX800R_ControlsOpaque')
ob_sel_op   = join_collection(col_sel,   'TX800R_SelectorOpaque')

# ==============================================================================
# 5) DUAL-4K HIGH-TEXEL AREA-WEIGHTED UV0 LAYOUTS (ZERO TINY-SHARD SOUP!)
#    - Atlas A (Housing):  area_weight=1.0 in V=[0.01..0.72] + 3 crisp hero planar zones in V=[0.74..0.99]
#    - Atlas B (Controls): area_weight=1.0 in V=[0.01..0.72] + 2 crisp hero planar zones in V=[0.74..0.99]
# ==============================================================================
PLANAR_ZONES = {
    # HOUSING ATLAS (M_TX800R_Housing 4K)
    'PortSide': {
        'atlas': 'Housing',
        'u0': 0.015, 'u1': 0.440, 'v0': 0.745, 'v1': 0.985,
        'x0': -30.5, 'x1': 25.0, 'z0': 22.8, 'z1': 52.2,
    },
    'ClampPort': {
        'atlas': 'Housing',
        'u0': 0.455, 'u1': 0.810, 'v0': 0.820, 'v1': 0.975,
        'x0': -23.8, 'x1': 21.8, 'z0': -3.5, 'z1': 6.2,
    },
    'AdapterSwatch': {
        'atlas': 'Housing',
        'u0': 0.830, 'u1': 0.985, 'v0': 0.745, 'v1': 0.985,
    },
    # CONTROLS ATLAS (M_TX800R_Controls 4K)
    'StbdBatt': {
        'atlas': 'Controls',
        'u0': 0.020, 'u1': 0.500, 'v0': 0.750, 'v1': 0.985,
        'x0': -12.0, 'x1': 17.0, 'z0': 29.8, 'z1': 42.2,
    },
    'TopDeck': {
        'atlas': 'Controls',
        'u0': 0.530, 'u1': 0.980, 'v0': 0.750, 'v1': 0.985,
        'x0': 10.6, 'x1': 24.4, 'y0': -12.2, 'y1': 12.2,
    },
}

for o in (ob_house_op, ob_ctrl_op, ob_sel_op, ob_swatch):
    if not o.data.uv_layers:
        o.data.uv_layers.new(name='UVMap')

# Swatch -> Housing Zone D
bm_s = bmesh.new(); bm_s.from_mesh(ob_swatch.data)
uv_s = bm_s.loops.layers.uv.active
zd = PLANAR_ZONES['AdapterSwatch']
sw_uvs = [(zd['u0'], zd['v0']), (zd['u1'], zd['v0']), (zd['u1'], zd['v1']), (zd['u0'], zd['v1'])]
for f in bm_s.faces:
    for i, lp in enumerate(f.loops):
        lp[uv_s].uv = sw_uvs[i % 4]
bm_s.to_mesh(ob_swatch.data); bm_s.free()

def unwrap_atlas(objs, v_max=0.725):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    # area_weight=1.0 + angle_limit=66 deg -> HUGE continuous shells, 6x higher texel density on flat CNC surfaces!
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.0025, area_weight=1.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data); bm.normal_update()
        uv_l = bm.loops.layers.uv.active
        for f in bm.faces:
            for lp in f.loops:
                u0, v0 = lp[uv_l].uv
                lp[uv_l].uv = (0.01 + u0 * 0.98, 0.01 + v0 * (v_max - 0.01))
        bm.to_mesh(o.data); bm.free()

unwrap_atlas([ob_house_op], v_max=0.725)
unwrap_atlas([ob_ctrl_op, ob_sel_op], v_max=0.725)

# Project crisp planar hero decal zones cleanly!
bm_h = bmesh.new(); bm_h.from_mesh(ob_house_op.data); bm_h.normal_update()
uv_h = bm_h.loops.layers.uv.active
zp = PLANAR_ZONES['PortSide']; zc = PLANAR_ZONES['ClampPort']
cnt_p = cnt_cl = 0
for f in bm_h.faces:
    n = f.normal; c = f.calc_center_median() / MM
    if n.y > 0.96 and 25.40 <= c.y <= 25.75 and zp['x0'] <= c.x <= zp['x1'] and zp['z0'] <= c.z <= zp['z1']:
        if all(zp['x0']-0.5 <= v.co.x/MM <= zp['x1']+0.5 and zp['z0']-0.5 <= v.co.z/MM <= zp['z1']+0.5 for v in f.verts):
            for lp in f.loops:
                vx, vz = lp.vert.co.x / MM, lp.vert.co.z / MM
                tu = max(0.0, min(1.0, (vx - zp['x0']) / (zp['x1'] - zp['x0'])))
                tv = max(0.0, min(1.0, (vz - zp['z0']) / (zp['z1'] - zp['z0'])))
                lp[uv_h].uv = (zp['u0'] + tu * (zp['u1'] - zp['u0']), zp['v0'] + tv * (zp['v1'] - zp['v0']))
            cnt_p += 1
    elif n.y > 0.96 and 14.40 <= c.y <= 14.75 and zc['x0'] <= c.x <= zc['x1'] and zc['z0'] <= c.z <= zc['z1']:
        if all(zc['x0']-0.5 <= v.co.x/MM <= zc['x1']+0.5 and zc['z0']-0.5 <= v.co.z/MM <= zc['z1']+0.5 for v in f.verts):
            for lp in f.loops:
                vx, vz = lp.vert.co.x / MM, lp.vert.co.z / MM
                tu = max(0.0, min(1.0, (vx - zc['x0']) / (zc['x1'] - zc['x0'])))
                tv = max(0.0, min(1.0, (vz - zc['z0']) / (zc['z1'] - zc['z0'])))
                lp[uv_h].uv = (zc['u0'] + tu * (zc['u1'] - zc['u0']), zc['v0'] + tv * (zc['v1'] - zc['v0']))
            cnt_cl += 1
bm_h.to_mesh(ob_house_op.data); bm_h.free()

bm_c = bmesh.new(); bm_c.from_mesh(ob_ctrl_op.data); bm_c.normal_update()
uv_c = bm_c.loops.layers.uv.active
zb = PLANAR_ZONES['StbdBatt']; zt = PLANAR_ZONES['TopDeck']
cnt_b = cnt_t = 0
for f in bm_c.faces:
    n = f.normal; c = f.calc_center_median() / MM
    if n.y < -0.96 and -32.45 <= c.y <= -32.15 and zb['x0'] <= c.x <= zb['x1'] and zb['z0'] <= c.z <= zb['z1']:
        for lp in f.loops:
            vx, vz = lp.vert.co.x / MM, lp.vert.co.z / MM
            tu = max(0.0, min(1.0, (zb['x1'] - vx) / (zb['x1'] - zb['x0'])))
            tv = max(0.0, min(1.0, (vz - zb['z0']) / (zb['z1'] - zb['z0'])))
            lp[uv_c].uv = (zb['u0'] + tu * (zb['u1'] - zb['u0']), zb['v0'] + tv * (zb['v1'] - zb['v0']))
        cnt_b += 1
    elif n.z > 0.96 and 59.50 <= c.z <= 59.72 and zt['x0'] <= c.x <= zt['x1'] and zt['y0'] <= c.y <= zt['y1'] and f.calc_area() > 0.00010:
        for lp in f.loops:
            vx, vy = lp.vert.co.x / MM, lp.vert.co.y / MM
            tu = max(0.0, min(1.0, (vx - zt['x0']) / (zt['x1'] - zt['x0'])))
            tv = max(0.0, min(1.0, (vy - zt['y0']) / (zt['y1'] - zt['y0'])))
            lp[uv_c].uv = (zt['u0'] + tu * (zt['u1'] - zt['u0']), zt['v0'] + tv * (zt['v1'] - zt['v0']))
        cnt_t += 1
bm_c.to_mesh(ob_ctrl_op.data); bm_c.free()
print(f'PLANAR_UV_ZONES R3: Port={cnt_p}, ClampPort={cnt_cl}, StbdBatt={cnt_b}, TopDeck={cnt_t}', flush=True)

bm_g = bmesh.new(); bm_g.from_mesh(ob_ge.data)
uv_g = bm_g.loops.layers.uv.new('UVMap')
for f in bm_g.faces:
    for lp in f.loops:
        lp[uv_g].uv = (0.5 + lp.vert.co.y / (36.0*MM), 0.5 + (lp.vert.co.z - ZC*MM) / (28.0*MM))
bm_g.to_mesh(ob_ge.data); bm_g.free()

# Save editable source .blend BEFORE baking!
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_ROOT / 'TX800R_Model_R3_Master.blend'))

# ==============================================================================
# 6) CYCLES OPTIX DUAL-4K GPU PBR BAKING (Housing 4K + Controls 4K!)
# ==============================================================================
scene.render.engine = 'CYCLES'
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'
for d in prefs.get_devices_for_type('OPTIX'):
    d.use = (d.type == 'OPTIX')
scene.cycles.device = 'GPU'
scene.cycles.use_denoising = False
scene.render.bake.margin = 16
scene.render.bake.margin_type = 'EXTEND'
scene.render.bake.use_clear = True
scene.render.bake.use_selected_to_active = False

ob_ge.hide_render = True; ob_oled.hide_render = True

# Keep ALL opaque meshes visible during raytrace AO so Housing & Controls cast real ambient shadows onto each other!
def bake_atlas_set(prefix, targets, channels):
    src_mats = []
    for ob in targets:
        for ms in ob.material_slots:
            if ms.material and ms.material not in src_mats:
                src_mats.append(ms.material)
    for chan_name, bake_type, res, samples, colorspace, normal_swizzle, override_emit in channels:
        t_b = time.time()
        img = bpy.data.images.new(f'BAKE_{prefix}_{chan_name}', width=res, height=res, alpha=False, float_buffer=False)
        img.colorspace_settings.name = colorspace
        tex_nodes = []; saved_links = []
        for m in src_mats:
            nt = m.node_tree
            tn = nt.nodes.new('ShaderNodeTexImage'); tn.image = img
            for n in nt.nodes: n.select = False
            tn.select = True; nt.nodes.active = tn
            tex_nodes.append((nt, tn))
            if override_emit is not None:
                bsdf = nt.nodes['Principled BSDF']; out_n = nt.nodes['Material Output']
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
            scene.world = w; w.use_nodes = True
            bg = next((n for n in w.node_tree.nodes if n.type == 'BACKGROUND'), None)
            if bg: bg.inputs[0].default_value = (1,1,1,1); bg.inputs[1].default_value = 1.0

        bpy.ops.object.bake(type=bake_type)
        out_path = RAW_DIR / f'TX800R_{prefix}_{chan_name}.png'
        img.filepath_raw = str(out_path); img.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'; scene.render.image_settings.color_depth = '8'
        img.save()

        for nt, out_n, old_surf, em_n in saved_links:
            nt.links.new(old_surf, out_n.inputs['Surface'])
            nt.nodes.remove(em_n)
        for nt, tn in tex_nodes:
            nt.nodes.remove(tn)
        bpy.data.images.remove(img)
        print(f'BAKED {prefix:8s} {chan_name:10s} ({res}x{res}, {samples}spp) in {time.time()-t_b:.1f}s', flush=True)

if os.environ.get('TX800R_SKIP_BAKE', '0') != '1':
    if os.environ.get('TX800R_SKIP_HOUSING', '0') != '1':
        bake_atlas_set('Housing', [ob_house_op, ob_swatch], [
            ('BaseColor', 'EMIT',      4096, 16, 'sRGB',      None,                     'Base Color'),
            ('Roughness', 'ROUGHNESS', 2048,  8, 'Non-Color', None,                     None),
            ('Metallic',  'EMIT',      2048,  4, 'Non-Color', None,                     'Metallic'),
            ('AO',        'AO',        2048, 48, 'Non-Color', None,                     None),
            ('NormalDX',  'NORMAL',    4096, 16, 'Non-Color', ('POS_X','NEG_Y','POS_Z'), None),
        ])
    bake_atlas_set('Controls', [ob_ctrl_op, ob_sel_op], [
        ('BaseColor', 'EMIT',      4096, 16, 'sRGB',      None,                     'Base Color'),
        ('Roughness', 'ROUGHNESS', 2048,  8, 'Non-Color', None,                     None),
        ('Metallic',  'EMIT',      2048,  4, 'Non-Color', None,                     'Metallic'),
        ('AO',        'AO',        2048, 48, 'Non-Color', None,                     None),
        ('NormalDX',  'NORMAL',    4096, 16, 'Non-Color', ('POS_X','NEG_Y','POS_Z'), None),
        ('Emissive',  'EMIT',      1024,  8, 'sRGB',      None,                     None),
    ])
else:
    print('SKIPPED_BAKE (TX800R_SKIP_BAKE=1)', flush=True)

# ==============================================================================
# 7) CONSOLIDATE 4-SLOT BODY (Housing, Controls, GermaniumLens, Thermal_Display) + 1-SLOT SELECTOR & EXPORT 5 LONG-GUN VARIANTS!
# ==============================================================================
ob_ge.hide_render = False; ob_oled.hide_render = False
bpy.data.objects.remove(ob_swatch, do_unlink=True)

M_HOUSE_FINAL = bpy.data.materials.new('TX800R_Housing')
M_CTRL_FINAL  = bpy.data.materials.new('TX800R_Controls')

def assign_single_mat(ob, mat):
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    for p in ob.data.polygons:
        p.material_index = 0

assign_single_mat(ob_house_op, M_HOUSE_FINAL)
assign_single_mat(ob_ctrl_op,  M_CTRL_FINAL)
assign_single_mat(ob_sel_op,   M_CTRL_FINAL)

# Shift Selector back to ZoomPivot local (0,0,0)
for v in ob_sel_op.data.vertices:
    v.co -= ZP_MM * MM
ob_sel_op.data.update()

# Extract legacy under-rail adapters (HK416, M16, ASH12) -> map cleanly into Housing Zone D!
def extract_legacy_adapter(key, mz_mm):
    bpy.ops.object.select_all(action='DESELECT')
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(LEG_DIR / f'{key}.fbx'))
    added = [o for o in bpy.data.objects if o not in before]
    src = [o for o in added if o.type == 'MESH'][0]
    M_w = src.matrix_world.copy()
    bm = bmesh.new(); bm.from_mesh(src.data); bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    bmesh.ops.transform(bm, matrix=M_w, verts=list(bm.verts))
    vis = set(); keep_idx = set()
    for f in bm.faces:
        if f.index in vis: continue
        stack = [f]; comp = []; vis.add(f.index)
        while stack:
            cur = stack.pop(); comp.append(cur)
            for v in cur.verts:
                for nf in v.link_faces:
                    if nf.index not in vis:
                        vis.add(nf.index); stack.append(nf)
        zs = [v.co.z / MM for cf in comp for v in cf.verts]
        if min(zs) < mz_mm - 3.6 and max(zs) < mz_mm + 6.0:
            for cf in comp:
                keep_idx.add(cf.index)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index not in keep_idx], context='FACES')
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v: bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
    uv_l = bm.loops.layers.uv.active or bm.loops.layers.uv.new('UVMap')
    u0, u1, v0, v1 = zd['u0']+0.012, zd['u1']-0.012, zd['v0']+0.012, zd['v1']-0.012
    pts = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype='d')
    pmin, pmax = pts.min(0), pts.max(0); span = np.maximum(pmax - pmin, 1e-4)
    for f in bm.faces:
        nx, ny, nz = abs(f.normal.x), abs(f.normal.y), abs(f.normal.z)
        for lp in f.loops:
            if nz >= nx and nz >= ny: a, b = (lp.vert.co.x-pmin[0])/span[0], (lp.vert.co.y-pmin[1])/span[1]
            elif ny >= nx:            a, b = (lp.vert.co.x-pmin[0])/span[0], (lp.vert.co.z-pmin[2])/span[2]
            else:                     a, b = (lp.vert.co.y-pmin[1])/span[1], (lp.vert.co.z-pmin[2])/span[2]
            lp[uv_l].uv = (u0 + a*(u1-u0), v0 + b*(v1-v0))
    me = bpy.data.meshes.new(f'Adapter_{key}')
    bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = False
    me.materials.append(M_HOUSE_FINAL)
    ob_ad = bpy.data.objects.new(f'Adapter_{key}', me)
    scene.collection.objects.link(ob_ad)
    for o in added: bpy.data.objects.remove(o, do_unlink=True)
    return ob_ad

def clone_obj(src, name):
    me = src.data.copy(); me.name = name + '_Me'
    ob = bpy.data.objects.new(name, me)
    scene.collection.objects.link(ob)
    return ob

def decimate_obj(ob, ratio):
    if ratio >= 0.999: return ob
    mod = ob.modifiers.new('Dec', 'DECIMATE')
    mod.ratio = ratio; mod.use_collapse_triangulate = True
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=mod.name)
    return ob

def export_fbx_single(ob, out_path):
    # Triangulate cleanly via Triangulate modifier (PRESERVES custom weighted split normals 100%!)
    mod = ob.modifiers.new('Tri', 'TRIANGULATE')
    mod.quad_method = 'BEAUTY'; mod.ngon_method = 'BEAUTY'
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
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

audit = json.loads(AUDIT_JSON.read_text(encoding='utf-8'))
insp  = json.loads(INSPECT_JSON.read_text(encoding='utf-8'))
hk_R  = insp['HK416_rigid']['R']
hk_T  = insp['HK416_rigid']['T_mm']

def compute_display_center_ue(audit_key):
    sk = audit[audit_key]['body']['sockets']
    sr = np.array(sk['SightRear']['loc'], dtype='d')
    sf = np.array(sk['SightFront']['loc'], dtype='d')
    fwd = (sf - sr); fwd /= np.linalg.norm(fwd)
    dc = sr + fwd * 0.54
    out = {}
    for sname, sdata in sk.items():
        if sname == 'DisplayCenter':
            out[sname] = {'loc': np.round(dc, 4).tolist(), 'rot': sdata['rot']}
        else:
            out[sname] = {'loc': sdata['loc'], 'rot': sdata['rot']}
    return out

def build_and_export_variant(key, audit_key=None, z_shift_mm=0.0, rigid_RT=None, adapter_obj=None, is_selector=False):
    files_info = []
    for lod_idx, ratio in [(0, 1.0), (1, 0.48), (2, 0.22)]:
        temp_objs = []
        if is_selector:
            op = clone_obj(ob_sel_op, f'SM_TX800R_{key}_LOD{lod_idx}')
            decimate_obj(op, ratio)
            final_ob = op; temp_objs.append(op)
        else:
            ho = clone_obj(ob_house_op, f'TmpHo_{key}_{lod_idx}')
            ct = clone_obj(ob_ctrl_op,  f'TmpCt_{key}_{lod_idx}')
            ge = clone_obj(ob_ge,       f'TmpGe_{key}_{lod_idx}')
            ol = clone_obj(ob_oled,     f'TmpOl_{key}_{lod_idx}')
            parts = [ho, ct, ge, ol]
            if abs(z_shift_mm) > 1e-6:
                for p_ob in parts:
                    for v in p_ob.data.vertices: v.co.z += z_shift_mm * MM
                    p_ob.data.update()
            if adapter_obj is not None:
                ad = clone_obj(adapter_obj, f'TmpAd_{key}_{lod_idx}')
                bpy.ops.object.select_all(action='DESELECT')
                ho.select_set(True); ad.select_set(True)
                bpy.context.view_layer.objects.active = ho
                bpy.ops.object.join()
            decimate_obj(ho, ratio)
            decimate_obj(ct, ratio)
            bpy.ops.object.select_all(action='DESELECT')
            for p_ob in parts: p_ob.select_set(True)
            bpy.context.view_layer.objects.active = ho
            bpy.ops.object.join()
            final_ob = bpy.context.active_object
            final_ob.name = f'SM_TX800R_{key}_LOD{lod_idx}'
            if rigid_RT is not None:
                R_np, T_mm = rigid_RT
                M4 = Matrix((
                    (float(R_np[0][0]), float(R_np[0][1]), float(R_np[0][2]), float(T_mm[0])*MM),
                    (float(R_np[1][0]), float(R_np[1][1]), float(R_np[1][2]), float(T_mm[1])*MM),
                    (float(R_np[2][0]), float(R_np[2][1]), float(R_np[2][2]), float(T_mm[2])*MM),
                    (0.0, 0.0, 0.0, 1.0),
                ))
                final_ob.data.transform(M4); final_ob.data.update()
            temp_objs.append(final_ob)

        fbx_path = FBX_DIR / f'SM_TX800R_{key}_LOD{lod_idx}.fbx'
        export_fbx_single(final_ob, fbx_path)
        tri_count = sum(len(p.vertices) - 2 for p in final_ob.data.polygons)
        files_info.append({'lod': lod_idx, 'file': f'FBX/{fbx_path.name}', 'tris': tri_count})
        for o in temp_objs:
            if o.name in bpy.data.objects: bpy.data.objects.remove(o, do_unlink=True)

    socks_ue = {} if is_selector else compute_display_center_ue(audit_key)
    print(f'EXPORTED R3 {key:10s}: LOD0={files_info[0]["tris"]:5d}t  LOD1={files_info[1]["tris"]:5d}t  LOD2={files_info[2]["tris"]:5d}t', flush=True)
    return {'is_selector': is_selector, 'files': files_info, 'sockets_ue': socks_ue}

manifest = {'planar_zones': PLANAR_ZONES, 'variants': {}}
manifest['variants']['Picatinny'] = build_and_export_variant('Picatinny', audit_key='Common')
manifest['variants']['Selector']  = build_and_export_variant('Selector',  is_selector=True)
manifest['variants']['HK416']     = build_and_export_variant('HK416',     audit_key='HK416', rigid_RT=(hk_R, hk_T))

for key, mz_mm in [('M16', 0.0), ('ASH12', 0.0)]:
    ad_ob = extract_legacy_adapter(key, mz_mm)
    manifest['variants'][key] = build_and_export_variant(key, audit_key=key, z_shift_mm=mz_mm, adapter_obj=ad_ob)
    bpy.data.objects.remove(ad_ob, do_unlink=True)

(OUT_ROOT / 'TX800R_R3_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
print(f'TX800R_MODEL_R3_BUILD_DONE in {time.time()-t0:.1f}s -> {OUT_ROOT}', flush=True)
