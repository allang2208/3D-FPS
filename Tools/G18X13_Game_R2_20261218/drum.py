"""Fit the approved R2 hand to the actual project magazine. Coordinates in cm."""
import os,sys
from pathlib import Path
tool=Path(__file__).resolve().parent
game=tool.parents[1]/'Work'/tool.name
sys.path.insert(0,str(tool.parent/'G18X13_Hands_R2_20261218'))
from fit import *
from scipy.optimize import least_squares
raw=np.load(game/'anchor.npz')
palm=I('hand_l');indices=arms['l'];finger=[i for i in indices if ns[i].startswith(digits)]
geom=np.load(job/'geometry2.npz')
vs=geom['G18_V9_co'];wt=geom['G18_V9_wt'];dom=wt.argmax(1)
shell=xform(raw['shell'],grip[mag]);neck=xform(raw['neck'],grip[mag])
# The actual V2 drum is longitudinal. A smooth support envelope captures the
# endcaps and lip without letting fingers catch the cosmetic grooves.
ang=np.arange(28)*2*np.pi/28
axes=[[0.,-1.,0.],[0.,1.,0.]]
for y in [-.96,-.72,-.36,0.,.36,.72,.96]:
    axes.extend([[np.cos(a)*np.sqrt(1-y*y),y,np.sin(a)*np.sqrt(1-y*y)]for a in ang])
axes=np.array(axes)
bounds=(shell@axes.T).max(0)
naxes=np.array([[1.,0.,0.],[-1.,0.,0.],[0.,1.,.32],[0.,-1.,-.32],[0.,0.,1.],[0.,0.,-1.]])
nb=(neck@naxes.T).max(0)
names5=['thumb','index','middle','ring','pinky']
grasp0=raw['grasp'];donor={n:grip[mag]@grasp0[j] for j,n in enumerate(raw['names'])}
cup=rest.copy()
for i in indices:cup[i]=donor[ns[i]]
tip=[];sample=[]
for name in ['hand']+names5:
    ids=[palm] if name=='hand' else [i for i in finger if ns[i].startswith(name+'_')]
    sel=np.flatnonzero(np.isin(dom,ids))
    sample.extend(sel[::max(1,len(sel)//100)])
    if name!='hand':
        q=np.flatnonzero(dom==I(name+'_03_l'))
        tip.append(np.arange(len(sample),len(sample)+len(q[::5])))
        sample.extend(q[::5])
sample=np.array(sample)
weights=wt[sample].copy().astype(float)
weights[:,palm]+=weights.sum(1)-weights[:,[palm]+finger].sum(1)
weights=weights[:,[palm]+finger]
points=np.c_[vs[sample],np.ones(len(sample))]
rr=inv(rest[[palm]+finger])
def fit(a,mode):
    src=a.copy()
    # Start the inserted drum in the project cup orientation. Keep the lateral X13 grip on removal.
    if mode!='out':
        src[palm]=mat(turn(rot(a[palm]),rot(cup[palm]),.26),.73*pos(a[palm])+.27*pos(cup[palm]))
    local=rel(a)
    def evaluate(z):
        y=src.copy()
        y[palm]=mat(R.from_rotvec(z[3:6]).as_matrix()@rot(src[palm]),pos(src[palm])+z[:3])
        for j in finger:
            fields=ns[j].split('_')
            r=rot(local[j])
            if fields[1]!='metacarpal':
                k=6+4*names5.index(fields[0]);index=int(fields[1])-1
                r=r@R.from_rotvec([0.,z[k+3] if index==0 else 0.,z[k+index]]).as_matrix()
            y[j]=y[J[j]]@mat(r,pos(bind[j]))
        return y
    def err(z):
        y=evaluate(z)
        matrix=(weights@((y[[palm]+finger]@rr).reshape(-1,16))).reshape(-1,4,4)
        pts=mv(matrix,points)[:,:3]
        gap=np.minimum((pts@axes.T-bounds).max(1),(pts@naxes.T-nb).max(1))
        # Small pad compression is intentional, other digits follow the source with joint limits.
        hit=np.array([np.sort(gap[v])[:4].mean() for v in tip])
        contact=np.array([5.,4.,3.,2.,1.4])*(hit+.035)
        return np.r_[np.minimum(gap+.11,0.)*2.7,contact,z[:3]*.94,z[3:6]*6.,z[6:]*2.65]
    limit=np.r_[[1.75,1.75,1.75,.29,.29,.29],np.tile([.31,.27,.23,.19],5)]
    result=least_squares(err,np.zeros(26),bounds=(-limit,limit),max_nfev=17,ftol=1.e-5)
    fitpose=evaluate(result.x)
    print(mode,'wrist',pos(fitpose[palm]).round(3),'offset',result.x[:3].round(3),flush=True)
    return fitpose
def sample(key,frame):
    p,_=load_pose(job/'Single'/(key+'.npz'))
    return grip[mag]@inv(p[frame,mag])@p[frame]
def write(side,key,p,s):
    d=dict(np.load(job/side/(key+'.npz')))
    local=inv(bind)@rel(p);q=quat(rot(local))
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(2)<0,-1.,1.),axis=0)[:,:,None]
    drive=np.concatenate((pos(local)*.01,q[:,:,[3,0,1,2]]),axis=2)
    ids=arms[s]+[I('ik_hand_'+s)]
    d['channels'][:,ids]=drive[:,ids]
    (game/side).mkdir(exist_ok=True)
    np.savez(game/side/(key+'.npz'),**d)
def window(key):
    if key.startswith('inspect'):return [('inspect',17,28,124,135)]
    if 'fast' in key:
        return [('in',34,42,70,81)] if 'empty' in key else [('in',42,49,88,99)]
    # Do not constrain the departing drum when the empty one drops free.
    return [('out',12,23,30,36),('in',60,65,115,124)] if 'empty' in key else [('out',12,23,54,59),('in',60,65,125,137)]
def solve_drum(key,poses):
    p,_=load_pose(job/'Single'/(key+'.npz'));original=rel(p)
    frames=np.arange(len(p));hand=p[:,palm].copy()
    for mode,a,b,c,d in window(key):
        goal=poses[mode]
        target=p[:,mag]@inv(grip[mag])@goal[palm]
        ease=smooth(a,b,frames)*(1.-smooth(c,d,frames))
        # The native clip teleports a hidden prop between the discarded and fresh drum.
        # A hand must never inherit the reset.
        ease*=1.-smooth(5.5,10.,norm(pos(target)-pos(hand)))
        v=smooth(a+1,b,frames)*(1.-smooth(c-1,d-1,frames))*ease
        outward=unit(pos(target)-pos(p[:,mag]@inv(grip[mag])@mat(p=[0,6.09,-20.8])))
        hand=mat(turn(rot(hand),rot(target),ease),pos(hand)+(pos(target)-pos(hand))*ease[:,None]+outward*(2.3*ease*(1-ease))[:,None])
        dst=rel(goal)
        for j in finger:
            original[:,j,:3,:3]=turn(rot(original[:,j]),rot(dst[j]),v)
    pole_reach(p,'l',pos(hand),rot(hand)[:,:,0])
    fore=rot(p[:,I('lowerarm_l')]);ax=rot(hand)@rot(bind[palm]).T
    axial=fore.swapaxes(1,2)@between(ax[:,:,0],fore[:,:,0])@ax
    angle=np.unwrap(np.arctan2(axial[:,2,1],axial[:,1,1]))
    for k,share in [('01',1.),('02',.5)]:
        j=I('lowerarm_twist_'+k+'_l')
        p[:,j,:3,:3]=fore@rx(np.degrees(angle)*share)@rot(bind[j])
    p[:,palm]=hand;p[:,I('ik_hand_l')]=hand
    for j in finger:chain(p,j,rot(original[:,j]))
    # Carry only the support-chain changes into the opposite two-hand rig.
    for side,s,value in [('Single','l',p),('Left','r',mirror(p))]:
        before,_=load_pose(job/side/(key+'.npz'))
        mask=np.zeros(len(p))
        for _,a,b,c,d in window(key):mask=np.maximum(mask,smooth(a-2,a+2,frames)*(1-smooth(d-2,d+2,frames)))
        ids=arms[s]+[I('ik_hand_'+s)]
        a0=rel(before);a1=rel(value)
        for j in ids:
            q=turn(rot(a0[:,j]),rot(a1[:,j]),mask)
            t=pos(a0[:,j])+(pos(a1[:,j])-pos(a0[:,j]))*mask[:,None]
            before[:,j]=before[:,J[j]]@mat(q,t)
        write(side,key,before,s)
if __name__=='__main__':
    poses={k:fit(sample(label,i),k)for k,label,i in [('out','reload_drum',27),('in','reload_drum',90),('inspect','inspect_drum',70)]}
    np.savez(game/'drum_fit.npz',**poses)
    takes=[f.stem for f in (job/'Single').glob('*_drum*.npz')]
    for key in takes:solve_drum(key,poses)
    (game/'drum_windows.json').write_text(json.dumps({key:window(key) for key in takes},indent=2))
