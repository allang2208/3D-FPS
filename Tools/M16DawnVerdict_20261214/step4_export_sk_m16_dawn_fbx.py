"""Step 4: Assemble & export production-ready SK_M16_DawnVerdict_Manny.fbx
preserving exact SK_M16_Manny_Skeleton, all factory removable furniture slots
(Stock, PistolGrip, Magazine, FlashHider), and Manny arms 100% intact.

Outputs:
  - F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Exports/SK_M16_DawnVerdict_Manny.fbx
  - F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/Source/M16_DawnVerdict_RiggedExport.blend
  - F:/FPSGAMEData/ArtProduction/M16DawnVerdict_20261214/blender_build_receipt.json
"""
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix

FBX_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214")
MASTER_BLEND = PROD / "Source" / "M16_DawnVerdict_Master.blend"
OUT_FBX = PROD / "Exports" / "SK_M16_DawnVerdict_Manny.fbx"
OUT_RIG_BLEND = PROD / "Source" / "M16_DawnVerdict_RiggedExport.blend"
RECEIPT = PROD / "blender_build_receipt.json"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

# 1. Import original SK_M16_Manny.fbx to preserve exact skeleton & factory removable slots
bpy.ops.import_scene.fbx(filepath=str(FBX_SRC))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
wpn_mat = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local

KEEP_ORIG = {
    "M16A2_Muzzle",
    "M16A2_PistolGrip",
    "M16A2_Magazine",
    "M16A2_Stock",
    "SK_Manny_Arms_Export",
}
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in KEEP_ORIG:
        bpy.data.objects.remove(o, do_unlink=True)

# 2. Append DawnVerdictCustom collection from M16_DawnVerdict_Master.blend
with bpy.data.libraries.load(str(MASTER_BLEND), link=False) as (data_from, data_to):
    data_to.collections = ["DawnVerdictCustom"]

col_dv = bpy.data.collections.get("DawnVerdictCustom")
if not col_dv:
    raise RuntimeError("Missing DawnVerdictCustom collection in Master blend!")
bpy.context.scene.collection.children.link(col_dv)

# 3. Transform each custom object from WPN_root local metres into Armature world space & bind to exact weapon bone!
SLOT_ORDER = [
    "MI_M16Dawn_Body",
    "MI_M16Dawn_Handguard",
    "M_M16Dawn_Crystal",
    "M_M16Dawn_Emissive",
]
by_slot = {s: [] for s in SLOT_ORDER}
bone_stats = {}

for ob in list(col_dv.objects):
    if ob.type != "MESH":
        continue
    slot = ob.get("slot", "MI_M16Dawn_Body")
    bone = ob.get("bone", "WPN_root")
    if bone not in arm.data.bones:
        raise RuntimeError(f"Bone {bone} missing in SK_M16_Manny armature for {ob.name}")

    # Apply WPN_root transform to vertices directly (zero object scale/rotation residue!)
    me = ob.data
    me.transform(wpn_mat @ ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)

    # Ensure clean 1.0 rigid bone weight to exact weapon bone
    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    bone_stats[bone] = bone_stats.get(bone, 0) + len(me.vertices)

    by_slot.setdefault(slot, []).append(ob)

# 4. Join custom objects per slot into 4 clean, watertight, named SkeletalMesh sub-objects
joined_custom = []
for slot_name in SLOT_ORDER:
    objs = by_slot.get(slot_name, [])
    if not objs:
        continue
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    job = bpy.context.view_layer.objects.active
    job.name = f"M16Dawn_{slot_name}"
    job.parent = arm
    mod = job.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    # Ensure exact single slot material
    mat = bpy.data.materials.get(slot_name) or bpy.data.materials.new(slot_name)
    job.data.materials.clear()
    job.data.materials.append(mat)
    # Audit degenerate triangles
    bm = bmesh.new()
    bm.from_mesh(job.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.to_mesh(job.data)
    bm.free()
    job.data.update()
    joined_custom.append((job, slot_name, len(job.data.vertices), len(job.data.polygons), degen))

# Save rigged master blend for future re-export
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_RIG_BLEND))

# 5. Export FBX (armature + all kept factory parts + 4 custom Dawn Verdict parts)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in bpy.data.objects:
    if o.type == "MESH":
        o.select_set(True)
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    add_leaf_bones=False,
    bake_anim=False,
    mesh_smooth_type="FACE",
    use_tspace=True,
    colors_type="SRGB",
    axis_forward="-Z",
    axis_up="Y",
)

# Audit all exported objects
summary = {
    "master_blend": str(MASTER_BLEND),
    "rigged_blend": str(OUT_RIG_BLEND),
    "exported_fbx": str(OUT_FBX),
    "fbx_bytes": OUT_FBX.stat().st_size,
    "armature_bones": len(arm.data.bones),
    "custom_slots": [
        {"object": j.name, "slot": s, "verts": v, "tris": t, "degen": d, "uv_sets": [u.name for u in j.data.uv_layers]}
        for j, s, v, t, d in joined_custom
    ],
    "factory_preserved": [
        {"object": o.name, "mats": [m.name if m else None for m in o.data.materials], "tris": sum(len(p.vertices) - 2 for p in o.data.polygons)}
        for o in bpy.data.objects if o.type == "MESH" and o.name in KEEP_ORIG
    ],
    "custom_bone_verts": bone_stats,
}
RECEIPT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(f"EXPORT_SK_M16_DAWN_OK: {OUT_FBX} ({OUT_FBX.stat().st_size:,} bytes)", flush=True)
for j, s, v, t, d in joined_custom:
    print(f"  SLOT {s:22s}: verts={v:6d} tris={t:6d} degen={d} uvs={len(j.data.uv_layers)}", flush=True)
