"""Only called inside the publish_closed.ps1 editor gate."""
from pathlib import Path
from datetime import datetime
import sys,os,json,shutil,hashlib,uuid
T=Path(__file__).resolve().parent
P=T.parents[2]
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name
F=B/T.name
def read(p):return json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.now().astimezone().isoformat()
if sys.argv[1:] not in ([],['--restore-finish12']):raise ValueError('Unknown mode')
restore=len(sys.argv)>1
cfg=read(T/'cover.json')
k=cfg['instance'][6:]+'.uasset'
master=cfg['parent'][6:]+'.uasset'
mesh='Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset'
dst=P/'Content'/k
if not dst.resolve().is_relative_to((P/'Content').resolve()):raise RuntimeError('Wrong project mount')
if sha(P/'Content'/mesh)!=read(B/'Finish11/published.json')['packages'][mesh]['after']:raise RuntimeError('S12K mesh changed')
old=read(B/'Finish12/published.json')['packages']
if sha(P/'Content'/master)!=old[master]['after']:raise RuntimeError('Parent changed')
report=read(F/('published.json' if restore else 'staged.json'))
if set(report['packages'])!={k}:raise RuntimeError('Unexpected material scope')
row=report['packages'][k]
if row['before']!=old[k]['after'] or sha(F/'Before'/k)!=row['before']:raise RuntimeError('Missing original')
if restore:
    src=F/'Before'/k
    start,end=row['after'],row['before']
else:
    log=(F/'compile.log').read_text('utf8',errors='replace')
    if 'LogInit: Display: Success - 0 error(s)' not in log or any('Failed to compile Material' in s and 'Saiga12K' in s for s in log.splitlines()):
        raise RuntimeError('S12K shader compilation incomplete')
    src=F/'Saved'/k
    src.parent.mkdir(parents=True,exist_ok=True)
    if not src.exists():shutil.copy2(F/'Staged'/k,src)
    start,end=row['before'],row['after']
if sha(src)!=end:raise RuntimeError('Source mismatch')
if sha(dst)!=end:
    if sha(dst)!=start:raise RuntimeError('Preserving concurrent changes')
    tmp=dst.with_suffix('.cover13-'+uuid.uuid4().hex)
    shutil.copy2(src,tmp)
    if sha(tmp)!=end or sha(dst)!=start:raise RuntimeError('Changed while publishing')
    os.replace(tmp,dst)
    if sha(dst)!=end:raise RuntimeError('Transfer incomplete')
if restore:
    (F/'restored.json').write_text(json.dumps(dict(package=k,restored=stamp(),sha256=end),indent=2),'utf8')
    print('S12K restored Finish12')
else:
    report.update(published=stamp(),project=str(P),method='staged SM6 material instance')
    (F/'published.json').write_text(json.dumps(report,indent=2),'utf8')
    print('S12K Finish13 published',k)
