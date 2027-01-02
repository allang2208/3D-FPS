"""Assemble both FBX LOD groups with a single, orthogonal frame for each UV wedge."""
import bpy,sys,json,hashlib
from pathlib import Path as P
import numpy as np
from io_scene_fbx import export_fbx_bin as writer

folder=P(sys.argv[sys.argv.index('--')+1])
dest=folder/'Group';dest.mkdir(exist_ok=False)
recipe=json.loads((folder/'Payload'/'levels.json').read_bytes())
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.system='METRIC'
bpy.context.scene.unit_settings.scale_length=.01
materials=[]
for slot,color in [('Sling_0',(.23,.16,.09,1.)),('Sling_1',(.05,.025,.01,1.))]:
    material=bpy.data.materials.new(name=slot)
    material.diffuse_color=color;materials.append(material)

native_float=writer.elem_data_single_float64_array
native_int=writer.elem_data_single_int32_array
def normalize(a):
    return a/np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-18)
def frames(d):
    n=d['norm'].astype(np.float64)
    i=d['tri'].ravel()
    p=d['pos'][i].reshape(-1,3,3)
    uv=d['uv'].reshape(-1,3,2)
    a,b=uv[:,1]-uv[:,0],uv[:,2]-uv[:,0]
    x,y=p[:,1]-p[:,0],p[:,2]-p[:,0]
    det=a[:,0]*b[:,1]-a[:,1]*b[:,0]
    safe=np.where(np.abs(det)>1.e-18,det,1.)
    dx=(x*b[:,1,None]-y*a[:,1,None])/safe[:,None]
    dy=(y*a[:,0,None]-x*b[:,0,None])/safe[:,None]
    t=np.repeat(normalize(dx),3,axis=0)
    yAxis=np.repeat(normalize(dy),3,axis=0)
    hand=np.where(np.sum(np.cross(n,t)*yAxis,axis=1)<0,-1.,1.)
    grouped=np.column_stack([i,hand,n,d['uv'],d['mat'].repeat(3)])
    key=np.ascontiguousarray(grouped).view(np.dtype((np.void,8*grouped.shape[1]))).ravel()
    _,inv=np.unique(key,return_inverse=True);inv=inv.ravel()
    ang=[]
    for j in range(3):
        first=normalize(p[:,(j+1)%3]-p[:,j])
        second=normalize(p[:,(j+2)%3]-p[:,j])
        ang.append(np.arccos(np.clip(np.sum(first*second,axis=1),-1,1)))
    weight=np.stack(ang,axis=1).ravel()
    accum=np.stack([np.bincount(inv,weights=t[:,j]*weight)for j in range(3)],axis=1)
    tx=accum[inv];tx-=n*np.sum(tx*n,axis=1)[:,None]
    bad=np.linalg.norm(tx,axis=1)<1.e-6
    tx[bad]=np.cross(n[bad],np.eye(3)[np.argmin(abs(n[bad]),axis=1)])
    tx=normalize(tx)
    ty=normalize(np.cross(n,tx))*hand[:,None]
    if not all(np.min(np.linalg.norm(z,axis=1))>.999 for z in (n,tx,ty)):raise ValueError('Noncausal tangent basis')
    return {b'Normals':n,b'Tangents':tx,b'Binormals':ty},int(np.sum(bad))

def frame(parent,name,v):
    global stream
    if name==b'Vertices':
        stream=vector_to_data[int(v.size/3)];registered.append(int(v.size/3))
    if name in stream:
        v=np.ascontiguousarray(stream[name],dtype=np.float64)
    return native_float(parent,name,v)
def indices(parent,name,v):
    if name==b'NormalsIndex':v=np.arange(len(stream[b'Normals']),dtype=np.int32)
    return native_int(parent,name,v)
writer.elem_data_single_float64_array=frame
writer.elem_data_single_int32_array=indices
result={}
for role,levels in recipe.items():
    base=P(levels[0]['file']).stem
    group=bpy.data.objects.new(base+'_LODs',None)
    group['fbx_type']='LodGroup';bpy.context.collection.objects.link(group)
    bpy.ops.object.select_all(action='DESELECT');group.select_set(True)
    vector_to_data={};registered=[];stream={}
    for order,row in enumerate(levels):
        name=P(row['file']).stem
        d=np.load(folder/'Payload'/(name+'.npz'))
        count=len(d['pos'])
        if count in vector_to_data:raise ValueError('Ambiguous point count')
        vector_to_data[count],row['fallbackCorners']=frames(d)
        mesh=bpy.data.meshes.new(base+'_LOD'+str(order))
        mesh.from_pydata(d['pos'].tolist(),[],d['tri'].tolist(),shade_flat=False)
        for m in materials[:len(row['sections'])]:mesh.materials.append(m)
        mesh.polygons.foreach_set('material_index',d['mat'].astype(np.int32))
        mesh.polygons.foreach_set('use_smooth',np.ones(len(mesh.polygons),dtype=bool))
        uv=mesh.uv_layers.new(name='UVMap');uv.data.foreach_set('uv',d['uv'].astype(np.float32).ravel())
        mesh.update();mesh.normals_split_custom_set(d['norm'].tolist())
        obj=bpy.data.objects.new(mesh.name,mesh);bpy.context.collection.objects.link(obj)
        obj.parent=group;obj.select_set(True)
        for k in ['file','sha256']:row.pop(k,None)
    file=dest/(base+'.fbx')
    status=bpy.ops.export_scene.fbx(filepath=str(file),object_types={'EMPTY','MESH'},use_selection=True,global_scale=1.,
        axis_forward='Y',axis_up='Z',apply_unit_scale=True,add_leaf_bones=False,mesh_smooth_type='FACE',use_custom_props=True,
        apply_scale_options='FBX_SCALE_NONE',bake_anim=False,use_mesh_modifiers=False,use_tspace=True,path_mode='STRIP')
    if 'FINISHED'not in status or sorted(registered)!=sorted(vector_to_data):raise RuntimeError([base,registered])
    result[role]=dict(name=base,levels=levels,file=file.name,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    for child in group.children:
        if not child.name.endswith('LOD0')or role=='World':child.hide_set(True);child.hide_render=True
with (dest/'groups.json').open('x',encoding='utf8')as f:json.dump(result,f,indent=2)
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'SlingEditable.blend'),compress=True)
