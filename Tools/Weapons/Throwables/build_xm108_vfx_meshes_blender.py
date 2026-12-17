"""Build 4 lightweight AAA Explosion VFX Static Meshes via Blender 5.1 (1-LOD Non-Nanite, NoCollision):
  1) SM_XM108_ShockRingDisc.fbx : Ground-hugging curved dust/mist shockwave curtain skirt (R=100 cm, polar UVs)
  2) SM_XM108_ShockDome.fbx     : Smooth high-res upper-hemisphere Mach condensation shock dome (R=100 cm)
  3) SM_XM108_SmokePlumeMesh.fbx: Multi-lobe organic volumetric billowing smoke puff mesh (R=100 cm, 3D depth)
  4) SM_XM108_DebrisChunk.fbx   : Jagged low-poly (~60 tris) charred earth/shrapnel fragment clod (R=12 cm)

Outputs to F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Throwables/XM108Frag/VFX/
"""
import math
from pathlib import Path
import bpy
import bmesh
from mathutils import Vector

OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Throwables\XM108Frag\VFX")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm (exact UE cm export!)


def export_fbx(obj, name: str):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out = OUT_DIR / f"{name}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"[VFX_MESH] Exported {out.name} ({len(obj.data.polygons)} polys)", flush=True)


def make_shock_ring_disc():
    """Curved ground-hugging shockwave mist/dust curtain (R=100 cm, outer crest curls up 26 cm like a real Mach stem!).
    UV.x = azimuth [0..1] (seamless), UV.y = radial [0..1] (inner -> outer leading crest).
    """
    clear_scene()
    mesh = bpy.data.meshes.new("SM_XM108_ShockRingDisc")
    obj = bpy.data.objects.new("SM_XM108_ShockRingDisc", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 48
    rings = 10
    # Inner R=14cm, outer R=100cm; leading rim curls gracefully upward like a rolling ground blast curtain!
    verts = []
    for ri in range(rings + 1):
        v = ri / float(rings)
        r = 14.0 + 86.0 * v
        # Ground-hugging inner dust carpet -> rolling upward curl at outer blast lip (v ~ 0.72..1.0)
        z = 2.5 + 28.0 * (math.sin(v * math.pi * 0.88) ** 1.4) + 14.0 * max(0.0, v - 0.65)
        row = []
        for si in range(segs + 1):
            u = si / float(segs)
            ang = u * 2.0 * math.pi
            # Slight organic radial undulation so shock skirt never looks artificially circular
            undul = 1.0 + 0.035 * math.sin(ang * 5.0 + v * 2.4) + 0.02 * math.cos(ang * 9.0)
            row.append(bm.verts.new((r * undul * math.cos(ang), r * undul * math.sin(ang), z)))
        verts.append(row)

    for ri in range(rings):
        v0 = ri / float(rings)
        v1 = (ri + 1) / float(rings)
        for si in range(segs):
            u0 = si / float(segs)
            u1 = (si + 1) / float(segs)
            f = bm.faces.new((verts[ri][si], verts[ri][si + 1], verts[ri + 1][si + 1], verts[ri + 1][si]))
            f.smooth = True
            uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    export_fbx(obj, "SM_XM108_ShockRingDisc")


def make_shock_dome():
    """Smooth spherical Mach condensation dome (R=100 cm, extends slightly below equator Z=-18 cm for clean terrain penetration)."""
    clear_scene()
    mesh = bpy.data.meshes.new("SM_XM108_ShockDome")
    obj = bpy.data.objects.new("SM_XM108_ShockDome", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 48
    rings = 24
    # Latitude from -15 deg (buried cleanly under ground) to +90 deg apex
    verts = []
    for ri in range(rings + 1):
        v = ri / float(rings)
        lat = math.radians(-15.0 + 104.5 * v)
        r = 100.0 * math.cos(lat)
        z = 100.0 * math.sin(lat)
        row = []
        for si in range(segs + 1):
            u = si / float(segs)
            ang = u * 2.0 * math.pi
            row.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
        verts.append(row)

    for ri in range(rings):
        v0 = ri / float(rings)
        v1 = (ri + 1) / float(rings)
        for si in range(segs):
            u0 = si / float(segs)
            u1 = (si + 1) / float(segs)
            f = bm.faces.new((verts[ri][si], verts[ri][si + 1], verts[ri + 1][si + 1], verts[ri + 1][si]))
            f.smooth = True
            for loop, uv in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    export_fbx(obj, "SM_XM108_ShockDome")


def make_smoke_plume_mesh():
    """Organic billowing cauliflower-displaced volumetric sphere (R=100 cm) for 3D billowing smoke/mist clouds."""
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=18, radius=100.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = "SM_XM108_SmokePlumeMesh"
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for v in bm.verts:
        p = v.co.normalized()
        # Deterministic 3D multi-lobe billowing cauliflower displacement (looks truly volumetric from any angle!)
        disp = (
            1.0
            + 0.16 * math.sin(p.x * 3.8 + 0.5) * math.cos(p.y * 3.5 - 0.3)
            + 0.13 * math.sin(p.y * 4.6 + p.z * 3.2)
            + 0.10 * math.cos(p.z * 5.2 - p.x * 4.1)
            + 0.06 * math.sin(p.x * 8.1 + p.y * 7.4 + p.z * 6.8)
        )
        v.co *= disp
    for f in bm.faces:
        f.smooth = True
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    export_fbx(obj, "SM_XM108_SmokePlumeMesh")


def make_debris_chunk():
    """Jagged low-poly (~60 tris) charred dirt/shrapnel clod for ISM ballistic debris burst."""
    clear_scene()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=10.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = "SM_XM108_DebrisChunk"
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for i, v in enumerate(bm.verts):
        p = v.co.normalized()
        j = 0.65 + 0.55 * abs(math.sin(p.x * 7.3 + p.y * 5.1 + p.z * 9.7))
        v.co = Vector((v.co.x * j * 1.25, v.co.y * j * 0.85, v.co.z * j * 0.72))
    for f in bm.faces:
        f.smooth = False
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    export_fbx(obj, "SM_XM108_DebrisChunk")


if __name__ == "__main__":
    make_shock_ring_disc()
    make_shock_dome()
    make_smoke_plume_mesh()
    make_debris_chunk()
    print("ALL_VFX_MESHES_DONE", flush=True)
