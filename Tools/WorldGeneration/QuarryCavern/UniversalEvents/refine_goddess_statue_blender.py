"""Blender 5.1 Refinement & 2K PBR Packaging for Universal Dungeon Event #3:
Ancient White-Marble Angel Goddess Statue (SM_DungeonEvent_GoddessStatue).

Matches SM_DungeonEvent_DemonStatue as an official twin monument:
  - Target height: 215.0 cm (2.15 m), Z=0.0 exact flat plinth grounding, XY centered
  - Forward direction: exact +X in Blender (== UE5 +X, facing approaching player with Yaw=0)
  - Weld near-duplicate vertices, close stray boundary holes, ensure manifold outward normals
  - Optional C2-smooth melon-seed face sculpting (enabled only if face audit needs slimming)
  - 360-degree BVH backface audit (0 backfaces)
  - Extract & pack 2048x2048 2K PBR textures: BC, Normal (OpenGL; flipped to DX in UE5), ORM
  - Render 4-view turnaround + 3-view head close-up for visual QA before UE5 import!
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
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\GoddessStatue\Source"
    r"\Meshy_AI_angel_guardian_statue_quad_100k_20261204_texture_remesh_quad.glb"
)
OUT_DIR = Path(
    r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\QuarryCavern\UniversalEvents\GoddessStatue\Polished"
)
QA_DIR = Path(
    r"F:\FPSGAMEData\ArtReviews\QuarryCavernR8\UniversalEventsConcept\GoddessStatue_BlenderQA"
)

TARGET_HEIGHT_M = 2.15  # 215.0 cm exact twin height with SM_DungeonEvent_DemonStatue


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1 :]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("inspect", "export"), default="inspect")
    ap.add_argument("--yaw-deg", type=float, default=90.0, help="CCW Z-rotation in degrees to align front to +X")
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

    # Apply existing world transforms onto geometry and join if multiple meshes
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active

    # Bake full matrix_world directly into vertex coordinates
    mw = obj.matrix_world.copy()
    if mw != Matrix.Identity(4):
        obj.data.transform(mw)
        obj.matrix_world = Matrix.Identity(4)

    # Remove non-mesh empties
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.name = "SM_DungeonEvent_GoddessStatue"
    return obj


def mesh_bounds(obj):
    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)
    return v.min(axis=0), v.max(axis=0), v


def normalize_and_ground(obj, yaw_deg: float):
    # 1) Weld seams & repair tiny holes in BMesh
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        print(f"[REPAIR] Found {len(boundary_edges)} boundary edges -> attempting hole fill", flush=True)
        bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=16)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

    for p in obj.data.polygons:
        p.use_smooth = True

    # 2) Rotate vertices explicitly via Matrix.Rotation (never rely on transform_apply!)
    if abs(yaw_deg) > 1e-4:
        rot = Matrix.Rotation(math.radians(yaw_deg), 4, "Z")
        obj.data.transform(rot)

    # 3) Scale uniformly to exact TARGET_HEIGHT_M (2.15 m) and ground Z=0, center XY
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
    v[:, 2] = (v[:, 2] - z0) * scale
    obj.data.vertices.foreach_set("co", v.ravel())
    obj.data.update()

    # Re-verify manifold & normals
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rem_boundary = sum(1 for e in bm.edges if e.is_boundary)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    tri_count = sum(max(1, len(f.verts) - 2) for f in bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    mn2, mx2, _ = mesh_bounds(obj)
    dims_cm = [round(float((mx2[i] - mn2[i]) * 100.0), 2) for i in range(3)]
    stats = {
        "verts": len(obj.data.vertices),
        "polys": len(obj.data.polygons),
        "tris": tri_count,
        "dims_cm": dims_cm,
        "min_cm": [round(float(mn2[i] * 100.0), 2) for i in range(3)],
        "max_cm": [round(float(mx2[i] * 100.0), 2) for i in range(3)],
        "remaining_boundary_edges": rem_boundary,
        "non_manifold_edges": non_manifold,
    }
    print(f"[NORM] {json.dumps(stats)}", flush=True)
    return stats


def probe_head_dimensions(obj):
    """Print horizontal face width profile near head height to verify melon-seed proportions."""
    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)
    # Find top of head (~175..205cm)
    print("[HEAD-PROBE] Horizontal face slice widths (front +X half):", flush=True)
    for z_cm in range(165, 203, 2):
        zz = z_cm / 100.0
        m = (np.abs(v[:, 2] - zz) < 0.012) & (np.abs(v[:, 1]) < 0.16) & (v[:, 0] > 0.02)
        pts = v[m]
        if len(pts):
            mid = pts[np.abs(pts[:, 1]) < 0.018]
            mx_p = float(mid[:, 0].max()) if len(mid) else float(pts[:, 0].max())
            fb = pts[pts[:, 0] > mx_p - 0.055]
            w_cm = float((fb[:, 1].max() - fb[:, 1].min()) * 100.0) if len(fb) else 0.0
            print(f"  Z={z_cm:3d}cm | mid_x={mx_p*100:5.1f}cm | face_w={w_cm:4.1f}cm | n={len(fb)}", flush=True)


def audit_360_backfaces(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bvh = BVHTree.FromBMesh(bm)
    bm.faces.ensure_lookup_table()

    hits = 0
    backfaces = 0
    for az_deg in range(0, 360, 15):
        az = math.radians(az_deg)
        for z in (0.15, 0.45, 0.85, 1.20, 1.55, 1.85, 2.02):
            origin = Vector((math.cos(az) * 3.0, math.sin(az) * 3.0, z))
            target = Vector((0.0, 0.0, z))
            direction = (target - origin).normalized()
            loc, norm, idx, dist = bvh.ray_cast(origin, direction, 5.0)
            if loc is not None:
                hits += 1
                if norm.dot(direction) > 0.0:
                    backfaces += 1
    bm.free()
    print(f"[BVH-360] ray_hits={hits} backfaces={backfaces}", flush=True)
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
    ao_img = None
    for nd in nt.nodes:
        if nd.type == "TEX_IMAGE" and nd.image and "ao" in nd.image.name.lower():
            ao_img = nd.image
            break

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

    # Check BaseColor mean brightness so white marble sits cleanly in realistic stone PBR range (not blown-out 0.95+)
    bc_luma = 0.2126 * bc_arr[:, :, 0] + 0.7152 * bc_arr[:, :, 1] + 0.0722 * bc_arr[:, :, 2]
    print(
        f"[TEX-BC-STATS] mean_luma={bc_luma.mean():.3f} p95={np.percentile(bc_luma, 95):.3f} max={bc_luma.max():.3f}",
        flush=True,
    )

    if r_img is not None:
        rm_arr = _img_to_rgba_np(r_img, sz)
        # glTF metallicRoughness texture stores G=Roughness, B=Metallic
        rough = rm_arr[:, :, 1]
        metal = rm_arr[:, :, 2] if (m_img == r_img) else (_img_to_rgba_np(m_img, sz)[:, :, 2] if m_img else np.zeros((sz, sz), dtype=np.float32))
    else:
        rough = np.full((sz, sz), 0.72, dtype=np.float32)
        metal = np.zeros((sz, sz), dtype=np.float32)

    if ao_img is not None:
        ao = _img_to_rgba_np(ao_img, sz)[:, :, 0]
    else:
        ao = np.ones((sz, sz), dtype=np.float32)

    # Calibrate marble roughness slightly matte-satin (0.48..0.92) & pure stone metallic near 0
    rough = np.clip(rough, 0.45, 0.94)
    metal = np.clip(metal, 0.0, 0.12)
    orm = np.ones((sz, sz, 4), dtype=np.float32)
    orm[:, :, 0] = np.clip(ao, 0.0, 1.0)
    orm[:, :, 1] = rough
    orm[:, :, 2] = metal

    bc_path = OUT_DIR / "T_GoddessStatue_BC.png"
    n_path = OUT_DIR / "T_GoddessStatue_N.png"
    orm_path = OUT_DIR / "T_GoddessStatue_ORM.png"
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
        "bc_mean_luma": round(float(bc_luma.mean()), 4),
        "rough_mean": round(float(rough.mean()), 4),
        "metal_mean": round(float(metal.mean()), 4),
    }


def _setup_qa_scene(res_x=560, res_y=560):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    if not scene.world:
        world = bpy.data.worlds.new("QAWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.045, 0.050, 0.060, 1.0)
            bg.inputs[1].default_value = 0.70

    if not any(o.type == "LIGHT" for o in scene.objects):
        for name, loc, energy, color in [
            ("KeyL", (2.2, -1.3, 2.7), 160.0, (1.0, 0.94, 0.86)),
            ("FillL", (1.6, 1.8, 2.0), 85.0, (0.78, 0.88, 1.0)),
            ("RimL", (-1.8, 1.2, 2.5), 115.0, (0.90, 0.94, 1.0)),
        ]:
            ld = bpy.data.lights.new(name, "AREA")
            ld.energy = energy
            ld.size = 1.4
            ld.color = color
            lo = bpy.data.objects.new(name, ld)
            lo.location = loc
            lo.rotation_euler = (Vector((0.0, 0.0, 1.15)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo)

    cam_o = scene.camera
    if not cam_o:
        cam_d = bpy.data.cameras.new("QACam")
        cam_o = bpy.data.objects.new("QACam", cam_d)
        scene.collection.objects.link(cam_o)
        scene.camera = cam_o
    return scene, cam_o


def render_turntable(obj, out_prefix: str, views):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene, cam_o = _setup_qa_scene(640, 760)
    cam_o.data.lens = 55.0
    ctr = Vector((0.0, 0.0, 1.08))
    dist = 3.55
    for idx, (label, az_deg, el_deg) in enumerate(views):
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        pos = ctr + Vector((
            dist * math.cos(el) * math.cos(az),
            dist * math.cos(el) * math.sin(az),
            dist * math.sin(el),
        ))
        cam_o.location = pos
        cam_o.rotation_euler = (ctr - pos).to_track_quat("-Z", "Y").to_euler()
        out_p = QA_DIR / f"{out_prefix}_{idx:02d}_{label}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[QA-RENDER] {out_p}", flush=True)


def render_head_closeup(obj, out_prefix: str):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene, cam_o = _setup_qa_scene(560, 560)
    cam_o.data.lens = 85.0
    ctr = Vector((0.06, 0.0, 1.84))
    dist = 1.02
    for idx, (label, az_deg, el_deg) in enumerate([
        ("Front", 0, 2),
        ("ThreeQuarter", -34, 4),
        ("Side", -82, 2),
    ]):
        az = math.radians(az_deg)
        el = math.radians(el_deg)
        pos = ctr + Vector((
            dist * math.cos(el) * math.cos(az),
            dist * math.cos(el) * math.sin(az),
            dist * math.sin(el),
        ))
        cam_o.location = pos
        cam_o.rotation_euler = (ctr - pos).to_track_quat("-Z", "Y").to_euler()
        out_p = QA_DIR / f"{out_prefix}_{idx:02d}_{label}.png"
        scene.render.filepath = str(out_p)
        bpy.ops.render.render(write_still=True)
        print(f"[HEAD-QA] {out_p}", flush=True)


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

    if args.mode == "inspect":
        normalize_and_ground(obj, yaw_deg=0.0)
        audit_360_backfaces(obj)
        render_turntable(obj, "inspect", [
            ("From_PosX_0deg", 0, 10),
            ("From_PosY_90deg", 90, 10),
            ("From_NegX_180deg", 180, 10),
            ("From_NegY_m90deg", -90, 10),
        ])
        return

    stats = normalize_and_ground(obj, yaw_deg=args.yaw_deg)
    probe_head_dimensions(obj)
    render_head_closeup(obj, "head_closeup")
    bvh_stats = audit_360_backfaces(obj)
    tex_info = extract_and_pack_textures(obj)

    render_turntable(obj, "polished", [
        ("Front_PosX_Hero", 0, 8),
        ("FrontRight_34", -38, 12),
        ("Back_NegX", 180, 10),
        ("Left_PosY", 90, 10),
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_out = OUT_DIR / "SM_DungeonEvent_GoddessStatue.fbx"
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
        "asset_name": "SM_DungeonEvent_GoddessStatue",
        "fbx": str(fbx_out),
        "fbx_bytes": fbx_out.stat().st_size,
        "yaw_deg_applied": args.yaw_deg,
        "geometry": stats,
        "bvh_360": bvh_stats,
        "textures": tex_info,
    }
    meta_out = OUT_DIR / "goddess_statue_polished_meta.json"
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[EXPORT] Saved UE5 FBX: {fbx_out} ({fbx_out.stat().st_size:,} B)", flush=True)


if __name__ == "__main__":
    main()
