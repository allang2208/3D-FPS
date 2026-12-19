"""Only collect motion energy and timing. Do not write or replay the source pose tracks."""
from pathlib import Path
import json,sys,runpy
import numpy as np
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
here=Path(__file__).absolute().parent
w=here.parents[1]/'Work'/here.name
prev=w.parent/'DE50XReview_R51_20261217'
src=here.parent/'GModMotion/study.py'
def features(x):
    e=np.asarray(x,'d')
    peak=find_peaks(np.r_[0,e,0],distance=.088*len(e),prominence=.145*e.max())[0]-1
    z=np.cumsum(e)/max(e.sum(),1e-9)
    return dict(peak_pct=[round((int(i)+.5)*100/len(e),1) for i in sorted(peak,key=lambda i:-e[i])[:4]],
       mid_pct=round((int(np.searchsorted(z,.5))+.5)*100/len(e),1),brightest_fifth=round(100*float(np.sort(e)[-round(.2*len(e)):].sum())/max(e.sum(),1e-9),1),
       energy_bins=np.round(np.diff(np.interp(np.linspace(0,len(e),17),np.arange(len(e)+1),np.r_[0,z]))*100,2).tolist())
def turn(a,b):
    return np.arccos(np.clip(((a*b).sum()-1)*.5,-1,1))
def inspect():
    sys.argv=[str(src),'--gma','E:/SteamLibrary/steamapps/workshop/content/4000/3529260905/gmpublisher.gma','--class-id','mg_iw9_decho','--out',str(w/'Study')]
    r=runpy.run_path(str(src));previous={};values={}
    print('roles',r['ids'])
    def observe(joints):
        for k in ('left','right','camera','prop_a','prop_b','upper'):
            pos,m=joints[r['ids'][k]]
            if k in previous:
                p,q=previous[k];values.setdefault(k+'_turn',[]).append(turn(m,q))
                values.setdefault(k+'_travel',[]).append(np.linalg.norm(pos-p))
            previous[k]=pos,m
    I=r['I'];H=r['H'];q=r['seq']['reload'];rec=H(q+I(q+60))
    desc=I(184)+100*rec
    entry=r['aggregate'](desc,observe)
    print('alias',next(x for x in r['actions'] if x['key']=='Reload'))
    print('record',rec,entry);print('layers',r['out'][4]['layers'])
    s={key:features(x) for key,x in values.items() if np.sum(x)>.001}
    s['camera_local']={'energy_bins':entry['camera_activity']}
    print('events',I(q+24),[round(r['read']('f',q+I(q+28)+j*80)[0],4) for j in range(I(q+24))])
    print('idle',r['out'][0]['records'][0])
    return s
def motion(x,t):
    return {name+'_'+typ:features(np.array([f(a,b) for a,b in zip(a[:-1],a[1:])])) for name,a in
          [('left',x[:,2]),('right',x[:,28]),('camera',t[:,5,:3,:3]),('display',t[:,0,:3,:3])] for typ,f in ([('travel',lambda a,b:np.linalg.norm(a-b))] if a.ndim==2 else [('turn',turn)])}
if __name__=='__main__':
    s=inspect()
    prior=motion(np.load(prev/'releasecenters.npy')[385:512],np.load(prev/'camera.npy')[385:512])
    data={'mdl':s,'R51':prior}
    for name,q in data.items():
        for k,r in q.items():print(name,k,r)
    (w/'pulse.json').write_text(json.dumps(data,indent=2),encoding='utf8')
