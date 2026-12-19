from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Matrix
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
root=job/'Export'

n9=job.parent/'PistolFamily_20261217'/'M1911'
mesh=dict(np.load(n9/'Mesh.npz'))
arm=np.load(job/'rig.npz');names=arm['names'].tolist()
rn=np.load(n9/'rig.npz')['names'].tolist()
de=False
def v9(rig,side):
    co=mesh['raw'];w=mesh['weight'][:len(co)];f=mesh['faces'];uv=mesh['uv'].reshape(-1,3,2);mat=mesh['material']
    ok=(f<len(co)).all(1)&(mat<3)
    f=f[ok];uv=uv[ok];mat=mat[ok]
    if side in ('r','l'):
        keep=(mesh['right'][f]==(side=='r')).all(1)
        f=f[keep];uv=uv[keep];mat=mat[keep]
    sel=np.unique(f);idx=np.zeros(len(co),int);idx[sel]=np.arange(len(sel))
    f=idx[f];co=co[sel];w=w[sel]
    geo=bpy.data.meshes.new('G18_V9');skin=bpy.data.objects.new('G18_V9',geo);bpy.context.collection.objects.link(skin)
    geo.from_pydata((co*.01).tolist(),[],f.tolist())
    geo.update()
    uv0=geo.uv_layers.new(name='UV0')
    uv0.data.foreach_set('uv',np.ascontiguousarray(uv,dtype='f').ravel())
    for key in mesh['slots'].tolist()[:int(mat.max()+1)]:
        geo.materials.append(bpy.data.materials.new(key.replace('M_N9_', 'M_G18_V9_')))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mat,dtype='i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    geo.set_sharp_from_angle(angle=0.74)
    for i,name in enumerate(rn):
        ids=np.where(w[:,i]>.00001)[0]
        if not len(ids):continue
        group=skin.vertex_groups.new(name=name)
        if np.all(w[ids,i]>.99999):group.add(ids.tolist(),1.,'REPLACE')
        else:
            for k in ids:group.add([int(k)],float(w[k,i]),'REPLACE')
    skin.parent=rig
    mod=skin.modifiers.new('Manny','ARMATURE');mod.object=rig

    skin.select_set(True)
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


def export(side):
    source=here.parents[1]/'SourceAssets/G18Integration20260929'
    dual=side in ('r','l')
    fn=source/(('Dual/'+side+'/G18_'+side) if dual else 'Single/G18_single')
    bpy.ops.wm.open_mainfile(filepath=str(fn)+'_Editable.blend',load_ui=False)
    sc=bpy.context.scene
    rig=next(o for o in sc.objects if o.type=='ARMATURE')
    rig.animation_data_clear()
    for a in list(bpy.data.actions):bpy.data.actions.remove(a)
    for o in list(sc.objects):
        if 'BareArms' in o.name:bpy.data.objects.remove(o,do_unlink=True)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True);bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    edits=rig.data.edit_bones;primary=edits['WPN_SOCKET_Magazine']
    b=edits.new('X13_MagazineB');b.head=primary.head;b.tail=primary.tail;b.roll=primary.roll;b.parent=primary.parent
    bpy.ops.object.mode_set(mode='OBJECT')
    for bone in rig.pose.bones:bone.matrix_basis=Matrix.Identity(4);bone.rotation_mode='QUATERNION'
    ob=bpy.data.objects['G18_G18_mag']
    spare=ob.copy();spare.data=ob.data.copy();spare.name='G18_Reserve';bpy.context.collection.objects.link(spare)
    spare.vertex_groups.clear();spare.vertex_groups.new(name='X13_MagazineB').add(list(range(len(spare.data.vertices))),1.,'REPLACE')
    spare.data.materials.clear();spare.data.materials.append(bpy.data.materials.new('M_G18_ReserveMagazine'))
    v9(rig,side)
    for ob in sc.objects:
        if ob.type=='MESH':ob.select_set(True)
    folder=root/side;(folder/'Animations').mkdir(exist_ok=True,parents=True)
    stem='Dual_G18_'+side if dual else 'G18'
    name=rig.name
    args=dict(axis_forward='-Y',axis_up='Z',add_leaf_bones=False,use_selection=True,mesh_smooth_type='FACE',use_mesh_modifiers=False,path_mode='STRIP',embed_textures=False)

    bpy.ops.export_scene.fbx(filepath=str(folder/(name+'.fbx')),object_types={'ARMATURE','MESH'},bake_anim=False,**args)
    bpy.ops.object.select_all(action='DESELECT');rig.select_set(True)
    clips={}
    for fn in sorted((job/side).glob('*.npz')):
        key='A_'+stem+'_'+fn.stem;clip=dict(np.load(fn))
        clips[key]=make_clip(key,rig,clip)
        file=folder/'Animations'/(key+'.fbx')
        if not file.is_file() or fn.stat().st_mtime>file.stat().st_mtime:
            bpy.ops.export_scene.fbx(filepath=str(file),object_types={'ARMATURE'},bake_anim=True,bake_anim_use_all_actions=False,bake_anim_use_nla_strips=False,bake_anim_step=1.,bake_anim_simplify_factor=0.,**args)
        print('Baked',side,key,flush=True)
    a=bpy.data.actions['A_'+stem+'_idle'];rig.animation_data.action=a;rig.animation_data.action_slot=a.slots[0]
    sc.frame_end=int(a.frame_range[1]);sc.render.fps=60;sc.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=str(folder/('G18_X13_'+side+'.blend')),compress=True)
    (folder/'Motion.json').write_text(json.dumps(dict(mesh=name,animations=clips),separators=(',',':')))
for side in (sys.argv[sys.argv.index('--')+1:] or ['Single','Left','r','l']):export(side)
