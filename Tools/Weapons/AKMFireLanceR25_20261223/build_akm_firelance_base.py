"""Build Trimmed AKM Skeletal Host Base (SK_AKM_FireLance_Base.fbx) from live SK_AKM_MannyNative.fbx
for the Meshy Ember Railgun V4 (full sculptural receiver, armored trigger guard, CNC flared magwell,
dual-sided hollow stator window & 360-deg spinning crimson core rotor).

Preserves 100.0% of:
  - Exact SK_M4_Infima 100-bone armature (identical to /Game/Weapons/M4HK416Replica/SK_M4_HK416_Skeleton!)
  - Exact 6 C++-verified MaterialSlotNames:
      M_AKM_Soviet_Magazine, M_AKM_Soviet_PBR, M_AKM_FactoryStock,
      M_AKM_FactoryRearGrip, MI_Manny_01, MI_Manny_02
  - 100% of intact Factory Wood Stock (768 polys), Factory Wood Rear Grip (396 polys),
    Factory 30rd Curved Magazine (2,776 polys), and Manny 1P Arms!

Replaces all legacy AKM stamped steel receiver / bolt carrier / trigger / handguard / barrel faces
in `M_AKM_Soviet_PBR` with ONE microscopic hidden placeholder triangle buried inside the solid rear
trunnion `(X=0.08, Y=-6.50, Z=5.00)` weighted to `WPN_root`. This preserves all 6 MaterialSlotNames
and all 100 animated bones while guaranteeing ZERO legacy steel ever pokes into the hollow furnace
chamber, spinning crimson rotor, trigger guard, or flared CNC magwell!
"""
from pathlib import Path
import json
import bmesh
import bpy
from mathutils import Vector

SRC_FBX = Path(r"D:\FPS3D\FPSGAME\SourceAssets\PhantomRearGripIntegration20260913\AKM\SK_AKM_MannyNative.fbx")
OUT_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\AKMIronSturgeon\Meshy_EmberRailgun_20261223\V4_UE_Master\FBX")
OUT_FBX = OUT_DIR / "SK_AKM_FireLance_Base.fbx"
OUT_REP = OUT_DIR / "sk_akm_firelance_base_report.json"
OUT_DIR.mkdir(parents=True, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(SRC_FBX), automatic_bone_orientation=False)

arm = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"][0]
wpn_b = arm.data.bones.get("WPN_root")
assert wpn_b is not None, "Missing WPN_root bone in SK_AKM_MannyNative.fbx"
wpn_mat = arm.matrix_world @ wpn_b.matrix_local

akm_mesh_obj = bpy.data.objects.get("AKM_Soviet_Native")
assert akm_mesh_obj is not None, "Missing AKM_Soviet_Native mesh object"

pbr_slot = next((i for i, m in enumerate(akm_mesh_obj.data.materials) if m and m.name == "M_AKM_Soviet_PBR"), None)
assert pbr_slot is not None, "Missing M_AKM_Soviet_PBR slot"
vg_root = akm_mesh_obj.vertex_groups.get("WPN_root")
assert vg_root is not None, "Missing WPN_root vertex group on AKM_Soviet_Native"

me = akm_mesh_obj.data
mw_inv = akm_mesh_obj.matrix_world.inverted()

bm = bmesh.new()
bm.from_mesh(me)
bm.faces.ensure_lookup_table()

del_faces = [f for f in bm.faces if f.material_index == pbr_slot]
bmesh.ops.delete(bm, geom=del_faces, context="FACES")

# Remove orphaned vertices left behind by deleting legacy M_AKM_Soviet_PBR faces
orphan_verts = [v for v in bm.verts if not v.link_faces]
if orphan_verts:
    bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

# Add ONE microscopic buried placeholder triangle in M_AKM_Soviet_PBR inside the solid rear trunnion
# (UE WPN_root cm: X=0.08, Y=-6.50, Z=5.00; 0.05 mm size) so UE keeps all 6 exact MaterialSlotNames!
def ue_cm_to_obj_local(x_cm, y_cm, z_cm):
    p_wpn = Vector((x_cm * 0.01, -y_cm * 0.01, z_cm * 0.01))
    return mw_inv @ (wpn_mat @ p_wpn)

v0 = bm.verts.new(ue_cm_to_obj_local(0.08, -6.50, 5.00))
v1 = bm.verts.new(ue_cm_to_obj_local(0.085, -6.50, 5.00))
v2 = bm.verts.new(ue_cm_to_obj_local(0.08, -6.495, 5.005))
f_ph = bm.faces.new((v0, v1, v2))
f_ph.material_index = pbr_slot

bm.to_mesh(me)
bm.free()
me.update()

# Weight the 3 newly appended placeholder vertices 100% to WPN_root!
n_verts = len(me.vertices)
vg_root.add([n_verts - 3, n_verts - 2, n_verts - 1], 1.0, "REPLACE")

# Verify exact remaining faces per mesh!
summary = {"source_fbx": str(SRC_FBX), "out_fbx": str(OUT_FBX), "deleted_legacy_faces": len(del_faces), "kept_pbr_faces": 1, "meshes": {}}
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        slot_cnt = {}
        for p in o.data.polygons:
            mn = o.data.materials[p.material_index].name if p.material_index < len(o.data.materials) else "NONE"
            slot_cnt[mn] = slot_cnt.get(mn, 0) + 1
        summary["meshes"][o.name] = slot_cnt

print("TRIMMED_AKM_BASE_SUMMARY:", json.dumps(summary, indent=2))
assert summary["meshes"]["AKM_Soviet_Native"].get("M_AKM_Soviet_PBR", 0) == 1
assert summary["meshes"]["AKM_Soviet_Native"].get("M_AKM_FactoryStock", 0) == 768
assert summary["meshes"]["AKM_Soviet_Native"].get("M_AKM_FactoryRearGrip", 0) == 396
assert summary["meshes"]["AKM_FactoryMagazine_Preview"].get("M_AKM_Soviet_Magazine", 0) == 2776
assert summary["meshes"]["SK_Manny_Arms_Export"].get("MI_Manny_01", 0) > 0

# Export FBX with IDENTICAL Blender->UE SkeletalMesh settings (zero extra root bone, exact SK_M4_Infima!)
bpy.ops.object.select_all(action="DESELECT")
arm.select_set(True)
for o in bpy.context.scene.objects:
    if o.type == "MESH":
        o.select_set(True)
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    mesh_smooth_type="EDGE",
    use_tspace=True,
    add_leaf_bones=False,
    primary_bone_axis="Y",
    secondary_bone_axis="X",
    armature_nodetype="NULL",
    bake_anim=False,
    axis_forward="-Y",
    axis_up="Z",
    apply_unit_scale=True,
    global_scale=1.0,
    bake_space_transform=False,
    path_mode="AUTO",
)
OUT_REP.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print("EXPORT_SK_AKM_FIRELANCE_BASE_OK:", OUT_FBX)
