"""Export lightweight custom VFX meshes for M-440 Thermite Fire Zone:
  1) SM_M440_MoltenDisc.fbx  (100cm unit-radius gently crowned disc, planar 0..1 UVs, zero Z-fighting)
  2) SM_M440_SparkShard.fbx  (elongated glowing thermite spark droplet octahedron for 48-particle ISM fountain)
"""
import math
from pathlib import Path
import bpy
import bmesh

VFX_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\M440Incendiary\VFX")
VFX_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"[VFX_MESH] Exported {path.name} ({path.stat().st_size} B)", flush=True)


# 1) SM_M440_MoltenDisc: 1.0 m (100 cm in UE) radius disc with 36 angular x 6 radial rings, slight 2.5cm crown at center
bm = bmesh.new()
uv_layer = bm.loops.layers.uv.new("UVMap")
N_ANG = 36
N_RAD = 6
center_v = bm.verts.new((0.0, 0.0, 0.028))
rings = []
for ir in range(1, N_RAD + 1):
    r = ir / float(N_RAD)
    z = 0.028 * (1.0 - r * r) + 0.008  # stays >= 0.8cm above flat ground, gently crowned in center
    ring = []
    for ia in range(N_ANG):
        a = 2.0 * math.pi * ia / float(N_ANG)
        ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
    rings.append(ring)

# Inner fan
for ia in range(N_ANG):
    ia2 = (ia + 1) % N_ANG
    f = bm.faces.new((center_v, rings[0][ia], rings[0][ia2]))
    f.smooth = True
# Outer bands
for ir in range(N_RAD - 1):
    for ia in range(N_ANG):
        ia2 = (ia + 1) % N_ANG
        f = bm.faces.new((rings[ir][ia], rings[ir + 1][ia], rings[ir + 1][ia2], rings[ir][ia2]))
        f.smooth = True

for f in bm.faces:
    for loop in f.loops:
        v = loop.vert.co
        loop[uv_layer].uv = (v.x * 0.5 + 0.5, v.y * 0.5 + 0.5)

me = bpy.data.meshes.new("SM_M440_MoltenDisc")
bm.to_mesh(me)
bm.free()
disc_obj = bpy.data.objects.new("SM_M440_MoltenDisc", me)
scene.collection.objects.link(disc_obj)
export_fbx(disc_obj, VFX_DIR / "SM_M440_MoltenDisc.fbx")

# 2) SM_M440_SparkShard: crisp elongated teardrop/octahedron along +X (length ~16cm, thickness ~2.2cm at scale 1.0)
bm2 = bmesh.new()
uv2 = bm2.loops.layers.uv.new("UVMap")
v_tail = bm2.verts.new((-0.10, 0.0, 0.0))
v_head = bm2.verts.new((0.06, 0.0, 0.0))
ring_s = [
    bm2.verts.new((0.02,  0.012,  0.0)),
    bm2.verts.new((0.02,  0.0,    0.012)),
    bm2.verts.new((0.02, -0.012,  0.0)),
    bm2.verts.new((0.02,  0.0,   -0.012)),
]
for i in range(4):
    j = (i + 1) % 4
    bm2.faces.new((v_head, ring_s[j], ring_s[i]))
    bm2.faces.new((v_tail, ring_s[i], ring_s[j]))
for f in bm2.faces:
    f.smooth = True
    for loop in f.loops:
        u_coord = (loop.vert.co.x + 0.10) / 0.16
        loop[uv2].uv = (max(0.0, min(1.0, u_coord)), 0.5)

me2 = bpy.data.meshes.new("SM_M440_SparkShard")
bm2.to_mesh(me2)
bm2.free()
spark_obj = bpy.data.objects.new("SM_M440_SparkShard", me2)
scene.collection.objects.link(spark_obj)
export_fbx(spark_obj, VFX_DIR / "SM_M440_SparkShard.fbx")

print("M440_VFX_MESHES_DONE", flush=True)
