"""Split SVCh factory flash hider (`WELD#2`, Y=75.288..81.627 cm, 2681 verts) into its own
material section `SVCH_FactoryMuzzle` (slot 9) while keeping slots 0..8, bare barrel crown
(`WELD#1`, Y=64.516..75.359 cm, R=0.861 cm), UVs, normals, SightFinish vertex colors, skin
weights, and SightsR2 WPN_bolt bind pre-compensation (857 verts) 100% preserved.

Outputs (on F: drive per FPSGAME WORKFLOW 4.1):
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/SVCH_RealFoldingSights_SplitMuzzle_Editable.blend
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/SK_SVCH_RealFoldingSights_SplitMuzzle.fbx
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/SVCH_MuzzleRefit_20261223/split_receipt.json
"""
import bpy
import hashlib
import json
import numpy as np
from collections import defaultdict, deque
from pathlib import Path
from mathutils import Vector

PRJ = Path(r"D:\FPS3D\FPSGAME")
SRC_BLEND = PRJ / "SourceAssets" / "SVCHReplacement20261018" / "RealSights20261019" / "SVCH_RealFoldingSights_Editable.blend"
BOLT_RECIPE = PRJ / "SourceAssets" / "SVCHReplacement20261018" / "SightsR2" / "bolt_fit_recipe.json"
OUT_F = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\SVCH_MuzzleRefit_20261223")
OUT_F.mkdir(parents=True, exist_ok=True)
OUT_BLEND = OUT_F / "SVCH_RealFoldingSights_SplitMuzzle_Editable.blend"
OUT_FBX = OUT_F / "SK_SVCH_RealFoldingSights_SplitMuzzle.fbx"

bpy.ops.wm.open_mainfile(filepath=str(SRC_BLEND), load_ui=False)
bpy.context.preferences.filepaths.save_version = 0

rig = bpy.data.objects["SK_M4_Infima"]
rig.data.pose_position = "REST"

# 1. Identify exact welded factory flash hider island on SVCH_New_barrel (Y in [75.2, 81.7] cm)
barrel = bpy.data.objects["SVCH_New_barrel"]
me = barrel.data
mw = barrel.matrix_world
pts_cm = np.array([(mw @ v.co)[:] for v in me.vertices]) * 100.0

# Quantized vertex position welding (0.1 mm) matching our geometry inspection
qpos = np.round(pts_cm * 100.0).astype(int)
vmap = {}
canon = np.zeros(len(pts_cm), dtype=int)
for i, k in enumerate(map(tuple, qpos)):
    if k not in vmap:
        vmap[k] = len(vmap)
    canon[i] = vmap[k]

adj = defaultdict(set)
for p in me.polygons:
    vs = [canon[vi] for vi in p.vertices]
    for a in vs:
        for b in vs:
            if a != b:
                adj[a].add(b)

vis = set()
muzzle_canon = set()
bare_barrel_canon = set()
for ci in range(len(vmap)):
    if ci in vis:
        continue
    comp = []
    q = deque([ci])
    vis.add(ci)
    while q:
        u = q.popleft()
        comp.append(u)
        for nb in adj[u]:
            if nb not in vis:
                vis.add(nb)
                q.append(nb)
    cset = set(comp)
    vidx = [i for i in range(len(pts_cm)) if canon[i] in cset]
    ymin = float(pts_cm[vidx, 1].min())
    ymax = float(pts_cm[vidx, 1].max())
    if ymin > 75.0 and ymax > 81.0:
        muzzle_canon.update(cset)
    elif 64.0 < ymin < 65.0 and 75.0 < ymax < 76.0:
        bare_barrel_canon.update(cset)

muzzle_verts = [i for i in range(len(pts_cm)) if canon[i] in muzzle_canon]
bare_verts = [i for i in range(len(pts_cm)) if canon[i] in bare_barrel_canon]
assert len(muzzle_verts) == 2681, f"Expected 2681 factory flash hider verts, got {len(muzzle_verts)}"
assert len(bare_verts) == 334, f"Expected 334 bare barrel verts, got {len(bare_verts)}"

# 2. Add SVCH_FactoryMuzzle material slot (cloned from KVInhibitor_barrel) and assign factory flash hider faces
base_mat = barrel.data.materials[0]
assert base_mat is not None and base_mat.name == "KVInhibitor_barrel", f"Unexpected barrel mat: {base_mat}"
fm_mat = bpy.data.materials.get("SVCH_FactoryMuzzle")
if fm_mat is None:
    fm_mat = base_mat.copy()
    fm_mat.name = "SVCH_FactoryMuzzle"
barrel.data.materials.append(fm_mat)
fm_slot_idx = len(barrel.data.materials) - 1

muzzle_poly_count = 0
barrel_poly_count = 0
for p in me.polygons:
    in_m = [canon[vi] in muzzle_canon for vi in p.vertices]
    if all(in_m):
        p.material_index = fm_slot_idx
        muzzle_poly_count += 1
    elif any(in_m):
        raise RuntimeError(f"Polygon {p.index} straddles factory muzzle boundary!")
    else:
        barrel_poly_count += 1

assert muzzle_poly_count > 1000, f"Unexpected muzzle_poly_count={muzzle_poly_count}"
me.update()

# Save editable master .blend (BEFORE bolt export pre-compensation, identical to author_real_sights.py!)
bpy.ops.wm.save_as_mainfile(filepath=str(OUT_BLEND))

# 3. Export FBX with exact SightsR2 WPN_bolt pre-compensation (857 verts) and deterministic slot order:
#    Keep SVCH_BareArmsV9 FIRST so MI_Manny_01=0, MI_Manny_02=1 (preserving modular_outfits.json [0,1]!)
#    and append SVCH_FactoryMuzzle at the end.
ordered_names = [
    "SVCH_BareArmsV9",
    "SVCH_New_KVInhibitor",
    "SVCH_New_barrel",
    "SVCH_New_mag",
    "SVCH_New_stock",
    "SVCH_New_bullets",
    "SVCH_RealFolding_front",
    "SVCH_RealFolding_rear",
]
scene_meshes = [ob for ob in bpy.context.scene.objects if ob.type == "MESH"]
assert set(ob.name for ob in scene_meshes) == set(ordered_names), (
    f"Unexpected mesh objects: {[ob.name for ob in scene_meshes]}"
)

d = json.loads(BOLT_RECIPE.read_text(encoding="utf8"))["delta_component_cm"]
shift = Vector((d[0] * 0.01, -d[1] * 0.01, d[2] * 0.01))
copies = []
bolt_count = 0
for name in ordered_names:
    ob = bpy.data.objects[name]
    c = ob.copy()
    c.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(c)
    # Remove any unused None trailing slots on sights so FBX material list stays spotless
    for idx_m in range(len(c.data.materials) - 1, -1, -1):
        if c.data.materials[idx_m] is None:
            used = any(p.material_index == idx_m for p in c.data.polygons)
            if not used:
                c.data.materials.pop(index=idx_m)
    group = c.vertex_groups.get("WPN_bolt")
    if group:
        local = c.matrix_world.inverted().to_3x3() @ shift
        for v in c.data.vertices:
            if any(g.group == group.index and g.weight > 0.999 for g in v.groups):
                v.co += local
                bolt_count += 1
    copies.append(c)

assert bolt_count == 857, f"Expected 857 WPN_bolt vertices, got {bolt_count}"

bpy.ops.object.select_all(action="DESELECT")
for ob in copies:
    ob.select_set(True)
bpy.context.view_layer.objects.active = copies[0]
bpy.ops.object.join()
combined = bpy.context.object
combined.name = "SVCH_RealFoldingSights"

# Enforce exact material slot order: slots 0..8 identical to live SK_SVCH_RealFoldingSights + slot 9 = SVCH_FactoryMuzzle!
desired_order = [
    "MI_Manny_01",
    "MI_Manny_02",
    "KVInhibitor_PartA",
    "KVInhibitor_PartB",
    "KVInhibitor_barrel",
    "KVInhibitor_mag",
    "KVInhibitor_stock",
    "bullet_338lp",
    "SVCH_New_FactorySights",
    "SVCH_FactoryMuzzle",
]
cur_mats = [m.name for m in combined.data.materials]
assert set(cur_mats) == set(desired_order), f"Slot set mismatch: {cur_mats}"
if cur_mats != desired_order:
    old_to_new = {cur_mats.index(nm): desired_order.index(nm) for nm in desired_order}
    mat_objs = {m.name: m for m in combined.data.materials}
    # IMPORTANT: Blender's materials.clear() zeroes every polygon's material_index to 0,
    # so capture remapped indices first and apply foreach_set AFTER repopulating slots!
    new_poly_mats = [old_to_new[p.material_index] for p in combined.data.polygons]
    combined.data.materials.clear()
    for nm in desired_order:
        combined.data.materials.append(mat_objs[nm])
    combined.data.polygons.foreach_set("material_index", new_poly_mats)
    combined.data.update()

from collections import Counter
poly_counts = Counter(p.material_index for p in combined.data.polygons)
expected_polys = {
    0: 5946,   # MI_Manny_01
    1: 31140,  # MI_Manny_02
    2: 13075,  # KVInhibitor_PartA
    3: 3952,   # KVInhibitor_PartB
    4: 7528,   # KVInhibitor_barrel (10660 - 3132)
    5: 3716,   # KVInhibitor_mag
    6: 11720,  # KVInhibitor_stock
    7: 1152,   # bullet_338lp
    8: 37264,  # SVCH_New_FactorySights
    9: 3132,   # SVCH_FactoryMuzzle
}
assert dict(poly_counts) == expected_polys, f"Polygon material counts mismatch! Got {dict(poly_counts)}"

final_mats = [m.name for m in combined.data.materials]
assert final_mats == desired_order, f"Final slot order mismatch: {final_mats}"

bpy.ops.object.select_all(action="DESELECT")
combined.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(
    filepath=str(OUT_FBX),
    use_selection=True,
    object_types={"MESH", "ARMATURE"},
    axis_forward="-Y",
    axis_up="Z",
    add_leaf_bones=False,
    bake_anim=False,
    mesh_smooth_type="OFF",
    use_tspace=False,
    colors_type="LINEAR",
)

receipt = {
    "source_blend": str(SRC_BLEND),
    "editable_blend": str(OUT_BLEND),
    "fbx": str(OUT_FBX),
    "fbx_sha256": hashlib.sha256(OUT_FBX.read_bytes()).hexdigest(),
    "material_slots": final_mats,
    "factory_muzzle_verts": len(muzzle_verts),
    "factory_muzzle_polys": muzzle_poly_count,
    "bare_barrel_verts": len(bare_verts),
    "barrel_other_polys": barrel_poly_count,
    "bolt_compensated_verts": bolt_count,
    "factory_muzzle_y_cm": [round(float(pts_cm[muzzle_verts, 1].min()), 4), round(float(pts_cm[muzzle_verts, 1].max()), 4)],
    "bare_barrel_y_cm": [round(float(pts_cm[bare_verts, 1].min()), 4), round(float(pts_cm[bare_verts, 1].max()), 4)],
}
(OUT_F / "split_receipt.json").write_text(json.dumps(receipt, indent=2), encoding="utf8")
print("SVCH_SPLIT_MUZZLE_EXPORT_OK", json.dumps(receipt), flush=True)
