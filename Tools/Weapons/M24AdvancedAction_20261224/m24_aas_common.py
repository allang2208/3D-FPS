r"""M24 先进枪机系统升级优化 (ESR-24M) — 公共精密 CAD 几何库 & 写实军工 PBR 材质模块。

设计原则（严格对齐 FPSGAME 写实军工标准，参考 LMG201Upgrade_V3 / Cadex Dual Strike / M2010 ESR / AI AXMC）：
  1. 彻底杜绝廉价直边多边形与卡通白边轮廓：
     - 所有机加槽口、护弓、减重窗、散热孔全部使用 `rounded_loop_2d` 圆弧倒角（真 CNC 铣刀圆角半径）与 `cubic_bezier` 连续样条曲线。
     - 所有 Picatinny 导轨严格按 MIL-STD-1913 真实 45° 燕尾截面 + 中心瞄准卸荷槽构建。
     - 所有紧固件均为真实圆柱沉头孔（Boolean Counterbore）+ 车削六角星形 Torx 沉头内六角螺栓（带真 3D 6-Lobe 梅花凹槽）。
  2. 物理校准写实军工材质（零 Pointiness 卡通白边描边！）：
     - 多频段粗糙度打散（手油/擦拭痕 + Cerakote 陶瓷喷砂微粒 + 槽底暗油垢 AO）
     - 暖中性军工石墨灰/哑黑 Cerakote、深锰磷化/黑氮化钢、真正 0 金属度哑光玻璃纤维尼龙/G10 贴片、暗发黑氧化/喷砂 17-4PH 不锈钢紧固件。
  3. 坐标系约定（Blender 世界米，内部接口均以毫米 mm 传参后自动 × 0.001）：
     - +Y = 前方（枪口方向），-Y = 后方（枪托方向）
     - +X = 右侧（抛壳窗/右前战术轨），-X = 左侧（左手握持侧）
     - +Z = 上方（顶轨基准 Z = 144.83 mm，枪管轴心 Z = 113.91 mm，底面 Z = 65.80 mm）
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
# 1. EXACT M24 UE 5.8 ENGINEERING DATUMS (mm)
# ==============================================================================
BARREL_Z         = 113.91   # M24 重枪管中心轴
TOP_RAIL_CREST_Z = 144.83   # 顶轨齿顶精确高度（距 6x 镜物镜底 +4.97 mm 净空）
BELLY_Z          =  65.80   # 平底 Arca-Swiss / 脚架座基准面（Y=415..495 实心）
IND_CUT_Y        = 112.37   # 独立枪托/后握把（骨架托 & 玄脊碳纤托）精确对接平面
RIGHT_RAIL_X     =  36.00   # 右前 8 槽 1913 战术轨外缘基准（0.00 mm 贴合 FL-01/RL-01/BL-01）
RIGHT_RAIL_Z     = 120.00   # 右前战术轨中心高度
RIGHT_RAIL_Y0    = 487.00
RIGHT_RAIL_Y1    = 575.00
FOREND_NOSE_Y    = 614.00   # 护木最前端鼻罩基准


# ==============================================================================
# 2. CLEAN COLLECTION & HIERARCHY MANAGEMENT
# ==============================================================================
def ensure_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


# ==============================================================================
# 3. 2D PRECISION CURVE & CNC FILLET MATH (mm)
# ==============================================================================
def dedup_loop(pts, eps=0.04):
    out = []
    for p in pts:
        if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > eps:
            out.append((float(p[0]), float(p[1])))
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[1][1] - out[-1][1]) < 0.0:
        pass
    if len(out) > 2 and math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) <= eps:
        out.pop()
    return out


def cubic_bezier(p0, p1, p2, p3, n=14, include_end=False):
    pts = []
    count = n + 1 if include_end else n
    for i in range(count):
        t = i / n
        u = 1.0 - t
        x = u**3 * p0[0] + 3 * u**2 * t * p1[0] + 3 * u * t**2 * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * t * p1[1] + 3 * u * t**2 * p2[1] + t**3 * p3[1]
        pts.append((x, y))
    return pts


def rounded_loop_2d(pts, radii, segs=8):
    """Per-vertex circular arc filleting simulating real cylindrical CNC end-mill radii."""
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
# 4. PHOTOREALISTIC MILITARY FIREARM PBR SHADERS (ZERO CARTOON POINTINESS!)
# ==============================================================================
def make_military_metal_mat(
    name,
    base_rgb,
    metallic=0.82,
    rough_base=0.44,
    rough_spread=0.10,
    spec_lvl=0.48,
    grain_scale=950.0,
    grain_bump=0.024,
    mottle_scale=18.0,
    ao_dist=0.016,
    ao_dark=0.18,
    aniso=0.18,
    subtle_sheen_wear=0.06,
    coat=0.0,
    coat_rough=0.25,
):
    """Physically-calibrated realistic military Cerakote / Hard-Anodize / Parkerized Steel shader.
    NO white cartoon Pointiness outlines! Uses multi-octave handling/oil roughness breakup,
    fine ceramic/bead-blast micro-grain, and dark crevice AO trapping.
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

    # Broad gun-oil & handling tonal variation (breaks up flat CGI uniformity!)
    n_broad = nt.nodes.new('ShaderNodeTexNoise')
    n_broad.inputs['Scale'].default_value = mottle_scale
    n_broad.inputs['Detail'].default_value = 6.0
    n_broad.inputs['Roughness'].default_value = 0.62
    nt.links.new(tc.outputs['Object'], n_broad.inputs['Vector'])

    # Medium Cerakote/anodize micro-mottle
    n_med = nt.nodes.new('ShaderNodeTexNoise')
    n_med.inputs['Scale'].default_value = mottle_scale * 7.5
    n_med.inputs['Detail'].default_value = 8.0
    n_med.inputs['Roughness'].default_value = 0.68
    nt.links.new(tc.outputs['Object'], n_med.inputs['Vector'])

    # Fine ceramic / manganese-phosphate bead-blast grain
    n_fine = nt.nodes.new('ShaderNodeTexNoise')
    n_fine.inputs['Scale'].default_value = grain_scale
    n_fine.inputs['Detail'].default_value = 10.0
    n_fine.inputs['Roughness'].default_value = 0.72
    nt.links.new(tc.outputs['Object'], n_fine.inputs['Vector'])

    # Base color subtle tonal modulation (dark warm oil smudges vs dry matte areas)
    c_lo = (base_rgb[0] * 0.82, base_rgb[1] * 0.82, base_rgb[2] * 0.82, 1.0)
    c_hi = (base_rgb[0] * 1.14, base_rgb[1] * 1.14, base_rgb[2] * 1.14, 1.0)
    mix_tone = nt.nodes.new('ShaderNodeMix')
    mix_tone.data_type = 'RGBA'
    mix_tone.inputs['A'].default_value = c_lo
    mix_tone.inputs['B'].default_value = c_hi
    nt.links.new(n_broad.outputs['Fac'], mix_tone.inputs['Factor'])

    # Crevice AO darkening (real carbon/oil accumulation in CNC corners, counterbores & rail valleys)
    ao = nt.nodes.new('ShaderNodeAmbientOcclusion')
    ao.samples = 4
    ao.inputs['Distance'].default_value = ao_dist
    ao_pow = nt.nodes.new('ShaderNodeMath')
    ao_pow.operation = 'POWER'
    ao_pow.inputs[1].default_value = 1.65
    nt.links.new(ao.outputs['AO'], ao_pow.inputs[0])
    ao_remap = nt.nodes.new('ShaderNodeMapRange')
    ao_remap.inputs['To Min'].default_value = ao_dark
    ao_remap.inputs['To Max'].default_value = 1.0
    nt.links.new(ao_pow.outputs['Value'], ao_remap.inputs['Value'])

    mix_ao = nt.nodes.new('ShaderNodeMix')
    mix_ao.data_type = 'RGBA'
    mix_ao.blend_type = 'MULTIPLY'
    mix_ao.inputs['Factor'].default_value = 1.0
    nt.links.new(mix_tone.outputs['Result'], mix_ao.inputs['A'])
    nt.links.new(ao_remap.outputs['Result'], mix_ao.inputs['B'])
    nt.links.new(mix_ao.outputs['Result'], bsdf.inputs['Base Color'])

    # Realistic roughness map: broad oil smears + medium ceramic variation + subtle micro-polished edge burnish
    mix_r = nt.nodes.new('ShaderNodeMix')
    mix_r.data_type = 'FLOAT'
    mix_r.inputs['Factor'].default_value = 0.35
    nt.links.new(n_broad.outputs['Fac'], mix_r.inputs['A'])
    nt.links.new(n_med.outputs['Fac'], mix_r.inputs['B'])

    r_map = nt.nodes.new('ShaderNodeMapRange')
    r_map.inputs['From Min'].default_value = 0.28
    r_map.inputs['From Max'].default_value = 0.72
    r_map.inputs['To Min'].default_value = max(0.10, rough_base - rough_spread)
    r_map.inputs['To Max'].default_value = min(0.92, rough_base + rough_spread)
    nt.links.new(mix_r.outputs['Result'], r_map.inputs['Value'])

    # Broken microscopic roughness burnish on touched peaks (NEVER a white outline — only tiny roughness shift!)
    if subtle_sheen_wear > 0.0:
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        p_rng = nt.nodes.new('ShaderNodeMapRange')
        p_rng.inputs['From Min'].default_value = 0.525
        p_rng.inputs['From Max'].default_value = 0.585
        p_rng.inputs['To Min'].default_value = 0.0
        p_rng.inputs['To Max'].default_value = subtle_sheen_wear
        nt.links.new(geo.outputs['Pointiness'], p_rng.inputs['Value'])
        p_brk = nt.nodes.new('ShaderNodeMath')
        p_brk.operation = 'MULTIPLY'
        nt.links.new(p_rng.outputs['Result'], p_brk.inputs[0])
        nt.links.new(n_med.outputs['Fac'], p_brk.inputs[1])
        r_sub = nt.nodes.new('ShaderNodeMath')
        r_sub.operation = 'SUBTRACT'
        r_sub.use_clamp = True
        nt.links.new(r_map.outputs['Result'], r_sub.inputs[0])
        nt.links.new(p_brk.outputs['Value'], r_sub.inputs[1])
        nt.links.new(r_sub.outputs['Value'], bsdf.inputs['Roughness'])
    else:
        nt.links.new(r_map.outputs['Result'], bsdf.inputs['Roughness'])

    # Micro ceramic / bead-blast bump
    if grain_bump > 0.0:
        bmp = nt.nodes.new('ShaderNodeBump')
        bmp.inputs['Strength'].default_value = grain_bump
        bmp.inputs['Distance'].default_value = 0.00018
        nt.links.new(n_fine.outputs['Fac'], bmp.inputs['Height'])
        nt.links.new(bmp.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def make_polymer_g10_mat(name, base_rgb=(0.014, 0.015, 0.016), rough_base=0.66, stipple_scale=1600.0, stipple_bump=0.095):
    """True dielectric (Metallic=0.0) matte glass-filled Nylon-66 / G10 tactical polymer grip skin."""
    return make_military_metal_mat(
        name,
        base_rgb=base_rgb,
        metallic=0.0,
        rough_base=rough_base,
        rough_spread=0.09,
        spec_lvl=0.32,
        grain_scale=stipple_scale,
        grain_bump=stipple_bump,
        mottle_scale=24.0,
        ao_dist=0.012,
        ao_dark=0.14,
        aniso=0.0,
        subtle_sheen_wear=0.04,
    )


def create_material_library():
    """Physically-calibrated realistic military sniper chassis CMF palette (Warm Graphite Cerakote × FDE/Tungsten × Nitride Steel × Matte G10)."""
    lib = {}
    # 1. Primary Structural Billet Chassis — Mil-Spec Matte Graphite-Charcoal Cerakote (H-146 / Type III Hardcoat)
    #    Warm-neutral military dark metal (ZERO cartoon blue-grey!)
    lib['CHASSIS_GRAPHITE'] = make_military_metal_mat(
        'ESR3_CerakoteGraphite', (0.020, 0.021, 0.022),
        metallic=0.68, rough_base=0.47, rough_spread=0.09, spec_lvl=0.46,
        grain_scale=1100.0, grain_bump=0.028, mottle_scale=16.0, ao_dark=0.15, aniso=0.16, subtle_sheen_wear=0.06
    )
    # 2. Upper Forend / Sculpted Shroud & DBM Trigger Guard — Mil-Spec Sniper Tungsten-FDE Neutral Gunmetal Cerakote (H-237 Warm Tungsten)
    #    Subtle, authentic military two-tone contrast (warm titanium-grey gunmetal, zero shiny blue plastic!)
    lib['SHROUD_TUNGSTEN'] = make_military_metal_mat(
        'ESR3_CerakoteTungsten', (0.048, 0.047, 0.045),
        metallic=0.72, rough_base=0.44, rough_spread=0.09, spec_lvl=0.48,
        grain_scale=1050.0, grain_bump=0.026, mottle_scale=14.0, ao_dark=0.18, aniso=0.20, subtle_sheen_wear=0.07
    )
    # 3. Action Receiver Tube, Picatinny Top/Right Rails, Arca Track & Barrel-Nut Collar — Deep Black Nitride / Parkerized Steel
    lib['NITRIDE_STEEL'] = make_military_metal_mat(
        'ESR3_NitrideSteel', (0.012, 0.0125, 0.0135),
        metallic=0.90, rough_base=0.35, rough_spread=0.08, spec_lvl=0.54,
        grain_scale=860.0, grain_bump=0.020, mottle_scale=20.0, ao_dark=0.14, aniso=0.28, subtle_sheen_wear=0.08
    )
    # 4. Hardened Tool Steel (Barricade Stop Insert, Mag Release Lever, Recoil Lug Pin) — Dark Manganese Phosphate
    lib['PHOSPHATE_STEEL'] = make_military_metal_mat(
        'ESR3_PhosphateSteel', (0.026, 0.027, 0.029),
        metallic=0.92, rough_base=0.39, rough_spread=0.07, spec_lvl=0.52,
        grain_scale=920.0, grain_bump=0.024, mottle_scale=22.0, ao_dark=0.16, aniso=0.24, subtle_sheen_wear=0.07
    )
    # 5. Turned Precision Hardware (Torx T25 SHCS, Dowels, QD Cups, Trigger Pivot Pins) — Dark Black-Oxide & Bead-Blasted 17-4PH Steel
    lib['HARDWARE_OXIDE'] = make_military_metal_mat(
        'ESR3_BlackOxideHardware', (0.018, 0.019, 0.021),
        metallic=0.94, rough_base=0.27, rough_spread=0.05, spec_lvl=0.58,
        grain_scale=680.0, grain_bump=0.012, mottle_scale=30.0, ao_dark=0.12, aniso=0.36, subtle_sheen_wear=0.05
    )
    lib['HARDWARE_SATIN_SS'] = make_military_metal_mat(
        'ESR3_SatinStainless174', (0.205, 0.208, 0.212),
        metallic=0.96, rough_base=0.26, rough_spread=0.05, spec_lvl=0.60,
        grain_scale=600.0, grain_bump=0.010, mottle_scale=35.0, ao_dark=0.20, aniso=0.40, subtle_sheen_wear=0.04
    )
    # 6. Contoured Low-Profile G10 / Glass-Filled Nylon-66 Tactical Grip Panels — True Matte Dielectric Polymer!
    lib['G10_POLYMER'] = make_polymer_g10_mat(
        'ESR3_G10GripPolymer', base_rgb=(0.0085, 0.0090, 0.0095), rough_base=0.72, stipple_scale=1850.0, stipple_bump=0.135
    )
    # 7. Deep Shadowed Cavity / Inner Thermal Barrel Tunnel & Torx Socket Interiors
    lib['CAVITY_DARK'] = make_military_metal_mat(
        'ESR3_CavityDark', (0.004, 0.0042, 0.0046),
        metallic=0.35, rough_base=0.80, rough_spread=0.05, spec_lvl=0.18,
        grain_scale=900.0, grain_bump=0.020, ao_dark=0.10, subtle_sheen_wear=0.0
    )
    # 8. Restrained Functional Anodized Witness Indicator (tiny bolt-stop / torque datum dot — military crimson-oxide)
    lib['WITNESS_RED'] = make_military_metal_mat(
        'ESR3_WitnessEnamel', (0.260, 0.020, 0.016),
        metallic=0.12, rough_base=0.36, rough_spread=0.04, spec_lvl=0.45,
        grain_scale=800.0, grain_bump=0.006, ao_dark=0.25, subtle_sheen_wear=0.0
    )

    # Context Host Rifle & Legacy Materials
    lib['LEGACY_FLAT'] = make_military_metal_mat(
        'Legacy_FlatCoated', (0.026, 0.027, 0.029), metallic=0.68, rough_base=0.52, rough_spread=0.04, grain_bump=0.018, subtle_sheen_wear=0.0
    )
    lib['HOST_BARREL'] = make_military_metal_mat(
        'M24_FlutedBarrelSteel', (0.015, 0.016, 0.018), metallic=0.90, rough_base=0.34, rough_spread=0.06, grain_bump=0.016, aniso=0.34, subtle_sheen_wear=0.04
    )
    lib['HOST_STOCK'] = make_polymer_g10_mat(
        'M24_FactoryPolymer', base_rgb=(0.013, 0.0135, 0.0145), rough_base=0.72, stipple_scale=1100.0, stipple_bump=0.085
    )
    lib['HOST_BOLT'] = make_military_metal_mat(
        'M24_BoltSteel', (0.310, 0.318, 0.326), metallic=0.96, rough_base=0.21, rough_spread=0.04, grain_bump=0.008, aniso=0.45, subtle_sheen_wear=0.02
    )
    lib['SCOPE_BODY'] = make_military_metal_mat(
        'M24_ScopeMatte', (0.012, 0.0125, 0.0135), metallic=0.80, rough_base=0.39, rough_spread=0.06, grain_bump=0.018, subtle_sheen_wear=0.04
    )
    lib['SCOPE_GLASS'] = make_military_metal_mat(
        'M24_ScopeARGlass', (0.022, 0.120, 0.105), metallic=0.88, rough_base=0.05, rough_spread=0.01, spec_lvl=0.80, grain_bump=0.0, coat=1.0, coat_rough=0.02, subtle_sheen_wear=0.0
    )
    lib['CARBON_STK'] = make_military_metal_mat(
        'M24_CarbonWeave', (0.017, 0.018, 0.019), metallic=0.22, rough_base=0.38, rough_spread=0.06, grain_scale=1400.0, grain_bump=0.070, coat=0.26, coat_rough=0.22, subtle_sheen_wear=0.02
    )
    lib['SKEL_STK'] = make_military_metal_mat(
        'M24_SkeletonAlloy', (0.020, 0.021, 0.023), metallic=0.76, rough_base=0.43, rough_spread=0.07, grain_bump=0.022, subtle_sheen_wear=0.04
    )
    lib['TAC_FL'] = make_military_metal_mat(
        'M24_TacticalDevice', (0.013, 0.014, 0.016), metallic=0.82, rough_base=0.36, rough_spread=0.06, grain_bump=0.018, subtle_sheen_wear=0.04
    )
    return lib


def make_laser_etch_decal_mat(name, png_path):
    """Transparent silver-oxide laser-engraved ordnance marking decal shader."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Metallic'].default_value = 0.25
    bsdf.inputs['Roughness'].default_value = 0.48
    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = bpy.data.images.load(str(png_path))
    tex.image.pack()
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])
    nt.links.new(tex.outputs['Alpha'], bsdf.inputs['Alpha'])
    return m


# ==============================================================================
# 5. PRECISION CNC HARD-SURFACE GEOMETRY BUILDERS (all args in mm!)
# ==============================================================================
def finalize_mesh_obj(name, bm, mat, coll, smooth=True, bevel_mm=0.0, bevel_segs=3, angle_deg=30.0, wn_weight=100):
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if mat is not None:
        if isinstance(mat, list):
            for mm in mat:
                me.materials.append(mm)
        else:
            me.materials.append(mat)
    if bevel_mm > 0.0:
        bv = ob.modifiers.new('Bevel', 'BEVEL')
        bv.width = bevel_mm * MM
        bv.segments = bevel_segs
        bv.limit_method = 'ANGLE'
        bv.angle_limit = radians(angle_deg)
        bv.use_clamp_overlap = True
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=bv.name)
    wn = ob.modifiers.new('WN', 'WEIGHTED_NORMAL')
    wn.mode = 'FACE_AREA'
    wn.keep_sharp = False
    wn.weight = wn_weight
    return ob


def apply_bool(target, cutter, op='DIFFERENCE', remove_cutter=True):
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
    return target


def add_box(name, x0, x1, y0, y1, z0, z1, mat, coll, bevel_mm=0.0, segs=3):
    bm = bmesh.new()
    sx, sy, sz = abs(x1 - x0) * MM, abs(y1 - y0) * MM, abs(z1 - z0) * MM
    cx, cy, cz = 0.5 * (x0 + x1) * MM, 0.5 * (y0 + y1) * MM, 0.5 * (z0 + z1) * MM
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs)


def add_extrude_xz(name, pts_xz, y0, y1, mat, coll, bevel_mm=0.0, segs=3, angle_deg=30.0):
    pts_xz = dedup_loop(pts_xz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new((x * MM, y0 * MM, z * MM)) for x, z in pts_xz]
    v1 = [bm.verts.new((x * MM, y1 * MM, z * MM)) for x, z in pts_xz]
    n = len(pts_xz)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg)


def add_extrude_yz(name, pts_yz, x0, x1, mat, coll, bevel_mm=0.0, segs=3, angle_deg=30.0):
    pts_yz = dedup_loop(pts_yz, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new((x0 * MM, y * MM, z * MM)) for y, z in pts_yz]
    v1 = [bm.verts.new((x1 * MM, y * MM, z * MM)) for y, z in pts_yz]
    n = len(pts_yz)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg)


def add_extrude_xy(name, pts_xy, z0, z1, mat, coll, bevel_mm=0.0, segs=3, angle_deg=30.0):
    pts_xy = dedup_loop(pts_xy, 0.03)
    bm = bmesh.new()
    v0 = [bm.verts.new((x * MM, y * MM, z0 * MM)) for x, y in pts_xy]
    v1 = [bm.verts.new((x * MM, y * MM, z1 * MM)) for x, y in pts_xy]
    n = len(pts_xy)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=segs, angle_deg=angle_deg)


def add_cyl(name, center_mm, radius_mm, length_mm, mat, coll, segs=36, axis='Y', bevel_mm=0.0, bevel_segs=2):
    bm = bmesh.new()
    cx, cy, cz = [v * MM for v in center_mm]
    M = Matrix.Translation((cx, cy, cz))
    if axis == 'X':
        M = M @ Matrix.Rotation(pi * 0.5, 4, 'Y')
    elif axis == 'Y':
        M = M @ Matrix.Rotation(pi * 0.5, 4, 'X')
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs,
                          radius1=radius_mm * MM, radius2=radius_mm * MM, depth=length_mm * MM, matrix=M)
    return finalize_mesh_obj(name, bm, mat, coll, bevel_mm=bevel_mm, bevel_segs=bevel_segs, angle_deg=35.0)


def add_lathe(name, profile_ar_mm, axis, center_mm, mat, coll, segs=40):
    """Watertight CNC-turned revolved solid along 'X', 'Y', or 'Z' from [(coord_mm, radius_mm), ...]."""
    bm = bmesh.new()
    cx, cy, cz = [v * MM for v in center_mm]
    rings = []
    for coord_mm, r_mm in profile_ar_mm:
        c_m = coord_mm * MM
        r_m = r_mm * MM
        if r_m <= 1e-6:
            if axis == 'X':
                rings.append([bm.verts.new((c_m, cy, cz))])
            elif axis == 'Y':
                rings.append([bm.verts.new((cx, c_m, cz))])
            else:
                rings.append([bm.verts.new((cx, cy, c_m))])
        else:
            ring = []
            for k in range(segs):
                a = k * tau / segs
                ca, sa = r_m * cos(a), r_m * sin(a)
                if axis == 'X':
                    ring.append(bm.verts.new((c_m, cy + ca, cz + sa)))
                elif axis == 'Y':
                    ring.append(bm.verts.new((cx + ca, c_m, cz + sa)))
                else:
                    ring.append(bm.verts.new((cx + ca, cy + sa, c_m)))
            rings.append(ring)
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
    if len(rings[0]) > 1:
        bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1:
        bm.faces.new(rings[-1])
    return finalize_mesh_obj(name, bm, mat, coll)


def make_stadium_cutter(name, center_mm, axis, length_mm, width_mm, depth_mm, coll, rot_y_deg=0.0, chamfer_flare_mm=0.0, segs=8):
    """True CNC-milled semicircular stadium slot cutter (ZERO coarse hexagonal polygons!).
    If chamfer_flare_mm > 0, builds a stepped 45-deg counter-bevel lip on the exterior side.
    """
    hy, hz = 0.5 * length_mm, 0.5 * width_mm
    r = min(hy * 0.90, hz * 0.96)
    pts = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)
    bm = bmesh.new()
    hd = 0.5 * depth_mm
    cx, cy, cz = [v * MM for v in center_mm]
    M = Matrix.Translation((cx, cy, cz)) @ Euler((0.0, radians(rot_y_deg), 0.0), 'XYZ').to_matrix().to_4x4()
    if axis == 'X':
        v0 = [bm.verts.new(M @ Vector((-hd * MM, y * MM, z * MM))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector(( hd * MM, y * MM, z * MM))) for y, z in pts]
    elif axis == 'Z':
        v0 = [bm.verts.new(M @ Vector((z * MM, y * MM, -hd * MM))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector((z * MM, y * MM,  hd * MM))) for y, z in pts]
    else:
        v0 = [bm.verts.new(M @ Vector((y * MM, -hd * MM, z * MM))) for y, z in pts]
        v1 = [bm.verts.new(M @ Vector((y * MM,  hd * MM, z * MM))) for y, z in pts]
    n = len(pts)
    bm.faces.new(list(reversed(v0)))
    bm.faces.new(v1)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((v0[i], v0[j], v1[j], v1[i]))
    return finalize_mesh_obj(name, bm, None, coll, smooth=True, bevel_mm=0.0)


def make_beveled_stadium_pair_bm(bm_target, center_mm, sign_x, length_mm, width_mm, wall_x_out, wall_x_in, rot_y_deg=0.0, chamfer_mm=0.9, segs=8):
    """Add BOTH through-stadium slot AND crisp 45-deg exterior CNC chamfer flare directly into a combined cutter BMesh."""
    hy, hz = 0.5 * length_mm, 0.5 * width_mm
    r = min(hy * 0.90, hz * 0.96)
    pts_in = rounded_loop_2d([(-hy, -hz), (hy, -hz), (hy, hz), (-hy, hz)], r, segs=segs)
    hy2, hz2 = hy + chamfer_mm, hz + chamfer_mm
    pts_out = rounded_loop_2d([(-hy2, -hz2), (hy2, -hz2), (hy2, hz2), (-hy2, hz2)], r + chamfer_mm * 0.92, segs=segs)
    # Match point count by simple offset from pts_in using outward normals
    cx, cy, cz = [v * MM for v in center_mm]
    M = Matrix.Translation((cx, cy, cz)) @ Euler((0.0, radians(rot_y_deg), 0.0), 'XYZ').to_matrix().to_4x4()

    def push_prism(pts2d, x_a, x_b):
        va = [bm_target.verts.new(M @ Vector((x_a * MM, y * MM, z * MM))) for y, z in pts2d]
        vb = [bm_target.verts.new(M @ Vector((x_b * MM, y * MM, z * MM))) for y, z in pts2d]
        n = len(pts2d)
        bm_target.faces.new(list(reversed(va)))
        bm_target.faces.new(vb)
        for i in range(n):
            j = (i + 1) % n
            bm_target.faces.new((va[i], va[j], vb[j], vb[i]))

    # Through bore prism
    x_lo = min(wall_x_in, wall_x_out)
    x_hi = max(wall_x_in, wall_x_out)
    push_prism(pts_in, x_lo, x_hi)
    # Exterior 45-deg counter-chamfer frustum (exact same vertex count via radial offset)
    if chamfer_mm > 0.05:
        n = len(pts_in)
        xs_mid = wall_x_out - sign_x * (chamfer_mm + 1.0)
        xs_ext = wall_x_out + sign_x * 2.5
        # compute outward 2D vertex normal in YZ
        offs = []
        for i in range(n):
            p0 = Vector(pts_in[(i - 1) % n])
            p1 = Vector(pts_in[i])
            p2 = Vector(pts_in[(i + 1) % n])
            t1 = (p1 - p0).normalized()
            t2 = (p2 - p1).normalized()
            # CCW loop -> outward normal is (ty, -tx) or check via dot with p1
            n1 = Vector((t1.y, -t1.x))
            n2 = Vector((t2.y, -t2.x))
            nn = (n1 + n2).normalized()
            if nn.dot(p1) < 0:
                nn = -nn
            offs.append((p1.x + nn.x * chamfer_mm, p1.y + nn.y * chamfer_mm))
        # Build stepped chamfer frustum: at xs_mid -> pts_in, at xs_mid + sign_x * chamfer_mm -> offs, at xs_ext -> offs
        x_step0 = wall_x_out - sign_x * (chamfer_mm + 0.15)
        x_step1 = wall_x_out - sign_x * 0.05
        va = [bm_target.verts.new(M @ Vector((x_step0 * MM, y * MM, z * MM))) for y, z in pts_in]
        vb = [bm_target.verts.new(M @ Vector((x_step1 * MM, y * MM, z * MM))) for y, z in offs]
        vc = [bm_target.verts.new(M @ Vector((xs_ext  * MM, y * MM, z * MM))) for y, z in offs]
        bm_target.faces.new(list(reversed(va)))
        bm_target.faces.new(vc)
        for i in range(n):
            j = (i + 1) % n
            bm_target.faces.new((va[i], va[j], vb[j], vb[i]))
            bm_target.faces.new((vb[i], vb[j], vc[j], vc[i]))


def add_counterbored_torx_x(name, target_ob, x_surface_mm, sign_x, y_mm, z_mm, r_head_mm, mat_bolt, mat_socket, coll, cb_depth_mm=1.6, bolt_proud_mm=-0.15):
    """Mill a REAL cylindrical counterbore into target_ob AND seat a genuine 3D turned 6-lobe Torx SHCS inside it!"""
    r_cb = r_head_mm + 0.55
    x_cb_in = x_surface_mm - sign_x * cb_depth_mm
    x_cb_out = x_surface_mm + sign_x * 2.5
    if target_ob is not None:
        cb_c = add_cyl(f'_cb_{name}', (0.5 * (x_cb_in + x_cb_out), y_mm, z_mm), r_cb, abs(x_cb_out - x_cb_in), None, coll, segs=28, axis='X')
        apply_bool(target_ob, cb_c, op='DIFFERENCE')
    # Turned SHCS / button-head bolt profile seated cleanly inside the counterbore!
    x_head_out = x_surface_mm + sign_x * bolt_proud_mm
    x_head_in  = x_cb_in - sign_x * 1.2
    prof = [
        (x_head_in, 0.0),
        (x_head_in, r_head_mm * 0.72),
        (x_cb_in, r_head_mm * 0.72),
        (x_cb_in + sign_x * 0.15, r_head_mm * 1.00),
        (x_head_out - sign_x * 0.32, r_head_mm * 1.00),
        (x_head_out, r_head_mm * 0.80),
        (x_head_out, 0.0),
    ]
    ob_bolt = add_lathe(name, prof, axis='X', center_mm=(0.0, y_mm, z_mm), mat=mat_bolt, coll=coll, segs=28)
    # Cut REAL 6-lobe Torx star socket right into the turned bolt head!
    n_star = 36
    r_out_s = r_head_mm * 0.52
    r_in_s  = r_head_mm * 0.32
    pts = []
    for k in range(n_star):
        a = k * tau / n_star
        r = 0.5 * (r_out_s + r_in_s) + 0.5 * (r_out_s - r_in_s) * cos(6.0 * a)
        pts.append((y_mm + r * cos(a), z_mm + r * sin(a)))
    x_s0 = min(x_head_out - sign_x * 1.15, x_head_out + sign_x * 0.6)
    x_s1 = max(x_head_out - sign_x * 1.15, x_head_out + sign_x * 0.6)
    star_c = add_extrude_yz(f'_st_{name}', pts, x_s0, x_s1, mat_socket, coll)
    apply_bool(ob_bolt, star_c, op='DIFFERENCE')
    return ob_bolt


def add_flanged_qd_cup_x(name, target_ob, x_surface_mm, sign_x, y_mm, z_mm, mat_cup, mat_dark, coll):
    """Genuine machined 8-scallop anti-rotation flush QD sling cup recessed inside a milled counterbore."""
    if target_ob is not None:
        cb = add_cyl(f'_qdcb_{name}', (x_surface_mm - sign_x * 1.0, y_mm, z_mm), 6.2, 7.0, None, coll, segs=32, axis='X')
        apply_bool(target_ob, cb, op='DIFFERENCE')
    x_in = x_surface_mm - sign_x * 4.5
    x_out = x_surface_mm + sign_x * 0.35
    prof = [
        (x_in, 0.0), (x_in, 6.0), (x_out - sign_x * 0.55, 6.0),
        (x_out, 5.45), (x_out, 4.75), (x_out - sign_x * 0.5, 4.65),
        (x_in + sign_x * 0.8, 4.65), (x_in + sign_x * 0.8, 0.0)
    ]
    ob = add_lathe(name, prof, axis='X', center_mm=(0.0, y_mm, z_mm), mat=mat_cup, coll=coll, segs=32)
    add_cyl(f'{name}_Core', (x_in + sign_x * 0.6, y_mm, z_mm), 4.55, 1.2, mat_dark, coll, segs=24, axis='X')
    return ob


def add_mil1913_rail_top(name, y0, y1, z_crest, z_base, mat_rail, coll, pitch=10.0, slot_w=5.25):
    """True MIL-STD-1913 Picatinny Top Rail with exact 45-deg hexagonal dovetail ears,
    central longitudinal relief trough, and crisp chamfered recoil lugs!
    """
    # Exact MIL-STD-1913 cross-section (width 21.2 mm across peak ears, 15.6 mm neck)
    z_ear_mid = z_crest - 2.95
    z_neck    = z_crest - 5.20
    # Left & Right ear rails separated by a 5.4 mm × 1.45 mm central sight channel!
    rail_xz = [
        (-10.2, z_base), ( 10.2, z_base),
        (  8.0, z_neck), ( 10.6, z_ear_mid), (  7.7, z_crest),
        (  2.8, z_crest), (  2.2, z_crest - 1.45),
        ( -2.2, z_crest - 1.45), ( -2.8, z_crest),
        ( -7.7, z_crest), (-10.6, z_ear_mid), ( -8.0, z_neck),
    ]
    ob = add_extrude_xz(name, rail_xz, y0, y1, mat_rail, coll, bevel_mm=0.22, segs=2)
    # Cut ALL MIL-STD-1913 transverse recoil slots in one clean combined BMesh!
    bm_s = bmesh.new()
    yy = y0 + 5.2
    while yy < y1 - 4.8:
        sx, sy, sz = 24.0 * MM, slot_w * MM, 4.2 * MM
        cz = (z_crest - 1.65) * MM
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Translation((0.0, yy * MM, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
        yy += pitch
    ob_s = finalize_mesh_obj(f'_slots_{name}', bm_s, None, coll, smooth=False)
    apply_bool(ob, ob_s, op='DIFFERENCE')
    return ob


def add_mil1913_rail_side(name, x_base, x_crest, y0, y1, z_ctr, mat_rail, coll, n_teeth=8, pitch=9.5, slot_w=4.9):
    """True MIL-STD-1913 Side Tactical Rail (+X starboard at X_crest = +36.0 mm, exact FL-01/RL-01/BL-01 clamp datum!)."""
    x_ear_mid = x_crest - 2.65
    x_neck    = x_crest - 4.60
    rail_xz = [
        (x_base, z_ctr - 8.2), (x_neck, z_ctr - 7.8),
        (x_ear_mid, z_ctr - 10.55), (x_crest, z_ctr - 7.7),
        (x_crest, z_ctr - 2.7), (x_crest - 1.35, z_ctr - 2.1),
        (x_crest - 1.35, z_ctr + 2.1), (x_crest, z_ctr + 2.7),
        (x_crest, z_ctr + 7.7), (x_ear_mid, z_ctr + 10.55),
        (x_neck, z_ctr + 7.8), (x_base, z_ctr + 8.2),
    ]
    ob = add_extrude_xz(name, rail_xz, y0, y1, mat_rail, coll, bevel_mm=0.20, segs=2)
    bm_s = bmesh.new()
    span = y1 - y0
    start_y = y0 + 0.5 * (span - (n_teeth - 1) * pitch)
    for i in range(n_teeth):
        yy = start_y + i * pitch
        if yy - 0.5 * slot_w < y0 + 1.5 or yy + 0.5 * slot_w > y1 - 1.5:
            continue
        sx, sy, sz = 4.2 * MM, slot_w * MM, 23.0 * MM
        cx = (x_crest - 1.60) * MM
        bmesh.ops.create_cube(bm_s, size=1.0, matrix=Matrix.Translation((cx, yy * MM, z_ctr * MM)) @ Matrix.Diagonal((sx, sy, sz, 1.0)))
    ob_s = finalize_mesh_obj(f'_slots_{name}', bm_s, None, coll, smooth=False)
    apply_bool(ob, ob_s, op='DIFFERENCE')
    return ob


def generate_laser_etch_textures(out_dir: Path):
    """Return paths to pre-generated transparent military laser-etched ordnance marking PNGs."""
    return out_dir / 'decal_esr24m_receiver.png', out_dir / 'decal_esr24m_torque.png'


def add_decal_quad_x(name, x_mm, sign_x, y0_mm, y1_mm, z0_mm, z1_mm, mat_decal, coll):
    """Place a micro-offset (0.04 mm) UV-mapped laser-etch decal quad on a flat milled X boss."""
    bm = bmesh.new()
    x = (x_mm + sign_x * 0.05) * MM
    # Orient U left-to-right for external viewer looking at side sign_x!
    if sign_x > 0:
        # Viewer on +X looking toward -X: viewer left = -Y (y0), viewer right = +Y (y1)!
        v0 = bm.verts.new((x, y0_mm * MM, z0_mm * MM))
        v1 = bm.verts.new((x, y1_mm * MM, z0_mm * MM))
        v2 = bm.verts.new((x, y1_mm * MM, z1_mm * MM))
        v3 = bm.verts.new((x, y0_mm * MM, z1_mm * MM))
    else:
        # Viewer on -X looking toward +X: viewer left = +Y (y1), viewer right = -Y (y0)!
        v0 = bm.verts.new((x, y1_mm * MM, z0_mm * MM))
        v1 = bm.verts.new((x, y0_mm * MM, z0_mm * MM))
        v2 = bm.verts.new((x, y0_mm * MM, z1_mm * MM))
        v3 = bm.verts.new((x, y1_mm * MM, z1_mm * MM))
    f = bm.faces.new((v0, v1, v2, v3))
    uv_lay = bm.loops.layers.uv.new('UVMap')
    uvs = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for lp, uv in zip(f.loops, uvs):
        lp[uv_lay].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(mat_decal)
    # Prevent floating transparent decal quad from casting any rectangular shadow box onto the metal!
    ob.visible_shadow = False
    ob.visible_diffuse = False
    ob.visible_glossy = False
    return ob
