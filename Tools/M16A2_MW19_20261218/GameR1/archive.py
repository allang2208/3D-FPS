"""Keep the R1 handoff inside the M16 production batch. No shared file rollback."""
import difflib,hashlib,os,sys,json,shutil
from pathlib import Path
T=Path(__file__).resolve().parent;P=T.parents[2];W=P/'Work'/T.parent.name;U=W/T.name
art=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
D=art/T.parent.name/'Game_R1'
A=art/'SourceAssets/Weapons'/T.parent.name/'Game_R1'
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(p.read_text('utf8'))
def put(p,d):
    d.parent.mkdir(exist_ok=True,parents=True)
    if not d.exists():shutil.copyfile(p,d)
    elif sha(p)!=sha(d):raise RuntimeError('Preserve prior version '+str(d))
def source():
    for p in (U/'Tracks').rglob('*.npz'):put(p,A/p.relative_to(U))
    for file in ['rigs.json','catalog.json']:put(U/file,A/file)
    for p in U.glob('*.json.gz'):put(p,A/'Compressed'/p.name)
    print('Saved track sources to',A)
def finish(build):
    result=read(U/'published.json')
    motion=read(U/'motion.json');hit=read(U/'contact.json')
    edits=[];patch=[]
    for p in sorted((U/'After').rglob('*')):
        if not p.is_file():continue
        rel=p.relative_to(U/'After');orig=U/'Before'/rel
        edits.append(dict(path=rel.as_posix(),before=sha(orig) if orig.exists() else None,after=sha(p)))
        if not orig.exists():put(p,D/rel);continue
        patch.extend(difflib.unified_diff(orig.read_text('utf8').splitlines(1),p.read_text('utf8').splitlines(1),'a/'+rel.as_posix(),'b/'+rel.as_posix(),n=3))
    (U/'integration.patch').write_bytes(''.join(patch).encode('utf8'))
    for file in ['integration.patch','published.json','native_saved.json','contact.json','motion.json','readonly.json','sample.log','publish.log','rigs.log']:
        put(U/file,D/file)
    logfile=P/'Saved/BuildEditor'/Path(build).name
    if 'Result: Succeeded' not in logfile.read_text('utf8',errors='replace'):raise RuntimeError('Missing successful build')
    put(logfile,D/logfile.name)
    for p in T.iterdir():
        if p.is_file():put(p,D/'Recipe'/p.name)
    meta=dict(version='M16A2 MW19 Game R1',date='2026-12-19',engine='UE 5.8',target='FPSGAMEEditor',log=logfile.name,
        game_root='/Game/Weapons/M16A2/MW19_R1',source='Review_R1',configurations=len(motion),packages=len(result),package_bytes=sum(x['size'] for x in result.values()),
        burst=dict(interval_ms=80,recovery_ms=160,base_group_ms=320,astral_ms=400),changes=edits,
        lift_120Hz={k:max(r['lift'][k] for r in motion.values()) for k in ('root_cm','right_error_mm','left_cm','angle_deg')},
        abort_20step_root_cm=max(r['aborted_20_steps']['root_cm'] for r in motion.values()),
        bvh_left_samples=sum(r['samples'] for r in hit.values()),bvh_hit_samples=sum(len(r['hits']) for r in hit.values()),
        scope='Offline reconstruction on compressed imported trajectories; selected V9 support hand triangles against the fore-end and installed grips. Does not include gameplay, networking, clothing or every frame between samples.',
        backup='NAS pending')
    (U/'summary.json').write_text(json.dumps(meta,indent=1),'utf8');put(U/'summary.json',D/'summary.json')
    print('M16_GAME_RECEIPT',len(edits),len(result),D/'summary.json')
if __name__=='__main__':
    if sys.argv[1]=='source':source()
    else:finish(sys.argv[1])
