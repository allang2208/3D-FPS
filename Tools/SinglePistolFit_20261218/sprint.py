from contacts import *
def local(d,p):
    a=matrix(p['b']);return np.concatenate([a[:1],np.linalg.inv(a[d.parents[1:]])@a[1:]])
def blend(d,x,y,u):
    a=local(d,x);b=local(d,y)
    sc=np.linalg.norm(a[:,:3,0],axis=-1)
    q=Rotation.from_matrix(a[:,:3,:3]/sc[:,None,None]).as_quat()
    r=Rotation.from_matrix(b[:,:3,:3]/np.linalg.norm(b[:,:3,0],axis=-1)[:,None,None]).as_quat()
    new=a*(1-u)+b*u
    new[:,:3,:3]=Rotation.from_quat(q*(1-u)+r*np.sign(np.sum(q*r,axis=1,keepdims=True))*u).as_matrix()*sc[:,None,None]
    for i,p in enumerate(d.parents):
        if p>=0:new[i]=new[p]@new[i]
    return new
def skin(d,b,delta=None):
    a=trans((b@d.ri)[d.bones],(d.v if delta is None else d.v+delta)[d.rows])*d.weight
    xyz=np.zeros_like(d.v);np.add.at(xyz,d.rows,a)
    return xyz
def fp(d,v,b):
    w=460;h=290
    dep=np.maximum(2,v[:,1]);p=np.c_[w*.5-v[:,0]*250/dep,h*.235-v[:,2]*250/dep,dep]
    colors=np.array([[216,158,127] if m<3 else [138,158,201] if 'magazine' not in d.slots[m].lower() else [210,190,93] for m in range(len(d.slots))],float)
    mask=(v[d.f,1]>3).all(1)
    return draw(p,d.f[mask],colors[d.ids[mask]],w,h)
def inspect(phase):
    images=[]
    for k in ['N','V','NL','VL']:
        d=Model(k,phase);d.parents=json.load(open(job/phase/(k+'.json')))['parents']
        first=d.clips['idle'][0];target=d.clips['sprint'][2]
        a=[];stats=[]
        for u in [0,.25,.5,.75,1]:
            b=blend(d,first,target,u);v=skin(d,b)
            grip=b[d.id('hand_'+d.dominant),:3,3];body=b[d.id('WPN_Trigger'),:3,3]
            stats.append([round(float(np.linalg.norm(grip-body)),2),np.round(body,1).tolist()])
            a.append(fp(d,v,b))
        print(k,stats)
        images.append(np.hstack(a))
    cv2.imwrite(str(job/phase/'sprint.png'),np.vstack(images)[:,:,::-1])
if __name__=='__main__':inspect(sys.argv[1] if len(sys.argv)>1 else 'Baseline')
