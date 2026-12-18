"""Export independent skeletal meshes (Primary with V9_Index Shape Key + Reserve Mag)
and 30 60 Hz FBX animation clips directly from the saved Blender 5.1 master library.
Inspect FBX includes the animated V9_Index Shape Key channel (matching GPT IndexFit_20261217 R5)."""
from pathlib import Path
import bpy, sys, json
import numpy as np
from mathutils import Matrix

TOOL = Path(__file__).resolve().parent
JOB = TOOL.parents[1] / 'Work' / TOOL.name
OUT = JOB / 'Animation'
STORE = OUT / 'Exchange'
STORE.mkdir(exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(OUT / 'M4A1_V9_ActionLibrary.blend'), load_ui=False)
scene = bpy.context.scene
scene.sequence_editor_clear()
scene.camera = None
actors = bpy.data.objects['M4A1_V9']
actors.animation_data_clear()

for obj in list(bpy.context.scene.objects):
    if obj.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(obj, do_unlink=True)

def select(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]

for pb in actors.pose.bones:
    pb.matrix_basis = Matrix.Identity(4)

hand = bpy.data.objects['V9_Hands_M4A1']
shapes = hand.data.shape_keys
if shapes is not None:
    shapes.animation_data_clear()
    if 'V9_Index' in shapes.key_blocks:
        shapes.key_blocks['V9_Index'].value = 0.0

scene.frame_set(1)
bpy.context.view_layer.update()

batches = {'Primary': [], 'Reserve': [], 'LargeDrum': []}
for obj in list(scene.objects):
    if obj.type == 'MESH' and obj.name != 'V9_Hands_M4A1':
        obj.animation_data_clear()
        obj.hide_viewport = False
        obj.hide_render = False
        if obj.name == 'M4_MagazineB':
            batches['Reserve'].append(obj)
        elif obj.name == 'M4_DrumA':
            batches['LargeDrum'].append(obj)
        elif obj.name == 'M4_DrumB':
            bpy.data.objects.remove(obj, do_unlink=True)
        else:
            batches['Primary'].append(obj)

common = dict(
    object_types={'ARMATURE', 'MESH'},
    axis_forward='-Y',
    axis_up='Z',
    use_selection=True,
    add_leaf_bones=False,
    mesh_smooth_type='FACE',
    use_tspace=True,
    use_mesh_modifiers=False,
    path_mode='STRIP',
)

for name, objs in batches.items():
    select(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.object
    obj.name = 'M4A1_' + name
    extra = [hand] if name == 'Primary' else []
    select([actors, obj] + extra)
    bpy.ops.export_scene.fbx(filepath=str(STORE / f'SK_M4A1_V9_{name}.fbx'), bake_anim=False, **common)
    print('WROTE_SK', f'SK_M4A1_V9_{name}.fbx', flush=True)

# Keep V9_Hands_M4A1 so inspect FBX exports its animated V9_Index Shape Key channel
for obj in list(scene.objects):
    if obj not in (actors, hand):
        bpy.data.objects.remove(obj, do_unlink=True)

plan = json.loads((OUT / 'Timeline.json').read_text(encoding='utf8'))
names = {}
for entry in plan['segments']:
    key = entry['name']
    if key in names:
        continue
    length = entry['end'] - entry['start'] + 1
    scene.frame_start = 1
    scene.frame_end = length
    act = bpy.data.actions['M4A1_' + key]
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        if fc.data_path.endswith('.scale'):
            for pt in fc.keyframe_points:
                if pt.co.y < 1e-5:
                    pt.co.y = 1e-5
            fc.update()
    adt = actors.animation_data_create()
    adt.action = act
    adt.action_slot = act.slots[0]

    morph_name = 'V9_Fit_' + key
    has_morph = (shapes is not None and morph_name in bpy.data.actions)
    if has_morph:
        m_act = bpy.data.actions[morph_name]
        sd = shapes.animation_data_create()
        sd.action = m_act
        sd.action_slot = m_act.slots[0]
        select([actors, hand])
    else:
        if shapes is not None:
            shapes.animation_data_clear()
            if 'V9_Index' in shapes.key_blocks:
                shapes.key_blocks['V9_Index'].value = 0.0
        select([actors])

    scene.frame_set(1)
    stem = f'A_M4A1_{key}.fbx'
    bpy.ops.export_scene.fbx(
        filepath=str(STORE / stem),
        bake_anim=True,
        bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
        **common,
    )
    meta_row = dict(file=stem, frames=length, fps=60)
    if has_morph:
        meta_row.update(morph='V9_Index', mesh='V9_Hands_M4A1')
    names[key] = meta_row
    print(f'WROTE_FBX {stem:32s} frames={length}' + (' [+V9_Index]' if has_morph else ''), flush=True)

(STORE / 'Actions.json').write_text(json.dumps(names, indent=2, ensure_ascii=False), encoding='utf8')
print('M4A1_EXCHANGE_DONE', len(names), flush=True)
