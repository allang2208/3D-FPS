"""Rebake the independent V5 armature action and produce signed target locations for every host."""
import bpy,sys,os,json,hashlib
from pathlib import Path
import numpy as np
from mathutils import Matrix
root=Path.cwd().resolve()
allowed=Path(bpy.app.binary_path).resolve().parent
spec=json.loads((root/'pose.json').read_bytes())
src=root/spec['source']
def need(test,n):
    if not test:raise RuntimeError(str(n))
observed=set()
blocked=[]
def guard(ev,args):
    if ev in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(ev)
    if ev=='open' and isinstance(args[0],(bytes,str)):
        q=Path(os.fsdecode(args[0])).resolve()
        if q.is_relative_to(root):observed.add(q.relative_to(root).as_posix())
        elif not q.is_relative_to(allowed):blocked.append(str(q));raise RuntimeError(q)
sys.addaudithook(guard)
bpy.context.preferences.filepaths.save_version=0
bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
if hasattr(bpy.context.preferences.filepaths,'file_preview_type'):bpy.context.preferences.filepaths.file_preview_type='NONE'
for ob in list(bpy.data.objects):bpy.data.objects.remove(ob,do_unlink=True)
need(src.resolve()==src and src.is_relative_to(root),src)
need(hashlib.sha256(src.read_bytes()).hexdigest()==spec['source_sha256'],src)
# Armature object and its own animation only. Do not ask Blender for the demonstration skin or its old material paths.
with bpy.data.libraries.load(str(src),link=False)as (old,new):
    need('FrostArms_NativeReference'in old.objects,src)
    new.objects=['FrostArms_NativeReference']
rig,=new.objects
bpy.context.scene.collection.objects.link(rig)
need(all(Path(bpy.path.abspath(lib.filepath)).resolve()==src for lib in bpy.data.libraries),[lib.filepath for lib in bpy.data.libraries])
need(not rig.animation_data.action.library and not rig.data.library,'linked rig')
need(not any(ob.library for ob in bpy.data.objects)and not any(i.source=='FILE'for i in bpy.data.images),
    ([lib.filepath for lib in bpy.data.libraries],[i.name for i in bpy.data.images if i.source=='FILE'],[o.name for o in bpy.data.objects if o.library]))
scene=bpy.context.scene
scene.frame_start,scene.frame_end=0,600
scene.render.fps=60;scene.render.fps_base=1
act=rig.animation_data.action
need(act.name=='Kubold_Upgraded_Expressive_V5' and list(act.frame_range)==[0.,600.],act.name)
names=[b.name for b in rig.data.bones]
need(len(names)==103,names)
tracks=np.empty((601,len(names),4,4),dtype='<f4')
for t in range(601):
    scene.frame_set(t)
    tracks[t]=np.array([rig.matrix_world@rig.pose.bones[b].matrix for b in names],dtype='<f4')
need(np.isfinite(tracks).all(),src)
frame0=spec['source_basis']
wpn=tracks[:,names.index('WPN_root')].astype('d')
need(np.abs(wpn[0]-frame0['wpn']).max()<1e-6,'weapon frame')
# Convert the imported WPN frame to the authored sword reference frame, using the FSG modular grip.
shaft=wpn@np.linalg.inv(np.array(frame0['wpn']))@np.array(frame0['blade'])
need(np.abs(np.linalg.det(shaft[:,:3,:3])-1).max()<1e-4,'non-unit weapon frame')
def hx(z):return hashlib.sha256(np.ascontiguousarray(z).tobytes()).hexdigest()
results={}
hands=np.stack([tracks[:,names.index('hand_'+side),:3,3]for side in ('r','l')],axis=1).astype('d')
zero=np.array([frame0['blade_contacts']['hand_'+s] for s in ('r','l')])
relative=((hands-shaft[:,None,:3,3])@shaft[:,:3,:3])
need(np.abs(relative[0]-zero).max()<1e-6,'reference contacts')
for g,s in spec['hosts'].items():
    registered=json.loads((root/s['name']).read_bytes())
    need(hashlib.sha256((root/s['name']).read_bytes()).hexdigest()==s['hash'],g)
    fit=registered.get('idle_hand_fit',{})
    delta=np.array([fit.get(side+'_offset_cm',[0.,0.,0.])for side in ('right','left')],dtype='d')*np.array([.01,-.01,.01])
    need(set(fit.get('digits',{}))<=set(names),g)
    for grip in ('Standard','LongGrip'):
        offset=delta.copy()
        if grip=='LongGrip':
            offset[1,2]-=.028
        targets=hands+np.einsum('tij,sj->tsi',shaft[:,:3,:3],offset)
        recovered=np.einsum('tij,tsi->tsj',shaft[:,:3,:3],targets-hands)
        error=float(abs(recovered-offset).max()*100.)
        need(error<.0001,g)
        label=g+'_'+grip
        path=root/(label+'.npz')
        with path.open('xb')as f:np.savez_compressed(f,targets_m=targets,shaft_world=shaft,offset_m=offset,fps=60)
        with np.load(path,allow_pickle=False)as z:need(np.array_equal(z['targets_m'],targets),path)
        results[label]=dict(frames=len(targets),targets=hx(targets),digits=len(fit.get('digits',{})),max_error_cm=error,
                            offset_m=offset.tolist(),reference=zero.tolist())
with (root/'IdleV5.npz').open('xb')as f:np.savez_compressed(f,names=np.array(names),matrices=tracks,fps=60)
with np.load(root/'IdleV5.npz',allow_pickle=False)as z:need(hx(z['matrices'])==hx(tracks),'rig')
need(not blocked,blocked)
with (root/'idle.json').open('x',encoding='utf8')as f:json.dump(dict(source=spec['source_sha256'],rig=hx(tracks),frames=601,
        fps=60,bones=len(names),hosts=results,reads=sorted(observed),blocked=blocked),f,indent=1)
