"""Blender 5.1, background: one UV-driven pressure surface, three authored LODs."""
import json
from math import cos, pi, radians, sin, tan
from pathlib import Path
import sys

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "V2"))
import paths

BATCH = "Shriek_V4_H_20261224"
SOURCE = paths.BASE / BATCH
NAME = "SM_Belltail_Shriek"


def surface(level):
    verts, quads, uv = [], [], []
    sectors, rows = [(96, 14), (48, 8), (24, 4)][level]

    def ribbon(start, span, radius, segments):
        base = len(verts)
        for i in range(rows + 1):
            t = .012 + .988 * i / rows
            for j in range(segments + 1):
                s = j / segments
                angle = start + span * s
                if radius < 1:
                    angle += .14 * sin(5*t + start)
                ripple = .015 * sin(6*angle - 8*t) + .009 * cos(11*angle + 3*t)
                # Slightly convex front and a flatter lower edge. The outer
                # rim stays inside the horizontal half-angle at every LOD.
                x = 100 * t * (1 - .055 * cos(angle)**2 * t)
                r = x * tan(radians(28)) * (radius - .025 + ripple)
                verts.append((x, r*cos(angle), r*.65*sin(angle)))
                # UE imports V inverted. U=2..3 identifies the inner arcs.
                uv.append((t if radius == 1 else t + 2, 1 - s))
                if i and j:
                    k = base + i * (segments+1) + j
                    quads.append((k-segments-2, k-segments-1, k, k-1))

    ribbon(0, 2*pi, 1, sectors)
    if level < 2:
        for start, length, radius in [(.24, 1.55, .85), (2.1, 1.24, .78),
                                      (3.7, 1.1, .87), (5.05, 1.2, .8)]:
            ribbon(start, length, radius, sectors // 5)
    data = bpy.data.meshes.new(NAME + "_Surface")
    data.from_pydata(verts, [], quads)
    data.update()
    layer = data.uv_layers.new(name="Pressure")
    for loop in data.loops:
        layer.data[loop.index].uv = uv[loop.vertex_index]
    for face in data.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(NAME + (f"_LOD{level}" if level else ""), data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    units = bpy.context.scene.unit_settings
    units.system, units.scale_length = "METRIC", .01
    SOURCE.mkdir(parents=True, exist_ok=True)
    lods = []
    for level in range(3):
        obj = surface(level)
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(filepath=str(SOURCE / (obj.name + ".fbx")), use_selection=True,
                                 object_types={"MESH"}, axis_forward="-Y", axis_up="Z",
                                 apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE",
                                 mesh_smooth_type="FACE", use_tspace=False, bake_anim=False)
        lods.append(dict(name=obj.name, triangles=2 * len(obj.data.polygons)))
        obj.select_set(False)
        obj.hide_set(level > 0)
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE / (NAME + ".blend")))
    out = paths.RECEIPT.parent / BATCH
    out.mkdir(parents=True, exist_ok=True)
    (out / "mesh.json").write_text(json.dumps(lods, indent=2), encoding="utf8")


if __name__ == "__main__":
    build()
