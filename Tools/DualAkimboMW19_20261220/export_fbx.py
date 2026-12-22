"""Export clean V9 open-hand dual skeletal meshes + all 272 MW19 Akimbo FBX animations for all 4 pistols in Blender 5.1."""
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

# Load TRUE clean symmetric V9 open-hand bare-arm geometry (NJ.raw — NOT NJ.bind!)
NJ_MESH_SRC = dict(np.load(PROJECT / "Work/Nightjar_Game_20261217/Mesh.npz"))
NJ_RIG_SRC = np.load(PROJECT / "Work/Nightjar_Game_20261217/rig.npz")
NJ_ARM_NAMES = NJ_RIG_SRC["names"].tolist()
DE_MESH_SRC = dict(np.load(PROJECT / "Work/DesertEagle_Game_20261217/Mesh.npz"))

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


def build_clean_v9_arm_object(rig, side, mat_names):
    """Create a 100% clean symmetric V9 open-hand single-side arm mesh using TRUE NJ.raw vertices."""
    n_arm = int(NJ_MESH_SRC["arm_count"])
    mask = NJ_MESH_SRC["right"] == (side == "r")
    pick = np.flatnonzero(mask)
    lut = np.full(n_arm, -1, dtype=int)
    lut[pick] = np.arange(len(pick))
    faces = NJ_MESH_SRC["faces"]
    keep = np.max(faces, axis=1) < n_arm
    keep[keep] = mask[faces[keep]].all(axis=1)
    tris = lut[faces[keep]]

    geo = bpy.data.meshes.new(f"V9_Clean_{side}")
    ob = bpy.data.objects.new(f"Arms_V9_Clean_{side}", geo)
    bpy.context.scene.collection.objects.link(ob)
    geo.from_pydata((NJ_MESH_SRC["raw"][pick] * 0.01).tolist(), [], tris.tolist())
    geo.update()

    uv0 = geo.uv_layers.new(name="UV0")
    uv0.data.foreach_set("uv", np.ascontiguousarray(NJ_MESH_SRC["uv"].reshape(-1, 3, 2)[keep], dtype="f4").ravel())
    for mname in mat_names:
        geo.materials.append(bpy.data.materials.get(mname) or bpy.data.materials.new(mname))
    geo.polygons.foreach_set("material_index", np.ascontiguousarray(NJ_MESH_SRC["material"][keep], dtype="i4"))
    geo.polygons.foreach_set("use_smooth", np.ones(len(tris), dtype=bool))
    geo.set_sharp_from_angle(angle=0.74)

    rig_bones = set(rig.data.bones.keys())
    for j, bname in enumerate(NJ_ARM_NAMES):
        if bname not in rig_bones:
            continue
        w = NJ_MESH_SRC["weight"][pick, j]
        ids = np.where(w > 1e-5)[0]
        if not len(ids):
            continue
        vg = ob.vertex_groups.new(name=bname)
        if np.all(w[ids] > 0.99999):
            vg.add(ids.tolist(), 1.0, "REPLACE")
        else:
            for k in ids:
                vg.add([int(k)], float(w[k]), "REPLACE")
    ob.parent = rig
    mod = ob.modifiers.new("Manny", "ARMATURE")
    mod.object = rig
    return ob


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


def make_combined_mesh(rig, side, src_mesh, names, is_de):
    """Build combined gun + TRUE clean NJ.raw open-hand arm mesh for M1911 or DesertEagle."""
    co = src_mesh["co"].copy()
    w = src_mesh["weight"]
    f = src_mesh["faces"]
    uv = src_mesh["uv"].reshape(-1, 3, 2)
    mat_idx = src_mesh["material"]
    arm_count = int(src_mesh["arm_count"])
    # CRITICAL: use TRUE clean open-hand raw vertices (NOT w.bind!)
    co[:arm_count] = src_mesh["raw"]
    choose = np.ones(len(co), dtype=bool)
    choose[:arm_count] = src_mesh["right"] == (side == "r")
    # Strip reserve magazine material slot (6 for DE50, 7 for M1911)
    keep = choose[f].all(axis=1) & (mat_idx != (6 if is_de else 7))
    f = f[keep]
    uv = uv[keep]
    mat_idx = mat_idx[keep]
    sel = np.unique(f)
    lut = np.zeros(len(co), dtype=int)
    lut[sel] = np.arange(len(sel))
    f = lut[f]
    co = co[sel]
    w = w[sel]

    geo = bpy.data.meshes.new("DE50X" if is_de else "Nightjar")
    skin = bpy.data.objects.new("DE50X" if is_de else "Nightjar", geo)
    bpy.context.collection.objects.link(skin)
    geo.from_pydata((co * 0.01).tolist(), [], f.tolist())
    geo.update()
    uv0 = geo.uv_layers.new(name="UV0")
    uv0.data.foreach_set("uv", np.ascontiguousarray(uv, dtype="f4").ravel())
    for slot_name in src_mesh["slots"].tolist()[: int(mat_idx.max() + 1)]:
        geo.materials.append(bpy.data.materials.new(slot_name))
    geo.polygons.foreach_set("material_index", np.ascontiguousarray(mat_idx, dtype="i4"))
    geo.polygons.foreach_set("use_smooth", np.ones(len(f), dtype=bool))
    geo.set_sharp_from_angle(angle=0.74)
    for i, bname in enumerate(names):
        ids = np.where(w[:, i] > 1e-5)[0]
        if not len(ids):
            continue
        vg = skin.vertex_groups.new(name=bname)
        if np.all(w[ids, i] > 0.99999):
            vg.add(ids.tolist(), 1.0, "REPLACE")
        else:
            for k in ids:
                vg.add([int(k)], float(w[k, i]), "REPLACE")
    skin.parent = rig
    mod = skin.modifiers.new("Manny", "ARMATURE")
    mod.object = rig
    return skin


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
    bag = a.layers.new("MW19Akimbo").strips.new(type="KEYFRAME").channelbag(slot, ensure=True)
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
            for axis in range(3):
                fc = bag.fcurves.new(pb.path_from_id("scale"), index=axis)
                pts = fc.keyframe_points
                pts.add(count)
                pts.foreach_set("co", np.array([t, clip["scales"][:, i]], dtype="f4").T.copy().ravel())
                for pt in pts:
                    pt.interpolation = "CONSTANT"
                fc.update()
    sc.frame_set(0)
    return a, dict(fps=fps, frames=count)


def export_pistol_side(tag, side):
    stem = {"M1911": "Dual_N9", "DesertEagle": "Dual_DE50", "PitViper2011": "Dual_PitViper2011", "G18": "Dual_G18"}[tag]
    mesh_name = f"SK_{stem}_{side}"
    out_dir = EXPORT / tag / side
    anim_dir = out_dir / "Animations"
    anim_dir.mkdir(parents=True, exist_ok=True)

    rig_npz = np.load(CLIPS / tag / "rig.npz")
    names = rig_npz["names"].tolist()

    if tag in ("M1911", "DesertEagle"):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rig, names = create_rig_from_npz(mesh_name, rig_npz)
        skin = make_combined_mesh(rig, side, DE_MESH_SRC if tag == "DesertEagle" else NJ_MESH_SRC, names, tag == "DesertEagle")
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
        skin.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.export_scene.fbx(filepath=str(out_dir / f"{mesh_name}.fbx"), object_types={"ARMATURE", "MESH"}, bake_anim=False, **FBX_BASE_ARGS)
        skin.select_set(False)
    elif tag == "PitViper2011":
        master = PROJECT / f"Work/ViperSlideRear_20261218/Export/Rigs/{side}/Viper_Rear_{side}.blend"
        bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False)
        rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        rig.name = mesh_name
        rig.animation_data_clear()
        rig.data.pose_position = "POSE"
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = "QUATERNION"
        gun_objs = []
        for o in list(bpy.context.scene.objects):
            if o.type != "MESH":
                continue
            if "slot" in o:
                gun_objs.append(o)
            else:
                bpy.data.objects.remove(o, do_unlink=True)
        arm_ob = build_clean_v9_arm_object(
            rig, side, ["M_PitViper2011_Manny_Skin_UpperArm", "M_PitViper2011_Manny_Skin_Forearm", "M_PitViper2011_Manny_Skin_Hand"]
        )
        bpy.ops.object.select_all(action="DESELECT")
        for g in gun_objs:
            g.hide_set(False)
            g.select_set(True)
        bpy.context.view_layer.objects.active = gun_objs[0]
        bpy.ops.object.join()
        body = bpy.context.view_layer.objects.active
        body.name = "ZZ_PV2_Mechanics"
        bpy.ops.object.select_all(action="DESELECT")
        for o in (rig, arm_ob, body):
            o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.context.view_layer.update()
        bpy.ops.export_scene.fbx(filepath=str(out_dir / f"{mesh_name}.fbx"), object_types={"ARMATURE", "MESH"}, bake_anim=False, use_tspace=False, **FBX_BASE_ARGS)
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)
    elif tag == "G18":
        master = PROJECT / f"Work/G18X13_Hands_R2_20261218/G18_V9_R2_{side}.blend"
        bpy.ops.wm.open_mainfile(filepath=str(master), load_ui=False)
        rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        rig.name = mesh_name
        rig.animation_data_clear()
        rig.data.pose_position = "POSE"
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = "QUATERNION"
        # Replace G18_V9 (which had NJ.bind closed-grip offset) with clean NJ.raw V9 open-hand mesh
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH" and o.name == "G18_V9":
                bpy.data.objects.remove(o, do_unlink=True)
        arm_ob = build_clean_v9_arm_object(
            rig, side, ["M_G18_V9_Manny_UpperArm", "M_G18_V9_Manny_Forearm", "M_G18_V9_Manny_Hand"]
        )
        arm_ob.name = "G18_V9"
        bpy.ops.object.select_all(action="DESELECT")
        for o in bpy.context.scene.objects:
            if o.type in ("ARMATURE", "MESH"):
                o.hide_set(False)
                o.select_set(True)
        bpy.context.view_layer.objects.active = rig
        bpy.context.view_layer.update()
        bpy.ops.export_scene.fbx(filepath=str(out_dir / f"{mesh_name}.fbx"), object_types={"ARMATURE", "MESH"}, bake_anim=False, **FBX_BASE_ARGS)
        bpy.ops.object.select_all(action="DESELECT")
        rig.select_set(True)

    # Export animation FBXs for this pistol & side (supports optional --roles incremental filter preserving Motion.json!)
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
        bpy.ops.export_scene.fbx(
            filepath=str(anim_dir / f"{key}.fbx"),
            object_types={"ARMATURE"},
            bake_anim=True,
            bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,
            bake_anim_step=1.0,
            bake_anim_simplify_factor=0.0,
            **FBX_BASE_ARGS,
        )
        bpy.data.actions.remove(act)
    motion_path.write_text(json.dumps(dict(mesh=mesh_name, animations=dict(sorted(clips_meta.items()))), separators=(",", ":")), encoding="utf8")
    print(f"EXPORTED {tag}/{side}: mesh={mesh_name}.fbx + {len(clip_files)} exported ({len(clips_meta)} total in Motion.json)", flush=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    only = []
    for a in args:
        if a == "--roles":
            break
        if not a.startswith("-"):
            only.append(a)
    targets = only if only else ["M1911", "PitViper2011", "DesertEagle", "G18"]
    for tag in targets:
        for side in ("r", "l"):
            export_pistol_side(tag, side)


if __name__ == "__main__":
    main()
