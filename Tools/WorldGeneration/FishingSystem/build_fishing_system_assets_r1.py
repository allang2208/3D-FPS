"""Blender 5.1 Asset Pipeline for FPSGAME Fishing System (`FishingSystem-R1`).

Builds and visually verifies:
  1. `SK_FC_BambooFishingRod` (12-bone UE-ready skeletal mesh w/ subdivided blank,
     exact 360-deg rotating 6-spoke centerpin spool `rod_reel_spool`, rigid-attached guides,
     C2 smooth Gaussian-spline skinning, 3 LODs, reusing 4K `MI_FC_FishingRod_Bamboo_4K` +0 MB VRAM!)
     + Cycles 4-Panel Bend & Spool-Spin QA Sheet!
  2. `SM_FC_FishingBobber` (traditional hand-painted balsa + goose quill + brass ring + lead keel,
     2K PBR maps, waterline pivot at Z=0, crisp high-visibility scarlet/cream bands!)
  3. 3 new 60fps seamless trout animations on `SK_FC_RiverTrout_RigAnim_Master.blend`:
     - `AS_FC_RiverTrout_BiteNibble.fbx`  (60f / 1.00s) — curious nibble & pectoral hover
     - `AS_FC_RiverTrout_AirLeap.fbx`     (54f / 0.90s) — explosive breach + airborne C-arch shake
     - `AS_FC_RiverTrout_TiredFloat.fbx`  (96f / 1.60s) — 28-deg exhausted roll & gasping gill beats
     + Cycles 4-Panel New Fish Animations QA Sheet!
  4. 3 studio transparent backpack fish icons (`Content/ColdSteelData/Icons/Fishing/`):
     - `fish_stream_trout.png` (256x768, 1x3)
     - `fish_lake_trout.png`   (256x768, 1x3)
     - `fish_king_trout.png`   (256x768, 1x3)

Run:
  "E:\\Program Files\\Blender Foundation\\Blender 5.1\\blender.exe" --background --python D:/FPS3D/FPSGAME/Tools/WorldGeneration/FishingSystem/build_fishing_system_assets_r1.py
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import deque
from pathlib import Path

if "--stitch" not in sys.argv:
    import bmesh
    import bpy
    from mathutils import Euler, Matrix, Vector

PROJECT = Path("D:/FPS3D/FPSGAME")
OUT_SRC = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingSystem/R1_20261218")
OUT_FBX = OUT_SRC / "FBX"
OUT_BLEND = OUT_SRC / "Blend"
OUT_TEX = OUT_SRC / "Textures2K"
OUT_REVIEWS = Path("F:/FPSGAMEData/ArtReviews/FishingSystem/R1_20261218")
ART_DIR = Path("C:/Users/allan/.gemini/antigravity/brain/28fe8c03-20eb-4f09-83fd-6d3856470114")

R69_ROD_BLEND = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218/Blender/FishingRod_Bamboo_Pure4KPBR.blend")
R69_ROD_TEX = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R69_SceneRodHookPolish_20261218/Textures4K/FishingRod_Bamboo")
FISH_RIG_BLEND = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/FishingCabin/R5_M4Fish_RigAnim_20261218/Blender/SK_FC_RiverTrout_RigAnim_Master.blend")
ICON_OUT_DIR = PROJECT / "Content/ColdSteelData/Icons/Fishing"

for d in (OUT_SRC, OUT_FBX, OUT_BLEND, OUT_TEX, OUT_REVIEWS, ICON_OUT_DIR):
    d.mkdir(parents=True, exist_ok=True)


def setup_cycles(samples: int = 32, res_x: int = 960, res_y: int = 540, transparent: bool = False):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    use_gpu = False
    for btype in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = btype
            prefs.refresh_devices()
            devs = [d for d in prefs.devices if d.type == btype]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == btype)
                use_gpu = True
                break
        except Exception:
            pass
    sc.cycles.device = "GPU" if use_gpu else "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_y
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = transparent
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        sc.view_settings.look = "None"
    sc.view_settings.exposure = 0.05


def setup_studio_world_and_lights(center: Vector, radius: float = 1.2, bg_rgb=(0.06, 0.08, 0.11)):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("QAStudioWorld")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (bg_rgb[0], bg_rgb[1], bg_rgb[2], 1.0)
        bg.inputs["Strength"].default_value = 0.85

    specs = [
        ("Key",  center + Vector(( 1.6 * radius, -1.9 * radius,  1.6 * radius)), (1.00, 0.96, 0.90), 55.0 * radius * radius, 1.1 * radius),
        ("Fill", center + Vector((-1.9 * radius, -1.2 * radius,  0.9 * radius)), (0.76, 0.87, 1.00), 22.0 * radius * radius, 1.6 * radius),
        ("Rim",  center + Vector((-0.6 * radius,  2.0 * radius,  1.2 * radius)), (1.00, 0.93, 0.82), 34.0 * radius * radius, 0.9 * radius),
    ]
    for nm, pos, col, energy, sz in specs:
        ld = bpy.data.lights.new(nm, type="AREA")
        ld.color = col
        ld.energy = energy
        ld.size = sz
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = pos
        lo.rotation_euler = (center - pos).to_track_quat("-Z", "Y").to_euler()


def render_cam(cam_obj, eye: Vector, target: Vector, lens: float, out_path: Path):
    cam_obj.location = eye
    cam_obj.rotation_euler = (target - eye).to_track_quat("-Z", "Y").to_euler()
    cam_obj.data.lens = lens
    bpy.context.scene.camera = cam_obj
    bpy.context.scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def _find_connected_islands(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMVert]]:
    bm.verts.ensure_lookup_table()
    visited = set()
    islands = []
    for v in bm.verts:
        if v.index in visited:
            continue
        comp = []
        q = deque([v])
        visited.add(v.index)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for e in cur.link_edges:
                nb = e.other_vert(cur)
                if nb.index not in visited:
                    visited.add(nb.index)
                    q.append(nb)
        islands.append(comp)
    return islands


# ==============================================================================
# PART 1: 12-BONE C2-WEIGHTED SKELETAL FISHING ROD (`SK_FC_BambooFishingRod`)
# ==============================================================================
def build_rigged_fishing_rod_r1() -> dict:
    """Load R69 4K-UV Bamboo Fishing Rod, strip baked static straight line,
    subdivide bamboo internodes smoothly (~3.5 cm loops preserving UVs 100%),
    build 12-bone anatomical skeleton (including exact 360-deg rotating 6-spoke
    centerpin spool `rod_reel_spool`!), apply C2 smooth island-aware skinning,
    export SK + 3 LODs + Cycles 4-panel Bend/Spin QA!"""
    print("\n=== [PART 1] Building 12-Bone C2-Weighted SK_FC_BambooFishingRod ===", flush=True)
    assert R69_ROD_BLEND.is_file(), f"Missing R69 rod blend: {R69_ROD_BLEND}"
    bpy.ops.wm.open_mainfile(filepath=str(R69_ROD_BLEND))

    rod_obj = next((o for o in bpy.data.objects if o.type == "MESH" and "FishingRod" in o.name), None)
    if rod_obj is None:
        rod_obj = next(o for o in bpy.data.objects if o.type == "MESH")
    rod_obj.name = "SK_FC_BambooFishingRod"
    rod_obj.data.name = "SK_FC_BambooFishingRod_Mesh"

    # Ensure 4K packed textures resolve properly in Blender Cycles preview & match skeletal UE material name!
    if rod_obj.data.materials:
        mat = rod_obj.data.materials[0]
        mat.name = "MI_FC_FishingRod_Bamboo_Skel_4K"

    # 1A. Inspect islands & strip ONLY the baked static straight line (which runs reel -> all guides -> tip)
    bm = bmesh.new()
    bm.from_mesh(rod_obj.data)
    islands = _find_connected_islands(bm)
    removed_line_verts = 0
    for comp in islands:
        zs = [v.co.z for v in comp]
        xs = [v.co.x for v in comp]
        ys = [v.co.y for v in comp]
        span_z = max(zs) - min(zs)
        # Static braided line spans > 1.70 m continuously from reel (z~-0.08, x~0.09) to tip (z~1.98)!
        # Meanwhile each bamboo internode is <= 0.31 m long (centered on x=0, y=0).
        if span_z > 1.50 and max(xs) > 0.03:
            removed_line_verts += len(comp)
            bmesh.ops.delete(bm, geom=comp, context="VERTS")
    print(f"[ROD-RIG] Stripped static straight line island: removed_verts={removed_line_verts}", flush=True)

    # 1B. Subdivide ONLY long bamboo internode longitudinal edges (Z > 0.13 m, edge len > 0.042 m)
    #     so the 9 internodes get smooth ~3.5 cm cross-section loops for silky C2 elastic bending!
    long_edges = []
    for e in bm.edges:
        v0, v1 = e.verts[0].co, e.verts[1].co
        elen = (v1 - v0).length
        mid_z = 0.5 * (v0.z + v1.z)
        mid_r_xy = math.hypot(0.5 * (v0.x + v1.x), 0.5 * (v0.y + v1.y))
        if elen > 0.042 and mid_z > 0.13 and mid_r_xy < 0.016:
            long_edges.append(e)
    if long_edges:
        # cuts=5 turns each ~20 cm internode into 6 rings (~3.3 cm spacing) w/ exact linear UV interpolation!
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=5, use_grid_fill=False)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    bm.to_mesh(rod_obj.data)
    bm.free()
    rod_obj.data.update()
    print(f"[ROD-RIG] Subdivided bamboo blank cleanly: verts={len(rod_obj.data.vertices)} tris={len(rod_obj.data.polygons)}", flush=True)

    # 1C. Build 12-bone UE-ready anatomical skeleton!
    #     Exact coordinates from build_r69_scene_and_rod_polish.py:
    #       butt Z = -0.30 m, foregrip top Z = +0.140 m, tip Z = +1.980 m
    #       reel center = (+0.064, 0.0, -0.09708) m, axle along +Y (Blender `side = u x fwd = +Y`)!
    arm_data = bpy.data.armatures.new("SK_FC_BambooFishingRod_Skeleton")
    arm_obj = bpy.data.objects.new("Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_b(name: str, h, t, parent: str | None = None, conn: bool = False):
        b = eb.new(name)
        b.head = Vector(h)
        b.tail = Vector(t)
        b.roll = 0.0
        if parent:
            b.parent = eb[parent]
            b.use_connect = conn
        return b

    reel_c = Vector((0.064, 0.0, -0.09708))
    shaft_z = [0.140, 0.344, 0.548, 0.752, 0.956, 1.160, 1.364, 1.568, 1.772, 1.980]

    add_b("rod_root",        (0.0, 0.0, 0.0),         (0.0, 0.0, 0.08),                     None,             False)
    add_b("rod_handle",      (0.0, 0.0, -0.300),      (0.0, 0.0, 0.140),                    "rod_root",       False)
    add_b("rod_grip_r",      (0.0, 0.0,  0.045),      (0.0, 0.0, 0.125),                    "rod_handle",     False)
    add_b("rod_grip_l_cast", (0.0, 0.0, -0.205),      (0.0, 0.0, -0.135),                   "rod_handle",     False)
    add_b("rod_reel_spool",  reel_c,                  reel_c + Vector((0.0, 0.055, 0.0)),   "rod_handle",     False)
    crank_p = reel_c + Vector((0.0217, 0.032, 0.0227))
    add_b("rod_reel_crank",  crank_p,                 crank_p + Vector((0.0, 0.025, 0.0)),  "rod_reel_spool", False)

    shaft_names = []
    prev = "rod_handle"
    for i in range(len(shaft_z) - 1):
        bn = f"rod_shaft_{i + 1:02d}"
        shaft_names.append(bn)
        add_b(bn, (0.0, 0.0, shaft_z[i]), (0.0, 0.0, shaft_z[i + 1]), prev, conn=True)
        prev = bn
    # Leaf socket bone seated right at the tip-top agate guide eye center (+0.0084, 0, +1.980)!
    add_b("rod_tip", (0.0084, 0.0, 1.980), (0.0084, 0.0, 2.025), prev, conn=False)

    bpy.ops.object.mode_set(mode="OBJECT")

    # 1D. Precision Island-Aware C2 Smooth Skinning (max 4 bones/vert, zero guide distortion, 360-deg spool!)
    all_bones = ["rod_root", "rod_handle", "rod_grip_r", "rod_grip_l_cast", "rod_reel_spool", "rod_reel_crank"] + shaft_names + ["rod_tip"]
    vgroups = {bn: rod_obj.vertex_groups.new(name=bn) for bn in all_bones}

    # Joint centers along Z for smooth C2 Gaussian B-spline kernel weighting
    # Handle anchor at Z=0.08 anchors base rigidly so shaft_01 transitions cleanly out of cork foregrip!
    joint_anchors = [("rod_handle", 0.050)] + [
        (shaft_names[i], 0.5 * (shaft_z[i] + shaft_z[i + 1])) for i in range(len(shaft_names))
    ]
    seg_len = (shaft_z[-1] - shaft_z[0]) / len(shaft_names)  # ~0.2044 m
    sigma = 0.60 * seg_len

    def c2_shaft_weights(z: float) -> list[tuple[str, float]]:
        if z <= 0.135:
            return [("rod_handle", 1.0)]
        raw = []
        for bn, zc in joint_anchors:
            d = (z - zc) / sigma
            w = math.exp(-0.5 * d * d)
            if bn == "rod_handle" and z > 0.24:
                w = 0.0
            if w > 1e-4:
                raw.append((bn, w))
        # Clamp strictly to top 4 bone influences & normalize to 1.00000
        raw.sort(key=lambda kv: -kv[1])
        raw = raw[:4]
        tot = sum(w for _, w in raw)
        return [(bn, w / tot) for bn, w in raw]

    # Classify every connected mesh island cleanly!
    bm_w = bmesh.new()
    bm_w.from_mesh(rod_obj.data)
    islands_w = _find_connected_islands(bm_w)

    spool_island_count = 0
    spool_vert_count = 0
    guide_island_count = 0
    handle_island_count = 0
    blank_island_count = 0

    for comp in islands_w:
        v_ids = [v.index for v in comp]
        xs = [v.co.x for v in comp]
        ys = [v.co.y for v in comp]
        zs = [v.co.z for v in comp]
        cx, cy, cz = sum(xs) / len(xs), sum(ys) / len(ys), sum(zs) / len(zs)
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        min_z, max_z = min(zs), max(zs)
        span_z = max_z - min_z

        # Radial distance of island center and vertices from reel axle in XZ plane
        d_reel_c = math.hypot(cx - reel_c.x, cz - reel_c.z)
        r_xz_list = [math.hypot(v.co.x - reel_c.x, v.co.z - reel_c.z) for v in comp]
        max_r_xz = max(r_xz_list)
        min_r_xz = min(r_xz_list)

        if max_z < 0.158:
            # Handle + Reel region (below foregrip top): separate rotating centerpin spool vs fixed cage/handle!
            is_spool = False
            if max_x > 0.018 and d_reel_c < 0.052 and min_z > -0.155 and max_z < -0.040:
                # Exclude stationary parts:
                # - reel foot/stem: min_x < 0.025 and max_r_xz > 0.030 and abs(cy) < 0.009 and max_y < 0.011
                is_foot_or_stem = (min_x < 0.026 and abs(cy) < 0.008 and max_y < 0.011)
                # - backplate disc & rear drag knob: max_y < -0.0145
                is_backplate_or_drag = (max_y < -0.0140)
                # - central fixed axle spindle: max_r_xz < 0.0125 and min_y < -0.019
                is_fixed_axle = (max_r_xz < 0.0125 and min_y < -0.019)
                # - 4 outer cage spacer pillars: d_reel_c in [0.045, 0.051] and (max_y - min_y) > 0.030
                is_cage_pillar = (0.044 <= d_reel_c <= 0.051 and (max_y - min_y) > 0.028)
                # - front outer cage guard ring: min_y > 0.0155 and min_r_xz > 0.044
                is_front_cage_ring = (min_y > 0.0150 and min_r_xz > 0.043)

                if not (is_foot_or_stem or is_backplate_or_drag or is_fixed_axle or is_cage_pillar or is_front_cage_ring):
                    is_spool = True

            if is_spool:
                spool_island_count += 1
                spool_vert_count += len(v_ids)
                vgroups["rod_reel_spool"].add(v_ids, 1.0, "REPLACE")
            else:
                handle_island_count += 1
                vgroups["rod_handle"].add(v_ids, 1.0, "REPLACE")
        else:
            # Flexible blank region (Z >= 0.158 m)
            # Bamboo blank internodes are centered on (x=0, y=0) with span_z >= 0.11 m.
            # Line guides, agate rings, scarlet wraps, node rings & brass ferrules have span_z < 0.11 m:
            # bind each guide/ferrule island rigidly at its own attachment height `cz` so it NEVER stretches or detaches!
            if span_z < 0.11:
                guide_island_count += 1
                wt = c2_shaft_weights(cz)
                for bn, w in wt:
                    vgroups[bn].add(v_ids, w, "REPLACE")
            else:
                blank_island_count += 1
                for v in comp:
                    for bn, w in c2_shaft_weights(v.co.z):
                        vgroups[bn].add([v.index], w, "REPLACE")

    bm_w.free()
    # Strict verification: zero unweighted vertices!
    unweighted = sum(1 for v in rod_obj.data.vertices if len(v.groups) == 0)
    assert unweighted == 0, f"Found {unweighted} unweighted vertices on SK_FC_BambooFishingRod!"
    print(
        f"[ROD-WEIGHTS] unweighted=0 | spool_islands={spool_island_count} ({spool_vert_count} verts) | "
        f"handle_islands={handle_island_count} | rigid_guide_islands={guide_island_count} | blank_islands={blank_island_count}",
        flush=True,
    )

    # Bind armature modifier cleanly
    rod_obj.parent = arm_obj
    mod = rod_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj
    mod.use_vertex_groups = True

    # 1E. Convert scene & armature cleanly to native UE 1:1 CENTIMETERS (scale_length=0.01, exact 228 cm length!)
    #     Fixes the 0.01x skeletal FBX import bug so UE5 gets exact 228.0 cm bounds & rod_tip.z = +198.0 cm!
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 0.01
    arm_obj.scale = (100.0, 100.0, 100.0)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    rod_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bpy.context.view_layer.update()
    # Verify exact UE cm bounds before export!
    zs_cm = [v.co.z for v in rod_obj.data.vertices]
    span_z_cm = max(zs_cm) - min(zs_cm)
    assert 220.0 <= span_z_cm <= 236.0, f"Expected ~228 cm rod length, got {span_z_cm:.2f} cm!"
    print(f"[ROD-SCALE-CM] Verified exact UE cm span: min_z={min(zs_cm):.2f} max_z={max(zs_cm):.2f} length={span_z_cm:.2f} cm", flush=True)

    # Export SK_FC_BambooFishingRod.fbx (LOD0) + LOD1 (50%) + LOD2 (25%) with preserved skin weights!
    def _export_sk_fbx(mesh_obj, out_fp: Path):
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        mesh_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fp),
            use_selection=True,
            object_types={"ARMATURE", "MESH"},
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
            axis_forward="-Y",
            axis_up="Z",
            mesh_smooth_type="FACE",
            use_mesh_modifiers=False,
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=False,
        )

    sk_fbx = OUT_FBX / "SK_FC_BambooFishingRod.fbx"
    _export_sk_fbx(rod_obj, sk_fbx)
    rod_lods = [{"level": 0, "file": str(sk_fbx), "triangles": len(rod_obj.data.polygons)}]

    for lvl, ratio in ((1, 0.50), (2, 0.25)):
        dup = rod_obj.copy()
        dup.data = rod_obj.data.copy()
        dup.name = f"SK_FC_BambooFishingRod_LOD{lvl}"
        bpy.context.collection.objects.link(dup)
        dup.modifiers.clear()
        dec = dup.modifiers.new("Dec", "DECIMATE")
        dec.ratio = ratio
        bpy.ops.object.select_all(action="DESELECT")
        dup.select_set(True)
        bpy.context.view_layer.objects.active = dup
        bpy.ops.object.modifier_apply(modifier="Dec")
        dup.parent = arm_obj
        am = dup.modifiers.new("Armature", "ARMATURE")
        am.object = arm_obj
        am.use_vertex_groups = True
        lod_fp = OUT_FBX / f"SK_FC_BambooFishingRod_LOD{lvl}.fbx"
        _export_sk_fbx(dup, lod_fp)
        rod_lods.append({"level": lvl, "file": str(lod_fp), "triangles": len(dup.data.polygons)})
        bpy.data.objects.remove(dup, do_unlink=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND / "SK_FC_BambooFishingRod_R1.blend"))
    if "--rod-only" in sys.argv:
        return {
            "sk_fbx": str(sk_fbx),
            "lods": rod_lods,
            "bones": all_bones,
            "bone_count": len(all_bones),
            "reel_center_cm": [round(reel_c.x * 100.0, 3), round(reel_c.y * 100.0, 3), round(reel_c.z * 100.0, 3)],
            "spool_verts": spool_vert_count,
            "length_cm": round(span_z_cm, 2),
        }

    # 1F. Cycles 4-Panel Bend & Centerpin Spool-Spin Verification Sheet!
    setup_cycles(samples=28, res_x=960, res_y=540, transparent=False)
    setup_studio_world_and_lights(Vector((0.35, 0.0, 0.85)), radius=1.8, bg_rgb=(0.05, 0.07, 0.10))
    cam_d = bpy.data.cameras.new("RodQACam")
    cam_o = bpy.data.objects.new("RodQACam", cam_d)
    bpy.context.collection.objects.link(cam_o)

    pb = arm_obj.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"

    # Euler-Bernoulli cantilever curvature weights across rod_shaft_01..09 (stiff butt, supple tip!)
    bend_profile = [0.03, 0.05, 0.08, 0.11, 0.14, 0.16, 0.16, 0.15, 0.12]

    def set_rod_pose(total_pitch_deg: float, total_yaw_deg: float, spool_spin_deg: float):
        for b in pb:
            b.rotation_euler = (0.0, 0.0, 0.0)
        for i, bn in enumerate(shaft_names):
            # In Blender edit bone along +Z (local +Y = +Z): local +Z bends toward -X, local +X bends toward +Y!
            # Wait: check exact local axes of shaft bones: head=(0,0,z0), tail=(0,0,z1), roll=0 ->
            # bone local +Y = +Z, local +X = +X, local +Z = -Y!
            # So rotating about local +Z bends in XY-plane? No: local +Z = -Y, so rotating about local +Z bends +Y (+Z world) toward +X (guides side)!
            # And rotating about local +X (= +X world) bends +Y (+Z world) toward +Y (lateral side)!
            w = bend_profile[i]
            pb[bn].rotation_euler = (
                math.radians(total_yaw_deg * w),
                0.0,
                math.radians(total_pitch_deg * w),
            )
        # Centerpin spool rotates cleanly around its own local +Y axis (= world +Y spindle!)
        pb["rod_reel_spool"].rotation_euler = (0.0, math.radians(spool_spin_deg), 0.0)
        bpy.context.view_layer.update()

    # Shot 1: Rest Pose (0 deg) full rod + reel overview
    set_rod_pose(0.0, 0.0, 0.0)
    render_cam(cam_o, Vector((0.25, -2.55, 0.90)), Vector((0.05, 0.0, 0.85)), 48.0, OUT_REVIEWS / "rod_01_rest.png")

    # Shot 2: Deep Trophy-Fish J-Curve Bend (92 deg forward load!) — verifies smooth C2 arc & zero guide peel!
    set_rod_pose(92.0, 0.0, 45.0)
    render_cam(cam_o, Vector((0.60, -2.45, 0.92)), Vector((0.52, 0.0, 0.88)), 48.0, OUT_REVIEWS / "rod_02_deep_j_bend.png")

    # Shot 3: 3D Counter-Pull Compound Bend (65 deg pitch + 48 deg lateral pull!) — verifies 2-axis fight bend!
    set_rod_pose(65.0, 48.0, 95.0)
    render_cam(cam_o, Vector((1.55, -1.95, 1.25)), Vector((0.35, 0.25, 0.90)), 48.0, OUT_REVIEWS / "rod_03_lateral_fight_bend.png")

    # Shot 4: Macro Close-Up on Centerpin Spool Rotated +135 deg inside Fixed 4-Pillar Cage — verifies ZERO clip!
    set_rod_pose(22.0, 0.0, 135.0)
    render_cam(cam_o, Vector((0.18, 0.22, -0.05)), Vector((0.05, 0.0, -0.095)), 65.0, OUT_REVIEWS / "rod_04_reel_spin_macro.png")

    # Reset pose cleanly to rest
    set_rod_pose(0.0, 0.0, 0.0)
    return {
        "sk_fbx": str(sk_fbx),
        "lods": rod_lods,
        "bones": all_bones,
        "bone_count": len(all_bones),
        "reel_center_m": [round(reel_c.x, 5), round(reel_c.y, 5), round(reel_c.z, 5)],
        "spool_verts": spool_vert_count,
    }


# ==============================================================================
# PART 2: TRADITIONAL HAND-PAINTED BALSA & GOOSE QUILL BOBBER (`SM_FC_FishingBobber`)
# ==============================================================================
def build_fishing_bobber_r1() -> dict:
    """Build crisp high-visibility traditional river-trout balsa wood & goose quill float
    (`SM_FC_FishingBobber`, ~1,600 tris, waterline pivot at Z=0, 2K PBR maps!)."""
    print("\n=== [PART 2] Building SM_FC_FishingBobber (2K PBR) ===", flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    bm = bmesh.new()
    # Lathe profile (z_m, r_m, mat_idx):
    #   mat 0 = Scarlet High-Vis Lacquer Tip & Band
    #   mat 1 = Cream Ivory Lacquered Balsa Body
    #   mat 2 = Dark Ebony Trim Ring & Quill Stem
    #   mat 3 = Antique Brass Bottom Eye & Lead Keel Shot
    # Total height ~19.5 cm (bottom eye at Z=-9.5 cm, waterline widest belly at Z=0.0 cm, scarlet sight tip at Z=+10.0 cm!)
    profile = [
        (-0.094, 0.0012, 3),
        (-0.086, 0.0038, 3),  # Lead keel shot bulb
        (-0.078, 0.0042, 3),
        (-0.072, 0.0022, 2),  # Ebony bamboo keel stem
        (-0.044, 0.0024, 2),
        (-0.036, 0.0075, 1),  # Lower ivory-cream balsa taper
        (-0.022, 0.0138, 1),
        (-0.008, 0.0176, 1),
        ( 0.000, 0.0185, 2),  # Waterline dark trim band (Z=0.0!)
        ( 0.005, 0.0182, 2),
        ( 0.007, 0.0179, 0),  # Upper high-vis scarlet shoulder
        ( 0.018, 0.0150, 0),
        ( 0.030, 0.0095, 0),
        ( 0.040, 0.0046, 2),  # Collar wrap
        ( 0.045, 0.0034, 1),  # Cream sight band
        ( 0.062, 0.0030, 1),
        ( 0.064, 0.0030, 0),  # High-vis scarlet antenna tip (super crisp even at 25 m!)
        ( 0.098, 0.0028, 0),
        ( 0.102, 0.0014, 0),
    ]
    segs = 24
    rings = []
    for z, r, _ in profile:
        ring = []
        for k in range(segs):
            a = 2.0 * math.pi * k / segs
            ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
        rings.append(ring)

    # Bottom cap + lathe quads + top cap
    v_bot = bm.verts.new((0.0, 0.0, -0.096))
    v_top = bm.verts.new((0.0, 0.0,  0.103))
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((v_bot, rings[0][kn], rings[0][k]))
        f.material_index = 3; f.smooth = True
    for ri in range(len(rings) - 1):
        midx = profile[ri][2]
        for k in range(segs):
            kn = (k + 1) % segs
            f = bm.faces.new((rings[ri][k], rings[ri][kn], rings[ri + 1][kn], rings[ri + 1][k]))
            f.material_index = midx; f.smooth = True
    for k in range(segs):
        kn = (k + 1) % segs
        f = bm.faces.new((v_top, rings[-1][k], rings[-1][kn]))
        f.material_index = 0; f.smooth = True

    # Bottom brass line-attachment eyelet torus (Z = -0.101 m)
    eye_segs, tube_segs = 14, 8
    R_e, r_e = 0.0042, 0.0011
    eye_rings = []
    for i in range(eye_segs):
        th = 2.0 * math.pi * i / eye_segs
        cx, cz = R_e * math.cos(th), -0.099 + R_e * math.sin(th)
        er = []
        for j in range(tube_segs):
            ph = 2.0 * math.pi * j / tube_segs
            rad = R_e + r_e * math.cos(ph)
            er.append(bm.verts.new((rad * math.cos(th), r_e * math.sin(ph), -0.099 + rad * math.sin(th))))
        eye_rings.append(er)
    for i in range(eye_segs):
        inext = (i + 1) % eye_segs
        for j in range(tube_segs):
            jnext = (j + 1) % tube_segs
            f = bm.faces.new((eye_rings[i][j], eye_rings[inext][j], eye_rings[inext][jnext], eye_rings[i][jnext]))
            f.material_index = 3; f.smooth = True

    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    me = bpy.data.meshes.new("SM_FC_FishingBobber")
    bm.to_mesh(me); bm.free()

    # Create rich procedural lacquer/brass materials for 2K PBR bake
    def _mk_bobber_mat(nm: str, col, rough: float, met: float, bump_str: float = 0.04):
        m = bpy.data.materials.new(nm)
        m.use_nodes = True
        nt = m.node_tree
        bsdf = nt.nodes["Principled BSDF"]
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = 38.0
        tex.inputs["Detail"].default_value = 6.0
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].color = (col[0] * 0.88, col[1] * 0.88, col[2] * 0.88, 1.0)
        ramp.color_ramp.elements[1].color = (min(1.0, col[0] * 1.06), min(1.0, col[1] * 1.06), min(1.0, col[2] * 1.06), 1.0)
        nt.links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
        nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = met
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        return m

    me.materials.append(_mk_bobber_mat("ScarletLacquer", (0.72, 0.07, 0.05), 0.24, 0.0, 0.03))
    me.materials.append(_mk_bobber_mat("IvoryBalsa",     (0.86, 0.81, 0.69), 0.30, 0.0, 0.05))
    me.materials.append(_mk_bobber_mat("EbonyTrim",      (0.05, 0.04, 0.035), 0.34, 0.0, 0.04))
    me.materials.append(_mk_bobber_mat("BrassLead",      (0.56, 0.44, 0.20), 0.32, 0.92, 0.08))

    bob_obj = bpy.data.objects.new("SM_FC_FishingBobber", me)
    bpy.context.collection.objects.link(bob_obj)

    # Smart UV unwrap + clean pack
    bpy.ops.object.select_all(action="DESELECT")
    bob_obj.select_set(True)
    bpy.context.view_layer.objects.active = bob_obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(55.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Bake 2K PBR maps (BC, N_DX, ORM)
    setup_cycles(samples=16, res_x=2048, res_y=2048, transparent=False)
    sc = bpy.context.scene
    sc.render.bake.margin = 16
    sc.render.bake.use_selected_to_active = False

    bdir = OUT_TEX / "FishingBobber"
    bdir.mkdir(parents=True, exist_ok=True)
    baked_imgs = {}

    def _bake_pass(pass_type: str, img_name: str, is_srgb: bool, normal_swizzle=None):
        img = bpy.data.images.new(img_name, width=2048, height=2048, alpha=False)
        img.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        tmp_nodes = []
        for m in me.materials:
            nt = m.node_tree
            tn = nt.nodes.new("ShaderNodeTexImage")
            tn.image = img
            nt.nodes.active = tn
            tmp_nodes.append((nt, tn))
        if pass_type == "DIFFUSE":
            sc.render.bake.use_pass_direct = False
            sc.render.bake.use_pass_indirect = False
            sc.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE")
        elif pass_type == "NORMAL":
            sc.render.bake.normal_space = "TANGENT"
            sc.render.bake.normal_r = "POS_X"
            sc.render.bake.normal_g = "NEG_Y"  # DirectX NormalDX for UE!
            sc.render.bake.normal_b = "POS_Z"
            bpy.ops.object.bake(type="NORMAL")
        elif pass_type == "ROUGHNESS":
            bpy.ops.object.bake(type="ROUGHNESS")
        elif pass_type == "AO":
            bpy.ops.object.bake(type="AO")
        elif pass_type == "METALLIC":
            # Emit metallic scalar via temporary emission link
            for m in me.materials:
                nt = m.node_tree
                bsdf = nt.nodes["Principled BSDF"]
                em = nt.nodes.new("ShaderNodeEmission")
                mv = bsdf.inputs["Metallic"].default_value
                em.inputs["Color"].default_value = (mv, mv, mv, 1.0)
                out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
                nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
            bpy.ops.object.bake(type="EMIT")
        for nt, tn in tmp_nodes:
            nt.nodes.remove(tn)
        return img

    img_bc = _bake_pass("DIFFUSE",   "T_FC_FishingBobber_BC", True)
    img_nd = _bake_pass("NORMAL",    "T_FC_FishingBobber_N_DX", False)
    img_ao = _bake_pass("AO",        "T_FC_FishingBobber_AO", False)
    img_rg = _bake_pass("ROUGHNESS", "T_FC_FishingBobber_R", False)
    img_mt = _bake_pass("METALLIC",  "T_FC_FishingBobber_M", False)

    import numpy as np

    def _save_bpy_rgb(arr_f32_rgba, filepath: Path, is_srgb: bool):
        h, w = arr_f32_rgba.shape[0], arr_f32_rgba.shape[1]
        out_im = bpy.data.images.new(filepath.stem, width=w, height=h, alpha=False)
        out_im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
        out_im.pixels.foreach_set(arr_f32_rgba.ravel())
        out_im.filepath_raw = str(filepath)
        out_im.file_format = "PNG"
        out_im.save()

    bc_fp = bdir / "T_FC_FishingBobber_BC.png"
    nd_fp = bdir / "T_FC_FishingBobber_N_DX.png"
    orm_fp = bdir / "T_FC_FishingBobber_ORM.png"

    img_bc.filepath_raw = str(bc_fp); img_bc.file_format = "PNG"; img_bc.save()
    img_nd.filepath_raw = str(nd_fp); img_nd.file_format = "PNG"; img_nd.save()

    ao_arr = np.array(img_ao.pixels[:], dtype=np.float32).reshape(2048, 2048, 4)[..., 0]
    rg_arr = np.array(img_rg.pixels[:], dtype=np.float32).reshape(2048, 2048, 4)[..., 0]
    mt_arr = np.array(img_mt.pixels[:], dtype=np.float32).reshape(2048, 2048, 4)[..., 0]
    orm_rgba = np.stack([ao_arr, rg_arr, mt_arr, np.ones_like(ao_arr)], axis=-1)
    _save_bpy_rgb(orm_rgba, orm_fp, is_srgb=False)

    # Collapse bobber to single clean slot `MI_FC_FishingBobber_2K` for UE import
    m_single = bpy.data.materials.new("MI_FC_FishingBobber_2K")
    m_single.use_nodes = True
    for p in me.polygons:
        p.material_index = 0
    me.materials.clear()
    me.materials.append(m_single)
    me.update()

    bob_fbx = OUT_FBX / "SM_FC_FishingBobber.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    bob_obj.select_set(True)
    bpy.context.view_layer.objects.active = bob_obj
    bpy.ops.export_scene.fbx(
        filepath=str(bob_fbx), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE", use_tspace=True, add_leaf_bones=False,
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND / "SM_FC_FishingBobber_R1.blend"))
    print(f"[BOBBER] Exported SM_FC_FishingBobber | tris={len(me.polygons)} | 2K BC/N_DX/ORM ready!", flush=True)
    return {
        "fbx": str(bob_fbx),
        "triangles": len(me.polygons),
        "textures": {"BC": str(bc_fp), "N_DX": str(nd_fp), "ORM": str(orm_fp)},
    }


# ==============================================================================
# PART 3: 3 NEW 60FPS SEAMLESS TROUT ANIMATIONS + 3 STUDIO TRANSPARENT ICONS
# ==============================================================================
def build_new_trout_animations_and_icons_r1() -> dict:
    """Open `SK_FC_RiverTrout_RigAnim_Master.blend` (exact 19-bone skeleton!),
    author 3 new 60fps seamless fishing animations (`BiteNibble`, `AirLeap`, `TiredFloat`),
    render Cycles 4-panel QA sheet, AND render 3 crisp studio transparent backpack icons!"""
    print("\n=== [PART 3] Authoring 3 New 60fps Trout Animations + 3 Backpack Icons ===", flush=True)
    assert FISH_RIG_BLEND.is_file(), f"Missing trout master rig blend: {FISH_RIG_BLEND}"
    bpy.ops.wm.open_mainfile(filepath=str(FISH_RIG_BLEND))

    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    fish = next(o for o in bpy.data.objects if o.type == "MESH")
    rest_inv = {b.name: b.matrix_local.to_3x3().inverted() for b in arm.data.bones}

    def set_world_rot(pb, bname: str, yaw_deg: float = 0.0, pitch_deg: float = 0.0, roll_deg: float = 0.0):
        R_w = Euler((math.radians(roll_deg), math.radians(pitch_deg), math.radians(yaw_deg)), "XYZ").to_matrix()
        B_inv = rest_inv[bname]
        R_loc = B_inv @ R_w @ B_inv.inverted()
        pb[bname].rotation_euler = R_loc.to_euler("XYZ")

    def set_world_loc(pb, bname: str, dx: float = 0.0, dy: float = 0.0, dz: float = 0.0):
        pb[bname].location = rest_inv[bname] @ Vector((dx, dy, dz))

    def make_act(name: str, n_frames: int, frame_fn):
        act = bpy.data.actions.new(name=name)
        arm.animation_data_create()
        arm.animation_data.action = act
        pb = arm.pose.bones
        for b in pb:
            b.rotation_mode = "XYZ"
        for f in range(n_frames + 1):
            u = f / n_frames
            ph = u * 2.0 * math.pi
            for b in pb:
                b.location = (0.0, 0.0, 0.0)
                b.rotation_euler = (0.0, 0.0, 0.0)
            frame_fn(pb, ph, u)
            for b in pb:
                b.keyframe_insert(data_path="rotation_euler", frame=f)
                if b.name in ("root", "spine_01"):
                    b.keyframe_insert(data_path="location", frame=f)
        return act

    # 3A. AS_FC_RiverTrout_BiteNibble (60f / 1.00s @ 60fps — curious upward snout peck & pectoral hover!)
    def pose_bite_nibble(pb, ph: float, u: float):
        # Single deliberate inquisitive peck around u=0.35..0.62, calm hover before & after
        peck = math.exp(-((u - 0.48) / 0.14) ** 2)
        w = 2.0 * ph
        set_world_loc(pb, "spine_01", dx=0.018 * peck, dy=0.004 * math.sin(w), dz=0.012 * peck)
        set_world_rot(pb, "spine_01", yaw_deg=3.5 * math.sin(w), pitch_deg=-14.0 * peck + 2.5 * math.sin(ph), roll_deg=4.5 * math.sin(ph))
        set_world_rot(pb, "head", yaw_deg=-2.5 * math.sin(w), pitch_deg=-7.5 * peck)
        # Jaw snaps open approaching the hook/bait, closes crisply at peak peck!
        jaw_open = 24.0 * math.exp(-((u - 0.42) / 0.09) ** 2) + 5.0 * (0.5 - 0.5 * math.cos(w))
        set_world_rot(pb, "jaw", pitch_deg=jaw_open)
        set_world_rot(pb, "gill_l", yaw_deg=6.5 * peck + 3.5)
        set_world_rot(pb, "gill_r", yaw_deg=-6.5 * peck - 3.5)
        for bnm, amp, lag in (("spine_02", 6.0, 0.8), ("spine_03", 9.0, 1.6), ("spine_04", 12.0, 2.4),
                              ("tail_01", 15.0, 3.2), ("tail_02", 18.0, 4.0), ("tail_03", 20.0, 4.8)):
            set_world_rot(pb, bnm, yaw_deg=amp * (0.75 + 0.55 * peck) * math.sin(w - lag))
        # Pectorals fan briskly backward to brake/hover right beside the bobber!
        set_world_rot(pb, "fin_pectoral_l", yaw_deg=-16.0 * peck + 14.0 * math.sin(w), pitch_deg=9.0 * math.cos(w), roll_deg=12.0 * math.sin(w))
        set_world_rot(pb, "fin_pectoral_r", yaw_deg=16.0 * peck - 14.0 * math.sin(w + 0.4), pitch_deg=9.0 * math.cos(w + 0.4), roll_deg=-12.0 * math.sin(w + 0.4))
        set_world_rot(pb, "fin_dorsal_01", roll_deg=8.0 * math.sin(w - 1.2))
        set_world_rot(pb, "fin_dorsal_02", roll_deg=13.0 * math.sin(w - 2.1))
        set_world_rot(pb, "fin_anal", roll_deg=11.0 * math.sin(w - 2.5))

    # 3B. AS_FC_RiverTrout_AirLeap (54f / 0.90s @ 60fps — explosive breach + violent airborne C-arch headshake!)
    def pose_air_leap(pb, ph: float, u: float):
        # Parabolic airborne envelope (peaking at u=0.50), high-frequency violent head-shake trying to throw the hook!
        air = math.sin(u * math.pi)
        pitch_arc = -42.0 * math.cos(u * math.pi)  # Nose up -42 deg launching -> level at apex -> nose down +42 deg diving in!
        shake = math.sin(u * 5.0 * 2.0 * math.pi) * (air ** 0.75)
        arch_roll = 34.0 * math.sin(u * 2.0 * math.pi) * air
        set_world_loc(pb, "spine_01", dx=0.0, dy=0.018 * shake, dz=0.025 * air)
        set_world_rot(pb, "spine_01", yaw_deg=18.0 * shake, pitch_deg=pitch_arc, roll_deg=arch_roll)
        set_world_rot(pb, "head", yaw_deg=14.0 * shake, pitch_deg=-8.0 * air)
        set_world_rot(pb, "jaw", pitch_deg=30.0 * air + 6.0)  # Wide open thrashing mouth!
        set_world_rot(pb, "gill_l", yaw_deg=15.0 * air)
        set_world_rot(pb, "gill_r", yaw_deg=-15.0 * air)
        for bnm, amp, lag in (("spine_02", 16.0, 0.55), ("spine_03", 21.0, 1.10), ("spine_04", 26.0, 1.65),
                              ("tail_01", 30.0, 2.20), ("tail_02", 34.0, 2.75), ("tail_03", 36.0, 3.30)):
            set_world_rot(pb, bnm, yaw_deg=amp * math.sin(u * 5.0 * 2.0 * math.pi - lag) * (0.35 + 0.65 * air),
                          pitch_deg=-5.5 * air)
        set_world_rot(pb, "fin_pectoral_l", yaw_deg=-24.0 * air, pitch_deg=-12.0, roll_deg=26.0 * air)
        set_world_rot(pb, "fin_pectoral_r", yaw_deg=24.0 * air, pitch_deg=-12.0, roll_deg=-26.0 * air)
        set_world_rot(pb, "fin_dorsal_01", roll_deg=18.0 * shake)
        set_world_rot(pb, "fin_dorsal_02", roll_deg=26.0 * shake)
        set_world_rot(pb, "fin_anal", roll_deg=24.0 * shake)

    # 3C. AS_FC_RiverTrout_TiredFloat (96f / 1.60s @ 60fps — 28-deg exhausted roll, weak slow caudal beat, heavy gasping!)
    def pose_tired_float(pb, ph: float, u: float):
        w = ph  # Very slow 0.625 Hz weak beat
        set_world_loc(pb, "spine_01", dx=0.0, dy=0.003 * math.sin(w), dz=0.004 * math.sin(ph))
        set_world_rot(pb, "spine_01", yaw_deg=2.2 * math.sin(w), pitch_deg=-3.5 + 1.8 * math.sin(ph), roll_deg=28.0 + 7.5 * math.sin(ph))
        set_world_rot(pb, "head", yaw_deg=-1.5 * math.sin(w))
        # Heavy panting gasps (2x frequency) so player visually reads exhaustion!
        gasp = 0.5 - 0.5 * math.cos(2.0 * ph)
        gasp_lag = 0.5 - 0.5 * math.cos(2.0 * ph - 0.8)
        set_world_rot(pb, "jaw", pitch_deg=4.0 + 18.0 * gasp)
        set_world_rot(pb, "gill_l", yaw_deg=3.0 + 11.5 * gasp_lag)
        set_world_rot(pb, "gill_r", yaw_deg=-3.0 - 11.5 * gasp_lag)
        for bnm, amp, lag in (("spine_02", 3.5, 0.9), ("spine_03", 5.0, 1.8), ("spine_04", 6.5, 2.7),
                              ("tail_01", 8.0, 3.6), ("tail_02", 9.5, 4.5), ("tail_03", 11.0, 5.4)):
            set_world_rot(pb, bnm, yaw_deg=amp * math.sin(w - lag))
        set_world_rot(pb, "fin_pectoral_l", yaw_deg=8.0 * math.sin(w), pitch_deg=12.0, roll_deg=-18.0 + 6.0 * math.sin(w))
        set_world_rot(pb, "fin_pectoral_r", yaw_deg=-8.0 * math.sin(w + 0.8), pitch_deg=12.0, roll_deg=18.0 - 6.0 * math.sin(w + 0.8))
        set_world_rot(pb, "fin_dorsal_01", roll_deg=5.0 * math.sin(w - 1.2))
        set_world_rot(pb, "fin_dorsal_02", roll_deg=8.5 * math.sin(w - 2.0))
        set_world_rot(pb, "fin_anal", roll_deg=7.0 * math.sin(w - 2.4))

    new_anims = {}
    specs = [
        ("AS_FC_RiverTrout_BiteNibble", 60, pose_bite_nibble),
        ("AS_FC_RiverTrout_AirLeap",    54, pose_air_leap),
        ("AS_FC_RiverTrout_TiredFloat", 96, pose_tired_float),
    ]
    sc = bpy.context.scene
    sc.render.fps = 60
    for aname, nf, fn in specs:
        act = make_act(aname, nf, fn)
        sc.frame_start = 0
        sc.frame_end = nf
        arm.animation_data.action = act
        afbx = OUT_FBX / f"{aname}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.export_scene.fbx(
            filepath=str(afbx),
            use_selection=True,
            object_types={"ARMATURE"},
            apply_scale_options="FBX_SCALE_ALL",
            axis_forward="-Y",
            axis_up="Z",
            add_leaf_bones=False,
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_force_startend_keying=True,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
        )
        new_anims[aname] = {"fbx": str(afbx), "frames": nf, "seconds": round(nf / 60.0, 2)}
        print(f"[FISH-ANIM] Exported {aname} ({nf}f / {nf/60.0:.2f}s @60fps)", flush=True)

    bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND / "SK_FC_RiverTrout_FishingAnims_R1.blend"))

    # 3D. Render Cycles 4-Panel New Fish Animations QA Sheet!
    for o in list(bpy.data.objects):
        if o.type in ("CAMERA", "LIGHT"):
            bpy.data.objects.remove(o, do_unlink=True)
    setup_cycles(samples=24, res_x=960, res_y=540, transparent=False)
    setup_studio_world_and_lights(Vector((0.0, 0.0, 0.0)), radius=0.8, bg_rgb=(0.04, 0.08, 0.11))
    fcam_d = bpy.data.cameras.new("FishQACam")
    fcam_o = bpy.data.objects.new("FishQACam", fcam_d)
    bpy.context.collection.objects.link(fcam_o)

    qa_poses = [
        ("fish_01_nibble.png",    "AS_FC_RiverTrout_BiteNibble", 26, Vector((0.35, -0.58, 0.16)), Vector((0.02, 0.0, 0.0))),
        ("fish_02_airleap_a.png", "AS_FC_RiverTrout_AirLeap",    14, Vector((0.30, -0.62, 0.18)), Vector((0.0, 0.0, 0.02))),
        ("fish_03_airleap_b.png", "AS_FC_RiverTrout_AirLeap",    27, Vector((0.22, -0.62, 0.24)), Vector((0.0, 0.0, 0.02))),
        ("fish_04_tired.png",     "AS_FC_RiverTrout_TiredFloat", 24, Vector((0.28, -0.60, 0.22)), Vector((0.0, 0.0, 0.0))),
    ]
    for fnm, anm, fr, eye, tgt in qa_poses:
        arm.animation_data.action = bpy.data.actions[anm]
        sc.frame_set(fr)
        bpy.context.view_layer.update()
        render_cam(fcam_o, eye, tgt, 55.0, OUT_REVIEWS / fnm)

    # Use the shared orthographic 1x3 standard. R1 still exports only the three live catches.
    import runpy
    import shutil
    inventory = runpy.run_path(str(Path(__file__).resolve().with_name("fish_inventory_icons.py")))
    icon_paths = inventory["author"](ICON_OUT_DIR, {"fish_stream_trout", "fish_lake_trout", "fish_king_trout"})
    for filename, icon_path in icon_paths.items():
        shutil.copy2(icon_path, OUT_SRC / filename)

    return {"new_animations": new_anims, "icons": icon_paths}


def stitch_cycles_qa_sheets():
    from PIL import Image, ImageDraw, ImageFont

    def _font(sz: int):
        try:
            return ImageFont.truetype("C:/Windows/Fonts/msyhbd.ttc", sz)
        except Exception:
            return ImageFont.load_default()

    # Sheet 1: Rigged 12-Bone Bamboo Rod Bend & Spool-Spin QA + Bobber
    def _build_2x2(title: str, tiles: list[tuple[str, Path]], out_name: str):
        tw, th, pad, hdr = 960, 540, 14, 54
        sheet = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (14, 18, 23))
        dr = ImageDraw.Draw(sheet)
        dr.text((pad, 12), title, fill=(240, 244, 250), font=_font(24))
        for i, (lbl, fp) in enumerate(tiles):
            im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
            r, c = divmod(i, 2)
            x = pad + c * (tw + pad)
            y = hdr + pad + r * (th + pad)
            sheet.paste(im, (x, y))
            dr.rectangle([x, y, x + tw, y + 32], fill=(10, 14, 18))
            dr.text((x + 10, y + 5), lbl, fill=(242, 224, 174), font=_font(17))
        p_rev = OUT_REVIEWS / out_name
        sheet.save(p_rev, optimize=True)
        sheet.save(ART_DIR / out_name, optimize=True)
        print(f"[QA-SHEET] Saved {p_rev}", flush=True)

    _build_2x2(
        "FishingSystem-R1 · 12骨C2权重竹钓竿弯弓形变 & 中心轮360°旋转审验板 (Blender Cycles AgX)",
        [
            ("1. 静止基准态（剥离静态直线，12骨+平滑细分竹节）", OUT_REVIEWS / "rod_01_rest.png"),
            ("2. 大鱼满载 92° J型深弯（C2平滑弧线、零导环脱离）", OUT_REVIEWS / "rod_02_deep_j_bend.png"),
            ("3. 双向拉扯复合弯弓（65°前弯 + 48°侧向反拉）", OUT_REVIEWS / "rod_03_lateral_fight_bend.png"),
            ("4. 六辐古铜中心轮 +135° 旋转特写（轮架静止零穿模）", OUT_REVIEWS / "rod_04_reel_spin_macro.png"),
        ],
        "FishingSystem_R1_RodRig_Cycles_Sheet.png",
    )
    _build_2x2(
        "FishingSystem-R1 · 溪鳟 3 套垂钓专属 60fps 动作审验板 (BiteNibble / AirLeap / TiredFloat)",
        [
            ("1. BiteNibble 试探啃咬（仰鼻张口轻啄+胸鳍制动悬停）", OUT_REVIEWS / "fish_01_nibble.png"),
            ("2. AirLeap 跃水压制 · 破水冲跃仰身（f14）", OUT_REVIEWS / "fish_02_airleap_a.png"),
            ("3. AirLeap 跃水压制 · 空中C形反弓猛甩脱钩（f27）", OUT_REVIEWS / "fish_03_airleap_b.png"),
            ("4. TiredFloat 体力耗尽 · 28°侧倾慢划+张口大鳃喘息", OUT_REVIEWS / "fish_04_tired.png"),
        ],
        "FishingSystem_R1_FishAnims_Cycles_Sheet.png",
    )


def main():
    if "--stitch" in sys.argv:
        stitch_cycles_qa_sheets()
        return
    if "--rod-only" in sys.argv:
        m_fp = OUT_SRC / "fishing_system_r1_manifest.json"
        manifest = json.loads(m_fp.read_text(encoding="utf-8")) if m_fp.is_file() else {"revision": "FishingSystem-R1"}
        manifest["rod"] = build_rigged_fishing_rod_r1()
        m_fp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"FISHING_SYSTEM_R1_ROD_ONLY_OK -> {m_fp}", flush=True)
        return
    rod_meta = build_rigged_fishing_rod_r1()
    bobber_meta = build_fishing_bobber_r1()
    fish_meta = build_new_trout_animations_and_icons_r1()
    manifest = {
        "revision": "FishingSystem-R1",
        "rod": rod_meta,
        "bobber": bobber_meta,
        "fish": fish_meta,
    }
    m_fp = OUT_SRC / "fishing_system_r1_manifest.json"
    m_fp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"FISHING_SYSTEM_R1_BLENDER_OK -> {m_fp}", flush=True)


if __name__ == "__main__":
    main()
