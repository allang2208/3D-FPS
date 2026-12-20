"""Portable RSh single-hand inspection source, five real front attachments, one animated rig."""
from pathlib import Path
import bpy,sys,os,json
import numpy as np
from mathutils import Matrix
T=Path(__file__).resolve().parent;P=T.parents[1];S=P/'SourceAssets';D=P/'Work'/T.name
art=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'SourceAssets/Weapons'/T.name
root=S/'RSH12Foregrips20261004'
rigdata=dict(np.load(D/'rig.npz'));names=rigdata['names'].tolist();parents=rigdata['pa']
body=S/'RSH12Speedloader20261003/Single/RSH12_single_Editable.blend'
bpy.ops.wm.open_mainfile(filepath=str(body),load_ui=False)
bpy.context.preferences.filepaths.save_version=0
sc=bpy.context.scene;sc.render.fps=60;sc.render.fps_base=1.;sc.frame_start=1
rig=next(o for o in sc.objects if o.type=='ARMATURE')
rig.animation_data_clear();rig.data.pose_position='POSE'
for pb in rig.pose.bones:pb.rotation_mode='QUATERNION';pb.matrix_basis=Matrix.Identity(4)
track=rig.animation_data_create().nla_tracks.new();track.name='RSh-12  |  support release'
parts=json.loads((root/'models.json').read_text())['parts']
def to_actor(x):
    loc=np.linalg.inv(x[...,parents,:,:])@x
    loc[...,parents<0,:,:]=x[...,parents<0,:,:];return loc
bindinv=np.linalg.inv(to_actor(rigdata['rest']))
def curves(target,name):
    a=bpy.data.actions.new(name);a.use_fake_user=True
    slot=a.slots.new(id_type=target.id_type,name=target.name)
    bag=a.layers.new('RSH12').strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
    return a,slot,bag
def write(bag,path,idx,t,x,fixed=False):
    f=bag.fcurves.new(path,index=idx);pts=f.keyframe_points;pts.add(len(t))
    pts.foreach_set('co',np.stack([t,x],axis=1).astype('f').ravel())
    for pt in pts:pt.interpolation='CONSTANT' if fixed else 'LINEAR'
    f.update()
sc.timeline_markers.clear()
clips={};starts=[];models=[];start=1
for key,meta in parts.items():
    fam=meta['family']
    data=np.load(D/('take_'+fam+'.npz'))
    if fam not in clips:
        poses=data['p'];m=bindinv@to_actor(poses);count=len(m)
        vals=np.empty((count,len(names),10),'f')
        for j in range(len(names)):
            old=None
            for i in range(count):
                loc,q,scale=Matrix(m[i,j]).decompose()
                if old and q.dot(old)<0:q.negate()
                vals[i,j]=[*loc,*q,*scale];old=q
        a,slot,bag=curves(rig,'RSH12_Inspect_'+fam)
        for j,n in enumerate(names):
            pb=rig.pose.bones[n]
            for k,y in enumerate(vals[:,j].T):
                path,idx=('location',k) if k<3 else ('rotation_quaternion',k-3) if k<7 else ('scale',k-7)
                t=np.arange(count) if np.ptp(y)>1.e-7 else np.array([0,count-1])
                write(bag,pb.path_from_id(path),idx,t,y[t])
        clips[fam]=(a,slot,count)
    a,slot,count=clips[fam];end=start+count-1
    st=track.strips.new(key,start,a);st.action_slot=slot;st.blend_type='REPLACE'
    st.extrapolation='HOLD_FORWARD';st.action_frame_start=0;st.action_frame_end=count-1;st.frame_start=start;st.frame_end=end
    st.scale=1.;st.use_auto_blend=False;st.blend_in=0;st.blend_out=0
    sc.timeline_markers.new(key,frame=start)
    starts.append(start)
    objname='SM_RSH12_'+key
    with bpy.data.libraries.load(str(root/'Exports'/(objname+'_Editable.blend')),link=False) as (sources,targets):
        targets.objects=[objname]
    grip=targets.objects[0]
    sc.collection.objects.link(grip)
    attach=Matrix(rigdata['alignment'])@Matrix(meta['mount'])@grip.matrix_world.copy()
    grip.parent=None
    con=grip.constraints.new('CHILD_OF');con.target=rig;con.subtarget='WPN_root';con.inverse_matrix=Matrix.Identity(4)
    grip.matrix_basis=attach;grip.hide_set(False)
    models.append(grip);start=end+19
for i,ob in enumerate(models):
    a,slot,bag=curves(ob,'Show_'+ob.name)
    for path in ['hide_render','hide_viewport']:
        write(bag,path,0,starts,[int(i!=k)for k in range(len(starts))],True)
    ad=ob.animation_data_create();ad.action=a;ad.action_slot=slot
cam=bpy.data.objects.new('RSH12 | Hip 75',bpy.data.cameras.new('75 deg vertical'))
cam.data.sensor_fit='HORIZONTAL';cam.data.sensor_width=36.
cam.data.lens=18./(np.tan(np.deg2rad(37.5))*16/9);cam.data.clip_start=.04;cam.data.clip_end=5.
cam.matrix_world=Matrix(((-1,0,0,.032),(0,0,1,.010),(0,1,0,.070),(0,0,0,1)))
sc.collection.objects.link(cam);sc.camera=cam
sc.frame_end=end;sc.render.resolution_x=1920;sc.render.resolution_y=1080;sc.render.resolution_percentage=100
sc.frame_set(1);bpy.context.view_layer.update()
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            sp=area.spaces.active;sp.overlay.show_overlays=False;sp.region_3d.view_perspective='CAMERA'
            sp.shading.type='SOLID';sp.shading.color_type='MATERIAL'
sc['Inspection']='RSh-12, only single inspection left support chain. 60 Hz / 299 samples each. No gameplay tests.'
sc['Grip frames']=json.dumps(dict(zip(parts,starts)))
bpy.ops.wm.save_as_mainfile(filepath=str(art/'RSH12_InspectRelease_Editable.blend'),compress=True)
print('SAVED',len(models),'grips',len(clips),'actions')
