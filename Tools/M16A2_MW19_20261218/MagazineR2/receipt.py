"""Archive the narrowly scoped magazine handoff without overwriting another revision."""
from pathlib import Path
from hashlib import sha256
import difflib,json,os,sys,shutil
T=Path(__file__).resolve().parent
P=T.parents[2]
W=P/'Work'/T.parent.name/T.name
D=Path(os.environ.get('FPS_ART_PRODUCTION','F:/FPSGAMEData/ArtProduction'))/T.parent.name/'Magazine_R2'/'Final'
D.mkdir(parents=True,exist_ok=True)
def record(f,dst):
    dst.parent.mkdir(exist_ok=True,parents=True)
    if not dst.exists():shutil.copyfile(f,dst)
    elif f.read_bytes()!=dst.read_bytes():raise FileExistsError(dst)
entries={}
chunks=[]
for name in ('M4DrumVisual.cpp','WeaponMagazineDrop.cpp'):
    prev=W/'Before'/name
    revised=W/'After'/name
    rel='Source/FPSGAME/Weapons/'+name
    chunks.extend(difflib.unified_diff(prev.read_text('utf8').splitlines(True),revised.read_text('utf8').splitlines(True),'a/'+rel,'b/'+rel,n=3))
    entries[rel]=dict(previous=sha256(prev.read_bytes()).hexdigest(),updated=sha256(revised.read_bytes()).hexdigest())
(W/'integration.patch').write_bytes(''.join(chunks).encode())
record(W/'integration.patch',D/'integration.patch')
record(T/'README.md',D/'README.md')
manifest=dict(version='Magazine R2',date='2026-12-19',base='M16A2 Game R1',frames_at_60hz=dict(standard=[32,39],empty=[24,31],drum=[36,74],empty_drum=[35,80]),files=entries,gameplay_tested=False,backup='NAS pending')
if len(sys.argv)>1:
    log=P/'Saved/BuildEditor'/Path(sys.argv[1]).name
    if 'Result: Succeeded' not in log.read_text('utf8',errors='replace'):raise RuntimeError(log)
    record(log,D/log.name)
    manifest['build']=log.name
    name='built.json'
else:name='source.json'
(W/name).write_text(json.dumps(manifest,indent=2),'utf8')
record(W/name,D/name)
print('M16 handoff',D/name)
