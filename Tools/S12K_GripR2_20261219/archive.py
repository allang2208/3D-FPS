"""Archive the concept art, source tracks, offline contact results and the latest editor build."""
from pathlib import Path
import shutil,difflib,hashlib,json,os
T=Path(__file__).resolve().parent
P=T.parents[1]
W=P/'Work'/T.name
A=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
B=A/'SourceAssets/Weapons'/T.name
U=A/T.name/'R2'
V=A.parent/'ArtReviews'/T.name
def put(p,to):
    to.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(p,to)
def digest(p):
    with p.open('rb') as src:return hashlib.file_digest(src,'sha256').hexdigest()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,j):
    p.write_text(json.dumps(j,indent=1,ensure_ascii=False),'utf8')
for p in T.iterdir():
    if p.suffix in ('.md','.py','.ps1'):put(p,B/'Recipe'/p.name)
for d in ('Tracks','R1','R2'):
    for p in (W/d).rglob('*'):
        if p.is_file():put(p,B/'Motion'/p.relative_to(W))
for p in W.glob('*.npz'):
    if not p.name.endswith('_field.npz'):put(p,B/'Motion'/p.name)
for p in W.glob('*.json'):
    if p.name.endswith('_measure.json') or p.name in ['handoff.json','detail.json','summary.json','sprint_skin.json']:
        put(p,V/'Motion'/p.name)
    elif not p.name.startswith('build_'):
        put(p,B/'Motion'/p.name)
for name in ('catalog.json','additional.json','final_saved.json','detail_final_saved.json','published.json','capture.log','publish.log','playback.log','save_more.log','read_more.log','Priming_publish.log','live.log'):
    p=W/name
    if p.is_file():put(p,U/p.name)
diff=[]
for x in sorted((W/'Before').rglob('*')):
    if not x.is_file():continue
    rel=x.relative_to(W/'Before')
    put(x,B/'Before'/rel)
    put(P/rel,B/'After'/rel)
    diff.extend(difflib.unified_diff(x.read_text('utf-8-sig').splitlines(True),(P/rel).read_text('utf-8-sig').splitlines(True),fromfile='a/'+rel.as_posix(),tofile='b/'+rel.as_posix(),n=3))
(B/'S12K_GripR2.patch').write_text(''.join(diff),'utf8')
for p in sorted(W.glob('build_receipt*.json')):
    log=Path(read(p)['log'])
    put(log,U/'Build'/log.name)
    put(p,U/'Build'/p.name)
receipt=W/'build_receipt.json'
published=read(W/'published.json')
save(U/'R2.json',dict(revision='R2',source=str(B),concept=str(V/'Concept01'),visual_replacement=False,
    packages=len(published),bytes=sum(v['size'] for v in published.values()),build=read(receipt) if receipt.exists() else None,
    offline_contact_measurement=str(V/'Motion'),runtime_tested=False,nas='pending',files={p.relative_to(B).as_posix():digest(p) for p in sorted(B.rglob('*')) if p.is_file()}))
print('S12K R2',B,U)
