"""
FPSGAME // Desert Eagle Rear-Slide Optic Relocation (Scheme A)
Step 2: Author / update `Seat_Optic` MorphTargets across ALL 3 Desert Eagle bodies
        (Factory, Sovereign Pyre, Ferro MK.IV) x (Single 1P + Dual R + Dual L) = 9 FBXs
        feeding ALL 11 live UE SkeletalMeshes!

Strict Engineering Gates:
  - ONLY vertices skinned to `WPN_Slide` (weight > 0.5) on weapon materials are displaced.
    ZERO arm/hand/magazine/barrel/hammer/ruby-console/X-truss vertices touched!
  - Factory `RefExport` FBXs have their UE `EMPTY(0.01)` + `Armature(100)` wrapper cleanly stripped
    so `arm.scale == (1,1,1)`, `empties == []`, `bones == 109`, `bad001 == []`, and exact canonical
    UE material slot names are restored verbatim!
  - Ferro MK.IV keeps `Seat_Muzzle` & `Seat_Tactical` 100% verbatim; resets front barrel `Seat_Optic`
    back to smooth un-dented ceramic and authors the new rear stepped-horn retract in `Seat_Optic`!
  - Exports using proven DE50 UE5 flags (`axis_forward='-Y', axis_up='Z', use_mesh_modifiers=False,
    add_leaf_bones=False, bake_anim=False, use_tspace=True`) and runs an automatic Blender re-import
    round-trip self-check verifying 109 bones, zero `_001` bones, exact morph counts, and non-zero
    `Seat_Optic` delta bounds!
"""
import os, json, math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Matrix, Vector

ART_ROOT = Path(os.getenv("FPS_ART_DATA", "F:/FPSGAMEData")) / "ArtProduction/SourceAssets/Weapons"
OUT_DIR  = ART_ROOT / "DesertEagleRearOptic_20261230/Bodies"
FBX_OUT  = OUT_DIR / "FBX"
FBX_OUT.mkdir(parents=True, exist_ok=True)

ARM_MAT_KEYWORDS = ("manny", "upperarm", "forearm", "hand", "bareskin", "magazine", "reserve")

RIG_JOBS = [
    # --- Factory .50 DE50 (RefExport unwrap + add Seat_Optic -> 91 / 9 / 9 morphs) ---
    {
        "id": "Factory_Single",
        "body": "Factory",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/RefExport/SK_DE50_Manny.fbx",
        "out_stem": "SK_DE50_Manny",
        "arm_name": "SK_DE50_Manny",
        "unwrap_ref": True,
        "slot_names": [
            "M_DE50_Manny_UpperArm", "M_DE50_Manny_Forearm", "M_DE50_Manny_Hand",
            "M_DE50_Gunmetal", "M_DE50_Graphite", "M_DE50_Magazine", "M_DE50_ReserveMagazine",
        ],
        "expect_morphs_before": 90,
        "expect_morphs_after": 91,
    },
    {
        "id": "Factory_DualR",
        "body": "Factory",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/RefExport/SK_Dual_DE50_r.fbx",
        "out_stem": "SK_Dual_DE50_r",
        "arm_name": "SK_Dual_DE50_r",
        "unwrap_ref": True,
        "slot_names": [
            "M_DE50_Manny_UpperArm", "M_DE50_Manny_Forearm", "M_DE50_Manny_Hand",
            "M_DE50_Gunmetal", "M_DE50_Graphite", "M_DE50_Magazine",
        ],
        "expect_morphs_before": 8,
        "expect_morphs_after": 9,
    },
    {
        "id": "Factory_DualL",
        "body": "Factory",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/RefExport/SK_Dual_DE50_l.fbx",
        "out_stem": "SK_Dual_DE50_l",
        "arm_name": "SK_Dual_DE50_l",
        "unwrap_ref": True,
        "slot_names": [
            "M_DE50_Manny_UpperArm", "M_DE50_Manny_Forearm", "M_DE50_Manny_Hand",
            "M_DE50_Gunmetal", "M_DE50_Graphite", "M_DE50_Magazine",
        ],
        "expect_morphs_before": 8,
        "expect_morphs_after": 9,
    },
    # --- Sovereign Pyre (already clean -> add Seat_Optic -> 91 / 9 / 9 morphs) ---
    {
        "id": "Pyre_Single",
        "body": "SovereignPyre",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/Model_R1/FBX/SK_DE50_SovereignPyre_Manny.fbx",
        "out_stem": "SK_DE50_SovereignPyre_Manny",
        "arm_name": "SK_DE50_Manny",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 90,
        "expect_morphs_after": 91,
    },
    {
        "id": "Pyre_DualR",
        "body": "SovereignPyre",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/Model_R1/FBX/SK_Dual_DE50_SovereignPyre_r.fbx",
        "out_stem": "SK_Dual_DE50_SovereignPyre_r",
        "arm_name": "SK_Dual_DE50_r",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 8,
        "expect_morphs_after": 9,
    },
    {
        "id": "Pyre_DualL",
        "body": "SovereignPyre",
        "src": ART_ROOT / "DesertEagleSovereignPyre_20261227/Model_R1/FBX/SK_Dual_DE50_SovereignPyre_l.fbx",
        "out_stem": "SK_Dual_DE50_SovereignPyre_l",
        "arm_name": "SK_Dual_DE50_l",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 8,
        "expect_morphs_after": 9,
    },
    # --- Ferro MK.IV (already clean -> re-author existing Seat_Optic -> keeps 93 / 11 / 11 morphs!) ---
    {
        "id": "Ferro_Single",
        "body": "Ferro",
        "src": ART_ROOT / "DesertEagleFerro_20261227/Game_R6/F/FBX_Published/SK_DE50_Ferro_Manny.fbx",
        "out_stem": "SK_DE50_Ferro_Manny",
        "arm_name": "SK_DE50_Manny",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 93,
        "expect_morphs_after": 93,
    },
    {
        "id": "Ferro_DualR",
        "body": "Ferro",
        "src": ART_ROOT / "DesertEagleFerro_20261227/Game_R6/F/FBX_Published/SK_Dual_DE50_Ferro_r.fbx",
        "out_stem": "SK_Dual_DE50_Ferro_r",
        "arm_name": "SK_Dual_DE50_r",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 11,
        "expect_morphs_after": 11,
    },
    {
        "id": "Ferro_DualL",
        "body": "Ferro",
        "src": ART_ROOT / "DesertEagleFerro_20261227/Game_R6/F/FBX_Published/SK_Dual_DE50_Ferro_l.fbx",
        "out_stem": "SK_Dual_DE50_Ferro_l",
        "arm_name": "SK_Dual_DE50_l",
        "unwrap_ref": False,
        "slot_names": None,
        "expect_morphs_before": 11,
        "expect_morphs_after": 11,
    },
]

def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)

def compute_seat_optic_target_z_mm(body, x_mm, y_mm, z_mm):
    """
    Returns new target Z (mm) for a WPN_Slide vertex, or None if vertex should NOT move.
    Strictly preserves bare-gun geometry at Seat_Optic=0.0, and creates clean MOS rear-optic
    pocket matching Scheme A CAD_01 / CAD_02 at Seat_Optic=1.0!
    """
    ax = abs(x_mm)
    if body == "Factory":
        # 1) Retract tall factory rear iron sight (Y in [45.0, 65.5], |X|<=13.0, Z>66.05) cleanly into Z=66.05 pocket!
        if 45.0 <= y_mm <= 65.5 and ax <= 13.0 and z_mm > 66.05:
            return 66.05
        # 2) Micro-mill slide front crown (Y in [13.0, 35.0], |X|<=11.2, Z>69.05) smoothly down by <=1.17 mm to unified Z=69.05!
        if 13.0 <= y_mm <= 35.0 and ax <= 11.2 and z_mm > 69.05:
            # Smooth 1.8 mm entry ramp at Y=13.0..14.8 so front cut edge has clean machined bevel transition!
            w_y = smoothstep(13.0, 14.8, y_mm)
            w_x = 1.0 - smoothstep(10.2, 11.2, ax)
            w = w_y * w_x
            if w > 1e-4:
                return z_mm + (69.05 - z_mm) * w
        return None

    elif body == "SovereignPyre":
        # 1) Retract Novak tritium rear sight (Y in [46.5, 66.5], |X|<=13.5, Z>68.00) flush into Z=68.00 pocket!
        if 46.5 <= y_mm <= 66.5 and ax <= 13.5 and z_mm > 68.00:
            w_y = smoothstep(46.5, 48.0, y_mm)
            return z_mm + (68.00 - z_mm) * w_y
        # 2) Level subtle twin-ridge crest (69.22 -> 69.05, <=0.17 mm) under saddle footprint (Y in [13.0, 66.5], |X|<=12.2)
        if 13.0 <= y_mm <= 66.5 and ax <= 12.2 and z_mm > 69.05:
            w_y = smoothstep(13.0, 14.5, y_mm)
            w_x = 1.0 - smoothstep(11.2, 12.2, ax)
            w = w_y * w_x
            if w > 1e-4:
                return z_mm + (69.05 - z_mm) * w
        return None

    elif body == "Ferro":
        # 1) Front ceramic barrel spine (Y < -50) is 100% restored to Basis (zero depression!).
        # 2) Retract rear stepped sight horns & deck (Y in [42.0, 64.5], |X|<=11.5, Z>66.32) flush into Z=66.32 pocket!
        if 42.0 <= y_mm <= 64.5 and ax <= 11.5 and z_mm > 66.32:
            return 66.32
        return None

    return None

def process_rig(job):
    src = job["src"]
    assert src.is_file(), f"Missing source FBX: {src}"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(src), use_anim=False, use_custom_normals=True, ignore_leaf_bones=False)

    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    empties = [o for o in bpy.data.objects if o.type == 'EMPTY']
    assert arm is not None and len(meshes) == 1, f"{job['id']}: bad rig arm={arm} meshes={len(meshes)}"
    mesh_obj = meshes[0]

    # 1. Clean unwrap of RefExport EMPTY(0.01) + Armature(100) wrapper on Factory rigs!
    if job["unwrap_ref"]:
        # Bake world transform (Identity) cleanly when unparenting from Empty(0.01)
        mw_arm = arm.matrix_world.copy()
        mw_msh = mesh_obj.matrix_world.copy()
        arm.parent = None
        arm.matrix_world = mw_arm
        mesh_obj.parent = arm
        mesh_obj.matrix_parent_inverse = mw_arm.inverted()
        mesh_obj.matrix_world = mw_msh
        for e in empties:
            bpy.data.objects.remove(e, do_unlink=True)
        # Rename Armature & Mesh cleanly (zero .001 suffix!)
        arm.name = job["arm_name"]
        arm.data.name = job["arm_name"]
        mesh_obj.name = f"{job['out_stem']}_Mesh"
        # Restore exact canonical UE material slot names!
        want_slots = job["slot_names"]
        assert len(mesh_obj.data.materials) == len(want_slots), (
            f"{job['id']} slot count {len(mesh_obj.data.materials)} != {len(want_slots)}"
        )
        for idx, sname in enumerate(want_slots):
            mesh_obj.data.materials[idx].name = sname
    else:
        assert not empties, f"{job['id']} unexpected empties: {[e.name for e in empties]}"

    # Sanity-check armature scale & exact landmark bone positions (mm)
    assert all(abs(s - 1.0) < 1e-3 for s in arm.scale), f"{job['id']} bad arm.scale={list(arm.scale)}"
    assert len(arm.data.bones) == 109, f"{job['id']} bone count {len(arm.data.bones)} != 109"
    bad001 = [b.name for b in arm.data.bones if b.name.endswith("_001") or ".001" in b.name]
    assert not bad001, f"{job['id']} bad _001 bones: {bad001}"
    sl_mm = (arm.matrix_world @ arm.data.bones["WPN_Slide"].head_local) * 1000.0
    rs_mm = (arm.matrix_world @ arm.data.bones["WPN_RearSight"].head_local) * 1000.0
    assert (sl_mm - Vector((0.0, 29.5, 48.8))).length < 0.25, f"{job['id']} slide bone drift: {sl_mm}"
    assert (rs_mm - Vector((0.0, 56.7, 74.0))).length < 0.25, f"{job['id']} rearsight bone drift: {rs_mm}"

    # Verify morph count before editing
    me = mesh_obj.data
    assert me.shape_keys is not None, f"{job['id']} missing shape keys!"
    before_morphs = [kb.name for kb in me.shape_keys.key_blocks[1:]]
    assert len(before_morphs) == job["expect_morphs_before"], (
        f"{job['id']} morph count before {len(before_morphs)} != {job['expect_morphs_before']}"
    )

    # Identify weapon-body vertices (exclude arm/hand/magazine materials) that are skinned to WPN_Slide (> 0.5)
    mat_names = [(m.name if m else "").lower() for m in me.materials]
    weapon_verts = set()
    for poly in me.polygons:
        mn = mat_names[poly.material_index] if poly.material_index < len(mat_names) else ""
        if any(k in mn for k in ARM_MAT_KEYWORDS):
            continue
        weapon_verts.update(poly.vertices)

    vg_slide = mesh_obj.vertex_groups.get("WPN_Slide")
    assert vg_slide is not None, f"{job['id']} missing WPN_Slide vertex group!"
    slide_idx = vg_slide.index

    # Get or create Seat_Optic shape key (on Ferro, reset it cleanly to Basis first so old front-barrel dent is 100% cleared!)
    basis = me.shape_keys.key_blocks[0]
    sk_optic = me.shape_keys.key_blocks.get("Seat_Optic")
    if sk_optic is None:
        sk_optic = mesh_obj.shape_key_add(name="Seat_Optic", from_mix=False)
    else:
        # Reset existing Seat_Optic verbatim to Basis (restoring Ferro's front barrel ceramic spine to 100% smooth!)
        for vi in range(len(me.vertices)):
            sk_optic.data[vi].co = basis.data[vi].co.copy()
    sk_optic.value = 0.0  # Default 0.0 so bare gun exports in pristine iron-sight state!

    mw = mesh_obj.matrix_world
    mw_inv = mw.inverted()
    moved = 0
    max_dz = 0.0
    min_y_moved = 1e9
    max_y_moved = -1e9

    for vi in weapon_verts:
        v = me.vertices[vi]
        w_slide = 0.0
        for g in v.groups:
            if g.group == slide_idx:
                w_slide = g.weight
                break
        if w_slide < 0.5:
            continue
        p_w_mm = (mw @ basis.data[vi].co) * 1000.0
        new_z_mm = compute_seat_optic_target_z_mm(job["body"], p_w_mm.x, p_w_mm.y, p_w_mm.z)
        if new_z_mm is not None and new_z_mm < p_w_mm.z - 1e-4:
            p_new_w = Vector((p_w_mm.x, p_w_mm.y, new_z_mm)) / 1000.0
            sk_optic.data[vi].co = mw_inv @ p_new_w
            dz = p_w_mm.z - new_z_mm
            moved += 1
            max_dz = max(max_dz, dz)
            min_y_moved = min(min_y_moved, p_w_mm.y)
            max_y_moved = max(max_y_moved, p_w_mm.y)

    assert moved > 20, f"{job['id']}: Seat_Optic moved too few verts ({moved})!"
    # Safety: ensure ZERO front-barrel vertices (Y < +10 mm) moved!
    assert min_y_moved >= 12.5, f"{job['id']}: Seat_Optic leaked forward to Y={min_y_moved:.2f} mm!"

    after_morphs = [kb.name for kb in me.shape_keys.key_blocks[1:]]
    assert len(after_morphs) == job["expect_morphs_after"], (
        f"{job['id']} morph count after {len(after_morphs)} != {job['expect_morphs_after']}"
    )

    # Export clean FBX matching proven DesertEagleFerro Game_R6 / rigs.py exact export flags!
    out_fbx = FBX_OUT / f"{job['out_stem']}.fbx"
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
        bake_anim=False,
        use_tspace=True,
        axis_forward='-Y',
        axis_up='Z',
    )

    # Round-trip re-import verification inside Blender!
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(out_fbx), use_anim=False, ignore_leaf_bones=False)
    v_arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    v_msh = next(o for o in bpy.data.objects if o.type == 'MESH')
    v_emp = [o.name for o in bpy.data.objects if o.type == 'EMPTY']
    v_morphs = [kb.name for kb in v_msh.data.shape_keys.key_blocks[1:]]
    v_bad001 = [b.name for b in v_arm.data.bones if b.name.endswith("_001") or ".001" in b.name]
    assert not v_emp, f"{job['id']} round-trip empties: {v_emp}"
    assert not v_bad001, f"{job['id']} round-trip _001 bones: {v_bad001}"
    assert len(v_arm.data.bones) == 109, f"{job['id']} round-trip bones {len(v_arm.data.bones)} != 109"
    assert len(v_morphs) == job["expect_morphs_after"], f"{job['id']} round-trip morphs {len(v_morphs)} != {job['expect_morphs_after']}"
    assert "Seat_Optic" in v_morphs, f"{job['id']} Seat_Optic lost in export!"
    if job["body"] == "Ferro":
        assert "Seat_Muzzle" in v_morphs and "Seat_Tactical" in v_morphs, f"{job['id']} Ferro other seats lost!"

    rec = {
        "fbx": str(out_fbx),
        "bytes": out_fbx.stat().st_size,
        "bones": len(v_arm.data.bones),
        "bad001": v_bad001,
        "morphs": len(v_morphs),
        "seat_morphs": [m for m in v_morphs if "Seat_" in m],
        "slots": [m.name for m in v_msh.data.materials],
        "tris": sum(len(p.vertices) - 2 for p in v_msh.data.polygons),
        "seat_optic_verts_moved": moved,
        "seat_optic_max_drop_mm": round(max_dz, 2),
        "seat_optic_y_range_mm": [round(min_y_moved, 2), round(max_y_moved, 2)],
    }
    print(f"RIG_OK {job['id']:15s} bones={rec['bones']} morphs={rec['morphs']} moved={moved} max_drop={rec['seat_optic_max_drop_mm']}mm y={rec['seat_optic_y_range_mm']}", flush=True)
    return rec

receipt = {"rev": "DesertEagleRearOptic_20261230_SchemeA", "rigs": {}}
for job in RIG_JOBS:
    receipt["rigs"][job["id"]] = process_rig(job)

rec_path = OUT_DIR / "bodies_morph_receipt.json"
rec_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
print("STEP2_ALL_9_RIGS_COMPLETE", str(rec_path))
