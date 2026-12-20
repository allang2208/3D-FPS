"""Moving hand and glove vs. rail-space grip envelope while releasing and returning."""
from evaluate import *
from support_fit import raster
from scipy.ndimage import distance_transform_edt,binary_closing,map_coordinates
def hand_probes():
    probes=[]
    for kind in ['skin','gloves']:
        p,w,ref,tri,_=meshdata(kind)
        ii=np.flatnonzero(w[:,5:25].sum(1)>.5)
        ii=ii[np.unique(np.round(p[ii]/.45),axis=0,return_index=True)[1]]
        a=w[ii,:27,None]*np.column_stack([p[ii],np.ones(len(ii))])[:,None,:]
        probes.append((a.reshape(len(ii),-1),m.inv(ref[:27])))
    return probes
def pose_for(v,f):
    names,lo,a=load(v)
    g,ix=rig(v,'idle')
    basis=m.inv(g[0,ix['WPN_root']])@rail(g[:1],ix)[0]
    use=np.array([k.startswith(('melee','inspect')) or 'super_sprint' in k for k in names])
    x=mats(a[use,f,8:36].astype('d'))
    poses=m.inv(basis)@m.inv(x[:,-1])[:,None]@x[:,:-1]
    return names[use],poses
def evaluate(v,f,probes):
    grip=families[f]
    t=triangles(v,grip)
    low=np.array([-9.,16.,-28.])
    step=.14
    occ=np.zeros((110,200,180),bool)
    raster(np.ascontiguousarray((t-low)/step),occ)
    occ=np.maximum.accumulate(occ,axis=0)&np.maximum.accumulate(occ[::-1],axis=0)[::-1]
    occ=binary_closing(occ,iterations=1)
    field=distance_transform_edt(occ)
    names,poses=pose_for(v,f)
    depth=np.zeros(len(names))
    for mat,ref in probes:
        for a in range(0,len(poses),48):
            xx=poses[a:a+48]
            p=mat@((xx@ref)[:,:,:3].transpose(0,1,3,2).reshape(len(xx),-1,3))
            data=map_coordinates(field,((p.reshape(-1,3)-low)/step).T,order=1).reshape(len(xx),-1)
            depth[a:a+len(xx)]=np.maximum(depth[a:a+len(xx)],data.max(1))
    mm=10.*step*np.maximum(0.,depth-.5)
    out={k:[round(float(mm[names==k].max()),2),int(mm[names==k].argmax()),int((mm[names==k]>2.).sum())] for k in dict.fromkeys(names)}
    print(v,grip,[(k,*r) for k,r in out.items() if r[0]>2.],flush=True)
    return out
if __name__=='__main__':
    probes=hand_probes()
    for v in sys.argv[1:] or variants:
        results={g:evaluate(v,f,probes) for f,g in enumerate(families)}
        (W/(v+'_release.json')).write_text(json.dumps(results,indent=1),'utf8')
