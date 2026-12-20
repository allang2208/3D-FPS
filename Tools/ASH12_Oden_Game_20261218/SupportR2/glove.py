"""Refine marginal contacts at the thumb, strap and thenar surface on BOTH skinned meshes."""
from skin import *
from fit import Collision
from scipy.optimize import least_squares
import concurrent.futures
def refine(tag):
    v,fam=tag.split('_',1)
    initial=W/('live_'+tag+'.json')
    x0=np.array(json.loads(initial.read_text())['x'])
    base=refpose(v,fam)
    guard=Collision(v,fam)
    blocks=[]
    current=change(base,x0)
    for kind in ('skin','gloves'):
        p,w,rest,faces,_=meshdata(kind)
        mask=np.isin(w.argmax(1),F+[H])
        faces=faces[mask[faces].all(1)]
        local=m.mat(R_CONV_T)@F_FLIP@m.inv(rest)
        def project(pose):
            mix=(w@((pose@local)[:,:3].reshape(-1,12))).reshape(-1,3,4)
            return m.mv(mix[:,:,:3],p)+mix[:,:,3]
        skin=project(current)
        ds=guard(skin)
        near=faces[ds[faces].min(1)<.38]
        idx,ix=np.unique(near,return_inverse=True)
        ix=ix.reshape(-1,3)
        def coeff():
            mat=w[idx,:,None]*np.column_stack([p[idx],np.ones(len(idx))])[:,None,:]
            q=mat[:,0:27].reshape(len(idx),-1)
            edges=np.unique(np.sort(np.vstack([ix[:,[0,1]],ix[:,[1,2]],ix[:,[0,2]]]),axis=1),axis=0)
            return np.vstack([q,q[edges].mean(1),q[ix].mean(1)])
        mat=coeff()
        def mul(b):return b@((current[:27]@local[:27])[:,:3].transpose(0,2,1).reshape(-1,3))
        blocks.append((mat[guard(mul(mat))<.34],local[:27]))
    limits=np.array([.27,.27,.27,3.,3.,3.]+[6.,7.,8.,4.]*5)
    def fun(x):
        t=change(base,x)[:27]
        d=np.concatenate([guard(b@((t@c)[:,:3].transpose(0,2,1).reshape(-1,3))) for b,c in blocks])
        return np.r_[np.minimum(d-.085,0.)*1.8,(x-x0)/limits*.14]
    res=least_squares(fun,x0,bounds=(x0-limits,x0+limits),diff_step=.0002,xtol=.00008,ftol=.00015,max_nfev=32)
    vals=dict(x=res.x.tolist(),motion=(res.x-x0).tolist(),cost=res.cost)
    (W/('clear_'+tag+'.json')).write_text(json.dumps(vals,indent=1),'utf8')
    print(tag,res.cost,(res.x-x0)[:6].round(3),flush=True)
if __name__=='__main__':
    records=json.loads((W/'Contact/intersections.json').read_text())
    keys=[key for key,r in records.items() if r['skin']['count'] or r['gloves']['count']]
    with concurrent.futures.ProcessPoolExecutor(max_workers=3) as pool:
        for f in [pool.submit(refine,key) for key in keys]:f.result()
