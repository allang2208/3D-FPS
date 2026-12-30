"""Independent AKM/A762 distal thumb pass, matching the authored thumb_target4 calibration.
For Blender 5.1. Supply a local IndexClearanceV4 edition, plus a fresh work directory.
"""
from pathlib import Path
import argparse, bpy, ctypes, hashlib, json, math, sys, time
from mathutils import Quaternion, Matrix

ROOT_ROTATION = {"AKM": (0.987674,0.129653,0.000982,0.087694),
                 "A762": (0.97199,0.221376,0.007844,0.078522)}


def smooth(t):
    t = min(1.,max(0.,t))
    return t*t*(3.-2.*t)


def thumb(action, gun):
    targets = [Quaternion(ROOT_ROTATION[gun])]
    targets.extend(Matrix.Rotation(math.radians(d),4,"Z").to_quaternion() for d in (4.,3.))
    tracks = {(c.data_path, c.array_index):c for layer in action.layers for strip in layer.strips
              for bag in strip.channelbags for c in bag.fcurves}
    for segment, aim in enumerate(targets,1):
        name = f'pose.bones["thumb_0{segment}_l"].rotation_quaternion'
        curves = [tracks[name,i] for i in range(4)]
        previous = None
        for i, key in enumerate(curves[0].keyframe_points):
            frame = float(key.co.x)
            q = Quaternion([c.keyframe_points[i].co.y for c in curves])
            w = smooth((frame-20)/24)*(1.-smooth((frame-237)/13))
            if w>0:
                q = q.slerp(aim,w)
            if previous is not None and previous.dot(q)<0:
                q.negate()
            previous = q.copy()
            for j,curve in enumerate(curves):
                point = curve.keyframe_points[i]
                point.co.y = q[j]
                point.interpolation = "LINEAR"
        for curve in curves:
            curve.update()
    keys = curves[0].keyframe_points
    return float(keys[1].co.x - keys[0].co.x)


def build(args):
    root = args.index.resolve().parents[2]
    out = args.out.resolve()
    if out.is_relative_to(root):
        raise ValueError("use an isolated working directory")
    plan = json.loads(args.index.read_bytes())
    rows = {p:s for p,s in plan["sources"].items() if p.startswith("RifleMagazineGrip20260922/IndexClearanceV4/")}
    if len(rows)!=30:
        raise ValueError("requires all 30 IndexClearanceV4 master scenes")
    out.mkdir(parents=True, exist_ok=False)
    with (out/"built.jsonl").open("x",encoding="utf-8") as log:
        for rel, spec in rows.items():
            path = root/rel
            with path.open("rb") as stream:
                h = hashlib.file_digest(stream,"sha256").hexdigest()
            if path.resolve()!=path or h!=spec["sha256"]:
                raise ValueError(rel)
            bpy.ops.wm.open_mainfile(filepath=str(path),load_ui=False,use_scripts=False)
            sc = bpy.context.scene
            rig = bpy.data.objects["SK_M4_Infima"]
            act = rig.animation_data.action
            rig.animation_data.action_slot = act.slots[0]
            sc.frame_set(148)
            bpy.context.view_layer.update()
            step = thumb(act,spec["variant"].split("/")[0])
            sc.frame_set(148)
            bpy.context.view_layer.update()
            bpy.ops.object.select_all(action="DESELECT")
            rig.hide_set(False)
            rig.select_set(True)
            bpy.context.view_layer.objects.active = rig
            dst = (out/"v4"/Path(*Path(rel).parts[2:])).with_suffix(".fbx")
            dst.parent.mkdir(parents=True,exist_ok=True)
            if not dst.resolve().is_relative_to(out) or dst.exists():
                raise ValueError(str(dst))
            ok = bpy.ops.export_scene.fbx(filepath=str(dst),use_selection=True,object_types={"ARMATURE"},
                axis_forward="-Y",axis_up="Z",add_leaf_bones=False,bake_anim=True,
                bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,
                bake_anim_force_startend_keying=True,bake_anim_step=step,bake_anim_simplify_factor=0)
            if "FINISHED" not in ok:
                raise RuntimeError(rel)
            if args.editable:
                bpy.ops.wm.save_as_mainfile(filepath=str(dst.with_suffix(".blend")),compress=True,copy=True,relative_remap=True)
            log.write(json.dumps(dict(source=rel,clip=spec["variant"],step=step,fbx=dst.relative_to(out).as_posix()))+"\n")
            log.flush()
            time.sleep(.1)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--index",type=Path,required=True)
    cli.add_argument("--out",type=Path,required=True)
    cli.add_argument("--editable",action="store_true")
    if sys.platform == "win32":
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1),0x40)
    build(cli.parse_args(sys.argv[sys.argv.index("--")+1:]))
