"""Bind the DEB-01 game mesh to the seven archived Viper host poses, retaining their own arm keys."""
from pathlib import Path
import bpy, bmesh, json, math, re, sys, time
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
from model import prev,root as base,slots
import numpy as np
from io_scene_fbx import export_fbx_bin as fbx

# Same contract as DesertEagleFerro/Game_R2. The FBX blend-shape pose is mesh-only
# and can disagree with the skin pose in UE Interchange. Write one cluster frame,
# solving the offset from the actual double-precision link instead of an inverted float.
base_pose=fbx.fbx_data_bindpose_element
base_array=fbx.elem_data_single_float64_array
bind={}
def cluster_pose(*args,**kwargs):
    if len(args)==4:return
    matrices=base_pose(*args,**kwargs)
    elements=args[0].elems
    if elements[-1].id!=b'Pose':raise RuntimeError('Unexpected FBX bind layout')
    elements.pop()
    bind['object']=np.array(matrices[0],dtype=np.float64)
    return matrices
def cluster_array(owner,key,data,*args,**kwargs):
    if key==b'Transform' and 'object' in bind:
        bind['cluster']=owner
        return
    if key==b'TransformLink' and bind.get('cluster') is owner:
        link=np.asarray(data,dtype=np.float64).reshape(4,4).T
        relative=np.linalg.solve(link,bind['object'])
        base_array(owner,b'Transform',relative.T.flatten().tolist())
        del bind['cluster']
    return base_array(owner,key,data,*args,**kwargs)
fbx.fbx_data_bindpose_element=cluster_pose
fbx.elem_data_single_float64_array=cluster_array
out=base/'Rigs'
out.mkdir(exist_ok=True,parents=True)
rigs=json.loads((prev/'Hosts/rigs.json').read_text())
with np.load(base/'GameMesh/DEB01_LOD0.npz') as data:
    V=data['pos'].tolist();F=data['tri'].tolist()
    M=data['section'].tolist();N=data['norm'].reshape(-1,3).tolist()
    UV=data['uv'].ravel().tolist();AO=data['occlusion']
    weights={k:data[k].tolist() for k in data.files if k.startswith('WPN_')}

def bind_host(key,record):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(prev/'Hosts'/(key+'.fbx')),use_anim=False)
    arm=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
    ref=max((o for o in bpy.context.scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    host=ref.data
    root=ref.matrix_world.inverted()@arm.matrix_world@arm.data.bones['WPN_root'].matrix_local@Matrix.Scale(.001,4)
    inv=root.inverted()
    bm=bmesh.new();bm.from_mesh(host)
    # The new skin already includes the complete chassis, backstrap and grip base.
    # Only original sleeve and hand faces remain. Keep the original FBX action stack untouched.
    bmesh.ops.delete(bm,geom=[f for f in bm.faces if f.material_index>=3],context='FACES')
    bm.to_mesh(host);bm.free();host.update()
    armtri=len(host.loop_triangles)
    for i in range(len(host.materials)-1,2,-1):host.materials.pop(index=i)
    for s in slots:
        if s in bpy.data.materials:bpy.data.materials[s].name='Retired_'+s
    mats=[bpy.data.materials.new(s) for s in slots]
    for mat in mats:host.materials.append(mat)
    cloth=[entry['slot'] for entry in record['materials'][:3]]
    for i,name in enumerate(cloth):host.materials[i].name=name
    shell=bpy.data.meshes.new('DEB01')
    shell.from_pydata(V,[],F,shade_flat=False)
    for m in mats:shell.materials.append(m)
    shell.polygons.foreach_set('material_index',M)
    shell.transform(root)
    shell.update()
    layer=shell.uv_layers.new(name=host.uv_layers.active.name)
    layer.data.foreach_set('uv',UV)
    normalmat=root.to_quaternion()
    shell.normals_split_custom_set([normalmat@Vector(n) for n in N])
    mesh=bpy.data.objects.new('DEB01',shell)
    if not host.color_attributes:
        paint=host.color_attributes.new(name='Contact',type='BYTE_COLOR',domain='CORNER')
        paint.data.foreach_set('color',np.ones(len(host.loops)*4,dtype=np.float32))
    else:paint=host.color_attributes[0]
    shade=shell.color_attributes.new(name=paint.name,type=paint.data_type,domain=paint.domain)
    idx=np.array(F).ravel() if paint.domain=='CORNER' else np.arange(len(V))
    rgba=np.ones((len(idx),4),np.float32);rgba[:,:3]=AO[idx,None]
    shade.data.foreach_set('color',rgba.ravel())
    bpy.context.scene.collection.objects.link(mesh);mesh.matrix_world=ref.matrix_world.copy()
    for bone,verts in weights.items():
        if bone not in arm.data.bones:raise ValueError(key+' '+bone)
        mesh.vertex_groups.new(name=bone).add(verts,1.,'REPLACE')
    bpy.ops.object.select_all(action='DESELECT')
    ref.select_set(True);mesh.select_set(True);bpy.context.view_layer.objects.active=ref
    bpy.ops.object.join()
    parent=arm.parent
    name=parent.name if parent else arm.name.split('.')[0]
    mw,rmw=arm.matrix_world.copy(),ref.matrix_world.copy()
    if parent:
        arm.parent=None;arm.matrix_world=mw;ref.matrix_world=rmw
        bpy.data.objects.remove(parent,do_unlink=True)
    ref.name=name+'_Mesh';arm.name=name;arm.data.name=name+'_Rig'
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True);ref.select_set(True);bpy.context.view_layer.objects.active=arm
    dest=out/('SK_DEB01_'+key+'.fbx')
    if key=='single':
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=str(out/'DEB01_Single.blend'),compress=True,relative_remap=False)
    bind.clear()
    bpy.ops.export_scene.fbx(filepath=str(dest),use_selection=True,object_types={'ARMATURE','MESH'},use_mesh_modifiers=False,
          mesh_smooth_type='FACE',add_leaf_bones=False,bake_anim=False,use_tspace=True,axis_forward='-Y',axis_up='Z',path_mode='STRIP')
    count=len(host.shape_keys.key_blocks)-1 if host.shape_keys else 0
    print('DEB01',key,len(host.loop_triangles),armtri,count,flush=True)
    return dict(source=record['ue_path'],skeleton=record['skeleton'],file=dest.name,slots=cloth+slots,shape_keys=count,
                hands=armtri,weapon=len(F),triangles=len(host.loop_triangles))
manifest={key:bind_host(key,rec) for key,rec in rigs.items()}
(out/'hosts.json').write_text(json.dumps(manifest,indent=2))
