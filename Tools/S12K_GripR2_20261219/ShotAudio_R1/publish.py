"""Link the new, independent R1 packages after importing in the private host."""
from pathlib import Path
import hashlib,json,shutil,os,datetime,uuid
T=Path(__file__).resolve().parent
P=T.parents[2]
B=Path(os.getenv('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name/T.name
W=P/'Work'/T.parent.name/T.name
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
data=json.loads((W/'saved.json').read_text('utf8'))
folder=Path('Weapons/Saiga12K/Shots_R1')
expected={'/Game/'+folder.as_posix()+f'/S_S12K_{k}_{i:02d}{suffix}' for i in range(1,5) for k in ('Open','Suppressed') for suffix in ('','_World')}
if {r['asset']for r in data}!=expected or len(data)!=16:raise RuntimeError('Incomplete R1')
src=B/'Native/Content'/folder
dst=P/'Content'/folder
if not dst.resolve().is_relative_to((P/'Content').resolve()):raise RuntimeError('Unexpected mount')
for row in data:
    name=Path(row['asset']).name+'.uasset'
    if sha(src/name)!=row['package_sha256']:raise RuntimeError('Staged package mismatch '+name)
    if (dst/name).exists() and sha(dst/name)!=row['package_sha256']:raise RuntimeError('Concurrent edit '+name)
dst.mkdir(exist_ok=True,parents=True)
for row in data:
    name=Path(row['asset']).name+'.uasset'
    if not (dst/name).exists():
        tmp=dst/(name+'.'+uuid.uuid4().hex+'.tmp')
        shutil.copy2(src/name,tmp)
        if sha(tmp)!=row['package_sha256']:raise RuntimeError(name)
        tmp.rename(dst/name)
    if sha(dst/name)!=row['package_sha256']:raise RuntimeError(name)
for name in ['saved.json','import.log']:shutil.copy2(W/name,B/name)
(B/'published.json').write_text(json.dumps(dict(when=datetime.datetime.now().astimezone().isoformat(),destination=str(dst),packages=data,runtime_tested=False),indent=2),'utf8')
print('S12K_R1_PUBLISHED',len(data),dst)
