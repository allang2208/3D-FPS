"""Export all 152 verified 60 Hz MW19 Dual Revolver FBX animations (DW715 + RSh-12) in Blender 5.1."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
WORK = PROJECT / "Work" / HERE.name
CLIPS = WORK / "Clips"
EXPORT = WORK / "Export"
EXPORT.mkdir(parents=True, exist_ok=True)

bpy.context.preferences.filepaths.save_version = 0

FBX_BASE_ARGS = dict(
    axis_forward="-Y",
    axis_up="Z",
    add_leaf_bones=False,
    use_selection=True,
    mesh_smooth_type="FACE",
    use_mesh_modifiers=False,
    path_mode="STRIP",
    embed_textures=False,
)


def create_rig_from_npz(label, rig_npz):
    names = rig_npz["names"].tolist()
    parents = rig_npz["parents"].tolist()
    rest = rig_npz["rest"]
    data = bpy.data.armatures.new(label)
    rig = bpy.data.objects.new(label, data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    cache = {}
    for n, rmat in zip(names, rest):
        b = data.edit_bones.new(n)
        m = rmat.copy()
        m[:3, 3] *= 0.01
        b.head = (0.0, 0.0, 0.0)
        b.tail = (0.0, 0.02, 0.0)
        b.matrix = Matrix(m)
        b.length = 0.022
        cache[n] = b
    for n, p in zip(names, parents):
        if p:
            cache[n].parent = cache[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return rig, names


def build_action_on_rig(label, rig, names, clip):
    vals = clip["channels"]
    fps = int(clip["fps"])
    count = len(vals)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.render.fps_base = 1.0
    sc.frame_start = 0
    sc.frame_end = count - 1
    a = bpy.data.actions.new(label)
    ad = rig.animation_data_create()
    slot = a.slots.new(id_type="OBJECT", name=rig.name)
    ad.action = a
    ad.action_slot = slot
    bag = a.layers.new("MW19Revolver").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
    t = np.arange(count)
    for i, bn in enumerate(names):
        if bn not in rig.pose.bones:
            continue
        pb = rig.pose.bones[bn]
        pb.rotation_mode = "QUATERNION"
        for j, y in enumerate(vals[:, i].T):
            xx = t if np.ptp(y) > 1e-7 else np.array([0, count - 1])
            fc = bag.fcurves.new(pb.path_from_id("location" if j < 3 else "rotation_quaternion"), index=j if j < 3 else j - 3)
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
                fc = bag.fcurves.new(pb.path_from_id("scale"), index=axis)
                pts = fc.keyframe_points
                pts.add(len(xx))
                pts.foreach_set("co", np.array([xx, s_arr[xx]], dtype="f4").T.copy().ravel())
                for pt in pts:
                    pt.interpolation = "CONSTANT"
                fc.update()
    sc.frame_set(0)
    return a, dict(fps=fps, frames=count)


def export_revolver_side(tag, side):
    stem = {"DW715": "Dual_DW715", "RSH12": "Dual_RSH12"}[tag]
    out_dir = EXPORT / tag / side
    anim_dir = out_dir / "Animations"
    anim_dir.mkdir(parents=True, exist_ok=True)

    rig_npz = np.load(CLIPS / tag / "rig.npz")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, names = create_rig_from_npz("SK_DW715_Manny", rig_npz)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig

    only_roles = None
    if "--" in sys.argv:
        args = sys.argv[sys.argv.index("--") + 1 :]
        if "--roles" in args:
            ri = args.index("--roles")
            only_roles = set(args[ri + 1 :])

    motion_path = out_dir / "Motion.json"
    clips_meta = json.loads(motion_path.read_text(encoding="utf8"))["animations"] if (only_roles and motion_path.exists()) else {}
    clip_files = sorted((CLIPS / tag / side).glob("*.npz"))
    if only_roles:
        clip_files = [fn for fn in clip_files if fn.stem in only_roles]

    for fn in clip_files:
        role = fn.stem
        key = f"A_{stem}_{side}_{role}"
        clip = dict(np.load(fn))
        act, meta = build_action_on_rig(key, rig, names, clip)
        clips_meta[key] = meta
        res = bpy.ops.export_scene.fbx(
            filepath=str(anim_dir / f"{key}.fbx"),
            object_types={"ARMATURE"},
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            **FBX_BASE_ARGS,
        )
        if "FINISHED" not in res:
            raise RuntimeError(f"FBX export failed: {key}")
        bpy.data.actions.remove(act)

    motion_path.write_text(
        json.dumps(dict(skeleton="/Game/Weapons/DanWesson715/Integrated20260913/SK_DW715_Manny_Skeleton", animations=dict(sorted(clips_meta.items()))), separators=(",", ":")),
        encoding="utf8",
    )
    print(f"EXPORTED {tag}/{side}: {len(clip_files)} clips ({len(clips_meta)} total in Motion.json)", flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    only = []
    for a in args:
        if a == "--roles":
            break
        if not a.startswith("-"):
            only.append(a)
    targets = only if only else ["DW715", "RSH12"]
    for tag in targets:
        for side in ("r", "l"):
            export_revolver_side(tag, side)


if __name__ == "__main__":
    main()
