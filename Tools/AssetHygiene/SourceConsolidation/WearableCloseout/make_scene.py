"""Build editable LOD0 Blender scenes from declared UE geometry inputs. No texture search."""
import bpy,sys,os,hashlib,json,struct,traceback
import numpy as np
from pathlib import Path
base=Path(sys.argv[-1]).resolve(strict=True)
sys.dont_write_bytecode=True
def check(condition,item):
    if not condition: raise RuntimeError(str(item))
def sha(x):return hashlib.sha256(x).hexdigest()
def read(f):return json.loads(f.read_bytes())
inputs=set()
blocked=[]
def guard(event,args):
    if event in {'subprocess.Popen','os.system','socket.connect','os.startfile'}:raise RuntimeError(event)
    if event not in ('open','os.listdir','os.scandir') or not args or not isinstance(args[0],(str,bytes)):return
    path=Path(os.path.abspath(os.fsdecode(args[0])))
    if path.is_relative_to(base):
        inputs.add(path.relative_to(base).as_posix());return
    if path.drive.upper() in {'D:','F:','Y:'} or path.drive.startswith('\\\\'):
        blocked.append(str(path));raise RuntimeError(str(path))
sys.addaudithook(guard)
request=read(base/'scene.json')
dst=base/'Editable'
dst.mkdir()
def array(seq,name,dim,dt):
    a=np.empty(len(seq)*dim,dtype=dt)
    seq.foreach_get(name,a)
    if a.dtype.kind=='f':check(np.isfinite(a).all(),name)
    return a
def meshdata(obj):
    m=obj.data
    m.calc_loop_triangles()
    for index,layer in enumerate(m.color_attributes):
        token=obj.get('ue_byte_layer_'+str(index))
        if token:
            check(layer.data_type=='BYTE_COLOR'and layer.domain=='CORNER',layer.name)
            values=array(layer.data,'color_srgb',4,'f4')
            observed=np.rint(values*255).astype('u1')
            check(sha(observed.tobytes())==token,('reopened corner bytes',obj.name,layer.name))
    geom=hashlib.sha256()
    for seq,k,n,t in [(m.vertices,'co',3,'<f4'),(m.loops,'vertex_index',1,'<i4'),(m.polygons,'material_index',1,'<i4')]:
        geom.update(array(seq,k,n,t).tobytes())
    uv={}
    for layer in m.uv_layers:uv[layer.name]=sha(array(layer.data,'uv',2,'<f4').tobytes())
    shape={}
    if m.shape_keys:
        for block in m.shape_keys.key_blocks:shape[block.name]=sha(array(block.data,'co',3,'<f4').tobytes())
    weights=hashlib.sha256();count=0
    if obj.vertex_groups:
        for group in obj.vertex_groups:weights.update(group.name.encode()+b'\0')
        for v in m.vertices:
            for binding in v.groups:
                check(0<=binding.weight<=1 and 0<=binding.group<len(obj.vertex_groups),v.index)
                weights.update(struct.pack('<IIf',v.index,binding.group,binding.weight));count+=1
    return dict(reinstated=obj.get("reverse_triangles",0),points=len(m.vertices),triangles=len(m.loop_triangles),pieces=[x.name if x else None for x in m.materials],
            geometry=geom.hexdigest(),uv=uv,weights=weights.hexdigest(),bindings=count,shapes=shape,
            color_layers=[x.name for x in m.color_attributes])
def armatures():
    return {a.name:{b.name:[b.parent.name if b.parent else '',*[list(row)for row in b.matrix_local]]for b in a.data.bones}
            for a in bpy.context.scene.objects if a.type=='ARMATURE'}
def body():
    return {m.name:meshdata(m)for m in bpy.context.scene.objects if m.type=='MESH'}
# The FBX reader and duplicate-face recovery follow Round16/mesh16 and Round19/products19.
import struct,zlib,hashlib,math
from pathlib import Path
def require(ok,msg):
    if not ok:raise ValueError(str(msg))
def extract(path):
    data=Path(path).read_bytes()
    require(data.startswith(b'Kaydara FBX Binary'),path)
    version=struct.unpack_from('<I',data,23)[0]
    header=struct.Struct('<IIIB'if version<7500 else '<QQQB')
    def prop(i):
        kind=chr(data[i]);i+=1
        if kind in 'YCILFD':
            fmt={'Y':'h','C':'?','I':'i','L':'q','F':'f','D':'d'}[kind]
            return struct.unpack_from('<'+fmt,data,i)[0],i+struct.calcsize('<'+fmt)
        if kind in 'SR':
            n=struct.unpack_from('<I',data,i)[0];i+=4
            return data[i:i+n],i+n
        require(kind in 'fdlibc',kind)
        n,packed,size=struct.unpack_from('<III',data,i);i+=12
        raw=data[i:i+size]
        if packed:raw=zlib.decompress(raw)
        require(n*struct.calcsize('<'+('q' if kind=='l' else kind))==len(raw),path)
        return raw,i+size
    def nodes(i,end):
        while i+header.size<=end:
            stop,count,num,size=header.unpack_from(data,i);i+=header.size
            if not stop:break
            require(i<=stop<=end,stop)
            name=data[i:i+size];i+=size
            yield name,count,i,i+num,stop
            i=stop
    def properties(count,lo,hi):
        res=[]
        for j in range(count):
            val,lo=prop(lo);res.append(val)
        require(lo==hi,'record');return res
    geom={};mats=[]
    def visit(lo,hi,prefix):
        for name,n,x,y,z in nodes(lo,hi):
            label=prefix+'/'+name.decode()
            if n==1 and chr(data[x])in 'fdlibc':
                while label in geom:label=label+'#'
                geom[label]=(chr(data[x]),properties(n,x,y)[0])
            if y<z:visit(y,z,label)
    for typ,_,_,start,stop in nodes(27,len(data)):
        if typ!=b'Objects':continue
        for name,n,i,end,j in nodes(start,stop):
            if name==b'Material':mats.append(properties(n,i,end)[1].split(b'\0')[0].decode())
            if name==b'Geometry':visit(end,j,'')
    require('/Vertices'in geom and '/PolygonVertexIndex'in geom and mats,path)
    return geom,mats
def mesh(p):
    import numpy as np
    d,m=extract(p)
    return {k:np.frombuffer(x,dtype={'d':'<f8','f':'<f4','i':'<i4','l':'<i8','c':'i1','b':'i1'}[t])for k,(t,x)in d.items()},m
def preserve_reverse_faces(source,ob,count):
    # Blender deduplicates faces by vertex indices even if the winding is opposite.
    # Split those indices in the editable scene only. Keep every authored corner in order.
    raw,slots=mesh(source)
    points=raw['/Vertices'].reshape(-1,3).astype('f4')
    triangles=raw['/PolygonVertexIndex'].reshape(-1,3).copy()
    triangles[:,2]=-triangles[:,2]-1
    old=ob.data
    coords=np.empty(len(old.vertices)*3,dtype='f4');old.vertices.foreach_get('co',coords)
    check(len(triangles)==count and np.array_equal(points.ravel(),coords),('local frame',source,points[0],coords[:3]))
    uvs=sum(k.startswith('/LayerElementUV/UVIndex')for k in raw)
    check(len(old.materials)==len(slots)and len(old.uv_layers)==uvs and uvs>=1,(source,len(old.uv_layers),uvs,len(old.materials),len(slots)))
    _,ix=np.unique(np.sort(triangles,axis=1),axis=0,return_index=True)
    backs=np.setdiff1d(np.arange(count),ix)
    check(len(ix)==len(old.loop_triangles)and len(backs)>0,source)
    primary={tuple(sorted(triangles[j])):tuple(triangles[j]) for j in ix}
    # Some imported bag plates have three corners repeated twice in one winding
    # and once in the other. Keep each face, including the original winding.
    same=0
    for j in backs:
        a,b,c=primary[tuple(sorted(triangles[j]))]
        check(len({a,b,c})==3,j)
        if tuple(triangles[j]) in [(a,b,c),(b,c,a),(c,a,b)]:same+=1
        else:check(tuple(triangles[j])in [(a,c,b),(c,b,a),(b,a,c)],j)
    new_faces=triangles.copy()
    new_faces[backs]=len(points)+np.arange(len(backs)*3,dtype='<i4').reshape(-1,3)
    all_points=np.concatenate((points,points[triangles[backs]].reshape(-1,3)))
    check(np.array_equal(all_points[new_faces],points[triangles]),source)
    rebuilt=bpy.data.meshes.new(old.name+'_TwoSided')
    rebuilt.from_pydata(all_points.tolist(),[],new_faces.tolist())
    for mat in old.materials:rebuilt.materials.append(mat)
    mats=raw['/LayerElementMaterial/Materials'].astype('<i4')
    rebuilt.polygons.foreach_set('material_index',mats)
    saved_uv=[]
    for index,original in enumerate(old.uv_layers):
        suffix='#'*index
        uv=raw['/LayerElementUV/UV'+suffix].reshape(-1,2)[raw['/LayerElementUV/UVIndex'+suffix]].astype('<f4')
        check(len(uv)==count*3 and np.isfinite(uv).all(),source)
        layer=rebuilt.uv_layers.new(name=original.name,do_init=False)
        layer.data.foreach_set('uv',uv.ravel())
        saved_uv.append(uv)
    rebuilt.uv_layers.active_index=old.uv_layers.active_index
    color_count=sum(k.startswith('/LayerElementColor/Colors')for k in raw)
    check(color_count==len(old.color_attributes),(source,color_count,len(old.color_attributes)))
    for i,original in enumerate(old.color_attributes):
        suffix='#'*i
        rgba=raw['/LayerElementColor/Colors'+suffix].reshape(-1,4)
        indices=raw.get('/LayerElementColor/ColorIndex'+suffix)
        if indices is not None:rgba=rgba[indices]
        rgba=rgba.astype('<f4')
        check(len(rgba)==3*count and np.isfinite(rgba).all(),original.name)
        layer=rebuilt.color_attributes.new(name=original.name,type='FLOAT_COLOR',domain='CORNER')
        layer.data.foreach_set('color_srgb',rgba.ravel())
        observed=array(layer.data,'color_srgb',4,'f4')
        if not np.allclose(rgba.ravel(),observed,rtol=0.00005,atol=0.00005):
            # Blender's float color path can round-trip sRGB through a
            # non-exact transfer. Use direct sRGB byte storage only for
            # channels proven to come from the exact UE byte lattice.
            initial_error=float(np.max(np.abs(observed-rgba.ravel())))
            scaled=rgba.ravel().astype(np.float64)*255
            words=np.rint(scaled)
            check(np.min(words)>=0 and np.max(words)<=255 and np.max(np.abs(scaled-words))<=0.00004,('not byte-aligned',original.name))
            expected=words.astype('u1')
            rebuilt.color_attributes.remove(layer)
            layer=rebuilt.color_attributes.new(name=original.name,type='BYTE_COLOR',domain='CORNER')
            layer.data.foreach_set('color_srgb',rgba.ravel())
            observed=array(layer.data,'color_srgb',4,'f4')
            check(np.array_equal(np.rint(observed*255),words),('corner byte mismatch',original.name))
            ob['ue_byte_layer_'+str(i)]=sha(expected.tobytes())
            print('CORNER_BYTES',original.name,expected.size,sha(expected.tobytes()),'original_float_error',initial_error,'byte_error',float(np.max(np.abs(observed-rgba.ravel()))),flush=True)
        check(np.allclose(rgba.ravel(),observed,rtol=0.00005,atol=0.00005),original.name)

    rebuilt.polygons.foreach_set('use_smooth',np.ones(count,dtype=bool))
    rebuilt.update()
    normals=raw['/LayerElementNormal/Normals'].reshape(-1,3)
    check(len(normals)==count*3 and np.isfinite(normals).all(),source)
    rebuilt.normals_split_custom_set(normals.tolist())
    check(not rebuilt.validate(clean_customdata=False),source)
    for layer,uv in zip(rebuilt.uv_layers,saved_uv,strict=True):
        observed=np.empty(uv.size,dtype='f4')
        layer.data.foreach_get('uv',observed)
        check(np.array_equal(uv.ravel(),observed),layer.name)
    mid=np.empty(count,dtype='<i4');rebuilt.polygons.foreach_get('material_index',mid)
    loops=np.empty(count*3,dtype='<i4');rebuilt.loops.foreach_get('vertex_index',loops)
    check(np.array_equal(loops,new_faces.ravel())and np.array_equal(mid,mats),source)
    ob.data=rebuilt
    ob['reverse_triangles']=len(backs)-same
    ob['same_direction_triangles']=same
    print('Reinstated reverse and same-direction triangles',len(backs)-same,same,flush=True)

def build(key,rec):
    # Parent pushes only the declared stream. One worker has a single private scratch buffer.
    source=base/'current.fbx'
    length=struct.unpack('<Q',sys.stdin.buffer.read(8))[0]
    check(length==rec['fbx_bytes'],key)
    raw=sys.stdin.buffer.read(length)
    check(sha(raw)==rec['fbx_sha256'] and source.resolve()==source,key)
    source.write_bytes(raw)
    del raw
    check(sha(source.read_bytes())==rec['fbx_sha256'],key)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
    check('FINISHED' in bpy.ops.import_scene.fbx(filepath=str(source),use_anim=False,use_image_search=False,ignore_leaf_bones=False),key)
    check(not bpy.data.libraries,key)
    for im in bpy.data.images:
        if im.source=='FILE' and im.filepath and not im.packed_file:
            im['original_channel']=Path(im.filepath).name
            im.filepath=''
    # Materials remain native UE masters. Preserve the object-to-slot mapping including empty slots.
    for obj in bpy.context.scene.objects:
        if obj.type not in ('MESH','ARMATURE'):continue
        obj['ue_asset']=rec['package']
        obj['ue_slots']=json.dumps(rec['slots'],ensure_ascii=False)
        obj['ue_skeleton']=rec.get('skeleton','')
        obj['ue_lods']=json.dumps(rec.get('vertices',rec.get('triangles')))
    if rec['kind']=='StaticMesh':
        meshes=[m for m in bpy.context.scene.objects if m.type=='MESH']
        if len(meshes)==1 and len(meshes[0].data.loop_triangles)!=rec['triangles'][0]:
            preserve_reverse_faces(source,meshes[0],rec['triangles'][0])
    mesh=body()
    bones=armatures()
    check(mesh and all(m['points']>0 and m['triangles']>0 for m in mesh.values()),key)
    if rec['kind']=='StaticMesh':
        check(sum(x['triangles']for x in mesh.values())==rec['triangles'][0],('static triangles',key,mesh,rec['triangles']))
    else:
        check(len(bones)==1 and sum(x['bindings']for x in mesh.values())>0,key)
        diff=set(rec['bones'])-set(next(iter(bones.values())))
        check(diff<={rec['bones'][0],*bones},('missing bones',sorted(diff)))
        missing=set(rec['morphs'])-{k for m in mesh.values()for k in m['shapes']}
        check(not missing,('missing shapes',sorted(missing)))
    record=dict(asset=rec['package'],package_sha=rec['sha256'],fbx_sha=rec['fbx_sha256'],meshes=mesh,
                rig=sha(json.dumps(bones,sort_keys=True).encode()),bone_count=sum(map(len,bones.values())),slots=rec['slots'])
    if request['save']:
        f=dst/(key+'.blend')
        check(not f.exists()and 'FINISHED'in bpy.ops.wm.save_as_mainfile(filepath=str(f),compress=True),key)
        check('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(f),load_ui=False,use_scripts=False),key)
        check(body()==mesh and armatures()==bones,('saved data differs',key))
    return record
with (base/'results.jsonl').open('x',encoding='utf8')as report:
    for k,r in sorted(request['models'].items()):
        try:record=build(k,r)
        except Exception:record=dict(asset=r['package'],error=traceback.format_exc())
        report.write(json.dumps(record,sort_keys=True,ensure_ascii=False)+'\n')
        report.flush()
        print('WEAR',k,'error'if 'error'in record else 'done',flush=True)
with (base/'io.json').open('x',encoding='utf8')as f:json.dump(dict(inputs=sorted(inputs),blocked=blocked),f,ensure_ascii=False)
check(not blocked,blocked)
