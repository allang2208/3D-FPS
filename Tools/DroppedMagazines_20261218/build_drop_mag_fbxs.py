
import bpy, bmesh, json, math, os
from pathlib import Path
import numpy as np
from mathutils import Matrix, Vector, Quaternion

WORK = Path(r"d:\FPS3D\FPSGAME\Work\DroppedMagazines_20261218")
OUT_FBX = WORK / "DropMagFBX"
OUT_FBX.mkdir(parents=True, exist_ok=True)
DATA = json.loads((WORK / "export_and_probe.json").read_text(encoding="utf8"))

def quat_xyzw_to_mat3(q):
    # UE FQuat (x,y,z,w) -> Blender Quaternion((w,x,y,z)) -> 3x3 numpy
    bq = Quaternion((q[3], q[0], q[1], q[2])).normalized()
    return np.array(bq.to_matrix(), dtype=np.float64)

results = {}

for key, info in DATA["specs"].items():
    if "error" in info or not info.get("fbx"):
        results[key] = {"error": info.get("error", "no fbx")}
        continue

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=info["fbx"], use_anim=False)

    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    if not meshes:
        results[key] = {"error": "no mesh in fbx"}
        continue

    # UE5 FBX export writes Material Asset Names (not MaterialSlotNames) in exact slot-index order!
    # Map slot index -> canonical UE MaterialSlotName via info["all_mats"].
    all_mats = info["all_mats"]
    want_slots = set(info["slots"])
    if key == "svd":
        # SVD factory magazine floorplate/interior uses SVD_InterfaceSteel weighted to WPN_SOCKET_Magazine
        want_slots.add("SVD_InterfaceSteel")

    # Select canonical runtime bone: M24 factory mag is skinned to WPN_Magazine (not WPN_SOCKET_Magazine)!
    runtime_bone = info["bone"]
    runtime_bref = info["bone_ref"]
    if key == "m24" and "WPN_Magazine" in info.get("extra_bones", {}):
        runtime_bone = "WPN_Magazine"
        runtime_bref = info["extra_bones"]["WPN_Magazine"]

    # Extra child bones belonging strictly to the magazine assembly (lid / follower)
    extra_child_bones = {
        "pkm": {"PKM_BoxLid"},
        "m1911": {"WPN_Follower"},
    }.get(key, set())

    kept_objs = []
    bone_diag = {}
    for ob in meshes:
        if len(ob.material_slots) != len(all_mats):
            results[key] = {
                "error": f"slot count mismatch: fbx={len(ob.material_slots)} vs ue={len(all_mats)}",
                "fbx_mats": [ms.material.name if ms.material else None for ms in ob.material_slots],
            }
            kept_objs = []
            break

        slot_ok = {}
        for si, canon_slot in enumerate(all_mats):
            if canon_slot in want_slots:
                slot_ok[si] = canon_slot
        if not slot_ok:
            continue

        # Check vertex group weights BEFORE clearing modifiers/parent
        vg_names = {vg.index: vg.name for vg in ob.vertex_groups}
        target_bones = {runtime_bone} | extra_child_bones
        # Collect per-face dominant bone + weight on target_bones
        poly_on_mag_bone = []
        slot_bone_counts = {}
        verts = ob.data.vertices
        for poly in ob.data.polygons:
            if poly.material_index not in slot_ok:
                poly_on_mag_bone.append(False)
                continue
            bw = {}
            for vi in poly.vertices:
                for g in verts[vi].groups:
                    bn = vg_names.get(g.group, "")
                    bw[bn] = bw.get(bn, 0.0) + g.weight
            top_b = max(bw.items(), key=lambda kv: kv[1])[0] if bw else "<none>"
            sn = slot_ok[poly.material_index]
            slot_bone_counts.setdefault(sn, {})
            slot_bone_counts[sn][top_b] = slot_bone_counts[sn].get(top_b, 0) + 1
            tot_target = sum(bw.get(tb, 0.0) for tb in target_bones)
            on_mag = tot_target > 0.25 * len(poly.vertices)
            poly_on_mag_bone.append(on_mag)
        bone_diag = slot_bone_counts

        # If target bones own faces in wanted slots, keep ONLY faces weighted to target bones
        # (prevents stray chamber/receiver shells sharing a slot name from sneaking into the mag!)
        has_mag_weighted = any(poly_on_mag_bone)

        # Convert to world space copy with ONLY wanted faces
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        mw = ob.matrix_world.copy()
        ob.parent = None
        ob.matrix_world = mw
        ob.modifiers.clear()
        ob.data.transform(mw)
        ob.matrix_world = Matrix.Identity(4)

        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.faces.ensure_lookup_table()
        del_faces = []
        for fi, f in enumerate(bm.faces):
            if f.material_index not in slot_ok:
                del_faces.append(f)
            elif has_mag_weighted and not poly_on_mag_bone[fi]:
                del_faces.append(f)
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context='FACES')
        loose_v = [v for v in bm.verts if not v.link_faces]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        bm.to_mesh(ob.data)
        bm.free()

        if len(ob.data.polygons) == 0:
            continue

        # Clean material slot list to ONLY used slots, naming each Blender material with exact UE MaterialSlotName
        # First rename any existing imported materials so Blender never appends ".001"!
        for existing_m in list(bpy.data.materials):
            existing_m.name = "__old_" + existing_m.name
        old_poly_mats = [p.material_index for p in ob.data.polygons]
        used_idx = sorted(set(old_poly_mats))
        remap = {old_i: new_i for new_i, old_i in enumerate(used_idx)}
        new_mats = []
        for old_i in used_idx:
            canon_name = slot_ok[old_i]
            mat = bpy.data.materials.new(name=canon_name)
            new_mats.append(mat)
        # MUST clear+append materials BEFORE writing polygon material_index,
        # because ob.data.materials.clear() resets every polygon's material_index to 0!
        ob.data.materials.clear()
        for m in new_mats:
            ob.data.materials.append(m)
        for p, old_i in zip(ob.data.polygons, old_poly_mats):
            p.material_index = remap[old_i]
        kept_objs.append(ob)

    if key in results and "error" in results[key]:
        continue
    if not kept_objs:
        results[key] = {"error": f"no faces matched slots={info['slots']}", "bone_diag": bone_diag}
        continue

    if len(kept_objs) > 1:
        bpy.ops.object.select_all(action='DESELECT')
        for o in kept_objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = kept_objs[0]
        bpy.ops.object.join()
    ob = kept_objs[0]
    ob.name = f"SM_DropMag_{key}"

    # Transform vertices from Blender world meters -> UE cm -> UE MagBone local cm -> Blender export meters!
    # Wait: verify Blender FBX import coordinate convention:
    # UE5 exports component space (X_ue, Y_ue, Z_ue) in cm; Blender FBX importer maps it to (X_ue/100, -Y_ue/100, Z_ue/100) in m!
    # Let's ALSO cross-check against imported armature bone position so we verify scale/sign to 0.01 mm!
    bref = runtime_bref
    p_ue = np.array(bref["pos"], dtype=np.float64)     # cm
    R_ue = quat_xyzw_to_mat3(bref["quat"])              # UE bone -> UE component

    # Check if Blender FBX imported at cm (100x) or m (1x) using armature bone location!
    arms = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE']
    bl_scale_to_cm = 100.0
    arm_err_cm = -1.0
    if arms and runtime_bone in arms[0].data.bones:
        ab = arms[0].data.bones[runtime_bone]
        bp_bl = np.array(arms[0].matrix_world @ ab.head_local, dtype=np.float64)
        # Test both 100.0 (meters) and 1.0 (cm)
        e100 = np.linalg.norm(np.array([bp_bl[0]*100, -bp_bl[1]*100, bp_bl[2]*100]) - p_ue)
        e1   = np.linalg.norm(np.array([bp_bl[0],     -bp_bl[1],     bp_bl[2]])     - p_ue)
        if e1 < e100:
            bl_scale_to_cm = 1.0
            arm_err_cm = float(e1)
        else:
            bl_scale_to_cm = 100.0
            arm_err_cm = float(e100)

    # Build exact proper rigid+uniform-scale 4x4 matrix in Blender space so me.transform()
    # transforms vertices AND custom split normals identically!
    # v_ue_cm     = bl_scale_to_cm * F @ co
    # v_loc_ue_cm = R_ue.T @ (v_ue_cm - p_ue)
    # co_out      = (1/100) * F @ v_loc_ue_cm
    F_y = np.diag([1.0, -1.0, 1.0])
    A3 = (bl_scale_to_cm / 100.0) * (F_y @ R_ue.T @ F_y)
    t3 = -(1.0 / 100.0) * (F_y @ (R_ue.T @ p_ue))
    M_bl = Matrix((
        (float(A3[0, 0]), float(A3[0, 1]), float(A3[0, 2]), float(t3[0])),
        (float(A3[1, 0]), float(A3[1, 1]), float(A3[1, 2]), float(t3[1])),
        (float(A3[2, 0]), float(A3[2, 1]), float(A3[2, 2]), float(t3[2])),
        (0.0, 0.0, 0.0, 1.0),
    ))
    me = ob.data
    me.transform(M_bl)
    me.update()

    n_v = len(me.vertices)
    co_out = np.empty(n_v * 3, dtype=np.float64)
    me.vertices.foreach_get("co", co_out)
    co_out = co_out.reshape(-1, 3)
    v_loc_ue_cm = np.empty_like(co_out)
    v_loc_ue_cm[:, 0] =  co_out[:, 0] * 100.0
    v_loc_ue_cm[:, 1] = -co_out[:, 1] * 100.0
    v_loc_ue_cm[:, 2] =  co_out[:, 2] * 100.0

    # Export clean StaticMesh FBX
    out_path = OUT_FBX / f"SM_DropMag_{key}.fbx"
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(
        filepath=str(out_path),
        use_selection=True,
        object_types={'MESH'},
        axis_forward='-Y',
        axis_up='Z',
        bake_anim=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
    )

    mn = v_loc_ue_cm.min(axis=0)
    mx = v_loc_ue_cm.max(axis=0)
    sz = mx - mn
    results[key] = {
        "fbx": str(out_path),
        "sk_path": info["sk_path"],
        "bone": runtime_bone,
        "verts": n_v,
        "tris": len(me.polygons),
        "slots": [m.name for m in me.materials],
        "slot_materials": info["slot_materials"],
        "ue_local_min_cm": [round(float(x), 2) for x in mn],
        "ue_local_max_cm": [round(float(x), 2) for x in mx],
        "ue_local_size_cm": [round(float(x), 2) for x in sz],
        "arm_err_cm": round(arm_err_cm, 4),
        "bone_diag": bone_diag,
    }
    print(f"BUILT SM_DropMag_{key:14s}: tris={len(me.polygons):5d} size_cm={[round(float(x),1) for x in sz]} ctr_cm={[round(float(x),1) for x in (mn+mx)*0.5]} arm_err={arm_err_cm:.4f}cm slots={[m.name for m in me.materials]}", flush=True)

(WORK / "drop_mag_fbx_manifest.json").write_text(json.dumps(results, indent=2), encoding="utf8")
print("BUILD_DROP_MAG_FBXS_DONE", flush=True)
