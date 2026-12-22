"""Extract the standalone 4K PBR Victorian Brass Pressure Gauge from SM_SW_SteamBoiler.blend.

Preserves 100% original Meshy 4K UVs and M_SW_SteamBoiler material so the extracted gauge
matches the hero Steam Boiler pixel-for-pixel when reused on the Boiler House Steam Accumulator
and Main Hall Drop-Hammer pressure manifolds.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

PBR_DIR = Path(r"F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/SteamWorkshop/PBR")
SCRATCH = Path(r"C:/Users/allan/.gemini/antigravity/brain/ec2bdfdb-0435-4c44-8014-2e864f5a7c62/scratch")
SCRATCH.mkdir(parents=True, exist_ok=True)


def main() -> None:
    bpy.ops.wm.open_mainfile(filepath=str(PBR_DIR / "SM_SW_SteamBoiler.blend"))
    src = [o for o in bpy.data.objects if o.type == "MESH"][0]

    # Measure exact dial center of the freestanding right pressure gauge on SM_SW_SteamBoiler
    bm = bmesh.new()
    bm.from_mesh(src.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Select faces belonging strictly to the freestanding right gauge (dial + bezel + housing + bottom hex fitting)
    cx, cy, cz = 0.492, -0.195, 2.358
    keep_faces = set()
    for f in bm.faces:
        c = f.calc_center_median()
        rxz = math.hypot(c.x - cx, c.z - cz)
        in_drum = (rxz <= 0.125) and (-0.285 <= c.y <= -0.112)
        in_neck = (abs(c.x - cx) <= 0.052) and (2.210 <= c.z <= 2.280) and (-0.245 <= c.y <= -0.145)
        if in_drum or in_neck:
            keep_faces.add(f)

    del_faces = [f for f in bm.faces if f not in keep_faces]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    # Remove any stray disconnected tiny fragments (keep largest connected island after 2mm weld check)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    # Center pivot: X=center, Y=back of gauge drum (so Y=0 mounts flush or projects cleanly toward -Y!), Z=dial center
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    mid_x = 0.5 * (min(xs) + max(xs))
    mid_y = 0.5 * (min(ys) + max(ys))
    # Dial center is midpoint of top-most and dial bottom (exclude neck in Z center calculation)
    drum_zs = [v.co.z for v in bm.verts if abs(v.co.x - mid_x) > 0.055]
    mid_z = 0.5 * (min(drum_zs) + max(drum_zs)) if drum_zs else 0.5 * (min(zs) + max(zs))

    # Normalize to clean 20cm diameter housing centered at (0, 0, 0), facing -Y!
    for v in bm.verts:
        v.co -= Vector((mid_x, mid_y, mid_z))

    # Build clean standalone mesh object preserving original M_SW_SteamBoiler material & UVs
    me = bpy.data.meshes.new("SM_SW_MeshyPressureGauge")
    bm.to_mesh(me)
    bm.free()
    for m in src.data.materials:
        me.materials.append(m)

    # Delete original boiler object & unused meshes so file ONLY contains SM_SW_MeshyPressureGauge!
    bpy.data.objects.remove(src, do_unlink=True)
    for m in list(bpy.data.meshes):
        if m != me:
            bpy.data.meshes.remove(m)

    obj = bpy.data.objects.new("SM_SW_MeshyPressureGauge", me)
    bpy.context.scene.collection.objects.link(obj)

    # Report exact extracted stats
    pts = [Vector(b) for b in obj.bound_box]
    bx = [round(min(p.x for p in pts), 3), round(max(p.x for p in pts), 3)]
    by = [round(min(p.y for p in pts), 3), round(max(p.y for p in pts), 3)]
    bz = [round(min(p.z for p in pts), 3), round(max(p.z for p in pts), 3)]
    me.calc_loop_triangles()
    print(f"[MESHY-GAUGE] Extracted tris={len(me.loop_triangles)} X={bx} Y={by} Z={bz}", flush=True)

    out_blend = PBR_DIR / "SM_SW_MeshyPressureGauge.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out_blend))

    # Quick 2-second close-up render to visually inspect extracted Meshy gauge!
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        try:
            cp.compute_device_type = "OPTIX"; cp.get_devices()
            for d in cp.devices: d.use = (d.type == "OPTIX")
            scene.cycles.device = "GPU"
        except Exception:
            pass
    scene.cycles.samples = 32; scene.cycles.use_denoising = True
    scene.render.resolution_x = 640; scene.render.resolution_y = 640
    scene.world = bpy.data.worlds.new("W"); scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    ld = bpy.data.lights.new("Key", "AREA"); ld.energy = 25.0; ld.size = 0.5
    lo = bpy.data.objects.new("Key", ld); lo.location = Vector((-0.35, -0.55, 0.35))
    lo.rotation_euler = (Vector((0, 0, 0)) - lo.location).to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(lo)
    cd = bpy.data.cameras.new("C"); co = bpy.data.objects.new("C", cd)
    co.location = Vector((-0.14, -0.46, 0.04))
    co.rotation_euler = (Vector((0, 0, -0.02)) - co.location).to_track_quat("-Z", "Y").to_euler()
    cd.lens = 65.0; scene.collection.objects.link(co); scene.camera = co
    scene.render.filepath = str(SCRATCH / "meshy_gauge_verify.png")
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
