from calibrate import *
from relax6 import band,spread_mask,correct_fold
from contacts6 import weights,project
from collision import envelope
from scipy.ndimage import maximum_filter1d
def correct_elbow(p,b,g):
    # As a bent arm passes the camera, restore the volume of the original V9
    # elbow with a smooth swing between the upper-arm and forearm frames.
    raw=np.load(work.parent/'DE50XViewStudy_R4_20261216'/'bind.npz')['positions']*[1,-1,1]
    j0,j1,j2=[index[v] for v in ('upperarm_l','lowerarm_l','hand_l')]
    skeleton=np.array(meta['v9_bind_origins'])
    dr=np.array(meta['rigid_corrections'])
    U,E,H=skeleton[[j0,j1,j2]]
    d=raw-E;coord=d@unit(H-U)
    ids=np.where((abs(coord)<15)&(~right))[0]
    u=coord[ids]
    delta=d[ids]
    mix=smooth(-8,8,u)
    basepos=raw[ids]
    for i in range(len(b)):
        w=(1-g[i,0])
        if w<.001:continue
        bone=b[i];goal=bone[j1,:3,3]
        ru=bone[j0,:3,:3]@bind[j0,:3,:3].T@dr[j0]
        rd=bone[j1,:3,:3]@bind[j1,:3,:3].T@dr[j1]
        ru=between(ru@(E-U),goal-bone[j0,:3,3])@ru
        rd=between(rd@(H-E),bone[j2,:3,3]-goal)@rd
        pose=Rotation.from_matrix(rd@ru.T).as_rotvec()
        rot=Rotation.from_rotvec(pose[None,:]*mix[:,None]).as_matrix()@ru
        new=mv(rot,delta)+goal
        fac=smooth(14.,4.,abs(u))*w*.86
        p[i,ids]+=(new-p[i,ids])*fac[:,None]
def adjust(label,new,first):
    d=np.load(work/(label+'.npz'));p=d['p'];m=d['m'];b=d['bones'];g=d['contact']
    tests=np.load(work/(label+'_pairs.npz'))
    flags=tests['mask'];same=(flags&2)>0;cross=((flags&1)>0)
    # The new tucked support intentionally permits minor glove compression.
    near=(g[:,0]>.91)&(g[:,1]>.91)
    cross[near]=False
    if first:correct_elbow(p,b,g)
    def adjust_local(idx,signal,func):
        signal=band(signal.astype('f'),5,1.5)
        for i in np.where(signal>.01)[0]:
            v=xform(p[i],inv(m[i,idx]));x,y,z=v.T
            direction=func(x,y,z,i)
            p[i]+=direction@m[i,idx,:3,:3].T*signal[i]
    def has(mask,group):return np.any(mask[:,weight(group)>.21],axis=1)
    def palm(x,y,z,i):
        grip=np.exp(-((x+3.25)/2.3)**2-((y-35.4)/2.9)**2-((z+14.2)/4.6)**2)*(~right)
        return np.outer(grip,[-.85,.28,-.04])
    def fingertips(x,y,z,i):
        a=np.exp(-((x+1.)/3.7)**2-((y-38.6)/2.6)**2-((z+19.4)/2.6)**2)
        return np.outer(a*(~right),[.0,.48,-1.29])+np.outer(a*right,[.06,-.06,.29])
    def ridge(x,y,z,i):
        a=np.exp(-((x-.1)/2.5)**2-((y-2.3)/1.3)**2-((z-.16)/1.57)**2)*(~right)
        b=np.exp(-((x+.65)/1.8)**2-((y+1.9)/1.62)**2-((z+.51)/1.25)**2)*(~right)
        return np.outer(a,[.04,.83,-.14])+np.outer(b,[-.12,-.31,-.60])
    def contact(x,y,z,i):
        d1=right*np.exp(-((x+.01)/2.34)**2-((y-40.)/2.3)**2-((z+12.8)/1.61)**2)
        d2=right*np.exp(-((x+1.68)/1.26)**2-((y-32.5)/1.66)**2-((z+13.)/2.4)**2)
        d3=np.exp(-((y-36.1)/3.1)**2-((z+20.5)/1.2)**2)*(~right)
        return np.outer(d1,[0,.05,-.52])+np.outer(d2,[-.30,0.,0.])+np.outer(d3,[0.,.04,-.44])
    def slide(x,y,z,i):
        a=np.exp(-((y-34.4)/3.55)**2-((z+4.3)/2.2)**2)*(~right)
        return np.outer(a,[0,0,.57])
    def rthumb(x,y,z,i):
        a=np.exp(-((x+2.5)/2.3)**2-((y-35.6)/2.4)**2-((z+13.2)/2.55)**2)
        return np.outer(a*weight(['thumb_02_r','thumb_03_r']),[-.34,-.07,.61])+np.outer(a*weight(['middle_02_r','middle_03_r']),[0,.12,-.38])
    adjust_local(0,has(cross,['thumb_01_l','hand_l','thumb_02_l']),palm)
    adjust_local(0,has(cross,['index_01_l','index_metacarpal_l','pinky_03_r']),fingertips)
    adjust_local(0,has(same,['thumb_03_r','middle_03_r']),rthumb)
    adjust_local(0,np.any(flags&4,axis=1),contact)
    adjust_local(1,np.any(flags&8,axis=1),slide)
    adjust_local(3,np.any(flags&32,axis=1),ridge)
    active=same.any(1)|cross.any(1)|((flags&124)>0).any(1)
    active=maximum_filter1d(active.astype(int),15)>0
    if first:active|=~near
    # Smooth only implicated skin regions. Keep stable contact untouched.
    correct_fold(p,same)
    ids=np.where(active)[0]
    for j in range(0,len(ids),175):
        k=ids[j:j+175];x=p[k]
        project(x,m[k],.068,(0,1,2,3),6)
        envelope(x,m[k],(0,1,3,0,1),.097)
        p[k]=x
    np.savez(work/(new+'.npz'),p=p,m=m,bones=b,contact=g)
    print(label,new,len(ids),flush=True)
if __name__=='__main__':
    for name in sys.argv[1:]:
        adjust(name+'1',name+'2',True)
