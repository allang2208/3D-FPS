"""Blender 5.1 Headless AAA Closed Stone-Brick Vault Builder for HedgeMaze StrangeLeafPile (HM_LeafVortex_Vault).

Reuses 100% of HiddenPassage's exact architectural language, 2.40 m v3.2 lock-phase pitch,
displaced cool-slate masonry (M_HM_HP_CryptWallV32), dressed cut-stone ribs/moldings (M_HM_HP_CryptArchStone),
and 4.0 cm POM crypt floor (M_HM_HP_CryptFloorV32) -> +0 MB extra texture VRAM!

Strictly WATERTIGHT & ISOLATED (0 open doorways, 0 void leaks):
  - Interior: 21.6 m x 16.8 m (9 x 7 sheets = 362.9 m^2), Z_floor = 0.00 m, Spring = 4.60 m, Apex = 6.95 m
  - West Drop-In Zone (X=-7.20, Y=0.0): Overhead shadowed octagonal stone drop-shaft collar + West Return Dais (X=-9.40)
  - Central Combat Arena (X=-5.0..+5.5, Y=-7.0..+7.0): 100% flush unobstructed combat floor (Guardian @ X=+2.60, Y=0.0)
  - East Reliquary Apse (X=+6.80..+10.80, Y=-4.40..+4.40): 2-step ceremonial dais + gothic apse piers + stepped
    Reliquary Stone Bier (X=+8.80, Y=0.0, top Z=+0.86 m) cradling SM_HM_BGA_ExpeditionSkeleton (女祭师之子遗骸)!
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

# Import proven HiddenPassage geometry helpers (100% identical construction method!)
HP_SCRIPT_DIR = Path("d:/FPS3D/FPSGAME/Tools/WorldGeneration/HedgeMaze/HiddenPassage")
sys.path.insert(0, str(HP_SCRIPT_DIR))
import build_hidden_passage_architecture_blender as hp  # noqa: E402

SRC_OUT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/LeafVortexVault")
MESH_OUT = SRC_OUT / "Meshes"
MESH_OUT.mkdir(parents=True, exist_ok=True)

TILE = hp.TILE_SHEET_M  # 2.40 m lock-phase pitch

HALF_X = 4.5 * TILE     # 10.80 m -> 21.60 m long
HALF_Y = 3.5 * TILE     #  8.40 m -> 16.80 m wide
WALL_T = 0.85           # Watertight thick backing shell
SPRING_H = 4.60
APEX_H = 6.95

DAIS_X0 = 6.80
DAIS_HALF_Y = 4.40
BIER_X = 8.95
BIER_TOP_Z = 0.86


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_simple_mat(name: str, rgba=(0.25, 0.27, 0.30, 1.0)):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.78
    return mat


def add_dais_deck_box(bm, uv_lay, varw_lay, mn, mx):
    faces = hp.add_box(bm, mn, mx, 0)
    for f in faces:
        f.normal_update()
        if f.normal.z > 0.7:
            f.material_index = 1
            for lp in f.loops:
                lp[uv_lay].uv = ((lp.vert.co.x + HALF_X) / TILE, (lp.vert.co.y + HALF_Y) / TILE)
                lp[varw_lay] = (0.0, 0.0, 0.0, 1.0)
    return faces


def build_leaf_vault_shell(mat_wall, mat_floor, mat_arch, wall_grids):
    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")
    varw_lay = bm.loops.layers.color.new("VarW")

    x0, x1 = -HALF_X, +HALF_X
    y0, y1 = -HALF_Y, +HALF_Y
    zf = 0.0
    wt = WALL_T
    zs, za = SPRING_H, APEX_H

    # 1) All 4 Perimeter Displaced Cool-Slate Stone-Brick Walls (0 doorways -> 100% sealed!)
    # South wall (y=y0, inward +Y)
    hp.add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x0, y0, zf)), Vector((1, 0, 0)), Vector((0, 0, 1)), Vector((0, +1, 0)),
        x1 - x0, SPRING_H + 0.22, cell_m=0.24, amp_m=0.038,
    )
    # North wall (y=y1, inward -Y)
    hp.add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x1, y1, zf)), Vector((-1, 0, 0)), Vector((0, 0, 1)), Vector((0, -1, 0)),
        x1 - x0, SPRING_H + 0.22, cell_m=0.24, amp_m=0.038,
    )
    # East wall behind Reliquary Apse (x=x1, inward -X)
    hp.add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x1, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((-1, 0, 0)),
        y1 - y0, APEX_H + 0.26, cell_m=0.24, amp_m=0.038,
    )
    # West entry/return wall (x=x0, inward +X)
    hp.add_displaced_wall_panel(
        bm, uv_lay, varw_lay, wall_grids,
        Vector((x0, y0, zf)), Vector((0, 1, 0)), Vector((0, 0, 1)), Vector((+1, 0, 0)),
        y1 - y0, APEX_H + 0.26, cell_m=0.24, amp_m=0.038,
    )

    # 2) Pointed Gothic Barrel Vault Ceiling (identical curvature & weathering to HiddenPassage!)
    hp.add_pointed_vault_ceiling(
        bm, uv_lay, varw_lay, wall_grids,
        x0, x1, HALF_Y, zs, za, nx_v=54, ny_v=36, amp_m=0.030,
    )

    # 3) Thick Watertight Outer Backing Enclosure (zero void leaks from any direction!)
    hp.add_box(bm, (x0 - wt, y0 - wt, zf - 0.65), (x1 + wt, y0 - 0.16, za + wt), 0)
    hp.add_box(bm, (x0 - wt, y1 + 0.16, zf - 0.65), (x1 + wt, y1 + wt, za + wt), 0)
    hp.add_box(bm, (x0 - wt, y0 - wt, zf - 0.65), (x0 - 0.16, y1 + wt, za + wt), 0)
    hp.add_box(bm, (x1 + 0.16, y0 - wt, zf - 0.65), (x1 + wt, y1 + wt, za + wt), 0)
    hp.add_box(bm, (x0 - wt, y0 - wt, za + 0.16), (x1 + wt, y1 + wt, za + wt), 0)
    hp.add_box(bm, (x0 - wt, y0 - wt, zf - 0.65), (x1 + wt, y1 + wt, zf - 0.05), 0)

    # 4) 10 Rhythmic V6 Double-Order 3D Voussoir Vault Ribs (2.40 m bays!) + Plinths & Stringcourses
    for bay in range(10):
        rx = x0 + bay * TILE + (0.24 if bay == 0 else (-0.24 if bay == 9 else 0.0))
        hp.add_gothic_rib(
            bm, uv_lay, varw_lay, rx, zf, HALF_Y, SPRING_H, APEX_H,
            rib_w=0.48, rib_depth=0.34, arch_mat_idx=2,
        )

    hp.add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zf - 0.02, zf + 0.32, 0.19, mat_idx=2, seg_len_m=1.20, is_plinth=True)
    hp.add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zf - 0.02, zf + 0.32, 0.19, mat_idx=2, seg_len_m=1.20, is_plinth=True)
    hp.add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y0, -1.0, zs - 0.18, zs + 0.01, 0.15, mat_idx=2, seg_len_m=1.20, is_plinth=False)
    hp.add_chamfered_wall_molding(bm, uv_lay, varw_lay, x0, x1, y1, +1.0, zs - 0.18, zs + 0.01, 0.15, mat_idx=2, seg_len_m=1.20, is_plinth=False)
    # West & East base plinths
    hp.add_box(bm, (x0, y0, zf - 0.02), (x0 + 0.24, y1, zf + 0.32), 2)
    hp.add_box(bm, (x1 - 0.24, y0, zf - 0.02), (x1, y1, zf + 0.32), 2)

    # 5) 8 Wall Corbels for Gothic Sconce Lanterns along North & South walls
    for rx in [-7.20, -2.40, +2.40, +7.20]:
        for side_y in (-1.0, 1.0):
            hp.add_wall_corbel(bm, rx, y0 + 0.26 if side_y < 0 else y1 - 0.26, side_y, zf + 2.65)

    # 6) West Ceiling Vortex Drop-Shaft Hollow Gothic Oculus Collar (X=-7.20, Y=0.0, cleanly tucked into apex!)
    #    8 mitered stone ring segments forming a recessed shadowed shaft mouth (zero jagged protruding plug!)
    shaft_x = -7.20
    r_in, r_out = 0.96, 1.38
    ring_z0, ring_z1 = za - 0.18, za + 0.16
    for k in range(8):
        a0 = (k + 0.5) * (2.0 * math.pi / 8.0)
        a1 = (k + 1.5) * (2.0 * math.pi / 8.0)
        am = 0.5 * (a0 + a1)
        # Mitered solid wedge segment around octagonal opening
        v0 = bm.verts.new((shaft_x + r_in  * math.cos(a0), r_in  * math.sin(a0), ring_z0))
        v1 = bm.verts.new((shaft_x + r_in  * math.cos(a1), r_in  * math.sin(a1), ring_z0))
        v2 = bm.verts.new((shaft_x + r_out * math.cos(a1), r_out * math.sin(a1), ring_z0))
        v3 = bm.verts.new((shaft_x + r_out * math.cos(a0), r_out * math.sin(a0), ring_z0))
        v4 = bm.verts.new((shaft_x + r_in  * math.cos(a0), r_in  * math.sin(a0), ring_z1))
        v5 = bm.verts.new((shaft_x + r_in  * math.cos(a1), r_in  * math.sin(a1), ring_z1))
        v6 = bm.verts.new((shaft_x + r_out * math.cos(a1), r_out * math.sin(a1), ring_z1))
        v7 = bm.verts.new((shaft_x + r_out * math.cos(a0), r_out * math.sin(a0), ring_z1))
        for quad in [
            (v0, v3, v2, v1),  # bottom visible ring lip
            (v4, v5, v6, v7),  # top
            (v0, v1, v5, v4),  # inner shaft wall
            (v2, v3, v7, v6),  # outer wall
            (v1, v2, v6, v5),
            (v3, v0, v4, v7),
        ]:
            f = bm.faces.new(quad)
            f.material_index = 2
            f.smooth = False
            for lp in f.loops:
                lp[uv_lay].uv = (lp.vert.co.x / 1.8, lp.vert.co.y / 1.8)
                lp[varw_lay] = (0.78, 0.0, 0.0, 1.0)
    # Recessed dark backing cap inside apex well (never protrudes below vault ceiling!)
    hp.add_octagonal_prism(bm, shaft_x, 0.0, za + 0.06, za + 0.34, radius=1.08, mat_idx=0)

    # 7) West Wall Recessed Sanctuary Niche & Chamfered Return Dais (X=-9.55, Y=0.0)
    for si, py in enumerate((-2.05, +2.05)):
        hp._add_closed_chamfered_stone_block(
            bm, uv_lay, varw_lay,
            (x0 - 0.06, py - 0.28, zf - 0.02),
            (x0 + 0.44, py + 0.28, zs + 0.10),
            2, 710 + si * 13, bevel_m=0.022,
        )
    hp._add_closed_chamfered_stone_block(
        bm, uv_lay, varw_lay,
        (x0 - 0.06, -2.38, zf + 3.85),
        (x0 + 0.46, +2.38, zf + 4.38),
        2, 730, bevel_m=0.024,
    )
    hp.add_octagonal_prism(bm, -9.40, 0.0, zf - 0.02, zf + 0.14, radius=1.22, mat_idx=2)

    # 8) East Ceremonial Reliquary Apse (2-step dais + 4 chamfered gothic apse piers + 3-tier Reliquary Stone Bier!)
    for si, py in enumerate((-4.40, -2.35, +2.35, +4.40)):
        hp._add_closed_chamfered_stone_block(
            bm, uv_lay, varw_lay,
            (x1 - 0.48, py - 0.28, zf - 0.02),
            (x1 + 0.06, py + 0.28, zs + 0.35),
            2, 810 + si * 19, bevel_m=0.022,
        )
    hp._add_closed_chamfered_stone_block(
        bm, uv_lay, varw_lay,
        (x1 - 0.46, -2.68, zf + 4.05),
        (x1 + 0.06, +2.68, zf + 4.62),
        2, 890, bevel_m=0.024,
    )

    # Step 1 (+0.18 m) & Step 2 (+0.36 m) with FloorV32 top decks (non-overlapping!)
    add_dais_deck_box(bm, uv_lay, varw_lay, (DAIS_X0 - 0.65, -(DAIS_HALF_Y + 0.48), zf - 0.04), (x1, +(DAIS_HALF_Y + 0.48), zf + 0.18))
    add_dais_deck_box(bm, uv_lay, varw_lay, (DAIS_X0,        -DAIS_HALF_Y,          zf + 0.18), (x1, +DAIS_HALF_Y,          zf + 0.36))

    # Carved 3-Tier Chamfered Reliquary Stone Bier cradling SM_HM_BGA_ExpeditionSkeleton (X=8.95, Y=0.0, top Z=0.86 m)
    # Strictly non-overlapping Z intervals (0.36..0.55, 0.55..0.77, 0.77..0.86) -> ZERO coplanar z-fighting!
    hp._add_closed_chamfered_stone_block(
        bm, uv_lay, varw_lay,
        (BIER_X - 0.96, -1.40, zf + 0.36), (BIER_X + 0.96, +1.40, zf + 0.55),
        2, 901, bevel_m=0.020,
    )
    hp._add_closed_chamfered_stone_block(
        bm, uv_lay, varw_lay,
        (BIER_X - 0.74, -1.14, zf + 0.55), (BIER_X + 0.74, +1.14, BIER_TOP_Z - 0.09),
        2, 902, bevel_m=0.016,
    )
    hp._add_closed_chamfered_stone_block(
        bm, uv_lay, varw_lay,
        (BIER_X - 0.84, -1.24, BIER_TOP_Z - 0.09), (BIER_X + 0.84, +1.24, BIER_TOP_Z),
        2, 903, bevel_m=0.018,
    )

    hp.assign_fallback_uv_varw(bm, uv_lay, varw_lay)
    hp.bake_arch_stone_bvh_ao(bm, varw_lay, arch_mat_idx=2)

    me = bpy.data.meshes.new("SM_HM_LeafVault_Shell_Mesh")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat_wall)
    me.materials.append(mat_floor)
    me.materials.append(mat_arch)
    obj = bpy.data.objects.new("SM_HM_LeafVault_Shell", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_leaf_vault_floor(mat_floor):
    patches = [
        (-HALF_X - 0.06, +HALF_X + 0.06, -HALF_Y - 0.06, +HALF_Y + 0.06, 36, 28),
    ]
    damp_boxes = [
        (-HALF_X, -4.5, -HALF_Y, -3.5),
        (-HALF_X, -4.5, +3.5, +HALF_Y),
        (-8.6, -5.8, -1.6, +1.6),  # dampness beneath ceiling drop shaft!
        (+3.5, +7.0, -HALF_Y, -4.2),
        (+3.5, +7.0, +4.2, +HALF_Y),
    ]
    return hp.make_floor_v32_mesh("SM_HM_LeafVault_FloorV32", mat_floor, patches, damp_boxes, 0.0)


def main():
    reset_scene()
    height_paths = sorted(hp.WALL_REL.glob("height16_v*.png"))
    if len(height_paths) < 4:
        raise FileNotFoundError(f"Expected 4 height16_v*.png files in {hp.WALL_REL}, got {height_paths}")
    wall_grids = [hp.load_height_grid(p, max_dim=512) for p in height_paths[:4]]

    mat_wall = make_simple_mat("M_HM_HP_CryptWallV32", (0.20, 0.22, 0.25, 1.0))
    mat_floor = make_simple_mat("M_HM_HP_CryptFloorV32", (0.16, 0.18, 0.20, 1.0))
    mat_arch = make_simple_mat("M_HM_HP_CryptArchStone", (0.24, 0.26, 0.29, 1.0))

    shell = build_leaf_vault_shell(mat_wall, mat_floor, mat_arch, wall_grids)
    floor = build_leaf_vault_floor(mat_floor)

    # Save editable Blender master on F: per storage rules
    blend_path = SRC_OUT / "LeafVortexVault_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    shell_fbx = MESH_OUT / "SM_HM_LeafVault_Shell.fbx"
    floor_fbx = MESH_OUT / "SM_HM_LeafVault_FloorV32.fbx"
    hp.export_fbx(shell, shell_fbx, reset_origin_to_main=False)
    hp.export_fbx(floor, floor_fbx, reset_origin_to_main=False)

    summary = {
        "blend_master": str(blend_path),
        "shell_fbx": str(shell_fbx),
        "shell_tris": sum(len(p.vertices) - 2 for p in shell.data.polygons),
        "floor_fbx": str(floor_fbx),
        "floor_tris": sum(len(p.vertices) - 2 for p in floor.data.polygons),
        "interior_m": [2.0 * HALF_X, 2.0 * HALF_Y, APEX_H],
        "anchors_cm": {
            "player_drop_spawn": [-720.0, 0.0, 0.0],
            "guardian_spawn": [260.0, 0.0, 0.0],
            "reliquary_bier_top": [BIER_X * 100.0, 0.0, BIER_TOP_Z * 100.0],
            "return_portal": [-940.0, 0.0, 14.0],
        },
    }
    (SRC_OUT / "build_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("LEAF_VAULT_BLENDER_OK", json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
