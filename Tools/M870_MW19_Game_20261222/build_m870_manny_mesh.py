"""Assemble isolated SK_M870_MW19_Manny (approved 101-bone M4 Manny arm rig + M870 Tactical weapon mesh)
in Blender 5.1 with 0.0000 mm bone/attachment/follower parity:
  - Arms geometry & weights: exact M4_BareArmsV7.blend (18,642 verts, 37,110 tris, all 4 CanonicalUV123 layers)
  - Weapon geometry & weights: exact M870 Native_Edit.blend (M_S90_12gauge + M870_OriginalSurface +
    reversible M870_FactoryFurniture + exact 24-face M870_FactoryTubeCap)
  - 103-bone armature: exact UE5 ref-pose transforms from source_rigs_probe.json
    (SK_M4_Infima + 90 M4 Manny arm/spine/ik bones + 12 M870 WPN_* bones with exact SK_M870_V7 WPN_root/WPN_bolt/WPN_Shell).
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/MannyRig/SK_M870_MW19_Manny.blend
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/M870_MW19_GMod_20261221/MannyRig/SK_M870_MW19_Manny.fbx
"""
from collections import defaultdict
from pathlib import Path
import json
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/M870_MW19_Game_20261222/MannyBuild"
FORMAL_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\M870_MW19_GMod_20261221\MannyRig")
FORMAL_OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)

PROBE = json.loads((WORK / "source_rigs_probe.json").read_text(encoding="utf8"))
M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"
M870_BLEND = PRJ / "SourceAssets/M870CommonFurniture20261016/Inputs/Native_Edit.blend"

F_FLIP = np.diag([1.0, -1.0, 1.0])
M870_WPN_BONES = [
    "WPN_root", "WPN_bolt", "WPN_Load", "WPN_Trigger",
    "WPN_SOCKET_Muzzle", "WPN_SOCKET_Eject", "WPN_RearSight", "WPN_FrontSight",
    "WPN_ChargingHandle", "WPN_BoltCatch", "WPN_SOCKET_Magazine", "WPN_Shell",
]
M870_WPN_SET = set(M870_WPN_BONES)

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
    """Snapshot vertices, loops, polys, UVs, split normals, vertex weights, and material names in world space."""
    me = ob.data
    M = np.array(ob.matrix_world, dtype="d")
    R_n = np.linalg.inv(M[:3, :3]).T
    vgs = {vg.index: vg.name for vg in ob.vertex_groups}

    # Build poly filter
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
    # Blender 5.1 exposes corner_normals directly on Mesh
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
        coords=coords,
        weights=weights,
        faces=faces,
        mat_ids=mat_ids,
        uv_names=uv_names,
        loop_uvs=loop_uvs,
        loop_normals=loop_normals,
        orig_mats=[m.name if m else "" for m in me.materials],
    )


def main():
    # 1. Extract M4_BareArmsV7 bare-arm mesh (all 3 skin materials + all 4 CanonicalUV123 UV layers!)
    bpy.ops.wm.open_mainfile(filepath=str(M4_BLEND), load_ui=False)
    arm_ob = bpy.data.objects["M4_BareArmsV6"]
    arm_data = extract_mesh_data(arm_ob, keep_mat_indices={0, 1, 2})
    print(f"EXTRACTED M4_BareArmsV7: verts={len(arm_data['coords'])} faces={len(arm_data['faces'])} uvs={arm_data['uv_names']}", flush=True)

    # 2. Extract M870 weapon mesh (slot 0 = M_S90_12gauge, slot 4 = M_M870_OriginalSurface) + exact Furniture & TubeCap splits!
    bpy.ops.wm.open_mainfile(filepath=str(M870_BLEND), load_ui=False)
    wpn_ob = bpy.data.objects["SK_M870_V7.001"]
    wpn_data = extract_mesh_data(wpn_ob, keep_mat_indices={0, 4})

    # Recompute exact M870_FactoryFurniture (connected island of slot 4 with any vert y < -0.445)
    # and exact M870_FactoryTubeCap (24 faces of slot 4 with all verts y >= 0.46 and -0.774 < z < -0.747)!
    coords_w = wpn_data["coords"]
    faces_w = wpn_data["faces"]
    mids_w = wpn_data["mat_ids"]

    vert_to_faces = defaultdict(list)
    for fi, (vs, mi) in enumerate(zip(faces_w, mids_w)):
        if mi == 4:
            for vi in vs:
                key = tuple(round(c, 6) for c in coords_w[vi])
                vert_to_faces[key].append(fi)

    furn_faces = {
        fi for fi, (vs, mi) in enumerate(zip(faces_w, mids_w))
        if mi == 4 and any(coords_w[vi][1] < -0.445 for vi in vs)
    }
    stack = list(furn_faces)
    while stack:
        fi = stack.pop()
        for vi in faces_w[fi]:
            key = tuple(round(c, 6) for c in coords_w[vi])
            for nf in vert_to_faces[key]:
                if nf not in furn_faces:
                    furn_faces.add(nf)
                    stack.append(nf)

    cap_faces = {
        fi for fi, (vs, mi) in enumerate(zip(faces_w, mids_w))
        if mi == 4 and all(coords_w[vi][1] >= 0.46 and -0.774 < coords_w[vi][2] < -0.747 for vi in vs)
    }
    assert len(cap_faces) == 24, f"Expected 24 M870_FactoryTubeCap faces, got {len(cap_faces)}"
    assert len(furn_faces) > 100, f"Unexpectedly small M870_FactoryFurniture face count: {len(furn_faces)}"
    assert furn_faces.isdisjoint(cap_faces), "FactoryFurniture and FactoryTubeCap overlapped!"
    print(f"EXTRACTED M870 weapon: verts={len(coords_w)} faces={len(faces_w)} | shell={sum(1 for m in mids_w if m==0)} "
          f"orig={sum(1 for i,m in enumerate(mids_w) if m==4 and i not in furn_faces and i not in cap_faces)} "
          f"furn={len(furn_faces)} cap={len(cap_faces)}", flush=True)

    # 3. Build clean scene from scratch
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    # 4. Build exact 103-bone armature:
    #    Armature object = SK_M4_Infima (becomes bone 0 with scale 100 in UE5!)
    #    Edit bones (102): all M4_BareArmsV7 bones except SK_M4_Infima and M4's WPN_* + all 12 M870 WPN_* bones!
    m4_p = PROBE["M4_BareArmsV7"]
    m8_p = PROBE["M870_V7"]

    edit_bone_specs = []
    for bn in m4_p["all_bones"]:
        if bn == "SK_M4_Infima" or bn in M870_WPN_SET or bn.startswith("WPN_"):
            continue
        bd = m4_p["bones"][bn]
        par = bd["parent"]
        if par == "SK_M4_Infima":
            par = None
        edit_bone_specs.append((bn, par, ue_bone_to_bl_mat4(bd)))

    for bn in M870_WPN_BONES:
        bd = m8_p["bones"][bn]
        par = bd["parent"]
        assert par in ("VM_Root", "WPN_root"), f"Unexpected M870 parent for {bn}: {par}"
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

    # 5. Build combined mesh with exact 7 material slots matching SK_M870_V7 indices!
    #    Slot 0: M_S90_12gauge
    #    Slot 1: BareUpperArms
    #    Slot 2: BareLowerArms
    #    Slot 3: BareHandsOriginalGrip
    #    Slot 4: M870_OriginalSurface
    #    Slot 5: M870_FactoryFurniture
    #    Slot 6: M870_FactoryTubeCap
    slot_names = [
        "M_S90_12gauge",
        "BareUpperArms",
        "BareLowerArms",
        "BareHandsOriginalGrip",
        "M870_OriginalSurface",
        "M870_FactoryFurniture",
        "M870_FactoryTubeCap",
    ]
    n_arm_v = len(arm_data["coords"])
    all_coords = list(arm_data["coords"]) + list(wpn_data["coords"])
    all_weights = list(arm_data["weights"]) + list(wpn_data["weights"])

    all_faces = []
    all_mids = []
    all_loop_normals = []
    uv_names = arm_data["uv_names"]  # ['Anatomy', 'CanonicalXY', 'CanonicalZNormalX', 'CanonicalNormalYZ']
    all_uvs = {un: [] for un in uv_names}

    # Add arms (material 0,1,2 -> slot 1,2,3)
    arm_loop_i = 0
    for fi, (vs, mi) in enumerate(zip(arm_data["faces"], arm_data["mat_ids"])):
        all_faces.append(vs)
        all_mids.append(mi + 1)
        for _ in range(len(vs)):
            all_loop_normals.append(arm_data["loop_normals"][arm_loop_i])
            for un in uv_names:
                all_uvs[un].append(arm_data["loop_uvs"][un][arm_loop_i])
            arm_loop_i += 1

    # Add weapon (mat 0 -> slot 0; mat 4 -> slot 4/5/6)
    wpn_uv0 = wpn_data["uv_names"][0]
    wpn_loop_i = 0
    for fi, (vs, mi) in enumerate(zip(wpn_data["faces"], wpn_data["mat_ids"])):
        all_faces.append(tuple(vi + n_arm_v for vi in vs))
        if mi == 0:
            new_mi = 0
        elif fi in furn_faces:
            new_mi = 5
        elif fi in cap_faces:
            new_mi = 6
        else:
            new_mi = 4
        all_mids.append(new_mi)
        for _ in range(len(vs)):
            all_loop_normals.append(wpn_data["loop_normals"][wpn_loop_i])
            uv_val = wpn_data["loop_uvs"][wpn_uv0][wpn_loop_i]
            all_uvs[uv_names[0]].append(uv_val)
            for un in uv_names[1:]:
                all_uvs[un].append((0.0, 0.0))
            wpn_loop_i += 1

    me = bpy.data.meshes.new("SK_M870_MW19_Manny")
    ob = bpy.data.objects.new("SK_M870_MW19_Manny", me)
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

    # Assign exact vertex weights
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

    # Save editable blend + export FBX!
    blend_out = FORMAL_OUT / "SK_M870_MW19_Manny.blend"
    fbx_out = FORMAL_OUT / "SK_M870_MW19_Manny.fbx"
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
    print(f"BUILT_M870_MANNY_FBX: verts={len(all_coords)} faces={len(all_faces)} bones={len(edit_bone_specs)+1} "
          f"vgroups={len(vg_map)} -> {fbx_out}", flush=True)


if __name__ == "__main__":
    main()
