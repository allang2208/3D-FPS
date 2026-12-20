from pathlib import Path
import re,hashlib,shutil,json,os
T=Path(__file__).resolve().parent;P=T.parents[2]
Y=P/'Work'/T.name;Z=Path('F:/FPSGAMEData/ArtProduction')/T.name
def read(p):return json.loads(p.read_text('utf8'))
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def init():
    a=read(Y/('initial.json' if (Y/'initial.json').exists() else 'reading.json'))['meshes']
    jobs={}
    for k,m in a.items():
        if m['type']!='StaticMesh' or m['lods']!=1 or m['nanite']!=False:continue
        rev='DualRevolverReload20261022/' in k and (m['tri'][0]>1500)
        mag=Path(k).name in ['SM_DropMag_'+t for t in ('ash12','m16a2','m4a1','hk416','qbz191')]
        if rev or mag:jobs[k]={'lods':[1.,.071,.027] if rev and not k.endswith('Loader') else [1.,.155,.052],'original':m}
    if len(jobs)<1:raise ValueError('No receivers')
    pending=[k[6:] for k in jobs];seen=set()
    while pending:
        q=pending.pop()
        if q in seen or not re.fullmatch('[a-zA-Z0-9_/-]+',q):continue
        seen.add(q)
        src=P/'Content'/(q+'.uasset')
        if not src.is_file():continue
        if len(seen)>550:raise RuntimeError('Unexpected dependency set')
        target=Z/'Stage/Content'/(q+'.uasset')
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():shutil.copy2(src,target)
        if '/Game/'+q in jobs:
            path=Z/'Before/Content'/(q+'.uasset')
            path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():shutil.copy2(src,path)
            if digest(path)!=digest(src):raise RuntimeError('Asset changed')
            jobs['/Game/'+q]['before']=digest(src)
        with src.open('rb')as h:pending.extend(p.decode()for p in re.findall(rb'/Game/([A-Za-z0-9_/-]+)',h.read(262144)))
    (Y/'lod_jobs.json').write_text(json.dumps(jobs,indent=1),'utf8')
    print('Input',len(jobs),'static meshes',len(seen),'references')
if __name__=='__main__':init()
