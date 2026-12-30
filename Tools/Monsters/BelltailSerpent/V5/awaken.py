"""V5 entry to the common guard. Author under standalone Python, then export in background Blender."""
from pathlib import Path
import os,sys,json
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from author import paths,sha,save,PREFIX

BATCH='CombatAlignment_20261230'
DEST=paths.BASE/BATCH
OUT=paths.RECEIPT.parent/BATCH
STUDIO=DEST/'Rig/Belltail_Awaken_V5.blend'
SAMPLES=DEST/'Samples'
CLIPS=DEST/'FBX/Animations'

def export():
    import bpy,numpy as np,blender_io as io
    bpy.ops.wm.open_mainfile(filepath=str(paths.RIG))
    bpy.context.preferences.filepaths.save_version=0
    arm=bpy.data.objects['Armature']
    scene=bpy.context.scene
    scene.render.fps=60
    scene.frame_start=0
    spec=json.loads((SAMPLES/paths.CONTRACT).read_bytes())
    for clip in spec['clips']:
        name=clip['name']
        raw=np.load(SAMPLES/(name+'.npz'))
        q,loc=raw['q'],raw['loc']
        action=bpy.data.actions.new(name)
        action.use_fake_user=True
        slot=action.slots.new('OBJECT',arm.name)
        bag=action.layers.new('Motion').strips.new(type='KEYFRAME').channelbags.new(slot)
        guards=[]
        for j,bone in enumerate(arm.pose.bones):
            bone.rotation_mode='QUATERNION'
            for i in range(4):
                fc=io.curve(bag,bone.path_from_id('rotation_quaternion'),i,q[:,j,i])
                guards.append((fc,float(i==0)))
            if j in (0,1):
                for i in range(3):
                    fc=io.curve(bag,bone.path_from_id('location'),i,loc[:,i] if j else loc[:,i]*0)
                    guards.append((fc,0.))
        for label,frame in clip['event_frames'].items():
            action.pose_markers.new(label).frame=frame
        # FBX needs the original mesh bind as default transform, outside the action.
        for fc,x in guards:fc.keyframe_points.insert(-1,x)
        io.bind(arm,action)
        scene.frame_end=len(q)-1
        scene.frame_set(-1)
        io.save_fbx(arm,CLIPS/clip['fbx'])
        for fc,x in guards:
            fc.keyframe_points.remove(fc.keyframe_points[0])
            fc.keyframe_points[0].interpolation='LINEAR'
            fc.update()
        scene.frame_set(0)
    io.bind(arm,bpy.data.actions[spec['clips'][0]['name']])
    scene.frame_end=spec['clips'][0]['intervals']
    scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(STUDIO))
    save(CLIPS/paths.CONTRACT,spec)
    files=[STUDIO,CLIPS/paths.CONTRACT,*[CLIPS/item['fbx'] for item in spec['clips']]]
    tools=[Path(__file__),HERE/'heavy.py',HERE/'flow.py',HERE/'import_awaken.py',
           HERE.parent/'V2'/'blender_io.py',HERE.parent/'V2'/'solve.py']
    save(OUT/'exports.json',dict(batch=BATCH,rig=str(paths.RIG),
         files={p.relative_to(DEST).as_posix():sha(p) for p in files},
         tools={p.name:sha(p) for p in tools}))

if __name__=='__main__':
    for folder in (SAMPLES,CLIPS,STUDIO.parent,OUT):folder.mkdir(exist_ok=True,parents=True)
    if sys.argv[-1]=='bake':
        os.environ['NUMBA_CACHE_DIR']=str(OUT/'NumbaCache')
        import numpy as np
        from heavy import G,GUARD,mix
        from flow import rig
        from choreography import Y,P,R,AY,AP,AR,J,PIN,LIFT,T,S,rise,beat
        from author import PREV
        src=PREV/'A_Belltail_Awaken.npz'
        raw=np.load(src)
        v=raw['angles'].copy()
        f=np.arange(len(v))
        # Keep the eye opening, hiss, vertical startle and single bronze
        # catch. Begin unwinding the broad coils during the airborne arc.
        for sl in (AY,AP,AR):
            w=rise(f[:,None]-5*S,92 if sl==AY else 107,145)
            v[:,sl]=mix(v[:,sl],G[sl],w)
        for sl in (Y,P,R):
            w=rise(f[:,None]-3*(1.-T),108,146)
            v[:,sl]=mix(v[:,sl],G[sl],w)
        v[:,Y]+=beat(f[:,None]-2*T,106,118,120,144)*T*7.
        v[:,AR]+=beat(f[:,None]-5*S,108,117,119,142)*np.sin(S*np.pi)*6.
        v[:,:3]=mix(v[:,:3],G[:3],rise(f,109,148)[:,None])
        for i in (J,LIFT):v[:,i]=mix(v[:,i],G[i],rise(f,109,149))
        v[:,PIN]=0.
        delay=v.copy()
        rig.inertia(delay,False)
        v[:,AR]-=delay[:,AR]-v[:,AR]
        result=rig.solve(v,v[0],G)
        for key in result:result[key][:92]=raw[key][:92]
        name=PREFIX+'Awaken'
        np.savez(SAMPLES/(name+'.npz'),**result)
        save(SAMPLES/paths.CONTRACT,dict(version='V5 entry',fps=60,root_motion=False,
            sources={str(p.relative_to(paths.BASE)):sha(p) for p in [src,GUARD]},
            clips=[dict(name=name,intervals=len(v)-1,loop=False,fbx=name+'.fbx',
                        event_frames=dict(startle=45,release=92,bronze=108,guard=150))]))
    elif sys.argv[-1]=='export':export()
    else:raise ValueError('bake | export')
