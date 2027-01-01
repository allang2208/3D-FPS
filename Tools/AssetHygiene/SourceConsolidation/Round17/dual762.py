"""Compare both action families in the previous authoring steps against the retained mount datum."""
from build17 import *
PART=D/'A762Meshy20260920'
def dual_spec():
    m=baseline('A762');s=load(R11/'preserved.json')['dual'];rows={};scenes0={}
    reg=load(ED/'AKMCoreCollection_20261231.json')
    for n,v in reg['shared'].items():
        if not (n.endswith('.TGA')or Path(n).name in ('RIG_AssaultRifle.blend','RIG_UE5_Manny.blend')):continue
        p=D/v['source'];require(m[rel(p)]['sha256']==v['sha256'],n)
        rows[rel(D/n)]=dict(source=rel(p),sha=v['sha256'])
    for n,roles in s.items():
        if '/Refinement0'not in n:continue
        name=rel(D/n);scenes0[name]=roles;rows[name]=dict(source=name,sha=m[name]['sha256'])
    require(len(scenes0)==4 and len(rows)==12,scenes0)
    return dict(scenes=scenes0,files=rows)
def keep(spec):
    s={n:q for n,q in spec['scenes'].items()if '/Refinement04/'in n}
    return dict(scenes=s,files={n:q for n,q in spec['files'].items()if n in s or n not in spec['scenes']})
def rebuild(b,spec):
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/'Work'),b)
    for n,v in spec['files'].items():savecopy(actual(v['source']),b/n,v['sha'])
    dump(b/'use.json',dict(scenes=spec['scenes'],inputs={n:v['sha']for n,v in spec['files'].items()}))
    savecopy(HERE/'links762.py',b/'links762.py',sha(HERE/'links762.py'))
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','46','--python',str(b/'links762.py'),'--',str(b)]
    with (b/'open.log').open('xb')as f:
        proc=subprocess.run(cmd,cwd=b,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:print((b/'open.log').read_text(encoding='utf8',errors='replace')[-870:]);raise RuntimeError(proc.returncode)
    d=load(b/'result.json');ref=d[next(iter(keep(spec)['scenes']))]
    require(len(ref)==22 and not load(b/'reads.json')['bad'],b)
    return ref,d
def verify(label):
    g='A762';b=WORK/g/label;r=record(g)
    spec=dual_spec()if label=='DualTrial'else load(edition(g))['rig_reference']
    ref,d=rebuild(b,spec)
    for n,res in d.items():
        print(n,len(res),sum(v['total']for v in res.values()),[key for key,x in res.items()if ref.get(key)!=x][:5],flush=True)
        require(ref==res,n)
    if label=='DualLive':require(load(r/'DualTrial.json')==ref,label)
    dump(r/(label+'.json'),ref);dump(r/(label+'-files.json'),sign(b));dump(r/(label+'-scenes.json'),d)
if __name__=='__main__':verify(sys.argv[1])
