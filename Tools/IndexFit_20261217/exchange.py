"""N9 independent skeletal action exchange at master frequency. Keep audio and FOV external."""
from pathlib import Path
import bpy,sys,json
from mathutils import Matrix
tool=Path(__file__).resolve().parent;job=tool.parents[1]/'Work'/tool.name
out=job/'Animation';store=out/'Exchange';store.mkdir(exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(out/'N9_V9_ActionLibrary_R5.blend'),load_ui=False)
scene=bpy.context.scene;scene.sequence_editor_clear();scene.camera=None
actors=bpy.data.objects['N9_V9'];actors.animation_data_clear()
for obj in list(bpy.context.scene.objects):
    if obj.type in ('CAMERA','LIGHT'):bpy.data.objects.remove(obj,do_unlink=True)
def select(parts):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=parts[0]
for bone in actors.pose.bones:bone.matrix_basis=Matrix.Identity(4)
hand=bpy.data.objects['V9_Hands_N9'];shapes=hand.data.shape_keys;shapes.animation_data_clear()
shapes.key_blocks['V9_Index'].value=0
scene.frame_set(1);bpy.context.view_layer.update()
batches={'Primary':[],'Reserve':[],'Display':[]}
for obj in list(scene.objects):
    if obj.type=='MESH' and obj.name!='V9_Hands_N9':
        batches['Reserve' if obj.name.startswith('B /') else 'Display' if obj.name.startswith('C /') else 'Primary'].append(obj)
common=dict(object_types={'ARMATURE','MESH'},axis_forward='-Y',axis_up='Z',use_selection=True,add_leaf_bones=False,mesh_smooth_type='FACE',use_tspace=True,use_mesh_modifiers=False,path_mode='STRIP')
for name,objects in batches.items():
    if name!='Primary':continue
    select(objects);bpy.ops.object.join()
    obj=bpy.context.object;obj.name='N9_'+name
    extra=[bpy.data.objects['V9_Hands_N9']] if name=='Primary' else []
    select([actors,obj]+extra)
    bpy.ops.export_scene.fbx(filepath=str(store/('SK_N9_V9_'+name+'.fbx')),bake_anim=False,**common)
for obj in list(scene.objects):
    if obj not in (actors,hand):bpy.data.objects.remove(obj,do_unlink=True)
select([actors])
plan=json.loads((out/'Timeline.json').read_text(encoding='utf8'))
names=json.loads((store/'Actions.json').read_text(encoding='utf8'))
for entry in plan['segments']:
    key=entry['name']
    if not key.startswith("inspect"):continue
    length=entry['end']-entry['start']+1
    scene.frame_start=1;scene.frame_end=length
    act=bpy.data.actions['N9_'+key]
    # Avoid singular transforms for hidden auxiliary props in FBX importers.
    for fc in act.layers[0].strips[0].channelbag(act.slots[0]).fcurves:
        if fc.data_path.endswith('.scale'):
            for pt in fc.keyframe_points:
                if pt.co.y<.00001:pt.co.y=.00001
            fc.update()
    adt=actors.animation_data_create();adt.action=act;adt.action_slot=act.slots[0]
    morph=bpy.data.actions['V9_Fit_'+key]
    sd=shapes.animation_data_create();sd.action=morph;sd.action_slot=morph.slots[0]
    select([actors,hand])
    scene.frame_set(1)
    stem='A_N9_'+key+'.fbx'
    bpy.ops.export_scene.fbx(filepath=str(store/stem),bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**common)
    names[key]=dict(file=stem,frames=length,fps=60,morph="V9_Index",mesh="V9_Hands_N9")
    print('Wrote',key,length,flush=True)
(store/'Actions.json').write_text(json.dumps(names,indent=2))
print('N9_CLIPS',len(names),flush=True)
