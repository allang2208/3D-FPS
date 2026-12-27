"""Relieve the rear pads only. Use a monotone compression field and leave the outer pocket/fasteners untouched."""
from web27 import *
from jobs import bagdir
from scipy.ndimage import gaussian_filter,maximum_filter
def compare(depth,sex,env):
    xx=abs(np.arange(depth.shape[0])[:,None]*STEP-25.)
    z=zgrid[None,:]+(7 if sex=='Kaitlin'else 0)
    sel=(z>103.)&(z<142.)&(xx<11.5)&(xx>2.)
    gap=np.where(sel&(depth>-998.)&(env>-998.),-env-depth,np.nan)
    return sampling(gap)
def constraints(original,t,sex,fields):
    depth=rear(original,t,1.)
    xx=abs(np.arange(depth.shape[0])[:,None]*STEP-25.)
    z=zgrid[None,:]+(7 if sex=='Kaitlin'else 0)
    valid=(z>99.)&(z<147.)&(xx<15.)&(depth>-998.)
    front=fill(depth)
    # Primary pressure midline plus the two animated back profiles.
    body=np.maximum.reduce(fields)
    valid&=(body>-998.)
    # Reduce isolated contour spikes without treating small through-holes as load bearing faces.
    need=np.where(valid,front+body+.18,0.)
    need=np.clip(need,0.,7.1)
    q=gaussian_filter(need,(1.55,1.55))
    shell=np.maximum(gaussian_filter(need,(3.,3.)),q-.15)
    shell=gaussian_filter(maximum_filter(shell,4),1.5)
    # Smooth compression bound in XZ and through depth prevents an inner fold moving the exterior.
    smoothing=.64
    limit=gaussian_filter(shell-smoothing*front,(2.4,2.4))
    def warp(v):
        x=(v[:,0]+25.)/STEP;y=(v[:,2]-Z0)/STEP
        pressure=raster(shell,x,y)
        start=raster(limit,x,y)
        under=np.logaddexp(0.,(v[:,1]*smoothing+start)*5.)*.2
        offset=np.minimum(under,np.minimum(pressure*1.18,6.75))
        return np.clip(offset,0.,6.75)
    change=warp(original)
    a=original.copy();a[:,1]-=change
    d=rear(a,t,1.)
    prev=[compare(depth,sex,f)for f in fields]
    new=[compare(d,sex,f)for f in fields]
    return warp,prev,new
def pack(item,sex,g,lookup,prior,version):
    s=g['pieces'][1];label=g['id'];q=cs[sex,item,s]
    roi=[maps(sex,label,p)['back']for p in phase]
    ref=q['harness'];shell=q['rigid_mesh']
    found=lookup.get(ref)
    if found:
        web=copy.deepcopy(found)
    else:
        base=prior[ref]
        web=dict(id=base['id'],source=ref,source_key=key(ref),sha256=meta(key(ref))['sha256'],kind='Harness',sex=sex,item=item,shirts=[s],sets=[label],skin=True,accepted=True)
    web['dest']=bagdir.rsplit('/',1)[0]+'/Contact27/'+version+'/SK_'+web['id']+'.SK_'+web['id']
    arrays=unpack(key(ref))[1]
    offset=0
    d=np.fromfile(web['file'],'f').reshape(-1,3).astype(float) if found else np.zeros((sum(len(a['v'])for a in arrays),3))
    levels=list(arrays)
    settled=np.asarray(q['current_and_previous_wpo'])
    def installed(v,m):return v+((v-settled[:3])@settled[3:12].reshape(3,3).T+settled[12:15])*m[:,None]
    if shell:
        R,p=placement(q);a=shape(shell)[1]
        world=a['v']@R.T+p
        t=a['t']
    else:
        a=arrays[0];m=red(ref)
        world=installed(a['v'],m)
        t=a['t'][(m[a['t']].min(1)>.975)&~np.isin(slots(a),[1,2])]
    warp,before,after=constraints(world,t,sex,roi)
    saved=sum(x['penetrating']-y['penetrating']for x,y in zip(before,after))
    if saved<125:return None
    if any(x['med']>y['med']+.9 for x,y in zip(after,before)):return None
    out=sources/version;out.mkdir(exist_ok=True,parents=True)
    old=rigged(read3('After')[0],sex)['outfits'][item]
    if shell:
        push=warp(world);delta=np.c_[0.*push,-push,0.*push]
        local=delta@R
        cloud=a['v']@Rotation.from_quat(old['rigid_pack']['rotation_quat']).as_matrix().T+old['rigid_pack']['location_by_shirt'][s]+delta
        # Ensure the formerly fitted exterior back panels have no movement at all.
        row=prior[shell];stem=row['id']+'_Seat'
        dest=bagdir.rsplit('/',1)[0]+'/Contact27/'+version+'/SM_'+stem
        patch=out/(stem+'.bin');np.c_[a['v'],local].astype('<f4').tofile(patch)
        cargo=dict(id=stem,sex=sex,source=shell,source_key=key(shell),sha256=meta(key(shell))['sha256'],kind='Cargo',sets=[label],shirts=[s],skin=False,
            item=item,file=str(patch),patch=sha(patch),dest=dest+'.SM_'+stem)
        tree=cKDTree(world)
    else:cargo=None
    for i,z in enumerate(levels):
        m=red(ref,i)
        v=installed(z['v'],m)
        if shell:
            dist,ix=tree.query(v,k=4);push2=push[ix].mean(1)
        else:push2=warp(v)
        shift=push2*smooth((m-.18)/.82)
        subset=d[offset:offset+len(v)]
        subset[:,1]-=shift
        if not shell and i==0:cloud=(z['v']+subset)[np.unique(t)]
        offset+=len(v)
    patch=out/(web['id']+'.corners');d.astype('f').tofile(patch)
    if web.get('weights'):
        target=Path(str(patch)+'.skin')
        shutil.copyfile(web['file']+'.skin',target)
        assert web['weights']==sha(target)
    web.update(file=str(patch),patch=sha(patch),support=dict(old['backpack_motion']['support_by_shirt'][s],bounds_min=cloud.min(0).tolist(),bounds_max=cloud.max(0).tolist()),pads=[before,after])
    print(web['id'],saved,'hits relieved',np.round([x['med']for x in before],2),np.round([x['med']for x in after],2),flush=True)
    return web,cargo
def design():
    version='Contact27_WebFinal'
    regs=read(stage/'Contact27_Web03/garments.json')
    lookup={r['source']:r for r in regs}
    prior={r['dest']:r for r in aliases()}
    # No exposed shell on a gravity sling. Those remain controlled by their own tethers and hulls.
    added=[]
    for sex in rigs:
        for index in [3,6,8,9]:
            g=sets[index]
            for it in bags:
                if it==bags[3]or (index in (8,9) and it!=bags[1]):continue
                now=pack(it,sex,g,lookup,prior,version)
                if not now:continue
                web,cargo=now
                lookup[web['source']]=web
                if cargo:added.append(cargo)
    for r in lookup.values():
        r['dest']=r['dest'].replace('Contact27_Web03',version)
    save(stage/version/'garments.json',list(lookup.values()))
    save(stage/'Contact27_PadFinal/garments.json',[dict(r,dest=r['dest'].replace(version,'Contact27_PadFinal'))for r in added])
    print('CARRY_STAGED',len(lookup),len(added))
if __name__=='__main__':design()
