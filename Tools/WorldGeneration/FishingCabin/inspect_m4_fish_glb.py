"""Inspect Meshy AI River Trout GLB geometry, axis orientation, fin bounds, and embedded PBR textures."""
from __future__ import annotations

import json
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

GLB_PATH = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218/Source/Meshy_AI_Curious_Carp_20261218_texture_remesh_quad.glb")
OUT_DIR = Path("F:/FPSGAMEData/ArtReviews/FishingCabin/R5_M4Fish_RigAnim_20261218")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(GLB_PATH))

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    info = {"objects": [], "images": []}
    for img in bpy.data.images:
        info["images"].append({
            "name": img.name,
            "size": [img.size[0], img.size[1]],
            "channels": img.channels,
            "colorspace": img.colorspace_settings.name,
        })

    # Apply transforms on copies / inspect world coordinates directly
    all_pts = []
    for o in meshes:
        me = o.data
        mw = o.matrix_world
        pts = [mw @ v.co for v in me.vertices]
        all_pts.extend(pts)
        xs = [p.x for p in pts]
        ys = [p.y for p in pts]
        zs = [p.z for p in pts]
        bm = bmesh.new()
        bm.from_mesh(me)
        open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        non_m = sum(1 for e in bm.edges if len(e.link_faces) > 2)
        quads = sum(1 for f in bm.faces if len(f.verts) == 4)
        tris = sum(1 for f in bm.faces if len(f.verts) == 3)
        ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
        bm.free()

        mats = []
        for m in me.materials:
            if not m:
                continue
            nodes = []
            if m.use_nodes:
                for n in m.node_tree.nodes:
                    if n.type == "TEX_IMAGE" and n.image:
                        nodes.append(f"{n.name}:{n.image.name}({n.image.size[0]}x{n.image.size[1]})")
            mats.append({"name": m.name, "tex_nodes": nodes})

        info["objects"].append({
            "name": o.name,
            "loc": [round(v, 4) for v in o.location],
            "rot_deg": [round(math.degrees(v), 2) for v in o.rotation_euler],
            "scale": [round(v, 4) for v in o.scale],
            "verts": len(me.vertices),
            "polys": len(me.polygons),
            "quads": quads,
            "tris": tris,
            "ngons": ngons,
            "open_edges": open_e,
            "non_manifold": non_m,
            "uv_layers": [uv.name for uv in me.uv_layers],
            "world_min": [round(min(xs), 4), round(min(ys), 4), round(min(zs), 4)],
            "world_max": [round(max(xs), 4), round(max(ys), 4), round(max(zs), 4)],
            "world_size": [round(max(xs) - min(xs), 4), round(max(ys) - min(ys), 4), round(max(zs) - min(zs), 4)],
            "materials": mats,
        })

    # Slice profile along longest axis (20 slices) to pinpoint head, body, fins, tail!
    xs = [p.x for p in all_pts]
    ys = [p.y for p in all_pts]
    zs = [p.z for p in all_pts]
    ext = [max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)]
    long_ax = ext.index(max(ext))
    lo, hi = [min(xs), min(ys), min(zs)][long_ax], [max(xs), max(ys), max(zs)][long_ax]
    slices = []
    for i in range(20):
        t0 = lo + (i / 20.0) * (hi - lo)
        t1 = lo + ((i + 1) / 20.0) * (hi - lo)
        sub = [p for p in all_pts if t0 <= p[long_ax] <= t1]
        if sub:
            slices.append({
                "i": i,
                "t": round((i + 0.5) / 20.0, 3),
                "coord": round(0.5 * (t0 + t1), 4),
                "x_span": [round(min(p.x for p in sub), 4), round(max(p.x for p in sub), 4)],
                "y_span": [round(min(p.y for p in sub), 4), round(max(p.y for p in sub), 4)],
                "z_span": [round(min(p.z for p in sub), 4), round(max(p.z for p in sub), 4)],
            })
    info["long_axis"] = ["X", "Y", "Z"][long_ax]
    info["slices_20"] = slices

    (OUT_DIR / "raw_glb_forensic.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in info.items() if k != "slices_20"}, indent=2), flush=True)

    # Render fast 2-view diagnostic (side + top) on GPU Cycles
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.get_devices()
        for d in prefs.devices:
            d.use = (d.type in ("OPTIX", "CUDA"))
        sc.cycles.device = "GPU"
    except Exception:
        sc.cycles.device = "CPU"
    sc.cycles.samples = 24
    sc.cycles.use_denoising = True
    sc.render.resolution_x = 1280
    sc.render.resolution_y = 720
    sc.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("W")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.72, 0.75, 0.78, 1.0)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 1.2

    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    cz = 0.5 * (min(zs) + max(zs))
    span = max(ext)

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = span * 1.25
    cam_o = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam_o)
    sc.camera = cam_o

    def shoot(pos, name):
        cam_o.location = pos
        cam_o.rotation_euler = (Vector((cx, cy, cz)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(OUT_DIR / name)
        bpy.ops.render.render(write_still=True)

    shoot((cx, cy - span * 2.0, cz), "raw_view_from_negY.png")
    shoot((cx + span * 2.0, cy, cz), "raw_view_from_posX.png")
    shoot((cx, cy, cz + span * 2.0), "raw_view_from_posZ.png")
    print("RAW_GLB_INSPECT_DONE", flush=True)


if __name__ == "__main__":
    main()
