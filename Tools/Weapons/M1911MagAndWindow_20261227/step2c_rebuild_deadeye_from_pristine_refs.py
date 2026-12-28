"""Step 2C (M1911MagAndWindow_20261227):
Rebuild all 6 Deadeye Bounty SkeletalMesh FBXs directly from the pristine UE-exported REF_DIR
factory M1911 rigs (avoiding Blender->FBX->Blender shape-key roundtrip corruption!) by
extracting Deadeye's 4 triangulated weapon slots (Crown/Chassis/Walnut/DeadeyePips) + our
19.20-deg aligned M1911_Native7_Aligned (M_N9_Magazine) and joining onto each pristine rig.
"""
import bmesh
import bpy
from pathlib import Path

PROD_MAG = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911MagAndWindow_20261227")
REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")
DE_SRC_FBX = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\Model_R3\FBX\SK_N9_DeadeyeBounty_Manny.fbx")
MAG_BLEND = PROD_MAG / "M1911_AlignedMags_Master.blend"
DE_OUT_FBX = PROD_MAG / "FBX_Deadeye_Upgraded"
DE_OUT_FBX.mkdir(parents=True, exist_ok=True)
TEMP_PARTS_BLEND = PROD_MAG / "DeadeyeBounty_WeaponParts_Donor.blend"


def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


# 1. Extract the 4 Deadeye weapon slots in single-rig world space (preserving vertex groups, UV0, normals!)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DE_SRC_FBX), use_custom_normals=True, ignore_leaf_bones=False)
de_arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
de_mesh = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
ROOT_DE = root_matrix(de_arm).copy()

# Clear shape keys on donor copy so Edit-Mode separation & triangulation are 100% crisp
if de_mesh.data.shape_keys:
    de_mesh.shape_key_clear()

KEEP_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_DeadeyePips")
slot_indices = {m.name: i for i, m in enumerate(de_mesh.data.materials) if m}
for k in KEEP_SLOTS:
    assert k in slot_indices, (k, list(slot_indices.keys()))

# Bake world transform into mesh vertices & keep ONLY the 4 weapon slots
de_mesh.data.transform(de_mesh.matrix_world)
de_mesh.parent = None
de_mesh.matrix_world = de_mesh.matrix_world.Identity(4)
for mod in list(de_mesh.modifiers):
    de_mesh.modifiers.remove(mod)

bpy.ops.object.select_all(action="DESELECT")
de_mesh.select_set(True); bpy.context.view_layer.objects.active = de_mesh
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="DESELECT")
bme = bmesh.from_edit_mesh(de_mesh.data)
keep_set = {slot_indices[k] for k in KEEP_SLOTS}
for f in bme.faces:
    f.select = (f.material_index not in keep_set)
bmesh.update_edit_mesh(de_mesh.data)
bpy.ops.mesh.delete(type="FACE")
bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_loose(); bpy.ops.mesh.delete(type="VERT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.quads_convert_to_tris(quad_method="BEAUTY", ngon_method="BEAUTY")
bpy.ops.object.mode_set(mode="OBJECT")

# Separate by material into 4 clean named donor objects
bpy.ops.mesh.separate(type="MATERIAL")
donors = []
for o in list(bpy.data.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
        continue
    used_mi = o.data.polygons[0].material_index if o.data.polygons else 0
    m = o.data.materials[used_mi]
    sname = m.name
    o.data.materials.clear()
    o.data.materials.append(m)
    for p in o.data.polygons:
        p.material_index = 0
    o.name = f"DE_PART_{sname}"
    donors.append(o.name)
    print(f"EXTRACTED {o.name} verts={len(o.data.vertices)} tris={len(o.data.polygons)}", flush=True)

bpy.ops.wm.save_as_mainfile(filepath=str(TEMP_PARTS_BLEND))

# 2. Capture pristine single-rig WPN_root matrix
DE_RIGS = [
    ("SK_N9_DeadeyeBounty_Manny",       REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_DeadeyeBounty_Left",        REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_r",      REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_l",      REF_DIR / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_r", REF_DIR / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_DeadeyeBounty_MW19_l", REF_DIR / "SK_Dual_N9_MW19_l.fbx"),
]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=str(DE_RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ROOT_SINGLE = root_matrix(arm0).copy()

REPLACED_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")

for out_stem, src_fbx in DE_RIGS:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src_fbx), use_custom_normals=True, ignore_leaf_bones=False)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ref = max((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    bones = {b.name for b in arm.data.bones}
    morphs_before = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0

    live_slots = [
        "M_N9_Manny_UpperArm", "M_N9_Manny_Forearm", "M_N9_Manny_Hand",
        "M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine", "M_N9_ReserveMagazine",
    ][:len(ref.data.materials)]
    for i, m in enumerate(ref.data.materials):
        if m is not None and i < len(live_slots):
            m.name = live_slots[i]
    mat_by_slot = {m.name: m for m in ref.data.materials if m}

    # Delete factory gun faces (keeping pristine UE arms + ReserveMagazine + 40/8 shape keys!)
    bpy.ops.object.select_all(action="DESELECT")
    ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE"); bpy.ops.mesh.select_all(action="DESELECT")
    bme = bmesh.from_edit_mesh(ref.data)
    kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_SLOTS}
    for f in bme.faces:
        f.select = (f.material_index in kill_idx)
    bmesh.update_edit_mesh(ref.data)
    bpy.ops.mesh.delete(type="FACE")
    bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.mesh.select_loose(); bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")

    em = bpy.data.materials.new("M_N9_DeadeyePips")
    mat_by_slot["M_N9_DeadeyePips"] = em
    ref.data.materials.append(em)

    ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
    M_de = root_matrix(arm) @ ROOT_DE.inverted()
    M_mag = root_matrix(arm) @ ROOT_SINGLE.inverted()
    mirrored = M_mag.to_3x3().determinant() < 0
    inv_ref = ref.matrix_world.inverted()

    joins = []
    # Append 4 Deadeye parts
    with bpy.data.libraries.load(str(TEMP_PARTS_BLEND), link=False) as (sd, dd):
        dd.objects = list(donors)
    for o in dd.objects:
        bpy.context.collection.objects.link(o)
        sname = o.name.replace("DE_PART_", "")
        o.data.materials.clear(); o.data.materials.append(mat_by_slot[sname])
        for p in o.data.polygons: p.material_index = 0
        if not o.data.uv_layers: o.data.uv_layers.new(name=ref_uv0)
        else: o.data.uv_layers[0].name = ref_uv0
        while len(o.data.uv_layers) > len(ref.data.uv_layers):
            o.data.uv_layers.remove(o.data.uv_layers[-1])
        for vg in list(o.vertex_groups):
            if vg.name not in bones:
                root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                for v in o.data.vertices:
                    for g in v.groups:
                        if g.group == vg.index and g.weight > 0:
                            root_vg.add([v.index], g.weight, "ADD")
                o.vertex_groups.remove(vg)
        o.data.transform(inv_ref @ M_de @ o.matrix_world)
        if mirrored: o.data.flip_normals()
        o.matrix_world = ref.matrix_world.copy()
        joins.append(o)

    # Append 19.20-deg aligned M1911_Native7_Aligned magazine!
    with bpy.data.libraries.load(str(MAG_BLEND), link=False) as (sd, dd):
        dd.objects = ["M1911_Native7_Aligned"]
    nat = dd.objects[0]
    bpy.context.collection.objects.link(nat)
    nat.data.materials.clear(); nat.data.materials.append(mat_by_slot["M_N9_Magazine"])
    for p in nat.data.polygons: p.material_index = 0
    nat.data.uv_layers[0].name = ref_uv0
    nat.vertex_groups.clear()
    vg_mag = nat.vertex_groups.new(name="WPN_SOCKET_Magazine")
    vg_mag.add(list(range(len(nat.data.vertices))), 1.0, "REPLACE")
    bm_ = bmesh.new(); bm_.from_mesh(nat.data)
    bmesh.ops.triangulate(bm_, faces=bm_.faces)
    bm_.to_mesh(nat.data); bm_.free()
    nat.data.transform(inv_ref @ M_mag @ nat.matrix_world)
    if mirrored: nat.data.flip_normals()
    nat.matrix_world = ref.matrix_world.copy()
    joins.append(nat)

    bpy.ops.object.select_all(action="DESELECT")
    for o in joins: o.select_set(True)
    ref.select_set(True); bpy.context.view_layer.objects.active = ref
    bpy.ops.object.join()

    non_tris = sum(1 for p in ref.data.polygons if len(p.vertices) != 3)
    morphs_after = len(ref.data.shape_keys.key_blocks) - 1 if ref.data.shape_keys else 0
    assert non_tris == 0 and morphs_after == morphs_before, (out_stem, non_tris, morphs_before, morphs_after)

    orig_parent = arm.parent
    root_name = orig_parent.name if orig_parent else arm.name.split(".")[0]
    arm_mw, ob_mw = arm.matrix_world.copy(), ref.matrix_world.copy()
    if orig_parent is not None:
        arm.parent = None; arm.matrix_world = arm_mw; ref.matrix_world = ob_mw
        bpy.data.objects.remove(orig_parent, do_unlink=True)
    ref.name = f"{root_name}_Mesh"; arm.name = root_name; arm.data.name = f"{root_name}_ArmData"

    out_fbx = DE_OUT_FBX / f"{out_stem}.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True); ref.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx), use_selection=True, object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False, mesh_smooth_type="FACE", add_leaf_bones=False,
        bake_anim=False, use_tspace=True, axis_forward="-Y", axis_up="Z",
    )
    print(f"DE_PRISTINE_OK {out_stem} bones={len(bones)} morphs={morphs_after} non_tris={non_tris} slots={len(ref.data.materials)}", flush=True)
print("STEP2C_COMPLETE", flush=True)
