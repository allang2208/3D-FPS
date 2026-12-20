"""Save only this task's authoring inputs, runtime changes and publication receipts."""
from pathlib import Path
import shutil,difflib,hashlib,json,os
T=Path(__file__).resolve().parent
P=T.parents[1]
W=P/'Work'/T.name
A=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=A/'SourceAssets/Weapons'/T.name/'R1'
U=A/T.name/'R1'
def put(p,to):
    to.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,to)
def digest(p):
    with p.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def save(p,j):
    p.write_text(json.dumps(j,indent=1,ensure_ascii=False),'utf8')
for p in T.iterdir():
    if p.suffix in ('.md','.py','.ps1'):put(p,B/'Recipe'/p.name)
for p in W.glob('*.bin'):put(p,B/'AKM'/p.name)
for p in (W/'Tracks').glob('*.npz'):put(p,B/'S12K'/p.name)
for name in ('catalog.json','donor.json','magmounts.json','knockout.json','Motion/ue_saiga12k.json','calibration.json'):
    put(W/name,B/name)
for name in ('readonly.json','native_saved.json','published.json','source.log','publish.log','impulse.log'):
    put(W/name,U/name)
diff=[]
for x in sorted((W/'Before').rglob('*')):
    if not x.is_file():continue
    rel=x.relative_to(W/'Before')
    put(x,B/'Before'/rel)
    put(P/rel,B/'After'/rel)
    diff.extend(difflib.unified_diff(x.read_text('utf-8-sig').splitlines(True),(P/rel).read_text('utf-8-sig').splitlines(True),fromfile='a/'+rel.as_posix(),tofile='b/'+rel.as_posix(),n=3))
(B/'S12K_AKM.patch').write_text(''.join(diff),'utf8')
for p in sorted(W.glob('build_receipt*.json')):
    r=json.loads(p.read_text('utf-8-sig'))
    log=Path(r['log'])
    put(log,U/'Build'/log.name)
    put(p,U/'Build'/p.name)
receipt=W/'build_receipt.json'
published=json.loads((W/'published.json').read_text('utf8'))
save(U/'R1.json',dict(revision='R1',source=str(B),donor='/Game/Weapons/AKM_MW19_R1/AKM/Animations',
    packages=len(published),bytes=sum(v['size'] for v in published.values()),build=json.loads(receipt.read_text('utf-8-sig')) if receipt.exists() else None,
    runtime_tested=False,nas='pending',files={p.relative_to(B).as_posix():digest(p) for p in sorted(B.rglob('*')) if p.is_file()}))
print('S12K R1',B,U)
