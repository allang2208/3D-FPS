"""Only replace the original four mesh packages after the new upper material is installed."""
from dependencies import *
import os
before=lab/'Before/Content'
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
    state=json.loads((job/'ue_import.json').read_text())
    prior=json.loads((job/'inputs.json').read_text())['original']
    folder='/Game/'+host+'SlideRear20261218/'
    allowed={'/Game/'+x for x in paths.values()}|{folder+'Materials/MI_PV2_Upper'}|{folder+'Textures/T_PV2_Upper_'+k for k in ['NormalDX','ORM','BaseColor','WS1']}
    if not state.get('complete') or set(state['saved'])!=allowed:raise ValueError('Incomplete slide package list')
    files=[]
    for pkg in state['saved']:
        if not pkg.startswith('/Game/'):raise ValueError(pkg)
        for ext in ['.uasset','.ubulk','.uexp','.uptnl']:
            rel=pkg.removeprefix('/Game/')+ext
            src=stage/rel
            if ext!='.uasset' and not src.exists():continue
            dst=live/rel
            sha=digest(src);old=prior.get(rel)
            if old and digest(before/rel)!=old:raise ValueError('Missing original '+rel)
            if (digest(dst) if dst.exists() else None) not in (sha,old):raise FileExistsError(dst)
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
    doc=dict(version='Viper rear 20261218',source=str(stage),content=str(live.resolve()),originals=str(before),packages=len(state['saved']),files=files)
    (job/'published.json').write_text(json.dumps(doc,indent=2))
    print('Viper rear',doc['packages'],'packages,',len(applied),'files replaced,',sum(x['bytes'] for x in files),'bytes')

if __name__=='__main__':publish()
