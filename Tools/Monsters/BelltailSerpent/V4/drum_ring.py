"""Blender 5.1: a raised circular pressure front and its low trailing lip."""
from math import cos, pi, sin
from pathlib import Path
import sys
import bpy

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import shriek_mesh as io


def surface(level):
    vertices, quads, uvs = [], [], []
    n = (160, 80, 40)[level]
    profile = [(76, 1), (81, 3), (85, 10), (89, 5), (95, 12), (99, 32),
               (100, 43), (101, 33), (104, 6), (108, 1)]
    if level == 2:
        profile = [profile[i] for i in (0, 2, 3, 6, 8, 9)]
    for j, (radius, height) in enumerate(profile):
        for i in range(n+1):
            a = i * 2*pi/n
            z = height * (1+.105*sin(12*a)+.037*sin(17*a))
            vertices.append((radius*cos(a), radius*sin(a), z))
            uvs.append(((radius-76)/32, 1-i/n))
            if i and j:
                k = j*(n+1)+i
                quads.append((k-n-2, k-1, k, k-n-1))
    name = io.NAME + (f"_LOD{level}" if level else "")
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], quads)
    data.update()
    uv = data.uv_layers.new(name="Ridge")
    for loop in data.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    for face in data.polygons:
        face.use_smooth = True
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


if __name__ == "__main__":
    io.BATCH = "Motion_V4_I_20261224"
    io.SOURCE = io.paths.BASE / io.BATCH / "Ring"
    io.NAME = "SM_Belltail_DrumRing"
    io.surface = surface
    io.build()
