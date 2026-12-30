"""Native V9 pinch fitting. Solve rigid wrist translation and the two primary curl controls on actual finger-pad triangles."""
from author import *
from scipy.optimize import least_squares
def extend(a,b,t):return R.from_rotvec(R.from_matrix(b@a.T).as_rotvec()*t).as_matrix()@a
def setup(a):
    d=donor(a.side=='r')
    A,org,init,hold,loose=pose_info(a,d)
    orig=a.pose[0];local=invposes(orig[a.parents])@orig
    j=a.ids['hand_'+a.side]
    h0=d.hold@A
    skin=np.zeros((len(a.bones),4,4))
    wrist=orig[j].copy()
    wrist[:3,:3]=rot(h0)*np.linalg.norm(orig[j,:3,:3],axis=0)
    wrist[:3,3]=at(h0)
    skin[j]=wrist
    for k in a.fingers():
        n=a.bones[k]
        b=local[k].copy();b[:3,:3]=hold[n]*np.linalg.norm(b[:3,:3],axis=0)
        skin[k]=skin[a.parents[k]]@b
    vs=a.verts(0,pose=skin[None])
    info=[]
    for name,sign in [('index',-1.),('thumb',1.)]:
        key=name+'_03_'+a.side
        tip=a.ids[key]
        mid=a.parents[tip];base=a.parents[mid]
        faces=a.f[np.all(np.isin(a.driver[a.f],[mid,tip]),axis=1)]
        pp=vs[faces]
        dense=np.concatenate([pp[:,0],(pp[:,0]+pp[:,1])*.5,(pp[:,0]+pp[:,2])*.5,(pp[:,1]+pp[:,2])*.5,pp.mean(1)])
        def curl(amount,flex,n=name,id0=base,id1=mid,id2=tip,points=dense):
            T=skin[id0]
            for i,k in enumerate([id0,id1,id2]):
                b=local[k].copy()
                b[:3,:3]=extend(hold[a.bones[k]],loose[a.bones[k]],amount if i==0 else flex)*np.linalg.norm(b[:3,:3],axis=0)
                T=(skin[a.parents[id0]] if i==0 else T)@b
            return pos(T@np.linalg.inv(skin[id2]),points)
        info.append(curl)
    return info
def fit(a,warm=None):
    info=setup(a)
    scale=min(.49,np.linalg.norm(a.port[0,:3,0])*(.51 if a.name.startswith("rsh") else .526))
    radius=scale+.027
    sign=-1 if a.side=='r' else 1
    def residual(x,echo=False):
        delta=x[:3]
        diff=[]
        for k,d in enumerate(info):
            p=d(x[3+2*k],x[4+2*k])+delta
            r=np.linalg.norm(p[:,:2],axis=1)
            distance=np.hypot(r,np.maximum(0.,np.abs(p[:,2])-1.29))
            ind=distance.argmin()
            n=np.array([-.90*sign,.435])*(1-2*k)
            dmin=distance[ind]
            weights=np.exp(-np.minimum((distance-dmin)/.032,100))
            pad=weights@p/weights.sum()
            diff.extend([(dmin-radius)/.004,*(pad[:2]-n*.55)/.19,(pad[2]+.18)/.52])
            if echo:print(k,p[ind].round(3),dmin.round(3),pad.round(3))
        if warm is not None:return np.r_[diff,(x-warm)/np.array([.18,.18,.14,.133,.096,.13,.115])]
        return np.r_[diff,x[:3]/[1.3,1.3,1.75],x[3:]/.48,x[3]-x[4],x[5]-x[6]]
    seed=np.zeros(7)
    if a.name.startswith('de'):seed[:3]=[-.25,-.6,-1.55]
    if a.name.startswith(('n9','viper')):seed[:3]=[-.21*sign,.02,.14]
    lo=[-2,-2,-3,-.72,-.65,-.8,-.9];hi=[2,2,2,.95,.9,1.,1.]
    def ls(x):return least_squares(residual,x,bounds=(lo,hi),max_nfev=60)
    if a.name=="viper_L1":seed=np.array([.65,1.18,-.86,.22,-.07,.69,.55])
    if warm is not None:return ls(warm).x.tolist()
    sol=ls(seed)
    if sol.cost>4 and a.name!='viper_L1':
        rng=np.random.default_rng(435)
        for k in [rng.uniform([-.82,.12,-1.75,-.45,-.25,-.3,-.3],[.45,.89,1.4,.91,.81,.87,.9])*[sign,1,1,1,1,1,1] for i in range(12)]:
            candidate=ls(k)
            if candidate.cost<sol.cost:sol=candidate
            if sol.cost<3:break
    print(a.name,sol.x.round(3),round(sol.cost,2),flush=True)
    residual(sol.x,True)
    return sol.x.tolist()
if __name__=='__main__':
    data={}
    # Preserve the selected contact basin, then fit to the port-specific capsule diameter.
    coarse=json.loads((art/'coarse.json').read_text()) if (art/'coarse.json').exists() else {}
    for name in names:
        for s in ('R0','L1'):
            if name=='de' and s=='L1':continue
            k=name+'_'+s
            if k in coarse and name in ('de','pulse'):data[k]=coarse[k]
            else:data[k]=fit(Take(k),np.array(coarse[k]) if k in coarse else None)
    (art/'pinches.json').write_text(json.dumps(data,indent=2))
