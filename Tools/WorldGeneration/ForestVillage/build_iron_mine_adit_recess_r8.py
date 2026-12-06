"""Blender 5.1 Authoring Script for Redridge Iron Mine R8 Subterranean Adit Tunnel Recess.

Generates `F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/Meshes/SM_IM_AditTunnelRecess.fbx`
with exact UE5 metric scale (1 m = 100 cm):
  - Origin (0, 0, 0) aligns 1:1 with SM_IM_MineAdit_Restored / _Ruined center at ground Z = 0,
    opening facing -X (toward the mine yard & rails), extending deep +X into the North escarpment hillside!
  - Outer shell strictly fits inside SM_IM_MineAdit's 6.8 m stone wings & 3.85 m timber canopy
    (width <= 4.10 m, roof <= 3.55 m) so ZERO tunnel shell ever pokes outside the hero portal!
  - Interior features rugged hand-hewn dark basalt/ironstone tunnel walls & arched ceiling (Slot 0: Mat_TunnelRock),
    3 receding tarred oak mine-shaft timber frame sets (Slot 1: Mat_TimberTarred),
    and a double-walled pitch-black subterranean abyss light-blocker at X = +4.2..+5.4 m (Slot 2: Mat_AbyssBlack)
    so ZERO daylight ever leaks through the mine portal!
  - Includes exact UCX_SM_IM_AditTunnelRecess_{01..04} convex collision boxes:
      * Left wall, Right wall, Ceiling, and Rear Dungeon-Entrance Blocker at X = +1.45 m
        (lets players walk ~1.5 m inside the misty timber portal along the rails while blocking out-of-bounds!)

Run:
  "E:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python D:/FPS3D/FPSGAME/Tools/WorldGeneration/ForestVillage/build_iron_mine_adit_recess_r8.py
"""
from __future__ import annotations

import math
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

OUT_DIR = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R2/Meshes")
OUT_FBX = OUT_DIR / "SM_IM_AditTunnelRecess.fbx"
OUT_BLEND = OUT_DIR / "SM_IM_AditTunnelRecess.blend"


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def make_mat(name: str, rgba):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.92
    return m


def add_box_uv(bm: bmesh.types.BMesh, uv_scale: float = 0.5):
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                u, v = co.x * uv_scale, co.y * uv_scale
            elif ax >= ay:
                u, v = co.y * uv_scale, co.z * uv_scale
            else:
                u, v = co.x * uv_scale, co.z * uv_scale
            loop[uv_layer].uv = (u, v)


def build_tunnel_shell(mat_rock, mat_timber, mat_abyss):
    """Build watertight dark rock drift + receding timber rib frames + pitch-black abyss backwall."""
    rng = random.Random(202612058)

    bm = bmesh.new()

    # Cross-section rings along X from X=-0.35 m (just behind Adit's outer stone arch) to X=+5.40 m (deep inside mountain!)
    # Inner profile: flat mine floor Z=-0.04 m (under tracks), vertical rock cheeks Y=+-1.32 m up to Z=1.85 m,
    # then rough hand-hewn arch crowning at Z=2.78 m.
    # Outer light-blocking shell wraps 0.58 m thicker around sides/top (Y=+-1.95 m, Z=3.42 m) & seals front collar cleanly!
    xs = [-0.35, 0.25, 1.00, 1.75, 2.55, 3.40, 4.35, 5.40]
    inner_pts_2d = [
        (-1.32, -0.06),
        (-1.34,  0.65),
        (-1.30,  1.35),
        (-1.22,  1.95),
        (-0.92,  2.45),
        (-0.46,  2.72),
        ( 0.00,  2.80),
        ( 0.46,  2.72),
        ( 0.92,  2.45),
        ( 1.22,  1.95),
        ( 1.30,  1.35),
        ( 1.34,  0.65),
        ( 1.32, -0.06),
    ]
    outer_pts_2d = [
        (-1.95, -0.45),
        (-1.98,  0.70),
        (-1.96,  1.65),
        (-1.82,  2.45),
        (-1.42,  3.05),
        (-0.75,  3.36),
        ( 0.00,  3.46),
        ( 0.75,  3.36),
        ( 1.42,  3.05),
        ( 1.82,  2.45),
        ( 1.96,  1.65),
        ( 1.98,  0.70),
        ( 1.95, -0.45),
    ]
    n_seg = len(inner_pts_2d)

    in_rings = []
    out_rings = []
    for ri, x in enumerate(xs):
        # Taper slightly inward deep in the drift for dramatic forced-perspective depth
        taper = 1.0 - 0.14 * max(0.0, (x - 1.2) / 4.2)
        in_ring = []
        out_ring = []
        for pi, ((iy, iz), (oy, oz)) in enumerate(zip(inner_pts_2d, outer_pts_2d)):
            # Organic chiseled rock relief on walls & ceiling (keep floor flat & front collar tidy!)
            jitter = 0.0 if (ri == 0 or pi in (0, n_seg - 1)) else 1.0
            dy = rng.uniform(-0.08, 0.08) * jitter
            dz = rng.uniform(-0.07, 0.07) * jitter if iz > 0.2 else 0.0
            v_in = bm.verts.new((x, iy * taper + dy, max(-0.06, iz * (0.94 + 0.06 * taper) + dz)))
            v_out = bm.verts.new((x, oy, oz))
            in_ring.append(v_in)
            out_ring.append(v_out)
        in_rings.append(in_ring)
        out_rings.append(out_ring)

    # 1. Inner tunnel walls & arched roof (inward-facing normals!) + recessed dark floor
    for ri in range(len(xs) - 1):
        r0, r1 = in_rings[ri], in_rings[ri + 1]
        is_deep = (xs[ri] >= 3.2)
        mat_idx = 2 if is_deep else 0  # Switch deep rear walls to pitch-black abyss rock so zero bounce light!
        for pi in range(n_seg - 1):
            f = bm.faces.new((r0[pi], r1[pi], r1[pi + 1], r0[pi + 1]))
            f.material_index = mat_idx
        # Dark tunnel floor strip connecting left base (0) to right base (-1)
        f_fl = bm.faces.new((r0[-1], r1[-1], r1[0], r0[0]))
        f_fl.material_index = 2 if is_deep else 0

    # 2. Outer opaque shell (outward-facing normals!) blocking 100% of external sky/sun light leaks
    for ri in range(len(xs) - 1):
        r0, r1 = out_rings[ri], out_rings[ri + 1]
        for pi in range(n_seg - 1):
            f = bm.faces.new((r0[pi], r0[pi + 1], r1[pi + 1], r1[pi]))
            f.material_index = 0
        f_bot = bm.faces.new((r0[0], r1[0], r1[-1], r0[-1]))
        f_bot.material_index = 0

    # 3. Front watertight collar bridging inner ring 0 <-> outer ring 0 (hidden behind Adit's stone wings!)
    r_in0, r_out0 = in_rings[0], out_rings[0]
    for pi in range(n_seg - 1):
        f = bm.faces.new((r_in0[pi], r_in0[pi + 1], r_out0[pi + 1], r_out0[pi]))
        f.material_index = 0
    f_fb = bm.faces.new((r_in0[-1], r_in0[0], r_out0[0], r_out0[-1]))
    f_fb.material_index = 0

    # 4. Rear solid pitch-black abyss cap sealing X = +5.40 m completely (inner + outer backplate!)
    r_in_end = in_rings[-1]
    f_abyss = bm.faces.new(tuple(r_in_end))
    f_abyss.material_index = 2
    r_out_end = out_rings[-1]
    f_back_out = bm.faces.new(tuple(reversed(r_out_end)))
    f_back_out.material_index = 2

    # Extra recessed uneven craggy black coal-basalt rock wall at X = +0.46..+0.72 m (strictly ahead of rising
    # rear mountain slope which starts rising at X=+0.75 m, & behind collision barrier X=+0.42 m; dense 40x40
    # 3D sculpted rugged rock relief replacing the old flat quad -> authentic jagged non-reflective matte-black rock!)
    ny, nz = 40, 40
    y_min, y_max = -1.85, 1.85
    z_min, z_max = -0.55, 3.35

    def rock_relief_x(ym: float, zm: float) -> float:
        # Multi-scale stratified angular basalt/coal fracture relief (sharp protruding rock ledges & recessed clefts)
        s1 = math.sin(ym * 2.45 + zm * 0.90 + 0.4) * math.cos(zm * 2.05 - ym * 0.75)
        s2 = math.sin(ym * 5.80 - zm * 3.25 + 1.7) * math.cos(zm * 5.10 + ym * 2.30)
        s3 = math.sin(ym * 11.8 + zm * 9.6 + 2.9) * math.sin(zm * 13.4 - ym * 8.1)
        strata = 1.0 - abs(math.sin(zm * 4.2 + math.sin(ym * 2.1) * 0.55))
        boulder = abs(s1) * 0.105 + abs(s2) * 0.055 + s3 * 0.024 + (strata ** 1.7) * 0.085
        radial_cup = 0.04 * ((ym / 1.85) ** 2 + ((zm - 1.35) / 1.95) ** 2)
        # Strictly in [+0.46, +0.72] m -> behind collision X=+0.42 m AND 100% ahead of mountain slope X>=+0.75 m!
        return max(0.46, min(0.72, 0.70 - boulder - radial_cup))

    rock_grid = []
    for j in range(nz + 1):
        vf = j / float(nz)
        zm = z_min + (z_max - z_min) * vf
        row = []
        for i in range(ny + 1):
            uf = i / float(ny)
            ym = y_min + (y_max - y_min) * uf
            edge_w = 0.0 if (i in (0, ny) or j in (0, nz)) else 1.0
            jy = rng.uniform(-0.020, 0.020) * edge_w
            jz = rng.uniform(-0.020, 0.020) * edge_w
            jx = rng.uniform(-0.026, 0.026) * edge_w
            xm = max(0.45, min(0.73, rock_relief_x(ym + jy, zm + jz) + jx))
            row.append(bm.verts.new((xm, ym + jy, zm + jz)))
        rock_grid.append(row)

    for j in range(nz):
        for i in range(ny):
            v00 = rock_grid[j][i]
            v10 = rock_grid[j][i + 1]
            v11 = rock_grid[j + 1][i + 1]
            v01 = rock_grid[j + 1][i]
            # Alternating diagonal triangulation for natural craggy rock facets facing -X (toward player!)
            if ((i + j) & 1) == 0:
                f1 = bm.faces.new((v00, v01, v11))
                f2 = bm.faces.new((v00, v11, v10))
            else:
                f1 = bm.faces.new((v00, v01, v10))
                f2 = bm.faces.new((v10, v01, v11))
            f1.material_index = 2
            f2.material_index = 2
            f1.smooth = False
            f2.smooth = False

    # 5. Three Receding Heavy Tarred-Oak Mine Shaft Timber Rib Sets (X = +0.85, +2.15, +3.35 m)
    def add_beam(center, size, mat_idx=1, rot_z=0.0):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        sx, sy, sz = size
        cx, cy, cz = center
        cz_r, sz_r = math.cos(rot_z), math.sin(rot_z)
        for v in verts:
            lx, ly, lz = v.co.x * sx, v.co.y * sy, v.co.z * sz
            rx = lx * cz_r - ly * sz_r
            ry = lx * sz_r + ly * cz_r
            v.co = Vector((cx + rx, cy + ry, cz + lz))
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_idx

    for rib_idx, rx in enumerate((0.85, 2.15, 3.35)):
        sc = 1.0 - rib_idx * 0.045
        half_w = 1.16 * sc
        top_z = 2.48 * sc
        post_w = 0.24
        # Left & right vertical mine timber posts
        add_beam((rx, -half_w, top_z * 0.5 - 0.04), (post_w, post_w, top_z + 0.12), mat_idx=1)
        add_beam((rx,  half_w, top_z * 0.5 - 0.04), (post_w, post_w, top_z + 0.12), mat_idx=1)
        # Overhead heavy cap beam
        add_beam((rx, 0.0, top_z + 0.08), (post_w + 0.04, half_w * 2.0 + 0.36, 0.24), mat_idx=1)
        # Diagonal knee braces
        for side in (-1.0, 1.0):
            res = bmesh.ops.create_cube(bm, size=1.0)
            bverts = res["verts"]
            for v in bverts:
                # Local brace along diagonal
                bx = v.co.x * 0.16
                by = v.co.y * 0.16
                bz = v.co.z * 0.62
                ang = side * math.radians(42.0)
                ry = by * math.cos(ang) - bz * math.sin(ang)
                rz = by * math.sin(ang) + bz * math.cos(ang)
                v.co = Vector((rx + bx, side * (half_w - 0.24) + ry, top_z - 0.24 + rz))
            for f in bm.faces:
                if all(v in bverts for v in f.verts):
                    f.material_index = 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # Ensure rugged black rock seal face (X in 0.45..1.05, mat 2) & rear cap face -X (toward player!)
    for f in bm.faces:
        c = f.calc_center_median()
        if f.material_index == 2 and 0.40 <= c.x <= 1.10 and f.normal.x > 0.0:
            f.normal_flip()
        if abs(c.x - 5.40) < 0.02 and f.material_index == 2 and len(f.verts) == n_seg:
            if f.normal.x > 0.0:
                f.normal_flip()

    add_box_uv(bm, uv_scale=0.45)

    mesh = bpy.data.meshes.new("SM_IM_AditTunnelRecess")
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(mat_rock)
    mesh.materials.append(mat_timber)
    mesh.materials.append(mat_abyss)

    obj = bpy.data.objects.new("SM_IM_AditTunnelRecess", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def add_ucx_box(name: str, center, size):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    cx, cy, cz = center
    for v in bm.verts:
        v.co = Vector((cx + v.co.x * sx, cy + v.co.y * sy, cz + v.co.z * sz))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    clear_scene()

    mat_rock = make_mat("Mat_IM_AditTunnelRock", (0.04, 0.035, 0.033, 1.0))
    mat_timber = make_mat("Mat_IM_AditTimber", (0.06, 0.045, 0.035, 1.0))
    mat_abyss = make_mat("Mat_IM_AditAbyssBlack", (0.002, 0.002, 0.003, 1.0))

    main_obj = build_tunnel_shell(mat_rock, mat_timber, mat_abyss)

    # Walkable threshold collision: player can step ~2.4 m inside the shadowy timber mouth along the rails,
    # while side walls, ceiling & rear dungeon-seal wall (front face X = +0.42 m, right ahead of X=+0.58 m abyss veil!) prevent clipping!
    add_ucx_box("UCX_SM_IM_AditTunnelRecess_01", (1.60, -1.62, 1.65), (3.80, 0.65, 3.40))  # Left rock wall
    add_ucx_box("UCX_SM_IM_AditTunnelRecess_02", (1.60,  1.62, 1.65), (3.80, 0.65, 3.40))  # Right rock wall
    add_ucx_box("UCX_SM_IM_AditTunnelRecess_03", (1.60,  0.00, 3.12), (3.80, 3.60, 0.65))  # Arch ceiling
    add_ucx_box("UCX_SM_IM_AditTunnelRecess_04", (0.77,  0.00, 1.50), (0.70, 3.20, 3.20))  # Rear dungeon threshold barrier (X>=0.42 m)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        path_mode="AUTO",
    )
    print(f"[IM-R8-BLENDER] Exported {OUT_FBX} ({OUT_FBX.stat().st_size} bytes), verts={len(main_obj.data.vertices)}, polys={len(main_obj.data.polygons)}", flush=True)


if __name__ == "__main__":
    main()
