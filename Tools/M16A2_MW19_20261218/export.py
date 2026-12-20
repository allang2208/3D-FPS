"""Reopen the packaged armature, compare NLA samples and write interchange FBX files."""
import bpy,json,sys
from pathlib import Path
import numpy as np
T=Path(__file__).resolve().parent
W=T.parents[1]/'Work'/T.name
v=sys.argv[-1]
folder=W/'Animation'/v
store=folder/'Exchange';store.mkdir(exist_ok=True)
plan=json.loads((folder/'Timeline.json').read_text('utf8'))
bpy.ops.wm.open_mainfile(filepath=str(folder/f'M16A2_{v}.blend'),load_ui=False)
sc=bpy.context.scene
rig=bpy.data.objects['M16A2_V9'];hand=bpy.data.objects['V9_Hands_M16A2']
readback={}
for s in plan['segments']:
    z=np.load(W/'Clips'/v/s['grip']/(s['clip']+'.npz'))
    body=z['bones'];parts=z['actors']@np.array(plan['rest'])[54:]
    joint=np.concatenate((body,parts),axis=1)
    probes=sorted({0,len(joint)//3,len(joint)//2,len(joint)-1})
    errors=[];angles=[]
    for i in probes:
        sc.frame_set(i+s['start'])
        obs=np.stack([np.array(rig.pose.bones[n].matrix) for n in plan['bones']])
        mask=np.ones(len(obs),bool);mask[59:61]=z['vis_mag'][i]
        err=np.linalg.norm((obs-joint[i])[mask,:3,3],axis=1)*10.
        errors.append(float(err.max()))
        angles.append(float(np.max(np.abs((obs-joint[i])[mask,:3,:3]))))
    readback[s['name']]=dict(samples=probes,max_position_mm=max(errors),max_basis_delta=max(angles))
(folder/'readback.json').write_text(json.dumps(readback,indent=1),'utf8')
print('READBACK',v,len(readback),max(r['max_position_mm'] for r in readback.values()),flush=True)
if '--read' in sys.argv:sys.exit(0)
sc.sequence_editor_clear();sc.camera=None
rig.animation_data_clear()
shape=hand.data.shape_keys
if shape:shape.animation_data_clear()
from mathutils import Matrix
for pb in rig.pose.bones:pb.matrix_basis=Matrix.Identity(4)
sc.frame_set(1);bpy.context.view_layer.update()
def select(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for obj in objs:
        obj.hide_viewport=False;obj.hide_set(False);obj.select_set(True)
    bpy.context.view_layer.objects.active=rig
common=dict(object_types={'ARMATURE','MESH'},use_selection=True,axis_forward='-Y',axis_up='Z',add_leaf_bones=False,
            mesh_smooth_type='FACE',use_tspace=True,use_mesh_modifiers=False,path_mode='STRIP')
for ob in list(sc.objects):
    if ob!=rig and ob!=hand and ob.type!='MESH':bpy.data.objects.remove(ob,do_unlink=True)
groups={}
for ob in list(sc.objects):
    if ob in (rig,hand):continue
    ob.animation_data_clear()
    key=ob.get('grip') or ob.get('mag') or 'Primary'
    if key=='std' and ob['bind']!='M16_MagazineB':key='Primary'
    if key=='std':key='Reserve'
    groups.setdefault(key,[]).append(ob)
for name,objs in groups.items():
    select([rig]+objs+([hand] if name=='Primary' else []))
    bpy.ops.export_scene.fbx(filepath=str(store/f'SK_M16A2_{v}_{name}.fbx'),bake_anim=False,**common)
for ob in list(sc.objects):
    if ob not in (rig,hand):bpy.data.objects.remove(ob,do_unlink=True)
for seg in plan['segments']:
    key=seg['name'];L=seg['end']-seg['start']+1
    sc.frame_start=1;sc.frame_end=L
    act=bpy.data.actions['M16A2_'+key]
    adt=rig.animation_data_create();adt.action=act;adt.action_slot=act.slots[0]
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        if fc.data_path.endswith('.scale'):
            for pt in fc.keyframe_points:pt.co.y=max(pt.co.y,1.e-5)
            fc.update()
    morph=bpy.data.actions.get('V9_Fit_'+key)
    if shape:
        shape.animation_data_clear()
        shape.key_blocks['V9_Index'].value=0.
        if morph:
            sd=shape.animation_data_create();sd.action=morph;sd.action_slot=morph.slots[0]
    select([rig,hand] if morph else [rig])
    sc.frame_set(1)
    bpy.ops.export_scene.fbx(filepath=str(store/f'A_M16A2_{v}_{key}.fbx'),bake_anim=True,bake_anim_use_all_actions=False,
        bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**common)
print('EXCHANGE',v,len(groups),len(plan['segments']),flush=True)
