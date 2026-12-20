"""Archive this support-arm pass only. Run from the D project root with the editor build log name."""
from pathlib import Path
import json,os,sys,difflib,shutil,hashlib
ROOT=Path(__file__).resolve().parents[3]
TOOLS=Path(__file__).resolve().parent
W=ROOT/'Work'/TOOLS.parent.name/TOOLS.name
ART=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))
DEST=ART/'ASH12_Oden_20261218/Support_R2'
SOURCE=ART/'SourceAssets/Weapons/ASH12_Oden_20261218/Support_R2'
LOG=ROOT/'Saved/BuildEditor'/Path(sys.argv[1]).name
if 'Result: Succeeded' not in LOG.read_text('utf8',errors='replace'):raise RuntimeError('Missing editor build result')
if 'ODEN_STUDY_DONE' not in (W/'sample.log').read_text('utf8',errors='replace'):raise RuntimeError('No native sample')
s=json.loads((W/'summary.json').read_text('utf8'))
if s['configurations']!=18:raise RuntimeError('Incomplete capture')
paths={}
def put(src,dest):
    if dest.exists() and dest.read_bytes()!=src.read_bytes():raise FileExistsError(dest)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists():shutil.copyfile(src,dest)
    paths[dest.relative_to(ART).as_posix()]=hashlib.sha256(dest.read_bytes()).hexdigest()
patch=[]
for orig in sorted((W/'Before').rglob('*.*')):
    if orig.name=='GripPoseLayer.cpp':continue
    rel=orig.relative_to(W/'Before')
    baseline=orig.read_text('utf8').splitlines(1)
    after=(W/'After'/rel).read_text('utf8')
    patch.extend(difflib.unified_diff(baseline,after.splitlines(1),'a/'+rel.as_posix(),'b/'+rel.as_posix(),n=3))
(W/'integration.patch').write_text(''.join(patch),'utf8',newline='\n')
for name in ['summary.json','integration.patch','fits.json','keys.txt','OT_metrics.json','EX_metrics.json','RL_metrics.json','Contact/intersections.json','Moving/moving.json','Unwrap/moving.json','OT.txt','EX.txt','RL.txt','sample.log','read_skin.log','metrics.log','intersect.log','moving.log']:
    put(W/name,DEST/name)
put(LOG,DEST/LOG.name)
for name in ['ASH12SupportArm.cpp','ASH12SupportArm.h','ASH12SupportContacts.inl','ASH12SupportStudy.cpp']:
    rel=Path('Source/FPSGAME/Weapons')/name
    put(ROOT/rel,SOURCE/rel)
for p in TOOLS.iterdir():
    if p.is_file() and p.suffix in ['.py','.md','.ps1']:put(p,SOURCE/p.relative_to(ROOT))
for pattern in ('*.json.gz','*.npy','live_*.json','wrap_*.json','clear_*.json','open_*.json','peel_*.json','fits.json'):
    for p in W.glob(pattern):
        put(p,SOURCE/'Input'/p.name)
for name in ('mesh.json','body.npz'):
    put(ROOT/'Work/ASH12_Oden_GMod_20261218'/name,SOURCE/'R1Mesh'/name)
for v in ('OT','EX','RL'):
    put(W/(v+'.bin'),SOURCE/'Sample'/(v+'.bin'))
(W/'manifest.json').write_text(json.dumps(paths,indent=2),'utf8')
put(W/'manifest.json',DEST/'manifest.json')
print(DEST,SOURCE,len(paths))
