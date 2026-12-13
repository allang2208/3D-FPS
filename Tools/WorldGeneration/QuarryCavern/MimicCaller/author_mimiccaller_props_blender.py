"""Blender 5.1 procedural author for mimicCaller (「模仿声音的求救者」) cavern props.

  1. SM_CAV_MimicCaller_CharredRemains — the huddle silhouette of SK_MimicSprite (posed body baked from
     A_MimicSprite_DisguiseHuddle f0 via huddle_body_pose.npz), blades removed, tipped onto its side into a curled
     corpse, decimated, char-lumped, with exposed charred bone accents (rib arcs, vertebrae, forearm bone stubs).
     Vertex colour: R = ember-crack heat mask, G = bone mask (read by M_CAV_MimicCaller_Charred). Base at Z = 0.
  2. SM_MimicCaller_HallucinationEyes — one 14 x 5 cm quad facing local +X (UE), UV0 spans the pair of eye glints.

Run after Tools/Monsters/MimicSprite/disguise_author_blender.py:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python author_mimiccaller_props_blender.py
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

PROPS_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\MimicCaller\Props")
NPZ = PROPS_DIR / "huddle_body_pose.npz"
REVIEW_DIR = Path(r"F:\FPSGAMEData\ArtReviews\MimicCaller_20261211")
TARGET_BODY_TRIS = 12000


def new_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.01
    return sc


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def tube(bm, col, pts, radii, sides=6, rgb=(0.15, 1.0, 0.0)):
    rings = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        a = d.cross(up).normalized()
        b = d.cross(a).normalized()
        ring = [bm.verts.new(p + (a * math.cos(math.tau * k / sides) + b * math.sin(math.tau * k / sides)) * radii[i]) for k in range(sides)]
        rings.append(ring)
    faces = []
    for ra, rb in zip(rings[:-1], rings[1:]):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append(bm.faces.new((ra[k], ra[j], rb[j], rb[k])))
    faces.append(bm.faces.new(list(reversed(rings[0]))))
    faces.append(bm.faces.new(list(rings[-1])))
    for fc in faces:
        for lp in fc.loops:
            lp[col] = (rgb[0], rgb[1], rgb[2], 1.0)


def knob(bm, col, c, r, rgb=(0.15, 1.0, 0.0)):
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r)
    for v in res["verts"]:
        v.co += c
    for fc in {f for v in res["verts"] for f in v.link_faces}:
        for lp in fc.loops:
            lp[col] = (rgb[0], rgb[1], rgb[2], 1.0)


def build_remains():
    data = np.load(NPZ)
    verts = data["verts"]
    tris = data["tris"]
    blade = data["blade"]
    keep = ~blade[tris].any(axis=1)
    tris = tris[keep]
    bm = bmesh.new()
    bv = [bm.verts.new(Vector(v)) for v in verts]
    for t in tris:
        try:
            bm.faces.new((bv[t[0]], bv[t[1]], bv[t[2]]))
        except ValueError:
            pass
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.05)
    me = bpy.data.meshes.new("Body")
    bm.to_mesh(me)
    bm.free()
    body = link(bpy.data.objects.new("Body", me))
    bpy.context.view_layer.objects.active = body
    body.select_set(True)
    dec = body.modifiers.new("Dec", "DECIMATE")
    dec.ratio = min(1.0, TARGET_BODY_TRIS / max(1, len(me.polygons)))
    bpy.ops.object.modifier_apply(modifier=dec.name)

    # char lumps + shrink toward the body centre
    me = body.data
    me.calc_loop_triangles()
    centre = Vector(data["bone_spine_02"])
    for v in me.vertices:
        n = v.normal
        h = noise.noise(v.co * 0.11) * 1.1 + noise.noise(v.co * 0.37 + Vector((7, 3, 1))) * 0.45
        v.co = v.co + n * h
        v.co = centre + (v.co - centre) * 0.975

    # vertex colours: R = ember heat (hotter in creases/underside), G = bone mask (0)
    col = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    for poly in me.polygons:
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            heat = 0.35 + 0.65 * max(0.0, noise.noise(co * 0.06 + Vector((11, 5, 2))))
            col.data[li].color = (heat, 0.0, 0.0, 1.0)

    # --- charred bone accents, snapped to the body surface ---
    bvh = BVHTree.FromObject(body, bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bcol = bm.loops.layers.color.new("Col")

    def surf(origin, direction, push=0.25):
        hit = bvh.ray_cast(origin, direction.normalized(), 80.0)
        if hit[0] is None:
            return None
        loc = hit[0]
        if (loc - origin).length > 26.0:
            return None
        return loc + direction.normalized() * push

    sp = [Vector(data[f"bone_spine_0{i}"]) for i in range(1, 6)]
    pel = Vector(data["bone_pelvis"])
    # local frame of the upper torso
    up_ax = (sp[4] - sp[1]).normalized()
    lat = Vector((1, 0, 0))
    back = up_ax.cross(lat).normalized()
    if back.y < 0:
        back = -back
    rng = random.Random(5)
    n_ribs = 0
    for ri, frac in enumerate((0.25, 0.42, 0.58, 0.74, 0.88)):
        c = sp[1].lerp(sp[4], frac)
        pts = []
        for k in range(15):
            a = math.radians(-105 + 210 * k / 14.0)
            d = back * math.cos(a) + lat * math.sin(a) - up_ax * 0.18 * abs(math.sin(a))
            p = surf(c, d, push=0.15)
            if p is not None:
                pts.append(p)
        if len(pts) >= 5:
            n_ribs += 1
            r = 0.85 - 0.06 * ri
            tube(bm, bcol, pts, [r * (0.7 + 0.3 * math.sin(math.pi * i / (len(pts) - 1))) for i in range(len(pts))], sides=5)
    for i in range(14):
        c = pel.lerp(sp[4], i / 13.0)
        p = surf(c, back, push=0.4)
        if p is not None:
            knob(bm, bcol, p, 1.5 + 0.3 * rng.random())
    for s in ("l", "r"):
        la = Vector(data[f"bone_lowerarm_{s}"])
        hd = Vector(data[f"bone_hand_{s}"])
        d = (hd - la).normalized()
        side = d.cross(Vector((0, 0, 1))).normalized()
        for off, rr in ((1.0, 1.05), (-1.0, 0.85)):
            a = la.lerp(hd, 0.55) + side * off * 1.1
            b = hd + d * 4.0 + side * off * 0.8
            tube(bm, bcol, [a, a.lerp(b, 0.5), b], [rr, rr * 0.8, rr * 0.9], sides=6)
        knob(bm, bcol, hd + d * 4.6, 1.8)
    bm_me = bpy.data.meshes.new("Bones")
    bm.to_mesh(bm_me)
    bm.free()
    bones = link(bpy.data.objects.new("Bones", bm_me))

    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bones.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    obj = body
    obj.name = "SM_CAV_MimicCaller_CharredRemains"
    obj.data.name = obj.name

    # tip the huddle onto its right side into a curled corpse lying on the floor, centred, base at Z = 0
    me = obj.data
    R = Matrix.Rotation(math.radians(-72.0), 4, "Y") @ Matrix.Rotation(math.radians(8.0), 4, "X")
    me.transform(R)
    co = np.array([v.co[:] for v in me.vertices])
    cx, cy = 0.5 * (co[:, 0].min() + co[:, 0].max()), 0.5 * (co[:, 1].min() + co[:, 1].max())
    me.transform(Matrix.Translation(Vector((-cx, -cy, -co[:, 2].min()))))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = ((c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y))
            uv.data[li].uv = (uv.data[li].uv[0] * 0.02, uv.data[li].uv[1] * 0.02)
    co = np.array([v.co[:] for v in me.vertices])
    stats = {"tris": len(me.polygons), "ribs": n_ribs, "bbox_min": co.min(axis=0).round(2).tolist(), "bbox_max": co.max(axis=0).round(2).tolist()}
    return obj, stats


def build_eyes():
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    w, h = 7.0, 2.5
    vs = [bm.verts.new(Vector(c)) for c in ((0, -w, -h), (0, w, -h), (0, w, h), (0, -w, h))]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.x < 0:
        f.normal_flip()
    for lp in f.loops:
        y, z = lp.vert.co.y, lp.vert.co.z
        lp[uvl].uv = ((y + w) / (2 * w), (z + h) / (2 * h))
    me = bpy.data.meshes.new("SM_MimicCaller_HallucinationEyes")
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new("SM_MimicCaller_HallucinationEyes", me))


def export_static(obj, path, smooth="FACE"):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(filepath=str(path), use_selection=True, object_types={"MESH"}, global_scale=1.0,
                             apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", axis_forward="-Y", axis_up="Z",
                             mesh_smooth_type=smooth, use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def render_preview(obj):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "VERTEX"
    sc.render.resolution_x = 900
    sc.render.resolution_y = 450
    bpy.ops.mesh.primitive_plane_add(size=600.0)
    cd = bpy.data.cameras.new("C")
    cd.lens = 35
    cam = link(bpy.data.objects.new("C", cd))
    sc.camera = cam
    cam.location = (150, -170, 120)
    cam.rotation_euler = (Vector((0, 0, 20)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(REVIEW_DIR / "MimicCaller_CharredRemains_Preview.png")
    bpy.ops.render.render(write_still=True)


def main():
    new_scene()
    remains, st = build_remains()
    eyes = build_eyes()
    export_static(remains, PROPS_DIR / "SM_CAV_MimicCaller_CharredRemains.fbx", smooth="FACE")
    export_static(eyes, PROPS_DIR / "SM_MimicCaller_HallucinationEyes.fbx")
    render_preview(remains)
    bpy.ops.wm.save_as_mainfile(filepath=str(PROPS_DIR / "MimicCaller_Props_Master.blend"))
    rep = {"charred_remains": st, "eyes": {"size_cm": [14.0, 5.0], "facing": "+X (UE)"},
           "fbx": [str(PROPS_DIR / "SM_CAV_MimicCaller_CharredRemains.fbx"), str(PROPS_DIR / "SM_MimicCaller_HallucinationEyes.fbx")]}
    (PROPS_DIR / "props_authoring_report.json").write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("[MIMICCALLER_PROPS_DONE]", json.dumps(rep), flush=True)


if __name__ == "__main__":
    main()
