"""Recover the authored source triangles and material coordinates (millimetres)."""
from pathlib import Path
import sys,os,json,math
import bpy,bmesh,numpy as np
from mathutils import Matrix,Vector
here=Path(__file__).resolve().parent
root=here.parents[3]
work=root/'Work/HX10_Stepped_20261228'
art=Path(os.environ.get('FPS_ART_WEAPONS','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))
old=art/'Holographic_20261223/Model_R2'
r4=old.parent/'CAD_R4_20261228'
dest=work/'Inputs'
dest.mkdir(exist_ok=True)
manifest=json.loads((old/'HX10_manifest.json').read_text())['variants']
de=json.loads((art/'DesertEagleGunsmith_20261227/Model_R1/fitted_manifest.json').read_text())['parts']['hx10']
manifest['DesertEagle']=dict(scale=.72,z_offset_mm=0,mode='picatinny',has_bespoke_adapter=False,
   sockets_ue_cm={name:s['loc'] for name,s in de['sockets'].items()})
for key,row in manifest.items():
    row['R']=np.diag([-1.,-1.,1.]).tolist();row['T']=[0.,0.,row['z_offset_mm']]
    if key=='AKM':row.update(R=[[0,-1,0],[1,0,0],[0,0,1]],T=[.8,-55.,113.])
    if key=='HK416':row.update(R=[[0,.9961947,-.08715574],[-1,0,0],[0,.08715574,.9961947]],T=[47.6287,260.0899,17.0547])
(dest/'frames.json').write_text(json.dumps(manifest,indent=2))
def read(me):
    def arr(store,key,n,typ='f'):
        a=np.empty((len(store),n),typ);store.foreach_get(key,a.ravel());return a
    p=arr(me.vertices,'co',3);f=arr(me.polygons,'vertices',3,'i')
    n=arr(me.corner_normals,'vector',3).reshape(-1,3,3)
    uv=arr(me.uv_layers.active.data,'uv',2).reshape(-1,3,2)
    m=arr(me.polygons,'material_index',1,'i').ravel()
    return p,f,n,uv,m
def save(name,p,f,n,uv,m,select):
    index=np.unique(f[select]);lookup=np.empty(len(p),'i');lookup[index]=np.arange(len(index))
    np.savez_compressed(dest/(name+'.npz'),p=p[index],f=lookup[f[select]],n=n[select],uv=uv[select],s=m[select])
bpy.ops.wm.open_mainfile(filepath=str(old/'HX10_Master.blend'),load_ui=False)
for j in range(3):
    me=bpy.data.objects['HX10_lowplate_LOD'+str(j)].data
    p,f,n,uv,m=read(me)
    # Every disconnected piece of the old deck lies below z=14. Never cut
    # a triangle out of the battery housing, keypad or QD hardware.
    parent=np.arange(len(p))
    def find(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]];i=parent[i]
        return i
    for a,b,d in f:
        parent[find(b)]=find(a);parent[find(d)]=find(a)
    comps=np.array([find(i) for i in f[:,0]])
    use=np.ones(len(f),bool)
    for idx in np.unique(comps[m==0]):
        ids=comps==idx
        v=p[f[ids]].reshape(-1,3)
        if v[:,2].max()<14.1:
            print('Retire',j,len(v)//3,v.min(0).round(2),v.max(0).round(2))
            use[ids]=False
    save('upper'+str(j),p,f,n,uv,m,use)
    print('upper',j,use.sum(),'bottom',p[f[use],2].min())
# Extract each original low-plate host using the dedicated housing-UV strip.
bpy.ops.wm.read_factory_settings(use_empty=True)
for key,spec in manifest.items():
    if not spec['has_bespoke_adapter']:continue
    for j,item in enumerate(spec['files']):
        bpy.ops.object.select_all(action='DESELECT')
        bpy.ops.import_scene.fbx(filepath=str(old/item['file']),use_anim=False)
        ob=next(o for o in bpy.context.selected_objects if o.type=='MESH')
        p,f,n,uv,m=read(ob.data)
        R=np.array(ob.matrix_world)
        p=(p@R[:3,:3].T+R[:3,3])*1000
        n=n@np.linalg.inv(R[:3,:3]);n/=np.maximum(1.e-9,np.linalg.norm(n,axis=2,keepdims=True))
        sel=(uv[:,:,1].min(1)>3859/4096)&(m==0)
        if not sel.any():raise RuntimeError((key,j,list(x.name for x in ob.data.materials)))
        q=(p[f[sel]].reshape(-1,3)-spec['T'])@np.array(spec['R'])/spec['scale']
        print('Adapter',key,j,len(q)//3,q.min(0).round(2),q.max(0).round(2))
        save(key+str(j),p,f,n,uv,m,sel)
