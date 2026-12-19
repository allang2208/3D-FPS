from contacts import *
def follower(part,d,b):
    rows,idx=part.rows,part.bones
    remap=[d.id(n) if n in d.names else 0 for n in part.names]
    m=b[remap]@part.ri
    xyz=np.zeros_like(part.v)
    np.add.at(xyz,rows,trans(m[idx],part.v[rows])*part.weight)
    return xyz
def show(d,v,b,part,pts,side):
    mm=object.__new__(Model);mm.__dict__=d.__dict__.copy()
    idx=(d.ids>=3)&(d.ids<7)
    mm.f=np.vstack([part.f,d.f[idx]+len(pts)])
    mm.ids=np.r_[np.ones(len(part.f),int),d.ids[idx]]
    return fig(mm,np.vstack([pts,v]),b,side,390,282)
if __name__=='__main__':
    g=Model('N');v,b=g.skin();images=[]
    for key in ('Wrist','Jason','Kaitlin','Glove'):
        part=Model(key);pts=follower(part,g,b)
        print(key,part.slots[:4],part.names[:3],part.ref[part.id('hand_r'),:3,3],np.quantile(cKDTree(v[g.arm]).query(pts)[0],[.5,.95,1]))
        images.append(np.hstack([show(g,v,b,part,pts,i) for i in [0,1]]))
    cv2.imwrite(str(job/'clothes.png'),np.vstack(images)[:,:,::-1])
