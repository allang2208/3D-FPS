"""Called by publish_closed.ps1 only, under the shared editor gate."""
from pathlib import Path
from datetime import datetime
import json,os,hashlib,shutil,uuid
T=Path(__file__).resolve().parent
P=T.parents[2]
F=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name/T.name
def read(f):return json.loads(f.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
report=read(F/'staged.json')
data=report['packages']
old=read(F.parent/'Finish11/published.json')['packages']
mesh='Weapons/Saiga12K/Detail20261018/SK_Saiga12K_Manny.uasset'
master='Weapons/Saiga12K/Finish12/M_S12K_StampedCover12.uasset'
inst='Weapons/Saiga12K/Finish11/MI_Saiga12K_ReceiverCover.uasset'
content=P/'Content'
log=(F/'compile.log').read_text('utf8',errors='ignore')
if 'LogInit: Display: Success - 0 error(s)' not in log or any(('Failed to compile Material' in line and 'Saiga12K' in line)for line in log.splitlines()):
    raise RuntimeError('Incomplete UE shader compilation')
if set(data)!={master,inst} or sha(content/mesh)!=old[mesh]['after']:raise RuntimeError('S12K revision conflict')
if sha(F/'Before'/inst)!=old[inst]['after'] or old[inst]['after']!=data[inst]['before']:raise RuntimeError('Incorrect original cover')
if (F/'published.json').is_file():
    if all(sha(content/k)==r['after'] for k,r in read(F/'published.json')['packages'].items()):
        print('Cover already published.')
        raise SystemExit(0)
    raise RuntimeError('Preserve existing receipt')
for k in [master,inst]:
    src=F/'Staged'/k
    dst=content/k
    if not dst.resolve().is_relative_to(content.resolve()) or sha(src)!=data[k]['after'] or sha(dst) not in (data[k]['before'],data[k]['after']):
        raise RuntimeError('Concurrent changes: '+k)
    backup=F/'Saved'/k
    backup.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,backup)
for k in [master,inst]:
    dst=content/k
    if sha(dst)==data[k]['after']:continue
    dst.parent.mkdir(exist_ok=True,parents=True)
    tmp=dst.with_suffix('.temp-'+uuid.uuid4().hex)
    shutil.copy2(F/'Saved'/k,tmp)
    if sha(tmp)!=data[k]['after'] or sha(dst)!=data[k]['before']:raise RuntimeError('Package changed during transfer')
    os.replace(tmp,dst)
    if sha(dst)!=data[k]['after']:raise RuntimeError('Transfer incomplete')
report.update(published=datetime.now().astimezone().isoformat(),project=str(P),method='closed project / staged SM6 material')
(F/'published.json').write_text(json.dumps(report,indent=2),'utf8')
print('S12K_COVER_PUBLISHED', inst,report['published'])
