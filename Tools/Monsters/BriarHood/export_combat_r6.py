"""Blender 5.1 background master exporter for BriarHood R6 (79 bones, 60 Hz, 11 actions).
Usage: blender --background --factory-startup --python-exit-code 1 --python export_combat_r6.py -- <R1_src> <R6_src> <receipt_json>
"""
import bpy, sys, json
import numpy as np
from mathutils import Matrix, Vector
from pathlib import Path

orig, src, receipt = map(Path, sys.argv[sys.argv.index('--') + 1:])
master = src / 'Master'
out = src / 'Export'
out.mkdir(parents=True, exist_ok=True)
receipt.parent.mkdir(parents=True, exist_ok=True)

d = dict(np.load(master / 'BriarHood.npz'))
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = .01
scene.render.fps = 60
scene.render.fps_base = 1.
scene.frame_start = 1
scene.frame_end = 288
scene.name = 'BriarHood • Shears R6'
bpy.context.preferences.filepaths.save_version = 0
names = list(map(str, d['keys']))
C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 100), (0, 0, 0, 1)))
CI = C.inverted()


def pt(a):
    return C @ Vector(a)


def vertex(a):
    return (a[:, [0, 2, 1]] * [1, -1, 1] + [0, 0, 100]).astype('f')


def get_material(n):
    bpy.ops.import_scene.gltf(filepath=str(orig / 'Inputs' / (n + '.glb')), import_pack_images=True)
    objs = list(bpy.context.selected_objects)
    m = next(o for o in objs if o.type == 'MESH').data.materials[0]
    m.name = 'M_' + n
    m.use_fake_user = True
    for node in m.node_tree.nodes:
        if node.type == 'TEX_IMAGE' and node.image:
            if not node.image.packed_file:
                node.image.pack()
            node.image.filepath_raw = '//' + n + '_' + node.image.name.split('.')[0] + '.png'
    for ob in objs:
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if isinstance(data, bpy.types.Mesh) and not data.users:
            bpy.data.meshes.remove(data)
    return m


mats = [get_material('BriarHood'), get_material('Shears')]
arm = bpy.data.armatures.new('SKEL_BriarHood')
rig = bpy.data.objects.new('Armature', arm)
scene.collection.objects.link(rig)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
rig.show_in_front = False
arm.display_type = 'STICK'
bpy.ops.object.mode_set(mode='EDIT')
for n, p, h, t in zip(names, d['parent'], d['heads'], d['tails']):
    b = arm.edit_bones.new(n)
    b.head = pt(h)
    b.tail = pt(t)
    if p:
        b.parent = arm.edit_bones[str(p)]
    b.use_connect = False
bpy.ops.object.mode_set(mode='OBJECT')
sets = [arm.collections.new(k) for k in ('Body', 'Gloves', 'Apron • Hood', 'Shears • Hardware', 'Elbow • Sleeve')]
for i, n in enumerate(names):
    b = arm.bones[n]
    gi = 0
    if n.startswith(('thumb', 'pinky', 'index', 'middle', 'ring_0', 'hand')):
        gi = 1
    if n.startswith(('apron', 'hem', 'coat', 'belt', 'bough', 'cowl')):
        gi = 2
    if i >= names.index('shears'):
        gi = 3
    if n.startswith(('elbow_fold', 'sleeve_roll', 'cuff_roll')):
        gi = 4
    sets[gi].assign(b)
    b.color.palette = ['THEME04', 'THEME03', 'THEME06', 'THEME09', 'THEME02'][gi]
rig['authoring'] = 'BriarHood R6 • 60 Hz • 11 actions • 79 bones'
rig['hinge'] = 'Extended outward arm reach, 65-69 deg shear opening, 16.0 deg tight closure, faster whip strikes.'


def make_mesh(name, vs, f, uv, ji, we, mat):
    mesh = bpy.data.meshes.new(name)
    unique, first, ix = np.unique(vs, axis=0, return_index=True, return_inverse=True)
    ix = ix.ravel()
    if mat == 1:
        _, first, ix = np.unique(np.column_stack((vs, ji)), axis=0, return_index=True, return_inverse=True)
        ix = ix.ravel()
        unique = vs[first]
    mesh.from_pydata(vertex(unique).tolist(), [], ix[f].tolist())
    mesh.update()
    mesh.polygons.foreach_set('use_smooth', np.ones(len(f), dtype=bool))
    uv_layer = mesh.uv_layers.new(name='UVMap')
    st = uv[f.ravel()].copy()
    st[:, 1] = 1. - st[:, 1]
    uv_layer.data.foreach_set('uv', st.astype('f').ravel())
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(mats[mat])
    groups = [obj.vertex_groups.new(name=n) for n in names]
    for i, (js, ws) in enumerate(zip(ji[first], we[first])):
        for j, w in zip(js, ws):
            if w > 0:
                groups[int(j)].add([i], float(w), 'REPLACE')
    mod = obj.modifiers.new('Skin', 'ARMATURE')
    mod.object = rig
    mod.use_deform_preserve_volume = False
    obj.parent = rig
    return obj


body = make_mesh('SK_BriarHood', d['body'], d['tri'], d['uv'], d['joint'], d['weight'], 0)
tool = make_mesh('SK_Shears', d['shears'], d['tooltri'], d['tooluv'], d['lever'][:, None], np.ones((len(d['lever']), 1)), 1)
bpy.ops.object.select_all(action='DESELECT')
for o in (rig, body, tool):
    o.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.export_scene.fbx(
    filepath=str(out / 'SK_BriarHood.fbx'),
    use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
    apply_scale_options='FBX_SCALE_UNITS', bake_anim=False, mesh_smooth_type='FACE', path_mode='STRIP'
)
for ob in [body, tool]:
    ob.select_set(False)

rest = [arm.bones[n].matrix_local.copy() for n in names]
parent = [names.index(str(p)) if p else -1 for p in d['parent']]
basis = [(rest[parent[j]].inverted() @ m if parent[j] >= 0 else m).inverted() for j, m in enumerate(rest)]
rig.animation_data_create()
actions = {}
clips = ['Idle', 'Walk', 'Run', 'Hit', 'Stun', 'Knockdown', 'GetUp', 'Death', 'AttackClip', 'AttackRush', 'AttackFlurry']
# 1-based Blender markers (zero-based impact + 1)
cues = {
    'AttackClip': [(20, 'Wide Open'), (23, 'Drive'), (25, 'Snip 1'), (29, 'Recoil'), (65, 'Ready')],
    'AttackRush': [(33, 'Push off'), (47, 'Stride'), (87, 'Brake'), (106, 'Stop'), (145, 'Ready')],
    'AttackFlurry': [(23, 'Snip 1'), (35, 'Snip 2'), (53, 'Snip 3'), (65, 'Snip 4'), (90, 'Snip 5'), (129, 'Ready')],
    'Knockdown': [(8, 'Left release'), (51, 'Shears down'), (79, 'Down')],
    'GetUp': [(1, 'Down'), (36, 'Brace'), (79, 'Left contact'), (86, 'Grip'), (133, 'Ready')],
    'Death': [(24, 'Release'), (69, 'Fall'), (117, 'Rest')],
    'Hit': [(6, 'Impact'), (23, 'Catch')],
}
record = {}
for clip in clips:
    action = bpy.data.actions.new('A_BriarHood_' + clip)
    action.use_fake_user = True
    actions[clip] = action
    rig.animation_data.action = action
    prev = [None] * len(names)
    for fi, fmats in enumerate(d[clip]):
        pose = []
        for j, n in enumerate(names):
            p = rig.pose.bones[n]
            p.rotation_mode = 'QUATERNION'
            g = C @ Matrix(fmats[j]).to_4x4() @ CI @ rest[j]
            pose.append(g)
            local = basis[j] @ (pose[parent[j]].inverted() @ g if parent[j] >= 0 else g)
            q = local.to_quaternion()
            if prev[j] and q.dot(prev[j]) < 0:
                q.negate()
            prev[j] = q.copy()
            p.location = local.translation
            if p.location.length < .00015:
                p.location = (0, 0, 0)
            p.rotation_quaternion = q
            p.keyframe_insert(data_path='location', frame=fi + 1, group=n)
            p.keyframe_insert(data_path='rotation_quaternion', frame=fi + 1, group=n)
    for layer in action.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                for fc in bag.fcurves:
                    for key in fc.keyframe_points:
                        key.interpolation = 'LINEAR'
    scene.frame_end = len(d[clip])
    scene.frame_set(1)
    bpy.ops.export_scene.fbx(
        filepath=str(out / (action.name + '.fbx')),
        use_selection=True, object_types={'ARMATURE'},
        add_leaf_bones=False, apply_scale_options='FBX_SCALE_UNITS',
        bake_anim=True, bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_step=1., bake_anim_simplify_factor=0.
    )
    for f, title in cues.get(clip, []):
        action.pose_markers.new(title).frame = f
    record[clip] = dict(
        file=action.name + '.fbx', first=1, last=len(d[clip]), duration=(len(d[clip]) - 1) / 60,
        snips_seconds=[(f - 1) / 60 for f, n in cues.get(clip, []) if n.startswith('Snip')],
        markers=cues.get(clip, []),
        loop=clip in ['Idle', 'Walk', 'Run', 'Stun'],
        root_motion_cm=528 if clip == 'AttackRush' else 0,
    )
    print('Exported', action.name, flush=True)

rig.animation_data.action = actions['AttackClip']
scene.frame_end = len(d['AttackClip'])
scene.frame_set(25)
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            a = area.spaces.active
            a.region_3d.view_distance = 410
            a.region_3d.view_location = Vector((0, -62, 100))
            a.region_3d.view_rotation = Vector((.58, 1, -.15)).to_track_quat('-Z', 'Y')
            a.clip_end = 10000.
            a.overlay.show_overlays = False
            a.shading.type = 'SOLID'
            a.shading.color_type = 'TEXTURE'
bpy.ops.wm.save_as_mainfile(filepath=str(master / 'BriarHood_R6.blend'), compress=True)

receipt.write_text(json.dumps(dict(
    version='R6', source=str(src), inputs=str(orig / 'Inputs'), fps=60,
    skeleton_bones=len(names), sleeve_bones=names[73:], mesh='SK_BriarHood.fbx',
    changed_actions=['AttackClip', 'AttackFlurry'],
    close_angle_deg=16.0,
    actions=record,
    rig_change='Same 79-bone R5 skeleton. AttackClip and AttackFlurry upgraded for extended arm reach, wider shear opening, tighter blade closure, and faster high-impact strikes.',
    ue_packages=[], runtime_tested=False, nas='pending'
), ensure_ascii=False, indent=2), encoding='utf8')
print('Saved BriarHood_R6.blend and receipt:', receipt, flush=True)
