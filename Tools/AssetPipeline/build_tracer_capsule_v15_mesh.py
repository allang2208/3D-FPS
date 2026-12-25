"""Generate SM_BallisticTracerCapsule.fbx and .blend in Blender 5.1.

Unit-normalized smooth 3D capsule mesh along +Z (tail at -50 cm, nose at +50 cm,
diameter 100 cm / radius 50 cm), matching UE's /Engine/BasicShapes/Cylinder
transform convention: Scale3D = (DiameterCM, DiameterCM, LengthCM) / 100.

Topology split for aspect-preserving shader WPO:
- Tail hemisphere cap: local Z in [-50, -30] (s = (|z|-30)/20 = sin(phi))
- Cylinder body:       local Z in [-30, +30]
- Nose hemisphere cap: local Z in [+30, +50] (s = (|z|-30)/20 = sin(phi))

Outputs go to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225/
"""
import math
import os
import sys
from pathlib import Path
import bpy
import bmesh

OUT_DIR = Path(
    os.environ.get(
        "TRACER_CAPSULE_OUT_DIR",
        "F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/BallisticTracerCapsule_20261225",
    )
)
OUT_DIR.mkdir(parents=True, exist_ok=True)
FBX_PATH = OUT_DIR / "SM_BallisticTracerCapsule.fbx"
BLEND_PATH = OUT_DIR / "SM_BallisticTracerCapsule_Master.blend"

RADIAL_SEGS = 28
CAP_RINGS = 8       # rings from equator (exclusive) to pole (exclusive) -> 9 latitude bands per cap
BODY_SEGS = 6       # subdivisions along [-30, +30] cylinder body
RADIUS_CM = 50.0
BODY_HALF_Z = 30.0
CAP_SPAN_Z = 20.0   # BODY_HALF_Z + CAP_SPAN_Z == 50.0 cm


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01


def build_capsule_mesh():
    mesh = bpy.data.meshes.new("SM_BallisticTracerCapsule")
    obj = bpy.data.objects.new("SM_BallisticTracerCapsule", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Build rings from tail (-50) to nose (+50).
    # Each ring entry: (r, z, v_uv)
    rings = []

    # Tail cap rings (from near pole toward tail equator -30)
    for i in range(CAP_RINGS - 1, 0, -1):
        phi = (math.pi * 0.5) * (i / float(CAP_RINGS))
        s = math.sin(phi)
        c = math.cos(phi)
        r = RADIUS_CM * c
        z = -(BODY_HALF_Z + CAP_SPAN_Z * s)
        rings.append((r, z))

    # Cylinder body rings from -30 to +30 inclusive
    for i in range(BODY_SEGS + 1):
        t = i / float(BODY_SEGS)
        z = -BODY_HALF_Z + (2.0 * BODY_HALF_Z) * t
        rings.append((RADIUS_CM, z))

    # Nose cap rings (from near nose equator +30 toward pole)
    for i in range(1, CAP_RINGS):
        phi = (math.pi * 0.5) * (i / float(CAP_RINGS))
        s = math.sin(phi)
        c = math.cos(phi)
        r = RADIUS_CM * c
        z = BODY_HALF_Z + CAP_SPAN_Z * s
        rings.append((r, z))

    tail_pole = bm.verts.new((0.0, 0.0, -(BODY_HALF_Z + CAP_SPAN_Z)))
    nose_pole = bm.verts.new((0.0, 0.0, +(BODY_HALF_Z + CAP_SPAN_Z)))

    ring_verts = []
    for r, z in rings:
        row = []
        for s_idx in range(RADIAL_SEGS):
            ang = (2.0 * math.pi * s_idx) / float(RADIAL_SEGS)
            row.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        ring_verts.append(row)

    def assign_uvs(face):
        for loop in face.loops:
            co = loop.vert.co
            u = (math.atan2(co.y, co.x) / (2.0 * math.pi)) % 1.0
            v = max(0.0, min(1.0, (co.z + 50.0) / 100.0))
            loop[uv_layer].uv = (u, v)

    # Tail pole fan (outward normal points -Z)
    first_ring = ring_verts[0]
    for s_idx in range(RADIAL_SEGS):
        a = tail_pole
        b = first_ring[(s_idx + 1) % RADIAL_SEGS]
        c = first_ring[s_idx]
        f = bm.faces.new((a, b, c))
        f.smooth = True
        assign_uvs(f)

    # Quads between rings (outward normal points radially outward)
    for r_idx in range(len(ring_verts) - 1):
        r0 = ring_verts[r_idx]
        r1 = ring_verts[r_idx + 1]
        for s_idx in range(RADIAL_SEGS):
            n_idx = (s_idx + 1) % RADIAL_SEGS
            f = bm.faces.new((r0[s_idx], r0[n_idx], r1[n_idx], r1[s_idx]))
            f.smooth = True
            assign_uvs(f)

    # Nose pole fan (outward normal points +Z)
    last_ring = ring_verts[-1]
    for s_idx in range(RADIAL_SEGS):
        a = nose_pole
        b = last_ring[s_idx]
        c = last_ring[(s_idx + 1) % RADIAL_SEGS]
        f = bm.faces.new((a, b, c))
        f.smooth = True
        assign_uvs(f)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    mat = bpy.data.materials.new("M_BallisticTracerCapsuleV15")
    mesh.materials.append(mat)

    # Sanity stats
    mesh.calc_loop_triangles()
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]
    print(
        f"CAPSULE_MESH_BUILT verts={len(mesh.vertices)} tris={len(mesh.loop_triangles)} "
        f"X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min(zs):.2f},{max(zs):.2f}]"
    )
    return obj


def main():
    clear_scene()
    obj = build_capsule_mesh()

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.export_scene.fbx(
        filepath=str(FBX_PATH),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"CAPSULE_EXPORTED blend={BLEND_PATH} fbx={FBX_PATH} size={FBX_PATH.stat().st_size}")


if __name__ == "__main__":
    main()
