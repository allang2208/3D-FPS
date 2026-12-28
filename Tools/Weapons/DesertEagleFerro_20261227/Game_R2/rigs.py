import json
from pathlib import Path
import bpy
import bmesh

import os
here=Path(__file__).resolve().parent
weapons=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'
PROD_DIR=Path(globals().get('FERRO_OUTPUT',weapons/here.parent.name/'Game_R6/F'))
REF_DIR=weapons/'DesertEagleSovereignPyre_20261227'/'RefExport'
BAKED_BLEND=PROD_DIR/'DE50_Ferro_Batched.blend'
FBX_DIR=PROD_DIR/'FBX_Published'
FBX_DIR.mkdir(parents=True, exist_ok=True)
assert BAKED_BLEND.is_file(), f"Missing {BAKED_BLEND}"

RIG_SPECS = [
    ("SK_DE50_Ferro_Manny",  REF_DIR / "SK_DE50_Manny.fbx",  True),
    ("SK_Dual_DE50_Ferro_r", REF_DIR / "SK_Dual_DE50_r.fbx", False),
    ("SK_Dual_DE50_Ferro_l", REF_DIR / "SK_Dual_DE50_l.fbx", False),
]

# Blender stores matrices as floats even though the FBX matrix array is double.
# Rebuild the relative cluster transform with the two actual serialized global matrices.
import numpy as np
from io_scene_fbx import export_fbx_bin as fbx
old_pose=fbx.fbx_data_bindpose_element
old_array=fbx.elem_data_single_float64_array
current={}
def pose(*args,**kw):
    # The cluster link and offset are the single bind source. Avoid Blender's second,
    # mesh-only shape-key bind pose and duplicate global armature hierarchy.
    if len(args)==4:return
    root=args[0]
    r=old_pose(*args,**kw)
    assert root.elems[-1].id==b'Pose'
    root.elems.pop()
    current["world"]=np.asarray(r[0],dtype=np.float64)
    return r
def write_array(parent,key,values,*args,**kw):
    if key==b"Transform" and "world" in current:
        current["pending"]=parent
        return None
    if key==b"TransformLink" and current.get("pending") is parent:
        mat=np.array(values,dtype=np.float64).reshape(4,4).T
        offset=np.linalg.solve(mat,current["world"])
        old_array(parent,b"Transform",offset.T.flatten().tolist())
        current.pop("pending")
    return old_array(parent,key,values,*args,**kw)
fbx.fbx_data_bindpose_element=pose
fbx.elem_data_single_float64_array=write_array
receipt = {}

import sys
only_dual='dual' in sys.argv
for out_stem, src_fbx, has_reserve_mag in (RIG_SPECS[1:] if only_dual else RIG_SPECS):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
    ref_mesh = [o for o in bpy.data.objects if o.type == "MESH"][0]
    morphs_before = len(ref_mesh.data.shape_keys.key_blocks) - 1 if ref_mesh.data.shape_keys else 0
    bones_before  = len(arm.data.bones)

    print(
        f"IMPORT_REF {out_stem}: parent={arm.parent.name if arm.parent else None} "
        f"arm={arm.name} scale={tuple(round(v, 4) for v in arm.scale)} "
        f"mesh={ref_mesh.name} bones={bones_before} morphs={morphs_before}",
        flush=True,
    )

    # Identify old weapon material indices (everything EXCEPT MI_BareSkinV10 arm slots 0,1,2!)
    old_wpn_mat_indices = set()
    for i, m in enumerate(ref_mesh.data.materials):
        mn = m.name if m else ""
        if not any(k in mn.lower() for k in ("bareskin", "manny", "arm", "hand", "skin")):
            old_wpn_mat_indices.add(i)

    # Delete ONLY old weapon faces in Edit Mode -> preserves 100.00% of V10 arm verts & ALL Shape Keys!
    bpy.ops.object.select_all(action="DESELECT")
    ref_mesh.select_set(True)
    bpy.context.view_layer.objects.active = ref_mesh
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    bm_e = bmesh.from_edit_mesh(ref_mesh.data)
    for f in bm_e.faces:
        if f.material_index in old_wpn_mat_indices:
            f.select = True
    bmesh.update_edit_mesh(ref_mesh.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT")
    # Isolated face islands at the palm UV seams are part of the original arm.
    # select_loose in FACE mode also selects those triangles. Only remove orphan vertices.
    retained=bmesh.from_edit_mesh(ref_mesh.data)
    bmesh.ops.delete(retained,geom=[v for v in retained.verts if not v.link_faces],context='VERTS')
    bmesh.update_edit_mesh(ref_mesh.data)
    assert sum(len(p.verts)-2 for p in retained.faces)==(2 if has_reserve_mag else 1)*(3994+3715+10834)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Strip old weapon material slots (leaving ONLY the 3 V10 arm slots!)
    while len(ref_mesh.data.materials) > 3:
        ref_mesh.data.materials.pop()

    arm_slot_names = ["M_DE50_Manny_UpperArm", "M_DE50_Manny_Forearm", "M_DE50_Manny_Hand"]
    for idx, sname in enumerate(arm_slot_names):
        if idx < len(ref_mesh.data.materials) and ref_mesh.data.materials[idx]:
            ref_mesh.data.materials[idx].name = sname

    # Append our baked Ferro meshes from BAKED_BLEND
    source = BAKED_BLEND if has_reserve_mag else PROD_DIR/'DE50_Ferro_Dual.blend'
    with bpy.data.libraries.load(str(source), link=False) as (data_from, data_to):
        data_to.objects = ["DE50 Ferro • Body", "DE50 Ferro • Magazine"]
    sp_b, sp_m = data_to.objects
    join_targets = [sp_b, sp_m]
    for obj in join_targets:
        bpy.context.collection.objects.link(obj)
        world=obj.matrix_world.copy()
        obj.parent=None
        obj.matrix_world=world
        obj.modifiers.clear()
    # Isolate the magazine slot even when sharing a texture sheet with the receiver.
    for m in list(bpy.data.materials):
        if m.name in ('M_DE50_Magazine','M_DE50_ReserveMagazine'):m.name='Ref_'+m.name
    for mat in sp_b.data.materials:
        mat.name = 'M_DE50_Ferro_Shell' if 'Shell' in mat.name else 'M_DE50_Ferro_Hardware'
    sp_m.data.materials[0]=sp_m.data.materials[0].copy()
    sp_m.data.materials[0].name='M_DE50_Magazine'
    if has_reserve_mag:
        sp_rm = sp_m.copy()
        sp_rm.data = sp_m.data.copy()
        m_res = sp_m.data.materials[0].copy()
        m_res.name = "M_DE50_ReserveMagazine"
        sp_rm.data.materials[0] = m_res
        sp_rm.vertex_groups.clear()
        vg_rb = sp_rm.vertex_groups.new(name="DE_MagazineB")
        vg_rb.add(list(range(len(sp_rm.data.vertices))), 1.0, "REPLACE")
        bpy.context.collection.objects.link(sp_rm)
        join_targets.append(sp_rm)

    # Match ref_mesh UV layer name, triangulate weapon n-gons so FBX exports crisp tangent space
    # for 4K normal maps (leaving V10 arm mesh 100% untouched!), & transform into ref_mesh local space!
    ref_uv_name = ref_mesh.data.uv_layers[0].name if ref_mesh.data.uv_layers else "UVMap"
    inv_m = ref_mesh.matrix_world.inverted()
    for o in join_targets:
        if o.data.uv_layers:
            o.data.uv_layers[0].name = ref_uv_name
        bm_t = bmesh.new()
        bm_t.from_mesh(o.data)
        ngons = [f for f in bm_t.faces if len(f.verts) > 4]
        if ngons:
            bmesh.ops.triangulate(bm_t, faces=ngons)
            bm_t.to_mesh(o.data)
            o.data.update()
        bm_t.free()
        o.data.transform(inv_m @ o.matrix_world, shape_keys=True)
        o.matrix_world = ref_mesh.matrix_world.copy()

    # Join Ferro weapon parts into ref_mesh (preserves 100% of V10 Shape Keys & Armature modifier!)
    bpy.ops.object.select_all(action="DESELECT")
    for o in join_targets:
        o.select_set(True)
    ref_mesh.select_set(True)
    bpy.context.view_layer.objects.active = ref_mesh
    bpy.ops.object.join()

    morphs_after = len(ref_mesh.data.shape_keys.key_blocks) - 1 if ref_mesh.data.shape_keys else 0
    assert morphs_after == morphs_before + 3, f"{out_stem}: morph mismatch {morphs_before} -> {morphs_after}"

    # CRITICAL UE 5.8 FBX ARMATURE UNWRAP (verified bit-identical in PitViperZFightFix_20261227!):
    # UE FBX export creates EMPTY(root_name, scale=0.01) -> ARMATURE(root_name.001, scale=100) -> MESH.
    # Unwrap the EMPTY preserving world matrices and restore `arm.name = root_name` so Blender exports
    # the EXACT original root bone without any extra `*_001` wrapper bone!
    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw = arm.matrix_world.copy()
    ob_mw  = ref_mesh.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None
        arm.matrix_world = arm_mw
        ref_mesh.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref_mesh.name = f"{root_name}_Mesh"
    arm.name = root_name
    arm.data.name = f"{root_name}_ArmData"

    final_mats = [m.name if m else "" for m in ref_mesh.data.materials]
    final_tris = sum(len(p.vertices) - 2 for p in ref_mesh.data.polygons)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    ref_mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm

    out_fbx = FBX_DIR / f"{out_stem}.fbx"
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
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
    receipt[out_stem] = {
        "fbx": str(out_fbx),
        "bytes": out_fbx.stat().st_size,
        "root_name": root_name,
        "bones": bones_before,
        "tris": final_tris,
        "morphs_before": morphs_before,
        "morphs_after": morphs_after,
        "materials": final_mats,
    }
    print(
        f"CLEAN_TRANSPLANT_OK {out_stem} root={root_name} bones={bones_before} "
        f"tris={final_tris} morphs={morphs_after}/{morphs_before} slots={final_mats}",
        flush=True,
    )

(PROD_DIR / ("dual_export.json" if only_dual else "blender_bake_transplant_receipt.json")).write_text(
    json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("STEP2C_CLEAN_3RIG_TRANSPLANT_DONE", flush=True)
