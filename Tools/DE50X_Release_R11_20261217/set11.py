"""Start from the delivered R10 master. Change the Empty strip, its corrections, its sound and the catch channel."""
from pathlib import Path
import sys,bpy,numpy as np,json,os
here=Path(__file__).resolve().parent;sys.path.insert(0,str(here))
import control11
work=here.parents[1]/'Work'/here.name;dest=work/'Project'
art=Path(os.environ.get('FPS_DE50X_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216'))
src=art/'Index_R10'
bpy.ops.wm.open_mainfile(filepath=str(src/'DE50X_V9_Standard_R10.blend'))
ctx=bpy.context;ctx.preferences.filepaths.save_version=0
sc=ctx.scene;sc.name='DE-50X + V9   /   R11 B'
rig=bpy.data.objects['RT_V9_DE50X'];hand=bpy.data.objects['V9_Surface']
keys=hand.data.shape_keys
timeline=json.loads((src/'Timeline.json').read_text(encoding='utf8'))
parts={row['key']:row for row in timeline}
row=parts['empty'];at=row['start'];last=parts['last']['start']
row.update(title='空仓换弹 B',source='reload_empty P0 + right thumb release')
with bpy.data.libraries.load(str(work/'empty/scene.blend'),link=False) as (old,new):
    new.actions=['R11_DE50X_Empty']
motion=bpy.data.actions['R11_DE50X_Empty']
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
# Preserve equip bone curves. Replace the clearance correctives only.
equip=np.load(work/'equip/shapes.npy','r')
for j,co in enumerate(equip):
    keys.key_blocks['R9_Equip_%03d'%(j+1)].data.foreach_set('co',np.ascontiguousarray(co,dtype='f').ravel())
for tr in keys.animation_data.nla_tracks:
    for item0 in tr.strips:
        if int(item0.frame_start)==parts['equip']['start']:item0.action.name='R11_Contact_Equip'
corrective=strip_for(keys)
corrective.action.name='R11_Contact_Empty';corrective.name='07   /   空仓接触 B'
meta=json.loads((art/'V9_Retarget_Base_A/Target.json').read_text(encoding='utf8'))
block,v=control11.install(work,np.array(meta['body_actor_local']['Display']))
signal=np.r_[v['last'],v['track']]
action,slot=control11.curve(block,signal,'R11_Catch_Last_Empty')
track=block.id_data.animation_data.nla_tracks.new()
track.name='R11 • Slide catch'
st=track.strips.new('Last shot • Hold • Release B',last,action);st.action_slot=slot
st.extrapolation='NOTHING';st.blend_type='REPLACE'
for marker in list(sc.timeline_markers):
    if marker.frame>=at:sc.timeline_markers.remove(marker)
control11.events(sc,at)
editor=sc.sequence_editor
prev=next(item for item in editor.strips if item.type=='SOUND' and item.name.startswith('empty'))
prior=prev.sound
channel=prev.channel;editor.strips.remove(prev)
if not prior.users:bpy.data.sounds.remove(prior)
item=editor.strips.new_sound('empty B / 48 kHz',str(dest/'Audio/empty.wav'),channel,at)
item.sound.pack();item.sound.filepath='//Audio/empty.wav'
sc['State']='R11 • Empty B • thumb, lever, slide and new support-hand recovery'
for doc in bpy.data.texts:
    if '动作目录' in doc.name:doc.clear();doc.name='R11 动作目录';doc.write('\n'.join(['DE-50X  /  R11   180 Hz','']+[str(x['start'])+' – '+str(x['end'])+'   '+x['title'] for x in timeline]+['','按压 6518   解脱 6529   复进结束 6541']))
sc.frame_set(at+203)
(dest/'Timeline.json').write_text(json.dumps(timeline,ensure_ascii=False,indent=2),encoding='utf8')
file=dest/'DE50X_V9_Standard_R11.blend'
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
equip_expected=np.load(work/'equip/evaluated.npy','r')
for f in [8,10,14,16,65,69,71,74,80]:
    sc.frame_set(parts['equip']['start']+f)
    hand.evaluated_get(dg).data.vertices.foreach_get('co',buf.ravel())
    err.append(float(abs(equip_expected[f]-buf).max()))
res=dict(samples=len(err),hand_max=max(err),control_max=max(lever_error),sound=[(x.name,bool(x.sound.packed_file)) for x in sc.sequence_editor.strips if x.type=='SOUND'])
print('MASTER',res,flush=True)
(dest/'Readback_Set.json').write_text(json.dumps(res,indent=2))
if max(err+lever_error)>.002:raise ValueError('Unexpected NLA result')
