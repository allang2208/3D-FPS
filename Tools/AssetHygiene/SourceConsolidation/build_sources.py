"""Blender 5.1 offline source build. No editor or asset publication.
Use --index .../edition.json --out an-empty-directory [--only <relative .blend>].
"""
import argparse, ctypes, hashlib, json, os, sys, time, zlib
from pathlib import Path
import bpy


def require(value, context):
    if not value:
        raise ValueError(context)


def load(path):
    return json.loads(path.read_bytes())


def checksum(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(scene, root, plan, out, decoded):
    path = root/scene
    spec = plan["sources"][scene]
    require(path.resolve() == path and path.is_relative_to(root), path)
    info = json.loads(zlib.decompress((root/spec["recipe"]).read_bytes()))
    require(info["scene"] == scene and checksum(path) == info["editable"], "source revision "+scene)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    data = bpy.data
    libraries = []
    for lib in data.libraries:
        location = Path(bpy.path.abspath(lib.filepath)).resolve()
        require(not lib.is_missing and location.is_relative_to(root), "external library "+str(location))
        libraries.append(location.relative_to(root).as_posix())
    for name, rel, oldname, size in info["images"]:
        image = data.images.get(name)
        require(image is not None and image.source == "FILE" and not image.packed_file, name)
        actual = Path(bpy.path.abspath(image.filepath, library=image.library)).resolve()
        require(actual == root/rel and actual.stat().st_size == size and actual.is_relative_to(root), str(actual))
        if rel not in decoded:
            require(checksum(actual) == actual.stem and min(image.size) > 0, rel)
            decoded.add(rel)
    missing = []
    for image in data.images:
        if image.source != "FILE" or image.packed_file or not image.filepath:
            continue
        p = Path(bpy.path.abspath(image.filepath, library=image.library))
        if not p.resolve().is_file() or not p.resolve().is_relative_to(root):
            missing.append([image.name, image.filepath, image.library.name if image.library else None])
    actions = {a.name for a in data.actions}
    require(set(info["actions"]).issubset(actions), (scene, set(info["actions"])-actions))
    report = dict(scene=scene, sha256=info["editable"], libraries=libraries, images=len(info["images"]),
                  objects=len(data.objects), meshes=len(data.meshes), actions=len(actions),
                  external=missing, bones=sum(len(a.bones) for a in data.armatures))
    if "family" in spec:
        require(set(spec["family"]).issubset(actions), scene)
        report["family"] = spec["family"]
    if ("garment" in spec or "native_cloth" in spec) and not args.open_only:
        native = spec.get("native_cloth") == "deform_face"
        if native:
            # Export only the fitted body mesh and its skeleton. Simulation
            # proxies and bake-only collections remain editable in the scene.
            meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"
                      and not o.hide_render and not o.hide_get() and o.find_armature()
                      and not o.name.endswith("_SimulationProxy") and not o.name.startswith("HIGH_")]
            require(len(meshes)==1, (scene, [o.name for o in meshes]))
            game = meshes[0]
            arm = game.find_armature()
        else:
            game = data.objects["GAME_"+spec["garment"]]
            arm = game.parent
        require(game.type=="MESH" and arm and arm.type=="ARMATURE",scene)
        bpy.ops.object.select_all(action="DESELECT")
        game.select_set(True)
        arm.select_set(True)
        bpy.context.view_layer.objects.active = game
        dest = (out/"FBX"/scene).with_suffix(".fbx")
        dest.parent.mkdir(exist_ok=True,parents=True)
        require(not dest.exists(), str(dest))
        options = dict(object_types={"MESH","ARMATURE"},use_armature_deform_only=True,
                       mesh_smooth_type="FACE") if native else {}
        result = bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,add_leaf_bones=False,
            bake_anim=False,axis_forward="-Y",axis_up="Z",**options)
        require("FINISHED" in result and dest.stat().st_size > 0,scene)
        report.update(fbx=checksum(dest),vertices=len(game.data.vertices),polygons=len(game.data.polygons))
    if "step" in spec and not args.open_only:
        sc = bpy.context.scene
        rig = data.objects[spec.get("rig","SK_M4_Infima")]
        action = rig.animation_data.action
        report.update(action=action.name, frames=[sc.frame_start, sc.frame_end], fps=sc.render.fps)
        require(action and action.layers and sc.frame_end > sc.frame_start, scene)
        if "clip" in spec:
            require(action.name == spec["clip"], (scene,action.name))
        if rig.name == "PKM_Manny_Rig":
            # The R34 authoring bake exports at frame zero, then parks the file
            # at the rear stop. Seed Euler continuity at the authoring frame.
            for obj in sc.objects:
                if obj.type == "MESH":
                    obj.hide_viewport = True
            sc.frame_set(0)
            bpy.context.view_layer.update()
        bpy.ops.object.select_all(action="DESELECT")
        rig.hide_set(False)
        rig.select_set(True)
        bpy.context.view_layer.objects.active = rig
        dest = (out/"FBX"/scene).with_suffix(".fbx")
        dest.parent.mkdir(exist_ok=True,parents=True)
        require(not dest.exists(), str(dest))
        result = bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={"ARMATURE"},
            axis_forward="-Y",axis_up="Z",add_leaf_bones=False,bake_anim=True,bake_anim_use_all_actions=False,
            bake_anim_use_nla_strips=False,bake_anim_force_startend_keying=True,
            bake_anim_step=spec["step"],bake_anim_simplify_factor=0)
        require("FINISHED" in result and dest.stat().st_size > 0, scene)
        report["fbx"] = checksum(dest)
    return report


def assemble(root, plan, out):
    for scene, spec in plan["sources"].items():
        if "family" not in spec:
            continue
        folder = (root/scene).parent
        names = spec["family"]
        idle = next(k for k in names if k.endswith("_idle"))
        bpy.ops.wm.open_mainfile(filepath=str(folder/(idle+".blend")), load_ui=False, use_scripts=False)
        rig = bpy.data.objects["SK_M4_Infima"]
        for name in names:
            if name != idle:
                with bpy.data.libraries.load(str(folder/(name+".blend")), link=False) as (src,dst):
                    require(name in src.actions, name)
                    dst.actions = [name]
                dst.actions[0].use_fake_user = True
            act = bpy.data.actions[name]
            require(len(act.slots)>0 and len(act.layers)>0, name)
            rig.animation_data.action = act
            rig.animation_data.action_slot = act.slots[0]
            bpy.context.scene.frame_set(0)
        rig.animation_data.action = bpy.data.actions[idle]
        rig.animation_data.action_slot = bpy.data.actions[idle].slots[0]
        rig["grip_animation_family"] = idle[:-4]
        rig["source_sample_rate"] = spec["fps"]
        bpy.context.scene.frame_end = spec["end"]
        for mat in bpy.data.materials:
            if mat.name.startswith("AKM_AdapterSteel"):
                mat.use_nodes = True
                nodes = mat.node_tree.nodes
                n = next((t for t in nodes if t.type=="BSDF_PRINCIPLED"),None)
                if n is None:
                    n = nodes.new("ShaderNodeBsdfPrincipled")
                    output = next((x for x in nodes if x.type=="OUTPUT_MATERIAL"),None) or nodes.new("ShaderNodeOutputMaterial")
                    mat.node_tree.links.new(n.outputs["BSDF"], output.inputs["Surface"])
                n.inputs["Base Color"].default_value = (.032,.04,.046,1)
                n.inputs["Metallic"].default_value = .85
                n.inputs["Roughness"].default_value = .32
        target = out/"Families"/scene
        require(not target.exists(), target)
        target.parent.mkdir(parents=True,exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(target), compress=True, copy=True, relative_remap=True)
        with bpy.data.libraries.load(str(target), link=False) as (src,dst):
            require(set(names).issubset(src.actions), target)
        print("ASSEMBLED", scene, len(names), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--index",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    parser.add_argument("--only")
    parser.add_argument("--open-only",action="store_true")
    parser.add_argument("--families",action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:])
    if os.name == "nt":
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x40)
    bpy.context.preferences.filepaths.save_version = 0
    index = args.index.resolve(strict=True)
    sources = index.parents[2]
    out = args.out.resolve()
    require(not out.is_relative_to(sources), "work outside SourceAssets")
    out.mkdir(exist_ok=False,parents=True)
    plan = load(index)
    decoded = set()
    if args.only:
        require(args.only in plan["sources"], args.only)
    with (out/"opened.jsonl").open("x",encoding="utf-8") as f:
        for name in plan["sources"]:
            if args.only and name != args.only:
                continue
            report = inspect(name, sources, plan, out, decoded)
            f.write(json.dumps(report,ensure_ascii=False)+"\n")
            f.flush()
            print("VALIDATED",name,flush=True)
            time.sleep(.06)
    if args.families:
        assemble(sources, plan, out)
    print("COMPLETE", index, len(decoded), flush=True)
