"""Rebuild the shared leaf and binding offline with Blender. Run at the project root."""
import array
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys,types
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
ENGINE=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
LIB=ROOT/'SourceAssets'
SOURCE=LIB/'AlchemyManualPersistentLeaves20261016'
INPUTS=[SOURCE/'author_model.py',LIB/'AlchemyManualBindingTangents20261016/repair_binding_uv.py',
        LIB/'AlchemyManualFinePress20261016/AlchemyManualFinePress.blend',HERE/'worker.py']
KEY='BK-LEAF-R01'

def require(ok,detail):
    if not ok:
        raise RuntimeError(detail)

def sha(path):
    with path.open('rb')as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def save(path,data):
    with path.open('x',encoding='utf8')as file:
        json.dump(data,file,ensure_ascii=False,indent=2)

def load(path):
    return json.loads(path.read_bytes())

def profile(path):
    # FBX IDs, header timestamp and the absolute source root are not stable export data.
    mod=types.ModuleType('io_scene_fbx')
    mod.__path__=[str(ENGINE.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=mod
    from io_scene_fbx.parse_fbx import parse
    tree,version=parse(str(path))
    groups=next(x for x in tree.elems if x.id==b'Objects')
    ids={obj.props[0]:(i,obj.id,obj.props[1:]) for i,obj in enumerate(groups.elems)}
    connect=next(x for x in tree.elems if x.id==b'Connections')
    links=[(c.props[0],ids[c.props[1]],ids.get(c.props[2],0),*c.props[3:]) for c in connect.elems]
    fixed=[];values={}
    def scan(node,key):
        for n,p in enumerate(node.props):
            k=key+':'+str(n)
            if isinstance(p,array.array):
                values[k]=(p.typecode,len(p),hashlib.sha256(p.tobytes()).hexdigest())
            elif node.id==b'Node' and isinstance(p,int) and p in ids:
                fixed.append((k,ids[p]))
            else:
                if isinstance(p,bytes):
                    for base in (str(path.parent),path.parent.as_posix()):
                        p=p.replace(base.encode('utf8'),b'{EXPORT}')
                fixed.append((k,p))
        cnt=Counter()
        for child in node.elems:
            cnt[child.id]+=1
            scan(child,key+'/'+child.id.decode()+'#'+str(cnt[child.id]))
    for i,obj in enumerate(groups.elems):
        for j,child in enumerate(obj.elems):
            scan(child,str(i)+'/'+child.id.decode()+'@'+str(j))
    return (version,list(ids.values()),links,fixed),values

def compare(ref,out):
    a,x=profile(ref);b,y=profile(out)
    if a!=b:
        for i,(u,v) in enumerate(zip(a,b)):
            if u!=v:
                print('unequal structure',i,str(next(((l,r) for l,r in zip(u,v) if l!=r),None))[:320])
        raise RuntimeError(ref)
    changed=[k for k in set(x)|set(y)if x.get(k)!=y.get(k)]
    require(x and not changed,(ref,changed[:8]))
    return dict(original=sha(ref),rebuilt=sha(out),structure=True,arrays=len(x),exactArrays=x)

def build(mode,label):
    require(ROOT==Path.cwd() and mode in ('trial','official') and re.fullmatch('[A-Za-z0-9_-]{1,48}',label),'Invalid job')
    dest=ROOT/'Work/BookLeaf-01a2cd38'/label
    require(dest.resolve()==dest and not dest.exists(),'Fresh workspace required')
    entry=HERE/'inputs.json'
    expected=dict(id=KEY,inputs={p.relative_to(ROOT).as_posix():sha(p)for p in INPUTS},blender=sha(ENGINE))
    if mode=='official' or entry.exists():
        require(load(entry)==expected,'Dependencies changed')
    dest.mkdir(parents=True)
    for name in ('tmp','settings',SOURCE.name+'/Export'):
        (dest/name).mkdir(parents=True)
    for p in INPUTS:
        rel=p.relative_to(LIB) if p.is_relative_to(LIB) else Path(p.name)
        out=dest/rel
        out.parent.mkdir(parents=True,exist_ok=True)
        require(p.resolve()==p and not out.exists(),p)
        shutil.copyfile(p,out)
        require(sha(out)==expected['inputs'][p.relative_to(ROOT).as_posix()],p)
    cmd=[str(ENGINE),'-b','--factory-startup','--offline-mode','--disable-autoexec','-t','2',
         '--python-exit-code','12','--python',str(dest/'worker.py')]
    with (dest/'author.log').open('xb')as log:
        proc=subprocess.run(cmd,cwd=dest,stdout=log,stderr=subprocess.STDOUT,
            env={**os.environ,'TEMP':str(dest/'tmp'),'TMP':str(dest/'tmp'),
                 'BLENDER_USER_RESOURCES':str(dest/'settings'),'PYTHONDONTWRITEBYTECODE':'1'},
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(proc.returncode==0,dest/'author.log')
    facts=load(dest/'result.json')
    require(facts['vertices']==2450 and abs(facts['thickness']-.032)<1e-6,facts)
    # The script kept the original leaf but adopted a later binding UV repair.
    # ManualV9's pre-fix binding is historical. The repaired binding was saved as ManualV10.
    refs=[SOURCE/'Export/SK_BookLeafTemplate.fbx',
          LIB/'AlchemyManualBindingTangents20261016/Export/SM_AlchemyManualBinding.fbx']
    comparisons={p.name:dict(source=p.relative_to(ROOT).as_posix(),
                     **compare(p,dest/SOURCE.name/'Export'/p.name))for p in refs}
    require(len(comparisons)==2,comparisons)
    require(all(sha(ROOT/r)==h for r,h in expected['inputs'].items()),'Drift')
    if mode=='trial' and not entry.exists():
        save(entry,expected)
    require(load(entry)==expected,'Entry changed')
    save(dest/'evidence.json',dict(id=KEY,stage=mode,passed=True,inputs=expected,command=cmd,authoring=facts,
        fbx=comparisons,sceneSHA256=sha(dest/SOURCE.name/'AlchemyManualPersistentLeaves.blend'),ueRun=False))
    print(mode,dest,sum(x['arrays'] for x in comparisons.values()))

if __name__=='__main__':
    build(*sys.argv[1:])
