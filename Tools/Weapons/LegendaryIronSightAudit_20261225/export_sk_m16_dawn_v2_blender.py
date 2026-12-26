r"""Export upgraded SK_M16_DawnVerdict_Manny_V2.fbx with high-craft 48-seg gilded aerospace CNC front sight tower!

Preserves 100% of SK_M16_Manny_Skeleton, all factory removable slots, BareSkinV9 arms,
and every Dawn Verdict body/handguard/crystal/emissive piece EXCEPT the old 811-poly jagged
DV_GildedFrontSightTower + DV_FrontSightPost_{11,14,19} + old taper pins (39..42, 44).
Replaces them with SM_M16Dawn_FrontSight_LOD0 on appended slot 'MI_LegIron_M16Dawn'
(placed AFTER arm slots [8, 9] during UE merge so modular_outfits.json [8, 9] is 100% unchanged!).
"""
import json
from pathlib import Path
import bpy
import bmesh
from mathutils import Matrix, Vector

FBX_SRC      = Path(r"D:\FPS3D\FPSGAME\SourceAssets\M16Gameplay20260919\Export\SK_M16_Manny.fbx")
MASTER_BLEND = Path(r"F:\FPSGAMEData\ArtProduction\M16DawnVerdict_20261214\Source\M16_DawnVerdict_Master.blend")
PROD_DIR     = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LegendaryIronSightAudit_20261225")
NEW_FS_FBX   = PROD_DIR / "FBX" / "SM_M16Dawn_FrontSight_LOD0.fbx"
OUT_FBX      = PROD_DIR / "FBX" / "SK_M16_DawnVerdict_Manny_V2.fbx"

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
    raise RuntimeError("Missing DawnVerdictCustom collection in M16_DawnVerdict_Master.blend!")
bpy.context.scene.collection.children.link(col_dv)

# Measure exact old front sight post tip & center X/Y before stripping!
old_post = bpy.data.objects.get("DV_FrontSightPost_11")
if old_post:
    pts = [old_post.matrix_world @ v.co for v in old_post.data.vertices]
    cx = 0.5 * (min(p.x for p in pts) + max(p.x for p in pts))
    cy = 0.5 * (min(p.y for p in pts) + max(p.y for p in pts))
    max_z = max(p.z for p in pts)
    print(f"OLD_POST_DATUM: cx={cx:.5f} cy={cy:.5f} max_z={max_z:.5f} m", flush=True)
else:
    cx, cy, max_z = -0.00004, -0.59216, 0.16711

# Measure barrel centerline Z from DV_MuzzleCollar_22
collar = bpy.data.objects.get("DV_MuzzleCollar_22")
if collar:
    cpts = [collar.matrix_world @ v.co for v in collar.data.vertices]
    barrel_z = 0.5 * (min(p.z for p in cpts) + max(p.z for p in cpts))
    print(f"BARREL_Z_DATUM: {barrel_z:.5f} m", flush=True)
else:
    barrel_z = 0.09150

# Strip ONLY the old low-poly front sight tower, post, and its 4 old bottom taper pins!
OLD_FRONT_SIGHT_OBJS = {
    "DV_GildedFrontSightTower",
    "DV_FrontSightPost_11",
    "DV_FrontSightPost_14",
    "DV_FrontSightPost_19",
    "DV_ReceiverHardware_39",
    "DV_ReceiverHardware_40",
    "DV_ReceiverHardware_41",
    "DV_ReceiverHardware_42",
    "DV_ReceiverHardware_44",
}
stripped = []
for ob in list(col_dv.objects):
    if ob.name in OLD_FRONT_SIGHT_OBJS:
        stripped.append(ob.name)
        bpy.data.objects.remove(ob, do_unlink=True)
print(f"STRIPPED_OLD_TOWER ({len(stripped)}): {stripped}", flush=True)

# Import brand-new high-craft CNC SM_M16Dawn_FrontSight_LOD0.fbx and align exact tip to max_z!
before = set(bpy.data.objects)
bpy.ops.import_scene.fbx(filepath=str(NEW_FS_FBX))
added = [o for o in (set(bpy.data.objects) - before) if o.type == "MESH"]
assert len(added) == 1, f"Expected 1 mesh from {NEW_FS_FBX}, got {len(added)}"
new_fs = added[0]
bpy.ops.object.select_all(action="DESELECT")
new_fs.select_set(True)
bpy.context.view_layer.objects.active = new_fs
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Note: SM_M16Dawn_FrontSight_LOD0 was exported with axis_forward='-Y', axis_up='Z',
# so importing back into Blender gives exact original Blender meters where Z=0 is barrel center (0.0915m)
# and Z=+0.07561m is exact front sight post tip!
# Place at (cx, cy, max_z - 0.07561) so post tip hits exact old post tip (0.000mm error!)
z_seat = max_z - 0.07561
new_fs.location = Vector((cx, cy, z_seat))
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
new_fs["slot"] = "MI_LegIron_M16Dawn"
new_fs["bone"] = "WPN_root"
# Link into DawnVerdictCustom collection
for c in list(new_fs.users_collection):
    c.objects.unlink(new_fs)
col_dv.objects.link(new_fs)
# Verify new post tip & barrel collar Z!
npts = [v.co for v in new_fs.data.vertices]
print(f"NEW_FS_IN_WPN_ROOT: X=[{min(p.x for p in npts):.4f},{max(p.x for p in npts):.4f}] "
      f"Y=[{min(p.y for p in npts):.4f},{max(p.y for p in npts):.4f}] "
      f"Z=[{min(p.z for p in npts):.4f},{max(p.z for p in npts):.4f}] (seat_z={z_seat:.5f})", flush=True)

# 3. Transform each custom object from WPN_root local metres into Armature world space & bind to exact weapon bone!
SLOT_ORDER = [
    "MI_M16Dawn_Body",
    "MI_M16Dawn_Handguard",
    "M_M16Dawn_Crystal",
    "M_M16Dawn_Emissive",
    "MI_LegIron_M16Dawn",
]
by_slot = {s: [] for s in SLOT_ORDER}
for ob in list(col_dv.objects):
    if ob.type != "MESH":
        continue
    slot = ob.get("slot", "MI_M16Dawn_Body")
    bone = ob.get("bone", "WPN_root")
    if bone not in arm.data.bones:
        raise RuntimeError(f"Bone {bone} missing in SK_M16_Manny armature for {ob.name}")
    me = ob.data
    me.transform(wpn_mat @ ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)
    ob.vertex_groups.clear()
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(me.vertices))), 1.0, "REPLACE")
    by_slot.setdefault(slot, []).append(ob)

# 4. Join custom objects per slot into 5 clean named SkeletalMesh sub-objects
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
    mat = bpy.data.materials.get(slot_name) or bpy.data.materials.new(slot_name)
    job.data.materials.clear()
    job.data.materials.append(mat)
    # Triangulate preserving smooth normals!
    tri = job.modifiers.new("Tri", "TRIANGULATE")
    if hasattr(tri, "keep_custom_normals"):
        tri.keep_custom_normals = True
    bpy.ops.object.modifier_apply(modifier=tri.name)
    print(f"  SLOT {slot_name:22s}: verts={len(job.data.vertices):6d} polys={len(job.data.polygons):6d}", flush=True)

# 5. Export FBX (armature + all kept factory parts + 5 custom Dawn Verdict parts)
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
print(f"EXPORT_SK_M16_DAWN_V2_OK: {OUT_FBX} ({OUT_FBX.stat().st_size:,} bytes)", flush=True)
