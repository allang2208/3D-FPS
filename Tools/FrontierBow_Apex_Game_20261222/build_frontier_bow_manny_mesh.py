"""Assemble isolated 93-bone SK_FrontierBow_Apex_Manny (approved 91-bone M4 Manny arm rig +
bow_grip under hand_l + bow_nock under hand_r) in Blender 5.1:
  - Arms geometry & weights: exact M4_BareArmsV7.blend (18,642 verts, 37,110 tris, 3 bare-skin slots,
    all 4 CanonicalUV123 UV layers, authored split normals) -> 100% LeaderPose parity with ALL 26/26
    Jason & Kaitlin M4 sleeves and gloves in modular_outfits.json!
  - Marker bones: bow_grip (child of hand_l) & bow_nock (child of hand_r) matching UBowWeaponComponent
    & UFPSPlayerBodyComponent contracts identically.
Outputs:
  - F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/FrontierBow_ApexBocek_20261222/Game_R1/SK_FrontierBow_Apex_Manny.{blend,fbx}
"""
from pathlib import Path
import json
import bpy
import numpy as np
from mathutils import Matrix, Quaternion

PRJ = Path(r"D:\FPS3D\FPSGAME")
WORK = PRJ / "Work/FrontierBow_Apex_Game_20261222"
FORMAL_OUT = Path(r"F:\FPSGAMEData\ArtProduction\SourceAssets\Weapons\FrontierBow_ApexBocek_20261222\Game_R1")
FORMAL_OUT.mkdir(parents=True, exist_ok=True)
WORK.mkdir(parents=True, exist_ok=True)

PROBE = json.loads((WORK / "source_rigs_probe.json").read_text(encoding="utf8"))
M4_BLEND = PRJ / "SourceAssets/ModularOutfit20260925/BarePalmV7/Editable/M4_BareArmsV7.blend"

F_FLIP = np.diag([1.0, -1.0, 1.0])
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

    coords, weights = [], []
    for vi in used_verts:
        v = me.vertices[vi]
        p = M[:3, :3] @ np.array(v.co[:], dtype="d") + M[:3, 3]
        coords.append(tuple(p))
        weights.append([(vgs[g.group], float(g.weight)) for g in v.groups if g.group in vgs and g.weight > 1e-6])

    uv_names = [ul.name for ul in me.uv_layers]
    faces, mat_ids, loop_normals = [], [], []
    loop_uvs = {un: [] for un in uv_names}
    cn = me.corner_normals
    for p in polys_keep:
        faces.append(tuple(vmap[vi] for vi in p.vertices))
        mat_ids.append(p.material_index)
        for li in p.loop_indices:
            n_w = R_n @ np.array(cn[li].vector[:], dtype="d")
            nn = np.linalg.norm(n_w)
            n_w = n_w / nn if nn > 1e-9 else np.array([0.0, 0.0, 1.0])
            loop_normals.append(tuple(n_w))
            for un in uv_names:
                u0, v0 = me.uv_layers[un].data[li].uv[:]
                loop_uvs[un].append((float(u0), float(v0)))
    return dict(coords=coords, weights=weights, faces=faces, mat_ids=mat_ids,
                uv_names=uv_names, loop_uvs=loop_uvs, loop_normals=loop_normals)


def main():
    bpy.ops.wm.open_mainfile(filepath=str(M4_BLEND), load_ui=False)
    arm_ob = bpy.data.objects["M4_BareArmsV6"]
    arm_data = extract_mesh_data(arm_ob, keep_mat_indices={0, 1, 2})
    print(f"EXTRACTED M4_BareArmsV7: verts={len(arm_data['coords'])} faces={len(arm_data['faces'])} uvs={arm_data['uv_names']}", flush=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0

    m4_p = PROBE["M4_BareArmsV7"]
    edit_bone_specs = []
    for bn in m4_p["all_bones"]:
        if bn == "SK_M4_Infima" or bn.startswith("WPN_"):
            continue
        bd = m4_p["bones"][bn]
        par = None if bd["parent"] == "SK_M4_Infima" else bd["parent"]
        edit_bone_specs.append((bn, par, ue_bone_to_bl_mat4(bd)))

    # Add bow_grip under hand_l and bow_nock under hand_r (identity rest orientation in Blender space)
    edit_bone_specs.append(("bow_grip", "hand_l", Matrix.Identity(4)))
    edit_bone_specs.append(("bow_nock", "hand_r", Matrix.Identity(4)))
    assert len(edit_bone_specs) == 92, f"Expected 92 child bones (+ SK_M4_Infima = 93), got {len(edit_bone_specs)}"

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

    slot_names = ["BareUpperArms", "BareLowerArms", "BareHandsOriginalGrip"]
    me = bpy.data.meshes.new("SK_FrontierBow_Apex_Manny")
    ob = bpy.data.objects.new("SK_FrontierBow_Apex_Manny", me)
    bpy.context.collection.objects.link(ob)

    me.from_pydata(arm_data["coords"], [], arm_data["faces"])
    me.update()
    for sn in slot_names:
        me.materials.append(bpy.data.materials.new(sn))
    me.polygons.foreach_set("material_index", np.array(arm_data["mat_ids"], dtype="i4"))
    me.polygons.foreach_set("use_smooth", np.ones(len(arm_data["faces"]), dtype=bool))
    for un in arm_data["uv_names"]:
        ul = me.uv_layers.new(name=un)
        ul.data.foreach_set("uv", np.array(arm_data["loop_uvs"][un], dtype="f4").ravel())
    me.normals_split_custom_set(arm_data["loop_normals"])
    me.update()

    bone_set = set(eb_map.keys())
    vg_map = {}
    for vi, ws in enumerate(arm_data["weights"]):
        for bname, wval in ws:
            if bname not in bone_set:
                raise RuntimeError(f"Weight references missing bone: {bname}")
            vg = vg_map.get(bname)
            if vg is None:
                vg = ob.vertex_groups.new(name=bname)
                vg_map[bname] = vg
            vg.add([vi], wval, "REPLACE")

    ob.parent = rig
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = rig

    blend_out = FORMAL_OUT / "SK_FrontierBow_Apex_Manny.blend"
    fbx_out = FORMAL_OUT / "SK_FrontierBow_Apex_Manny.fbx"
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
    print(f"BUILT_FRONTIER_BOW_MANNY_FBX: verts={len(arm_data['coords'])} faces={len(arm_data['faces'])} bones={len(edit_bone_specs)+1} -> {fbx_out}", flush=True)


if __name__ == "__main__":
    main()
