"""R2: constrain arm silhouettes in 715 camera space, retaining the authored distal grip."""
from rig715 import *
from game_camera import cameras
import shutil,json
from scipy.ndimage import gaussian_filter1d as blur, maximum_filter1d
C=cameras(rig)
def world(c):
    p=bind@mat(mats(c[:,:,[4,5,6,3]]),c[:,:,:3]*100)
    for i,j in enumerate(J):
        if j>=0:p[:,i]=p[:,j]@p[:,i]
    return p
def write_channels(p,ref):
    l=inv(bind)@rel(p)
    q=quat(rot(l))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    result=ref.copy()
    # Recompute only arm bases, wrist counter-rotation and root of weapon IK.
    # Finger curls, independent mechanics, ammo and the loader scale are untouched.
    changed=[j for s in 'lr' for j in arms[s] if not ns[j].startswith(digits)]+[I('ik_hand_gun'),I('ik_hand_l'),I('ik_hand_r')]
    result[:,changed,:3]=pos(l)[:,changed]*.01
    result[:,changed,3:7]=q[:,changed][:,:,[3,0,1,2]]
    return result
def positive(x,r):
    return np.where(x<-r,0.,np.where(x>r,x,(x+r)**2/(4*r)))
def widen(v):
    return blur(maximum_filter1d(v,size=9,axis=0,mode='nearest'),2.,axis=0,mode='nearest')
def fit(p,cam,key):
    cm=np.array(cam['world']);eye=pos(cm)
    # Signed distance to the bottom screen plane. Positive points are above
    # the lower frame edge. Radius allowance includes the shell around the joint.
    normal=unit(cm[:3,1]-cm[:3,2]*np.tan(np.deg2rad(cam['vertical_deg']*.5)))
    def height(x):return (x-eye)@normal
    def constrain(x,dest,span,space):
        # Spherical cap projection. Bend toward the nearest feasible pole;
        # no changes to either bone length or mesh scale.
        v=unit(dest-x);c=v@normal
        cap=np.minimum(.99999,(-space-height(x))/span)
        cap=np.maximum(cap,-.995)
        ct=np.maximum(-.999999,c-positive(c-cap,.025))
        tangent=unit(v-c[:,None]*normal)
        return x+span[:,None]*(ct[:,None]*normal+np.sqrt(np.maximum(0.,1.-ct**2))[:,None]*tangent)
    def segment(j,k,start,end,name,s):
        a=p[:,j].copy();b=p[:,k].copy()
        q=between(pos(b)-pos(a),end-start)
        for suffix in ('01','02'):
            t=I(name+'_twist_'+suffix+'_'+s)
            p[:,t]=mat(q@rot(p[:,t]),start+mv(q,pos(p[:,t])-pos(a)))
        p[:,j]=mat(q@rot(a),start)
    for s in 'rl':
        cl,up,lo,h=[I(name+'_'+s) for name in ('clavicle','upperarm','lowerarm','hand')]
        sh,el,wr=[pos(p[:,j]).copy() for j in (up,lo,h)]
        lens=norm(el-sh);lenf=norm(wr-el)
        # Only the two long, fully extended strikes exhaust the available
        # forearm. Absorb depth along the eye ray through the weapon, moving
        # the entire held group together. Preserve the projected strike centre.
        if s=='r' and key.startswith('melee'):
            ray=unit(pos(p[:,wp])-eye)
            need=positive(height(wr)-(lenf-8.9),.65)
            depth=widen(need)/np.maximum(ray@normal,.24)
            delta=-ray*depth[:,None]
            rigid=[j for j,n in enumerate(ns) if n.startswith('WPN_') or n in ('ik_hand_gun','ik_hand_r') or (j in arms[s] and n.startswith(digits+('hand',)))]
            p[:,rigid,:3,3]+=delta[None,:,:]
            wr+=delta;el+=delta
        # When the source elbow is already safe, preserve its exact pole.
        # Lower the elbow progressively before the shoulder can enter the shot.
        near=widen(smooth(-14.,-6.,height(el)))
        out=np.array([1. if s=='l' else -1.,0.,0.])
        fore=unit(el-wr)
        biased=unit(blur(fore,2.,axis=0,mode='nearest')+.085*out-.08*normal)
        dest=wr+unit(fore+(biased-fore)*near[:,None])*lenf[:,None]
        elbow=constrain(wr,dest,lenf,7.25)
        # Relax the clavicle towards the seated, lateral shoulder instead of
        # inheriting the source's camera-space shoulder translation.
        exposed=widen(smooth(-19.,-11.5,height(sh)))
        seated_shoulder=pos(orig[up])+out*(12 if s=='r' else 1.5)+np.array([0,1.5,-3.])
        shoulder_goal=sh+exposed[:,None]*(seated_shoulder-sh)*.65
        shoulder_goal+=out*(exposed*1.5)[:,None]
        shoulder_goal=shoulder_goal+(blur(shoulder_goal,2.6,axis=0,mode='nearest')-shoulder_goal)*exposed[:,None]
        shoulder=constrain(elbow,shoulder_goal,lens,13.)
        # Rotate the entire segment and its twist drivers around the old
        # joint, not the mesh origin. Keep wrist and hand bases fixed.
        segment(up,lo,shoulder,elbow,'upperarm',s)
        # The forearm rotation must use the pre-correction wrist position.
        wrist=p[:,h].copy()
        if s=='r' and key.startswith('melee'):p[:,h,:3,3]-=delta
        segment(lo,h,elbow,wr,'lowerarm',s)
        p[:,h]=wrist
        p[:,cl,:3,3]+=shoulder-sh
    return p
def main():
    job.mkdir(exist_ok=True,parents=True)
    (job/'Actions').mkdir(exist_ok=True)
    (assets/'Actions').mkdir(exist_ok=True,parents=True)
    for n in ('target.npz','Contact.npz'):
        shutil.copy2(previous/'Calibration'/n,job/n)
    shutil.copytree(previous/'Audio',assets/'Audio',dirs_exist_ok=True)
    plan=json.loads((previous/'Timeline.json').read_text(encoding='utf8'))
    plan['version']='DW715 Basilisk R2'
    plan['game_camera']=C
    for seg in plan['clips']:
        key=seg['key'];seg['framing']='ads' if key=='charge_ads' else 'hip'
        v=dict(np.load(previous/'Actions'/(key+'.npz')))
        ch=v['channels'].astype(float)
        p=fit(world(ch),C[seg['framing']],key)
        ch=write_channels(p,ch)
        if 'melee_miss' in key:prefix=ch[:49].copy()
        if 'melee_hit' in key:
            # Shared approach and a short handoff to the hit recovery.
            for i in range(49,54):
                t=smooth(49.,54.,float(i))
                if i==49:
                    d=prefix[-1]-ch[48]
                ch[i,:,:7]+=d[:,:7]*(1.-t)
                ch[i,:,3:7]=unit(ch[i,:,3:7])
            ch[:49]=prefix
        v['channels']=ch.astype('f')
        np.savez_compressed(job/'Actions'/(key+'.npz'),**v)
        shutil.copy2(job/'Actions'/(key+'.npz'),assets/'Actions'/(key+'.npz'))
        print('R2',key,len(ch),flush=True)
    for d in (assets,job):(d/'Timeline.json').write_text(json.dumps(plan,indent=2),encoding='utf8')
if __name__=='__main__':main()
