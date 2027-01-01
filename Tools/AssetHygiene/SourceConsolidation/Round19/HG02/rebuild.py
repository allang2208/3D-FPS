"""Blender 5.1 -b --factory-startup --disable-autoexec -t 2 --python-exit-code 1 -P rebuild.py -- <Weapons> <ViperInspectRound tools> <new folder>"""
from pathlib import Path
import sys,json,hashlib,shutil
import bpy,numpy as np

args=[Path(i).resolve() for i in sys.argv[sys.argv.index('--')+1:]]
library,tools,dest=args[:3]
source=args[3] if len(args)>3 else library
dest.mkdir(parents=True,exist_ok=False)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
ref=library/'ViperInspectRound_20261229'
recipe=tools/'build.py'
inputs=json.loads((ref/'inputs.json').read_text(encoding='utf8'))
sources=[inputs['source'],str(Path(inputs['source']).with_name('rigs.json'))]+[i['source'] for i in inputs['variants']]
record={'blender':bpy.app.version_string,'recipe':sha(recipe),'sources':{},'results':{}}
for name in sources:
    p=source/name
    out=dest/name
    out.parent.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(p,out)
    record['sources'][name]=sha(out)
    if sha(p)!=sha(out):raise ValueError(name)
for row in inputs['variants']:
    if (source==library and record['sources'][row['source']]!=row['source_sha256']) or sha(ref/row['file'])!=row['sha256']:raise ValueError(row['file'])
# Replace only the post-export read of the old UE package hash. Never import or publish.
s=recipe.read_text(encoding='utf-8-sig')
key="prior=digest(project/'Content'/(pkg[6:]+'.uasset'))"
if s.count(key)!=1:raise ValueError('recipe changed')
s=s.replace(key,'prior=None')
built=dest/ref.name
sys.argv=['blender','--',str(built)]
exec(compile(s,str(recipe),'exec'),{'__file__':str(recipe),'__name__':'__main__'})
def signature(p):
    bpy.ops.wm.open_mainfile(filepath=str(p),load_ui=False)
    result={}
    if bpy.data.libraries:raise ValueError('external library')
    for ob in bpy.context.scene.objects:
        if ob.type not in ('MESH','ARMATURE'):continue
        h=hashlib.sha256()
        def add(data):h.update(repr(data).encode())
        def col(items,key,n,typ=np.float32):
            arr=np.empty(len(items)*n,dtype=typ)
            items.foreach_get(key,arr)
            h.update(arr.tobytes())
        add((ob.name,ob.type,np.array(ob.matrix_world).tolist()))
        m=ob.data
        if ob.type=='ARMATURE':
            for b in m.bones:add((b.name,b.parent and b.parent.name,np.array(b.matrix_local).tolist(),tuple(b.tail_local)))
            result[ob.name]=[len(m.bones),h.hexdigest()]
            continue
        col(m.vertices,'co',3)
        col(m.loops,'vertex_index',1,np.int32)
        col(m.polygons,'loop_total',1,np.int32)
        col(m.polygons,'material_index',1,np.int32)
        col(m.corner_normals,'vector',3)
        add([x and x.name for x in m.materials])
        add([g.name for g in ob.vertex_groups])
        for v in m.vertices:add([(g.group,g.weight) for g in v.groups])
        for l in m.uv_layers:
            add(l.name)
            col(l.data,'uv',2)
        for l in m.color_attributes:
            add((l.name,l.domain,l.data_type))
            col(l.data,'color',4)
        keys=m.shape_keys.key_blocks if m.shape_keys else []
        for k in keys:
            add((k.name,k.value,k.relative_key.name))
            col(k.data,'co',3)
        result[ob.name]=[len(m.vertices),len(m.polygons),len(m.materials),len(keys),h.hexdigest()]
    return result
for row in inputs['variants']:
    name=row['file']
    src=(ref/name).with_suffix('.blend')
    output=(built/name).with_suffix('.blend')
    old=signature(src)
    new=signature(output)
    record['results'][name]=dict(baseline=old,current=new,equal=bool(old) and old==new,fbx_sha256=sha(built/name),baseline_fbx_sha256=sha(ref/name))
(dest/'comparison.json').write_text(json.dumps(record,indent=2),encoding='utf8')
if not all(row['equal'] for row in record['results'].values()):raise ValueError('carrier mismatch')
