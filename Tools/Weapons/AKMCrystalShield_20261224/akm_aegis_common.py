r"""AKM 魔晶护盾系统 R7 (AEGIS-74MC) — 公共精密 CAD 几何库 & 写实军工 + 皇家蓝魔晶 PBR 材质模块。

坐标系严格对齐 UE 5.8 AKM WPN_root 毫米（内部函数一律传 UE mm，写入 Blender 自动转为米并取 y_bl = -y_ue）：
  - UE +X = 枪身左侧 (Port / 1P 主视角面)，UE -X = 枪身右侧 (Starboard / 抛壳窗 / 3点位右轨)
  - UE +Y = 枪口方向 (Forward)，UE -Y = 枪托方向 (Rear)
  - UE +Z = 上方 (Top)
  - 中心对称轴：X_C = +0.80 mm（与原厂 AKM 钢机匣、4 条 1913 导轨与全套挂件完全共轴）

硬工程基准（0.00 mm 锁死现役 Direct R3 战术件与全 5 款前握把）：
  - 顶后机匣盖 1913 轨  : X_C = +0.80, Y = -62..+160,  Z_crest = 97.60 mm (21 slots)
  - 顶前导气管 1913 轨  : X_C = +0.80, Y = +252..+484, Z_crest = 98.60 mm (22 slots)
  - 底部全长 1913 轨    : X_C = +0.80, Y = +222..+478, Z_crest =  7.60 mm (25 slots -> 5前握把 + Station 2_1)
  - 右侧 3 点位 1913 轨 : X_crest = -30.90, Z_ctr = 41.00, Y = +365..+478 mm (11 slots -> Station 2_2)
"""
import math
from math import cos, sin, pi, tau, radians
from pathlib import Path
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler

MM = 0.001

# ==============================================================================
# 1. EXACT UE 5.8 AKM BLACK FALCON / DIRECT R3 ENGINEERING DATUMS (UE mm)
# ==============================================================================
X_C                 =  0.80    # Exact AKM weapon centerline in UE mm
COVER_RAIL_CREST_Z  = 97.60    # Rear dust-cover 1913 rail crest Z
FORE_RAIL_CREST_Z   = 98.60    # Forward handguard 1913 rail crest Z
LOWER_RAIL_CREST_Z  =  7.60    # Lower 1913 rail crest Z (LowerRailFaceZ = 0.76 cm)
RIGHT_RAIL_CREST_X  = -30.90   # Right 3-o'clock 1913 rail crest X (RightRailFaceX = -3.09 cm)
RIGHT_RAIL_CTR_Z    = 41.00    # Right 3-o'clock 1913 rail center Z (RightRailCenterZ = 4.10 cm)
RIGHT_RAIL_Y0       = 365.00
RIGHT_RAIL_Y1       = 478.00


def ue_pt(x_ue, y_ue, z_ue):
    """Convert UE WPN_root mm -> Blender world meters (x_bl = +x_ue, y_bl = -y_ue, z_bl = +z_ue)."""
    return Vector((x_ue * MM, -y_ue * MM, z_ue * MM))


def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


# ==============================================================================
# 2. 2D CNC CURVE & FILLET MATH (mm)
# ==============================================================================
def dedup_loop(pts, eps=0.04):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def rounded_loop_2d(pts, radii, segs=8):
    """Per-vertex circular arc fillet simulating cylindrical CNC end-mill radii."""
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
        dot = max(-0.9995, min(0.9995, u1.dot(u2)))
        ang = math.acos(dot)
        if abs(ang - pi) < 1e-3 or ang < 1e-3:
            out.append((p_curr.x, p_curr.y))
            continue
        tan_half = math.tan(ang * 0.5)
        d = min(r / tan_half, l1 * 0.46, l2 * 0.46)
        r_eff = d * tan_half
        t1 = p_curr + u1 * d
        t2 = p_curr + u2 * d
        bis = u1 + u2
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
    return dedup_loop(out, 0.03)


# ==============================================================================
# 3. PHOTOREALISTIC MILITARY CNC METAL & FACETED SAPPHIRE CRYSTAL SHADERS
# ==============================================================================
def make_military_metal_mat(
    name,
    base_rgb,
    metallic=0.86,
    rough_base=0.40,
    rough_spread=0.09,
    spec_lvl=0.50,
    grain_scale=950.0,
    grain_bump=0.022,
    mottle_scale=20.0,
    ao_dist=0.014,
    ao_dark=0.22,
    aniso=0.22,
    coat=0.0,
    coat_rough=0.25,
):
    """Physically-calibrated realistic military Cerakote / Hard-Anodize / Titanium / Phosphate Steel.
    Zero cartoon white Pointiness outlines! Multi-octave roughness breakup + dark crevice AO.
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = metallic
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = spec_lvl
    if 'Anisotropic' in bsdf.inputs:
        bsdf.inputs['Anisotropic'].default_value = aniso
    if coat > 0.0 and 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = coat
        bsdf.inputs['Coat Roughness'].default_value = coat_rough

    tc = nt.nodes.new('ShaderNodeTexCoord')

    n_broad = nt.nodes.new('ShaderNodeTexNoise')
    n_broad.inputs['Scale'].default_value = mottle_scale
    n_broad.inputs['Detail'].default_value = 6.0
    n_broad.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], n_broad.inputs['Vector'])

    n_med = nt.nodes.new('ShaderNodeTexNoise')
    n_med.inputs['Scale'].default_value = mottle_scale * 7.0
    n_med.inputs['Detail'].default_value = 8.0
    n_med.inputs['Roughness'].default_value = 0.68
    nt.links.new(tc.outputs['Object'], n_med.inputs['Vector'])

    n_fine = nt.nodes.new('ShaderNodeTexNoise')
    n_fine.inputs['Scale'].default_value = grain_scale
    n_fine.inputs['Detail'].default_value = 10.0
    n_fine.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n_fine.inputs['Vector'])

    # Subtle anisotropic machining brush along barrel Y
    map_br = nt.nodes.new('ShaderNodeMapping')
    map_br.inputs['Scale'].default_value = (14.0, 1.2, 14.0)
    nt.links.new(tc.outputs['Object'], map_br.inputs['Vector'])
    n_brush = nt.nodes.new('ShaderNodeTexNoise')
    n_brush.inputs['Scale'].default_value = 120.0
    n_brush.inputs['Detail'].default_value = 6.0
    nt.links.new(map_br.outputs['Vector'], n_brush.inputs['Vector'])

    # Base color breakup + dark AO crevice trapping
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 16
    ao.inputs['Distance'].default_value = ao_dist
    ao.inputs['Color'].default_value = (*base_rgb, 1.0)

    c_dark = tuple(v * ao_dark for v in base_rgb)
    c_hi   = tuple(min(1.0, v * 1.16) for v in base_rgb)

    mix_var = nt.nodes.new('ShaderNodeMix')
    mix_var.data_type = 'RGBA'
    mix_var.inputs['A'].default_value = (*base_rgb, 1.0)
    mix_var.inputs['B'].default_value = (*c_hi, 1.0)
    mr_v = nt.nodes.new('ShaderNodeMapRange')
    mr_v.inputs['From Min'].default_value = 0.32
    mr_v.inputs['From Max'].default_value = 0.72
    mr_v.inputs['To Min'].default_value = 0.0
    mr_v.inputs['To Max'].default_value = 0.42
    nt.links.new(n_broad.outputs['Fac'], mr_v.inputs['Value'])
    nt.links.new(mr_v.outputs['Result'], mix_var.inputs['Factor'])

    mix_ao = nt.nodes.new('ShaderNodeMix')
    mix_ao.data_type = 'RGBA'
    mix_ao.inputs['A'].default_value = (*c_dark, 1.0)
    nt.links.new(mix_var.outputs['Result'], mix_ao.inputs['B'])
    pow_ao = nt.nodes.new('ShaderNodeMath')
    pow_ao.operation = 'POWER'
    pow_ao.inputs[1].default_value = 1.65
    nt.links.new(ao.outputs['AO'], pow_ao.inputs[0])
    nt.links.new(pow_ao.outputs['Value'], mix_ao.inputs['Factor'])
    nt.links.new(mix_ao.outputs['Result'], bsdf.inputs['Base Color'])

    # Multi-scale roughness modulation (handling sheen + bead-blast)
    mix_r = nt.nodes.new('ShaderNodeMath')
    mix_r.operation = 'MULTIPLY_ADD'
    mix_r.inputs[1].default_value = 0.55
    nt.links.new(n_broad.outputs['Fac'], mix_r.inputs[0])
    nt.links.new(n_med.outputs['Fac'], mix_r.inputs[2])

    mr_r = nt.nodes.new('ShaderNodeMapRange')
    mr_r.inputs['From Min'].default_value = 0.35
    mr_r.inputs['From Max'].default_value = 1.15
    mr_r.inputs['To Min'].default_value = max(0.14, rough_base - rough_spread)
    mr_r.inputs['To Max'].default_value = min(0.82, rough_base + rough_spread)
    nt.links.new(mix_r.outputs['Value'], mr_r.inputs['Value'])
    nt.links.new(mr_r.outputs['Result'], bsdf.inputs['Roughness'])

    # Subtle micro-grain + brush bump
    mix_b = nt.nodes.new('ShaderNodeMix')
    mix_b.data_type = 'FLOAT'
    mix_b.inputs['Factor'].default_value = 0.35
    nt.links.new(n_fine.outputs['Fac'], mix_b.inputs['A'])
    nt.links.new(n_brush.outputs['Fac'], mix_b.inputs['B'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = grain_bump
    bump.inputs['Distance'].default_value = 0.0005
    nt.links.new(mix_b.outputs['Result'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_magic_crystal_mat(name, danger_red=False):
    """Physical faceted royal-sapphire (or critical crimson) magic crystal shader.
    Replaces flat marble wallpaper with deep crystalline gem refraction, crisp planar specular
    glints, internal Fresnel depth, and subtle crystalline cleavage glow!
    """
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 0.06
    bsdf.inputs['Roughness'].default_value = 0.07
    if 'IOR' in bsdf.inputs:
        bsdf.inputs['IOR'].default_value = 1.77  # Real corundum sapphire IOR!
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.88
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
        bsdf.inputs['Coat Roughness'].default_value = 0.03
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.28

    tc = nt.nodes.new('ShaderNodeTexCoord')
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.42

    # Crisp angular crystalline internal cleavage (Voronoi Distance to Edge!)
    vor = nt.nodes.new('ShaderNodeTexVoronoi')
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 185.0
    vor.inputs['Randomness'].default_value = 0.76
    nt.links.new(tc.outputs['Object'], vor.inputs['Vector'])

    vor2 = nt.nodes.new('ShaderNodeTexVoronoi')
    vor2.feature = 'F1'
    vor2.inputs['Scale'].default_value = 65.0
    nt.links.new(tc.outputs['Object'], vor2.inputs['Vector'])

    # Deep saturated royal sapphire vs deep ruby-crimson (zero pale pastel washout under AgX!)
    if not danger_red:
        col_deep = (0.002, 0.012, 0.14, 1.0)
        col_mid  = (0.010, 0.085, 0.58, 1.0)
        col_vein = (0.08,  0.48,  1.00, 1.0)
        em_core  = (0.006, 0.09,  0.65, 1.0)
        em_vein  = (0.12,  0.62,  1.00, 1.0)
        em_str   = 1.65
    else:
        col_deep = (0.14,  0.002, 0.006, 1.0)
        col_mid  = (0.58,  0.008, 0.018, 1.0)
        col_vein = (1.00,  0.14,  0.06,  1.0)
        em_core  = (0.68,  0.008, 0.016, 1.0)
        em_vein  = (1.00,  0.18,  0.06,  1.0)
        em_str   = 2.10

    # Base color: deep core + facet variation + Fresnel rim
    mix_bc = nt.nodes.new('ShaderNodeMix')
    mix_bc.data_type = 'RGBA'
    mix_bc.inputs['A'].default_value = col_deep
    mix_bc.inputs['B'].default_value = col_mid
    nt.links.new(lw.outputs['Facing'], mix_bc.inputs['Factor'])

    # Sharp internal crystalline fracture vein mask (delicate hairline sapphire/ruby cleavage!)
    cr_v = nt.nodes.new('ShaderNodeMapRange')
    cr_v.inputs['From Min'].default_value = 0.0
    cr_v.inputs['From Max'].default_value = 0.032
    cr_v.inputs['To Min'].default_value = 0.68
    cr_v.inputs['To Max'].default_value = 0.0
    nt.links.new(vor.outputs['Distance'], cr_v.inputs['Value'])

    mix_bc2 = nt.nodes.new('ShaderNodeMix')
    mix_bc2.data_type = 'RGBA'
    mix_bc2.inputs['B'].default_value = col_vein
    nt.links.new(mix_bc.outputs['Result'], mix_bc2.inputs['A'])
    nt.links.new(cr_v.outputs['Result'], mix_bc2.inputs['Factor'])
    nt.links.new(mix_bc2.outputs['Result'], bsdf.inputs['Base Color'])

    # Luminous internal emission: quiet dark core + glowing internal facet veins + Fresnel edge glow
    mix_em = nt.nodes.new('ShaderNodeMix')
    mix_em.data_type = 'RGBA'
    mix_em.inputs['A'].default_value = em_core
    mix_em.inputs['B'].default_value = em_vein
    nt.links.new(cr_v.outputs['Result'], mix_em.inputs['Factor'])

    em_mod = nt.nodes.new('ShaderNodeMath')
    em_mod.operation = 'MULTIPLY_ADD'
    em_mod.inputs[1].default_value = 0.65
    nt.links.new(vor2.outputs['Distance'], em_mod.inputs[0])
    nt.links.new(lw.outputs['Fresnel'], em_mod.inputs[2])

    em_scale = nt.nodes.new('ShaderNodeMath')
    em_scale.operation = 'MULTIPLY'
    em_scale.inputs[1].default_value = em_str
    nt.links.new(em_mod.outputs['Value'], em_scale.inputs[0])

    if 'Emission Color' in bsdf.inputs:
        nt.links.new(mix_em.outputs['Result'], bsdf.inputs['Emission Color'])
        nt.links.new(em_scale.outputs['Value'], bsdf.inputs['Emission Strength'])

    # Micro crystalline cleavage normal perturbation
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.14
    bump.inputs['Distance'].default_value = 0.0006
    nt.links.new(vor.outputs['Distance'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_laser_decal_mat(name, png_path):
    """Crisp translucent matte-silver laser-etched ordnance marking material."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 0.35
    bsdf.inputs['Roughness'].default_value = 0.42
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(png_path), check_existing=True)
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    return m


def make_dielectric_g10_mat(name, base_rgb=(0.011, 0.011, 0.012)):
    """True M=0.0 dielectric dark-matte glass-filled G10 / PA66 tactical grip panel (exact ESR-24M spec!)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 0.0
    bsdf.inputs['Roughness'].default_value = 0.74
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.28
    tc = nt.nodes.new('ShaderNodeTexCoord')
    n_g = nt.nodes.new('ShaderNodeTexNoise')
    n_g.inputs['Scale'].default_value = 2200.0
    n_g.inputs['Detail'].default_value = 12.0
    n_g.inputs['Roughness'].default_value = 0.80
    nt.links.new(tc.outputs['Object'], n_g.inputs['Vector'])
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 16; ao.inputs['Distance'].default_value = 0.014
    ao.inputs['Color'].default_value = (*base_rgb, 1.0)
    mix_ao = nt.nodes.new('ShaderNodeMix'); mix_ao.data_type = 'RGBA'
    mix_ao.inputs['A'].default_value = tuple(v * 0.18 for v in base_rgb) + (1.0,)
    mix_ao.inputs['B'].default_value = (*base_rgb, 1.0)
    nt.links.new(ao.outputs['AO'], mix_ao.inputs['Factor'])
    nt.links.new(mix_ao.outputs['Result'], bsdf.inputs['Base Color'])
    bump = nt.nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.068
    bump.inputs['Distance'].default_value = 0.00045
    nt.links.new(n_g.outputs['Fac'], bump.inputs['Height'])
    nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def create_material_library():
    """ESR-24M Calibrated Photorealistic Military Firearm Material Palette + Faceted Sapphire/Crimson Crystal.
    Warm-neutral Cerakote H-146 / Tungsten H-237 / Black Nitride / M=0 Dark Matte G10 / Black-Oxide Torx!
    ZERO loud plastic blue stripes — ONLY the recessed faceted magic crystals carry hero gemstone color!
    """
    return {
        # Primary Chassis & Preserved Forend Lower Cheek: Deep Warm-Neutral Mil-Spec Graphite Cerakote (H-146)
        'GRAPHITE_CHASSIS': make_military_metal_mat(
            'M_Aegis_GraphiteCerakote', (0.017, 0.018, 0.019),
            metallic=0.82, rough_base=0.44, rough_spread=0.11,
            grain_scale=1250.0, grain_bump=0.036, aniso=0.18, ao_dark=0.12,
        ),
        # Upper Arched Cowl, Trunnion Shoulder, Nameplate Boss, Clamps: Warm Tactical Tungsten Cerakote (H-237)
        'TITANIUM_CLAMP': make_military_metal_mat(
            'M_Aegis_WarmTungsten', (0.048, 0.050, 0.052),
            metallic=0.85, rough_base=0.36, rough_spread=0.09,
            grain_scale=1100.0, grain_bump=0.026, aniso=0.28, coat=0.04, ao_dark=0.14,
        ),
        # MIL-STD-1913 Rails, Recessed Frames & Magwell Funnel: Deep Black Nitride Tool Steel
        'RAIL_ANODIZE': make_military_metal_mat(
            'M_Aegis_BlackNitride', (0.009, 0.010, 0.011),
            metallic=0.90, rough_base=0.33, rough_spread=0.07,
            grain_scale=1350.0, grain_bump=0.020, aniso=0.30, ao_dark=0.10,
        ),
        # Inner Barrel Liner & Milled Pocket Floors: Deep Matte Manganese Phosphate Steel
        'LINER_PHOSPHATE': make_military_metal_mat(
            'M_Aegis_PhosphateSteel', (0.008, 0.009, 0.010),
            metallic=0.86, rough_base=0.60, rough_spread=0.08,
            grain_scale=1500.0, grain_bump=0.038, aniso=0.10, ao_dark=0.10,
        ),
        # True Dielectric Dark-Matte G10 / Polymer 18-Rib Tactical Side Grip Insert (M=0.0, R=0.74!)
        'G10_MATTE': make_dielectric_g10_mat('M_Aegis_DielectricG10', (0.010, 0.010, 0.011)),
        # Dark Gunmetal-Nitride Shear Key / Precision Hardware Trim (ZERO blue plastic look!)
        'COBALT_KEY': make_military_metal_mat(
            'M_Aegis_DarkPVDSteel', (0.016, 0.018, 0.022),
            metallic=0.92, rough_base=0.26, rough_spread=0.05,
            grain_scale=1150.0, grain_bump=0.016, aniso=0.34, coat=0.08, ao_dark=0.14,
        ),
        # Countersunk Torx T20/T25 SHCS & Axis Pins: Black-Oxide / Dark Satin 17-4PH Stainless (ESR-24M calibrated!)
        'TORX_STEEL': make_military_metal_mat(
            'M_Aegis_BlackOxideTorx', (0.095, 0.098, 0.102),
            metallic=0.94, rough_base=0.28, rough_spread=0.06,
            grain_scale=1200.0, grain_bump=0.014, aniso=0.36,
        ),
        # Dark recessed Torx star interior
        'TORX_DARK': make_military_metal_mat(
            'M_Aegis_TorxDark', (0.010, 0.011, 0.012),
            metallic=0.82, rough_base=0.62, rough_spread=0.05,
            grain_scale=1000.0, grain_bump=0.015,
        ),
        # Hero Dynamic Crystal Slot (Deep Royal Sapphire <-> Deep Crimson Ruby)
        'BF_CRYSTAL': make_magic_crystal_mat('BF_Crystal', danger_red=False),
        'BF_CRYSTAL_RED': make_magic_crystal_mat('BF_Crystal_DangerRed', danger_red=True),
        # Host rifle context materials
        'HOST_STEEL': make_military_metal_mat(
            'M_Host_AKMSteel', (0.020, 0.021, 0.022),
            metallic=0.90, rough_base=0.40, rough_spread=0.10,
            grain_scale=850.0, grain_bump=0.026, aniso=0.24,
        ),
        'HOST_BOLT': make_military_metal_mat(
            'M_Host_AKMBolt', (0.14, 0.145, 0.15),
            metallic=0.94, rough_base=0.28, rough_spread=0.08,
            grain_scale=800.0, grain_bump=0.015, aniso=0.40,
        ),
        'HOST_POLY': make_dielectric_g10_mat('M_Host_Polymer', (0.020, 0.021, 0.022)),
        'HOST_ACCESSORY': make_military_metal_mat(
            'M_Host_TacticalGear', (0.036, 0.038, 0.040),
            metallic=0.76, rough_base=0.44, rough_spread=0.08,
            grain_scale=950.0, grain_bump=0.022,
        ),
        'HOST_ACC_ACCENT': make_military_metal_mat(
            'M_Host_TacticalAccent', (0.14, 0.125, 0.095),
            metallic=0.82, rough_base=0.38, rough_spread=0.06,
            grain_scale=900.0, grain_bump=0.018,
        ),
    }


# ==============================================================================
# 4. PRECISION CAD PRIMITIVE BUILDERS (ALL INPUTS IN UE WPN_root mm!)
# ==============================================================================
def _apply_sharp_weighted_normals(ob, sharp_deg=32.0):
    """Mark structural dihedral edges sharp (> sharp_deg) and apply face-area WeightedNormal.
    Guarantees 100% razor-flat CNC planes with ZERO diagonal boolean shading smears!
    """
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    thresh = radians(sharp_deg)
    for e in bm.edges:
        if len(e.link_faces) == 2:
            ang = e.calc_face_angle(0.0)
            e.smooth = (ang < thresh)
        else:
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    wn = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    wn.mode = 'FACE_AREA'
    wn.keep_sharp = True
    wn.weight = 85
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=wn.name)
    me.update()


def finalize_mesh_obj(name, bm, mat, coll, smooth=True, bevel_mm=0.0, bevel_segs=2, angle_deg=30.0, sharp_deg=32.0):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        me.materials.append(mat)
    if bevel_mm > 1e-4:
        bmod = ob.modifiers.new('Bevel', 'BEVEL')
        bmod.width = bevel_mm * MM
        bmod.segments = bevel_segs
        bmod.limit_method = 'ANGLE'
        bmod.angle_limit = radians(angle_deg)
        bmod.harden_normals = False
        bmod.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    if smooth:
        _apply_sharp_weighted_normals(ob, sharp_deg=sharp_deg)
    else:
        me.polygons.foreach_set('use_smooth', [False] * len(me.polygons))
        me.update()
    return ob


def apply_bool(target, cutter, op='DIFFERENCE', remove_cutter=True, sharp_deg=32.0):
    mod = target.modifiers.new('Bool', 'BOOLEAN')
    mod.operation = op
    mod.solver = 'EXACT'
    mod.object = cutter
    bpy.context.view_layer.objects.active = target
    bpy.ops.object.modifier_apply(modifier=mod.name)
    if remove_cutter:
        me = cutter.data
        bpy.data.objects.remove(cutter, do_unlink=True)
        if me and me.users == 0:
            bpy.data.meshes.remove(me)
    if target.data and len(target.data.polygons) > 0 and target.data.polygons[0].use_smooth:
        _apply_sharp_weighted_normals(target, sharp_deg=sharp_deg)
    return target


def add_box_ue(name, x0, x1, y0, y1, z0, z1, mat, coll, bevel_mm=0.0, segs=2):
    """Create an axis-aligned solid box from UE mm bounds [x0..x1, y0..y1, z0..z1]."""
    bm = bmesh.new()
    sx, sy, sz = abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM
    cx, cy, cz = 0.5 * (x0 + x1) * MM, -0.5 * (y0 + y1) * MM, 0.5 * (z0 + z1) * MM
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs)


def add_extrude_xz_ue(name, pts_xz, y0, y1, mat, coll, bevel_mm=0.0, segs=2, angle_deg=30.0):
    """Extrude a 2D (x_ue, z_ue) polygon along UE Y from y0 to y1."""
    pts_xz = dedup_loop(pts_xz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new(ue_pt(x, y0, z)) for x, z in pts_xz]
    v1 = [bm.verts.new(ue_pt(x, y1, z)) for x, z in pts_xz]
    n = len(pts_xz)
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg)


def add_loft_xz_ue(name, sections, mat, coll, bevel_mm=0.0, segs=2, angle_deg=30.0, sharp_deg=32.0):
    """Loft a watertight solid across stations [(y_ue, [(x_ue, z_ue), ...]), ...] with equal point count."""
    bm = bmesh.new()
    rings = [[bm.verts.new(ue_pt(x, y, z)) for x, z in pts] for y, pts in sections]
    n = len(rings[0])
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg, sharp_deg=sharp_deg)


def add_extrude_yz_ue(name, pts_yz, x0, x1, mat, coll, bevel_mm=0.0, segs=2, angle_deg=30.0):
    """Extrude a 2D (y_ue, z_ue) polygon along UE X from x0 to x1."""
    pts_yz = dedup_loop(pts_yz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new(ue_pt(x0, y, z)) for y, z in pts_yz]
    v1 = [bm.verts.new(ue_pt(x1, y, z)) for y, z in pts_yz]
    n = len(pts_yz)
    bm.faces.new(v0)
    bm.faces.new(list(reversed(v1)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v1[i], v1[j], v0[j]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg)


def add_cyl_ue(name, center_ue, radius_mm, length_mm, mat, coll, segs=28, axis='X', bevel_mm=0.0):
    bm = bmesh.new()
    p = ue_pt(*center_ue)
    M = Matrix.Translation(p)
    if axis == 'X':
        M = M @ Matrix.Rotation(pi * 0.5, 4, 'Y')
    elif axis == 'Y':
        M = M @ Matrix.Rotation(pi * 0.5, 4, 'X')
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius_mm * MM, radius2=radius_mm * MM, depth=length_mm * MM, matrix=M)
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=2, angle_deg=35.0)


def add_torx_bolt_x_ue(name, x_surface_ue, sign_x, y_ue, z_ue, r_head_mm, mat_bolt, mat_dark, coll,
                       target_ob=None, cb_depth_mm=1.35, proud_mm=-0.10):
    """Mill optional cylindrical counterbore in target_ob + seat a genuine 3D 6-lobe Torx SHCS bolt."""
    if target_ob is not None:
        x_in  = x_surface_ue - sign_x * cb_depth_mm
        x_out = x_surface_ue + sign_x * 2.4
        cb = add_cyl_ue(f'_cb_{name}', (0.5 * (x_in + x_out), y_ue, z_ue), r_head_mm + 0.50,
                        abs(x_out - x_in), None, coll, segs=24, axis='X')
        apply_bool(target_ob, cb, op='DIFFERENCE')

    # Turned stainless bolt head + chamfered collar
    x_head_out = x_surface_ue + sign_x * proud_mm
    x_head_in  = x_surface_ue - sign_x * (cb_depth_mm + 0.8)
    # Lathe in Blender coords along X
    bm = bmesh.new()
    cy, cz = -y_ue * MM, z_ue * MM
    segs = 24
    prof = [
        (x_head_in, 0.0),
        (x_head_in, r_head_mm * 0.72),
        (x_surface_ue - sign_x * cb_depth_mm, r_head_mm * 0.72),
        (x_surface_ue - sign_x * (cb_depth_mm - 0.15), r_head_mm * 1.00),
        (x_head_out - sign_x * 0.30, r_head_mm * 1.00),
        (x_head_out, r_head_mm * 0.78),
        (x_head_out, 0.0),
    ]
    rings = []
    for x_mm, r_mm in prof:
        xm = x_mm * MM
        rm = r_mm * MM
        if rm <= 1e-6:
            rings.append([bm.verts.new((xm, cy, cz))])
        else:
            rings.append([bm.verts.new((xm, cy + rm * cos(k * tau / segs), cz + rm * sin(k * tau / segs))) for k in range(segs)])
    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        if len(r0) == 1 and len(r1) == 1:
            continue
        elif len(r0) == 1:
            for k in range(segs):
                bm.faces.new((r0[0], r1[k], r1[(k + 1) % segs]))
        elif len(r1) == 1:
            for k in range(segs):
                bm.faces.new((r0[k], r0[(k + 1) % segs], r1[0]))
        else:
            for k in range(segs):
                nk = (k + 1) % segs
                bm.faces.new((r0[k], r0[nk], r1[nk], r1[k]))
    ob = finalize_mesh_obj(name, bm, mat_bolt, coll)

    # Dark 6-lobe Torx star recess disk/socket (fast, crisp, zero bool artifact on tiny bolts!)
    pts = []
    for k in range(30):
        a = k * tau / 30
        r = r_head_mm * (0.43 + 0.11 * cos(6.0 * a))
        pts.append((y_ue + r * cos(a), z_ue + r * sin(a)))
    x_s0 = x_head_out - sign_x * 0.70
    x_s1 = x_head_out + sign_x * 0.45
    star_c = add_extrude_yz_ue(f'_st_{name}', pts, min(x_s0, x_s1), max(x_s0, x_s1), mat_dark, coll)
    apply_bool(ob, star_c, op='DIFFERENCE')
    # Dark bottom plug inside star for high-contrast shadow depth
    add_cyl_ue(f'{name}_Core', (x_head_out - sign_x * 0.62, y_ue, z_ue), r_head_mm * 0.34, 0.25, mat_dark, coll, segs=12, axis='X')
    return ob


def add_mil1913_rail_z_ue(name, x_c, y0, y1, z_crest, z_base, facing_sign, mat_rail, coll, pitch=10.0, slot_w=5.25):
    """Exact MIL-STD-1913 Picatinny rail facing +Z (facing_sign=+1) or -Z (facing_sign=-1)."""
    s = float(facing_sign)
    z_ear  = z_crest - s * 2.95
    z_neck = z_crest - s * 5.20
    # 45-deg dovetail ears + central longitudinal sighting channel (width 21.2 mm across ears!)
    rail_xz = [
        (x_c - 9.8, z_base), (x_c + 9.8, z_base),
        (x_c + 7.9, z_neck), (x_c + 10.6, z_ear), (x_c + 7.7, z_crest),
        (x_c + 2.8, z_crest), (x_c + 2.2, z_crest - s * 1.35),
        (x_c - 2.2, z_crest - s * 1.35), (x_c - 2.8, z_crest),
        (x_c - 7.7, z_crest), (x_c - 10.6, z_ear), (x_c - 7.9, z_neck),
    ]
    ob = add_extrude_xz_ue(name, rail_xz, y0, y1, mat_rail, coll, bevel_mm=0.18, segs=2)
    bm_s = bmesh.new()
    yy = y0 + 5.2
    while yy < y1 - 4.8:
        sx, sy, sz = 24.0 * MM, slot_w * MM, 4.2 * MM
        p = ue_pt(x_c, yy, z_crest - s * 1.65)
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Translation(p) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        yy += pitch
    ob_s = finalize_mesh_obj(f'_slots_{name}', bm_s, None, coll, smooth=False)
    apply_bool(ob, ob_s, op='DIFFERENCE')
    return ob


def add_mil1913_rail_right_ue(name, x_base, x_crest, y0, y1, z_ctr, mat_rail, coll, pitch=10.0, slot_w=5.25):
    """Exact MIL-STD-1913 Right 3-o'clock Rail facing UE -X (x_crest = -30.90 mm, z_ctr = 41.00 mm)."""
    x_ear  = x_crest + 2.85
    x_neck = x_crest + 4.90
    rail_xz = [
        (x_base,  z_ctr - 8.8), (x_neck,  z_ctr - 7.9),
        (x_ear,   z_ctr - 10.6), (x_crest, z_ctr - 7.7),
        (x_crest, z_ctr - 2.7), (x_crest + 1.30, z_ctr - 2.1),
        (x_crest + 1.30, z_ctr + 2.1), (x_crest, z_ctr + 2.7),
        (x_crest, z_ctr + 7.7), (x_ear,   z_ctr + 10.6),
        (x_neck,  z_ctr + 7.9), (x_base,  z_ctr + 8.8),
    ]
    ob = add_extrude_xz_ue(name, rail_xz, y0, y1, mat_rail, coll, bevel_mm=0.18, segs=2)
    bm_s = bmesh.new()
    yy = y0 + 6.5
    while yy < y1 - 5.5:
        sx, sy, sz = 4.2 * MM, slot_w * MM, 23.0 * MM
        p = ue_pt(x_crest + 1.60, yy, z_ctr)
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Translation(p) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        yy += pitch
    ob_s = finalize_mesh_obj(f'_slots_{name}', bm_s, None, coll, smooth=False)
    apply_bool(ob, ob_s, op='DIFFERENCE')
    return ob


def add_faceted_crystal_prism_ue(name, center_ue, length_y_mm, width_x_mm, height_z_mm,
                                  mat_crys, coll, rot_euler_deg=(0.0, 0.0, 0.0), seed=0, taper=0.22):
    """Build a sharp-cut 3D multi-faceted raw-gem sapphire prism bar (flat-shaded crisp facets,
    diagonal crystalline chevron cuts, pointed gem terminations — ZERO flat rectangular sticker look!).
    """
    rng = np.random.default_rng(seed)
    hy = 0.5 * length_y_mm
    hx = 0.5 * width_x_mm
    hz = 0.5 * height_z_mm

    # 8-vertex asymmetric gemstone cross-section (elongated hexagonal/octagonal gem bar)
    angles = [0.0, 0.42, 1.15, 1.98, 2.72, 3.14, 3.58, 4.30, 5.10, 5.85]
    n = len(angles)
    # Build 5 longitudinal rings: rear tip, rear shoulder, mid-chevron (twisted/stepped), front shoulder, front tip
    y_stations = [-hy, -hy * (1.0 - taper), -hy * 0.12 + rng.uniform(-1.2, 1.2), hy * (1.0 - taper), hy]
    scales     = [0.18, 0.96, 1.08, 0.95, 0.16]
    twists     = [0.0, 0.06, -0.10 + rng.uniform(-0.08, 0.08), 0.08, 0.0]

    bm = bmesh.new()
    M = Matrix.Translation(ue_pt(*center_ue)) @ Euler(tuple(radians(a) for a in rot_euler_deg), 'XYZ').to_matrix().to_4x4()
    rings = []
    for st_i, (yy, sc, tw) in enumerate(zip(y_stations, scales, twists)):
        ring = []
        for k, a in enumerate(angles):
            jitter = 1.0 + (rng.uniform(-0.14, 0.14) if st_i in (1, 2, 3) else 0.0)
            lx = hx * sc * jitter * cos(a + tw)
            lz = hz * sc * jitter * sin(a + tw)
            ly = -yy  # Blender local -Y = UE +Y
            ring.append(bm.verts.new(M @ Vector((lx * MM, ly * MM, lz * MM))))
        rings.append(ring)

    # Pointed rear & front crystalline apexes
    v_rear = bm.verts.new(M @ Vector((0.0, (hy + 0.9) * MM, 0.0)))
    v_front = bm.verts.new(M @ Vector((0.0, -(hy + 0.9) * MM, 0.0)))

    for k in range(n):
        nk = (k + 1) % n
        bm.faces.new((v_rear, rings[0][nk], rings[0][k]))
        bm.faces.new((v_front, rings[-1][k], rings[-1][nk]))

    for s in range(len(rings) - 1):
        r0, r1 = rings[s], rings[s + 1]
        for k in range(n):
            nk = (k + 1) % n
            # Triangulate alternating diagonals for crisp gemstone facet speculars!
            if (s + k) % 2 == 0:
                bm.faces.new((r0[k], r0[nk], r1[nk]))
                bm.faces.new((r0[k], r1[nk], r1[k]))
            else:
                bm.faces.new((r0[k], r0[nk], r1[k]))
                bm.faces.new((r0[nk], r1[nk], r1[k]))

    # Flat shading so every crystal facet flashes crisp optical specular glints!
    return finalize_mesh_obj(name, bm, mat_crys, coll, smooth=False, bevel_mm=0.0)


def generate_aegis_decal_png(out_dir: Path):
    """Return pre-generated transparent military laser-etched ordnance marking PNGs (created by akm_aegis_decals.py)."""
    return out_dir / 'decal_aegis74mc_receiver.png', out_dir / 'decal_aegis74mc_bridge.png'


def add_decal_quad_x_ue(name, x_ue, sign_x, y0_ue, y1_ue, z0_ue, z1_ue, mat_decal, coll):
    """Place a micro-offset (0.06 mm) UV-mapped laser-etch quad on a flat receiver/bridge boss."""
    bm = bmesh.new()
    x = x_ue + sign_x * 0.06
    # Viewer looking at Port (+X, sign_x=+1): left = muzzle (+Y = y1), right = rear (-Y = y0)!
    # Viewer looking at Starboard (-X, sign_x=-1): left = rear (-Y = y0), right = muzzle (+Y = y1)!
    if sign_x > 0:
        v0 = bm.verts.new(ue_pt(x, y1_ue, z0_ue))
        v1 = bm.verts.new(ue_pt(x, y0_ue, z0_ue))
        v2 = bm.verts.new(ue_pt(x, y0_ue, z1_ue))
        v3 = bm.verts.new(ue_pt(x, y1_ue, z1_ue))
    else:
        v0 = bm.verts.new(ue_pt(x, y0_ue, z0_ue))
        v1 = bm.verts.new(ue_pt(x, y1_ue, z0_ue))
        v2 = bm.verts.new(ue_pt(x, y1_ue, z1_ue))
        v3 = bm.verts.new(ue_pt(x, y0_ue, z1_ue))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_lay = bm.loops.layers.uv.new('UVMap')
    for lp, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv_lay].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(mat_decal)
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    return ob
