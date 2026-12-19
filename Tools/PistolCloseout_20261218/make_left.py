"""Use the original PistolFamily R3 mirror and Viper rigid-part solver, without touching the old bake."""
from pathlib import Path
import runpy,shutil,numpy as np
here=Path(__file__).resolve().parent
job=here.parents[1]/'Work'/here.name
lib=runpy.run_path(str(here.parent/'PistolFamily_20261217/bake.py'))
n=lib['weapon']('N')
v=lib['Viper']('Left')
for tag in ('M1911','PitViper2011'):
    (job/tag/'Left').mkdir(parents=True,exist_ok=True)
    shutil.copy2(job.parent/'PistolFamily_20261217'/tag/'rig.npz',job/tag/'rig.npz')
for role in ('inspect','inspect_empty'):
    raw=np.load(n.folder/'Single'/(role+'.npz'))
    p=lib['mirror'](n,n.clip(role))
    sc=raw['scales']
    lib['dump'](job/'M1911/Left',role,p,n,60,sc)
    vs,scale=lib['viper_track'](n,v,p,sc,role,'Left')
    lib['dump'](job/'PitViper2011/Left',role,vs,v,60,scale)
    print(role,len(p),raw['fps'])
