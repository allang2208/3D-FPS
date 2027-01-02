"""Portable in-process build for current editable UE-origin inputs. No installed Content or Work dependency."""
from pathlib import Path
import sys,os,hashlib,math,json,struct,array,wave,zlib
import numpy as np
sys.dont_write_bytecode=True
base=Path(sys.argv[-1]).resolve(strict=True)
job=sys.argv[-2]
out=base/('Motion'if job=='motion'else 'Models');out.mkdir()
seen=set();denied=[]
def need(ok,k):
    if not ok:raise RuntimeError(str(k))
def guard(event,args):
    if event in ('subprocess.Popen','os.system','socket.connect'):raise RuntimeError(event)
    if event!='open'or not isinstance(args[0],(str,bytes)):return
    p=os.path.normcase(os.path.abspath(os.fsdecode(args[0])))
    if p.startswith(os.path.normcase(str(base))+'\\'):
        seen.add(os.path.relpath(p,base).replace('\\','/'));return
    if p.startswith(('d:\\','f:\\','y:\\','\\\\')):denied.append(p);raise RuntimeError(p)
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(raw):return hashlib.sha256(raw).hexdigest()
def dump(p,d):
    with p.open('x',encoding='utf8')as f:json.dump(d,f,ensure_ascii=False,sort_keys=True)
if job=='motion':
    import platform
    platform.uname()
    from PIL import Image
else:
    import bpy
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.use_auto_save_temporary_files=False
sys.addaudithook(guard)
manifest=read(base/'live.json')
for n,h in manifest['sources'].items():
    p=base/n
    need(p.is_relative_to(base)and p.resolve(strict=True)==p and sha(p)==h,p)
report={}
rigs=manifest['rigs'];gun=manifest['gun']
def preserve_reverse_faces(source,ob,count):
    # Keep repeated faces of either winding. UVs, normals and materials are copied by corner.
    # Split those indices in the editable scene only. Keep every authored corner in order.
    sys.path.insert(0,str(base))
    from mesh16 import mesh
    raw,slots=mesh(source)
    points=raw['/Vertices'].reshape(-1,3).astype('f4')
    triangles=raw['/PolygonVertexIndex'].reshape(-1,3).copy()
    triangles[:,2]=-triangles[:,2]-1
    old=ob.data
    coords=np.empty(len(old.vertices)*3,dtype='f4');old.vertices.foreach_get('co',coords)
    need(len(triangles)==count and np.array_equal(points.ravel(),coords),('local frame',source,points[0],coords[:3]))
    uvs=sum(k.startswith('/LayerElementUV/UVIndex')for k in raw)
    need(len(old.materials)==len(slots)and len(old.uv_layers)==uvs and uvs>=1 and not old.vertex_colors,(source,len(old.uv_layers),uvs,len(old.materials),len(slots)))
    _,ix=np.unique(np.sort(triangles,axis=1),axis=0,return_index=True)
    backs=np.setdiff1d(np.arange(count),ix)
    need(len(ix)==len(old.loop_triangles)and len(backs)>0,source)
    primary={tuple(sorted(triangles[j])):tuple(triangles[j]) for j in ix}
    forward=0
    for j in backs:
        a,b,c=primary[tuple(sorted(triangles[j]))]
        if tuple(triangles[j]) in [(a,b,c),(b,c,a),(c,a,b)]:forward+=1
        else:need(tuple(triangles[j])in [(a,c,b),(c,b,a),(b,a,c)],j)
    new_faces=triangles.copy()
    new_faces[backs]=len(points)+np.arange(len(backs)*3,dtype='<i4').reshape(-1,3)
    all_points=np.concatenate((points,points[triangles[backs]].reshape(-1,3)))
    need(np.array_equal(all_points[new_faces],points[triangles]),source)
    rebuilt=bpy.data.meshes.new(old.name+'_TwoSided')
    rebuilt.from_pydata(all_points.tolist(),[],new_faces.tolist())
    for mat in old.materials:rebuilt.materials.append(mat)
    mats=raw['/LayerElementMaterial/Materials'].astype('<i4')
    rebuilt.polygons.foreach_set('material_index',mats)
    saved_uv=[]
    for index,original in enumerate(old.uv_layers):
        suffix='#'*index
        uv=raw['/LayerElementUV/UV'+suffix].reshape(-1,2)[raw['/LayerElementUV/UVIndex'+suffix]].astype('<f4')
        need(len(uv)==count*3 and np.isfinite(uv).all(),source)
        layer=rebuilt.uv_layers.new(name=original.name,do_init=False)
        layer.data.foreach_set('uv',uv.ravel())
        saved_uv.append(uv)
    rebuilt.uv_layers.active_index=old.uv_layers.active_index

    rebuilt.polygons.foreach_set('use_smooth',np.ones(count,dtype=bool))
    rebuilt.update()
    normals=raw['/LayerElementNormal/Normals'].reshape(-1,3)
    need(len(normals)==count*3 and np.isfinite(normals).all(),source)
    rebuilt.normals_split_custom_set(normals.tolist())
    need(not rebuilt.validate(clean_customdata=False),source)
    for layer,uv in zip(rebuilt.uv_layers,saved_uv,strict=True):
        observed=np.empty(uv.size,dtype='f4')
        layer.data.foreach_get('uv',observed)
        need(np.array_equal(uv.ravel(),observed),layer.name)
    mid=np.empty(count,dtype='<i4');rebuilt.polygons.foreach_get('material_index',mid)
    loops=np.empty(count*3,dtype='<i4');rebuilt.loops.foreach_get('vertex_index',loops)
    need(np.array_equal(loops,new_faces.ravel())and np.array_equal(mid,mats),source)
    ob.data=rebuilt
    ob['reverse_triangles']=len(backs)-forward
    ob['repeated_triangles']=forward
    print('Reinstated repeated triangles',len(backs),forward,flush=True)
def models():
    for key,v in sorted(rigs.items()):
        source=base/v['file']
        bpy.ops.wm.read_factory_settings(use_empty=True)
        need('FINISHED'in bpy.ops.import_scene.fbx(filepath=str(source),use_anim=False,use_image_search=False,ignore_leaf_bones=False),source)
        objects=[o for o in bpy.context.scene.objects if o.type=='MESH']
        need(objects,key);mesh={}
        for ob in objects:
            m=ob.data;m.calc_loop_triangles()
            if v['type']=='mesh' and len(objects)==1 and len(m.loop_triangles)!=v['triangles']:
                preserve_reverse_faces(source,ob,v['triangles'])
                m=ob.data;m.calc_loop_triangles()
            h=hashlib.sha256()
            for items,field,count,dt in [(m.vertices,'co',3,'<f4'),(m.loops,'vertex_index',1,'<i4'),(m.polygons,'material_index',1,'<i4')]:
                a=np.empty(count*len(items),dtype=dt)
                items.foreach_get(field,a)
                need(np.isfinite(a).all(),key);h.update(a.tobytes())
            for uv in m.uv_layers:
                a=np.empty(len(uv.data)*2,dtype='f4');uv.data.foreach_get('uv',a);need(np.isfinite(a).all(),key);h.update(a.tobytes())
            weights=hashlib.sha256()
            if ob.vertex_groups:
                for vert in m.vertices:
                    for group in vert.groups:
                        need(0<=group.weight<=1 and 0<=group.group<len(ob.vertex_groups),ob.name)
                        weights.update(struct.pack('<If',group.group,group.weight))
                for group in ob.vertex_groups:weights.update(group.name.encode()+b'\0')
            morphs={}
            if m.shape_keys:
                for block in m.shape_keys.key_blocks:
                    a=np.empty(len(block.data)*3,dtype='<f4')
                    block.data.foreach_get('co',a);need(np.isfinite(a).all(),block.name)
                    morphs[block.name]=digest(a.tobytes())
            mesh[ob.name]=dict(reinstated=ob.get('reverse_triangles',0),repeated=ob.get('repeated_triangles',0),weights=weights.hexdigest(),morphs=morphs,v=len(m.vertices),t=len(m.loop_triangles),uv=len(m.uv_layers),sha=h.hexdigest(),groups=len(ob.vertex_groups))
        if v['type']=='rig':
            arm,=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
            names={b.name for b in arm.data.bones}
            rig_info={b.name:dict(parent=b.parent.name if b.parent else None,bind=[list(row)for row in b.matrix_local]) for b in arm.data.bones}
            need(len(names)>=len(v['bones'])-1 and any(t['groups']>0 for t in mesh.values()),(key,len(names)))
            need(set(v['bones'])-names<={arm.name,'SK_M4_Infima','Armature',v['bones'][0]},(key,sorted(set(v['bones'])-names)[:8]))
        else:need(sum(z['t']for z in mesh.values())==v['triangles'],(key,mesh,v['triangles']))
        for i in bpy.data.images:
            if i.source=='FILE'and not i.packed_file and i.filepath:
                i['source_slot']=Path(i.filepath).name
                i.filepath=''
        for obj in objects:obj['ue_package']=v['asset']
        dest=out/(key+'.blend')
        need('FINISHED'in bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True),key)
        need('FINISHED'in bpy.ops.wm.open_mainfile(filepath=str(dest),load_ui=False,use_scripts=False),key)
        after={o.name:[len(o.data.vertices),len(o.data.loop_triangles),len(o.data.uv_layers)] for o in bpy.context.scene.objects if o.type=='MESH'}
        need(after=={k:[t['v'],t['t'],t['uv']]for k,t in mesh.items()},key)
        report[key]=dict(mesh=mesh,rig=rig_info if v['type']=='rig'else None,asset=v['asset'],slots=v['slots'],lods=v['lods'])
        print('MODEL',key,len(mesh),flush=True)
def motion():
    # Recreate complete frame arrays from constant and varying author channels.
    anim={};audio={};icons={}
    for key,t in sorted(manifest['animations'].items()):
        with np.load(base/t['file'],allow_pickle=False)as z:
            values=np.repeat(z['reference'][None],t['keys'],axis=0)
            values[:,z['varying'],:]=z['keyed']
        need(digest(values.tobytes())==t['pose']and values.shape==(t['keys'],t['bones'],10),key)
        need(np.all(np.isfinite(values))and np.max(np.abs(np.linalg.norm(values[:,:,3:7],axis=2)-1.))<.0002,key)
        fields={'pos':values[:,:,:3],'rot':values[:,:,3:7],'scl':values[:,:,7:],'fps':np.array([t['rate']])}
        fn=out/(key+'.npz');np.savez_compressed(fn,**fields)
        with np.load(fn,allow_pickle=False)as f:
            need(all(np.array_equal(f[n],v)for n,v in fields.items()),fn)
        anim[key]=dict(keys=t['keys'],frames=t['keys'],rate=t['rate'],sha=t['pose'],path=t['asset'],file=fn.name)
    for key,t in sorted(manifest['waves'].items()):
        # Normalize the RIFF container while preserving PCM, channel layout and original rate.
        source=base/t['file'];buf=source.read_bytes()
        need(buf[:4]==b'RIFF'and buf[8:12]==b'WAVE',key);i=12;chunks={}
        while i+8<=len(buf):
            name,n=struct.unpack_from('<4sI',buf,i);i+=8
            need(i+n<=len(buf),(source,i,n,len(buf)));chunks[name]=buf[i:i+n];i+=n+(n&1)
        codec,ch,hz,bs,block,bits=struct.unpack_from('<HHIIHH',chunks[b'fmt '])
        pcm=chunks[b'data'];need(len(pcm)>0 and codec in (1,3,65534) and len(pcm)%block==0,key)
        payload=b'WAVE'
        for n in (b'fmt ',b'fact',b'data'):
            if n in chunks:
                v=chunks[n];payload+=struct.pack('<4sI',n,len(v))+v+b'\0'*(len(v)%2)
        path=out/(key+'.wav');path.write_bytes(b'RIFF'+struct.pack('<I',len(payload))+payload)
        need(path.read_bytes().endswith(pcm+b'\0'*(len(pcm)%2)),path)
        audio[key]=dict(asset=t['asset'],rate=hz,channels=ch,bits=bits,frames=len(pcm)//block,pcm=digest(pcm))
    for key,v in sorted(manifest['icons'].items()):
        im=Image.open(base/v).convert('RGBA')
        p=out/(key+'.png');im.save(p)
        with Image.open(p)as z:need(im.tobytes()==z.convert('RGBA').tobytes(),key)
        icons[key]=dict(pixels=digest(im.tobytes()),size=list(im.size))
    report.update(animations=anim,audio=audio,icons=icons)
    dump(out/'controller.json',dict(gun=gun,tracks={n:[t['body'],t.get('track_names',[])]for n,t in manifest['animations'].items()},bones=manifest['bones'],clips=anim))
    dump(out/'bindings.json',dict(reimport=manifest["reimport"],shared=manifest["shared"],assets=manifest['bindings'],options=manifest['options'],bodies=rigs))
    print('REBUILT',gun,len(anim),len(audio),len(icons),flush=True)
if job=='motion':motion()
else:models()
need(not denied,denied);dump(base/(job+'.json'),report);dump(base/(job+'-reads.json'),dict(paths=sorted(seen),denied=denied))
