import bpy,sys,math,json
from pathlib import Path
import numpy as np
from mathutils import Matrix,Vector
tool=Path(__file__).resolve().parent
root=tool.parents[1]
name=tool.name
src=root/'SourceAssets'/name
wk=root/'Work'/name
art=Path("F:/FPSGAMEData/ArtProduction")/name/'V3'
review=Path("F:/FPSGAMEData/ArtReviews")/name/'V3'
base=root/'SourceAssets/PhantomRearGripIntegration20260913/QBZ191/QBZ191_RearGripSections_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(base))
sc=bpy.context.scene
r=bpy.data.objects['SK_M4_Infima']
r.data.pose_position='REST'
bpy.context.view_layer.update()
T=r.matrix_world@r.data.bones['WPN_root'].matrix_local
rig=bpy.data.objects.new('QBZ191_GameRest',r.data.copy())
rig.data.pose_position='REST'
rig.matrix_world=r.matrix_world
rig.data.name='QBZ191_NativeRest'
rig.data.animation_data_clear()
sc.collection.objects.link(rig);bpy.context.view_layer.update()
refs=[]
for obj in list(bpy.data.collections['QBZ_LOW'].objects)+list(bpy.data.collections['QBZ_FITTED_ATTACHMENTS'].objects):
 if obj.type!='MESH':continue
 n=obj.name
 if n.startswith("SM_QBZ") and not (n in ['SM_QBZ191_skeleton','SM_QBZ191_brake','SM_QBZ191_suppressor','SM_QBZ191_titanium_brake','SM_QBZ191_drum','SM_QBZ191_qr_performance']):continue
 if n not in ['QBZ_Stock','QBZ_Part12','QBZ_Handguard','QBZ_Receiver','QBZ_Magazine','QBZ_PistolGrip','QBZ_Part19'] and not n.startswith(('SM_QBZ','QBZ_Rail_')):continue
 data=obj.data.copy();data.materials.clear()
 a=bpy.data.objects.new('FIT • '+n,data);a.matrix_world=obj.matrix_world.copy() if not n.startswith('SM_QBZ') else T@obj.matrix_world
 if n=='SM_QBZ191_drum':
    a.matrix_world=T@Matrix(json.loads((root/'SourceAssets/QBZ191Attachments20260913/geometry_inputs.json').read_text())['qbz']['mag0'])@obj.matrix_world
 refs.append(a)
for addon in ['Stock','RearGrip']:
 n='SM_416_'+addon
 f=root/'SourceAssets/HK416QBZ191Furniture20261001/QBZ191'/(n+'_Editable.blend')
 with bpy.data.libraries.load(str(f),link=False) as (a,b):b.objects=[n]
 o=b.objects[0];data=o.data.copy();data.materials.clear()
 a=bpy.data.objects.new('FIT • '+n,data);a.matrix_world=T@o.matrix_world
 refs.append(a)
bpy.data.libraries.write(str(wk/'native.blend'),set(refs+[rig]),fake_user=True,compress=True)
print('Native skeleton',len(rig.data.bones),'reference meshes',len(refs))
print('Object world',r.matrix_world)
print('MOUNT',T)
(wk/'base_pose.json').write_text(json.dumps({'T':[list(v) for v in T],'factory':[x.name for x in refs],'rig':rig.name,'matrix':[list(v) for v in r.matrix_world]},indent=2))
