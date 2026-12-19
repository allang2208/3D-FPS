"""Assemble the five selected animated takes in one rig and synchronized NLA tracks and the embedded sound mix."""
from pathlib import Path
import json,bpy,numpy as np
here=Path(__file__).resolve().parent
work=here.parents[1]/'Work'/here.name
dest=work/'Project'
order=['equip','idle','inspect','reload','fire']
src={'equip':'draw_first','idle':'idle + a_idle_active / P0','inspect':'inspect','reload':'reload / P0','fire':'fire / P0 @ 50'}
zh={'equip':'首次装备','idle':'动态待机','inspect':'普通检视','reload':'标准换弹','fire':'普通开火'}
bpy.ops.wm.open_mainfile(filepath=str(work/'fire'/'scene.blend'))
ctx=bpy.context;ctx.preferences.filepaths.save_version=0;sc=ctx.scene
sc.name='DE-50X + V9   /   R8'
rig=bpy.data.objects['RT_V9_DE50X'];hands=bpy.data.objects['V9_Surface']
keys=hands.data.shape_keys
rig.animation_data.action=None;keys.animation_data.action=None
for k in keys.key_blocks:k.value=0.
sc.timeline_markers.clear()
def folder(n):
    return (work if n in ['inspect','fire'] else work.parent/'DE50X_Set_R7_20261217')/n
def version(n):
    return 'R8' if n in ['inspect','fire'] else 'R7'
keyset=bpy.data.objects['DE50X_Display'].data.shape_keys
trigger=keyset.animation_data.action
keyset.animation_data.action=None
keyset.key_blocks['R8_Trigger'].value=0
trigger_track=keyset.animation_data.nla_tracks.new()
trigger_track.name='R8 · Trigger'
editor=sc.sequence_editor_create()
clips=json.loads((dest/'SoundEvents.json').read_text(encoding='utf8'))['clips']
sc.sync_mode='AUDIO_SYNC'
sc.use_audio=True
sc.render.fps=180;sc.render.fps_base=1.

for n in order:
    if n=='fire':continue
    with bpy.data.libraries.load(str(folder(n)/'scene.blend'),link=False) as (old,new):
        new.actions=[a for a in old.actions if a in (version(n)+'_DE50X_'+n.title(),version(n)+'_Contact_'+n.title())]
    coords=np.load(folder(n)/'shapes.npy','r')
    for j,values in enumerate(coords):
        key=hands.shape_key_add(name=version(n)+'_%s_%03d'%(n.title(),j+1),from_mix=False)
        key.data.foreach_set('co',np.ascontiguousarray(values,dtype='f').ravel());key.value=0.
    print('loaded',n,len(coords),flush=True)
t0=rig.animation_data.nla_tracks.new();t0.name='R8 · V9 / props / camera'
t1=keys.animation_data.nla_tracks.new();t1.name='R8 · Contact corrections'
frames=[];at=1
for i,n in enumerate(order):
    num=len(np.load(folder(n)/'evaluated.npy','r'));end=at+num-1
    lbl='%02d   %s   /   %s'%(i+1,zh[n],src[n])
    row=dict(key=n,title=zh[n],source=src[n],start=at,end=end,samples=num,seconds=(num-1)/180)
    for track,pref in [(t0,'R8_DE50X_'),(t1,'R8_Contact_')]:
        act=bpy.data.actions[version(n)+pref[2:]+n.title()]
        st=track.strips.new(lbl,at,act)
        st.action_slot=act.slots[0]
        st.extrapolation='HOLD_FORWARD' if n=='fire' else 'NOTHING';st.blend_type='REPLACE'
        st.use_auto_blend=False;st.blend_in=0.;st.blend_out=0.
        act.use_fake_user=True;act.use_cyclic=n=='idle'
        act['Sequence']=src[n]
    sc.timeline_markers.new(lbl,frame=at)
    if n=='fire':
        st=trigger_track.strips.new('Trigger',at,trigger)
        st.action_slot=trigger.slots[0];st.extrapolation='NOTHING'
    sound=dest/'Audio'/(n+'.wav')
    if sound.exists():
        audio_start=at-round(180*clips[n]['preroll'])
        item=editor.strips.new_sound(n+' / 48 kHz',str(sound),i+1,audio_start)
        item.sound.pack()
        item.sound.filepath='//Audio/'+sound.name
        row['sound_frame']=audio_start
        print('audio',n,item.frame_final_start,item.frame_final_end,flush=True)
    frames.append(row);at=end+1
sc.frame_start=1;sc.frame_end=frames[-1]["start"]+647;sc.render.fps=180;sc.render.fps_base=1
for txt in list(bpy.data.texts):bpy.data.texts.remove(txt)
bpy.data.texts.new('R8  ·  动作目录').write('\n'.join(['DE-50X / R8     180 Hz','']+['%s   %d – %d    %s'%(x['title'],x['start'],x['end'],x['source']) for x in frames]+['','编辑片段时将骨架与 V9_Surface 形态键片段保持同一时间轴。','原速 180 fps，三分之一慢放 60 fps。']))
sc['State']='R8 · One approved set. Synchronized rig + corrective strips'
sc['Active takes']=5
sc.frame_set(frames[2]['start']+600)
(dest/'Timeline.json').write_text(json.dumps(frames,indent=2,ensure_ascii=False),encoding='utf8')
file=dest/'DE50X_V9_Standard_R8.blend'
bpy.ops.wm.save_as_mainfile(filepath=str(file),relative_remap=False)
bpy.ops.wm.open_mainfile(filepath=str(file))
sc=ctx.scene;dg=ctx.evaluated_depsgraph_get();hand=bpy.data.objects['V9_Surface'];errs=[]
for row in frames:
    a=row['start'];n=row['key']
    x=np.load(folder(n)/'evaluated.npy','r');buf=np.empty_like(x[0]);size=len(x)
    for j in sorted(set([0,1,size//8,size//3,size//2,size-2,size-1])):
        sc.frame_set(a+j);hand.evaluated_get(dg).data.vertices.foreach_get('co',buf.ravel())
        errs.append(float(np.max(abs(x[j]-buf))))
    print('read',n,round(max(errs[-7:]),6),flush=True)
if max(errs)>.003:raise RuntimeError('Strip calibration error')
print('FINAL SET',sc.frame_end,'samples',len(errs),'readbacks',max(errs))
