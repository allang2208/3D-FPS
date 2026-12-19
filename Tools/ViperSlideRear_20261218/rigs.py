"""Transfer the approved V9 skin and motion-dependent correctives only; no weapon scale edit."""
from pathlib import Path
import bpy,numpy as np,json,sys
from mathutils import Matrix
tool=Path(__file__).resolve().parent;proj=tool.parents[1];job=proj/'Work'/tool.name
family=job.parent/'PistolFamily_20261217';n9=family/'M1911';source=job.parent/'Nightjar_Game_20261217'
out=job/'Export';out.mkdir(exist_ok=True)
mesh=dict(np.load(n9/'Mesh.npz'));co=mesh['co'];n=int(mesh['arm_count'])
names=np.load(n9/'rig.npz')['names'].tolist();parents=np.load(n9/'rig.npz')['parents'].tolist()
arm=np.load(n9/'rig.npz')
def select(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:o.hide_set(False);o.select_set(True)
    bpy.context.view_layer.objects.active=objects[0]
def single(r,left=False):
    nv=len(co) if left else n
    base=co[:nv].copy()
    if left:base[:n]=np.load(n9/'mirror.npy')
    f=mesh['faces'];keep=np.max(f,1)<nv;tri=f[keep]
    geo=bpy.data.meshes.new('V9');ob=bpy.data.objects.new('Arms_V9',geo);bpy.context.scene.collection.objects.link(ob)
    geo.from_pydata((base*.01).tolist(),[],tri.tolist());geo.update()
    uv=geo.uv_layers.new(name='UV0');uv.data.foreach_set('uv',np.ascontiguousarray(mesh['uv'].reshape(-1,3,2)[keep],'f').ravel())
    slots=mesh['slots'].tolist() if left else ['M_PitViper2011_Manny_Skin_'+k for k in ('UpperArm','Forearm','Hand')]
    for key in slots:geo.materials.append(bpy.data.materials.get(key) or bpy.data.materials.new(key))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mesh['material'][keep],'i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(tri),bool));geo.set_sharp_from_angle(angle=.74)
    for j,name in enumerate(names):
        w=mesh['weight'][:nv,j];idx=np.where(w>.00001)[0]
        if not len(idx):continue
        group=ob.vertex_groups.new(name=name)
        if np.all(w[idx]>.99999):group.add(idx.tolist(),1.,'REPLACE')
        else:
            for i in idx:group.add([int(i)],float(w[i]),'REPLACE')
    ob.parent=r;ob.modifiers.new('Manny','ARMATURE').object=r
    ob.shape_key_add(name='Basis')
    def shape(name,delta):
        a=ob.shape_key_add(name=name,from_mix=False);a.slider_min=-1.;a.slider_max=1.
        temp=base.copy();temp[:n]+=delta
        a.data.foreach_set('co',np.ascontiguousarray(temp*.01,'f').ravel())
    if not left:
        shape('PVGripSeat',np.load(job.parent/'PistolField_20261218/seat.npy'))
        shape('PVSprintPad',np.load(job.parent/'PistolField_20261218/pad.npy'))
        shape('PVLeftBind',np.load(n9/'mirror.npy')-co[:n])
        for j,x in enumerate(np.load(source/'Basis.npz')['shapes']):shape('PVRight%02d'%j,x)
    for j,x in enumerate(np.load(job.parent/'SinglePistolFit_20261218/mirrored.npz')['deltas']):shape(('N9Left' if left else 'PVLeft')+'%02d'%j,x)
    return ob
def paired(r):
    isleft=~mesh['right']
    pick=np.flatnonzero(isleft)
    lut=np.full(n,-1,int);lut[pick]=np.arange(len(pick))
    f=mesh['faces'];keep=np.max(f,1)<n
    keep[keep]=isleft[f[keep]].all(1)
    tri=lut[f[keep]]
    geo=bpy.data.meshes.new('V9');ob=bpy.data.objects.new('Arms_V9',geo);bpy.context.scene.collection.objects.link(ob)
    geo.from_pydata((mesh['raw'][pick]*.01).tolist(),[],tri.tolist());geo.update()
    uv=geo.uv_layers.new(name='UV0');uv.data.foreach_set('uv',np.ascontiguousarray(mesh['uv'].reshape(-1,3,2)[keep],'f').ravel())
    for tag in ['UpperArm','Forearm','Hand']:
        key='M_PitViper2011_Manny_Skin_'+tag
        geo.materials.append(bpy.data.materials.get(key) or bpy.data.materials.new(key))
    geo.polygons.foreach_set('material_index',np.ascontiguousarray(mesh['material'][keep],'i'))
    geo.polygons.foreach_set('use_smooth',np.ones(len(tri),bool));geo.set_sharp_from_angle(angle=.74)
    for j,name in enumerate(names):
        w=mesh['weight'][pick,j];idx=np.where(w>.00001)[0]
        if not len(idx):continue
        group=ob.vertex_groups.new(name=name)
        for i in idx:group.add([int(i)],float(w[i]),'REPLACE')
    ob.parent=r;ob.modifiers.new('Manny','ARMATURE').object=r
    return ob

library=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons/PitViperV2_20261218/Export/Rigs')
parts=json.loads((job/'layout.json').read_text())['parts']
def update(side):
    base='l' if side=='mixed' else side
    bpy.ops.wm.open_mainfile(filepath=str(library/f'PitViper_V2_{base}.blend'),load_ui=False)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.file.make_paths_absolute()
    r=bpy.data.objects['SK_PitViper2011_Manny' if side=='single' else 'SK_Dual_PitViper2011_'+base]
    r.animation_data_clear();r.data.pose_position='POSE'
    for b in r.pose.bones:b.matrix_basis=Matrix.Identity(4)
    root=r.data.bones['WPN_root'].matrix_local.copy()
    transform=root@Matrix.Diagonal((.001,.001,.001,1.))
    gun=[];arms=[]
    for o in list(bpy.context.scene.objects):
        if o.type!='MESH':continue
        if 'slot' in o:gun.append(o)
        elif side in ['single','mixed']:bpy.data.objects.remove(o,do_unlink=True)
        else:arms.append(o)
    if side=='single':arms=[single(r)]
    if side=='mixed':arms=[paired(r)]
    objects={o.name:o for o in gun}
    needed=[name for name,part in parts.items() if part['group']=='Upper']
    with bpy.data.libraries.load(str(job/'Wrapped.blend'),link=False) as (available,local):
        local.objects=needed.copy()
    for name,temp in zip(needed,local.objects):
        obj=objects[name];slot=obj.data.materials[0]
        data=temp.data.copy();bpy.data.objects.remove(temp,do_unlink=True)
        data.materials.clear();data.materials.append(slot)
        normals=[root.to_3x3()@x.vector for x in data.corner_normals]
        data.transform(transform);data.normals_split_custom_set(normals);data.update()
        obj.data=data
        obj.vertex_groups.clear()
        obj.vertex_groups.new(name=parts[name]['bone']).add(list(range(len(data.vertices))),1.,'REPLACE')
    for tex in list(bpy.data.images):
        filename=Path(tex.filepath).name
        if not filename.startswith('T_PV2_Upper_'):continue
        image=bpy.data.images.load(str(out/'Maps'/filename),check_existing=False)
        image.colorspace_settings.name=tex.colorspace_settings.name
        image.pack()
        tex.user_remap(image)
        bpy.data.images.remove(tex)
        image.name=filename
    # As in the current release the armatures, slots, weights and morph names
    # stay on their original rigs. Only export copies are combined.
    dst=out/'Rigs'/side;dst.mkdir(exist_ok=True,parents=True)
    select([r]);bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(dst/f'Viper_Rear_{side}.blend'),compress=True,relative_remap=True)
    select(gun);bpy.ops.object.join();body=gun[0];body.name='ZZ_PV2_Mechanics'
    select([r]+arms+[body]);bpy.context.view_layer.update()
    bpy.ops.export_scene.fbx(filepath=str(dst/(r.name+'.fbx')),axis_forward='-Y',axis_up='Z',
        add_leaf_bones=False,use_selection=True,bake_anim=False,mesh_smooth_type='FACE',
        use_mesh_modifiers=side in ('l','r'),path_mode='STRIP',embed_textures=False,
        object_types={'ARMATURE','MESH'},use_tspace=False)
    print('Exported',side,r.name,flush=True)
for side in ['single','mixed','l','r']:update(side)
