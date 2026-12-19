from pathlib import Path
import bpy,sys,os,json,time,numpy as np
from mathutils import Matrix
t0=time.time()
here=Path(__file__).resolve().parent
root=here.parents[1]
w=root/'Work'/here.name
src=Path(os.environ.get('DE50X_R5','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/DesertEagleArt20261216/MotionLibrary_R5'))
lib=json.loads((src/'Library.json').read_text(encoding='utf8'))
bpy.ops.wm.open_mainfile(filepath=str(src/lib['library']))
sc=bpy.context.scene;rig=bpy.data.objects['AW5_Rig'];cam=sc.camera
cast=['Display','Crown','Accent','Old','New','V9']
hands=bpy.data.objects['SK_AW5_V9']
def read(group,key,n,dtype='f'):
    dst=np.empty(len(group)*n,dtype=dtype)
    group.foreach_get(key,dst)
    return dst.reshape(-1,n)
if 'backdrop' in sys.argv:
    for o in list(sc.objects):
        if o.parent==rig and o.type=='MESH':o.hide_render=True
    sc.frame_set(next(e['start'] for e in lib['entries'] if e['id']=='AW5_aim_offset_p0'))
    sc.render.resolution_x=2560;sc.render.resolution_y=1440;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG';sc.render.filepath=str(w/'atrium.png')
    cam.data.lens=21;cam.data.dof.use_dof=False
    sc.render.engine='CYCLES';sc.cycles.samples=9;sc.cycles.use_denoising=True
    sc.cycles.device='GPU'
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX';prefs.get_devices()
    for dev in prefs.devices:dev.use=dev.type=='OPTIX'
    sc.cycles.denoiser='OPTIX'
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
entries=[dict(e) for e in lib['entries']]
rt=lib['total_samples']+1
ad=rig.animation_data
base=next(e for e in entries if e['id']=='AW5_aim_offset_p0')
mix=ad.nla_tracks.new();mix.name='Layer audition'
for e in lib['entries']:
    if not e.get('delta_action'):continue
    a=ad.nla_tracks[0].strips.new('Base_'+str(rt),rt,bpy.data.actions[base['id']])
    a.extrapolation='NOTHING';a.frame_end=rt+e['samples']-1
    st=mix.strips.new(e['delta_action'],rt,bpy.data.actions[e['delta_action']])
    st.extrapolation='NOTHING';st.blend_type='COMBINE';st.influence=1.
    entries.append(dict(e,id=e['delta_action'],start=rt,end=rt+e['samples']-1,preview_layer=True))
    rt+=e['samples']
sc.frame_end=rt-1
(w/'cuts.json').write_text(json.dumps(entries,ensure_ascii=False),encoding='utf8')
print('Roll',rt-1,len(entries),'lens',cam.data.lens,'clip',cam.data.clip_start,flush=True)
rig.data.pose_position='REST';sc.frame_set(1)
for key in cast:
    ob=bpy.data.objects['SK_AW5_'+key]
    me=ob.data;me.calc_loop_triangles()
    tri=read(me.loop_triangles,'loops',3,'i');vi=read(me.loops,'vertex_index',1,'i').ravel()
    co=read(me.vertices,'co',3);norm=read(me.corner_normals,'vector',3)
    mids=read(me.loop_triangles,'material_index',1,'i').ravel()
    uv=read(me.uv_layers.active.data,'uv',2) if me.uv_layers.active else np.zeros((len(vi),2),'f')
    ma=[m.name if m else '' for m in me.materials]
    print(key,co.shape,tri.shape,co.min(0),co.max(0),ma[:15],list(ob.modifiers.keys()),flush=True)
    np.savez(w/(key+'.npz'),co=co,vi=vi,tri=tri,norm=norm,uv=uv,mid=mids,ma=ma)
rig.data.pose_position='POSE'
if 'mesh' in sys.argv:sys.exit(0)
deps=bpy.context.evaluated_depsgraph_get()
rows=rt-1
surf=np.lib.format.open_memmap(w/'hands.npy',mode='w+',dtype='f',shape=(rows,len(hands.data.vertices),3))
trans=np.zeros((rows,6,4,4),'f')
bones=[rig.data.bones[name].matrix_local.inverted() for name in cast[:-1]]
for e in entries:
    constant=e['neutral'] or e['mode']=='pose'
    for f in range(e['start']-1,e['end']):
        if constant and f>e['start']-1:
            surf[f]=surf[e['start']-1];trans[f]=trans[e['start']-1];continue
        sc.frame_set(f+1)
        me=hands.evaluated_get(deps).data
        me.vertices.foreach_get('co',surf[f].ravel())
        ev=rig.evaluated_get(deps)
        for i,n in enumerate(cast[:-1]):trans[f,i]=ev.pose.bones[n].matrix@bones[i]
        trans[f,5]=cam.evaluated_get(deps).matrix_world
    print(e['id'],e['end'],round(time.time()-t0,2),flush=True)
surf.flush();np.save(w/'poses.npy',trans)
print('Baked',rows,time.time()-t0)
