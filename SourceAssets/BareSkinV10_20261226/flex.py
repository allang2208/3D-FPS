"""Compare single-axis flex, extension and radial/ulnar deviation in each native bind."""
from verify import *
from scipy.spatial.transform import Rotation
def cycle(a,v,t,n,targets):
    p=v['p'].astype('f8')
    sgn=np.sign((geom(p,t)*n.mean(1)).sum())
    out={}
    for side in 'lr':
        if 'hand_'+side not in a.bones:continue
        def joint(name):return np.array(a.bones[name+'_'+side]['t'])
        W=joint('hand')
        ids=np.flatnonzero((np.linalg.norm(p-W,axis=1)<5.5)[t].all(1))
        if len(ids)<10:continue
        u,tri=np.unique(t[ids],return_inverse=True)
        tri=tri.reshape(-1,3)
        x=p[u]-W
        f=unit(joint('middle_01')-W)
        r=joint('index_metacarpal')-joint('pinky_metacarpal');r=unit(r-(r@f)*f)
        z=np.cross(f,r)
        chain={a.bones['hand_'+side]['index']}
        for b in a.bones.values():
            if b['parent'] in chain:chain.add(b['index'])
        weights=(v['w'][u]*np.isin(v['bone'][u],list(chain))).sum(1).astype(float)
        for name,axis,deg in [('FlexA',r,40),('FlexB',r,-40),('Radial',z,20),('Ulnar',z,-35)]:
            nm='JC_Wrist'+name+'_'+side.upper()
            d=np.zeros_like(p)
            if nm in targets:
                ii,dd=targets[nm];d[ii]=dd
            rot=Rotation.from_rotvec(axis*np.radians(deg)).as_matrix()
            mat=np.eye(3)+weights[:,None,None]*(rot-np.eye(3))
            point=np.einsum('nij,nj->ni',mat,x+d[u])
            cn=unit(np.einsum('ntij,ntj->nti',mat[tri],n[ids]))
            dot=(unit(geom(point,tri))*sgn*cn.mean(1)).sum(1)
            out[nm]=[int((dot<-.01).sum()),round(float(dot.min()),4)]
    return out
def run(k):
    a=Mesh(k);v,t,n,_,_,morph,_=unpack(a)
    orig={name:(a.lookup[m['v']],m['d']) for name,m in a.morph.items()}
    return k,dict(old=cycle(a,a.v,a.t,a.n,orig),new=cycle(a,v,t,n,morph))
if __name__=='__main__':
    import multiprocessing
    name=sys.argv[1]
    with multiprocessing.Pool(4) as pool:
        d=dict(pool.map(run,group(name)))
    save(W/('flex_'+name+'.json'),d)
    for field in ['old','new']:
        print(field,'poses',sum(len(v[field]) for v in d.values()),'folds',sum(q[0] for v in d.values() for q in v[field].values()))
