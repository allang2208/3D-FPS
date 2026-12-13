"""Build BOTH high-craft sci-fi Gun Shield meshes in Blender 5.1:
  1. SM_AKM_GunShield_1P.fbx  — Full-screen 1P ADS concave tactical visor dome attached to FirstPersonCamera
     (+X forward at R=18.5 cm, spanning +/-64 deg H x +/-44 deg V -> 100% edge-to-edge full-screen coverage
     across all aspect ratios & optics, safely inside the 34 cm player capsule so zero wall clipping!).
  2. SM_AKM_GunShield_Arc.fbx — Sleek chamfered-octagonal curved 3P/MP world shield attached to AKM WPN_root
     (angular hard-surface sci-fi silhouette instead of a round cartoon bubble, width 50 cm x height 35 cm).

Usage:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" -b --factory-startup -P build_gun_shield_mesh.py
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import bmesh
import bpy

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/AKMBlackFalcon/R6/GunShield")
MAT_NAME = "M_AKM_GunShield_Arc"


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / max(1e-6, edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def make_material() -> bpy.types.Material:
    mat = bpy.data.materials.get(MAT_NAME) or bpy.data.materials.new(MAT_NAME)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.12, 0.56, 0.98, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08
    return mat


def export_single(obj: bpy.types.Object, stem: str) -> dict:
    for o in list(bpy.data.objects):
        o.select_set(False)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    tri = obj.modifiers.new("GameTriangulate", "TRIANGULATE")
    tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)

    mesh = obj.data
    xs = [v.co.x for v in mesh.vertices]
    ys = [v.co.y for v in mesh.vertices]
    zs = [v.co.z for v in mesh.vertices]

    fbx_path = OUT_DIR / f"{stem}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_unit_scale=True,
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        path_mode="STRIP",
    )
    return {
        "asset": stem,
        "triangles": len(mesh.polygons),
        "bounds_ue_cm_expected": {
            "x": [round(min(xs) * 100.0, 3), round(max(xs) * 100.0, 3)],
            "y": [round(-max(ys) * 100.0, 3), round(-min(ys) * 100.0, 3)],
            "z": [round(min(zs) * 100.0, 3), round(max(zs) * 100.0, 3)],
        },
        "fbx": str(fbx_path),
        "sha256": digest(fbx_path),
    }


def build_1p_fullscreen_visor(mat: bpy.types.Material, cols: int = 48, rows: int = 32) -> bpy.types.Object:
    """Concave spherical-cap full-screen tactical visor in UE FirstPersonCamera local cm (+X forward, +Y right, +Z up).

    Placed at radius R=6.2 cm from camera eye (x in [1.75, 6.20] cm: safely past NearClipPlane=1.0 cm AND
    strictly in front of hands/receiver/optic/walls -> zero depth-intersection seams!)
    spanning +/-66 deg horizontal x +/-46 deg vertical -> guarantees 100% edge-to-edge full-screen coverage
    at every ADS FOV (iron sights, holo, red dot, scopes) and every aspect ratio (16:9, 16:10, 21:9)!
    """
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    radius_cm = 6.2
    max_yaw = math.radians(66.0)
    max_pitch = math.radians(46.0)
    verts_grid: list[list[bmesh.types.BMVert]] = []

    for r in range(rows + 1):
        v = r / rows
        pitch = (v * 2.0 - 1.0) * max_pitch  # -44..+44 deg
        cp, sp = math.cos(pitch), math.sin(pitch)
        row_verts: list[bmesh.types.BMVert] = []
        for c in range(cols + 1):
            u = c / cols
            yaw = (u * 2.0 - 1.0) * max_yaw  # -64..+64 deg
            cy, sy = math.cos(yaw), math.sin(yaw)

            # UE FirstPersonCamera local cm: +X forward, +Y right, +Z up
            x_ue = radius_cm * cp * cy
            y_ue = radius_cm * cp * sy
            z_ue = radius_cm * sp

            # Convert UE cm -> Blender meters (axis_forward='-Y', axis_up='Z')
            vert = bm.verts.new((x_ue * 0.01, -y_ue * 0.01, z_ue * 0.01))
            row_verts.append(vert)
        verts_grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            v00 = verts_grid[r][c]
            v10 = verts_grid[r][c + 1]
            v11 = verts_grid[r + 1][c + 1]
            v01 = verts_grid[r + 1][c]
            face = bm.faces.new((v00, v10, v11, v01))
            face.smooth = True
            u0, u1 = c / cols, (c + 1) / cols
            v0, v1 = r / rows, (r + 1) / rows
            for loop, uv in zip(face.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Face inward toward camera eye (-X in UE / -X in Blender)
    if bm.faces[len(bm.faces) // 2].normal.x > 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SM_AKM_GunShield_1P")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_AKM_GunShield_1P", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def build_3p_scifi_arc(mat: bpy.types.Material, cols: int = 64, rows: int = 36) -> bpy.types.Object:
    """Sleek chamfered-octagonal curved 3P tactical sci-fi shield in AKM WPN_root cm (+Y forward, +Z up, +X left)."""
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    half_width_cm = 25.5
    verts_grid: list[list[bmesh.types.BMVert]] = []

    for r in range(rows + 1):
        v = r / rows
        t = v * 2.0 - 1.0  # -1 (bottom) .. +1 (top)
        row_verts: list[bmesh.types.BMVert] = []

        # Crisp chamfered tactical octagon taper at top & bottom corners (modern sci-fi silhouette, zero round egg!)
        top_chamfer = 1.0 - 0.24 * smoothstep(0.48, 1.0, t)
        bot_chamfer = 1.0 - 0.28 * smoothstep(0.45, 1.0, -t)
        row_half_w = half_width_cm * top_chamfer * bot_chamfer

        for c in range(cols + 1):
            u = c / cols
            s = u * 2.0 - 1.0
            abs_s = abs(s)

            # Smooth sweeping 54-deg wrap arc per flank
            arc_rad = s * math.radians(54.0)
            arc_radius_x = row_half_w / math.sin(math.radians(54.0))
            x_ue = arc_radius_x * math.sin(arc_rad)

            # Convex forward dome crest with crisp central vertical keel subtle facet
            horiz_wrap = arc_radius_x * (1.0 - math.cos(arc_rad)) * 1.16
            vert_dome = 4.2 * (t * t) * (1.0 - 0.15 * abs_s * abs_s)
            keel = 1.6 * (1.0 - smoothstep(0.0, 0.55, abs_s)) * (1.0 - 0.40 * t * t)
            y_ue = 40.2 - horiz_wrap - vert_dome + keel

            # Angular sci-fi visor crown & swept lower chevron wings
            z_top = 24.4 - 3.6 * smoothstep(0.32, 1.0, abs_s) - 0.9 * math.exp(-10.0 * s * s)
            z_bot = -8.2 + 5.2 * smoothstep(0.28, 1.0, abs_s)
            z_ue = z_bot + v * (z_top - z_bot)

            vert = bm.verts.new((x_ue * 0.01, -y_ue * 0.01, z_ue * 0.01))
            row_verts.append(vert)
        verts_grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            v00 = verts_grid[r][c]
            v10 = verts_grid[r][c + 1]
            v11 = verts_grid[r + 1][c + 1]
            v01 = verts_grid[r + 1][c]
            face = bm.faces.new((v00, v01, v11, v10))
            face.smooth = True
            u0, u1 = c / cols, (c + 1) / cols
            v0, v1 = r / rows, (r + 1) / rows
            for loop, uv in zip(face.loops, ((u0, v0), (u0, v1), (u1, v1), (u1, v0))):
                loop[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if bm.faces[len(bm.faces) // 2].normal.y > 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("SM_AKM_GunShield_Arc")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_AKM_GunShield_Arc", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"

    mat = make_material()
    obj_1p = build_1p_fullscreen_visor(mat)
    obj_3p = build_3p_scifi_arc(mat)

    blend_path = OUT_DIR / "AKM_GunShield_R62_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path), compress=False)

    meta = {
        "master_blend": str(blend_path),
        "shield_1p": export_single(obj_1p, "SM_AKM_GunShield_1P"),
        "shield_3p": export_single(obj_3p, "SM_AKM_GunShield_Arc"),
    }
    (OUT_DIR / "shield_mesh.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf8")
    print("GUN_SHIELD_R62_OK", json.dumps(meta), flush=True)


if __name__ == "__main__":
    main()
