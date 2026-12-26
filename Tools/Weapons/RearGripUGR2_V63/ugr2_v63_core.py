r"""UGR-2 V6.3 Production Core — Approved Clean Rounded-Rectangular Beveled Trigger Guard ("干净长方形圆角包边护圈")
+ Unified Pure Classic Forged Crescent Trigger ("纯净经典精雕月牙扳机") + 2K/1K Cycles GPU PBR Baker.

Covers ALL 11 Long-Gun Platforms (18 Rifles + 2 FireLance SMs + M249 + PKM + LMG-201 + Saiga 12K + M24 Adv Chassis).
All production source textures save to F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Textures_V63.
"""
import math
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector

import sys
RIFLE_TOOLS = Path(r"D:\FPS3D\FPSGAME\Tools\Weapons\RearGripUGR2_Rifles")
sys.path.insert(0, str(RIFLE_TOOLS))
from step2_build_all18_rifles_blender import L_HW_REAR, L_HW_FRONT, L_Y_REAR, L_R_REAR, sample_tapered_d_2d
from ugr2_cnc_guard_builder_v2 import apply_mount_pts, add_loft_to_bm, smoothstep, quat_to_mat3

TEX_V63_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\RearGripUnifiedStandard_20261225\Textures_V63")
TEX_V63_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# 22 RECEIVER-CALIBRATED CLEAN MATTE V6.3 GUARD PALETTES (ZERO CHALKY HALO!)
# Tuple: (base_rgb, dark_rgb, wear_rgb, rough_base, rough_var, metal_base, grain_scale, grain_amp, wear_str, patina_amp)
# =============================================================================
V63_GUARD_PALETTES = {
    "m4_milspec":         ((0.024,0.025,0.028,1),(0.012,0.013,0.015,1),(0.048,0.050,0.055,1), 0.58,0.05,0.46,1200,0.028,0.11,0.14),
    "m4_frost":           ((0.168,0.232,0.314,1),(0.102,0.150,0.215,1),(0.255,0.322,0.410,1), 0.45,0.04,0.52,1250,0.024,0.09,0.04),
    "energy_billet":      ((0.635,0.662,0.690,1),(0.485,0.512,0.540,1),(0.725,0.750,0.778,1), 0.40,0.035,0.17,1300,0.018,0.06,0.02),
    "hk416_milspec":      ((0.024,0.026,0.029,1),(0.012,0.013,0.015,1),(0.052,0.055,0.060,1), 0.56,0.04,0.50,1220,0.026,0.10,0.10),
    "hk416_silenthunter": ((0.015,0.017,0.020,1),(0.008,0.009,0.011,1),(0.038,0.041,0.046,1), 0.54,0.04,0.48,1300,0.022,0.08,0.06),
    "hk416_hydraulic":    ((0.026,0.028,0.032,1),(0.013,0.014,0.016,1),(0.064,0.068,0.074,1), 0.46,0.04,0.62,1250,0.025,0.12,0.08),
    "m16_milspec":        ((0.028,0.030,0.034,1),(0.014,0.015,0.018,1),(0.058,0.061,0.067,1), 0.56,0.05,0.50,1180,0.030,0.11,0.14),
    "m16_dawn":           ((0.036,0.040,0.048,1),(0.018,0.020,0.025,1),(0.085,0.092,0.105,1), 0.44,0.04,0.62,1300,0.022,0.10,0.05),
    "m16_astral":         ((0.026,0.032,0.048,1),(0.012,0.016,0.026,1),(0.072,0.086,0.118,1), 0.42,0.04,0.64,1320,0.022,0.10,0.04),
    "qbz_factory":        ((0.026,0.027,0.030,1),(0.013,0.014,0.016,1),(0.052,0.055,0.060,1), 0.56,0.04,0.42,1200,0.028,0.09,0.08),
    "qbz_obsidian":       ((0.015,0.016,0.019,1),(0.008,0.009,0.011,1),(0.042,0.045,0.052,1), 0.44,0.04,0.56,1320,0.022,0.09,0.04),
    "qbz_argent":         ((0.235,0.252,0.278,1),(0.138,0.152,0.172,1),(0.365,0.388,0.420,1), 0.40,0.04,0.66,1320,0.022,0.10,0.04),
    "akm_forged":         ((0.022,0.023,0.026,1),(0.011,0.012,0.014,1),(0.056,0.059,0.065,1), 0.54,0.05,0.62,1100,0.032,0.12,0.14),
    "akm_firelance":      ((0.020,0.019,0.022,1),(0.010,0.010,0.012,1),(0.058,0.054,0.056,1), 0.48,0.04,0.64,1200,0.028,0.11,0.10),
    "a762_forged":        ((0.022,0.024,0.027,1),(0.011,0.012,0.014,1),(0.055,0.059,0.066,1), 0.54,0.05,0.60,1150,0.030,0.12,0.12),
    "a762_emrail":        ((0.026,0.028,0.032,1),(0.013,0.014,0.017,1),(0.062,0.068,0.078,1), 0.48,0.04,0.58,1250,0.024,0.10,0.06),
    "a762_amethyst":      ((0.620,0.608,0.680,1),(0.460,0.448,0.520,1),(0.735,0.725,0.795,1), 0.38,0.035,0.18,1320,0.018,0.06,0.02),
    "m249_parksteel":     ((0.025,0.027,0.030,1),(0.013,0.014,0.016,1),(0.056,0.060,0.066,1), 0.56,0.05,0.54,1150,0.030,0.11,0.12),
    "pkm_sovietsteel":    ((0.022,0.024,0.027,1),(0.011,0.012,0.014,1),(0.056,0.059,0.065,1), 0.52,0.05,0.64,1100,0.032,0.12,0.14),
    "lmg201_billet":      ((0.028,0.031,0.036,1),(0.014,0.016,0.019,1),(0.062,0.068,0.076,1), 0.50,0.04,0.54,1220,0.025,0.10,0.08),
    "saiga12k_forged":    ((0.021,0.023,0.026,1),(0.010,0.011,0.013,1),(0.054,0.057,0.064,1), 0.54,0.05,0.60,1150,0.030,0.12,0.12),
    "m24_esr24m_graphite":((0.032,0.035,0.040,1),(0.016,0.018,0.021,1),(0.068,0.074,0.084,1), 0.46,0.04,0.56,1280,0.022,0.10,0.06),
}

# 4 Shared 1K PBR Palettes for the Unified Pure Classic Forged Crescent Trigger (satin forged steel — zero pitch-black mirror cutouts!)
V63_TRIGGER_PALETTES = {
    "trig_dlc_dark":       ((0.052,0.056,0.064,1),(0.024,0.026,0.031,1),(0.145,0.152,0.165,1), 0.43,0.035,0.74,1700,0.018,0.18,0.04),
    "trig_frost_steel":    ((0.165,0.205,0.258,1),(0.082,0.108,0.145,1),(0.350,0.405,0.470,1), 0.41,0.035,0.76,1700,0.016,0.20,0.03),
    "trig_energy_ti":      ((0.072,0.080,0.094,1),(0.034,0.038,0.046,1),(0.265,0.285,0.315,1), 0.42,0.035,0.74,1700,0.016,0.18,0.03),
    "trig_soviet_blued":   ((0.046,0.050,0.058,1),(0.022,0.024,0.029,1),(0.165,0.174,0.188,1), 0.44,0.040,0.76,1600,0.020,0.20,0.05),
}


def eval_catmull_polyline(ctrl: np.ndarray, samples_per_seg: int = 8):
    pts = []
    n = len(ctrl)
    for i in range(n - 1):
        p0 = ctrl[max(0, i - 1)]; p1 = ctrl[i]; p2 = ctrl[i + 1]; p3 = ctrl[min(n - 1, i + 2)]
        for k in range(0 if i == 0 else 1, samples_per_seg + 1):
            t = k / float(samples_per_seg); t2, t3 = t * t, t * t * t
            p = 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0*p0 - 5.0*p1 + 4.0*p2 - p3) * t2 + (-p0 + 3.0*p1 - 3.0*p2 + p3) * t3)
            pts.append(p)
    return np.array(pts, dtype=np.float64)


def sample_rect_bevel_section(hw: float, rad_len: float, c_out: float = 0.060, c_in: float = 0.062):
    """Approved V6.3 Clean Rectangular Beveled Trim ("长方形干净包边"): flat vertical cheeks + crisp 2-step bevels."""
    co = min(c_out, hw * 0.40, rad_len * 0.38)
    ci = min(c_in,  hw * 0.40, rad_len * 0.38)
    a, b = 0.5000, 0.1340
    pts_r = [
        (+hw - co,     0.0),
        (+hw - co * a, co * b),
        (+hw - co * b, co * a),
        (+hw,          co),
        (+hw,          rad_len - ci),
        (+hw - ci * b, rad_len - ci * a),
        (+hw - ci * a, rad_len - ci * b),
        (+hw - ci,     rad_len),
    ]
    pts_l = [(-x, y) for (x, y) in reversed(pts_r)]
    return np.array(pts_r + pts_l, dtype=np.float64)


def _build_v63_shader(name: str, pal: tuple, mode: str):
    mat = bpy.data.materials.new(name); mat.use_nodes = True
    nt = mat.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    c_base, c_dark, c_wear, r_base, r_var, m_base, g_scl, g_amp, w_str, p_amp = pal

    tc = nt.nodes.new("ShaderNodeTexCoord")
    ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 24; ao.inputs["Distance"].default_value = 0.015
    geom = nt.nodes.new("ShaderNodeNewGeometry")

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = float(g_scl)
    n_micro.inputs["Detail"].default_value = 9.0
    n_micro.inputs["Roughness"].default_value = 0.56
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    n_pat = nt.nodes.new("ShaderNodeTexNoise")
    n_pat.inputs["Scale"].default_value = 24.0
    n_pat.inputs["Detail"].default_value = 5.0
    n_pat.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_pat.inputs["Vector"])

    cr_w = nt.nodes.new("ShaderNodeValToRGB")
    cr_w.color_ramp.elements[0].position = 0.522; cr_w.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_w.color_ramp.elements[1].position = 0.595; cr_w.color_ramp.elements[1].color = (w_str, w_str, w_str, 1)
    nt.links.new(geom.outputs["Pointiness"], cr_w.inputs["Fac"])

    cr_ao = nt.nodes.new("ShaderNodeValToRGB")
    cr_ao.color_ramp.elements[0].position = 0.24; cr_ao.color_ramp.elements[0].color = (0, 0, 0, 1)
    cr_ao.color_ramp.elements[1].position = 0.88; cr_ao.color_ramp.elements[1].color = (1, 1, 1, 1)
    nt.links.new(ao.outputs["AO"], cr_ao.inputs["Fac"])

    em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(em.outputs["Emission"], out.inputs["Surface"])

    if mode == "BC":
        m_pat = nt.nodes.new("ShaderNodeMix"); m_pat.data_type = "RGBA"
        m_pat.inputs["A"].default_value = c_base; m_pat.inputs["B"].default_value = c_dark
        mp_mul = nt.nodes.new("ShaderNodeMath"); mp_mul.operation = "MULTIPLY"; mp_mul.inputs[1].default_value = p_amp
        nt.links.new(n_pat.outputs["Fac"], mp_mul.inputs[0])
        nt.links.new(mp_mul.outputs["Value"], m_pat.inputs["Factor"])

        m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"
        m1.inputs["A"].default_value = c_dark
        nt.links.new(m_pat.outputs["Result"], m1.inputs["B"])
        nt.links.new(cr_ao.outputs["Color"], m1.inputs["Factor"])

        m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"
        m2.inputs["B"].default_value = c_wear
        nt.links.new(cr_w.outputs["Color"], m2.inputs["Factor"])
        nt.links.new(m1.outputs["Result"], m2.inputs["A"])
        nt.links.new(m2.outputs["Result"], em.inputs["Color"])
    elif mode == "ORM":
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value = 0.22; mr.inputs["From Max"].default_value = 0.78
        mr.inputs["To Min"].default_value = max(0.14, r_base - r_var); mr.inputs["To Max"].default_value = min(0.86, r_base + r_var)
        nt.links.new(n_micro.outputs["Fac"], mr.inputs["Value"])
        m_r = nt.nodes.new("ShaderNodeMix"); m_r.data_type = "FLOAT"
        m_r.inputs["B"].default_value = max(0.15, r_base - 0.12)
        nt.links.new(cr_w.outputs["Color"], m_r.inputs["Factor"])
        nt.links.new(mr.outputs["Result"], m_r.inputs["A"])
        comb = nt.nodes.new("ShaderNodeCombineColor")
        nt.links.new(cr_ao.outputs["Color"], comb.inputs["Red"])
        nt.links.new(m_r.outputs["Result"], comb.inputs["Green"])
        comb.inputs["Blue"].default_value = m_base
        nt.links.new(comb.outputs["Color"], em.inputs["Color"])
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = g_amp; bump.inputs["Distance"].default_value = 0.00018
        nt.links.new(n_micro.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat


def bake_v63_maps(ob, pal: tuple, tex_key: str, mat_name: str, res: int = 2048, force_rebake: bool = False):
    bc_p  = TEX_V63_DIR / f"T_UGR2_{tex_key}_BC.png"
    orm_p = TEX_V63_DIR / f"T_UGR2_{tex_key}_ORM.png"
    n_p   = TEX_V63_DIR / f"T_UGR2_{tex_key}_N.png"
    info  = {"tex_key": tex_key, "mat_name": mat_name, "bc": str(bc_p), "orm": str(orm_p), "n": str(n_p)}
    if (not force_rebake) and bc_p.exists() and orm_p.exists() and n_p.exists():
        return info

    sc = bpy.context.scene
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "CUDA"; prefs.get_devices()
    for d in prefs.devices: d.use = (d.type != "CPU")
    sc.cycles.samples = 24; sc.cycles.use_denoising = False
    sc.render.bake.margin = 16; sc.render.bake.use_clear = True
    sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.view_settings.exposure = 0.0

    for mode, out_p, cs, btype, is_n in (
        ("BC",  bc_p,  "sRGB",      "EMIT",   False),
        ("ORM", orm_p, "Non-Color", "EMIT",   False),
        ("N",   n_p,   "Non-Color", "NORMAL", True),
    ):
        img = bpy.data.images.new(f"_bk_{tex_key}_{mode}", res, res, alpha=False)
        img.colorspace_settings.name = cs
        mat = _build_v63_shader(f"_bm_{tex_key}_{mode}", pal, mode)
        tn = mat.node_tree.nodes.new("ShaderNodeTexImage"); tn.image = img
        mat.node_tree.nodes.active = tn
        ob.data.materials[0] = mat
        for o in bpy.data.objects: o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob
        if is_n:
            sc.render.bake.normal_space = "TANGENT"
            sc.render.bake.normal_r = "POS_X"; sc.render.bake.normal_g = "NEG_Y"; sc.render.bake.normal_b = "POS_Z"
        bpy.ops.object.bake(type=btype)
        img.filepath_raw = str(out_p); img.file_format = "PNG"; img.save()
        bpy.data.images.remove(img); bpy.data.materials.remove(mat)
    return info


def _ensure_outward_normals_per_island(bm):
    """Mathematically guarantee POSITIVE signed volume (outward normals) on EVERY connected closed component!"""
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    visited = set()
    for f0 in bm.faces:
        if f0 in visited:
            continue
        island = []
        stack = [f0]
        visited.add(f0)
        while stack:
            f = stack.pop()
            island.append(f)
            for e in f.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf)
                        stack.append(nf)
        vol = 0.0
        for f in island:
            vs = [v.co for v in f.verts]
            for k in range(1, len(vs) - 1):
                vol += vs[0].dot(vs[k].cross(vs[k + 1])) / 6.0
        if vol < 0.0:
            bmesh.ops.reverse_faces(bm, faces=island)


def finalize_and_bake(bm, name: str, pal: tuple, tex_key: str, mat_name: str,
                      crease_deg: float = 52.0, res: int = 2048, force_rebake: bool = False):
    _ensure_outward_normals_per_island(bm)
    sharp_edges = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) >= math.radians(crease_deg)]
    if sharp_edges:
        bmesh.ops.split_edges(bm, edges=sharp_edges)
    bmesh.ops.triangulate(bm, faces=list(bm.faces), quad_method="BEAUTY", ngon_method="BEAUTY")

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    me.uv_layers.new(name="UVMap")
    me.materials.append(bpy.data.materials.new(f"_tmp_{tex_key}"))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.update()

    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    for o in bpy.data.objects: o.select_set(False)
    ob.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(52.0), island_margin=0.014, area_weight=0.0, correct_aspect=True, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    tex_info = bake_v63_maps(ob, pal, tex_key, mat_name, res=res, force_rebake=force_rebake)
    me.materials.clear()
    me.materials.append(bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name))
    me.polygons.foreach_set("material_index", [0] * len(me.polygons))
    me.update()
    return ob, tex_info


def build_v63_rectangular_guard(spec: dict, force_rebake: bool = False):
    """Build the APPROVED V6.3 Clean Rounded-Rectangular Beveled Trigger Guard + Receiver Grip-Seat Collar!
    - Dead-level straight bottom rail (2.80 mm crisp thickness), straight vertical front/rear walls, R3.0 mm inner fillets.
    - Rear leg tucked 2.8 mm inside EVERY UGR-2 grip's solid front spine (Y=-0.28, hw=0.80 < 0.94 -> 0.00 mm gap!).
    - Front leg solidly embedded into receiver/magwell with zero Z-overlap.
    - Supports standard AR/Tactical/AK/LMG/Shotgun heights AND M24 Cadex stepped vertical drop (`m24_stepped`).
    """
    mount    = spec["mount"]
    yf       = spec["guard_y_front"]
    z_bot    = spec.get("guard_z_bot", -3.45)
    z_top    = spec.get("guard_z_top", +0.38)
    z_f_top  = spec.get("guard_front_z_top", z_top)  # M24 front chassis underside sits at -1.55!
    hw_bow   = spec.get("bow_hw", 0.68)
    hw_rear  = spec.get("bow_hw_rear", 0.80)         # Strictly narrower than PHANTOM-SL V3.1 & all grips' 0.94 front!
    hw_recv  = spec.get("recv_hw", 1.06)
    hw_mag   = spec.get("mag_hw", 0.86)
    front_embed = spec.get("front_embed", 0.45)

    bm = bmesh.new()
    ym = 0.5 * (0.90 + (yf - 0.85))
    h_span = abs(z_bot)
    # Cleanly scale inner vertical corner radius for shallower guards (e.g. M16A2 H=2.42 cm)
    r_in_v = min(0.62, h_span * 0.24)
    bt_c   = 0.280 if h_span >= 2.8 else 0.265

    if spec.get("m24_stepped", False):
        # M24 先进枪机系统 Independent-Grip Chassis: clean straight stepped vertical rear leg (Z=+0.24..-6.38)
        # + level rectangular winter bottom rail + front leg welding cleanly into M24 Cadex magwell (Z_f_top=-1.55)!
        outer_ctrl = np.array([
            [-0.28, z_top],
            [-0.28, -1.60],
            [-0.28, -3.45],
            [-0.10, -4.40],
            [+0.12, z_bot + 0.16],
            [+0.30, z_bot],
            [+1.40, z_bot],
            [ym,    z_bot],
            [yf - 0.90, z_bot],
            [yf + 0.22, z_bot],
            [yf + 0.42, z_bot + 0.18],
            [yf + 0.44, -3.60],
            [yf + 0.44, z_f_top],
        ], dtype=np.float64)
        inner_ctrl = np.array([
            [+0.48, z_top],
            [+0.38, -1.60],
            [+0.36, -3.45],
            [+0.50, -4.40],
            [+0.68, z_bot + 0.72],
            [+0.96, z_bot + bt_c],
            [+1.85, z_bot + bt_c],
            [ym,    z_bot + bt_c],
            [yf - 1.25, z_bot + bt_c],
            [yf - 0.55, z_bot + bt_c],
            [yf - 0.28, z_bot + 0.72],
            [yf - 0.28, -3.60],
            [yf - 0.42, z_f_top],
        ], dtype=np.float64)
    elif spec.get("m16_forged_ear", False):
        # M16A2 Forged Lower Receiver Arch: rear leg rises cleanly into grip boss (Z=+0.20, behind curved rear arch at Y=+0.69),
        # dead-level rectangular beveled bottom rail (Z=-2.22), front corner locks cleanly INTO M16A2's solid forged magwell
        # roll-pin lug (Y=+6.05..+6.56, Z=-2.22..-1.40) -> ZERO grey stump sticking out into M16A2's curved black arch!
        zf_ear = spec.get("guard_front_z_top", -1.42)
        outer_ctrl = np.array([
            [-0.28, z_top],
            [-0.28, -0.35],
            [-0.28, 0.55 * z_bot],
            [-0.28, z_bot + 0.14],
            [+0.02, z_bot],
            [+0.90, z_bot],
            [ym,    z_bot],
            [yf - 0.85, z_bot],
            [yf + 0.16, z_bot],
            [yf + front_embed, z_bot + 0.12],
            [yf + front_embed + 0.04, 0.5 * (z_bot + zf_ear)],
            [yf + front_embed + 0.04, zf_ear],
        ], dtype=np.float64)
        inner_ctrl = np.array([
            [+0.42, z_top],
            [+0.38, -0.18],
            [+0.34, -0.52],
            [+0.34, z_bot + r_in_v],
            [+0.62, z_bot + bt_c],
            [+1.30, z_bot + bt_c],
            [ym,    z_bot + bt_c],
            [yf - 1.15, z_bot + bt_c],
            [yf - 0.40, z_bot + bt_c],
            [yf - 0.08, z_bot + 0.42],
            [yf - 0.02, 0.5 * (z_bot + zf_ear) + 0.10],
            [yf + 0.06, zf_ear],
        ], dtype=np.float64)
    else:
        outer_ctrl = np.array([
            [-0.28, z_top],
            [-0.28, -0.35],
            [-0.28, 0.5 * z_bot],
            [-0.28, z_bot + 0.14],
            [+0.02, z_bot],
            [+0.88, z_bot],
            [ym,    z_bot],
            [yf - 0.85, z_bot],
            [yf + 0.24, z_bot],
            [yf + front_embed, z_bot + 0.14],
            [yf + front_embed + 0.04, 0.5 * z_bot],
            [yf + front_embed + 0.04, -0.30],
            [yf + front_embed + 0.04, z_f_top],
        ], dtype=np.float64)
        inner_ctrl = np.array([
            [+0.48, z_top],
            [+0.44, -0.18],
            [+0.34, -min(0.62, h_span * 0.22)],
            [+0.34, z_bot + r_in_v],
            [+0.62, z_bot + bt_c],
            [+1.30, z_bot + bt_c],
            [ym,    z_bot + bt_c],
            [yf - 1.20, z_bot + bt_c],
            [yf - 0.52, z_bot + bt_c],
            [yf - 0.24, z_bot + r_in_v],
            [yf - 0.24, -min(0.62, h_span * 0.22)],
            [yf - 0.38, -0.18],
            [yf - 0.42, z_f_top],
        ], dtype=np.float64)

    out_pts = eval_catmull_polyline(outer_ctrl, samples_per_seg=8)
    in_pts  = eval_catmull_polyline(inner_ctrl, samples_per_seg=8)
    rings = []
    for i in range(len(out_pts)):
        po = out_pts[i]; pi = in_pts[i]
        zmid = 0.5 * (po[1] + pi[1])
        w_rear  = (1.0 - smoothstep(0.18, 1.50, po[0])) * smoothstep(z_bot - 0.25, z_bot + 0.85, po[1])
        w_heel  = (1.0 - smoothstep(0.08, 1.30, po[0])) * (1.0 - w_rear)
        w_front = smoothstep(yf - 1.20, yf + 0.25, po[0]) * smoothstep(z_bot - 0.20, -0.50, po[1])
        w_top   = smoothstep(-0.50, +0.18, zmid)

        hw = hw_bow + (hw_rear - hw_bow) * w_rear
        hw = hw + (0.75 - hw) * w_heel * 0.85
        hw = max(hw, hw_bow + (hw_mag - hw_bow) * w_front)
        hw = max(hw, hw_bow + (hw_recv - hw_bow) * w_top)
        # Keep buried rear leg strictly narrower than PHANTOM-SL V3.1 & all grips' 18.8 mm front wall!
        if po[0] < 0.05 and zmid < -0.45:
            hw = min(hw, hw_rear)

        v_rad = pi - po
        rad_len = max(float(np.linalg.norm(v_rad)), 0.15)
        e_rad = v_rad / rad_len
        sec = sample_rect_bevel_section(hw=hw, rad_len=rad_len, c_out=0.060, c_in=0.062)
        pts_3d = np.zeros((len(sec), 3), dtype=np.float64)
        pts_3d[:, 0] = sec[:, 0]
        yz = po[None, :] + sec[:, 1:2] * e_rad[None, :]
        pts_3d[:, 1] = yz[:, 0]; pts_3d[:, 2] = yz[:, 1]
        rings.append([tuple(p) for p in apply_mount_pts(pts_3d, mount)])
    add_loft_to_bm(bm, rings, mat_tag=0, cap_ends=True)

    # Clean Receiver-to-Grip Concave Seat Collar (bridges receiver underside onto EXACT UGR-2 Tapered-D top deck!)
    if spec.get("add_seat_collar", True):
        ch = spec.get("collar_h", 0.34)
        hw_cr = spec.get("collar_top_hw_r", hw_recv)
        hw_cf = spec.get("collar_top_hw_f", hw_recv)
        yr_t  = spec.get("collar_top_yr", L_Y_REAR - 0.08)
        rings_c = []
        for t_z in (0.0, 0.16, 0.36, 0.62, 0.84, 1.0):
            fl = t_z * t_z
            zc = -0.04 + (ch + 0.04) * t_z
            hwr = (L_HW_REAR + 0.008) + (hw_cr - (L_HW_REAR + 0.008)) * fl
            hwf = (L_HW_FRONT + 0.008) + (hw_cf - (L_HW_FRONT + 0.008)) * fl
            yr  = (L_Y_REAR - 0.015) + (yr_t - (L_Y_REAR - 0.015)) * fl
            yf_c = +0.06 + 0.12 * fl
            xy = sample_tapered_d_2d(44, hw_rear=hwr, hw_front=hwf, y_rear=yr, y_front=yf_c,
                                     r_front=0.07, r_rear=min(hwr * 0.985, L_R_REAR + 0.06 * fl))
            rings_c.append([tuple(p) for p in apply_mount_pts(np.column_stack([xy[:,0], xy[:,1], np.full(len(xy), zc)]), mount)])
        add_loft_to_bm(bm, rings_c, mat_tag=0, cap_ends=True)

    # Optional rear-tang fairing (e.g. M4A1 Energy 45-deg rear bevel, M4A1 Frost rear bevel)
    tang_cfg = spec.get("rear_tang_fairing")
    if tang_cfg:
        sp_out = eval_catmull_polyline(np.array(tang_cfg["spine_yz"], dtype=np.float64), samples_per_seg=6)
        sp_in  = eval_catmull_polyline(np.array(tang_cfg["inner_yz"], dtype=np.float64), samples_per_seg=6)
        hw_s   = np.interp(np.linspace(0, 1, len(sp_out)), np.linspace(0, 1, len(tang_cfg["hw"])), tang_cfg["hw"])
        rings_t = []
        for i in range(len(sp_out)):
            po = sp_out[i]; pi = sp_in[i]; hwi = float(hw_s[i])
            v_r = pi - po; rl = max(float(np.linalg.norm(v_r)), 0.12); er = v_r / rl
            angs = np.linspace(-0.5 * math.pi, 0.5 * math.pi, 18)
            xs_all = np.concatenate([hwi * np.sin(angs), [hwi * 0.85, -hwi * 0.85]])
            sr_all = np.concatenate([rl * (1.0 - np.cos(angs)) * 0.45, [rl, rl]])
            pts_3d = np.zeros((len(xs_all), 3), dtype=np.float64)
            pts_3d[:, 0] = xs_all
            yz = po[None, :] + sr_all[:, None] * er[None, :]
            pts_3d[:, 1] = yz[:, 0]; pts_3d[:, 2] = yz[:, 1]
            rings_t.append([tuple(p) for p in apply_mount_pts(pts_3d, mount)])
        add_loft_to_bm(bm, rings_t, mat_tag=0, cap_ends=True)

    # Optional upper receiver floor bridge (e.g. PKM receiver floor at Z=+0.90) bridging cleanly from Z=+0.02..+upper_bridge_h!
    # NOTE: Legacy `seal_ceiling` floating horizontal bar was permanently removed (caused mid-air bars on M16A2/LMG-201).
    bridge_h = spec.get("upper_bridge_h", 0.0)
    if bridge_h > 0.05:
        for sgn in (-1.0, +1.0):
            rings_br = []
            for ys in (-0.15, 0.35, yf - 0.35, yf + 0.22):
                sec_b = np.array([
                    (sgn * 0.38, ys, bridge_h + 0.14), (sgn * 0.38, ys, +0.04),
                    (sgn * 0.44, ys, +0.01), (sgn * 1.02, ys, +0.01),
                    (sgn * 1.06, ys, +0.08), (sgn * 1.06, ys, bridge_h + 0.14),
                ], dtype=np.float64)
                if sgn < 0: sec_b = sec_b[::-1]
                rings_br.append([tuple(p) for p in apply_mount_pts(sec_b, mount)])
            add_loft_to_bm(bm, rings_br, mat_tag=0, cap_ends=True)

    pal = V63_GUARD_PALETTES[spec["guard_style"]]
    return finalize_and_bake(
        bm, f"_v63_guard_{spec['key']}", pal, spec["tex_key"], spec["mat_name"],
        crease_deg=52.0, res=2048, force_rebake=force_rebake,
    )


def build_v63_crescent_trigger(spec: dict, force_rebake: bool = False):
    """Build the APPROVED V6.3 Pure Classic Forged Crescent Trigger ("纯净经典月牙扳机") in mount-local space!
    - Automatically maps through `mount` (handles M249 -5° cant, M4A1 0.94/0.90 scale, M16A2 shallower window, etc.!).
    - Zero gimmicks, pure unbroken forged crescent silhouette, crowned finger pad, crisp 0.45 mm 2-step bevels,
      silky 3D rounded teardrop lower crescent tip.
    - Uses ONE of 4 shared 1K PBR trigger palettes (`trig_dlc_dark` / `trig_frost_steel` / `trig_energy_ti` / `trig_soviet_blued`).
    """
    mount  = spec["mount"]
    tcfg   = spec["trigger_cfg"]
    xc     = tcfg.get("x_c", 0.0)
    yc     = tcfg["y_c"]
    z_top  = tcfg.get("z_top", +0.42)
    z_tip  = tcfg.get("z_tip", -2.68)
    h      = max(1.60, z_top - z_tip)
    # Proportionally scale crescent depth slightly for shallower windows (e.g. M16A2 h=2.17 vs M4 h=3.10)
    sc_y   = min(1.0, max(0.76, h / 3.00))

    front_ctrl = np.array([
        [yc + 0.40 * sc_y, z_top],
        [yc + 0.24 * sc_y, z_top - 0.20 * h],
        [yc - 0.04 * sc_y, z_top - 0.42 * h],
        [yc - 0.19 * sc_y, z_top - 0.65 * h],  # Deepest ergonomic concave crescent belly
        [yc - 0.05 * sc_y, z_top - 0.85 * h],
        [yc + 0.29 * sc_y, z_tip],             # Sweeping crescent lower cusp
    ], dtype=np.float64)

    back_ctrl = np.array([
        [yc - 0.20 * sc_y, z_top],             # 6.0 mm solid upper neck
        [yc - 0.33 * sc_y, z_top - 0.20 * h],  # 5.7 mm upper exit
        [yc - 0.54 * sc_y, z_top - 0.42 * h],  # 5.0 mm mid-upper arch
        [yc - 0.63 * sc_y, z_top - 0.65 * h],  # 4.4 mm athletic mid-blade
        [yc - 0.43 * sc_y, z_top - 0.86 * h],  # 3.8 mm tapered lower crescent
        [yc + 0.04 * sc_y, z_tip - 0.08 * sc_y], # 2.6 mm crisp lower cusp
    ], dtype=np.float64)

    f_pts = eval_catmull_polyline(front_ctrl, samples_per_seg=12)
    b_pts = eval_catmull_polyline(back_ctrl,  samples_per_seg=12)

    pf_end, pb_end = f_pts[-1], b_pts[-1]
    t_dir = (f_pts[-1] - f_pts[-2]) + (b_pts[-1] - b_pts[-2])
    t_dir /= max(float(np.linalg.norm(t_dir)), 1e-6)
    mid_end = 0.5 * (pf_end + pb_end); half_c = 0.5 * (pf_end - pb_end)
    tip_f, tip_b, tip_w = [], [], []
    for adv, sc_c, sc_w in ((0.045*sc_y, 0.78, 0.86), (0.085*sc_y, 0.46, 0.58), (0.112*sc_y, 0.16, 0.22)):
        c_pt = mid_end + t_dir * adv
        tip_f.append(c_pt + half_c * sc_c)
        tip_b.append(c_pt - half_c * sc_c)
        tip_w.append(sc_w)

    all_f = np.vstack([f_pts, np.array(tip_f)])
    all_b = np.vstack([b_pts, np.array(tip_b)])
    n_main = len(f_pts)
    hw_top, hw_tip = 0.275, 0.220
    a, b = 0.5000, 0.1340

    bm = bmesh.new()
    rings = []
    for i in range(len(all_f)):
        u = min(1.0, i / float(n_main - 1))
        pf = all_f[i]; pb = all_b[i]
        w_sc = 1.0 if i < n_main else tip_w[i - n_main]
        hw = (hw_top * (1.0 - smoothstep(0.15, 0.96, u)) + hw_tip * smoothstep(0.15, 0.96, u)) * w_sc
        v_fb = pf - pb; chord = max(float(np.linalg.norm(v_fb)), 0.04); e_fb = v_fb / chord
        cf = min(0.046 * w_sc, hw * 0.30, chord * 0.26)
        cb = min(0.046 * w_sc, hw * 0.30, chord * 0.26)
        crown = 0.032 * w_sc
        sec_r = [
            (0.0,         -0.010 * w_sc),
            (+hw - cb,     0.0),
            (+hw - cb * a, cb * b),
            (+hw - cb * b, cb * a),
            (+hw,          cb),
            (+hw,          chord - cf),
            (+hw - cf * b, chord - cf * a),
            (+hw - cf * a, chord - cf * b),
            (+hw - cf,     chord),
            (+hw * 0.45,   chord + crown * 0.78),
            (0.0,          chord + crown),
        ]
        sec_l = [(-x, s) for (x, s) in reversed(sec_r[1:-1])]
        sec = np.array(sec_r + sec_l, dtype=np.float64)
        pts_loc = np.zeros((len(sec), 3), dtype=np.float64)
        pts_loc[:, 0] = xc + sec[:, 0]
        yz = pb[None, :] + sec[:, 1:2] * e_fb[None, :]
        pts_loc[:, 1] = yz[:, 0]; pts_loc[:, 2] = yz[:, 1]
        rings.append([tuple(p) for p in apply_mount_pts(pts_loc, mount)])
    add_loft_to_bm(bm, rings, mat_tag=0, cap_ends=True)

    tpal_key = tcfg.get("pal", "trig_dlc_dark")
    tmat_name = f"MI_UGR2_Trig_{tpal_key.replace('trig_', '')}"
    return finalize_and_bake(
        bm, f"_v63_trig_{spec['key']}", V63_TRIGGER_PALETTES[tpal_key], tpal_key, tmat_name,
        crease_deg=54.0, res=1024, force_rebake=force_rebake,
    )
