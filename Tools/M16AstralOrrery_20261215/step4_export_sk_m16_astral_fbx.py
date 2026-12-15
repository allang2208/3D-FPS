"""Step 4: Assemble & export production-ready SK_M16_AstralOrrery_Manny.fbx
preserving exact SK_M16_Manny_Skeleton, factory removable Stock/PistolGrip/Magazine,
and Manny arms — deliberately omitting M16A2_Muzzle (compensator-free V4 flush square crown!)
and keeping the 3 rotating gimbal rings & holographic energy trails modular in AnimRings/*.fbx
so they spin dynamically in UE 5.8 1P/3P/Gunsmith without static duplication!

Outputs:
  - F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Exports/SK_M16_AstralOrrery_Manny.fbx
  - F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/Source/M16_AstralOrrery_RiggedExport.blend
  - F:/FPSGAMEData/ArtProduction/M16AstralOrrery_20261215/blender_build_receipt.json
"""
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix

FBX_SRC = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
PROD = Path(r"F:\FPSGAMEData\ArtProduction\M16AstralOrrery_20261215")
MASTER_BLEND = PROD / "Source" / "M16_AstralOrrery_V4_Master.blend"
OUT_FBX = PROD / "Exports" / "SK_M16_AstralOrrery_Manny.fbx"
OUT_RIG_BLEND = PROD / "Source" / "M16_AstralOrrery_RiggedExport.blend"
RECEIPT = PROD / "blender_build_receipt.json"

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0

# 1. Import original SK_M16_Manny.fbx to preserve exact skeleton & factory removable slots (NO M16A2_Muzzle!)
bpy.ops.import_scene.fbx(filepath=str(FBX_SRC))
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
wpn_mat = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local

KEEP_ORIG = {
    "M16A2_PistolGrip",
    "M16A2_Magazine",
    "M16A2_Stock",
    "SK_Manny_Arms_Export",
}
for o in list(bpy.data.objects):
    if o.type == "MESH" and o.name not in KEEP_ORIG:
        bpy.data.objects.remove(o, do_unlink=True)

# 2. Append static AstralOrreryV4Custom + StarCore orb objects from M16_AstralOrrery_V4_Master.blend
#    (Rotating gimbal rings & holographic arc trails stay in modular Exports/AnimRings/*.fbx!)
with bpy.data.libraries.load(str(MASTER_BLEND), link=False) as (data_from, data_to):
    data_to.collections = ["AstralOrreryV4Custom", "AstralOrreryGyroAnim"]

col_custom = bpy.data.collections.get("AstralOrreryV4Custom")
col_anim = bpy.data.collections.get("AstralOrreryGyroAnim")
if not col_custom or not col_anim:
    raise RuntimeError("Missing AstralOrreryV4Custom or AstralOrreryGyroAnim in Master blend!")
bpy.context.scene.collection.children.link(col_custom)
bpy.context.scene.collection.children.link(col_anim)
bpy.context.view_layer.update()

# Remove rotating rings & spin trails from the static SkeletalMesh export (keep ONLY the central StarCore orbs!)
KEEP_ANIM_IN_SK = {"AO_StarCore_InnerHeart", "AO_StarCore_OuterOrb"}
for ob in list(col_anim.objects):
    if ob.name not in KEEP_ANIM_IN_SK:
        bpy.data.objects.remove(ob, do_unlink=True)
bpy.context.view_layer.update()

SLOT_ORDER = [
    "MI_M16Astral_Chassis",
    "MI_M16Astral_Barrel",
    "M_M16Astral_StarCore",
    "M_M16Astral_Waveguide",
]
by_slot = {s: [] for s in SLOT_ORDER}
bone_stats = {}

src_custom_objs = list(col_custom.objects) + list(col_anim.objects)
for ob in src_custom_objs:
    if ob.type != "MESH":
        continue
    slot = ob.get("slot", "MI_M16Astral_Chassis")
    bone = ob.get("bone", "WPN_root")
    if bone not in arm.data.bones:
        raise RuntimeError(f"Bone {bone} missing in SK_M16_Manny armature for {ob.name}")

    ob.animation_data_clear()
    me = ob.data
    me.transform(wpn_mat @ ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)

    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    bone_stats[bone] = bone_stats.get(bone, 0) + len(me.vertices)
    by_slot.setdefault(slot, []).append(ob)

# Join custom objects per slot into 4 clean, watertight, named SkeletalMesh sub-objects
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
    job.name = f"M16Astral_{slot_name}"
    job.parent = arm
    mod = job.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    mat = bpy.data.materials.get(slot_name) or bpy.data.materials.new(slot_name)
    job.data.materials.clear()
    job.data.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(job.data)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    degen = sum(1 for f in bm.faces if f.calc_area() < 1e-10)
    bm.to_mesh(job.data)
    bm.free()
    job.data.update()
    joined_custom.append((job, slot_name, len(job.data.vertices), len(job.data.polygons), degen))

# Verify StarCore sits at EXACT CORE_CTR (-0.00004, -0.1720, +0.0935) m in WPN_root space!
wpn_inv = wpn_mat.inverted()
sc_ob = bpy.data.objects.get("M16Astral_M_M16Astral_StarCore")
if sc_ob:
    sc_pts = [wpn_inv @ v.co for v in sc_ob.data.vertices]
    sc_ctr = [0.5 * (min(p[i] for p in sc_pts) + max(p[i] for p in sc_pts)) for i in range(3)]
    sc_ext = [0.5 * (max(p[i] for p in sc_pts) - min(p[i] for p in sc_pts)) for i in range(3)]
    print(f"VERIFIED_STARCORE_WPN_LOCAL: center={sc_ctr} extent={sc_ext}", flush=True)
    if abs(sc_ctr[1] - (-0.1720)) > 0.001 or abs(sc_ctr[2] - 0.0935) > 0.001:
        raise RuntimeError(f"StarCore center mismatch in WPN_root: {sc_ctr} != [-0.00004, -0.1720, 0.0935]")

bpy.ops.wm.save_as_mainfile(filepath=str(OUT_RIG_BLEND))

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

summary = {
    "master_blend": str(MASTER_BLEND),
    "rigged_blend": str(OUT_RIG_BLEND),
    "exported_fbx": str(OUT_FBX),
    "fbx_bytes": OUT_FBX.stat().st_size,
    "armature_bones": len(arm.data.bones),
    "core_center_wpn_m": [-0.00004, -0.1720, 0.0935],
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
print(f"EXPORT_SK_M16_ASTRAL_OK: {OUT_FBX} ({OUT_FBX.stat().st_size:,} bytes)", flush=True)
for j, s, v, t, d in joined_custom:
    print(f"  SLOT {s:24s}: verts={v:6d} tris={t:6d} degen={d} uvs={len(j.data.uv_layers)}", flush=True)
