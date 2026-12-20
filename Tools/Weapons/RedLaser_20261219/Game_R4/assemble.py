"""Make the production fit FBXs in the same coordinates used by UTacticalDeviceComponent.
Use triangle contacts to adjust for thin features that fall between the sampling rays."""
import bpy,sys,json,numpy as np,os
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
batch,src=[Path(p).resolve() for p in sys.argv[sys.argv.index('--')+1:][:2]]
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
sys.dont_write_bytecode=True
from tangents import new_mesh
bpy.ops.wm.read_factory_settings(use_empty=True)
F=batch/'Fitted';plans=json.loads((F/'seats.json').read_text())
data=[dict(np.load(batch/('stock%d.npz'%j))) for j in range(3)]
mats={}
for name in ['Polymer715','Graphite']:mats[name]=bpy.data.materials.new('M_RL01_'+name)
def read(path,T):
    with path.open('rb') as stream:
        nv,ni=np.fromfile(stream,'<i4',2)
        v=np.fromfile(stream,'<f4',3*nv).reshape(-1,3)
        f=np.fromfile(stream,'<u4',ni).reshape(-1,3)
    p=(v-T[:3,3])@np.linalg.inv(T[:3,:3]).T
    box=p[f]
    ids=(np.all(box.min(1)<[7,20,33],axis=1)&np.all(box.max(1)>[-93,-20,-25],axis=1))
    if not ids.any():return None
    vert,idx=np.unique(f[ids].ravel(),return_inverse=True)
    return BVHTree.FromPolygons(p[vert].tolist(),idx.reshape(-1,3).tolist(),all_triangles=True)
def shim(path):
    a=dict(np.load(path));p=a['p'];f=a['f']
    v=p[f];n=np.cross(v[:,1]-v[:,0],v[:,2]-v[:,0])
    n/=np.maximum(1e-10,np.linalg.norm(n,axis=1,keepdims=True))
    # Four wall patches and both caps share only the neutral saddle band, below the R3 shell.
    uv=np.zeros((len(f),3,2))
    for side in range(6):
        ax=side%3
        subset=(np.argmax(np.abs(n),axis=1)==ax)&((n[:,ax]<0)==(side>=3))
        if not np.any(subset):continue
        q=v[subset][:,:,[i for i in range(3) if i!=ax]]
        q=(q-q.min((0,1)))/np.maximum(1e-9,np.ptp(q,axis=(0,1)))
        uv[subset]=(q*[650,211]+[side*680+12,3874])/4096.
    return dict(p=p,f=f,n=np.repeat(n[:,None,:],3,axis=1),uv=uv)
def export(name,row):
    T=np.array(row['frame'])
    Scale=row['scale']
    uid=row['job']
    pad=shim(F/(name+'.npz')) if row['insert'] else None
    files=[];host=[];grips=[]
    for path in (batch/'Rails'/uid).glob('*.bin'):
        tree=read(path,T)
        if tree is not None:(host if path.stem in ('receiver','chassis') else grips).append(tree)
    objects=[];correction=0.
    for j,body in enumerate(data):
        p=body['p'];f=body['f'];n=body['n'];uv=body['uv']
        if pad is not None:
            f=np.vstack([f,pad['f']+len(p)]);p=np.vstack([p,pad['p']]);n=np.vstack([n,pad['n']]);uv=np.vstack([uv,pad['uv']])
        p=p*Scale
        objects.append((p,f,n,uv))
    # Solve a common outward offset for all three distance models. The host, foreground
    # attachments and optical axis are never independently warped or decimated.
    counts=[]
    for p,f,n,uv in objects:
        while True:
            dev=BVHTree.FromPolygons((p-[0,0,correction]).tolist(),f.tolist(),all_triangles=True)
            nGrip=sum(len(dev.overlap(a)) for a in grips)
            nHost=sum(len(dev.overlap(a)) for a in host)
            if not nGrip and not nHost:break
            if correction>3.:raise RuntimeError('Change mount station for '+name+' '+str((nGrip,nHost)))
            correction+=.08 if nGrip==0 else .45
        counts.append([nGrip,nHost])
    T[:3,3]-=T[:3,2]*correction
    for key,v in row['sockets_ue_cm'].items():
        row['sockets_ue_cm'][key]=(np.array(v)-T[:3,2]*correction*[.1,-.1,.1]).tolist()
    for j,(p,f,n,uv) in enumerate(objects):
        local=(p@T[:3,:3].T+T[:3,3])*.001
        no=n@np.linalg.inv(T[:3,:3]);no/=np.maximum(1e-10,np.linalg.norm(no,axis=2,keepdims=True))
        code='SM_RL01_'+name
        mesh=new_mesh(code,local,f,no,uv)
        mesh.materials.append(mats['Polymer715' if name=='DanWesson715' else 'Graphite'])
        ob=bpy.data.objects.new(code,mesh);bpy.context.collection.objects.link(ob)
        ob.select_set(True);bpy.context.view_layer.objects.active=ob
        markers=[]
        if j==0:
            for label,v in row['sockets_ue_cm'].items():
                point=bpy.data.objects.new('SOCKET_'+label,None);point.parent=ob;point.location=Vector((v[0],-v[1],v[2]))*.01
                bpy.context.collection.objects.link(point);point.select_set(True);markers.append(point)
        path=F/(code+'_LOD'+str(j)+'.fbx')
        if 'FINISHED' not in bpy.ops.export_scene.fbx(filepath=str(path),use_selection=True,object_types={'MESH','EMPTY'},axis_forward='-Y',axis_up='Z',add_leaf_bones=False,bake_anim=False,mesh_smooth_type='FACE',use_tspace=True,path_mode='RELATIVE',embed_textures=False):raise RuntimeError(path)
        files.append(path.name)
        for obj in markers+[ob]:bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)
    row.update(files=files,frame=T.tolist(),outward_mm=correction,intersections_at_fit=counts)
    print('RL01_FIT',name,correction,len(grips),flush=True)
report={}
for key,d in plans.items():
    export(key,d);report[key]=d
    (F/'in_progress.json').write_text(json.dumps(report,indent=2))
(F/'outputs.json').write_text(json.dumps(report,indent=2))
print('RL01 exported',len(report),flush=True)
