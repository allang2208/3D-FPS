from bake import *
from scipy.interpolate import LinearNDInterpolator
from scipy.optimize import least_squares
def makegrip():
    h=I['hand_r']
    root=b.inv[h]@b.rest
    ids=b.verts([2]);ids=ids[b.v[ids,0]<0];S=b.S[ids];weights=S[:,3::4]
    groups=[np.flatnonzero(weights[:,h].toarray().ravel()>.72)]
    for f in fingers:groups.append(np.flatnonzero(np.asarray(weights[:,children[f,1,'r']].sum(1)).ravel()>.5))
    wood=mesh('CarriedLogSM').v*[1.2,.56,.56]
    angle=np.arctan2(wood[:,1],-wood[:,2]);rad=np.linalg.norm(wood[:,1:],axis=1)
    mask=(abs(wood[:,0])<45.)&(rad>6.)
    shape=LinearNDInterpolator(np.c_[wood[:,0],angle][mask],rad[mask],fill_value=8.6)
    D=unit(vec([.66,-.75,-.05]));P=vec([0.,-.25,1.])
    base=axes(D[None],P[None],-1)[0]
    x0=np.r_[np.tile([-16.,-6.,5.],4),[15.,-10.,2.,0.,0.,0.,0.,0.,0.],np.zeros(3),20.,6.,-10.]
    def evalpose(x):
        m=root.copy();bend(m,'r',x[:21])
        q=S@(m@b.inv)[:,:3,:].transpose(0,2,1).reshape(-1,3)
        orient=rot(x[21:24])@base
        p=q@orient.T+x[-3:]
        a=np.arctan2(p[:,1],-p[:,2])
        gap=np.linalg.norm(p[:,1:],axis=1)-shape(p[:,0],a)
        return p,orient,gap
    def loss(x):
        p,o,g=evalpose(x)
        a=np.array([np.sort(g[i])[[0,20,60]] for i in groups])
        return np.r_[np.minimum(0.,g-.145)*2.,((a-[.18,.34,.65])*[5.,2.,.8]).ravel(),(x-x0)*np.r_[np.ones(21)*.025,np.ones(3)*.04,.1,.10,.07],np.maximum(0.,-p[:,1]-10.5)*.1]
    x=least_squares(loss,x0,bounds=(np.r_[np.tile([-36,-40,-21],4),np.full(9,-50),-26,-24,-32,15.,3.,-14.],np.r_[np.tile([21,45,45],4),np.full(9,50),35.,29.,34.,29.,10.,-4.5]),ftol=.00008,max_nfev=77,diff_step=.0002).x
    _,M,g=evalpose(x)
    print('grip',x.round(3),'min spacing',[round(float(np.min(g[q])),3) for q in groups],flush=True)
    save('timber_support',dict(rotation=M,wrist=x[-3:],angles=x[:21]))
def rig():
    p=np.load('pose_CarryLog.npz')
    ur=np.load('load_v3.npz')['pose'];t=np.load('load_v3.npz')['CarriedLogSM'];d=read('timber_support')
    R0=t[:,:3,:3]/[1.2,.56,.56]
    under=vec(d['wrist']);O=R0@vec(d['rotation'])
    w=mesh("UE_2")
    bark=mesh("CarriedLogSM").v
    q=bark[bark[:,2]<-4];low=LinearNDInterpolator(q[:,:2],q[:,2])
    for j in range(5):
        poses=ur.copy()
        W=t[:,:3,3]+R0@under
        X,E,H,a,err=simple(poses,-1,W,O,d['angles'])
        gaps=[]
        for i,m in enumerate(poses):
            prep_arm(m,-1,X[i],E[i],H[i],a)
            p=xf(w.skin(m),np.linalg.inv(t[i]))
            p=p[(abs(p[:,0])<36)&(abs(p[:,1])<11)]
            gaps.append(.56*np.nanmin(low(p[:,:2])-p[:,2]))
        print(j,'shoulder',min(gaps),max(gaps),'reach',np.max(err),flush=True)
        if j<4:t[:,2,3]+=.9*filt(.113-np.array(gaps),1.,mode='wrap')
    offset=poses[-1,0,:3,3]-poses[0,0,:3,3]
    poses[-1]=poses[0];poses[-1,:,:3,3]+=offset
    t[-1]=t[0];t[-1,:3,3]+=offset
    np.savez('pose_CarryLog.npz',pose=poses,CarriedLogSM=t)
if __name__=='__main__':rig()
