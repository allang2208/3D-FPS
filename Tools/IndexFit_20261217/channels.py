"""Convert final 60 Hz world poses to one host skeleton's parent-local curves."""
from library import *
groups1=['A_Column','B_Column','A_Lift','B_Lift','A_Heel','B_Heel']
actors=part_names+groups1
joints=bones+actors
par=meta['parents']+[None]+['WPN_root']*11+[None]+['WPN_SOCKET_Magazine','N9_MagazineB']*3
parents=[joints.index(n) if n in joints else -1 for n in par]
rest=np.concatenate((bind.copy(),np.tile(np.eye(4),(len(actors),1,1))))
# Props are animated in assembly space, independent of world camera framing.
pivots={'WPN_Slide':[0,-1.8,3.0],'WPN_Barrel':[0,2.,2.2],'WPN_Hammer':[0,-4.754,.965],'WPN_Safety':[-.66,-4.93,.3],
 'WPN_Trigger':[0,1.2,-1.53],'N9_GripSafety':[0,-5.37,.27],'WPN_SlideRelease':[-.66,3.56,.78],'WPN_MagRelease':[-.66,.28,-2.29],
 'WPN_SOCKET_Magazine':[0.,-2.976,-3.672],'N9_MagazineB':[0.,-2.976,-3.672],'N9_DisplayRound':[0,-1.69,1.35]}
for k,v in pivots.items():rest[joints.index(k),:3,3]=np.array(v)*model_scale
for i in range(6):rest[-6+i]=rest[parents[-6+i]]
def relative(data):
    delta=inv(data[...,parents,:,:])@data
    for k,j in enumerate(parents):
        if j<0:delta[...,k,:,:]=data[...,k,:,:]
    return delta
bind_inverse=inv(relative(rest))
def convert(k):
    d=np.load(clips/(k+'.npz'))
    m=d['actors'].astype('d');h=d['bones'].astype('d')
    flags=d['empty']
    x=np.repeat(np.eye(4)[None,None,:,:],len(h),0)
    model=m@rest[len(bones):-6]
    lift=np.array([0.,1.825,8.34])*model_scale
    attached=np.stack([model[:,9],model[:,10],model[:,9]@mat(p=lift*flags[:,0,None]),model[:,10]@mat(p=lift*flags[:,1,None]),model[:,9]@mat(p=extension(k)),model[:,10]@mat(p=extension(k))],axis=1)
    pose=np.concatenate((h,model,attached),axis=1)
    delta=bind_inverse@relative(pose)
    p=delta[:,:,:3,3]
    q=quat(delta[:,:,:3,:3])[:,:,[3,0,1,2]]
    q[1:]*=np.cumprod(np.where((q[1:]*q[:-1]).sum(-1)<0,-1.,1.),axis=0)[:,:,None]
    scales=np.ones((len(h),len(joints)))
    scales[:,joints.index('A_Column')]=~flags[:,0]
    scales[:,joints.index('B_Column')]=~flags[:,1]
    scales[:,joints.index('N9_MagazineB')]=norm(m[:,10,:3,3])<=112.
    scales[:,joints.index('N9_DisplayRound')]=~(flags[:,0]&(norm(m[:,11,:3,3]-m[:,0,:3,3])<7))
    return np.concatenate((p,q,scales[:,:,None]),axis=-1).astype('f')
if __name__=='__main__':
    timeline=[];frames=1;stack=[]
    for section,keys in groups.items():
        for key in keys:
            v=convert(key)
            fov=86 if key.startswith('inspect') else 84 if section[:2] in ('03','04','06') else 77
            timeline.append(dict(name=key,group=section,title=title(key),start=frames,end=frames+len(v)-1,fov=fov))
            frames+=len(v);stack.append(v)
    np.save(work/'local.npy',np.concatenate(stack))
    np.savez(work/'skin.npz',verts=ref,weights=wts,faces=faces,uv=F['uv'][F['tri']].reshape(-1,2),rest=rest)
    (out/'Timeline.json').write_text(json.dumps(dict(fps=60,model_scale=model_scale,segments=timeline,bones=joints,parents=parents,rest=rest.tolist()),ensure_ascii=False,indent=2),encoding='utf8')
    print('Master channels',len(timeline),frames-1,len(joints))
