"""Rebuild the grizzly's three R6 actions from R1, R5 and raw takes in a new Work folder."""
import json,hashlib,os,sys,shutil,subprocess
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
CODE=ROOT/'Tools/Wildlife/GrizzlyBear'
ART=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/Wildlife/GrizzlyBear")
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def solve():
    d=Path.cwd().resolve()
    seen=set()
    def guard(op,params):
        if op in ('socket.connect','os.system','subprocess.Popen'):raise PermissionError(op)
        if op!='open' or not isinstance(params[0],(str,bytes)):return
        p=Path(os.fsdecode(params[0])).resolve()
        if p.is_relative_to(d):seen.add(p.relative_to(d).as_posix())
        elif not p.is_relative_to(Path(sys.base_prefix)):raise PermissionError(p)
    sys.addaudithook(guard)
    sys.path.insert(0,str(d/'Code'/'Attacks'))
    import fit_pounce,fit_claws,polish_claws,claw_drive
    r1=d/'R1'
    for name in ['Pounce','Take','Impact','ClawDrive']:(d/name/'Rig').mkdir(parents=True)
    fit_pounce.produce(r1,d/'R5',d/'Pounce',d/'Pounce')
    fit_claws.produce(r1,d/'Pounce',d/'Take')
    polish_claws.run(r1,d/'Take',d/'Impact')
    claw_drive.run(r1,d/'Impact',d/'ClawDrive')
    (d/'ReadPaths.json').write_text(json.dumps(sorted(seen),ensure_ascii=False),encoding='utf8')
def build(d):
    if d.exists()or d.resolve()!=d or not d.is_relative_to(ROOT/'Work'):raise ValueError(d)
    d.mkdir(parents=True)
    registered={}
    def take(p,t):
        if not p.is_file()or p.resolve()!=p or t.exists()or t.resolve()!=t or not t.is_relative_to(d):raise ValueError(p)
        h=digest(p);t.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,t)
        if digest(t)!=h:raise RuntimeError(t)
        registered[p.as_posix()]=h
    for p in sorted(CODE.rglob('*.py')):take(p,d/'Code'/p.relative_to(CODE))
    take(Path(__file__),d/'run.py')
    for name in ['R1/Original/grizzly-bear-rigged/grizzly-bear-rigged.glb','R5/Rig/BearMotion.npz','R5/Exports/GrizzlyBear_R5.glb']:
        take(ART/name,d/name)
    for mode,local in [('Pounce','Pounce'),('Claws','Take')]:
        part=ART/'R6'/mode
        for grp in ['Raw','Original']:
            for p in sorted((part/grp).iterdir()):
                if p.is_file():take(p,d/local/grp/p.name)
    # Support queries read the skin, geometry, joint list and bind matrices from GLB.
    # Motion curves are regenerated in order. Old transition exports are not read.
    for payload,branch in [('Pounce/Exports/GrizzlyBear_R6.glb','Pounce'),('Claws/Exports/GrizzlyBear_R6Claws.glb','Take'),('Claws/Exports/GrizzlyBear_R6Claws.glb','Impact')]:
        take(ART/'R6'/payload,d/branch/'Exports'/Path(payload).name)
    with (d/'build.log').open('xb')as log:
        x=subprocess.run([sys.executable,'-I','-B','-X','utf8','run.py','solve'],cwd=d,stdout=log,stderr=subprocess.STDOUT,
                         env=dict(os.environ,TEMP=str(d),TMP=str(d),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'))
    if x.returncode:raise ValueError((d/'build.log').read_text(encoding='utf8',errors='replace')[-1300:])
    stats={}
    for name,stem in [('Pounce','Pounce'),('ClawDrive','Claws')]:
        expected=ART/'R6'/stem
        with np.load(expected/'Rig/BearMotion.npz')as live,np.load(d/name/'Rig/BearMotion.npz')as fresh:
            if set(live.files)!=set(fresh.files):raise ValueError(name)
            diff={}
            for k in live.files:
                a,b=live[k],fresh[k]
                if a.shape!=b.shape or a.dtype!=b.dtype:raise ValueError((name,k))
                if a.tobytes()!=b.tobytes():diff[k]=float(np.max(np.abs(a.astype('f8')-b)))
            stats[name]=dict(channels=len(live.files),differences=diff)
        for fn in ['authoring.json','Rig/'+('root_motion.json'if name=='Pounce'else 'sweep_motion.json')]:
            if json.loads((expected/fn).read_bytes())!=json.loads((d/name/fn).read_bytes()):raise ValueError((name,fn))
    if not all(digest(Path(q))==h for q,h in registered.items()):raise ValueError('inputs changed')
    (d/'inputs.json').write_text(json.dumps(registered,ensure_ascii=False,sort_keys=True),encoding='utf8')
    (d/'proof.json').write_text(json.dumps(stats,ensure_ascii=False,sort_keys=True),encoding='utf8')
    print(stats,flush=True)
    if any(v['differences'] for v in stats.values()):raise ValueError('action mismatch')
if __name__=='__main__':
    if sys.argv[1]=='solve':solve()
    else:build(Path(sys.argv[1]))
