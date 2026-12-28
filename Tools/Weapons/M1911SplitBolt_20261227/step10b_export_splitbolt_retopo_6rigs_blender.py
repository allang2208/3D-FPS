"""Step 10b (M1911SplitBolt_20261227 — Body Retopo V5 6-Rig Exporter):
Transplants the V5 topology-optimized 41-part M1911_SB2_Retopo_Master.blend (49,348 tris,
-38.4%, p99<=0.0737 mm, max<=0.1076 mm) onto ALL 6 live M1911 rigs:
  - SK_N9_SplitBolt_Manny       (114 bones, 40 MorphTargets, 12 material slots)
  - SK_N9_SplitBolt_Left        (114 bones, 40 MorphTargets, 12 material slots)
  - SK_Dual_N9_SplitBolt_r      (114 bones,  8 MorphTargets, 11 material slots)
  - SK_Dual_N9_SplitBolt_l      (114 bones,  8 MorphTargets, 11 material slots)
  - SK_Dual_N9_SplitBolt_MW19_r (114 bones,  8 MorphTargets, 11 material slots)
  - SK_Dual_N9_SplitBolt_MW19_l (114 bones,  8 MorphTargets, 11 material slots)

CRITICAL PRESERVATION:
  - Never runs bmesh.to_mesh on already-triangulated retopo parts (preserves baked WeightedNormal
    & transferred custom split normals bit-for-bit!).
  - Preserves 100% of untouched Factory Manny hands (MI_BareSkinV10=[0,1,2]), 40/8 MorphTargets,
    114/114 bones (zero *_001), Single/Left ReserveMagazine, UV0 (4K/2K/OLED), and UV1 (7-bucket
    UVMap_Counter for live .45 ACP rounds).
"""
import json
from pathlib import Path
import bmesh
import bpy

PROD_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911SplitBolt_20261227\BodyRetopo_20261228")
MASTER_BLEND = PROD_OUT / "M1911_SB2_Retopo_Master.blend"
FBX_OUT = PROD_OUT / "FBX_6Rigs"
FBX_OUT.mkdir(parents=True, exist_ok=True)

REF_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M1911DeadeyeBounty_20261227\RefExport")
SB2_RIGS = [
    ("SK_N9_SplitBolt_Manny",       REF_DIR / "SK_N9_Manny.fbx"),
    ("SK_N9_SplitBolt_Left",        REF_DIR / "SK_N9_Left.fbx"),
    ("SK_Dual_N9_SplitBolt_r",      REF_DIR / "SK_Dual_N9_r.fbx"),
    ("SK_Dual_N9_SplitBolt_l",      REF_DIR / "SK_Dual_N9_l.fbx"),
    ("SK_Dual_N9_SplitBolt_MW19_r", REF_DIR / "SK_Dual_N9_MW19_r.fbx"),
    ("SK_Dual_N9_SplitBolt_MW19_l", REF_DIR / "SK_Dual_N9_MW19_l.fbx"),
]

OPTIC_NAMES = {"SB2_07_BuiltinOptic_Base", "SB2_08a_BuiltinOptic_Lens", "SB2_08b_BuiltinOptic_Reticle"}
OLED_NAMES = {"SB2_12_OLED_Displays"}
WITNESS_NAMES = {"SB2_13_WitnessWindow_Glass"}
COUNTER_NAMES = {"SB2_14f_Mag_LiveCounterRounds"}
EMISSIVE_UVX = {
    "SB2_11a_Emissive_SplitSeam_Front": 0.15,
    "SB2_05b_Emissive_RecoilRail":      0.15,
    "SB2_11b_Emissive_RearTritium":     0.50,
    "SB2_11c_Emissive_RearRedDot":      0.85,
}
REPLACED_FACTORY_SLOTS = ("M_N9_Crown", "M_N9_Chassis", "M_N9_Walnut", "M_N9_Magazine")


def sb2_slot_for(nm: str):
    if nm in OPTIC_NAMES:
        return None
    if nm in OLED_NAMES:
        return "M_SB2_OLED_Display"
    if nm in WITNESS_NAMES:
        return "M_SB2_WitnessGlass"
    if nm in COUNTER_NAMES:
        return "M_N9_MagCounter"
    if nm in EMISSIVE_UVX:
        return "M_SB2_Emissive"
    if nm == "SB2_09d_GripWindow_Bezel":
        return "M_N9_Chassis"
    if nm.startswith("SB2_09"):
        return "M_N9_Walnut"
    if nm.startswith("SB2_14"):
        return "M_N9_Magazine"
    if nm.startswith("SB2_01"):
        return "M_N9_Chassis"
    return "M_N9_Crown"


def root_matrix(arm, name="WPN_root"):
    b = arm.data.bones.get(name)
    return arm.matrix_world @ b.matrix_local


def main():
    assert MASTER_BLEND.is_file(), f"Missing {MASTER_BLEND}"

    # Capture single-rig WPN_root reference transform
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(SB2_RIGS[0][1]), use_custom_normals=True, ignore_leaf_bones=False)
    arm0 = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ROOT_SINGLE = root_matrix(arm0).copy()

    with bpy.data.libraries.load(str(MASTER_BLEND), link=False) as (df, _):
        ALL_SB2_PARTS = sorted(n for n in df.objects if n.startswith("SB2_") and sb2_slot_for(n) is not None)
    assert len(ALL_SB2_PARTS) == 41, f"Expected 41 SB2 parts, got {len(ALL_SB2_PARTS)}"

    receipt = {}
    for out_stem, src_fbx in SB2_RIGS:
        assert src_fbx.is_file(), f"Missing ref FBX: {src_fbx}"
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

        M = root_matrix(arm) @ ROOT_SINGLE.inverted()
        mirrored = M.to_3x3().determinant() < 0

        # Remove ONLY the 4 replaced factory gun slots (preserve arms, morphs, reserve mag!)
        bpy.ops.object.select_all(action="DESELECT")
        ref.select_set(True)
        bpy.context.view_layer.objects.active = ref
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_mode(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bme = bmesh.from_edit_mesh(ref.data)
        kill_idx = {i for i, m in enumerate(ref.data.materials) if m and m.name in REPLACED_FACTORY_SLOTS}
        for f in bme.faces:
            f.select = (f.material_index in kill_idx)
        bmesh.update_edit_mesh(ref.data)
        bpy.ops.mesh.delete(type="FACE")
        bpy.ops.mesh.select_all(action="DESELECT")
        bpy.ops.mesh.select_loose()
        bpy.ops.mesh.delete(type="VERT")
        bpy.ops.object.mode_set(mode="OBJECT")

        for extra in ("M_SB2_Emissive", "M_SB2_OLED_Display", "M_SB2_WitnessGlass", "M_N9_MagCounter"):
            em = bpy.data.materials.new(extra)
            mat_by_slot[extra] = em
            ref.data.materials.append(em)

        ref_uv0 = ref.data.uv_layers[0].name if ref.data.uv_layers else "UVMap"
        if len(ref.data.uv_layers) < 2:
            ref.data.uv_layers.new(name="UVMap_Counter")
        ref_uv1 = ref.data.uv_layers[1].name

        with bpy.data.libraries.load(str(MASTER_BLEND), link=False) as (sd, dd):
            dd.objects = list(ALL_SB2_PARTS)

        inv_ref = ref.matrix_world.inverted()
        joins = []
        for o in dd.objects:
            if o is None:
                continue
            bpy.context.collection.objects.link(o)
            slot_name = sb2_slot_for(o.name)
            o.data.materials.clear()
            o.data.materials.append(mat_by_slot[slot_name])
            for p in o.data.polygons:
                p.material_index = 0

            if not o.data.uv_layers:
                o.data.uv_layers.new(name=ref_uv0)
            else:
                o.data.uv_layers[0].name = ref_uv0
            if len(o.data.uv_layers) < 2:
                o.data.uv_layers.new(name=ref_uv1)
            else:
                o.data.uv_layers[1].name = ref_uv1

            if o.name in EMISSIVE_UVX:
                ux = EMISSIVE_UVX[o.name]
                for d in o.data.uv_layers[0].data:
                    d.uv = (ux, 0.5)

            for vg in list(o.vertex_groups):
                if vg.name not in bones:
                    root_vg = o.vertex_groups.get("WPN_root") or o.vertex_groups.new(name="WPN_root")
                    for v in o.data.vertices:
                        for g in v.groups:
                            if g.group == vg.index and g.weight > 0:
                                root_vg.add([v.index], g.weight, "ADD")
                    o.vertex_groups.remove(vg)

            # Only triangulate if non-tris exist (NEVER run bmesh.to_mesh on already-triangulated custom-normal parts!)
            if any(len(p.vertices) != 3 for p in o.data.polygons):
                bm_ = bmesh.new()
                bm_.from_mesh(o.data)
                bmesh.ops.triangulate(bm_, faces=bm_.faces, quad_method="BEAUTY", ngon_method="BEAUTY")
                bm_.to_mesh(o.data)
                bm_.free()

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
        assert ref.data.has_custom_normals, f"Custom normals lost on {out_stem}!"

        # Audit per-slot triangle counts on the assembled FBX mesh
        slot_tris = {}
        tot_tris = 0
        for p in ref.data.polygons:
            sn = ref.data.materials[p.material_index].name
            t = max(0, len(p.vertices) - 2)
            slot_tris[sn] = slot_tris.get(sn, 0) + t
            tot_tris += t

        # Verify UV1 counter buckets survived join on M_N9_MagCounter polygons
        cnt_idx = next(i for i, m in enumerate(ref.data.materials) if m.name == "M_N9_MagCounter")
        uv1_layer = ref.data.uv_layers[1].data
        cnt_xs = sorted({round(uv1_layer[li].uv.x, 4) for p in ref.data.polygons if p.material_index == cnt_idx for li in p.loop_indices})
        assert len(cnt_xs) == 7, f"UV1 counter lost on {out_stem}: {cnt_xs}"

        # Unwrap UE FBX EMPTY root wrapper (zero *_001 bones!)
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

        out_fbx = FBX_OUT / f"{out_stem}.fbx"
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        ref.select_set(True)
        bpy.context.view_layer.objects.active = arm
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
            "bones": len(bones),
            "morphs": morphs_after,
            "total_tris": tot_tris,
            "verts": len(ref.data.vertices),
            "custom_normals": bool(ref.data.has_custom_normals),
            "uv1_buckets": cnt_xs,
            "slots": [m.name for m in ref.data.materials],
            "slot_tris": slot_tris,
        }
        print(
            f"RIG_EXPORT_OK {out_stem:28s} | tris={tot_tris:6,d} | verts={len(ref.data.vertices):6,d} "
            f"| bones={len(bones)} morphs={morphs_after} slots={len(ref.data.materials)} cn=1 uv1=7",
            flush=True,
        )

    (PROD_OUT / "fbx_6rigs_receipt.json").write_text(json.dumps(receipt, indent=2, ensure_ascii=False), encoding="utf-8")
    print("STEP10B_ALL_6RIGS_EXPORT_OK", flush=True)


if __name__ == "__main__":
    main()
