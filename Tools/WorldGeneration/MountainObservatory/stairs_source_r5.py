"""Extract a loop of four alternating stair steps from HY. Coordinates: left, forward, up in cm."""
from pathlib import Path
import json
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.signal import find_peaks
from scipy.spatial.transform import Rotation
ROOT=Path("F:/FPSGAMEData/ArtProduction/SourceAssets/WorldGeneration/MountainObservatory/Motion/R5")
REVIEW=Path("F:/FPSGAMEData/ArtReviews/MountainObservatory/ResearchR5_20261219")
PITCH=np.deg2rad(310/26)
RISE=460/26
RADIUS=92.
def unit(v):return v/np.maximum(1e-7,np.linalg.norm(v,axis=-1,keepdims=True))
def raw(path):
    a=np.load(path)
    j=a['joints3d'].astype(float)*100
    j-=j[:,0:1]
    trans=a['trans'].astype(float)*100
    direction=(j[:,16]-j[:,17]).mean(0)
    x=unit(direction*[1.,0.,1.]); y=np.array([-x[2],0,x[0]])
    axes=np.stack((x,y,[0,1,0])).T
    # Retain the source head aim and pronation instead of deriving them from a static wrist.
    rot=Rotation.from_rotvec(a['poses'][:,:22].reshape(-1,3)).as_matrix().reshape(len(j),22,3,3)
    for k,par in enumerate([-1,0,0,0,1,2,3,4,5,6,7,8,9,9,9,12,13,14,16,17,18,19]):
        if par>=0:rot[:,k]=rot[:,par]@rot[:,k]
    return j@axes,trans@axes,rot[:,:,:,2]@axes,rot[:,:,:,1]@axes,float(a['fps'])
def inventory():
    rows={}
    for f in sorted(ROOT.glob("*/Candidates/*.npz")):
        j,t,fw,up,fps=raw(f)
        diff=j[:,7,1]-j[:,8,1]
        events=np.sort(np.r_[find_peaks(diff,distance=18,prominence=10)[0],find_peaks(-diff,distance=18,prominence=10)[0]])
        rows[f.stem]=dict(seed=int(np.load(f)['seed']),vertical_cm=round(t[-1,2]-t[0,2],2),alternations=events.tolist(),
             step_height_cm=np.diff(t[events,2]).round(2).tolist(),arms_feet_correlation=round(np.corrcoef(diff,j[:,20,1]-j[:,21,1])[0,1],3))
    (REVIEW/'takes.json').write_text(json.dumps(rows,indent=2))
    return rows
def curve(keys,points):
    return PchipInterpolator(keys,points)
def prepare(label,clip,events,phase0,sign):
    path=next(ROOT.glob("*/Candidates/"+clip+".npz"))
    j,t,fw,up,fps=raw(path)
    frames=int(round((events[-1]-events[0])*60/fps))
    period=np.arange(frames)*4./frames
    # Keep the asymmetry within each step; blend matching contact poses at loop closure.
    sample=(period-phase0)%4
    times=PchipInterpolator(np.arange(5.),events)
    mapped=times(sample)
    local=t-gaussian_filter1d(t,11,axis=0)
    def periodic(arr):
        spl=CubicSpline(np.arange(len(arr)),gaussian_filter1d(arr,1.1,axis=0))
        a=spl(mapped)
        dist=np.where(sample>2,sample-4,sample)
        near=np.abs(dist)<.46
        u=np.clip((dist[near]+.46)/.92,0,1)
        u=(u*u*(3-2*u)).reshape((-1,)+(1,)*(arr.ndim-1))
        a[near]=spl(times(4+dist[near]))*(1-u)+spl(times(dist[near]))*u
        return gaussian_filter1d(a,1.4,axis=0,mode='wrap')
    joints,body,look,vertical=map(periodic,(j,local,fw,up))
    terrain=[]
    # A foot travels two risers between its contacts. Preserve the generated swing and
    # roll, constraining just the path around the 17.69 cm nosings and the planted sole.
    for i in range(2):
        ankle=8 if i==0 else 7
        toe=ankle+3
        base=2*np.floor((period-i+.55)/2)+i
        rel=period-base
        u=np.clip((rel-.55)/.90,0,1)
        lift=np.sin(np.pi*u)**2
        advance=[0,.007,.065,.29,.60,.86,.99,1] if sign>0 else [0,.084,.32,.60,.85,.974,.998,1]
        keys=[0,.12,.26,.43,.60,.77,.92,1]
        # Measured SMPL-H ankle sweep controls when the foot passes its partner.
        rawphase=np.clip((joints[:,ankle,1]-joints[:,15-ankle,1])/85+.5,0,1)
        travel=curve(keys,advance)(u)
        travel+=.29*lift*(rawphase-travel)
        nh=base+2*travel
        ang=sign*(nh-period)*PITCH
        r=96.+(1 if i else -1)*sign*10.5
        r=r+sign*lift*2.2*np.clip(joints[:,ankle,0]/10,-1.5,1.5)
        if sign>0:
            h=curve(keys,[0,6.8,21.7,29,37,41,36.6,2*RISE])(u)
            footPitch=curve([-.55,-.30,.15,.37,.55,.76,1.04,1.24,1.45],[0,0,0,-6,-21,-25,-8,2,0])(rel)
        else:
            h=curve(keys,[0,2.,2.9,.8,-10,-24,-33,-2*RISE])(u)
            footPitch=curve([-.55,-.25,.1,.39,.55,.75,1.12,1.34,1.45],[-5,0,0,-3,-7,-10,-13,-10,-5])(rel)
        footPitch+=lift*np.clip(np.degrees(np.arctan2(joints[:,toe,2]-joints[:,ankle,2],joints[:,toe,1]-joints[:,ankle,1]))+16,-14,14)*.36
        h+=lift*np.clip((joints[:,ankle,2]+78)*.16,-1.2,2.3)
        # In local space rotate each boot around its support, not around the ankle.
        roll=np.radians(footPitch)
        contact=np.where(roll<0,16.55+4.4*np.abs(roll),-4.) if sign>0 else np.where(roll<0,r*.104+1.3,-5.)
        pivot=18.25 if sign>0 else .4
        if sign>0:
            # Leave room for the inside boot shaft as the knee comes over the last riser.
            pivot+=curve([0,.5,.72,.855,.927,1],[0,0,1.3,3.1,1.75,0])(u)
        back=pivot+contact*(np.cos(roll)-1)+10.8*np.sin(roll)
        height=sign*(base-period)*RISE+h+10.8*np.cos(roll)-contact*np.sin(roll)
        xx=sign*(r*np.cos(ang)-RADIUS)+back*np.sin(ang)
        yy=sign*r*np.sin(ang)-back*np.cos(ang)
        terrain.append(np.stack((xx,yy,height,ang,roll,u),axis=-1))
    goals=np.stack(terrain,axis=1)
    # Derive body sway from source translation; preserve the advancing hip rotation.
    hips=body.copy()
    hips[:,0]=np.clip(hips[:,0]*1.22,-4.4,4.4)
    hips[:,1]=np.clip(hips[:,1]*.62,-3.2,3.2)+(-7. if sign>0 else -1.)
    hips[:,2]=np.clip(hips[:,2]*.82,-4.,4.)+(-5.5 if sign>0 else -4.)
    # Limit extension smoothly across load transfer, avoiding a popping straight knee.
    cap=np.full(frames,30.)
    for i in range(2):
        span=goals[:,i,:3]-hips-[10.6 if i else -10.6,.2,92]
        cap=np.minimum(cap,np.sqrt(np.maximum(0,79.6**2-np.sum(span[:,:2]**2,axis=1)))+span[:,2])
    envelope=gaussian_filter1d(np.minimum(0,cap),2.7,mode='wrap')
    hips[:,2]+=np.minimum(envelope,cap+.85)
    if sign<0:
        # Anticipate the next support knee on descent, spreading the reach limit over
        # the preceding 0.2 seconds instead of abruptly dropping the pelvis on contact.
        z=hips[:,2]
        limit=np.min([np.roll(z,-k)+.55*abs(k) for k in range(-12,13)],axis=0)
        hips[:,2]=gaussian_filter1d(limit,2.25,mode="wrap")
    def closed(a):return np.concatenate((a,a[:1]))
    np.savez(ROOT/(label+".npz"),j=closed(joints),hips=closed(hips),goals=closed(goals),fw=closed(look),up=closed(vertical),sign=sign,phase=closed(period))
    print(label,frames,'speed',4*RADIUS*PITCH*60/frames,'pelvis delta cm',np.ptp(hips,axis=0).round(2))
    return dict(source=path.name,events=events,phase=phase0,frames=frames+1,cm_per_s=4*RADIUS*PITCH*60/frames)
if __name__=="__main__":
    rows=inventory()
    assert len(rows)==16
    chosen={"Rise":prepare("Rise","obs5_Ascend_v01",[39,58,79,100,122],-.5,1),
            "Descent":prepare("Descent","obs5_Lower_v01",[18,41,61,83,103],.5,-1)}
    (ROOT/'selection.json').write_text(json.dumps(chosen,indent=2))
