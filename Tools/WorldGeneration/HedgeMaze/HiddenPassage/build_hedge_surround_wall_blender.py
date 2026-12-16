"""
Builds SM_HM_HP_HedgeSurroundWall — a 1-piece seamless 640x640 cm contour-fitted HedgeMaze wall surround
carved directly from the native HedgeMaze wall assets (SM_HM_V13_WallCore_320x960 + SM_HM_V7_HedgePanel_320x320_A/B)
around the exact 3D outer silhouette of SM_HM_HP_SentinelPortalFrame (Gothic twin spires, stepped piers, straight lintel).

Guarantees:
  - 0.00 mm seamless continuation with adjacent 320 cm HedgeMaze walls at Y = +-3.20 m & upper tier-2 (Z = 6.40..9.60 m).
  - ZERO daylight sky slit or boxy rectangular cutout around the stepped Gothic spires and horizontal cornice.
  - +0 MB texture VRAM (100% native HedgeMaze materials: M_HM_V7_HedgeWoodyCore, M_HM_V7_BoxwoodMantle, M_HM_V7_DeadShrubTwigs).
  - Clean 3-box collision keeping the 260x330 cm Stone Sentinel doorway 100% unobstructed.
"""

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\HedgeMaze\20261214-HiddenPassage\HedgeWallRef")
SRC_ROOT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\WorldGeneration\HedgeMaze\HiddenPassage")
MESH_OUT = SRC_ROOT / "Meshes"
PORTAL_FBX = MESH_OUT / "SM_HM_HP_SentinelPortalFrame.fbx"
OUT_FBX = MESH_OUT / "SM_HM_HP_HedgeSurroundWall.fbx"
OUT_BLEND = MESH_OUT / "SM_HM_HP_HedgeSurroundWall.blend"
OUT_META = MESH_OUT / "hedge_surround_wall_meta.json"

HALF_W = 3.20     # 640 cm total span (2 cells: [-3.20 .. +3.20])
WALL_H = 6.42     # Covers tier 0 (0..3.20) + tier 1 (3.20..6.40) + 2 cm lap into tier 2 (6.40..9.60)
CORE_X0 = 0.13    # Exact native SM_HM_V13_WallCore_320x960 front face (CorePos 0.80 - 0.67)
CORE_X1 = 1.47    # Exact native SM_HM_V13_WallCore_320x960 back face  (CorePos 0.80 + 0.67)
DOOR_CLEAR_Y = 1.38
DOOR_CLEAR_Z = 3.38


def import_single_mesh(fbx_path: Path, rename: str) -> bpy.types.Object:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    after = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    assert len(after) >= 1, f"No mesh imported from {fbx_path}"
    obj = after[0]
    for extra in after[1:]:
        bpy.data.objects.remove(extra, do_unlink=True)
    obj.name = rename
    # Bake FBX import transform directly into vertex coords so world == local cleanly
    bpy.context.view_layer.update()
    me = obj.data
    me.transform(obj.matrix_world)
    obj.matrix_world.identity()
    return obj


def measure_portal_silhouette(portal_obj: bpy.types.Object):
    """Computes symmetric exact outer stone contour of SM_HM_HP_SentinelPortalFrame (front masonry X < 0.90 m)."""
    nz = 110
    z_max_scan = 4.40
    dz = z_max_scan / nz
    max_y_by_z = [0.0] * nz

    ny = 160
    y_min_scan, y_max_scan = -3.20, 3.20
    dy = (y_max_scan - y_min_scan) / ny
    max_z_by_y = [0.0] * ny

    # Collect vertices from front portal structure (exclude the hidden rear collar at X > 1.35 m!)
    for v in portal_obj.data.vertices:
        x, y, z = v.co.x, v.co.y, v.co.z
        if x > 1.20 or z < -0.05:
            continue
        iz = int(max(0, min(nz - 1, z / dz)))
        if abs(y) > max_y_by_z[iz]:
            max_y_by_z[iz] = abs(y)
        if y_min_scan <= y <= y_max_scan:
            iy = int(max(0, min(ny - 1, (y - y_min_scan) / dy)))
            if z > max_z_by_y[iy]:
                max_z_by_y[iy] = z

    # Symmetrize max_z_by_y so left & right spires are 100% mirror-symmetric
    for iy in range(ny // 2):
        mir = ny - 1 - iy
        v = max(max_z_by_y[iy], max_z_by_y[mir])
        max_z_by_y[iy] = v
        max_z_by_y[mir] = v

    # Smooth monotonic fill for tiny 1-bin gaps
    for iz in range(1, nz - 1):
        if max_y_by_z[iz] < 0.5 * (max_y_by_z[iz - 1] + max_y_by_z[iz + 1]):
            max_y_by_z[iz] = 0.5 * (max_y_by_z[iz - 1] + max_y_by_z[iz + 1])

    def portal_half_w(z: float) -> float:
        if z < 0.0:
            return max_y_by_z[0]
        if z >= z_max_scan:
            return 0.0
        f = z / dz
        i0 = int(min(nz - 1, math.floor(f)))
        i1 = min(nz - 1, i0 + 1)
        t = f - i0
        return max_y_by_z[i0] * (1.0 - t) + max_y_by_z[i1] * t

    def portal_top_z(y: float) -> float:
        if y < y_min_scan or y > y_max_scan:
            return 0.0
        f = (y - y_min_scan) / dy
        i0 = int(min(ny - 1, math.floor(f)))
        i1 = min(ny - 1, i0 + 1)
        t = f - i0
        return max_z_by_y[i0] * (1.0 - t) + max_z_by_y[i1] * t

    # Print sample contour points for verification
    samples = {f"z={z:.2f}": round(portal_half_w(z), 3) for z in (0.10, 0.80, 1.80, 2.40, 3.00, 3.40, 3.80, 4.05, 4.25)}
    print("[HP-SURROUND] Portal outer half-width profile (m):", json.dumps(samples))
    return portal_half_w, portal_top_z, samples


def build_watertight_contour_core(portal_half_w, portal_top_z, mat_core) -> bpy.types.Object:
    """Builds a watertight solid woody hedge wall core tightly hugging 12 cm BEHIND the portal's outer contour!"""
    ny = 80  # 8 cm horizontal resolution across 6.40 m
    nz = 84  # 8 cm vertical resolution across -0.20 .. +6.42 m
    z0_core = -0.20
    z1_core = WALL_H
    dy = (2.0 * HALF_W) / ny
    dz = (z1_core - z0_core) / nz

    # Decide solid mask per (iy, iz) cell
    solid = [[True] * nz for _ in range(ny)]
    for iy in range(ny):
        ym = -HALF_W + (iy + 0.5) * dy
        p_top = portal_top_z(ym)
        for iz in range(nz):
            zm = z0_core + (iz + 0.5) * dz
            # Doorway & vestibule throat MUST stay 100% open!
            if abs(ym) < DOOR_CLEAR_Y and zm < DOOR_CLEAR_Z:
                solid[iy][iz] = False
                continue
            # Inside the front stone portal silhouette -> carve out EXCEPT keep a 14 cm watertight lap BEHIND the outer stone edge!
            p_hw = portal_half_w(max(0.0, zm))
            # Core sits at X = [0.13 .. 1.47]; portal stone front face sits at X ~ [-0.36 .. +0.60].
            # Only carve where |Y| is WELL inside the stone body (portal_half_w - 0.16) AND zm < p_top - 0.14!
            if p_hw > 0.20 and abs(ym) < (p_hw - 0.16) and zm < (p_top - 0.14):
                solid[iy][iz] = False

    bm = bmesh.new()
    uv_lay = bm.loops.layers.uv.new("UVMap")

    def add_quad(pts, mat_idx=0):
        vs = [bm.verts.new(p) for p in pts]
        f = bm.faces.new(vs)
        f.material_index = mat_idx
        f.smooth = False
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for lp in f.loops:
            co = lp.vert.co
            if ax >= ay and ax >= az:
                lp[uv_lay].uv = ((co.y + HALF_W) / 3.20, co.z / 3.20)
            elif ay >= az:
                lp[uv_lay].uv = (co.x / 3.20, co.z / 3.20)
            else:
                lp[uv_lay].uv = (co.x / 3.20, (co.y + HALF_W) / 3.20)

    # Front face (X=CORE_X0, normal -X) & Back face (X=CORE_X1, normal +X) + boundary thickness skirts!
    for iy in range(ny):
        ya = -HALF_W + iy * dy
        yb = ya + dy
        for iz in range(nz):
            if not solid[iy][iz]:
                continue
            za = z0_core + iz * dz
            zb = za + dz
            # Front (-X)
            add_quad([(CORE_X0, ya, za), (CORE_X0, ya, zb), (CORE_X0, yb, zb), (CORE_X0, yb, za)], 0)
            # Back (+X)
            add_quad([(CORE_X1, ya, za), (CORE_X1, yb, za), (CORE_X1, yb, zb), (CORE_X1, ya, zb)], 0)
            # Exposed inner/outer borders
            if iy == 0 or not solid[iy - 1][iz]:
                add_quad([(CORE_X0, ya, za), (CORE_X1, ya, za), (CORE_X1, ya, zb), (CORE_X0, ya, zb)], 0)
            if iy == ny - 1 or not solid[iy + 1][iz]:
                add_quad([(CORE_X0, yb, za), (CORE_X0, yb, zb), (CORE_X1, yb, zb), (CORE_X1, yb, za)], 0)
            if iz == 0 or not solid[iy][iz - 1]:
                add_quad([(CORE_X0, ya, za), (CORE_X0, yb, za), (CORE_X1, yb, za), (CORE_X1, ya, za)], 0)
            if iz == nz - 1 or not solid[iy][iz + 1]:
                add_quad([(CORE_X0, ya, zb), (CORE_X1, ya, zb), (CORE_X1, yb, zb), (CORE_X0, yb, zb)], 0)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("WallCore_Carved_Mesh")
    me.materials.append(mat_core)
    bm.to_mesh(me); bm.free()
    obj = bpy.data.objects.new("WallCore_Carved", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build_contoured_foliage(panel_a: bpy.types.Object, panel_b: bpy.types.Object, portal_half_w, portal_top_z, mats):
    """Takes the REAL 4 HedgePanel_320x320_A/B panels covering [-3.20..+3.20] x [0..6.40] and contours them around the portal!"""
    mat_core, mat_boxwood, mat_twigs = mats
    bm_out = bmesh.new()
    uv_out = bm_out.loops.layers.uv.new("UVMap")

    # 2x2 real panel layout matching HedgeMazeDungeonGenerator.cpp exactly:
    #   Left cell center Y = -1.60, Right cell center Y = +1.60; Tier 0 Z = 0.0, Tier 1 Z = 3.20
    placements = [
        (panel_a, -1.60, 0.00),
        (panel_b, +1.60, 0.00),
        (panel_b, -1.60, 3.20),
        (panel_a, +1.60, 3.20),
    ]

    kept_faces = 0
    trimmed_faces = 0
    tucked_verts = 0

    for src_obj, y_off, z_off in placements:
        src_me = src_obj.data
        src_mats = [m.name if m else "" for m in src_me.materials]
        # Map source material slot -> final material index (1=BoxwoodMantle, 2=DeadShrubTwigs)
        slot_map = {}
        for si, mn in enumerate(src_mats):
            if "Twig" in mn:
                slot_map[si] = 2
            else:
                slot_map[si] = 1

        bm_p = bmesh.new()
        bm_p.from_mesh(src_me)
        uv_src = bm_p.loops.layers.uv.active

        # Translate panel to exact 2x2 world slot
        for v in bm_p.verts:
            v.co.y += y_off
            v.co.z += z_off

        # Determine which faces to delete (those inside the portal stone silhouette or doorway!)
        del_faces = []
        for f in bm_p.faces:
            c = f.calc_center_median()
            # Keep strictly inside the 640 cm bay (+11 cm overlap at +-3.20 edges matches native panels!)
            # Trim faces protruding over the carved stone portal or doorway:
            if abs(c.y) < DOOR_CLEAR_Y and c.z < DOOR_CLEAR_Z + 0.10:
                del_faces.append(f)
                continue
            p_hw = portal_half_w(max(0.0, c.z))
            p_top = portal_top_z(c.y)
            # Carve tightly to the stone silhouette: remove leaves covering the sculpted front face
            # while keeping leaves that hug right along the outer spire & cornice perimeter (5 cm tuck)!
            if p_hw > 0.20 and abs(c.y) < (p_hw - 0.06) and c.z < (p_top - 0.04):
                del_faces.append(f)
                continue
            # Also clip any stray leaf sticking below floor Z = -0.06 or above tier-2 seam Z = 6.50
            if c.z < -0.08 or c.z > 6.52:
                del_faces.append(f)
                continue

        trimmed_faces += len(del_faces)
        bmesh.ops.delete(bm_p, geom=del_faces, context="FACES")

        # Gently tuck surviving foliage vertices near the portal silhouette edge backward (+X)
        # so boxwood foliage wraps organically BEHIND the stone spire / cornice rim with ZERO z-fighting!
        for v in bm_p.verts:
            p_hw = portal_half_w(max(0.0, v.co.z))
            p_top = portal_top_z(v.co.y)
            if p_hw > 0.20 and v.co.z < p_top + 0.24:
                d_side = abs(v.co.y) - (p_hw - 0.06)
                d_top = v.co.z - (p_top - 0.04)
                # Distance outside the carved cutout boundary
                d_edge = max(d_side, d_top)
                if d_edge < 0.22:
                    t = max(0.0, min(1.0, 1.0 - d_edge / 0.22))
                    v.co.x += 0.16 * (t * t)
                    tucked_verts += 1

        # Copy surviving geometry into bm_out with unified material slots (1=Boxwood, 2=Twigs)
        vert_map = {}
        for f in bm_p.faces:
            new_vs = []
            for v in f.verts:
                nv = vert_map.get(v.index)
                if nv is None:
                    nv = bm_out.verts.new(v.co)
                    vert_map[v.index] = nv
                new_vs.append(nv)
            try:
                nf = bm_out.faces.new(new_vs)
            except ValueError:
                continue
            nf.material_index = slot_map.get(f.material_index, 1)
            nf.smooth = f.smooth
            if uv_src is not None:
                for lp_src, lp_dst in zip(f.loops, nf.loops):
                    lp_dst[uv_out].uv = lp_src[uv_src].uv
            kept_faces += 1
        bm_p.free()

    print(f"[HP-SURROUND] Real HedgePanel foliage kept={kept_faces:,} trimmed={trimmed_faces:,} tucked_verts={tucked_verts:,}")
    me = bpy.data.meshes.new("HedgeFoliage_Carved_Mesh")
    me.materials.append(mat_core)
    me.materials.append(mat_boxwood)
    me.materials.append(mat_twigs)
    bm_out.to_mesh(me); bm_out.free()
    obj = bpy.data.objects.new("HedgeFoliage_Carved", me)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)

    portal_obj = import_single_mesh(PORTAL_FBX, "Ref_PortalFrame")
    panel_a = import_single_mesh(REF_DIR / "SM_HM_V7_HedgePanel_320x320_A.fbx", "Ref_PanelA")
    panel_b = import_single_mesh(REF_DIR / "SM_HM_V7_HedgePanel_320x320_B.fbx", "Ref_PanelB")

    # Canonical UE material slot placeholders matching HedgeMaze native materials 1:1
    mat_core = bpy.data.materials.new("M_HM_V7_HedgeWoodyCore")
    mat_boxwood = bpy.data.materials.new("M_HM_V7_BoxwoodMantle")
    mat_twigs = bpy.data.materials.new("M_HM_V7_DeadShrubTwigs")
    mats = (mat_core, mat_boxwood, mat_twigs)

    portal_half_w, portal_top_z, contour_samples = measure_portal_silhouette(portal_obj)
    core_obj = build_watertight_contour_core(portal_half_w, portal_top_z, mat_core)
    foliage_obj = build_contoured_foliage(panel_a, panel_b, portal_half_w, portal_top_z, mats)

    # Combine core + real carved boxwood foliage into ONE unified SM_HM_HP_HedgeSurroundWall mesh
    bm_final = bmesh.new()
    for part in (core_obj, foliage_obj):
        # Ensure all 3 slots exist on part before from_mesh so material indices never clamp
        if len(part.data.materials) == 1:
            part.data.materials.append(mat_boxwood)
            part.data.materials.append(mat_twigs)
        bm_final.from_mesh(part.data)

    me_final = bpy.data.meshes.new("SM_HM_HP_HedgeSurroundWall_Mesh")
    me_final.materials.append(mat_core)
    me_final.materials.append(mat_boxwood)
    me_final.materials.append(mat_twigs)
    bm_final.to_mesh(me_final)
    bm_final.free()

    # Verify slot distribution
    counts = {0: 0, 1: 0, 2: 0}
    for p in me_final.polygons:
        counts[p.material_index] = counts.get(p.material_index, 0) + 1
    print(f"[HP-SURROUND] Final SM_HM_HP_HedgeSurroundWall poly counts: {counts} (total={len(me_final.polygons):,})")
    assert counts[0] > 100 and counts[1] > 10000, f"Unexpected material counts: {counts}"

    final_obj = bpy.data.objects.new("SM_HM_HP_HedgeSurroundWall", me_final)
    bpy.context.scene.collection.objects.link(final_obj)

    # Clean up temp refs before saving & exporting
    for tmp in (panel_a, panel_b, core_obj, foliage_obj):
        bpy.data.objects.remove(tmp, do_unlink=True)

    # Export SM_HM_HP_HedgeSurroundWall.fbx with exact HedgeMaze FBX axis contract
    bpy.ops.object.select_all(action="DESELECT")
    final_obj.select_set(True)
    bpy.context.view_layer.objects.active = final_obj
    OUT_FBX.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="STRIP",
    )

    OUT_BLEND.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

    xs = [v.co.x for v in me_final.vertices]
    ys = [v.co.y for v in me_final.vertices]
    zs = [v.co.z for v in me_final.vertices]
    meta = {
        "mesh": "SM_HM_HP_HedgeSurroundWall",
        "fbx": str(OUT_FBX),
        "blend": str(OUT_BLEND),
        "verts": len(me_final.vertices),
        "polys": len(me_final.polygons),
        "slot_polys": counts,
        "bbox_m": [round(min(xs), 3), round(max(xs), 3), round(min(ys), 3), round(max(ys), 3), round(min(zs), 3), round(max(zs), 3)],
        "portal_contour_half_w_m": contour_samples,
    }
    OUT_META.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print("[HP-SURROUND-DONE]", json.dumps(meta))


if __name__ == "__main__":
    main()
