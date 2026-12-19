"""Right index mesh measurements in one frame shared by the before/after pair."""
from profile10 import *
from pads9 import sdf
def measure():
    old=np.load(w9/'inspect/evaluated.npy','r')
    new=np.load(out/'inspect/evaluated.npy','r')
    a=np.load(w9/'inspect.npz');b=a['bones'][600];m=a['m'][600]
    r={}
    for name,source in [('R9',old),('R10',new)]:
        p=source[600]
        q=stations(p,b)
        sel=weight>.68
        r[name]=dict(length=float(q[sel,1].max()),cross_sections={},gap=float(sdf(xform(p[sel],inv(m[1])),1).min()))
        # Intersect the edited surface in the reference frame using corresponding stations.
        for u in (2.1,4.08,5.65,6.67,8.45,9.45):
            y=u if name=='R9' else u-np.interp(u,[2.1,4.08,5.65,6.67,8.45,9.45],[.142,.296,.49,.698,1.15,1.239])
            tri=q[faces[(weight[faces].mean(1)>.35)]]
            first=tri.reshape(-1,3);second=np.roll(tri,-1,axis=1).reshape(-1,3)
            use=(first[:,1]<=y)&(second[:,1]>y)
            d=(second-first)[use]
            cut=first[use]+d*((y-first[use,1])/d[:,1])[:,None]
            cut=cut[abs(cut[:,2])<1.65]
            r[name]['cross_sections'][str(u)]=np.ptp(cut[:,[0,2]],axis=0).tolist()
    r['shortening_percent']=100*(1.-r['R10']['length']/r['R9']['length'])
    r['join_max_delta']=float(abs(new[[0,-1]]-old[[0,-1]]).max())
    r['scope']=dict(time_seconds=600/180,master_frame=5445)
    h=np.load(out/'inspect/geometry.npz')['hits']
    r['intersections']=dict(samples=len(h),nonadjacent_self=int((h[:,1:3]>0).any(1).sum()),hand_prop=int((h[:,3:]>0).any(1).sum()),hand_hand=int((h[:,0]>0).sum()))
    (out/'Project/Fit.json').write_text(json.dumps(r,indent=2))
    print(r)
if __name__=='__main__':measure()
