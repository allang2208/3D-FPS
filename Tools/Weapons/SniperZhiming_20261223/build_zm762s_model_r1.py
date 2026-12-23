"""ZM-762S 止鸣 — AAA Production Model R1 Builder, Deterministic UV Atlas, OptiX 4K/2K PBR Baker & 3-LOD FBX Exporter.

Formal Output Targets (WORKFLOW.md §4.1):
  - Editable Master Blend : F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\ZM762S_Model_R1_Master.blend
  - 3-LOD Non-Nanite FBXs : F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\FBX\SM_ZM762S_LOD{0,1,2}.fbx
  - Manifest JSON         : F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1\ZM762S_R1_manifest.json
  - Raw OptiX 4K/2K Bakes : D:\FPS3D\FPSGAME\Work\SniperZhiming_20261223\Model_R1\RawBakes\

3-Material-Slot Clean Architecture:
  - Slot 0: ZM762S_Body         (4K TC_BC7 + NormalDX_4K — Velvety Matte Obsidian DLC, Dark Gunmetal Bands/QD/Muzzle,
                                 Obsidian Micro-Guilloche Escutcheon Bed, Heat-Tinted Inner Baffle Core, Laser Nomenclature)
  - Slot 1: ZM762S_JewelryMetal (2K TC_BC7 + NormalDX_2K — V5 Knife-Edge Champagne Gold TiAlN Wave/Medallion/Prongs/Rings,
                                 Rose-Bronze Counter-Phase Echo Wave/Lines, Satin Platinum-Ti Clips/Pips/Chevron/Pawl,
                                 Etched Dark-Bronze Acoustic Frequency Ruler & Echo Hairlines)
  - Slot 2: ZM762S_AmethystCore (Pure SM6 Procedural Royal-Amethyst 32-Facet Crystal Shader — +0 MB VRAM, razor flat facets!)

Coordinate Frame (Exact Match to Native SM_SniperZhiming on M24 / SVD / SVCh):
  - +X : Forward downrange (Muzzle socket = +26.0 cm, AimGuide socket = +36.0 cm)
  - -X : Rear barrel inlet (MountFace = 0.0 cm, integrated 8.0 mm tapered over-barrel sleeve X = -8.0..0.0 mm)
  - -Y : Port side (primary 1P/workbench face) | +Y : Starboard side (fully symmetrical relief!) | +Z : Top (12 o'clock)
  - FBX exported in UE centimeters (scale 100x, apply_unit_scale=True, FBX_SCALE_NONE, exact Weighted Normals + EdgeSplit).
"""
import bpy, bmesh, math, json, time, os
from math import sin, cos, pi, tau, radians, exp, sqrt, atan2
from pathlib import Path
from mathutils import Vector, Matrix

t0 = time.time()
OUT_ROOT = Path(r'F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SniperZhiming_20261223\Model_R1')
FBX_DIR  = OUT_ROOT / 'FBX'
TEX_DIR  = OUT_ROOT / 'Textures'
RAW_DIR  = Path(r'D:\FPS3D\FPSGAME\Work\SniperZhiming_20261223\Model_R1\RawBakes')
for d in (OUT_ROOT, FBX_DIR, TEX_DIR, RAW_DIR):
    d.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
scene = bpy.context.scene

MM = 0.001

# ==============================================================================
# 1. UE 5.8 ACES-CALIBRATED SOURCE MATERIALS FOR OPTIX 4K/2K BAKING
# ==============================================================================
# Note: Under UE 5.8 ACES Filmic, linear albedo values need deliberate calibration:
#   - Velvety Matte Obsidian DLC: linear ~0.022..0.028 (reads rich deep charcoal-black, NEVER muddy pitch void or pale silver!)
#   - Dark Gunmetal CNC Ti:       linear ~0.055..0.072 (crisp metallic contrast against obsidian tube!)
#   - Champagne Antique Gold:     linear (0.68, 0.46, 0.14), Met=0.96, Rgh=0.23
#   - Brushed Rose-Bronze:        linear (0.46, 0.24, 0.11), Met=0.94, Rgh=0.29
#   - Satin Platinum-Titanium:    linear (0.44, 0.46, 0.49), Met=0.94, Rgh=0.26
def make_src_mat(name, base_col, metallic=0.80, rough=0.42, bump_scale=0.0, bump_str=0.0,
                 edge_wear=0.0, wear_col=(0.24, 0.26, 0.30), ao_dark=0.32, ao_dist=0.012, guilloche=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = metallic
    bsdf.inputs['Roughness'].default_value = rough

    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 24
    ao.inputs['Distance'].default_value = ao_dist
    ao_ramp = nt.nodes.new('ShaderNodeValToRGB')
    ao_ramp.color_ramp.elements[0].position = 0.12
    ao_ramp.color_ramp.elements[0].color = (ao_dark, ao_dark, ao_dark, 1.0)
    ao_ramp.color_ramp.elements[1].position = 0.88
    ao_ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(ao.outputs['AO'], ao_ramp.inputs['Fac'])

    mix_col = nt.nodes.new('ShaderNodeMix')
    mix_col.data_type = 'RGBA'
    mix_col.blend_type = 'MULTIPLY'
    mix_col.inputs['Factor'].default_value = 0.72
    mix_col.inputs['A'].default_value = (*base_col, 1.0)
    nt.links.new(ao_ramp.outputs['Color'], mix_col.inputs['B'])
    col_out = mix_col.outputs['Result']

    if edge_wear > 0.0:
        geom = nt.nodes.new('ShaderNodeNewGeometry')
        pramp = nt.nodes.new('ShaderNodeValToRGB')
        pramp.color_ramp.elements[0].position = 0.535
        pramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        pramp.color_ramp.elements[1].position = 0.585
        pramp.color_ramp.elements[1].color = (edge_wear, edge_wear, edge_wear, 1)
        nt.links.new(geom.outputs['Pointiness'], pramp.inputs['Fac'])
        mix_e = nt.nodes.new('ShaderNodeMix')
        mix_e.data_type = 'RGBA'
        nt.links.new(pramp.outputs['Color'], mix_e.inputs['Factor'])
        nt.links.new(col_out, mix_e.inputs['A'])
        mix_e.inputs['B'].default_value = (*wear_col, 1.0)
        col_out = mix_e.outputs['Result']

    nt.links.new(col_out, bsdf.inputs['Base Color'])

    if guilloche:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        wv = nt.nodes.new('ShaderNodeTexWave')
        wv.wave_type = 'BANDS'
        wv.bands_direction = 'X'
        wv.inputs['Scale'].default_value = 210.0
        wv.inputs['Distortion'].default_value = 0.35
        wv.inputs['Detail'].default_value = 2.0
        bmp = nt.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = 0.065
        bmp.inputs['Distance'].default_value = 0.00018
        nt.links.new(tc.outputs['Object'], wv.inputs['Vector'])
        nt.links.new(wv.outputs['Fac'], bmp.inputs['Height'])
        nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
        rr = nt.nodes.new('ShaderNodeMapRange')
        rr.inputs['From Min'].default_value = 0.0; rr.inputs['From Max'].default_value = 1.0
        rr.inputs['To Min'].default_value = max(0.25, rough - 0.06)
        rr.inputs['To Max'].default_value = min(0.88, rough + 0.06)
        nt.links.new(wv.outputs['Fac'], rr.inputs['Value'])
        nt.links.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    elif bump_scale > 0.0 and bump_str > 0.0:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        ns = nt.nodes.new('ShaderNodeTexNoise')
        ns.inputs['Scale'].default_value = bump_scale
        ns.inputs['Detail'].default_value = 9.0
        ns.inputs['Roughness'].default_value = 0.65
        nt.links.new(tc.outputs['Object'], ns.inputs['Vector'])
        bmp = nt.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = bump_str
        bmp.inputs['Distance'].default_value = 0.00016
        nt.links.new(ns.outputs['Fac'], bmp.inputs['Height'])
        nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
        rr = nt.nodes.new('ShaderNodeMapRange')
        rr.inputs['From Min'].default_value = 0.25; rr.inputs['From Max'].default_value = 0.75
        rr.inputs['To Min'].default_value = max(0.10, rough - 0.04)
        rr.inputs['To Max'].default_value = min(0.94, rough + 0.04)
        nt.links.new(ns.outputs['Fac'], rr.inputs['Value'])
        nt.links.new(rr.outputs['Result'], bsdf.inputs['Roughness'])
    return m

def make_heat_core_src(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 0.90
    bsdf.inputs['Roughness'].default_value = 0.34
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    mp = nt.nodes.new('ShaderNodeMapRange')
    mp.inputs['From Min'].default_value = 0.070; mp.inputs['From Max'].default_value = 0.258
    cr = nt.nodes.new('ShaderNodeValToRGB')
    e0 = cr.color_ramp.elements[0]; e0.position = 0.0; e0.color = (0.16, 0.11, 0.07, 1.0)
    e1 = cr.color_ramp.elements[1]; e1.position = 0.56; e1.color = (0.34, 0.22, 0.10, 1.0)
    e2 = cr.color_ramp.elements.new(0.84); e2.color = (0.16, 0.19, 0.38, 1.0)
    e3 = cr.color_ramp.elements.new(1.00); e3.color = (0.30, 0.19, 0.09, 1.0)
    nt.links.new(tc.outputs['Object'], sep.inputs['Vector'])
    nt.links.new(sep.outputs['X'], mp.inputs['Value'])
    nt.links.new(mp.outputs['Result'], cr.inputs['Fac'])
    nt.links.new(cr.outputs['Color'], bsdf.inputs['Base Color'])
    return m

# Source materials tagged with target slot ('BODY', 'JEWELRY', 'AMETHYST')
M_OBSIDIAN    = make_src_mat('Src_ObsidianDLC',     (0.011, 0.012, 0.015), metallic=0.18, rough=0.62,
                             bump_scale=640.0, bump_str=0.036, edge_wear=0.20, wear_col=(0.07, 0.08, 0.10), ao_dark=0.26)
M_GUNMETAL    = make_src_mat('Src_DarkGunmetal',    (0.038, 0.042, 0.050), metallic=0.78, rough=0.38,
                             bump_scale=480.0, bump_str=0.024, edge_wear=0.36, wear_col=(0.20, 0.22, 0.26), ao_dark=0.28)
M_BEVEL_RIM   = make_src_mat('Src_MachinedDarkTi',  (0.052, 0.058, 0.068), metallic=0.84, rough=0.32,
                             bump_scale=440.0, bump_str=0.016, edge_wear=0.40, wear_col=(0.26, 0.29, 0.34), ao_dark=0.26)
M_ENAMEL      = make_src_mat('Src_GuillocheBed',    (0.007, 0.008, 0.011), metallic=0.20, rough=0.62,
                             ao_dark=0.20, guilloche=True)
M_STEEL_PIN   = make_src_mat('Src_BlackenedSteel',  (0.034, 0.038, 0.045), metallic=0.86, rough=0.32,
                             edge_wear=0.38, wear_col=(0.22, 0.24, 0.28), ao_dark=0.24)
M_BORE        = make_src_mat('Src_CarbonBore',      (0.008, 0.008, 0.009), metallic=0.30, rough=0.88,
                             bump_scale=720.0, bump_str=0.030, ao_dark=0.14)
M_HEAT_CORE   = make_heat_core_src('Src_HeatBaffleCore')

M_GOLD        = make_src_mat('Src_ChampagneGold',   (0.680, 0.460, 0.145), metallic=0.97, rough=0.23,
                             bump_scale=420.0, bump_str=0.010, edge_wear=0.28, wear_col=(0.88, 0.72, 0.34), ao_dark=0.34)
M_ROSE_BRONZE = make_src_mat('Src_RoseBronze',      (0.470, 0.245, 0.115), metallic=0.95, rough=0.29,
                             bump_scale=440.0, bump_str=0.012, edge_wear=0.26, wear_col=(0.68, 0.42, 0.22), ao_dark=0.32)
M_GOLD_SCALE  = make_src_mat('Src_EtchedScale',     (0.420, 0.290, 0.110), metallic=0.88, rough=0.35, ao_dark=0.34)
M_SILVER      = make_src_mat('Src_SatinPlatinumTi', (0.440, 0.462, 0.490), metallic=0.95, rough=0.26,
                             bump_scale=420.0, bump_str=0.010, edge_wear=0.28, wear_col=(0.66, 0.69, 0.72), ao_dark=0.34)

M_AMETHYST    = bpy.data.materials.new('ZM762S_AmethystCore')
M_AMETHYST.use_nodes = True
M_AMETHYST.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.30, 0.04, 0.62, 1.0)
M_AMETHYST.node_tree.nodes['Principled BSDF'].inputs['Metallic'].default_value = 0.55
M_AMETHYST.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.08

# Final export slot materials (exact names matched by UE importer!)
MAT_SLOT_BODY = bpy.data.materials.new('ZM762S_Body')
MAT_SLOT_JEW  = bpy.data.materials.new('ZM762S_JewelryMetal')
MAT_SLOT_GEM  = M_AMETHYST

# ==============================================================================
# 2. DETERMINISTIC UV & PARAMETRIC CAD GEOMETRY ENGINE (IDENTICAL ACROSS LOD0/1/2!)
# ==============================================================================
WAVE_X0 = 100.8
WAVE_X1 = 180.5
DIAM_X  = 86.0

def wave_primary(x):
    t = max(0.0, min(1.0, (WAVE_X1 - x) / (WAVE_X1 - WAVE_X0)))
    ramp_in = min(1.0, t / 0.055); ramp_in = ramp_in * ramp_in * (3.0 - 2.0 * ramp_in)
    tail_env = 1.0 if t < 0.72 else max(0.0, (1.0 - t) / 0.28); tail_env = tail_env * tail_env * (3.0 - 2.0 * tail_env)
    return 11.4 * ramp_in * tail_env * exp(-2.25 * t) * sin(4.15 * pi * t)

def wave_echo(x):
    t = max(0.0, min(1.0, (WAVE_X1 - x) / (WAVE_X1 - WAVE_X0)))
    ramp_in = min(1.0, t / 0.08); ramp_in = ramp_in * ramp_in * (3.0 - 2.0 * ramp_in)
    tail_env = 1.0 if t < 0.68 else max(0.0, (1.0 - t) / 0.32); tail_env = tail_env * tail_env * (3.0 - 2.0 * tail_env)
    return -5.4 * ramp_in * tail_env * exp(-2.35 * t) * sin(4.15 * pi * t)

def wave_hw_primary(x):
    t = max(0.0, min(1.0, (WAVE_X1 - x) / (WAVE_X1 - WAVE_X0)))
    return 1.28 * (1.0 - 0.54 * t)

def map_cyl(x_mm, s_mm, r_mm, side=-1):
    th_center = pi if side < 0 else 0.0
    dth = (s_mm / 24.0) * (1.0 if side > 0 else -1.0)
    th = th_center + dth
    return Vector((x_mm * MM, r_mm * MM * cos(th), r_mm * MM * sin(th)))

def ensure_uv0(me):
    if 'UV0' not in me.uv_layers:
        me.uv_layers.new(name='UV0')
    me.uv_layers.active = me.uv_layers['UV0']
    return me.uv_layers['UV0']

def assign_cyl_uv_box(me, x0_mm, x1_mm, u0, u1, v0, v1, seam_bottom=True):
    """Deterministic cylindrical UV projection (seam cleanly hidden at 6 o'clock -Z!)"""
    uv = ensure_uv0(me)
    span_x = max(1e-6, (x1_mm - x0_mm) * MM)
    for poly in me.polygons:
        # Compute per-polygon unwrapped angles so no face wraps across 0/1 seam!
        raw_t = []
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            # angle in [0, 1): if seam_bottom, -Z (-pi/2) is 0 and 1!
            ang = atan2(co.z, co.y)  # -pi..pi
            t = ((ang + 0.5 * pi) % tau) / tau if seam_bottom else ((ang + pi) % tau) / tau
            raw_t.append(t)
        wrap = (max(raw_t) - min(raw_t)) > 0.5
        for li, t in zip(poly.loop_indices, raw_t):
            co = me.vertices[me.loops[li].vertex_index].co
            ux = max(0.0, min(1.0, (co.x - x0_mm * MM) / span_x))
            tv = (t + 1.0) if (wrap and t < 0.5) else t
            tv = max(0.0, min(1.0, tv))
            uv.data[li].uv = (u0 + ux * (u1 - u0), v0 + tv * (v1 - v0))

def assign_planar_flank_uv(me, x0_mm, x1_mm, s0_mm, s1_mm, u0, u1, v0, v1):
    """Deterministic cylindrical-unrolled flank UV for Port/Starboard escutcheon beds & jewelry relief!"""
    uv = ensure_uv0(me)
    sx = max(1e-6, x1_mm - x0_mm)
    ss = max(1e-6, s1_mm - s0_mm)
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            xm = co.x / MM
            # recover flank arc height s_mm cleanly for both -Y and +Y
            rad = sqrt(co.y * co.y + co.z * co.z) + 1e-9
            ang = atan2(co.z, abs(co.y))
            sm = 24.0 * ang
            ux = max(0.0, min(1.0, (xm - x0_mm) / sx))
            vs = max(0.0, min(1.0, (sm - s0_mm) / ss))
            uv.data[li].uv = (u0 + ux * (u1 - u0), v0 + vs * (v1 - v0))

def smart_uv_into_region(ob, u0, u1, v0, v1, angle_deg=60.0, margin=0.008):
    """Clean Blender Smart UV Project bounded strictly inside [u0..u1, v0..v1] with zero overlap."""
    ensure_uv0(ob.data)
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=radians(angle_deg), island_margin=margin, area_weight=1.0, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode='OBJECT')
    uv = ob.data.uv_layers['UV0']
    if len(uv.data) == 0:
        return
    us = [d.uv.x for d in uv.data]; vs = [d.uv.y for d in uv.data]
    min_u, max_u = min(us), max(us)
    min_v, max_v = min(vs), max(vs)
    du = max(1e-6, max_u - min_u); dv = max(1e-6, max_v - min_v)
    pad_u = (u1 - u0) * 0.015; pad_v = (v1 - v0) * 0.015
    ru0, ru1 = u0 + pad_u, u1 - pad_u
    rv0, rv1 = v0 + pad_v, v1 - pad_v
    for d in uv.data:
        d.uv.x = ru0 + ((d.uv.x - min_u) / du) * (ru1 - ru0)
        d.uv.y = rv0 + ((d.uv.y - min_v) / dv) * (rv1 - rv0)

def apply_weighted_normals(ob, auto_angle=35.0):
    """Apply true Face-Area-Weighted Normals keeping sharp creases crisp (zero pillowing!)."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    if auto_angle is not None:
        thr = radians(auto_angle)
        for e in bm.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thr:
                e.smooth = False
    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    mod = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    mod.weight = 100
    mod.keep_sharp = True
    bpy.ops.object.modifier_apply(modifier=mod.name)

# ==============================================================================
# 3. MODULAR LOD-AWARE ASSEMBLY BUILDER (LOD0 / LOD1 / LOD2)
# ==============================================================================
def build_zm762s_lod(lod=0):
    """Build complete ZM-762S suppressor for LOD 0 (Hero), LOD 1 (Mid), or LOD 2 (Far).
    Returns dict {'body': [obs], 'jewelry': [obs], 'amethyst': [obs], 'col': collection}.
    """
    col = bpy.data.collections.new(f'ZM762S_LOD{lod}')
    scene.collection.children.link(col)
    buckets = {'body': [], 'jewelry': [], 'amethyst': [], 'col': col}

    # LOD density settings (identical silhouettes, crisp AAA 40k / 18k / 7.5k tri budget!)
    CYL_SEGS   = (64, 36, 20)[lod]
    TUBE_NT    = (108, 54, 36)[lod]
    WAVE_STEPS = (160, 84, 48)[lod]
    RHOMB_SUB  = (4, 3, 2)[lod]
    RATCHET_N  = (36, 24, 18)[lod]
    GRIP_N     = (24, 18, 12)[lod]
    PIN_SEGS   = (12, 8, 6)[lod]

    def mk(bm, name, mat, bucket, smooth=True, auto_angle=34.0, split_sharp=False, weighted=True):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if smooth and auto_angle is not None:
            thr = radians(auto_angle)
            for e in bm.edges:
                if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thr:
                    e.smooth = False
            if split_sharp:
                sh = [e for e in bm.edges if not e.smooth]
                if sh:
                    bmesh.ops.split_edges(bm, edges=sh)
        me = bpy.data.meshes.new(f'L{lod}_{name}')
        bm.to_mesh(me)
        bm.free()
        if smooth:
            me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
        ensure_uv0(me)
        ob = bpy.data.objects.new(f'L{lod}_{name}', me)
        col.objects.link(ob)
        if isinstance(mat, list):
            for mm in mat:
                ob.data.materials.append(mm)
        else:
            ob.data.materials.append(mat)
        if smooth and weighted and not split_sharp:
            apply_weighted_normals(ob, auto_angle=auto_angle)
        buckets[bucket].append(ob)
        return ob

    def lathe(name, prof, mat, bucket, segs=None, auto_angle=34.0):
        segs = segs or CYL_SEGS
        bm = bmesh.new()
        rings = [[bm.verts.new((xm * MM, rm * MM * cos(tau*s/segs), rm * MM * sin(tau*s/segs))) for s in range(segs)]
                 for xm, rm in prof]
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        return mk(bm, name, mat, bucket, smooth=True, auto_angle=auto_angle)

    def sweep_rib(name, mat, bucket, pts_xhw, prof_fn, side=-1, sharp_idx=None):
        bm = bmesh.new()
        rings = []
        for i, (x, s, hw) in enumerate(pts_xhw):
            if i == 0: dx, ds = pts_xhw[1][0] - x, pts_xhw[1][1] - s
            elif i == len(pts_xhw) - 1: dx, ds = x - pts_xhw[i-1][0], s - pts_xhw[i-1][1]
            else: dx, ds = pts_xhw[i+1][0] - pts_xhw[i-1][0], pts_xhw[i+1][1] - pts_xhw[i-1][1]
            ln = sqrt(dx*dx + ds*ds) + 1e-9
            nx, ns = -ds / ln, dx / ln
            rings.append([bm.verts.new(map_cyl(x + nx*off, s + ns*off, r, side)) for off, r in prof_fn(hw)])
        np_p = len(rings[0])
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for c in range(np_p):
                cn = (c + 1) % np_p
                bm.faces.new((r0[c], r0[cn], r1[cn], r1[c]))
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
        if sharp_idx is not None:
            bm.edges.ensure_lookup_table()
            sh = []
            for k in range(len(rings) - 1):
                for idx in sharp_idx:
                    e = bm.edges.get((rings[k][idx], rings[k+1][idx]))
                    if e:
                        e.smooth = False
                        sh.append(e)
            if sh:
                bmesh.ops.split_edges(bm, edges=sh)
            return mk(bm, name, mat, bucket, smooth=True, auto_angle=None, split_sharp=False, weighted=False)
        return mk(bm, name, mat, bucket, smooth=True, auto_angle=28.0, split_sharp=True, weighted=False)

    # ------------------------------------------------------------------
    # A) CENTRAL MATTE OBSIDIAN TUBE + AXIS-ALIGNED 12H/6H COOLING VENTS
    #    UV Tile A: u=[0.01..0.99], v=[0.52..0.99] (4000 x 1920 px — ultra-sharp!)
    # ------------------------------------------------------------------
    R_OUT, WALL = 24.0, 1.65
    bays = [(75.0, 104.0), (115.0, 155.0), (165.0, 195.0)]
    xs_set = {61.5, 208.5}
    step_x = (2.5, 5.0, 10.0)[lod]
    cur_x = 61.5
    while cur_x < 208.5:
        xs_set.add(round(cur_x, 3)); cur_x += step_x
    for x0, x1 in bays:
        for xx in (x0 - 1.2, x0, x1, x1 + 1.2):
            xs_set.add(round(xx, 3))
    for rx in (109.5, 160.0):
        for off in (-1.8, -0.9, 0.9, 1.8):
            xs_set.add(round(rx + off, 3))
    xs = sorted(xs_set)

    ths = [tau * j / TUBE_NT for j in range(TUBE_NT)]
    j_top, j_bot = TUBE_NT // 4, 3 * TUBE_NT // 4
    hw_j = max(1, round(TUBE_NT * (10.0 / 360.0)))  # +/-10 deg exact vent window!

    bm_t = bmesh.new()
    v_grid = [[None] * TUBE_NT for _ in range(len(xs))]
    def in_vx(xm): return any(x0 - 1e-4 <= xm <= x1 + 1e-4 for x0, x1 in bays)

    for i, x in enumerate(xs):
        for j, th in enumerate(ths):
            r = R_OUT
            dj_tb = min(abs(j - j_top), abs(j - j_bot))
            if lod < 2 and dj_tb <= hw_j and in_vx(x):
                r -= 0.55
            for rx_rib in (109.5, 160.0):
                dxr = abs(x - rx_rib)
                if dxr < 1.8 and dj_tb <= round(TUBE_NT * 0.097):
                    ang_m = max(0.0, min(1.0, (round(TUBE_NT * 0.097) - dj_tb) / max(1, round(TUBE_NT * 0.028))))
                    rib_m = max(0.0, min(1.0, (1.8 - dxr) / 0.8))
                    r += 0.36 * ang_m * rib_m
            v_grid[i][j] = bm_t.verts.new((x * MM, r * MM * cos(th), r * MM * sin(th)))

    for i in range(len(xs) - 1):
        xm = 0.5 * (xs[i] + xs[i + 1])
        for j in range(TUBE_NT):
            jn = (j + 1) % TUBE_NT
            in_jt = (j_top - hw_j <= j < j_top + hw_j)
            in_jb = (j_bot - hw_j <= j < j_bot + hw_j)
            if lod < 2 and (in_jt or in_jb) and any(x0 < xm < x1 for x0, x1 in bays):
                continue
            f = bm_t.faces.new((v_grid[i][j], v_grid[i][jn], v_grid[i+1][jn], v_grid[i+1][j]))
            near_j = (j_top - hw_j - 1 <= j < j_top + hw_j + 1) or (j_bot - hw_j - 1 <= j < j_bot + hw_j + 1)
            f.material_index = 1 if (near_j and any(x0 - 1.25 < xm < x1 + 1.25 for x0, x1 in bays)) else 0

    bmesh.ops.recalc_face_normals(bm_t, faces=bm_t.faces)
    if lod < 2:
        open_e = [e for e in bm_t.edges if len(e.link_faces) == 1 and 63.0 * MM < 0.5*(e.verts[0].co.x+e.verts[1].co.x) < 207.0 * MM]
        if open_e:
            ret = bmesh.ops.extrude_edge_only(bm_t, edges=open_e)
            for v in [el for el in ret['geom'] if isinstance(el, bmesh.types.BMVert)]:
                rad = sqrt(v.co.y*v.co.y + v.co.z*v.co.z)
                if rad > 1e-6:
                    sc = (rad - WALL * MM) / rad; v.co.y *= sc; v.co.z *= sc
            for f in [el for el in ret['geom'] if isinstance(el, bmesh.types.BMFace)]:
                f.material_index = 1
    ob_tube = mk(bm_t, 'CentralObsidianTube', [M_OBSIDIAN, M_BEVEL_RIM], 'body', smooth=True, auto_angle=35.0)
    assign_cyl_uv_box(ob_tube.data, 61.5, 208.5, 0.01, 0.99, 0.52, 0.99, seam_bottom=True)

    # ------------------------------------------------------------------
    # B) REAR QD MOUNT, WIDE COLLAR BANDS & TAPERED MUZZLE NOSE
    #    UV Tile B (Body): u=[0.01..0.58], v=[0.26..0.50]
    # ------------------------------------------------------------------
    # Rear over-barrel sleeve X=[-7.0..0.0] (r_bore=7.8 mm seals tight on SVD Ø16.2 / SVCh Ø17.7 / M24 Ø26.9;
    # r_outer=16.0..18.2 mm cleanly encloses M24's Ø30.51 mm muzzle boss when recessed -9.2 mm,
    # while X=-7.0 mm gives crisp clearance ahead of SVD's front sight block!)
    ob_rear = lathe('RearMountBody', [
        (-7.0, 7.8),  (-7.0, 15.6), (-6.2, 16.3), (-1.2, 17.4), (0.0, 18.2),
        (0.0, 19.8),  (14.2, 19.8), (14.2, 20.4), (25.8, 20.4), (26.5, 21.0),
        (29.5, 21.2), (43.2, 24.4), (44.5, 24.4), (44.5, 19.5), (0.0, 19.5),
        (0.0, 7.8),   (-7.0, 7.8),
    ], M_GUNMETAL, 'body')
    assign_cyl_uv_box(ob_rear.data, -7.0, 44.5, 0.01, 0.22, 0.26, 0.50)

    ob_rband = lathe('RearWideBand', [
        (43.8, 24.0), (44.8, 25.50), (45.2, 25.50), (45.4, 24.85), (46.8, 24.85), (47.0, 25.50),
        (56.6, 25.50), (56.8, 24.90), (57.7, 24.90), (57.9, 25.50),
        (58.4, 25.50), (58.7, 24.80), (61.2, 24.80), (61.5, 25.50), (61.9, 25.50), (62.6, 24.0),
    ], M_GUNMETAL, 'body')
    assign_cyl_uv_box(ob_rband.data, 43.8, 62.6, 0.23, 0.34, 0.26, 0.50)

    ob_fband = lathe('FrontWideBand', [
        (207.4, 24.0), (208.1, 25.50), (208.5, 25.50), (208.8, 24.80), (211.3, 24.80), (211.6, 25.50),
        (212.1, 25.50), (212.3, 24.90), (213.2, 24.90), (213.4, 25.50),
        (225.0, 25.50), (226.2, 24.0),
    ], M_GUNMETAL, 'body')
    assign_cyl_uv_box(ob_fband.data, 207.4, 226.2, 0.35, 0.45, 0.26, 0.50)

    ob_nose = lathe('NoseAndCrown', [
        (225.5, 24.0), (240.0, 24.0), (241.5, 23.6), (251.2, 21.65),
        (251.5, 21.15), (253.0, 21.15), (253.3, 21.25),
        (256.6, 20.45), (258.2, 19.65), (258.8, 18.95),
        (258.8, 14.90), (256.4, 14.20), (256.4, 12.50),
        (256.0, 11.80), (256.0, 8.20),  (254.2, 7.20),
        (254.2, 4.95),  (252.5, 4.80),  (205.0, 4.80),
    ], M_OBSIDIAN, 'body')
    assign_cyl_uv_box(ob_nose.data, 225.5, 258.8, 0.46, 0.58, 0.26, 0.50)

    # ------------------------------------------------------------------
    # C) ESCUTCHEON FRAMES & OBSIDIAN GUILLOCHE BEDS (PORT & STARBOARD)
    #    UV Tile C (Body): u=[0.60..0.99], v=[0.26..0.50]
    # ------------------------------------------------------------------
    def oct_loop(x0, x1, sh, ch=4.2):
        sx = (20, 12, 6)[lod]; ss = (5, 3, 2)[lod]; sc = (2, 1, 1)[lod]
        corners = [(x0+ch,-sh),(x1-ch,-sh),(x1,-sh+ch),(x1,sh-ch),(x1-ch,sh),(x0+ch,sh),(x0,sh-ch),(x0,-sh+ch)]
        subs = [sx, sc, ss, sc, sx, sc, ss, sc]
        pts = []
        for k in range(8):
            a, b = corners[k], corners[(k+1)%8]
            for i in range(subs[k]):
                u = i / subs[k]
                pts.append((a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u))
        return pts

    for side, v_band in ((-1, (0.385, 0.500)), (+1, (0.260, 0.375))):
        tag = 'Port' if side < 0 else 'Stbd'
        bm_fr = bmesh.new()
        o0 = oct_loop(66.2, 203.8, 13.8, 4.6)
        o1 = oct_loop(67.1, 202.9, 13.1, 4.3)
        i1 = oct_loop(68.2, 201.8, 12.2, 4.0)
        i0 = oct_loop(68.6, 201.4, 11.9, 3.9)
        rings = [
            [bm_fr.verts.new(map_cyl(x, s, 23.92, side)) for x, s in o0],
            [bm_fr.verts.new(map_cyl(x, s, 24.30, side)) for x, s in o1],
            [bm_fr.verts.new(map_cyl(x, s, 24.30, side)) for x, s in i1],
            [bm_fr.verts.new(map_cyl(x, s, 24.06, side)) for x, s in i0],
            [bm_fr.verts.new(map_cyl(x, s, 23.92, side)) for x, s in i0],
        ]
        n = len(rings[0])
        for lv in range(len(rings)):
            r0, r1 = rings[lv], rings[(lv+1)%len(rings)]
            for k in range(n):
                kn = (k+1)%n; bm_fr.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        ob_fr = mk(bm_fr, f'EscutcheonFrame_{tag}', M_BEVEL_RIM, 'body', smooth=True, auto_angle=30.0, split_sharp=True, weighted=False)
        assign_planar_flank_uv(ob_fr.data, 66.0, 204.0, -14.2, 14.2, 0.605, 0.985, v_band[0], v_band[1])

        bm_bed = bmesh.new()
        nx_b, ns_b = (36, 12) if lod == 0 else ((18, 6) if lod == 1 else (10, 4))
        x0b, x1b, shb, chb = 68.5, 201.5, 11.95, 3.9
        v_bed = []
        for ix in range(nx_b + 1):
            xm = x0b + (x1b - x0b) * (ix / nx_b)
            d_end = min(xm - x0b, x1b - xm)
            s_lim = shb if d_end >= chb else (shb - (chb - d_end))
            v_bed.append([bm_bed.verts.new(map_cyl(xm, -s_lim + 2.0*s_lim*(js/ns_b), 24.07, side)) for js in range(ns_b + 1)])
        for ix in range(nx_b):
            for js in range(ns_b):
                bm_bed.faces.new((v_bed[ix][js], v_bed[ix+1][js], v_bed[ix+1][js+1], v_bed[ix][js+1]))
        ob_bed = mk(bm_bed, f'EscutcheonBed_{tag}', M_ENAMEL, 'body', smooth=True, auto_angle=45.0)
        assign_planar_flank_uv(ob_bed.data, 66.0, 204.0, -14.2, 14.2, 0.605, 0.985, v_band[0], v_band[1])

        # Medallion Recessed Setting Well (dark machined titanium)
        def r_pts(rx, rs):
            cs = [(DIAM_X+rx, 0.0), (DIAM_X, rs), (DIAM_X-rx, 0.0), (DIAM_X, -rs)]
            pts = []
            for k in range(4):
                a, b = cs[k], cs[(k+1)%4]
                for i in range(RHOMB_SUB):
                    u = i / RHOMB_SUB; pts.append((a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u))
            return pts
        bm_w = bmesh.new()
        w_rings = [[bm_w.verts.new(map_cyl(x, s, rc, side)) for x, s in r_pts(rx, rs)]
                   for rx, rs, rc in ((13.2,9.6,24.04),(12.6,9.15,24.38),(11.9,8.65,24.38),(11.35,8.25,24.14),(6.0,4.35,24.14),(6.0,4.35,24.04))]
        nw = len(w_rings[0])
        for lv in range(len(w_rings)):
            r0, r1 = w_rings[lv], w_rings[(lv+1)%len(w_rings)]
            for k in range(nw):
                kn = (k+1)%nw; bm_w.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        ob_w = mk(bm_w, f'MedallionWell_{tag}', M_BEVEL_RIM, 'body', smooth=True, auto_angle=25.0, split_sharp=True, weighted=False)
        assign_planar_flank_uv(ob_w.data, 66.0, 204.0, -14.2, 14.2, 0.605, 0.985, v_band[0], v_band[1])

        bm_is = bmesh.new()
        is_rings = [[bm_is.verts.new(map_cyl(x, s, rc, side)) for x, s in r_pts(rx, rs)]
                    for rx, rs, rc in ((7.45,5.42,24.06),(7.30,5.30,24.46),(5.75,4.18,24.54),(5.55,4.02,24.06))]
        ni = len(is_rings[0])
        for lv in range(len(is_rings)):
            r0, r1 = is_rings[lv], is_rings[(lv+1)%len(is_rings)]
            for k in range(ni):
                kn = (k+1)%ni; bm_is.faces.new((r0[k], r0[kn], r1[kn], r1[k]))
        ob_is = mk(bm_is, f'MedallionInnerSeat_{tag}', M_GUNMETAL, 'body', smooth=True, auto_angle=25.0, split_sharp=True, weighted=False)
        assign_planar_flank_uv(ob_is.data, 66.0, 204.0, -14.2, 14.2, 0.605, 0.985, v_band[0], v_band[1])

    # ------------------------------------------------------------------
    # D) BODY MECHANICAL DETAILS (UV Tile D: u=[0.01..0.99], v=[0.01..0.24])
    # ------------------------------------------------------------------
    detail_obs = []
    # Hex Wrench Nut
    bm_hex = bmesh.new()
    r_hex = 19.2 / cos(pi / 6.0)
    hrings = [[bm_hex.verts.new((xm*MM, rm*MM*cos(tau*i/6.0+pi/6.0), rm*MM*sin(tau*i/6.0+pi/6.0))) for i in range(6)]
              for xm, rm in ((1.0, r_hex*0.92), (2.0, r_hex), (12.6, r_hex), (13.6, r_hex*0.92))]
    for k in range(len(hrings)-1):
        for i in range(6): ni=(i+1)%6; bm_hex.faces.new((hrings[k][i], hrings[k][ni], hrings[k+1][ni], hrings[k+1][i]))
    bm_hex.faces.new(list(reversed(hrings[0]))); bm_hex.faces.new(hrings[-1])
    detail_obs.append(mk(bm_hex, 'RearHexNut', M_GUNMETAL, 'body', auto_angle=28.0))

    # 36-Tooth QD Ratchet Collar
    bm_rat = bmesh.new()
    for i in range(RATCHET_N):
        a0 = tau * i / RATCHET_N; a1 = a0 + tau * 0.44 / RATCHET_N
        p = [(14.8,20.1,a0-0.012),(14.8,22.35,a0+0.012),(14.8,22.35,a1-0.012),(14.8,20.1,a1+0.012),
             (24.6,20.1,a0-0.012),(24.6,22.35,a0+0.012),(24.6,22.35,a1-0.012),(24.6,20.1,a1+0.012)]
        vs = [bm_rat.verts.new((x*MM, r*MM*cos(a), r*MM*sin(a))) for x,r,a in p]
        bm_rat.faces.new((vs[0],vs[1],vs[2],vs[3])); bm_rat.faces.new((vs[7],vs[6],vs[5],vs[4]))
        for k in range(4): kn=(k+1)%4; bm_rat.faces.new((vs[k],vs[k+4],vs[kn+4],vs[kn]))
    detail_obs.append(mk(bm_rat, 'QDRatchetTeeth', M_STEEL_PIN, 'body', auto_angle=35.0))

    # Blast-cone ribs + Wide-band grip lugs + Nose flute ribs
    bm_ribs = bmesh.new()
    for i in range(12 if lod < 2 else 6):
        th = tau * i / (12 if lod < 2 else 6) + pi / 12.0
        da = 0.065
        rings = [[bm_ribs.verts.new((xm*MM,(rm-0.5)*MM*cos(th-da),(rm-0.5)*MM*sin(th-da))),
                  bm_ribs.verts.new((xm*MM,rm*MM*cos(th-da*0.55),rm*MM*sin(th-da*0.55))),
                  bm_ribs.verts.new((xm*MM,rm*MM*cos(th+da*0.55),rm*MM*sin(th+da*0.55))),
                  bm_ribs.verts.new((xm*MM,(rm-0.5)*MM*cos(th+da),(rm-0.5)*MM*sin(th+da)))]
                 for xm, rm in ((29.8,21.35),(30.5,22.10),(41.6,24.55),(42.5,24.30))]
        for k in range(len(rings)-1):
            for c in range(4): cn=(c+1)%4; bm_ribs.faces.new((rings[k][c],rings[k][cn],rings[k+1][cn],rings[k+1][c]))
        bm_ribs.faces.new(list(reversed(rings[0]))); bm_ribs.faces.new(rings[-1])
    for bx0, bx1 in ((48.2, 55.6), (214.4, 223.4)):
        for i in range(GRIP_N):
            if lod == 0 and i % 4 == 2: continue
            th = tau * i / GRIP_N; da = 0.044
            p = [(bx0,25.35,th-da),(bx0+0.65,26.02,th-da*0.65),(bx0+0.65,26.02,th+da*0.65),(bx0,25.35,th+da),
                 (bx1,25.35,th-da),(bx1-0.65,26.02,th-da*0.65),(bx1-0.65,26.02,th+da*0.65),(bx1,25.35,th+da)]
            vs = [bm_ribs.verts.new((x*MM,r*MM*cos(a),r*MM*sin(a))) for x,r,a in p]
            bm_ribs.faces.new((vs[0],vs[1],vs[2],vs[3])); bm_ribs.faces.new((vs[7],vs[6],vs[5],vs[4]))
            for k in range(4): kn=(k+1)%4; bm_ribs.faces.new((vs[k],vs[k+4],vs[kn+4],vs[kn]))
    detail_obs.append(mk(bm_ribs, 'TubeRibsAndLugs', M_OBSIDIAN, 'body', auto_angle=35.0))

    # Torx pins & Escutcheon Corner Micro-Bolts (with real recessed Torx dimple on LOD0!)
    if lod < 2:
        bm_pins = bmesh.new()
        for px in (51.9, 218.9):
            for k in range(6):
                th = tau * (k * 4 + 2) / 24.0
                t_dir = Vector((0.0, -sin(th), cos(th)))
                c0 = Vector((px*MM, 25.25*MM*cos(th), 25.25*MM*sin(th)))
                c1 = Vector((px*MM, 25.88*MM*cos(th), 25.88*MM*sin(th)))
                c2 = Vector((px*MM, 25.55*MM*cos(th), 25.55*MM*sin(th)))
                rb, rt, ri = 1.55*MM, 1.38*MM, 0.72*MM
                v0 = [bm_pins.verts.new(c0+Vector((rb*cos(tau*j/PIN_SEGS),0,0))+t_dir*(rb*sin(tau*j/PIN_SEGS))) for j in range(PIN_SEGS)]
                v1 = [bm_pins.verts.new(c1+Vector((rt*cos(tau*j/PIN_SEGS),0,0))+t_dir*(rt*sin(tau*j/PIN_SEGS))) for j in range(PIN_SEGS)]
                v2 = [bm_pins.verts.new(c1+Vector((ri*cos(tau*j/PIN_SEGS),0,0))+t_dir*(ri*sin(tau*j/PIN_SEGS))) for j in range(PIN_SEGS)]
                v3 = [bm_pins.verts.new(c2+Vector((ri*0.8*cos(tau*j/PIN_SEGS),0,0))+t_dir*(ri*0.8*sin(tau*j/PIN_SEGS))) for j in range(PIN_SEGS)]
                for j in range(PIN_SEGS):
                    jn=(j+1)%PIN_SEGS
                    bm_pins.faces.new((v0[j],v0[jn],v1[jn],v1[j]))
                    bm_pins.faces.new((v1[j],v1[jn],v2[jn],v2[j]))
                    bm_pins.faces.new((v2[j],v2[jn],v3[jn],v3[j]))
                bm_pins.faces.new(v3)
        for side in (-1, +1):
            for bx, bs in ((71.2,10.6),(71.2,-10.6),(198.8,10.6),(198.8,-10.6)):
                sb = 10 if lod == 0 else 6
                v0 = [bm_pins.verts.new(map_cyl(bx+0.86*cos(tau*k/sb), bs+0.86*sin(tau*k/sb), 24.06, side)) for k in range(sb)]
                v1 = [bm_pins.verts.new(map_cyl(bx+0.72*cos(tau*k/sb), bs+0.72*sin(tau*k/sb), 24.36, side)) for k in range(sb)]
                for k in range(sb): kn=(k+1)%sb; bm_pins.faces.new((v0[k],v0[kn],v1[kn],v1[k]))
                bm_pins.faces.new(v1)
        # QD Latch Pivot Screw
        sb = 12
        v0 = [bm_pins.verts.new((17.2*MM + 1.55*MM*cos(tau*k/sb), -23.4*MM, 1.55*MM*sin(tau*k/sb))) for k in range(sb)]
        v1 = [bm_pins.verts.new((17.2*MM + 1.38*MM*cos(tau*k/sb), -24.4*MM, 1.38*MM*sin(tau*k/sb))) for k in range(sb)]
        for k in range(sb): kn=(k+1)%sb; bm_pins.faces.new((v0[k],v0[kn],v1[kn],v1[k]))
        bm_pins.faces.new(v1)
        detail_obs.append(mk(bm_pins, 'TorxPinsAndBolts', M_STEEL_PIN, 'body', auto_angle=35.0))

    # Inner Heat-Tinted Baffle Liner & Fins (LOD0/LOD1)
    if lod < 2:
        ob_hl = lathe('InnerHeatLiner', [(66.0,19.6),(66.0,21.85),(204.0,21.85),(204.0,19.6)], M_HEAT_CORE, 'body', segs=48 if lod==0 else 28)
        detail_obs.append(ob_hl)
        if lod == 0:
            bm_f = bmesh.new()
            sf = 40
            for rx in range(74, 198, 7):
                v0 = [bm_f.verts.new((rx*MM, 21.6*MM*cos(tau*i/sf), 21.6*MM*sin(tau*i/sf))) for i in range(sf)]
                v1 = [bm_f.verts.new(((rx+1.0)*MM, 22.42*MM*cos(tau*i/sf), 22.42*MM*sin(tau*i/sf))) for i in range(sf)]
                v2 = [bm_f.verts.new(((rx+2.4)*MM, 22.42*MM*cos(tau*i/sf), 22.42*MM*sin(tau*i/sf))) for i in range(sf)]
                v3 = [bm_f.verts.new(((rx+3.4)*MM, 21.6*MM*cos(tau*i/sf), 21.6*MM*sin(tau*i/sf))) for i in range(sf)]
                for a, b in ((v0,v1),(v1,v2),(v2,v3)):
                    for i in range(sf): ni=(i+1)%sf; bm_f.faces.new((a[i],a[ni],b[ni],b[i]))
            detail_obs.append(mk(bm_f, 'InnerBaffleFins', M_GUNMETAL, 'body', auto_angle=35.0))

    # Nose Flute Ribs + Muzzle Spanner Lugs + Vortex Vanes + Bore Interior
    bm_m = bmesh.new()
    for k in range(6):
        th = tau * k / 6.0 + pi / 6.0; da = 0.16
        p = [(227.5,23.75,th-da),(228.8,24.48,th-da*0.72),(228.8,24.48,th+da*0.72),(227.5,23.75,th+da),
             (239.5,23.75,th-da),(238.2,24.48,th-da*0.72),(238.2,24.48,th+da*0.72),(239.5,23.75,th+da)]
        vs = [bm_m.verts.new((x*MM,r*MM*cos(a),r*MM*sin(a))) for x,r,a in p]
        bm_m.faces.new((vs[0],vs[1],vs[2],vs[3])); bm_m.faces.new((vs[7],vs[6],vs[5],vs[4]))
        for c in range(4): cn=(c+1)%4; bm_m.faces.new((vs[c],vs[c+4],vs[cn+4],vs[cn]))
        # Proud 6-lug spanner crown with crisp chamfered front cap (X=258.2..260.0, 1.20 mm above X=258.8 deck; zero Z-fighting!)
        th2 = tau * k / 6.0; a0, a1 = th2 - 0.23, th2 + 0.23
        rings_lug = [
            [(258.20, 15.10, a0),      (258.20, 18.55, a0),      (258.20, 18.55, a1),      (258.20, 15.10, a1)],
            [(259.65, 15.10, a0+0.015),(259.65, 18.55, a0+0.015),(259.65, 18.55, a1-0.015),(259.65, 15.10, a1-0.015)],
            [(260.00, 15.45, a0+0.045),(260.00, 18.18, a0+0.045),(260.00, 18.18, a1-0.045),(260.00, 15.45, a1-0.045)],
        ]
        vr = [[bm_m.verts.new((xl*MM, rl*MM*cos(ang), rl*MM*sin(ang))) for xl, rl, ang in rpts] for rpts in rings_lug]
        bm_m.faces.new((vr[0][3], vr[0][2], vr[0][1], vr[0][0]))
        bm_m.faces.new((vr[2][0], vr[2][1], vr[2][2], vr[2][3]))
        for lv in range(2):
            for c in range(4):
                cn = (c + 1) % 4
                bm_m.faces.new((vr[lv][c], vr[lv][cn], vr[lv+1][cn], vr[lv+1][c]))
    detail_obs.append(mk(bm_m, 'MuzzleLugsAndFlutes', M_GUNMETAL, 'body', auto_angle=32.0))

    bm_vtx = bmesh.new()
    for k in range(6):
        tv = tau * k / 6.0 + pi / 6.0
        va = [
            bm_vtx.verts.new((255.6*MM,  8.35*MM*cos(tv-0.16),  8.35*MM*sin(tv-0.16))),
            bm_vtx.verts.new((255.6*MM, 11.55*MM*cos(tv+0.08), 11.55*MM*sin(tv+0.08))),
            bm_vtx.verts.new((255.6*MM, 11.55*MM*cos(tv+0.26), 11.55*MM*sin(tv+0.26))),
            bm_vtx.verts.new((255.6*MM,  8.35*MM*cos(tv+0.02),  8.35*MM*sin(tv+0.02))),
            bm_vtx.verts.new((257.8*MM,  8.35*MM*cos(tv-0.06),  8.35*MM*sin(tv-0.06))),
            bm_vtx.verts.new((257.8*MM, 11.55*MM*cos(tv+0.16), 11.55*MM*sin(tv+0.16))),
            bm_vtx.verts.new((257.8*MM, 11.55*MM*cos(tv+0.32), 11.55*MM*sin(tv+0.32))),
            bm_vtx.verts.new((257.8*MM,  8.35*MM*cos(tv+0.08),  8.35*MM*sin(tv+0.08))),
        ]
        bm_vtx.faces.new((va[4],va[5],va[6],va[7])); bm_vtx.faces.new((va[3],va[2],va[1],va[0]))
        for c in range(4): cn=(c+1)%4; bm_vtx.faces.new((va[c],va[cn],va[cn+4],va[c+4]))
    detail_obs.append(mk(bm_vtx, 'MuzzleVortexVanes', M_HEAT_CORE, 'body', auto_angle=32.0))

    ob_bore = lathe('BoreInterior', [
        (254.0,4.90),(254.0,4.78),(242.0,4.78),(238.0,7.6),(236.0,4.78),
        (222.0,4.78),(218.0,7.6),(216.0,4.78),(200.0,4.78),(200.0,0.2)
    ] if lod < 2 else [(254.0,4.90),(254.0,4.78),(235.0,4.78),(235.0,0.2)], M_BORE, 'body', segs=32 if lod==0 else 16)
    detail_obs.append(ob_bore)

    # Pack all body mechanical sub-parts cleanly into Tile D sub-cells (zero overlap!)
    n_det = len(detail_obs)
    du_d = 0.98 / max(1, n_det)
    for idx_d, dob in enumerate(detail_obs):
        smart_uv_into_region(dob, 0.01 + idx_d * du_d, 0.01 + (idx_d + 1) * du_d, 0.01, 0.24, angle_deg=60.0, margin=0.012)

    # ------------------------------------------------------------------
    # E) SLOT 1: JEWELRY RELIEF METALS (2K ATLAS — CLEAN MATERIAL BANDS!)
    #    Band 0 (Gold Relief):     u=[0.01..0.99], v=[0.52..0.99]
    #    Band 1 (Rose Bronze):     u=[0.01..0.99], v=[0.28..0.50]
    #    Band 2 (Platinum-Ti):     u=[0.01..0.99], v=[0.01..0.26]
    # ------------------------------------------------------------------
    gold_obs, bronze_obs, silver_obs = [], [], []

    # Circumferential Rings (Gold, Rose-Bronze, Satin Platinum-Ti)
    gold_obs.append(lathe('QDGoldRing',         [(24.8,20.2),(25.1,21.55),(26.3,21.55),(26.6,20.2)], M_GOLD, 'jewelry'))
    gold_obs.append(lathe('RearGoldRing',       [(58.65,24.75),(59.05,25.78),(60.85,25.78),(61.25,24.75)], M_GOLD, 'jewelry'))
    gold_obs.append(lathe('FrontGoldRing',      [(208.75,24.75),(209.15,25.78),(210.95,25.78),(211.35,24.75)], M_GOLD, 'jewelry'))
    gold_obs.append(lathe('MuzzleGoldHairline', [(255.9,11.65),(258.35,11.75),(258.35,12.40),(255.9,12.55)], M_GOLD, 'jewelry'))
    bronze_obs.append(lathe('RearBronzeLine',   [(56.82,24.85),(56.95,25.60),(57.55,25.60),(57.68,24.85)], M_ROSE_BRONZE, 'jewelry'))
    bronze_obs.append(lathe('FrontBronzeLine',  [(212.32,24.85),(212.45,25.60),(213.05,25.60),(213.18,24.85)], M_ROSE_BRONZE, 'jewelry'))
    silver_obs.append(lathe('RearSilverRing',   [(45.35,24.8),(45.55,25.62),(46.65,25.62),(46.85,24.8)], M_SILVER, 'jewelry'))
    silver_obs.append(lathe('NoseTitaniumRing', [(251.4,21.1),(251.6,21.75),(252.9,21.50),(253.1,21.0)], M_SILVER, 'jewelry'))

    # Spring Detent Pawl (Satin Platinum-Ti)
    bm_pw = bmesh.new()
    bmesh.ops.create_cube(bm_pw, size=1.0, matrix=Matrix.Translation((20.0*MM,-22.2*MM,0.0)) @ Matrix.Diagonal((12.5*MM,3.2*MM,5.2*MM,1.0)))
    bmesh.ops.bevel(bm_pw, geom=list(bm_pw.edges), offset=0.55*MM, segments=2 if lod==0 else 1, affect='EDGES')
    silver_obs.append(mk(bm_pw, 'QDLatchPawl', M_SILVER, 'jewelry', auto_angle=32.0))

    xs_w = [WAVE_X0 + (WAVE_X1 - WAVE_X0) * i / WAVE_STEPS for i in range(WAVE_STEPS + 1)]
    for side in (-1, +1):
        tag = 'Port' if side < 0 else 'Stbd'
        # Primary Gold Knife-Edge Waveform Spine
        pts_pri = [(x, wave_primary(x), wave_hw_primary(x)) for x in xs_w]
        prof_pri = (lambda hw: [(-hw*1.05,24.04),(-hw*0.96,24.26),(-hw*0.72,24.44),(-hw*0.36,24.58),(0.0,24.72),
                                (hw*0.36,24.58),(hw*0.72,24.44),(hw*0.96,24.26),(hw*1.05,24.04)]) if lod == 0 else \
                   (lambda hw: [(-hw,24.04),(-hw*0.82,24.38),(0.0,24.70),(hw*0.82,24.38),(hw,24.04)])
        sh_pri = [1, 2, 4, 6, 7] if lod == 0 else [1, 2, 3]
        gold_obs.append(sweep_rib(f'PrimaryGoldSpine_{tag}', M_GOLD, 'jewelry', pts_pri, prof_pri, side=side, sharp_idx=sh_pri))

        # Counter-Phase Rose-Bronze Interference Filament
        if lod < 2:
            pts_echo = [(x, wave_echo(x), 0.34*(1.0 - 0.35*((WAVE_X1-x)/(WAVE_X1-WAVE_X0)))) for x in xs_w]
            bronze_obs.append(sweep_rib(f'CounterPhaseBronzeWave_{tag}', M_ROSE_BRONZE, 'jewelry', pts_echo,
                                        lambda hw: [(-hw,24.05),(-hw*0.85,24.22),(0.0,24.34),(hw*0.85,24.22),(hw,24.05)],
                                        side=side, sharp_idx=[1,2,3]))

        # Top/Bottom Gold Hairline Bay Border Strips
        if lod < 2:
            for s_sgn in (-1.0, 1.0):
                n_hr = 32 if lod == 0 else 16
                pts_r = [(76.0 + 118.0*k/n_hr, s_sgn*12.65, 0.24) for k in range(n_hr+1)]
                gold_obs.append(sweep_rib(f'BayGoldHair_{"T" if s_sgn>0 else "B"}_{tag}', M_GOLD, 'jewelry', pts_r,
                                          lambda hw: [(-hw,24.22),(-hw*0.65,24.38),(hw*0.65,24.38),(hw,24.22)], side=side))

        # Diamond Nodal Pips (Satin Platinum-Ti)
        if lod < 2:
            bm_pip = bmesh.new()
            for k_r in (1, 2, 3):
                xr = WAVE_X1 - (k_r / 4.15) * (WAVE_X1 - WAVE_X0)
                rxp, rsp = 1.65 - 0.22*k_r, 1.25 - 0.16*k_r
                base = [(xr+rxp,0),(xr,rsp),(xr-rxp,0),(xr,-rsp)]
                vb = [bm_pip.verts.new(map_cyl(x,s,24.12,side)) for x,s in base]
                vm = [bm_pip.verts.new(map_cyl(x,s,24.64,side)) for x,s in base]
                vt = bm_pip.verts.new(map_cyl(xr,0.0,24.92,side))
                for j in range(4):
                    jn=(j+1)%4; bm_pip.faces.new((vb[j],vb[jn],vm[jn],vm[j])); bm_pip.faces.new((vm[j],vm[jn],vt))
            silver_obs.append(mk(bm_pip, f'NodalPips_{tag}', M_SILVER, 'jewelry', smooth=False, auto_angle=None, weighted=False))

        # 3 Graduated Gate Chevrons (Platinum-Ti, Champagne Gold, Rose-Bronze)
        chevrons = [
            (195.8, 1.55, 6.20, 0.36, M_SILVER,      silver_obs, 'ChevronTi',     24.64),
            (189.6, 1.50, 5.45, 0.36, M_GOLD,        gold_obs,   'ChevronGold',   24.70),
            (184.4, 1.05, 3.85, 0.36, M_ROSE_BRONZE, bronze_obs, 'ChevronBronze', 24.54),
        ]
        for cx, hw, hh, sk, mat, lst, nm, r_pk in chevrons:
            if lod == 2 and nm == 'ChevronBronze': continue
            bm_s = bmesh.new()
            ny = 6 if lod == 0 else (3 if lod == 1 else 2)
            svs = [-hh + 2.0*hh*k/ny for k in range(ny+1)]
            layers = ((24.05,1.05,1.0),(24.30,0.96,0.98),(24.52,0.64,0.92),(r_pk,0.14,0.84)) if lod < 2 else \
                     ((24.05,1.05,1.0),(24.45,0.85,0.95),(r_pk,0.18,0.85))
            grid = []
            for rl, sw, sh in layers:
                per = [(cx+sk*sv*sh-hw*sw, sv*sh) for sv in svs] + [(cx+sk*sv*sh+hw*sw, sv*sh) for sv in reversed(svs)]
                grid.append([bm_s.verts.new(map_cyl(px, ps, rl, side)) for px, ps in per])
            np_c = len(grid[0])
            for lv in range(len(grid)-1):
                for k in range(np_c): kn=(k+1)%np_c; bm_s.faces.new((grid[lv][k],grid[lv][kn],grid[lv+1][kn],grid[lv+1][k]))
            bm_s.faces.new(grid[-1]); bm_s.faces.new(list(reversed(grid[0])))
            lst.append(mk(bm_s, f'{nm}_{tag}', mat, 'jewelry', smooth=True, auto_angle=26.0, split_sharp=True, weighted=False))

        # 5-Layer Amethyst Medallion Metal Parts (Double-Step Gold Frame, Spear Wings, 4 Prongs, 4 Cardinal Clips)
        def r_pts2(rx, rs):
            cs = [(DIAM_X+rx,0.0),(DIAM_X,rs),(DIAM_X-rx,0.0),(DIAM_X,-rs)]
            pts = []
            for k in range(4):
                a, b = cs[k], cs[(k+1)%4]
                for i in range(RHOMB_SUB):
                    u = i / RHOMB_SUB; pts.append((a[0]+(b[0]-a[0])*u, a[1]+(b[1]-a[1])*u))
            return pts
        bm_gf = bmesh.new()
        g_spec = ((11.40,8.28,24.08),(11.15,8.10,24.44),(10.55,7.66,24.36),(10.10,7.34,24.78),
                  (9.35,6.80,24.94),(8.55,6.22,24.76),(7.60,5.52,24.42),(7.25,5.26,24.08)) if lod < 2 else \
                 ((11.40,8.28,24.08),(10.20,7.40,24.80),(9.35,6.80,24.94),(7.40,5.38,24.08))
        grings = [[bm_gf.verts.new(map_cyl(x,s,rc,side)) for x,s in r_pts2(rx,rs)] for rx,rs,rc in g_spec]
        ng = len(grings[0])
        for lv in range(len(grings)):
            r0, r1 = grings[lv], grings[(lv+1)%len(grings)]
            for k in range(ng): kn=(k+1)%ng; bm_gf.faces.new((r0[k],r0[kn],r1[kn],r1[k]))
        gold_obs.append(mk(bm_gf, f'MedallionGoldFrame_{tag}', M_GOLD, 'jewelry', smooth=True, auto_angle=25.0, split_sharp=True, weighted=False))

        # Axial Spear-Fin Wings + 4 Claw Prongs
        bm_wp = bmesh.new()
        for x_sgn in (-1.0, 1.0):
            xi, xm, xt = DIAM_X+x_sgn*11.4, DIAM_X+x_sgn*13.6, DIAM_X+x_sgn*16.0
            pb = [(xi,-2.1),(xm,-1.05),(xt,0.0),(xm,1.05),(xi,2.1)]
            pt = [(xi,-0.55),(xm,-0.22),(xt-x_sgn*0.5,0.0),(xm,0.22),(xi,0.55)]
            vb = [bm_wp.verts.new(map_cyl(x,s,24.06,side)) for x,s in pb]
            vm = [bm_wp.verts.new(map_cyl(x,s,24.34,side)) for x,s in pb]
            vt = [bm_wp.verts.new(map_cyl(x,s,24.58,side)) for x,s in pt]
            for k in range(5): kn=(k+1)%5; bm_wp.faces.new((vb[k],vb[kn],vm[kn],vm[k])); bm_wp.faces.new((vm[k],vm[kn],vt[kn],vt[k]))
            bm_wp.faces.new(vt)
        if lod < 2:
            for pxo, pso, pxi, psi in ((6.65,0,4.95,0),(-6.65,0,-4.95,0),(0,4.85,0,3.55),(0,-4.85,0,-3.55)):
                dx, ds = pxi-pxo, psi-pso; ln = sqrt(dx*dx+ds*ds)+1e-9; nx, ns = -ds/ln*0.52, dx/ln*0.52
                po, pi_ = (DIAM_X+pxo, pso), (DIAM_X+pxi, psi)
                lb = [(po[0]-nx,po[1]-ns),(po[0]+nx,po[1]+ns),(pi_[0]+nx*0.65,pi_[1]+ns*0.65),(pi_[0]-nx*0.65,pi_[1]-ns*0.65)]
                lt = [(po[0]-nx*0.6,po[1]-ns*0.6),(po[0]+nx*0.6,po[1]+ns*0.6),(pi_[0]+nx*0.35,pi_[1]+ns*0.35),(pi_[0]-nx*0.35,pi_[1]-ns*0.35)]
                vb = [bm_wp.verts.new(map_cyl(x,s,24.30,side)) for x,s in lb]
                vt = [bm_wp.verts.new(map_cyl(x,s,24.88 if k>=2 else 24.72,side)) for k,(x,s) in enumerate(lt)]
                for k in range(4): kn=(k+1)%4; bm_wp.faces.new((vb[k],vb[kn],vt[kn],vt[k]))
                bm_wp.faces.new(vt)
        gold_obs.append(mk(bm_wp, f'MedallionWingsProngs_{tag}', M_GOLD, 'jewelry', smooth=True, auto_angle=28.0, split_sharp=True, weighted=False))

        # 4 Satin Platinum-Ti Cardinal Clips
        if lod < 2:
            bm_cl = bmesh.new()
            for cx, cs, hx, hs in ((DIAM_X+10.2,0,1.35,0.85),(DIAM_X-10.2,0,1.35,0.85),(DIAM_X,7.4,0.90,1.25),(DIAM_X,-7.4,0.90,1.25)):
                p0 = [(cx-hx,cs-hs),(cx+hx,cs-hs),(cx+hx,cs+hs),(cx-hx,cs+hs)]
                p1 = [(cx-hx*0.65,cs-hs*0.65),(cx+hx*0.65,cs-hs*0.65),(cx+hx*0.65,cs+hs*0.65),(cx-hx*0.65,cs+hs*0.65)]
                v0 = [bm_cl.verts.new(map_cyl(x,s,24.40,side)) for x,s in p0]
                v1 = [bm_cl.verts.new(map_cyl(x,s,24.82,side)) for x,s in p0]
                v2 = [bm_cl.verts.new(map_cyl(x,s,25.02,side)) for x,s in p1]
                for k in range(4): kn=(k+1)%4; bm_cl.faces.new((v0[k],v0[kn],v1[kn],v1[k])); bm_cl.faces.new((v1[k],v1[kn],v2[kn],v2[k]))
                bm_cl.faces.new(v2)
            silver_obs.append(mk(bm_cl, f'MedallionCardinalClips_{tag}', M_SILVER, 'jewelry', smooth=True, auto_angle=28.0, split_sharp=True, weighted=False))

        # Acoustic Frequency Scale Ticks & Medallion Echo Hairlines (LOD0 only — baked into EscutcheonBed 4K normal/color too!)
        if lod == 0:
            bm_sc = bmesh.new()
            def add_bar(x0, x1, s0, s1, rb=24.06, rt=24.16):
                vs = [bm_sc.verts.new(map_cyl(x0,s0,rb,side)),bm_sc.verts.new(map_cyl(x1,s0,rb,side)),
                      bm_sc.verts.new(map_cyl(x1,s1,rb,side)),bm_sc.verts.new(map_cyl(x0,s1,rb,side)),
                      bm_sc.verts.new(map_cyl(x0,s0,rt,side)),bm_sc.verts.new(map_cyl(x1,s0,rt,side)),
                      bm_sc.verts.new(map_cyl(x1,s1,rt,side)),bm_sc.verts.new(map_cyl(x0,s1,rt,side))]
                bm_sc.faces.new((vs[4],vs[5],vs[6],vs[7]))
                for k in range(4): kn=(k+1)%4; bm_sc.faces.new((vs[k],vs[kn],vs[kn+4],vs[k+4]))
            add_bar(101.0, 181.5, -0.14, 0.14, 24.06, 24.15)
            for idx in range(31):
                tx = 104.0 + idx * 2.5
                is_maj = (idx % 5 == 0)
                tl = 1.65 if is_maj else 0.90; tw = 0.16 if is_maj else 0.11
                add_bar(tx-tw, tx+tw, 11.45-tl, 11.45)
                add_bar(tx-tw, tx+tw, -11.45, -11.45+tl)
            for rx_off in (13.6, 15.6):
                for x_sgn in (-1.0, 1.0):
                    pm = (DIAM_X+x_sgn*rx_off, 0.0)
                    pu = (DIAM_X+x_sgn*(rx_off-4.2), 4.6)
                    pd = (DIAM_X+x_sgn*(rx_off-4.2), -4.6)
                    for pa, pb in ((pu, pm), (pm, pd)):
                        if x_sgn > 0 and abs(0.5*(pa[1]+pb[1])) < 1.6: continue
                        dx, ds = pb[0]-pa[0], pb[1]-pa[1]; ln = sqrt(dx*dx+ds*ds)+1e-9
                        nx, ns = -ds/ln*0.16, dx/ln*0.16
                        v = [bm_sc.verts.new(map_cyl(pa[0]-nx,pa[1]-ns,24.06,side)),bm_sc.verts.new(map_cyl(pb[0]-nx,pb[1]-ns,24.06,side)),
                             bm_sc.verts.new(map_cyl(pb[0]+nx,pb[1]+ns,24.06,side)),bm_sc.verts.new(map_cyl(pa[0]+nx,pa[1]+ns,24.06,side)),
                             bm_sc.verts.new(map_cyl(pa[0]-nx,pa[1]-ns,24.18,side)),bm_sc.verts.new(map_cyl(pb[0]-nx,pb[1]-ns,24.18,side)),
                             bm_sc.verts.new(map_cyl(pb[0]+nx,pb[1]+ns,24.18,side)),bm_sc.verts.new(map_cyl(pa[0]+nx,pa[1]+ns,24.18,side))]
                        bm_sc.faces.new((v[4],v[5],v[6],v[7]))
                        for k in range(4): kn=(k+1)%4; bm_sc.faces.new((v[k],v[kn],v[kn+4],v[k+4]))
            bronze_obs.append(mk(bm_sc, f'AcousticScaleTicks_{tag}', M_GOLD_SCALE, 'jewelry', smooth=False, auto_angle=None, weighted=False))

        # ------------------------------------------------------------------
        # F) SLOT 2: 32-FACET BRILLIANT ROYAL-AMETHYST CRYSTAL CORE (FLAT FACETS!)
        # ------------------------------------------------------------------
        bm_c = bmesh.new()
        def super_rhomb(rx, rs, n_pts=16, p_exp=1.18):
            pts = []
            for k in range(n_pts):
                a = tau * k / n_pts; ca, sa = cos(a), sin(a)
                den = (abs(ca)**p_exp + abs(sa)**p_exp)**(1.0/p_exp)
                pts.append((DIAM_X + rx*ca/den, rs*sa/den))
            return pts
        if lod < 2:
            gb = [bm_c.verts.new(map_cyl(x,s,24.08,side)) for x,s in super_rhomb(5.95,4.30,16,1.12)]
            gg = [bm_c.verts.new(map_cyl(x,s,24.52,side)) for x,s in super_rhomb(5.80,4.18,16,1.12)]
            gm = [bm_c.verts.new(map_cyl(x,s,24.94,side)) for x,s in super_rhomb(3.95,2.84, 8,1.18)]
            gt = [bm_c.verts.new(map_cyl(x,s,25.18,side)) for x,s in super_rhomb(2.25,1.62, 8,1.12)]
            for k in range(8):
                kn = (k+1)%8; g0, g1, g2 = gg[2*k], gg[2*k+1], gg[(2*k+2)%16]
                bm_c.faces.new((gb[2*k],gb[2*k+1],g1,g0)); bm_c.faces.new((gb[2*k+1],gb[(2*k+2)%16],g2,g1))
                bm_c.faces.new((g0,g1,gm[k])); bm_c.faces.new((g1,g2,gm[kn])); bm_c.faces.new((g1,gm[kn],gm[k]))
                bm_c.faces.new((gm[k],gm[kn],gt[kn],gt[k]))
            bm_c.faces.new(gt)
        else:
            # LOD2 crisp 8-facet jewel pyramid
            gg = [bm_c.verts.new(map_cyl(x,s,24.48,side)) for x,s in super_rhomb(5.80,4.18,8,1.12)]
            gt = [bm_c.verts.new(map_cyl(x,s,25.12,side)) for x,s in super_rhomb(2.30,1.65,8,1.12)]
            for k in range(8): kn=(k+1)%8; bm_c.faces.new((gg[k],gg[kn],gt[kn],gt[k]))
            bm_c.faces.new(gt)
        ob_gem = mk(bm_c, f'RoyalAmethyst32F_{tag}', M_AMETHYST, 'amethyst', smooth=False, auto_angle=None, weighted=False)
        assign_planar_flank_uv(ob_gem.data, DIAM_X-6.5, DIAM_X+6.5, -5.0, 5.0, 0.05, 0.95, 0.05, 0.95)

    # Pack all Jewelry Metal sub-parts cleanly into 3 non-overlapping horizontal material bands!
    for lst, v0, v1 in ((gold_obs, 0.52, 0.99), (bronze_obs, 0.27, 0.50), (silver_obs, 0.01, 0.25)):
        n_l = len(lst)
        du = 0.98 / max(1, n_l)
        for idx, job in enumerate(lst):
            smart_uv_into_region(job, 0.01 + idx*du, 0.01 + (idx+1)*du, v0, v1, angle_deg=60.0, margin=0.012)

    return buckets

# ==============================================================================
# 4. BUILD LOD0, LOD1, LOD2 & RUN OPTIX 4K/2K BAKING ON LOD0
# ==============================================================================
print('[ZM-762S Model R1] Building LOD0, LOD1, LOD2...', flush=True)
b0 = build_zm762s_lod(0)
b1 = build_zm762s_lod(1)
b2 = build_zm762s_lod(2)

# Hide LOD1 & LOD2 during LOD0 Cycles OptiX baking so they never occlude LOD0!
b1['col'].hide_render = True; b1['col'].hide_viewport = True
b2['col'].hide_render = True; b2['col'].hide_viewport = True

def join_bucket(obs, name, final_mat, col):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    return ob

# Keep separate copies for baking (with source materials preserved!) before joining into final 3-slot export meshes
def bake_atlas_group(obs, prefix, res, bake_ao_with_all=True):
    """Join obs temporarily for clean single-pass Cycles OptiX baking (BaseColor, Metallic, Roughness, AO, Normal)."""
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join()
    target = bpy.context.view_layer.objects.active
    target.name = f'BakeTarget_{prefix}'
    target.data.uv_layers.active = target.data.uv_layers['UV0']

    # Setup Cycles OptiX GPU baking
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = (d.type in ('OPTIX', 'CUDA'))
    scene.cycles.device = 'GPU'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = 'EXTEND'
    scene.render.bake.use_clear = True

    def attach_target_img(img_name, linear=False):
        img = bpy.data.images.new(img_name, width=res, height=res, alpha=False, float_buffer=linear)
        img.colorspace_settings.name = 'Non-Color' if linear else 'sRGB'
        for m in target.data.materials:
            if not m or not m.use_nodes:
                continue
            nt = m.node_tree
            old = nt.nodes.get('_BAKE_OUT')
            if old:
                nt.nodes.remove(old)
            n = nt.nodes.new('ShaderNodeTexImage')
            n.name = '_BAKE_OUT'
            n.image = img
            nt.nodes.active = n
        return img

    def save_img(img, fname, linear=False):
        out_p = RAW_DIR / fname
        img.filepath_raw = str(out_p)
        img.file_format = 'PNG'
        scene.render.image_settings.file_format = 'PNG'
        scene.render.image_settings.color_mode = 'RGB'
        scene.render.image_settings.color_depth = '16' if linear else '8'
        img.save_render(str(out_p)) if not linear else img.save()
        print(f'  [BAKE OK] {fname} ({res}x{res})', flush=True)

    # Helper to bake any Principled BSDF socket cleanly via Emission bypass (100% lighting-free exact albedo/met/rough!)
    def bake_socket_via_emit(socket_name, fname, linear=True, is_color=False):
        saved_links = []
        for m in target.data.materials:
            if not m or not m.use_nodes: continue
            nt = m.node_tree
            out_n = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
            bsdf  = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if not out_n or not bsdf: continue
            orig_surf = out_n.inputs['Surface'].links[0].from_socket if out_n.inputs['Surface'].is_linked else None
            em = nt.nodes.new('ShaderNodeEmission')
            em.name = '_TMP_EMIT'
            inp = bsdf.inputs[socket_name]
            if inp.is_linked:
                nt.links.new(inp.links[0].from_socket, em.inputs['Color'])
            else:
                val = inp.default_value
                if is_color:
                    em.inputs['Color'].default_value = tuple(val)
                else:
                    em.inputs['Color'].default_value = (val, val, val, 1.0)
            nt.links.new(em.outputs['Emission'], out_n.inputs['Surface'])
            saved_links.append((nt, out_n, orig_surf, em))

        img = attach_target_img(f'{prefix}_{socket_name}', linear=linear)
        bpy.ops.object.select_all(action='DESELECT')
        target.select_set(True)
        bpy.context.view_layer.objects.active = target
        bpy.ops.object.bake(type='EMIT')
        out_p = RAW_DIR / fname
        img.filepath_raw = str(out_p)
        img.file_format = 'PNG'
        img.save()
        print(f'  [BAKE OK] {fname} ({res}x{res})', flush=True)

        for nt, out_n, orig_surf, em in saved_links:
            if orig_surf:
                nt.links.new(orig_surf, out_n.inputs['Surface'])
            nt.nodes.remove(em)

    # 1) Base Color (Linear -> sRGB cleanly via view transform Raw? Wait: save() on sRGB image converts linear->sRGB!)
    bake_socket_via_emit('Base Color', f'{prefix}_BaseColor.png', linear=False, is_color=True)
    # 2) Metallic (Linear)
    bake_socket_via_emit('Metallic',   f'{prefix}_Metallic.png',  linear=True,  is_color=False)
    # 3) Roughness (Linear)
    bake_socket_via_emit('Roughness',  f'{prefix}_Roughness.png', linear=True,  is_color=False)

    # 4) Ambient Occlusion (Cycles 32-sample true geometric AO including cross-part occlusion!)
    scene.cycles.samples = 48
    img_ao = attach_target_img(f'{prefix}_AO', linear=True)
    bpy.ops.object.select_all(action='DESELECT'); target.select_set(True); bpy.context.view_layer.objects.active = target
    bpy.ops.object.bake(type='AO')
    img_ao.filepath_raw = str(RAW_DIR / f'{prefix}_AO.png'); img_ao.file_format = 'PNG'; img_ao.save()
    print(f'  [BAKE OK] {prefix}_AO.png ({res}x{res})', flush=True)

    # 5) Tangent-Space Normal (DirectX -Y green channel ready for UE 5.8!)
    scene.cycles.samples = 16
    img_nm = attach_target_img(f'{prefix}_NormalDX', linear=True)
    scene.render.bake.normal_space = 'TANGENT'
    scene.render.bake.normal_r = 'POS_X'
    scene.render.bake.normal_g = 'NEG_Y'  # DirectX!
    scene.render.bake.normal_b = 'POS_Z'
    bpy.ops.object.select_all(action='DESELECT'); target.select_set(True); bpy.context.view_layer.objects.active = target
    bpy.ops.object.bake(type='NORMAL')
    img_nm.filepath_raw = str(RAW_DIR / f'{prefix}_NormalDX.png'); img_nm.file_format = 'PNG'; img_nm.save()
    print(f'  [BAKE OK] {prefix}_NormalDX.png ({res}x{res})', flush=True)

    return target

print('[ZM-762S Model R1] Baking 4K Body & 2K Jewelry OptiX PBR maps...', flush=True)
ob0_body = bake_atlas_group(b0['body'],    'ZM762S_Body',    4096)
ob0_jew  = bake_atlas_group(b0['jewelry'], 'ZM762S_Jewelry', 2048)
ob0_gem  = join_bucket(b0['amethyst'], 'BakeTarget_ZM762S_Gem', MAT_SLOT_GEM, b0['col'])

# Also join LOD1 and LOD2 buckets cleanly
b1['col'].hide_viewport = False
ob1_body = join_bucket(b1['body'],     'L1_Body',    MAT_SLOT_BODY, b1['col'])
ob1_jew  = join_bucket(b1['jewelry'],  'L1_Jewelry', MAT_SLOT_JEW,  b1['col'])
ob1_gem  = join_bucket(b1['amethyst'], 'L1_Gem',     MAT_SLOT_GEM,  b1['col'])

b2['col'].hide_viewport = False
ob2_body = join_bucket(b2['body'],     'L2_Body',    MAT_SLOT_BODY, b2['col'])
ob2_jew  = join_bucket(b2['jewelry'],  'L2_Jewelry', MAT_SLOT_JEW,  b2['col'])
ob2_gem  = join_bucket(b2['amethyst'], 'L2_Gem',     MAT_SLOT_GEM,  b2['col'])

# ==============================================================================
# 5. ASSEMBLE CLEAN 3-SLOT EXPORT MESHES (LOD0 / LOD1 / LOD2) & EXPORT FBXS IN UE CM
# ==============================================================================
def finalize_and_export_lod(ob_b, ob_j, ob_g, lod_idx):
    # Collapse each part to its single final export slot material
    for ob, mat in ((ob_b, MAT_SLOT_BODY), (ob_j, MAT_SLOT_JEW), (ob_g, MAT_SLOT_GEM)):
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        for p in ob.data.polygons:
            p.material_index = 0
    bpy.ops.object.select_all(action='DESELECT')
    for ob in (ob_b, ob_j, ob_g):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = ob_b
    bpy.ops.object.join()
    final_ob = bpy.context.view_layer.objects.active
    final_ob.name = f'SM_ZM762S_LOD{lod_idx}'
    # Guarantee exact slot order: [0] ZM762S_Body, [1] ZM762S_JewelryMetal, [2] ZM762S_AmethystCore
    me = final_ob.data
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    verts = len(me.vertices)
    xs = [v.co.x / MM for v in me.vertices]
    ys = [v.co.y / MM for v in me.vertices]
    zs = [v.co.z / MM for v in me.vertices]

    # Duplicate, triangulate preserving exact Weighted/Split custom normals (ZERO N-gons -> 100% MikkTSpace export!), scale 100x to UE cm!
    exp_ob = final_ob.copy()
    exp_ob.data = final_ob.data.copy()
    bpy.context.scene.collection.objects.link(exp_ob)
    bpy.ops.object.select_all(action='DESELECT')
    exp_ob.select_set(True)
    bpy.context.view_layer.objects.active = exp_ob
    tri_mod = exp_ob.modifiers.new('TriKeepNormals', 'TRIANGULATE')
    tri_mod.quad_method = 'FIXED'
    tri_mod.ngon_method = 'BEAUTY'
    tri_mod.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri_mod.name)
    # Scene unit_settings.scale_length = 1.0 (meters): FBX exporter natively converts 1.0 m -> 100.0 UE cm!
    # So keep exp_ob in exact meters (X=[-0.008, +0.260] m) -> imports in UE 5.8 as exact [-0.80, +26.00] cm!
    tris = len(exp_ob.data.polygons)
    verts = len(exp_ob.data.vertices)

    fbx_path = FBX_DIR / f'SM_ZM762S_LOD{lod_idx}.fbx'
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={'MESH'},
        global_scale=1.0,
        apply_scale_options='FBX_SCALE_NONE',
        axis_forward='-Y',
        axis_up='Z',
        mesh_smooth_type='FACE',
        use_tspace=True,
        use_mesh_modifiers=False,
        bake_anim=False,
        add_leaf_bones=False,
    )
    bpy.data.objects.remove(exp_ob, do_unlink=True)
    print(f'  [FBX OK] {fbx_path.name} verts={verts} tris={tris} X=[{min(xs):.2f},{max(xs):.2f}]mm ØY={max(ys)-min(ys):.2f}mm slots={[m.name for m in me.materials]}', flush=True)
    return {
        'lod': lod_idx,
        'fbx': str(fbx_path),
        'verts': verts,
        'tris': tris,
        'bounds_mm': {'x': [round(min(xs), 3), round(max(xs), 3)],
                      'y': [round(min(ys), 3), round(max(ys), 3)],
                      'z': [round(min(zs), 3), round(max(zs), 3)]},
        'slots': [m.name for m in me.materials],
    }

lod_stats = [
    finalize_and_export_lod(ob0_body, ob0_jew, ob0_gem, 0),
    finalize_and_export_lod(ob1_body, ob1_jew, ob1_gem, 1),
    finalize_and_export_lod(ob2_body, ob2_jew, ob2_gem, 2),
]

# Save editable master .blend on F drive
master_blend = OUT_ROOT / 'ZM762S_Model_R1_Master.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

manifest = {
    'asset': 'SM_ZM762S',
    'part_id': 'sniper_zhiming',
    'package': '/Game/Weapons/SniperZhiming_20261223',
    'hosts': ['ue_m24', 'ue_svd', 'ue_svch'],
    'sockets_cm': {
        'MountFace': [0.0, 0.0, 0.0],
        'Muzzle':    [26.0, 0.0, 0.0],
        'AimGuide':  [36.0, 0.0, 0.0],
    },
    'lods': lod_stats,
    'master_blend': str(master_blend),
}
(OUT_ROOT / 'ZM762S_R1_manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding='utf-8')
print(f'ZM762S_MODEL_R1_BUILD_AND_BAKE_DONE elapsed={time.time() - t0:.1f}s', flush=True)
