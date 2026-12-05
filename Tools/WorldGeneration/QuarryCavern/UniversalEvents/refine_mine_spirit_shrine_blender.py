"""Blender 5.1 Refinement & 2K PBR Packaging for Mine-Exclusive Event #8/8:
Mine Spirit Offering Shrine (SM_DungeonEvent_MineSpiritShrine).

  - Target height: 188.0 cm (1.88 m majestic upright wayside miner's shrine;
    Z = -2.0 .. 186.0 cm so basalt plinth embeds 2.0 cm cleanly into mine floor!)
  - XY centered, front arched alcove + offering shelf facing exact +X (UE5 Yaw=0)
  - Welded verts, pure tris/quads (0 FBX tangent warnings), smooth outward normals
  - 360-degree BVH backface audit (0 backfaces)
  - Extract & pack 2048x2048 2K PBR textures: T_MineSpiritShrine_{BC,N,ORM}.png
  - Probe exact 3D charcoal-top center of the right-hand iron brazier cauldron for UE5 live torch-offering flame!
  - Render 4-view Blender EEVEE QA turntable
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

RAW_GLB = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MineSpiritShrine\Raw"
    r"\Meshy_AI_dwarf_miner_shrine_v2_quad_100k_20261205_texture_remesh_quad.glb"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\MineSpiritShrine\Polished"
)
QA_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEventsConcept\MineSpiritShrine_BlenderQA"
)

TARGET_HEIGHT_M = 1.88   # 188.0 cm majestic standing wayside shrine (~100x76x188 cm)
BASE_EMBED_M    = 0.020  # 2.0 cm basalt stone plinth embed so 0 floating corners


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--yaw-deg", type=float, default=90.0, help="CCW Z-rotation in degrees to align front shrine niche to +X")
    return ap.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_raw_glb():
    clear_scene()
    if not RAW_GLB.is_file():
        raise FileNotFoundError(f"Missing raw GLB: {RAW_GLB}")
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError("No mesh objects imported from GLB")

    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active

    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)

    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.name = "SM_DungeonEvent_MineSpiritShrine"
    return obj


def mesh_bounds(obj):
    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)
    return v.min(axis=0), v.max(axis=0), v


def normalize_and_ground(obj, yaw_deg: float):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

    for p in obj.data.polygons:
        p.use_smooth = True

    if abs(yaw_deg) > 1e-4:
        rot = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        obj.data.transform(rot)

    mn, mx, _ = mesh_bounds(obj)
    h = float(mx[2] - mn[2])
    if h < 1e-5:
        raise RuntimeError(f"Invalid mesh height: {h}")
    scale = TARGET_HEIGHT_M / h
    cx = 0.5 * (mn[0] + mx[0])
    cy = 0.5 * (mn[1] + mx[1])
    z0 = float(mn[2])

    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)
    v[:, 0] = (v[:, 0] - cx) * scale
    v[:, 1] = (v[:, 1] - cy) * scale
    v[:, 2] = (v[:, 2] - z0) * scale - BASE_EMBED_M
    obj.data.vertices.foreach_set("co", v.ravel())
    obj.data.update()

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rem_boundary = sum(1 for e in bm.edges if e.is_boundary)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    tri_count = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    mn2, mx2, v2 = mesh_bounds(obj)
    dims_cm = [round(float((mx2[i] - mn2[i]) * 100.0), 2) for i in range(3)]

    # Auto-detect front protruding offering shelf (+X vs -X) and probe iron brazier cauldron on viewer's RIGHT (+Y in Blender when looking from +X)
    # Check protruding mass at waist height (Z in 0.55..0.95m):
    waist = v2[(v2[:, 2] > 0.55) & (v2[:, 2] < 0.95)]
    waist_x_max = float(waist[:, 0].max()) if len(waist) else 0.0
    waist_x_min = float(waist[:, 0].min()) if len(waist) else 0.0
    upper = v2[(v2[:, 2] > 1.15) & (v2[:, 2] < 1.55)]
    upper_x_max = float(upper[:, 0].max()) if len(upper) else 0.0
    upper_x_min = float(upper[:, 0].min()) if len(upper) else 0.0

    # Front offering shelf protrudes further than upper body on +X side!
    shelf_protrude_pos_x = waist_x_max - upper_x_max
    shelf_protrude_neg_x = (-waist_x_min) - (-upper_x_min)

    # Probe the right-hand iron brazier cauldron sitting on the front protruding shelf (X > upper_x_max - 0.04, Y > 0.08, Z in 0.65..1.05)
    brazier_probe = None
    b_mask = (v2[:, 0] > upper_x_max - 0.03) & (v2[:, 1] > 0.08) & (v2[:, 2] > 0.65) & (v2[:, 2] < 1.05)
    if np.any(b_mask):
        bv = v2[b_mask]
        z_hi = float(np.percentile(bv[:, 2], 88))
        top_pts = bv[bv[:, 2] >= z_hi]
        bx = float(top_pts[:, 0].mean())
        by = float(top_pts[:, 1].mean())
        bz_top = float(top_pts[:, 2].max())
        bz_mean = float(top_pts[:, 2].mean())
        brazier_probe = {
            "blender_brazier_top_cm": [round(bx * 100.0, 1), round(by * 100.0, 1), round(bz_top * 100.0, 1)],
            "blender_brazier_coal_mean_z_cm": round(bz_mean * 100.0, 1),
            "ue5_flame_anchor_cm": [round(bx * 100.0, 1), round(-by * 100.0, 1), round((bz_mean - 0.015) * 100.0, 1)],
            "ue5_light_anchor_cm": [round(bx * 100.0, 1), round(-by * 100.0, 1), round((bz_top + 0.16) * 100.0, 1)],
            "brazier_vert_count": int(len(bv)),
        }

    stats = {
        "verts": len(obj.data.vertices),
        "polys": len(obj.data.polygons),
        "tris": tri_count,
        "dims_cm": dims_cm,
        "min_cm": [round(float(mn2[i] * 100.0), 2) for i in range(3)],
        "max_cm": [round(float(mx2[i] * 100.0), 2) for i in range(3)],
        "remaining_boundary_edges": rem_boundary,
        "non_manifold_edges": non_manifold,
        "shelf_protrude_pos_x_cm": round(shelf_protrude_pos_x * 100.0, 2),
        "shelf_protrude_neg_x_cm": round(shelf_protrude_neg_x * 100.0, 2),
        "brazier_probe": brazier_probe,
    }
    print(f"[NORM] {json.dumps(stats)}", flush=True)
    return stats


def audit_360_backfaces(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()

    hits = 0
    backfaces = 0
    for az_deg in range(0, 360, 15):
        az = math.radians(az_deg)
        for z in (0.12, 0.36, 0.65, 0.92, 1.22, 1.50, 1.72):
            origin = Vector((math.cos(az) * 3.0, math.sin(az) * 3.0, z))
            target = Vector((0.0, 0.0, z))
            direction = (target - origin).normalized()
            loc, norm, idx, dist = bvh.ray_cast(origin, direction, 6.0)
            if loc is not None:
                hits += 1
                if norm.dot(direction) > 0.0:
                    backfaces += 1
    bm.free()
    print(f"[BVH-360] ray_hits={hits} backfaces={backfaces}", flush=True)
    if backfaces != 0:
        raise RuntimeError(f"BVH-360 backface check failed: {backfaces}/{hits}")
    return {"ray_hits": hits, "backfaces": backfaces}


def _img_to_rgba_np(img, target_size: int = 2048) -> np.ndarray:
    w, h = img.size
    if w != target_size or h != target_size:
        img = img.copy()
        img.scale(target_size, target_size)
        w, h = target_size, target_size
    buf = np.empty(w * h * 4, dtype=np.float32)
    img.pixels.foreach_get(buf)
    return buf.reshape(h, w, 4)


def _save_rgba_np(arr: np.ndarray, out_path: Path, is_srgb: bool):
    h, w, _ = arr.shape
    out_img = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False, float_buffer=False)
    out_img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr[:, :, :3], 0.0, 1.0)
    out_img.pixels.foreach_set(rgba.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = "PNG"
    out_img.save()
    bpy.data.images.remove(out_img)


def extract_and_pack_textures(obj):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    mat = obj.data.materials[0] if obj.data.materials else None
    if not mat or not mat.use_nodes:
        raise RuntimeError("Imported GLB has no node-based PBR material")

    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        raise RuntimeError("No Principled BSDF found in GLB material")

    def find_upstream_image(sock):
        visited = set()
        stack = [sock]
        while stack:
            s = stack.pop()
            if not s or not s.is_linked:
                continue
            for lk in s.links:
                node = lk.from_node
                if node in visited:
                    continue
                visited.add(node)
                if node.type == "TEX_IMAGE" and node.image:
                    return node.image, lk.from_socket.name
                for inp in node.inputs:
                    stack.append(inp)
        return None, ""

    bc_img, _ = find_upstream_image(bsdf.inputs.get("Base Color"))
    n_img, _ = find_upstream_image(bsdf.inputs.get("Normal"))
    r_img, r_sock = find_upstream_image(bsdf.inputs.get("Roughness"))
    m_img, m_sock = find_upstream_image(bsdf.inputs.get("Metallic"))
    ao_img = next((nd.image for nd in nt.nodes if nd.type == "TEX_IMAGE" and nd.image and "ao" in nd.image.name.lower()), None)

    print(
        f"[TEX-FOUND] BC={bc_img.name if bc_img else None}({tuple(bc_img.size) if bc_img else None}) "
        f"N={n_img.name if n_img else None}({tuple(n_img.size) if n_img else None}) "
        f"R={r_img.name if r_img else None}[{r_sock}] M={m_img.name if m_img else None}[{m_sock}]",
        flush=True,
    )
    if not bc_img or not n_img:
        raise RuntimeError("Missing BaseColor or Normal texture in GLB")

    sz = 2048
    bc_arr = _img_to_rgba_np(bc_img, sz)
    n_arr = _img_to_rgba_np(n_img, sz)

    if r_img is not None:
        rm_arr = _img_to_rgba_np(r_img, sz)
        rough = rm_arr[:, :, 1]
        metal = rm_arr[:, :, 2] if (m_img == r_img) else (_img_to_rgba_np(m_img, sz)[:, :, 2] if m_img else np.zeros((sz, sz), dtype=np.float32))
    else:
        rough = np.full((sz, sz), 0.72, dtype=np.float32)
        metal = np.zeros((sz, sz), dtype=np.float32)

    ao = _img_to_rgba_np(ao_img, sz)[:, :, 0] if ao_img is not None else np.ones((sz, sz), dtype=np.float32)

    # Calibrated stone/iron/oxidized-bronze roughness & metallic floor (anti-plastic, zero harsh specular hotspots)
    rough = np.clip(rough, 0.36, 0.96)
    metal = np.clip(metal, 0.0, 0.88)
    orm = np.ones((sz, sz, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(ao, 0.0, 1.0)
    orm[:, :, 1] = rough
    orm[:, :, 2] = metal

    bc_path = OUT_DIR / "T_MineSpiritShrine_BC.png"
    n_path = OUT_DIR / "T_MineSpiritShrine_N.png"
    orm_path = OUT_DIR / "T_MineSpiritShrine_ORM.png"
    _save_rgba_np(bc_arr, bc_path, is_srgb=True)
    _save_rgba_np(n_arr, n_path, is_srgb=False)
    _save_rgba_np(orm, orm_path, is_srgb=False)
    print(
        f"[TEX-PACKED] BC={bc_path.name} N={n_path.name} ORM={orm_path.name} | "
        f"rough_mean={rough.mean():.3f} metal_mean={metal.mean():.3f}",
        flush=True,
    )
    return {
        "bc": str(bc_path),
        "n": str(n_path),
        "orm": str(orm_path),
        "rough_mean": round(float(rough.mean()), 4),
        "metal_mean": round(float(metal.mean()), 4),
    }


def render_turntable(obj):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.045, 0.050, 0.060, 1.0)
        bg.inputs[1].default_value = 0.85

    for name, loc, energy, color in [
        ("KeyL", (2.6, -1.4, 2.5), 210.0, (1.0, 0.90, 0.78)),
        ("FillL", (1.8, 2.1, 2.0), 115.0, (0.76, 0.86, 1.0)),
        ("RimL", (-2.4, 1.0, 2.3), 125.0, (0.90, 0.94, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 1.5
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        lo.rotation_euler = (Vector((0.0, 0.0, 0.95)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cd = bpy.data.cameras.new("QACam")
    co = bpy.data.objects.new("QACam", cd)
    scene.collection.objects.link(co)
    scene.camera = co
    co.data.lens = 50.0

    ctr = Vector((0.0, 0.0, 0.94))
    dist = 3.15
    for idx, (label, az_deg, el_deg, d_override, c_override) in enumerate([
        ("Front_PosX_Hero", 0, 12, dist, ctr),
        ("FrontRight_34", 36, 16, dist, ctr),
        ("Back_NegX", 180, 14, dist, ctr),
        ("CloseUp_StatueAndAltar", 18, 12, 1.72, Vector((0.14, 0.0, 1.02))),
    ]):
        az, el = math.radians(az_deg), math.radians(el_deg)
        pos = c_override + Vector((d_override * math.cos(el) * math.cos(az), d_override * math.cos(el) * math.sin(az), d_override * math.sin(el)))
        co.location = pos
        co.rotation_euler = (c_override - pos).to_track_quat("-Z", "Y").to_euler()
        out_p = QA_DIR / f"polished_{idx:02d}_{label}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-RENDER] {out_p}", flush=True)


def main():
    args = parse_args()
    obj = import_raw_glb()
    mn, mx, _ = mesh_bounds(obj)
    print(
        f"[RAW] verts={len(obj.data.vertices)} polys={len(obj.data.polygons)} "
        f"raw_min={mn.round(3).tolist()} raw_max={mx.round(3).tolist()} "
        f"uvs={[u.name for u in obj.data.uv_layers]} mats={[m.name for m in obj.data.materials]}",
        flush=True,
    )

    stats = normalize_and_ground(obj, yaw_deg=args.yaw_deg)
    bvh_stats = audit_360_backfaces(obj)
    tex_info = extract_and_pack_textures(obj)
    render_turntable(obj)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_out = OUT_DIR / "SM_DungeonEvent_MineSpiritShrine.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        add_leaf_bones=False,
    )
    meta = {
        "asset_name": "SM_DungeonEvent_MineSpiritShrine",
        "fbx": str(fbx_out),
        "fbx_bytes": fbx_out.stat().st_size,
        "yaw_deg_applied": args.yaw_deg,
        "geometry": stats,
        "bvh_360": bvh_stats,
        "textures": tex_info,
    }
    meta_out = OUT_DIR / "mine_spirit_shrine_polished_meta.json"
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[EXPORT] Saved UE5 FBX: {fbx_out} ({fbx_out.stat().st_size:,} B)", flush=True)


if __name__ == "__main__":
    main()
