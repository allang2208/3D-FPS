"""Build native MeshDescription exchanges for imported meshes whose historical records diverge.
The source is the live UE editor mesh, never a retired import, cooked copy, or an archive.
Does not synthesize an original FBX, or replace a hand-authored Blender project.
"""
from pathlib import Path
import gzip,json,hashlib,os,sys,shutil,subprocess
H=Path(__file__).resolve().parent
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,d):p.write_text(json.dumps(d,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n',encoding='utf-8')
def read(p):return json.loads(p.read_bytes())
if sys.argv[1]=='emit':
    sys.path.insert(0,str(H))
    import native,numpy as np
    hashes={}
    for name,info in read(H/'inputs.json').items():
        p=H/'packages'/(name[6:]+'.uasset')
        assert sha(p)==info['hash']
        data=p.read_bytes()
        rows=native.slots(data)
        parts=[]
        for i,row in enumerate(rows):
            start=row['offset']
            path=H/'geometry'/name[6:]/('mesh-'+str(i)+'.meshdescription')
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb')as f:
                for block in native.unpack_chunks(data,start):f.write(block)
            xyz=native.positions(data,start)
            assert hashlib.sha256(xyz.tobytes()).hexdigest()==row['position_sha256']
            with path.with_suffix('.npy').open('xb')as f:np.save(f,xyz,allow_pickle=False)
            parts.append(dict(description=sha(path),positions=sha(path.with_suffix('.npy')),materialSlots=row['import_slots'],vertices=len(xyz),bounds=[row['min_cm'],row['max_cm']]))
        hashes[name]=parts
    dump(H/'generated.json',hashes)
else:
    R=H.parents[4];key,mode,target=sys.argv[1:];ident='SD-'+key+'-R01'
    here=H.parent/ident
    edition=R/'SourceAssets/ProductionMasters_20261228/SiteNPCIcons'/ident
    dst=Path(target).resolve();dst.mkdir(parents=True,exist_ok=False)
    parsers=H.parents[1]/'ArcanaRetirement/Monster'
    if mode=='isolated':
        links=json.loads(gzip.decompress((edition/'import-links.json.gz').read_bytes()))['groups']
        plan={k:v for group in links.values()for k,v in group if v['class']=='StaticMesh' and any(a[3]!='same bytes' for a in v.get('source',[]))}
        assert plan
        dump(edition/'surface.json',dict(meshes=plan,tools={p.relative_to(R).as_posix():sha(p)for p in [parsers/'native.py',parsers/'formats.py',H/'surface.py']}))
    else:assert mode=='official'
    spec=read(edition/'surface.json')
    for k,h in spec['tools'].items():
        p=R/k
        assert sha(p)==h
        shutil.copyfile(p,dst/p.name)
    for k,entry in spec['meshes'].items():
        p=R/'Content'/(k[6:]+'.uasset');q=dst/'packages'/(k[6:]+'.uasset')
        q.parent.mkdir(parents=True,exist_ok=True)
        assert sha(p)==entry['hash']
        shutil.copyfile(p,q)
    dump(dst/'inputs.json',spec['meshes'])
    subprocess.run([sys.executable,'-B','-I',str(dst/'surface.py'),'emit'],cwd=dst,check=True)
    result=read(dst/'generated.json')
    limited=[k for k,v in result.items()if not v]
    record=dict(packages=len(result),payloads=sum(map(len,result.values())),vertices=sum(i['vertices']for v in result.values()for i in v),generated=sha(dst/'generated.json'),limited=limited)
    print(key,mode,str(record)[:320],flush=True)
    if mode=='official':
        assert read(here/'surface-isolated.json')==record
        (edition/'surface-metrics.json.gz').write_bytes(gzip.compress((dst/'generated.json').read_bytes(),mtime=0))
    dump(here/('surface-'+mode+'.json'),record)
