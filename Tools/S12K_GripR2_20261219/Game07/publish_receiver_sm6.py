"""Publish the compiled master only, preserving the V7 baseline in Before."""
from pathlib import Path
import datetime, json, os, shutil, hashlib
Z=Path(__file__).resolve().parent
P=Z.parents[2]
B=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/Z.parent.name/Z.name
R=B/'ReceiverSM6'
W=P/'Work'/Z.parent.name/Z.name/'ReceiverSM6'
read=lambda p:json.loads(p.read_text('utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
rel=Path('Weapons/Saiga12K/Photo07/M_S12K_Stamped07.uasset')
report=read(R/'staged.json')
src=R/'staged'/rel
prev=R/'Before'/rel
out=P/'Content'/rel
author=B/'Native/Content'/rel
saved=R/'editor'/rel
if sha(src)!=report['after'] or sha(prev)!=report['before']:raise RuntimeError('Different work version')
log=(W/'compile_receiver_sm6.log').read_text('utf8',errors='replace')
if not all(s in log for s in ['shaderplatform="PCD3D_SM6"','S12K_COMPILE','LogInit: Display: Success - 0 error(s)']):raise RuntimeError('SM6 build incomplete')
fail=[s for s in log.splitlines() if ('Failed to compile Material' in s and 'Photo07' in s) or 'error: ' in s and 'Material.ush' in s]
if fail:raise RuntimeError(fail[0])
if saved.exists():
 if sha(saved)!=sha(out):raise RuntimeError('Live editor changed the material')
 src=saved
for dest in (out,author):
 if sha(dest) not in (sha(prev),sha(src),report['after']):raise RuntimeError('New edit to '+str(dest))
def publish(dest):
 if sha(dest)==sha(src):return
 if sha(dest)!=sha(prev):raise RuntimeError('Concurrent edit to '+str(dest))
 temp=dest.with_suffix('.receiverstage')
 with temp.open('xb')as f:f.write(src.read_bytes())
 if sha(temp)!=sha(src) or sha(dest)!=sha(prev):raise RuntimeError('Material changed during publish')
 os.replace(temp,dest)
if not saved.exists():publish(out)
publish(author)
receipt=B/'published.json'
old=read(receipt);entry=old['packages'][rel.as_posix()]
if not (R/'Before/published.json').exists():shutil.copy2(receipt,R/'Before/published.json')
if entry['after']==sha(prev):
 entry['after']=sha(out);entry['bytes']=out.stat().st_size
 old['size']=sum(x['bytes']for x in old['packages'].values())
 old['receiver_sm6']='ReceiverSM6/published.json'
 receipt.write_text(json.dumps(old,ensure_ascii=False,indent=1),'utf8')
for f in ['repair_receiver_sm6.log','compile_receiver_sm6.log']:shutil.copy2(W/f,R/f)
report.update(after=sha(out),scope='master only',shader_platform='PCD3D_SM6',published=datetime.datetime.now().astimezone().isoformat(),source=str(src),previous=str(prev),target=str(out),instances=8)
(R/'published.json').write_text(json.dumps(report,indent=2),'utf8')
print('S12K_PUBLISHED',report['published'],report['target'])
