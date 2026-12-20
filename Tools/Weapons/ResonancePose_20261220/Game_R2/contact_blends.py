"""Authoring rigs use the installed data in WPN_root coordinates. Durations are normalized to the contact arc."""
import bpy,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));sys.dont_write_bytecode=True
from kin import *
from mathutils import Matrix,Vector
dst=batch/'Source/Blender'
dst.mkdir(exist_ok=True)
D=np.diag([-1.,1.,1.])
def into(T):
    M=np.eye(4);M[:3,:3]=D@T[:3,:3]@D;M[:3,3]=D@T[:3,3]*.001
    return Matrix(M.tolist())
def geometry(name,p,t,color):
    m=bpy.data.meshes.new(name)
    m.from_pydata((p@D*.001).tolist(),[],t[:,::-1].tolist());m.update()
    ob=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(ob);ob.color=(*color,1.)
    mat=bpy.data.materials.new(name);mat.diffuse_color=(*color,1.);ob.data.materials.append(mat)
    return ob
def one(n,meta):
    file=dst/(n+'_ContactR2.blend')
    if file.exists() and n not in ('super90_0','m870_0'):return
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
    scene.render.fps=60;scene.frame_start=1;scene.frame_end=51
    scene['description']='Normalized grip, open, clear and return. Actual source animation clocks live in the UE profiles.'
    scene['definition']=meta['weapon'];scene['body']=meta['body'];scene['socket']=meta['bone']
    bpy.context.preferences.filepaths.save_version=0
    doc=np.load(batch/'Source/Contacts'/(n+'.npz'))
    R,t=grip_frame(n)
    orig,fi=raw(work/n/'grip.bin')
    adjusted,fi=shape_in_frame(n)
    q,idx,rev=np.unique(adjusted.round(4),axis=0,return_index=True,return_inverse=True)
    grip=geometry('01 • Resonance / contact proxy',q@R.T+t,rev.ravel()[fi],(.85,.42,.12))
    grip['UE_model']=meta['grip']
    grip.hide_select=True
    center=q.mean(0)
    refv,reft=raw(work/n/'body.bin')
    v,f=trim((refv-t)@R,reft,[-75,-14,-88],[75,347,108])
    guide=geometry('02 • Receiver guide',v@R.T+t,f,(.26,.33,.42));guide.hide_select=True
    H=Hand(n)
    armdata=bpy.data.armatures.new('Grip / WPN frame')
    rig=bpy.data.objects.new('03 • Left wrist and digits',armdata)
    scene.collection.objects.link(rig);bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    armdata.display_type='STICK';rig.show_in_front=True
    rest=np.linalg.inv(H.B)
    bpy.ops.object.mode_set(mode='EDIT')
    edits=[]
    for i,label in enumerate(names):
        b=armdata.edit_bones.new(label);m=into(rest[i]);b.head=m.translation
        children=np.where(parent==i)[0]
        if not i:b.tail=into(rest[6]).translation
        elif len(children):b.tail=into(rest[children[0]]).translation
        else:b.tail=b.head+(b.head-edits[parent[i]].head).normalized()*.017
        if parent[i]>=0:b.parent=edits[parent[i]]
        b.align_roll(m.to_3x3().col[2]);b.use_connect=False;edits.append(b)
    bpy.ops.object.mode_set(mode='OBJECT')
    bind=[armdata.bones[k].matrix_local.copy() for k in names]
    obj=geometry('04 • Glove, weighted',H.v,H.f,(.21,.56,.58))
    obj.data.polygons.foreach_set('use_smooth',np.ones(len(obj.data.polygons),bool))
    for i,label in enumerate(names):
        vg=obj.vertex_groups.new(name=label)
        for v in np.flatnonzero(H.W[:,i]>.000001):vg.add([int(v)],float(H.W[v,i]),'REPLACE')
    am=obj.modifiers.new('Skin','ARMATURE');am.object=rig;am.use_deform_preserve_volume=False
    times=[1,4,7,10,13,17,20,24]
    qprev={}
    for frame,index in list(zip(times,range(8)))+list(zip([51-k for k in times[::-1]],range(7,-1,-1))):
        target=doc['frames'][index];m=[into(target[i])@into(rest[i]).inverted()@bind[i] for i in range(len(names))]
        for i,label in enumerate(names):
            pb=rig.pose.bones[label];j=parent[i]
            b0=bind[j].inverted()@bind[i] if j>=0 else bind[i]
            b1=m[j].inverted()@m[i] if j>=0 else m[i]
            pb.rotation_mode='QUATERNION';pb.matrix_basis=b0.inverted()@b1
            q=pb.rotation_quaternion.copy()
            if label in qprev and qprev[label].dot(q)<0:q.negate();pb.rotation_quaternion=q
            qprev[label]=q
            if not i:pb.keyframe_insert(data_path='location',frame=frame)
            pb.keyframe_insert(data_path='rotation_quaternion',frame=frame)
    scene.frame_set(1);rig.select_set(False)
    for t0,label in [(1,'Hold'),(10,'Uncurl'),(24,'Clear'),(27,'Approach'),(41,'Insert'),(50,'Hold')]:
        scene.timeline_markers.new(label,frame=t0)
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            a=area.spaces.active;a.clip_start=.0004;a.clip_end=120.;a.shading.color_type='OBJECT';a.overlay.show_overlays=False
            a.region_3d.view_distance=.24
            a.region_3d.view_location=Vector(D@(R@[31.,175.,-55.]+t)*.001)
            a.region_3d.view_rotation=Vector(-D@R@np.array([-.92,-.33,-.34])).to_track_quat('-Z','Y')
            a.region_3d.view_perspective='ORTHO'
    bpy.ops.wm.save_as_mainfile(filepath=str(file),compress=True,relative_remap=True)
for n,d in plan.items():one(n,d)
