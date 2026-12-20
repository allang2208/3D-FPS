from strength import *
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import gaussian_filter1d as blur
def build():
    k="CarryLog";p,c=make_body(k)
    T=prop_anchors(k,p,c);setup_carry(k,p,c,T)
    a=T['CarriedLogSM']
    obj=mesh('CarriedLogSM')
    underside=obj.v[obj.v[:,2]<-4.]
    low=LinearNDInterpolator(underside[:,:2],underside[:,2])
    w=mesh("UE_2");hand=b.verts([2]);hand=hand[b.v[hand,0]<0]
    def min_dist(z,m,v):
        q=xf(v,np.linalg.inv(z))
        near=q[(np.abs(q[:,0])<36)&(abs(q[:,1])<11)]
        return np.nanmin((low(near[:,:2])-near[:,2])*.56)
    wrist=np.full(len(p),-11.5)
    for _ in range(4):
        nxt=p.copy()
        for s in [1,-1]:
            if s>0:X,E,H,angles,err=free(k,p,c,s)
            else:
                C=a[:,:3,3]+np.stack([wrist*0-6.30,wrist*0+20.,wrist],axis=1)
                D=np.tile([.62,.78,-.02],(len(p),1))
                angles=np.r_[np.tile([-16,-11,2],4),[3.,-12.,-11.,5.,-4.,0.,0.,0.,0.]]
                X,E,H,angles,err=simple(p,s,C,axes(D,np.tile([.26,-.04,1.],(len(p),1)),s),angles)
            for i,m in enumerate(nxt):prep_arm(m,s,X[i],E[i],H[i],angles)
        gaps=np.array([[min_dist(t,m,w.skin(m)),min_dist(t,m,b.skin(m)[hand])] for m,t in zip(nxt,a)])
        print(gaps.min(0),gaps.max(0),flush=True)
        if _<3:
            a[:,2,3]+=blur(.115-gaps[:,0],1.,mode='wrap')*.89
            wrist+=blur(gaps[:,1]-.09,1.,mode='wrap')*.98
    off=nxt[-1,0,:3,3]-nxt[0,0,:3,3]
    nxt[-1]=nxt[0];nxt[-1,:,:3,3]+=off
    a[-1]=a[0];a[-1,:3,3]+=off
    np.savez('pose_'+k+'.npz',pose=nxt,**T)
if __name__=='__main__':build()
