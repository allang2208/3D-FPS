"""Compare FBX content after the independent authoring processes have stopped."""
from pathlib import Path
from collections import Counter
import array
import hashlib
import sys
import types
import numpy as np

from rebuild import HERE,BLENDER,FBX,WORK,PROPS,GROUPS,NAMES,sha,save,load,require,local_path,sources

def profile(f):
    module=types.ModuleType('io_scene_fbx')
    module.__path__=[str(BLENDER.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=module
    from io_scene_fbx.parse_fbx import parse
    root,version=parse(str(f))
    def child(obj,name):
        return next(x for x in obj.elems if x.id==name)
    def stable(p):
        if type(p)==bytes:
            for q in (str(f.parent.parent),f.parent.parent.as_posix()):
                p=p.replace(q.encode(),b'{ROOT}')
        return p
    objs=child(root,b'Objects').elems
    ids={x.props[0]:(i,x.id,list(map(stable,x.props[1:])))for i,x in enumerate(objs)}
    links=[(x.props[0],ids[x.props[1]],ids.get(x.props[2],0),x.props[3:]) for x in child(root,b'Connections').elems]
    fixed=[];entries={}
    def scan(node,key):
        for i,p in enumerate(node.props):
            pair=key+':'+str(i)
            if isinstance(p,array.array):
                entries[pair]=np.asarray(p)
            else:
                fixed.append((pair,stable(p)))
        counter=Counter()
        for e in node.elems:
            counter[e.id]+=1
            scan(e,key+'/'+e.id.decode()+'#'+str(counter[e.id]))
    for i,obj in enumerate(objs):
        for j,c in enumerate(obj.elems):
            scan(c,str(i)+'/'+c.id.decode()+'@'+str(j))
    scan(child(root,b'GlobalSettings'),'settings')
    return (version,list(ids.values()),links,fixed),entries

def verify_pair(a,b,group):
    layout,ref=profile(a)
    built,got=profile(b)
    require(layout==built,('structure differs',a.name))
    require(ref and ref.keys()==got.keys(), ('array count differs',a.name))
    differences={}
    for key,x in ref.items():
        y=got[key]
        if np.array_equal(x,y):
            continue
        require(group=='BENCH',(a.name,key))
        leaf=key.split('/')[-1].split('#')[0]
        if leaf in ('UV','UVIndex'):
            # Check every corner after expanding the two de-duplication tables.
            layer=key.rsplit('/',1)[0]
            if layer+'/UV' in differences:continue
            def expand(g):
                return g[layer+'/UV#1:0'].reshape(-1,2)[g[layer+'/UVIndex#1:0']]
            u,v=expand(ref),expand(got)
            cap=2.5e-7
            label=layer+'/UV'
        elif leaf in ('Tangents','Binormals'):
            u,v=x,y
            cap=1e-4
            label=key
        else:
            raise RuntimeError((a.name,key))
        require(u.shape==v.shape, ('shape differs',a.name,key))
        d=np.abs(u-v)
        maximum=float(d.max(initial=0))
        require(maximum<=cap,(a.name,key,maximum,'allowed',cap))
        differences[label]=dict(componentCount=int(d.size),changed=int(np.count_nonzero(d)),
                                maxAbsolute=maximum,limit=cap)
    pvi=ref['0/PolygonVertexIndex@3:0']
    tris=len(pvi)-2*int(np.count_nonzero(pvi<0))
    return dict(sourceSHA256=sha(a),generatedSHA256=sha(b),arrays=len(ref),
                arraysExact=sum(np.array_equal(x,got[k]) for k,x in ref.items()),
                digest={k:hashlib.sha256(v.tobytes()).hexdigest()for k,v in ref.items()},
                triangles=tris,structure=True,differences=differences)

def clean(x):
    if type(x)==dict:
        return {k:clean(v)for k,v in x.items()if k not in ('file','sha256')}
    if type(x)==list:return list(map(clean,x))
    return x

def assess(work,record):
    group=record['group']
    origin=FBX/'ExportV2' if group=='BENCH' else FBX/PROPS/'Export'
    staged=local_path(work,origin)
    names=sorted(n+'_LOD'+str(l)+'.fbx' for n in NAMES[group]for l in range(3))
    require(sorted(q.name for q in staged.glob('*.fbx'))==names,'FBX set')
    pairs={f:verify_pair(origin/f,staged/f,group)for f in names}
    docs={}
    for p in staged.glob('*.json'):
        base=load(origin/p.name)
        made=load(p)
        if group=='BENCH':
            require(clean(made)==clean(base),('manifest differs',p))
            docs[made['name']]=clean(made)
        else:
            for key,item in made['assets'].items():
                require(clean(item)==clean(base['assets'][key]),('manifest differs',p,key))
                docs[key]=clean(item)
    require(sorted(docs)==sorted(NAMES[group]),'Mesh records')
    for name,item in docs.items():
        require(len(item['lods'])==3,name)
        for lod,layer in enumerate(item['lods']):
            require(layer.get('tris',layer.get('triangles'))==pairs[name+'_LOD'+str(lod)+'.fbx']['triangles'],(name,lod))
    if group=='BENCH':
        master=FBX/'Blends/CookingWorkbench_V2.blend'
        record['master']=dict(reference=sha(master),generated=sha(local_path(work,master)))
    require(sources(group)==record['inputs'],'Source drift')
    spec=HERE.parent/group/'entry.json'
    if record['stage']=='trial' and not spec.exists():
        save(spec,record['inputs'])
    require(load(spec)==record['inputs'],'Edition mismatch')
    files=[HERE/'worker.py',HERE/'compare.py',HERE/'rebuild.py',HERE.parent/group/'rebuild.py',spec]
    if group=='BENCH':
        files.append(HERE/'master.py')
        if record['stage']=='official':
            area=work/'ReadMaster/Scene/Blends'
            meta=load(area/'master.json')
            expected=docs['SM_CookingWorkbench_V2']['colliders']
            actual=list(meta['collision'].values())
            require(len(expected)==len(actual)and all(c['yaw']==0 for c in expected),'Unexpected collision boxes')
            for box in expected:
                same=[b for b in actual if all(np.allclose(box[q],b[q],rtol=0,atol=2e-5)for q in ['size','center'])]
                require(len(same)==1,('Collision helper changed',box,actual))
                actual.remove(same[0])
            file='SM_CookingWorkbench_V2_LOD0.fbx'
            meta['export']=verify_pair(origin/file,area/file,group)
            record['independentMaster']=meta
    record.update(passed=True,fbx=pairs,manifest=docs,entry=spec.as_posix(),
                  tools={f.relative_to(HERE.parent).as_posix():sha(f)for f in files},
                  totalArrays=sum(x['arrays']for x in pairs.values()),
                  exactArrays=sum(x['arraysExact']for x in pairs.values()),rawModelCount=len(docs))
    save(work/'evidence.json',record)
    print('Verified',record['stage'],record['id'],len(pairs),record['exactArrays'],record['totalArrays'],flush=True)
