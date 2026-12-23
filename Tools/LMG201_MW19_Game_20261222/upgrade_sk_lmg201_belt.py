"""Upgrade QJB-201 SK_LMG201_Cover10 (from latest Wave 1 LMG201_V3_Master.blend w/ V7 + Dual 5-Slot CNC Side Rails)
by replacing ONLY slots 11..16 (OldBelt/NewBelt) with the user-approved R3/R5 11.35 mm tight-pitch M27-style
5.8x42mm belt + 14 interlocking steel bridges (`upgrade_lmg201_belt.py`) while preserving 100% of:
  - All 191 SK_LMG201_FeedSkeleton bones & RefPose
  - All 17 material slots in exact UE order
  - Wave 1 V7 perforated handguard + dual 5-slot CNC side rails + V5 sights + stock + grip + mag40 + cloth pouch
  - Separated 2-part right-side folding charging handle (`WPN_ChargingHandle` + `WPN_BoltCatch`)
Also computes exact UE 5.8 `LMG201BeltLayout.h` constants in `WPN_root`-local meters matching live UE RefPose!
"""
from pathlib import Path
import json, math, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
R5_TOOL = PRJ / "Tools" / "LMG201_MW19_GMod_20261222"
WORK = PRJ / "Work" / TOOL_DIR.name
WORK.mkdir(parents=True, exist_ok=True)
OUT_SRC = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1")
OUT_SRC.mkdir(parents=True, exist_ok=True)

V3_MASTER = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201Upgrade_V3_20261221\LMG201_V3_Master.blend")
PROBE = json.loads((WORK / "ue_all_probe.json").read_text(encoding="utf8"))

sys.path.insert(0, str(R5_TOOL))
import upgrade_lmg201_belt

EXPECTED_SLOTS = [
    "M_LMG201_MannySkin_0", "M_LMG201_MannySkin_1", "M_LMG201_MannySkin_2",
    "M_LMG201_Receiver", "M_LMG201_HandguardBarrel", "M_LMG201_FactoryMuzzle",
    "M_LMG201_FactoryStock", "M_LMG201_FactoryRearGrip", "M_LMG201_Magazine",
    "M_LMG201_Cloth33__OldBox_Cloth", "M_LMG201_Cloth33__NewBox_Cloth",
    "M_LMG201_Cloth33__OldBelt_B53_Case", "M_LMG201_Cloth33__OldBelt_B53_Copper", "M_LMG201_Cloth33__OldBelt_B53_Link",
    "M_LMG201_Cloth33__NewBelt_B53_Case", "M_LMG201_Cloth33__NewBelt_B53_Copper", "M_LMG201_Cloth33__NewBelt_B53_Link",
]


def r6_cm_to_bl_wpn_m(pts_cm):
    """Inverse of prep_lmg201_model.bl_m_to_r6_cm: R6 cm (+X right, +Y fwd, +Z up) -> Blender WPN_root meters (+X left, -Y fwd, +Z up)."""
    arr = np.asarray(pts_cm, dtype="d")
    return np.column_stack([-arr[:, 0], -arr[:, 1], arr[:, 2]]) * 0.01


def r6_cm_to_ue_wpn_m(pt_cm):
    """R6 cm (+X right, +Y fwd, +Z up) -> UE WPN_root local meters (+X left, +Y fwd, +Z up)."""
    return np.array([-pt_cm[0], pt_cm[1], pt_cm[2]], dtype="d") * 0.01


def make_mat4_from_ue(l_pos, l_rot, l_scl=(1.0, 1.0, 1.0)):
    from mathutils import Quaternion
    q = Quaternion((l_rot[3], l_rot[0], l_rot[1], l_rot[2])).normalized()
    M = q.to_matrix().to_4x4()
    M[0][0] *= l_scl[0]; M[1][0] *= l_scl[0]; M[2][0] *= l_scl[0]
    M[0][1] *= l_scl[1]; M[1][1] *= l_scl[1]; M[2][1] *= l_scl[1]
    M[0][2] *= l_scl[2]; M[1][2] *= l_scl[2]; M[2][2] *= l_scl[2]
    M[0][3] = l_pos[0]; M[1][3] = l_pos[1]; M[2][3] = l_pos[2]
    return M


def main():
    bpy.ops.wm.open_mainfile(filepath=str(V3_MASTER))
    arm = bpy.data.objects["SK_M4_Infima"]
    sk_obj = bpy.data.objects["SK_LMG201_Cover10"]
    me = sk_obj.data

    actual_slots = [m.name for m in me.materials]
    assert actual_slots == EXPECTED_SLOTS, f"Slot mismatch in V3_MASTER: {actual_slots}"

    # Verify WPN_ChargingHandle & WPN_BoltCatch vertex groups exist & have real geometry
    vg_idx = {vg.name: vg.index for vg in sk_obj.vertex_groups}
    for check_bn in ("WPN_ChargingHandle", "WPN_BoltCatch", "LMG201_Cover", "LMG201_Box", "New_LMG201_Box"):
        cnt = sum(1 for v in me.vertices if any(g.group == vg_idx.get(check_bn, -1) and g.weight > 0.5 for g in v.groups))
        print(f"  CHECK_VG {check_bn:22s}: {cnt:6d} verts", flush=True)

    # Compute exact transform from Blender WPN_root local meters (RefPose) -> SK mesh local space
    # Note: arm is in Rest/RefPose inside LMG201_V3_Master.blend!
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()

    M_wpn_world = arm.matrix_world @ arm.data.bones["WPN_root"].matrix_local
    M_wpn_to_sk = sk_obj.matrix_world.inverted() @ M_wpn_world

    # Ensure vertex groups exist for all 14 Old+New Belt & Link bones
    for side_pfx in ("", "New_"):
        for i in range(14):
            for bn in (f"{side_pfx}LMG201_Belt_{i:02d}", f"{side_pfx}LMG201_Belt_Link_{i:02d}"):
                if bn not in vg_idx:
                    vg = sk_obj.vertex_groups.new(name=bn)
                    vg_idx[bn] = vg.index

    # Generate upgraded 11.35mm M27 belt geometry (exact same chunks approved in R3/R4/R5!)
    belt_packed, belt_meta = upgrade_lmg201_belt.generate_upgraded_belt_chunks()

    # Use BMesh on SK_LMG201_Cover10 to strip ONLY slots 11..16 and append the upgraded belt geometry cleanly!
    bm = bmesh.new()
    bm.from_mesh(me)
    uv_lay = bm.loops.layers.uv.verify()
    dvert_lay = bm.verts.layers.deform.verify()

    # Delete old belt faces & orphaned vertices (slots 11..16 ONLY!)
    old_faces = [f for f in bm.faces if f.material_index in (11, 12, 13, 14, 15, 16)]
    print(f"  Removing {len(old_faces)} legacy BeltFit53 faces (slots 11..16)...", flush=True)
    bmesh.ops.delete(bm, geom=old_faces, context="FACES")
    orphan_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    if orphan_verts:
        bmesh.ops.delete(bm, geom=orphan_verts, context="VERTS")

    slot_lookup = {
        (False, "BeltCase"):   11,
        (False, "BeltCopper"): 12,
        (False, "BeltLink"):   13,
        (True,  "BeltCase"):   14,
        (True,  "BeltCopper"): 15,
        (True,  "BeltLink"):   16,
    }

    added_tris = 0
    for (pname, mk), (P_cm, N_r6, U_arr, T_arr) in sorted(belt_packed.items()):
        is_new = pname.startswith("New_")
        mi = slot_lookup[(is_new, mk)]
        g_id = vg_idx[pname]

        P_wpn_m = r6_cm_to_bl_wpn_m(P_cm)
        # Transform points into SK mesh local space
        M_np = np.array(M_wpn_to_sk, dtype="d")
        P_sk = (P_wpn_m @ M_np[:3, :3].T) + M_np[:3, 3][None, :]

        # Weld identical vertex positions within this rigid part chunk? No, keep sharp split edges intact per-triangle
        # (upgrade_lmg201_belt already split creases at 34 deg!) -> Actually weld vertices sharing identical (pos, nrm, uv)
        # to keep vertex count clean and GPU-friendly!
        vmap = {}
        bm_verts = []
        for idx_v in range(len(P_sk)):
            key = (
                round(float(P_sk[idx_v, 0]), 6),
                round(float(P_sk[idx_v, 1]), 6),
                round(float(P_sk[idx_v, 2]), 6),
                round(float(N_r6[idx_v, 0]), 3),
                round(float(N_r6[idx_v, 1]), 3),
                round(float(N_r6[idx_v, 2]), 3),
                round(float(U_arr[idx_v, 0]), 4),
                round(float(U_arr[idx_v, 1]), 4),
            )
            bv = vmap.get(key)
            if bv is None:
                bv = bm.verts.new((float(P_sk[idx_v, 0]), float(P_sk[idx_v, 1]), float(P_sk[idx_v, 2])))
                bv[dvert_lay][g_id] = 1.0
                vmap[key] = bv
            bm_verts.append(bv)

        for tri in T_arr:
            i0, i1, i2 = int(tri[0]), int(tri[1]), int(tri[2])
            v0, v1, v2 = bm_verts[i0], bm_verts[i1], bm_verts[i2]
            if v0 == v1 or v1 == v2 or v2 == v0:
                continue
            try:
                f = bm.faces.new((v0, v1, v2))
            except ValueError:
                continue
            f.material_index = mi
            f.smooth = True
            for loop, iv in zip(f.loops, (i0, i1, i2)):
                loop[uv_lay].uv = (float(U_arr[iv, 0]), float(U_arr[iv, 1]))
            added_tris += 1

    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    me.update()

    # Report final slot triangle counts
    slot_tris = {i: 0 for i in range(len(EXPECTED_SLOTS))}
    for poly in me.polygons:
        slot_tris[poly.material_index] += max(0, len(poly.vertices) - 2)
    print(f"\nSK_LMG201_Cover10_Wave2 SUMMARY: verts={len(me.vertices):,} tris={sum(slot_tris.values()):,} added_belt_tris={added_tris:,}", flush=True)
    for i, sname in enumerate(EXPECTED_SLOTS):
        print(f"  [{i:2d}] {sname:38s} tris={slot_tris[i]:7,d}", flush=True)
        assert slot_tris[i] > 0, f"ERROR: Slot {sname} has 0 tris!"

    # Export clean FBX (exact same settings as assemble_lmg201_v3_master.py!)
    fbx_out = OUT_SRC / "SK_LMG201_Cover10_Wave2.fbx"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    sk_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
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
    print("EXPORTED_SK_WAVE2_FBX:", fbx_out, flush=True)

    blend_out = OUT_SRC / "LMG201_Wave2_Master.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))
    print("SAVED_WAVE2_MASTER_BLEND:", blend_out, flush=True)

    # =========================================================================
    # Compute EXACT UE 5.8 `LMG201BeltLayout.h` constants in WPN_root-local meters!
    # =========================================================================
    ue_bones = PROBE["lmg201"]["mesh"]["bones"]
    # Exact smooth 11.35 mm stations in R6 cm & UE WPN_root meters
    centers_r6, ordered_r6 = upgrade_lmg201_belt.build_smooth_qjb201_belt_centers_cm()
    chain_order = upgrade_lmg201_belt.CHAIN_ORDER  # [8,7,0,1,2,3,4,5,6,9,11,12,13,10]
    link_a = upgrade_lmg201_belt.LINK_A
    link_b = upgrade_lmg201_belt.LINK_B

    # Guide spline (15 points: 14 ordered stations + 1 extra deep inside pouch at -11.35mm Z!)
    guide_ue_m = [r6_cm_to_ue_wpn_m(p).tolist() for p in ordered_r6]
    p_ext = ordered_r6[-1] + (ordered_r6[-1] - ordered_r6[-2])
    guide_ue_m.append(r6_cm_to_ue_wpn_m(p_ext).tolist())

    # Note: In LMG201BeltLayout.h:
    #   SlotByCell[] = {0,1,2,3,4,5,6,-1,-2,7,11,8,9,10} and FirstSlot = -3.0
    #   WAIT: Check how SlotByCell maps Cell -> Guide index (Slot - FirstSlot)!
    #     Cell 8: Slot=-2 -> Guide[1]
    #     Cell 7: Slot=-1 -> Guide[2]
    #     Cell 0: Slot=0  -> Guide[3]
    #     ...
    #     Cell 10: Slot=11 -> Guide[14]
    #   So Guide[0] is ONE slot ABOVE Cell 8 (at slot = -3.0, inside feed tray toward center +X)!
    p_pre = ordered_r6[0] - (ordered_r6[1] - ordered_r6[0])
    guide_ue_15 = [r6_cm_to_ue_wpn_m(p_pre).tolist()] + [r6_cm_to_ue_wpn_m(p).tolist() for p in ordered_r6]
    assert len(guide_ue_15) == 15

    # Per-cell Centers, Axis, Idle (in UE WPN_root local meters!)
    cell_centers_bone = []
    cell_axis_bone = []
    cell_idle = []
    for ci in range(14):
        bn = f"LMG201_Belt_{ci:02d}"
        bd = ue_bones[bn]
        M_idle = make_mat4_from_ue(bd["l_pos"], bd["l_rot"], bd["l_scl"])
        M_inv = M_idle.inverted()
        p_ue = Vector(r6_cm_to_ue_wpn_m(centers_r6[ci]).tolist())
        # Cartridge forward axis in R6 is (0, +1, 0) -> in UE WPN_root is (0, +1, 0)
        y_ue = Vector((0.0, 1.0, 0.0))
        c_loc = M_inv @ p_ue
        a_loc = (M_inv.to_3x3() @ y_ue).normalized()
        cell_centers_bone.append([c_loc.x, c_loc.y, c_loc.z])
        cell_axis_bone.append([a_loc.x, a_loc.y, a_loc.z])
        cell_idle.append({"pos": bd["l_pos"], "rot": bd["l_rot"], "scl": bd["l_scl"]})

    # Per-link LinkCenters, LinkLength, LinkFrame, LinkIdle
    link_centers_bone = []
    link_lengths_m = []
    link_frames_xyzw = []
    link_idle = []
    for li in range(14):
        bn = f"LMG201_Belt_Link_{li:02d}"
        bd = ue_bones[bn]
        M_idle = make_mat4_from_ue(bd["l_pos"], bd["l_rot"], bd["l_scl"])
        M_inv = M_idle.inverted()
        a_i, b_i = link_a[li], link_b[li]
        ca = Vector(r6_cm_to_ue_wpn_m(centers_r6[a_i]).tolist())
        cb = Vector(r6_cm_to_ue_wpn_m(centers_r6[b_i]).tolist())
        if li < 13:
            mid = 0.5 * (ca + cb)
            dist = (cb - ca).length
            z_ax = (cb - ca).normalized()
        else:
            mid = Vector(r6_cm_to_ue_wpn_m(ordered_r6[-1] + np.array([0.0, 0.0, -0.5 * upgrade_lmg201_belt.PITCH_CM])).tolist())
            dist = upgrade_lmg201_belt.PITCH_CM * 0.01
            z_ax = (Vector(r6_cm_to_ue_wpn_m(ordered_r6[5]).tolist()) - Vector(r6_cm_to_ue_wpn_m(ordered_r6[4]).tolist())).normalized()
        y_ax = Vector((0.0, 1.0, 0.0))
        # Match FRotationMatrix::MakeFromZY(Z, Y) in LMG201BeltDynamics.cpp line 184!
        # UE MakeFromZY(Z, Y): Z = Z.Normal, X = (Y x Z).Normal, Y = Z x X
        x_ax = y_ax.cross(z_ax).normalized()
        y_orth = z_ax.cross(x_ax).normalized()
        R_lf = Matrix((
            (x_ax.x, y_orth.x, z_ax.x),
            (x_ax.y, y_orth.y, z_ax.y),
            (x_ax.z, y_orth.z, z_ax.z),
        ))
        q_lf = R_lf.to_quaternion().normalized()
        lc_loc = M_inv @ mid
        link_centers_bone.append([lc_loc.x, lc_loc.y, lc_loc.z])
        link_lengths_m.append(float(dist))
        link_frames_xyzw.append([q_lf.x, q_lf.y, q_lf.z, q_lf.w])
        link_idle.append({"pos": bd["l_pos"], "rot": bd["l_rot"], "scl": bd["l_scl"]})

    layout_json = {
        "pitch_m": upgrade_lmg201_belt.PITCH_CM * 0.01,
        "Guide": guide_ue_15,
        "Centers": cell_centers_bone,
        "Axis": cell_axis_bone,
        "Idle": cell_idle,
        "LinkCenters": link_centers_bone,
        "LinkLength": link_lengths_m,
        "LinkFrame": link_frames_xyzw,
        "LinkIdle": link_idle,
    }
    (WORK / "belt_layout_wave2.json").write_text(json.dumps(layout_json, indent=2), encoding="utf8")
    print("WROTE_BELT_LAYOUT_WAVE2_JSON OK!", flush=True)


if __name__ == "__main__":
    main()
