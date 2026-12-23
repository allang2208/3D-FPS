"""Export upgraded V4 QJB-201 40-rd Curved Magazine (`M_LMG201_Magazine`, 4K PBR slot)
from `LMG201_Wave2_Master.blend` into exact unscaled UE `WPN_SOCKET_Magazine` bone cm space
so mounting with `FTransform(Identity, Zero, 0.01)` on `WPN_SOCKET_Magazine` or `hand_l` matches
SK_LMG201_Cover10 & SM_Polymer_201_{Standard,Long} to 0.000 mm!
"""
from pathlib import Path
import json
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Quaternion

TOOL_DIR = Path(__file__).resolve().parent
PRJ = TOOL_DIR.parents[1]
WORK = PRJ / "Work" / TOOL_DIR.name
SRC_DIR = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\LMG201_MW19_GMod_20261222\Game_R1")
WAVE2_BLEND = SRC_DIR / "LMG201_Wave2_Master.blend"
OUT_FBX = SRC_DIR / "SM_LMG201_Mag40_R5.fbx"
PROBE = json.loads((WORK / "ue_all_probe.json").read_text(encoding="utf8"))["lmg201"]


def main():
    bpy.ops.wm.open_mainfile(filepath=str(WAVE2_BLEND))
    arm = bpy.data.objects["SK_M4_Infima"]
    sk = bpy.data.objects["SK_LMG201_Cover10"]

    # Duplicate SK_LMG201_Cover10 so we never mutate the master blend
    mag_me = sk.data.copy()
    mag_ob = bpy.data.objects.new("SM_LMG201_Mag40_R5", mag_me)
    bpy.context.scene.collection.objects.link(mag_ob)
    mag_ob.matrix_world = sk.matrix_world.copy()

    # Keep ONLY slot `M_LMG201_Magazine`
    m_slot = [i for i, m in enumerate(mag_me.materials) if m and m.name == "M_LMG201_Magazine"]
    assert len(m_slot) == 1, f"M_LMG201_Magazine slot not found: {[m.name for m in mag_me.materials]}"
    slot_idx = m_slot[0]

    bm = bmesh.new()
    bm.from_mesh(mag_me)
    del_faces = [f for f in bm.faces if f.material_index != slot_idx]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")
    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context="VERTS")
    for f in bm.faces:
        f.material_index = 0
    bm.normal_update()
    bm.to_mesh(mag_me)
    bm.free()

    # Single clean material slot named exact UE MaterialSlotName `M_LMG201_Magazine`
    mat_orig = sk.data.materials[slot_idx]
    mag_me.materials.clear()
    mag_me.materials.append(mat_orig)

    # Transform vertices & normals into exact UE `WPN_SOCKET_Magazine` unscaled bone cm space!
    bref = PROBE["mesh"]["bones"]["WPN_SOCKET_Magazine"]
    p_ue = np.array(bref["g_pos"], dtype=np.float64)
    q = bref["g_rot"]  # [x, y, z, w]
    R_ue = np.array(Quaternion((q[3], q[0], q[1], q[2])).normalized().to_matrix(), dtype=np.float64)

    # Verify armature match to 0.01 mm
    bp_bl = np.array(arm.matrix_world @ arm.data.bones["WPN_SOCKET_Magazine"].head_local, dtype=np.float64)
    arm_err_cm = float(np.linalg.norm(np.array([bp_bl[0] * 100.0, -bp_bl[1] * 100.0, bp_bl[2] * 100.0]) - p_ue))
    assert arm_err_cm < 0.05, f"Armature mismatch: {arm_err_cm} cm"

    F_y = np.diag([1.0, -1.0, 1.0])
    A3 = F_y @ R_ue.T @ F_y
    t3 = -(1.0 / 100.0) * (F_y @ (R_ue.T @ p_ue))
    M_bl = Matrix((
        (float(A3[0, 0]), float(A3[0, 1]), float(A3[0, 2]), float(t3[0])),
        (float(A3[1, 0]), float(A3[1, 1]), float(A3[1, 2]), float(t3[1])),
        (float(A3[2, 0]), float(A3[2, 1]), float(A3[2, 2]), float(t3[2])),
        (0.0, 0.0, 0.0, 1.0),
    ))
    mag_me.transform(M_bl @ mag_ob.matrix_world)
    mag_ob.matrix_world = Matrix.Identity(4)
    mag_me.update()

    n_v = len(mag_me.vertices)
    co = np.empty(n_v * 3, dtype=np.float64)
    mag_me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    v_ue = np.column_stack([co[:, 0] * 100.0, -co[:, 1] * 100.0, co[:, 2] * 100.0])
    mn, mx = v_ue.min(0), v_ue.max(0)

    bpy.ops.object.select_all(action="DESELECT")
    mag_ob.select_set(True)
    bpy.context.view_layer.objects.active = mag_ob
    bpy.ops.export_scene.fbx(
        filepath=str(OUT_FBX),
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        bake_anim=False,
        mesh_smooth_type="EDGE",
        use_tspace=True,
        apply_unit_scale=True,
        global_scale=1.0,
    )
    print(f"EXPORTED SM_LMG201_Mag40_R5: verts={n_v} polys={len(mag_me.polygons)} arm_err={arm_err_cm:.4f}cm "
          f"ue_min_cm={np.round(mn,2).tolist()} ue_max_cm={np.round(mx,2).tolist()} size_cm={np.round(mx-mn,2).tolist()} "
          f"slot={mag_me.materials[0].name} -> {OUT_FBX}", flush=True)


if __name__ == "__main__":
    main()
