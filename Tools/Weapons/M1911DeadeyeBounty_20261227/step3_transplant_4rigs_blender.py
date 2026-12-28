"""Step 3: transplant the baked Deadeye Bounty body onto the 4 live M1911 rigs (Single / Left / Dual r / Dual l).

For each live FBX (exported in step0 from the running project):
  - keep arms (slots 0-2, all MorphTargets) and the factory magazines (M_N9_Magazine / M_N9_ReserveMagazine)
  - delete the factory Crown / Chassis / Walnut faces
  - append DE_{Crown,Chassis,Walnut,Pips}_Merged from the baked master, mapped from the Single-rig space through
    each rig's WPN_root rest matrix, re-bound to the rig's slot materials (M_N9_Crown / M_N9_Chassis / M_N9_Walnut)
    plus the new M_N9_DeadeyePips slot (appended last)
  - unwrap the UE EMPTY->ARMATURE wrapper so UE re-imports onto the exact live skeleton (no *_001 bones)
Writes Model_R1/FBX/SK_*_DeadeyeBounty*.fbx and a receipt.
"""
import json
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix

PROD = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227")
REF = PROD / "RefExport"
BAKED = PROD / "Model_R3" / "M1911_DE_BakedMaster.blend"
FBX_DIR = PROD / "Model_R3" / "FBX"
FBX_DIR.mkdir(parents=True, exist_ok=True)
assert BAKED.is_file(), BAKED

RIGS = [
    ("SK_N9_DeadeyeBounty_Manny", REF / "SK_N9_Manny.fbx"),
    ("SK_N9_DeadeyeBounty_Left", REF / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_r", REF / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_l", REF / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", REF / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", REF / "SK_Dual_N9_MW19_l.fbx"),
]
REPLACED = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut")
PARTS = {"DE_Crown_Merged": "M_N9_Crown", "DE_Chassis_Merged": "M_N9_Chassis",
         "DE_Walnut_Merged": "M_N9_Walnut", "DE_Pips_Merged": "M_N9_DeadeyePips"}


def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


def strip_suffix(n):
    return n.split(".")[0]


# Single-rig WPN_root reference (authoring space)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
ROOT_SINGLE = root_matrix(arm0).copy()
SINGLE_BONES = {b.name: (arm0.matrix_world @ b.head_local).copy() for b in arm0.data.bones if b.name.startswith(("WPN_", "N9_"))}

receipt = {}
for out_stem, src in RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src), use_custom_normals=True, ignore_leaf_bones=False)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ref = [o for o in bpy.data.objects if o.type == "MESH"][0]
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    slot_names = [strip_suffix(m.name) if m else "" for m in ref.data.materials]
    # Live FBX material names come back as MI names for arms; map by index for the weapon slots
    live_slots = ["M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand", "M_N9_Crown", "M_N9_Chassis",
                  "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine"][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    M = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M.to_3x3().determinant() < 0
    # bone layout parity relative to WPN_root
    parity = []
    for bn, hp in SINGLE_BONES.items():
        b = arm.data.bones.get(bn)
        if b is None:
            parity.append((bn, "missing"))
            continue
        got = arm.matrix_world @ b.head_local
        err = (got - M @ hp).length * 1000.0
        if err > 0.05:
            parity.append((bn, round(err, 3)))

    # delete factory Crown / Chassis / Walnut faces
    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED}
    for f in bme.faces:
        f.select = f.material_index in kill_idx
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_loose()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    # pips material slot (appended last)
    pip_mat = bpy.data.materials.new("M_N9_DeadeyePips")
    mat_by_slot["M_N9_DeadeyePips"] = pip_mat
    ref.data.materials.append(pip_mat)

    with bpy.data.libraries.load(str(BAKED), link=False) as (src_data, dst_data):
        dst_data.objects = list(PARTS.keys())
    joins, remapped = [], {}
    ref_uv = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    inv_ref = ref.matrix_world.inverted()
    for o in dst_data.objects:
        bpy.context.collection.objects.link(o)
        target = mat_by_slot[PARTS[o.name]]
        o.data.materials.clear()
        o.data.materials.append(target)
        if o.data.uv_layers:
            o.data.uv_layers[0].name = ref_uv
        if o.name == "DE_Pips_Merged":
            # encode the tally index (0 = front-most ... 6 = rear-most) in UV.x so UE can light N of 7 pips
            tally = [-98.5 + i * 11.4 for i in range(7)]
            uvl = o.data.uv_layers[0].data
            for poly in o.data.polygons:
                for li in poly.loop_indices:
                    y_mm = (o.matrix_world @ o.data.vertices[o.data.loops[li].vertex_index].co).y * 1000.0
                    k = min(range(7), key=lambda i: abs(tally[i] - y_mm))
                    uvl[li].uv = ((k + 0.5) / 7.0, 0.5)
        # bone-name safety: any group not in this rig falls back to WPN_root
        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                idx = [v.index for v in o.data.vertices if any(g.group == vg.index and g.weight > 0 for g in v.groups)]
                if idx:
                    remapped[vg.name] = len(idx)
                    root = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                    for v in o.data.vertices:
                        for g in v.groups:
                            if g.group == vg.index and g.weight > 0:
                                root.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)
        bm_ = bmesh.new(); bm_.from_mesh(o.data)
        ng = [f for f in bm_.faces if len(f.verts) > 4]
        if ng:
            bmesh.ops.triangulate(bm_, faces=ng)
        bm_.to_mesh(o.data); bm_.free()
        o.data.transform(inv_ref @ M @ o.matrix_world)
        if mirrored:
            o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins:
        o.select_set(True)
    ref.select_set(True)
    bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()
    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert morphs_after == morphs_before, (out_stem, morphs_before, morphs_after)

    # drop now-empty factory slots? keep order: arms, Crown, Chassis, Walnut, Magazine(s), Pips
    final_slots = [m.name if m else "" for m in ref.data.materials]

    # unwrap UE FBX EMPTY wrapper -> exact root bone name
    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); ref.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out = FBX_DIR / f"{out_stem}.fbx"
    bpy.ops.export_scene.fbx(filepath=str(out), use_selection=True, object_types={"ARMATURE", "MESH"},
                             use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
                             bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z")
    tri = sum(len(p.vertices) - 2 for p in ref.data.polygons)
    receipt[out_stem] = {"src": str(src), "fbx": str(out), "bytes": out.stat().st_size, "root": root_name,
                         "bones": len(bones), "morphs": [morphs_before, morphs_after], "tris": tri,
                         "slots": final_slots, "mirrored": mirrored, "bone_parity_issues": parity,
                         "remapped_groups": remapped}
    print("TRANSPLANT_OK", out_stem, json.dumps(receipt[out_stem], ensure_ascii=False)[:600], flush=True)

(PROD / "Model_R3" / "transplant_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
print("STEP3_DEADEYE_TRANSPLANT_DONE")
