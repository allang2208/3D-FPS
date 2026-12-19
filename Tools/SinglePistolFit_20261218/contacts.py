from measure import *
sys.path.insert(0,str(proj/'SourceAssets/Super90ContactR9_20261008/pydeps'))
import igl
src=proj/'Work/Nightjar_Game_20261217';family=proj/'Work/PistolFamily_20261217'
mes=np.load(family/'M1911/Mesh.npz');n=int(mes['arm_count']);co=mes['co'][:n]
names=np.load(family/'M1911/rig.npz')['names'].tolist()
weight=mes['weight'][:n];ids,bb=np.nonzero(weight);tags=np.array([names[i] for i in np.argmax(weight,axis=1)])
other=np.load(family/'M1911/mirror.npy')
def combine(d,role='idle',frame=0,rest=None):
    v,b=d.skin(role,frame)
    bind=(co if d.dominant=='r' else other) if rest is None else rest
    t=np.zeros_like(bind)
    m=(b@d.ri)[[d.id(k) if k in d.names else 0 for k in names]]
    np.add.at(t,ids,trans(m[bb],(bind*[1,-1,1])[ids])*weight[ids,bb,None])
    q=d.f[np.isin(d.ids,[3,4,5,6]) if d.key.startswith('N') else d.ids>=3]
    return t,v,b,q
def assembly(d,t,v,q):
    keep=mes['material']<3;copy=object.__new__(Model);copy.__dict__=d.__dict__.copy()
    copy.f=np.vstack([mes['faces'][keep],q+len(t)]);copy.ids=np.hstack([mes['material'][keep],d.ids[np.isin(d.ids,[3,4,5,6]) if d.key.startswith('N') else d.ids>=3]])
    return copy,np.vstack([t,v])
def distance(t,v,q):
    return igl.point_mesh_squared_distance(t,v,q)[0]**.5
if __name__=='__main__':
    images=[]
    for key in ['N','V','NL','VL']:
        d=Model(key)
        t,v,b,q=combine(d);ex,z=assembly(d,t,v,q)
        images.append(np.hstack([fig(ex,z,b,i) for i in [0,1,-1]]))
        dist=distance(t,v,q)
        for side in 'rl':
            print(key,side,[(tag,(np.quantile(dist[np.char.startswith(tags,tag)&np.char.endswith(tags,'_'+side)],[.01,.1])*10).round(1).tolist()) for tag in ['hand','middle','ring','pinky','thumb','index']])
    cv2.imwrite(str(job/'contact.png'),np.vstack(images)[:,:,::-1])
