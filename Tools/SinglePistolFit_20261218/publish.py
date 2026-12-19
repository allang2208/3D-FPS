"""Publish just the pre-existing single-hand assets listed by the import and icon stage."""
from dependencies import *
import os
stage=lab/'Edit/Content';before=lab/'Before/Content'
art_src=Path('F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons')/tool.name
def atomic(src,dst,expected=None):
    dst.parent.mkdir(exist_ok=True,parents=True)
    tmp=dst.with_name(dst.name+'.pv2-'+str(os.getpid())+'.tmp')
    with src.open('rb') as inp,tmp.open('xb') as out:
        shutil.copyfileobj(inp,out,1024*1024)
    if expected is None:
        tmp.rename(dst)
    else:
        if digest(dst)!=expected:raise FileExistsError(dst)
        os.replace(tmp,dst)
def publish():
    state=json.loads((job/'fit_save.json').read_text())
    prior=json.loads((job/'inputs.json').read_text())
    if not state.get('complete') or not (job/'comparison.json').exists():raise ValueError('Incomplete single pistol revision')
    files=[]
    for pkg in state['saved']:
        if not pkg.startswith('/Game/'):raise ValueError(pkg)
        for ext in (['.uasset','.png'] if '/ColdSteelData/Icons/' in pkg else ['.uasset']):
            rel=pkg.removeprefix('/Game/')+ext
            src=stage/rel
            if ext=='.png':mirror(job/'Export'/src.name,src)
            dst=live/rel
            sha=digest(src);old=prior[rel]
            if digest(before/rel)!=old:raise ValueError('Missing original '+rel)
            if digest(dst) not in (sha,old):raise FileExistsError(dst)
            if old!=sha:files.append(dict(path=rel,sha256=sha,before=old,bytes=src.stat().st_size))
    files.sort(key=lambda f:(f['before'] is not None,'Textures/' not in f['path'],'/MI_' in f['path']))
    applied=[]
    try:
        for row in files:
            rel=row['path'];dst=live/rel
            if dst.exists() and digest(dst)==row['sha256']:continue
            atomic(stage/rel,dst,row['before'])
            if row['before']:applied.append(row)
    except Exception:
        for item in reversed(applied):
            p=item['path'];atomic(before/p,live/p,item['sha256'])
        raise
    doc=dict(version='Single pistol fit 20261218',source=str(stage),content=str(live.resolve()),originals=str(before),packages=len(state['saved']),files=files)
    (job/'published.json').write_text(json.dumps(doc,indent=2))
    print('Single pistol fit',doc['packages'],'packages,',len(applied),'files replaced,',sum(x['bytes'] for x in files),'bytes')
if __name__=='__main__':publish()
