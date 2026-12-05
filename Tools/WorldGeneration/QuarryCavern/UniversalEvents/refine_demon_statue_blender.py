"""Inspect, audit (360-deg BVH backface check), polish, unpack 2K PBR textures (BC/N/ORM),
and export UE5-ready FBX for Universal Dungeon Event #4 — Ancient Succubus Demon Statue (SM_DungeonEvent_DemonStatue).

Usage:
  1) Inspect orientation & geometry:
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python refine_demon_statue_blender.py -- --mode inspect
  2) Refine, pack 2K PBR maps & export UE5 FBX (+X front, 215 cm tall, Z=0 grounded):
     "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python refine_demon_statue_blender.py -- --mode export --yaw-deg <deg>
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
from mathutils import Euler, Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/QuarryCavern/UniversalEvents/DemonStatue")
RAW_GLB = ROOT_DIR / "Source" / "Meshy_AI_demon_succubus_statue_quad_100k_20261204_texture_remesh_quad.glb"
OUT_DIR = ROOT_DIR / "Polished"
QA_DIR = Path("F:/FPSGAMEData/ArtReviews/QuarryCavernR8/UniversalEventsConcept/DemonStatue_BlenderQA")

TARGET_HEIGHT_M = 2.15  # 215 cm heroic stature (matching Diana 205 cm + tall curved demon horns)


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["inspect", "export"], default="inspect")
    ap.add_argument("--yaw-deg", type=float, default=0.0, help="Z rotation (deg) so front faces Blender +X (== UE +X)")
    ap.add_argument("--no-slim-face", action="store_true", help="Disable 3D melon-seed jawline slimming sculpt")
    return ap.parse_args(argv)


def import_raw_glb():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(RAW_GLB))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No meshes imported from {RAW_GLB}")
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = "SM_DungeonEvent_DemonStatue"
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)
    return obj


def mesh_bounds(obj):
    verts = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    return verts.min(axis=0), verts.max(axis=0), verts


def normalize_and_ground(obj, yaw_deg: float = 0.0):
    if abs(yaw_deg) > 1e-4:
        rot_m = Matrix.Rotation(math.radians(yaw_deg), 3, "Z")
        for v in obj.data.vertices:
            v.co = rot_m @ v.co
        obj.data.update()

    mn, mx, _ = mesh_bounds(obj)
    cur_h = float(mx[2] - mn[2])
    if cur_h < 1e-5:
        raise RuntimeError("Degenerate mesh height")
    scale = TARGET_HEIGHT_M / cur_h
    cx = 0.5 * (mn[0] + mx[0])
    cy = 0.5 * (mn[1] + mx[1])
    min_z = mn[2]

    for v in obj.data.vertices:
        v.co.x = (v.co.x - cx) * scale
        v.co.y = (v.co.y - cy) * scale
        v.co.z = (v.co.z - min_z) * scale
    obj.data.update()

    # Weld any tiny split seam vertices & ensure consistent outward normals + flat sealed base
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    boundary_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    non_manifold_edges = [e for e in bm.edges if len(e.link_faces) > 2]
    if boundary_edges:
        print(f"[REPAIR] Found {len(boundary_edges)} boundary edges -> attempting hole fill", flush=True)
        bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        boundary_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    bm.to_mesh(obj.data)
    bm.free()

    # Smooth shading across sculpted stone (preserves crisp baked normal map detail)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()

    mn2, mx2, _ = mesh_bounds(obj)
    dims_cm = [round(float((mx2[i] - mn2[i]) * 100.0), 2) for i in range(3)]
    tris = sum(max(0, len(p.vertices) - 2) for p in obj.data.polygons)
    stats = {
        "verts": len(obj.data.vertices),
        "polys": len(obj.data.polygons),
        "tris": tris,
        "dims_cm": dims_cm,
        "min_cm": [round(float(mn2[i] * 100.0), 2) for i in range(3)],
        "max_cm": [round(float(mx2[i] * 100.0), 2) for i in range(3)],
        "remaining_boundary_edges": len(boundary_edges),
        "non_manifold_edges": len(non_manifold_edges),
    }
    print(f"[NORM] {json.dumps(stats)}", flush=True)
    return stats


def _smoothstep(edge0: np.ndarray, edge1: np.ndarray, x: np.ndarray) -> np.ndarray:
    t = np.clip((x - edge0) / (edge1 - edge0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def sculpt_melon_seed_face(obj):
    """Surgical C2-smooth 3D facial sculpting directly on normalized +X-front Demon Statue (215 cm tall):
    - Keeps eyes, nose, lips (|y| < 2.4 cm), and central chin pad 100% natural and un-pinched.
    - Smoothly slims broad/square lower jaw corners (Z=170.5..176.5 cm) by ~17-19% and softens the
      outer chin corners into a youthful, sleek East Asian melon-seed face (瓜子脸) with zero gaunt hollow
      and zero chin creases.
    - Gently bevels/lifts the lateral square gonial corner (|y|=3.8..8.5 cm) for a refined 3/4 & side
      jawline while seamlessly carrying inner framing hair locks flush against the cheek.
    """
    n = len(obj.data.vertices)
    coords = np.empty(n * 3, dtype=np.float64)
    obj.data.vertices.foreach_get("co", coords)
    v = coords.reshape(n, 3)

    x = v[:, 0].copy()
    y = v[:, 1].copy()
    z = v[:, 2].copy()
    ay = np.abs(y)

    # 1) Spatial envelope: front of head (x > 2cm) + face & inner framing hair (|y| < 15.5cm) + lower/mid face height
    w_x = _smoothstep(0.018, 0.100, x)
    w_y_outer = 1.0 - _smoothstep(0.088, 0.155, ay)
    w_z_band = _smoothstep(1.645, 1.688, z) * (1.0 - _smoothstep(1.828, 1.880, z))
    env = w_x * w_y_outer * w_z_band

    # 2) Lateral lower-jaw & gonial corner slimming: protects mouth & nose (|y| < 2.4 cm) completely!
    dz_jaw = z - 1.728
    sig_jaw = np.where(dz_jaw >= 0.0, 0.050, 0.032)
    w_jaw_z = np.exp(-0.5 * (dz_jaw / sig_jaw) ** 2)
    w_off_lips = _smoothstep(0.023, 0.056, ay)
    jaw_slim_scale = 0.195 * env * w_jaw_z * w_off_lips

    # 3) Soft chin-corner V-taper (Z=169.0..172.5 cm): rounds off square chin corners while keeping tip plump & smooth
    w_chin_z = np.exp(-0.5 * ((z - 1.704) / 0.026) ** 2)
    w_chin_x = _smoothstep(0.080, 0.140, x)
    chin_slim_scale = 0.135 * w_chin_x * w_y_outer * w_chin_z * _smoothstep(0.015, 0.044, ay)

    # 4) Very gentle mid/upper-cheek blend (Z=177.5..182.5 cm) so cheekbones flow smoothly without hollowing
    w_cheek_z = np.exp(-0.5 * ((z - 1.792) / 0.032) ** 2)
    cheek_slim_scale = 0.060 * env * w_cheek_z * _smoothstep(0.042, 0.075, ay)

    # Smooth union (never exceeds ~23% lateral slim so cheeks stay youthful and stone relief stays crisp)
    total_y_compress = np.clip(jaw_slim_scale + chin_slim_scale + cheek_slim_scale, 0.0, 0.23)
    new_y = y * (1.0 - total_y_compress)

    # 5) Subtle bevel/tuck of heavy lateral masseter jaw angles (|y|=3.8..8.8 cm) — clean 3/4 & side V-line, zero chin crease
    w_gonial_y = _smoothstep(0.038, 0.066, ay) * (1.0 - _smoothstep(0.082, 0.125, ay))
    w_gonial = env * np.exp(-0.5 * ((z - 1.724) / 0.026) ** 2) * w_gonial_y
    dx_masseter = -0.0045 * w_gonial
    dz_underjaw = 0.0052 * w_gonial

    # 6) Ultra-subtle chin tip grace (-1.5mm down, +1.0mm forward over wide smooth Gaussian — zero pinch!)
    w_tip = w_chin_x * np.exp(-0.5 * ((z - 1.698) / 0.022) ** 2) * np.exp(-0.5 * (ay / 0.034) ** 2)
    dz_chin = -0.0015 * w_tip
    dx_chin = 0.0010 * w_tip

    new_x = x + dx_masseter + dx_chin
    new_z = z + dz_chin + dz_underjaw

    v[:, 0] = new_x
    v[:, 1] = new_y
    v[:, 2] = new_z
    obj.data.vertices.foreach_set("co", v.ravel())
    obj.data.update()

    # Recompute clean smooth normals after deformation
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()

    moved = int((np.abs(new_y - y) > 0.0005).sum())
    max_dy_cm = float(np.abs(new_y - y).max() * 100.0)
    print(f"[FACE-SLIM] Sculpted melon-seed V-line: affected_verts={moved} max_side_slim={max_dy_cm:.2f}cm", flush=True)
    for z_cm in (169, 171, 173, 175, 177, 179, 181):
        zz = z_cm / 100.0
        m = (np.abs(v[:, 2] - zz) < 0.012) & (np.abs(v[:, 1]) < 0.16) & (v[:, 0] > 0.05)
        pts = v[m]
        if len(pts):
            mid = pts[np.abs(pts[:, 1]) < 0.018]
            mx_p = float(mid[:, 0].max()) if len(mid) else float(pts[:, 0].max())
            fb = pts[pts[:, 0] > mx_p - 0.055]
            w_cm = float((fb[:, 1].max() - fb[:, 1].min()) * 100.0) if len(fb) else 0.0
            print(f"  AFTER Z={z_cm}cm | mid_x={mx_p*100:5.1f}cm | face_w={w_cm:4.1f}cm", flush=True)


def render_head_closeup(obj, out_prefix: str):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 560
    scene.render.resolution_y = 560
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    if not scene.world:
        world = bpy.data.worlds.new("HeadQAWorld")
        scene.world = world
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs[0].default_value = (0.055, 0.06, 0.07, 1.0)
            bg.inputs[1].default_value = 0.85

    if not any(o.type == "LIGHT" for o in scene.objects):
        for name, loc, energy, color in [
            ("KeyH", (1.2, -0.7, 2.2), 75.0, (1.0, 0.92, 0.82)),
            ("FillH", (1.0, 0.9, 1.9), 42.0, (0.78, 0.88, 1.0)),
            ("RimH", (-0.8, 0.6, 2.2), 55.0, (0.90, 0.94, 1.0)),
        ]:
            ld = bpy.data.lights.new(name, "AREA")
            ld.energy = energy
            ld.size = 0.9
            ld.color = color
            lo = bpy.data.objects.new(name, ld)
            lo.location = loc
            lo.rotation_euler = (Vector((0.1, 0.0, 1.78)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
            scene.collection.objects.link(lo)

    cam_o = scene.camera
    if not cam_o:
        cam_d = bpy.data.cameras.new("HeadCam")
        cam_o = bpy.data.objects.new("HeadCam", cam_d)
        scene.collection.objects.link(cam_o)
        scene.camera = cam_o
    cam_o.data.lens = 85.0

    ctr = Vector((0.08, 0.0, 1.79))
    dist = 1.05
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
    r_img, r_ch = find_upstream_image(bsdf.inputs.get("Roughness"))
    m_img, m_ch = find_upstream_image(bsdf.inputs.get("Metallic"))

    print(
        f"[TEX-FOUND] BC={bc_img.name if bc_img else None}({bc_img.size[:] if bc_img else None}) "
        f"N={n_img.name if n_img else None}({n_img.size[:] if n_img else None}) "
        f"R={r_img.name if r_img else None}[{r_ch}] "
        f"M={m_img.name if m_img else None}[{m_ch}]",
        flush=True,
    )

    def save_blender_img(bimg, path: Path, is_data: bool = False):
        tmp_copy = bimg.copy()
        if tmp_copy.size[0] != 2048 or tmp_copy.size[1] != 2048:
            tmp_copy.scale(2048, 2048)
        tmp_copy.filepath_raw = str(path)
        tmp_copy.file_format = "PNG"
        tmp_copy.colorspace_settings.name = "Non-Color" if is_data else "sRGB"
        tmp_copy.save()
        bpy.data.images.remove(tmp_copy)
        return str(path)

    bc_path = OUT_DIR / "T_DemonStatue_BC.png"
    n_path = OUT_DIR / "T_DemonStatue_N.png"
    orm_path = OUT_DIR / "T_DemonStatue_ORM.png"

    if not bc_img:
        raise RuntimeError("Missing BaseColor texture in GLB")
    save_blender_img(bc_img, bc_path, is_data=False)

    if n_img:
        save_blender_img(n_img, n_path, is_data=True)
    else:
        flat_n = bpy.data.images.new("_FlatN", width=2048, height=2048, alpha=False, float_buffer=False)
        px = np.zeros((2048 * 2048, 4), dtype=np.float32)
        px[:, 0] = 0.5
        px[:, 1] = 0.5
        px[:, 2] = 1.0
        px[:, 3] = 1.0
        flat_n.pixels.foreach_set(px.ravel())
        flat_n.filepath_raw = str(n_path)
        flat_n.file_format = "PNG"
        flat_n.save()
        bpy.data.images.remove(flat_n)

    # Extract Roughness / Metallic / AO and pack linear ORM PNG via native Blender Image
    def img_to_2k_arr(bimg):
        c = bimg.copy()
        if c.size[0] != 2048 or c.size[1] != 2048:
            c.scale(2048, 2048)
        buf = np.empty(2048 * 2048 * 4, dtype=np.float32)
        c.pixels.foreach_get(buf)
        bpy.data.images.remove(c)
        return buf.reshape(2048, 2048, 4)

    if r_img is not None:
        r_arr = img_to_2k_arr(r_img)
        if m_img == r_img:
            ao = r_arr[:, :, 0] if float(r_arr[:, :, 0].mean()) > 0.05 else np.ones((2048, 2048), dtype=np.float32)
            rough = r_arr[:, :, 1]
            metal = r_arr[:, :, 2]
        else:
            ao = np.ones((2048, 2048), dtype=np.float32)
            rough = r_arr[:, :, 1] if r_ch in ("Green", "G") else r_arr[:, :, 0]
            if m_img is not None:
                m_arr = img_to_2k_arr(m_img)
                metal = m_arr[:, :, 2] if m_ch in ("Blue", "B") else m_arr[:, :, 0]
            else:
                metal = np.zeros((2048, 2048), dtype=np.float32)
    else:
        ao = np.ones((2048, 2048), dtype=np.float32)
        rough = np.full((2048, 2048), 0.72, dtype=np.float32)
        metal = np.zeros((2048, 2048), dtype=np.float32)

    is_stone = metal < 0.35
    rough = np.where(is_stone, np.clip(rough, 0.48, 0.94), np.clip(rough, 0.28, 0.78))
    orm_rgba = np.ones((2048, 2048, 4), dtype=np.float32)
    orm_rgba[:, :, 0] = np.clip(ao, 0.0, 1.0)
    orm_rgba[:, :, 1] = rough
    orm_rgba[:, :, 2] = np.clip(metal, 0.0, 1.0)

    orm_img = bpy.data.images.new("_ORM", width=2048, height=2048, alpha=False, float_buffer=False)
    orm_img.colorspace_settings.name = "Non-Color"
    orm_img.pixels.foreach_set(orm_rgba.ravel())
    orm_img.filepath_raw = str(orm_path)
    orm_img.file_format = "PNG"
    orm_img.save()
    bpy.data.images.remove(orm_img)

    print(
        f"[TEX-PACKED] BC={bc_path.name} N={n_path.name} ORM={orm_path.name} "
        f"| rough_mean={float(rough.mean()):.3f} metal_mean={float(metal.mean()):.3f}",
        flush=True,
    )
    return {"bc": str(bc_path), "n": str(n_path), "orm": str(orm_path)}


def render_turntable(obj, out_prefix: str, views_spec):
    QA_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 768
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "AgX"

    world = bpy.data.worlds.new("QAWorld")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.055, 0.06, 0.07, 1.0)
        bg.inputs[1].default_value = 0.85

    for name, loc, energy, color in [
        ("Key", (2.6, -2.0, 3.0), 220.0, (1.0, 0.92, 0.80)),
        ("Fill", (-2.6, 2.2, 2.4), 120.0, (0.76, 0.88, 1.0)),
        ("Rim", (0.0, 3.0, 2.8), 150.0, (0.90, 0.94, 1.0)),
    ]:
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy = energy
        ld.size = 1.8
        ld.color = color
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        direction = Vector((0, 0, 1.05)) - Vector(loc)
        lo.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(lo)

    cam_d = bpy.data.cameras.new("QACam")
    cam_d.lens = 50.0
    cam_o = bpy.data.objects.new("QACam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    mn, mx, _ = mesh_bounds(obj)
    ctr = Vector((0.5 * (mn[0] + mx[0]), 0.5 * (mn[1] + mx[1]), 0.50 * mx[2]))
    dist = 3.25

    for idx, (label, az_deg, el_deg) in enumerate(views_spec):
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
    render_head_closeup(obj, "head_before")
    if not args.no_slim_face:
        sculpt_melon_seed_face(obj)
    render_head_closeup(obj, "head_after")
    bvh_stats = audit_360_backfaces(obj)
    tex_info = extract_and_pack_textures(obj)

    render_turntable(obj, "polished", [
        ("Front_PosX_Hero", 0, 8),
        ("FrontRight_34", -38, 12),
        ("Back_NegX", 180, 10),
        ("Left_PosY", 90, 10),
    ])

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    fbx_out = OUT_DIR / "SM_DungeonEvent_DemonStatue.fbx"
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
        "asset_name": "SM_DungeonEvent_DemonStatue",
        "fbx": str(fbx_out),
        "fbx_bytes": fbx_out.stat().st_size,
        "yaw_deg_applied": args.yaw_deg,
        "geometry": stats,
        "bvh_360": bvh_stats,
        "textures": tex_info,
    }
    meta_out = OUT_DIR / "demon_statue_polished_meta.json"
    meta_out.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[EXPORT] Saved UE5 FBX: {fbx_out} ({fbx_out.stat().st_size:,} B)", flush=True)


if __name__ == "__main__":
    main()
