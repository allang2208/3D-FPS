"""Grizzly motion timing under sub-frame starts, in free space with a static target.
A curve calculation only. The separate engine commandlet handles collision."""
import numpy as np
from pathlib import Path
import sys,json,re
params=(Path(__file__).resolve().parents[4]/'Source/FPSGAME/Monsters/GrizzlyTuning.h').read_text(encoding='utf8')
def val(name):
    return float(re.search(r'\b'+name+r'=([0-9.]+)f',params).group(1))
stand=sum(val(name) for name in ('ForeOffset','ForeRadius','PlayerRadius','BrakePad'))
a=np.load(Path(sys.argv[1])/'Rig/BearMotion.npz')
p=np.round(a['travel_m']*100.,4)
collect=[]
for distance in [860,865,950,990,1100,1250,1400,1480]:
    extra=min(303.,max(-.65*303.,distance-stand-p[-1]))
    # PounceAt in GrizzlyTuning.h.
    def at(k):
        v=np.interp(k,np.arange(len(p)),p)
        r=np.maximum(0,k-27)
        cap=8*np.where(r<8,r*r/16,r-4)
        correction=extra*(np.maximum(0,cap-v)/345 if extra>0 else v/303)
        return v+np.where(k>=112.,extra,correction)
    for hz in (15,30,60,90,120,144,165,240):
        phases=np.arange(100)/100.
        ends=(phases[:,None]+np.arange(int(1.15*hz)+2))*(180./hz)
        # Split exactly at the authored keys, including takeoff and contact.
        t=np.sort(np.concatenate([np.tile(np.arange(207),(len(phases),1)),ends.clip(0,206)],1),axis=1)
        travel=at(t)
        pending=np.zeros(len(phases));moved=np.zeros(len(phases))
        launch=moved.copy();contact=moved.copy()
        for k,delta in enumerate(np.diff(travel,axis=1).T,1):
            pending+=np.maximum(delta,0.)
            active=pending>=.5
            moved[active]+=np.minimum(pending[active],distance-stand-moved[active])
            pending[active]=0.
            launch[t[:,k]==112.]=moved[t[:,k]==112.]
            contact[t[:,k]==140.]=moved[t[:,k]==140.]
        ok=(launch>=65.)&(distance-launch>=stand+95.)&(contact-launch>=219.)&(distance-moved>=stand-.01)&(distance-contact-174<=510.)
        collect.append(dict(hz=hz,range_cm=distance,phases_ok=int(ok.sum()),launch_cm=round(float(min(launch)),3),
            flight_cm=round(float(min(contact-launch)),3),stop_cm=round(float(distance-max(moved)),3)))
out={'basis':'Analytical R9 track and stationary target. No collision, environment or network emulation.',
     'brake_cm':stand,'phase_count':100*len(collect),'pass':sum(v['phases_ok'] for v in collect),'rows':collect}
Path(sys.argv[2]).write_text(json.dumps(out,indent=2))
print(out['pass'],out['phase_count'],collect[0],collect[-1])
