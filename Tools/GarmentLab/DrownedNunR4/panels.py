"""Greedy curvature-weighted, articulated grid reflow. Each selection adds a complete seam-to-seam loop."""
from common import *
import heapq
target={"Gown":[151,46],"Surcoat":[140,34],"Bodice":[84,35],"Neck":[54,23],"CuffL":[38,23],"CuffR":[38,23],"SleeveL":[72,42],"SleeveR":[72,42],"Sash":[78,20],"Yoke":[70,20],"Cap":[43,11],"Brow":[52,12],"Cape":[55,26],"Veil":[77,51]}
source=np.load(ref/'Author/Tailoring.npz')
parts=json.loads((ref/'Author/tailoring.json').read_text())['parts']
def choose(p,count,loop=False,keys=None,importance=None):
    p=p.copy()
    if loop:p=np.concatenate((p,p[:1]),axis=0)
    end=len(p)-1;count+=int(loop)
    fixed={0,end}
    if keys is not None:fixed.update(int(round(t*end)) for t in keys)
    selected=sorted(fixed);queue=[]
    traj=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=2).mean(1))]
    def split(l,h):
        if h<=l+1:return
        f=(traj[l+1:h]-traj[l])/(traj[h]-traj[l])
        chord=p[l]+f[:,None,None]*(p[h]-p[l])
        err=np.linalg.norm(chord-p[l+1:h],axis=2)
        value=.58*err.max(1)+.42*np.sqrt((err*err).mean(1))+.011*(traj[h]-traj[l])*(4*f*(1-f))
        if importance is not None:value*=importance[l+1:h]
        j=int(value.argmax())
        heapq.heappush(queue,(-value[j],l,j+l+1,h))
    for i,j in zip(selected,selected[1:]):split(i,j)
    while len(selected)<count:
        _,l,mid,r=heapq.heappop(queue);selected.append(mid);split(l,mid);split(mid,r)
    return sorted(selected)[:count-int(loop)]
choices={}
for part in parts:
    key=part['name'];p=source[key];c,h=target[key];u=np.linspace(0,1,len(p))
    wgt=np.ones(len(p))
    if key.startswith('Sleeve'):
        keys=[.08,.20,.32,.40,.44,.49,.54,.58,.62,.69,.78,.93]
        wgt+=.58*np.exp(-((u-.513)/.17)**2)
    elif key in ['Veil','Cape']:
        keys=[.04,.075,.095,.122,.165,.23,.302,.46,.55,.69,.741,.78,.9,.95]
        wgt+=.65*np.exp(-((u-.17)/.14)**2)
    elif key in ['Gown','Surcoat']:
        keys=[.02,.066,.14,.17,.254,.42,.48,.51,.55,.62,.85,.905,.94,.96,.979]
        wgt+=.52*np.exp(-((u-.94)/.085)**2)
    elif key=='Bodice':keys=[.07,.125,.208,.26,.406,.58,.77,.84,.907]
    else:keys=[.12,.43,.52,.93]
    rows=choose(p,h,False,keys,wgt)
    cols=choose(p.transpose(1,0,2),c,part['closed'],np.linspace(0,1,17))
    choices[key]=dict(rows=rows,columns=cols,original=list(p.shape[:2]),type='closed' if part['closed'] else 'open')
(a/'layout_loops.json').write_text(json.dumps(choices,indent=2))
print('Authored',len(choices),'continuous panel layouts')
