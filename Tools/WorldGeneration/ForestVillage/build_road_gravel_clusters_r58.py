"""Blender 5.1 headless secondary development for RoadVerge-R58 Quixel Megascans gravel & curb stones.

Reads downloaded Fab Quixel glTF packs from:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58/Fab/
Outputs editable .blend + clean UE-ready FBX meshes + cluster-manifest.json to:
  F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58/Blender/

Secondary development crafted specifically for FPSGAME hill roads:
  1. 8 organic zero-dirt-skirt multi-pebble Gravel Scatter Clusters (SM_RoadGravelCluster_01..08),
     built from 4 distinct cool-grey/earthy Quixel stone packs (2 layouts per pack: road-edge ribbon
     clusters + loose shoulder scatter pockets, 10-16 stones each, compact 48-70 cm footprint,
     every stone resting flat-side-down and tucked -1.4..-1.9 cm below Z=0 for 0 floating on slopes!).
  2. 4 normalized, bottom-seated, LOD-friendly hero curb cobbles & mossy Nordic edge stones
     (SM_RoadCurb_GreyStone, SM_RoadCurb_FlintCobble, SM_RoadCurb_MossyNordicA, SM_RoadCurb_MossyNordicB).
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/RoadVerge-R58")
FAB_ROOT = SRC_ROOT / "Fab"
OUT_DIR = SRC_ROOT / "Blender"
FBX_DIR = OUT_DIR / "FBX"
OUT_DIR.mkdir(parents=True, exist_ok=True)
FBX_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 0.01  # 1 Blender unit = 1 cm (exact UE5 1:1!)


def world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return mn, mx, mx - mn


def normalize_mesh_cm(obj, target_max_xy_cm: float, target_tris: int):
    """Apply transforms, orient flattest side down (Z = shortest axis), scale to cm, seat bottom at Z=0, decimate cleanly."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Compute raw size in Blender units (note: scene scale_length=0.01, glTF importer imports meters -> 100 BU)
    mn, mx, sz = world_bbox(obj)
    # Orient shortest dimension along Z so stones rest naturally flat instead of balancing on narrow end
    dims = [(sz.x, 0), (sz.y, 1), (sz.z, 2)]
    dims.sort(key=lambda t: t[0])
    shortest_axis = dims[0][1]
    if shortest_axis == 0:
        obj.rotation_euler = Euler((0.0, math.pi * 0.5, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    elif shortest_axis == 1:
        obj.rotation_euler = Euler((math.pi * 0.5, 0.0, 0.0), "XYZ")
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    mn, mx, sz = world_bbox(obj)
    cur_xy = max(sz.x, sz.y, 1e-5)
    sf = target_max_xy_cm / cur_xy
    obj.scale = (sf, sf, sf)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Center XY and seat bottom Z=0 in mesh local vertices directly
    mn, mx, sz = world_bbox(obj)
    cx = 0.5 * (mn.x + mx.x)
    cy = 0.5 * (mn.y + mx.y)
    min_z = mn.z
    me = obj.data
    for v in me.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= min_z
    me.update()

    # Triangulate & cleanly decimate to target_tris while preserving UV seams
    cur_tris = sum(max(1, len(p.vertices) - 2) for p in me.polygons)
    if cur_tris > target_tris * 1.12:
        mod = obj.modifiers.new(name="Decimate", type="DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = max(0.06, min(0.95, float(target_tris) / float(cur_tris)))
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=mod.name)

    # Ensure single clean material slot (stripped — UE binds M_RoadGravelScan MI!)
    obj.data.materials.clear()
    # Smooth shading for organic pebbles
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def import_gltf_meshes(role: str):
    folder = FAB_ROOT / role
    gltfs = [p for p in sorted(folder.glob("*.gltf")) if "billboard" not in p.name.lower()]
    if not gltfs:
        gltfs = [p for p in sorted(folder.rglob("*.gltf")) if "billboard" not in p.name.lower()]
    if not gltfs:
        raise FileNotFoundError(f"No glTF found for {role} in {folder}")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(gltfs[0]))
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    # Remove any non-mesh empties created by glTF import (after baking world transform onto meshes!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in added:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
    for o in list(bpy.data.objects):
        if o not in before and o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    added.sort(key=lambda o: o.name)
    return added


def paint_stone_vcol(obj, z_ground_cm: float, z_clear_cm: float, mud_strength: float, tone_seed: float):
    """Bake per-corner linear VertexColor (R=ground exposure height, G=mud coat intensity, B=per-stone tone seed)."""
    mesh = obj.data
    for attr in list(mesh.color_attributes):
        mesh.color_attributes.remove(attr)
    col_attr = mesh.color_attributes.new(name="Col", type="BYTE_COLOR", domain="CORNER")
    mesh.color_attributes.active_color = col_attr
    mesh.color_attributes.render_color_index = 0

    span = max(1.0, float(z_clear_cm - z_ground_cm))
    g_val = max(0.0, min(1.0, float(mud_strength)))
    b_val = max(0.0, min(1.0, float(tone_seed)))
    verts = mesh.vertices
    data = col_attr.data
    for loop_i, loop in enumerate(mesh.loops):
        co = verts[loop.vertex_index].co
        # Organic micro-undulation on mud line so burial collar never looks like a flat painted stripe
        wobble = 0.45 * math.sin(co.x * 0.28 + co.y * 0.22 + b_val * 6.283)
        h_norm = max(0.0, min(1.0, (co.z + wobble - z_ground_cm) / span))
        data[loop_i].color = (h_norm, g_val, b_val, 1.0)


def build_cluster(
    name: str,
    stone_protos: list,
    rng: random.Random,
    n_stones: int,
    rx_cm: float,
    ry_cm: float,
    stone_xy_range_cm: tuple[float, float],
):
    """Scatter & micro-pile n_stones real Quixel pebbles with 3-tier deep burial & per-stone mud/tone vertex colors."""
    placed = []  # (x, y, radius_cm, is_anchor)
    pieces = []

    # Sort target diameters large-to-small so anchor stones seat first and fine pebbles nest/pile around them!
    radii_targets = []
    lo_d, hi_d = stone_xy_range_cm
    for i in range(n_stones):
        t = i / max(1, n_stones - 1)
        # Power-law gravel size distribution: a few 10-14.5cm anchor cobbles, dense 3-8.5cm road pebbles!
        diam = lo_d + (hi_d - lo_d) * ((1.0 - t) ** 1.90) * rng.uniform(0.86, 1.14)
        diam = max(lo_d * 0.82, min(hi_d * 1.10, diam))
        radii_targets.append(diam)

    n_anchors = min(5, max(3, n_stones // 8))
    anchors = []

    for idx, target_diam in enumerate(radii_targets):
        proto = stone_protos[rng.randrange(len(stone_protos))]
        _, _, psz = world_bbox(proto)
        proto_xy = max(psz.x, psz.y, 1e-4)
        sc = target_diam / proto_xy
        stone_r = 0.50 * target_diam
        is_anchor = idx < n_anchors
        # ~36% of medium/small pebbles actively nest/pile against buried anchor stones (natural shoulder banking!)
        nest_near_anchor = (not is_anchor) and bool(anchors) and (rng.random() < 0.38)

        chosen = None
        for attempt in range(120):
            if is_anchor:
                # Anchor stones sit along the slightly denser shoulder backbone (y biased slightly +)
                u = rng.random() ** 0.65
                ang = rng.uniform(0.0, 2.0 * math.pi)
                px = math.cos(ang) * rx_cm * 0.82 * u
                py = math.sin(ang) * ry_cm * 0.62 * u + ry_cm * 0.14
                min_sep_mul = 0.82 if attempt < 60 else 0.68
            elif nest_near_anchor and attempt < 75:
                # Micro-pile / nest tightly beside an anchor stone (rain-washed & wheel-pushed banking!)
                ax, ay, ar = anchors[rng.randrange(len(anchors))]
                ang = rng.uniform(0.0, 2.0 * math.pi)
                dist = (ar + stone_r) * rng.uniform(0.68, 1.45)
                px = ax + math.cos(ang) * dist
                py = ay + math.sin(ang) * dist
                min_sep_mul = 0.54 if attempt < 45 else 0.44
            else:
                # Organic asymmetric drift: denser along backbone, feathering looser onto road-facing apron
                u = rng.random() ** 0.76
                ang = rng.uniform(0.0, 2.0 * math.pi)
                px = math.cos(ang) * rx_cm * u + rng.uniform(-3.5, 3.5)
                py = math.sin(ang) * ry_cm * u + rng.uniform(-2.5, 3.5)
                min_sep_mul = 0.70 if attempt < 60 else 0.54

            ok = True
            for ox, oy, orad, _ in placed:
                if math.hypot(px - ox, py - oy) < (stone_r + orad) * min_sep_mul:
                    ok = False
                    break
            if ok:
                chosen = (px, py)
                break
        if chosen is None:
            continue

        px, py = chosen
        placed.append((px, py, stone_r, is_anchor))
        if is_anchor:
            anchors.append((px, py, stone_r))

        dup = proto.copy()
        dup.data = proto.data.copy()
        bpy.context.collection.objects.link(dup)

        # 3-Tier Natural Road-Compacted Embedding (mimics real damp gravel road: half pressed deep into mud!)
        tier_r = rng.random()
        if is_anchor:
            # Anchor cobbles: half-buried solidly into the shoulder bank
            embed_frac = rng.uniform(0.44, 0.58)
            z_flat = rng.uniform(0.66, 0.84)
            mud_coat = rng.uniform(0.66, 0.88)
        elif tier_r < 0.50:
            # Tier 1 (50%): Deeply pressed / mud-embedded pebbles — only upper 28-44% crown peeks out!
            embed_frac = rng.uniform(0.56, 0.72)
            z_flat = rng.uniform(0.54, 0.74)
            mud_coat = rng.uniform(0.76, 0.98)
        elif tier_r < 0.82:
            # Tier 2 (32%): Half-buried packed shoulder stones
            embed_frac = rng.uniform(0.42, 0.56)
            z_flat = rng.uniform(0.66, 0.84)
            mud_coat = rng.uniform(0.56, 0.78)
        else:
            # Tier 3 (18%): Looser surface-resting accent pebbles & leaning pile pieces
            embed_frac = rng.uniform(0.28, 0.40)
            z_flat = rng.uniform(0.74, 0.94)
            mud_coat = rng.uniform(0.32, 0.54)

        sx = sc * rng.uniform(0.90, 1.10)
        sy = sc * rng.uniform(0.90, 1.10)
        sz = sc * z_flat
        dup.scale = (sx, sy, sz)

        yaw = rng.uniform(0.0, 2.0 * math.pi)
        tilt_max = 16.0 if nest_near_anchor else 11.0
        pitch = math.radians(rng.uniform(-tilt_max, tilt_max))
        roll = math.radians(rng.uniform(-tilt_max, tilt_max))
        dup.rotation_euler = Euler((roll, pitch, yaw), "XYZ")
        dup.location = (px, py, 0.0)

        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        # Seat deeply into Z=0 plane; leaning nested pebbles can sit +0.4..+1.1cm higher on piled shoulders!
        mn, mx, s_now = world_bbox(dup)
        sink_cm = max(1.3, s_now.z * embed_frac)
        if nest_near_anchor and tier_r >= 0.74:
            sink_cm = max(0.8, sink_cm - rng.uniform(0.4, 1.1))
        dup.location.z = -mn.z - sink_cm
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

        # Bake exact ground-plane height mask (R), mud coat intensity (G), and per-pebble random tone (B)!
        mn2, mx2, _ = world_bbox(dup)
        exposed_h = max(1.6, mx2.z)
        z_clear = min(4.6, max(1.9, exposed_h * 0.92))
        paint_stone_vcol(dup, z_ground_cm=0.15, z_clear_cm=z_clear, mud_strength=mud_coat, tone_seed=rng.random())
        pieces.append(dup)

    if not pieces:
        raise RuntimeError(f"Failed placing stones for cluster {name}")

    # Join all pebbles into 1 lean StaticMesh (preserves per-stone baked Col vertex colors!)
    bpy.ops.object.select_all(action="DESELECT")
    for p in pieces:
        p.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = name
    merged.data.name = name

    mn, mx, sz = world_bbox(merged)
    tris = sum(max(1, len(p.vertices) - 2) for p in merged.data.polygons)
    return merged, {
        "name": name,
        "stone_count": len(pieces),
        "triangles": tris,
        "size_cm": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)],
        "min_cm": [round(mn.x, 2), round(mn.y, 2), round(mn.z, 2)],
        "max_cm": [round(mx.x, 2), round(mx.y, 2), round(mx.z, 2)],
    }


def export_fbx(obj, fbx_path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_path),
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_ALL",
        axis_forward="-Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        colors_type="LINEAR",
        path_mode="STRIP",
    )


def main():
    clear_scene()
    manifest_items = []
    exported_objs = []

    # 1. Build 8 deep-embedded, micro-piled multi-pebble Gravel Scatter Aprons (32-44 real Quixel stones each!)
    cluster_specs = [
        # (pack_role, cluster_name, seed, n_stones, rx_cm, ry_cm, diam_range_cm, per_stone_tris, sub_role)
        ("gravel_pebbles_pack_e", "SM_RoadGravelCluster_01", 5801, 42, 66.0, 36.0, (2.6, 13.8), 76, "rock_gravel_cluster"),
        ("gravel_pebbles_pack_e", "SM_RoadGravelCluster_02", 5802, 34, 54.0, 32.0, (2.4, 10.2), 74, "rock_gravel_fine"),
        ("gravel_small_stones",   "SM_RoadGravelCluster_03", 5803, 44, 68.0, 36.0, (2.4, 11.4), 72, "rock_gravel_fine"),
        ("gravel_small_stones",   "SM_RoadGravelCluster_04", 5804, 34, 52.0, 30.0, (2.2,  9.2), 70, "rock_gravel_fine"),
        ("gravel_jagged_pack",    "SM_RoadGravelCluster_05", 5805, 40, 66.0, 36.0, (2.8, 14.5), 78, "rock_gravel_cluster"),
        ("gravel_jagged_pack",    "SM_RoadGravelCluster_06", 5806, 32, 54.0, 30.0, (2.6, 11.2), 74, "rock_gravel_cluster"),
        ("gravel_stones_mix",     "SM_RoadGravelCluster_07", 5807, 42, 68.0, 38.0, (2.8, 14.2), 76, "rock_gravel_cluster"),
        ("gravel_stones_mix",     "SM_RoadGravelCluster_08", 5808, 34, 54.0, 32.0, (2.4, 10.6), 74, "rock_gravel_fine"),
    ]

    packs_seen = {}
    for pack_role, cname, seed, n_st, rx, ry, drange, st_tris, sub_role in cluster_specs:
        if pack_role not in packs_seen:
            raw_objs = import_gltf_meshes(pack_role)
            protos = []
            for i, o in enumerate(raw_objs):
                normalize_mesh_cm(o, target_max_xy_cm=10.0, target_tris=st_tris)
                o.name = f"_proto_{pack_role}_{i}"
                protos.append(o)
            packs_seen[pack_role] = protos

        rng = random.Random(seed)
        obj, info = build_cluster(cname, packs_seen[pack_role], rng, n_st, rx, ry, drange)
        fbx_path = FBX_DIR / f"{cname}.fbx"
        export_fbx(obj, fbx_path)
        info["source_role"] = pack_role
        info["road_role"] = sub_role
        info["fbx"] = str(fbx_path)
        manifest_items.append(info)
        exported_objs.append(obj)
        print(
            f"[CLUSTER] {cname:26s} | src={pack_role:22s} | stones={info['stone_count']:2d} | "
            f"tris={info['triangles']:4d} | size_cm={info['size_cm']} | minZ={info['min_cm'][2]}",
            flush=True,
        )

    # Remove prototype templates before hero curb stones
    for protos in packs_seen.values():
        for p in protos:
            bpy.data.objects.remove(p, do_unlink=True)

    # 2. Build 4 deep-embedded hero road-edge cobbles & mossy Nordic curb stones with mud-skirt vertex colors!
    hero_specs = [
        # (pack_role, mesh_name, target_xy_cm, target_tris, sub_role, embed_frac, mud_coat)
        ("curb_stone_grey",         "SM_RoadCurb_GreyStone",     22.0, 750,  "rock_curb_cobble", 0.36, 0.72),
        ("curb_cobble_flint",       "SM_RoadCurb_FlintCobble",   19.0, 750,  "rock_curb_cobble", 0.38, 0.74),
        ("curb_mossy_nordic_01",    "SM_RoadCurb_MossyNordicA",  38.0, 1100, "rock_curb_mossy",  0.34, 0.78),
        ("curb_mossy_nordic_small", "SM_RoadCurb_MossyNordicB",  34.0, 1000, "rock_curb_mossy",  0.34, 0.78),
    ]
    for h_i, (pack_role, mname, target_xy, target_tris, sub_role, emb_f, mud_c) in enumerate(hero_specs):
        raw_objs = import_gltf_meshes(pack_role)
        obj = raw_objs[0]
        for extra in raw_objs[1:]:
            bpy.data.objects.remove(extra, do_unlink=True)
        normalize_mesh_cm(obj, target_max_xy_cm=target_xy, target_tris=target_tris)
        # Embed lower ~34-38% below Z=0 so hero curb stones sit solidly rooted in the earth like tree bases!
        mn0, mx0, sz0 = world_bbox(obj)
        sink = max(2.2, sz0.z * emb_f)
        obj.location.z = -mn0.z - sink
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
        mn, mx, sz = world_bbox(obj)
        paint_stone_vcol(obj, z_ground_cm=0.2, z_clear_cm=max(4.5, mx.z * 0.78), mud_strength=mud_c, tone_seed=0.22 + 0.21 * h_i)
        obj.name = mname
        obj.data.name = mname
        tris = sum(max(1, len(p.vertices) - 2) for p in obj.data.polygons)
        fbx_path = FBX_DIR / f"{mname}.fbx"
        export_fbx(obj, fbx_path)
        info = {
            "name": mname,
            "stone_count": 1,
            "triangles": tris,
            "size_cm": [round(sz.x, 2), round(sz.y, 2), round(sz.z, 2)],
            "min_cm": [round(mn.x, 2), round(mn.y, 2), round(mn.z, 2)],
            "max_cm": [round(mx.x, 2), round(mx.y, 2), round(mx.z, 2)],
            "source_role": pack_role,
            "road_role": sub_role,
            "fbx": str(fbx_path),
        }
        manifest_items.append(info)
        exported_objs.append(obj)
        print(
            f"[CURB-STONE] {mname:26s} | src={pack_role:24s} | tris={tris:4d} | size_cm={info['size_cm']}",
            flush=True,
        )

    # Arrange nicely in the editable .blend file for visual inspection if opened later
    for idx, obj in enumerate(exported_objs):
        r, c = divmod(idx, 4)
        obj.location = (c * 110.0, r * 110.0, 0.0)

    blend_path = OUT_DIR / "RoadGravelClusters_R58.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    manifest = {
        "batch": "RoadVerge-R58",
        "blend_file": str(blend_path),
        "count": len(manifest_items),
        "meshes": manifest_items,
    }
    (OUT_DIR / "cluster-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"BLENDER_ROAD_GRAVEL_R58_OK: {len(manifest_items)} meshes -> {blend_path}")


if __name__ == "__main__":
    main()
