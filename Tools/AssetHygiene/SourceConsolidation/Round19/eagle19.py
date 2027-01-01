"""Recreate both 217-key Desert Eagle tactical sprint takes from the declared Pit Viper hand basis."""
from migrate19 import *
import numpy as np
def components():
    pv=W/'PistolTactical_20261218';de=W/'DE50X_Melee_20261218/Inputs/DE50_R12'
    return [pv/'source.json',*(pv/'PitViper2011/Single').glob('tactical_sprint*.npz'),*de.rglob('*.npz')]
def recreate(b,live):
    g='HG04';require(b.is_relative_to(ROOT/'Work')and b.resolve()==b and not b.exists(),b)
    src=b/'Lib';script=b/'Tools'/DE.parent.name/DE.name
    def get(p):return p if live else plan(g)/rel(p)
    savecopy(get(DE),script,sha(get(DE)))
    rig=fresh(g)/'ContactBasis/PitViper/rig.npz'
    inputs={}
    for p in [rig,*components()]:
        q=get(p)if p==rig else p;h=sha(q)
        require(plain(q)and p.is_relative_to(W)and 'Work'not in p.parts,p)
        savecopy(q,src/p.relative_to(W),h)
        inputs[rel(p)]=h
    dump(b/'inputs.json',inputs)
    with (b/'solve.log').open('xb')as f:
        run=subprocess.run([sys.executable,'-B','-I',str(script)],env=dict(os.environ,OPENBLAS_NUM_THREADS='1',FPS_WEAPON_ART_ROOT=str(src)),cwd=b,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS)
    require(run.returncode==0,b/'solve.log')
    checks={}
    for file in ('tactical_sprint.npz','tactical_sprint_empty.npz'):
        p=b/'Work'/DE.parent.name/'Single'/file
        q=W/DE.parent.name/'Motion/Single'/file
        with np.load(p,allow_pickle=False)as a,np.load(q,allow_pickle=False)as c:
            require(set(a.files)==set(c.files)and a['channels'].shape[0]==217,file)
            err={n:float(np.max(abs(a[n].astype('d')-c[n].astype('d'))))for n in a.files if not np.array_equal(a[n],c[n])}
            checks[file]=dict(delta=err,signature=digest(a['channels'].tobytes()))
    dump(b/'checked.json',checks);print(checks)
    require(all(max(v['delta'].values(),default=0)<1.e-6 for v in checks.values()),checks)
    return checks
if __name__=='__main__':recreate(work('HG04')/sys.argv[1],sys.argv[1]=='SprintLive')
