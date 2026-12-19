"""Apply exactly the imported packages. Original meshes are frozen before writing.
Run via publish.ps1, under the existing project batch mutex."""
from stage_inputs import *
import sys,os
art_src=Path(os.environ.get('FPS_WEAPON_ART_ROOT','F:/FPSGAMEData/ArtProduction/SourceAssets/Weapons'))/tool.name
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
    current=json.loads((job/'inputs.json').read_text())
    prior=current['original']
    if not state.get('complete') or set(current['bindings'])-set(state['saved']):raise ValueError('Incomplete stage')
    files=[]
    for pkg in state['saved']:
        if pkg not in current['bindings'] and not pkg.startswith('/Game/Weapons/PitViper2011/V2_20261218/'):raise ValueError(pkg)
        for ext in ('.uasset','.ubulk','.uexp','.uptnl'):
            rel=pkg.removeprefix('/Game/')+ext
            src=stage/rel;dst=live/rel
            if ext!='.uasset' and not src.exists():continue
            sha=digest(src);old=prior.get(rel)
            if old and digest(before/rel)!=old:raise ValueError('Missing original '+rel)
            present=digest(dst) if dst.exists() else None
            if present!=sha and present!=old:raise FileExistsError(dst)
            files.append(dict(path=rel,sha256=sha,before=old,bytes=src.stat().st_size))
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
    doc=dict(version='Pit Viper V2 20261218',source=str(stage),content=str(live.resolve()),originals=str(before),packages=len(state['saved']),files=files)
    (job/'published.json').write_text(json.dumps(doc,indent=2))
    print('PV2 published',doc['packages'],'packages,',len(applied),'original meshes replaced,',sum(x['bytes'] for x in files),'bytes')
if __name__=='__main__':publish()
