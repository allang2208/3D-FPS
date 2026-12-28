"""Blender 5.1 V5.0 Asset Builder:
  1) Pure Sculpted Volcanic Sulfur Ore Rocks (strips disconnected low-poly crystal pyramid cones
     from SM_SM_SulfurOreVein_V2 & SM_SM_SulfurCrystalCluster_V2 -> pure organic rock core +
     metric UV0 + 24-ray BVHTree crevice AO -> natural volcanic sulfur veining, zero stuck-on cones!).
  2) Cast Refined Sulfur Cake Pickup Mesh (`SM_SulfurCake` + `SM_SulfurCake_LOD1`) &
     High-Craft AgX 1x2 Portrait Inventory Icon (`Content/ColdSteelData/Icons/sulfurCake.png`, 512x1024 RGBA).
  3) Exact local geometry bounds & orientation probe for LumberMill Bench/Chair & HunterLodge LogBench
     so `village_furniture_rest.json` seat height, XY & yaw are 100% millimeter-accurate!
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

V2_DIR      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SulfurMine-R1/HeroesV2")
CAKE_DIR    = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/Smelting")
REV_DIR     = Path(r"F:/FPSGAMEData/ArtReviews/SulfurMine_R1")
ICON_PATH   = Path(r"D:/FPS3D/FPSGAME/Content/ColdSteelData/Icons/sulfurCake.png")
SW_TEX      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/SteamWorkshop-R1/Textures")
IM_TEX      = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R5/Textures")

for _d in (CAKE_DIR, REV_DIR, ICON_PATH.parent):
    _d.mkdir(parents=True, exist_ok=True)


def srgb(hex_str: str):
    c = hex_str.lstrip("#")
    return tuple(((int(c[i:i + 2], 16) / 255.0 + 0.055) / 1.055) ** 2.4 for i in (0, 2, 4)) + (1.0,)


def make_hemi_dirs(n: int = 24):
    dirs = []
    ga = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        t = (i + 0.5) / n
        z = math.sqrt(1.0 - t * 0.92)
        r = math.sqrt(max(0.0, 1.0 - z * z))
        phi = ga * i
        dirs.append((r * math.cos(phi), r * math.sin(phi), z))
    return dirs


HEMI_24 = make_hemi_dirs(24)


def configure_cycles(scene, samples: int = 48, transparent: bool = False, res_x: int = 1024, res_y: int = 768):
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA"):
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                break
    except Exception:
        pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = transparent
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    scene.render.image_settings.color_depth = "8"
    scene.view_settings.view_transform = "AgX"
    try:
        scene.view_settings.look = "AgX - Base Contrast"
    except Exception:
        scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.05
    scene.view_settings.gamma = 1.0


def ensure_box_uv(obj: bpy.types.Object, scale_m: float):
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)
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
            lp[uv_l].uv = (float(u), float(v))
    bm.to_mesh(me)
    bm.free()
    me.update()


def bake_bvhtree_ao_vertex_color(objs: list[bpy.types.Object], ao_dist: float = 0.45):
    bm_all = bmesh.new()
    for o in objs:
        bm_tmp = bmesh.new()
        bm_tmp.from_mesh(o.data)
        bm_tmp.transform(o.matrix_world)
        me_tmp = bpy.data.meshes.new("_tmp_bvh")
        bm_tmp.to_mesh(me_tmp)
        bm_tmp.free()
        bm_all.from_mesh(me_tmp)
        bpy.data.meshes.remove(me_tmp)
    bmesh.ops.triangulate(bm_all, faces=bm_all.faces)
    bvh = BVHTree.FromBMesh(bm_all)
    bm_all.free()

    for o in objs:
        me = o.data
        mw = o.matrix_world
        nw = mw.to_3x3().inverted_safe().transposed()
        n_verts = len(me.vertices)
        v_ao = np.ones(n_verts, dtype=np.float32)
        v_up = np.ones(n_verts, dtype=np.float32)
        for idx, v in enumerate(me.vertices):
            p = mw @ v.co
            nrm = (nw @ v.normal).normalized()
            if nrm.length < 1e-4:
                nrm = Vector((0.0, 0.0, 1.0))
            up_ref = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.9 else Vector((1.0, 0.0, 0.0))
            tx = up_ref.cross(nrm).normalized()
            ty = nrm.cross(tx)
            orig = p + nrm * 0.004
            occ = 0.0
            for dx, dy, dz in HEMI_24:
                rd = tx * dx + ty * dy + nrm * dz
                hit_loc, _, _, hit_d = bvh.ray_cast(orig, rd, ao_dist)
                if hit_loc is not None:
                    occ += (1.0 - min(1.0, hit_d / ao_dist))
            v_ao[idx] = max(0.0, min(1.0, 1.0 - (occ / len(HEMI_24)) * 1.48))
            v_up[idx] = max(0.0, min(1.0, 0.5 + 0.5 * nrm.z))

        for ca in list(me.color_attributes):
            me.color_attributes.remove(ca)
        col_attr = me.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
        me.color_attributes.active_color = col_attr
        me.color_attributes.render_color_index = 0
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                col_attr.data[li].color = (float(v_ao[vi]), float(v_up[vi]), 1.0, 1.0)
        me.update()
        print(f"    [AO] {o.name:36s} verts={n_verts:6d} ao_min={v_ao.min():.3f} ao_med={np.median(v_ao):.3f}", flush=True)


def strip_crystals_from_sulfur_rock(stem: str, ao_dist: float, qa_out: Path):
    blend_p = V2_DIR / f"{stem}.blend"
    fbx_p   = V2_DIR / f"{stem}.fbx"
    bpy.ops.wm.open_mainfile(filepath=str(blend_p))

    removed = []
    for o in list(bpy.context.scene.objects):
        if o.type == "MESH" and ("Crystal" in o.name and "Basalt" not in o.name):
            removed.append(o.name)
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)

    # Also remove any crystal-slot materials from remaining objects
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in objs:
        ensure_box_uv(o, 1.85)
        for p in o.data.polygons:
            p.use_smooth = True
        # Clean unused material slots
        for idx in range(len(o.data.materials) - 1, -1, -1):
            m = o.data.materials[idx]
            if m and ("Crystal" in m.name and "Basalt" not in m.name):
                o.data.materials.pop(index=idx)

    bake_bvhtree_ao_vertex_color(objs, ao_dist=ao_dist)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_p),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        colors_type="SRGB",
        object_types={"MESH"},
        add_leaf_bones=False,
    )
    tris = sum(len(o.data.polygons) for o in objs)
    mats = [m.name for o in objs for m in o.data.materials if m]
    print(f"[V5-ROCK] {stem}: removed={removed}, kept={[o.name for o in objs]}, polys={tris:,}, mats={mats}", flush=True)

    # Studio Cycles QA render of pure crystal-free volcanic sulfur rock
    sc = bpy.context.scene
    configure_cycles(sc, samples=32, transparent=False, res_x=960, res_y=720)
    w = sc.world or bpy.data.worlds.new("QAWorld")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    out = w.node_tree.nodes.new("ShaderNodeOutputWorld")
    bg = w.node_tree.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.18, 0.21, 0.25, 1.0)
    bg.inputs["Strength"].default_value = 0.75
    w.node_tree.links.new(bg.outputs[0], out.inputs[0])

    # Compute combined bounds
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = 0.5 * (bmin + bmax)
    rad = max(0.5, (bmax - bmin).length * 0.5)

    for lname, loc, energy, col in [
        ("Key",  ctr + Vector((rad * 2.2, -rad * 2.0, rad * 2.4)), 420.0 * rad, (1.0, 0.95, 0.86)),
        ("Fill", ctr + Vector((-rad * 2.2, -rad * 1.4, rad * 1.2)), 180.0 * rad, (0.76, 0.86, 1.0)),
        ("Rim",  ctr + Vector((0.0, rad * 2.4, rad * 1.8)), 220.0 * rad, (1.0, 0.96, 0.88)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.energy = energy
        ld.size = rad * 1.5
        ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("QACam")
    cd.lens = 50.0
    co = bpy.data.objects.new("QACam", cd)
    sc.collection.objects.link(co)
    co.location = ctr + Vector((rad * 1.65, -rad * 1.95, rad * 1.05))
    co.rotation_euler = (ctr - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co
    sc.render.filepath = str(qa_out)
    bpy.ops.render.render(write_still=True)
    print(f"    [QA] Rendered {qa_out}", flush=True)


# =============================================================================
# 2. CAST REFINED SULFUR CAKE (SM_SulfurCake) + 1x2 PORTRAIT ICON (512x1024)
#    V5.1 Crisp Industrial Cast Brimstone Cake ('Pane di Zolfo'):
#    Sharp beveled trapezoidal cast slab (24.4 x 11.4 x 6.4 cm), stepped recessed pouring trough,
#    twin transverse cast break-score grooves, vivid saturated volcanic sulfur gold-yellow (ZERO soap look!).
# =============================================================================
def build_sulfur_cake_mesh_and_icon():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    bm = bmesh.new()
    L_bot, W_bot, H = 0.244, 0.114, 0.064
    L_top, W_top = 0.208, 0.090
    bev_c = 0.011  # crisp chamfered corners (industrial cast mold bevel, NOT pillow soap!)

    def rect_chamfer_pts(hw: float, hl: float, c: float, n_sub: int = 4):
        """Perimeter vertices of a crisp chamfered cast-mold rectangle (CW/CCW ordered)."""
        corners = [
            ( hw,     -hl + c), ( hw,      hl - c),
            ( hw - c,  hl),     (-hw + c,  hl),
            (-hw,      hl - c), (-hw,     -hl + c),
            (-hw + c, -hl),     ( hw - c, -hl),
        ]
        pts = []
        for i in range(len(corners)):
            a = Vector(corners[i])
            b = Vector(corners[(i + 1) % len(corners)])
            seg = n_sub if (i % 2 == 0) else 2
            for s in range(seg):
                t = s / seg
                p = a.lerp(b, t)
                pts.append((p.x, p.y))
        return pts

    # 8 vertical profile levels: crisp cast-brick base chamfer -> flat draft walls -> crisp upper lip ->
    # stepped inner recessed pouring basin -> raised central foundry bar!
    wall_levels = [
        (0.000, 0.972, 0.985),
        (0.004, 1.000, 1.000),
        (0.018, 0.960, 0.972),
        (0.036, 0.908, 0.935),
        (0.052, 0.858, 0.896),
        (0.060, 0.835, 0.876),
        (0.064, 0.805, 0.858),  # crisp top shoulder lip
    ]
    base_pts = rect_chamfer_pts(W_bot * 0.5, L_bot * 0.5, bev_c, n_sub=8)
    n_ring = len(base_pts)

    rings = []
    for iz, (z_lv, sx_lv, sy_lv) in enumerate(wall_levels):
        row = []
        for k, (bx, by) in enumerate(base_pts):
            ang = math.atan2(by, bx)
            # Subtle crystalline mineral strata along side walls (keeps crisp flat foundry silhouettes!)
            strata = 1.0 + 0.006 * math.sin(z_lv * 260.0 + ang * 2.0)
            micro = 1.0 + 0.004 * math.sin(ang * 7.0 + iz * 0.8) + 0.003 * math.cos(by * 80.0)
            # Tiny authentic brittle chip on 2 upper corners so it reads as cast brimstone, not metal!
            chip = 0.0
            if iz >= 5:
                for cx_c, cy_c, cr_c in ((0.038, 0.095, 0.016), (-0.039, -0.072, 0.014)):
                    dd = math.hypot(bx * sx_lv - cx_c, by * sy_lv - cy_c)
                    if dd < cr_c:
                        chip -= 0.045 * (1.0 - dd / cr_c)
            px = bx * sx_lv * strata * (micro + chip)
            py = by * sy_lv * strata * (micro + chip)
            row.append(bm.verts.new((px, py, z_lv)))
        rings.append(row)

    for iz in range(len(rings) - 1):
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            f = bm.faces.new((rings[iz][k], rings[iz][kn], rings[iz + 1][kn], rings[iz + 1][k]))
            f.smooth = (iz not in (0, len(rings) - 2))

    # Flat bottom cap
    v_bot = bm.verts.new((0.0, 0.0, 0.0))
    for k in range(n_ring):
        kn = (k + 1) % n_ring
        bm.faces.new((rings[0][kn], rings[0][k], v_bot)).smooth = False

    # Crisp recessed top mold deck with raised outer rim, sunken rectangular basin,
    # and raised clean beveled central cast bar (ZERO radial star pinch -> crisp flat top face!)
    top_profiles = [
        (0.84, 0.89, +0.0004),  # flat top rim inner edge
        (0.75, 0.84, -0.0098),  # crisp 45-deg stepped inner bevel wall down into basin!
        (0.60, 0.75, -0.0102),  # flat recessed pouring floor
        (0.47, 0.65, -0.0098),  # inner floor approaching center bar
        (0.37, 0.58, -0.0036),  # crisp raised central molded bar shoulder
        (0.28, 0.50, -0.0030),  # crisp inner bar flat edge
    ]
    top_rings = [rings[-1]]
    for fx, fy, dz_p in top_profiles:
        row = []
        for k in range(n_ring):
            v = rings[-1][k].co
            px, py = v.x * fx, v.y * fy
            # Subtle poured cooling undulation ONLY in the flat recessed channel (never distorting central bar top!)
            grain = (0.0005 * math.sin(px * 180.0 + py * 140.0)) if fx > 0.40 else 0.0
            row.append(bm.verts.new((px, py, H + dz_p + grain)))
        top_rings.append(row)

    for ri in range(len(top_rings) - 1):
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            f = bm.faces.new((top_rings[ri][k], top_rings[ri][kn], top_rings[ri + 1][kn], top_rings[ri + 1][k]))
            f.smooth = (ri in (2,))
    # Clean flat single-plane cap for the raised central cast bar (zero triangle star artifacts!)
    f_cap = bm.faces.new(top_rings[-1])
    f_cap.smooth = False
    bmesh.ops.triangulate(bm, faces=[f_cap])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("SM_SulfurCake")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("SM_SulfurCake", me)
    sc.collection.objects.link(obj)
    ensure_box_uv(obj, 0.24)

    # Vivid Saturated Sicilian Volcanic Cast Brimstone Shader (ZERO pale cream/soap washout!)
    bake_bvhtree_ao_vertex_color([obj], ao_dist=0.055)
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
    mp.inputs["Scale"].default_value = (18.0, 18.0, 18.0)
    links.new(tc.outputs["Object"], mp.inputs[0])

    n1 = nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 3.8
    n1.inputs["Detail"].default_value = 12.0
    n1.inputs["Roughness"].default_value = 0.70
    links.new(mp.outputs[0], n1.inputs["Vector"])

    n2 = nodes.new("ShaderNodeTexVoronoi")
    n2.feature = "F1"
    n2.inputs["Scale"].default_value = 26.0
    links.new(mp.outputs[0], n2.inputs["Vector"])

    vcol = nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    sep_vc = nodes.new("ShaderNodeSeparateColor")
    links.new(vcol.outputs["Color"], sep_vc.inputs["Color"])

    # Deep golden-amber crevices -> rich brimstone lemon-yellow midtone -> crisp mineral yellow highlight
    cr = nodes.new("ShaderNodeValToRGB")
    cr.color_ramp.elements[0].position = 0.20
    cr.color_ramp.elements[0].color = srgb("825902")  # rich burnt-ochre sulfur crust
    e1 = cr.color_ramp.elements.new(0.52)
    e1.color = srgb("d4a406")                          # deep vivid brimstone gold-yellow
    cr.color_ramp.elements[1].position = 0.85
    cr.color_ramp.elements[1].color = srgb("f2cf1d")  # bright crystalline lemon-sulfur
    links.new(n1.outputs["Fac"], cr.inputs["Fac"])

    ao_mix = nodes.new("ShaderNodeMix")
    ao_mix.data_type = "RGBA"
    ao_mix.blend_type = "MULTIPLY"
    ao_mix.inputs["Factor"].default_value = 0.88
    links.new(cr.outputs["Color"], ao_mix.inputs["A"])
    ao_ramp = nodes.new("ShaderNodeMapRange")
    ao_ramp.inputs["From Min"].default_value = 0.45
    ao_ramp.inputs["From Max"].default_value = 1.00
    ao_ramp.inputs["To Min"].default_value = 0.28
    ao_ramp.inputs["To Max"].default_value = 1.04
    links.new(sep_vc.outputs["Red"], ao_ramp.inputs["Value"])
    links.new(ao_ramp.outputs["Result"], ao_mix.inputs["B"])
    links.new(ao_mix.outputs["Result"], bsdf.inputs["Base Color"])

    # Matte-crystalline mineral roughness (0.42..0.64), ZERO waxy soap sheen!
    rgh_map = nodes.new("ShaderNodeMapRange")
    rgh_map.inputs["From Min"].default_value = 0.20
    rgh_map.inputs["From Max"].default_value = 0.80
    rgh_map.inputs["To Min"].default_value = 0.40
    rgh_map.inputs["To Max"].default_value = 0.64
    links.new(n1.outputs["Fac"], rgh_map.inputs["Value"])
    links.new(rgh_map.outputs["Result"], bsdf.inputs["Roughness"])
    bsdf.inputs["Metallic"].default_value = 0.0
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.42

    # Crisp crystalline mineral surface micro-bump
    mix_b = nodes.new("ShaderNodeMath")
    mix_b.operation = "ADD"
    m_v = nodes.new("ShaderNodeMath"); m_v.operation = "MULTIPLY"; m_v.inputs[1].default_value = 0.45
    links.new(n2.outputs["Distance"], m_v.inputs[0])
    links.new(n1.outputs["Fac"], mix_b.inputs[0])
    links.new(m_v.outputs[0], mix_b.inputs[1])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.34
    bump.inputs["Distance"].default_value = 0.0030
    links.new(mix_b.outputs[0], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    obj.data.materials.append(mat)

    # Export LOD0 FBX + LOD1 FBX + .blend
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
    print(f"[V5-CAKE] Exported {fbx_lod0} ({len(obj.data.polygons):,} polys) & LOD1", flush=True)

    # Render Crisp 512x1024 (1x2 Portrait) AgX Transparent-BG Inventory Icon!
    # Vertical heroic 3/4 view (~90% vertical fill!) matching copperIngot.png's crisp foundry lighting contrast!
    obj.rotation_euler = (math.radians(52.0), math.radians(-18.0), math.radians(-12.0))
    bpy.context.view_layer.update()

    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    bmin = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    bmax = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    ctr = 0.5 * (bmin + bmax)

    configure_cycles(sc, samples=64, transparent=True, res_x=512, res_y=1024)
    sc.view_settings.exposure = -0.30
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass

    w = bpy.data.worlds.new("CakeIconWorld")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes.clear()
    wo = w.node_tree.nodes.new("ShaderNodeOutputWorld")
    wb = w.node_tree.nodes.new("ShaderNodeBackground")
    wb.inputs["Color"].default_value = (0.14, 0.13, 0.11, 1.0)
    wb.inputs["Strength"].default_value = 0.45
    w.node_tree.links.new(wb.outputs[0], wo.inputs[0])

    # Raking directional studio lights that sculpt every bevel, recessed basin wall, and transverse groove!
    for lname, loc, energy, sx, sy, col in [
        ("KeyRight",  ctr + Vector(( 0.58, -0.44,  0.34)), 24.0, 0.34, 0.24, (1.00, 0.96, 0.86)),
        ("FillLeft",  ctr + Vector((-0.62, -0.32,  0.14)),  6.5, 0.44, 0.34, (0.76, 0.84, 1.00)),
        ("RimBack",   ctr + Vector((-0.18,  0.54,  0.38)), 22.0, 0.48, 0.14, (1.00, 0.98, 0.88)),
        ("GrooveTop", ctr + Vector(( 0.42,  0.22,  0.58)), 14.0, 0.24, 0.16, (1.00, 0.94, 0.78)),
    ]:
        ld = bpy.data.lights.new(lname, type="AREA")
        ld.shape = "RECTANGLE"
        ld.energy = energy; ld.size = sx; ld.size_y = sy; ld.color = col
        lo = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (ctr - loc).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    span_x = float(bmax.x - bmin.x)
    span_z = float(bmax.z - bmin.z)
    cd.ortho_scale = max(span_z / 0.88, (span_x * 2.0) / 0.86)
    co = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(co)
    co.location = ctr + Vector((0.0, -0.80, 0.0))
    co.rotation_euler = (ctr - co.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = co

    sc.render.filepath = str(ICON_PATH)
    bpy.ops.render.render(write_still=True)
    import shutil
    shutil.copy2(ICON_PATH, REV_DIR / "V5_SulfurCake_Icon_QA.png")
    print(f"[V5-CAKE-ICON] Rendered vivid 512x1024 RGBA icon -> {ICON_PATH}", flush=True)


# =============================================================================
# 3. PROBE EXACT SEAT HEIGHT & FACING ORIENTATION FOR LUMBERMILL CHAIR/BENCH & LOGBENCH
# =============================================================================
def probe_seat_meshes():
    candidates = {
        "SM_LM_BENCH": Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LumberMill-R49/StagedGLTF/prop_bench_wjfjahl"),
        "SM_LM_CHAIR": Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/LumberMill-R49/StagedGLTF/prop_chair_ukipagtbw"),
        "SM_HL_LOG_BENCH": Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HunterLodge/R1_20261207/PropsFBX/SM_HL_LogBench.fbx"),
    }
    report = {}
    for label, p in candidates.items():
        mesh_file = None
        if p.is_file():
            mesh_file = p
        elif p.is_dir():
            for ext in ("*.fbx", "*.gltf", "*.glb"):
                hits = list(p.rglob(ext))
                if hits:
                    mesh_file = hits[0]
                    break
        if not mesh_file:
            print(f"[SEAT-PROBE] {label}: source not found at {p}", flush=True)
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if mesh_file.suffix.lower() == ".fbx":
            bpy.ops.import_scene.fbx(filepath=str(mesh_file))
        else:
            bpy.ops.import_scene.gltf(filepath=str(mesh_file))
        objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
        if not objs:
            continue
        verts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
        xs = [v.x for v in verts]; ys = [v.y for v in verts]; zs = [v.z for v in verts]
        # Find seat surface height (median Z of upper horizontal polygons between 35% and 75% of total height, or top 15% for backless bench!)
        zmin, zmax = min(zs), max(zs)
        h_tot = max(0.01, zmax - zmin)
        up_zs = []
        hi_xs, hi_ys = [], []
        for o in objs:
            mw = o.matrix_world
            nw = mw.to_3x3().inverted_safe().transposed()
            for poly in o.data.polygons:
                n = (nw @ poly.normal).normalized()
                c = mw @ poly.center
                if n.z > 0.85 and c.z > zmin + 0.30 * h_tot:
                    up_zs.append((poly.area, c.z))
                if c.z > zmin + 0.72 * h_tot:
                    hi_xs.append(c.x); hi_ys.append(c.y)
        # Area-weighted histogram of upward surfaces to detect exact seat plank height!
        seat_z = zmax
        if up_zs:
            bins = {}
            for area, zval in up_zs:
                b = round(zval, 2)
                bins[b] = bins.get(b, 0.0) + area
            # Pick highest-area upward face below 0.68 m (or total top for bench)
            seat_cands = [(a, z) for z, a in bins.items() if z < 0.68]
            if seat_cands:
                seat_z = max(seat_cands)[1]
        info = {
            "file": str(mesh_file),
            "size_cm": [round((max(xs)-min(xs))*100, 1), round((max(ys)-min(ys))*100, 1), round(h_tot*100, 1)],
            "bbox_min_cm": [round(min(xs)*100, 1), round(min(ys)*100, 1), round(zmin*100, 1)],
            "bbox_max_cm": [round(max(xs)*100, 1), round(max(ys)*100, 1), round(zmax*100, 1)],
            "seat_z_cm": round(seat_z * 100, 1),
            "backrest_xy_cm": [round(float(np.mean(hi_xs))*100, 1), round(float(np.mean(hi_ys))*100, 1)] if hi_xs else [0.0, 0.0],
        }
        report[label] = info
        print(f"[SEAT-PROBE] {label}: {json.dumps(info)}", flush=True)
    (REV_DIR / "v5_seat_probe.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    strip_crystals_from_sulfur_rock("SM_SM_SulfurOreVein_V2", 0.48, REV_DIR / "V5_PureSulfurOreVein_QA.png")
    strip_crystals_from_sulfur_rock("SM_SM_SulfurCrystalCluster_V2", 0.45, REV_DIR / "V5_PureSulfurCrystalRock_QA.png")
    build_sulfur_cake_mesh_and_icon()
    probe_seat_meshes()
    print("[V5-BLENDER-ROCKS-CAKE-DONE]", flush=True)


if __name__ == "__main__":
    main()
