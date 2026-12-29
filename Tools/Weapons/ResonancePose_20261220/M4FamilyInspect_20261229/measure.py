"""Compare actual inspect poses. Run with a trace directory and optionally the baseline directory."""
from pathlib import Path
import csv, json, sys
import numpy as np
from scipy.spatial.transform import Rotation as R

def get_trace(folder):
    runs = {}
    with (folder/'inspect.csv').open(encoding='utf-8-sig') as csvfile:
        for row in csv.DictReader(csvfile):
            runs.setdefault(row['case'],[]).append(row)
    return {name:pose(rows) for name,rows in runs.items()}

def pose(rows):
    def column(k):
        return np.array([float(r[k]) for r in rows])
    a={k:column(k) for k in ('t','source','inspect','alpha')}
    for b in ('gun','wrist','palm','tip','elbow','upper'):
        p=np.array([column(b+'_'+axis) for axis in ('x','y','z')]).T
        q=R.from_quat(np.array([column(b+'_q'+axis) for axis in 'xyzw']).T)
        a[b]=p
        a[b+'Q']=q
        if b=='gun':continue
        a[b+'R']=a['gunQ'].inv().apply(p-a['gun'])
        a[b+'RQ']=a['gunQ'].inv()*q
        a[b+'Ray']=p/np.maximum(1.e-6,np.linalg.norm(p,axis=1,keepdims=True))
    return a

def change(v,step=1):
    if isinstance(v,R):
        return (v[:-step].inv()*v[step:]).magnitude()*180/np.pi
    return np.linalg.norm(v[step:]-v[:-step],axis=-1)

def shape(a):
    dt=np.median(np.diff(a['t']))
    hz=round(1./dt)
    stride=max(1,round(hz/60.))
    result={'hz':hz,'interval_ms':round(1000.*stride/hz,4)}
    for bone,child in [('upper','elbow'),('elbow','wrist')]:
        lengths=np.linalg.norm(a[bone]-a[child],axis=-1)
        result[bone+'_cm']=[round(float(z),5) for z in (min(lengths),max(lengths))]
    end=a['t'][np.where(a['inspect']>0)[0][-1]]
    result['last_inspecting_seconds']=float(end)
    f=a['t']*60.
    for k,lo,hi in [('exit',0.,25.),('free',26.,241.),('return',242.,277.),('end',277.,335.)]:
        sub=(f[:-stride]>=lo-1.e-3)&(f[stride:]<=hi+1.e-3)
        assert np.any(sub)
        stats={}
        for part in ('wrist','wristR','palmR','tipR','wristRQ','elbow','elbowRQ','upper','gunQ'):
            d=change(a[part],stride)
            j=np.argmax(np.where(sub,d,-1))
            stats[part]=[round(float(d[j]),4),round(float(f[j]),2)]
        p=a['wristRay']
        ray=np.arccos(np.clip(np.sum(p[stride:]*p[:-stride],axis=1),-1,1))*180/np.pi
        stats['ray_deg']=round(float(ray[sub].max()),4)
        # Peak change of the screen-space velocity vector, normalized
        # to one display interval, with half-frame offsets included at 120 Hz.
        turn=np.linalg.norm(p[2*stride:]-2*p[stride:-stride]+p[:-2*stride],axis=1)
        valid=sub[stride:] & sub[:-stride]
        stats['ray_step_change']=round(float(turn[valid].max()),6)
        result[k]=stats
    return result

def summarize(out,base=None):
    data=get_trace(out)
    expected={'m4','m4_frost','m4_energy','hk','hk_silent','hk_heavy','m16','m16_dawn','m16_astral'}
    if set(data)!=expected:
        raise ValueError('Unexpected or incomplete case list: '+str(set(data)^expected))
    result={k:shape(a) for k,a in data.items()}
    print('case:  exit wrist/turn/elbow/ray/variation  |  return wrist/turn/elbow/ray/variation')
    for k,r in result.items():
        def show(p):
            return ' '.join('%.2f'%p[b][0] for b in ('wristR','wristRQ','elbow'))+' %.2f %.3f'%(p['ray_deg'],p['ray_step_change'])
        print(k,show(r['exit']),' | ',show(r['return']))
    if base:
        initial=get_trace(base)
        assert set(data)==set(initial)
        for k,a in data.items():
            b=initial[k]
            assert np.array_equal(a['t'],b['t'])
            free=(a['t']>=.45)&(a['t']<=4.)
            r=result[k]
            r['middle_offset_cm']=float(np.linalg.norm((a['wrist']-b['wrist'])[free],axis=1).max())
            r['gun_offset_cm']=float(np.linalg.norm(a['gun']-b['gun'],axis=1).max())
            r['gun_offset_degrees']=float(np.rad2deg((a['gunQ'].inv()*b['gunQ']).magnitude()).max())
            r['middle_turn_degrees']=float(np.rad2deg((a['wristQ'].inv()*b['wristQ']).magnitude()[free]).max())
            r['source_diff_seconds']=float(np.abs(a['source']-b['source']).max())
    (out/'summary.json').write_text(json.dumps(result,indent=2),'utf8')

if __name__=='__main__':
    summarize(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None)
