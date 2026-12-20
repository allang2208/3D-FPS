"""Export each rig, independent magazine meshes, and the 52 bone-only takes."""
from pathlib import Path
import bpy, sys, json
import numpy as np
from mathutils import Matrix

TOOL = Path(__file__).resolve().parent
JOB = TOOL.parents[1] / 'Work' / TOOL.name
variant=sys.argv[sys.argv.index('--')+1]
OUT = JOB / 'Animation' / variant
STORE = OUT / 'Exchange'
STORE.mkdir(exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=str(OUT / f'ASH12_{variant}_ActionLibrary.blend'), load_ui=False)
scene = bpy.context.scene
scene.sequence_editor_clear()
scene.camera = None
actors = bpy.data.objects['ASH12_V9']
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

hand = bpy.data.objects['V9_Hands_ASH12']
shapes = hand.data.shape_keys
if shapes is not None:
    shapes.animation_data_clear()
    if 'V9_Index' in shapes.key_blocks:
        shapes.key_blocks['V9_Index'].value = 0.0

scene.frame_set(1)
bpy.context.view_layer.update()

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

batches={'Body':[hand], 'Primary20':[], 'Reserve20':[], 'Primary30':[], 'Reserve30':[]}
for o in list(scene.objects):
    if o.type!='MESH' or o==hand: continue
    group=o.get('bind')
    o.animation_data_clear()
    o.hide_viewport=False
    o.hide_render=False
    if group in ('ASH12_MagazineB','WPN_SOCKET_Magazine'):
        side='Primary' if group=='WPN_SOCKET_Magazine' else 'Reserve'
        for cap in [20,30]:
            if o.get('cap') in [0,cap]:batches[side+str(cap)].append(o)
    else:batches['Body'].append(o)
bpy.context.view_layer.update()
for name,objs in batches.items():
    select([actors]+objs)
    bpy.ops.export_scene.fbx(filepath=str(STORE/f'SK_ASH12_{variant}_{name}.fbx'),bake_anim=False,**common)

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
    act = bpy.data.actions['ASH12_' + key]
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
    stem = f'A_ASH12_{variant}_{key}.fbx'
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
        meta_row.update(morph='V9_Index', mesh='V9_Hands_ASH12')
    names[key] = meta_row
    print(f'WROTE_FBX {stem:32s} frames={length}' + (' [+V9_Index]' if has_morph else ''), flush=True)

(STORE / 'Actions.json').write_text(json.dumps(names, indent=2, ensure_ascii=False), encoding='utf8')
print('ASH12_EXCHANGE_DONE', len(names), flush=True)
