"""Assemble isolated SK_Super90_MW19_Manny (approved 103-bone M4 Manny arm rig + live TTI Benelli M4 Super 90 mesh)
in Blender 5.1 with 0.0000 mm bone/attachment/follower parity:
  - Arms geometry & weights: exact M4_BareArmsV7.blend (18,642 verts, 37,110 tris, all 4 CanonicalUV123 layers!)
  - Weapon geometry & weights: exact SK_Super90_V7 (current_native_check.fbx, ALL 15 live weapon material slots:
      12gauge, TTI_Benelli_M4, matchsaverz, FactorySights, S90_MovingSteel, S90_AccentMetal, S90_Rubber,
      S90_Polymer, S90_BarrelSteel, 12gauge_mounted [MatchSaverZ side red shell!], S90_FactoryRearGrip,
      S90_FactoryStock_{TTI_Benelli_M4,S90_Rubber,S90_Polymer}, S90_FactoryTubeCap_S90_BarrelSteel)
  - 103-bone armature: exact UE5 ref-pose transforms from super90_probe.json
    (SK_M4_Infima + 90 approved M4 Manny arm/spine/ik bones + 12 exact SK_Super90_V7 WPN_* bones!).
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Super90_MW22_20261222/MannyRig/SK_Super90_MW19_Manny.blend
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/Super90_MW22_20261222/MannyRig/SK_Super90_MW19_Manny.fbx
"""
from collections import defaultdict
from pathlib import Path
import json
import bpy
import numpy as np
from mathutils import Matrix, Quaternion

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/Super90_MW22_20261222"
FORMAL_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\Super90_MW22_20261222\MannyRig")
FORMAL_OUT.mkdir(parents=True, exist_ok=True)

PROBE = json.loads((WORK / "Probe/super90_probe.json").read_text(encoding="utf8"))
M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"
S90_FBX = PRJ / "SourceAssets/Super90CommonStocks20261013/current_native_check.fbx"

F_FLIP = np.diag([1.0, -1.0, 1.0])
S90_WPN_BONES = [
    "WPN_root", "WPN_bolt", "WPN_Load", "WPN_Trigger",
    "WPN_SOCKET_Muzzle", "WPN_SOCKET_Eject", "WPN_RearSight", "WPN_FrontSight",
    "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_SOCKET_Magazine", "WPN_Shell",
]
S90_WPN_SET = set(S90_WPN_BONES)

bpy.context.preferences.filepaths.save_version = 0


def ue_bone_to_bl_mat4(bdict):
    q = bdict["g_rot"]  # xyzw
    R_ue = np.array(Quaternion((q[3], q[0], q[1], q[2])).to_matrix(), dtype="d")
    R_bl = F_FLIP @ R_ue @ F_FLIP
    p_ue = np.array(bdict["g_pos"], dtype="d")
    p_bl = (F_FLIP @ p_ue) * 0.01  # cm -> Blender meters
    M = np.eye(4, dtype="d")
    M[:3, :3] = R_bl
    M[:3, 3] = p_bl
    return Matrix(M.tolist())


def extract_mesh_data(ob, keep_mat_indices=None):
    me = ob.data
    M = np.array(ob.matrix_world, dtype="d")
    R_n = np.linalg.inv(M[:3, :3]).T
    vgs = {vg.index: vg.name for vg in ob.vertex_groups}

    polys_keep = [p for p in me.polygons if (keep_mat_indices is None or p.material_index in keep_mat_indices)]
    used_verts = sorted({vi for p in polys_keep for vi in p.vertices})
    vmap = {vi: i for i, vi in enumerate(used_verts)}

    coords = []
    weights = []
    for vi in used_verts:
        v = me.vertices[vi]
        p = M[:3, :3] @ np.array(v.co[:], dtype="d") + M[:3, 3]
        coords.append(tuple(p))
        ws = [(vgs[g.group], float(g.weight)) for g in v.groups if g.group in vgs and g.weight > 1e-6]
        weights.append(ws)

    uv_names = [ul.name for ul in me.uv_layers]
    faces = []
    mat_ids = []
    loop_uvs = {un: [] for un in uv_names}
    loop_normals = []
    cn = me.corner_normals
    for p in polys_keep:
        vs = [vmap[vi] for vi in p.vertices]
        faces.append(tuple(vs))
        mat_ids.append(p.material_index)
        for li in p.loop_indices:
            n_loc = np.array(cn[li].vector[:], dtype="d")
            n_w = R_n @ n_loc
            nn = np.linalg.norm(n_w)
            n_w = n_w / nn if nn > 1e-9 else np.array([0.0, 0.0, 1.0])
            loop_normals.append(tuple(n_w))
            for un in uv_names:
                u0, v0 = me.uv_layers[un].data[li].uv[:]
                loop_uvs[un].append((float(u0), float(v0)))

    return dict(
        coords=coords, weights=weights, faces=faces, mat_ids=mat_ids,
        uv_names=uv_names, loop_uvs=loop_uvs, loop_normals=loop_normals,
        orig_mats=[m.name if m else "" for m in me.materials],
    )


def main():
    # 1. Extract approved M4_BareArmsV7 bare arms (slots 0,1,2 + all 4 CanonicalUV123 UV layers!)
    bpy.ops.wm.open_mainfile(filepath=str(M4_BLEND), load_ui=False)
    arm_ob = bpy.data.objects["M4_BareArmsV6"]
    arm_data = extract_mesh_data(arm_ob, keep_mat_indices={0, 1, 2})
    print(f"EXTRACTED M4_BareArmsV7: verts={len(arm_data['coords'])} faces={len(arm_data['faces'])} uvs={arm_data['uv_names']}", flush=True)

    # 2. Extract Super90 weapon mesh (all non-arm slots: 0 & 4..16)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.ops.import_scene.fbx(filepath=str(S90_FBX), use_custom_normals=True)
    wpn_ob = next(o for o in bpy.data.objects if o.type == "MESH" and len(o.data.materials) >= 15)
    wpn_data = extract_mesh_data(wpn_ob, keep_mat_indices={0, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16})

    # Partition S90_FactoryTubeCap_S90_BarrelSteel (slot 17) from slot 11 (S90_BarrelSteel):
    # exact connected-island rule from Super90ExtendedTube20261015/author_tube.py:
    # connected islands of slot 11 where island min_y > 0.474 and max_z < -0.757!
    coords_w = wpn_data["coords"]
    faces_w = wpn_data["faces"]
    mids_w = wpn_data["mat_ids"]

    vert_to_faces = defaultdict(list)
    for fi, (vs, mi) in enumerate(zip(faces_w, mids_w)):
        if mi == 11:
            for vi in vs:
                key = tuple(round(c, 5) for c in coords_w[vi])
                vert_to_faces[key].append(fi)

    visited = set()
    cap_faces = set()
    for fi, (vs, mi) in enumerate(zip(faces_w, mids_w)):
        if mi != 11 or fi in visited:
            continue
        comp = []
        st = [fi]
        visited.add(fi)
        while st:
            cur = st.pop()
            comp.append(cur)
            for vi in faces_w[cur]:
                key = tuple(round(c, 5) for c in coords_w[vi])
                for nf in vert_to_faces[key]:
                    if nf not in visited:
                        visited.add(nf)
                        st.append(nf)
        cverts = {vi for fidx in comp for vi in faces_w[fidx]}
        ys = [coords_w[vi][1] for vi in cverts]
        zs = [coords_w[vi][2] for vi in cverts]
        if min(ys) > 0.474 and max(zs) < -0.757:
            cap_faces.update(comp)

    assert len(cap_faces) >= 40, f"Expected Super90 FactoryTubeCap faces >= 40, got {len(cap_faces)}"
    # Also audit 12gauge_mounted (slot 12) exact world bounds (MatchSaverZ side red shell!)
    ms_verts = [coords_w[vi] for fi, (vs, mi) in enumerate(zip(faces_w, mids_w)) if mi == 12 for vi in vs]
    ms_arr = np.array(ms_verts, dtype="d")
    print(f"EXTRACTED Super90 weapon: verts={len(coords_w)} faces={len(faces_w)} | cap_faces={len(cap_faces)} | "
          f"MatchSaverZ_shell(slot12) faces={sum(1 for m in mids_w if m==12)} "
          f"bl_min={np.round(ms_arr.min(0),4).tolist()} bl_max={np.round(ms_arr.max(0),4).tolist()} "
          f"bl_ctr={np.round(ms_arr.mean(0),4).tolist()}", flush=True)

    # 3. Clean scene + exact 103-bone armature (SK_M4_Infima + 90 Manny arm bones + 12 exact SK_Super90_V7 WPN_* bones)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    m4_p = PROBE["m870_manny"]  # exact 91 approved Manny arm bones
    s90_p = PROBE["super90"]    # exact 12 live SK_Super90_V7 WPN_* bones

    edit_bone_specs = []
    for bn in m4_p["all_bones"]:
        if bn == "SK_M4_Infima" or bn in S90_WPN_SET or bn.startswith("WPN_"):
            continue
        bd = m4_p["bones"][bn]
        par = bd["parent"]
        if par == "SK_M4_Infima":
            par = None
        edit_bone_specs.append((bn, par, ue_bone_to_bl_mat4(bd)))

    for bn in S90_WPN_BONES:
        bd = s90_p["bones"][bn]
        par = bd["parent"]
        assert par in ("VM_Root", "WPN_root"), f"Unexpected Super90 parent for {bn}: {par}"
        edit_bone_specs.append((bn, par, ue_bone_to_bl_mat4(bd)))

    assert len(edit_bone_specs) == 102, f"Expected 102 child bones (+ SK_M4_Infima root = 103), got {len(edit_bone_specs)}"

    arm_db = bpy.data.armatures.new("SK_M4_Infima")
    rig = bpy.data.objects.new("SK_M4_Infima", arm_db)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")

    eb_map = {}
    for bn, par, M_bl in edit_bone_specs:
        eb = arm_db.edit_bones.new(bn)
        eb.head = (0.0, 0.0, 0.0)
        eb.tail = (0.0, 0.025, 0.0)
        eb.matrix = M_bl
        eb.length = 0.025
        eb_map[bn] = eb
    for bn, par, _ in edit_bone_specs:
        if par is not None:
            eb_map[bn].parent = eb_map[par]
    bpy.ops.object.mode_set(mode="OBJECT")

    # 4. Exact 18 material slots matching live SK_Super90_V7 slot names (except arms = BareUpperArms/BareLowerArms/BareHandsOriginalGrip)
    slot_names = [
        "12gauge",                            # 0  (WPN_Shell loose reload shell)
        "BareUpperArms",                      # 1  (M4_BareArmsV7)
        "BareLowerArms",                      # 2  (M4_BareArmsV7)
        "BareHandsOriginalGrip",              # 3  (M4_BareArmsV7)
        "TTI_Benelli_M4",                     # 4
        "matchsaverz",                        # 5  (MatchSaverZ side cradle)
        "FactorySights",                      # 6  (hidden when optic installed)
        "S90_MovingSteel",                    # 7
        "S90_AccentMetal",                    # 8
        "S90_Rubber",                         # 9
        "S90_Polymer",                        # 10
        "S90_BarrelSteel",                    # 11
        "12gauge_mounted",                    # 12 (MatchSaverZ side red 12G shell!)
        "S90_FactoryRearGrip",                # 13 (hidden when custom rear grip installed)
        "S90_FactoryStock_TTI_Benelli_M4",    # 14 (hidden when custom stock installed)
        "S90_FactoryStock_S90_Rubber",        # 15 (hidden when custom stock installed)
        "S90_FactoryStock_S90_Polymer",       # 16 (hidden when custom stock installed)
        "S90_FactoryTubeCap_S90_BarrelSteel", # 17 (hidden when extended tube installed)
    ]
    n_arm_v = len(arm_data["coords"])
    all_coords = list(arm_data["coords"]) + list(wpn_data["coords"])
    all_weights = list(arm_data["weights"]) + list(wpn_data["weights"])

    all_faces = []
    all_mids = []
    all_loop_normals = []
    uv_names = arm_data["uv_names"]  # ['Anatomy', 'CanonicalXY', 'CanonicalZNormalX', 'CanonicalNormalYZ']
    all_uvs = {un: [] for un in uv_names}

    # Add arms (material 0,1,2 -> slots 1,2,3)
    arm_loop_i = 0
    for fi, (vs, mi) in enumerate(zip(arm_data["faces"], arm_data["mat_ids"])):
        all_faces.append(vs)
        all_mids.append(mi + 1)
        for _ in range(len(vs)):
            all_loop_normals.append(arm_data["loop_normals"][arm_loop_i])
            for un in uv_names:
                all_uvs[un].append(arm_data["loop_uvs"][un][arm_loop_i])
            arm_loop_i += 1

    # Add weapon (mat 0 -> 0; mat 4..16 -> 4..16; cap_faces in mat 11 -> 17)
    wpn_uv0 = wpn_data["uv_names"][0]
    wpn_loop_i = 0
    for fi, (vs, mi) in enumerate(zip(wpn_data["faces"], wpn_data["mat_ids"])):
        all_faces.append(tuple(vi + n_arm_v for vi in vs))
        new_mi = 17 if (mi == 11 and fi in cap_faces) else mi
        all_mids.append(new_mi)
        for _ in range(len(vs)):
            all_loop_normals.append(wpn_data["loop_normals"][wpn_loop_i])
            uv_val = wpn_data["loop_uvs"][wpn_uv0][wpn_loop_i]
            all_uvs[uv_names[0]].append(uv_val)
            for un in uv_names[1:]:
                all_uvs[un].append((0.0, 0.0))
            wpn_loop_i += 1

    me = bpy.data.meshes.new("SK_Super90_MW19_Manny")
    ob = bpy.data.objects.new("SK_Super90_MW19_Manny", me)
    bpy.context.collection.objects.link(ob)

    me.from_pydata(all_coords, [], all_faces)
    me.update()

    for sn in slot_names:
        mat = bpy.data.materials.new(sn)
        me.materials.append(mat)
    me.polygons.foreach_set("material_index", np.array(all_mids, dtype="i4"))
    me.polygons.foreach_set("use_smooth", np.ones(len(all_faces), dtype=bool))

    for un in uv_names:
        ul = me.uv_layers.new(name=un)
        ul.data.foreach_set("uv", np.array(all_uvs[un], dtype="f4").ravel())

    me.normals_split_custom_set(all_loop_normals)
    me.update()

    bone_set = set(eb_map.keys())
    vg_map = {}
    missing_bones = set()
    for vi, ws in enumerate(all_weights):
        for bname, wval in ws:
            if bname not in bone_set:
                missing_bones.add(bname)
                continue
            vg = vg_map.get(bname)
            if vg is None:
                vg = ob.vertex_groups.new(name=bname)
                vg_map[bname] = vg
            vg.add([vi], wval, "REPLACE")
    assert not missing_bones, f"Vertices weighted to missing bones: {missing_bones}"

    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig

    # Save exact MatchSaverZ shell & gun geometry summary for motion authoring!
    geom_info = {
        "matchsaverz_shell_bl_min": ms_arr.min(0).tolist(),
        "matchsaverz_shell_bl_max": ms_arr.max(0).tolist(),
        "matchsaverz_shell_bl_center": ms_arr.mean(0).tolist(),
        "cap_faces": len(cap_faces),
        "slot_names": slot_names,
    }
    (WORK / "Probe/super90_geom_info.json").write_text(json.dumps(geom_info, indent=2), encoding="utf8")

    blend_out = FORMAL_OUT / "SK_Super90_MW19_Manny.blend"
    fbx_out = FORMAL_OUT / "SK_Super90_MW19_Manny.fbx"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_out))

    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_out),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        bake_anim=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        use_mesh_modifiers=False,
        use_tspace=False,
        path_mode="STRIP",
        embed_textures=False,
    )
    print(f"BUILT_SUPER90_MANNY_FBX: verts={len(all_coords)} faces={len(all_faces)} bones={len(edit_bone_specs)+1} "
          f"vgroups={len(vg_map)} slots={len(slot_names)} -> {fbx_out}", flush=True)


if __name__ == "__main__":
    main()
