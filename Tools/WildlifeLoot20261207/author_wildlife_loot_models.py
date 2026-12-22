"""Photoreal Blender 5.1 asset & cold-steel icon author for FPSGAME Stage 1 Wildlife Loot Consolidation.

Produces 8 brand-new multi-part PBR assets (1024x1024 BaseColor / ORM / NormalGL + LOD0/LOD1/LOD2 FBX
+ Cycles RGBA orthographic studio inventory icons + editable .blend sources):
  Meats (4):
    - SM_RawMeatChunk      (raw_meat_chunk,      1x1, 320x320 icon)
    - SM_RoastedMeatChunk  (roasted_meat_chunk,  1x1, 320x320 icon)
    - SM_RawLargeSteak     (raw_large_steak,     2x1, 640x320 icon)
    - SM_RoastedLargeSteak (roasted_large_steak, 2x1, 640x320 icon)
  Tiered Leathers (4):
    - SM_Leather_T1        (leather_t1,          1x1, 320x320 icon)
    - SM_Leather_T2        (leather_t2,          1x1, 320x320 icon)
    - SM_Leather_T3        (leather_t3,          1x1, 320x320 icon)
    - SM_Leather_T4        (leather_t4,          1x1, 320x320 icon)

Dual-drive storage contract (WORKFLOW.md 4.1):
  - Scripts:       D:/FPS3D/FPSGAME/Tools/WildlifeLoot20261207/
  - Heavy sources: F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207/
  - Review sheet:  F:/FPSGAMEData/ArtReviews/WildlifeLoot20261207/

Run via:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup -t 8 --python-exit-code 1 --python D:/FPS3D/FPSGAME/Tools/WildlifeLoot20261207/author_wildlife_loot_models.py
"""
import json
import math
import os
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector, noise

SRC_ROOT = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207")
REVIEW_ROOT = Path(r"F:/FPSGAMEData/ArtReviews/WildlifeLoot20261207")
for sub in ("Blends", "Export", "Maps", "Icons"):
    (SRC_ROOT / sub).mkdir(parents=True, exist_ok=True)
REVIEW_ROOT.mkdir(parents=True, exist_ok=True)

TEX_SIZE = 1024


# ---------------------------------------------------------------------------
# Scene & Mesh Utilities
# ---------------------------------------------------------------------------

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.use_denoising = True
    sc.cycles.adaptive_threshold = 0.01
    sc.render.bake.margin = 16
    sc.render.bake.use_clear = True
    sc.render.bake.target = "IMAGE_TEXTURES"


def smooth_mesh(obj):
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()


def set_obj_mat(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def add_bevel_and_subsurf(obj, bevel_w=0.0, bevel_seg=2, subsurf=0):
    if bevel_w > 0.0:
        mod = obj.modifiers.new("Bevel", "BEVEL")
        mod.width = bevel_w
        mod.segments = bevel_seg
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(32.0)
    if subsurf > 0:
        mod = obj.modifiers.new("Subsurf", "SUBSURF")
        mod.levels = subsurf
        mod.render_levels = subsurf
    bpy.context.view_layer.objects.active = obj
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def join_objects(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    # Recenter XY, place minZ = 0 so ground drop sits cleanly on surfaces
    verts = np.array([tuple(v.co) for v in ob.data.vertices], dtype=np.float64)
    cx = 0.5 * (verts[:, 0].min() + verts[:, 0].max())
    cy = 0.5 * (verts[:, 1].min() + verts[:, 1].max())
    mz = verts[:, 2].min()
    for v in ob.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= mz
    ob.data.update()
    # Fix normals outward
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    smooth_mesh(ob)
    return ob


def tag_uv_priority(ob, priority_val: int):
    """Assign uniform INT FACE attribute 'uv_priority' (0=buried, 1=exterior, 2=hero clasp/seal)."""
    me = ob.data
    attr = me.attributes.get("uv_priority") or me.attributes.new("uv_priority", "INT", "FACE")
    n = len(me.polygons)
    if n > 0:
        attr.data.foreach_set("value", [int(priority_val)] * n)


def unwrap_for_bake(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(58.0), island_margin=0.012, area_weight=0.25)
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap_leather_priority_uv(ob):
    """Priority-weighted UV unwrap & tight packing for leather rolls.

    Shrinks buried inner-spiral faces (priority=0) to 0.22x UV scale and boosts
    hero clasps/wax seals (priority=2) to 1.25x so >80% of the 1K texture space
    serves visible outer leather, stitching, straps, and hardware.
    """
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(56.0), island_margin=0.008, area_weight=0.25)
    bpy.ops.object.mode_set(mode="OBJECT")

    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_lay = bm.loops.layers.uv.verify()
    prio_lay = bm.faces.layers.int.get("uv_priority")

    # Group connected UV islands strictly within the same priority class
    # so shrinking buried faces pulls them cleanly away from visible faces.
    bm.faces.ensure_lookup_table()
    visited = set()
    scale_map = {0: 0.22, 1: 1.00, 2: 1.25}

    def face_prio(f):
        return f[prio_lay] if prio_lay is not None else 1

    # Build UV-edge adjacency map keyed by rounded UV vertex pairs + priority
    edge_to_faces = {}
    for f in bm.faces:
        pr = face_prio(f)
        loops = list(f.loops)
        m = len(loops)
        for k in range(m):
            u0 = loops[k][uv_lay].uv
            u1 = loops[(k + 1) % m][uv_lay].uv
            a = (round(u0.x, 5), round(u0.y, 5))
            b = (round(u1.x, 5), round(u1.y, 5))
            key = (pr, a, b) if a <= b else (pr, b, a)
            edge_to_faces.setdefault(key, []).append(f)

    face_adj = {f.index: set() for f in bm.faces}
    for flist in edge_to_faces.values():
        if len(flist) > 1:
            for f in flist:
                for g in flist:
                    if f.index != g.index:
                        face_adj[f.index].add(g.index)

    for f in bm.faces:
        if f.index in visited:
            continue
        pr = face_prio(f)
        stack = [f.index]
        comp = []
        visited.add(f.index)
        while stack:
            ci = stack.pop()
            comp.append(bm.faces[ci])
            for ni in face_adj[ci]:
                if ni not in visited:
                    visited.add(ni)
                    stack.append(ni)

        sc_f = scale_map.get(pr, 1.0)
        if abs(sc_f - 1.0) > 1e-4:
            # Compute UV centroid of this priority island
            uvs = [lp[uv_lay].uv for cf in comp for lp in cf.loops]
            cx = sum(u.x for u in uvs) / max(1, len(uvs))
            cy = sum(u.y for u in uvs) / max(1, len(uvs))
            # Offset priority=0 slightly so it never overlaps adjacent islands pre-pack
            ox = -2.0 if pr == 0 else (2.0 if pr == 2 else 0.0)
            for cf in comp:
                for lp in cf.loops:
                    uv = lp[uv_lay].uv
                    uv.x = cx + (uv.x - cx) * sc_f + ox
                    uv.y = cy + (uv.y - cy) * sc_f

    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()

    # Pack all islands tightly preserving relative scale!
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(
        rotate=True,
        scale=True,
        margin=0.005,
        margin_method="ADD",
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # Measure UV coverage and visible vs buried share
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uv_lay = bm.loops.layers.uv.active
    prio_lay = bm.faces.layers.int.get("uv_priority")
    area_by_prio = {0: 0.0, 1: 0.0, 2: 0.0}
    for f in bm.faces:
        pr = f[prio_lay] if prio_lay is not None else 1
        pts = [lp[uv_lay].uv for lp in f.loops]
        a = 0.0
        for k in range(1, len(pts) - 1):
            v1 = pts[k] - pts[0]
            v2 = pts[k + 1] - pts[0]
            a += 0.5 * abs(v1.x * v2.y - v1.y * v2.x)
        area_by_prio[pr] = area_by_prio.get(pr, 0.0) + a
    bm.free()
    tot = sum(area_by_prio.values())
    vis_pct = 100.0 * (area_by_prio.get(1, 0.0) + area_by_prio.get(2, 0.0)) / max(tot, 1e-9)
    print(f"  [UV_PRIORITY] {ob.name}: total_fill={tot * 100.0:.1f}% visible_share={vis_pct:.1f}% (buried={area_by_prio[0]*100:.1f}%, ext={area_by_prio[1]*100:.1f}%, hero={area_by_prio[2]*100:.1f}%)")


def create_tube_along_points(name, pts, radius, segs=12, closed=False, mat=None, twist_grooves=0):
    bm = bmesh.new()
    n = len(pts)
    rings = []
    for i, p in enumerate(pts):
        p = Vector(p)
        if closed:
            t = (Vector(pts[(i + 1) % n]) - Vector(pts[(i - 1) % n])).normalized()
        elif i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts[n - 2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        up = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
        u = t.cross(up).normalized()
        v = t.cross(u).normalized()
        ring = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / segs
            r = radius
            if twist_grooves > 0:
                r *= 1.0 + 0.14 * math.sin(twist_grooves * ang + i * 0.55)
            pos = p + (u * math.cos(ang) + v * math.sin(ang)) * r
            ring.append(bm.verts.new(pos))
        rings.append(ring)

    count = n if closed else n - 1
    for i in range(count):
        r0 = rings[i]
        r1 = rings[(i + 1) % n]
        for s in range(segs):
            s1 = (s + 1) % segs
            bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
    if not closed:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


def create_strap_ribbon(name, pts, width, thickness, mat=None, closed=True):
    """Flat chamfered-top leather belt/strap with clean stitch UV attributes."""
    bm = bmesh.new()
    n = len(pts)
    rings = []
    # Optimized 6-vert chamfered profile: flat underside against roll + beveled top shoulders
    hw = width * 0.5
    ht = thickness * 0.5
    b = min(hw, ht) * 0.38
    profile = [
        (-hw, -ht), (hw, -ht),
        (hw, ht - b), (hw - b, ht),
        (-hw + b, ht), (-hw, ht - b),
    ]
    # Normalized across-width coordinate (-1..+1) for crisp saddle-stitching on top face
    prof_u = [-1.0, 1.0, 1.0, 1.0 - b / max(hw, 1e-5), -1.0 + b / max(hw, 1e-5), -1.0]
    prof_top = [0.0, 0.0, 0.3, 1.0, 1.0, 0.3]

    center = sum((Vector(p) for p in pts), Vector()) / max(1, n)
    arc_len = [0.0]
    for i in range(1, n):
        arc_len.append(arc_len[-1] + (Vector(pts[i]) - Vector(pts[i - 1])).length)
    total_len = arc_len[-1] + ((Vector(pts[0]) - Vector(pts[-1])).length if closed and n > 1 else 0.0)

    for i, p in enumerate(pts):
        p = Vector(p)
        if closed:
            t = (Vector(pts[(i + 1) % n]) - Vector(pts[(i - 1) % n])).normalized()
        elif i == 0:
            t = (Vector(pts[1]) - p).normalized()
        elif i == n - 1:
            t = (p - Vector(pts[n - 2])).normalized()
        else:
            t = (Vector(pts[i + 1]) - Vector(pts[i - 1])).normalized()
        # Outward radial direction in YZ plane (rolls lie along X axis)
        out = Vector((0.0, p.y - center.y, p.z - center.z))
        if out.length < 1e-5:
            out = Vector((0.0, 0.0, 1.0))
        out.normalize()
        side = t.cross(out).normalized()
        out = side.cross(t).normalized()
        ring = [bm.verts.new(p + side * px + out * py) for (px, py) in profile]
        rings.append(ring)

    su_lay = bm.loops.layers.float.new("strap_u")
    sv_lay = bm.loops.layers.float.new("strap_v")
    st_lay = bm.loops.layers.float.new("strap_top")
    prio_lay = bm.faces.layers.int.new("uv_priority")

    m = len(profile)
    count = n if closed else n - 1
    for i in range(count):
        i_next = (i + 1) % n
        r0 = rings[i]
        r1 = rings[i_next]
        v0 = arc_len[i]
        v1 = total_len if (closed and i == n - 1) else arc_len[i_next]
        for s in range(m):
            s1 = (s + 1) % m
            f = bm.faces.new((r0[s], r0[s1], r1[s1], r1[s]))
            f[prio_lay] = 1
            lps = f.loops
            lps[0][su_lay], lps[0][sv_lay], lps[0][st_lay] = prof_u[s], v0, prof_top[s]
            lps[1][su_lay], lps[1][sv_lay], lps[1][st_lay] = prof_u[s1], v0, prof_top[s1]
            lps[2][su_lay], lps[2][sv_lay], lps[2][st_lay] = prof_u[s1], v1, prof_top[s1]
            lps[3][su_lay], lps[3][sv_lay], lps[3][st_lay] = prof_u[s], v1, prof_top[s]
    if not closed:
        f0 = bm.faces.new(list(reversed(rings[0])))
        f1 = bm.faces.new(rings[-1])
        f0[prio_lay] = 1
        f1[prio_lay] = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    if mat:
        set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


# ---------------------------------------------------------------------------
# Procedural Photoreal PBR Shaders (All wire BaseColor + Roughness + Metallic + Bump)
# ---------------------------------------------------------------------------

def make_meat_material(name, cooked=False, is_large=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.48 if not cooked else 0.40

    tc = n.new("ShaderNodeTexCoord")
    # Pronounced muscle fiber striations stretched along X with organic wave distortion
    stretch = n.new("ShaderNodeVectorMath")
    stretch.operation = "MULTIPLY"
    stretch.inputs[1].default_value = (4.5, 42.0, 38.0)
    l.new(tc.outputs["Object"], stretch.inputs[0])

    fibers = n.new("ShaderNodeTexNoise")
    fibers.inputs["Scale"].default_value = 3.2
    fibers.inputs["Detail"].default_value = 8.0
    fibers.inputs["Roughness"].default_value = 0.68
    fibers.inputs["Distortion"].default_value = 0.55
    l.new(stretch.outputs[0], fibers.inputs["Vector"])

    macro = n.new("ShaderNodeTexNoise")
    macro.inputs["Scale"].default_value = 18.0
    macro.inputs["Detail"].default_value = 6.0
    macro.inputs["Roughness"].default_value = 0.62
    l.new(tc.outputs["Object"], macro.inputs["Vector"])

    # Soft organic feathery intramuscular fat marbling (multi-scale FBM ribbons, NOT sharp cracked Voronoi)
    marb_stretch = n.new("ShaderNodeVectorMath")
    marb_stretch.operation = "MULTIPLY"
    marb_stretch.inputs[1].default_value = (12.0, 26.0, 22.0)
    l.new(tc.outputs["Object"], marb_stretch.inputs[0])

    marb_noise = n.new("ShaderNodeTexNoise")
    marb_noise.inputs["Scale"].default_value = 1.65 if is_large else 1.85
    marb_noise.inputs["Detail"].default_value = 8.0
    marb_noise.inputs["Roughness"].default_value = 0.58
    marb_noise.inputs["Distortion"].default_value = 1.85
    l.new(marb_stretch.outputs[0], marb_noise.inputs["Vector"])

    # Thin soft creamy bands where noise passes through 0.50
    sub_half = n.new("ShaderNodeMath")
    sub_half.operation = "SUBTRACT"
    sub_half.inputs[1].default_value = 0.50
    l.new(marb_noise.outputs["Fac"], sub_half.inputs[0])

    abs_band = n.new("ShaderNodeMath")
    abs_band.operation = "ABSOLUTE"
    l.new(sub_half.outputs["Value"], abs_band.inputs[0])

    fat_band = n.new("ShaderNodeMapRange")
    fat_band.interpolation_type = "SMOOTHSTEP"
    fat_band.inputs["From Min"].default_value = 0.0
    fat_band.inputs["From Max"].default_value = 0.055 if is_large else 0.042
    fat_band.inputs["To Min"].default_value = 0.72 if not cooked else 0.38
    fat_band.inputs["To Max"].default_value = 0.0
    l.new(abs_band.outputs["Value"], fat_band.inputs["Value"])

    # Modulate marbling softly by macro patches so fat clusters naturally instead of uniformly everywhere
    patch_mod = n.new("ShaderNodeMapRange")
    patch_mod.interpolation_type = "SMOOTHSTEP"
    patch_mod.inputs["From Min"].default_value = 0.34
    patch_mod.inputs["From Max"].default_value = 0.74
    patch_mod.inputs["To Min"].default_value = 0.15
    patch_mod.inputs["To Max"].default_value = 1.0
    l.new(macro.outputs["Fac"], patch_mod.inputs["Value"])

    fat_mask = n.new("ShaderNodeMath")
    fat_mask.operation = "MULTIPLY"
    l.new(fat_band.outputs["Result"], fat_mask.inputs[0])
    l.new(patch_mod.outputs["Result"], fat_mask.inputs[1])

    # Thick natural outer fat cap along +Y upper edge
    sep = n.new("ShaderNodeSeparateXYZ")
    l.new(tc.outputs["Object"], sep.inputs["Vector"])
    cap_range = n.new("ShaderNodeMapRange")
    cap_range.interpolation_type = "SMOOTHSTEP"
    cap_range.inputs["From Min"].default_value = 0.035 if is_large else 0.022
    cap_range.inputs["From Max"].default_value = 0.047 if is_large else 0.032
    cap_range.inputs["To Min"].default_value = 0.0
    cap_range.inputs["To Max"].default_value = 0.94 if is_large else 0.85
    l.new(sep.outputs["Y"], cap_range.inputs["Value"])

    total_fat = n.new("ShaderNodeMath")
    total_fat.operation = "MAXIMUM"
    l.new(fat_mask.outputs["Value"], total_fat.inputs[0])
    l.new(cap_range.outputs["Result"], total_fat.inputs[1])

    # Lean color ramp (rich juicy butcher red vs deep seared mahogany-amber)
    lean_ramp = n.new("ShaderNodeValToRGB")
    l.new(macro.outputs["Fac"], lean_ramp.inputs["Fac"])
    if not cooked:
        lean_ramp.color_ramp.elements[0].position = 0.20
        lean_ramp.color_ramp.elements[0].color = (0.12, 0.010, 0.009, 1.0)
        e_mid = lean_ramp.color_ramp.elements.new(0.55)
        e_mid.color = (0.34, 0.028, 0.020, 1.0)
        lean_ramp.color_ramp.elements[2].position = 0.84
        lean_ramp.color_ramp.elements[2].color = (0.54, 0.062, 0.042, 1.0)
    else:
        lean_ramp.color_ramp.elements[0].position = 0.18
        lean_ramp.color_ramp.elements[0].color = (0.052, 0.015, 0.005, 1.0)
        e_mid = lean_ramp.color_ramp.elements.new(0.52)
        e_mid.color = (0.21, 0.062, 0.017, 1.0)
        lean_ramp.color_ramp.elements[2].position = 0.84
        lean_ramp.color_ramp.elements[2].color = (0.38, 0.138, 0.038, 1.0)

    fiber_mul = n.new("ShaderNodeMix")
    fiber_mul.data_type = "RGBA"
    fiber_mul.blend_type = "MULTIPLY"
    fiber_mul.inputs["Factor"].default_value = 0.42
    l.new(lean_ramp.outputs["Color"], fiber_mul.inputs["A"])
    l.new(fibers.outputs["Color"], fiber_mul.inputs["B"])

    fat_mix = n.new("ShaderNodeMix")
    fat_mix.data_type = "RGBA"
    l.new(total_fat.outputs["Value"], fat_mix.inputs["Factor"])
    l.new(fiber_mul.outputs["Result"], fat_mix.inputs["A"])
    fat_mix.inputs["B"].default_value = (0.82, 0.68, 0.54, 1.0) if not cooked else (0.52, 0.28, 0.09, 1.0)

    base_out = fat_mix.outputs["Result"]

    if cooked:
        # Subtle caramelized grill-sear bars + golden glazed edges
        wave = n.new("ShaderNodeTexWave")
        wave.wave_type = "BANDS"
        wave.bands_direction = "DIAGONAL"
        wave.inputs["Scale"].default_value = 8.5 if is_large else 10.0
        wave.inputs["Distortion"].default_value = 2.0
        wave.inputs["Detail"].default_value = 3.0
        l.new(tc.outputs["Object"], wave.inputs["Vector"])

        char_mask = n.new("ShaderNodeMapRange")
        char_mask.interpolation_type = "SMOOTHSTEP"
        char_mask.inputs["From Min"].default_value = 0.74
        char_mask.inputs["From Max"].default_value = 0.94
        char_mask.inputs["To Min"].default_value = 0.0
        char_mask.inputs["To Max"].default_value = 0.68
        l.new(wave.outputs["Fac"], char_mask.inputs["Value"])

        char_mix = n.new("ShaderNodeMix")
        char_mix.data_type = "RGBA"
        l.new(char_mask.outputs["Result"], char_mix.inputs["Factor"])
        l.new(base_out, char_mix.inputs["A"])
        char_mix.inputs["B"].default_value = (0.020, 0.007, 0.003, 1.0)
        base_out = char_mix.outputs["Result"]

    rough_map = n.new("ShaderNodeMapRange")
    rough_map.inputs["From Min"].default_value = 0.0
    rough_map.inputs["From Max"].default_value = 1.0
    if not cooked:
        rough_map.inputs["To Min"].default_value = 0.18
        rough_map.inputs["To Max"].default_value = 0.42
    else:
        rough_map.inputs["To Min"].default_value = 0.26
        rough_map.inputs["To Max"].default_value = 0.56
    l.new(macro.outputs["Fac"], rough_map.inputs["Value"])

    bump_sum = n.new("ShaderNodeMath")
    bump_sum.operation = "MULTIPLY_ADD"
    bump_sum.inputs[1].default_value = 0.62
    l.new(fibers.outputs["Fac"], bump_sum.inputs[0])
    l.new(macro.outputs["Fac"], bump_sum.inputs[2])

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42 if cooked else 0.34
    bump.inputs["Distance"].default_value = 0.0022
    l.new(bump_sum.outputs["Value"], bump.inputs["Height"])

    l.new(base_out, bs.inputs["Base Color"])
    l.new(rough_map.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_bone_material(name, cooked=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    tc = n.new("ShaderNodeTexCoord")
    ns = n.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 45.0
    ns.inputs["Detail"].default_value = 6.0
    l.new(tc.outputs["Object"], ns.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    l.new(ns.outputs["Fac"], ramp.inputs["Fac"])
    if not cooked:
        ramp.color_ramp.elements[0].color = (0.58, 0.47, 0.35, 1.0)
        ramp.color_ramp.elements[1].color = (0.82, 0.74, 0.60, 1.0)
    else:
        ramp.color_ramp.elements[0].color = (0.20, 0.11, 0.045, 1.0)
        ramp.color_ramp.elements[1].color = (0.62, 0.48, 0.30, 1.0)
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = 0.42
    rough.inputs["To Max"].default_value = 0.68
    l.new(ns.outputs["Fac"], rough.inputs["Value"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.0008
    l.new(ns.outputs["Fac"], bump.inputs["Height"])
    l.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    l.new(rough.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_rope_material(name, color_low, color_high):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    tc = n.new("ShaderNodeTexCoord")
    wv = n.new("ShaderNodeTexWave")
    wv.inputs["Scale"].default_value = 60.0
    wv.inputs["Distortion"].default_value = 3.5
    wv.inputs["Detail"].default_value = 4.0
    l.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = n.new("ShaderNodeValToRGB")
    l.new(wv.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*color_low, 1.0)
    ramp.color_ramp.elements[1].color = (*color_high, 1.0)
    bs.inputs["Roughness"].default_value = 0.84
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.42
    bump.inputs["Distance"].default_value = 0.0012
    l.new(wv.outputs["Fac"], bump.inputs["Height"])
    l.new(ramp.outputs["Color"], bs.inputs["Base Color"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_leather_material(name, col_lo, col_mid, col_hi, r_min, r_max, grain_scale=95.0, scale_emboss=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.46

    tc = n.new("ShaderNodeTexCoord")
    macro = n.new("ShaderNodeTexNoise")
    macro.inputs["Scale"].default_value = 18.0
    macro.inputs["Detail"].default_value = 6.0
    macro.inputs["Roughness"].default_value = 0.62
    l.new(tc.outputs["Object"], macro.inputs["Vector"])

    # Primary pebbled leather grain via Voronoi F1
    grain = n.new("ShaderNodeTexVoronoi")
    grain.feature = "F1"
    grain.inputs["Scale"].default_value = grain_scale
    l.new(tc.outputs["Object"], grain.inputs["Vector"])

    # Secondary micro-pore grain for crisp 1K close-up tactile relief
    micro_grain = n.new("ShaderNodeTexVoronoi")
    micro_grain.feature = "F1"
    micro_grain.inputs["Scale"].default_value = grain_scale * 2.15
    l.new(tc.outputs["Object"], micro_grain.inputs["Vector"])

    # Natural hide creases
    crease = n.new("ShaderNodeTexNoise")
    crease.inputs["Scale"].default_value = 42.0
    crease.inputs["Detail"].default_value = 8.0
    crease.inputs["Distortion"].default_value = 0.8
    l.new(tc.outputs["Object"], crease.inputs["Vector"])

    ramp = n.new("ShaderNodeValToRGB")
    l.new(macro.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (*col_lo, 1.0)
    em = ramp.color_ramp.elements.new(0.55)
    em.color = (*col_mid, 1.0)
    ramp.color_ramp.elements[2].position = 0.84
    ramp.color_ramp.elements[2].color = (*col_hi, 1.0)

    # Darken pore valleys slightly for crisp micro-contrast
    pore_mix = n.new("ShaderNodeMix")
    pore_mix.data_type = "RGBA"
    pore_mix.blend_type = "MULTIPLY"
    pore_mix.inputs["Factor"].default_value = 0.34
    l.new(ramp.outputs["Color"], pore_mix.inputs["A"])
    l.new(grain.outputs["Distance"], pore_mix.inputs["B"])

    albedo_out = pore_mix.outputs["Result"]

    # Blend primary + micro grain height
    grain_comb = n.new("ShaderNodeMath")
    grain_comb.operation = "MULTIPLY_ADD"
    grain_comb.inputs[1].default_value = 0.32
    l.new(micro_grain.outputs["Distance"], grain_comb.inputs[0])
    l.new(grain.outputs["Distance"], grain_comb.inputs[2])
    height_sig = grain_comb.outputs["Value"]

    if scale_emboss:
        # Beast-king T4 & sovereign T5 sharp embossed dragonscale ridge grain
        sc_vor = n.new("ShaderNodeTexVoronoi")
        sc_vor.feature = "DISTANCE_TO_EDGE"
        sc_vor.inputs["Scale"].default_value = 44.0
        l.new(tc.outputs["Object"], sc_vor.inputs["Vector"])

        sc_crisp = n.new("ShaderNodeMapRange")
        sc_crisp.interpolation_type = "SMOOTHSTEP"
        sc_crisp.inputs["From Min"].default_value = 0.02
        sc_crisp.inputs["From Max"].default_value = 0.26
        sc_crisp.inputs["To Min"].default_value = 0.0
        sc_crisp.inputs["To Max"].default_value = 1.0
        l.new(sc_vor.outputs["Distance"], sc_crisp.inputs["Value"])

        # Deepen dragonscale interstitial crevices slightly in BaseColor so scales read crisply at 1K
        sc_albedo = n.new("ShaderNodeMix")
        sc_albedo.data_type = "RGBA"
        sc_albedo.blend_type = "MULTIPLY"
        sc_albedo.inputs["Factor"].default_value = 0.32
        l.new(albedo_out, sc_albedo.inputs["A"])
        l.new(sc_crisp.outputs["Result"], sc_albedo.inputs["B"])
        albedo_out = sc_albedo.outputs["Result"]

        sc_mul = n.new("ShaderNodeMath")
        sc_mul.operation = "MULTIPLY_ADD"
        sc_mul.inputs[1].default_value = 0.85
        l.new(sc_crisp.outputs["Result"], sc_mul.inputs[0])
        l.new(height_sig, sc_mul.inputs[2])
        height_sig = sc_mul.outputs["Value"]

    # Burnished darkened skived cut-edge accent along spiral roll end walls
    ew_attr = n.new("ShaderNodeAttribute")
    ew_attr.attribute_name = "edge_wear"
    ew_mul = n.new("ShaderNodeMix")
    ew_mul.data_type = "RGBA"
    ew_mul.blend_type = "MULTIPLY"
    l.new(ew_attr.outputs["Fac"], ew_mul.inputs["Factor"])
    l.new(albedo_out, ew_mul.inputs["A"])
    ew_mul.inputs["B"].default_value = (0.52, 0.44, 0.38, 1.0)
    albedo_out = ew_mul.outputs["Result"]

    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = r_min
    rough.inputs["To Max"].default_value = r_max
    l.new(macro.outputs["Fac"], rough.inputs["Value"])

    b_comb = n.new("ShaderNodeMath")
    b_comb.operation = "MULTIPLY_ADD"
    b_comb.inputs[1].default_value = 0.42
    l.new(crease.outputs["Fac"], b_comb.inputs[0])
    l.new(height_sig, b_comb.inputs[2])

    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.48 if scale_emboss else 0.34
    bump.inputs["Distance"].default_value = 0.0015
    l.new(b_comb.outputs["Value"], bump.inputs["Height"])

    l.new(albedo_out, bs.inputs["Base Color"])
    l.new(rough.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_strap_material(name, col_lo, col_mid, col_hi, r_min, r_max, stitch_col=(0.62, 0.50, 0.32), grain_scale=125.0):
    """Burnished harness leather strap shader with crisp twin saddle-stitching grooves & thread dashes."""
    m = make_leather_material(name, col_lo, col_mid, col_hi, r_min, r_max, grain_scale=grain_scale, scale_emboss=False)
    n = m.node_tree.nodes
    l = m.node_tree.links
    bs = next(nd for nd in n if nd.type == "BSDF_PRINCIPLED")
    base_src = bs.inputs["Base Color"].links[0].from_socket
    rough_src = bs.inputs["Roughness"].links[0].from_socket
    bump_nd = bs.inputs["Normal"].links[0].from_node
    bump_h_src = bump_nd.inputs["Height"].links[0].from_socket

    su = n.new("ShaderNodeAttribute")
    su.attribute_name = "strap_u"
    sv = n.new("ShaderNodeAttribute")
    sv.attribute_name = "strap_v"
    st = n.new("ShaderNodeAttribute")
    st.attribute_name = "strap_top"

    # Twin stitch track at |strap_u| == 0.72
    abs_u = n.new("ShaderNodeMath")
    abs_u.operation = "ABSOLUTE"
    l.new(su.outputs["Fac"], abs_u.inputs[0])

    d_track = n.new("ShaderNodeMath")
    d_track.operation = "SUBTRACT"
    d_track.inputs[1].default_value = 0.72
    l.new(abs_u.outputs["Value"], d_track.inputs[0])

    abs_track = n.new("ShaderNodeMath")
    abs_track.operation = "ABSOLUTE"
    l.new(d_track.outputs["Value"], abs_track.inputs[0])

    # Recessed stitch channel band (width ~0.11 in normalized strap_u)
    groove_band = n.new("ShaderNodeMapRange")
    groove_band.interpolation_type = "SMOOTHSTEP"
    groove_band.inputs["From Min"].default_value = 0.04
    groove_band.inputs["From Max"].default_value = 0.13
    groove_band.inputs["To Min"].default_value = 1.0
    groove_band.inputs["To Max"].default_value = 0.0
    l.new(abs_track.outputs["Value"], groove_band.inputs["Value"])

    # Mask groove to top surface of strap
    groove_mask = n.new("ShaderNodeMath")
    groove_mask.operation = "MULTIPLY"
    l.new(groove_band.outputs["Result"], groove_mask.inputs[0])
    l.new(st.outputs["Fac"], groove_mask.inputs[1])

    # Tight thread strip inside groove (width ~0.055)
    thread_band = n.new("ShaderNodeMapRange")
    thread_band.interpolation_type = "SMOOTHSTEP"
    thread_band.inputs["From Min"].default_value = 0.015
    thread_band.inputs["From Max"].default_value = 0.060
    thread_band.inputs["To Min"].default_value = 1.0
    thread_band.inputs["To Max"].default_value = 0.0
    l.new(abs_track.outputs["Value"], thread_band.inputs["Value"])

    # Periodic dash along strap arc length (stitch pitch ~7mm -> freq ~900 rad/m)
    v_freq = n.new("ShaderNodeMath")
    v_freq.operation = "MULTIPLY"
    v_freq.inputs[1].default_value = 880.0
    l.new(sv.outputs["Fac"], v_freq.inputs[0])

    v_cos = n.new("ShaderNodeMath")
    v_cos.operation = "COSINE"
    l.new(v_freq.outputs["Value"], v_cos.inputs[0])

    dash_mask = n.new("ShaderNodeMapRange")
    dash_mask.interpolation_type = "SMOOTHSTEP"
    dash_mask.inputs["From Min"].default_value = 0.05
    dash_mask.inputs["From Max"].default_value = 0.42
    dash_mask.inputs["To Min"].default_value = 0.0
    dash_mask.inputs["To Max"].default_value = 1.0
    l.new(v_cos.outputs["Value"], dash_mask.inputs["Value"])

    stitch_raw = n.new("ShaderNodeMath")
    stitch_raw.operation = "MULTIPLY"
    l.new(thread_band.outputs["Result"], stitch_raw.inputs[0])
    l.new(dash_mask.outputs["Result"], stitch_raw.inputs[1])

    stitch_mask = n.new("ShaderNodeMath")
    stitch_mask.operation = "MULTIPLY"
    l.new(stitch_raw.outputs["Value"], stitch_mask.inputs[0])
    l.new(st.outputs["Fac"], stitch_mask.inputs[1])

    # Darken recessed crease groove in albedo, then overlay waxed stitch thread color
    g_dark = n.new("ShaderNodeMix")
    g_dark.data_type = "RGBA"
    g_dark.blend_type = "MULTIPLY"
    l.new(groove_mask.outputs["Value"], g_dark.inputs["Factor"])
    l.new(base_src, g_dark.inputs["A"])
    g_dark.inputs["B"].default_value = (0.45, 0.42, 0.40, 1.0)

    s_col = n.new("ShaderNodeMix")
    s_col.data_type = "RGBA"
    s_col.blend_type = "MIX"
    l.new(stitch_mask.outputs["Value"], s_col.inputs["Factor"])
    l.new(g_dark.outputs["Result"], s_col.inputs["A"])
    s_col.inputs["B"].default_value = (*stitch_col, 1.0)
    l.new(s_col.outputs["Result"], bs.inputs["Base Color"])

    # Stitch thread is slightly matte/waxed (roughness ~0.62)
    s_rough = n.new("ShaderNodeMix")
    s_rough.data_type = "FLOAT"
    l.new(stitch_mask.outputs["Value"], s_rough.inputs["Factor"])
    l.new(rough_src, s_rough.inputs["A"])
    s_rough.inputs["B"].default_value = 0.60
    l.new(s_rough.outputs["Result"], bs.inputs["Roughness"])

    # Carve groove (-0.35) and raise stitch thread (+0.75) in bump height
    h_groove = n.new("ShaderNodeMath")
    h_groove.operation = "MULTIPLY_ADD"
    h_groove.inputs[1].default_value = -0.40
    l.new(groove_mask.outputs["Value"], h_groove.inputs[0])
    l.new(bump_h_src, h_groove.inputs[2])

    h_stitch = n.new("ShaderNodeMath")
    h_stitch.operation = "MULTIPLY_ADD"
    h_stitch.inputs[1].default_value = 0.85
    l.new(stitch_mask.outputs["Value"], h_stitch.inputs[0])
    l.new(h_groove.outputs["Value"], h_stitch.inputs[2])
    l.new(h_stitch.outputs["Value"], bump_nd.inputs["Height"])
    bump_nd.inputs["Strength"].default_value = 0.42
    return m


def make_metal_material(name, base_col, metallic=0.92, rough_lo=0.22, rough_hi=0.38):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    tc = n.new("ShaderNodeTexCoord")
    ns = n.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 55.0
    ns.inputs["Detail"].default_value = 6.0
    l.new(tc.outputs["Object"], ns.inputs["Vector"])
    bs.inputs["Base Color"].default_value = (*base_col, 1.0)
    bs.inputs["Metallic"].default_value = metallic
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value = rough_lo
    rough.inputs["To Max"].default_value = rough_hi
    l.new(ns.outputs["Fac"], rough.inputs["Value"])
    bump = n.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.0005
    l.new(ns.outputs["Fac"], bump.inputs["Height"])
    l.new(rough.outputs["Result"], bs.inputs["Roughness"])
    l.new(bump.outputs["Normal"], bs.inputs["Normal"])
    return m


def make_wax_material(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes
    l = m.node_tree.links
    n.clear()
    out = n.new("ShaderNodeOutputMaterial")
    bs = n.new("ShaderNodeBsdfPrincipled")
    l.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Base Color"].default_value = (0.36, 0.028, 0.032, 1.0)
    bs.inputs["Roughness"].default_value = 0.30
    bs.inputs["Metallic"].default_value = 0.0
    bs.inputs["Specular IOR Level"].default_value = 0.52
    return m


# ---------------------------------------------------------------------------
# Sculpted 3D Geometry Builders
# ---------------------------------------------------------------------------

def build_meat_chunk(cooked=False):
    """Authentic hand-sliced prime chuck meat chunk (~13.0 x 8.0 x 4.4 cm) with knife-cut facets & fat rim."""
    mat = make_meat_material("Mat_MeatChunk", cooked=cooked, is_large=False)
    # Start from subdivided beveled butcher cube-wedge so top/bottom & cut sides look hand-sliced, NOT an oval potato!
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    # Taper trapezoid butcher block shape
    for v in bm.verts:
        x, y, z = v.co
        # Wider on right (+X), slightly angled butcher slice on left (-X)
        sx = x * 0.128
        sy = y * (0.076 if x > 0 else 0.064) + (0.008 if (x > 0 and y > 0) else 0.0)
        sz = z * (0.044 if y > 0 else 0.036)
        v.co = Vector((sx, sy, sz))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=0.0075, segments=3, affect="EDGES", clamp_overlap=True)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=5, use_grid_fill=True)

    seed_off = Vector((1.7, -2.3, 0.9)) if not cooked else Vector((4.1, 1.2, -1.5))
    for v in bm.verts:
        sx, sy, sz = v.co
        # Organic curved butcher slice + subtle center muscle separation crease
        sy += 0.0055 * math.sin(sx * 24.0)
        crease = math.exp(-((sy - 0.004 + 0.005 * math.sin(sx * 30.0)) / 0.007) ** 2)
        if abs(sz) > 0.012:
            sz -= math.copysign(crease * 0.0022, sz)
        n1 = noise.noise(Vector((sx * 22.0, sy * 22.0, sz * 22.0)) + seed_off)
        n2 = noise.noise(Vector((sx * 58.0, sy * 20.0, sz * 42.0)) + seed_off * 1.9)
        sx += n1 * 0.0042
        sy += n1 * 0.0036
        sz += n1 * 0.0022 + n2 * 0.0010
        if cooked and sz > 0.010:
            diag = (sx * 0.78 + sy * 0.62) * 145.0
            groove = max(0.0, math.sin(diag) - 0.65)
            sz -= groove * 0.0024
        v.co = Vector((sx, sy, sz))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("MeatChunk")
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new("MeatChunk", mesh)
    bpy.context.scene.collection.objects.link(ob)
    set_obj_mat(ob, mat)
    return join_objects([ob], "SM_RoastedMeatChunk" if cooked else "SM_RawMeatChunk")


def build_large_steak(cooked=False):
    """Prime bone-in ribeye / tomahawk cut (~19.5 x 11.4 x 3.8 cm) with curved rib bone & butcher twine."""
    mat_meat = make_meat_material("Mat_LargeSteak", cooked=cooked, is_large=True)
    mat_bone = make_bone_material("Mat_SteakBone", cooked=cooked)
    mat_twine = make_rope_material(
        "Mat_ButcherTwine",
        (0.55, 0.48, 0.36) if not cooked else (0.18, 0.11, 0.06),
        (0.80, 0.73, 0.58) if not cooked else (0.36, 0.23, 0.12),
    )

    # 1. Sculpted thick ribeye loin slab (teardrop prime cut)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    seed_off = Vector((-3.2, 2.1, 0.7)) if not cooked else Vector((2.6, -4.4, 1.3))
    for v in bm.verts:
        p = v.co
        # Elongated ribeye profile: fuller left eye (-X), tapering gently toward right bone side (+X)
        rx = 0.082
        ry = 0.054 * (1.05 - 0.28 * max(0.0, p.x) + 0.14 * max(0.0, -p.x))
        rz = 0.0195
        sx = math.copysign(abs(p.x) ** 0.78, p.x) * rx
        sy = math.copysign(abs(p.y) ** 0.78, p.y) * ry
        sz = math.copysign(abs(p.z) ** 0.55, p.z) * rz
        # Natural kidney/teardrop bend of a real steak
        sy += 0.010 * math.cos(p.x * 1.8) - 0.005 * p.x
        # Spinalis fat seam valley across upper third
        seam = math.exp(-((sy - 0.016 - 0.008 * math.sin(sx * 24.0)) / 0.0075) ** 2)
        if abs(p.z) > 0.35:
            sz -= math.copysign(seam * 0.0020, sz)
        # Organic butcher trim noise
        n1 = noise.noise(Vector((sx * 22.0, sy * 22.0, sz * 22.0)) + seed_off)
        n2 = noise.noise(Vector((sx * 60.0, sy * 48.0, sz * 50.0)) + seed_off * 2.1)
        sx += n1 * 0.0042
        sy += n1 * 0.0038
        sz += n1 * 0.0020 + n2 * 0.0009
        # Crosshatch grill marks on cooked top & bottom
        if cooked and abs(p.z) > 0.35:
            g1 = max(0.0, math.sin((sx * 0.74 + sy * 0.67) * 145.0) - 0.68)
            g2 = max(0.0, math.sin((sx * 0.67 - sy * 0.74) * 145.0) - 0.72)
            sz -= math.copysign((g1 + g2 * 0.8) * 0.0022, sz)
        v.co = Vector((sx - 0.014, sy, sz))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m_meat = bpy.data.meshes.new("SteakMeat")
    bm.to_mesh(m_meat)
    bm.free()
    ob_meat = bpy.data.objects.new("SteakMeat", m_meat)
    bpy.context.scene.collection.objects.link(ob_meat)
    set_obj_mat(ob_meat, mat_meat)

    # 2. Curved ivory rib bone protruding from lower-right edge (+X)
    bone_pts = []
    for k in range(14):
        t = k / 13.0
        bx = 0.015 + t * 0.095
        by = -0.030 - 0.012 * math.sin(t * 2.2) + 0.016 * (t ** 2)
        bz = -0.001 + 0.0025 * math.sin(t * math.pi)
        bone_pts.append((bx, by, bz))
    ob_bone = create_tube_along_points("SteakBone", bone_pts, radius=0.0092, segs=16, closed=False, mat=mat_bone)
    # Taper and flatten bone into anatomical oval rib cross-section with flared knuckle end
    for v in ob_bone.data.vertices:
        t = np.clip((v.co.x - 0.015) / 0.095, 0.0, 1.0)
        flare = 1.0 + 0.38 * (t ** 3) + 0.16 * ((1.0 - t) ** 2)
        v.co.z *= 0.84 * flare
        v.co.y = -0.030 + (v.co.y + 0.030) * (1.0 + 0.14 * (t ** 2))
    ob_bone.data.update()

    # 3. Butcher's twine wrapping snugly around the waist (2 loops)
    parts = [ob_meat, ob_bone]
    for loop_idx, x_off in enumerate((-0.036, 0.006)):
        tw_pts = []
        for s in range(36):
            ang = 2.0 * math.pi * s / 36.0
            cy = 0.056 * math.cos(ang) + 0.004
            cz = 0.022 * math.sin(ang)
            tw_pts.append((x_off + 0.0015 * math.sin(ang * 2), cy, cz))
        parts.append(create_tube_along_points(f"Twine_{loop_idx}", tw_pts, radius=0.0016, segs=8, closed=True, mat=mat_twine, twist_grooves=3))

    return join_objects(parts, "SM_RoastedLargeSteak" if cooked else "SM_RawLargeSteak")


def build_leather_roll_core(name, length, r_inner, r_outer, turns, thickness, mat, wave_amp=0.003, emboss_ribs=False):
    """Build a thick spiral-rolled leather hide with adaptive low-waste topology & UV priority tags."""
    bm = bmesh.new()
    # Adaptive spiral sampling: fewer buried inner steps, smooth outer silhouette & front flap
    t_inner = np.linspace(0.0, 0.50, 18, endpoint=False)
    t_outer = np.linspace(0.50, 0.80, 22, endpoint=False)
    t_flap = np.linspace(0.80, 1.00, 9, endpoint=True)
    t_vals = np.concatenate([t_inner, t_outer, t_flap]).tolist()
    u_steps = len(t_vals)  # 49 adaptive steps (was 84 uniform)
    x_steps = 13 if emboss_ribs else 11  # along roll length X (was 26)
    verts_in = []
    verts_out = []

    for t in t_vals:
        if t <= 0.80:
            # Logarithmic spiral along YZ plane
            s = t / 0.80
            theta = s * turns * 2.0 * math.pi
            rad = r_inner + (r_outer - r_inner) * s
            cy = rad * math.cos(theta)
            cz = rad * math.sin(theta)
            ny, nz = math.cos(theta), math.sin(theta)
        else:
            # Smooth unrolled front flap draping forward (+Y) & down (-Z)
            s = (t - 0.80) / 0.20
            theta0 = turns * 2.0 * math.pi
            y0 = r_outer * math.cos(theta0)
            z0 = r_outer * math.sin(theta0)
            cy = y0 + s * 0.036
            cz = z0 - s * (r_outer * 0.85) + 0.005 * math.sin(s * math.pi)
            ny, nz = 0.45, 0.89
            l_n = math.hypot(ny, nz)
            ny, nz = ny / l_n, nz / l_n

        row_in = []
        row_out = []
        for j in range(x_steps):
            fx = (j / (x_steps - 1)) - 0.5
            # Natural organic edge waviness on ends (stronger for T1 rawhide)
            edge_wave = wave_amp * math.sin(t * 17.0 + fx * 6.0) + wave_amp * 0.5 * math.cos(t * 29.0)
            x = fx * length + edge_wave * (2.0 * abs(fx))
            # Slight center cinch waist where straps tighten the roll!
            cinch = 1.0 - 0.055 * math.exp(-((fx / 0.22) ** 2))
            if t > 0.80:
                cinch = 1.0
            py = cy * cinch
            pz = cz * cinch
            # Optional T4/T5 beast-king sculpted dorsal ridge ribs on outer turn
            rib = 0.0
            if emboss_ribs and t > 0.58:
                rib = 0.0014 * max(0.0, math.sin(fx * 28.0) * math.cos(t * 22.0))
            p_in = Vector((x, py - ny * (thickness * 0.5), pz - nz * (thickness * 0.5)))
            p_out = Vector((x, py + ny * (thickness * 0.5 + rib), pz + nz * (thickness * 0.5 + rib)))
            row_in.append(bm.verts.new(p_in))
            row_out.append(bm.verts.new(p_out))
        verts_in.append(row_in)
        verts_out.append(row_out)

    prio_lay = bm.faces.layers.int.new("uv_priority")
    edge_lay = bm.faces.layers.float.new("edge_wear")

    # Outer & inner surfaces with visibility-aware UV priority tagging
    for i in range(u_steps - 1):
        t_mid = 0.5 * (t_vals[i] + t_vals[i + 1])
        for j in range(x_steps - 1):
            near_end = (j == 0 or j == x_steps - 2)
            f_out = bm.faces.new((verts_out[i][j], verts_out[i][j + 1], verts_out[i + 1][j + 1], verts_out[i + 1][j]))
            f_out[prio_lay] = 0 if (t_mid < 0.45 and not near_end) else 1
            f_out[edge_lay] = 0.0

            f_in = bm.faces.new((verts_in[i][j], verts_in[i + 1][j], verts_in[i + 1][j + 1], verts_in[i][j + 1]))
            f_in[prio_lay] = 0 if (t_mid < 0.78 and not near_end) else 1
            f_in[edge_lay] = 0.0
    # Stitch side walls (j=0 and j=x_steps-1) -> visible coiled cut edges with darkened burnish
    for i in range(u_steps - 1):
        fw0 = bm.faces.new((verts_in[i][0], verts_out[i][0], verts_out[i + 1][0], verts_in[i + 1][0]))
        fw0[prio_lay] = 1
        fw0[edge_lay] = 1.0
        fw1 = bm.faces.new((verts_out[i][-1], verts_in[i][-1], verts_in[i + 1][-1], verts_out[i + 1][-1]))
        fw1[prio_lay] = 1
        fw1[edge_lay] = 1.0
    # Stitch start & end thickness caps (i=0 and i=u_steps-1)
    for j in range(x_steps - 1):
        fc0 = bm.faces.new((verts_in[0][j], verts_in[0][j + 1], verts_out[0][j + 1], verts_out[0][j]))
        fc0[prio_lay] = 0
        fc0[edge_lay] = 1.0
        fc1 = bm.faces.new((verts_out[-1][j], verts_out[-1][j + 1], verts_in[-1][j + 1], verts_in[-1][j]))
        fc1[prio_lay] = 1
        fc1[edge_lay] = 1.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    return ob


def create_buckle(name, loc, rot_euler, scale_xyz, mat):
    """Crisp 1-chamfer rectangular harness buckle frame + center tongue pin (hero UV priority)."""
    bm = bmesh.new()
    sx, sy, sz = scale_xyz
    bar = sx * 0.22
    # 4 frame bars
    bars = [
        ((0, -sy * 0.5, 0), (sx, bar, sz)),
        ((0, sy * 0.5, 0), (sx, bar, sz)),
        ((-sx * 0.5, 0, 0), (bar, sy + bar, sz)),
        ((sx * 0.5, 0, 0), (bar, sy + bar, sz)),
        # Center pin
        ((0, 0, sz * 0.22), (sx * 0.92, bar * 0.7, sz * 0.6)),
    ]
    for pos, dim in bars:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        for v in ret["verts"]:
            v.co.x = v.co.x * dim[0] + pos[0]
            v.co.y = v.co.y * dim[1] + pos[1]
            v.co.z = v.co.z * dim[2] + pos[2]
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bar * 0.22, segments=1, affect="EDGES", clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(rot_euler, "XYZ")
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def create_rivet(name, loc, radius, mat):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=radius)
    for v in bm.verts:
        if v.co.z < 0:
            v.co.z *= 0.35
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    set_obj_mat(ob, mat)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def create_wax_seal(name, loc, rot_euler, radius, mat_wax, mat_gold):
    """Hanging stamped crimson guild wax seal medallion with raised rim + inner boss."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=18, radius1=radius, radius2=radius * 0.94, depth=radius * 0.34)
    for v in bm.verts:
        ang = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        if r > radius * 0.6:
            wob = 1.0 + 0.08 * math.sin(ang * 5.0) + 0.05 * math.cos(ang * 9.0)
            v.co.x *= wob
            v.co.y *= wob
            if v.co.z > 0:
                v.co.z += radius * 0.06  # raised wax lip
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = Vector(loc)
    ob.rotation_euler = Euler(rot_euler, "XYZ")
    set_obj_mat(ob, mat_wax)
    smooth_mesh(ob)
    tag_uv_priority(ob, 2)
    return ob


def build_leather_tier(tier):
    """Build T1..T5 visually unmistakable leather bundles with optimized game topology."""
    if tier == 1:
        # T1 廉价皮革: warm pale ochre rawhide roll + wavy trim + braided hemp rope
        mat_hide = make_leather_material(
            "Mat_LeatherT1",
            (0.24, 0.145, 0.072), (0.42, 0.275, 0.140), (0.58, 0.415, 0.235),
            r_min=0.60, r_max=0.80, grain_scale=72.0,
        )
        mat_rope = make_rope_material("Mat_HempRopeT1", (0.28, 0.22, 0.13), (0.55, 0.46, 0.30))
        core = build_leather_roll_core("CoreT1", 0.215, 0.018, 0.050, 2.35, 0.0055, mat_hide, wave_amp=0.0065)
        parts = [core]
        # Triple-wrap rustic hemp cord around waist (28x7 smooth twisted cord)
        for k, xo in enumerate((-0.009, 0.0, 0.009)):
            pts = []
            for s in range(28):
                a = 2.0 * math.pi * s / 28.0
                r = 0.0525
                pts.append((xo + 0.002 * math.sin(a), r * math.cos(a), r * math.sin(a)))
            rp = create_tube_along_points(f"RopeT1_{k}", pts, 0.0036, segs=7, closed=True, mat=mat_rope, twist_grooves=3)
            tag_uv_priority(rp, 1)
            parts.append(rp)
        # Rustic knot + short cord tails on top-front
        knot_pts = [(0.0, 0.055, 0.012), (0.014, 0.060, 0.005), (0.022, 0.062, -0.012)]
        knot_pts2 = [(0.0, 0.055, 0.012), (-0.015, 0.061, 0.002), (-0.024, 0.060, -0.016)]
        t_a = create_tube_along_points("KnotTailA", knot_pts, 0.0034, segs=6, closed=False, mat=mat_rope, twist_grooves=3)
        t_b = create_tube_along_points("KnotTailB", knot_pts2, 0.0034, segs=6, closed=False, mat=mat_rope, twist_grooves=3)
        tag_uv_priority(t_a, 1)
        tag_uv_priority(t_b, 1)
        parts.extend([t_a, t_b, create_rivet("RopeKnot", (0.0, 0.056, 0.012), 0.0075, mat_rope)])
        return join_objects(parts, "SM_Leather_T1")

    if tier == 2:
        # T2 次级皮革: oiled chestnut saddle leather roll + twin saddle-stitched cinch straps + blackened iron buckles
        mat_hide = make_leather_material(
            "Mat_LeatherT2",
            (0.11, 0.045, 0.018), (0.24, 0.105, 0.042), (0.36, 0.175, 0.075),
            r_min=0.40, r_max=0.58, grain_scale=95.0,
        )
        mat_strap = make_strap_material(
            "Mat_StrapT2",
            (0.035, 0.016, 0.008), (0.075, 0.035, 0.018), (0.12, 0.058, 0.030),
            r_min=0.36, r_max=0.52, stitch_col=(0.48, 0.38, 0.24), grain_scale=110.0,
        )
        mat_iron = make_metal_material("Mat_IronT2", (0.18, 0.19, 0.21), metallic=0.88, rough_lo=0.30, rough_hi=0.44)
        core = build_leather_roll_core("CoreT2", 0.230, 0.018, 0.054, 2.55, 0.0062, mat_hide, wave_amp=0.0022)
        parts = [core]
        for idx, xo in enumerate((-0.056, 0.056)):
            pts = [(xo, 0.0575 * math.cos(2.0 * math.pi * s / 28.0), 0.0575 * math.sin(2.0 * math.pi * s / 28.0)) for s in range(28)]
            parts.append(create_strap_ribbon(f"StrapT2_{idx}", pts, width=0.019, thickness=0.0042, mat=mat_strap, closed=True))
            parts.append(create_buckle(f"BuckleT2_{idx}", (xo, 0.044, 0.041), (math.radians(44), 0.0, 0.0), (0.024, 0.022, 0.006), mat_iron))
        return join_objects(parts, "SM_Leather_T2")

    if tier == 3:
        # T3 普通皮革: rich burnished deep oxblood-walnut thick armor hide + saddle-stitched harness belts + antique brass hardware & rivets
        mat_hide = make_leather_material(
            "Mat_LeatherT3",
            (0.085, 0.022, 0.016), (0.19, 0.052, 0.036), (0.31, 0.098, 0.062),
            r_min=0.32, r_max=0.48, grain_scale=120.0,
        )
        mat_strap = make_strap_material(
            "Mat_StrapT3",
            (0.032, 0.014, 0.012), (0.068, 0.028, 0.022), (0.11, 0.048, 0.036),
            r_min=0.30, r_max=0.45, stitch_col=(0.62, 0.44, 0.20), grain_scale=130.0,
        )
        mat_brass = make_metal_material("Mat_BrassT3", (0.76, 0.56, 0.22), metallic=0.93, rough_lo=0.22, rough_hi=0.34)
        core = build_leather_roll_core("CoreT3", 0.242, 0.019, 0.057, 2.75, 0.0068, mat_hide, wave_amp=0.0012)
        parts = [core]
        for idx, xo in enumerate((-0.062, 0.062)):
            pts = [(xo, 0.061 * math.cos(2.0 * math.pi * s / 30.0), 0.061 * math.sin(2.0 * math.pi * s / 30.0)) for s in range(30)]
            parts.append(create_strap_ribbon(f"StrapT3_{idx}", pts, width=0.023, thickness=0.0048, mat=mat_strap, closed=True))
            parts.append(create_buckle(f"BuckleT3_{idx}", (xo, 0.047, 0.044), (math.radians(44), 0.0, 0.0), (0.029, 0.026, 0.007), mat_brass))
            # Brass dome rivets flanking the buckle
            for ang_deg in (12, 74, -22):
                ar = math.radians(ang_deg)
                parts.append(create_rivet(f"RivetT3_{idx}_{ang_deg}", (xo, 0.064 * math.cos(ar), 0.064 * math.sin(ar)), 0.0042, mat_brass))
        # Center decorative brass cinch band
        pts_c = [(0.0, 0.060 * math.cos(2.0 * math.pi * s / 30.0), 0.060 * math.sin(2.0 * math.pi * s / 30.0)) for s in range(30)]
        parts.append(create_strap_ribbon("CenterBandT3", pts_c, width=0.010, thickness=0.0038, mat=mat_brass, closed=True))
        return join_objects(parts, "SM_Leather_T3")

    if tier == 4:
        # T4 优质皮革: nocturnal obsidian-amethyst beast-king embossed scale hide + gilded ornate master clasp + dual gold-trimmed belts + crimson guild wax seal
        mat_hide = make_leather_material(
            "Mat_LeatherT4",
            (0.032, 0.020, 0.042), (0.072, 0.046, 0.095), (0.145, 0.092, 0.185),
            r_min=0.26, r_max=0.44, grain_scale=135.0, scale_emboss=True,
        )
        mat_strap = make_strap_material(
            "Mat_StrapT4",
            (0.018, 0.014, 0.024), (0.042, 0.032, 0.056), (0.075, 0.058, 0.096),
            r_min=0.26, r_max=0.40, stitch_col=(0.76, 0.60, 0.28), grain_scale=140.0,
        )
        mat_gold = make_metal_material("Mat_GoldT4", (0.90, 0.72, 0.30), metallic=0.95, rough_lo=0.18, rough_hi=0.28)
        mat_silver = make_metal_material("Mat_SilverT4", (0.76, 0.80, 0.86), metallic=0.95, rough_lo=0.18, rough_hi=0.28)
        mat_wax = make_wax_material("Mat_WaxSealT4")

        core = build_leather_roll_core("CoreT4", 0.252, 0.020, 0.060, 2.85, 0.0074, mat_hide, wave_amp=0.0008, emboss_ribs=True)
        parts = [core]
        # Dual side harness straps with silver-gold buckles + gilded edge trim rings
        for idx, xo in enumerate((-0.072, 0.072)):
            pts = [(xo, 0.0645 * math.cos(2.0 * math.pi * s / 32.0), 0.0645 * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
            parts.append(create_strap_ribbon(f"StrapT4_{idx}", pts, width=0.022, thickness=0.0050, mat=mat_strap, closed=True))
            parts.append(create_buckle(f"BuckleT4_{idx}", (xo, 0.050, 0.047), (math.radians(44), 0.0, 0.0), (0.028, 0.025, 0.0075), mat_gold))
            for side_dx in (-0.012, 0.012):
                pts_trim = [(xo + side_dx, 0.065 * math.cos(2.0 * math.pi * s / 26.0), 0.065 * math.sin(2.0 * math.pi * s / 26.0)) for s in range(26)]
                pip = create_tube_along_points(f"PipingT4_{idx}_{side_dx:+.3f}", pts_trim, 0.0016, segs=6, closed=True, mat=mat_gold)
                tag_uv_priority(pip, 1)
                parts.append(pip)
        # Broad sculpted center guild master-belt + ornate silver-gold clasp
        pts_mid = [(0.0, 0.0655 * math.cos(2.0 * math.pi * s / 32.0), 0.0655 * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
        parts.append(create_strap_ribbon("MasterBeltT4", pts_mid, width=0.032, thickness=0.0056, mat=mat_strap, closed=True))
        parts.append(create_buckle("MasterClaspOuterT4", (0.0, 0.052, 0.048), (math.radians(44), 0.0, 0.0), (0.040, 0.034, 0.0085), mat_gold))
        parts.append(create_buckle("MasterClaspInnerT4", (0.0, 0.053, 0.049), (math.radians(44), 0.0, 0.0), (0.026, 0.022, 0.0095), mat_silver))
        # Hanging crimson guild wax seal on front flap
        parts.append(create_wax_seal("GuildWaxSealT4", (0.0, 0.078, -0.010), (math.radians(66), 0.0, 0.0), 0.0175, mat_wax, mat_gold))
        parts.append(create_rivet("SealBossT4", (0.0, 0.081, -0.009), 0.0065, mat_gold))
        return join_objects(parts, "SM_Leather_T4")

    # T5 特级皮革: mythic pearl-ivory celestial dragonscale hide + deep royal-crimson gold-stitched harness belts + gold/platinum clasps + crimson wax crest
    mat_hide = make_leather_material(
        "Mat_LeatherT5",
        (0.56, 0.58, 0.64), (0.82, 0.83, 0.87), (0.96, 0.96, 0.98),
        r_min=0.22, r_max=0.36, grain_scale=145.0, scale_emboss=True,
    )
    mat_strap = make_strap_material(
        "Mat_StrapT5",
        (0.14, 0.014, 0.020), (0.28, 0.028, 0.036), (0.42, 0.052, 0.058),
        r_min=0.24, r_max=0.38, stitch_col=(0.94, 0.78, 0.32), grain_scale=150.0,
    )
    mat_gold = make_metal_material("Mat_GoldT5", (0.96, 0.80, 0.34), metallic=0.96, rough_lo=0.14, rough_hi=0.24)
    mat_plat = make_metal_material("Mat_PlatT5", (0.88, 0.91, 0.96), metallic=0.96, rough_lo=0.14, rough_hi=0.24)
    mat_wax = make_wax_material("Mat_WaxSealT5")

    core = build_leather_roll_core("CoreT5", 0.260, 0.020, 0.062, 2.95, 0.0076, mat_hide, wave_amp=0.0006, emboss_ribs=True)
    parts = [core]
    # Dual outer royal-crimson harness straps with tight gold piping, gold-platinum clasps, and gold dome rivets
    for idx, xo in enumerate((-0.076, 0.076)):
        pts = [(xo, 0.0660 * math.cos(2.0 * math.pi * s / 32.0), 0.0660 * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
        parts.append(create_strap_ribbon(f"StrapT5_{idx}", pts, width=0.023, thickness=0.0052, mat=mat_strap, closed=True))
        parts.append(create_buckle(f"BuckleOuterT5_{idx}", (xo, 0.052, 0.048), (math.radians(44), 0.0, 0.0), (0.030, 0.026, 0.0080), mat_gold))
        parts.append(create_buckle(f"BuckleInnerT5_{idx}", (xo, 0.053, 0.049), (math.radians(44), 0.0, 0.0), (0.017, 0.014, 0.0090), mat_plat))
        for side_dx in (-0.0125, 0.0125):
            pts_trim = [(xo + side_dx, 0.0666 * math.cos(2.0 * math.pi * s / 26.0), 0.0666 * math.sin(2.0 * math.pi * s / 26.0)) for s in range(26)]
            pip = create_tube_along_points(f"PipingT5_{idx}_{side_dx:+.3f}", pts_trim, 0.0017, segs=6, closed=True, mat=mat_gold)
            tag_uv_priority(pip, 1)
            parts.append(pip)
        for ang_deg in (10, 76, -24):
            ar = math.radians(ang_deg)
            parts.append(create_rivet(f"RivetT5_{idx}_{ang_deg}", (xo, 0.0692 * math.cos(ar), 0.0692 * math.sin(ar)), 0.0042, mat_gold))
    # Broad sovereign royal-crimson center belt with twin gold rails & ornate gold/platinum sovereign clasp
    pts_mid = [(0.0, 0.0672 * math.cos(2.0 * math.pi * s / 32.0), 0.0672 * math.sin(2.0 * math.pi * s / 32.0)) for s in range(32)]
    parts.append(create_strap_ribbon("MasterBeltT5", pts_mid, width=0.035, thickness=0.0058, mat=mat_strap, closed=True))
    for side_dx in (-0.0185, 0.0185):
        pts_c = [(side_dx, 0.0678 * math.cos(2.0 * math.pi * s / 26.0), 0.0678 * math.sin(2.0 * math.pi * s / 26.0)) for s in range(26)]
        rail = create_tube_along_points(f"CenterGoldRailT5_{side_dx:+.3f}", pts_c, 0.0020, segs=6, closed=True, mat=mat_gold)
        tag_uv_priority(rail, 1)
        parts.append(rail)
    parts.append(create_buckle("SovereignClaspOuterT5", (0.0, 0.054, 0.050), (math.radians(44), 0.0, 0.0), (0.043, 0.037, 0.0090), mat_gold))
    parts.append(create_buckle("SovereignClaspInnerT5", (0.0, 0.055, 0.051), (math.radians(44), 0.0, 0.0), (0.028, 0.024, 0.0100), mat_plat))
    parts.append(create_rivet("SovereignCenterGemT5", (0.0, 0.057, 0.053), 0.0070, mat_gold))
    # Sovereign crimson-and-gold double wax seal medallion on front flap
    parts.append(create_wax_seal("GuildWaxSealT5", (0.0, 0.080, -0.011), (math.radians(66), 0.0, 0.0), 0.0190, mat_wax, mat_gold))
    parts.append(create_rivet("SealRingT5", (0.0, 0.083, -0.010), 0.0080, mat_gold))
    parts.append(create_rivet("SealCoreT5", (0.0, 0.0855, -0.0095), 0.0044, mat_plat))
    return join_objects(parts, "SM_Leather_T5")


# ---------------------------------------------------------------------------
# Cycles 2K/1K PBR Baking (BaseColor, ORM [AO, Roughness, Metallic], NormalGL)
# ---------------------------------------------------------------------------

def bake_pbr_maps(ob, key):
    sc = bpy.context.scene
    sc.cycles.samples = 32
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob

    def bake_channel(chan_name, mode, colspace="Non-Color"):
        img = bpy.data.images.new(f"T_{key}_{chan_name}", width=TEX_SIZE, height=TEX_SIZE, alpha=False)
        img.colorspace_settings.name = colspace
        temp_nodes = []
        for mat in ob.data.materials:
            nt = mat.node_tree
            tex_node = nt.nodes.new("ShaderNodeTexImage")
            tex_node.image = img
            nt.nodes.active = tex_node
            temp_nodes.append((nt, tex_node))

        if mode == "BASECOLOR":
            # Bake via Diffuse Color pass (albedo only, independent of lighting)
            sc.render.bake.use_pass_direct = False
            sc.render.bake.use_pass_indirect = False
            sc.render.bake.use_pass_color = True
            # Temporarily zero metallic so Diffuse Color includes metallic albedo too!
            saved_met = []
            for mat in ob.data.materials:
                bs = next((nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
                if bs:
                    saved_met.append((bs, bs.inputs["Metallic"].default_value))
                    bs.inputs["Metallic"].default_value = 0.0
            bpy.ops.object.bake(type="DIFFUSE")
            for bs, mv in saved_met:
                bs.inputs["Metallic"].default_value = mv
        elif mode == "ROUGHNESS":
            bpy.ops.object.bake(type="ROUGHNESS")
        elif mode == "AO":
            bpy.ops.object.bake(type="AO")
        elif mode == "NORMAL":
            bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT")
        elif mode == "METALLIC":
            # Bake metallic via temporary Emit node per material
            saved_surf = []
            for mat in ob.data.materials:
                nt = mat.node_tree
                out_nd = next((nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"), None)
                bs = next((nd for nd in nt.nodes if nd.type == "BSDF_PRINCIPLED"), None)
                if out_nd and bs:
                    old_links = [(lk.from_socket, lk.to_socket) for lk in out_nd.inputs["Surface"].links]
                    saved_surf.append((nt, out_nd, old_links))
                    em = nt.nodes.new("ShaderNodeEmission")
                    mv = bs.inputs["Metallic"].default_value
                    em.inputs["Color"].default_value = (mv, mv, mv, 1.0)
                    nt.links.new(em.outputs["Emission"], out_nd.inputs["Surface"])
                    temp_nodes.append((nt, em))
            bpy.ops.object.bake(type="EMIT")
            for nt, out_nd, old_links in saved_surf:
                for lk in list(out_nd.inputs["Surface"].links):
                    nt.links.remove(lk)
                for fs, ts in old_links:
                    nt.links.new(fs, ts)

        arr = np.array(img.pixels[:], dtype=np.float32).reshape(TEX_SIZE, TEX_SIZE, 4)
        for nt, nd in temp_nodes:
            if nd.name in nt.nodes:
                nt.nodes.remove(nd)
        bpy.data.images.remove(img)
        return arr

    bc = bake_channel("BaseColor", "BASECOLOR", colspace="sRGB")
    ao = bake_channel("AO", "AO", colspace="Non-Color")
    rg = bake_channel("Roughness", "ROUGHNESS", colspace="Non-Color")
    mt = bake_channel("Metallic", "METALLIC", colspace="Non-Color")
    nm = bake_channel("NormalGL", "NORMAL", colspace="Non-Color")

    # Pack ORM: R=AO, G=Roughness, B=Metallic
    orm = np.zeros_like(ao)
    orm[:, :, 0] = np.clip(ao[:, :, 0], 0.0, 1.0)
    orm[:, :, 1] = np.clip(rg[:, :, 0], 0.04, 1.0)
    orm[:, :, 2] = np.clip(mt[:, :, 0], 0.0, 1.0)
    orm[:, :, 3] = 1.0

    def save_rgba_array(arr, filepath, is_srgb=False):
        img = bpy.data.images.new(filepath.stem, width=TEX_SIZE, height=TEX_SIZE, alpha=False)
        img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        img.pixels.foreach_set(arr.ravel().tolist())
        img.filepath_raw = str(filepath)
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    p_bc = SRC_ROOT / "Maps" / f"T_{key}_BaseColor.png"
    p_orm = SRC_ROOT / "Maps" / f"T_{key}_ORM.png"
    p_nm = SRC_ROOT / "Maps" / f"T_{key}_NormalGL.png"
    save_rgba_array(bc, p_bc, is_srgb=True)
    save_rgba_array(orm, p_orm, is_srgb=False)
    save_rgba_array(nm, p_nm, is_srgb=False)

    # Replace multi-material slots with single unified baked PBR material for clean 1-draw-call runtime & icon studio
    m = bpy.data.materials.new(f"M_{key}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bs = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bs.outputs["BSDF"], out.inputs["Surface"])
    bs.inputs["Specular IOR Level"].default_value = 0.44

    t_bc = nt.nodes.new("ShaderNodeTexImage")
    t_bc.image = bpy.data.images.load(str(p_bc), check_existing=True)
    t_bc.image.colorspace_settings.name = "sRGB"

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(p_orm), check_existing=True)
    t_orm.image.colorspace_settings.name = "Non-Color"

    t_nm = nt.nodes.new("ShaderNodeTexImage")
    t_nm.image = bpy.data.images.load(str(p_nm), check_existing=True)
    t_nm.image.colorspace_settings.name = "Non-Color"

    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])

    # Multiply AO gently into BaseColor for crisp Cycles icon depth
    ao_mul = nt.nodes.new("ShaderNodeMix")
    ao_mul.data_type = "RGBA"
    ao_mul.blend_type = "MULTIPLY"
    ao_mul.inputs["Factor"].default_value = 0.55
    nt.links.new(t_bc.outputs["Color"], ao_mul.inputs["A"])
    nt.links.new(sep.outputs["Red"], ao_mul.inputs["B"])

    nrm = nt.nodes.new("ShaderNodeNormalMap")
    nrm.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nm.outputs["Color"], nrm.inputs["Color"])

    nt.links.new(ao_mul.outputs["Result"], bs.inputs["Base Color"])
    nt.links.new(sep.outputs["Green"], bs.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bs.inputs["Metallic"])
    nt.links.new(nrm.outputs["Normal"], bs.inputs["Normal"])

    set_obj_mat(ob, m)
    return p_bc, p_orm, p_nm


# ---------------------------------------------------------------------------
# Export LOD0 / LOD1 / LOD2 FBX & Render Cold-Steel Studio Icons
# ---------------------------------------------------------------------------

def export_lods(ob, sm_name, is_leather=False):
    """Export LOD0/LOD1/LOD2 FBX files with tighter pickup decimation ratios for leathers."""
    ratios = ((0, 1.0), (1, 0.38), (2, 0.14)) if is_leather else ((0, 1.0), (1, 0.50), (2, 0.24))
    tris = {}
    for lod_idx, ratio in ratios:
        dup = ob.copy()
        dup.data = ob.data.copy()
        bpy.context.scene.collection.objects.link(dup)
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        if ratio < 0.99:
            dec = dup.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = ratio
            dec.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier=dec.name)
        tri_cnt = sum(len(p.vertices) - 2 for p in dup.data.polygons)
        tris[f"LOD{lod_idx}"] = tri_cnt
        suffix = "" if lod_idx == 0 else f"_LOD{lod_idx}"
        fbx_path = SRC_ROOT / "Export" / f"{sm_name}{suffix}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={"MESH"},
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            add_leaf_bones=False,
            bake_anim=False,
        )
        bpy.data.objects.remove(dup, do_unlink=True)
    return tris


def measure_icon_luma(png_path):
    img = bpy.data.images.load(str(png_path), check_existing=False)
    w, h = img.size
    arr = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)
    bpy.data.images.remove(img)
    mask = arr[:, :, 3] > 0.1
    if not np.any(mask):
        return 0.05, 0.0, 0.0
    rgb = arr[mask, :3]
    luma_lin = float(np.mean(0.2126 * rgb[:, 0] + 0.7152 * rgb[:, 1] + 0.0722 * rgb[:, 2]))
    ys, xs = np.where(mask)
    fill_x = float(xs.max() - xs.min() + 1) / float(w)
    fill_y = float(ys.max() - ys.min() + 1) / float(h)
    return luma_lin, fill_x, fill_y


def render_studio_icon(ob, item_id, width, height, cam_offset, target_luma_srgb=112.0, fill_target=0.89):
    sc = bpy.context.scene
    for o in list(sc.objects):
        if o.type in ("LIGHT", "CAMERA"):
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "MESH":
            o.hide_render = (o != ob)
    ob.hide_render = False
    bpy.context.view_layer.update()

    coords = np.array([tuple(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64)
    center = Vector((coords.min(0) + coords.max(0)) * 0.5)
    span = float(np.max(coords.max(0) - coords.min(0)))

    cd = bpy.data.cameras.new("IconCam")
    cd.type = "ORTHO"
    cd.clip_start = 0.001
    cam = bpy.data.objects.new("IconCam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.location = center + Vector(cam_offset).normalized() * (span * 3.2)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()

    inv = cam.matrix_world.inverted()
    proj = np.array([tuple(inv @ Vector(p)) for p in coords], dtype=np.float64)
    lo, hi = proj.min(0), proj.max(0)
    aspect = float(width) / float(height)
    # In Blender ortho camera, ortho_scale corresponds to the larger sensor dimension
    span_x = hi[0] - lo[0]
    span_y = hi[1] - lo[1]
    if aspect >= 1.0:
        cd.ortho_scale = float(max(span_x, span_y * aspect) / fill_target)
    else:
        cd.ortho_scale = float(max(span_x / aspect, span_y) / fill_target)
    cam.location += cam.rotation_euler.to_matrix() @ Vector(((lo[0] + hi[0]) * 0.5, (lo[1] + hi[1]) * 0.5, 0.0))
    bpy.context.view_layer.update()

    basis = cam.rotation_euler.to_matrix()
    for lname, off, power, lsize, rgb in (
        ("Key",  (-0.82,  0.70,  1.45), 40.0, 1.25, (1.00, 0.97, 0.92)),
        ("Fill", ( 0.95,  0.18,  1.25), 22.0, 1.65, (0.90, 0.94, 1.00)),
        ("RimR", ( 0.85,  0.62, -0.82), 34.0, 0.95, (0.96, 0.98, 1.00)),
        ("RimL", (-0.85,  0.58, -0.82), 26.0, 1.00, (0.94, 0.96, 1.00)),
    ):
        ld = bpy.data.lights.new(lname, "AREA")
        ld.energy = power * span * span
        ld.size = lsize * span
        ld.color = rgb
        lo_l = bpy.data.objects.new(lname, ld)
        sc.collection.objects.link(lo_l)
        lo_l.location = center + basis @ (Vector(off) * span)
        lo_l.rotation_euler = (center - lo_l.location).to_track_quat("-Z", "Y").to_euler()

    world = bpy.data.worlds.new("StudioWorld")
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.42, 0.44, 0.48, 1.0)
        bg.inputs[1].default_value = 0.34
    sc.world = world

    sc.render.resolution_x = width
    sc.render.resolution_y = height
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.view_settings.exposure = -0.25
    sc.view_settings.gamma = 1.0

    out_png = SRC_ROOT / "Icons" / f"{item_id}.png"
    target_lin = ((target_luma_srgb / 255.0 + 0.055) / 1.055) ** 2.4
    sc.render.filepath = str(out_png)
    luma_lin, fx, fy = 0.1, 0.0, 0.0
    for attempt in range(3):
        sc.cycles.samples = 36 if attempt < 2 else 96
        bpy.ops.render.render(write_still=True)
        luma_lin, fx, fy = measure_icon_luma(out_png)
        if attempt == 2:
            break
        delta = math.log2(max(target_lin, 1e-6) / max(luma_lin, 1e-6))
        if abs(delta) < 0.10:
            sc.cycles.samples = 96
            bpy.ops.render.render(write_still=True)
            luma_lin, fx, fy = measure_icon_luma(out_png)
            break
        sc.view_settings.exposure = float(np.clip(sc.view_settings.exposure + delta * 0.85, -3.0, 2.2))

    return out_png, luma_lin, fx, fy


# ---------------------------------------------------------------------------
# Main Pipeline
# ---------------------------------------------------------------------------

SPECS = [
    # (item_id, key, sm_name, builder_fn, icon_w, icon_h, cam_offset, target_luma)
    ("raw_meat_chunk",      "RawMeatChunk",      "SM_RawMeatChunk",      lambda: build_meat_chunk(False), 320, 320, (0.28, -0.78, 0.92), 108.0),
    ("roasted_meat_chunk",  "RoastedMeatChunk",  "SM_RoastedMeatChunk",  lambda: build_meat_chunk(True),  320, 320, (0.28, -0.78, 0.92), 104.0),
    ("raw_large_steak",     "RawLargeSteak",     "SM_RawLargeSteak",     lambda: build_large_steak(False), 640, 320, (0.14, -0.62, 1.05), 114.0),
    ("roasted_large_steak", "RoastedLargeSteak", "SM_RoastedLargeSteak", lambda: build_large_steak(True),  640, 320, (0.14, -0.62, 1.05), 108.0),
    ("leather_t1",          "Leather_T1",        "SM_Leather_T1",        lambda: build_leather_tier(1),   320, 320, (0.48,  0.88, 0.56), 124.0),
    ("leather_t2",          "Leather_T2",        "SM_Leather_T2",        lambda: build_leather_tier(2),   320, 320, (0.48,  0.88, 0.56), 108.0),
    ("leather_t3",          "Leather_T3",        "SM_Leather_T3",        lambda: build_leather_tier(3),   320, 320, (0.48,  0.88, 0.56), 104.0),
    ("leather_t4",          "Leather_T4",        "SM_Leather_T4",        lambda: build_leather_tier(4),   320, 320, (0.48,  0.88, 0.56), 98.0),
    ("leather_t5",          "Leather_T5",        "SM_Leather_T5",        lambda: build_leather_tier(5),   320, 320, (0.48,  0.88, 0.56), 152.0),
]

import sys
only_meats = "--only-meats" in sys.argv
only_leathers = "--only-leathers" in sys.argv
only_leather_t5 = "--only-leather-t5" in sys.argv
manifest_fp = SRC_ROOT / "authoring_manifest.json"
existing_by_id = {}
if (only_meats or only_leathers or only_leather_t5) and manifest_fp.is_file():
    for r in json.loads(manifest_fp.read_text(encoding="utf-8")).get("items", []):
        existing_by_id[r["item_id"]] = r

manifest = []
for item_id, key, sm_name, builder, iw, ih, cam_off, luma_tgt in SPECS:
    is_leather = item_id.startswith("leather_")
    if only_meats and is_leather and item_id in existing_by_id:
        manifest.append(existing_by_id[item_id])
        print(f"KEPT     {item_id:20s} (unchanged approved leather)")
        continue
    if only_leathers and not is_leather and item_id in existing_by_id:
        manifest.append(existing_by_id[item_id])
        print(f"KEPT     {item_id:20s} (unchanged approved meat)")
        continue
    if only_leather_t5 and item_id != "leather_t5" and item_id in existing_by_id:
        manifest.append(existing_by_id[item_id])
        print(f"KEPT     {item_id:20s} (unchanged approved asset)")
        continue
    reset_scene()
    ob = builder()
    if is_leather:
        unwrap_leather_priority_uv(ob)
    else:
        unwrap_for_bake(ob)
    p_bc, p_orm, p_nm = bake_pbr_maps(ob, key)
    lods = export_lods(ob, sm_name, is_leather=is_leather)
    out_png, luma_lin, fx, fy = render_studio_icon(ob, item_id, iw, ih, cam_off, target_luma_srgb=luma_tgt)
    blend_path = SRC_ROOT / "Blends" / f"{sm_name}.blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    dims_cm = [round(float(v) * 100.0, 2) for v in ob.dimensions]
    row = {
        "item_id": item_id,
        "key": key,
        "mesh_name": sm_name,
        "dimensions_cm": dims_cm,
        "lods": lods,
        "icon_px": [iw, ih],
        "icon_fill": [round(fx, 3), round(fy, 3)],
        "icon_luma_lin": round(luma_lin, 4),
        "maps": [str(p_bc), str(p_orm), str(p_nm)],
        "blend": str(blend_path),
        "icon": str(out_png),
    }
    manifest.append(row)
    print(f"AUTHORED {item_id:20s} dims_cm={dims_cm} lods={lods} icon={iw}x{ih} fill=({fx:.2f},{fy:.2f})")

manifest_fp.write_text(
    json.dumps({"items": manifest}, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("WILDLIFE_LOOT_BLENDER_AUTHOR_OK", len(manifest))
