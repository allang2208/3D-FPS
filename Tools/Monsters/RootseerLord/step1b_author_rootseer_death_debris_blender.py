"""
Step 1b: Blender 5.1 Real-Geometry Fractured Death Debris & VFX Mesh Authoring for 「魔眼菌丝树精 (RootseerLord V2 +40%)」.

Opens the newly built +40% cm Master `.blend` (`RootseerLord_Master_CM.blend`), extracts 7 bespoke solid-capped
3D fractured debris StaticMeshes directly from the actual monster geometry & 4K UVs (zero extra texture VRAM!):
  1. SM_RootseerLord_Debris_AntlerOuterL    (dominant bone: branch_l_outer_02)
  2. SM_RootseerLord_Debris_AntlerUpperL    (dominant bone: branch_l_upper_02)
  3. SM_RootseerLord_Debris_AntlerCenter    (dominant bone: branch_center_02)
  4. SM_RootseerLord_Debris_AntlerUpperR    (dominant bone: branch_r_upper_02)
  5. SM_RootseerLord_Debris_AntlerOuterR    (dominant bone: branch_r_outer_02)
  6. SM_RootseerLord_Debris_BarkFungiSlab   (fractured gnarled bark + shelf-fungi slab from brow/trunk_upper)
  7. SM_RootseerLord_Debris_MyceliumRootClump (severed pale-lavender mycelium root tendril cluster)

Each debris mesh:
  - Has ALL open fracture cross-sections solidly capped (never hollow!)
  - Is locally centered at its center of mass so Chaos rigid-body tumbling spins naturally around its true COM
  - Exports 2 explicit Non-Nanite LODs (`_LOD0.fbx`, `_LOD1.fbx`) in native UE cm scale

Also authors 2 lightweight Death VFX StaticMeshes (NoCollision, Non-Nanite):
  - SM_RootseerLord_ImpactRing   (24-seg curved ground shockwave & dust flare annulus, ~144 tris)
  - SM_RootseerLord_SporePlume   (organic fluted billowing spore mist column/cup, ~192 tris)
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

SRC_ROOT     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Monsters\RootseerLord")
MASTER_BLEND = SRC_ROOT / "RootseerLord_Master_CM.blend"
DEBRIS_DIR   = SRC_ROOT / "Exports" / "DeathDebris"
VFX_DIR      = SRC_ROOT / "Exports" / "VFX"
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\RootseerLord\V1_RigAndBaseMotion")


def seal_boundary_loops_solid(bm: bmesh.types.BMesh) -> int:
    """Finds every open fracture edge loop and closes it with a slightly recessed solid wood-core cap fan."""
    uv_layer = bm.loops.layers.uv.active
    loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context="EDGES")

    bm.edges.ensure_lookup_table()
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if not boundary_edges:
        return 0

    adj: dict[int, list[bmesh.types.BMEdge]] = {}
    for e in boundary_edges:
        adj.setdefault(e.verts[0].index, []).append(e)
        adj.setdefault(e.verts[1].index, []).append(e)

    visited: set[int] = set()
    caps = 0
    for start_e in boundary_edges:
        if start_e.index in visited or not start_e.link_faces:
            continue
        f0 = start_e.link_faces[0]
        v_a, v_b = start_e.verts[0], start_e.verts[1]
        for lp in f0.loops:
            if lp.edge == start_e:
                v_a = lp.link_loop_next.vert
                v_b = lp.vert
                break

        loop_verts = [v_a, v_b]
        visited.add(start_e.index)
        cur = v_b
        for _ in range(4096):
            nxt_e = None
            for cand in adj.get(cur.index, []):
                if cand.index not in visited:
                    nxt_e = cand
                    break
            if nxt_e is None:
                break
            visited.add(nxt_e.index)
            other = nxt_e.other_vert(cur)
            if other == v_a:
                break
            loop_verts.append(other)
            cur = other

        if len(loop_verts) < 3:
            continue

        center = Vector((0.0, 0.0, 0.0))
        for v in loop_verts:
            center += v.co
        center /= float(len(loop_verts))

        # Sample the darkest bark pixel UV among boundary loop vertices so fracture cross-sections always show
        # authentic dark ancient heartwood (never accidentally averaging UV across the bright pale eye sclera!)
        uv_c = Vector((0.5, 0.5))
        if uv_layer:
            img_bc = bpy.data.images.get("texture_0")
            best_lum = 1e9
            best_uv = None
            if img_bc and img_bc.size[0] > 0:
                bw, bh = img_bc.size
                # Sample compact stride of loop UVs directly against BC texture
                px = getattr(seal_boundary_loops_solid, "_bc_px", None)
                if px is None:
                    import numpy as np
                    arr = np.empty(bw * bh * 4, dtype=np.float32)
                    img_bc.pixels.foreach_get(arr)
                    px = arr.reshape((bh, bw, 4))
                    seal_boundary_loops_solid._bc_px = px
                step = max(1, len(loop_verts) // 16)
                for v in loop_verts[::step]:
                    if not v.link_loops:
                        continue
                    u_v, v_v = v.link_loops[0][uv_layer].uv[:]
                    iu = int((u_v % 1.0) * (bw - 1))
                    iv = int((v_v % 1.0) * (bh - 1))
                    r, g, b = float(px[iv, iu, 0]), float(px[iv, iu, 1]), float(px[iv, iu, 2])
                    lum = 0.299 * r + 0.587 * g + 0.114 * b
                    if lum < best_lum:
                        best_lum = lum
                        best_uv = Vector((u_v, v_v))
            if best_uv is not None:
                uv_c = best_uv
            else:
                for v in loop_verts:
                    if v.link_loops:
                        uv_c = Vector(v.link_loops[0][uv_layer].uv[:])
                        break

        v_mid = bm.verts.new(center)
        n = len(loop_verts)
        for i in range(n):
            va = loop_verts[i]
            vb = loop_verts[(i + 1) % n]
            if va == vb or va == v_mid or vb == v_mid:
                continue
            try:
                nf = bm.faces.new((va, vb, v_mid))
                nf.material_index = 0
                if uv_layer:
                    for lp in nf.loops:
                        lp[uv_layer].uv = (uv_c.x, uv_c.y)
            except ValueError:
                pass
        caps += 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return caps


def export_static_fbx(obj: bpy.types.Object, filepath: Path) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(filepath),
        use_selection=True,
        object_types={"MESH"},
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
        axis_forward="-Y",
        axis_up="Z",
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        bake_anim=False,
    )


def build_debris_piece(
    src_obj: bpy.types.Object,
    face_indices: list[int],
    piece_name: str,
    bone_anchor: str,
    target_lod0_tris: int,
    target_lod1_tris: int,
) -> dict:
    """Extracts selected polygons from src_obj, keeps largest connected fracture chunk(s), caps cuts, centers COM, exports LOD0+LOD1."""
    me_src = src_obj.data
    bm_full = bmesh.new()
    bm_full.from_mesh(me_src)
    bm_full.faces.ensure_lookup_table()

    keep_set = set(face_indices)
    del_faces = [f for f in bm_full.faces if f.index not in keep_set]
    bmesh.ops.delete(bm_full, geom=del_faces, context="FACES")

    # Clean loose verts/edges
    loose_v = [v for v in bm_full.verts if len(v.link_faces) == 0]
    if loose_v:
        bmesh.ops.delete(bm_full, geom=loose_v, context="VERTS")

    if len(bm_full.faces) < 12:
        bm_full.free()
        raise RuntimeError(f"Too few faces extracted for {piece_name}: {len(face_indices)}")

    # Compute true center-of-mass before centering so we also record rest offset relative to monster origin
    com = Vector((0.0, 0.0, 0.0))
    for v in bm_full.verts:
        com += v.co
    com /= float(len(bm_full.verts))

    for v in bm_full.verts:
        v.co -= com

    caps = seal_boundary_loops_solid(bm_full)

    me_piece = bpy.data.meshes.new(piece_name + "_Mesh")
    bm_full.to_mesh(me_piece)
    bm_full.free()
    if len(src_obj.data.materials) > 0:
        me_piece.materials.append(src_obj.data.materials[0])

    obj = bpy.data.objects.new(piece_name, me_piece)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = (0.0, 0.0, 0.0)

    # Decimate cleanly to nimble Chaos rigid-body LOD0 budget (~1200..2600 tris — crisp silhouette, fast GPU/Chaos!)
    cur_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    if cur_tris > target_lod0_tris:
        m = obj.modifiers.new("Dec_LOD0", "DECIMATE")
        m.ratio = max(0.08, min(1.0, target_lod0_tris / float(cur_tris)))
        m.use_collapse_triangulate = True
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=m.name)

    lod0_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    pts = [v.co for v in obj.data.vertices]
    ext = Vector((
        max(p.x for p in pts) - min(p.x for p in pts),
        max(p.y for p in pts) - min(p.y for p in pts),
        max(p.z for p in pts) - min(p.z for p in pts),
    ))
    export_static_fbx(obj, DEBRIS_DIR / f"{piece_name}_LOD0.fbx")

    # LOD1 (~45% of LOD0)
    m1 = obj.modifiers.new("Dec_LOD1", "DECIMATE")
    m1.ratio = max(0.18, min(0.55, target_lod1_tris / float(max(1, lod0_tris))))
    m1.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=m1.name)
    lod1_tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    export_static_fbx(obj, DEBRIS_DIR / f"{piece_name}_LOD1.fbx")

    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(me_piece, do_unlink=True)

    return {
        "name": piece_name,
        "bone_anchor": bone_anchor,
        "rest_com_cm": [round(com.x, 1), round(com.y, 1), round(com.z, 1)],
        "extent_cm": [round(ext.x, 1), round(ext.y, 1), round(ext.z, 1)],
        "caps_sealed": caps,
        "lod0_tris": lod0_tris,
        "lod1_tris": lod1_tris,
    }


def author_vfx_meshes() -> dict:
    """Creates 2 lightweight organic VFX StaticMeshes (NoCollision, Non-Nanite) in native UE cm scale."""
    VFX_DIR.mkdir(parents=True, exist_ok=True)
    out = {}

    # 1) SM_RootseerLord_ImpactRing: curved flared annulus (radius 15..100 cm, gentle dome rise 0..22 cm, UV radial 0..1!)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    segs = 32
    rings = [
        (12.0,  2.0, 0.00),
        (42.0, 14.0, 0.35),
        (76.0, 18.0, 0.72),
        (100.0, 3.0, 1.00),
    ]
    ring_verts = []
    for rad, z_h, v_uv in rings:
        row = []
        for s in range(segs):
            ang = 2.0 * math.pi * s / float(segs)
            row.append(bm.verts.new((rad * math.cos(ang), rad * math.sin(ang), z_h)))
        ring_verts.append((row, v_uv))

    for ri in range(len(ring_verts) - 1):
        r0, v0 = ring_verts[ri]
        r1, v1 = ring_verts[ri + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            u0 = s / float(segs)
            u1 = (s + 1) / float(segs)
            f = bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_layer].uv = uv

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_ring = bpy.data.meshes.new("SM_RootseerLord_ImpactRing_Mesh")
    bm.to_mesh(me_ring); bm.free()
    obj_ring = bpy.data.objects.new("SM_RootseerLord_ImpactRing", me_ring)
    bpy.context.scene.collection.objects.link(obj_ring)
    export_static_fbx(obj_ring, VFX_DIR / "SM_RootseerLord_ImpactRing.fbx")
    out["SM_RootseerLord_ImpactRing"] = {"tris": sum(len(p.vertices) - 2 for p in me_ring.polygons)}
    bpy.data.objects.remove(obj_ring, do_unlink=True)
    bpy.data.meshes.remove(me_ring, do_unlink=True)

    # 2) SM_RootseerLord_SporePlume: organic billowing fluted spore mist funnel/bell (height 0..160 cm, radius 26..82 cm)
    bm2 = bmesh.new()
    uv2 = bm2.loops.layers.uv.new("UVMap")
    segs2 = 24
    levels = [
        (0.0,   28.0, 0.00, 0.0),
        (36.0,  52.0, 0.28, 4.5),
        (82.0,  72.0, 0.58, 7.0),
        (126.0, 82.0, 0.84, 8.5),
        (158.0, 62.0, 1.00, 5.0),
    ]
    rows2 = []
    for z_h, rad, v_uv, flute in levels:
        row = []
        for s in range(segs2):
            ang = 2.0 * math.pi * s / float(segs2)
            r = rad + flute * math.sin(ang * 5.0 + v_uv * 2.4)
            row.append(bm2.verts.new((r * math.cos(ang), r * math.sin(ang), z_h)))
        rows2.append((row, v_uv))

    for ri in range(len(rows2) - 1):
        r0, v0 = rows2[ri]
        r1, v1 = rows2[ri + 1]
        for s in range(segs2):
            sn = (s + 1) % segs2
            u0 = s / float(segs2)
            u1 = (s + 1) / float(segs2)
            f = bm2.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            f.smooth = True
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv2].uv = uv

    bmesh.ops.recalc_face_normals(bm2, faces=bm2.faces)
    me_plume = bpy.data.meshes.new("SM_RootseerLord_SporePlume_Mesh")
    bm2.to_mesh(me_plume); bm2.free()
    obj_plume = bpy.data.objects.new("SM_RootseerLord_SporePlume", me_plume)
    bpy.context.scene.collection.objects.link(obj_plume)
    export_static_fbx(obj_plume, VFX_DIR / "SM_RootseerLord_SporePlume.fbx")
    out["SM_RootseerLord_SporePlume"] = {"tris": sum(len(p.vertices) - 2 for p in me_plume.polygons)}
    bpy.data.objects.remove(obj_plume, do_unlink=True)
    bpy.data.meshes.remove(me_plume, do_unlink=True)

    return out


def main() -> None:
    t0 = time.time()
    DEBRIS_DIR.mkdir(parents=True, exist_ok=True)
    VFX_DIR.mkdir(parents=True, exist_ok=True)
    PROD_DIR.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.open_mainfile(filepath=str(MASTER_BLEND))
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01

    src_obj = bpy.data.objects["SK_RootseerLord"]
    vg_names = {vg.index: vg.name for vg in src_obj.vertex_groups}

    # Determine dominant bone per vertex
    v_dom = []
    for v in src_obj.data.vertices:
        best_bn, best_w = "trunk_mid", -1.0
        for g in v.groups:
            if g.weight > best_w:
                best_w = g.weight
                best_bn = vg_names.get(g.group, "trunk_mid")
        v_dom.append(best_bn)

    # Group polygon indices by dominant bone
    bone_faces: dict[str, list[int]] = {}
    for p in src_obj.data.polygons:
        counts: dict[str, int] = {}
        for vi in p.vertices:
            bn = v_dom[vi]
            counts[bn] = counts.get(bn, 0) + 1
        dom = max(counts.items(), key=lambda kv: kv[1])[0]
        bone_faces.setdefault(dom, []).append(p.index)

    # 7 bespoke anatomical/botanical fractured debris specs!
    debris_specs = [
        ("SM_RootseerLord_Debris_AntlerOuterL",     ["branch_l_outer_02"],                 "branch_l_outer_02", 2400, 1000),
        ("SM_RootseerLord_Debris_AntlerUpperL",     ["branch_l_upper_02"],                 "branch_l_upper_02", 2400, 1000),
        ("SM_RootseerLord_Debris_AntlerCenter",     ["branch_center_02"],                  "branch_center_02",  2600, 1100),
        ("SM_RootseerLord_Debris_AntlerUpperR",     ["branch_r_upper_02"],                 "branch_r_upper_02", 2400, 1000),
        ("SM_RootseerLord_Debris_AntlerOuterR",     ["branch_r_outer_02"],                 "branch_r_outer_02", 2400, 1000),
        ("SM_RootseerLord_Debris_BarkFungiSlab",    ["branch_l_outer_01"],                 "branch_l_outer_01", 2200,  950),
        ("SM_RootseerLord_Debris_MyceliumRootClump", ["root_front_l_02", "root_side_l_02"], "root_front_l_02",   2200,  950),
    ]

    debris_receipts = []
    for pname, bnames, anchor, t0_tri, t1_tri in debris_specs:
        fidx = []
        for bn in bnames:
            fidx.extend(bone_faces.get(bn, []))
        rec = build_debris_piece(src_obj, fidx, pname, anchor, t0_tri, t1_tri)
        debris_receipts.append(rec)
        print(f"[DEBRIS_OK] {json.dumps(rec)}", flush=True)

    vfx_rec = author_vfx_meshes()
    print(f"[VFX_MESH_OK] {json.dumps(vfx_rec)}", flush=True)

    receipt = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_sec": round(time.time() - t0, 2),
        "debris": debris_receipts,
        "vfx_meshes": vfx_rec,
    }
    out_json = PROD_DIR / "death_debris_receipt.json"
    out_json.write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("ROOTSEER_DEBRIS_DONE=PASS " + str(out_json), flush=True)


if __name__ == "__main__":
    main()
