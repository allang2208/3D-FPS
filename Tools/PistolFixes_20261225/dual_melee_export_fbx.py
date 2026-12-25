"""Export all 120 rebuilt 79f @ 60Hz (1.3000s) Dual Pistol QuickCombat FBX animations in Blender 5.1."""
import json
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix

PROJECT = Path(__file__).resolve().parents[2]
WORK = PROJECT / "Work/PistolFixes_20261225/DualMelee"
CLIPS = WORK / "Clips"
EXPORT = WORK / "Export"
EXPORT.mkdir(parents=True, exist_ok=True)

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

def build_action(label, rig, names, clip):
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
    bag = a.layers.new("MW19Melee").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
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

def export_family(family, stems):
    total = 0
    for tag, stem in stems.items():
        rig_npz = np.load(CLIPS / family / tag / "rig.npz")
        for side in ("r", "l"):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            rig_label = f"SK_{stem}_{side}" if family == "DualAkimbo" else "SK_DW715_Manny"
            rig, names = create_rig_from_npz(rig_label, rig_npz)
            bpy.ops.object.select_all(action="DESELECT")
            rig.select_set(True)
            bpy.context.view_layer.objects.active = rig

            out_dir = EXPORT / family / tag / side
            anim_dir = out_dir / "Animations"
            anim_dir.mkdir(parents=True, exist_ok=True)
            clips_meta = {}
            for fn in sorted((CLIPS / family / tag / side).glob("quickcombat*.npz")):
                role = fn.stem
                key = f"A_{stem}_{side}_{role}"
                clip = dict(np.load(fn))
                act, meta = build_action(key, rig, names, clip)
                clips_meta[key] = meta
                res = bpy.ops.export_scene.fbx(
                    filepath=str(anim_dir / f"{key}.fbx"),
                    object_types={"ARMATURE"},
                    bake_anim=True,
                    bake_anim_use_all_actions=False,
                    bake_anim_use_nla_strips=False,
                    bake_anim_step=1.0,
                    bake_anim_simplify_factor=0.0,
                    **FBX_ARGS,
                )
                if "FINISHED" not in res:
                    raise RuntimeError(f"FBX export failed: {key}")
                bpy.data.actions.remove(act)
                total += 1
            (out_dir / "Motion.json").write_text(json.dumps(dict(animations=clips_meta), separators=(",", ":")), encoding="utf8")
            print(f"EXPORTED {family}/{tag}/{side}: {len(clips_meta)} quickcombat FBXs", flush=True)
    return total

def main():
    n1 = export_family("DualAkimbo", {
        "M1911": "Dual_N9",
        "PitViper2011": "Dual_PitViper2011",
        "DesertEagle": "Dual_DE50",
        "G18": "Dual_G18",
    })
    n2 = export_family("DualRevolvers", {
        "DW715": "Dual_DW715",
        "RSH12": "Dual_RSH12",
    })
    print(f"DUAL_MELEE_FBX_DONE total={n1+n2} ({n1} Semi + {n2} Revolver)")

if __name__ == "__main__":
    main()
