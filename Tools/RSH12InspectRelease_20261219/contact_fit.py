"""Jointly solve the opening keys against the actual mounted grip and receiver."""
from motion import *
from clearance import field,low,step
import torch
import torch.nn.functional as tf
torch.set_num_threads(4)
def tensor(a):return torch.as_tensor(a,dtype=torch.float32)
def rotvec(v):
    x,y,z=v.unbind(-1);o=x*0
    K=torch.stack([o,-z,y,z,o,-x,-y,x,o],-1).unflatten(-1,(3,3))
    t=torch.sqrt((v*v).sum(-1,keepdim=True)+1.e-10)[...,None]
    return torch.eye(3)+torch.sin(t)/t*K+.5*(torch.sin(t*.5)/(t*.5))**2*(K@K)
def fit(f):
    dist=field(f)
    vol=tensor(dist)[None,None]
    nodes=[h]+fingers
    nkey=15
    p,t=create(f,False)
    p=inv(p[:nkey,g,None])@p[:nkey]
    pc=local(p)[:,nodes].copy()
    pc[:,0]=p[:,h]
    qr=tensor(rot(pc));pr=tensor(pos(pc)*1000)
    ib=inv(rest[nodes])
    ib[:,:3,3]*=1000
    ib=tensor(ib)
    mask=np.where(np.isin(R['w'].argmax(1),nodes))[0]
    w=R['w'][mask][:,nodes].astype('d');w[:,0]+=1-w.sum(1)
    ws=tensor(w)
    xyz=tensor(np.c_[R['co'][mask]*1000,np.ones(len(mask))])
    maxturn=[]
    for j in nodes:
        n=ns[j]
        if j==h:v=[9,11,12]
        elif 'metacarpal' in n:v=[1.,2.5,3.]
        elif n=='thumb_01_l':v=[16,26,31]
        elif n.startswith('thumb'):v=[3,10,18]
        elif '01' in n:v=[3.,11.,23.]
        else:v=[.5,1.,20. if '02' in n else 12.]
        maxturn.append(np.deg2rad(v))
    cap=tensor(maxturn)
    levels=[]
    pool=[h]
    while len(pool)<len(nodes):
        nxt=[j for j in nodes if j not in pool and J[j] in pool]
        levels.append(([nodes.index(j) for j in nxt],[pool.index(J[j]) for j in nxt]))
        pool+=nxt
    order=[pool.index(j) for j in nodes]
    # Only the first 0.2 seconds require a clearance solution. The retreat
    # and the return share the same continuous offset in the grip frame.
    falloff=tensor(1.-s(.116,.225,t[:nkey]))[:,None]
    scale=tensor([40,60,45])
    raw=torch.zeros((nkey,3+3*len(nodes)),requires_grad=True)
    offset={'angled':[21.,54.,-26.],'vertical':[14.,5.,-17.],'canted':[25.,-9.,-7.],'prism':[16.,6.,-18.]}[f]
    with torch.no_grad():
        raw[:,:3]=torch.atanh((tensor(offset)/scale)[None,:]*tensor(1.-s(.06,.174,t[:nkey]))[:,None])
    tt=torch.arange(nkey,dtype=torch.float32)
    kernel=torch.softmax(-.5*((tt[:,None]-tt[None,:])/1.42)**2,dim=1)
    opt=torch.optim.Adam([raw],lr=.032)
    fs=[k for k in range(len(nodes)) if ns[nodes[k]].startswith(('thumb','index','middle','ring','pinky')) and 'metacarpal' not in ns[nodes[k]]]
    B=np.array([ns[nodes[k]].split('_')[0] for k in fs])
    pair_i,pair_j=np.where(np.triu(B[:,None]!=B[None,:]))
    width=tensor([8.7 if n=='thumb' else 8.0 if n=='index' else 7.35 for n in B])
    lo=tensor(low*1000)
    extent=tensor(np.array(dist.shape)-1)
    def solve(order_ids,penalty):
        e=(kernel@raw).tanh()*falloff
        shift=e[:,:3]*scale
        theta=e[:,3:].reshape(nkey,-1,3)*cap
        q=qr@rotvec(theta)
        world=q[:,0:1];pt=pr[:,0:1]+shift[:,None,:]
        for curr,prev in levels:
            pq=world[:,prev]
            pt=torch.cat([pt,pt[:,prev]+(pq@pr[:,curr,:,None]).squeeze(-1)],1)
            world=torch.cat([world,pq@q[:,curr]],1)
        xyzj=pt[:,order]
        transforms=torch.cat([world[:,order],xyzj[:,:,:,None]],-1)@ib
        v=torch.matmul(ws[order_ids],transforms.flatten(2)).unflatten(-1,(3,4))
        v=torch.matmul(v,xyz[order_ids][None,:,:,None]).squeeze(-1)
        grid=(2*(v-lo)/extent-1).flip([-1])[None,None]
        d=tf.grid_sample(vol,grid,mode='bilinear',padding_mode='border',align_corners=True)[0,0,0]
        overlap=tf.relu(1.9-d)
        avoid=(overlap**2).mean()*12.+torch.mean(torch.amax(overlap,dim=1)**2)*.07
        # Stabilize the position, velocity and acceleration of the corrections.
        delta=e[1:]-e[:-1];acc=delta[1:]-delta[:-1]
        smooth=(e**2).mean()+.8*(e[:,:3]**2).mean()+6.*(delta**2).mean()+46.*(acc**2).mean()+8.*(acc[:,:3]**2).mean()
        smooth+=.6*(delta[0]**2).mean()+.5*(e[:,3:6]**2).mean()
        tip=xyzj[:,fs]
        sep=torch.linalg.vector_norm(tip[:,pair_i]-tip[:,pair_j],dim=-1)
        between_fingers=(tf.relu(width[pair_i]+width[pair_j]-sep)**2).mean()
        return smooth+avoid*penalty+.6*between_fingers,d,theta,shift
    for i in range(201):
        if i==85:opt.param_groups[0]['lr']=.018
        if i==144:opt.param_groups[0]['lr']=.007
        if i==181:opt.param_groups[0]['lr']=.0025
        ix=slice(i%4,None,4) if i<105 else slice(None)
        opt.zero_grad()
        loss,d,ang,shift=solve(ix,.45 if i<65 else 1.)
        if i%50==0:print(f,i,round(float(loss.detach()),4),d.detach().amin(1).numpy()[:10].round(2),flush=True)
        if i==200:break
        loss.backward();opt.step()
    np.savez(D/(f+'_offsets.npz'),shift=shift.detach().numpy()/1000.,angles=ang.detach().numpy(),time=t[:nkey],names=[ns[n]for n in nodes])
if __name__=='__main__':
    for kind in (sys.argv[1:] or families):fit(kind)
