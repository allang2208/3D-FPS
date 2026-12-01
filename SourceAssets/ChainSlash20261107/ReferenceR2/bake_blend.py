"""Blender: bake the solved R2 native keys onto the accepted V7 bare-arm rig and export Blend + FBX.

Run:  blender -b --python bake_blend.py   (no UI, editable source only; UE uses <grip>.json via save_r2.py)
"""
from pathlib import Path
import json
import runpy
import bpy
from mathutils import Matrix

HERE = Path(__file__).resolve().parent
SA = HERE.parents[1]
helpers = runpy.run_path(str(SA/'HighlandBroadbladeSweep20261104/VideoFitV3/author_v3.py'))
A = helpers['A']


def bake(grip):
    data = json.loads((HERE/f'{grip}.json').read_text())
    bpy.ops.wm.open_mainfile(filepath=str(A.SOURCE))
    bpy.context.preferences.filepaths.save_version = 0
    rig = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    name = f'ChainSlash_R2_{grip}'
    old = bpy.data.actions.get(name)
    if old:
        old.name = 'RETAINED_PRE_R2_'+name
    rig.animation_data_clear(); rig.animation_data_create()
    act = bpy.data.actions.new(name); rig.animation_data.action = act
    rest = {b.name: b.matrix_local.copy() for b in rig.data.bones}
    local_rest = A.localize(rest)
    ref = {n: A.canonical(A.native(k)) for n, k in A.DATA['reference'].items()}
    correction = {n: ref[n].inverted()@rest[n] for n in rest}
    previous = {}
    for i, rows in enumerate(data['frames']):
        pose = A.pose_from_rows(rows)
        world = {n: pose[n]@correction[n] for n in rest}
        for bone in rig.pose.bones:
            parent = world[bone.parent.name] if bone.parent else Matrix.Identity(4)
            bone.rotation_mode = 'QUATERNION'
            bone.matrix_basis = local_rest[bone.name].inverted()@parent.inverted()@world[bone.name]
            q = bone.rotation_quaternion.copy()
            if bone.name in previous and previous[bone.name].dot(q) < 0:
                q.negate()
            previous[bone.name] = q.copy(); bone.rotation_quaternion = q
            for ch in ('location', 'rotation_quaternion', 'scale'):
                bone.keyframe_insert(ch, frame=i, group=bone.name)
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'LINEAR'
    scene = bpy.context.scene
    scene.frame_start = 0; scene.frame_end = len(data['frames'])-1; scene.render.fps = data['fps']; scene.frame_set(0)
    rig['Revision'] = 'ReferenceR2'; rig['WeaponRequirement'] = 'TwoHandedSword'; rig['ReferenceStartSeconds'] = 37.3
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/f'ChainSlash_{grip}.blend'))
    bpy.ops.object.select_all(action='DESELECT'); rig.select_set(True); bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.fbx(filepath=str(HERE/f'ChainSlash_{grip}.fbx'), use_selection=True, object_types={'ARMATURE'},
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0., axis_forward='-Y', axis_up='Z')
    print('CHAIN_SLASH_R2_BAKED', grip, len(data['frames']), flush=True)


for grip in ('Standard', 'LongGrip'):
    bake(grip)
