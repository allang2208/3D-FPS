"""Blender 5.1 V6 Horizontal 2x1 Cast Sulfur Cake ('硫磺饼') Redesign + 768x384 RGBA Icon & GoldIngot Comparison.

Unmistakably differentiated from metallic rectangular `goldIngot` on THREE independent visual axes:
  1. SILHOUETTE: Twin horizontally nested ROUND cast brimstone cake discs ('圆饼', Pane di Zolfo)
     + 4 tiny brittle loose brimstone crumbs (total footprint ~24.2 x 13.0 x 6.8 cm -> natural 2x1 horizontal!).
     ZERO rectangular bullion bar silhouette!
  2. COLOR TEMPERATURE: Cool vivid acid-lemon / canary-sulfur yellow (#dce814 / #f2fb4e / #8e9808),
     sharply separated from goldIngot's warm amber-orange metallic gold (#d89e28).
  3. PBR SURFACE MATERIAL: 100% non-metallic dry chalky-crystalline porous mineral (Metallic=0.0,
     Roughness=0.76..0.92, Specular IOR Level=0.16, fine brittle mineral powder micro-grain & chipped shoulder).
"""
from __future__ import annotations

import math
import random
import shutil
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

CAKE_DIR  = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Items\Smelting")
REV_DIR   = Path(r"F:\FPSGAMEData\ArtReviews\SulfurMine_R1")
ICONS_DIR = Path(r"D:\FPS3D\FPSGAME\Content\ColdSteelData\Icons")
ICON_PATH = ICONS_DIR / "sulfurCake.png"
CAKE_DIR.mkdir(parents=True, exist_ok=True)
REV_DIR.mkdir(parents=True, exist_ok=True)


def srgb(hex_s: str, a: float = 1.0):
    hex_s = hex_s.lstrip("#")
    r, g, b = [int(hex_s[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    def f(v): return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b), a)


def configure_cycles(sc, samples=80, transparent=True, res_x=768, res_y=384):
    sc.render.engine = "CYCLES"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for dt in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = dt
                prefs.get_devices()
                if any(d.type == dt for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = (d.type == dt)
                    sc.cycles.device = "GPU"
                    break
            except Exception:
                pass
    except Exception:
        pass
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.view_settings.view_transform = "AgX"


def add_round_brimstone_cake(
    bm: bmesh.types.BMesh,
    center: Vector,
    rot_euler: tuple[float, float, float],
    r_bot: float = 0.062,
    r_top: float = 0.055,
    height: float = 0.048,
    seed: int = 101,
    chip_angle_deg: float = -135.0,
    chip_depth: float = 0.014,
):
    """Build one sculpted circular cast brimstone cake disc with concave poured cooling dimple,
    pressed foundry rim, subtle brittle fracture fissure, and a crisp chipped crystalline shoulder!
    """
    rng = random.Random(seed)
    n_seg = 48
    chip_ang = math.radians(chip_angle_deg)
    crack_ang = math.radians(chip_angle_deg + 115.0)
    xf = Matrix.Translation(center) @ Euler(rot_euler, "XYZ").to_matrix().to_4x4()

    # Outer wall profile (7 vertical bands from flat cast base to slightly chamfered top rim)
    wall_prof = [
        (0.000, r_bot * 0.960),
        (0.004, r_bot * 1.000),
        (0.015, r_bot * 0.988),
        (0.028, (r_bot * 0.55 + r_top * 0.45)),
        (0.040, r_top * 1.020),
        (0.045, r_top * 1.000),
        (height, r_top * 0.935),
    ]

    def deform_pt(ang: float, rad: float, z: float, is_top_region: bool, rf: float = 1.0) -> Vector:
        # Organic hand-poured mold irregularity + crystalline grain along rim
        wobble = (
            0.0012 * math.sin(ang * 3.0 + seed * 0.7)
            + 0.0008 * math.cos(ang * 7.0 - seed * 1.3)
            + 0.0005 * math.sin(ang * 13.0 + z * 110.0)
        ) * min(1.0, rf * 1.15)
        r_out = rad + wobble
        z_out = z
        # Crisp brittle mineral chip ONLY on outer upper shoulder (rf >= 0.70 -> zero inner-medallion distortion!)
        da = abs((ang - chip_ang + math.pi) % math.tau - math.pi)
        if rf >= 0.70 and da < 0.44 and z > height * 0.48:
            t_ang = 1.0 - da / 0.44
            t_z = (z - height * 0.48) / (height * 0.52)
            t_r = (rf - 0.70) / 0.30
            facet = 0.80 + 0.20 * math.sin(ang * 29.0 + z * 180.0)
            bite = chip_depth * (t_ang ** 1.35) * (t_z ** 0.9) * t_r * facet
            r_out -= bite
            z_out -= bite * 0.38
        # Fine radial cooling hairline fissure ONLY across outer cast ring (rf >= 0.65)
        dc = abs((ang - crack_ang + math.pi) % math.tau - math.pi)
        if rf >= 0.65 and dc < 0.075 and is_top_region:
            t_c = 1.0 - dc / 0.075
            z_out -= 0.0020 * (t_c ** 1.5) * ((rf - 0.65) / 0.35)
        return Vector((math.cos(ang) * r_out, math.sin(ang) * r_out, z_out))

    rings = []
    for iz, (zv, rv) in enumerate(wall_prof):
        row = []
        for k in range(n_seg):
            ang = k * math.tau / n_seg
            p = deform_pt(ang, rv, zv, iz >= 5)
            row.append(bm.verts.new(xf @ p))
        rings.append(row)

    for iz in range(len(rings) - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((rings[iz][k], rings[iz][kn], rings[iz + 1][kn], rings[iz + 1][k]))
            f.smooth = (iz not in (0, len(rings) - 2))

    # Flat bottom cap
    v_bot = bm.verts.new(xf @ Vector((0.0, 0.0, 0.0)))
    for k in range(n_seg):
        kn = (k + 1) % n_seg
        f = bm.faces.new((rings[0][kn], rings[0][k], v_bot))
        f.smooth = False

    # Top poured-cake dish profile: crisp beveled rim -> dark recessed solidification ring ->
    # clean flat pressed inner medallion with subtle radial cooling texture (ZERO center pinch!)
    top_prof = [
        (0.86, -0.0004),   # crisp outer lip inner edge
        (0.76, -0.0068),   # deeper circular poured shrinkage groove (crisp AO ring!)
        (0.64, -0.0072),   # groove floor
        (0.54, -0.0018),   # raised circular cast medallion shoulder
        (0.46, -0.0012),   # flat medallion top outer ring
        (0.24, -0.0016),   # flat medallion inner ring
    ]
    top_rings = [rings[-1]]
    for rf, dz in top_prof:
        row = []
        for k in range(n_seg):
            ang = k * math.tau / n_seg
            p = deform_pt(ang, r_top * 0.94 * rf, height + dz, True, rf=rf)
            p.z += 0.0004 * math.sin(ang * 5.0 + rf * 14.0 + seed) + 0.00025 * math.cos(ang * 11.0 - rf * 20.0)
            row.append(bm.verts.new(xf @ p))
        top_rings.append(row)

    for ri in range(len(top_rings) - 1):
        for k in range(n_seg):
            kn = (k + 1) % n_seg
            f = bm.faces.new((top_rings[ri][k], top_rings[ri][kn], top_rings[ri + 1][kn], top_rings[ri + 1][k]))
            f.smooth = (ri in (2,))

    f_cap = bm.faces.new(top_rings[-1])
    f_cap.smooth = False
    bmesh.ops.triangulate(bm, faces=[f_cap])


def add_sulfur_crumb(bm: bmesh.types.BMesh, center: Vector, radii: tuple[float, float, float], seed: int):
    """Tiny brittle angular mineral sulfur chip beside the cast cakes."""
    rng = random.Random(seed)
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    verts = ret["verts"]
    for v in verts:
        p = v.co
        # Sharp brittle mineral cleavage facets
        n = 1.0 + 0.24 * math.sin(p.x * 5.3 + seed) * math.cos(p.y * 4.7 - seed) + 0.14 * math.sin(p.z * 6.1)
        x = p.x * radii[0] * n
        y = p.y * radii[1] * n
        z = max(-radii[2] * 0.35, p.z * radii[2] * n)  # flat resting bottom
        v.co = center + Vector((x, y, z + radii[2] * 0.35))
    for f in {f for v in verts for f in v.link_faces}:
        f.smooth = False


def ensure_box_uv(obj, scale_m: float = 0.20):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_l = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if az >= ax and az >= ay:
                u, v = co.x / scale_m, co.y / scale_m
            elif ax >= ay:
                u, v = co.y / scale_m, co.z / scale_m
            else:
                u, v = co.x / scale_m, co.z / scale_m
            lp[uv_l].uv = (u, v)
    bm.to_mesh(obj.data)
    bm.free()


def bake_bvhtree_ao_vcol(obj, ao_dist: float = 0.055):
    bm_bvh = bmesh.new()
    bm_bvh.from_mesh(obj.data)
    bvh = BVHTree.FromBMesh(bm_bvh)
    bm_bvh.free()

    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    n_rays = 28
    for i in range(n_rays):
        z = 1.0 - (2.0 * i + 1.0) / n_rays
        r = math.sqrt(max(0.0, 1.0 - z * z))
        th = ga * i
        dirs.append(Vector((r * math.cos(th), r * math.sin(th), z)))

    me = obj.data
    if "Col" not in me.color_attributes:
        me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    col_attr = me.color_attributes["Col"]
    v_cols = []
    for v in me.vertices:
        wp, wn = v.co, v.normal.normalized()
        hits = tested = 0
        for d in dirs:
            if d.dot(wn) < 0.06:
                continue
            tested += 1
            if bvh.ray_cast(wp + wn * 0.0012, d, ao_dist)[0] is not None:
                hits += 1
        ao = 1.0 - 0.72 * (hits / max(tested, 1))
        up_m = max(0.0, min(1.0, (wn.z + 0.15) / 1.15))
        v_cols.append((ao, up_m, 1.0, 1.0))
    for poly in me.polygons:
        for li in poly.loop_indices:
            col_attr.data[li].color = v_cols[me.loops[li].vertex_index]
    me.update()


def build_horizontal_sulfur_cake():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    bm = bmesh.new()

    # Cake 1 (Left, flat-seated on Z=0 plane — crisp 2:1 horizontal fill!)
    add_round_brimstone_cake(
        bm,
        center=Vector((-0.071, -0.004, 0.000)),
        rot_euler=(0.0, 0.0, math.radians(14.0)),
        r_bot=0.066,
        r_top=0.059,
        height=0.042,
        seed=101,
        chip_angle_deg=-130.0,
        chip_depth=0.015,
    )
    # Cake 2 (Right, ALSO 100% flat-seated on Z=0 plane beside Cake 1 -> ZERO tilt/lift, clean 2:1 horizontal pair!)
    add_round_brimstone_cake(
        bm,
        center=Vector((+0.070, +0.005, 0.000)),
        rot_euler=(0.0, 0.0, math.radians(-32.0)),
        r_bot=0.064,
        r_top=0.057,
        height=0.040,
        seed=202,
        chip_angle_deg=-48.0,
        chip_depth=0.014,
    )
    # 4 Loose brittle angular brimstone mineral chips flat on Z=0 along the front rim
    add_sulfur_crumb(bm, Vector((-0.118, -0.046, 0.000)), (0.013, 0.010, 0.008), seed=301)
    add_sulfur_crumb(bm, Vector((-0.004, -0.048, 0.000)), (0.016, 0.011, 0.009), seed=302)
    add_sulfur_crumb(bm, Vector((+0.020, -0.044, 0.000)), (0.010, 0.008, 0.006), seed=303)
    add_sulfur_crumb(bm, Vector((+0.122, -0.038, 0.000)), (0.012, 0.009, 0.007), seed=304)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SulfurCake")
    bm.to_mesh(me)
    bm.free()

    obj = bpy.data.objects.new("SM_SulfurCake", me)
    sc.collection.objects.link(obj)
    ensure_box_uv(obj, 0.18)
    bake_bvhtree_ao_vcol(obj, ao_dist=0.055)

    # UNMISTAKABLE COOL LEMON-SULFUR CHALKY MATTE MINERAL SHADER (ZERO metallic sheen, ZERO warm gold amber!)
    mat = bpy.data.materials.new("MI_sulfurCake")
    mat.use_nodes = True
    nt = mat.node_tree
    nodes, links = nt.nodes, nt.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs[0], out.inputs[0])

    tc = nodes.new("ShaderNodeTexCoord")
    mp = nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (22.0, 22.0, 22.0)
    links.new(tc.outputs["Object"], mp.inputs[0])

    n_macro = nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 3.2
    n_macro.inputs["Detail"].default_value = 10.0
    n_macro.inputs["Roughness"].default_value = 0.72
    links.new(mp.outputs[0], n_macro.inputs["Vector"])

    n_fine = nodes.new("ShaderNodeTexVoronoi")
    n_fine.feature = "F1"
    n_fine.inputs["Scale"].default_value = 34.0
    links.new(mp.outputs[0], n_fine.inputs["Vector"])

    n_chalk = nodes.new("ShaderNodeTexNoise")
    n_chalk.inputs["Scale"].default_value = 28.0
    n_chalk.inputs["Detail"].default_value = 8.0
    n_chalk.inputs["Roughness"].default_value = 0.85
    links.new(mp.outputs[0], n_chalk.inputs["Vector"])

    vcol = nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    sep_vc = nodes.new("ShaderNodeSeparateColor")
    links.new(vcol.outputs["Color"], sep_vc.inputs["Color"])

    # Vivid saturated pure elemental canary-lemon sulfur palette (ZERO matcha-green cast, ZERO warm orange-gold!)
    cr = nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.16
    cr.color_ramp.elements[0].color = srgb("8c8808")   # deep crisp mineral ochre-lemon crevice
    e1 = cr.color_ramp.elements.new(0.48)
    e1.color = srgb("e5e014")                          # pure vivid elemental canary-lemon sulfur
    cr.color_ramp.elements[1].position = 0.86
    cr.color_ramp.elements[1].color = srgb("faf648")   # bright crystalline chalky sulfur peak
    links.new(n_macro.outputs["Fac"], cr.inputs["Fac"])

    # Subtle powdery brimstone edge flecks (kept crisp & saturated, zero white wash!)
    chalk_mix = nodes.new("ShaderNodeMix")
    chalk_mix.data_type = "RGBA"
    chalk_mix.blend_type = "MIX"
    chalk_ramp = nodes.new("ShaderNodeMapRange")
    chalk_ramp.inputs["From Min"].default_value = 0.62
    chalk_ramp.inputs["From Max"].default_value = 0.88
    chalk_ramp.inputs["To Min"].default_value = 0.0
    chalk_ramp.inputs["To Max"].default_value = 0.16
    links.new(n_chalk.outputs["Fac"], chalk_ramp.inputs["Value"])
    links.new(chalk_ramp.outputs["Result"], chalk_mix.inputs["Factor"])
    links.new(cr.outputs["Color"], chalk_mix.inputs["A"])
    chalk_mix.inputs["B"].default_value = srgb("f2f658")

    # Strong crevice AO darkening so pouring rings, overlap seam & chipped mineral shoulder pop cleanly
    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.94
    links.new(chalk_mix.outputs["Result"], ao_mix.inputs["A"])
    ao_ramp = nodes.new("ShaderNodeMapRange")
    ao_ramp.inputs["From Min"].default_value = 0.42
    ao_ramp.inputs["From Max"].default_value = 1.00
    ao_ramp.inputs["To Min"].default_value = 0.22
    ao_ramp.inputs["To Max"].default_value = 1.02
    links.new(sep_vc.outputs["Red"], ao_ramp.inputs["Value"])
    links.new(ao_ramp.outputs["Result"], ao_mix.inputs["B"])
    links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # 100% Dry Matte Chalky-Crystalline Mineral (Roughness 0.78..0.94, Metallic 0.0, low Specular 0.15!)
    rgh_map = nodes.new("ShaderNodeMapRange")
    rgh_map.inputs["From Min"].default_value = 0.18
    rgh_map.inputs["From Max"].default_value = 0.82
    rgh_map.inputs["To Min"].default_value = 0.78
    rgh_map.inputs["To Max"].default_value = 0.94
    links.new(n_chalk.outputs["Fac"], rgh_map.inputs["Value"])
    links.new(rgh_map.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.15

    # Crisp granular crystalline-powder mineral surface bump
    m_v = nodes.new("ShaderNodeMath"); m_v.operation = "MULTIPLY"; m_v.inputs[1].default_value = 0.55
    links.new(n_fine.outputs["Distance"], m_v.inputs[0])
    mix_b = nodes.new("ShaderNodeMath"); mix_b.operation = "ADD"
    links.new(n_chalk.outputs["Fac"], mix_b.inputs[0])
    links.new(m_v.outputs[0], mix_b.inputs[1])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.68
    bump.inputs["Distance"].default_value = 0.0044
    links.new(mix_b.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.append(mat)

    # Save horizontal .blend + export LOD0 & LOD1 FBX (lying naturally horizontal on X=long axis!)
    blend_cake = CAKE_DIR / "SM_SulfurCake.blend"
    fbx_lod0   = CAKE_DIR / "SM_SulfurCake.fbx"
    fbx_lod1   = CAKE_DIR / "SM_SulfurCake_LOD1.fbx"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_cake))

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_lod0), use_selection=True, global_scale=1.0,
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y", axis_up="Z", use_mesh_modifiers=True,
        mesh_smooth_type="FACE", colors_type="SRGB", object_types={"MESH"}, add_leaf_bones=False,
    )
    mod = obj.modifiers.new("Dec", "DECIMATE")
    mod.ratio = 0.45
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_lod1), use_selection=True, global_scale=1.0,
        apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y", axis_up="Z", use_mesh_modifiers=True,
        mesh_smooth_type="FACE", colors_type="SRGB", object_types={"MESH"}, add_leaf_bones=False,
    )
    obj.modifiers.remove(mod)

    pts_w = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    sx = (max(p.x for p in pts_w) - min(p.x for p in pts_w)) * 100.0
    sy = (max(p.y for p in pts_w) - min(p.y for p in pts_w)) * 100.0
    sz = (max(p.z for p in pts_w) - min(p.z for p in pts_w)) * 100.0
    print(f"[V6-CAKE] Exported horizontal SM_SulfurCake ({len(obj.data.polygons):,} polys) size=({sx:.1f}, {sy:.1f}, {sz:.1f}) cm", flush=True)

    # Render Crisp 768x384 (2x1 Horizontal Landscape) AgX Transparent-BG Icon matching goldIngot/copperIngot!
    # Clean level 3/4 view (~38 deg elevation, 0 deg roll!) so BOTH flat-seated cakes rest dead-level on the plane!
    obj.rotation_euler = (math.radians(38.0), 0.0, math.radians(-5.0))
    bpy.context.view_layer.update()

    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = 0.5 * (bmin + bmax)

    configure_cycles(sc, samples=80, transparent=True, res_x=768, res_y=384)
    sc.view_settings.exposure = -0.45
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    w = bpy.data.worlds.new("CakeIconWorldV6")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    wo = w.node_tree.nodes.new("ShaderNodeOutputWorld")
    wb = w.node_tree.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.10, 0.12, 0.14, 1.0)
    wb.inputs["Strength"].default_value = 0.28
    w.node_tree.links.new(wb.outputs[0], wo.inputs[0])

    # Crisp directional raking mineral lighting -> strong relief across pouring groove, chipped rim & crumbs!
    for lname, loc, energy, sx_l, sy_l, col in [
        ("KeyUpperLeft",  ctr + Vector((-0.56, -0.42,  0.34)), 24.0, 0.28, 0.22, (0.98, 1.00, 0.94)),
        ("FillRight",     ctr + Vector((+0.68, -0.30,  0.12)),  5.5, 0.44, 0.34, (0.80, 0.88, 1.00)),
        ("RimBackTop",    ctr + Vector((+0.14, +0.58,  0.36)), 18.0, 0.48, 0.16, (0.98, 1.00, 0.92)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.energy = energy; ld.size = sx_l; ld.size_y = sy_l; ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    span_x = float(bmax.x - bmin.x)
    span_z = float(bmax.z - bmin.z)
    cd.ortho_scale = max(span_x / 0.91, (span_z * 2.0) / 0.89)
    co = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(co)
    co.location = ctr + Vector((0.0, -0.80, 0.0))
    co.rotation_euler = (ctr - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co

    sc.render.filepath = str(ICON_PATH)
    bpy.ops.render.render(write_still=True)
    shutil.copy2(ICON_PATH, REV_DIR / "V6_SulfurCake_Icon_768x384.png")
    print(f"[V6-CAKE-ICON] Rendered horizontal 768x384 RGBA -> {ICON_PATH}", flush=True)


if __name__ == "__main__":
    build_horizontal_sulfur_cake()
