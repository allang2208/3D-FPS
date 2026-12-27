"""Move complete magazine/slot assemblies as four rigid frames through all belt LODs."""
from spans import *
from jobs import build
import shutil
def anchored(plan):
    path=author/'Recipes'/(plan['id']+'.json')
    old=cache/'ChordRecipes'/path.name
    if not old.exists():save(old,read(path))
    row=read(old)
    ref=plan['source'];sex=plan['sex'];off=0
    delta=proposed(row);layers=[];receipts=[]
    positions=[]
    for l,a in enumerate(unpack(key(ref))[1]):
        v,t,m,w=mesh(a,red(ref,l),l)
        parts,center,size,flags=components(v,t,None)
        d=delta[off:off+len(v)].astype(float);off+=len(v)
        mats=np.concatenate([np.full(sl.stop-sl.start+len(pairs),x[0])for (sl,pairs),x in zip(w,a['sec'])])
        if l==0:
            for slot in (7,8):
                u,n=np.unique(parts[mats==slot],return_counts=True)
                positions.extend(center[u[n>1800],:2])
            assert len(positions)==4
            tree=cKDTree(positions)
            guard=np.maximum.reduce([fields('Before',sex,g,'rest')['waist']for g in sets if g['id']in plan['sets']])
            transforms=[]
        near,station=tree.query(center[:,:2])
        candidates=(size<13.5)&(near<4.9)
        force=np.unique(parts[np.isin(mats,[6,7,8])])
        candidates[force]=True
        selected=(candidates[parts]&np.isin(mats,[4,5,6,7,8,10]))
        groups=station[parts]
        residual=[]
        for j in range(4):
            target=selected&(groups==j)
            if not target.any():continue
            x=v[target]
            if l==0:
                q=x[:,:2];o=np.array(positions[j])
                ideal=q+d[target,:2]
                # No axial scaling. Solve an in-plane rigid seat preserving slot clearance, tab and magazine dimensions.
                u,sv,vt=np.linalg.svd((q-q.mean(0)).T@(ideal-ideal.mean(0)))
                angle=np.clip(np.arctan2((u@vt)[0,1],(u@vt)[0,0]),-.18,.18)
                turn=np.array([[np.cos(angle),np.sin(angle)],[-np.sin(angle),np.cos(angle)]])
                offset=np.median(ideal-(q-o)@turn-o,axis=0)
                radial=o/np.linalg.norm(o)
                new=(q-o)@turn+o+offset
                pressure=sample(guard,np.c_[new,x[:,2]+row['height']])-np.linalg.norm(new,axis=1)
                offset+=radial*np.clip(pressure.max()+.19,0.,2.6)
                transforms.append((o,turn,offset))
            o,turn,offset=transforms[j]
            d[target,:2]=(x[:,:2]-o)@turn+o+offset-x[:,:2]
            d[target,2]=row['height']
            residual.append(dict(frame=j,points=len(x),delta_cm=offset.tolist(),basis=turn.tolist()))
        assert len(residual)==4
        receipts.append(residual)
        if not np.all(selected[np.isin(mats,[6,7,8])]):raise ValueError(row['id'])
        layers.append(d)
    cut=Path(row['file']+'.split')
    row.update(version='Socket',id=plan['id']+'_Socket',mounts=receipts)
    save_delta(row,layers)
    shutil.copyfile(cut,row['file']+'.split')
    save(path,row)
    print(row['id'],flush=True)
if __name__=='__main__':
    for plan in plans():
        if plan['item']==belts[1]:anchored(plan)
    build('R1')
    trial()
