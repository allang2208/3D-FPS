import csv, json, numpy as np,sys
from pathlib import Path
from scipy.spatial.transform import Rotation as R
def column(rows,name):return np.array([float(r.get(name,0)) for r in rows])
def track(rows):
 c=lambda n: column(rows,n)
 a={'t':c('elapsed'),'f':c('source')*60,'mix':c('paired_alpha')}
 for k in ['gun','wrist','elbow','palm','muzzle','upper','tip','index']:
    a[k]=np.array([c(k+'_'+j) for j in 'xyz']).T
    a[k+'Q']=R.from_euler('ZYX',np.array([c(k+'_yaw'),-c(k+'_p'),-c(k+'_roll')]).T,degrees=True)
    a[k+'rel']=a['gunQ'].inv().apply(a[k]-a['gun'])
    a[k+'RQ']=a['gunQ'].inv()*a[k+'Q']
    a[k+'uv']=a[k][:,1:]*[1,-1]/np.maximum(a[k][:,0:1],2.)
 a['camQ']=R.from_euler('ZYX',np.array([c('camera_y'),-c('camera_p'),-c('camera_r')]).T,degrees=True)
 return a
def read(path):
 with Path(path).open() as h:
    samples={}
    for r in csv.DictReader(h):samples.setdefault(r['case'],[]).append(r)
 return {k:track(v) for k,v in samples.items()}
def delta(x):
 if isinstance(x,R):return np.degrees((x[1:]*x[:-1].inv()).magnitude())
 return np.linalg.norm(np.diff(x,axis=0),axis=1)

def measure(a):
 f=a['f'];t=a['t'];dt=np.diff(t)
 # Interpolate onto a display-rate time grid, including arbitrary phase shifts.
 groups={'rise':(108,134),'entry':(134,137.7),'impact':(137.7,146.65),'peel':(146.65,156),'grip':(156,180),'tail':(180,213)}
 out={}
 out['hz']=float(round(1/np.median(dt)))
 out['out_ms']=round(float(np.interp(143.93333,f,t)-np.interp(135.73333,f,t))*1000,3)
 for key,name in [('upper','elbow'),('elbow','wrist')]:
    lengths=np.linalg.norm(a[key]-a[name],axis=1)
    out[key+'Length']=[round(float(x),4) for x in [lengths.min(),np.median(lengths),lengths.max()]]
 for phase,(lo,hi) in groups.items():
    r=out[phase]={}
    mask=(.5*(f[1:]+f[:-1])>=lo)&(.5*(f[1:]+f[:-1])<hi)
    for k in ('wristrel','palmrel','elbowrel','upperrel','tiprel','gunQ','wristRQ','elbowRQ','upperRQ','camQ','wristuv'):
        d=delta(a[k])/dt
        j=np.argmax(np.where(mask,d,0))
        r[k]=[round(float(d[j]),2),round(float(f[j]),2)]
 return out
def main(d):
 data=read(d/'slap.csv')
 scores={k:measure(a) for k,a in data.items()}
 (d/'metrics.json').write_text(json.dumps(scores,indent=1),'utf8')
 print('cases',len(scores),'Hz',scores[next(iter(scores))]['hz'])
 print('phase  upper elbow wrist palm tip wristQ gunQ')
 for phase in ['rise','entry','impact','peel','grip','tail']:
    print(phase, ' '.join(str(round(max(s[phase][k][0] for s in scores.values()))) for k in ['upperrel','elbowrel','wristrel','palmrel','tiprel','wristRQ','gunQ']))
 for k in ('m4_base_drum','hk_base_drum','qbz_base_drum','qbz_angled_foregrip_drum','m16_base_drum','m16_angled_foregrip_drum','qbz_fit_drum'):
    if k not in scores:continue
    s=scores[k]
    print(k,*(round(s[z][u][0]) for z,u in [('rise','elbowrel'),('entry','palmrel'),('impact','palmrel'),('peel','wristrel'),('grip','elbowrel'),('grip','wristrel')]))
if __name__=='__main__':main(Path(sys.argv[1]))
