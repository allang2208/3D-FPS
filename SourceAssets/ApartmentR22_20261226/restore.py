"""Restore ONLY the recorded dependencies of the apartment, never overwrite a package."""
from pathlib import Path
import json, hashlib, sys, os, time, shutil
from concurrent.futures import ThreadPoolExecutor
here=Path(__file__).resolve().parent
project=here.parents[1]
work=project/'Work'/here.name
root=Path('F:/FPSGAMEData/ArtProduction/AssetHygiene')
nas=Path('Y:/备份/FPSGAME_AssetClean_20261221')
content=project/'Content'
level='/Game/GameMaps/L_CyberpunkApartment'
def emit(file,obj):
    file.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def digest(file):
    with file.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def key(p):
    if not p.startswith('/Game/') or '..' in p or '\\' in p or ':' in p: raise ValueError(p)
    return 'Content/'+p[6:]
graph=json.loads((root/'ue5_native_graph.json').read_text(encoding='utf8'))
def closure(seeds):
    seen=set()
    q=list(seeds)
    while q:
        p=q.pop()
        if p in seen: continue
        seen.add(p)
        q.extend(graph['edges_all'].get(p,[]))
    return seen
packages=closure([level,'/Game/CitySampleBuildings/Material/M_Bldg_Prop',
    '/Game/SoulCity/Environment/Meshes/Foliage/SM_Aspen_Tree_01'])
records={}
for line in (root/'Clean_20261221/manifest.jsonl').read_text(encoding='utf8').splitlines():
    r=json.loads(line)
    rel=r['nas_rel']
    if not rel.startswith('Content/'): continue
    p='/Game/'+rel[8:].rsplit('.',1)[0]
    if p in packages:
        assert rel==key(p)+Path(rel).suffix and Path(r['nas_backup'])==nas/rel
        assert Path(r['path'])==Path('F:/FPSGAMEData')/rel
        assert Path(rel).suffix.lower() in ('.umap','.uasset','.ubulk','.uptnl','.uexp')
        records[rel]=r
gaps={p:graph['missing_refs'][p] for p in sorted(packages) if p in graph['missing_refs']}
plan={'map':level,'baseline':graph['generated_at'],'direct':len(graph['edges_all'][level]),'packages':len(packages),'preexisting_redirects_or_gaps':gaps,'in_clean_manifest':len(records),'bytes':sum(r['bytes'] for r in records.values())}
print(plan,flush=True)
emit(work/'packages.json',sorted(packages))
emit(work/'recover_plan.json',list(records.values()))
def restore(rel):
    record=records[rel]
    src=nas/rel
    dest=project/rel
    sha=record['sha256']
    tmp=dest.with_name(dest.name+'.ap22partial')
    try:
        physical=Path(str(dest.resolve()).removeprefix('\\\\?\\'))
        physical.relative_to(content.resolve())
        if dest.exists():
            status='present' if digest(dest)==sha else 'protected_change'
        else:
            if not src.is_file() or src.stat().st_size!=record['bytes']: raise RuntimeError('NAS unavailable or length differs')
            dest.parent.mkdir(parents=True,exist_ok=True)
            if not tmp.exists():
                with src.open('rb') as f, tmp.open('xb') as out:
                    shutil.copyfileobj(f,out,1024*1024)
            if digest(tmp)!=sha: raise RuntimeError('hash mismatch '+str(tmp))
            os.utime(tmp,(time.time(),record['mtime']))
            tmp.rename(dest) # Windows rename cannot replace an existing target
            if digest(dest)!=sha: raise RuntimeError('readback mismatch')
            status='restored'
        return [rel,status,sha]
    except Exception as e: return [rel,'error',str(e)]
if '--restore' in sys.argv:
    assert content.resolve()==Path('F:/FPSGAMEData/Content') and nas.is_dir()
    assert records[key(level)+'.umap']['sha256']=='5c9a649cb5aba94876c73e72ed0af40f980e90a61998f9273f4795adab72f230'
    log=[]
    with (work/'copy.jsonl').open('a',encoding='utf8') as f,ThreadPoolExecutor(max_workers=6) as pool:
        def note(x):
            log.append(x)
            f.write(json.dumps(x,ensure_ascii=False)+'\n');f.flush()
            if len(log)%250==0 or x[1]=='error': print(len(log),x[:2],flush=True)
        for x in pool.map(restore,sorted(k for k in records if not k.endswith('.umap'))): note(x)
        if not any(x[1]=='error' for x in log): note(restore(key(level)+'.umap'))
    plan['copies']={s:sum(1 for x in log if x[1]==s) for s in ('restored','present','protected_change','error')}
    emit(work/'copies.json',log)
missing=[]
for p in sorted(packages):
    meta=graph['packages'][p]
    f=project/(key(p)+('.umap' if meta['is_map'] else '.uasset'))
    if not f.is_file() or (meta['file_count']>1 and sum(f.with_suffix(e).is_file() for e in ('.umap','.uasset','.uexp','.ubulk','.uptnl'))!=meta['file_count']):
        missing.append(p)
plan['missing_after']=missing
emit(here/'recovery.json',plan)
print('Missing:',len(missing),missing[:6],plan.get('copies'),flush=True)
