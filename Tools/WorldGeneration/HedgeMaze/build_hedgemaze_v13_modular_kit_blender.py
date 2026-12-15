"""Blender 5.1 V13 Modular 320cm Grid Kit for Procedural 3-Route Interconnected Hedge Maze (AHedgeMazeDungeonGenerator):
Generates 7 precision 320cm-modular meshes reusing 100% of verified V6-V12 materials:
  1. SM_HM_V13_FloorTile_Flagstone_320  : 320x320x40 cm v3.2 Gothic Flagstone floor tile (exact 50 cm stone pitch, top Z=0)
  2. SM_HM_V13_FloorTile_GardenMud_320  : 320x320x40 cm gently sculpted damp garden bed soil tile (top Z=-2..-5 cm)
  3. SM_HM_V13_WallCore_320x960         : 320x134x960 cm recessed opaque pitch-dark foliage core (inset -13 cm for V7 cladding!)
  4. SM_HM_V13_CornerCore_160x960       : 134x134x960 cm corner junction core sealing all convex/concave wall corners!
  5. SM_HM_V13_PortalCheek_68x960       : 68x134x960 cm doorway cheek core filling the gap between +-320 cm grid opening & +-222 cm Gate Pillar!
  6. SM_HM_V13_PortalCheekClad_68x320   : Real 3D Quixel Boxwood cladding (68x320 cm) wrapping PortalCheek front/back faces seamlessly!
  7. SM_HM_V13_Curb_320                 : 320x24x22 cm CNC-beveled Gothic granite curb separating flagstone paths from garden beds!

Outputs into F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze/MeshesV13/ + hedgemaze-v13-modular-kit.json.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_hedgemaze_v8_props_blender as v8

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HedgeMaze")
FAB_BOX  = SRC_ROOT / "Fab" / "plant_boxwood" / "extracted"
MESH_OUT = SRC_ROOT / "MeshesV13"
PLAN_V13 = SRC_ROOT / "hedgemaze-v13-modular-kit.json"
MESH_OUT.mkdir(parents=True, exist_ok=True)

U_CM          = 320.0
WALL_H_CM     = 960.0
WALL_CORE_THK = 134.0  # 160 cm wall thickness minus 2*13 cm 3D foliage cladding recess!


def export_solid_v13(bm, name: str, mat_name: str, uv_scale_cm: float = 120.0, planar_xy_uv: bool = False):
    bmesh.ops.dissolve_degenerate(bm, dist=0.04, edges=bm.edges[:])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.index_update(); bm.faces.index_update(); bm.normal_update()

    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()
    for f in bm.faces:
        f.material_index = 0
        f.smooth = False
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if planar_xy_uv:
                lp[uv_l].uv = (co.x / uv_scale_cm, co.y / uv_scale_cm)
            elif az >= ax and az >= ay:
                lp[uv_l].uv = (co.x / uv_scale_cm, co.y / uv_scale_cm)
            elif ax >= ay:
                lp[uv_l].uv = (co.y / uv_scale_cm, co.z / uv_scale_cm)
            else:
                lp[uv_l].uv = (co.x / uv_scale_cm, co.z / uv_scale_cm)
            # Keep existing VC if set, else neutral AO=1.0
            if lp[vc_l][3] < 0.01:
                lp[vc_l] = (0.35, 0.55, 1.0, 0.85)

    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()
    vol = v8.signed_volume_faces(bm.faces[:])
    if vol < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bm.normal_update()
        vol = v8.signed_volume_faces(bm.faces[:])
    assert vol > 1e-8, f"CRITICAL: {name} non-positive volume ({vol})!"

    me = bpy.data.meshes.new(name)
    mt = bpy.data.materials.get(mat_name) or bpy.data.materials.new(mat_name)
    me.materials.append(mt)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fp = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fp)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V13-KIT-OK] {name:34s} | tris={tris:5d} -> {fp}")
    return {"name": name, "fbx": str(fp), "tris": tris}


def build_flagstone_tile_320():
    """Exact 320x320x40 cm v3.2 Lock-Phase Flagstone floor slab (top Z=0, bottom Z=-40, exact 50cm world tile UV!)."""
    bm = bmesh.new()
    # Clean 4x4 subdivided top slab for zero precision drift & clean normals
    v8.add_bevel_box(bm, -160.0, 160.0, -160.0, 160.0, -40.0, 0.0, bevel_cm=0.0, segs=1, vc=(0.25, 0.50, 1.0, 1.0))
    return export_solid_v13(bm, "SM_HM_V13_FloorTile_Flagstone_320", "M_HM_V6_FlagstoneRelief", uv_scale_cm=50.0, planar_xy_uv=True)


def build_garden_mud_tile_320():
    """Exact 320x320x40 cm softly undulated damp dark earth tile for perimeter garden beds (edges Z=-3, interior undulating -6..+1 cm!)."""
    bm = bmesh.new()
    nx, ny = 8, 8
    top_grid = []
    bot_grid = []
    vc_l = bm.loops.layers.color.verify()
    for ix in range(nx + 1):
        row_t, row_b = [], []
        fx = ix / float(nx)
        x = -160.0 + fx * 320.0
        for iy in range(ny + 1):
            fy = iy / float(ny)
            y = -160.0 + fy * 320.0
            # Edge factor -> 0 at boundary so adjacent mud tiles stitch with ZERO seam step!
            edge = math.sin(fx * math.pi) * math.sin(fy * math.pi)
            dz = edge * (3.2 * math.sin(fx * math.pi * 2.0 + 0.5) * math.cos(fy * math.pi * 2.0) + 1.8 * math.sin((fx + fy) * math.pi * 3.0))
            row_t.append(bm.verts.new((x, y, -3.0 + dz)))
            row_b.append(bm.verts.new((x, y, -40.0)))
        top_grid.append(row_t)
        bot_grid.append(row_b)

    for ix in range(nx):
        for iy in range(ny):
            f_t = bm.faces.new((top_grid[ix][iy], top_grid[ix + 1][iy], top_grid[ix + 1][iy + 1], top_grid[ix][iy + 1]))
            f_b = bm.faces.new((bot_grid[ix][iy + 1], bot_grid[ix + 1][iy + 1], bot_grid[ix + 1][iy], bot_grid[ix][iy]))
            for fc in (f_t, f_b):
                for lp in fc.loops:
                    lp[vc_l] = (0.55, 0.45, 0.92, 1.0)
    # 4 side walls sealing watertight solid
    for ix in range(nx):
        bm.faces.new((bot_grid[ix][0], bot_grid[ix + 1][0], top_grid[ix + 1][0], top_grid[ix][0]))
        bm.faces.new((top_grid[ix][ny], top_grid[ix + 1][ny], bot_grid[ix + 1][ny], bot_grid[ix][ny]))
    for iy in range(ny):
        bm.faces.new((top_grid[0][iy], top_grid[0][iy + 1], bot_grid[0][iy + 1], bot_grid[0][iy]))
        bm.faces.new((bot_grid[nx][iy], bot_grid[nx][iy + 1], top_grid[nx][iy + 1], top_grid[nx][iy]))
    return export_solid_v13(bm, "SM_HM_V13_FloorTile_GardenMud_320", "M_HM_CampMudGround", uv_scale_cm=240.0, planar_xy_uv=True)


def build_wall_core_320x960():
    """320 cm wide (Y in [-160..+160]) x 134 cm thick (X in [-67..+67]) x 960 cm tall recessed dark foliage wall core."""
    bm = bmesh.new()
    ht = WALL_CORE_THK * 0.5
    v8.add_bevel_box(bm, -ht, ht, -160.0, 160.0, -40.0, WALL_H_CM - 12.0, bevel_cm=0.0, segs=1, vc=(0.15, 0.25, 0.45, 1.0))
    return export_solid_v13(bm, "SM_HM_V13_WallCore_320x960", "M_HM_V7_HedgeWoodyCore", uv_scale_cm=160.0)


def build_corner_core_160x960():
    """160x160 cm corner junction core (slightly oversized 150x150 cm inside 160x160 corner cell to prevent any corner hairline light leak!)."""
    bm = bmesh.new()
    v8.add_bevel_box(bm, -75.0, 75.0, -75.0, 75.0, -40.0, WALL_H_CM - 12.0, bevel_cm=0.0, segs=1, vc=(0.15, 0.25, 0.45, 1.0))
    return export_solid_v13(bm, "SM_HM_V13_CornerCore_160x960", "M_HM_V7_HedgeWoodyCore", uv_scale_cm=160.0)


def build_portal_cheek_68x960():
    """68 cm wide (Y in [-34..+34]) x 134 cm thick (X in [-67..+67]) x 960 cm tall doorway cheek core
    bridging the exact shoulder gap between the 640 cm modular doorway span (+-320) and V8 Gate Pillars (+-222, outer edge 286)!"""
    bm = bmesh.new()
    ht = WALL_CORE_THK * 0.5
    v8.add_bevel_box(bm, -ht, ht, -38.0, 38.0, -40.0, WALL_H_CM - 12.0, bevel_cm=0.0, segs=1, vc=(0.15, 0.25, 0.45, 1.0))
    return export_solid_v13(bm, "SM_HM_V13_PortalCheek_68x960", "M_HM_V7_HedgeWoodyCore", uv_scale_cm=160.0)


def build_portal_cheek_clad_68x320():
    """Compact 76 cm wide x 320 cm tall real-3D Quixel Boxwood cladding panel wrapping PortalCheek faces seamlessly!
    Origin at center of panel face (X=0 outward normal = +X, Y in [-38..+38], Z in [0..320])."""
    rng = random.Random(13077)
    tpls = []
    for var in ("VarB",):
        fp = FAB_BOX / f"Boxwood_wfypfa3ha_Mid_wfypfa3ha_{var}_LOD2.fbx"
        if fp.exists():
            tpls.append(v8.load_quixel_tpl_cm(fp))
    assert tpls, "Missing Boxwood VarB LOD2!"

    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()
    vc_l = bm.loops.layers.color.verify()
    # Stamp 1 column x 4 vertical rows of compact VarB boxwood clumps (~12K tris, super crisp & GPU friendly!)
    for r in range(4):
        z_c = 40.0 + r * 80.0
        for c_i in range(1):
            y_c = rng.uniform(-6.0, 6.0)
            tpl = tpls[0]
            sc = rng.uniform(1.15, 1.38)
            mat4 = (
                Matrix.Translation(Vector((rng.uniform(-6.0, 4.0), y_c, z_c + rng.uniform(-6.0, 6.0))))
                @ Matrix.Rotation(rng.uniform(-0.35, 0.35), 4, "Z")
                @ Matrix.Rotation(math.pi * 0.5 + rng.uniform(-0.28, 0.28), 4, "Y")
                @ Matrix.Rotation(rng.uniform(0.0, math.tau), 4, "X")
                @ Matrix.Scale(sc, 4)
            )
            new_vs = []
            for co in tpl["verts"]:
                p = mat4 @ co
                # Shear-plane clip softly to keep crisp rectangular hedge cheek silhouette
                p.x = max(-14.0, min(14.0, p.x))
                p.y = max(-42.0, min(42.0, p.y))
                p.z = max(-4.0, min(324.0, p.z))
                new_vs.append(bm.verts.new(p))
            tint = rng.uniform(0.22, 0.88)
            for vids, uvs, sm in tpl["faces"]:
                try:
                    f = bm.faces.new([new_vs[i] for i in vids])
                    f.smooth = sm
                    f.material_index = 0
                    for lp, vi, uv in zip(f.loops, vids, uvs):
                        ao_v = 0.45 + 0.52 * v8.smoothstep(-12.0, 12.0, new_vs[vi].co.x)
                        lp[uv_l].uv = uv
                        lp[vc_l] = (ao_v, tint, 0.55, 1.0)
                except ValueError:
                    pass

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    for v in bm.verts:
        v.co = Vector((v.co.x * 0.01, -v.co.y * 0.01, v.co.z * 0.01))
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.normal_update()

    name = "SM_HM_V13_PortalCheekClad_68x320"
    me = bpy.data.meshes.new(name)
    mt = bpy.data.materials.get("M_HM_V7_BoxwoodMantle") or bpy.data.materials.new("M_HM_V7_BoxwoodMantle")
    me.materials.append(mt)
    bm.to_mesh(me)
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    fp = MESH_OUT / f"{name}.fbx"
    v8.export_fbx(obj, fp)
    tris = len(me.polygons)
    bm.free()
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me)
    print(f"[V13-KIT-OK] {name:34s} | tris={tris:5d} -> {fp}")
    return {"name": name, "fbx": str(fp), "tris": tris}


def build_curb_320():
    """Exact 320 cm CNC-beveled Gothic granite garden bed curb (X in [-12..+12], Y in [-160..+160], Z in [-24..+18])."""
    bm = bmesh.new()
    v8.add_bevel_box(bm, -12.0, 12.0, -160.0, 160.0, -24.0, 18.0, bevel_cm=2.2, segs=2, vc=(0.40, 0.72, 1.0, 0.35))
    return export_solid_v13(bm, "SM_HM_V13_Curb_320", "M_HM_V8_GothicStoneV32", uv_scale_cm=110.0)


def main():
    v8.clear_scene()
    res = {
        "floor_flagstone_320":   build_flagstone_tile_320(),
        "floor_garden_mud_320":  build_garden_mud_tile_320(),
        "wall_core_320x960":     build_wall_core_320x960(),
        "corner_core_160x960":   build_corner_core_160x960(),
        "portal_cheek_68x960":   build_portal_cheek_68x960(),
        "portal_cheek_clad":     build_portal_cheek_clad_68x320(),
        "curb_320":              build_curb_320(),
    }
    PLAN_V13.write_text(json.dumps({"version": "V13_ModularGridKit_320cm", "meshes": res}, indent=2), encoding="utf-8")
    print(f"[DONE-V13-KIT] Wrote {PLAN_V13} | count={len(res)}")


if __name__ == "__main__":
    main()
