from pathlib import Path
import bpy,ctypes as C,sys,os,json,math,numpy as np
from mathutils.bvhtree import BVHTree
here=Path(__file__).resolve().parent
out=Path(os.getenv('FPS_ART_DATA','F:/FPSGAMEData'))/'ArtProduction/SourceAssets/Weapons'/here.parent.name/here.name
base=out.parent/'Game_R2'
params=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
if params and params[0]!='F':raise ValueError('F is the retained edition')
variant='F'
dest=out/variant
dest.mkdir(parents=True,exist_ok=True)
lib=C.CDLL(str(out/'ferro_reduce.dll'))
simplify=lib.simplify
simplify.argtypes=[C.c_int]*3+[C.c_void_p]*6+[C.c_double,C.c_int,C.c_double,C.c_double,C.c_void_p,C.c_int]
simplify.restype=C.c_int
def array(data,key,width,dtype=np.float32):
    a=np.empty(len(data)*width,dtype=dtype)
    data.foreach_get(key,a)
    return a.reshape(-1,width)
def classification(o):
    n=o.name
    if o.get('factory_mag') or 'Magazine • factory' in n:return None
    if any(k in n for k in ('monocoque','Piston • brushed return','Yoke • split clamp','Yoke • collar mount','Rail • white ceramic spine','03 | Rotor','Actuator • exposed','Bridge • porcelain end')):
        return None
    if o.data.shape_keys:
        if any(k in n for k in ('vented carbide','two cooling cutouts','spaced band')):
            return (.078,.34,.969,1.16)
        return None
    if any(k in n for k in ('original trigger','brushed insert','Lever • catch','stepped bevel')):return None
    if 'molded palm' in n:return (.060,.29,.978,1.13)
    if 'swept skeleton' in n:return (.061,.43,.973,1.16)
    if 'convex checkering' in n:return (.065,.28,.80,1.55)
    if n.startswith(('02 |','03 |','06 |','04 | Rail','04 | Actuator','07 | Seat','07 | Fastener')):
        return (.128,.22,.895,1.39)
    if 'Collar' in n:return (.080,.33,.95,1.22)
    return (.122,.24,.89,1.32)
def simplify_part(o,deps):
    m=o.data
    m.calc_loop_triangles()
    n=len(m.loop_triangles)
    info={'name':o.name,'old':n,'new':n,'joint':o.get('joint')}
    cfg=classification(o)
    if not cfg or n<40 or len(m.uv_layers)!=1 or len(m.materials)!=1:
        info['hold']='source'
        return info
    lim,floor,mina,uvlim=cfg
    groups={g.group for v in m.vertices for g in v.groups if g.weight>.001}
    if len(groups)!=1:
        info['hold']='weights'
        return info
    group=next(iter(groups))
    ev=o.evaluated_get(deps).data
    if len(ev.loops)!=len(m.loops):
        info['hold']='modifier'
        return info
    xyz=array(m.vertices,'co',3)
    ps=xyz.astype(np.float64)*1000
    vi=array(m.loops,'vertex_index',1,np.int32).ravel()
    uv=array(m.uv_layers.active.uv,'vector',2)
    uv3=np.zeros((len(uv),3),dtype=np.float64);uv3[:,:2]=uv*4096
    normals=array(ev.corner_normals,'vector',3).astype(np.float64)
    src=array(m.loop_triangles,'loops',3,np.int32)
    result=np.empty_like(src)
    locked=np.zeros(len(xyz),np.uint8)
    shapes=[]
    if m.shape_keys:
        for k in m.shape_keys.key_blocks:
            coords=array(k.data,'co',3)
            locked[np.any(coords!=xyz,axis=1)]=1
            shapes.append((k.name,coords,k.value))
        # All faces touching a displaced vertex keep their exact connectivity and coordinates.
        ring=vi[src]
        locked[ring[np.any(locked[ring],axis=1)]]=1
        info['locked']=int(locked.sum())
    protect=any(v in o.name for v in ('molded palm','swept skeleton','Collar','Slide','Console','grip','checkering','truss','vented carbide','Bridge','Rear sight'))
    count=simplify(len(xyz),n,len(vi),*(data.ctypes.data for data in [ps,vi,uv3,normals,src,result]),lim,max(24,int(floor*n)),mina,uvlim,locked.ctypes.data,int(protect))
    if count>=n:
        info['hold']='features'
        return info
    corners=result[:count].ravel()
    used,idx=np.unique(vi[corners],return_inverse=True)
    idx=idx.reshape(-1,3)
    target=xyz[used]
    # Sample both surfaces before accepting this part. The magazine and seat morphs stay intact.
    tgt=BVHTree.FromPolygons(target.tolist(),idx.tolist(),all_triangles=True)
    oldtri=vi[src]
    oldtree=BVHTree.FromPolygons(xyz.tolist(),oldtri.tolist(),all_triangles=True)
    removed=np.ones(len(xyz),bool);removed[used]=False
    tests=np.vstack([xyz[removed],xyz[oldtri].mean(axis=1)])
    err=[tgt.find_nearest(v)[3]*1000 for v in tests]
    err.extend(oldtree.find_nearest(v)[3]*1000 for v in target[idx].mean(axis=1))
    info.update(error_max=round(max(err),6),error_p99=round(float(np.percentile(err,99)),6))
    if info['error_max']>.085:
        info['hold']='deviation'
        return info
    mesh=bpy.data.meshes.new(m.name+'_R6')
    mesh.from_pydata(target.tolist(),[],idx.tolist())
    mesh.materials.append(m.materials[0])
    mesh.polygons.foreach_set('use_smooth',np.ones(count,dtype=bool))
    layer=mesh.uv_layers.new(name=m.uv_layers.active.name,do_init=False)
    layer.uv.foreach_set('vector',uv[corners].ravel())
    mesh.update()
    mesh.normals_split_custom_set(normals[corners].tolist())
    info.update(new=count,old_vertices=len(xyz),vertices=len(used))
    bone=o.vertex_groups[group].name
    o.data=mesh
    o.vertex_groups.new(name=bone).add(list(range(len(used))),1.,'REPLACE')
    for name,co,value in shapes:
        k=o.shape_key_add(name=name,from_mix=False)
        k.data.foreach_set('co',np.ascontiguousarray(co[used]).ravel())
        k.value=value
    for mod in list(o.modifiers):
        if mod.type=='WEIGHTED_NORMAL':o.modifiers.remove(mod)
    return info
bpy.ops.wm.open_mainfile(filepath=str(base/'DE50_Ferro_MKIV.blend'))
bpy.context.preferences.filepaths.save_version=0
objs=[o for o in bpy.context.scene.objects if o.type=='MESH' and 'atlas' in o]
for ob in objs:
    for mod in ob.modifiers:
        if mod.type=='ARMATURE':mod.show_viewport=False
bpy.context.view_layer.update()
dg=bpy.context.evaluated_depsgraph_get()
rows=[]
for i,o in enumerate(sorted(objs,key=lambda o:-len(o.data.polygons))):
    stats=simplify_part(o,dg)
    rows.append(stats)
    if i<12 or i%80==0:print('REDUCE',stats,flush=True)
for ob in objs:
    for mod in ob.modifiers:
        if mod.type=='ARMATURE':mod.show_viewport=True
bpy.context.view_layer.update()
(dest/'reduction.json').write_text(json.dumps(rows,indent=1,ensure_ascii=False),encoding='utf8')
print('TOTAL',sum(r['old'] for r in rows),sum(r['new'] for r in rows),flush=True)
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'DE50_Ferro_MKIV.blend'),compress=True,relative_remap=True)
