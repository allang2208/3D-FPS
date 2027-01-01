"""Isolated part builds. The geometry worker receives no earlier geometry or approved binary output."""
from build17 import *
import numpy as np
def contracts():
    g='A762';base=baseline(g);paths={};sc={};refs={};groups={}
    def add(p):
        n=rel(p);require(sha(p)==base[n]['sha256'],p);paths[n]=sha(p);return n
    for key,p in primary(g).items():
        label=key.split('_')[0]
        if 'Calibrated'in key:continue
        sc[label]=add(p)
        if label=='Factory':sc['Sights']=sc[label]
        d=p.parents[1]/'Exports';meta=load(d/'manifest.json')
        for item in meta.get('reused_v2_parts',[]):
            orig=Path(item['abs_file'])
            require(orig==P/'A762V2_20261209/Exports'/item['file']and sha(orig)==base[rel(orig)]['sha256'],orig)
        groups[label]=[]
        for q in sorted(d.glob('*.bin')):
            n=rel(q);h=base[n]['sha256'];require(sha(q)==h and q.name not in refs,q)
            refs[q.name]=dict(source=n,sha=h)
            role='Sights'if label=='Factory'and 'Sight'in q.stem else label
            groups.setdefault(role,[]).append(q.stem)
    require(len(refs)==31,g)
    builders={}
    for key,d,n in [('Factory','A762V2','step3_author_a762_v2_blender'),('EmRail','A762EMRail','step1_author_a762_em_rail_blender'),('Copper','A762EMRail','step1b_split_copper_slot'),('Amethyst','A762Amethyst','step1_author_a762_amethyst_blender'),('Magazines','A762MagsV2','step2_author_a762_mags_blender')]:
        builders[key]=add(TOOLS/(d+'_20261209')/(n+'.py'))
    return dict(inputs=paths,groups=groups,scenes=sc,builders=builders,frames=add(D/'A762ReceiverGrip20261001/Input/frames.json')),refs
def create(b,spec):
    require(not b.exists()and b.resolve()==b and b.is_relative_to(ROOT/'Work'),b)
    for n,h in spec['inputs'].items():savecopy(actual(n),b/n,h)
    dump(b/'job.json',spec);savecopy(HERE/'parts762.py',b/'parts762.py',sha(HERE/'parts762.py'))
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','46','--python',str(b/'parts762.py'),'--',str(b)]
    with (b/'build.log').open('xb')as f:
        proc=subprocess.run(cmd,cwd=b,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:print((b/'build.log').read_text(encoding='utf8',errors='replace')[-670:]);raise RuntimeError(proc.returncode)
def decode(p):
    with p.open('rb')as f:
        head=json.loads(f.readline());n=head['vertices'];t=head['triangles']
        data={k:np.fromfile(f,dtype=dt,count=c)for k,dt,c in [('co','<f4',n*3),('tri','<i4',t*3),('norm','<f4',t*9),('uv','<f4',t*6*head['uv_sets'])]}
        require(not f.read(1)and all(np.isfinite(v).all()for v in data.values()),p)
        return head,data
def compare_parts(b,refs):
    require(set(table(b/'Parts'))==set(refs),b)
    doc={}
    for n,x in refs.items():
        p=actual(x['source']);require(sha(p)==x['sha'],n)
        z=b/'Parts'/n;a,aa=decode(p);q,qq=decode(z)
        diff={k:(float(np.max(np.abs(v-qq[k])))if len(v)==len(qq[k])else [len(v),len(qq[k])])for k,v in aa.items()if not np.array_equal(v,qq[k])}
        if diff or a!=q:print(n,a==q,diff)
        doc[n]=dict(headerMatch=a==q,vertices=a['vertices'],triangles=a['triangles'],differences=diff,sha256=sha(z))
    return doc
def verify(label):
    g='A762';r=record(g);b=WORK/g/label;live=label=='PartsLive'
    spec,refs=contracts()if not live else (load(edition(g))['parts'],load(r/'parts-refs.json'))
    if not b.exists():create(b,spec)
    require(spec==load(b/'job.json')and not load(b/'reads.json')['bad'],b)
    doc=compare_parts(b,refs)
    require(all(x['headerMatch']and not x['differences']for x in doc.values()),'part delta')
    if live:require(load(r/'PartsTrial.json')==doc,label)
    else:dump(r/'parts-refs.json',refs)
    dump(r/(label+'.json'),doc);dump(r/(label+'-files.json'),sign(b))
    print(now(),label,len(doc),'parts',sum(x['triangles']for x in doc.values()))
if __name__=='__main__':verify(sys.argv[1])
