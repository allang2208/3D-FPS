import bpy,sys,math,runpy,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from mathutils import Matrix,Quaternion,Vector
def icon():
    bpy.ops.wm.open_mainfile(filepath=str(R6/'AutumnPheasant.blend'))
    s=bpy.context.scene
    for o in s.objects:
        if o.name=='Slate':o.hide_render=True
    s.render.film_transparent=True
    s.camera.location=(0,-2,0);s.camera.rotation_euler=(math.pi/2,0,0)
    s.camera.data.type='ORTHO';s.camera.data.ortho_scale=640/582
    s.render.resolution_x=2560;s.render.resolution_y=1280;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
    p=bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type='OPTIX';p.refresh_devices()
    for dev in p.devices:dev.use=dev.type=='OPTIX'
    s.render.engine='CYCLES';s.cycles.device='GPU' if any(o.use for o in p.devices) else 'CPU'
    s.cycles.samples=18;s.cycles.use_denoising=True
    s.render.filepath=str(WORK/'icon_master.png')
    bpy.ops.render.render(write_still=True)
def build():
    bpy.ops.wm.open_mainfile(filepath=str(MOTION/'AutumnPheasant_Motion.blend'))
    probe=read(PROBE)
    rigdata=read(R6/'Rig.json')
    T=np.array(rigdata['hosts']['super90']['art_to_manny_blender'])
    B=np.diag([1.,-1.,1.]);A=np.diag([-1.,-1.,1.])
    sc=bpy.context.scene
    names=[q for q in probe['all_bones'] if not q.startswith('WPN_')]
    skeleton={}
    for bn in names[1:]:
        b=probe['bones'][bn];q=b['g_rot']
        M=np.eye(4);M[:3,3]=B@np.array(b['g_pos'])*.01
        M[:3,:3]=B@np.array(Quaternion((q[3],*q[:3])).to_matrix())@B
        skeleton[bn]=(b['parent'] if b['parent']!=names[0] else None,M)
    ap=sc.objects['AP • Motion rig']
    for b in ap.data.bones:
        M=np.eye(4)
        M[:3,3]=(T@np.r_[b.head_local[:],1])[:3]
        M[:3,:3]=T[:3,:3]/rigdata['art_scale']
        if b.name.startswith('WPN_') or b.name=='AimGuide':
            M[:3,:3]=np.array([[1,0,0],[0,0,-1],[0,1,0]])
        skeleton[b.name]=(b.parent.name if b.parent else 'VM_Root',M)
    shellNames=['Live • A','Live • B','Ejected • A','Ejected • B']
    transforms={}
    for i,key in enumerate(shellNames):
        M=np.eye(4);M[:3,:3]=T[:3,:3]@A/rigdata['art_scale']
        org=np.array(rigdata['points']['j_ammo_0'+str((i%2)+1)])
        if i>1:org[0]-=.071
        M[:3,3]=(T@np.r_[org,1])[:3]
        transforms[key]=M;skeleton['AP_Round'+str(i)]=('WPN_root',M)
    slots=['AP725_Walnut','BareUpperArms','BareLowerArms','BareHandsOriginalGrip','AP725_Bluing','AP725_Chase','AP725_Hull','AP725_Brass','AP725_Primer','AP725_Steel']
    verts=[];weights=[];faces=[];mats=[];uvs=[[],[],[],[]];norms=[]
    def append(o,world,skin=None,tag=None):
        me=o.data;lookup={i:g.name for i,g in enumerate(o.vertex_groups)}
        rot=np.linalg.inv(world[:3,:3]).T;base=len(verts)
        for v in me.vertices:
            verts.append((world@np.r_[v.co[:],1])[:3].tolist())
            w=[(tag,1.)] if tag else [(lookup[g.group],g.weight) for g in v.groups if g.weight>.000001]
            if not w or any(x[0] not in skeleton for x in w):raise RuntimeError((v.index,w))
            weights.append(w)
        uv=[l.data for l in me.uv_layers]
        ns=me.corner_normals
        for f in me.polygons:
            faces.append(tuple(base+i for i in f.vertices))
            mats.append(f.material_index+1 if skin else 6+f.material_index if tag else [0,4,5][o['sheet']])
            for j in f.loop_indices:
                n=rot@np.array(ns[j].vector[:]);norms.append((n/max(np.linalg.norm(n),1e-8)).tolist())
                for u in range(4):uvs[u].append(uv[u][j].uv[:] if u<len(uv) else (0.,0.))
    append(sc.objects['M4_BareArmsV6'],np.eye(4),True);skinCount=len(verts)
    for o in list(sc.objects):
        if o.type=='MESH' and o.get('joint'):append(o,T)
    for i,n in enumerate(shellNames):append(sc.objects[n],transforms[n],tag='AP_Round'+str(i))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    arm=bpy.data.armatures.new('SK_M4_Infima')
    rig=bpy.data.objects.new('SK_M4_Infima',arm);bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active=rig;rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bones={}
    for key,(parent,m) in skeleton.items():
        b=arm.edit_bones.new(key);b.head=(0,0,0);b.tail=(0,.025,0);b.matrix=Matrix(m.tolist());b.length=.025
        bones[key]=b
    for key,(parent,m) in skeleton.items():
        if parent:bones[key].parent=bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    mesh=bpy.data.meshes.new(SK);mesh.from_pydata(verts,[],faces);mesh.update()
    ob=bpy.data.objects.new(SK,mesh);bpy.context.collection.objects.link(ob)
    for n in slots:mesh.materials.append(bpy.data.materials.new(n))
    mesh.polygons.foreach_set('material_index',np.array(mats,'i'));mesh.polygons.foreach_set('use_smooth',np.ones(len(faces),bool))
    for label,coords in zip(['Anatomy','CanonicalXY','CanonicalZNormalX','CanonicalNormalYZ'],uvs):
        layer=mesh.uv_layers.new(name=label);layer.data.foreach_set('uv',np.array(coords,'f').ravel())
    mesh.normals_split_custom_set(norms)
    vg={}
    for i,ws in enumerate(weights):
        for b,w in ws:
            if b not in vg:vg[b]=ob.vertex_groups.new(name=b)
            vg[b].add([i],w,'REPLACE')
    ob.parent=rig;ob.modifiers.new('Armature','ARMATURE').object=rig
    runpy.run_path(str(BODY/'apply_blender_keys.py'))['attach'](ob,skinCount,'3b9bbfcca18b')
    write(SOURCE/'matrix.json',dict(T=T.tolist(),rounds=[v.tolist() for v in transforms.values()],slots=slots))
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE/(SK+'.blend')),compress=True)
    rig.select_set(True);ob.select_set(True);bpy.context.view_layer.objects.active=rig
    bpy.ops.export_scene.fbx(filepath=str(SOURCE/(SK+'.fbx')),use_selection=True,object_types={'MESH','ARMATURE'},axis_forward='-Y',axis_up='Z',
        primary_bone_axis='Y',secondary_bone_axis='X',bake_anim=False,add_leaf_bones=False,mesh_smooth_type='FACE',use_mesh_modifiers=False,use_tspace=False,path_mode='STRIP')
if __name__=='__main__':
    if 'icon' in sys.argv:icon()
    else:build()
