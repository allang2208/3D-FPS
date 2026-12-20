"""Build parent-local animation channels for the M16/V9 exchange and editable action cuts."""
from pose import *
from shutil import copyfile
order=m.bones+m.PART_NAMES[:6]+['M16_MagazineB','Camera','RingInner','RingMiddle','RingOuter']
parent=m.bind_parents+[-1,54,54,54,54,54,54,-1,54,54,54]
bind=np.concatenate([m.bind,np.tile(np.eye(4),(11,1,1))])
for j in range(1,6):bind[54+j,:3,3]=piv[order[54+j]]
bind[60]=bind[59]
def local(g):
    data=inv(g[...,parent,:,:])@g
    for i,k in enumerate(parent):
        if k<0:data[...,i,:,:]=g[...,i,:,:]
    return data
def channels(d):
    g=np.concatenate([d['bones'],d['actors']@bind[54:]],axis=1)
    b=inv(local(bind))@local(g)
    q=quat(b[:,:,:3,:3])[:,:,[3,0,1,2]]
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1,keepdims=True)<0,-1.,1.),axis=0)
    s=np.ones((len(q),65));s[:,59:61]=d['vis_mag']
    return np.concatenate([b[:,:,:3,3],q,s[:,:,None]],axis=2).astype('f')
def bake(v):
    dest=W/'Animation'/v
    dest.mkdir(exist_ok=True,parents=True)
    for file in ['V9_Index.npz','T_R10_IndexDetail.png']:
        if (M/'Animation'/file).exists():copyfile(M/'Animation'/file,dest/file)
    sl=[];segments=[];cursor=1
    for f in families:
        for k in (keys if f=='base' else ['idle','burst','reload','reload_empty_drum','super_sprint_out']):
            full=k if f=='base' else f+'__'+k
            d=np.load(W/'Clips'/v/f/(k+'.npz'))
            ch=channels(d);sl.append(ch)
            label=titles[k]
            if k.startswith('burst') and v=='AO':label=label.replace('三连发','五联齐射')
            seg=dict(name=full,clip=k,title=names[families.index(f)]+'  /  '+label,grip=f,mag='drum' if k.endswith('_drum') else 'ext' if k.endswith('_ext') else 'std',start=cursor,end=cursor+len(ch)-1,fov=65 if k in ['aim_idle','fire_ads','burst_ads'] else 78,shot_seconds=events(v,k))
            segments.append(seg)
            if k=='inspect':np.save(dest/'index.npy',d['index_weight'])
            cursor+=len(ch)
    dump(dest/'Timeline.json',dict(variant=v,bones=order,parents=parent,fps=60,segments=segments,rest=bind.tolist()))
    np.save(dest/'local.npy',np.concatenate(sl))
    print('CURVES',v,cursor,len(sl),flush=True)
if __name__=='__main__':
    for v in variants:bake(v)
