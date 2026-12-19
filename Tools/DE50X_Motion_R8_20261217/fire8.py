from transfer import *
from generate import matrices,ALPHA,rest_data,mesh
from contacts6 import project
from collision import envelope
def fire():
    clip=Clip('fire')
    t=np.arange(round(180*clip.duration)+1)/180
    delta,_=rest_data()
    b,m,desc,g=matrices(clip,t,ALPHA)
    # World-space interpolation of a long lever causes a transient error in a planted hand.
    # Resolve in attachment space before sampling the dense time grid.
    native,prop,_,_=matrices(clip,np.arange(clip.count)/clip.playback,ALPHA)
    body=inv(prop[:,0])
    src=clip.world(clip.p,clip.q)
    root=inv(src[:,clip.names.index('tag_pistol_offset')])
    def local(name):
        return root@src[:,clip.names.index(name)]
    gear=local('j_trigger')
    trigger=np.interp(t,np.arange(clip.count)/clip.playback,Rotation.from_matrix(gear[:,:3,:3]@gear[0,:3,:3].T).magnitude())
    trigger/=trigger.max()
    # The slot on Display consists of one disconnected component.
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse import coo_matrix
    a=np.load(prior/'Display.npz');v=a['co'];tri=a['vi'][a['tri']]
    _,labels=connected_components(coo_matrix((np.ones(tri.size),(tri.flatten(),np.roll(tri,1,axis=1).flatten())),shape=(len(v),len(v))),directed=False)
    ids=np.flatnonzero(labels==labels[np.argmin(norm(v-[0,40.7,-11.95]))])
    if len(ids)!=256:raise ValueError(len(ids))
    pivot=[-.11,40.42,-8.83]
    full=(v[ids]-pivot)@Rotation.from_euler('x',-float(Rotation.from_matrix(gear[:,:3,:3]@gear[0,:3,:3].T).magnitude().max())).as_matrix().T+pivot
    np.savez(work/'fire/trigger.npz',ids=ids,start=v[ids],delta=full-v[ids],track=trigger)
    for j,k in enumerate(bones):
        if k.startswith(('hand','thumb','index','middle','ring','pinky')):
            # The source wrist and digits are planted in the grip. Preserve their local offsets.
            q=body@native[:,j]
            u=t*clip.playback;i=np.minimum(np.floor(u).astype(int),len(q)-2);f=u-i
            pos=q[i,:3,3]+f[:,None]*(q[i+1,:3,3]-q[i,:3,3])
            b[:,j]=m[:,0]@mat(turn(q[i,:3,:3],q[i+1,:3,:3],f),pos)
    # Project the original trigger finger swing onto the V9 knuckles without length scaling.
    ix=[index['index_0'+str(j)+'_r'] for j in range(1,4)]
    axes=np.array([[0.,-1.,0.],[1.,0.,0.],[0.,0.,1.]])
    for i,j in enumerate(ix):
        cur=inv(m[:,0])@b[:,j]
        dirs=local('j_index_ri_'+str(i+1))[:,:3,0]@axes.T
        u=t*clip.playback
        direction=unit(np.stack([np.interp(u,np.arange(len(dirs)),d) for d in dirs.T],1))
        # Match the vertical clearance of the project mesh.
        direction[:,2]*=.14
        direction=unit(direction)
        proj=between(cur[:,:3,1],direction)@cur[:,:3,:3]
        if i==0:pos=cur[:,:3,3]+[-.15,.87,.83]
        else:
            prev=ix[i-1]
            pmat=inv(m[:,0])@b[:,prev]
            pos=pmat[:,:3,3]+mv(pmat[:,:3,:3]@bind[prev,:3,:3].T,bind[j,:3,3]-bind[prev,:3,3])
            neutral=pmat[:,:3,:3]@bind[prev,:3,:3].T@bind[j,:3,:3]
            proj=between(neutral[:,:,1],direction)@neutral
        b[:,j]=m[:,0]@mat(proj,pos)
    p=np.empty((len(t),len(ref),3),'f')
    for i,f in enumerate(b):
        a,q=mesh(f)
        p[i]=mv(a,ref+delta)+q
    # Use the registered idle residual. Only resolve transients caused by the moving separate elements.
    base=deform(b)
    w=smooth(.1,.88,wts[:,ix].sum(1))
    p+=(base-p)*w[None,:,None]
    before=p.copy()
    project(p,m,.042,(1,2,0,1,0),7)
    envelope(p,m,(1,2,0),.068)
    print('fire',len(t),clip.duration,norm(p-before).max())
    np.savez(work/'fire.npz',p=p,m=m,bones=b,contact=g)
if __name__=='__main__':fire()
