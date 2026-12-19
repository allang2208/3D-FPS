"""Update the Empty strip and V9 surface in the delivered R11 master. Preserve catch and audio."""
from pathlib import Path
import sys,bpy,numpy as np,json,os
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))

work=here.parents[1]/'Work'/here.name;dest=work/'Project'
art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
src=art/'Release_R11'
bpy.ops.wm.open_mainfile(filepath=str(src/'DE50X_V9_Standard_R11.blend'))
ctx=bpy.context;ctx.preferences.filepaths.save_version=0
sc=ctx.scene;sc.name='DE-50X + V9   /   R12 B'
rig=bpy.data.objects['RT_V9_DE50X'];hand=bpy.data.objects['V9_Surface']
keys=hand.data.shape_keys
timeline=json.loads((src/'Timeline.json').read_text(encoding='utf8'))
parts={row['key']:row for row in timeline}
row=parts['empty'];at=row['start'];last=parts['last']['start']
row.update(title='空仓换弹 B',source='reload_empty P0 + right thumb release')
with bpy.data.libraries.load(str(work/'empty/scene.blend'),link=False) as (old,new):
    new.actions=['R12_DE50X_Empty']
motion=bpy.data.actions['R12_DE50X_Empty']
def strip_for(data):
    return next(st for t in data.animation_data.nla_tracks for st in t.strips if int(st.frame_start)==at)
st=strip_for(rig);old=st.action
st.action=motion;st.action_slot=motion.slots[0];st.name='07   /   空仓换弹 B'
old.use_fake_user=False
if not old.users:bpy.data.actions.remove(old)
# Keep the key paths referenced by the existing NLA corrective action. Coordinates are replaced in full.
arr=np.load(work/'empty/shapes.npy','r')
for j,co in enumerate(arr):
    keys.key_blocks['R9_Empty_%03d'%(j+1)].data.foreach_set('co',np.ascontiguousarray(co,dtype='f').ravel())
corrective=strip_for(keys)
corrective.action.name='R12_Contact_Empty';corrective.name='07   /   空仓接触 B'
v=np.load(work/'lever.npz')
sc['State']='R12 • Empty B • wrist-anchored right thumb and rigid pad'
for doc in bpy.data.texts:
    if '动作目录' in doc.name:doc.clear();doc.name='R12 动作目录';doc.write('\n'.join(['DE-50X  /  R12   180 Hz','']+[str(x['start'])+' – '+str(x['end'])+'   '+x['title'] for x in timeline]+['','按压 6518   解脱 6529   复进结束 6541']))
sc.frame_set(at+207)
(dest/'Timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf8')
file=dest/'DE50X_V9_Standard_R12.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(file),relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(file))
sc=ctx.scene;dg=ctx.evaluated_depsgraph_get();hand=bpy.data.objects['V9_Surface'];obj=bpy.data.objects['DE50X_Display']
actual=np.load(work/'empty/evaluated.npy','r')
take=np.load(work/'empty.npz')
buf=np.empty_like(actual[0]);body=np.empty((len(obj.data.vertices),3),'f')
err=[];lever_error=[]
for f in [0,1,23,71,135,156,174,180,188,194,196,200,202,205,207,209,214,218,219,221,227,251,273,279,296,331,380,408]:
    sc.frame_set(at+f)
    hand.evaluated_get(dg).data.vertices.foreach_get('co',buf.ravel())
    obj.evaluated_get(dg).data.vertices.foreach_get('co',body.ravel())
    err.append(float(abs(actual[f]-buf).max()))
    g=take['m'][f,0]
    expected=(v['flat']+v['track'][f]*v['delta'])@g[:3,:3].T+g[:3,3]
    lever_error.append(float(abs(expected-body[v['ids']]).max()))
res=dict(samples=len(err),hand_max=max(err),control_max=max(lever_error),sound=[(x.name,bool(x.sound.packed_file)) for x in sc.sequence_editor.strips if x.type=='SOUND'])
print('MASTER',res,flush=True)
(dest/'Readback_Set.json').write_text(json.dumps(res,indent=2))
if max(err+lever_error)>.002:raise ValueError('Unexpected NLA result')
