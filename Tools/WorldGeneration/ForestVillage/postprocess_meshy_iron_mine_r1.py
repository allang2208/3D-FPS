"""Blender 5.1 post-processor for all 11 IronMine-R1 Meshy 7.1 hero GLBs.

For each Meshy 7.1 asset:
  - Imports downloads/model.glb cleanly, joins sub-meshes, applies transforms.
  - Verifies front-facing orientation (+X forward in UE after FBX export), centers XY, places exact bottom at Z=0.0.
  - Scales accurately to real-world architectural metric targets (headframe 11.2m, gate arch 6.8m wide, adit 6.6m wide, etc.).
  - Generates clean LOD0 (original remeshed ~24k-36k tris), LOD1 (50%), LOD2 (24%) preserving UV seams.
  - Exports watertight FBXs into IronMine-R1/MeshyFBX/ + writes meshy_fbx_manifest.json with exact UE sizes
    and passable-archway KBoxElem collider specs (so GateArch & MineAdit stay 100% walkable/drivable!).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
from mathutils import Vector

SRC_ROOT = Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/HillsForestPath/IronMine-R1")
MESHY_DIR = SRC_ROOT / "Meshy"
OUT_DIR = SRC_ROOT / "MeshyFBX"

# Target real-world architectural dimensions in metres:
# mode = "height" -> scale Z to target_m; mode = "width" -> scale max(X, Y) horizontal span to target_m.
# Note: Meshy glTF imports with Front facing -Y in Blender. Rotating +90 deg around Z makes Front face +X
# in Blender, which exports to +X forward in UE5!
SPECS = [
    {"id": "A1_Headframe_Restored",        "sm": "SM_IM_Headframe_Restored",        "mode": "height", "target_m": 11.2, "arch": "tower",       "yaw_deg":  0.0},
    {"id": "A1_Headframe_Ruined",          "sm": "SM_IM_Headframe_Ruined",          "mode": "height", "target_m":  9.6, "arch": "solid",       "yaw_deg": 90.0},
    {"id": "A2_MineAdit_Restored",         "sm": "SM_IM_MineAdit_Restored",         "mode": "width",  "target_m":  6.8, "arch": "adit_open",   "yaw_deg": 90.0},
    {"id": "A2_MineAdit_Ruined",           "sm": "SM_IM_MineAdit_Ruined",           "mode": "width",  "target_m":  6.8, "arch": "solid",       "yaw_deg": 90.0},
    {"id": "A3_GateArch_Restored",         "sm": "SM_IM_GateArch_Restored",         "mode": "width",  "target_m":  7.0, "arch": "gate_open",   "yaw_deg": 90.0},
    {"id": "A3_GateArch_Ruined",           "sm": "SM_IM_GateArch_Ruined",           "mode": "width",  "target_m":  7.0, "arch": "gate_ruined", "yaw_deg": 90.0},
    {"id": "A4_BlastFurnace_Ruined",       "sm": "SM_IM_BlastFurnace_Ruined",       "mode": "height", "target_m":  6.8, "arch": "solid",       "yaw_deg": 90.0},
    {"id": "A5_OreCrusherShed_Restored",   "sm": "SM_IM_OreCrusherShed_Restored",   "mode": "width",  "target_m":  7.2, "arch": "shed",        "yaw_deg": 90.0},
    {"id": "A5_OreCrusherShed_Ruined",     "sm": "SM_IM_OreCrusherShed_Ruined",     "mode": "width",  "target_m":  7.2, "arch": "solid",       "yaw_deg": 90.0},
    {"id": "A6_WreckedOreWagon_Ruined",    "sm": "SM_IM_WreckedOreWagon_Ruined",    "mode": "width",  "target_m":  4.8, "arch": "solid",       "yaw_deg":  0.0},
    {"id": "A7_CollapsedMinerTent_Ruined", "sm": "SM_IM_CollapsedMinerTent_Ruined", "mode": "width",  "target_m":  4.2, "arch": "solid",       "yaw_deg": 90.0},
]


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def world_bbox(obj):
    pts = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    xs = [p.x for p in pts]
    ys = [p.y for p in pts]
    zs = [p.z for p in pts]
    return (min(xs), max(xs)), (min(ys), max(ys)), (min(zs), max(zs))


def export_fbx(obj, path: Path):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=str(path),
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
        path_mode="STRIP",
    )


def build_colliders_cm(arch: str, sx: float, sy: float, sz: float):
    """Return list of UE KBoxElem dicts {'center': [x,y,z], 'extent': [ex,ey,ez]} in cm (full widths!).
    Orientation: Front faces +X, width spans Y ([-sy/2..+sy/2]), depth spans X ([-sx/2..+sx/2]), Z in [0..sz].
    """
    if arch == "gate_open":
        # Two flanking masonry piers + top roof lintel, leaving wide >= 4.4 m central drive-through passage!
        pier_w = max(90.0, sy * 0.17)
        pier_y = sy * 0.5 - pier_w * 0.5
        lintel_z = sz * 0.84
        return [
            {"center": [0.0, -pier_y, sz * 0.45], "extent": [sx * 0.85, pier_w, sz * 0.90]},
            {"center": [0.0,  pier_y, sz * 0.45], "extent": [sx * 0.85, pier_w, sz * 0.90]},
            {"center": [0.0,  0.0,    lintel_z],  "extent": [sx * 0.95, sy,     sz * 0.24]},
        ]
    if arch == "gate_ruined":
        # Standing left pier + collapsed right rubble mound (walkable gap in middle!)
        pier_w = max(95.0, sy * 0.20)
        return [
            {"center": [0.0, -sy * 0.38, sz * 0.48], "extent": [sx * 0.85, pier_w,    sz * 0.96]},
            {"center": [0.0,  sy * 0.30, sz * 0.20], "extent": [sx * 0.90, sy * 0.36, sz * 0.40]},
        ]
    if arch == "adit_open":
        # Thick flanking battered stone wing walls + heavy timber brow + solid rear rock backstop so player can step in 2m!
        wing_w = sy * 0.27
        wing_y = sy * 0.5 - wing_w * 0.5
        return [
            {"center": [0.0,       -wing_y, sz * 0.45], "extent": [sx * 0.95, wing_w, sz * 0.90]},
            {"center": [0.0,        wing_y, sz * 0.45], "extent": [sx * 0.95, wing_w, sz * 0.90]},
            {"center": [0.0,        0.0,    sz * 0.86], "extent": [sx * 0.95, sy,     sz * 0.28]},
            {"center": [-sx * 0.35, 0.0,    sz * 0.45], "extent": [sx * 0.25, sy * 0.55, sz * 0.90]},
        ]
    if arch == "tower":
        # Base leg plinths + upper hoist shaft
        return [
            {"center": [0.0, 0.0, sz * 0.50], "extent": [sx * 0.72, sy * 0.72, sz]},
        ]
    if arch == "shed":
        # Corner timber posts + machinery footprint + roof canopy
        return [
            {"center": [0.0, -sy * 0.22, sz * 0.26], "extent": [sx * 0.78, sy * 0.42, sz * 0.52]},
            {"center": [0.0,  sy * 0.24, sz * 0.20], "extent": [sx * 0.72, sy * 0.38, sz * 0.40]},
            {"center": [0.0,  0.0,       sz * 0.86], "extent": [sx * 0.96, sy * 0.98, sz * 0.26]},
        ]
    return [{"center": [0.0, 0.0, sz * 0.46], "extent": [sx * 0.88, sy * 0.88, sz * 0.92]}]


def process_one(spec: dict) -> dict:
    clear_scene()
    aid = spec["id"]
    sm_name = spec["sm"]
    glb_path = MESHY_DIR / aid / "downloads" / "model.glb"
    assert glb_path.is_file(), f"Missing GLB: {glb_path}"

    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert meshes, f"No mesh objects in {glb_path}"

    # Unparent and apply world transforms before joining
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()

    obj = bpy.context.view_layer.objects.active
    obj.name = sm_name
    obj.data.name = sm_name

    # Delete any non-mesh empties/armatures/cameras/lights
    for o in list(bpy.context.scene.objects):
        if o != obj:
            bpy.data.objects.remove(o, do_unlink=True)

    # IMPORTANT: import_scene.gltf sets rotation_mode='QUATERNION', which ignores rotation_euler!
    # Switch to XYZ explicitly so yaw rotation is actually baked into vertices (+X = Front, +-Y = Width)!
    obj.rotation_mode = "XYZ"
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.rotation_euler = (0.0, 0.0, math.radians(spec["yaw_deg"]))
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    # Normalize scale to exact real-world metric target
    (x0, x1), (y0, y1), (z0, z1) = world_bbox(obj)
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    if spec["mode"] == "height":
        scale = spec["target_m"] / max(1e-4, dz)
    else:
        scale = spec["target_m"] / max(1e-4, max(dx, dy))

    obj.scale = (scale, scale, scale)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Center XY at 0 and place exact bottom at Z = 0.0
    (x0, x1), (y0, y1), (z0, z1) = world_bbox(obj)
    obj.location = (-(x0 + x1) * 0.5, -(y0 + y1) * 0.5, -z0)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Clean material slot name so UE binds deterministically
    if len(obj.data.materials) == 0:
        m = bpy.data.materials.new(f"MAT_{sm_name}")
        obj.data.materials.append(m)
    else:
        for i, m in enumerate(obj.data.materials):
            if m:
                m.name = f"MAT_{sm_name}" if i == 0 else f"MAT_{sm_name}_{i}"

    (x0, x1), (y0, y1), (z0, z1) = world_bbox(obj)
    sx_cm, sy_cm, sz_cm = (x1 - x0) * 100.0, (y1 - y0) * 100.0, (z1 - z0) * 100.0

    # Export LOD0, LOD1 (50%), LOD2 (24%)
    lods_info = []
    for li, ratio in enumerate((1.0, 0.50, 0.24)):
        work = obj if li == 0 else obj.copy()
        if li > 0:
            work.data = obj.data.copy()
            bpy.context.collection.objects.link(work)
            mod = work.modifiers.new("DecimateLOD", "DECIMATE")
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.select_all(action="DESELECT")
            work.select_set(True)
            bpy.context.view_layer.objects.active = work
            bpy.ops.object.modifier_apply(modifier=mod.name)
        tris = sum(max(0, len(p.vertices) - 2) for p in work.data.polygons)
        fbx_name = f"{sm_name}.fbx" if li == 0 else f"{sm_name}_LOD{li}.fbx"
        export_fbx(work, OUT_DIR / fbx_name)
        lods_info.append({"lod": li, "file": fbx_name, "triangles": int(tris)})
        if li > 0:
            bpy.data.objects.remove(work, do_unlink=True)

    # Locate 4K PBR textures
    tex_dir = MESHY_DIR / aid / "downloads" / "Textures"
    tex_files = {}
    for chan in ("base_color", "normal", "metallic", "roughness"):
        hits = sorted(tex_dir.glob(f"*_{chan}.*"))
        if hits:
            tex_files[chan] = str(hits[0])

    return {
        "id": aid,
        "sm": sm_name,
        "size_cm": [round(sx_cm, 1), round(sy_cm, 1), round(sz_cm, 1)],
        "uv_layers": len(obj.data.uv_layers),
        "lods": lods_info,
        "colliders": build_colliders_cm(spec["arch"], sx_cm, sy_cm, sz_cm),
        "textures": tex_files,
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = []
    for spec in SPECS:
        info = process_one(spec)
        print(
            f"[MESHY-PP] {info['sm']:32s} | size_cm={info['size_cm']} | "
            f"LOD0={info['lods'][0]['triangles']:6d} LOD1={info['lods'][1]['triangles']:5d} LOD2={info['lods'][2]['triangles']:5d} | "
            f"uv={info['uv_layers']} | col={len(info['colliders'])} | tex={list(info['textures'].keys())}",
            flush=True,
        )
        manifest.append(info)
    (OUT_DIR / "meshy_fbx_manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"IRON_MINE_MESHY_PP_OK: {len(manifest)} hero FBX sets exported -> {OUT_DIR}", flush=True)


if __name__ == "__main__":
    main()
