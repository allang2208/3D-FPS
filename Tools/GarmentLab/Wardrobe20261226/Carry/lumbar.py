"""Relieve underside of rigid/moving cargo at the actual rear belt union; preserve the articulation origin."""
from packs import *
from jobs import build
def baseline(path):
    ref=cache/'R2Harness'/path.name
    if not ref.exists():save(ref,read(path))
    return read(ref)
def channel(name,belts):
    row=baseline(name)
    sex=row['sex'];ref=row['source'];item=row['item'];shirt=row['shirts'][0];gid=row['sets'][0]
    if item==bags[3]:return
    ref_pose=contacts[sex,item,shirt]
    _,ll=unpack(key(ref));a=ll[0];v=a['v'].astype(float);m=red(ref)
    D=proposed(row)[:len(v)].astype(float)
    cloud,f,shell=rigid_or_moving(a,v,m,ref_pose)
    if shell:
        pad_name=name.with_name(name.name.replace('Web_','Pad_'))
        pad=baseline(pad_name)
        R,pos=placement(ref_pose)
        raw=proposed(pad).reshape(-1,6).astype(float)
        old=cloud+raw[:,3:]@R.T+np.array([0.,row['shift'],0.])
    else:old=cloud+D
    depth=rear(old,f,1.)
    xx=np.abs(np.arange(len(depth))[:,None]*STEP-25.)
    # Cover the authored waist, never the dangling shaft or a forward-facing magazine.
    envelope=np.maximum.reduce([z[sex+'_'+gid].max(0) for z in belts])
    valid=(depth>-998)&(envelope>3.)&(zgrid[None,:]>(81. if item==bags[4] else 85.))&(zgrid[None,:]<111.)&(xx<21.)
    motion=np.where(valid,depth+envelope+.24,0.)
    motion=np.clip(motion,0.,16. if item==bags[4] else 11.25)
    motion=maximum_filter(motion,(5,5),mode='nearest')
    for i in range(15):motion=np.maximum(maximum_filter(motion,(3,3))-.34,motion)
    pressure=gaussian_filter(motion,(2.,2.))
    interpolate=lambda grid:raster(grid,(old[:,0]+25.)/STEP,(old[:,2]-Z0)/STEP)
    gap=np.maximum(0.,interpolate(fill(depth))-old[:,1])
    push=interpolate(pressure)
    ease=smooth(1.-np.maximum(0.,gap-1.)/(8.+1.67*push))
    push=push*ease
    if item==bags[4]:
        # Bound the final movement of a rear sewn joint, including the earlier shoulder pass.
        push=np.minimum(push,np.maximum(0.,15.26+old[:,1]-cloud[:,1]))
    a0=old.copy();a0[:,1]-=push
    # Re-sample coarse faces. Tiny load pockets can be between the original mesh vertices.
    if item==bags[4]:
        for trial in range(2):
            final=rear(a0,f,1.)
            remaining=np.where(valid,final+envelope+.23,0.)
            if remaining.max()<.3:break
            extra=gaussian_filter(maximum_filter(np.clip(remaining,0.,2.3),(13,13)),(2.,2.))
            applied=interpolate(extra)*ease
            a0[:,1]-=applied
            a0[:,1]=np.maximum(a0[:,1],cloud[:,1]-15.7)
    # Eliminate abrupt depth steps from projecting across the silhouette of a separate side compartment.
    if shell:
        local=raw[:,3:]+(a0-old)@R
        if item==bags[4]:
            # Shift the mesh pivot within the rigid reference only. World position and sag stay identical.
            centre=np.clip((local[:,1].min()+local[:,1].max())*.5,-6.,0.)
            if local[:,1].min()<-15.:
                local-=np.array([0.,centre,0.])@R
                row['location'][1]+=float(centre)
                row['shift']+=float(centre)
                pad['shift']=row['shift']
        large=np.linalg.norm(local,axis=1)
        local*=np.minimum(1.,15.28/np.maximum(large,1.e-8))[:,None]
        a0=cloud+local@R.T+np.array([0.,row['shift'],0.])
        if pad['id'] in ('Pad_Farreach_Kaitlin_priestess_guard','Pad_Pathfinder_Jason_steel_chainmail','Pad_Special_Jason_heavy_tactical'):
            pad['id']+='_Lumbar'
        pad.update(version='P3',channel=float(push.max()))
        save_delta(pad,[np.c_[raw[:,:3],local]])
        save(pad_name,pad)
        pos=np.array(row['location'])
        world=shell['v']@R.T+pos+local@R.T
        sel=np.flatnonzero(m>.01)
        di,n=cKDTree(old).query(v[sel]+D[sel],k=4)
        D[sel]+=np.mean((a0-old)[n],axis=1)*m[sel,None]
    else:
        D+=(a0-old)*m[:,None]
        world=(v+D)[np.unique(f)]
    row['support'].update(bounds_min=world.min(0).tolist(),bounds_max=world.max(0).tolist())
    row.update(version='P3',channel=float(push.max()))
    moves=[D];stats=[]
    for level in ll[1:]:
        d,r=map_weights(a,level,D)
        moves.append(d);stats.append(r)
    row['rwt']=stats
    for d in moves:
        distance=np.linalg.norm(d,axis=1)
        d*=np.minimum(1.,15.85/np.maximum(distance,.001))[:,None]
        if not np.isfinite(d).all():raise ValueError(name)
    save_delta(row,moves);save(name,row)
    print(row['id'],round(float(push.max()),2),flush=True)
if __name__=='__main__':
    belts=[np.load(cache/'BeltR3'/(pose+'.npz')) for pose in poses_to_fit]
    for name in sorted((author/'Recipes').glob('Web_*.json')):
        if read(name).get('version')!='P3'or 'Web_Pathfinder' in name.name:channel(name,belts)
    build('R1')
