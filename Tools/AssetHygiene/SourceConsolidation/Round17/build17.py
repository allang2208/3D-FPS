from sources17 import *
import subprocess
from fbx14 import compare
from mesh16 import check as mesh_compare
BLENDER=Path('E:/Program Files/Blender Foundation/Blender 5.1/blender.exe')
def inputs(g):
    m=baseline(g);doc=load(record(g)/'connections.json')
    if g=='A762':
        doc['masters']={n:v for n,v in doc['masters'].items()if n in primary(g)}
        require(len(doc['masters'])==4 and 'Factory_A762_V2_Master'in doc['masters'],g)
    sources={n:dict(source=s,sha=m[s]['sha256'])for n,s in doc['shared'].items()}
    t=dict(gun=g,masters=doc['masters'])
    for v in t['masters'].values():
        n=v['source'];require(v['sha']==m[n]['sha256'],n);sources[n]=dict(source=n,sha=v['sha'])
    if g=='AKM':
        for label,p in [('magazine',D/'ExtMagPattern20260919/export_tangents.py'),('aegis',U/'AKMCrystalShield_20261224/export_akm_aegis_fbx.py')]:
            n=rel(p);t[label]=n;sources[n]=dict(source=n,sha=m[n]['sha256'])
    t.update(files=sources)
    return t
def statement(g,live):
    return load(edition(g))['authoring'] if live else inputs(g)
def assemble(g,root,live,variant=None):
    require(root.resolve()==root and not root.exists()and root.is_relative_to(ROOT/'Work'),root)
    spec=variant or statement(g,live);root.mkdir(parents=True)
    hashes={}
    for n,info in spec['files'].items():
        src=actual(info['source']);dst=root/n
        require(plain(src)and dst.resolve()==dst and dst.is_relative_to(root)and not any(k in n for k in ['Before/','Backup_','/Work/','RetiredSources','/trash/']),n)
        savecopy(src,dst,info['sha']);hashes[n]=info['sha']
    for name,r in spec['masters'].items():
        p=root/r['source']
        scene=Scene(p)
        links={s:'//'+os.path.relpath(root/n,p.parent).replace('\\','/') for s,n in r['links'].items()if not s.startswith('//')}
        if links:
            # Replace only file path fields in unpacked image datablocks in the private copy.
            raw=bytearray(scene.raw);modified=set()
            for code,t,ptr,i,length,cnt in blocks(raw):
                if code!=b'IM\0\0':continue
                start=i+416
                s=raw[start:start+1024].split(b'\0')[0].decode('utf8')
                if s in links:
                    data=links[s].encode();require(len(data)<1024,s);raw[start:start+1024]=data.ljust(1024,b'\0');modified.add(s)
            require(modified==set(links),name)
            p.write_bytes(raw);hashes[r['source']]=sha(p)
        check=parse(Scene(p))
        for s in check['libraries']+[a[2]for a in check['external']]:
            require(s.startswith('//'),s)
            target=(p.parent/s[2:]).resolve(strict=True)
            require(target.is_relative_to(root)and target.relative_to(root).as_posix()in hashes,s)
    dump(root/'source.json',dict(**spec,inputs=hashes))
    savecopy(HERE/'author17.py',root/'author17.py',sha(HERE/'author17.py'))
    cmd=[str(BLENDER),'-b','--factory-startup','--disable-autoexec','-t','2','--python-exit-code','47','--python',str(root/'author17.py'),'--',str(root)]
    print(now(),g,'checkout',len(hashes),flush=True)
    with (root/'author.log').open('xb')as f:
        proc=subprocess.run(cmd,cwd=root,env=dict(os.environ,PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1'),stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    if proc.returncode:
        print((root/'author.log').read_text(encoding='utf8',errors='replace')[-920:]);raise RuntimeError(proc.returncode)
    report=load(root/'report.json')
    reads=load(root/'reads.json')
    require(set(report)==set(spec['masters'])and not reads['denied']and {k0.lower()for k0 in hashes}<=set(reads['seen']),g)
    return report
def sign(b):
    return {n:dict(**ident(p),sha256=sha(p))for n,p in table(b).items()}
def verify(g,label):
    b=WORK/g/label;prod=b/'Output'
    meta=load(b/'source.json');z=load(b/'report.json');r=record(g)
    require(not load(b/'reads.json')['denied'],b)
    for n,h in meta['inputs'].items():require(sha(b/n)==h,n)
    if g=='AKM':
        p=actual(meta['masters']['GripReference']['source']).with_suffix('.fbx')
        a=compare(p,prod/p.name);require(a['changed']==0 and a['per_curve']==[401],a);z['p03']=a
        for name,row in meta['masters'].items():
            if name not in ('Aegis','Magazine'):continue
            d=actual(row['source']).parent
            if name=='Aegis':d=d/'FBX'
            for p in sorted(d.glob('*.fbx')):
                diff=mesh_compare(p,prod/p.name)
                print(p.name,str(diff)[:260],flush=True)
                # FBX tangents are computed on export. Compare angles rather than rejecting
                # equal surfaces because of a few float32 ULPs in a normalized basis.
                from mesh16 import mesh
                import numpy as np
                ref,_=mesh(p);test,_=mesh(prod/p.name)
                angles={}
                for channel,delta in diff.items():
                    require(('Tangent'in channel or 'Binormal'in channel)and isinstance(delta[1],float),p)
                    x=ref[channel].reshape(-1,3);y=test[channel].reshape(-1,3)
                    ln=np.linalg.norm(x,axis=1);rn=np.linalg.norm(y,axis=1)
                    require(np.array_equal(ln==0,rn==0)and np.max(abs(ln-rn))<1e-5,channel)
                    angle=float(np.rad2deg(np.arctan2(np.linalg.norm(np.cross(x,y),axis=1),np.sum(x*y,axis=1))).max())
                    require(angle<.001,(channel,angle));angles[channel]=angle
                if not (b/'directions').exists():(b/'directions').mkdir()
                dump(b/'directions'/(p.stem+'.json'),angles)
    if label=='Official':require(load(r/('Trial.json'if g=='AKM'else 'AssetsTrial.json'))==z,g)
    dump(r/(label+'.json'),z);dump(r/(label+'-files.json'),sign(b))
    print(now(),g,len(z),'matched')
if __name__=='__main__':
    g,label=sys.argv[1:3]
    if len(sys.argv)==3:assemble(g,WORK/g/label,label=='Official')
    verify(g,label)
