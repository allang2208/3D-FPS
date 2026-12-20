"""Record only the ASH-12 lift changes, never unrelated changes in shared files."""
from pathlib import Path
import hashlib,sys,shutil,difflib,json,os
T=Path(__file__).resolve().parent;P=T.parents[2];W=P/'Work'/T.parent.name/T.name
dest=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/'ASH12_Oden_20261218/Sprint_R3'
lines=[];files={}
def add(src,rel):
    dst=dest/rel
    dst.parent.mkdir(exist_ok=True,parents=True)
    raw=src.read_bytes()
    if dst.exists() and dst.read_bytes()!=raw:raise RuntimeError('Preserve prior batch '+str(dst))
    if not dst.exists():shutil.copyfile(src,dst)
    files[str(rel)]=hashlib.sha256(raw).hexdigest()
for name in ['ASH12SprintLift.h','M4TacticalSprintComponent.cpp','FPSGunplayAnimInstance.cpp','ASH12SupportArm.cpp','ASH12SupportArm.h']:
    before=W/'Before'/name;after=W/'After'/name
    rel='Source/FPSGAME/Weapons/'+name
    if name=='ASH12SprintLift.h':add(after,rel);continue
    lines.extend(difflib.unified_diff(before.read_text('utf8').splitlines(1),after.read_text('utf8').splitlines(1),'a/'+rel,'b/'+rel,n=3))
(W/'integration.patch').write_bytes(''.join(lines).encode())
report=json.loads((W/'ue_metrics.json').read_text('utf8'))
contacts=json.loads((W/'Geometry/moving.json').read_text('utf8'))
r=report['variants']
s=dict(version='Sprint R3',build=sys.argv[1],gameplay=False,summary='Offline reconstruction using compressed UE poses and the two grip-space slots. No live gameplay measurement.',
    hz=120,phase_cases_per_receiver=72,body_count=3,grips_per_body=6,peak_root_step_cm={k:max(y[k]['weapon_cm'] for y in r.values()) for k in ['previous','revised']},
    peak_left_step_cm={k:max(y[k][f]['left_cm'] for y in r.values() for f in ['base','angled','vertical','tactical_vertical','canted','prism']) for k in ['previous','revised']},
    max_grip_error_mm=max(y['revised']['right_grip_drift_mm'] for y in r.values()),
    surfaces={k:dict(frames=sum(x[k]['samples'] for x in contacts.values()),intersections=sum(len(x[k]['hits']) for x in contacts.values())) for k in ['skin','gloves']})
print(json.dumps(s))
for src in T.iterdir():
    if src.is_file():add(src,'Recipe/'+src.name)
for name in ['integration.patch','read_ue.log','compressed.json','ue_metrics.json','Geometry/moving.json','contacts.log']:add(W/name,name)
add(P/'Saved/BuildEditor'/sys.argv[1],sys.argv[1])
s['files']=files
(W/'summary.json').write_text(json.dumps(s,indent=1),'utf8')
add(W/'summary.json','summary.json')
print('RECORDED',dest)
