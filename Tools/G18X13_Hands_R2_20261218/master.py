from pathlib import Path
import os,bpy,numpy as np,sys,json
from mathutils import Matrix
tool=Path(__file__).resolve().parent
job=tool.parents[1]/'Work'/tool.name;old=job.parent/'G18X13_20261218'
names=np.load(old/'rig.npz')['names'].tolist()
skin=np.load(job/'geometry2.npz')
right=np.load(job.parent/'PistolFamily_20261217/M1911/Mesh.npz')['right']
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    a.use_fake_user=True
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new('X13').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    t=np.arange(count)
    for i,n in enumerate(names):
        bone=rig.pose.bones[n]
        for j,y in enumerate(vals[:,i].T):
            xx=t if np.ptp(y)>1.e-7 else np.array([0,count-1])
            fc=bag.fcurves.new(bone.path_from_id('location' if j<3 else 'rotation_quaternion'),index=j if j<3 else j-3)
            pts=fc.keyframe_points;pts.add(len(xx))
            pts.foreach_set('co',np.array([xx,y[xx]],dtype='f').T.copy().ravel())
            for point in pts:point.interpolation='LINEAR'
            fc.update()
        if 'scales' in clip and clip['scales'][:,i].min()<1:
            for axis in range(3):
                fc=bag.fcurves.new(bone.path_from_id('scale'),index=axis)
                pts=fc.keyframe_points;pts.add(count)
                pts.foreach_set('co',np.array([t,clip['scales'][:,i]],dtype='f').T.copy().ravel())
                for point in pts:point.interpolation='CONSTANT'
                fc.update()
    sc.frame_set(0)
    return dict(fps=fps,frames=count,weights=clip['weights'].round(6).tolist() if clip['weights'].size and abs(clip['weights']).max()>.00001 else [])



def edit(side):
    folder=old/'Export'/side
    file=folder/('G18_X13_'+side+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(file),load_ui=False)
    scene=bpy.context.scene
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    arm=bpy.data.objects['G18_V9']
    select=np.flatnonzero(right==(side=='r')) if side in 'lr' else np.arange(len(right))
    v=skin['G18_V9_co'][select]*.01
    if len(v)!=len(arm.data.vertices):raise RuntimeError('V9 side count')
    arm.data.vertices.foreach_set('co',np.ascontiguousarray(v,'f').ravel())
    wt=skin['G18_V9_wt'][select]
    arm.vertex_groups.clear()
    for j,n in enumerate(names):
        ix=np.flatnonzero(wt[:,j]>.000001)
        if not len(ix):continue
        group=arm.vertex_groups.new(name=n)
        for i in ix:group.add([int(i)],float(wt[i,j]),'REPLACE')
    arm.data.update()
    rig.animation_data_clear()
    for a in list(bpy.data.actions):bpy.data.actions.remove(a)
    prefix='A_Dual_G18_'+side+'_' if side in 'lr' else 'A_G18_'
    for path in sorted((job/side).glob('*.npz')):
        with np.load(path) as data:
            take=make_clip(prefix+path.stem,rig,dict(data))
    a=bpy.data.actions[prefix+'reload']
    scene.render.fps=60;scene.frame_end=int(a.frame_range[1]);rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0];scene.frame_set(36)
    rig['revision']='G18 / X13 Auto / V9 Hands R2'
    arm['correction']='V9 carpal band and thenar weights. Topology and UVs preserved.'
    rig['motion']='Direct local MDL + G18 contact retarget. See joints.json.'
    scene.render.fps_base=1.;scene.render.resolution_percentage=100
    bpy.context.preferences.filepaths.save_version=0
    out=job/('G18_V9_R2_'+side+'.blend')
    bpy.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    print('Master',side,len(bpy.data.actions),flush=True)
for side in (sys.argv[sys.argv.index('--')+1:] or ['Single','Left','l','r']):edit(side)
