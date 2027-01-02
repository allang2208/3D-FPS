"""Read-only re-export of the four active meat variants. No leather or gameplay updates."""
from pathlib import Path
import array,hashlib,json,os,re,shutil,subprocess,sys,types
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
BINARY=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
ART=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Items/WildlifeLoot20261207')
RECIPE=ROOT/'Tools/WildlifeLoot20261207/author_wildlife_loot_models.py'
NAMES=('SM_RawMeatChunk','SM_RoastedMeatChunk','SM_RawLargeSteak','SM_RoastedLargeSteak')
ENTRY=HERE/'inputs.json'
KEY='CF-MEAT-R01'
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def write(p,x):
    with p.open('x',encoding='utf8')as f:json.dump(x,f,ensure_ascii=False,indent=2)
def require(ok,n):
    if not ok:raise ValueError(n)

def profile(path):
    pkg=types.ModuleType('io_scene_fbx')
    pkg.__path__=[str(BINARY.parent/'5.1/scripts/addons_core/io_scene_fbx')]
    sys.modules['io_scene_fbx']=pkg
    from io_scene_fbx.parse_fbx import parse
    tree,version=parse(str(path))
    objs=next(z for z in tree.elems if z.id==b'Objects')
    remap={o.props[0]:(i,o.id,o.props[1:])for i,o in enumerate(objs.elems)}
    conn=next(z for z in tree.elems if z.id==b'Connections')
    links=[(x.props[0],remap[x.props[1]],remap.get(x.props[2],0),x.props[3:])for x in conn.elems]
    arrays={};params=[]
    def scan(x,k):
        for i,v in enumerate(x.props):
            s=k+':'+str(i)
            if isinstance(v,array.array):
                arrays[s]=[v.typecode,len(v),hashlib.sha256(v.tobytes()).hexdigest()]
            else:
                if isinstance(v,bytes) and v.lower().endswith(b'.png'):
                    v=v.replace(b'\\',b'/').split(b'/')[-1]
                params.append((s,v))
        counts=Counter()
        for c in x.elems:
            counts[c.id]+=1
            scan(c,k+'/'+c.id.decode()+'#'+str(counts[c.id]))
    for i,o in enumerate(objs.elems):
        for j,c in enumerate(o.elems):scan(c,f'{i}/{c.id.decode()}#{j}')
    scan(next(x for x in tree.elems if x.id==b'GlobalSettings'),'Global')
    return (version,list(remap.values()),links,params),arrays

def compare(ref,out):
    a,x=profile(ref);b,y=profile(out)
    if a!=b:
        for i,(left,right)in enumerate(zip(a,b)):
            if left!=right:print(i,str(next(((l,r)for l,r in zip(left,right)if l!=r),None))[:310])
    require(a==b,ref)
    require(x and x==y,(ref,[k for k in set(x)|set(y)if x.get(k)!=y.get(k)]))
    return dict(source=sha(ref),generated=sha(out),structure=True,arrays=len(x),exact=x)
def run(stage,label):
    require(ROOT==Path.cwd() and re.fullmatch('[A-Za-z0-9_-]{1,52}',label) and stage in ('trial','official'),'usage: trial|official new-label')
    dest=ROOT/'Work/RoastMeat-01a2cd38'/label
    require(dest.resolve()==dest and not dest.exists(),dest)
    files={RECIPE.name:RECIPE,'producer.py':HERE/'producer.py',**{'Blends/'+n+'.blend':ART/'Blends'/(n+'.blend')for n in NAMES}}
    spec=dict(id=KEY,engine=sha(BINARY),files={rel:dict(source=p.as_posix(),sha256=sha(p))for rel,p in files.items()})
    if stage=='official' or ENTRY.exists():require(load(ENTRY)==spec,'Production edition changed')
    dest.mkdir(parents=True)
    for name in ('Blends','Maps','Export','temp','settings'):(dest/name).mkdir()
    for k,p in files.items():
        require(p.resolve()==p,p)
        shutil.copyfile(p,dest/k)
        require(sha(dest/k)==spec['files'][k]['sha256'],p)
    cmd=[str(BINARY),'-b','-t','2','--factory-startup','--offline-mode','--disable-autoexec','--python-exit-code','9','--python',str(dest/'producer.py')]
    with (dest/'run.log').open('xb')as log:
        z=subprocess.run(cmd,cwd=dest,stdout=log,stderr=subprocess.STDOUT,env={**os.environ,'TMP':str(dest/'temp'),'TEMP':str(dest/'temp'),'BLENDER_USER_RESOURCES':str(dest/'settings'),'PYTHONDONTWRITEBYTECODE':'1'},creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(z.returncode==0,dest/'run.log')
    generated=load(dest/'generation.json')
    originals={q['mesh_name']:q for q in load(ART/'authoring_manifest.json')['items']}
    evidence={}
    for n in NAMES:
        entry=generated['scene'][n]
        require(entry['lods']==originals[n]['lods'],entry)
        require(len(entry['images'])==3 and all(sha(ART/'Maps'/p)==h for p,h in entry['images'].items()),entry)
        for suffix in ('','_LOD1','_LOD2'):
            f=n+suffix+'.fbx'
            evidence[f]=compare(ART/'Export'/f,dest/'Export'/f)
    require(all(sha(p)==spec['files'][k]['sha256']for k,p in files.items()),'Source drift')
    if not ENTRY.exists() and stage=='trial':write(ENTRY,spec)
    require(load(ENTRY)==spec,'Entry changed')
    write(dest/'evidence.json',dict(id=KEY,stage=stage,passed=True,inputs=spec,command=cmd,generated=generated,fbx=evidence,totalArrays=sum(x['arrays']for x in evidence.values()),entry=sha(ENTRY),ueRun=False))
    print(stage,len(evidence),sum(x['arrays']for x in evidence.values()))
if __name__=='__main__':run(*sys.argv[1:])
