from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Matrix
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
de='--de' in sys.argv
root=job/'Export'
if de:job=job/'DE13';root=root/'DE13'
arm=np.load(job/'rig.npz')
names=arm['names'].tolist();parents=arm['parents'].tolist()
mesh=np.load(job/'Mesh.npz');basis=np.load(job/'Basis.npz')
def create_rig(label):
    data=bpy.data.armatures.new(label)
    rig=bpy.data.objects.new(label,data);bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    cache={}
    for n,rest in zip(names,arm['rest']):
        b=data.edit_bones.new(n)
        m=rest.copy();m[:3,3]*=.01
        b.head=(0.,0.,0.);b.tail=(0.,.02,0.)
        b.matrix=Matrix(m);b.length=.022;cache[n]=b
    for n,p in zip(names,parents):
        if p:cache[n].parent=cache[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    for b in rig.pose.bones:b.rotation_mode='QUATERNION'
    return rig
def make_mesh(rig,side):
    co=mesh['co'].copy();w=mesh['weight'];f=mesh['faces'];uv=mesh['uv'].reshape(-1,3,2);mat=mesh['material'];armcount=int(mesh['arm_count'])
    if side!='Single':
        co[:armcount]=mesh['raw']
        choose=np.ones(len(co),bool);choose[:armcount]=mesh['right']==(side=='r')
        keep=choose[f].all(1)&(mat!=7)
        f=f[keep];uv=uv[keep];mat=mat[keep]
        sel=np.unique(f);idx=np.zeros(len(co),int);idx[sel]=np.arange(len(sel))
        f=idx[f];co=co[sel];w=w[sel]
    geo=bpy.data.meshes.new(('DE50X' if de else 'Nightjar'));skin=bpy.data.objects.new(('DE50X' if de else 'Nightjar'),geo);bpy.context.collection.objects.link(skin)
    geo.from_pydata((co*.01).tolist(),[],f.tolist())
    geo.update()
    uv0=geo.uv_layers.new(name='UV0')
    uv0.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel())
    for key in mesh['slots'].tolist()[:int(mat.max()+1)]:
        geo.materials.append(bpy.data.materials.new(key))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mat,dtype='i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    geo.set_sharp_from_angle(angle=0.74)
    for i,name in enumerate(names):
        ids=np.where(w[:,i]>.00001)[0]
        if not len(ids):continue
        group=skin.vertex_groups.new(name=name)
        if np.all(w[ids,i]>.99999):group.add(ids.tolist(),1.,'REPLACE')
        else:
            for k in ids:group.add([int(k)],float(w[k,i]),'REPLACE')
    skin.parent=rig
    mod=skin.modifiers.new('Manny','ARMATURE');mod.object=rig
    if side=='Single':
        skin.shape_key_add(name='Basis')
        for i,d in enumerate(basis['shapes']):
            shape=skin.shape_key_add(name=('DEContact%02d' if de else 'N9Contact%02d')%i,from_mix=False)
            pts=np.array(co,'f');pts[:armcount]+=d
            shape.data.foreach_set('co',np.ascontiguousarray(pts*.01,dtype='f').ravel());shape.value=0.
    skin.select_set(True)
    return skin
def make_clip(label,rig,clip):
    vals=clip['channels'];fps=int(clip['fps']);count=len(vals)
    sc=bpy.context.scene;sc.render.fps=fps;sc.render.fps_base=1.
    sc.frame_start=0;sc.frame_end=count-1
    a=bpy.data.actions.new(label)
    ad=rig.animation_data_create()
    slot=a.slots.new(id_type='OBJECT',name=rig.name);ad.action=a;ad.action_slot=slot
    bag=a.layers.new(('DE50X' if de else 'Nightjar')).strips.new(type='KEYFRAME').channelbag(slot,ensure=True)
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
def export(side):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder=root/side;(folder/'Animations').mkdir(exist_ok=True,parents=True)
    stem='DE50' if de else 'N9' if side=='Single' else 'Dual_N9_'+side
    name='SK_'+stem+('_Manny' if side=='Single' else '')
    rig=create_rig(name);skin=make_mesh(rig,side)
    args=dict(axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False)
    if '--equip-only' not in sys.argv:bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),object_types={'ARMATURE','MESH'},bake_anim=False,**args)
    skin.select_set(False)
    extra='--equip-only' in sys.argv
    clips=json.loads((folder/'Motion.json').read_text())['animations'] if extra else {}
    for fn in sorted((job/side).glob('equip_empty.npz' if extra else '*.npz')):
        key='A_'+stem+'_'+fn.stem
        clips[key]=make_clip(key,rig,np.load(fn))
        bpy.ops.export_scene.fbx(filepath=str(folder/'Animations'/(key+'.fbx')),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**args)
        print('BAKED',key,flush=True)
    (folder/'Motion.json').write_text(json.dumps(dict(mesh=name,animations=clips),separators=(',',':')))
for side in (('Single',) if de else ('Single','r','l')):export(side)
