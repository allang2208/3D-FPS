"""Offline scene-use verification; the comparison packages never enter the isolated supplier."""
from pathlib import Path
import sys,subprocess,os,shutil,json,re,datetime,hashlib,itertools
from collections import Counter
import numpy as np
here=Path(__file__).resolve().parent
root=here.parents[4]
lib=here.parents[1]/'WeaponCloseout'
sys.path[:0]=[str(lib),str(here)]
# The shared reader does not need to load bakery scripts during comparison.
def need(c,detail):
    if not c:raise ValueError(detail)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def get(p):return json.loads(p.read_bytes())
def matches(p,q):
    buckets={}
    for i,x in enumerate(p):
        buckets.setdefault(tuple(np.floor(x[0]*1000).astype(int)),[]).append(i)
    owner=[];seen=set()
    offsets=[(0,0,0)]+[v for v in itertools.product((-1,0,1),repeat=3) if any(v)]
    for j,tri in enumerate(q):
        def lookup():
            for k in range(3):
                v=tri[[(k+i)%3 for i in range(3)]]
                cell=np.floor(v[0]*1000).astype(int)
                for d in offsets:
                    for i in buckets.get(tuple(cell+d),()):
                        if i not in seen and np.abs(v-p[i]).max()<2e-5:return i,k
            raise ValueError(('unmatched triangle',j))
        i,k=lookup()
        owner.append((i,k))
        seen.add(i)
    need(len(seen)==len(p)==len(q),'triangle count')
    return np.asarray(owner).T
def compare(folder,out,label,item,refs):
    from produce import read
    name='SM_BakeryCounter'+label
    current=root/refs[name+'.uasset']
    path=folder/(name+'.npz')
    q,w,nn,meta=read(current)
    source=out['products'][item]['origin']
    need((meta['material'],meta['slots'])==(source['material'],source['slots']),label)
    with np.load(path,allow_pickle=False)as z:
        p,uv,no=z['xyz'],z['uv'],z['normals']
    i,k=matches(p,q)
    rows=np.arange(len(i))[:,None]
    col=(k[:,None]+np.array([0,1,2]))%3
    pos=float(abs(p[i]-q[rows,col]).max())
    delta=float(abs(no[i]-nn[rows,col]).max())
    need(np.array_equal(uv[i],w[rows,col]),label+' UV')
    need(pos<1e-5 and delta<.004,(pos,delta))
    fbx=root/refs['SM_'+label+'.fbx']
    digest=hashlib.md5(fbx.read_bytes()).hexdigest()
    for f in (current,folder/('SM_'+label+'.uasset')):
        need(re.search(rb'"FileMD5"\s*:\s*"([0-9a-fA-F]+)"',f.read_bytes())[1].decode().lower()==digest,f)
    return dict(package=refs[current.name],fbxImport=digest,sha256=sha(current),positionMaxCm=pos,normalMax=delta,
                uvHalfExact=True,orientedTriangles=len(i),pitch=90,materialSlotsExact=True,**meta)
def main(stage,batch):
    need(stage in ('trial','official')and re.fullmatch('[a-zA-Z0-9_-]{1,48}',batch),'stage, batch')
    dest=root/'Work/BreadScene-01a2cd38'/batch
    need(not dest.exists() and dest.resolve()==dest,dest)
    f=dest/'producer';f.mkdir(parents=True)
    spec=get(here/'inputs.json');refs={}
    toolpaths=[Path(__file__).resolve(),here/'inputs.json',here/'produce.py',lib/'blocks.py',lib/'mesh_layers.py']
    files={}
    for path,h in spec['files'].items():
        src=root/path
        need(sha(src)==h,src)
        files[src.resolve().as_posix()]=h
        refs[src.name]=path
        if path in spec['stage']:
            shutil.copyfile(src,f/src.name)
            need(sha(f/src.name)==h,src)
    for file in toolpaths[2:]:shutil.copyfile(file,f/file.name)
    subprocess.run([sys.executable,'-I','-B','-X','utf8',str(f/'produce.py')],cwd=f,check=True)
    # Only now resolve the two independent comparison targets.
    sys.path.insert(0,str(f))
    out=get(f/'placed.json')
    products={k:compare(f,out,n,k,refs)for k,n in [('bread','Bread'),('baguette_bread','Baguette')]}
    need(Counter(a['role']for a in out['oven'])=={'BakingRoundLoaf':3,'BakingLongLoaf':2},'oven')
    expected=get(root/refs['upgrade-receipt.json'])['build']['placements']
    roles=('RoundLoaf','LongLoaf','BasketLoaf','BasketBaguette','BakingRoundLoaf','BakingLongLoaf')
    need(Counter(a['role']for a in out['current'])=={k:expected[k] for k in roles if k in expected},'upgrade placements')
    need(all((root/'Content'/(a['path'][6:]+'.uasset')).is_file() for a in out['current']),'current display')
    need(all((root/'Content'/(a['path'][6:]+'.uasset')).is_file() for a in out['oven']+out['display']),'asset')
    routes={}
    for path,terms in spec['references'].items():
        lines=(root/path).read_text(encoding='utf-8-sig').splitlines()
        routes[path]={term:[i for i,s in enumerate(lines,1)if term in s]for term in terms}
        need(all(routes[path].values()),routes[path])
    for item,info in out['products'].items():
        rec=info['definition']
        need(rec['spoilDays']==8 and rec['grid_w']==1 and rec['grid_h']==(1 if item=='bread'else 3),item)
        need((root/'Content/ColdSteelData'/rec['ue_icon']).is_file(),item)
    ev=dict(id='BRD-SCENE-R01',stage=stage,passed=True,at=datetime.datetime.now().astimezone().isoformat(),
        tools={p.relative_to(root).as_posix():sha(p)for p in toolpaths},inputs=dict(files=files),
        comparison=products,placement=out,consumers=routes,runtimeTested=False)
    with (dest/'evidence.json').open('x',encoding='utf8')as s:json.dump(ev,s,indent=2,ensure_ascii=False)
    print(stage,{k:a['orientedTriangles']for k,a in products.items()},len(out['display']),len(out['oven']),[len(v['loot'])for v in out['products'].values()])
if __name__=='__main__':main(*sys.argv[1:])
