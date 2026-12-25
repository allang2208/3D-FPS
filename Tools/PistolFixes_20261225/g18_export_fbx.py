"""Export all 182 fixed Single & Left G18 animation FBXs (and updated master blends) in Blender 5.1."""
import sys, json, bpy
import numpy as np
from pathlib import Path
from mathutils import Matrix

TOOL = Path(__file__).resolve().parent
PROJECT = TOOL.parents[1]
WORK = PROJECT / "Work/PistolFixes_20261225/G18"
EXPORT = WORK / "Export"
PRIOR = PROJECT / "Work/G18X13_20261218"
MASTER_R2 = PROJECT / "Work/G18X13_Hands_R2_20261218"
NAMES = np.load(PRIOR / "rig.npz")["names"].tolist()

bpy.context.preferences.filepaths.save_version = 0

FBX_ARGS = dict(
    axis_forward="-Y",
    axis_up="Z",
    add_leaf_bones=False,
    use_selection=True,
    mesh_smooth_type="FACE",
    use_mesh_modifiers=False,
    path_mode="STRIP",
    embed_textures=False,
)

def make_clip(label, rig, clip):
    vals = clip["channels"]
    fps = int(clip["fps"])
    count = len(vals)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.render.fps_base = 1.0
    sc.frame_start = 0
    sc.frame_end = count - 1
    a = bpy.data.actions.new(label)
    a.use_fake_user = True
    ad = rig.animation_data_create()
    slot = a.slots.new(id_type="OBJECT", name=rig.name)
    ad.action = a
    ad.action_slot = slot
    bag = a.layers.new("X13").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    t = np.arange(count)
    for i, n in enumerate(NAMES):
        bone = rig.pose.bones[n]
        bone.rotation_mode = "QUATERNION"
        for j, y in enumerate(vals[:, i].T):
            xx = t if np.ptp(y) > 1e-7 else np.array([0, count - 1])
            fc = bag.fcurves.new(bone.path_from_id("location" if j < 3 else "rotation_quaternion"), index=j if j < 3 else j - 3)
            pts = fc.keyframe_points
            pts.add(len(xx))
            pts.foreach_set("co", np.array([xx, y[xx]], dtype="f4").T.copy().ravel())
            for pt in pts:
                pt.interpolation = "LINEAR"
            fc.update()
        if "scales" in clip and clip["scales"][:, i].min() < 0.999:
            s_arr = clip["scales"][:, i]
            xx = t if np.ptp(s_arr) > 1e-6 else np.array([0, count - 1])
            for axis in range(3):
                fc = bag.fcurves.new(bone.path_from_id("scale"), index=axis)
                pts = fc.keyframe_points
                pts.add(len(xx))
                pts.foreach_set("co", np.array([xx, s_arr[xx]], dtype="f4").T.copy().ravel())
                for pt in pts:
                    pt.interpolation = "CONSTANT"
                fc.update()
    sc.frame_set(0)
    return a, dict(fps=fps, frames=count)

def export_side(side):
    fn = MASTER_R2 / f"G18_V9_R2_{side}.blend"
    bpy.ops.wm.open_mainfile(filepath=str(fn), load_ui=False)
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    rig.animation_data_clear()
    for a in list(bpy.data.actions):
        bpy.data.actions.remove(a)
    for pb in rig.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
        pb.rotation_mode = "QUATERNION"

    folder = EXPORT / side
    anim_dir = folder / "Animations"
    anim_dir.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

    clips = {}
    for path in sorted((WORK / side).glob("*.npz")):
        role = path.stem
        key = f"A_G18_{role}"
        clip = dict(np.load(path))
        act, meta = make_clip(key, rig, clip)
        clips[key] = meta
        bpy.ops.export_scene.fbx(
            filepath=str(anim_dir / f"{key}.fbx"),
            object_types={"ARMATURE"},
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            **FBX_ARGS,
        )
    # Set active action to A_G18_idle and save clean updated master blend
    idle_act = bpy.data.actions["A_G18_idle"]
    rig.animation_data.action = idle_act
    rig.animation_data.action_slot = idle_act.slots[0]
    bpy.context.scene.render.fps = 60
    bpy.context.scene.frame_start = 0
    bpy.context.scene.frame_end = int(idle_act.frame_range[1])
    bpy.context.scene.frame_set(0)
    rig["revision"] = "G18 V9 Hands R3 / Flush Grip & Idle Lock 20261225"
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / f"G18_Game_R3_{side}.blend"), compress=True)
    (folder / "Motion.json").write_text(json.dumps(dict(mesh=rig.name, animations=clips), separators=(",", ":")), encoding="utf8")
    print(f"G18_EXPORTED {side}: {len(clips)} animations + master blend", flush=True)

for side in ("Single", "Left"):
    export_side(side)
