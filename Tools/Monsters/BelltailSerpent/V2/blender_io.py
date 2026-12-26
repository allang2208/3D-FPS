"""Run in a fresh Blender 5.1 background process with -- prepare, lod or export."""
import json
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import BASE, OUT, SAMPLES, RIG, ANIMS, FBX, CLIPS, PREFIX, FPS, CONTRACT


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf8")


def activate(obj):
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def weights(mesh, bones):
    ids = [bones.index(x.name) for x in mesh.vertex_groups]
    ids4 = np.zeros((len(mesh.data.vertices), 4), np.int32)
    w = np.zeros(ids4.shape, np.float32)
    for v in mesh.data.vertices:
        for j, link in enumerate(g for g in v.groups if g.weight > 0):
            ids4[v.index, j], w[v.index, j] = ids[link.group], link.weight
    assert np.isfinite(w).all() and np.max(abs(w.sum(1)-1)) < 2e-5
    return ids4, w


def reweight(obj, arm, bones, xyz):
    # A single anatomical coordinate runs from the collar through the common
    # split, even though the two branches of the skeleton point opposite ways.
    order = [8, 7, 6, 5, 4, 3, 2] + list(range(14, 35))
    chain = [arm.data.bones[bones[k]] for k in order]
    ends = np.array([max(b.head_local.y, b.tail_local.y) for b in chain])
    starts = np.array([min(b.head_local.y, b.tail_local.y) for b in chain])
    assert np.max(abs(ends[:-1]-starts[1:])) < .01
    y, z = xyz[:, 1], xyz[:, 2]
    mask = (y > ends[0]-18) & (y < ends[-2]+6)
    # Cubic shoulders, with a broader ramp across the living flank. Keep the
    # central dorsal ridge plate-led. Preserve the isolated teeth, tongue,
    # skull and the cast mass beyond the hammer stem exactly as authored.
    dorsal = np.clip((z-25)/24, 0, 1)
    last = np.ones(len(y))
    blend = []
    for k, cut in enumerate(ends[:-1]):
        pitch = min(ends[k]-starts[k], ends[k+1]-starts[k+1])
        width = pitch*(.77-.15*dorsal)
        if k == 0:
            width = np.minimum(width, 17.)
        elif k == 6:
            width = pitch*(.84-.16*dorsal)
        elif k >= 16:
            width = pitch*(.51-.07*dorsal)
        if k == len(ends)-2:
            width = 6.
        x = np.clip(.5+.5*(y-cut)/width, 0, 1)
        s = x*x*(3-2*x)
        blend.append(last-s)
        last = s
    w = np.column_stack(blend+[last])
    w[w < .00015] = 0.
    w /= w.sum(1)[:, None]
    assert (w > 0).sum(1).max() <= 4
    # Only replace the torso. No new groups, no changes to the rest matrices.
    indices = np.flatnonzero(mask).tolist()
    for group in obj.vertex_groups:
        group.remove(indices)
    for k, bone in enumerate(chain):
        vg = obj.vertex_groups[bone.name]
        for vi in np.flatnonzero(mask & (w[:, k] > 0)):
            vg.add([int(vi)], float(w[vi, k]), "REPLACE")
    return len(indices)


def save_fbx(arm, path, mesh=None):
    activate(arm)
    if mesh:
        mesh.select_set(True)
    status = bpy.ops.export_scene.fbx(
        filepath=str(path), use_selection=True, global_scale=1., apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE", axis_forward="-Y", axis_up="Z",
        add_leaf_bones=False, armature_nodetype="NULL", mesh_smooth_type="FACE",
        object_types={"ARMATURE", "MESH"} if mesh else {"ARMATURE"},
        use_mesh_modifiers=True, use_tspace=True, path_mode="STRIP",
        bake_anim=mesh is None, bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0.)
    assert status == {"FINISHED"}


def prepare():
    bpy.ops.wm.open_mainfile(filepath=str(BASE/"Rig/BelltailSerpent_Rig_V1.blend"))
    bpy.context.preferences.filepaths.save_version = 0
    arm, obj = bpy.data.objects["Armature"], bpy.data.objects["SK_BelltailSerpent"]
    bones = list(arm.data.bones.keys())
    rest = np.asarray([np.array(b.matrix_local) for b in arm.data.bones])
    tails = np.array([list(b.tail_local) for b in arm.data.bones])
    assert len(bones) == 36 and bones[14] == "abdomen_01" and bones[34] == "tail_hammer"
    v = np.empty((len(obj.data.vertices), 3), np.float32)
    obj.data.vertices.foreach_get("co", v.ravel())
    old_ids, old_w = weights(obj, bones)
    touched = reweight(obj, arm, bones, v)
    ids, w = weights(obj, bones)
    assert np.all(w[v[:, 1] > 470].max(1) > .9999)
    m = obj.data
    tri = np.empty((len(m.loop_triangles), 3), np.int32)
    loops = np.empty_like(tri)
    m.loop_triangles.foreach_get("vertices", tri.ravel())
    m.loop_triangles.foreach_get("loops", loops.ravel())
    uv = np.empty((len(m.loops), 2), np.float32)
    m.uv_layers.active.data.foreach_get("uv", uv.ravel())
    np.savez(SAMPLES/"geometry.npz", v=v, ids=ids, w=w, bones=bones, rest=rest, tails=tails,
             old_ids=old_ids, old_w=old_w, tri=tri, uv=uv[loops])
    bpy.context.scene.render.fps = FPS
    bpy.ops.wm.save_as_mainfile(filepath=str(RIG))
    export_lods(touched)


def export_lods(touched=None):
    if touched is None:
        bpy.ops.wm.open_mainfile(filepath=str(RIG))
        touched = json.loads((OUT/"rig.json").read_text())["torso_vertices_processed"]
    arm, obj = bpy.data.objects["Armature"], bpy.data.objects["SK_BelltailSerpent"]
    bones = list(arm.data.bones.keys())
    info = {"bones": bones, "torso_vertices_processed": touched, "lods": []}
    for level, ratio in enumerate((1., .45, .18)):
        mesh = obj
        if level:
            mesh = obj.copy()
            mesh.data = obj.data.copy()
            mesh.name = f"SK_BelltailSerpent_LOD{level}"
            bpy.context.scene.collection.objects.link(mesh)
            activate(mesh)
            mod = mesh.modifiers.new("Reduce", "DECIMATE")
            mod.ratio = ratio
            mod.use_collapse_triangulate = True
            bpy.ops.object.modifier_move_to_index(modifier=mod.name, index=0)
            bpy.ops.object.modifier_apply(modifier=mod.name)
            # Some collapsed edges yield zero-area faces and duplicate face
            # indices. Remove them before writing FBX normals and tangents.
            bm = bmesh.new()
            bm.from_mesh(mesh.data)
            bmesh.ops.dissolve_degenerate(bm,dist=.001,edges=bm.edges)
            bmesh.ops.triangulate(bm,faces=[f for f in bm.faces if len(f.verts)>3])
            bm.normal_update()
            bm.to_mesh(mesh.data)
            bm.free()
            mesh.data.validate()
            mesh.data.update()
            bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
            bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
        _, ww = weights(mesh, bones)
        info["lods"].append(dict(triangles=len(mesh.data.loop_triangles),
                                 max_influences=int((ww > 0).sum(1).max()),
                                 weight_error=float(abs(ww.sum(1)-1).max())))
        save_fbx(arm, FBX/f"SK_BelltailSerpent_LOD{level}.fbx", mesh)
        if level:
            bpy.data.objects.remove(mesh, do_unlink=True)
    write_json(OUT/"rig.json", info)
    print("RIG", info["lods"])


def curve(bag, path, i, values):
    fc = bag.fcurves.new(data_path=path, index=i)
    fc.keyframe_points.add(len(values))
    coords = np.column_stack([np.arange(len(values)), values]).astype("f")
    fc.keyframe_points.foreach_set("co", coords.ravel())
    for key in fc.keyframe_points:
        key.interpolation = "LINEAR"
    fc.update()
    return fc


def bind(arm, action):
    arm.animation_data_create()
    arm.animation_data.action = action
    arm.animation_data.action_slot = action.slots[0]


def export():
    bpy.ops.wm.open_mainfile(filepath=str(RIG))
    bpy.context.preferences.filepaths.save_version = 0
    arm = bpy.data.objects["Armature"]
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start = 0
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    spec = json.loads((SAMPLES/CONTRACT).read_text(encoding="utf8"))
    for clip in spec["clips"]:
        name = clip["name"]
        raw = np.load(SAMPLES/(name+".npz"))
        q, loc = raw["q"], raw["loc"]
        action = bpy.data.actions.new(name)
        action.use_fake_user = True
        slot = action.slots.new("OBJECT", arm.name)
        strip = action.layers.new("Motion").strips.new(type="KEYFRAME")
        bag = strip.channelbags.new(slot)
        # Negative guard keys are only present during export. The FBX default
        # pose is the mesh bind pose even when exporting a single animation.
        guards = []
        for j, bone in enumerate(arm.pose.bones):
            for k in range(4):
                fc = curve(bag, bone.path_from_id("rotation_quaternion"), k, q[:, j, k])
                guards.append((fc, float(k == 0)))
            if j in (0, 1):
                for k in range(3):
                    guards.append((curve(bag, bone.path_from_id("location"), k,
                                         loc[:, k] if j else loc[:, k]*0), 0.))
        for event, frame in clip["event_frames"].items():
            action.pose_markers.new(event).frame = frame
        for fc, value in guards:
            fc.keyframe_points.insert(-1, value)
        bind(arm, action)
        sc.frame_end = len(q)-1
        sc.frame_set(-1)
        save_fbx(arm, CLIPS/(name+".fbx"))
        for fc, _ in guards:
            fc.keyframe_points.remove(fc.keyframe_points[0])
            fc.keyframe_points[0].interpolation = "LINEAR"
            fc.update()
        sc.frame_set(0)
        assert tuple(action.frame_range) == (0, len(q)-1)
    bind(arm, bpy.data.actions[PREFIX+"Idle"])
    sc.frame_end = int(arm.animation_data.action.frame_range[1])-1
    sc.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(ANIMS))
    write_json(CLIPS/CONTRACT, spec)


if __name__ == "__main__":
    for folder in (RIG.parent, CLIPS, SAMPLES):
        folder.mkdir(exist_ok=True, parents=True)
    {"prepare": prepare, "lod": export_lods, "export": export}[sys.argv[-1]]()
