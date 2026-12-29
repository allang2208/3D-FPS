"""Read the isolated UE trace in this task's work or recovery folder.
Usage: python compare.py <path to r2 or r3 folder containing slap.csv>
Angles are computed from UE rotators. Use absolute action time to measure speed.
"""
from pathlib import Path
import sys,csv,json
import numpy as np
from scipy.spatial.transform import Rotation as R,Slerp

def measure(rows):
    def col(key):
        return np.asarray([float(r[key]) for r in rows])
    def xyz(key):
        return np.stack([col(key+'_'+axis) for axis in 'xyz'],axis=-1)
    def rot(key):
        yaw,roll=('y','r') if key=='camera' else ('yaw','roll')
        return R.from_euler('ZYX',np.stack([col(key+'_'+yaw),-col(key+'_p'),-col(key+'_'+roll)],axis=-1),degrees=True)
    t=col('elapsed')
    u=col('source')*60
    frame=84+(u-133)*60/82 if col('drum')[0] else u
    if frame.min()>85 or frame.max()<100 or np.any(np.diff(frame)<=0):
        raise ValueError((rows[0]['case'],frame.min(),frame.max(),'not a complete monotone sample'))
    q=rot('gun')
    cam=rot('camera')
    palm=q.inv().apply(xyz('palm')-xyz('gun'))
    core=(frame>=87)&(frame<=94)
    def frame_time(f):
        return np.interp(f,frame,t)
    def delta(f,g):
        return (frame_time(g)-frame_time(f))*1000
    def angular(r,a,b):
        v=Slerp(frame,r)([a,b])
        return np.degrees((v[0].inv()*v[1]).magnitude())
    def marks(p,k):
        return np.stack([np.interp(k,frame,a) for a in p.T],axis=-1)
    def speed(a,b):
        return np.linalg.norm(np.diff(marks(palm,[a,b]),axis=0))*1000/delta(a,b)
    def peak_palm(i,j):
        speed=np.linalg.norm(np.diff(palm,axis=0),axis=-1)/np.diff(t)
        return np.max(speed[(frame[1:]>=i)&(frame[1:]<=j)])
    def peak(r):
        use=(frame[:-1]>=86.99)&(frame[1:]<=96.01)
        return np.max(np.degrees((r[:-1].inv()*r[1:]).magnitude())[use]/np.diff(t)[use])
    strikes=frame[np.flatnonzero(np.diff(col('cue'))>0)+1]
    steps=np.arange(87,94.01,.25)
    info=dict(clip=rows[0]['clip'],duration=col('duration')[0],delta_ms=1000*np.median(np.diff(t)),
        min_weight=col('weight')[core].min(),time_err_ms=np.max(np.abs(col('source')-col('anim')))*1000,
        window_ms=delta(85,100),out_ms=delta(86,92),palm_cm_s=speed(88,90),
        palm_peak=peak_palm(87,91), regrip_peak=peak_palm(95,102),
        camera_deg=angular(cam,92,94),
        camera_peak=peak(cam),gun_initial_deg=angular(q,90,92),gun_return_deg=angular(q,92,94),gun_settle_deg=angular(q,94,96),
        gun_peak=peak(q),fov_range=np.ptp(col('fov')[(frame>=87)&(frame<=97)]),
        cue_frames=strikes[(strikes>=85)&(strikes<=100)].round(3).tolist())
    paths={'palm':marks(palm,steps),'receiver':Slerp(frame,q)(steps),'camera':Slerp(frame,cam)(steps)}
    if 'bolt_x' in rows[0]:
        info.update(paired_clips=sorted({r['paired'] for r,k in zip(rows,core) if k}),
                    min_paired_weight=col('paired_alpha')[core].min(),
                    max_paired_error_ms=np.max(np.abs(col('paired_at')[core]-frame[core]/60))*1000 if col('drum')[0] else None)
        paths.update(bolt=marks(q.inv().apply(xyz('bolt')-xyz('gun')),steps),
                     catch=Slerp(frame,q.inv()*rot('catch'))(steps))
    return info,paths

def main(folder):
    samples={}
    with (folder/'slap.csv').open(encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):samples.setdefault(r['case'],[]).append(r)
    stats={};paths={};pairs={}
    for case,rows in samples.items():
        info,paths[case]=measure(rows)
        stats[case]={k:round(float(v),5) if isinstance(v,(float,np.floating)) else v for k,v in info.items()}
        print(case,*(round(info[k],2) for k in ['duration','window_ms','out_ms','palm_cm_s','palm_peak','regrip_peak','camera_deg','camera_peak','gun_initial_deg','gun_return_deg','gun_settle_deg','fov_range']),info['cue_frames'])
    for case in paths:
        if not case.endswith('_drum'):continue
        std=case.removesuffix('_drum')
        pair={}
        for k,x in paths[case].items():
            y=paths[std][k]
            if isinstance(x,R):
                z=np.degrees((y.inv()*x).magnitude())
                units='_deg'
            else:
                z=np.linalg.norm(x-y,axis=-1)
                units='_cm'
            pair[k+units]=round(float(np.max(z)),5)
        print(std,pair); pairs[std]=pair
    result={'cases':stats,'peak_difference_f87_94':pairs}
    (folder/'comparison.json').write_text(json.dumps(result,indent=2),encoding='utf8')
if __name__=='__main__':main(Path(sys.argv[1]))
