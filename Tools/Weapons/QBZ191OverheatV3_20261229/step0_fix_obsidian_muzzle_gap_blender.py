r"""Step 0: Surgical Muzzle Seam Fix on SK_QBZ191_Obsidian_Manny (Slot 4: M_QBZ191_Flash_Hider).
  Root cause proven on live UE5 export (LiveAfterFix/SK/qbz191_obsidian.fbx):
    - Slot 1 (M_Obsidian_B spiral barrel) ends cleanly at WPN_root Y = -53.728 cm.
    - Slot 4 (M_QBZ191_Flash_Hider, default factory muzzle) had 8 stray needle-sliver triangles extending
      to -53.42 cm while its solid cylindrical body started at -54.842 cm -> 1.114 cm visible floating gap!
  Fix (100% non-destructive to all 11 other slots, 16 MorphTargets, 101 bones, and V3 UGR-2 seals):
    1. Immutable SHA-256 backup of live SK_QBZ191_Obsidian_Manny.uasset.
    2. Delete ONLY the 8 stray sliver faces on Slot 4 (WPN_Y > -54.45 cm).
    3. Translate intact Slot 4 vertices +0.0135 m (+1.35 cm) rearward along WPN_root across base mesh AND all
       16 shape keys -> rear collar seats flush at -53.492 cm (2.36 mm solid mechanical overlap onto barrel!).
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

LIVE_UASSET = Path(r"D:\FPS3D\FPSGAME\Content\Weapons\QBZ191\Obsidian20261216\SK_QBZ191_Obsidian_Manny.uasset")
SRC_FBX     = Path(r"D:\FPS3D\FPSGAME\Work\RearGripLowerSealAudit_20261229\LiveAfterFix\SK\qbz191_obsidian.fbx")
PROD_DIR    = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\QBZ191OverheatV3_20261229")
BAK_DIR     = PROD_DIR / "Backup_BeforeV3"
FBX_OUT     = PROD_DIR / "FBX" / "SK_QBZ191_Obsidian_Manny_MuzzleFixed.fbx"
RECEIPT_OUT = PROD_DIR / "step0_muzzle_fix_blender_receipt.json"

BAK_DIR.mkdir(parents=True, exist_ok=True)
FBX_OUT.parent.mkdir(parents=True, exist_ok=True)

# 1. Immutable pre-fix backup of SK_QBZ191_Obsidian_Manny.uasset
bak_uasset = BAK_DIR / "SK_QBZ191_Obsidian_Manny_BeforeMuzzleFix.uasset"
if not bak_uasset.exists():
    shutil.copy2(LIVE_UASSET, bak_uasset)
bak_sha = hashlib.sha256(bak_uasset.read_bytes()).hexdigest().upper()
print(f"BACKUP_SK_OK: {bak_uasset.name} sha256={bak_sha[:16]}...", flush=True)

# 2. Load exact live post-V3-seal FBX into clean Blender 5.1 scene
assert SRC_FBX.is_file(), f"Missing live post-seal FBX: {SRC_FBX}"
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.import_scene.fbx(filepath=str(SRC_FBX), use_anim=False)

arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ob  = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
me  = ob.data

# Strip any EMPTY parent wrapper & lock exact root bone name (zero `_001` contamination!)
if arm.parent and arm.parent.type == "EMPTY":
    emp = arm.parent
    mw_arm = arm.matrix_world.copy()
    mw_ob  = ob.matrix_world.copy()
    arm.parent = None
    arm.matrix_world = mw_arm
    ob.matrix_world = mw_ob
    bpy.data.objects.remove(emp, do_unlink=True)
arm.name = "SK_M4_Infima"
arm.data.name = "SK_M4_Infima"

n_bones_before = len(arm.data.bones)
n_sk_before    = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
n_mats_before  = len(me.materials)
assert n_bones_before == 100, f"Unexpected bone count: {n_bones_before}"
assert n_sk_before == 16, f"Unexpected morph count: {n_sk_before}"
assert n_mats_before == 12, f"Unexpected material slot count: {n_mats_before}"

# Compute exact orthonormal WPN_root frame (Blender local: barrel runs along -Y!)
bm_wpn = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
loc_w, rot_w, _ = bm_wpn.decompose()
wpn_ortho = rot_w.to_matrix().to_4x4()
wpn_ortho.translation = loc_w
ob_to_wpn = wpn_ortho.inverted() @ ob.matrix_world
wpn_to_ob = ob_to_wpn.inverted()

# 3. Surgical Slot 4 cleanup & +1.35 cm rearward seat shift (preserving ALL shape keys & custom normals!)
bm = bmesh.new()
bm.from_mesh(me)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

sk_layers = list(bm.verts.layers.shape.values())

stray_faces = []
for f in bm.faces:
    if f.material_index == 4:
        max_y = max((ob_to_wpn @ v.co).y for v in f.verts)
        if max_y > -0.5445:
            stray_faces.append(f)

assert len(stray_faces) == 8, f"Expected 8 stray Slot 4 sliver faces, got {len(stray_faces)}"
bmesh.ops.delete(bm, geom=stray_faces, context="FACES")

# Remove any orphaned vertices left by stray face deletion
orphan_verts = [v for v in bm.verts if not v.link_faces]
if orphan_verts:
    bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

# Collect all remaining Slot 4 vertices (verify strictly disjoint from all other slots!)
s4_verts = set()
other_verts = set()
for f in bm.faces:
    if f.material_index == 4:
        for v in f.verts:
            s4_verts.add(v)
    else:
        for v in f.verts:
            other_verts.add(v)
shared = s4_verts & other_verts
assert len(shared) == 0, f"Slot 4 shares {len(shared)} vertices with other slots!"

before_s4_ys = [(ob_to_wpn @ v.co).y * 100.0 for v in s4_verts]
before_s1_min_y = min((ob_to_wpn @ v.co).y * 100.0 for f in bm.faces if f.material_index == 1 for v in f.verts)

# Shift Slot 4 rearward along WPN_root +Y by +0.0135 m (+1.35 cm):
#   -54.842 cm -> -53.492 cm, locking 2.36 mm solidly into barrel end (-53.728 cm)!
SHIFT_M = 0.0135
delta_wpn = Vector((0.0, SHIFT_M, 0.0))
# Linear object-space delta vector (independent of position)
delta_ob = (wpn_to_ob.to_3x3() @ delta_wpn)

for v in s4_verts:
    v.co += delta_ob
    for lay in sk_layers:
        v[lay] += delta_ob

after_s4_ys = [(ob_to_wpn @ v.co).y * 100.0 for v in s4_verts]
bm.to_mesh(me)
bm.free()
me.update()

n_sk_after = len(me.shape_keys.key_blocks) - 1 if me.shape_keys else 0
assert n_sk_after == n_sk_before, f"Shape key drift: {n_sk_after} != {n_sk_before}"
assert len(me.materials) == n_mats_before, f"Slot count drift: {len(me.materials)} != {n_mats_before}"

for o in bpy.data.objects:
    o.select_set(False)
arm.select_set(True)
ob.select_set(True)
bpy.context.view_layer.objects.active = arm

bpy.ops.export_scene.fbx(
    filepath=str(FBX_OUT),
    use_selection=True,
    object_types={"ARMATURE", "MESH"},
    use_mesh_modifiers=False,
    mesh_smooth_type="FACE",
    add_leaf_bones=False,
    bake_anim=False,
    use_tspace=True,
    axis_forward="-Y",
    axis_up="Z",
)

receipt = {
    "fixed_at": datetime.now().isoformat(),
    "backup_uasset": str(bak_uasset),
    "backup_sha256": bak_sha,
    "fbx_out": str(FBX_OUT),
    "root_bone": arm.name,
    "blender_bones": n_bones_before,
    "expected_ue_bones": 101,
    "morphs": n_sk_after,
    "material_slots": n_mats_before,
    "deleted_stray_faces": len(stray_faces),
    "slot1_barrel_tip_y_cm": round(before_s1_min_y, 3),
    "slot4_before_y_cm": [round(min(before_s4_ys), 3), round(max(before_s4_ys), 3)],
    "slot4_after_y_cm": [round(min(after_s4_ys), 3), round(max(after_s4_ys), 3)],
    "mechanical_overlap_mm": round((max(after_s4_ys) - before_s1_min_y) * 10.0, 2),
}
RECEIPT_OUT.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("STEP0_MUZZLE_FIX_BLENDER_PASS:", json.dumps(receipt), flush=True)
